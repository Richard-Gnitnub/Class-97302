"""Conform the two triangulations of an existing curved roof joint.

The registered FreeCAD cab contains two pairs of face boundaries on planar
stations. Adjacent faces occasionally choose different chord subdivisions of
the same curve. Replace an adjacent triangle by a fan to the existing points
on that curve. No vertex changes position and no cap or extra surface is added.
"""
from collections import defaultdict
import json, math, struct
from pathlib import Path
import numpy as np

STL=np.dtype([('normal','<f4',3),('vertices','<f4',(3,3)),('attribute','<u2')])

def boundary(faces):
    a=faces.ravel(); b=np.roll(faces,-1,axis=1).ravel()
    key=(np.minimum(a,b).astype('uint64')<<32)|np.maximum(a,b).astype('uint64')
    _,pos,counts=np.unique(key,return_index=True,return_counts=True)
    ids=pos[counts==1]
    edges=np.column_stack([a[ids],b[ids],ids//3])
    return edges,int((counts>2).sum())

def regions(edges):
    graph=defaultdict(list)
    for a,b,_ in edges:
        graph[a].append(b);graph[b].append(a)
    seen=set(graph);blocks=[]
    while seen:
        pending=[seen.pop()];v=[]
        while pending:
            p=pending.pop();v.append(p)
            for q in graph[p]:
                if q in seen:seen.remove(q);pending.append(q)
        blocks.append((v,graph))
    return blocks

def conform(path,translation,partial_test=False):
    orig=path.read_bytes()
    raw=np.frombuffer(orig[84:],dtype=STL).copy()
    points,ii=np.unique(raw['vertices'].reshape(-1,3),axis=0,return_inverse=True)
    tri=ii.reshape(-1,3)
    E,over=boundary(tri)
    if over:return None
    edits=defaultdict(dict); report=[]
    bounds=np.asarray(translation)
    for ids,graph in regions(E):
        vec=points[ids].astype(float)-bounds
        pos=float(abs(vec[:,0].mean()))
        if np.ptp(vec[:,0])>.00002 or min(abs(pos-t) for t in (70.12,74.05,70.24,74.17))>.001 or vec[:,2].min()<43:
            if partial_test:continue
            return None
        if any(len(graph[n])!=2 for n in ids):return None
        # These particular roof seams run predominantly in Y. Both chains
        # must be monotone, with exactly one along each direction at every span.
        idx=np.array(ids,dtype=int)[np.argsort(vec[:,1])]
        y=points[idx,1].astype(float)
        if np.min(np.diff(y))<=0:return None
        rank={int(a):i for i,a in enumerate(idx)}; coverage=np.zeros(len(y)-1,int);max_off=0;new_faces=0
        for a,b,i in E:
            if a not in rank:continue
            ra,rb=rank[a],rank[b];u,v=sorted((ra,rb));coverage[u:v]+=1
            if v-u<=1:continue
            borders=idx[u:v+1] if ra<rb else idx[u:v+1][::-1]
            # Deviation of newly shared vertices from the old straight chord.
            ap=points[borders].astype(float)-points[a]; ab=points[b].astype(float)-points[a]
            d=np.linalg.norm(np.cross(ap,ab),axis=1)/np.linalg.norm(ab)
            max_off=max(max_off,float(d.max()))
            edits[int(i)][(int(a),int(b))]=list(map(int,borders))
            new_faces+=v-u-1
        if np.any(coverage!=2) or max_off>.035:return None
        report.append({'station_abs_x_mm':pos,'boundary_vertices':len(ids),'extra_subdivisions':new_faces,
                       'maximum_previous_chord_deviation_mm':max_off})
    if not edits:return None
    unchanged=np.ones(len(tri),bool)
    additions=[]
    for i,edge_dict in edits.items():
        # Every affected triangle has one edge on the curve. A triangle with
        # two uncertain boundary edges would need an independent triangulation.
        if len(edge_dict)!=1:return None
        (a,b),order=next(iter(edge_dict.items()))
        vs=list(tri[i]);op=next(int(k) for k in vs if k!=a and k!=b)
        assert vs[(vs.index(a)+1)%3]==b
        for u,v in zip(order,order[1:]):
            additions.append((u,v,op))
        unchanged[i]=False
    add=np.array(additions,int);mesh=np.concatenate((tri[unchanged],add))
    after,overflow=boundary(mesh)
    if overflow or (len(after) and not partial_test):return None
    out=np.zeros(len(mesh),dtype=STL)
    out[:int(unchanged.sum())]=raw[unchanged]
    ap=points[add].astype(float); normals=np.cross(ap[:,1]-ap[:,0],ap[:,2]-ap[:,0])
    mag=np.linalg.norm(normals,axis=1)
    if np.any(mag<1.e-13):return None
    out['vertices'][int(unchanged.sum()):]=points[add];out['normal'][int(unchanged.sum()):]=normals/mag[:,None]
    with path.open('wb') as f:
        f.write(orig[:80]);f.write(struct.pack('<I',len(out)));out.tofile(f)
    return {'method':'Conforming subdivisions on the extant roof traces','original_vertices_moved':0,
            'original_open_edges':int(len(E)),'remaining_open_edges':len(after),
            'triangle_count_before':len(tri),'triangle_count_after':len(mesh),'trace_regions':report,
            'added_triangle_offset':int(unchanged.sum()),'number_of_replaced_triangles':len(edits)}

def audit_changes(path,record):
    """Check every new triangle against every bounding-box candidate, exactly."""
    from collections import Counter
    from print_triangle_intersection import exact_intersection
    F=np.fromfile(path,dtype=STL,offset=84)['vertices'].astype('float64')
    lo=F.min(axis=1);hi=F.max(axis=1)
    start=record['added_triangle_offset'];counts=Counter();actual=[]
    for i in range(start,len(F)):
        mask=np.all(hi>=lo[i],axis=1)&np.all(lo<=hi[i],axis=1)
        for j0 in np.flatnonzero(mask):
            j=int(j0)
            if j==i or (j>=start and j>i):continue
            row=exact_intersection(F[i],F[j])
            counts[row['kind']]+=1
            if row['kind'] in ('proper_intersection','coplanar_area','nonshared_point_contact'):
                actual.append([i,j,row])
    return {'compared_pairs':sum(counts.values()),'exact_classification':dict(counts),'crossings':actual,'result':'FAIL' if actual else 'PASS'}
