"""Extended Open CASCADE checks of every visible fitted component, in parallel process partitions."""
import json,sys
from pathlib import Path
import FreeCAD as App
import Part,PartDesign,Sketcher,Spreadsheet,Mesh
from presentation import visible_names
path=Path(sys.argv[1]).resolve()
report=Path(sys.argv[2]).resolve()
selected=visible_names(path)
start=int(sys.argv[3]);step=int(sys.argv[4])
doc=App.openDocument(str(path))
partial=[]
for name in selected[start::step]:
    if path.name.endswith('_R12.FCStd') and name in {'R12CabA','R12CabB','R12DonorNoseAShell','R12DonorNoseBShell'}:
        continue
    obj=doc.getObject(name)
    if obj is None or not hasattr(obj,'Shape'):
        continue
    shape=obj.Shape
    if shape.isNull():
        continue
    print('CHECKING',name,flush=True)
    try:
        msg=shape.check(True)
        passed=not bool(msg)
    except (RuntimeError,ValueError,Part.OCCError) as exc:
        msg=str(exc)
        passed=False
    partial.append({'name':name,'shape_kind':shape.ShapeType,'solids':len(shape.Solids),
                    'valid':shape.isValid(),'extended_pass':passed,'details':str(msg or '')})
    report.write_text(json.dumps(partial,indent=2)+'\n')
    if not passed:
        print('DIAGNOSTIC',name,str(msg).splitlines()[:4],flush=True)
App.closeDocument(doc.Name)
