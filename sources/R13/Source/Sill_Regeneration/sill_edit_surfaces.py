"""Compare analytic face and edge supports at matched native parameters and installed interfaces."""
import FreeCAD as A,Part,numpy as np
import json,sys,collections
from pathlib import Path
w=Path(sys.argv[1])
def sh(n):
 s=Part.Shape();s.read(str(w/(n+'.brp')));return s
def corners(o):
 b=o.optimalBoundingBox(False,False)
 return [getattr(b,n) for n in ('XMin','XMax','YMin','YMax','ZMin','ZMax')]
def matching(aa,bb):
 ag,bg=np.array([corners(f) for f in aa]),np.array([corners(f) for f in bb]);dist=np.max(np.abs(ag[:,None,:]-bg[None,:,:]),axis=2)
 idx=dist.argmin(axis=1)
 return idx,{'count_A':len(aa),'count_B':len(bb),'max_box_ordinate_difference_mm':np.max(dist[np.arange(len(aa)),idx]),'one_to_one':len(aa)==len(bb)==len(set(map(int,idx)))}
def mapped(a,b):
 rows={}
 for kind,items_b in [('edges',b.Edges),('faces',b.Faces)]:
  aa=a.Edges if kind=='edges' else a.Faces
  ids,r=matching(aa,items_b);n=0;diff=[];pr=[];unmatched=[];skipped=0
  for i,j in enumerate(ids):
   f,g=aa[i],items_b[j]
   if kind=='edges':
    if f.Curve.TypeId!=g.Curve.TypeId:unmatched.append([i,int(j)]);continue
    uf=[f.FirstParameter,f.LastParameter];ug=[g.FirstParameter,g.LastParameter];pr.append(np.max(np.abs(np.array(uf)-ug)))
    # Use each edge's normalised curve parameter; compare both orientations.
    pp=[[ee.valueAt(ee.FirstParameter+(ee.LastParameter-ee.FirstParameter)*k/10) for k in range(11)] for ee in (f,g)]
    diff.append(min(max((x-y).Length for x,y in zip(pp[0],p)) for p in (pp[1],pp[1][::-1])));n+=11
   else:
    if f.Surface.TypeId!=g.Surface.TypeId:unmatched.append([i,int(j)]);continue
    rr=f.ParameterRange;ss=g.ParameterRange;pr.append(np.max(np.abs(np.array(rr)-ss)))
    dc=[]
    for i0 in range(1,8):
     for k0 in range(1,8):
      u=rr[0]+(rr[1]-rr[0])*i0/8;v=rr[2]+(rr[3]-rr[2])*k0/8
      if not f.isPartOfDomain(u,v):continue
      dc.append((f.valueAt(u,v)-g.valueAt(u,v)).Length)
    if dc:diff.append(max(dc));n+=len(dc)
    else:skipped+=1
  r.update(evaluation_points=n, max_geometric_sample_distance_mm=max(diff),max_parameter_interval_change=max(pr),analytic_type_mismatches=unmatched,faces_without_grid_interior=skipped)
  rows[kind]=r
 return rows
def profile(c,b):
 V=A.Vector
 cabx=c.optimalBoundingBox(False,False).XMax
 # cab receivers are aft of the front joint plane, so the maximum is the panel joint.
 nose_station=95.58
 rows={}
 for z in [14.12,14.5,15.,16.,17.,18.,20.,24.5]:
  def ex(s,x):
   sec=s.section(Part.makeLine(V(x,-25,z),V(x,25,z))); yy=[v.Point.y for v in sec.Vertexes]
   return [min(yy),max(yy)]
  cvals=ex(c,95.44);nvals=ex(b,nose_station);rows[str(z)]={'cab_y_mm':cvals,'bonnet_y_mm':nvals,'step_mm':[v-w for v,w in zip(cvals,nvals)]}
 return {'joint_plane_x_mm':cabx,'sill_rows':rows}
bon=sh('R13BonnetA');names=['saved','trial1','restore1','restore2']
shapes={n:sh(n+'_R13RetainedCabA') for n in names}
r={'analytic_parent_comparisons':{},'sills':{},'glazing':{}}
for label in ['restore1','restore2']:
 print('surfaces',label,flush=True);r['analytic_parent_comparisons'][label]=mapped(shapes['saved'],shapes[label])
for label in names:
 print('profiles',label,flush=True);r['sills'][label]=profile(shapes[label],bon)
for label in ['saved','restore1']:
 print('panes',label,flush=True);r['glazing'][label]={}
 for p in sorted(w.glob('R12_Finish_Glazing_A_*.brp')):
  s=sh(p.stem);cab=shapes[label]
  r['glazing'][label][p.stem]={'clearance_mm':s.distToShape(cab)[0],'common_mm3':s.common(cab).Volume}
(w/'surfaces.json').write_text(json.dumps(r,indent=2)+'\n')
