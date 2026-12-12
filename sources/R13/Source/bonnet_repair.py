"""97302 R13 native donor lower roll and serviceable bonnet retention.

The donor's sectioned lower-roll construction is adapted to R12's registered
local donor branch. The locating tongues fit two pierced bulkhead slots. A
vertical removable 0.60 mm brass pin behind each slot retains the bonnet.
"""
import math
import FreeCAD as App
import Part

V = App.Vector


def add(doc, group, kind, name, label):
    obj = doc.addObject(kind, name)
    if group is not None:
        group.addObject(obj)
    obj.Label = label
    return obj


def box(doc, group, name, dims, base):
    obj = add(doc, group, 'Part::Box', name, name)
    obj.Length, obj.Width, obj.Height = dims
    obj.Placement.Base = V(*base)
    return obj


def boolean(doc, group, name, base, tool, kind):
    obj = add(doc, group, 'Part::' + kind, name, name)
    obj.Base, obj.Tool, obj.Refine = base, tool, False
    return obj


def multi(doc, group, name, parts, kind='MultiFuse'):
    obj = add(doc, group, 'Part::' + kind, name, name)
    if kind == 'Compound':
        obj.Links = parts
    else:
        obj.Shapes = parts
        obj.Refine = True
    return obj


def lower_roll(doc, group, settings):
    # Identical to the released 37025 native section technique; its upper
    # parent, lower envelope sketches, front rake and front cap remain live.
    whole = doc.Nose_R02_WholeParent001
    envelope = doc.Nose_R02_NativeLowerEnvelope
    upper_mask = box(doc,group,'R13BonnetUpperMask',(50,60,32.2),(90,-30,17.8))
    upper_mask.setExpression('Placement.Base.z', 'R13BonnetSettings.RollJoinHeight')
    upper_mask.setExpression('Height','50 mm - R13BonnetSettings.RollJoinHeight')
    upper = boolean(doc,group,'R13BonnetUpperRetained',whole,upper_mask,'Common')
    plane = add(doc,group,'Part::Plane','R13BonnetJoinPlane','Donor lower-roll transition plane')
    plane.Length,plane.Width = 50,60
    plane.Placement.Base = V(90,-30,17.8)
    plane.setExpression('Placement.Base.z','R13BonnetSettings.RollJoinHeight')
    section = boolean(doc,group,'R13BonnetHorizontalSection',whole,plane,'Common')
    limiter = add(doc,group,'Part::Extrusion','R13BonnetLowerLimiter','Registered donor-section lower limiter')
    limiter.Base,limiter.DirMode,limiter.Solid=section,'Custom',True
    slope=float(doc.NoseP001.FrontRake)
    limiter.Dir=V(slope,0,-1)
    limiter.LengthFwd=15*math.sqrt(1+slope*slope)
    limiter.setExpression('Dir.x','NoseP001.FrontRake')
    limiter.setExpression('LengthFwd','15 mm * sqrt(1 + NoseP001.FrontRake ^ 2)')
    doc.recompute([limiter])
    rear_faces=[index for index,face in enumerate(limiter.Shape.Faces,1)
                if isinstance(face.Surface,Part.Plane) and face.BoundBox.XLength < 0.5
                and face.BoundBox.YLength > 30 and face.BoundBox.ZLength > 14]
    if len(rear_faces) != 1:
        raise ValueError('The donor limiter should have one raked transverse rear face')
    aft = add(doc,group,'PartDesign::SubShapeBinder','R13BonnetRollRearFace','Rear face of donor lower limiter')
    aft.Support=[(limiter,['Face'+str(rear_faces[0])])]
    extension=add(doc,group,'Part::Extrusion','R13BonnetRollRearExtension','Extend roll behind the registered seam plane')
    extension.Base,extension.DirMode,extension.Solid=aft,'Custom',True
    extension.Dir=V(-1,0,0)
    extension.LengthFwd=0.16
    full=boolean(doc,group,'R13BonnetFullLowerLimiter',limiter,extension,'Fuse')
    full.Refine=True
    lower = boolean(doc,group,'R13BonnetLowerRetained',envelope,full,'Common')
    joined = boolean(doc,group,'R13BonnetSectionedLowerRoll',upper,lower,'Fuse')
    doc.Nose_R02_OuterWithLowerCap.Base = joined


def property_mm(obj, name, val, comment):
    obj.addProperty('App::PropertyLength',name,'Dimensions',comment)
    setattr(obj,name,val)


def cylinder(doc,group,name,radius,height,where):
    obj=add(doc,group,'Part::Cylinder',name,name)
    obj.Radius,obj.Height=radius,height
    obj.Placement.Base=V(*where)
    return obj


def oriented(doc, name, source, end, label):
    tip=add(doc,None,'App::Link',name,label)
    tip.setLink(source)
    # Keep the local placement of the pre-positioned wire cylinders.
    # Shell/receiver booleans use their global construction datum.
    tip.LinkTransform=source.TypeId=='Part::Cylinder'
    angle=0 if end=='A' else 180
    tip.LinkPlacement=App.Placement(V(),App.Rotation(V(0,0,1),angle))
    return tip


