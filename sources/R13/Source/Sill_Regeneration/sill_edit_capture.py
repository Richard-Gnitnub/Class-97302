import FreeCAD as A,Part,PartDesign,Sketcher,Spreadsheet,Mesh
import json,sys,hashlib
from pathlib import Path
src,out=(Path(i).resolve() for i in sys.argv[1:]); out.mkdir(exist_ok=True)
def sha(p):return hashlib.sha256(p.read_bytes()).hexdigest()
orig=sha(src);d=A.openDocument(str(src)); print('open',flush=True)
record={'sha256':orig,'FreeCAD':A.Version(),'OCCT':Part.OCC_VERSION,'sequence':[]}
def capture(label):
 print(label,flush=True);row={'condition':label,'allowance_mm':d.R13SillSettings.LateralAllowance.Value,'state_errors':[o.Name for o in d.Objects if set(o.State)&{'Invalid','Error'}]}
 for n in ('R13RetainedCabA','R13RetainedCabB','R13CabA_PlusYCut','R13CabA','R13CabWithReceiverSlots','R13SillReliefLoftPlusY','R13SillReliefLoftMinusY'):
  s=d.getObject(n).Shape
  if n in ('R13RetainedCabA','R13RetainedCabB'):s.exportBrep(str(out/f'{label}_{n}.brp'))
  row[n]={'volume':s.Volume,'topology':[len(s.Solids),len(s.Shells),len(s.Faces),len(s.Edges),len(s.Vertexes)],'ordinary_valid':s.isValid()}
 record['sequence'].append(row);(out/'capture.json').write_text(json.dumps(record,indent=2))
for n in ('R13BonnetA','R12_Finish_Glazing_A_MinusY_Driver','R12_Finish_Glazing_A_PlusY_ForwardQuarter','R12_Finish_Glazing_A_Front_Centre','R12_Finish_Glazing_A_MinusY_Door'):
 s=d.getObject(n).Shape;s.exportBrep(str(out/(n+'.brp')))
capture('saved')
d.recompute(); d.recompute([d.getObject(pre+e) for e in 'AB' for pre in ('R13RetainedCab','R13Bonnet')],True);capture('forced_tip_recompute')
for i in (1,2):
 for label,amount in [('trial',.05),('restore',0.0)]:
  setattr(d.R13SillSettings,'LateralAllowance',amount);count=d.recompute()
  capture(f'{label}{i}');record['sequence'][-1]['recomputed_feature_count']=count
A.closeDocument(d.Name);record['source_unchanged']=sha(src)==orig;(out/'capture.json').write_text(json.dumps(record,indent=2)+'\n')
