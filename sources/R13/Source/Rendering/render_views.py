"""Render original fixed R12 comparison cameras and a fitted/exploded full assembly.

Run in Blender's background mode. Arguments after -- are the R12 mesh directory,
the R13 mesh directory and one of 'comparison', 'assembly' or 'exploded'.
"""

import hashlib, json, math, sys
from pathlib import Path
import bpy
from mathutils import Vector

p = Path(__file__).resolve().parent
sys.path.insert(0, str(p))
import render_comparison as base

basepath, cache, mode = sys.argv[sys.argv.index("--") + 1 :]
basepath, cache = Path(basepath).resolve(), Path(cache).resolve()


def read(directory, filename):
    return json.loads((directory / filename).read_text())


def save(file, info):
    file.write_text(json.dumps(info, indent=2) + "\n")


old = (
    read(p, "R12_camera_reference.json")
    if mode == "baseline"
    else read(basepath, "render.json")
)
model = read(cache, "exploded.json" if mode == "exploded" else "model.json")


def fixed_views(bounds, sign):
    for row in old["views"]:
        yield (
            row["end"].lower(),
            row["view"],
            row["camera_target_mm"],
            row["camera_direction"],
            row["vertical_field_mm"],
        )


if mode in ("comparison", "baseline"):
    assert old["blender_version"] == bpy.app.version_string
    base.camera_views = fixed_views
    base.render(
        cache.parent, old["samples"], 4, old["end_a_sign_x"], [cache.name], None
    )
    sys.exit(0)
detail = mode in ("bonnet", "receiver")
if detail:
    ids = (
        {"R13BonnetA", "R13BonnetPinAPlusY", "R13BonnetPinAMinusY"}
        if mode == "bonnet"
        else {"R13RetainedCabA"}
    )
    model["objects"] = [entry for entry in model["objects"] if entry["name"] in ids]
    assert {entry["name"] for entry in model["objects"]} == ids
    for entry in model["objects"]:
        if "Pin" in entry["name"]:
            entry["offset_mm"] = [0, 0, -7.0]
            entry["material"] = "metal"
bpy.ops.wm.read_factory_settings(use_empty=True)
s = bpy.context.scene
s.render.engine = "CYCLES"
s.cycles.device = "CPU"
s.cycles.samples = 14
s.cycles.use_denoising = True
s.cycles.adaptive_threshold = 0.06
s.cycles.denoiser = "OPENIMAGEDENOISE"
s.render.threads_mode = "FIXED"
s.render.threads = 4
s.render.image_settings.color_mode = "RGBA"
s.render.image_settings.file_format = "PNG"
s.render.film_transparent = True
s.render.resolution_x, s.render.resolution_y = (1000, 850) if detail else (1740, 850)
s.render.resolution_percentage = 100
s.view_settings.view_transform = "AgX"
s.view_settings.look = "AgX - Medium High Contrast"
s.view_settings.exposure = -0.28
s.world = bpy.data.worlds.new("Studio fill")
s.world.use_nodes = True
s.world.node_tree.nodes.get("Background").inputs[0].default_value = (
    0.69,
    0.74,
    0.81,
    1,
)
s.world.node_tree.nodes.get("Background").inputs[1].default_value = 0.39
camera = bpy.data.cameras.new("Orthographic")
camera.type = "ORTHO"
camera.clip_end = 1700
cam = bpy.data.objects.new("Camera", camera)
s.collection.objects.link(cam)
s.camera = cam
directions = {
    "assembly": (0.56, -1, 0.43),
    "exploded": (0.40, -1, 0.48),
    "bonnet": (-1, -0.32, -0.40),
    "receiver": (1, -0.20, -0.10),
}
direction = Vector(directions[mode]).normalized()
q = (-direction).to_track_quat("-Z", "Y")
cam.rotation_euler = q.to_euler()
bx = q @ Vector((1, 0, 0))
by = q @ Vector((0, 1, 0))
bz = direction
mats = {n: base.add_material(bpy, n) for n in {i["material"] for i in model["objects"]}}
if mode == "bonnet":
    shader = mats["metal"].node_tree.nodes.get("Principled BSDF")
    shader.inputs["Base Color"].default_value = (0.68, 0.42, 0.135, 1)
    shader.inputs["Metallic"].default_value = 0.54
px = []
py = []
pz = []
for row in model["objects"]:
    m = base.add_mesh(bpy, cache, row, mats)
    m.location = Vector(row.get("offset_mm", (0, 0, 0)))
    # Use the actual projected vertices. The diagonal of a rotated AABB can overstate width.
    coords = [v.co + m.location for v in m.data.vertices]
    px.extend([v.dot(bx) for v in coords])
    py.extend([v.dot(by) for v in coords])
    pz.extend([v.dot(bz) for v in coords])
a, b, c, d, e, f = min(px), max(px), min(py), max(py), min(pz), max(pz)
target = bx * ((a + b) / 2) + by * ((c + d) / 2) + bz * ((e + f) / 2)
cam.location = target + direction * 750
camera.ortho_scale = (
    max(b - a, (d - c) * s.render.resolution_x / s.render.resolution_y) * 1.074
)
for name, offset, energy, size in [
    ("key", (-110, 108, 130), 360000, 135),
    ("fill", (130, 65, 95), 180000, 160),
    ("rim", (40, -55, 120), 97000, 110),
]:
    lamp = bpy.data.lights.new(name, "AREA")
    lamp.energy = energy
    lamp.size = size
    lamp.shape = "DISK"
    ob = bpy.data.objects.new(name, lamp)
    s.collection.objects.link(ob)
    ob.location = target + q @ Vector(offset)
    ob.rotation_euler = (target - ob.location).to_track_quat("-Z", "Y").to_euler()


def project(point):
    v = Vector(point) - target
    return [
        round(s.render.resolution_x * (0.5 + v.dot(bx) / camera.ortho_scale), 1),
        round(
            s.render.resolution_y * 0.5
            - s.render.resolution_x * v.dot(by) / camera.ortho_scale,
            1,
        ),
    ]


landmarks = {}
if detail:
    anchors = model["retention_anchors_mm"]
    if mode == "bonnet":
        landmarks["tongue and bore"] = project(anchors["tongue_MinusY"])
        x, y, z = anchors["pin_PlusY"]
        landmarks["removable pin"] = project((x, y, z - 7.0))
    else:
        landmarks["socket"] = project(anchors["socket_MinusY"])
        landmarks["second socket"] = project(anchors["socket_PlusY"])
raw = cache / (mode + ".png")
s.render.filepath = str(raw)
bpy.ops.render.render(write_still=True)
save(
    cache / (mode + "_render.json"),
    {
        "source_sha256": model["sha256"],
        "source": model["name"],
        "objects": len(model["objects"]),
        "blender": bpy.app.version_string,
        "kind": mode,
        "camera_direction": list(direction),
        "camera_target_mm": list(target),
        "horizontal_field_mm": camera.ortho_scale,
        "raw_sha256": base.sha(raw),
        "samples": s.cycles.samples,
        "landmark_pixels": landmarks,
        "pin_display_shift_mm": -7.0 if mode == "bonnet" else 0,
        "native_group": "R13ExplodedAssembly"
        if mode == "exploded"
        else "saved visible geometry",
    },
)
