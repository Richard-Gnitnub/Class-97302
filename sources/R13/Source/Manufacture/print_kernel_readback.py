"""Check mesh-kernel flags on fitted end bodies and all revised fit specimens.

The binary kernel tests use tolerances. Each reported pair is independently
classified against the original IEEE-754 STL vertices using rational arithmetic.
"""
from pathlib import Path
import argparse, json, hashlib, struct
from collections import Counter
import FreeCAD
import Mesh
import numpy as np
from print_triangle_intersection import exact_intersection
from print_seams import STL

def check(p):
    mesh=Mesh.Mesh(str(p));raw=np.fromfile(p,dtype=STL,offset=84)['vertices'].astype(float)
    flags=mesh.getSelfIntersections();counts=Counter();actual=[]
    for i,j,p0,p1 in flags:
        r=exact_intersection(raw[i],raw[j]);counts[r['kind']]+=1
        if r['kind'] in ('proper_intersection','coplanar_area','nonshared_point_contact'):
            actual.append({'triangles':[int(i),int(j)],'exact':r,'location_mm':list(p0)})
    return {'stl':p.name,'sha256':hashlib.sha256(p.read_bytes()).hexdigest(),'facets':mesh.CountFacets,
            'kernel_pairs':len(flags),'exact_classification':dict(counts),'confirmed':actual,
            'result':'FAIL' if actual else 'PASS'}
if __name__=='__main__':
    p=argparse.ArgumentParser();p.add_argument('output',type=Path);p.add_argument('files',nargs='+',type=Path);a=p.parse_args()
    rows=[]
    for path in a.files:
        item=check(path);rows.append(item);print(item['stl'],item['result'],item['kernel_pairs'],len(item['confirmed']),flush=True)
        a.output.write_text(json.dumps(rows,indent=2)+'\n')
