"""Establish the range of the trim re-parameterisation and measure geometric instead of parameter distances."""
import sys,json
from pathlib import Path
import FreeCAD as App, Part,numpy as np
w=Path(sys.argv[1])
def sh(label):
 s=Part.Shape();s.read(str(w/(label+'_R13RetainedCabA.brp')));return s
def box(e):
 b=e.optimalBoundingBox(False,False);return [getattr(b,n) for n in ('XMin','XMax','YMin','YMax','ZMin','ZMax')]
a,b=sh('saved'),sh('restore1');aa,bb=a.Edges,b.Edges
p,q=np.array([box(e) for e in aa]),np.array([box(e) for e in bb])
ids=np.max(np.abs(p[:,None,:]-q[None,:,:]),axis=2).argmin(axis=1)
rows=[]
for i,j in enumerate(ids):
 ea,eb=aa[i],bb[j]
 xa,xb=[[e.valueAt(e.FirstParameter+k*(e.LastParameter-e.FirstParameter)/12) for k in range(13)] for e in (ea,eb)]
 d=min(max(u.distanceToPoint(v) for u,v in zip(xa,yy)) for yy in (xb,xb[::-1]))
 if d>1e-9:
  m=max(max(e.distToShape(Part.Vertex(k))[0] for k in vv) for e,vv in ((eb,xa),(ea,xb)))
  rows.append({'edge_indices_1_based':[i+1,int(j)+1],'type':ea.Curve.TypeId,'bounds_mm':p[i].tolist(),'normalised_parameter_sample_max_mm':d,'sample_to_opposite_trim_max_mm':m,'saved_parameter_range':[ea.FirstParameter,ea.LastParameter],'restored_parameter_range':[eb.FirstParameter,eb.LastParameter],'stored_edge_tolerances_mm':[ea.getTolerance(0),eb.getTolerance(0)]})
(w/'trim-parameters.json').write_text(json.dumps({'normalised_parameter_discrepancy_trigger_mm':1e-9,'paired_native_edge_count':len(aa),'flagged_edges':rows},indent=2))
