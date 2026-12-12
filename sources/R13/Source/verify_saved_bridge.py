"""Native kernel measurement of the saved bridge BReps and four installed fastener gauges."""
import argparse, hashlib, json, math, re
from pathlib import Path
from xml.etree import ElementTree as ET
from zipfile import ZipFile
import FreeCAD as App, Part

V=App.Vector

def digest(p):
    with p.open('rb') as f: return hashlib.file_digest(f,'sha256').hexdigest()

def main(source,record,prior=None):
    h=digest(source)
    doc=App.newDocument('FastenerGauges')
    report={'master_name':source.name,'master_sha256':h,'FreeCAD':App.Version()[:3],'OCCT':Part.OCC_VERSION,
            'method':'Read the stored native topological shapes and actual feature placements from the delivered FreeCAD document. Use a new in-memory FreeCAD document for the four independent screw and nut gauges; dimensions in millimetres and volumes in cubic millimetres.',
            'ends':{},'pass':True}
    with ZipFile(source) as z:
        objs={o.get('name'):o for o in ET.fromstring(z.read('Document.xml')).find('ObjectData')}
        def prop(n,key):
            return objs[n].find("Properties/Property[@name='"+key+"']")
        def mm(n,key):
            return float(prop(n,key)[0].get('value'))
        def placement(n,key='Placement'):
            T=prop(n,key)[0]
            return App.Placement(V(*[float(T.get('P'+c)) for c in 'xyz']),App.Rotation(*[float(T.get('Q'+str(i))) for i in range(4)]))
        def brep(n):
            data=z.read(prop(n,'Shape').find('Part').get('file')); s=Part.Shape()
            s.importBrepFromString(data.decode('ascii'));return s
        def placed_link(n):
            # The cab links point at a global-frame native CSG result. These
            # saved links use their own placement at the A and B assembly datums.
            base=prop(n,'LinkedObject').find('XLink').get('name')
            s=brep(base);s.Placement=placement(n,'LinkPlacement').multiply(s.Placement);return s
        if prior is not None:
            with ZipFile(prior) as oz:
                cab='R13CabWithReceiverSlots.Shape.brp'
                before=hashlib.sha256(oz.read(cab)).hexdigest();after=hashlib.sha256(z.read(cab)).hexdigest()
                report['unchanged_cab_with_recessed_doors']={'preceding_sha256':digest(prior),'source_brep':cab,'before_sha256':before,'after_sha256':after,'identical':before==after}
                original,final=oz.read(cab).split(),z.read(cab).split()
                maxima=[]; flags=0; bad=[]
                for x,y in zip(original,final):
                    if x==y:continue
                    if x==b'0101000' and y==b'0111000':
                        flags+=1
                    else:
                        try:maxima.append(abs(float(x)-float(y)))
                        except ValueError:bad.append([x.decode(),y.decode()])
                same=len(original)==len(final) and not bad and max(maxima,default=0)<1e-12
                report['unchanged_cab_with_recessed_doors'].update({'native_tokens_compared':len(original),'native_tokens_in_release':len(final),'OCCT_checked_flags_set':flags,'numerical_tokens_differing':len(maxima),'maximum_absolute_numerical_difference':max(maxima,default=0),'other_token_differences':bad,'same_geometry_to_1e-12':same})
                report['pass'] &= same
        for e,src in [('A','B'),('B','A')]:
            chassis=brep('Chassis_'+e+'_Final');bridge=brep('R11RevisedPivot_Bridge_'+e);cab=placed_link('R13RetainedCab'+e)
            bridge.check(True);chassis.check(True)
            row={'bridge_extended_BOP':'PASS','chassis_extended_BOP':'PASS','bridge_solids':len(bridge.Solids),'chassis_solids':len(chassis.Solids),
                 'cab_clearance_mm':bridge.distToShape(cab)[0],'cab_overlap_mm3':bridge.common(cab).Volume,
                 'chassis_seat_clearance_mm':bridge.distToShape(chassis)[0],'chassis_seat_overlap_mm3':bridge.common(chassis).Volume,
                 'centre_pivot_bore_diameter_mm':2*mm('R11BridgeBore'+e,'Radius'),'head_recess_diameter_mm':2*mm('R11BridgeHeadRecess'+e,'Radius'),'fixings':[]}
            for side in 'LR':
                hname='BridgeFixHole'+src+side;nname='BridgeNutPocket'+src+side;bname='BridgeNutBoss'+src+side
                hole=placement(hname).Base;pocket=placement(nname);boss=placement(bname).Base
                fastener=Part.makeCylinder(1.0,15,V(hole.x,hole.y,15.25))
                nut=doc.addObject('Part::Prism','Nut'+e+side);nut.Polygon=6;nut.Circumradius=4.0/math.sqrt(3);nut.Height=1.60
                nut.Placement=App.Placement(V(pocket.Base.x,pocket.Base.y,boss.z+.05),pocket.Rotation);doc.recompute()
                boss_centre=V(boss.x+mm(bname,'Length')/2,boss.y+mm(bname,'Width')/2,0)
                half_width=mm('R13BridgeMountSettings','OuterHalfWidth');leg_width=mm('R13BridgeMountSettings','LegWidth');hole_r=mm(hname,'Radius')
                res={'axis_x_mm':hole.x,'axis_y_mm':hole.y,'fixing_diameter_mm':2*hole_r,'screw_gauge_diameter_mm':2.,
                     'screw_to_bridge_radial_clearance_mm':fastener.distToShape(bridge)[0],
                     'screw_to_nut_axis_error_mm':math.hypot(hole.x-pocket.Base.x,hole.y-pocket.Base.y),'screw_to_boss_axis_error_mm':math.hypot(hole.x-boss_centre.x,hole.y-boss_centre.y),
                     'screw_gauge_chassis_intersection_mm3':fastener.common(chassis).Volume,'screw_gauge_bridge_intersection_mm3':fastener.common(bridge).Volume,
                     'nut_gauge_width_across_flats_mm':4.,'nut_gauge_height_mm':1.60,'nut_trap_across_flats_mm':math.sqrt(3)*mm(nname,'Circumradius'),
                     'nut_trap_open_working_depth_mm':pocket.Base.z+mm(nname,'Height')-boss.z,'nut_gauge_chassis_clearance_mm':nut.Shape.distToShape(chassis)[0],
                     'nut_gauge_chassis_intersection_mm3':nut.Shape.common(chassis).Volume,
                     'min_ear_ligament_to_screw_bore_mm':min(half_width-abs(hole.y),abs(hole.y)-(half_width-leg_width))-hole_r,
                     'nut_boss_underside_z_mm':boss.z}
                res['pass']=all(res[k]<1e-7 for k in ['screw_to_nut_axis_error_mm','screw_to_boss_axis_error_mm','screw_gauge_chassis_intersection_mm3','screw_gauge_bridge_intersection_mm3','nut_gauge_chassis_intersection_mm3']) and res['min_ear_ligament_to_screw_bore_mm']>=1.09 and res['nut_gauge_chassis_clearance_mm']>0.09
                row['fixings'].append(res)
            row['pass']=row['bridge_solids']==row['chassis_solids']==1 and row['cab_overlap_mm3']<1e-7 and row['cab_clearance_mm']>.19 and row['chassis_seat_overlap_mm3']<1e-7 and all(f['pass'] for f in row['fixings'])
            report['pass'] &= row['pass'];report['ends'][e]=row
    record.write_text(json.dumps(report,indent=2)+'\n')
    print('Verified bridge:',report['pass'],flush=True)
    return report['pass']

if __name__=='__main__':
    a=argparse.ArgumentParser(description=__doc__);a.add_argument('master',type=Path);a.add_argument('output',type=Path);a.add_argument('--prior',type=Path);args=a.parse_args()
    if not main(args.master,args.output,args.prior):raise SystemExit(1)
