"""Verify the exact R13 archive content against its delivered and manifest hashes."""

import argparse
import hashlib
import json
from pathlib import Path, PurePosixPath
import re


CHECKSUM_FILE = "SHA256SUMS.txt"


def digest(path):
    with path.open("rb") as handle:
        return hashlib.file_digest(handle, "sha256").hexdigest()


def delivery_hashes(checksum_file):
    entries = {}
    for line in checksum_file.read_text().splitlines():
        checksum, separator, name = line.partition("  ")
        member = PurePosixPath(name)
        if (not separator or not name or not re.fullmatch(r"[0-9a-f]{64}", checksum)
                or member.is_absolute() or ".." in member.parts or member.as_posix() != name
                or name in entries or name == CHECKSUM_FILE):
            raise ValueError(f"Invalid entry in {CHECKSUM_FILE}: {line!r}")
        entries[name] = checksum
    return entries


def verify(root, manifest):
    checksum_file = root / CHECKSUM_FILE
    listed = delivery_hashes(checksum_file)
    expected = {**listed, CHECKSUM_FILE: digest(checksum_file)}
    recorded = {row["path"]: row for row in manifest["files"]}
    if len(recorded) != len(manifest["files"]):
        raise ValueError("Duplicate files in baseline manifest")

    errors = []
    present = {p.relative_to(root).as_posix() for p in root.rglob("*") if p.is_file() or p.is_symlink()}
    if missing := sorted(expected.keys() - present):
        errors.append({"missing_delivery_files": missing})
    if extra := sorted(present - expected.keys()):
        errors.append({"unexpected_delivery_files": extra})
    if set(recorded) != set(expected):
        errors.append({"manifest_only": sorted(recorded.keys() - expected.keys()),
                       "delivery_only": sorted(expected.keys() - recorded.keys())})

    actual = {}
    for name in sorted(expected.keys() & present & recorded.keys()):
        path = root / name
        if path.is_symlink():
            errors.append({"path": name, "problem": "Expected a complete delivered file, found a symlink"})
            continue
        actual[name] = {"sha256": digest(path), "bytes": path.stat().st_size}
        if (actual[name]["sha256"] != expected[name]
                or actual[name]["sha256"] != recorded[name]["sha256"]
                or actual[name]["bytes"] != recorded[name]["bytes"]):
            errors.append({"path": name, "problem": "Content does not match the delivery and manifest"})
    return {"status": "FAIL" if errors else "PASS", "files_checked": len(actual),
            "delivery_checksum_sha256": expected[CHECKSUM_FILE], "errors": errors, "files": actual}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--source", type=Path, required=True)
    parser.add_argument("--manifest", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    try:
        manifest = json.loads(args.manifest.read_text())
        report = verify(args.source, manifest)
        report["baseline_manifest_sha256"] = digest(args.manifest)
    except (OSError, TypeError, ValueError, KeyError) as error:
        report = {"status": "FAIL", "errors": [str(error)]}
    args.output.write_text(json.dumps(report, indent=2) + "\n")
    print(f"Source integrity {report['status']} ({report.get('files_checked', 0)} files)")
    return int(report["status"] != "PASS")


if __name__ == "__main__":
    raise SystemExit(main())
