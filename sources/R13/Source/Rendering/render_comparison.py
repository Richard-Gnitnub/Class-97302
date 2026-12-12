#!/usr/bin/env python3
"""Render matched cab and nose comparisons from two saved FreeCAD files.

Run `extract` with FreeCAD's Python, `render` with Blender in background
mode, and `finish` with Python and Pillow. Each phase has its own --help.
The camera and geometry paint stay fixed between the two model revisions.
"""

import argparse
import gzip
import hashlib
import json
import math
from pathlib import Path
import sys
import xml.etree.ElementTree as ET
from zipfile import ZipFile


MESH_DEFLECTION = 0.025
MESH_ANGLE = 9.0
RESOLUTION = (1050, 845)
SLOTS = ("before", "after")


def sha(path):
    with path.open("rb") as stream:
        return hashlib.file_digest(stream, "sha256").hexdigest()


def write_json(path, data):
    path.write_text(json.dumps(data, indent=2) + "\n", encoding="utf-8")


def read_visibility(path):
    with ZipFile(path) as archive:
        root = ET.fromstring(archive.read("GuiDocument.xml"))
    result = {}
    for provider in root.findall("./ViewProviderData/ViewProvider"):
        visible = provider.find("./Properties/Property[@name='Visibility']/Bool")
        if visible is not None:
            result[provider.attrib["name"]] = visible.attrib["value"] == "true"
    if not result:
        raise ValueError(f"No saved display state in {path}")
    return result


def visible_parts(doc, visibility, root_name):
    groups = {
        obj.Name: obj.Group
        for obj in doc.Objects
        if obj.TypeId in {"App::Part", "App::DocumentObjectGroup"}
    }
    members = {child.Name for children in groups.values() for child in children}
    seen = set()

    def walk(obj, root=False):
        if obj.Name in seen or not (root or visibility.get(obj.Name, False)):
            return
        seen.add(obj.Name)
        if obj.Name in groups:
            for child in groups[obj.Name]:
                yield from walk(child)
        elif "Shape" in obj.PropertiesList or obj.TypeId == "App::Link":
            yield obj

    if root_name:
        root = doc.getObject(root_name)
        if root is None:
            raise ValueError(f"Missing fitted group {root_name} in {doc.Label}")
        yield from walk(root, root=True)
    else:
        for obj in doc.Objects:
            if obj.Name not in members:
                yield from walk(obj)


def material_tag(name):
    name = name.lower().replace("wheelrelief", "").replace("wheel relief", "")
    if any(token in name for token in ("rubber", "gasket", "seal", "window surround")):
        return "rubber"
    if any(token in name for token in ("glaz", "glass", "clear window")):
        return "glass"
    if ("tail" in name and "lamp" in name) or "red lens" in name:
        return "red lamp"
    if "lens" in name or "headlamp" in name or "headlight" in name:
        return "lamp"
    if any(token in name for token in ("grille", "grill", "louvre", "mesh")):
        return "grille"
    if any(token in name for token in ("wiper", "handrail", "nose rail", "noserail", "door rail", "doorrail", "grab rail", "pipe", "lever", "chain")):
        return "metal"
    if any(token in name for token in ("wheel", "axle", "underframe", "bogie", "suspension", "shackle", "brake")):
        return "running gear"
    if "buffer" in name:
        return "buffer"
    if "step" in name or "footplate" in name:
        return "step"
    return "shell"


def extract(model_path, slot, cache, root_name):
    import FreeCAD as App
    import MeshPart
    import Part
    import PartDesign
    import Sketcher

    state = read_visibility(model_path)
    source_sha = sha(model_path)
    directory = cache / slot
    directory.mkdir(exist_ok=True)
    doc = App.openDocument(str(model_path))
    objects = []
    try:
        for obj in visible_parts(doc, state, root_name):
            shape = Part.getShape(obj, transform=True)
            if shape.isNull() or not shape.Faces:
                continue
            bbox = shape.BoundBox
            bounds = [bbox.XMin, bbox.YMin, bbox.ZMin, bbox.XMax, bbox.YMax, bbox.ZMax]
            mesh = MeshPart.meshFromShape(Shape=shape.cleaned(), LinearDeflection=MESH_DEFLECTION,
                                          AngularDeflection=math.radians(MESH_ANGLE), Relative=False)
            vertices, faces = mesh.Topology
            if not faces:
                raise RuntimeError(f"No mesh triangles for {obj.Name}")
            path = directory / f"{obj.Name}.json.gz"
            with gzip.open(path, "wt", encoding="utf-8", compresslevel=3) as stream:
                json.dump({"vertices": [[round(v.x, 6), round(v.y, 6), round(v.z, 6)] for v in vertices],
                           "faces": faces}, stream, separators=(",", ":"))
            linked = getattr(obj, "LinkedObject", None)
            labels = f"{obj.Name} {obj.Label}" + (f" {linked.Name} {linked.Label}" if linked else "")
            objects.append({"name": obj.Name, "label": obj.Label, "material": material_tag(labels),
                            "material_basis": labels, "bounds_mm": bounds, "triangles": len(faces), "mesh": path.name, "mesh_sha256": sha(path)})
    finally:
        App.closeDocument(doc.Name)
    if not objects or sha(model_path) != source_sha:
        raise RuntimeError(f"Empty or changed saved assembly {model_path}")
    bounds = [min(row['bounds_mm'][i] for row in objects) for i in range(3)]
    bounds.extend(max(row['bounds_mm'][i] for row in objects) for i in range(3, 6))
    write_json(directory / "model.json", {"name": model_path.name, "sha256": source_sha,
                                         "freecad_version": App.Version(), "occt_version": Part.OCC_VERSION,
                                         "bounds_mm": bounds, "fitted_group": root_name, "objects": objects})
    print(f"{slot}: {len(objects)} visible components, bounds {bounds}", flush=True)


