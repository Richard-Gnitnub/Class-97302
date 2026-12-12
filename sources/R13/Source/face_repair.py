"""Correct the original conformal cut for the A/B right tail-lamp surround."""
import FreeCAD as App


def apply(doc):
    stock=doc.R12TailSurroundRightStock
    settings=doc.R13BonnetSettings
    settings.addProperty('App::PropertyLength','LampSurroundProjection','Dimensions',
                         'Forward registration of right tail lamp collar relative to its R12 stock')
    settings.LampSurroundProjection=.005
    stock.setExpression('LinkPlacement.Base.x','-0.84 mm + R13BonnetSettings.LampSurroundProjection')
    doc.recompute()
    for end in 'AB':
        obj=doc.getObject('R12Face'+end+'TailSurroundRight')
        shape=obj.Shape
        if not shape.isValid() or len(shape.Solids)!=1:
            raise ValueError('Tail-lamp surround invalid at '+end)
        shape.check(True)
    return settings
