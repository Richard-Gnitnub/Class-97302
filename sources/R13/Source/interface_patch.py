"""Preserve the cab doors; put the pivot bridge and all four matching fixings inboard."""
import FreeCAD as App

def apply(doc):
    params=doc.addObject('App::FeaturePython','R13BridgeMountSettings')
    params.Label='R13 | bridge width, chassis fixing centres and nut clearance'
    for n,v in [('OuterHalfWidth',14.0),('LegWidth',4.5),('FixingHalfCentres',11.75),('NutBossBottom',15.4),('NutBossTop',18.1),('NutCounterboreDepth',1.90)]:
        params.addProperty('App::PropertyLength',n,'Bridge')
        setattr(params,n,v)
    P='R13BridgeMountSettings.'
    for src in 'AB':
        top=doc.getObject('PivotBridgeTop'+src)
        top.setExpression('Placement.Base.y','-'+P+'OuterHalfWidth')
        top.setExpression('Width','2 * '+P+'OuterHalfWidth')
        for side,sg in [('L',-1),('R',1)]:
            leg=doc.getObject('PivotBridgeLeg'+src+side)
            leg.setExpression('Width',P+'LegWidth')
            leg.setExpression('Placement.Base.y',P+'OuterHalfWidth - '+P+'LegWidth' if sg==1 else '-'+P+'OuterHalfWidth')
            centre=('' if sg==1 else '-')+P+'FixingHalfCentres'
            for stem in ('BridgeFixHole','BridgeNutPocket','BridgeNutBoss'):
                p=doc.getObject(stem+src+side)
                if stem=='BridgeNutBoss':
                    p.setExpression('Placement.Base.y',centre+' - Width / 2')
                    p.setExpression('Placement.Base.z',P+'NutBossBottom')
                    p.setExpression('Height',P+'NutBossTop - '+P+'NutBossBottom')
                else:
                    p.setExpression('Placement.Base.y',centre)
                    if stem=='BridgeNutPocket':
                        # Open the nut trap at the raised boss underside.
                        p.setExpression('Placement.Base.z',P+'NutBossBottom - 0.10 mm')
                        p.setExpression('Height',P+'NutCounterboreDepth')
    doc.recompute()
    return params
