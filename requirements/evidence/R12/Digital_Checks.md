# 97302 R12 digital checks

The release master is `Class97302_Native_Modular_R12.FCStd`. The renderer and assembled fit checks use the same release geometry. The headless and styled versions keep identical saved BREP entries and native construction data. Their SHA-256 values differ because the styled file restores the saved view and component appearance.

| Check | Result |
| --- | --- |
| Native cab and bonnet | Two cab instances and two bonnet instances. Each is a valid single solid under ordinary Open CASCADE validation. |
| Cab-to-bonnet gap | 0.1200 mm at both ends with zero material overlap. Native axial stations are 95.45 mm and 95.57 mm from the centre. |
| Upper bonnet alignment | Largest sampled lateral step 0.001760 mm at the upper shoulder. Largest sampled height step 0.000567 mm over the crown out to ±14 mm. Maximum sampled upper face-normal angle 3.221°. These values describe samples only. |
| Buffer-beam relief | 0.103605 mm clearance at each end after relieving the hidden upper wings, with zero common volume. The beams pass extended Boolean-operation checking. |
| Cab glazing | 18 donor-based clear panes. Nine per end. Separate surrounds on three windscreens, two driver's windows and two door windows per end. The quarter windows retain the painted reveals and panes. |
| Source preservation | Both original masters match their recorded SHA-256 digests after the work. |

## Assembled fit

FreeCAD 1.1.4 reopened the saved native file and recomputed 97 features in the requested checks. Both cabs, both donor bonnets and all 18 panes remained valid single solids. All panes clear the cab material. The closest seat has 0.054738 mm clearance. The front panes each have 0.150 mm clearance. No wiper intersects the glazing.

The bonnet clears the chassis by 0.279214 mm and the separate grille inserts by 0.100000 mm. Cab keys, body, roof and the relieved beam have zero material overlap. Cab interiors have zero-volume seating contact. Centred wheel-envelope clearance is 0.643474 mm at ±9.5°. The ±11° stress position still reports a small common volume of 0.000072251 mm³ per sample. The equivalent R11 stress overlap was 0.289579 mm³ per sample.

The finish-reference solid seats include light overlap with their mounting zones. The largest common volumes are 0.410136 mm³ per multiple-working socket, 0.364224 mm³ per horn foot, 0.206466 mm³ per nose handrail and 0.044445 mm³ per wiper arm. The digital check records these contacts explicitly.

## Open geometry

The retained 97302 lower sill steps by up to 0.676 mm at Z = 16 mm. The comparison views also show the opening between the donor lower lip and the retained buffer beam, and the edge shadow around the separate headcode plate. The exact donor bonnet retains two lower-roll C0 edge diagnostics per end under extended Boolean-operation checking. The cabs also return extended Boolean-operation diagnostics for self-intersecting vertices and small edges. Ordinary solid validity passes for all four shells. The extended diagnostics remain open. The No. 2 small fitting arrangement retains R11 evidence where a dated same-period close-up could not establish the details. Seats for the wire fittings and multiple-working sockets represent installed positions. Their print, drill and retention tolerances remain unqualified.

## Physical work pending

Resin part printing, support removal, curing, paint thickness, clear PET cutting, cab and bonnet fitting, fastening, and running tests remain open. The separate bonnet uses a proposed adhesive assembly seam. The native clash check establishes alignment and clearances but provides no retention test result.
