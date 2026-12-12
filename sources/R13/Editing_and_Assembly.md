# 97302 Super Slug R13
## Using the native master

Open `Class97302_Native_Modular_R13.FCStd` in FreeCAD 1.1.x. The file opens in the fitted arrangement. It contains the donor construction, the 97302-specific features and the editable R13 changes. The CAD opens with 220 fitted parts and records 220 matching exploded links. Dimensions are model millimetres. X runs longitudinally, Y across the body and Z upwards from railhead. End A is No. 2 (+X). End B is No. 1 (−X).

| Feature or control | What an edit changes |
| --- | --- |
| `R12CabParameters.QuarterSeatRegister` | Moves each forward-quarter mounting plate and matching recess together along the local normal. The aperture and PET pane retain their donor datums. |
| `R13SillSettings.LateralAllowance` | Adjusts the transverse lower-sill trim per side. Zero is nominal. The paired End B follows End A. |
| `R13BonnetSettings.RollJoinHeight` | Sets the native section that controls the lower roll. Recheck the lower wall, the rear mating section and each grille if changing it. |
| `R13BonnetSettings.SocketAllowance` | Sets total tongue-to-slot clearance in width and height. The nominal 0.20 mm gives 0.10 mm on each side. |
| `R13BonnetSettings.PinBore` and `PinStock` | Change hole and wire diameters separately. The nominal 0.70 mm bore and 0.60 mm wire give 0.05 mm radial clearance. |
| `R13HardwareConstruction` | Contains the concealed wheel-pocket reliefs, wire drills and conformal fitting backs. |
| `R13BridgeMountSettings` | Sets bridge width, transverse fixing centres and the height of the underside nut bosses. At nominal, the bridge is 28.00 mm wide and the left/right screw centres are 23.50 mm apart. Both chassis halves follow the same expression. |
| `R13FaceUnits` | Contains the printable marker panels, lamp units, access cover and lamp-iron pads. Original stocks remain editable. |

For an exploded inspection, hide the displayed fitted, finish and hardware groups and show `R13ExplodedAssembly`. The supplied FreeCAD view macro switches the complete display and restores it when run again. The links in the exploded arrangement point to the actual fitted components.

## Rebuilding the native model

The saved FCStd supports ordinary edits without external Python. For an independent build, run `Source/rebuild_release.py` in the installed FreeCAD 1.1.x Python environment. Pass the delivered R12 FCStd path and an empty output directory. The script checks the source checksum, executes the supplied native repair with its documented group-transfer correction, applies the R13 feature edits, then writes a new native master. Historical and later 37025 donor geometry is already embodied in the R12 tree and lower-roll construction.

## Pivot bridges and removable bonnets

Keep the R13 chassis halves and R13 bridges together. The four screw and nut centres moved 1.50 mm inboard per side relative to the old assembly. The recessed cab doors retain their original outside and inside walls. Fit the matched bridge and chassis hardware, then check each bogie in both directions.

To release a bonnet, remove the chassis and the corresponding buffer-beam module. Release any removable PVA spot at the pin exits and pull both 0.60 mm brass pins down. Slide the bonnet forwards at least 3 mm to clear the tongues. Reverse the sequence to refit it.

## Bench checks

Use the verified print files and their local instructions in `Manufacture/`. The fit-test register identifies the replacement for each of the original 17 candidate STLs. Keep the first physical measurements with the machine, material, cure and paint conditions. A digitally clear nominal interface can tighten after resin cure, paint or adhesive.