def camera_views(bounds, end_a_sign):
    xmin, ymin, zmin, xmax, ymax, zmax = bounds
    centre_y = (ymin + ymax) / 2
    centre_z = (zmin + zmax) / 2
    height = zmax - zmin
    for end, sign in (("a", end_a_sign), ("b", -end_a_sign)):
        end_x = xmax if sign == 1 else xmin
        yield (end, "frontal", (end_x - 12 * sign, centre_y, centre_z), (sign, 0, 0), height * 1.20)
        yield (end, "oblique", (end_x - 29 * sign, centre_y, centre_z + 2), (sign, -.59, .24), height * 1.30)


def add_material(bpy, name):
    colours = {
        "shell": ((.31, .37, .43), .19, .45),
        "glass": ((.04, .09, .13), .24, .15),
        "rubber": ((.045, .052, .057), .02, .67),
        "grille": ((.085, .105, .119), .22, .54),
        "metal": ((.41, .45, .48), .45, .37),
        "running gear": ((.10, .115, .13), .28, .57),
        "buffer": ((.14, .17, .19), .36, .48),
        "step": ((.18, .21, .24), .22, .49),
        "lamp": ((.56, .60, .58), .14, .30),
        "red lamp": ((.35, .035, .022), .13, .34),
    }
    colour, metallic, roughness = colours[name]
    material = bpy.data.materials.new(name)
    material.use_nodes = True
    shader = material.node_tree.nodes.get("Principled BSDF")
    shader.inputs["Base Color"].default_value = (*colour, 1)
    shader.inputs["Metallic"].default_value = metallic
    shader.inputs["Roughness"].default_value = roughness
    return material


def add_mesh(bpy, directory, entry, materials):
    path = directory / entry["mesh"]
    if sha(path) != entry["mesh_sha256"]:
        raise ValueError(f"Mesh SHA-256 mismatch for {entry['name']}")
    with gzip.open(path, "rt", encoding="utf-8") as stream:
        data = json.load(stream)
    mesh = bpy.data.meshes.new(entry["name"])
    mesh.from_pydata(data["vertices"], [], data["faces"])
    mesh.update()
    mesh.polygons.foreach_set("use_smooth", [True] * len(mesh.polygons))
    mesh.set_sharp_from_angle(angle=math.radians(30))
    mesh.materials.append(materials[entry["material"]])
    obj = bpy.data.objects.new(entry["label"], mesh)
    bpy.context.scene.collection.objects.link(obj)
    return obj


