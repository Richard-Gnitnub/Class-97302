# 97302 R13 engineering traceability

This requirements register identifies the delivered R13 as the candidate baseline for owner review. The 28 November 2026 release decision authorises digital delivery for physical fit trials. The recovered records contain no owner sign-off for finished fit or running. The 27 November engineering candidate documents the original sill defect and repair intent.

The native master is `Class97302_Native_Modular_R13.FCStd`, SHA-256 `cf0695a8db38b2de0ea753497efd217dc12ef7f79486dc37a8df3ba3d8f6d944`. The delivered project ZIP has SHA-256 `73e55ac78258d4b04c47a7afa0177f4ef8b23581a6a48b54eea5208ec840eb88`. The master opens fitted in FreeCAD 1.1.4 and includes `R13ExplodedAssembly` and the matching 220 links. [Open the native assembly](../sources/R13/Class97302_Native_Modular_R13.FCStd) · [Exploded view](../sources/R13/Views/Class97302_R13_Exploded.png) · [Trial plates](../sources/R13/Manufacture/X1C/) · [Delivered project ZIP](https://chatgpt.com/library?file_id=libfile_fde3_f-c772ebdff4e08191abf6b0a1223e606c_70bf8b2512dc8191ac3bdbde9b4d5fe7&account_id=personal)

## Feature trace

The Maryport collar pilot check compares the planned feature with the saved manufacturing operation and its simulated cut. For R13, the equivalent comparison reads the actual STL or 3MF build item and binds it to native geometry. A fitted part, mesh listed in a parts schedule or component stored inside a 3MF can exist while the output omits its geometry or printable instance.

| Requirement | Native evidence | Manufacturing evidence |
| --- | --- | --- |
| R13-001 configuration | Exact part identities in the fitted groups, matching exploded links and saved view. | Separate process routes for printed parts, bought hardware, PET and fabricated wire. |
| R13-002 body and chassis | Both ends, keys, cab, bonnet, body, roof, beam and chassis interfaces. Direct sill samples and retained section controls. | Both cab and bonnet pairs, both chassis halves, key/interface specimens and eight sill specimens. |
| R13-003 glazing | Nine exact pane identities per end, seats, wipers and interference. | 18 true-plane PET patterns, two actual seat crops, two film references and three calibration gauges. |
| R13-004 bogie and wheel motion | Both ends at 0°, ±9.5° and ±11°. Separate clearance-envelope and actual reference-wheel results. | Two structural bogie assemblies, four cosmetic sideframes and carrier/keeper trial plate. |
| R13-005 axle and bearing | Ø5.10 × 2.60 mm split seat around nominal 2 × 5 × 2.50 mm bearing. Keeper, axle and abutment datums. | Exported carriers, keepers, bearing, pivot and NEM coupons. Physical sliding and retention need bought hardware. |
| R13-006 drive provision | Common tray, 40 × 20 mm M2 pattern, shaft datum Z24 and X ±25 mm motor joint references. | Common tray STL. Working gearbox and cardans remain outside R13 scope. |
| R13-007 pivot bridge capture | Four Ø2.30 mm fixing bores, nut traps and cab clearances. Centres at Y ±11.75 mm. | Full chassis/bridge exports and paired Plate 03 samples. Read bore and trap geometry as well as inventory. |
| R13-008 bonnet capture | Two tongues and two Ø0.60 mm pins per end, nominal 0.20 mm total socket clearance and 0.05 mm radial pin clearance. | Complete cab and bonnet hosts, four real lock sections and four gauges. Plate 01 contains the 0.20 mm pair from the gauge ladder. |
| R13-009 captive detail | Wire pilot cuts, bolted fittings and separate castings. Ten nominal M2 nut interfaces are checked for seating and resistance to rotation. | Separate resin exports plus the host shells. Individual pilot manufacturability and physical wire retention remain open. |
| R13-010 trial delivery | Route each manufactured part to its native object or documented construction. | Reconcile 137 STLs, 17 superseded trial routes, 18 pane outlines and three X1C build inventories of 3, 2 and 2 items. |

The [machine-readable register](../requirements/requirements.json) records original design sources, criteria, archived observations, named regression routes and physical evidence status. The 0.01106 mm maximum sill step describes the measured sections. The production limit remains unspecified.

## Evidence boundaries

- **CAD.** The archival reports record 220 fitted shape checks, 18 clear panes, four positive bonnet pin captures and four revised bridge fixings. R13 wheel-envelope clearance at the sampled operating and stress angles is 0.586 mm and 0.375 mm respectively. The current wheel check applies the inherited 0.05 mm minimum at those R13 stations. The R11 continuous-motion acceptance uses separate pivot and axle allowances. The wider domain and ideal 505 mm path proof remain R11 evidence.
- **Manufacturing.** The original Bambu Studio 2.9.2.62 readback records three successful trial slices bound to the delivered 3MF hashes. Regression checks read real build items, including their geometry references and bed placements. The defect case removes a printable item while leaving its mesh and descriptive metadata in the archive.
- **Physical.** R13 prints, finished glazing, pin and nut retention, axle sliding, bearing capture and running evidence remain **NOT RUN**. Powered drivetrain fit remains **BLOCKED**. Each native shaft input endpoint sits at Y = +1.75 mm, while the earlier declared-input study uses mirrored signs. The study exceeded its proposed joint-angle target. Actual joint angle, plunge, engagement and loaded running need a defined hardware assembly and native binding.

The defect checks verify that the expected semantic check rejects a missing pane, displaced bearing bore or omitted build item, even when the test bypasses the immutable baseline hash check. They mutate a temporary copy or in-memory model and record the specific failure.
