# Class 97302 project profile

Preserve the delivered [R13 native master and manufacturing files](../../sources/R13/) under the [baseline manifest](../../baselines/R13/manifest.json). R13 is the current starting model and the candidate baseline for physical fit trials. The [current handoff](../../README.md#next-modelling-iteration) records the next task. For a new revision, copy the native master to a revision-labelled file under `development/<revision>/` and work on that copy.

## Select the editable route

The saved FCStd contains native donor construction, 97302-specific features and their fitted assembly. Edit the named native controls and their dependent stock, tool and final features. `R13ExplodedAssembly` uses links to the fitted parts for inspection. Hidden purchased-part solids, envelopes and drive centrelines define reference interfaces. Check a retained donor shape's dependencies before assuming its geometry can be changed by editing a parameter.

| Area | Construction route | Check when affected |
| --- | --- | --- |
| Cab, glazing and sill | `R12CabParameters.QuarterSeatRegister` and `R13SillSettings.LateralAllowance`. | Both ends, window seats and PET, wiper clearance, registered cab-to-bonnet sill and the printed hosts. |
| Bonnets and end fittings | `R13BonnetSettings` for roll, tongue, socket and pin dimensions. `R13HardwareConstruction` and `R13FaceUnits` hold the small features and separate fittings. | Lower wall, rear mating section, grilles, pin access and retention, and the relevant end shells and fit specimens. |
| Chassis, bridges and bogies | `R13BridgeMountSettings` and `R11MechanismParameters`. Keep both chassis halves with their matched bridges. | Four screw passages, nut traps and cab clearance. Check pivots, carrier and keeper, wheelsets and sideframes through the affected yaw and axle travel. |
| Motor and drive | `DriveParameters`, `Common_Motor_Tray` and the chassis fixings. Use the motor and shaft envelopes and `DriveCentrelineA` and `DriveCentrelineB` to establish the R13 datums. | Match actual motor, gears and Cardans. Check mount grid, gearbox fit, joint angle, plunge, engagement and removal clearance at both ends. |

Use the [native editing guide](../../sources/R13/Editing_and_Assembly.md), [prototype evidence](../../sources/R13/Verification/Prototype_Evidence.md) and [R13 requirements and output map](../../docs/R13_TRACEABILITY.md#feature-trace) for the selected feature. The model represents the named April 2019 condition in OO 1:76.2. Work in model millimetres from railhead Z0. End A is No. 2 at +X.

## Commands and outputs

Run from the repository root. Use CPython 3.12.3 for the regression shell wrapper. Native commands use [pinned FreeCAD 1.1.4, OCCT 7.8.1 and Python 3.13.16](../../docs/FREECAD_RUNTIME.md).

```bash
bash scripts/freecad_runtime.sh sources/R13/Source/verify_bridge_parameter_edit.py \
  /path/to/working-copy.FCStd /path/to/bridge-check.json
bash scripts/freecad_runtime.sh sources/R13/Source/Manufacture/print_r13.py \
  /path/to/saved-master.FCStd /path/to/fresh-export-directory --scope coupons
bash scripts/run_regression.sh /path/to/fresh-report-directory
```

The bridge probe edits and restores a representative parameter in memory. Check changed parts against the intended dimensions after saving and reopening the working master. For a bridge-only export, [print_bridge_trial.py](../../sources/R13/Source/Manufacture/print_bridge_trial.py) takes the saved master, output directory and JSON report path. It retains R13 coupon names and nominal labels. Verify the measured axes and label new delivery files for the tested revision.

The archived [R13 rebuild](../../sources/R13/Source/rebuild_release.py) takes the [hash-identified delivered R12 master](../../sources/R13/Verification/Source_identity.json) and an empty output folder through the same FreeCAD wrapper. It reproduces R13. Obtain the R12 file from its delivery archive when reproducing the baseline.

Use the [manufacturing and fit guide](../../sources/R13/Manufacture/Print_and_fit_trials.md) for FDM and resin STLs, 1:1 PET patterns, fit specimens and X1C plates. The exporter’s `changed` scope filters by R13 object names. Select the actual changed components or a suitable export scope and inspect the resulting meshes, build items and layers. The [R13 print workflow](../../sources/R13/Source/Manufacture/print_workflow.sh) documents the preserved plate routes. Use the actual slicer version and project settings for new print evidence. The [clean-checkout regression](../../README.md#run-the-regression) checks the preserved R13 package and its evidence.

## Handoff

Keep the short current handoff under [Next modelling iteration](../../README.md#next-modelling-iteration). Record actual results and the tested revision against the relevant interface in the [physical evidence register](../../requirements/requirements.json). Mark trials pending until measured.