def render(cache, samples, threads, end_a_sign, slots, view_names):
    import bpy
    from mathutils import Vector

    before = json.loads((cache / "before" / "model.json").read_text())
    views = [view for view in camera_views(before["bounds_mm"], end_a_sign)
             if view_names is None or f"{view[0]}_{view[1]}" in view_names]
    bpy.ops.wm.read_factory_settings(use_empty=True)
    scene = bpy.context.scene
    scene.render.engine = "CYCLES"
    scene.cycles.device = "CPU"
    scene.cycles.samples = samples
    scene.cycles.use_denoising = True
    scene.cycles.adaptive_threshold = .075
    scene.cycles.denoiser = "OPENIMAGEDENOISE"
    scene.render.threads_mode = "FIXED"
    scene.render.threads = threads
    scene.render.resolution_x, scene.render.resolution_y = RESOLUTION
    scene.render.resolution_percentage = 100
    scene.render.film_transparent = True
    scene.render.image_settings.color_mode = "RGBA"
    scene.render.image_settings.file_format = "PNG"
    scene.view_settings.view_transform = "AgX"
    scene.view_settings.exposure = .20
    scene.world = bpy.data.worlds.new("Studio fill")
    scene.world.use_nodes = True
    background = scene.world.node_tree.nodes.get("Background")
    background.inputs[0].default_value = (.64, .71, .80, 1)
    background.inputs[1].default_value = .49
    camera = bpy.data.cameras.new("Fixed orthographic camera")
    camera.type = "ORTHO"
    camera.clip_end = 1800
    cam = bpy.data.objects.new("Camera", camera)
    scene.collection.objects.link(cam)
    scene.camera = cam
    lights = []
    for name, offset, energy, size in (
        ("Key", (-50, 50, 95), 55000, 65),
        ("Fill", (75, 65, 46), 26000, 80),
        ("Rim", (20, -60, 75), 36000, 75),
    ):
        data = bpy.data.lights.new(name, "AREA")
        data.shape = "DISK"
        data.energy, data.size = energy, size
        lamp = bpy.data.objects.new(name, data)
        scene.collection.objects.link(lamp)
        lights.append((lamp, Vector(offset)))
    for slot in slots:
        records = []
        directory = cache / slot
        source = json.loads((directory / "model.json").read_text())
        for entry in source["objects"]:
            entry["material"] = material_tag(entry.get("material_basis", f"{entry['name']} {entry['label']}"))
        materials = {name: add_material(bpy, name) for name in sorted({entry["material"] for entry in source["objects"]})}
        geometry = [add_mesh(bpy, directory, entry, materials) for entry in source["objects"]]
        for end, angle, target, direction, vertical_field in views:
            target = Vector(target)
            cam.location = target + Vector(direction).normalized() * 320
            cam.rotation_euler = (target - cam.location).to_track_quat("-Z", "Y").to_euler()
            camera.ortho_scale = vertical_field * RESOLUTION[0] / RESOLUTION[1]
            for lamp, offset in lights:
                lamp.location = target + cam.rotation_euler.to_matrix() @ offset
                lamp.rotation_euler = (target - lamp.location).to_track_quat("-Z", "Y").to_euler()
            path = directory / f"{end}_{angle}.png"
            scene.render.filepath = str(path)
            bpy.ops.render.render(write_still=True)
            records.append({"slot": slot, "source_sha256": source["sha256"], "end": end.upper(),
                            "view": angle, "camera_target_mm": list(target), "camera_direction": list(direction),
                            "vertical_field_mm": vertical_field, "raw_sha256": sha(path)})
        for obj in geometry:
            bpy.data.objects.remove(obj, do_unlink=True)
        write_json(directory / "render.json", {"blender_version": bpy.app.version_string, "samples": samples,
                                               "end_a_sign_x": end_a_sign, "views": records})


