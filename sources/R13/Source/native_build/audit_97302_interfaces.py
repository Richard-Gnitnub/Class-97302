"""Compare saved 97302 cab and nose interfaces using FreeCAD's native kernel.

Run with a FreeCAD Python interpreter. By default the script checks the known
R11 object names. For a revision that splits the cab and nose or renames its
glazing, supply --layout JSON with A/B objects containing cab, nose, and glass
arrays of internal FreeCAD object names. A positional manifest is not required.
"""
import argparse
import hashlib
import json
import math
from pathlib import Path
import FreeCAD as App
import Part

TOLERANCE = 1e-6


def args():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("model", type=Path)
    parser.add_argument("report", type=Path)
    parser.add_argument("--layout", type=Path)
    parser.add_argument("--baseline", type=Path,
                        help="Read an earlier report for comparative overlap volumes.")
    state = parser.add_mutually_exclusive_group()
    state.add_argument("--force-recompute", action="store_true")
    state.add_argument("--saved-state", action="store_true",
                       help="Measure saved historical geometry without recompute.")
    parser.add_argument("--check-wheel-sweep", action="store_true")
    parser.add_argument("--check-fittings", action="store_true",
                        help="Also measure nose/cab metalwork and new separate horns.")
    return parser.parse_args()


def object_shape(doc, name):
    obj = doc.getObject(name)
    if obj is None:
        raise ValueError(f"Missing object {name!r}")
    shape = obj.Shape
    if shape.isNull() or not shape.Vertexes:
        raise ValueError(f"Null or empty shape {name!r}")
    return shape


def metrics(shape):
    if shape.isNull():
        return dict(valid=False, solids=0, faces=0, volume_mm3=0.0, bounds_x_y_z_min_max_mm=[])
    box = shape.optimalBoundingBox(False, False)
    return dict(valid=shape.isValid(), solids=len(shape.Solids),
                faces=len(shape.Faces), volume_mm3=shape.Volume,
                bounds_x_y_z_min_max_mm=[box.XMin, box.XMax, box.YMin,
                                         box.YMax, box.ZMin, box.ZMax])


def check_pair(a, b):
    a_box = a.BoundBox
    b_box = b.BoundBox
    gaps = [max(0, getattr(b_box, axis + "Min") - getattr(a_box, axis + "Max"),
                getattr(a_box, axis + "Min") - getattr(b_box, axis + "Max"))
            for axis in "XYZ"]
    lower_bound = math.hypot(*gaps)
    result = dict(common_volume_mm3=0.0, common_faces=0, common_solids=0,
                  interface="separated")
    if lower_bound > TOLERANCE:
        result["clearance_lower_bound_mm"] = lower_bound
        result["method"] = "disjoint axis-aligned bounding boxes"
        return result
    distance, nearest, _ = a.distToShape(b)
    result["nearest_distance_mm"] = distance
    result["method"] = "native kernel distance and common when touching"
    if nearest:
        result["nearest_point_pair_xyz_mm"] = [list(nearest[0][0]), list(nearest[0][1])]
    if distance <= TOLERANCE:
        overlap = a.common(b)
        result["common_volume_mm3"] = overlap.Volume
        result["common_faces"] = len(overlap.Faces)
        result["common_solids"] = len(overlap.Solids)
        if overlap.Volume > TOLERANCE:
            result["interface"] = "volume overlap"
        else:
            result["interface"] = "contact within kernel tolerance"
    return result


