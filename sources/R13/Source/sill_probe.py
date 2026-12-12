import sys, json, zipfile, pathlib
import FreeCAD as App,Part
from FreeCAD import Vector as V
D=pathlib.Path(__file__).resolve().parent
def brep(path,n):
    with zipfile.ZipFile(path) as f:
        fpath=D/(n+'.brp')
        fpath.write_bytes(f.read(n+'.Shape.brp'))
    shape=Part.Shape();shape.read(str(fpath));return shape
def section(s,x):
    return s.section(Part.Plane(V(x,0,0),V(1,0,0)).toShape(-70,70,-70,70))
def extremes(sec,x,ordinate,vertical=False):
    a,b=(V(x,ordinate,-10),V(x,ordinate,80)) if vertical else (V(x,-45,ordinate),V(x,45,ordinate))
    pts=[v.Point for v in sec.section(Part.makeLine(a,b)).Vertexes]
    if not pts: return ()
    vals=[p.z if vertical else p.y for p in pts]
    return min(vals),max(vals)
if __name__=='__main__':
    r12=D.parent/'r13-inputs/Class97302_Native_Modular_R12.FCStd'
    donor=D.parent/'r13-inputs/Class37_37025_Native_R02.FCStd'
    c=brep(r12,'R12CabA')
    n=brep(r12,'R12DonorBonnetGrilleSeats')
    dn=brep(donor,'Nose_R02_OpenShell');dn.translate(V(-.08,0,0))
    cs=section(c,95.44);ns=section(n,95.58);ds=section(dn,95.58)
    print('Z | R12 cab | R12 bonnet | latest R02 donor')
    for i in range(54,105):
        z=i/4
        print(z,*[tuple(round(v,4) for v in extremes(s,x,z)) for s,x in [(cs,95.44),(ns,95.58),(ds,95.58)]],flush=True)
