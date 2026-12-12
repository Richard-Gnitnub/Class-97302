"""Exact native cuts both ways, restored strict checks and geometric vertex bijection."""
import FreeCAD as App,Part,json,sys
from pathlib import Path
import numpy as np
w=Path(sys.argv[1]);end=sys.argv[2]
def load(p):
 s=Part.Shape();s.read(str(w/(p+'_R13RetainedCab'+end+'.brp')));return s
a,b=load('saved'),load('restore1')
def boolean(source,target):
 s=source.cut(target)
 return {'null':s.isNull(),'solid_count':len(s.Solids),'face_count':len(s.Faces),'volume_mm3':s.Volume,'positive_solid_volumes_mm3':[ss.Volume for ss in s.Solids]}
def strict(s):
 try:return s.check(True) or 'PASS'
 except Exception as ex:return str(ex)
def xyz(s):return np.array([list(v.Point) for v in s.Vertexes])
ax,bx=xyz(a),xyz(b)
ds=np.linalg.norm(ax[:,None,:]-bx[None,:,:],axis=2);idx=ds.argmin(axis=1)
record={'end':end,'all_vertices_have_unique_partner':len(set(map(int,idx)))==len(ax)==len(bx),'max_vertex_distance_mm':max(ds.min(axis=1).max(),ds.min(axis=0).max()),'ordinary':[a.isValid(),b.isValid()],'restored_extended':strict(b)}
print('start cuts',end,flush=True)
record['saved_minus_restored']=boolean(a,b);print(record['saved_minus_restored'],flush=True)
record['restored_minus_saved']=boolean(b,a);print(record['restored_minus_saved'],flush=True)
(w/('comparison-'+end+'.json')).write_text(json.dumps(record,indent=2))
