"""Compare independent native rebuild to the delivered editable master."""
import hashlib,json,sys
from pathlib import Path
import FreeCAD as App, Part, PartDesign, Spreadsheet, Sketcher, Mesh
from presentation import visible_names
from sill_probe import extremes

def file_hash(p):
 with p.open('rb') as f:
  return hashlib.file_digest(f,'sha256').hexdigest()

def measure(p):
 doc=App.openDocument(str(p))
 try:
  doc.recompute()
  active=set(visible_names(p))
  native_errors=[o.Name for o in doc.Objects if set(o.State)&{'Invalid','Error'}]
  out={'sha256':file_hash(p),'object_count':len(doc.Objects),'exploded_link_count':len(doc.R13ExplodedAssembly.Group),'visible':sorted(active),'native_errors':native_errors,'ends':{}}
  for end,sign in [('A',1),('B',-1)]:
   get=lambda n:Part.getShape(doc.getObject(n),transform=True)
   cab,bon,bridge,chassis=[get(n) for n in ['R13RetainedCab'+end,'R13Bonnet'+end,'R11RevisedPivot_Bridge_'+end,'Chassis_'+end+'_Final']]
   ca=extremes(cab,95.44*sign,16,False); bo=extremes(bon,95.58*sign,16,False)
   out['ends'][end]={'solid_counts':[len(s.Solids) for s in (cab,bon,bridge,chassis)],'valid':[s.isValid() for s in (cab,bon,bridge,chassis)],'Z16_lower_step_mm':[a-b for a,b in zip(ca,bo)],'bridge_to_cab_mm':bridge.distToShape(cab)[0],'bonnet_to_chassis_mm':bon.distToShape(chassis)[0],'cab_maxY_mm':cab.BoundBox.YMax,'bonnet_maxY_mm':bon.BoundBox.YMax}
  return out
 finally:
  App.closeDocument(doc.Name)

base,rep,out=[Path(a).resolve() for a in sys.argv[1:]]
a,b=measure(base),measure(rep)
assert a['visible']==b['visible'] and a['exploded_link_count']==b['exploded_link_count']==220
assert a['object_count']==b['object_count'] and not (a['native_errors'] or b['native_errors'])
for e in 'AB':
 x,y=a['ends'][e],b['ends'][e]
 assert x['solid_counts']==y['solid_counts']==[1]*4 and all(y['valid'])
 for c in ('bridge_to_cab_mm','bonnet_to_chassis_mm','cab_maxY_mm','bonnet_maxY_mm'):
  assert abs(x[c]-y[c])<1e-6,(e,c,x[c],y[c])
 assert all(abs(u-v)<1e-6 for u,v in zip(x['Z16_lower_step_mm'],y['Z16_lower_step_mm']))
for x in [a,b]:x['visible_part_count']=len(x.pop('visible'))
out.write_text(json.dumps({'pass':True,'method':'Rebuilt independently from the frozen R12 with the supplied repair macro and native R13 construction scripts. Reopened both full assemblies and compared the fitted object identities, matching exploded links, native error states, both-end sill, bridge/chassis interfaces and external extents.','release':a,'independent_rebuild':b},indent=2)+'\n')
print('Independent rebuild matches final native components on both ends.',flush=True)
