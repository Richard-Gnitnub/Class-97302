#!/usr/bin/env python3
"""Verify the R13 workshop deliverables against their native sources and release specification."""
import argparse
from collections import Counter
import csv
import hashlib
import io
import json
import math
from pathlib import Path
import re
import struct
import xml.etree.ElementTree as ET
from zipfile import BadZipFile, ZipFile
import zlib

CORE = "{http://schemas.microsoft.com/3dmanufacturing/core/2015/02}"
PRODUCTION = "{http://schemas.microsoft.com/3dmanufacturing/production/2015/06}"
ASSEMBLY = "Class97302_Native_Modular_R13.FCStd"
MODEL = "3D/3dmodel.model"
IDENTITY = [1, 0, 0, 0, 1, 0, 0, 0, 1]
STL_TRIANGLE = struct.Struct("<12fH")


class VerificationError(ValueError):
    pass


def require(condition, message):
    if not condition:
        raise VerificationError(message)


def digest(path):
    with path.open("rb") as source:
        return hashlib.file_digest(source, "sha256").hexdigest()


def json_file(path):
    return json.loads(path.read_text(encoding="utf-8"))


def unique_index(rows, key):
    index = {row[key]: row for row in rows}
    require(len(index) == len(rows), f"Duplicate {key} in records")
    return index


def match_keys(expected, actual, label):
    missing = sorted(set(expected) - set(actual))
    extra = sorted(set(actual) - set(expected))
    require(not missing and not extra, f"{label}: missing {missing}; unexpected {extra}")


def stl_facets(data, name):
    require(len(data) >= 84, f"{name}: incomplete binary STL header")
    count, = struct.unpack_from("<I", data, 80)
    require(count > 0 and len(data) == 84 + count * STL_TRIANGLE.size,
            f"{name}: invalid binary STL facet count or length")
    return count


def stl_triangles(data):
    return [(row[3:6], row[6:9], row[9:12])
            for row in STL_TRIANGLE.iter_unpack(memoryview(data)[84:])]


def native_objects(source):
    with ZipFile(source / ASSEMBLY) as document:
        model = ET.fromstring(document.read("Document.xml"))
    return {obj.attrib["name"]: obj for obj in model.find("ObjectData")}


def native_links(objects, name, property_name):
    return [node.attrib["value"] for node in objects[name].findall(
        f"Properties/Property[@name='{property_name}']/LinkList/Link"
    )]


def export_routes(objects, contract):
    installed = set(native_links(objects, "AssembledParts", "Group"))
    wire = set(contract["brass_wire_references"])
    compounds = set(contract["assembled_compounds"])
    require(wire | compounds <= installed, "Native assembly lacks a wire reference or face compound")
    parts = installed - wire - compounds
    for name in sorted(compounds):
        children = set(native_links(objects, name, "Links"))
        require(children and not parts & children, f"{name}: face child links missing or duplicated")
        parts.update(children)
    trials = set(native_links(objects, "FitTrialSamples", "Group"))
    exclusions = set(contract["historical_sample_exclusions"])
    require(exclusions <= trials, "The historical sample exclusions differ from the native group")
    structural = ("Chassis", "Motor_Tray", "Pivot_Bridge", "Bearing_Keeper",
                  "Coupler_Arm", "Bogie_", "Pivot_Bolster", "Key_")
    routes = {}
    for part in sorted(parts):
        folder = "FDM_structural" if any(stem in part for stem in structural) else "Resin_visible"
        routes[f"{folder}/{part}.stl"] = (part, "direct fitted part")
    for part in sorted(trials - exclusions):
        routes[f"Fit_mechanism/{part}.stl"] = (part, "native trial sample")
    for name, source in contract["derived_exports"].items():
        refs = source.split(" + ")
        if all(ref in objects for ref in refs):
            route = "PET shape reference" if name.startswith("PET_templates/") else "native crop or registered coupon"
        else:
            require(source in {"R13 locator section", "Candidate flat calibration dimensions"},
                    f"{name}: missing native source {refs}")
            route = "dimensioned calibration specimen"
        require(name not in routes, f"{name}: duplicate manufacturing route")
        routes[name] = (source, route)
    return routes


