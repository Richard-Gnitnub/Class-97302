"""Extract the matched A-end right-hand bridge fixing and chassis thumb-sized trial."""
from pathlib import Path
import sys,json
from print_r13 import native,crop,write_mesh,App


def extract(doc, root, rows):
    for n,b,label in [('Chassis_A_Final',[69,8.4,14.95,79.6,15.55,20.05],'Chassis'),
                      ('R11RevisedPivot_Bridge_A',[70.3,8.4,19.95,78.4,14.05,30.05],'Bridge')]:
        part=crop(native(doc.getObject(n)),b)
        if len(part.Solids)!=1:
            raise ValueError("Expected a single service coupon from "+n)
        write_mesh(root,'R13_Mount_A_Right_'+label,part,n,
                   'R13 matched 11.75 mm-centre bridge/chassis fixing, A end, +Y leg and nut trap',
                   'Fit_mechanism',rows)

if __name__=='__main__':
    source,dest,record=map(Path,sys.argv[1:])
    doc=App.openDocument(str(source.resolve()));rows=[];extract(doc,dest,rows)
    record.write_text(json.dumps(rows,indent=2))
    App.closeDocument(doc.Name)
