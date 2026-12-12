"""Replay installed native interfaces on the reopened delivered model."""
import hashlib,json,sys,time
from pathlib import Path
import FreeCAD as App, Part, PartDesign, Sketcher, Spreadsheet
sys.path.insert(0,str(Path(__file__).resolve().parent))
import interfaces
source,out=map(lambda p:Path(p).resolve(),sys.argv[1:3])
original=hashlib.sha256(source.read_bytes()).hexdigest()
doc=App.openDocument(str(source))
print('Opened; recomputing accumulated changed properties',flush=True)
changed=doc.recompute()
print('Verifying end fittings, panes and all five wheel settings',flush=True)
r=interfaces.verify(doc,sys.argv[3] if len(sys.argv)>3 else "AB")
r['master_name']=source.name
r['master_sha256']=original
if original!=hashlib.sha256(source.read_bytes()).hexdigest():raise ValueError('Model bytes changed while its open document was being verified')
r['recompute_count']=changed
r['native_kernel']=Part.OCC_VERSION
r['pass']=all(row['single_valid_solid'] for end in r['ends'].values() for row in end['glazing'].values()) and not r['unintended_intersections']
out.write_text(json.dumps(r,indent=1)+'\n')
print('Saved, pass:',r['pass'],flush=True)
for end,details in r['ends'].items():
 print(end,'wheels',details['wheel_minimum'],flush=True)
 print(end,'glazing gap',min(p['pairs'][0]['distance_mm'] for p in details['glazing'].values()),flush=True)
for e,kind,row in r['unintended_intersections']: print(e,kind,row,flush=True)
App.closeDocument(doc.Name)
