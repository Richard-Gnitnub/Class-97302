"""Replay the Class 97302 R13 CAD checks on an opened FreeCAD document."""

import argparse
import hashlib
import importlib
import json
import math
import os
import platform
import sys
import traceback
import xml.etree.ElementTree as ET
from collections import Counter
from pathlib import Path
from zipfile import ZipFile

import FreeCAD as App
import Part
import PartDesign  # Register native document object types before opening.
import Sketcher
import Spreadsheet

V = App.Vector
OVERLAP_MM3 = 1e-7
READBACK_MM = 1e-5
MOTION_CLEARANCE_MM = 0.05
PIVOT_X_MM = 74 + 1 / 3
AXLE_Z_MM = 43 / 6
AXLE_SPACING_MM = 27
YAW_DEGREES = (0, -9.5, 9.5, -11, 11)
PANE_SUFFIXES = (
    "Front_Centre", "Front_Left", "Front_Right",
    "MinusY_ForwardQuarter", "MinusY_Driver", "MinusY_Door",
    "PlusY_ForwardQuarter", "PlusY_Driver", "PlusY_Door",
)


def digest(path):
    with path.open("rb") as source:
        return hashlib.file_digest(source, "sha256").hexdigest()


def read_json(path):
    return json.loads(path.read_text(encoding="utf-8"))


def write_json(path, data):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(data, indent=2, allow_nan=False) + "\n", encoding="utf-8")


def measured(nominal, actual):
    return math.isclose(nominal, actual, rel_tol=0, abs_tol=READBACK_MM)


def object_shape(doc, name):
    obj = doc.getObject(name)
    if obj is None or not hasattr(obj, "Shape") or obj.Shape.isNull():
        raise ValueError(f"Missing usable native object {name}")
    return obj.Shape


def named_pair(a, b):
    return a.common(b).Volume if a.BoundBox.intersect(b.BoundBox) else 0.0


def cylinder_faces(shape, axis):
    for face in shape.Faces:
        surface = face.Surface
        if isinstance(surface, Part.Cylinder) and measured(1, abs(getattr(surface.Axis, axis))):
            yield face, surface


def saved_visibility(model):
    with ZipFile(model) as archive:
        native = ET.fromstring(archive.read("Document.xml"))
        gui = ET.fromstring(archive.read("GuiDocument.xml"))
    groups = {
        entry.get("name"): [link.get("value") for link in group]
        for entry in native.findall("./ObjectData/Object")
        if (group := entry.find("./Properties/Property[@name='Group']/LinkList")) is not None
    }
    visibility = {
        provider.get("name"): state.get("value") == "true"
        for provider in gui.findall("./ViewProviderData/ViewProvider")
        if (state := provider.find("./Properties/Property[@name='Visibility']/Bool")) is not None
    }
    children = {item for members in groups.values() for item in members}
    fitted = set()

    def visit(name, ancestry):
        if not visibility.get(name, False):
            return
        if name in ancestry:
            raise ValueError(f"Cyclic saved display group at {name}")
        if name not in groups:
            fitted.add(name)
            return
        for child in groups[name]:
            visit(child, ancestry | {name})

    for name in visibility.keys() - children:
        visit(name, set())
    return int(native.find("ObjectData").get("Count")), fitted, visibility


