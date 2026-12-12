"""Trace the original quarter-light failure and measure the repaired vertex neighbourhood."""
import collections
import hashlib
import json
from pathlib import Path
import sys
import zipfile
import FreeCAD as App
import Part

def shape(archive,name):
    s=Part.Shape()
    s.importBrepFromString(archive.read(name+".Shape.brp").decode())
    return s

def strict(s):
    try:
        s.check(True)
        return {}
    except Exception as ex:
        return dict(collections.Counter(str(ex).splitlines()[1:]))

def neighbourhood(s):
    vertices=[(v.Point,v.getTolerance(0)) for v in s.Vertexes]
    indices=[i for i,(p,tol) in enumerate(vertices)
             if 89.45<p.x<90.7 and 15.0<abs(p.y)<17 and 41.7<p.z<42.6]
    pairs=[]
    for offset,i in enumerate(indices):
        p,tol=vertices[i]
        for j in indices[:offset]:
            q,other=vertices[j]
            distance=p.distanceToPoint(q)
            if distance<=tol+other:
                pairs.append(dict(vertices=[i+1,j+1],xyz_mm=[list(p),list(q)],
                                  tolerance_mm=[tol,other],separation_mm=distance))
    return dict(global_vertex_count=len(vertices), local_vertex_count=len(indices),
                maximum_local_vertex_tolerance_mm=max(vertices[i][1] for i in indices),
                overlapping_distinct_vertex_envelopes=pairs)

def main(r12,r13,out):
    record=dict(baseline=r12.name,release=r13.name,
                cad_kernel=Part.OCC_VERSION,freecad=App.Version(),
                method="Threshold comparison uses each vertex's stored OCCT tolerance. Extended argument checking is recorded separately.")
    with zipfile.ZipFile(r12) as archive:
        record['R12_branch_before_aperture_cuts']={name:strict(shape(archive,name)) for name in
            ("CabASideRecesses","CabAPaintedMount0","CabAPaintedMount1","CabAPaintedMount2","CabAPaintedMount3")}
        record['R12_cab']=neighbourhood(shape(archive,"R12CabA"))
    with zipfile.ZipFile(r13) as archive:
        for name in ("CabAPaintedMount3","CabAClearApertures","R13CabA","R13CabWithReceiverSlots"):
            s=shape(archive,name)
            record["R13_"+name]={"strict_error_counts":strict(s),**neighbourhood(s)}
    record["r13_sha256"]=hashlib.sha256(r13.read_bytes()).hexdigest()
    out.write_text(json.dumps(record,indent=2)+"\n")
if __name__=="__main__":
    main(*map(Path,sys.argv[1:]))
