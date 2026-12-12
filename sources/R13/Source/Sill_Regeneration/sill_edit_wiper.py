"""Locate the first changed wire representation in the nominal parameter round trip."""
import json,sys
from pathlib import Path
import FreeCAD as A,Part,PartDesign,Sketcher,Spreadsheet,Mesh
file,folder=map(Path,sys.argv[1:]);d=A.openDocument(str(file.resolve()))
targets=['R13SillReliefLoftPlusY','R13SillReliefLoftMinusY','R13CabA_PlusYCut','R13CabA','R13CabWithWiperSeats','R13CabWithReceiverSlots']
drills=d.R13WiperDrills.Shape.Solids;rows={}
for label,value in [('saved',None),('trial',.05),('restore',0.0)]:
 if value is not None:d.R13SillSettings.LateralAllowance=value;d.recompute()
 rows[label]={n:d.getObject(n).Shape.Volume for n in targets}
rec={'parent_path':targets,'R13WiperDrills_bounds_xyz_mm':[[v for v in [r.BoundBox.XMin,r.BoundBox.XMax,r.BoundBox.YMin,r.BoundBox.YMax,r.BoundBox.ZMin,r.BoundBox.ZMax]] for r in drills],'native_default_volumes_mm3':rows}
A.closeDocument(d.Name)
(folder/'parent-trace.json').write_text(json.dumps(rec,indent=2))