def check_inventory(doc, native_count, fitted, visibility, expected, recomputed):
    all_names = {obj.Name for obj in doc.Objects}
    errors = [
        {"name": obj.Name, "state": list(obj.State)} for obj in doc.Objects
        if {"Invalid", "Error"} & set(obj.State)
    ]
    rows = []
    fitted_box = App.BoundBox()
    for name in sorted(fitted & all_names):
        obj = doc.getObject(name)
        shape = Part.getShape(obj, transform=True)
        valid = not shape.isNull() and shape.isValid() and bool(shape.Solids) and shape.Volume > 0
        row = {"name": name, "label": obj.Label, "type": obj.TypeId, "valid": bool(valid)}
        if valid:
            box = shape.BoundBox
            fitted_box.add(box)
            row.update(
                solids=len(shape.Solids), volume_mm3=shape.Volume,
                bounds_xyz_mm=[
                    [box.XMin, box.XMax], [box.YMin, box.YMax], [box.ZMin, box.ZMax],
                ],
            )
        rows.append(row)

    exploded = doc.getObject("R13ExplodedAssembly")
    links = {}
    if exploded is not None:
        for link in exploded.Group:
            target = getattr(link, "LinkedObject", None)
            offset = None
            if target is not None and hasattr(link, "Shape") and not link.Shape.isNull():
                displacement = link.Shape.BoundBox.Center - target.Shape.BoundBox.Center
                offset = list(displacement)
            links[link.Name] = {"target": target.Name if target is not None else None, "offset_xyz_mm": offset}
    targets = Counter(link["target"] for link in links.values())
    expected_links = Counter(expected)
    bad_links = [
        name for name, link in links.items()
        if link["target"] is None or link["offset_xyz_mm"] is None
        or math.hypot(*link["offset_xyz_mm"]) <= READBACK_MM
    ]
    missing = sorted(expected - fitted)
    extra = sorted(fitted - expected)
    unresolved = sorted(fitted - all_names)
    assembled_default = visibility.get("R13ExplodedAssembly") is False
    passed = (
        len(expected) == 220 and len(all_names) == native_count and not errors
        and not missing and not extra and not unresolved
        and all(row["valid"] for row in rows) and targets == expected_links
        and not bad_links and assembled_default
    )
    return passed, {
        "expected_fitted_count": len(expected),
        "saved_visible_count": len(fitted),
        "native_object_count": len(all_names),
        "saved_native_object_count": native_count,
        "recomputed_objects": recomputed,
        "native_errors": errors,
        "missing": missing,
        "unexpected": extra,
        "unresolved": unresolved,
        "fitted_parts": rows,
        "all_native_object_names": sorted(all_names),
        "assembled_default": assembled_default,
        "exploded_targets": links,
        "invalid_exploded_links": bad_links,
        "fitted_extent_xyz_mm": [fitted_box.XLength, fitted_box.YLength, fitted_box.ZLength],
    }


def check_panes(doc, fitted):
    expected = {f"R12_Finish_Glazing_{end}_{suffix}" for end in "AB" for suffix in PANE_SUFFIXES}
    installed = {
        obj.Name for obj in doc.FinishReferences.Group
        if obj.Name.startswith("R12_Finish_Glazing_")
    }
    bad_shapes = []
    for name in sorted(expected & installed):
        shape = object_shape(doc, name)
        if not shape.isValid() or len(shape.Solids) != 1 or shape.Volume <= 0:
            bad_shapes.append(name)
    issues = {
        "missing": sorted(expected - installed),
        "unexpected": sorted(installed - expected),
        "hidden_in_saved_assembly": sorted(expected - fitted),
        "invalid_solids": bad_shapes,
    }
    return not any(issues.values()), {"observed": sorted(installed), **issues}


def check_sill(doc, reference, extremes):
    # With the opposite end mirrored, compare the recorded transverse stations
    # and sample exactly the same native intersections as the delivered report.
    ends = {}
    for end, sign in (("A", 1), ("B", -1)):
        cab = object_shape(doc, f"R13RetainedCab{end}")
        bonnet = object_shape(doc, f"R13Bonnet{end}")
        rows = []
        for expected in reference[end]["sill"]:
            z = expected["z"]
            cab_y = extremes(cab, sign * 95.44, z)
            bonnet_y = extremes(bonnet, sign * 95.58, z)
            step = [a - b for a, b in zip(cab_y, bonnet_y)]
            match = (
                len(step) == len(expected["step_mm"])
                and all(measured(a, b) for a, b in zip(step, expected["step_mm"]))
            )
            rows.append({"z_mm": z, "step_mm": step, "released_step_mm": expected["step_mm"], "pass": match})
        ends[end] = {
            "rows": rows,
            "max_abs_step_mm": max(abs(step) for row in rows for step in row["step_mm"]),
        }
    return all(row["pass"] for end in ends.values() for row in end["rows"]), {
        "method": "Compare cab/bonnet outer rays with released sampled section data",
        "readback_tolerance_mm": READBACK_MM,
        "ends": ends,
    }


