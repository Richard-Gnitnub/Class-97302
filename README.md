# Class 97302 engineering regression

![Network Rail locomotive 97302 piloting a stone blower on the Cambrian Coast](docs/images/97302-cambrian-coast.jpg)

Network Rail 97302 on the Cambrian Coast, 22 August 2020. Photo by Probinaries, resized by Wikimedia Commons. [Source](https://commons.wikimedia.org/wiki/File:Class_37_97302.jpg) · [CC BY-SA 4.0](https://creativecommons.org/licenses/by-sa/4.0/)

R13 is the candidate baseline for review. The delivered verification decision clears the native model and manufacturing files for physical fit trials. Owner baseline approval and physical results are pending. The regression checks the preserved delivery.

| Review item | File |
| --- | --- |
| Assembled locomotive, opens directly in FreeCAD | [R13 native master](sources/R13/Class97302_Native_Modular_R13.FCStd) |
| Exploded inspection | [Illustration](sources/R13/Views/Class97302_R13_Exploded.png) and [FreeCAD view toggle](sources/R13/Source/Toggle_R13_Exploded.FCMacro) |
| First-fit 3MF print plates | [Interface gauges](sources/R13/Manufacture/X1C/R13_X1C_01_Interface_gauges.3mf), [bogie carrier and keeper](sources/R13/Manufacture/X1C/R13_X1C_02_Bogie_carrier_and_keeper.3mf), [pivot bridge mount](sources/R13/Manufacture/X1C/R13_X1C_03_Pivot_bridge_mount.3mf) |
| Exact source, inventory, release evidence and provenance | [Baseline manifest](baselines/R13/manifest.json) |
| Requirements, native controls, manufacturing routes and physical evidence | [Traceability notes](docs/R13_TRACEABILITY.md) and [requirements register](requirements/requirements.json) |
| Original release evidence | [Engineering verification](sources/R13/Class97302_R13_Engineering_Verification.pdf) and [release decision](sources/R13/Verification/R13_Release_Decision.json) |

## R13 subassembly status

The physical trials below are **NOT RUN**. Powered drivetrain fit is **BLOCKED**. Both ends are covered where applicable.

| Subassembly | Current R13 status | Required next |
| --- | --- | --- |
| Central body and roof | Fitted body, roof, grilles and nameplates are in the native model and print exports. | Print in the intended resin and check the body-to-chassis fit and the seating of the grilles and trim after cure and paint. |
| Cabs, interiors and locating keys | Both cabs are fitted. The repaired lower sill and locating interfaces have digital checks. | Print the registered sill samples and keys. Measure the sill transition and check cab seating after cure and paint. |
| Cab glazing and wipers | Nine PET panes per cab, their seats and the wiper clearances have digital checks. | Print the two glazing-seat specimens and cut 0.25 mm PET. Check coverage, bow, flushness and adhesive allowance after paint. |
| Removable bonnets and pin locks | Both bonnets have two tongues and two pin captures per end. The fitted geometry and lock specimens are checked digitally. | Print the lock specimens. Check insertion, retention and removal with 0.60 mm brass pins. |
| Buffer beams and end fittings | Beam carriers, buffers, separate face castings, grilles and fabrication references are included. Captive hardware checks use nominal geometry. | Print or fabricate the fittings. Check seating, wire pilot holes, retention and access to the bonnet pins. |
| Chassis halves and pivot bridges | Four revised fixing bores, nut traps and cab clearances have digital checks. | Print Plate 03. Verify screw passage, nut seating and access with actual M2 hardware. Check pivot movement with the matched parts installed. |
| Bogies and sideframes | Both bogies and four sideframes are included. Wheel clearances have digital checks at 0°, ±9.5° and ±11°. | Fit the printed carriers, bolsters and sideframes. Check free movement with the actual wheelsets and body installed. |
| Wheelsets, bearings and keepers | Bearing seats and keeper geometry have digital checks. Plate 02 contains the carrier and keeper. | Print Plate 02 and measure axle sliding, bearing capture, wheel back-to-back, insulation and sideplay with bought hardware. |
| Coupler arms | Both NEM arms and their mounting hardware are represented in the fitted model. | Check latch and retention with the intended couplers, then check clearances with a coupled vehicle. |
| Underframe detail | Tank, panels and brake cylinders are in the fitted inventory and print exports. | Print and dry-fit the details. Check clearance around the installed running gear. |
| Motor tray and drivetrain | Common tray and drive datums are delivered. Powered drivetrain fit is **BLOCKED**. | Select a matched gear set and working coupling. Check articulation, plunge, engagement and packaging in the native model before powered tests. |

Start with the first-fit specimens and print plates. After bench fit, test the assembled locomotive in both directions on the actual 505 mm route and transitions. Record results against the tested revision and hardware. [First-fit guide](sources/R13/Manufacture/Print_and_fit_trials.md#smallest-first-session) · [Physical evidence register](requirements/requirements.json#L843)

## Next modelling iteration

Start from a copy of the R13 native master for the next editable revision. Use the [project profile](.agents/skills/PROJECT_PROFILE.md) to select the construction route and checks. Record the current revision, changed files, checks, outstanding issues and next action here.

R13 geometry remains unchanged. The [regression runner](scripts/run_regression.py) checks the ten retained requirements, seven physical trial IDs and three deliberate defects. Review `traceability.json` for the seven controls that remove or alter evidence in memory. The digital definitions and required physical evidence are pinned to [the recorded R13 register](https://github.com/Richard-Gnitnub/Class-97302/blob/9daefc1b101148fa359fef9e5a0398be5ab50f5d/requirements/requirements.json). Physical trial results remain separate.

For powered development, select one matched gearbox and Cardan arrangement and bind its hardware to both R13 bogie, chassis and motor datums. Compare the separate R05 drive study if it is the intended donor. Check shaft angle, plunge, engagement and removal space through the intended motion before changing the tray or chassis. Power fit remains **BLOCKED**. The R13 first-fit specimens and Plates 01–03 remain ready for separate bench work.

## Run the regression

Use a clean checkout. GitHub Actions runs the stable `locomotive-regression` job on pull requests to `main` and pushes to `main`. A run records the tested commit and Git tree, free of local changes. For a pull request, it records the head commit as well. The corresponding workflow artifact retains the separate reports and logs, including the detected deliberate defects.

```bash
bash scripts/run_regression.sh /path/to/new/report-directory
```

The workflow provisions the pinned native runtime and runs the same command. See [the runtime setup](docs/FREECAD_RUNTIME.md) for local prerequisites.

### What the regression protects

1. **Evidence identity.** The runner requires a clean checkout and a fresh report directory. It records the tested Git commit and tree. The source check compares file inventories, sizes and SHA-256 hashes with the delivered checksums and R13 manifest. The traceability check verifies requirement sources, recorded hashes, and links to native and manufacturing checks. [Runner](scripts/run_regression.py) · [Source check](scripts/verify_source.py)
2. **Design and manufacturing drift.** FreeCAD reopens the saved model and checks fitted geometry, links and interfaces. The manufacturing checks inspect the exported meshes, PET patterns and actual 3MF build items, including their placement. Slicer evidence comes from the saved readback tied to each 3MF hash. [CAD checks](scripts/verify_cad.py) · [Native export checks](scripts/verify_native_exports.py) · [Manufacturing checks](scripts/verify_manufacturing.py)
3. **Deliberate defect tests.** The job drops a glazing pane from the fitted assembly, shifts a bearing bore by 0.25 mm and removes the printable keeper from Plate 02 while leaving its mesh and metadata in place. It runs the relevant geometry or build check directly on each altered copy and requires the expected failure. [CAD defects](scripts/verify_cad.py#L569) · [3MF defect](scripts/verify_manufacturing.py#L428)

Keep each engineering claim tied to its source revision and scope. The R11 ideal 505 mm curve study is R11 evidence. The R13 physical track trial remains **NOT RUN**. Chat summaries and new evidence still need source and revision checks. CI evaluates the baseline and verifiers in the tested checkout, so owner review must check changes to both against the prior revision. Record an intentional design change as a new revision with its requirement, native model, manufacturing output and verification evidence. [Traceability notes](docs/R13_TRACEABILITY.md) · [Repository review rules](AGENTS.md)

## Reuse on the next locomotive

Keep the stable job, digest manifest, runtime, report envelope and separate physical evidence records. Replace the revision-specific assembly census, fits and manufacturing contracts with evidence from the next locomotive. Add a defect case that targets the actual manufacture or assembly step that could omit each critical feature. The public Engineering Regression Framework repository currently supplies a README and licence. This implementation runs independently.
