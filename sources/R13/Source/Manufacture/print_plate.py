"""Build a geometry-only 3MF for a small, registered X1C fit trial.

Uses only Python's standard library. Each 3MF object uses the exact delivered
binary STL vertices. Bed translations are independent of the source shape.
"""
import argparse
import hashlib
import json
from pathlib import Path
from struct import iter_unpack
import xml.etree.ElementTree as E
from zipfile import ZipFile, ZIP_DEFLATED

CORE='http://schemas.microsoft.com/3dmanufacturing/core/2015/02'
REL='http://schemas.openxmlformats.org/package/2006/relationships'
TYPES='http://schemas.openxmlformats.org/package/2006/content-types'

def plate(sources,out):
    root=E.Element('model',xmlns=CORE,unit='millimeter')
    res=E.SubElement(root,'resources')
    build=E.SubElement(root,'build')
    rows=[]
    for index,(file,cx,cy) in enumerate(sources,1):
        raw=file.read_bytes()
        triangles=[(r[3:6],r[6:9],r[9:12]) for r in iter_unpack('<12fH',raw[84:])]
        vertices=list(dict.fromkeys(v for tri in triangles for v in tri))
        ids={v:i for i,v in enumerate(vertices)}
        output=E.SubElement(res,'object',id=str(index),name=file.stem,type='model')
        m=E.SubElement(output,'mesh');vnode=E.SubElement(m,'vertices');fnode=E.SubElement(m,'triangles')
        for x,y,z in vertices:E.SubElement(vnode,'vertex',x=str(x),y=str(y),z=str(z))
        for a,b,c in triangles:E.SubElement(fnode,'triangle',v1=str(ids[a]),v2=str(ids[b]),v3=str(ids[c]))
        xs,ys,zs=zip(*vertices)
        dx,dy,dz=cx-(min(xs)+max(xs))/2,cy-(min(ys)+max(ys))/2,-min(zs)
        bounds=[min(xs)+dx,min(ys)+dy,max(xs)+dx,max(ys)+dy]
        assert all(0<v<256 for v in bounds)
        for prev in rows:
            a,b,c,d=prev['xy_bounds_mm']
            assert c+1<bounds[0] or a-1>bounds[2] or d+1<bounds[1] or b-1>bounds[3]
        E.SubElement(build,'item',objectid=str(index),transform=f'1 0 0 0 1 0 0 0 1 {dx} {dy} {dz}')
        rows.append({'file':file.name,'sha256':hashlib.sha256(raw).hexdigest(),'triangles':len(triangles),'xy_bounds_mm':bounds})
    rels=E.Element('Relationships',xmlns=REL)
    E.SubElement(rels,'Relationship',Id='rel0',Target='/3D/3dmodel.model',Type='http://schemas.microsoft.com/3dmanufacturing/2013/01/3dmodel')
    ct=E.Element('Types',xmlns=TYPES)
    E.SubElement(ct,'Default',Extension='rels',ContentType='application/vnd.openxmlformats-package.relationships+xml')
    E.SubElement(ct,'Default',Extension='model',ContentType='application/vnd.ms-package.3dmanufacturing-3dmodel+xml')
    out.parent.mkdir(exist_ok=True,parents=True)
    with ZipFile(out,'w',ZIP_DEFLATED) as z:
        for name,tree in [('[Content_Types].xml',ct),('_rels/.rels',rels),('3D/3dmodel.model',root)]:
            z.writestr(name,E.tostring(tree,encoding='utf-8',xml_declaration=True))
    return rows

if __name__=='__main__':
    p=argparse.ArgumentParser();p.add_argument('root',type=Path);p.add_argument('output',type=Path)
    a=p.parse_args()
    picks=[('Fit_glazing/PET_flat_gauge_200um',112,128),('Fit_bonnet/Lock_tongue_2000x1400um',128,128),('Fit_bonnet/Lock_gauge_total_200um',144,128)]
    mech=[('FDM_structural/R11_Bogie_A_Carrier',128,135),('FDM_structural/R11_Bogie_A_Bearing_Keeper',128,105)]
    mount=[('Fit_mechanism/R13_Mount_A_Right_Chassis',118,128),('Fit_mechanism/R13_Mount_A_Right_Bridge',138,128)]
    for name,items in [('01_Interface_gauges',picks),('02_Bogie_carrier_and_keeper',mech),('03_Pivot_bridge_mount',mount)]:
        rows=plate([(a.root/(f+'.stl'),x,y) for f,x,y in items],a.output/(name+'.3mf'))
        (a.output/(name+'.json')).write_text(json.dumps(rows,indent=2)+'\n')
