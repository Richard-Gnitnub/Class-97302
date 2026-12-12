"""R13 quarter-light pocket and insertion seat register on each side of the donor cab."""
import FreeCAD as App
def apply(doc, amount=0.03):
    """Move the two matched pocket/insert pairs along their own face normals.

    The four manufacturing features share the established pair of aperture sketches.
    The glass, aperture cuts, outer loft and fitted driver seals keep their donor datums.
    """
    sheet=doc.R12CabParameters
    sheet.set("A12","Forward quarter-light seat register")
    sheet.set("B12",f"{amount:.6f} mm")
    sheet.setAlias("B12","QuarterSeatRegister")
    sheet.set("C12","Outward normal offset of quarter-light pocket and painted support together.")
    touched=[]
    for code in (2589,2591):
        plate=doc.getObject(f"SideMountPlate_{code}")
        normal=App.Vector(plate.Dir);normal.normalize()
        for feature in (plate,doc.getObject(f"SidePaintedRecess_{code}")):
            for axis in "xyz":
                feature.setExpression("Placement.Base."+axis,f"{getattr(normal,axis):.15g} * {sheet.Name}.QuarterSeatRegister")
            touched.append(feature.Name)
    return touched
