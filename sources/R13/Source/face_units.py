"""Build the six actual resin castings at each end from the editable 97302 stocks."""
import FreeCAD as App
V=App.Vector
ROT=App.Rotation

GROUPS={
    'LowerCover':['LowerAccessCover']+['CoverFastener'+str(i) for i in range(1,5)],
    'LeftLampPad':['LeftLampIronPad','LeftIronPadBolt1','LeftIronPadBolt2'],
    'RightLampPad':['RightLampIronPad','RightIronPadBolt1','RightIronPadBolt2'],
    'CentrePlate':['CentrePlate','HeadcodeLip','MarkerLeft','MarkerRight','UpperMarkerTabLeft','UpperMarkerTabRight'],
    'LeftTailLamp':['TailLeft','TailSurroundLeft'],
    'RightTailLamp':['TailRight','TailSurroundRight'],
}


def add(d,g,typ,name,label):
    o=d.addObject(typ,name);g.addObject(o);o.Label=label
    return o


def apply(d):
    group=add(d,d.R12FaceFittingConstruction,'App::DocumentObjectGroup','R13FaceUnits','R13 | serviceable face castings')
    controls=add(d,group,'App::FeaturePython','R13FaceSettings','R13 | casting backing clearance')
    for n,v in [('CoverBacking',.02)]:
        controls.addProperty('App::PropertyLength',n,'Dimensions')
        setattr(controls,n,v)
    cutters={}
    for name in ('CoverBacking',):
        cutter=add(d,group,'App::Link','R13FaceTool'+name,'Donor-shaped rear bedding allowance')
        cutter.setLink(d.Nose_R02_OuterWithLowerCap)
        cutter.LinkTransform=False
        cutter.LinkPlacement=App.Placement(V(-.08+getattr(controls,name).Value,0,0),ROT())
        cutter.setExpression('LinkPlacement.Base.x','R12RegisteredDonorBonnet.LinkPlacement.Base.x + R13FaceSettings.'+name)
        cutters[name]=cutter
    finished={}
    for key,components in GROUPS.items():
        varieties=['A','B'] if key=='CentrePlate' else ['A']
        for e in varieties:
            refs=[d.getObject('R12'+n+'Stock') if n!='CentrePlate' else d.R12HeadcodeBackingBlank for n in components]
            if key=='RightTailLamp':
                # Fuse the already seated bulb and corrected 0.005 mm collar stock.
                # Applying a second trim to their common rear surface creates a
                # spurious sliver on the parent and can leave uncut material.
                refs=[d.R12TailRightTrim,d.R12TailSurroundRightTrim]
            if key=='CentrePlate' and e=='B':
                refs += [d.R08LowerMarkerTabMinusY,d.R08LowerMarkerTabPlusY]
            stock=add(d,group,'Part::MultiFuse',f'R13FaceStock{key}{e}',key+' | original editable stocks')
            stock.Shapes=refs
            stock.Refine=True
            if key=='RightTailLamp':
                finished[key,e]=stock
                continue
            part=add(d,group,'Part::Cut',f'R13FaceCast{key}{e}',key+' | conformal rear seat')
            part.Base=stock
            part.Tool=cutters['CoverBacking'] if key=='LowerCover' else d.R12DonorBonnetOuterVolume
            part.Refine=False
            finished[key,e]=part
    for e in 'AB':
        group_obj=d.getObject('R12FaceEquipment'+e)
        linked=[]
        for key in GROUPS:
            link=add(d,group,'App::Link',f'R13Face{e}{key}',f'End {e} | {key}')
            source=finished.get((key,e),finished[key,'A'])
            link.setLink(source);link.LinkTransform=True
            link.LinkPlacement=App.Placement(V(),ROT(V(0,0,1),180 if e=='B' else 0))
            linked.append(link)
        linked+= [d.getObject('R12Face'+e+suffix) for suffix in ['Headlight','MUSocketLeft','MUSocketRight']]
        group_obj.Links=linked
    d.recompute()
    for obj in group.Group:obj.Visibility=False
    return controls