def bearing_at(doc, end, axle_index, side, expected_x):
    side_suffix = "1" if side == 1 else "_1"
    bearing_name = f"R11_{end}_Bearing_{axle_index}_{side_suffix}"
    bearing = object_shape(doc, bearing_name)
    faces = [surface for _, surface in cylinder_faces(bearing, "y")]
    dims = sorted(surface.Radius * 2 for surface in faces)
    bore_centres = [surface.Center for surface in faces if measured(1, surface.Radius)]
    bore_axis_errors = [math.hypot(centre.x - expected_x, centre.z - AXLE_Z_MM) for centre in bore_centres]
    axis_error = max(bore_axis_errors, default=None)
    return bearing, {
        "name": bearing_name,
        "axis_error_mm": axis_error,
        "diameters_mm": dims,
        "length_mm": bearing.BoundBox.YLength,
        "pass": (
            axis_error is not None and measured(0, axis_error)
            and any(measured(5, d) for d in dims) and measured(2.5, bearing.BoundBox.YLength)
        ),
    }


def seat_at(host, x, side):
    seats = [
        {
            "radius_mm": surface.Radius,
            "axis_xz_mm": [surface.Center.x, surface.Center.z],
            "depth_mm": face.BoundBox.YLength,
        }
        for face, surface in cylinder_faces(host, "y")
        if face.BoundBox.Center.y * side > 0
        and measured(x, surface.Center.x) and measured(AXLE_Z_MM, surface.Center.z)
        and measured(2.55, surface.Radius)
    ]
    return seats


def check_axles(doc, ends="AB"):
    results = {}
    for end in ends:
        sign = 1 if end == "A" else -1
        host_names = (f"R11_Bogie_{end}_Carrier", f"R11_Bogie_{end}_Bearing_Keeper")
        hosts = {name: object_shape(doc, name) for name in host_names}
        bolsters = object_shape(doc, f"R11_Bogie_{end}_Pivot_Bolster")
        sleeve = object_shape(doc, f"R11_{end}_Sleeve")
        pivot_gap = sleeve.distToShape(bolsters)[0]
        sleeve_outer = max(surface.Radius for _, surface in cylinder_faces(sleeve, "z"))
        pivot_bores = [
            surface.Radius for _, surface in cylinder_faces(bolsters, "z")
            if measured(sign * PIVOT_X_MM, surface.Center.x) and measured(0, surface.Center.y)
        ]
        pivot_overlap = named_pair(sleeve, bolsters)
        rows = []
        for index in range(3):
            x = sign * (PIVOT_X_MM + (index - 1) * AXLE_SPACING_MM)
            axle = object_shape(doc, f"R11_{end}_Axle_{index}")
            axle_box = axle.BoundBox
            axle_pass = (
                measured(x, axle_box.Center.x) and measured(AXLE_Z_MM, axle_box.Center.z)
                and measured(22.4, axle_box.YLength) and measured(2, axle_box.XLength)
            )
            fit = []
            travel = 0.8 if index == 1 else 0.2
            for side, suffix in ((-1, "_1"), (1, "1")):
                # The suffixes refer to the unrotated stock. End B keeps those
                # names after its native 180 degree placement.
                bearing, row = bearing_at(doc, end, index, side, x)
                wheel = object_shape(doc, f"R11_{end}_Wheel_{index}_{suffix}")
                global_side = side * sign
                seats = {name: seat_at(shape, x, global_side) for name, shape in hosts.items()}
                bearing_overlaps = {name: named_pair(bearing, shape) for name, shape in hosts.items()}
                motion = []
                for offset in (-travel, 0, travel):
                    shift = V(0, offset, 0)
                    axle_sample = axle.copy()
                    wheel_sample = wheel.copy()
                    axle_sample.translate(shift)
                    wheel_sample.translate(shift)
                    overlaps = {
                        "axle_to_bearing": named_pair(axle_sample, bearing),
                        "wheel_to_bearing": named_pair(wheel_sample, bearing),
                    }
                    for name, shape in hosts.items():
                        overlaps[f"axle_to_{name}"] = named_pair(axle_sample, shape)
                        overlaps[f"wheel_to_{name}"] = named_pair(wheel_sample, shape)
                    motion.append({"offset_mm": offset, "overlap_mm3": overlaps})
                row.update(seat_faces=seats, bearing_host_overlap_mm3=bearing_overlaps, axle_motion=motion)
                row["pass"] &= (
                    all(any(measured(2.6, face["depth_mm"]) for face in faces) for faces in seats.values())
                    and all(v <= OVERLAP_MM3 for v in bearing_overlaps.values())
                    and all(v <= OVERLAP_MM3 for sample in motion for v in sample["overlap_mm3"].values())
                )
                fit.append(row)
            rows.append({"index": index, "axle_nominal_pass": axle_pass, "bearings": fit})
        results[end] = {
            "pivot_sleeve_to_bolster_mm": pivot_gap,
            "pivot_sleeve_outer_diameter_mm": 2 * sleeve_outer,
            "concentric_bolster_diameters_mm": [2 * radius for radius in pivot_bores],
            "pivot_sleeve_overlap_mm3": pivot_overlap,
            "axles": rows,
            "pass": (
                measured(2, sleeve_outer) and any(measured(2.1, radius) for radius in pivot_bores)
                and pivot_overlap <= OVERLAP_MM3
                and all(row["axle_nominal_pass"] for row in rows)
                and all(bearing["pass"] for row in rows for bearing in row["bearings"])
            ),
        }
    return all(result["pass"] for result in results.values()), {"ends": results}