def finish(cache, output, before_label, after_label, title, end_labels):
    from PIL import Image, ImageDraw, ImageFont

    before_render = json.loads((cache / "before" / "render.json").read_text())
    after_render = json.loads((cache / "after" / "render.json").read_text())
    camera_fields = ("end", "view", "camera_target_mm", "camera_direction", "vertical_field_mm")
    for before_view, after_view in zip(before_render["views"], after_render["views"], strict=True):
        if any(before_view[key] != after_view[key] for key in camera_fields):
            raise RuntimeError("Before and after cameras do not match")
    settings_fields = ("blender_version", "samples", "end_a_sign_x")
    if any(before_render[key] != after_render[key] for key in settings_fields):
        raise RuntimeError("Before and after rendering settings do not match")
    render_meta = {key: before_render[key] for key in settings_fields}
    render_meta["views"] = before_render["views"] + after_render["views"]
    models = {slot: json.loads((cache / slot / "model.json").read_text()) for slot in SLOTS}
    output.mkdir(parents=True, exist_ok=True)
    width, height = RESOLUTION
    margin, gutter, header, band = 45, 30, 169, 52
    sheet_size = (width * 2 + 2 * margin + gutter, height * 2 + header + band + 98)
    fonts = Path("/usr/share/fonts/truetype/dejavu")
    bold, regular = fonts / "DejaVuSans-Bold.ttf", fonts / "DejaVuSans.ttf"

    def font(size, weight=regular):
        return ImageFont.truetype(str(weight), size) if weight.is_file() else ImageFont.load_default(size=size)

    ink = (22, 36, 51)
    muted_ink = (65, 83, 101)
    frame = (223, 229, 235)
    panels = (235, 239, 243)
    output_files = []
    for end in "ab":
        sheet = Image.new("RGB", sheet_size, (247, 249, 251))
        draw = ImageDraw.Draw(sheet)
        end_sign = render_meta['end_a_sign_x'] * (1 if end == "a" else -1)
        sign_label = "+X" if end_sign > 0 else "−X"
        draw.text((margin, 29), f"{title}  /  End {end.upper()}", font=font(42, bold), fill=ink)
        end_label = end_labels[end]
        draw.text((margin, 89), f"OO 1:76.2   •   {end_label}{sign_label} facing   •   Matched orthographic projection",
                  font=font(22), fill=muted_ink)
        for x, label in ((margin, before_label), (margin + width + gutter, after_label)):
            draw.text((x, header - 37), label, font=font(25, bold), fill=ink)
        for row, angle in enumerate(("frontal", "oblique")):
            y = header + row * (height + band)
            for col, slot in enumerate(SLOTS):
                x = margin + col * (width + gutter)
                raw = cache / slot / f"{end}_{angle}.png"
                record = next(record for record in render_meta["views"] if
                              (record["slot"], record["end"], record["view"]) == (slot, end.upper(), angle))
                if sha(raw) != record["raw_sha256"] or models[slot]["sha256"] != record["source_sha256"]:
                    raise RuntimeError(f"Stale view {raw}")
                with Image.open(raw) as image:
                    tile = image.convert("RGBA")
                    coverage = tile.getchannel("A").getbbox()
                    if tile.size != RESOLUTION or coverage is None:
                        raise RuntimeError(f"Bad geometry render {raw}")
                    if angle == "frontal" and min(coverage[:2] + (width - coverage[2], height - coverage[3])) < 2:
                        raise RuntimeError(f"Square-front silhouette clipped in {raw}")
                    fill = Image.new("RGB", tile.size, panels)
                    fill.paste(tile, (0, 0), tile)
                    sheet.paste(fill, (x, y))
                draw.rectangle((x, y, x + width - 1, y + height - 1), outline=frame, width=2)
            label = "Square-front view" if angle == "frontal" else "Three-quarter view"
            draw.text((margin, y + height + 9), label, font=font(21), fill=muted_ink)
        draw.text((margin, sheet.height - 44), "Same camera and lighting within each pair. Neutral materials highlight shape and fittings.",
                  font=font(20), fill=muted_ink)
        path = output / f"comparison_end_{end}.png"
        sheet.save(path, optimize=True)
        output_files.append({"name": path.name, "sha256": sha(path)})
    summary = {slot: {key: model[key] for key in ("name", "sha256", "freecad_version", "occt_version",
                                                 "bounds_mm", "fitted_group")}
               for slot, model in models.items()}
    write_json(output / "comparison_render_record.json", {"source_models": summary,
               "render": render_meta, "output": output_files, "linear_deflection_mm": MESH_DEFLECTION,
               "angular_deflection_degrees": MESH_ANGLE, "resolution_per_view_px": RESOLUTION,
               "geometry": "Saved visible FreeCAD shapes, tessellated for display; no model edits."})


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    commands = parser.add_subparsers(dest="phase", required=True)
    extract_parser = commands.add_parser("extract")
    extract_parser.add_argument("model", type=Path)
    extract_parser.add_argument("slot", choices=SLOTS)
    extract_parser.add_argument("--group", help="Internal FreeCAD name of the fitted assembly group")
    render_parser = commands.add_parser("render")
    render_parser.add_argument("--end-a-sign", type=int, choices=(-1, 1), default=1)
    render_parser.add_argument("--samples", type=int, default=10)
    render_parser.add_argument("--threads", type=int, default=6)
    render_parser.add_argument("--slot", choices=("all", *SLOTS), default="all")
    render_parser.add_argument("--view", action="append",
                               choices=tuple(f"{end}_{angle}" for end in "ab" for angle in ("frontal", "oblique")))
    finish_parser = commands.add_parser("finish")
    finish_parser.add_argument("output", type=Path)
    finish_parser.add_argument("--title", default="97302 Super Slug")
    finish_parser.add_argument("--before-label", default="R11 · Before")
    finish_parser.add_argument("--after-label", default="R12 · After")
    finish_parser.add_argument("--end-a-label", default="Prototype No. 2")
    finish_parser.add_argument("--end-b-label", default="Prototype No. 1")
    for sub in (extract_parser, render_parser, finish_parser):
        sub.add_argument("--cache", type=Path, required=True)
    arguments = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else sys.argv[1:]
    args = parser.parse_args(arguments)
    cache = args.cache.resolve()
    cache.mkdir(parents=True, exist_ok=True)
    if args.phase == "extract":
        extract(args.model.resolve(), args.slot, cache, args.group)
    elif args.phase == "render":
        slots = SLOTS if args.slot == "all" else (args.slot,)
        render(cache, args.samples, args.threads, args.end_a_sign, slots, args.view)
    else:
        labels = {end: f"{label}   •   " if label else "" for end, label in
                  (("a", args.end_a_label), ("b", args.end_b_label))}
        finish(cache, args.output.resolve(), args.before_label, args.after_label, args.title, labels)


if __name__ == "__main__":
    main()