def export_inventory(source, manufacture, contract, source_sha):
    routes = export_routes(native_objects(source), contract)
    counts = dict(sorted(Counter(Path(name).parts[0] for name in routes).items()))
    release = json_file(source / "Verification/R13_Release_Decision.json")
    require(release["master_sha256"] == source_sha, "Release decision refers to a different native master")
    require(counts == contract["counts"] == release["manufacturing_STLs_by_group"],
            f"Manufacturing counts differ from the R13 specification: {counts}")
    actual_files = {path.relative_to(manufacture).as_posix() for path in manufacture.rglob("*.stl")}
    match_keys(routes, actual_files, "STL paths")
    record = json_file(manufacture / "Meshes_all.json")
    require(record["source_file"] == ASSEMBLY and record["source_sha256"] == source_sha
            and record["units"] == "mm" and not record["errors"],
            "STL inspection has a different source, units, or export errors")
    rows = unique_index(record["files"], "file")
    match_keys(routes, rows, "STL mesh inspection")
    with (manufacture / "Parts_and_fit_trials.csv").open(newline="", encoding="utf-8") as index_file:
        parts_index = unique_index(list(csv.DictReader(index_file)), "STL")
    match_keys(routes, parts_index, "Workshop parts index")
    kernel = unique_index(json_file(manufacture / "End_and_trial_mesh_intersections.json"), "stl")
    match_keys([Path(name).name for name in routes], kernel, "Archived mesh intersection readback")
    parts = []
    for name, (native, route) in sorted(routes.items()):
        mesh = rows[name]
        index = parts_index[name]
        inspection = kernel[Path(name).name]
        data = (manufacture / name).read_bytes()
        sha = hashlib.sha256(data).hexdigest()
        facets = stl_facets(data, name)
        require(native == mesh["source"] == index["Native source or construction"],
                f"{name}: unexpected native source or construction")
        require(Path(name).parts[0] == mesh["folder"], f"{name}: mesh record uses the wrong route")
        require(sha == mesh["sha256"] == index["SHA256"] == inspection["sha256"],
                f"{name}: STL hash differs from recorded readback")
        require(facets == mesh["facets"] == int(index["Facets"]) == inspection["facets"],
                f"{name}: facet count differs from recorded readback")
        require(mesh["result"] == inspection["result"] == "PASS" and inspection["confirmed"] == []
                and mesh["closed"] and not mesh["nonmanifold"]
                and not mesh["inconsistent_winding"] and mesh["components"] == 1
                and mesh["volume_mm3"] > 0, f"{name}: archived inspection found an invalid mesh")
        parts.append({"file": name, "source": native, "route": route, "facets": facets, "sha256": sha})
    return {"counts": counts, "exports": parts, "brass_wire_references": contract["brass_wire_references"]}


def cross(a, b):
    return (a[1] * b[2] - a[2] * b[1], a[2] * b[0] - a[0] * b[2], a[0] * b[1] - a[1] * b[0])


def dot(a, b):
    return sum(x * y for x, y in zip(a, b))


def ray_hits(triangles, origin, direction):
    """Find the forward distance to each STL triangle intersected by a ray."""
    hits = []
    for corner, second, third in triangles:
        edge_a = tuple(b - a for a, b in zip(corner, second))
        edge_b = tuple(c - a for a, c in zip(corner, third))
        normal_a = cross(direction, edge_b)
        determinant = dot(edge_a, normal_a)
        if abs(determinant) < 1e-12:
            continue
        start = tuple(o - a for a, o in zip(corner, origin))
        u = dot(start, normal_a) / determinant
        normal_b = cross(start, edge_a)
        v = dot(direction, normal_b) / determinant
        distance = dot(edge_b, normal_b) / determinant
        if u >= -1e-9 and v >= -1e-9 and u + v <= 1 + 1e-9 and distance > 1e-8:
            hits.append(distance)
    return hits


def assert_close(actual, expected, tolerance, label):
    require(math.isclose(actual, expected, abs_tol=tolerance, rel_tol=0),
            f"{label}: {actual:.8g} differs from {expected:.8g} by more than {tolerance:g}")


