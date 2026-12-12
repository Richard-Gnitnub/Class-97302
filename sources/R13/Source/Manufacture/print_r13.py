"""Export assembled R13 print definitions and interface coupons from the saved FCStd.

Run inside the installed FreeCAD 1.1.x Python environment. All lengths in mm.
Parts are read at installed positions, exported with a recorded translation
to a centred local XY frame and bed Z=0. Where required, existing donor boundaries
and shoulder charts determine export triangle connectivity.
"""
import argparse
import csv
import hashlib
import json
import math
import os
from pathlib import Path
import FreeCAD as App
import Mesh
import MeshPart
import Part
import PartDesign
import Sketcher
import Spreadsheet

V = App.Vector


def native(obj):
    if obj is None:
        raise ValueError("Missing assembly object")
    s = Part.getShape(obj, transform=True)
    if s.isNull():
        raise ValueError("Null geometry on " + obj.Name)
    return s


def extent(shape):
    b = shape.optimalBoundingBox(False) if hasattr(shape,"optimalBoundingBox") else shape.BoundBox
    return [b.XMin,b.YMin,b.ZMin,b.XMax,b.YMax,b.ZMax]


def sha(path):
    with path.open('rb') as f:
        return hashlib.file_digest(f,'sha256').hexdigest()


def crop(shape, bounds):
    x,y,z,a,b,c = bounds
    box = Part.makeBox(a-x,b-y,c-z,V(x,y,z))
    return shape.common(box)


def rotated_box(bounds):
    x,y,z,a,b,c=bounds
    return [-a,-b,z,-x,-y,c]


def box(x,y,z,length,width,height):
    return Part.makeBox(length,width,height,V(x,y,z))


def write_mesh(root, name, shape, source, purpose, location, log,
               linear=.01, angle=5, rotation=None):
    if shape.isNull() or not shape.Solids:
        raise ValueError("Empty source: " + name)
    for index,solid in enumerate(shape.Solids,1):
        part_name = name if len(shape.Solids)==1 else f'{name}_piece_{index:02d}'
        item = {'part':part_name,'source':source,'purpose':purpose,'native_bounds_xyz_mm':extent(solid),
                'native_volume_mm3':solid.Volume,'native_valid':solid.isValid(),'folder':location}
        log.append(item)
        if not item['native_valid']:
            item['result']='FAIL_NATIVE'
            print('HOLD', part_name,'native invalid',flush=True)
            continue
        s=solid.copy()
        bonnet_part=part_name in ('R13BonnetA','R13BonnetB')
        if bonnet_part:
            from print_bonnet import partition_for_mesh
            s,item['shoulder_readback']=partition_for_mesh(shape)
            linear=.009
            angle=5
        if rotation:
            axis,degrees=rotation
            s.rotate(V(),V(*axis),degrees)
        b=solid.BoundBox if bonnet_part else s.BoundBox
        d=V(-(b.XMin+b.XMax)/2,-(b.YMin+b.YMax)/2,-b.ZMin)
        s.translate(d)
        path=root/location/(part_name+'.stl')
        path.parent.mkdir(parents=True,exist_ok=True)
        for lin,ang in [(linear,angle),(.005,3),(.015,6.5),(.004,2)]:
            ss=s.copy()
            ss=ss.cleaned() if hasattr(ss,'cleaned') else ss
            m=MeshPart.meshFromShape(Shape=ss,LinearDeflection=lin,AngularDeflection=math.radians(ang),Relative=False)
            mb=m.BoundBox
            bed=V(-(mb.XMin+mb.XMax)/2,-(mb.YMin+mb.YMax)/2,-mb.ZMin)
            m.translate(bed.x,bed.y,bed.z)
            m.write(str(path))
            loaded=Mesh.Mesh(str(path))
            seam=None
            if part_name.startswith('R13RetainedCab') and not loaded.isSolid():
                from print_seams import conform,audit_changes
                t=(d.x+bed.x,d.y+bed.y,d.z+bed.z)
                seam=conform(path,t)
                if seam:
                    check=audit_changes(path,seam)
                    seam['exact_changed_facet_audit']=check
                    if check['result']=='PASS':
                        loaded=Mesh.Mesh(str(path))
                    else:
                        continue
            e=extent(loaded); dims=[e[i+3]-e[i] for i in range(3)]
            item.update(linear_mm=lin,angular_deg=ang,relative=False,mesh_size_mm=dims,
                        translation_mm=[d.x+bed.x,d.y+bed.y,d.z+bed.z],rotation=rotation,
                        facets=loaded.CountFacets,components=loaded.countComponents(),closed=loaded.isSolid(),
                        nonmanifold=loaded.hasNonManifolds(), inconsistent_winding=loaded.hasNonUniformOrientedFacets(),
                        volume_mm3=loaded.Volume, sha256=sha(path))
            passed=(item['closed'] and not item['nonmanifold'] and not item['inconsistent_winding']
                    and item['components']==1 and item['volume_mm3']>0)
            if passed:
                if seam: item['curve_subdivision_readback']=seam
                item['file']=str(path.relative_to(root))
                item['result']='PASS'
                break
        else:
            path.unlink()
            item['result']='FAIL_EXPORT'
        print(item['result'],part_name, item['facets'],item['components'],flush=True)


