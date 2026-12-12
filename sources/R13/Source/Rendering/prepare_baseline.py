"""Tessellate the R12 native master for fresh, matched R12 views."""

import sys
from pathlib import Path
import FreeCAD, Part, PartDesign, Sketcher, Spreadsheet

from render_comparison import extract

model, cache = map(lambda s: Path(s).resolve(), sys.argv[1:3])
extract(model, "before", cache, None)
