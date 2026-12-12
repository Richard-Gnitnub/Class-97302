"""Recheck recorded export source geometry in the installed FreeCAD assembly."""

import argparse
import hashlib
import json
from pathlib import Path

import FreeCAD as App
import Mesh
import MeshPart
import Part
import PartDesign  # Load saved PartDesign types before document restore.
import Sketcher
import Spreadsheet


DIRECT_FOLDERS = {"FDM_structural", "Resin_visible"}
REFERENCE_ONLY = {"R13 locator section", "Candidate flat calibration dimensions"}
# FreeCAD bounding-box tolerance is numerical, not a part fit allowance.
BOUND_TOLERANCE_MM = 1e-6


def verify(source):
    record = json.loads((source / "Manufacture/Meshes_all.json").read_text())
    assembly = source / record["source_file"]
    with assembly.open("rb") as handle:
        source_hash = hashlib.file_digest(handle, "sha256").hexdigest()
    if source_hash != record["source_sha256"]:
        raise ValueError("Export register names a different native master")

    document = App.openDocument(str(assembly.resolve()))
    try:
        rows = [check_row(document, row) for row in record["files"]]
    finally:
        App.closeDocument(document.Name)
    failures = [row for row in rows if row["status"] == "FAIL"]
    return {
        "status": "FAIL" if failures else "PASS",
        "assembly_sha256": source_hash,
        "files_traced": len(rows),
        "errors": failures,
        "routes": rows,
    }


def check_row(document, row):
    sources = row["source"].split(" + ")
    result = {"export": row["file"], "native_sources": sources, "status": "PASS"}
    if row["source"] in REFERENCE_ONLY:
        result.update(check="documented gauge dimensions", native_sources=[])
        return result

    shapes = []
    for name in sources:
        obj = document.getObject(name)
        shape = Part.getShape(obj, transform=True) if obj else None
        if shape is None or shape.isNull():
            result.update(status="FAIL", problem=f"Missing native source shape {name}")
            return result
        shapes.append(shape)

    if row["folder"] not in DIRECT_FOLDERS:
        result["check"] = "native sources for derived output"
        return result

    shape = shapes[0]
    if expected := row.get("native_brep_sha256"):
        actual = hashlib.sha256(shape.cleaned().exportBrepToString().encode()).hexdigest()
        result.update(check="cleaned native BREP SHA-256", observed_sha256=actual)
        if actual != expected:
            result.update(status="FAIL", problem="Native BREP differs from the STL reuse record")
        return result

    bounds = shape.optimalBoundingBox(False)
    actual = [bounds.XMin, bounds.YMin, bounds.ZMin, bounds.XMax, bounds.YMax, bounds.ZMax]
    difference = max(abs(a - b) for a, b in zip(actual, row["native_bounds_xyz_mm"], strict=True))
    result.update(check="native bounds of directly exported shape", maximum_bound_delta_mm=difference)
    if difference > BOUND_TOLERANCE_MM:
        result.update(status="FAIL", problem="Native geometry bounds differ from the fresh STL export record")
    return result


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--source", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    try:
        report = verify(args.source)
    except (OSError, RuntimeError, TypeError, ValueError, KeyError) as error:
        report = {"status": "FAIL", "errors": [str(error)]}
    args.output.write_text(json.dumps(report, indent=2) + "\n")
    print(f"Native export trace {report['status']} ({report.get('files_traced', 0)} files)")
    return int(report["status"] != "PASS")


if __name__ == "__main__":
    raise SystemExit(main())
