"""R13 shell fit and wheel clearance. Run in the installed FreeCAD 1.1.x Python."""
import math
import FreeCAD as App
import Part

V=App.Vector
OVERLAP_TOL=1e-7
PIVOT=74+1/3

def native(doc, group, kind, name):
    obj=doc.addObject(kind,name)
    group.addObject(obj)
    obj.Visibility=False
    return obj

def cutting(doc,group,name,base,tool):
    obj=native(doc,group,'Part::Cut',name)
    obj.Base,obj.Tool,obj.Refine=base,tool,False
    return obj

def pilot(doc,group,name,face,extra_radial=0.05):
    """Use the installed wire axis, independently extend the pilot beyond both ends."""
    axis=face.Surface.Axis
    centre=face.Surface.Center
    t=[(v.Point-centre).dot(axis) for v in face.Vertexes]
    start=min(t)-0.10
    obj=native(doc,group,'Part::Cylinder',name)
    obj.Placement=App.Placement(centre+axis*start,App.Rotation(V(0,0,1),axis))
    obj.addProperty('App::PropertyLength','WireRadius','Wire')
    obj.WireRadius=face.Surface.Radius
    obj.addProperty('App::PropertyLength','RadialAllowance','Wire')
    obj.RadialAllowance=extra_radial
    obj.setExpression('Radius','WireRadius + RadialAllowance')
    obj.Height=max(t)-min(t)+0.20
    return obj

def compound(doc,group,name,pieces):
    obj=native(doc,group,'Part::Compound',name)
    obj.Links=pieces
    return obj

def hardware(doc,group):
    # True pilot holes for separate wire fittings. Extend the existing seat
    # chains after their preceding operations to retain downstream mates.
    nose_tools=[]; cab_tools=[]
    for side in ('MinusY','PlusY'):
        wire=doc.getObject('R12FinishNoseRailA'+side)
        prongs=[f for f in wire.Shape.Faces if isinstance(f.Surface,Part.Cylinder) and abs(f.Surface.Axis.z)<0.2]
        if len(prongs)!=2: raise ValueError('Expected two wire prongs on '+side)
        for i,f in enumerate(sorted(prongs,key=lambda f:f.CenterOfMass.z)):
            nose_tools.append(pilot(doc,group,'R13NoseRailPilot'+side+str(i+1),f))
        arm=doc.getObject('R12Wiper'+side+'Arm')
        wirefaces=[f for f in arm.Shape.Faces if isinstance(f.Surface,Part.Cylinder)]
        if len(wirefaces)!=1: raise ValueError('Expected one cylindrical wiper arm on '+side)
        cab_tools.append(pilot(doc,group,'R13WiperPilot'+side,wirefaces[0],0.035))
    bonnet_in=doc.R13BonnetWithLocators.Shapes
    pocketed=cutting(doc,group,'R13BonnetWithWirePilots',bonnet_in[0],compound(doc,group,'R13NoseRailDrills',nose_tools))
    doc.R13BonnetWithLocators.Shapes=[pocketed]+bonnet_in[1:]
    cab_in=doc.R13CabWithReceiverSlots.Base
    doc.R13CabWithReceiverSlots.Base=cutting(doc,group,'R13CabWithWiperSeats',cab_in,compound(doc,group,'R13WiperDrills',cab_tools))
    # Conform the backs of face mounts to the front skin in the registered
    # donor datum, preserving each visible face and its A/B instances.
    for part in ('MUSocketLeft','MUSocketRight','LeftIronPadBolt1','RightIronPadBolt1'):
        source=doc.getObject('R12'+part+'Stock')
        fitted=cutting(doc,group,'R13Conformal'+part,source,doc.R12DonorBonnetOuterVolume)
        for e in 'AB':
            doc.getObject('R12Face'+e+part).setLink(fitted)
    # Horn feet seat on the two cast roof brackets. Retain the outer cones
    # and cut the buried backing to the bracket contour before bonding.
    for suffix in ('L','R'):
        original=doc.getObject('R12HornA'+suffix)
        stock=native(doc,group,'App::Link','R13HornStock'+suffix)
        stock.setLink(original.LinkedObject);stock.LinkTransform=original.LinkTransform
        stock.LinkPlacement=original.LinkPlacement
        fitted=cutting(doc,group,'R13SeatedHorn'+suffix,stock,cab_in)
        for e,angle in [('A',0),('B',180)]:
            horn=doc.getObject('R12Horn'+e+suffix)
            horn.setLink(fitted);horn.LinkTransform=False
            horn.LinkPlacement=App.Placement(V(),App.Rotation(V(0,0,1),angle))
    doc.recompute()
    for o in group.Group: o.Visibility=False
