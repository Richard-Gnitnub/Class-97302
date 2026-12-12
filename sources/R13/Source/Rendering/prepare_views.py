"""Extract fitted native geometry and verified exploded transforms for 97302 images.

Usage: FreeCAD Python prepare_views.py master.FCStd work_directory
"""

import gzip, hashlib, json, math, sys, shutil
from pathlib import Path
import FreeCAD as App, Part, PartDesign, Sketcher, Spreadsheet, MeshPart
from render_comparison import read_visibility, visible_parts, material_tag


def digest(path):
    with path.open("rb") as f:
        return hashlib.file_digest(f, "sha256").hexdigest()


def bounds(shape):
    b = shape.BoundBox
    return [b.XMin, b.YMin, b.ZMin, b.XMax, b.YMax, b.ZMax]


def box_all(entries):
    return [
        fn(e["bounds_mm"][i] for e in entries)
        for i, fn in enumerate([min] * 3 + [max] * 3)
    ]


model, work = [Path(s).resolve() for s in sys.argv[1:3]]
work.mkdir(parents=True, exist_ok=True)
source = digest(model)
print("Opening", model.name, flush=True)
doc = App.openDocument(str(model))
old_entries = {}
old_hashes = {}
reuse_count = 0
if len(sys.argv) > 3:
    reuse_dir, reuse_file = map(Path, sys.argv[3:5])
    previous = json.loads((reuse_dir / "model.json").read_text())
    index = json.loads(reuse_file.read_text())
    assert index["sha256"] == previous["sha256"]
    old_entries = {row["name"]: row for row in previous["objects"]}
    old_hashes = index["native_brep_sha256"]
drefs = []
objects = list(visible_parts(doc, read_visibility(model), None))
for obj in objects:
    shape = Part.getShape(obj, transform=True)
    if shape.isNull() or not shape.Faces:
        continue
    bbox = bounds(shape)
    link = getattr(obj, "LinkedObject", None)
    labels = f"{obj.Name} {obj.Label}" + (f" {link.Name} {link.Label}" if link else "")
    destination = work / (obj.Name + ".json.gz")
    cleaned = shape.cleaned()
    fingerprint = hashlib.sha256(
        cleaned.exportBrepToString().encode("utf8")
    ).hexdigest()
    old = old_entries.get(obj.Name)
    if old and old_hashes.get(obj.Name) == fingerprint and old["bounds_mm"] == bbox:
        stored = reuse_dir / old["mesh"]
        assert digest(stored) == old["mesh_sha256"]
        shutil.copyfile(stored, destination)
        triangles = old["triangles"]
        reuse_count += 1
    else:
        mesh = MeshPart.meshFromShape(
            Shape=cleaned,
            LinearDeflection=0.025,
            AngularDeflection=math.radians(9),
            Relative=False,
        )
        vertices, faces = mesh.Topology
        if not faces:
            raise ValueError("Empty mesh " + obj.Name)
        with gzip.open(destination, "wt", compresslevel=1, encoding="utf8") as f:
            json.dump(
                {
                    "vertices": [
                        [round(v.x, 6), round(v.y, 6), round(v.z, 6)] for v in vertices
                    ],
                    "faces": faces,
                },
                f,
                separators=(",", ":"),
            )
        triangles = len(faces)
    entry = {
        "name": obj.Name,
        "label": obj.Label,
        "mesh": destination.name,
        "mesh_sha256": digest(destination),
        "bounds_mm": bbox,
        "triangles": triangles,
        "native_brep_sha256": fingerprint,
        "material_basis": labels,
        "material": material_tag(labels),
    }
    drefs.append(entry)
    if len(drefs) % 25 == 0:
        print("Extracted", len(drefs), flush=True)
assert len(drefs) >= 216
components = {r["name"]: r for r in drefs}
expl = []
for link in doc.R13ExplodedAssembly.Group:
    obj = link.LinkedObject
    row = components[obj.Name]
    of = link.LinkPlacement.Base
    delta = [of.x, of.y, of.z]
    assert abs(link.LinkPlacement.Rotation.Angle) < 1e-10
    bb = bounds(link.Shape)
    assert all(
        abs(bb[i] - row["bounds_mm"][i] - delta[i % 3]) < 0.002 for i in range(6)
    ), link.Name
    expl.append({**row, "name": link.Name, "offset_mm": delta, "bounds_mm": bb})
assert len(expl) == len(drefs) and sorted(r["mesh"] for r in expl) == sorted(
    r["mesh"] for r in drefs
)
settings = doc.R13BonnetSettings
pin_bounds = {
    side: bounds(doc.getObject("R13BonnetPinA" + side).Shape)
    for side in ("PlusY", "MinusY")
}
anchors = {}
for side in ("PlusY", "MinusY"):
    box = pin_bounds[side]
    x, y, z = [(box[i] + box[i + 3]) / 2 for i in range(3)]
    tongue_z = doc.getObject("R13BonnetTongue" + side).Shape.BoundBox.ZMin
    anchors["tongue_" + side] = [x, y, tongue_z]
    anchors["pin_" + side] = [x, y, z]
    # The marked point lies on the centreline of the slot at the front bulkhead.
    anchors["socket_" + side] = [95.45, y, z]
fit_dimensions = {
    name: getattr(settings, name).Value
    for name in (
        "TongueWidth",
        "TongueHeight",
        "SocketAllowance",
        "PinStock",
        "PinBore",
    )
}
assert digest(model) == source
for filename, rows in [("model.json", drefs), ("exploded.json", expl)]:
    (work / filename).write_text(
        json.dumps(
            {
                "name": model.name,
                "sha256": source,
                "freecad_version": App.Version(),
                "occt_version": Part.OCC_VERSION,
                "bounds_mm": box_all(rows),
                "fitted_group": None,
                "objects": rows,
                "preview": False,
                "bonnet_fit_mm": fit_dimensions,
                "retention_anchors_mm": anchors,
            },
            indent=2,
        )
    )
App.closeDocument(doc.Name)
print(
    "Complete",
    len(drefs),
    len(expl),
    "identical native meshes reused",
    reuse_count,
    flush=True,
)
