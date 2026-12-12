# Class 97302 engineering regression

This branch is an engineering checkpoint. The workstation disconnected before the release files could be committed and the aggregate checks could run. The scripts and records here support continuation. Release approval and all physical trials remain open.

## Candidate baseline

The original Complete Project archive contains the editable native R13 assembly, its 220 fitted assembly components, 220 matching exploded links, 18 glazing panes, standalone manufacture files and three X1C first-fit projects. The original release decision records “Digitally verified for physical fit trials”. Owner approval of the regression baseline is pending.

The native master is Class97302_Native_Modular_R13.FCStd (92,535,510 bytes), SHA-256 cf0695a8db38b2de0ea753497efd217dc12ef7f79486dc37a8df3ba3d8f6d944. The Complete Project archive has SHA-256 73e55ac78258d4b04c47a7afa0177f4ef8b23581a6a48b54eea5208ec840eb88. The First Fit Trials archive has SHA-256 ae32e4c358b7d14d9e21def2d4728314fc084859a75d47eaf0eb1f2c1ca355d1. Candidate units are millimetres, OO 1:76.2. Candidate native toolchain is FreeCAD 1.1.4, commit 4fd3bf320d9566a27e60069fc8387448aaa3a094, OCCT 7.8.1 and Python 3.13.16. The archived plate readbacks used Bambu Studio 2.9.2.62.

The released master reopened locally in the matching native runtime. A local native-source check passed on all 137 STL routes. It verified 92 installed BREP signatures, 12 live bounds, 26 native geometry references for derived outputs and seven routes to documented gauge dimensions. Separate 3MF inspection found all seven printable trial objects across the three plates and matched their triangle geometry to the supplied STLs.

## Continuation

Use the supplied complete archive as the byte-preserved sources/R13 tree. Run the source, CAD, manufacturing and live export checks on an exact commit. The workflow must retain their separate reports and show the specific failures from the intentional mutations. Record any fit, running or print trial against the same release identity when physical evidence becomes available.
