# 97302 Super Slug R13 — fit/geometry investigation and candidate verification

**Status: ENGINEERING CANDIDATE ONLY — not a released R13 native FreeCAD master.**

27 November 2026. OO 1:76.2. Dimensions in millimetres; X longitudinal, Y transverse, Z=0 railhead. End A (+X) is No. 2, end B (−X) is No. 1 (radiator fan end). Source identity checked directly against actual uploaded masters; no original has been overwritten.

| Input | Expected and verified SHA-256 |
| --- | --- |
| `Class97302_Native_Modular_R12.FCStd` | `9e730f5fa13ba30e3efdd5d38340b2a4497f732876756b9f52eee6a9d3d3d99b` |
| `Class37_37025_Native_R02.FCStd` | `eb858be79157f673fa086471600d92e9029b5e53f3d2a26417aa2ca0e0ca0c4e` |

## Geometry and evidence

R12 review reported 0.675958 mm lower sill return mismatch at Z≈16 mm on both ends. Upper donor alignment, sampled from matching stations, was 0.001760 mm maximum lateral mismatch and 0.000567 mm maximum height mismatch; do not use these samples as whole-surface tolerance proof. Axial gap is 0.1200 mm. R12 donor bonnet to buffer-beam relief is 0.103605 mm and bonnet-to-chassis is 0.279214 mm.

Inspected saved BREP solids using CadQuery 2.8 and Open CASCADE, without FreeCAD. Original cab A is a valid, single solid, approximately 4312.560558 mm³; donor bonnet A is a valid, single solid, approximately 2441.640115 mm³. Targeted BOPAlgo checks located two short cab edges (approximately 0.113553 mm) near X=90.06 mm, Y=±16.28 mm, Z=42.14–42.25 mm, and two lower-roll C0 bonnet edges near X=95.72–112.48 mm and Z=16.53–17.06 mm. Four small-edge reports contain duplicate occurrences of these two cab edges. Cab self-intersection vertices have **not** yet been individually localised. Ordinary solid validity does not clear extended diagnostic errors.

### Candidate lower-sill correction

Two ruled-loft shave tools have been defined for the lower cab returns, restricted to approximately X=89.4–95.55 and Z=13.8–20.0 mm. The eight Z/outer-Y section pairs and the exact native feature creation recipe are in `R13_Apply_Repair.FCMacro`. **Neither 37025 donor bonnet, upper cab profile, glazing, face equipment nor buffer-beam has been modified.** In independent local Open CASCADE evaluation, successive cuts produce one valid complete cab solid, with approximately **4.346431 mm³** removed; complete candidate cab volume approximately **4308.214127 mm³** at End A. The counterpart for End B rotates the same geometry 180° about Z.

The resulting full-cab A/B `STEP` files are **geometrical candidates**, not editable native FreeCAD masters. Their surface boundaries have not been checked against photographic overlays or the full assembled locomotive; the actual post-repair lower-sill step has **not** been measured and must not be called corrected yet. The two PNG comparison views show matched cropped R12 original and locally trimmed R13 candidates, not full FreeCAD renders.

### 97302-specific fittings and openings

Keep the R12 registered bonnet and 97302 fittings; preserve separate headcode plate, grouped marker lights, lower lamp, grille inserts and beam. The R12 review notes an open gap above the beam and an edge shadow around the separate headcode plate. These cannot be declared correct or removed from this isolated lower-sill repair. Compare both with dated 97302 photographs at the same model configuration before authorising a change; maintain the 0.12 mm nominal cab–bonnet axial gap and previously tested bonnet/beam/grille clearances in subsequent native runs.

## Trial pieces provided and intended measurements

**Sill joint:** Exact cropped R12 A cab/bonnet, unchanged B bonnet and trimmed A/B cab test STLs, cropped about X=90–101, |Y|=13.5–19.3, Z=13.2–22 mm. They represent the lower side only and do not test the complete joining surface. A/B trial STL solids passed local OCCT validity and watertight mesh checks. Print the pair in the intended final body material and machine profile; inspect the remaining step with feeler strips, a microscope or calibrated macro photographs. Measure lateral misalignment at Z=15, 16, 17 and 18 mm, axial gap (nominal 0.12 mm) and any edge curl before and after cure/paint.

**Window seat:** The unmodified R12 cropped **front-centre** glazing seat and R12 0.25 mm PET geometry reference are provided. Three additional **representative flat test gauges** are not derived from the actual cab opening: outer 14 × 10 × 2.4 mm, visible opening 8 × 4 mm, nominal PET blank 9 × 5 × 0.25 mm, rebate depth 0.35 mm, with total XY clearances 0.10, 0.20 and 0.30 mm (0.05/0.10/0.15 mm per side). Intended print is fine resin if available; otherwise use the X1C's 0.2 mm nozzle and 0.08 mm layers for an initial manufacturing comparison. Measure true pocket size, distortion and film snap/slip fit after curing and painting. **The cropped R12 driver's side seat exported as an open mesh and was deliberately excluded from the print files**; that window is R12's closest seating clearance (0.054738 mm) and needs a new watertight native extraction.