def bridge_meshes(manufacture, contract):
    spec = contract["bridge"]
    allowance = spec["mesh_readback_allowance_mm"]
    rows = unique_index(json_file(manufacture / "Meshes_all.json")["files"], "file")
    x = spec["axis_x_mm"]
    y = spec["axis_y_mm"]
    jobs = {
        "FDM_structural/Chassis_A_Final.stl": [(x, -y), (x, y)],
        "FDM_structural/Chassis_B_Final.stl": [(-x, -y), (-x, y)],
        "FDM_structural/R11RevisedPivot_Bridge_A.stl": [(x, -y), (x, y)],
        "FDM_structural/R11RevisedPivot_Bridge_B.stl": [(-x, -y), (-x, y)],
        "Fit_mechanism/R13_Mount_A_Right_Chassis.stl": [(x, y)],
        "Fit_mechanism/R13_Mount_A_Right_Bridge.stl": [(x, y)],
    }
    evidence = []
    for name, centres in jobs.items():
        mesh = stl_triangles((manufacture / name).read_bytes())
        row = rows[name]
        require(row["rotation"] is None, f"{name}: section measurement needs an unrotated STL")
        tx, ty, tz = row["translation_mm"]
        chassis = "Chassis" in name
        for cx, cy in centres:
            floor = row["native_bounds_xyz_mm"][2] + tz - 0.1
            for dx, dy in [(0, 0), (1, 0), (-1, 0), (0, 1), (0, -1)]:
                require(not ray_hits(mesh, (cx + tx + dx, cy + ty + dy, floor), (0, 0, 1)),
                        f"{name}: export obstructs the sampled M2 screw path at ({cx}, {cy})")
            result = {"file": name, "source": row["source"], "section_axis_xy_mm": [cx, cy],
                      "sampled_m2_screw_path_open": True}

            def section_distances(origin, angle):
                a = math.radians(angle)
                direction = (math.cos(a), math.sin(a), 0)
                forward = ray_hits(mesh, origin, direction)
                backward = ray_hits(mesh, origin, tuple(-v for v in direction))
                require(forward and backward, f"{name}: missing section walls at ({cx}, {cy})")
                return min(forward), min(backward)

            if chassis:
                underside = spec["nut_boss_underside_z_mm"]
                origin = (cx + tx, cy + ty, underside + 0.8 + tz)
                flats = []
                for angle in (30, 90, 150):
                    width = sum(section_distances(origin, angle))
                    assert_close(width, spec["nut_trap_across_flats_mm"], allowance,
                                 f"{name}: nut trap across flats at ({cx}, {cy})")
                    flats.append(width)
                depth_ray = (cx + tx, cy + ty + 1.7, underside + tz - 0.1)
                roof = ray_hits(mesh, depth_ray, (0, 0, 1))
                require(roof, f"{name}: missing pocket roof at ({cx}, {cy})")
                depth = min(roof) - 0.1
                assert_close(depth, spec["nut_trap_open_working_depth_mm"], allowance,
                             f"{name}: nut trap open depth at ({cx}, {cy})")
                result.update(nut_trap_across_flats_mm=flats, nut_trap_open_depth_mm=depth)
            else:
                origin = (cx + tx, cy + ty, 20.5 + tz)
                diameters = []
                for angle in range(0, 180, 30):
                    radii = section_distances(origin, angle)
                    for radius in radii:
                        assert_close(radius, spec["fixing_diameter_mm"] / 2, allowance,
                                     f"{name}: bore wall radius at ({cx}, {cy})")
                    diameters.append(sum(radii))
                result["bore_diameter_range_mm"] = [min(diameters), max(diameters)]
            evidence.append(result)
    return {"measurements": evidence, "mesh_readback_allowance_mm": allowance}