def apply(doc):
    """Add concealed outboard stress-yaw pockets, true pilot seats and conformal mounting backs."""
    group=doc.addObject('App::DocumentObjectGroup','R13HardwareConstruction')
    group.Label='R13 | wheel stress relief and fitted hardware seating'
    # Preserve the R10 cutter used by other subassemblies; extend just the
    # separate bonnet's existing wheel relief locally, below the visible roll.
    for suffix,sign in [('PlusY',1),('MinusY',-1)]:
        box=native(doc,group,'Part::Box','R13WheelPocket'+suffix)
        box.Label='Outer axle flange stress relief '+suffix
        box.Length,box.Width,box.Height=8.0,1.75,2.4
        box.Placement.Base=V(99,14.15 if sign==1 else -15.90,12.1)
    tools=native(doc,group,'Part::MultiFuse','R13WheelStressReliefTools')
    tools.Shapes=[doc.R10CabAWheelReliefTool,doc.R13WheelPocketPlusY,doc.R13WheelPocketMinusY]
    tools.Refine=True
    doc.R12DonorBonnetWheelRelief.Tool=tools
    doc.recompute()
    hardware(doc,group)
    return group

def bounds(shape):
    box=shape.BoundBox
    return [box.XMin,box.XMax,box.YMin,box.YMax,box.ZMin,box.ZMax]

def pair(shape_a,shape_b,exact=False,boxes=None):
    a,b=(shape_a.BoundBox,shape_b.BoundBox) if boxes is None else boxes
    lb=math.sqrt(sum(max(0.0,getattr(b,s+'Min')-getattr(a,s+'Max'),getattr(a,s+'Min')-getattr(b,s+'Max'))**2 for s in 'XYZ'))
    if lb>1e-6 and not exact:
        return {'bound_mm':lb,'common_mm3':0.0}
    d=shape_a.distToShape(shape_b)[0]
    # Distance measures boundary separation. A fully enclosed solid has
    # positive boundary distance despite its nonzero Boolean common volume.
    contained=False
    if lb<1e-6 and d>=1e-6:
        for candidate,outer in ((shape_a,shape_b),(shape_b,shape_a)):
            for inner in candidate.Solids:
                vertex=inner.getElement('Vertex1').Point
                if outer.BoundBox.isInside(vertex) and any(s.BoundBox.isInside(vertex) and s.isInside(vertex,1e-7,True) for s in outer.Solids):
                    contained=True
                    break
            if contained:break
    volume=shape_a.common(shape_b).Volume if d<1e-6 or contained else 0.
    return {'distance_mm':d,'common_mm3':volume}

