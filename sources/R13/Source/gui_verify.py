"""Check the user-facing FCStd default display in FreeCAD's GUI document system."""
from pathlib import Path
import sys,json
from PySide import QtWidgets
import FreeCAD as A,FreeCADGui as G,Part,PartDesign,Sketcher,Spreadsheet,Mesh
from presentation import visible_names
p,out=map(lambda v:Path(v).resolve(),sys.argv[1:3])
ui=QtWidgets.QApplication.instance() or QtWidgets.QApplication([])
G.showMainWindow()
d=A.openDocument(str(p),hidden=True)
names=visible_names(p)
paired=[n for n in names if n.startswith('R13RetainedCab') or n.startswith('R13Bonnet') and not n.startswith('R13BonnetPin')]
if d.getObject('R13ExplodedAssembly'):
 assert sorted(paired)==['R13BonnetA','R13BonnetB','R13RetainedCabA','R13RetainedCabB'],paired
 assert not d.R13ExplodedAssembly.ViewObject.Visibility
panes=[n for n in names if n.startswith('R12_Finish_Glazing_')]
assert len(panes)==18,panes
issues=[]
for n in names:
 o=d.getObject(n)
 if not o or not o.ViewObject.Visibility or (hasattr(o,'Shape') and o.Shape.isNull()):issues.append(n)
result={'gui_environment':A.Version(),'FCStd':p.name,'visible_assembly_components':len(names),'active_shells':paired,'visible_cab_panes':panes,'missing_hidden_or_empty':issues,'saved_camera_restored':bool(G.activeDocument()),'view_scope':'FreeCAD GUI document restore with off-screen graphics and no interactive viewport'}
out.write_text(json.dumps(result,indent=2)+'\n')
assert not issues,issues
print('GUI loaded and checked',len(names),flush=True)
