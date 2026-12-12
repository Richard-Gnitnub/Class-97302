# 97302 R13 · Manufacture and fit trials

OO, 1:76.2. Use millimetres. End A is No. 2 at the positive-X end. End B is No. 1 beside the radiator fan. The printable parts come from the fitted geometry in the delivered FCStd. Each STL has its own local origin. The mesh record gives its source feature, fitted bounds and translation. Use the FCStd for the relationships between pieces.

## Smallest first session

| Process | Pieces | Trial |
| --- | --- | --- |
| Fine resin and clear PET | Glazing_Seat_A_Driver_MinusY, Glazing_Seat_A_Front_Centre and the matching 0.25 mm film cut-outs | Test the side seat and a front pane on the same material, wash, cure and paint schedule as the cab. |
| Fine resin | Registered_sill_A_PlusY and Registered_sill_B_MinusY | The narrow inboard strap holds each cab and bonnet fragment at the fitted CAD coordinates. Inspect the lower external return at Z = 15, 16, 17 and 18 mm. |
| Fine resin and brass | Lock_A_PlusY_Cab and Lock_A_PlusY_Bonnet, plus one 0.60 mm diameter wire pin | Seat the tongue in its slot, insert the pin from below and check withdrawal. Use the opposite-hand samples to check repeatability. |
| X1C with 0.2 mm nozzle | Plate 01 contains a flat glazing gauge, a tongue and a 0.20 mm total-clearance socket. Plate 02 contains one bogie carrier and its keeper. | Plate 01 gives a quick FDM comparison. Plate 02 tests the bearing seat and keeper with actual bought bearings and wheelsets. Plate 03 tests a matched R13 pivot-bridge and chassis fixing with the actual screw and nut. |

For visible components, start with the manufacturer's resin profile for the material in use. Angle the cab and bonnet so the hollow underside drains. Place supports on internal faces and keep tips clear of glazing rebates, sill edges, locating tongues and panel faces. Support both longitudinal edges during the trial. Inspect for islands and accessible support removal before committing a full cab. Exports sit at bed Z = 0 for import. Production resin support placement, cure and measurements remain to be tested.

## Window fit

Print the A4 template at actual size and measure the 30.00 mm scale line. Cut 0.25 mm clear PET on the centre of the outline. Each shape shows the outside view with the roof side uppermost. The two PET STLs are dimensional references. Insert trial panes from the inside. Check edge coverage, seating without bowing, outside flushness and space for glazing adhesive. Repeat after paint. The three flat gauges take a rectangular 9.00 × 5.00 mm PET blank. Their 0.10, 0.20 and 0.30 mm values are **total** clearance on each in-plane axis. A nominal 0.20 mm total clearance gives 0.10 mm per side. The rebate is 0.35 mm deep.

## Removable bonnets

Each bonnet has two tongues, 2.00 mm wide and 1.40 mm high, with 0.20 mm total clearance in each socket dimension. Use deburred brass wire of 0.60 mm diameter, cut to 3.80 mm, through each 0.70 mm bore. Test the short lock samples first in the intended resin. The clearance ladder uses one common tongue and three sockets. The actual lock samples reproduce the installed pin location and approach.

Dry-fit the glazing and install the cab before the bonnet. Keep the chassis out while checking access to all four pins. Seat the bonnet axially, insert each pin from underneath and refit the removable beam. To remove a bonnet, support the shell, remove the chassis and buffer beam, then release any small PVA spot at the lower wire-to-tongue junction. Withdraw both pins from below and slide the bonnet forwards. Leave the tongue and slot dry for service access.

## Bogie and chassis

Use the structural parts in the FDM folder. Start with the X1C 0.2 mm nozzle, 0.08 mm layers and PLA for dimensional trials. The three Bambu Studio projects contain the printer and process settings. The carrier/keeper and bridge/chassis plates use snug supports from the build plate. Remove supports from the bearing and screw interfaces before gauging. Measure the actual bearing outside diameter, axle length and flange profile. Check free movement at 0°, ±9.5° and ±11°, then compare both travel directions on track with body and hardware fitted. Record running results and installed wheelset measurements against the model revision.

## Files and interpretation

Resin_visible contains cosmetic components. Each end includes separate castings for the centre plate and markers, lower cover and fasteners, lamp-iron pads, tail lamps, headlight and MU sockets. The printed castings follow the physical groups in the FCStd. Fit the separate nose grilles, horns, nameplates and buffer-beam face parts after cleaning their locating surfaces. Metal rails, irons and wipers are fabrication references.

Fit_sill contains four registered specimens, one for each corner, and four loose seam fragments. A loose bonnet fragment rests at a different height on a flat bed because of the lower roll. Use the registered pieces to measure the transition. For a removable fit trial, use Fit_bonnet, then the full end assemblies. Eight Fit_mechanism samples cover the key, M2, bearing, pivot and coupling interfaces. The two R13_Mount_A_Right pieces reproduce one actual R13 bridge leg and its matched chassis fixing with the nut pocket beneath. Their fixing centre sits 11.75 mm from the chassis centreline. Clean the pocket and check screw passage, nut seating and access from below. Keep the R13 bridges with the R13 chassis.

Parts_and_fit_trials.csv lists the 87 visible resin pieces, 17 structural FDM components, 31 fit specimens and two clear-film references. Candidate_to_release_17_trials.csv traces each of the 17 original STLs to its current replacement. The JSON records identify the native master and actual STL hashes, dimensions, facet counts and readback results. Resin shrinkage, wire retention, paint build, PET handling, wheelset sideplay and track performance require bench measurements.
