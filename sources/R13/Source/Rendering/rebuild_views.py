"""Produce R13 images from the saved R12 and R13 native masters.

Python rebuild_views.py R12.FCStd R13.FCStd scratch output --cad-python /path/to/fc-python
  --blender /path/to/blender [--r12-cache /path/to/verified/R12/mesh/cache]

The bundled camera reference records the released R12 end views. An optional cached
R12 render saves rendering time when its native file SHA matches.
"""

import argparse, hashlib, json, shutil, subprocess, sys
from pathlib import Path


def sha(p):
    with p.open("rb") as f:
        return hashlib.file_digest(f, "sha256").hexdigest()


def cmd(args, log):
    with log.open("w") as f:
        subprocess.run(
            [str(x) for x in args], stdout=f, stderr=subprocess.STDOUT, check=True
        )


parser = argparse.ArgumentParser(description=__doc__)
for arg in ("r12", "r13", "scratch", "output"):
    parser.add_argument(arg, type=Path)
for arg in ("cad-python", "blender"):
    parser.add_argument("--" + arg, required=True, type=Path)
parser.add_argument(
    "--r12-cache",
    type=Path,
    help="R12 after directory from the matched R12 release render, containing its original PNGs and camera record",
)
parser.add_argument(
    "--reuse-meshes",
    nargs=2,
    type=Path,
    metavar=("MESH_DIR", "BREP_INDEX"),
    help="Optional prior mesh cache with exact transformed BREP fingerprints.",
)
parser.add_argument(
    "--profile-record",
    type=Path,
    help="Verified native section measurements for the supplementary sill chart.",
)
a = parser.parse_args()
root = Path(__file__).resolve().parent
cache = a.scratch.resolve()
cache.mkdir(parents=True, exist_ok=True)
before = cache / "before"
before.mkdir(exist_ok=True)
directory = cache / "after"
directory.mkdir(exist_ok=True)
a.output.mkdir(parents=True, exist_ok=True)
if a.r12_cache:
    old = a.r12_cache.resolve()
    assert json.loads((old / "model.json").read_text())["sha256"] == sha(a.r12)
    shutil.copy2(old / "model.json", before / "model.json")
else:
    old = before
    cmd(
        [a.cad_python, root / "prepare_baseline.py", a.r12.resolve(), cache],
        cache / "r12_extract.log",
    )
    cmd(
        [
            a.blender,
            "-b",
            "--factory-startup",
            "--python-exit-code",
            "3",
            "--python",
            root / "render_views.py",
            "--",
            old,
            before,
            "baseline",
        ],
        cache / "r12_render.log",
    )
cmd(
    [
        a.cad_python,
        root / "prepare_views.py",
        a.r13.resolve(),
        directory,
        *(a.reuse_meshes or []),
    ],
    cache / "extract.log",
)
for mode in ["comparison", "assembly", "exploded", "bonnet", "receiver"]:
    cmd(
        [
            a.blender,
            "-b",
            "--factory-startup",
            "--python-exit-code",
            "3",
            "--python",
            root / "render_views.py",
            "--",
            old,
            directory,
            mode,
        ],
        cache / (mode + ".log"),
    )
cmd(
    [sys.executable, root / "finish_views.py", old, directory, a.output.resolve()],
    cache / "finish.log",
)

record = a.output / "Class97302_R13_Render_Record.json"
verification = a.output.parent / "Verification"
if verification.is_dir():
    record.replace(verification / record.name)
if a.profile_record:
    cmd(
        [
            a.cad_python,
            root / "sill_plot.py",
            a.r12.resolve(),
            a.r13.resolve(),
            a.profile_record.resolve(),
            (a.output / "Class97302_R13_Sill_Sections.png").resolve(),
        ],
        cache / "sill_plot.log",
    )