def check_captive_hardware(doc):
    results = {}
    for end in "AB":
        hosts = {
            role: object_shape(doc, f"R11_Bogie_{end}_{role}")
            for role in ("Carrier", "Bearing_Keeper", "Pivot_Bolster", "Coupler_Arm")
        }
        nuts = []
        for role, suffixes, axis, seating, expected_gaps in (
            ("Keeper", ("_1", "__1"), V(0, 0, 1), (0,), {"Carrier": 0}),
            ("Bolster", ("_1", "__1"), V(0, 0, 1), (0, 0.10, 0.20), {"Carrier": 0}),
            ("Coupler", ("",), V(1, 0, 0), (0,), {"Carrier": 0.10, "Bearing_Keeper": 0.10}),
        ):
            for suffix in suffixes:
                nut_name = f"R11_{end}_M2{role}Nut{suffix}"
                screw_name = f"R11_{end}_M2{role}Screw{suffix}"
                nut = object_shape(doc, nut_name)
                screw = object_shape(doc, screw_name)
                candidates = {**hosts, "screw": screw}
                states = []
                for offset in seating:
                    seated = nut.copy()
                    seated.translate(V(0, 0, offset))
                    states.append({
                        "upward_mm": offset,
                        "intersections_mm3": {name: named_pair(seated, shape) for name, shape in candidates.items()},
                    })
                gaps = {name: seated.distToShape(hosts[name])[0] for name in expected_gaps}
                rotated = seated.copy()
                # A 30° twist brings the hex corners against the adjacent flats.
                rotated.rotate(seated.BoundBox.Center, axis, 30)
                stops = {name: named_pair(rotated, hosts[name]) for name in expected_gaps}
                box = nut.BoundBox
                length = box.XLength if role == "Coupler" else box.ZLength
                passed = (
                    measured(1.6, length) and measured(4.0, box.YLength)
                    and measured(0, seated.distToShape(screw)[0])
                    and all(v <= OVERLAP_MM3 for state in states for v in state["intersections_mm3"].values())
                    and all(measured(expected, gaps[name]) for name, expected in expected_gaps.items())
                    and all(v > OVERLAP_MM3 for v in stops.values())
                )
                nuts.append({
                    "nut": nut_name, "screw": screw_name, "seating_samples": states,
                    "seated_pocket_gaps_mm": gaps, "twist_stop_at_30_degrees_mm3": stops, "pass": passed,
                })
        results[end] = nuts
    return all(nut["pass"] for nuts in results.values() for nut in nuts), {
        "ends": results,
        "scope": "Static nominal seating and hex anti-rotation. Grip, usable axial retention and access require physical trial.",
    }


