"""Use exact dyadic coordinates to resolve suspected STL triangle crossings."""
from fractions import Fraction
import math




def sub(a, b):
    return tuple(x-y for x,y in zip(a,b))


def cross(a, b):
    return (a[1]*b[2]-a[2]*b[1], a[2]*b[0]-a[0]*b[2], a[0]*b[1]-a[1]*b[0])


def dot(a, b):
    return sum(x*y for x,y in zip(a,b))


def coordinate_segments(triangle, distances, direction):
    values = [Fraction(point[direction]) for point,d in zip(triangle,distances) if d==0]
    for i in range(3):
        j=(i+1)%3
        first=distances[i]; second=distances[j]
        if first*second < 0:
            values.append(Fraction(second*triangle[i][direction] - first*triangle[j][direction], second-first))
    return values


def coplanar_measured_area(a,b,axis):
    pa=[tuple(Fraction(x) for i,x in enumerate(p) if i!=axis) for p in a]
    pb=[tuple(Fraction(x) for i,x in enumerate(p) if i!=axis) for p in b]

    def det(u,v):
        return u[0]*v[1]-u[1]*v[0]

    sign=1 if det(sub(pb[1],pb[0]),sub(pb[2],pb[0]))>0 else -1
    for p,q in zip(pb,pb[1:]+pb[:1]):
        if not pa:
            return Fraction(0)
        selected=[]
        prev=pa[-1]
        last=sign*det(sub(q,p),sub(prev,p))
        for current in pa:
            distance=sign*det(sub(q,p),sub(current,p))
            if (distance>=0)!=(last>=0):
                t=last/(last-distance)
                selected.append(tuple((1-t)*v+t*w for v,w in zip(prev,current)))
            if distance>=0:
                selected.append(current)
            prev,last=current,distance
        pa=selected
    return abs(sum(det(p,q) for p,q in zip(pa,pa[1:]+pa[:1])))/2 if len(pa)>2 else Fraction(0)


def exact_intersection(a_xyz,b_xyz):
    points=[tuple(float(x).as_integer_ratio() for x in row) for row in [*a_xyz,*b_xyz]]
    scale=max(denom for p in points for _,denom in p)
    fixed=[tuple(num*(scale//denom) for num,denom in point) for point in points]
    a,b=fixed[:3],fixed[3:]
    na=cross(sub(a[1],a[0]),sub(a[2],a[0]));nb=cross(sub(b[1],b[0]),sub(b[2],b[0]))
    da=[dot(sub(x,b[0]),nb) for x in a];db=[dot(sub(x,a[0]),na) for x in b]
    if min(da)>0 or min(db)>0 or max(da)<0 or max(db)<0:
        return {'kind':'disjoint'}
    direction=cross(na,nb)
    if direction==(0,0,0):
        axis=max(range(3),key=lambda i:abs(na[i]))
        area=coplanar_measured_area(a,b,axis)
        return ({'kind':'coplanar_area','projected_overlap_mm2':float(area/scale**2)} if area else
                {'kind':'no_coplanar_area'})
    axis=max(range(3),key=lambda i:abs(direction[i]))
    x=coordinate_segments(a,da,axis);y=coordinate_segments(b,db,axis)
    if not x or not y:
        return {'kind':'disjoint'}
    lo,hi=max(min(x),min(y)),min(max(x),max(y))
    if hi<lo:
        return {'kind':'disjoint'}
    shared=[p[axis] for p in a if p in b]
    if shared and min(shared)<=lo<=hi<=max(shared):
        return {'kind':'allowed_shared_boundary','shared_vertices':len(shared)}
    factor=math.sqrt(sum(c*c for c in direction))/abs(direction[axis])
    return {'kind':'proper_intersection' if hi>lo else 'nonshared_point_contact',
            'section_length_mm':float((hi-lo)/scale)*factor,'shared_vertices':len(shared)}