def verify(doc,ends="AB"):
    report={'FreeCAD':App.Version(),'units':'mm and cubic mm','overlap_tolerance_mm3':OVERLAP_TOL,
            'wheel_basis':'R10 clearance wheel envelopes and R11 installed wheel stock, rotating about the recorded bogie pivots at X=±74.3333333333 mm. Each end tested at five discrete angles. Same-bogie carrier and rotating fixtures travel with the wheels.',
            'ends':{},'unintended_intersections':[]}
    for end,sign in [('A',1),('B',-1)]:
        if end not in ends: continue
        print('Native fit checks for end '+end,flush=True)
        local={'interfaces':[],'glazing':{},'wheels':{},'hardware':[]}
        report['ends'][end]=local
        cab=doc.getObject('R13RetainedCab'+end); nose=doc.getObject('R13Bonnet'+end)
        assembly=doc.AssembledParts.Group
        fixed=[o for o in assembly if not any(t in o.Name for t in ['Sideframe','Brake_Cylinder','_Bogie_']) and o.Shape.BoundBox.Center.x*sign>=-1.]
        rows={}; shapes={}; boxes={}
        def geom(o):
            if o.Name not in shapes:
                shapes[o.Name]=o.Shape
                boxes[o.Name]=shapes[o.Name].BoundBox
            return shapes[o.Name],boxes[o.Name]
        def test(category,a,b,sa=None,sb=None,force=False):
            key=(a.Name,b.Name)
            if sa is None and sb is None and key in rows: row=rows[key].copy()
            else:
                shape_a,box_a=geom(a) if sa is None else (sa,sa.BoundBox)
                shape_b,box_b=geom(b) if sb is None else (sb,sb.BoundBox)
                row={'a':a.Name,'b':b.Name,**pair(shape_a,shape_b,force,(box_a,box_b))}
                if sa is None and sb is None: rows[key]=row.copy()
            category.append(row)
            return row
        # Active end components against all fitted neighbouring assembly parts,
        # including chassis, cab interiors, face equipment and retaining pins.
        for host in [cab,nose]:
            for o in assembly:
                if o.Name==host.Name or o.Name.startswith('R12FaceEquipment') or (host==nose and o==cab): continue
                if o.Shape.BoundBox.Center.x*sign < -1.: continue
                r=test(local['interfaces'],host,o,force=(o.Name in ['Chassis_'+end+'_Final','R12DonorBonnetBeam'+end] or o.Name.startswith('R13BonnetPin'+end) or host==cab and o==nose))
        for body in ['BodyFinishedNativeDetails','RoofFinishedNativeDetails']:
            for mount in ['Chassis_'+end+'_Final','R11RevisedPivot_Bridge_'+end,'Common_Motor_Tray','TankModule']:
                test(local['interfaces'],doc.getObject(body),doc.getObject(mount),force=True)
        glass=[o for o in doc.FinishReferences.Group if o.Name.startswith('R12_Finish_Glazing_'+end+'_')]
        assert len(glass)==9,(end,len(glass))
        seals=[o for o in doc.FinishReferences.Group if o.Name.startswith('R12FinishCabSeal'+end)]
        shell_neighbours=[cab,nose,doc.getObject('Cab_'+end+'_Interior')]+seals+glass
        wipers=[doc.getObject('R12Wiper'+end+s) for s in ['MinusY','PlusY']]
        for obj in glass:
            rec={'single_valid_solid':len(obj.Shape.Solids)==1 and obj.Shape.isValid(),'pairs':[]}
            for other in shell_neighbours+wipers:
                if obj.Name==other.Name: continue
                test(rec['pairs'],obj,other,force=(other==cab))
            local['glazing'][obj.Name]=rec
        fittings=[o for o in doc.FinishReferences.Group if o.Name.startswith(('R12FinishNoseRail'+end,'R12FinishLampIron'+end,'Finish_DoorRail_'+end,'R12Wiper'+end))]
        fittings+=seals+[doc.getObject('R12Horn'+end+s) for s in ['L','R']]
        face=list(doc.getObject('R12FaceEquipment'+end).Links)
        for o in fittings+face:
            for host in [cab,nose]:
                test(local['hardware'],o,host)
        # Nominal end details are fitted to the shell or to another item in the
        # same front moulding. Record all same-mould intersections separately,
        # so their additive cast geometry cannot hide any host-shell collision.
        same_face=[]
        for i,a in enumerate(face):
            for b in face[i+1:]:
                if a.Shape.BoundBox.intersect(b.Shape.BoundBox):
                    test(same_face,a,b)
        local['face_detail_mutual_contacts']=same_face
        if any(o.Name.startswith('R13Face') for o in face):
            for r in same_face:
                if r['common_mm3']>OVERLAP_TOL: report['unintended_intersections'].append([end,'separate front castings',r])
        # Wheels against every fixed assembled neighbour, including both
        # body and chassis halves, underframe panels, beams and end fittings.
        envelopes=[o for o in doc.R10CandidateWheelEnvelopes.Group if 'WheelReference' in o.Name and o.Shape.BoundBox.Center.x*sign>0]
        wheels=[o for o in doc.Objects if o.Name.startswith('R11_'+end+'_Wheel_')]
        assert len(envelopes)==len(wheels)==6
        # Same-yaw wheel-to-running-gear clearances are invariant under rigid
        # movement of the bogie; check the installed wheels at the datum once.
        moving=[o for o in assembly if any(t in o.Name for t in ['Sideframe','Brake_Cylinder','_Bogie_']) and o.Shape.BoundBox.Center.x*sign>0]
        same_bogie=[]
        for name in wheels:
            for other in moving:
                test(same_bogie,name,other)
        local['running_gear_to_wheel']=same_bogie
        for angle in [0,-9.5,9.5,-11,11]:
            print('End',end,'wheel yaw',angle,flush=True)
            yaw=[]
            for obj in envelopes+wheels:
                wheel=obj.Shape.copy()
                wheel.rotate(V(sign*PIVOT,0,0),V(0,0,1),angle)
                for o in fixed:
                    test(yaw,obj,o,sa=wheel)
            local.setdefault('wheel_minimum',{})[str(angle)]={}
            for label,stock in [('envelope',envelopes),('wheel',wheels)]:
                names={o.Name for o in stock}
                candidates=sorted([r for r in yaw if r['a'] in names],key=lambda r:r.get('distance_mm',r.get('bound_mm',0)))
                best=1e9; best_pair=None
                for r in candidates:
                    bound=r.get('distance_mm',r.get('bound_mm',0))
                    if bound>best: break
                    if 'distance_mm' not in r:
                        actual=doc.getObject(r['a']).Shape.copy(); actual.rotate(V(sign*PIVOT,0,0),V(0,0,1),angle)
                        r.update(pair(actual,doc.getObject(r['b']).Shape,True))
                    if r['distance_mm']<best: best=r['distance_mm'];best_pair=[r['a'],r['b']]
                local['wheel_minimum'][str(angle)][label]={'min_mm':best,'pair':best_pair}
            local['wheels'][str(angle)]=yaw
        # Test the rotating bogie hardware itself against the actual fixed
        # floor, shell, interior, beam, pivot bridge, side panels and tanks.
        fixed_names={'R13RetainedCab'+end,'R13Bonnet'+end,'Cab_'+end+'_Interior','Chassis_'+end+'_Final','BodyFinishedNativeDetails','R12DonorBonnetBeam'+end,'R08BeamDetail'+end,'TankModule','R09UnderframePanel'+end+'Right','R09UnderframePanel'+end+'Left','R11RevisedPivot_Bridge_'+end}
        fixed_targets=[o for o in assembly if o.Name in fixed_names]
        assert len(fixed_targets)==len(fixed_names)
        local['swept_bogie_hardware']={}
        for angle in [0,-9.5,9.5,-11,11]:
            records=[]
            for obj in moving:
                shape=obj.Shape.copy()
                shape.rotate(V(sign*PIVOT,0,0),V(0,0,1),angle)
                for target in fixed_targets:
                    b,bb=geom(target)
                    touch=shape.BoundBox.intersect(bb)
                    v=shape.common(b).Volume if touch else 0.0
                    row={'a':obj.Name,'b':target.Name,'bounding_boxes_intersect':touch,'common_mm3':v}
                    records.append(row)
                    if v>OVERLAP_TOL: report['unintended_intersections'].append([end,'bogie hardware '+str(angle),row])
            local['swept_bogie_hardware'][str(angle)]=records
        for cat in ['interfaces','hardware','running_gear_to_wheel']:
            for r in local[cat]:
                if r['common_mm3']>OVERLAP_TOL: report['unintended_intersections'].append([end,cat,r])
        for obj,p in local['glazing'].items():
            for r in p['pairs']:
                if r['common_mm3']>OVERLAP_TOL: report['unintended_intersections'].append([end,'glazing',r])
        for angle,items in local['wheels'].items():
            for r in items:
                if r['common_mm3']>OVERLAP_TOL: report['unintended_intersections'].append([end,'wheel '+angle,r])
    return report
