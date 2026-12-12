"""Match the lower cab returns to the exposed roll while retaining the inset grille seats."""
import FreeCAD as A, Part, Sketcher
from FreeCAD import Vector as V

# Model millimetres. The front y ordinate is measured at the reference section, x=95.44.
# The return eases into the cab over 6.04 mm longitudinally. The lowest section is
# below the shell so the cutter does not leave a transverse line on its underside.
SECTIONS=[(12.4,16.48),(14.08,16.559),(14.12,16.634),(14.22,16.709),(14.50,16.81),(14.90,16.887),
          (15.45,16.943),(16.05,16.972),(16.58,16.981),(17.07,16.990),
          (24.52,16.990),(25.4,17.65)]
def points(side,y):
    y_at_limit=18.65+(y-18.65)*(95.55-89.4)/(95.44-89.4)
    p=[(89.4,side*18.65),(95.55,side*y_at_limit),(95.55,side*21),(89.4,side*21)]
    return p if side==1 else list(reversed(p))
def apply(d):
    group=d.R13LowerSillNativeEdits
    group.Label='Lower sill | editable return sections and trim allowance'
    settings=d.addObject('App::DocumentObjectGroup','R13SillSettings')
    settings.Label='Lower sill | fit allowance per side'
    group.addObject(settings)
    if 'LateralAllowance' not in settings.PropertiesList:
        settings.addProperty('App::PropertyLength','LateralAllowance','Sill fit','Outward trim allowance per side. Nominal 0.00 mm.')
    settings.LateralAllowance=0
    for side,tag in [(1,'PlusY'),(-1,'MinusY')]:
        loft=d.getObject('R13SillReliefLoft'+tag)
        profiles=[]
        for i,(z,y) in enumerate(SECTIONS):
            name=f'R13SillRelief_{tag}_{i:02d}'
            s=d.getObject(name)
            if s is None:
                s=d.addObject('Sketcher::SketchObject',name)
                group.addObject(s)
            if s.GeometryCount:
                for index in reversed(range(s.GeometryCount)):
                    s.delGeometry(index)
            ps=points(side,y)
            for j,(a,b) in enumerate(zip(ps,ps[1:]+ps[:1])):
                ii=s.addGeometry(Part.LineSegment(V(*a,0),V(*b,0)),False)
                s.addConstraint(Sketcher.Constraint('Block',ii))
            s.Placement=A.Placement(V(0,0,z),A.Rotation())
            s.Label=f'{tag} sill return at Z {z:.2f} mm'
            s.Visibility=False
            profiles.append(s)
        loft.Sections=profiles
        loft.setExpression('Placement.Base.y',('' if side==1 else '-')+'R13SillSettings.LateralAllowance')
        loft.Visibility=False
    return len(SECTIONS)
