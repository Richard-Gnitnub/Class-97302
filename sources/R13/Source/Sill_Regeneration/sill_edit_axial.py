"""Measure the axial separation along two actual solid joining edges at each level."""
import sys,json
from pathlib import Path
import FreeCAD as A,Part
w=Path(sys.argv[1]);V=A.Vector
def read(path):
 s=Part.Shape();s.read(str(path));return s
nose=read(w/'R13BonnetA.brp');out={}
for name in ('saved','trial1','restore1','restore2'):
 cab=read(w/(name+'_R13RetainedCabA.brp'));rows=[]
 for z in (16.,17.,18.,20.):
  for y in (-16.6,16.6):
   ln=Part.makeLine(V(94.5,y,z),V(96.5,y,z))
   cp=[v.Point.x for v in cab.common(ln).Vertexes];bp=[v.Point.x for v in nose.common(ln).Vertexes]
   if cp and bp:rows.append({'y_mm':y,'z_mm':z,'last_cab_x_mm':max(cp),'first_bonnet_x_mm':min(bp),'axial_gap_mm':min(bp)-max(cp)})
 out[name]=rows
(w/'axial.json').write_text(json.dumps(out,indent=2))
