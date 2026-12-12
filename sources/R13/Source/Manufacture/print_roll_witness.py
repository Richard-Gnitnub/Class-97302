"""Repeat the lower-roll extrema/line-intersection comparison in assembly coordinates."""
from pathlib import Path
import hashlib
import json
import sys
import FreeCAD as App
import Part, PartDesign, Sketcher, Spreadsheet
from print_r13 import native


def run(master, root):
    points={'R13BonnetA':(112.74711511611959,-16.063620471550216,16.596899986267083),
            'R13BonnetB':(-112.71806937535624,-16.065972423957586,16.7572587331136)}
    out=[]
    doc=App.openDocument(str(master.resolve()))
    for n,coords in points.items():
        solid=native(doc.getObject(n));surface=Part.makeCompound(solid.Faces)
        c=App.Vector(*coords)
        extrema=surface.distToShape(Part.Vertex(c))[0]
        # A line with finite ends well away from the discrepancy yields an
        # actual exterior crossing. An intersection point gives a rigorous
        # upper bound for the distance to the trimmed boundary.
        ray=App.Vector(0,1,0)
        section=solid.section(Part.makeLine(c-2*ray,c+2*ray))
        crossing=min((v.Point for v in section.Vertexes),key=lambda p:(p-c).Length)
        dist=(crossing-c).Length
        out.append({'part':n,'world_probe_xyz_mm':list(c),'native_Y_axis_intersection_xyz_mm':list(crossing),
                    'native_extrema_result_mm':extrema,'distance_upper_bound_mm':dist,'criterion_mm':.035,
                    'result':'PASS' if dist<.035 else 'FAIL'})
    if any(x['result']!='PASS' for x in out):raise ValueError(out)
    record={'source_sha256':hashlib.sha256(master.read_bytes()).hexdigest(),
            'purpose':'Recheck two anomalous edge extrema seen during the independent bonnet BREP round-trip tessellation. Coordinates identify those earlier measured facet centroids in the same native frame.',
            'measurements':out}
    (root/'Lower_roll_distance_witnesses.json').write_text(json.dumps(record,indent=2)+'\n')
    App.closeDocument(doc.Name)


if __name__=='__main__':
    run(Path(sys.argv[1]),Path(sys.argv[2]))