**Bonnet retention:** Proposed two concealed bonnet tongues with corresponding cab-side pockets behind the lower seam, kept clear of glazing, 97302 beam fittings and the existing wheel sweep. These are **not cut into the master**. Generic 2.00 × 1.00 × 1.60 mm male tongues and 1.71 mm deep female pockets have total XY clearances 0.10, 0.20, 0.30 mm. Match the printing process and intended final material; choose fit from measured coupons, not ideal CAD dimensions. Concealed adhesive spots are one proposed retention method after assembly fit, with removal and repair requirements to be decided before committing. Confirm at least 0.10 mm end-play beyond the tongue, relief from the 0.12 mm seam, screw/adhesive access and that no stud or pocket breaches thin shell walls.

## Verification status

| Check | Result and scope |
| --- | --- |
| Actual R12 and donor source inventory / SHA | **PASS** — original input bytes checked. |
| R12 cached BREP cab / donor ordinary solid validity | **PASS** on inspected source shapes. |
| Local R13 complete cab cut at A/B | **PASS in Open CASCADE**, one valid solid per end; original R12 master unchanged. |
| Local coupon CAD and STL closure | **PASS** for supplied printable STLs; R12 driver seat **FAIL**, excluded. |
| FreeCAD native `Class97302_Native_Modular_R13.FCStd` creation | **NOT RUN** — FreeCAD executable/module not available in this workspace. An editable native macro is supplied to produce a separate **candidate** when executed in installed FreeCAD. |
| Native full reopen, recompute, ordinary/extended checks | **NOT RUN** for R13. Short cab edges, cab self-intersections, bonnet C0 diagnostics remain open. |
| Measure post-trim lower-sill mismatch and bonnet-to-beam opening | **NOT RUN** on R13 full assembly. |
| All 18 panes / hardware / assembled bonnet and grille overlap | **R12 evidence retained**; **NOT RUN** on R13. R12 original closest pane gap 0.054738 mm; front pane nominal gap 0.15 mm. |
| Wheel envelope at 0, ±9.5° and ±11° | **R12 only:** ±9.5° cleared with 0.643474 mm minimum; ±11° returned 0.000072251 mm³ overlap. **NOT RUN** on R13. |
| Native extended geometric diagnosis repair | **NOT DONE**. Current candidate only targets the lower sill. |
| Physical print, PET seats, bonnet joint, beam, adhesive, movement | **PENDING** — no print or physical measurements available. |

The R12 full-native interface audit is bundled for repeat testing. Its results must come from a newly generated and reopened R13 master; a successful macro syntax parse, an Open CASCADE cut and watertight STL cannot substitute for these release gates.

## Native FreeCAD instructions

1. Place the original `Class97302_Native_Modular_R12.FCStd` (checksum above) alongside `R13_Apply_Repair.FCMacro`, `audit_97302_interfaces.py` and `R12_Final_Assembly_Interfaces.json`. Keep `Class37_37025_Native_R02.FCStd` preserved separately. Use your installed **FreeCAD 1.1.x**; do not install a second FreeCAD copy for this work.
2. Run the macro from FreeCAD's Macro interface. It opens the exact R12 source, creates editable sketches and two native ruled lofts, then applies two native `Part::Cut` features to A. End B links to A with a 180° rotation. It checks ordinary cab solids, all R12 glazing panes and intersecting material; swaps assembly/exploded cab display links; **refuses to overwrite** the output; and only saves `Class97302_Native_Modular_R13_CANDIDATE.FCStd` after these basic checks pass. The original is not saved.
3. The macro attempts to reopen the candidate and run the bundled R12 interface audit for all assembled parts, fittings, 18 panes and wheel positions; inspect `R13_Native_Run_Result.json` and `R13_Complete_Interface_Audit.json`. Any missing/failed audit is a block, not a pass. Independently rerun an **extended** kernel diagnostic for cab self-intersections and short edges and bonnet C0 continuity, then refine the offending parent features without altering the accepted donor silhouette.
4. Rework the seating above the buffer beam and headcode plate only where dated prototype evidence supports it. Compare a common camera/view angle for A and B, R12 and R13. Print the supplied sill and glazing/retention gauges, record measured fit and print conditions, and accept the R13 master **only after** native checks and physical trial sign-off.

**Release decision: HOLD.** The packet gives useful local candidate geometry, test tools and a repeatable native construction route; it is not completion of the requested R13 programme.