def default_layout(doc):
    finish = doc.getObject("FinishReferences").Group
    assembly = doc.getObject("AssembledParts").Group

    def for_end(end):
        new_cab = f"R12Cab{end}"
        revised = doc.getObject(new_cab) is not None
        glass_prefix = "R12_" if revised else ""
        noses = [obj.Name for obj in assembly
                 if obj.Name in {f"{prefix}{end}{suffix}"
                                 for prefix in ("R12Nose", "R12DonorNose", "R12ExactNose")
                                 for suffix in ("", "Shell")}]
        if revised and len(noses) != 1:
            raise ValueError(f"Could not identify one active R12 nose for end {end}: {noses}")
        stations = dict(body_cab=[64.70, 64.90], cab_nose=[])
        if revised:
            cab_box = object_shape(doc, new_cab).optimalBoundingBox(False, False)
            nose_box = object_shape(doc, noses[0]).optimalBoundingBox(False, False)
            x_a = cab_box.XMax if end == "A" else -cab_box.XMin
            x_b = nose_box.XMin if end == "A" else -nose_box.XMax
            stations["cab_nose"] = [round(x_a, 2), round(x_b, 2)]
        return dict(
            cab=[new_cab if revised else f"R10Cab{end}WithWheelRelief"],
            nose=noses,
            glass=[obj.Name for obj in finish
                   if obj.Name.startswith(f"{glass_prefix}Finish_Glazing_{end}_")],
            stations=stations,
        )
    return {end: for_end(end) for end in ("A", "B")}


def neighbours(doc, end):
    if end == "A":
        keys = ["Key_1__1", "Key_1_1"]
        beam = "BufferBeam_A_Complete"
    else:
        keys = ["Key__1__1", "Key__1_1"]
        beam = "BufferBeam_B"
    alternatives = {f"R12Beam{end}", f"R12DonorBonnetBeam{end}"}
    beam = next((obj.Name for obj in doc.AssembledParts.Group if obj.Name in alternatives), beam)
    return [
        "BodyFinishedNativeDetails", "RoofFinishedNativeDetails",
        f"Cab_{end}_Interior", f"Chassis_{end}_Final", *keys, beam,
        f"R08BeamDetail{end}", f"R11_Bogie_{end}_Carrier",
        f"R11_Bogie_{end}_Pivot_Bolster",
        *(f"Nose_Grille_{end}_{position}" for position in ["L1", "L2", "R1", "R2"])
    ]



def fittings(doc, end):
    names = [f"Finish_DoorRail_{end}_{side}_{edge}"
             for side in ("MinusY", "PlusY") for edge in ("Front", "Rear")]
    for category, historic_prefix in (("NoseRail", "Finish_NoseRail"),
                                      ("LampIron", "R08_LampIron")):
        for side in ("MinusY", "PlusY"):
            replacement = f"R12Finish{category}{end}{side}"
            names.append(replacement if doc.getObject(replacement) is not None
                         else f"{historic_prefix}_{end}_{side}")
    names.extend(wipers(doc, end))
    names.extend(f"R12Horn{end}{side}" for side in ("L", "R"))
    return [name for name in names if doc.getObject(name) is not None]


def wipers(doc, end):
    names = [f"R12Wiper{end}{side}" for side in ("MinusY", "PlusY")]
    if all(doc.getObject(name) is not None for name in names):
        return names
    return [f"Finish_Wiper_{end}_{side}" for side in ("MinusY", "PlusY")]


def section_shape(shape, station):
    plane = Part.Plane(App.Vector(station, 0, 0), App.Vector(1, 0, 0)).toShape(
        -80, 80, -80, 80
    )
    return shape.section(plane)


def section_profile(shape, station):
    section = section_shape(shape, station)
    if not section.Edges:
        return {"x_mm": station, "edges": 0}
    box = section.optimalBoundingBox(False, False)
    return {
        "x_mm": station,
        "edges": len(section.Edges),
        "curve_length_mm": section.Length,
        "bounds_y_z_min_max_mm": [box.YMin, box.YMax, box.ZMin, box.ZMax],
    }



