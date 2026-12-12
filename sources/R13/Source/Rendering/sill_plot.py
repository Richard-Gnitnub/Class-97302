"""Plot the signed-independent outer mismatch from the remeshing-free section checks.

FreeCAD Python sill_plot.py R12.FCStd R13.FCStd verified_profiles.json result.png
"""

import hashlib, json, sys
from pathlib import Path
import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib.ticker import MaxNLocator, FormatStrFormatter


def sha(p):
    with p.open("rb") as f:
        return hashlib.file_digest(f, "sha256").hexdigest()


r12, r13, record, out = map(Path, sys.argv[1:])
d = json.loads(record.read_text())
assert d["original_sha256"] == sha(r12) and d["release_sha256"] == sha(r13)
curves = {}
for label, key in [("R12", "original_sill"), ("R13", "sill")]:
    ends = [d["ends"][e][key] for e in "AB"]
    assert [r["z"] for r in ends[0]] == [r["z"] for r in ends[1]]
    curves[label] = (
        [r["z"] for r in ends[0]],
        [max(abs(v) for r in pair for v in r["step_mm"]) for pair in zip(*ends)],
    )
for name, (x, y) in curves.items():
    assert len(x) == len(y) and len(set(x)) == len(x) and len(x) > 100
fig, ax = plt.subplots(1, 2, figsize=(13.8, 5.2))
fig.patch.set_facecolor("#f8fafb")
fig.subplots_adjust(left=0.075, right=0.97, top=0.75, bottom=0.25, wspace=0.35)
fig.text(
    0.035,
    0.91,
    "97302 Super Slug  /  Cab and bonnet sill",
    fontsize=22,
    weight="bold",
    color="#172d3b",
)
fig.text(
    0.035,
    0.84,
    "Largest lateral step at each model height, across both sides of both ends",
    fontsize=12,
    color="#455b69",
)
for axis in ax:
    axis.set_facecolor("#f8fafb")
    axis.spines[["top", "right"]].set_visible(False)
    axis.spines[["left", "bottom"]].set_color("#aab7bc")
    axis.tick_params(axis="both", colors="#475d69", labelsize=10, length=3)
    axis.grid(axis="y", color="#d7e0e3", linewidth=0.75)
    axis.set_axisbelow(True)
    axis.margins(x=0.01)
    axis.set_xlabel("Height Z (mm)", color="#243e4d")
    axis.set_ylabel("Lateral step (mm)", color="#243e4d")
    axis.set_xlim(14, 25.4)
    axis.set_xticks([14, 16, 18, 20, 22, 24])
    axis.axvline(16, color="#b4bfc5", linestyle=":", lw=1.2)
col = {"R12": "#974e31", "R13": "#1e666a"}
for k in curves:
    x, y = curves[k]
    ax[0].plot(x, y, color=col[k], lw=2.2, label=k)
ax[0].set_title(
    "Matched R12 and R13 sections",
    loc="left",
    fontsize=13,
    color="#213b49",
    weight="bold",
)
ax[0].set_ylim(0, max(curves["R12"][1]) * 1.12)
ax[0].legend(frameon=False, loc="upper right", fontsize=10)
ax[0].yaxis.set_major_locator(MaxNLocator(5))
x, y = curves["R13"]
ax[1].set_title(
    "R13 residual at enlarged vertical scale",
    loc="left",
    fontsize=13,
    color="#213b49",
    weight="bold",
)
ax[1].plot(x, y, color=col["R13"], lw=1.6, marker=".", markersize=2.8)
ax[1].set_ylim(0, max(y) * 1.18 or 0.001)
ax[1].yaxis.set_major_locator(MaxNLocator(5))
ax[1].yaxis.set_major_formatter(FormatStrFormatter("%.3f"))
fig.text(
    0.035,
    0.11,
    "Sections at |X| = 95.44 mm on the cab and 95.58 mm on the bonnet. Each sample uses the outermost shell intersections.",
    fontsize=10,
    color="#455b69",
)
fig.text(
    0.035,
    0.055,
    "At Z = 16.00 mm, R12 measures %.3f mm and R13 measures %.3f mm. The largest sampled R13 residual is %.3f mm."
    % (curves["R12"][1][curves["R12"][0].index(16)], y[x.index(16)], max(y)),
    fontsize=10,
    color="#263d4b",
)
fig.savefig(
    out,
    dpi=160,
    facecolor=fig.get_facecolor(),
    metadata={
        "Source": r13.name,
        "R13_SHA256": d["release_sha256"],
        "Verification_record_SHA256": sha(record),
    },
)
plt.close(fig)