def drawing(panes, dest):
    """Use the pane plane for each PET outline. Z-up and outward view fix handedness."""
    dest.mkdir(exist_ok=True,parents=True)
    rows=[]; outlines=[]
    positions=['Front_Left','Front_Centre','Front_Right','MinusY_ForwardQuarter','MinusY_Driver','MinusY_Door',
               'PlusY_ForwardQuarter','PlusY_Driver','PlusY_Door']
    tag='R12_Finish_Glazing_'
    panes=sorted(panes,key=lambda o:(o.Name[len(tag)],positions.index(o.Name[len(tag)+2:])))
    for i,pane in enumerate(panes):
        s=native(pane)
        faces=sorted([f for f in s.Faces if f.Surface.TypeId=='Part::GeomPlane'],key=lambda f:-f.Area)
        face=faces[0]
        ctr=face.CenterOfMass
        # Select the outward face on this local pane; do not mirror end-B shapes.
        if len(faces)>1:
            f0,f1=faces[:2]
            v=f0.CenterOfMass-f1.CenterOfMass
            # Outside of front panes faces the locomotive end. Sides face outwards along Y.
            outward=(V(1 if ctr.x>0 else -1,0,0) if 'Front_' in pane.Name else V(0,1 if ctr.y>0 else -1,0))
            face=f0 if v.dot(outward)>0 else f1
        n=face.normalAt(*face.Surface.parameter(face.CenterOfMass))
        if n.dot(outward)<0: n=-n
        up=V(0,0,1)-n*n.z; up.normalize()
        right=up.cross(n);right.normalize()
        pts=face.OuterWire.discretize(Deflection=.001)
        xy=[(p.dot(right),-p.dot(up)) for p in pts]
        x0,x1=min(x for x,y in xy),max(x for x,y in xy)
        y0,y1=min(y for x,y in xy),max(y for x,y in xy)
        code=pane.Name.replace('R12_Finish_Glazing_','')
        short=('End '+code.replace('_',' · ',1).replace('MinusY','−Y').replace('PlusY','+Y')
               .replace('ForwardQuarter','quarter-light').replace('_',' ').replace('Front ','front '))
        ox=8+(i%3)*61; oy=18+(i//3)*24
        shift_x=ox-x0;shift_y=oy-y0
        area=abs(sum(a[0]*b[1]-b[0]*a[1] for a,b in zip(xy,xy[1:]+xy[:1])))/2
        thickness=abs((faces[0].CenterOfMass-faces[1].CenterOfMass).dot(n))
        ref=face.OuterWire.discretize(Distance=.015)
        uv=[(p.dot(right),p.dot(up)) for p in ref]
        ref_area=abs(sum(a[0]*b[1]-b[0]*a[1] for a,b in zip(uv,uv[1:]+uv[:1])))/2
        if abs(area-ref_area)>max(.025,ref_area*.001) or abs(thickness-.25)>.003:
            raise ValueError(f'Film drawing plane, closure or thickness incorrect: {short} {area}, {face.Area}, {thickness}')
        path='M '+' L '.join(f'{x+shift_x:.4f} {y+shift_y:.4f}' for x,y in xy)+' Z'
        outlines.append(f'<text x="{ox}" y="{oy-2}">{short}</text><path d="{path}"/>')
        rows.append({'part':pane.Name,'plane_width_mm':round(x1-x0,6),'plane_height_mm':round(y1-y0,6),'native_trim_reference_area_mm2':ref_area,'template_area_mm2':area,'thickness_mm':thickness,'boundary_deflection_mm':.001})
    svg='''<svg xmlns="http://www.w3.org/2000/svg" width="190mm" height="170mm" viewBox="0 0 190 170">
<style>path,line{fill:none;stroke:black;stroke-width:0.12}text{font:2.5px sans-serif}</style>
<text x="8" y="7">97302 R13 · 0.25 mm PET · outside view · top uppermost · print at 100 %</text>'''+''.join(outlines)+'''
<path d="M 8 155 v 2 m 0 -1 h 30 m 0 -1 v 2"/><text x="8" y="161">30.00 mm scale check · cut on the line</text></svg>'''
    (dest/'Cab_glazing_18_panes_true_plane_1to1.svg').write_text(svg)
    (dest/'Cab_glazing_outline_dimensions.json').write_text(json.dumps(rows,indent=2))


def choose_components(doc):
    objs=list(doc.AssembledParts.Group)
    cabs=[]; bonnets=[]
    for e in 'AB':
        cab=next(o for o in objs if (o.Name.startswith(('R13Cab'+e,'R13RetainedCab'+e)) or o.Name=='R12Cab'+e) and 'Interior' not in o.Name)
        bonnet=next(o for o in objs if o.Name=='R12DonorNose'+e+'Shell' or
                    (('Bonnet' in o.Name or 'Nose' in o.Name) and o.Name.startswith('R13') and
                     (('End'+e) in o.Name or ('Nose'+e) in o.Name or ('Bonnet'+e) in o.Name)))
        cabs.append(cab);bonnets.append(bonnet)
    return cabs,bonnets


def run(args):
    dest=args.output.resolve();dest.mkdir(exist_ok=True,parents=True)
    doc=App.openDocument(str(args.master.resolve()))
    log=[]; errors=[]
    previous=os.environ.get('R13_PREVIOUS_NATIVE')
    if previous:
        from print_reuse import NativeCache
        cached=NativeCache(previous,os.environ['R13_PREVIOUS_MANUFACTURE'])
    else:
        cached=None
    def put(name,s,obj,purpose,sub,rotation=None):
        try:
            if cached and cached.copy(dest,name,s,obj,purpose,sub,log): return
            write_mesh(dest,name,s,obj,purpose,sub,log,rotation=rotation)
        except Exception as exc:
            errors.append([name,repr(exc)]);print('EXCEPTION',name,repr(exc),flush=True)
    cabs,bonnets=choose_components(doc)
    if args.scope in ('all','parts','changed'):
        for obj in doc.AssembledParts.Group:
            if args.scope=='changed' and not obj.Name.startswith('R13'): continue
            n=obj.Name
            if n.startswith('R13BonnetPin'):
                continue  # 0.60 mm removable brass wire, installed state is reference geometry.
            use_fdm=any(k in n for k in ('Chassis','Motor_Tray','Pivot_Bridge','Bearing_Keeper','Coupler_Arm','Bogie_','Pivot_Bolster','Key_'))
            folder='FDM_structural' if use_fdm else 'Resin_visible'
            if 'FaceEquipment' in n and hasattr(obj,'Links'):
                if any(child.Name.startswith('R13Face') for child in obj.Links):
                    for child in obj.Links:
                        put(child.Name,native(child),child.Name,child.Label,folder)
                    continue
                end=n[-1]; prefix='R12Face'+end; byname={child.Name:child for child in obj.Links}
                bundles={
                    'Lower_cover_and_fasteners':['LowerAccessCover']+['CoverFastener'+str(i) for i in range(1,5)],
                    'Left_lamp_iron_pad_and_bolts':['LeftLampIronPad','LeftIronPadBolt1','LeftIronPadBolt2'],
                    'Right_lamp_iron_pad_and_bolts':['RightLampIronPad','RightIronPadBolt1','RightIronPadBolt2'],
                    'Centre_plate_lip_and_markers':['CentrePlate','HeadcodeLip','MarkerLeft','MarkerRight',
                                                     'UpperMarkerTabLeft','UpperMarkerTabRight'],
                    'Left_tail_lamp_and_surround':['TailLeft','TailSurroundLeft'],
                    'Right_tail_lamp_and_surround':['TailRight','TailSurroundRight']}
                if end=='B':
                    bundles['Centre_plate_lip_and_markers']+=['LowerMarkerTabLeft','LowerMarkerTabRight']
                for label,keys in bundles.items():
                    children=[byname[prefix+k] for k in keys]
                    sources=[native(child) for child in children]
                    joined=sources[0].multiFuse(sources[1:]).removeSplitter()
                    if joined.isValid() and len(joined.Solids)==1:
                        put('Face_'+end+'_'+label,joined,' + '.join(child.Name for child in children),
                            'Manufacturing union of touching installed native face details',folder)
                        for child in children:del byname[child.Name]
                for child in byname.values():
                    put(child.Name,native(child),child.Name,child.Label,folder)
                continue
            try: put(n,native(obj),n,obj.Label,folder)
            except Exception as exc: errors.append([n,repr(exc)])
    if args.scope in ('all','coupons'):
        if doc.getObject('R13BridgeMountSettings'):
            from print_bridge_trial import extract
            extract(doc,dest,log)
        for obj in doc.FitTrialSamples.Group:
            if obj.Name in ('Resin_M2_Coupon_Link','R07CouponFinal'): continue
            put(obj.Name,native(obj),obj.Name,obj.Label,'Fit_mechanism')
        for e,cab,bonnet in zip('AB',cabs,bonnets):
            for role,obj,bounds in [('Cab',cab,[90.0,13.5,13.2,95.46,19.3,22.0]),('Bonnet',bonnet,[95.55,13.5,13.2,101.0,19.3,22.0])]:
                if e=='B': bounds=rotated_box(bounds)
                put(f'Sill_{e}_{role}',crop(native(obj),bounds),obj.Name,
                    'Actual lower seam fragment, upper cab / body omitted','Fit_sill')
        for e,cab,bonnet in zip('AB',cabs,bonnets):
            for side,sy in [('PlusY',1),('MinusY',-1)]:
                # Trial-only strap behind outer side at the very top of the cuts.
                # Rigid registration preserves the real 0.12 mm axial seam and
                # exact CAD Z; a loose bonnet coupon otherwise rests 0.34 mm high.
                x0,x1=(90,101) if e=='A' else (-101,-90)
                y0,y1=sorted((13.5*sy,19.3*sy))
                bounds=[x0,y0,13.2,x1,y1,22.]
                cc=crop(native(cab),bounds); bb=crop(native(bonnet),bounds)
                ys=sorted((12.75*sy,16.5*sy))
                inner=box(x0,ys[0],20.6,x1-x0,ys[1]-ys[0],1.05)
                registered=cc.fuse(bb).fuse(inner).removeSplitter()
                if len(registered.Solids)!=1:
                    raise ValueError('Register strap missed one of the two sill crops')
                put('Registered_sill_'+e+'_'+side,registered,cab.Name+' + '+bonnet.Name,
                    'Actual matched fragments held at assembled datums; trial-only inboard strap above Z20.6.',
                    'Fit_sill')
        if cabs[0].Name.startswith('R13Retained'):
            for suffix,mult in [('PlusY',1),('MinusY',-1)]:
                yc=13.7*mult
                for role,obj in [('Cab',cabs[0]),('Bonnet',bonnets[0])]:
                    joint=crop(native(obj),[91.5,yc-3.2,22.0,98.1,yc+3.2,28.0])
                    put('Lock_A_'+suffix+'_'+role,joint,obj.Name,
                        'Actual fitted tongue / pocket and 0.70 mm vertical pin path. Use 0.60 mm brass wire.',
                        'Fit_bonnet')
            # Normalised workshop gauges reproduce the two cross-section dimensions.
            # The installed pin location is tested by the actual cropped lock sections.
            male=box(-3.5,-2.5,0,7,5,1.6).fuse(box(-1,-.7,1.6,2,1.4,2.53))
            put('Lock_tongue_2000x1400um',male,'R13 locator section',
                '2.00 x 1.40 mm working tongue used with each of the three gauges','Fit_bonnet')
            for allowance in [.1,.2,.3]:
                x,y=2+allowance,1.4+allowance
                female=box(-3.5,-2.5,0,7,5,3.5).cut(box(-x/2,-y/2,.7,x,y,3.0))
                put('Lock_gauge_total_'+str(round(allowance*1000))+'um',female,'R13 locator section',
                    'Bench comparison of total width and height clearance. Open pocket uppermost.','Fit_bonnet')
        # A crop enclosing the complete aperture gives a one-piece, usable test frame.
        for name,bounds in [('Front_Centre',[88.1,-5.9,39.8,95.5,5.9,50.0]),
                            ('Driver_MinusY',[78,-20,33,90,-12,48])]:
            put('Glazing_Seat_A_'+name,crop(native(cabs[0]),bounds),cabs[0].Name,
                'Actual cab cut-out including a complete glazing aperture','Fit_glazing')
        panes=[o for o in doc.FinishReferences.Group if o.Name.startswith('R12_Finish_Glazing_')]
        assert len(panes)==18
        drawing(panes,dest/'PET_templates')
        for n in ('MinusY_Driver','Front_Centre'):
            o=doc.getObject('R12_Finish_Glazing_A_'+n)
            put('Film_A_'+n,native(o),o.Name,'PET outline geometry reference. Cut 0.25 mm clear sheet.','PET_templates')
        for clearance in [.1,.2,.3]:
            width=9+clearance;height=5+clearance
            gauge=box(-7,-5,0,14,10,2.4).cut(box(-4,-2,-.1,8,4,2.6)).cut(box(-width/2,-height/2,-.01,width,height,.36))
            put('PET_flat_gauge_'+str(round(clearance*1000))+'um',gauge,'Candidate flat calibration dimensions',
                '9 x 5 x 0.25 mm PET, total planar clearance '+str(clearance)+' mm. Rear rebate 0.35 mm.','Fit_glazing',
                rotation=([1,0,0],180))
    record={'source_file':args.master.name,'source_sha256':sha(args.master),'FreeCAD':App.Version(),'OCCT':Part.OCC_VERSION,
            'units':'mm','shape_to_mesh':'MeshPart.meshFromShape; absolute deflection; see individual values',
            'result_checked':'Reopen individual binary STL; closed one-component manifold; orientation consistent; positive volume.',
            'files':log,'errors':errors}
    (dest/('Meshes_'+args.scope+'.json')).write_text(json.dumps(record,indent=2)+'\n')
    if cached: App.closeDocument(cached.old.Name)
    App.closeDocument(doc.Name)
    return record


if __name__=='__main__':
    p=argparse.ArgumentParser()
    p.add_argument('master',type=Path);p.add_argument('output',type=Path)
    p.add_argument('--scope',choices=['all','parts','coupons','changed'],default='all')
    run(p.parse_args())