def profile_samples(cab, nose, cab_x, nose_x):
    """Compare corresponding sampled exterior points and outward normals."""
    cab_section = section_shape(cab, cab_x)
    nose_section = section_shape(nose, nose_x)
    v = App.Vector

    def outer(section, station, direction, ordinate):
        if direction == "Z":
            start, finish = v(station, ordinate, 0), v(station, ordinate, 65)
            axis, sign = "z", 1
        else:
            start, finish = v(station, -32, ordinate), v(station, 32, ordinate)
            axis, sign = "y", 1 if direction == "+Y" else -1
        intersections = section.section(Part.makeLine(start, finish))
        if not intersections.Vertexes:
            return None
        return max((vertex.Point for vertex in intersections.Vertexes),
                   key=lambda point: sign * getattr(point, axis))

    def outward(shape, point):
        vertex = Part.Vertex(point)
        distance, _, supports = shape.distToShape(vertex)
        if distance > 1e-5:
            return None
        for support in supports:
            if support[0] == "Face":
                return shape.Faces[support[1]].normalAt(*support[2])
        return None

    samples = []
    for direction, ordinates in (
        ("Z", (-14, -11, -8, -4, 0, 4, 8, 11, 14)),
        ("+Y", (14, 16, 20, 25, 30, 35, 38, 40)),
        ("-Y", (14, 16, 20, 25, 30, 35, 38, 40)),
    ):
        for ordinate in ordinates:
            a, b = outer(cab_section, cab_x, direction, ordinate), outer(
                nose_section, nose_x, direction, ordinate
            )
            row = {"outward_axis": direction, "fixed_orthogonal_ordinate_mm": ordinate,
                   "cab_point_xyz_mm": list(a) if a is not None else None,
                   "nose_point_xyz_mm": list(b) if b is not None else None}
            if a is not None and b is not None:
                axis_normal = {"Z": v(0, 0, 1), "+Y": v(0, 1, 0),
                               "-Y": v(0, -1, 0)}[direction]
                row["nose_outward_step_mm"] = (b - a).dot(axis_normal)
                n_a, n_b = outward(cab, a), outward(nose, b)
                if n_a is not None and n_b is not None:
                    row["normal_angle_deg"] = math.degrees(
                        math.acos(max(-1., min(1., n_a.dot(n_b))))
                    )
            samples.append(row)
    steps = [row for row in samples if "nose_outward_step_mm" in row]
    normals = [row for row in samples if "normal_angle_deg" in row]
    return {
        "method": ("Ray intersections find lateral/vertical exterior limits, 0.01 mm "
                   "inside either side of the seam. The radial step omits the axial gap. "
                   "Angles compare native face normals at corresponding sampled ordinates."),
        "samples": samples,
        "min_absolute_step_mm": min((abs(row["nose_outward_step_mm"]) for row in steps), default=None),
        "max_absolute_step_mm": max((abs(row["nose_outward_step_mm"]) for row in steps), default=None),
        "max_normal_angle_deg": max((row["normal_angle_deg"] for row in normals), default=None),
    }



def seam_profiles(doc, layout, end):
    """Section 10 µm behind both assigned joining planes.

    The longitudinal part envelope can extend across a seam where locating
    keys or inserts are intended to bridge it, so retain these local sections
    separately from the global nearest distance and intersection test.
    """
    result = {}
    sign = 1 if end == "A" else -1
    stations = layout.get("stations", {})
    for label, inner_names, outer_names in (
        ("body_cab", ["BodyFinishedNativeDetails", "RoofFinishedNativeDetails"], layout["cab"]),
        ("cab_nose", layout["cab"], layout["nose"]),
    ):
        pair = stations.get(label, [])
        if len(pair) != 2:
            continue
        x_in, x_out = pair
        inner_section = sign * (x_in - .01)
        outer_section = sign * (x_out + .01)
        result[label] = {
            "declared_planes_abs_x_mm": pair,
            "declared_axial_gap_mm": x_out - x_in,
            "inside_section_offset_mm": .01,
            "inner": {name: section_profile(object_shape(doc, name), inner_section)
                       for name in inner_names},
            "outer": {name: section_profile(object_shape(doc, name), outer_section)
                       for name in outer_names},
        }
        if label == "cab_nose" and len(inner_names) == len(outer_names) == 1:
            result[label]["registered_profile_samples"] = profile_samples(
                object_shape(doc, inner_names[0]), object_shape(doc, outer_names[0]),
                inner_section, outer_section,
            )
    return result