def pet_templates(source, manufacture, contract):
    folder = manufacture / "PET_templates"
    stem = "Cab_glazing_18_panes"
    names = [f"R12_Finish_Glazing_{end}_{position}" for end in "AB" for position in contract["pane_positions"]]
    objects = native_objects(source)
    native_panes = [name for name in native_links(objects, "FinishReferences", "Group")
                    if name.startswith("R12_Finish_Glazing_")]
    require(Counter(native_panes) == Counter(names), "Native finish references do not contain all 18 panes")
    dims = json_file(folder / "Cab_glazing_outline_dimensions.json")
    require([row["part"] for row in dims] == names, "PET outline dimensions differ from native pane IDs")
    svg = ET.parse(folder / f"{stem}_true_plane_1to1.svg").getroot()
    require((svg.attrib["width"], svg.attrib["height"], svg.attrib["viewBox"]) ==
            ("190mm", "170mm", "0 0 190 170"), "PET SVG user units are not millimetres")
    paths = [node.attrib["d"] for node in svg if node.tag.endswith("}path")]
    require(len(paths) == 19 and paths[-1] == "M 8 155 v 2 m 0 -1 h 30 m 0 -1 v 2",
            "PET SVG requires 18 outlines and a 30 mm scale line")
    for row, path in zip(dims, paths[:-1]):
        name = row["part"]
        require(path.startswith("M ") and path.endswith(" Z"), f"{name}: unclosed PET outline")
        points = [tuple(map(float, point.split())) for point in path[2:-2].split(" L ")]
        xs, ys = zip(*points)
        assert_close(max(xs) - min(xs), row["plane_width_mm"], 0.00011, f"{name}: SVG width")
        assert_close(max(ys) - min(ys), row["plane_height_mm"], 0.00011, f"{name}: SVG height")
        assert_close(row["thickness_mm"], 0.25, 0.003, f"{name}: documented PET thickness")

    # The released Cairo PDF stores a Flate-compressed page with vector content.
    pdf = (folder / f"{stem}_A4_1to1.pdf").read_bytes()
    streams = []
    for item in re.finditer(rb"stream\r?\n(.*?)\r?\nendstream", pdf, re.DOTALL):
        try:
            streams.append(zlib.decompress(item.group(1)))
        except zlib.error:
            continue
    pages = [stream for stream in streams if b"30.00 mm scale check" in stream]
    require(len(pages) == 1, "PET PDF: missing vector page or scale label")
    page = pages[0]
    require(len(re.findall(rb"\bh\s+[\d.]+ [\d.]+ m S Q", page)) == 18,
            "PET PDF: incomplete closed vector outlines")
    scale_lines = [(float(x2) - float(x1)) * 25.4 / 72
                   for x1, _, x2 in re.findall(rb"([\d.]+) ([\d.]+) m ([\d.]+) \2 l\b", page)]
    matching_lines = [line for line in scale_lines if abs(line - 30) <= 0.001]
    require(len(matching_lines) == 1, "PET PDF: missing or duplicated 30 mm vector scale line")
    scale_mm = matching_lines[0]
    return {"pane_ids": names, "sheet_thickness_mm": 0.25, "svg_scale_line_mm": 30,
            "pdf_scale_line_mm": scale_mm}


def metadata(element, key):
    entry = element.find(f"metadata[@key='{key}']")
    require(entry is not None, f"3MF metadata is missing {key}")
    return entry.attrib["value"]


def transform(element):
    values = list(map(float, element.attrib["transform"].split()))
    require(len(values) == 12 and all(math.isfinite(v) for v in values),
            "3MF contains an invalid placement transform")
    return values


def check_mesh(package, resources, item, source_triangles):
    object_id = item.attrib["objectid"]
    obj = resources[object_id]
    components = obj.findall(f"{CORE}components/{CORE}component")
    require(len(components) == 1, f"3MF build object {object_id}: expected one component")
    component, = components
    require(transform(component) == IDENTITY + [0, 0, 0],
            f"3MF build object {object_id}: unexpected component transform")
    component_file = component.attrib[PRODUCTION + "path"].lstrip("/")
    component_id = component.attrib["objectid"]
    document = ET.fromstring(package.read(component_file))
    mesh = document.find(f"{CORE}resources/{CORE}object[@id='{component_id}']/{CORE}mesh")
    require(mesh is not None, f"3MF build object {object_id}: missing referenced mesh")
    vertices = [tuple(float(node.attrib[a]) for a in "xyz") for node in mesh.find(CORE + "vertices")]
    require(vertices and all(math.isfinite(value) for point in vertices for value in point),
            f"3MF build object {object_id}: non-finite or missing mesh vertices")
    faces = [tuple(int(node.attrib[f"v{i}"]) for i in (1, 2, 3)) for node in mesh.find(CORE + "triangles")]
    require(len(faces) == len(source_triangles), f"3MF build object {object_id}: source facet count changed")
    require(all(0 <= index < len(vertices) for facet in faces for index in facet),
            f"3MF build object {object_id}: invalid mesh indices")
    placement = transform(item)
    require(placement[:9] == IDENTITY, f"3MF build object {object_id}: source orientation changed")
    tx, ty, tz = placement[9:]
    # The released exporter preserves ordered facets. Bambu recentres Z and emits decimal floats.
    max_delta = 0.0
    for indices, source_facet in zip(faces, source_triangles):
        for index, (sx, sy, sz) in zip(indices, source_facet):
            x, y, z = vertices[index]
            max_delta = max(max_delta, abs(x - sx), abs(y - sy), abs(z + tz - sz))
    require(max_delta <= 0.00001, f"3MF build object {object_id}: mesh differs from its STL by {max_delta} mm")
    xs, ys, zs = zip(*vertices)
    box = [min(xs) + tx, min(ys) + ty, max(xs) + tx, max(ys) + ty]
    require(0 < box[0] < box[2] < 256 and 0 < box[1] < box[3] < 256
            and abs(min(zs) + tz) <= 0.00001 and max(zs) + tz <= 250,
            f"3MF build object {object_id}: mesh is outside the documented X1C bed or not seated")
    return {"facets": len(faces), "max_stl_vertex_delta_mm": max_delta, "placed_xy_mm": box,
            "centre_xy_mm": [tx, ty]}


