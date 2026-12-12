"""Run the independent R13 checks and retain results for the checked-out commit."""

import argparse
import hashlib
import json
import os
from pathlib import Path
import subprocess
import sys
from datetime import datetime, timezone


ROOT = Path(__file__).resolve().parents[1]


def git(*arguments):
    return subprocess.check_output(["git", *arguments], cwd=ROOT, text=True).strip()


def read_json(path):
    return json.loads(path.read_text())


def report_step(directory, name, command):
    report = directory / f"{name}.json"
    log = directory / f"{name}.log"
    print(f"Checking {name}", flush=True)
    with log.open("w") as output:
        process = subprocess.run([*command, str(report)], cwd=ROOT, stdout=output, stderr=subprocess.STDOUT)
    try:
        result = read_json(report)
    except (OSError, ValueError) as error:
        result = {"status": "FAIL", "errors": [f"Could not read check report ({error})"]}
        report.write_text(json.dumps(result, indent=2) + "\n")
    passed = process.returncode == 0 and result.get("status") == "PASS"
    status = "PASS" if passed else "FAIL"
    print(f"{name}: {status}", flush=True)
    if not passed:
        print(log.read_text()[-6000:], file=sys.stderr)
    return {"status": status, "return_code": process.returncode, "report": report.name, "log": log.name}


def check_traceability(register, directory):
    cad = read_json(directory / "cad.json").get("checks", {})
    manufacturing = {row["id"]: row for row in read_json(directory / "manufacturing.json").get("checks", [])}
    manufacturing["MFG-TRACE"] = read_json(directory / "native-exports.json")
    sources = register["sources"]
    physical_ids = {row["id"] for row in register["physical_evidence"]}
    errors = []
    for source_id, record in sources.items():
        path = ROOT / record["path"]
        if not path.is_file():
            errors.append(f"{source_id}: missing requirement evidence {record['path']}")
        elif expected_hash := record.get("sha256"):
            with path.open("rb") as handle:
                if hashlib.file_digest(handle, "sha256").hexdigest() != expected_hash:
                    errors.append(f"{source_id}: requirement evidence hash differs")

    for requirement in register["requirements"]:
        requirement_id = requirement["id"]
        for source_id in requirement["design_sources"]:
            if source_id not in sources:
                errors.append(f"{requirement_id}: unknown design source {source_id}")
        for physical_id in requirement.get("physical_evidence_ids", []):
            if physical_id not in physical_ids:
                errors.append(f"{requirement_id}: unknown physical evidence {physical_id}")
        for domain, results in (("native", cad), ("manufacturing", manufacturing)):
            route = requirement[domain]
            for filename in route["files"]:
                if not (ROOT / "sources/R13" / filename).exists():
                    errors.append(f"{requirement_id}: missing {domain} file {filename}")
            for check_id in route["check_ids"]:
                if results.get(check_id, {}).get("status") != "PASS":
                    errors.append(f"{requirement_id}: {check_id} did not pass")
    report = {"status": "FAIL" if errors else "PASS", "requirements_traced": len(register["requirements"]),
              "errors": errors}
    path = directory / "traceability.json"
    path.write_text(json.dumps(report, indent=2) + "\n")
    print(f"Traceability {report['status']} ({report['requirements_traced']} requirements)", flush=True)
    return {"status": report["status"], "report": path.name}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("output_directory", type=Path)
    args = parser.parse_args()
    directory = args.output_directory.resolve()
    directory.mkdir(parents=True, exist_ok=True)
    report_names = {"source", "cad", "manufacturing", "native-exports", "traceability", "regression"}
    if any((directory / f"{name}.{suffix}").exists() for name in report_names for suffix in ("json", "log")):
        parser.error("Use a fresh output directory so old reports cannot be attributed to a new run")

    commit = git("rev-parse", "HEAD")
    commit_matches = os.environ.get("GITHUB_SHA", commit) == commit
    clean_tree = not git("status", "--porcelain", "--untracked-files=all")
    revision = {
        "commit": commit,
        "tree": git("rev-parse", "HEAD^{tree}"),
        "clean_worktree": clean_tree,
        "github_commit_matches": commit_matches,
    }
    if os.environ.get("GITHUB_EVENT_NAME") == "pull_request":
        revision["pull_request_head_commit"] = git("rev-parse", "HEAD^2")
    register = read_json(ROOT / "requirements/requirements.json")
    summary = {
        "revision": "R13",
        "baseline_status": "CANDIDATE",
        "checkout": revision,
        "utc_started": datetime.now(timezone.utc).isoformat(),
        "github_run_id": os.environ.get("GITHUB_RUN_ID"),
        "github_run_attempt": os.environ.get("GITHUB_RUN_ATTEMPT"),
        "checks": {},
        "physical_evidence": register["physical_evidence"],
    }
    source = "sources/R13"
    baseline = "baselines/R13"
    python = sys.executable
    freecad = ["bash", "scripts/freecad_runtime.sh"]
    commands = {
        "source": [python, "scripts/verify_source.py", "--source", source, "--manifest", f"{baseline}/manifest.json", "--output"],
        "cad": [*freecad, "scripts/verify_cad.py", "--model", f"{source}/Class97302_Native_Modular_R13.FCStd", "--commit", commit, "--report"],
        "manufacturing": [python, "scripts/verify_manufacturing.py", "--source", source, "--contract", f"{baseline}/manufacturing.json", "--output"],
        "native-exports": [*freecad, "scripts/verify_native_exports.py", "--source", source, "--output"],
    }
    for name, command in commands.items():
        summary["checks"][name] = report_step(directory, name, command)
    summary["checks"]["traceability"] = check_traceability(register, directory)
    passed = clean_tree and commit_matches and all(check["status"] == "PASS" for check in summary["checks"].values())
    summary["status"] = "PASS" if passed else "FAIL"
    (directory / "regression.json").write_text(json.dumps(summary, indent=2) + "\n")
    print(f"R13 locomotive-regression {summary['status']} for {commit}")
    return int(not passed)


if __name__ == "__main__":
    raise SystemExit(main())
