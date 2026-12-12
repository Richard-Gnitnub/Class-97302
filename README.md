# Class 97302 engineering regression

![Network Rail locomotive 97302 piloting a stone blower on the Cambrian Coast](docs/images/97302-cambrian-coast.jpg)

Network Rail 97302 on the Cambrian Coast, 22 August 2020. Photo by Probinaries, resized by Wikimedia Commons. [Source](https://commons.wikimedia.org/wiki/File:Class_37_97302.jpg) · [CC BY-SA 4.0](https://creativecommons.org/licenses/by-sa/4.0/)

R13 is the candidate baseline for review. The delivered verification decision clears the native model and manufacturing files for physical fit trials. Owner baseline approval and physical results are pending. The workflow checks the delivery without changing its geometry or tolerances.

| Review item | File |
| --- | --- |
| Assembled locomotive, opens directly in FreeCAD | [R13 native master](sources/R13/Class97302_Native_Modular_R13.FCStd) |
| Exploded inspection | [Illustration](sources/R13/Views/Class97302_R13_Exploded.png) and [FreeCAD view toggle](sources/R13/Source/Toggle_R13_Exploded.FCMacro) |
| First-fit 3MF print plates | [Interface gauges](sources/R13/Manufacture/X1C/R13_X1C_01_Interface_gauges.3mf), [bogie carrier and keeper](sources/R13/Manufacture/X1C/R13_X1C_02_Bogie_carrier_and_keeper.3mf), [pivot bridge mount](sources/R13/Manufacture/X1C/R13_X1C_03_Pivot_bridge_mount.3mf) |
| Exact source, inventory, release evidence and provenance | [Baseline manifest](baselines/R13/manifest.json) |
| Requirements, native controls, manufacturing routes and physical evidence | [Traceability notes](docs/R13_TRACEABILITY.md) and [requirements register](requirements/requirements.json) |
| Original release evidence | [Engineering verification](sources/R13/Class97302_R13_Engineering_Verification.pdf) and [release decision](sources/R13/Verification/R13_Release_Decision.json) |

## Run the regression

Use a clean checkout. GitHub Actions runs the stable `locomotive-regression` job on pull requests to `main` and pushes to `main`. A run records the tested commit and Git tree, free of local changes. For a pull request, it records the head commit as well. The corresponding workflow artifact retains the separate reports and logs, including the detected deliberate defects.

```bash
bash scripts/run_regression.sh /path/to/new/report-directory
```

The workflow provisions the pinned native runtime and runs the same command. See [the runtime setup](docs/FREECAD_RUNTIME.md) for local prerequisites. Source, native CAD and manufacturing checks use the original candidate files. The defect checks change disposable geometry or print data and require specific semantic diagnoses. Physical evidence is recorded independently in the requirements register.

## Reuse on the next locomotive

Keep the stable job, digest manifest, runtime, report envelope and separate physical evidence records. Replace the revision-specific assembly census, fits and manufacturing contracts with evidence from the next locomotive. Add a defect case that targets the actual manufacture or assembly step that could omit each critical feature. The public Engineering Regression Framework repository currently supplies a README and licence. This implementation runs independently.