def check_plate(package, filename, manufacture, bambu):
    spec = bambu["plates"][filename]
    expected = {Path(path).stem: (path, position) for path, position in spec["items"].items()}
    model = ET.fromstring(package.read(MODEL))
    require(model.attrib["unit"] == "millimeter", f"{filename}: model units differ")
    application = model.find(f"{CORE}metadata[@name='Application']")
    version = ".".join(f"{int(part):02d}" for part in bambu["version"].split("."))
    require(application is not None and application.text == f"BambuStudio-{version}",
            f"{filename}: Bambu Studio version differs from specified toolchain")
    resources = {node.attrib["id"]: node for node in model.findall(f"{CORE}resources/{CORE}object")}
    config = ET.fromstring(package.read("Metadata/model_settings.config"))
    config_objects = {node.attrib["id"]: node for node in config.findall("object")}
    build = model.findall(f"{CORE}build/{CORE}item")
    printable = [item for item in build if item.get("printable", "1") == "1"]
    names = [metadata(config_objects[item.attrib["objectid"]], "name") for item in printable]
    match_keys(expected, names, f"{filename} printable build items")
    require(Counter(names) == Counter(expected.keys()) and len(printable) == len(build),
            f"{filename}: duplicated or disabled build item")

    instances = Counter(metadata(instance, "object_id") for instance in config.findall("plate/model_instance"))
    require(instances == Counter(item.attrib["objectid"] for item in printable),
            f"{filename}: Bambu plate assignments differ from printable build items")
    settings = json.loads(package.read("Metadata/project_settings.config"))
    wanted = dict(bambu["settings"], enable_support=spec["supports"])
    if spec["supports"] == "1":
        wanted.update(support_on_build_plate_only="1", support_style="snug")
    for key, value in wanted.items():
        require(settings[key] == value, f"{filename}: unexpected project setting {key}")
    evidence = []
    for item, name in zip(printable, names):
        relative, centre = expected[name]
        result = check_mesh(package, resources, item, stl_triangles((manufacture / relative).read_bytes()))
        require(result["centre_xy_mm"] == centre, f"{filename}: {name} is at the wrong bed datum")
        a, b, c, d = result["placed_xy_mm"]
        for previous in evidence:
            x0, y0, x1, y1 = previous["placed_xy_mm"]
            require(c + 1 < x0 or a - 1 > x1 or d + 1 < y0 or b - 1 > y1,
                    f"{filename}: {name} overlaps or is within 1 mm of {previous['stl']}")
        evidence.append({"stl": relative, **result})
    return {"file": filename, "items": evidence, "settings": wanted}


def plates(manufacture, contract):
    bambu = contract["bambu"]
    expected = bambu["plates"]
    folder = manufacture / "X1C"
    match_keys(expected, [path.name for path in folder.glob("*.3mf")], "X1C 3MF files")
    evidence = []
    for filename in expected:
        with ZipFile(folder / filename) as package:
            evidence.append(check_plate(package, filename, manufacture, bambu))
    return {"plates": evidence}