def check_drivetrain(doc):
    tray = object_shape(doc, "Common_Motor_Tray")
    motor = object_shape(doc, "MotorEnvelope")
    shaft = object_shape(doc, "MotorShaftEnvelope")
    dimensions = [motor.BoundBox.XLength, motor.BoundBox.YLength]
    axis_z = shaft.BoundBox.Center.z
    joint_x = sorted(doc.getObject(f"DriveCentreline{end}").X1.Value for end in "AB")
    motor_clearance = motor.distToShape(tray)[0]
    motor_overlap = named_pair(motor, tray)
    shaft_overlap = named_pair(shaft, tray)
    tray_holes = [
        surface.Center for _, surface in cylinder_faces(tray, "z") if measured(1.15, surface.Radius)
    ]
    fixings = []
    for x, end in ((20, "A"), (-20, "B")):
        chassis = object_shape(doc, f"Chassis_{end}_Final")
        for y in (-10, 10):
            gauge = Part.makeCylinder(1, 9, V(x, y, 14))
            row = {
                "centre_xy_mm": [x, y],
                "tray_hole_axis_present": any(measured(x, c.x) and measured(y, c.y) for c in tray_holes),
                "tray_overlap_mm3": named_pair(gauge, tray),
                "chassis_overlap_mm3": named_pair(gauge, chassis),
            }
            row["pass"] = (
                row["tray_hole_axis_present"]
                and max(row["tray_overlap_mm3"], row["chassis_overlap_mm3"]) <= OVERLAP_MM3
            )
            fixings.append(row)
    passed = (
        all(measured(actual, nominal) for actual, nominal in zip(dimensions, (30, 16)))
        and measured(24, axis_z) and measured(0.2, motor_clearance)
        and all(measured(actual, nominal) for actual, nominal in zip(joint_x, (-25, 25)))
        and max(motor_overlap, shaft_overlap) <= OVERLAP_MM3
        and all(row["pass"] for row in fixings)
    )
    return passed, {
        "scope": "Nominal retained motor tray and packaging envelope",
        "powered_drive_qualification": "BLOCKED",
        "powered_drive_blocker": "Selected motor, gearbox, couplings, shaft articulation and running evidence required",
        "envelope_length_diameter_mm": dimensions, "shaft_axis_z_mm": axis_z,
        "joint_reference_x_mm": joint_x,
        "motor_to_tray_mm": motor_clearance,
        "motor_overlap_mm3": motor_overlap, "shaft_overlap_mm3": shaft_overlap,
        "fixing_grid_mm": [40, 20], "fixings": fixings,
    }


def run_released_interfaces(doc, report_dir):
    interfaces = importlib.import_module("interfaces")
    result = interfaces.verify(doc)
    write_json(report_dir / "cad-native-interfaces.json", result)
    return result


def classify_interfaces(report, checks, pane_pass, panes):
    intersections = report["unintended_intersections"]

    def rows_for(*categories):
        return [row for row in intersections if row[1].startswith(categories)]

    ends = report["ends"]
    body_overlaps = rows_for("interfaces", "hardware", "separate front castings")
    interface_counts = {end: len(record["interfaces"]) for end, record in ends.items()}
    checks["CAD-BODY-CHASSIS"] = checked(
        set(ends) == {"A", "B"} and all(interface_counts.values()) and not body_overlaps,
        interface_pairs=interface_counts, unintended_intersections=body_overlaps,
    )

    glazing_overlaps = rows_for("glazing")
    glazed = {end: record["glazing"] for end, record in ends.items()}
    clearances = {
        end: min(row["pairs"][0]["distance_mm"] for row in glazing.values())
        for end, glazing in glazed.items()
    }
    panes.update(cab_to_pane_minimum_mm=clearances, unintended_intersections=glazing_overlaps)
    checks["CAD-GLAZING"] = checked(
        pane_pass and not glazing_overlaps and set(glazed) == {"A", "B"}
        and all(len(rows) == 9 for rows in glazed.values())
        and all(distance > 0 for distance in clearances.values()),
        **panes,
    )

    swing_overlaps = rows_for("bogie hardware")
    swing_samples = {
        end: {angle: len(rows) for angle, rows in record["swept_bogie_hardware"].items()}
        for end, record in ends.items()
    }
    expected_angles = {str(angle) for angle in YAW_DEGREES}
    complete_sweep = all(
        set(samples) == expected_angles and all(samples.values())
        for samples in swing_samples.values()
    )
    checks["CAD-BOGIE-SWING"] = checked(
        set(ends) == {"A", "B"} and complete_sweep and not swing_overlaps,
        sample_counts=swing_samples, unintended_intersections=swing_overlaps,
        scope="Sampled at the five R13 yaw states about each documented pivot centre",
    )

    wheel_overlaps = rows_for("wheel ", "running_gear_to_wheel")
    minima = {end: record["wheel_minimum"] for end, record in ends.items()}
    passed_minima = all(
        set(values) == expected_angles
        and all(
            set(kinds) == {"envelope", "wheel"}
            and all(value["pair"] and value["min_mm"] >= MOTION_CLEARANCE_MM for value in kinds.values())
            for kinds in values.values()
        )
        for values in minima.values()
    )
    checks["CAD-WHEEL-CLEARANCE"] = checked(
        set(ends) == {"A", "B"} and passed_minima and not wheel_overlaps,
        minimum_criterion_mm=MOTION_CLEARANCE_MM, minima=minima, unintended_intersections=wheel_overlaps,
    )