def overlap_delta(results, baseline):
    """Sum cab/nose common volumes with each retained fitted neighbour."""
    comparison = {"baseline_model": baseline["model"],
                  "baseline_sha256": baseline["model_sha256"], "ends": {}}
    for end, end_result in results["ends"].items():
        baseline_rows = {row["objects"][1]: row for row in
                         baseline["ends"][end]["named_interfaces"]}
        changes = []
        for neighbour, before in baseline_rows.items():
            aliases = [neighbour]
            if neighbour in ("BufferBeam_A_Complete", "BufferBeam_B"):
                aliases.extend((f"R12Beam{end}", f"R12DonorBonnetBeam{end}"))
            matches = [row for row in end_result["named_interfaces"]
                       if row["objects"][1] in aliases]
            if not matches:
                continue
            if "error" in before or any("error" in row for row in matches):
                changes.append({"neighbour": neighbour,
                                "status": "kernel calculation incomplete"})
                continue
            old_volume = before["common_volume_mm3"]
            new_volume = sum(row["common_volume_mm3"] for row in matches)
            delta = new_volume - old_volume
            status = "equal within tolerance"
            if delta > TOLERANCE:
                status = "increased overlap"
            if delta < -TOLERANCE:
                status = "decreased overlap"
            changes.append({"neighbour": neighbour, "r11_volume_mm3": old_volume,
                            "current_volume_mm3": new_volume,
                            "overlap_delta_mm3": delta, "status": status})
        comparison["ends"][end] = changes
    return comparison




def wheel_sweep(model, end, exteriors, pair_into):
    pivot = App.Vector(74.3333333333 if end == "A" else -74.3333333333, 0, 0)
    wheel_group = model.getObject("R10CandidateWheelEnvelopes")
    # The wheel-reference labels use the opposite A/B convention from the
    # R11 cab frames. Use the actual saved longitudinal wheel coordinates.
    wheels = [wheel for wheel in wheel_group.Group
              if wheel.Name.startswith("R10Envelope_WheelReference_")
              and wheel.Shape.BoundBox.Center.x * pivot.x > 0]
    if len(wheels) != 6:
        raise ValueError(f"Expected six native R10 wheel envelopes near end {end}")
    sweeps = {}
    for angle in (0, -9.5, 9.5, -11, 11):
        rows = []
        sweeps[str(angle)] = rows
        for wheel in wheels:
            envelope = wheel.Shape.copy()
            envelope.rotate(pivot, App.Vector(0, 0, 1), angle)
            for exterior in exteriors:
                pair_into(rows, exterior, wheel.Name, b=envelope)
    return sweeps