def slice_evidence(manufacture, contract):
    bambu = contract["bambu"]
    folder = manufacture / "X1C"
    rows = unique_index(json_file(folder / "X1C_plate_readback.json"), "file")
    match_keys(bambu["plates"], rows, "Archived Bambu slice readback")
    for filename, row in rows.items():
        require(row["sha256"] == digest(folder / filename),
                f"{filename}: archived slice refers to different 3MF bytes")
        require(row["BambuStudio"] == bambu["version"] and row["slicer_return_code"] == 0
                and not row["slicer_warning"] and not row["slicer_error_lines"]
                and row["extrusion_gcode_bytes"] > 0 and len(row["gcode_sha256"]) == 64,
                f"{filename}: archived slice lacks clean G-code evidence")
        require(row["physical_print"] == "NOT RUN", f"{filename}: historical physical status changed")
    return {"evidence_type": "archived slicer readback for the exact 3MF bytes",
            "fresh_slice": "NOT RUN", "physical_print": "NOT RUN",
            "records": list(rows.values())}


def plate_omission(manufacture, contract):
    filename = "R13_X1C_02_Bogie_carrier_and_keeper.3mf"
    omitted = "R11_Bogie_A_Bearing_Keeper"
    modified = io.BytesIO()
    with ZipFile(manufacture / "X1C" / filename) as original, ZipFile(modified, "w") as copy:
        settings = ET.fromstring(original.read("Metadata/model_settings.config"))
        ids = [node.attrib["id"] for node in settings.findall("object") if metadata(node, "name") == omitted]
        require(len(ids) == 1, "Defect fixture cannot identify the keeper build object")
        model = ET.fromstring(original.read(MODEL))
        build = model.find(CORE + "build")
        items = [item for item in build if item.attrib["objectid"] == ids[0]]
        require(len(items) == 1, "Defect fixture requires one installed keeper before removal")
        # Preserve the released namespaces and all non-build bytes.
        item_pattern = rb'<item\s+objectid="' + ids[0].encode() + rb'"[^>]*?/>'
        amended, removed = re.subn(item_pattern, b"", original.read(MODEL))
        require(removed == 1, "Defect fixture must alter exactly one serialised build item")
        for entry in original.infolist():
            data = amended if entry.filename == MODEL else original.read(entry)
            copy.writestr(entry, data)

    with ZipFile(modified) as package:
        try:
            check_plate(package, filename, manufacture, contract["bambu"])
        except VerificationError as error:
            observed = str(error)
            require("printable build items" in observed and omitted in observed,
                    f"Defect was rejected by the wrong condition: {observed}")
            return {"expected_check": "MFG-04", "observed_check_status": "FAIL",
                    "omitted_item": omitted, "observed_failure": observed,
                    "mesh_and_metadata_left_in_package": True}
    raise VerificationError("MFG-04 accepted a plate missing its printable keeper")


def run_check(check_id, fn, *args):
    try:
        return {"id": check_id, "status": "PASS", **fn(*args)}
    except (OSError, ValueError, KeyError, TypeError, IndexError, AttributeError, ET.ParseError, BadZipFile) as error:
        return {"id": check_id, "status": "FAIL", "error": str(error)}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--source", required=True, type=Path)
    parser.add_argument("--contract", required=True, type=Path)
    parser.add_argument("--output", required=True, type=Path)
    args = parser.parse_args()
    source = args.source
    manufacture = source / "Manufacture"
    source_sha = digest(source / ASSEMBLY)
    contract = json_file(args.contract)
    checks = [
        run_check("MFG-01", export_inventory, source, manufacture, contract, source_sha),
        run_check("MFG-02", bridge_meshes, manufacture, contract),
        run_check("MFG-03", pet_templates, source, manufacture, contract),
        run_check("MFG-04", plates, manufacture, contract),
        run_check("MFG-05", slice_evidence, manufacture, contract),
    ]
    defects = [run_check("DEFECT-MFG-01", plate_omission, manufacture, contract)]
    passed = all(item["status"] == "PASS" for item in checks + defects)
    report = {"status": "PASS" if passed else "FAIL", "source_sha256": source_sha,
              "checks": checks, "defects": defects}
    args.output.parent.mkdir(parents=True, exist_ok=True)
    args.output.write_text(json.dumps(report, indent=2) + "\n", encoding="utf-8")
    for item in checks + defects:
        print(item["id"], item["status"], item.get("error", ""))
    return 0 if passed else 1


if __name__ == "__main__":
    raise SystemExit(main())
