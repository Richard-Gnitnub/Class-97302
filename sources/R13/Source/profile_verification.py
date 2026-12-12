"""Compare the delivered master to the frozen R12 along matched section rays."""
import sys,hashlib,json
from pathlib import Path
import FreeCAD as A, Part, PartDesign, Sketcher, Spreadsheet, Mesh
from sill_probe import section,extremes

def curve(shape,x,ordlist,v=False):
 return {str(z):extremes(shape,x,z,v) for z in ordlist}

def line_profile(c,n,sign):
 zs=[round(14.08+i*.10,2) for i in range(113)]+[14.12,14.25,15,16,17,18,20,24.52]
 zs=sorted(set(zs))
 ca=curve(c,sign*95.44,zs); no=curve(n,sign*95.58,zs)
 return [{'z':z,'cab_y':ca[str(z)],'bonnet_y':no[str(z)],'step_mm':[a-b for a,b in zip(ca[str(z)],no[str(z)])]} for z in zs]
def compare(p,q):
 out={}
 for end,sign in [('A',1),('B',-1)]:
  cab,bon=p[end]; nc,nb=q[end]
  section_rows={'cab':[],'bonnet':[]}
  for k,s1,s2,stations in [('cab',cab,nc,[66,77.5,84,88.5,91,94.5,95.44]),('bonnet',bon,nb,[95.58,97,103,109,113])]:
   for x0 in stations:
    x=sign*x0
    ss1,ss2=s1,s2
    for v,vs in [(True,[-14,-10,-5,0,5,10,14]),(False,[26,30,35,38,40,43,46])]:
     for f in vs:
      a,b=extremes(ss1,x,f,v),extremes(ss2,x,f,v)
      if (not a) != (not b):
       section_rows[k].append({'station_x':x,'ray':'vertical' if v else 'transverse','ordinate':f,'source':a,'current':b,'mismatch':'exterior opening changed'})
      if a and b:
       points=[a[1]-b[1]] if v else [a[i]-b[i] for i in (0,1)]
       section_rows[k].append({'station_x':x,'ray':'vertical' if v else 'transverse','ordinate':f,'delta_mm':points})
  lines=line_profile(nc,nb,sign)
  out[end]={'original_sill':line_profile(cab,bon,sign),'sill':lines,'largest_sampled_lower_step_mm':max(abs(a) for r in lines for a in r['step_mm']),'at_z16_mm':next(r['step_mm'] for r in lines if r['z']==16),'upper_profile_rays':section_rows}
 return out
def main(r12,r13,out):
 def read(path,names):
  d=A.openDocument(str(path)); result={e:tuple(Part.getShape(d.getObject(n+e+s),transform=True).copy() for n,s in names) for e in ['A','B']};A.closeDocument(d.Name);return result
 p=read(r12,[('R12Cab',''),('R12DonorNose','Shell')]);q=read(r13,[('R13RetainedCab',''),('R13Bonnet','')])
 raw=compare(p,q)
 out.write_text(json.dumps({'method':'Direct native three-dimensional ray-to-solid intersections on the fitted shells. Vertical rays use the highest exterior crossing. Transverse rays use both outermost crossings. Sections can intersect window or grille openings. Manufacturing features inside the exterior do not define the visible contour.','original_sha256':hashlib.sha256(r12.read_bytes()).hexdigest(),'release_sha256':hashlib.sha256(r13.read_bytes()).hexdigest(),'ends':raw},indent=2)+'\n')
if __name__=='__main__':main(*[Path(p).resolve() for p in sys.argv[1:]])