def checked(passed, **details):
    return {"status": "PASS" if passed else "FAIL", **details}


def check_exception():
    return checked(False, error=traceback.format_exc())


def save_checked(checks, key, function, *args):
    print(f"Running {key}", flush=True)
    try:
        passed, details = function(*args)
        checks[key] = checked(passed, **details)
    except Exception:
        checks[key] = check_exception()


def check_released_bridge(path, report_path):
    bridge = importlib.import_module("verify_saved_bridge")
    try:
        passed = bridge.main(path, report_path)
        result = read_json(report_path)
        ends = result["ends"]
        # The original gauges prove the finished voids. Also assert the
        # documented nominal dimensions and intended four-fastener layout.
        nominal = all(
            measured(4.0, row["centre_pivot_bore_diameter_mm"])
            and measured(6.2, row["head_recess_diameter_mm"])
            and len(row["fixings"]) == 2
            and {round(fixing["axis_y_mm"], 6) for fixing in row["fixings"]} == {-11.75, 11.75}
            and all(
                measured(2.3, fixing["fixing_diameter_mm"])
                and measured(4.2, fixing["nut_trap_across_flats_mm"])
                and measured(1.8, fixing["nut_trap_open_working_depth_mm"])
                for fixing in row["fixings"]
            )
            for row in ends.values()
        )
        return passed and nominal and set(ends) == {"A", "B"}, {"ends": ends}
    finally:
        if "FastenerGauges" in App.listDocuments():
            App.closeDocument("FastenerGauges")


def check_released_bonnet(path, report_path):
    bonnet = importlib.import_module("bonnet_verify")
    prior_args = sys.argv
    try:
        sys.argv = [str(bonnet.__file__), str(path), str(report_path)]
        try:
            bonnet.main()
        except SystemExit:
            if not report_path.exists():
                raise
    finally:
        sys.argv = prior_args
    result = read_json(report_path)
    ends = result["ends"]
    passed = result["pass"] and set(ends) == {"A", "B"} and all(
        len(row["pins"]) == 2 and measured(0.20, row["sockets_mm"])
        and len(row["withdrawal_checks"]) == 9 for row in ends.values()
    )
    return passed, {"ends": ends, "parameter_tests": result["parameter_tests"]}


def verify_defects(doc, fitted, pane_baseline, bearing_baseline):
    results = {}
    bearing = doc.getObject("R11_A_Bearing_0_1")
    # Offset the actual bore cutter expression. The native cut regenerates
    # off centre while the bearing's outside diameter stays on its datum.
    cutter = bearing.LinkedObject.Tool
    key, original = next(
        (name, expression) for name, expression in cutter.ExpressionEngine
        if name.lstrip(".") == "Placement.Base.x"
    )
    try:
        cutter.setExpression(key, f"({original}) + 0.25 mm")
        doc.recompute()
        bearing_pass, result = check_axles(doc, "A")
        failure = result["ends"]["A"]["axles"][0]["bearings"][1]
        results["shift-bearing-bore"] = checked(
            bearing_baseline and not bearing_pass
            and failure["name"] == bearing.Name
            and failure["axis_error_mm"] is not None and measured(0.25, failure["axis_error_mm"])
            and not failure["pass"],
            expected_failed_check="CAD-AXLE-BEARING",
            injected_offset_mm=0.25,
            measured=failure,
        )
    finally:
        cutter.setExpression(key, original)
        doc.recompute()

    pane = "R12_Finish_Glazing_A_Front_Centre"
    finish_group = doc.FinishReferences
    original_members = list(finish_group.Group)
    try:
        finish_group.Group = [obj for obj in original_members if obj.Name != pane]
        pane_pass, result = check_panes(doc, fitted - {pane})
        results["remove-glazing-pane"] = checked(
            pane_baseline and not pane_pass and result["missing"] == [pane],
            expected_failed_check="CAD-GLAZING",
            omitted=pane,
            measured=result,
        )
    finally:
        finish_group.Group = original_members
    return all(row["status"] == "PASS" for row in results.values()), {"cases": results}


