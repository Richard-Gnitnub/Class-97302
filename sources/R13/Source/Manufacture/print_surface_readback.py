"""Independent spot checks of the four end shells against the saved native boundary."""
from pathlib import Path
import argparse, hashlib, json, math, struct
import FreeCAD as App, Part, PartDesign, Sketcher, Spreadsheet
import numpy as np
from print_seams import STL
from print_r13 import native

def run(master,root):
    rows=json.loads((root/'Meshes_all.json').read_text())['files']
    objects={r['part']:r for r in rows}
    doc=App.openDocument(str(master.resolve()));out=[]
    for n in ['R13RetainedCabA','R13RetainedCabB','R13BonnetA','R13BonnetB']:
        r=objects[n];path=root/r['file']; data=path.read_bytes();count=struct.unpack_from('<I',data,80)[0]
        s=native(doc.getObject(r['source']))
        delta=App.Vector(*r['translation_mm'])
        surface=Part.makeCompound(s.Faces)
        values=[];witnesses=[]
        # Whole-shell samples and targeted samples from both donor shoulders.
        # Read the released STL back into the native assembly reference frame.
        facets=[]
        indices={round((count-1)*k/63) for k in range(64)}
        shoulder_count=0
        if 'Bonnet' in n:
            xyz=np.frombuffer(data,offset=84,dtype=STL)['vertices'].mean(1)-np.array(tuple(delta))
            for hand in (-1,1):
                choice=np.flatnonzero((hand*xyz[:,1]>16.0)&(xyz[:,2]>33.82)&(xyz[:,2]<34.35)&(np.abs(xyz[:,0])<112.8))
                sample=np.unique(np.linspace(0,len(choice)-1,96).astype(int))
                indices.update(int(choice[i]) for i in sample)
                shoulder_count+=len(sample)
        for ix in sorted(indices):
            values12=struct.unpack_from('<12fH',data,84+50*ix)[3:12]
            pts=[App.Vector(*values12[n:n+3])-delta for n in (0,3,6)]
            facets.append([ix,pts])
        for ix,pts in facets:
            centre=(pts[0]+pts[1]+pts[2])/3
            dist=surface.distToShape(Part.Vertex(centre))[0]
            if dist>.020:
                # On a tightly bounded B-spline strip, OCCT's extrema search
                # occasionally returns the nearest edge. An actual line/skin
                # intersection gives an independent upper bound on distance.
                original=dist
                normal=(pts[1]-pts[0]).cross(pts[2]-pts[0]);normal.normalize()
                for direction in (normal,App.Vector(0,1,0),App.Vector(0,0,1),App.Vector(1,0,0)):
                    segment=Part.makeLine(centre-direction*.4,centre+direction*.4)
                    crossing=s.section(segment)
                    if not crossing.Vertexes: continue
                    point=min((v.Point for v in crossing.Vertexes),key=lambda p:(p-centre).Length)
                    distance=(point-centre).Length
                    if distance<dist:
                        dist=distance
                        witnesses.append({'facet':ix,'centre_xyz_mm':list(centre),
                                          'native_boundary_intersection_xyz_mm':list(point),
                                          'boundary_distance_upper_bound_mm':distance,'extrema_distance_mm':original})
                    if dist<.020: break
            values.append([ix,dist])
        worst=max(q[1] for q in values)
        out.append({'part':n,'source':r['source'],'stl_sha256':hashlib.sha256(data).hexdigest(),
                    'sampled_centres':len(values),'targeted_donor_shoulder_samples':shoulder_count,'worst_sampled_distance_to_native_boundary_mm':worst,
                    'native_intersection_witnesses':witnesses,'criterion_mm':.035,'result':'PASS' if worst<=.035 else 'FAIL','samples':values})
        print(n,worst,flush=True)
    (root/'End_shell_mesh_surface_samples.json').write_text(json.dumps(out,indent=2)+'\n')
    App.closeDocument(doc.Name)

if __name__=='__main__':
    p=argparse.ArgumentParser();p.add_argument('master',type=Path);p.add_argument('root',type=Path);a=p.parse_args();run(a.master,a.root)