def apply(doc):
    group=add(doc,None,'App::DocumentObjectGroup','R13BonnetConstruction','R13 | removable bonnet and donor lower roll')
    settings=add(doc,group,'App::FeaturePython','R13BonnetSettings','R13 | bonnet fit dimensions')
    for name,val,comment in [
        ('RollJoinHeight',17.8,'Approved donor upper parent retained above this height.'),
        ('TongueWidth',2.0,'Across Y, per tongue.'),
        ('TongueHeight',1.4,'Across Z, per tongue.'),
        ('SocketAllowance',0.20,'Total transverse and vertical clearance, half on each side.'),
        ('PinBore',0.70,'Vertical bore through each tongue.'),
        ('PinStock',0.60,'Removable brass wire diameter.'),
    ]:
        property_mm(settings,name,val,comment)
    lower_roll(doc,group,settings)
    blocks=[]
    slots=[]
    bores=[]
    pins=[]
    for sign,side in [(1,'PlusY'),(-1,'MinusY')]:
        yc=sign*13.70
        root_y=12.70 if sign>0 else -16.20
        root=box(doc,group,'R13BonnetRoot'+side,(1.80,3.50,1.40),(95.57,root_y,24.3))
        tab=box(doc,group,'R13BonnetTongue'+side,(3.93,2,1.40),(93.04,yc-1,24.30))
        tab.setExpression('Width','R13BonnetSettings.TongueWidth')
        tab.setExpression('Height','R13BonnetSettings.TongueHeight')
        tab.setExpression('Placement.Base.y',f'{yc} mm - R13BonnetSettings.TongueWidth / 2')
        tab.setExpression('Placement.Base.z','25 mm - R13BonnetSettings.TongueHeight / 2')
        root.setExpression('Height','R13BonnetSettings.TongueHeight')
        root.setExpression('Placement.Base.z','25 mm - R13BonnetSettings.TongueHeight / 2')
        blocks.extend((root,tab))
        slot=box(doc,group,'R13CabBulkheadSlot'+side,(2.42,2.2,1.6),(93.20,yc-1.10,24.20))
        slot.setExpression('Width','R13BonnetSettings.TongueWidth + R13BonnetSettings.SocketAllowance')
        slot.setExpression('Height','R13BonnetSettings.TongueHeight + R13BonnetSettings.SocketAllowance')
        slot.setExpression('Placement.Base.y',f'{yc} mm - (R13BonnetSettings.TongueWidth + R13BonnetSettings.SocketAllowance) / 2')
        slot.setExpression('Placement.Base.z','25 mm - (R13BonnetSettings.TongueHeight + R13BonnetSettings.SocketAllowance) / 2')
        slots.append(slot)
        bore=cylinder(doc,group,'R13BonnetPinDrill'+side,.35,4.4,(93.88,yc,22.8))
        bore.setExpression('Radius','R13BonnetSettings.PinBore / 2')
        bores.append(bore)
        wire=cylinder(doc,group,'R13BonnetWireBlank'+side,.30,3.80,(93.88,yc,23.10))
        wire.setExpression('Radius','R13BonnetSettings.PinStock / 2')
        pins.append(wire)
    grilles=doc.R12DonorBonnetGrilleSeats
    male=multi(doc,group,'R13BonnetWithLocators',[grilles]+blocks)
    drills=multi(doc,group,'R13BonnetPinTools',bores,'Compound')
    shell=boolean(doc,group,'R13BonnetDrilled',male,drills,'Cut')
    pockets=multi(doc,group,'R13CabReceiverTools',slots,'Compound')
    cab=boolean(doc,group,'R13CabWithReceiverSlots',doc.R13CabA,pockets,'Cut')
    cab.Label='Cab | pierced bonnet locating sockets'
    assembly=doc.AssembledParts
    presentation=doc.ExplodedParts
    before=list(assembly.Group)
    substitution={}
    visible=[]
    for end in 'AB':
        for src,old,new,label in [
            (shell,doc.getObject('R12DonorNose'+end+'Shell'),'R13Bonnet'+end,'Bonnet '+end+' | removable, pinned'),
            (cab,doc.getObject('R13Cab'+end),'R13RetainedCab'+end,'Cab '+end+' | bonnet receivers'),
        ]:
            tip=oriented(doc,new,src,end,label)
            substitution[old.Name]=tip
            visible.append(tip)
            for obj in presentation.Group:
                if obj.TypeId=='App::Link' and obj.LinkedObject==old:
                    obj.setLink(tip)
                    obj.Label=label+' | exploded'
        for side,wire in zip(('PlusY','MinusY'),pins):
            tip=oriented(doc,'R13BonnetPin'+end+side,wire,end,'Bonnet '+end+' | removable brass retainer '+side)
            visible.append(tip)
    retained=[substitution.get(o.Name,o) for o in before]
    assembly.Group=retained+[o for o in visible if o.Name.startswith('R13BonnetPin')]
    doc.recompute()
    for obj in group.Group:
        obj.Visibility=False
    for name in substitution:
        doc.getObject(name).Visibility=False
    for obj in visible:
        obj.Visibility=True
    return {o.Name:o for o in visible}