def verify(args):
    path = args.model.resolve()
    release = args.release_root.resolve() if args.release_root else path.parent
    source_dir = release / "Source"
    evidence_dir = release / "Verification"
    sys.path.insert(0, str(source_dir))
    report_path = args.report.resolve()
    report = {
        "commit": args.commit,
        "model": path.name,
        "model_sha256": digest(path),
        "runtime": {
            "freecad": App.Version(), "occt": Part.OCC_VERSION, "python": platform.python_version(),
        },
        "overlap_tolerance_mm3": OVERLAP_MM3,
        "readback_tolerance_mm": READBACK_MM,
        "scope": "CAD dimensions are in millimetres. The physical evidence register records trial status.",
        "checks": {},
    }
    checks = report["checks"]
    report_dir = report_path.parent
    try:
        expected_record = read_json(evidence_dir / "Full_Fitted_Extended_BOP.json")
        expected_fitted = {row["name"] for row in expected_record["components"]}
        native_count, fitted, visibility = saved_visibility(path)
        doc = App.openDocument(str(path))
        try:
            recomputed = doc.recompute()
            save_checked(checks, "CAD-INVENTORY", check_inventory, doc, native_count, fitted,
                         visibility, expected_fitted, recomputed)
            if len(doc.Objects) != native_count:
                raise RuntimeError(
                    f"Incomplete FreeCAD restore: loaded {len(doc.Objects)} of {native_count} objects. "
                    "Check the pinned runtime can access its own application resources."
                )
            pane_pass, panes = check_panes(doc, fitted)
            checks["CAD-GLAZING"] = checked(pane_pass, **panes)
            save_checked(checks, "CAD-AXLE-BEARING", check_axles, doc)
            save_checked(checks, "CAD-CAPTIVE-HARDWARE", check_captive_hardware, doc)
            save_checked(checks, "CAD-DRIVETRAIN", check_drivetrain, doc)
            sill = read_json(evidence_dir / "R13_Direct_Section_Measurements.json")["ends"]
            extremes = importlib.import_module("sill_probe").extremes
            save_checked(checks, "CAD-SILL", check_sill, doc, sill, extremes)
            save_checked(
                checks, "CAD-DEFECT-TESTS", verify_defects, doc, fitted, pane_pass,
                checks["CAD-AXLE-BEARING"]["status"] == "PASS",
            )
            report["status"] = "RUNNING"
            write_json(report_path, report)
            # Reopen from disk before the longer clearance checks. Mutations
            # above must never alter the geometry used for evidence.
            App.closeDocument(doc.Name)
            doc = App.openDocument(str(path))
            doc.recompute()
            print("Replaying released native interface and sweep code", flush=True)
            try:
                measured_interfaces = run_released_interfaces(doc, report_dir)
                classify_interfaces(measured_interfaces, checks, pane_pass, panes)
            except Exception:
                for name in ("CAD-GLAZING", "CAD-BODY-CHASSIS", "CAD-BOGIE-SWING",
                             "CAD-WHEEL-CLEARANCE"):
                    checks[name] = check_exception()
        finally:
            App.closeDocument(doc.Name)

        save_checked(
            checks, "CAD-BRIDGE-HARDWARE", check_released_bridge, path,
            report_dir / "cad-bridge-fastener-gauges.json",
        )
        save_checked(
            checks, "CAD-BONNET-RETENTION", check_released_bonnet, path,
            report_dir / "cad-bonnet-retention.json",
        )
    except Exception:
        checks["CAD-RUNTIME"] = check_exception()
    report["source_file_unchanged"] = digest(path) == report["model_sha256"]
    report["status"] = "PASS" if report["source_file_unchanged"] and all(
        check["status"] == "PASS" for check in checks.values()
    ) else "FAIL"
    write_json(report_path, report)
    print(f"CAD verification {report['status']}: {report_path}", flush=True)
    return 0 if report["status"] == "PASS" else 1


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--model", type=Path, required=True)
    parser.add_argument("--report", type=Path, required=True)
    parser.add_argument("--release-root", type=Path, help="Directory containing Source and Verification")
    parser.add_argument("--commit", default=os.environ.get("GITHUB_SHA"))
    return verify(parser.parse_args())


if __name__ == "__main__":
    raise SystemExit(main())