def run(options):
    path = options.model.resolve()
    with path.open("rb") as stream:
        sha256 = hashlib.file_digest(stream, "sha256").hexdigest()
    print(f"Opening {path.name}", flush=True)
    model = App.openDocument(str(path))
    layout = (json.loads(options.layout.read_text()) if options.layout
              else default_layout(model))
    recomputed = None
    if not options.saved_state:
        targets = [model.getObject(name) for end in layout.values()
                   for key in ("cab", "nose", "glass") for name in end[key]]
        if not all(targets):
            missing = [name for end in layout.values() for key in ("cab", "nose", "glass")
                       for name in end[key] if model.getObject(name) is None]
            raise ValueError(f"Missing recompute target(s): {missing}")
        print("Recomputing selected end components", flush=True)
        recomputed = model.recompute(targets, options.force_recompute)
    errors = [{"name": obj.Name, "state": list(obj.State)}
              for obj in model.Objects if any(
                  state in ("Invalid", "Error") for state in obj.State)]
    results = {"model": path.name, "model_sha256": sha256,
               "freecad_version": App.Version(), "native_errors": errors,
               "recompute": ("not run" if options.saved_state else
                             "targeted forced" if options.force_recompute else "targeted ordinary"),
               "recomputed_feature_count": recomputed,
               "length_units": "mm", "volume_overlap_tolerance_mm3": TOLERANCE,
               "contact_tolerance_mm": TOLERANCE, "ends": {}}

    def pair_into(output, a_name, b_name, a=None, b=None):
        print(f"Checking {a_name} / {b_name}", flush=True)
        row = dict(objects=[a_name, b_name])
        try:
            row.update(check_pair(a if a is not None else object_shape(model, a_name),
                                  b if b is not None else object_shape(model, b_name)))
        except Exception as exc:
            row["error"] = str(exc)
        output.append(row)
        if row.get("common_volume_mm3", 0.) > TOLERANCE:
            print(f"Overlap {row['common_volume_mm3']:.6f} mm³: {a_name} / {b_name}", flush=True)

    for end, names in layout.items():
        cab_names, nose_names, glass_names = (names[k] for k in ("cab", "nose", "glass"))
        end_results = dict(components={}, named_interfaces=[], glazing_interfaces=[])
        results["ends"][end] = end_results
        print(f"End {end}: checking seam sections", flush=True)
        end_results["seam_profiles"] = seam_profiles(model, names, end)
        seam = end_results["seam_profiles"].get("cab_nose", {})
        samples = seam.get("registered_profile_samples", {})
        if samples:
            print(f"End {end} bonnet seam | radial step min/max, normal angle max:",
                  samples["min_absolute_step_mm"], samples["max_absolute_step_mm"],
                  samples["max_normal_angle_deg"], flush=True)
        for name in (*cab_names, *nose_names, *glass_names):
            end_results["components"][name] = metrics(object_shape(model, name))
        for cab in cab_names:
            for nose in nose_names:
                pair_into(end_results["named_interfaces"], cab, nose)
        if options.check_fittings:
            end_results["fitting_interfaces"] = []
            end_results["wiper_glazing_interfaces"] = []
            end_results["face_equipment_interfaces"] = []
            face_group = model.getObject(f"R12FaceEquipment{end}")
            if face_group is not None:
                end_results["face_equipment_components"] = {}
                for piece in face_group.Links:
                    end_results["face_equipment_components"][piece.Name] = metrics(piece.Shape)
                    for nose in nose_names:
                        pair_into(end_results["face_equipment_interfaces"], nose, piece.Name)
            for wiper in wipers(model, end):
                for pane in glass_names:
                    if "_Front_" in pane:
                        pair_into(end_results["wiper_glazing_interfaces"], wiper, pane)
        for exterior in (*cab_names, *nose_names):
            for neighbour in names.get("neighbours", neighbours(model, end)):
                pair_into(end_results["named_interfaces"], exterior, neighbour)
            for pane in glass_names:
                pair_into(end_results["glazing_interfaces"], exterior, pane)
            if options.check_fittings:
                for fitting in fittings(model, end):
                    pair_into(end_results["fitting_interfaces"], exterior, fitting)
        if options.check_wheel_sweep:
            results["wheel_sweep_basis"] = (
                "Static R10 candidate wheel envelopes, pivot X=±74.333333 mm; "
                "five discrete centred yaw positions at 0°, ±9.5° and ±11°. Wheel side selected by saved X, "
                "because reference A/B labels are opposite to cab A/B labels. "
                "No motion claim between samples."
            )
            end_results["wheel_sweep"] = wheel_sweep(
                model, end, (*cab_names, *nose_names), pair_into
            )

    for end, rows in results["ends"].items():
        scopes = ("named_interfaces", "glazing_interfaces", "fitting_interfaces",
                  "wiper_glazing_interfaces", "face_equipment_interfaces")
        rows["largest_overlap_by_scope"] = {}
        for scope in scopes:
            records = rows.get(scope)
            if records is None:
                continue
            overlaps = [pair for pair in records
                        if pair.get("common_volume_mm3", 0.) > TOLERANCE]
            rows["largest_overlap_by_scope"][scope] = max(
                overlaps, key=lambda pair: pair["common_volume_mm3"], default=None
            )
        invalid = [name for name, shape in rows["components"].items()
                   if not shape["valid"] or shape["solids"] != 1]
        rows["invalid_changed_component_names"] = invalid
    App.closeDocument(model.Name)
    if options.baseline:
        results["overlap_comparison"] = overlap_delta(
            results, json.loads(options.baseline.read_text())
        )
    options.report.write_text(json.dumps(results, indent=2) + "\n")


if __name__ == "__main__":
    run(args())
