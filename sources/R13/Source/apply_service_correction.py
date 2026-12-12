"""Add hidden pivot service clearance on a separate copy of the integrated R13."""
import json,sys
from pathlib import Path
import FreeCAD as App, Part, PartDesign, Spreadsheet, Sketcher, Mesh
import presentation
from interface_patch import apply
source,out,folder=[Path(p).resolve() for p in sys.argv[1:4]]
if source==out or out.exists():raise ValueError('Use distinct new release path')
folder.mkdir(exist_ok=True,parents=True)
doc=App.openDocument(str(source))
print('Reopened',len(doc.Objects),flush=True)
apply(doc)
count=doc.recompute()
issues=[(o.Name,o.State) for o in doc.Objects if set(o.State)&{'Invalid','Error'}]
if issues:raise RuntimeError(issues)
ex=doc.R13ExplodedAssembly
seen={l.LinkedObject.Name for l in ex.Group}
active={o.Name for o in doc.AssembledParts.Group+doc.FinishReferences.Group}
old=presentation.visible_names(source)
print('Verifying exploded sources',len(seen),flush=True)
for n in [s for s in active if s not in seen]:
 if n not in old:raise ValueError('New unmatched exploded part '+n)
print('Writing updated native solids',flush=True)
dst=folder/'corrected_headless.FCStd'
doc.saveAs(str(dst))
App.closeDocument(doc.Name)
print('Preserving presentation',flush=True)
r=presentation.style(source,dst,out)
assert len(presentation.visible_names(out))==len(old)
(folder/'service-native-save.json').write_text(json.dumps({'ordinary_recompute':count,'native_errors':issues,'source':source.name,**r},indent=2)+'\n')
print('Saved verified archive',out,flush=True)
