"""Run the independent R13 checks and retain results for the checked-out commit."""

import argparse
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


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("output_directory", type=Path)
    args = parser.parse_args()
    directory = args.output_directory.resolve()
    directory.mkdir(parents=True, exist_ok=True)
    report_names = {"source", "cad", "manufacturing", "native-exports", "regression"}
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
    summary = {
        "revision": "R13",
        "baseline_status": "CANDIDATE",
        "checkout": revision,
        "utc_started": datetime.now(timezone.utc).isoformat(),
        "github_run_id": os.environ.get("GITHUB_RUN_ID"),
        "github_run_attempt": os.environ.get("GITHUB_RUN_ATTEMPT"),
        "checks": {},
        "physical_evidence": read_json(ROOT / "requirements/requirements.json")["physical_evidence"],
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
    passed = clean_tree and commit_matches and all(check["status"] == "PASS" for check in summary["checks"].values())
    summary["status"] = "PASS" if passed else "FAIL"
    (directory / "regression.json").write_text(json.dumps(summary, indent=2) + "\n")
    print(f"R13 locomotive-regression {summary['status']} for {commit}")
    return int(not passed)


if __name__ == "__main__":
    raise SystemExit(main())
