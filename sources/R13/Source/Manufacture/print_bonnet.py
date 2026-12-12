"""Partition the donor shoulder into its exact native isoparametric faces for meshing.

The seven curves limit the aspect ratio of triangles created on the tightly
parameterised shoulders. No exterior control point, mating feature or print
allowance changes. The sewn solid is temporary manufacturing geometry.
"""
import Part


def partition_for_mesh(shape):
    if len(shape.Solids) != 1:
        raise ValueError("Expected one bonnet solid")
    matches = []
    for face in shape.Faces:
        surface = face.Surface
        if (isinstance(surface, Part.BSplineSurface)
                and (surface.UDegree, surface.VDegree) == (3, 2)
                and (surface.NbUPoles, surface.NbVPoles) == (27, 31)
                and face.BoundBox.ZMax > 40):
            matches.append(face)
    if len(matches) != 1:
        raise ValueError("Expected the registered 37025 upper bonnet surface once")
    face = matches[0]
    u_first, u_last = 1.49, 1.725
    stations = [u_first + i * (u_last - u_first) / 6 for i in range(7)]
    v_first, v_last = face.ParameterRange[2:]
    edges = [face.Surface.uIso(u).toShape(v_first, v_last) for u in stations]
    split_faces = Part.makeSplitShape(shape, [(edge, face) for edge in edges])[1]
    shell = Part.makeShell(split_faces)
    if not shell.isClosed() or not shell.isValid():
        raise ValueError("Native shoulder subdivision failed its closed-shell check")
    solid = Part.makeSolid(shell)
    if len(solid.Solids) != 1 or not solid.isValid() or solid.Volume <= 0:
        raise ValueError("Shoulder subdivision did not retain one positive solid")
    return solid, {
        "method": "Native donor U-isocurve face partition for tessellation",
        "native_face_count": len(shape.Faces),
        "subdivided_face_count": len(solid.Faces),
        "original_surface_degree_uv": [3, 2],
        "native_u_stations": stations,
        "native_v_extent": [v_first, v_last],
        "absolute_linear_deflection_mm": 0.009,
        "angular_deflection_degrees": 5,
        "closed_native_shell": shell.isClosed(),
        "single_positive_valid_solid": True,
    }
