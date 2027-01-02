# Technostaff: drawings and how to make the parts

Forty-five custom parts turn the bought components in [BOM_AND_WEIGHTS.md](BOM_AND_WEIGHTS.md) into the staff described in [ARCHITECTURE.md](ARCHITECTURE.md). The staff itself takes 21, and its [ferrule and home dock](#h-ferrule-and-dock) three more. The other 21 are options: five make a [foot with folding legs](#f-foot-ballast-and-service-cap), two a [finned radiator](#g-finned-radiator-an-option), four a [thermal spine](#i-thermal-spine-an-option), and eleven the [crown that stands still](#j-open-crown), which is the head to build. Each has an editable OpenSCAD source, a dimensioned A3 drawing and, except for the plain tubes, an STL that is already lying the way it should be printed.

![General arrangement](../cad/drawings/assembly.svg)

Contents: [1 Change it and rebuild](#1-change-it-and-rebuild) · [2 The look](#2-the-look) · [3 The parts](#3-the-parts) · [4 Printing](#4-printing) · [5 Machining and cutting](#5-machining-and-cutting) · [6 Fasteners](#6-fasteners) · [7 Assembly order](#7-assembly-order) · [8 What was checked](#8-what-was-checked)

> **Before cutting any metal:** buy the projector, both motors and the cameras first, and measure them. iFlight does not publish the GM3506's bolt pattern, so the motor mounts have slots for bolt circles from 18 to 26 mm. Drill round holes once you have measured.

---

## 1. Change it and rebuild

Every shared dimension is in [`cad/scad/params.scad`](../cad/scad/params.scad). Change a number there, then:

```
python3 cad/generate_parts.py           # all parts, about 40 s
python3 cad/generate_parts.py spindle   # just one
python3 -m cad.sanity                   # quick rules on params.scad: under a second, no solids built
python3 -m cad.weights --write          # refresh the tables in these documents
python3 -m cad.dxf                      # outlines of the flat parts, for a laser or waterjet shop
python3 -m cad.step                     # exact solids of the machined parts, for a machine shop: a minute or two
```

This needs Python only. The generator reads the `.scad` files itself, builds the solids, and stops if any part is not one closed body or is too big for a 220 mm printer.

**The files have not been opened in OpenSCAD, because it is not installed here.** They use only ordinary OpenSCAD features, and the generator reads the same text, so they should open as they are. If OpenSCAD ever shows a different shape, trust neither until you know why.

For the Lightweight staff, set `tube_wall = 1.245`. The sleds and heat shoe resize themselves to the thinner tube. The number of battery sleds and ballast rings is set at the top of [`assembly.scad`](../cad/scad/assembly.scad).

For the finned radiator, set `radiator = 1`, and for the thermal spine `spine = 1`. The computer, grip and emergency stop move to suit. Fit one or the other. For the crown that stands still, set `crown = 1`. All three are off in the drawings below, except in groups g, i and j. The staff to build has the spine and the crown, and the pictures in section 2 show it so.

The staff is drawn without legs, in its home dock. For the foot with folding legs, set `legless = 0` at the top of [`assembly.scad`](../cad/scad/assembly.scad).

---

## 2. The look

The staff should read as one quiet instrument: a slim shaft, a collar, and on top a crown that light comes out of.

![The staff to build: a carbon tube with two rows of cooling blades and an open crown. Then the crown, and the crown with its fins off](../cad/renders/overview.png)

[![The staff to build, standing in its dock, drawn in Blender](../cad/renders/staff_studio.png)](../cad/renders/staff_studio.png)

The same staff in Blender, standing in its dock: `python3 cad/render_staff.py`. The light leaving the crown is traced by the model. The grip of #98 and the legs of #92 are studies and are not drawn.

[![The staff to build taken apart, in two rows with names](../cad/renders/staff_exploded.png)](../cad/renders/staff_exploded.png)

And taken apart: `python3 cad/render_exploded.py`. The parts only move along the staff or out of the tube, so each keeps its true size against the others.

All three show what gets ordered: the thermal spine and the open crown together. Until 2 January 2027 these pictures had the crown on a plain aluminium tube, without the blades.

- **The open crown on top,** 150 mm across: a ribbed neck, four fins, and a deck for cameras. Nothing in it turns but the mirror ([OPEN_CROWN.md](OPEN_CROWN.md)). It replaces the closed 140 mm head, which stays in the CAD as an older option.
- **Below it, two diameters:** 76 mm collar, 51 mm shaft. Each step is square and has a fine edge break. The cooling blades stand out as far as the collar, in two rows of eight.
- **Two colours:** a light grey collar, and black for the rest: carbon tube, anodised blades, painted neck and fins. Only the ferrule is bare metal. The emergency stop is the only red.
- **Nothing decorative.** Every opening on the outside is a lens, a sensor, a light or a screw.
- **Few visible fasteners.** The shroud's screws are underneath it. The screws that hold the shaft are flush and small.

The shaft ends in a plain metal ferrule of its own diameter, with a rubber tip. At home it stands in a round dock.

![The staff in its dock, the dock, and the ferrule from below](../cad/renders/legless.png)

**With the optional foot,** five legs fold up against the shaft. The lid that covers the ballast also locks them: lift it, turn it 36°, and they are free.

![The foot from above and below](../cad/renders/foot.png)

---

## 3. The parts

### a. Crown shroud and pan stage

<!-- table: drawn: a -->
| Part | Files | Qty | Material | How | Size, mm | g each | Fit that matters | Or |
| --- | --- | ---: | --- | --- | --- | ---: | --- | --- |
| Crown head shroud | [drawing](../cad/drawings/crown_shell.svg) · [stl](../cad/stl/crown_shell.stl) · [scad](../cad/scad/crown_shell.scad) | 1 | ASA, light grey | 3D print, upside down, on its roof, 25% infill | 120.8 × 139.7 × 196 | 278 | Window opening ±0.3 | 5.5 × 0.125 in 6061 tube with a bonded 4 mm roof disc |
| Head base | [drawing](../cad/drawings/head_base.svg) · [stl](../cad/stl/head_base.stl) · [step](../cad/step/head_base.step) · [scad](../cad/scad/head_base.scad) | 1 | 6061-T6 aluminium | CNC | 117.1 × 132.2 × 10 | 168 | Bore and boss ±0.05, flat within 0.1 | PA12-CF print for bench tests |
| Pan spindle | [drawing](../cad/drawings/spindle.svg) · [stl](../cad/stl/spindle.stl) · [step](../cad/step/spindle.step) · [scad](../cad/scad/spindle.scad) | 1 | 6061-T6 aluminium | CNC | 48 × 48 × 66 | 113 | Bearing seats g6 | PA12-CF print for bench tests |
| Bearing cap | [drawing](../cad/drawings/bearing_cap.svg) · [stl](../cad/stl/bearing_cap.stl) · [scad](../cad/scad/bearing_cap.scad) | 1 | ASA, matt black | 3D print, flat, 100% infill | 66 × 66 × 3 | 3.4 | ±0.2 | 3 mm 6061, laser cut |
| Pan housing | [drawing](../cad/drawings/pan_housing.svg) · [stl](../cad/stl/pan_housing.stl) · [scad](../cad/scad/pan_housing.scad) | 1 | ASA, light grey | 3D print, upright, 40% infill | 76 × 76 × 100 | 125 | Bearing seats +0.05/0 | 6061, turned |
<!-- end -->

The shroud has one flat face, closed by a single sheet of anti-reflection glass from rim to roof. Nothing crosses the window. It fits a stock tube size, so an aluminium one can be made from 5.5 × 0.125 in tube without redrawing anything else.

### b. Projector, filter and tilt mirror

<!-- table: drawn: b -->
| Part | Files | Qty | Material | How | Size, mm | g each | Fit that matters | Or |
| --- | --- | ---: | --- | --- | --- | ---: | --- | --- |
| Projector cradle | [drawing](../cad/drawings/projector_cradle.svg) · [stl](../cad/stl/projector_cradle.stl) · [step](../cad/step/projector_cradle.step) · [scad](../cad/scad/projector_cradle.scad) | 1 | 6061-T6 aluminium | CNC | 38.9 × 53.2 × 54 | 54.8 | Pin holes Ø2.0 H7, pitch ±0.05 | PA12-CF print, short bench tests only: it traps heat |
| Projector clamp bar | [drawing](../cad/drawings/module_clamp.svg) · [stl](../cad/stl/module_clamp.stl) · [scad](../cad/scad/module_clamp.scad) | 2 | PA12-CF nylon | 3D print, flat, 100% infill | 45.6 × 7 × 3 | 0.9 | ±0.2 | — |
| Filter holder, OD 0.5 | [drawing](../cad/drawings/filter_holder.svg) · [stl](../cad/stl/filter_holder.stl) · [scad](../cad/scad/filter_holder.scad) | 1 | ASA, matt black | 3D print, on the side facing the camera, 100% infill, with a brim | 31.5 × 16.4 × 43.7 | 12.2 | Glass seat +0.2/0 | — |
| Tilt mirror carrier | [drawing](../cad/drawings/mirror_carrier.svg) · [stl](../cad/stl/mirror_carrier.stl) · [scad](../cad/scad/mirror_carrier.scad) | 1 | PA12-CF nylon | 3D print, on its near edge, tray upright, 40% infill, with a brim | 33 × 88.4 × 78.1 | 24.1 | Mirror pocket +0.2/0, cheeks parallel within 0.2 | — |
| Trunnion pin | [drawing](../cad/drawings/trunnion_pin.svg) · [stl](../cad/stl/trunnion_pin.stl) · [step](../cad/step/trunnion_pin.step) · [scad](../cad/scad/trunnion_pin.scad) | 1 | 6061-T6 aluminium | CNC | 12 × 12 × 12.2 | 1.8 | Journal g6, spigot h7 | brass |
| Yoke arm, motor side | [drawing](../cad/drawings/yoke_motor_arm.svg) · [stl](../cad/stl/yoke_motor_arm.stl) · [scad](../cad/scad/yoke_motor_arm.scad) | 1 | PA12-CF nylon | 3D print, on its outer face, 60% infill | 31.2 × 119.6 × 18.6 | 14.7 | Tilt axis height ±0.1 | 6061 |
| Yoke arm, bearing and encoder side | [drawing](../cad/drawings/yoke_bearing_arm.svg) · [stl](../cad/stl/yoke_bearing_arm.stl) · [scad](../cad/scad/yoke_bearing_arm.scad) | 1 | PA12-CF nylon | 3D print, on its inner face, 60% infill | 34 × 121 × 18.5 | 21 | Bearing seat +0.03/0 | 6061 |
<!-- end -->

The projector stands on two pins in its own locating holes, which puts its scanner on the pan axis. The OD 0.5 filter sits 8 mm above the projector's exit, in a holder that overlaps the projector so that no light gets past the glass. The mirror's silvered face lies exactly on the tilt axis. Hard stops at ±55° of beam elevation are moulded into the bearing arm.

**The filter holder is a safety part.** Bond the glass all round, fit both pins, and check in the dark that nothing leaks.

### c. Beam camera mount

<!-- table: drawn: c -->
| Part | Files | Qty | Material | How | Size, mm | g each | Fit that matters | Or |
| --- | --- | ---: | --- | --- | --- | ---: | --- | --- |
| Beam camera bracket | [drawing](../cad/drawings/camera_bracket.svg) · [stl](../cad/stl/camera_bracket.stl) · [scad](../cad/scad/camera_bracket.scad) | 1 | PA12-CF nylon | 3D print, on its side, 60% infill | 49.1 × 25.6 × 27.7 | 6.4 | Lens axis ±0.3 | — |
<!-- end -->

The camera looks up into the same mirror, 22 mm from the scanner along the tilt axis and level with it. It has no adjusters, because calibration measures the remaining error better than a screw could remove it.

### d. 360° camera and lens ring

<!-- table: drawn: d -->
| Part | Files | Qty | Material | How | Size, mm | g each | Fit that matters | Or |
| --- | --- | ---: | --- | --- | --- | ---: | --- | --- |
| 360° camera ring and lens mount | [drawing](../cad/drawings/camera_ring.svg) · [stl](../cad/stl/camera_ring.stl) · [scad](../cad/scad/camera_ring.scad) | 1 | ASA, light grey | 3D print, upright, 40% infill | 76 × 76 × 132 | 158 | Tube socket +0.1/0 | — |
| Camera core | [drawing](../cad/drawings/camera_core.svg) · [stl](../cad/stl/camera_core.stl) · [scad](../cad/scad/camera_core.scad) | 1 | PA12-CF nylon | 3D print, upside down, on its wings, 60% infill | 53.39 × 53.39 × 32 | 10.5 | Board posts coplanar within 0.1 per side | — |
<!-- end -->

The four cameras are fitted to the core on the bench, so their positions can be checked before anything hides them. The lenses screw in last, from outside.

### e. Shaft: battery, safety switch and compute sleds

<!-- table: drawn: e -->
| Part | Files | Qty | Material | How | Size, mm | g each | Fit that matters | Or |
| --- | --- | ---: | --- | --- | --- | ---: | --- | --- |
| Battery sled, four cells | [drawing](../cad/drawings/battery_sled.svg) · [stl](../cad/stl/battery_sled.stl) · [scad](../cad/scad/battery_sled.scad) | 2 | PA12-CF nylon | 3D print, on its flat back, 40% infill | 152 × 46.4 × 30.4 | 57.6 | Outside Ø46.4 +0/-0.3 | — |
| Safety switch sled | [drawing](../cad/drawings/safety_sled.svg) · [stl](../cad/stl/safety_sled.stl) · [scad](../cad/scad/safety_sled.scad) | 1 | PA12-CF nylon | 3D print, upright, on its disc, 40% infill, with a brim | 45.31 × 46.4 × 130 | 30.7 | Outside Ø46.4 +0/-0.3 | — |
| Compute sled | [drawing](../cad/drawings/compute_sled.svg) · [stl](../cad/stl/compute_sled.stl) · [scad](../cad/scad/compute_sled.scad) | 1 | PA12-CF nylon | 3D print, upright, on its disc, 40% infill, with a brim | 45.91 × 46.4 × 200 | 44.8 | Outside Ø46.4 +0/-0.3 | — |
| Heat shoe | [drawing](../cad/drawings/heat_shoe.svg) · [stl](../cad/stl/heat_shoe.stl) · [scad](../cad/scad/heat_shoe.scad) | 1 | 6061-T6 aluminium | CNC | 12.55 × 41.64 × 60 | 59.7 | Round face ±0.05 | — |
| Switch saddle | [drawing](../cad/drawings/switch_saddle.svg) · [stl](../cad/stl/switch_saddle.stl) · [step](../cad/step/switch_saddle.step) · [scad](../cad/scad/switch_saddle.scad) | 2 | 6061-T6 aluminium | CNC | 24 × 24 × 6.51 | 3.3 | Thread 6H, underside R25.4 +0.1/0 | — |
| Shaft tube | [drawing](../cad/drawings/shaft_tube.svg) · [scad](../cad/scad/shaft_tube.scad) | 1 | 6061-T6 aluminium | cut and drill | 50.8 × 50.8 × 1318 | 904 | Holes ±0.2 | 2 × 0.049 in tube for the light staff |
<!-- end -->

![Battery and safety sleds on the left, compute sled on the right](../cad/renders/shaft_inside.png)

- **Battery:** each sled holds four cells and is tied to the next by an M3 rod. The stack slides out through the foot.
- **Safety:** the interlock board, with its relay and controller, stands in front of the sled's web. The battery protection board and the main fuse are strapped behind it.
- **Compute:** the heat shoe presses the processor's heat into the shaft wall, and its two screws also hold the sled in place.
- **Switch saddles:** aluminium, tapped for the switch. Nobody can reach a nut inside the shaft, so the switch screws in from outside.
- **Strain relief:** every sled has cable notches with tie slots at its end. Tie the cable there before it reaches a connector.

### f. Foot, ballast and service cap

An option since the staff lost its legs. The [ferrule](#h-ferrule-and-dock) takes the place of all five parts.

<!-- table: drawn: f -->
| Part | Files | Qty | Material | How | Size, mm | g each | Fit that matters | Or |
| --- | --- | ---: | --- | --- | --- | ---: | --- | --- |
| Foot hub | [drawing](../cad/drawings/foot_hub.svg) · [stl](../cad/stl/foot_hub.stl) · [scad](../cad/scad/foot_hub.scad) | 1 | ASA, matt black | 3D print, upright, 40% infill | 164 × 164 × 76 | 308 | Tube socket +0.1/0 | — |
| Foot lid | [drawing](../cad/drawings/foot_lid.svg) · [stl](../cad/stl/foot_lid.stl) · [scad](../cad/scad/foot_lid.scad) | 1 | ASA, matt black | 3D print, flat, countersinks up, 100% infill | 163.7 × 164 × 4 | 71.2 | ±0.2 | 4 mm 6061, laser cut |
| Folding leg | [drawing](../cad/drawings/foot_leg.svg) · [stl](../cad/stl/foot_leg.stl) · [scad](../cad/scad/foot_leg.scad) | 5 | A36 mild steel plate | laser or waterjet | 222 × 42 × 8 | 252 | Pivot hole +0.1/0 | 8 mm 6061 for the light build |
| Ballast ring | [drawing](../cad/drawings/ballast_ring.svg) · [stl](../cad/stl/ballast_ring.stl) · [scad](../cad/scad/ballast_ring.scad) | 2 | A36 mild steel plate | laser or waterjet | 118 × 118 × 9.52 | 620 | ±0.2 | — |
| Service and charging cap | [drawing](../cad/drawings/service_endcap.svg) · [stl](../cad/stl/service_endcap.stl) · [scad](../cad/scad/service_endcap.scad) | 1 | ASA, matt black | 3D print, outer face down, 60% infill, support in the socket well only | 64 × 64 × 26 | 27.6 | Plug Ø46.6 +0/-0.2 | — |
<!-- end -->

The charging socket is underneath on purpose. The staff has to lie down to charge, and the plug breaks the laser's enable loop.

### g. Finned radiator, an option

<!-- table: drawn: g -->
| Part | Files | Qty | Material | How | Size, mm | g each | Fit that matters | Or |
| --- | --- | ---: | --- | --- | --- | ---: | --- | --- |
| Finned radiator collar | [drawing](../cad/drawings/radiator_collar.svg) · [stl](../cad/stl/radiator_collar.stl) · [scad](../cad/scad/radiator_collar.scad) | 1 | 6061-T6 aluminium | CNC | 74.57 × 74.57 × 281 | 504 | Bore +0.05/0, socket +0.1/0 | An extruded finned tube, if several are wanted |
| Lower shaft tube | [drawing](../cad/drawings/lower_tube.svg) · [scad](../cad/scad/lower_tube.scad) | 1 | Carbon tube, roll-wrapped | cut and drill | 50.8 × 50.8 × 1075 | 413 | Ends square within 0.2 | 2 × 0.065 in 6061 tube, with rivet nuts at the foot |
<!-- end -->

![The finned radiator under the camera ring](../cad/renders/radiator.png)

- **Collar:** one piece of 6061 that replaces the top 281 mm of the shaft and holds the computer. Sixteen fins, Ø76 across and flush with the camera ring, every edge a full half-round. No two fins face each other squarely, so the box in the table is a little smaller. [THERMAL_RADIATOR.md](THERMAL_RADIATOR.md) explains the sizes.
- **Lower tube:** stock carbon tube, glued at both ends, with only the two switch holes in it.

### h. Ferrule and dock

<!-- table: drawn: h -->
| Part | Files | Qty | Material | How | Size, mm | g each | Fit that matters | Or |
| --- | --- | ---: | --- | --- | --- | ---: | --- | --- |
| Ferrule | [drawing](../cad/drawings/ferrule.svg) · [stl](../cad/stl/ferrule.stl) · [step](../cad/step/ferrule.step) · [scad](../cad/scad/ferrule.scad) | 1 | 6061-T6 aluminium | CNC | 50.8 × 50.8 × 36 | 80.5 | Plug Ø47.3 +0/-0.1 | brass, 180 g heavier |
| Dock base | [drawing](../cad/drawings/dock_base.svg) · [stl](../cad/stl/dock_base.stl) · [step](../cad/step/dock_base.step) · [scad](../cad/scad/dock_base.scad) | 1 | A36 mild steel plate | laser or waterjet | 280 × 280 × 15.88 | 7,575 | ±0.5 | two 5/16 in discs, if lighter plate is easier to get |
| Dock socket | [drawing](../cad/drawings/dock_socket.svg) · [stl](../cad/stl/dock_socket.stl) · [step](../cad/step/dock_socket.step) · [scad](../cad/scad/dock_socket.scad) | 1 | 6061-T6 aluminium | CNC | 104 × 104 × 110 | 460 | Bore +0.1/0 | PA12-CF print, solid |
<!-- end -->

- **Ferrule:** turned from 2 in bar, flush with the shaft. The tube stands on its shoulder, and three M3 screws hold it. Glue the rubber ring to its lower face.
- **Dock:** a steel disc and a plain sleeve, joined by four screws from below. The spring contacts sit in the middle of the disc.
- **Shaft:** the ferrule needs three Ø3.4 holes, countersunk, near the bottom of the tube. They are on the shaft's drawing beside the holes for the legs. Leave out the ones you do not need.

What they weigh, how they charge the battery and how steady the dock is: [LEGLESS_STAFF.md](LEGLESS_STAFF.md).

### i. Thermal spine, an option

<!-- table: drawn: i -->
| Part | Files | Qty | Material | How | Size, mm | g each | Fit that matters | Or |
| --- | --- | ---: | --- | --- | --- | ---: | --- | --- |
| Slotted carbon shaft | [drawing](../cad/drawings/spine_tube.svg) · [scad](../cad/scad/spine_tube.scad) | 1 | Carbon tube, roll-wrapped | cut and drill | 50.8 × 50.8 × 1318 | 491 | Slots +0.1/0, in line within 0.2 | — |
| Thermal spine collar | [drawing](../cad/drawings/thermal_spine_collar.svg) · [stl](../cad/stl/thermal_spine_collar.stl) · [step](../cad/step/thermal_spine_collar.step) · [scad](../cad/scad/thermal_spine_collar.scad) | 2 | 6061-T6 aluminium | CNC | 47.27 × 47.27 × 200 | 178 | Outside Ø47.3 +0/-0.05 | An extrusion, if several are wanted |
| Spine blade | [drawing](../cad/drawings/spine_blade.svg) · [stl](../cad/stl/spine_blade.stl) · [step](../cad/step/spine_blade.step) · [scad](../cad/scad/spine_blade.scad) | 16 | 6061-T6 aluminium | laser or waterjet | 16.24 × 2 × 160 | 13.7 | Foot 2.0 +0/-0.05 | — |
| Spine heat shoe | [drawing](../cad/drawings/spine_shoe.svg) · [stl](../cad/stl/spine_shoe.stl) · [step](../cad/step/spine_shoe.step) · [scad](../cad/scad/spine_shoe.scad) | 1 | 6061-T6 aluminium | CNC | 12.55 × 41.64 × 60 | 50.1 | Round face ±0.05 | — |
<!-- end -->

![The spine: whole, cut open, and without its carbon](../cad/renders/thermal_spine.png)

[General arrangement of the spine](../cad/drawings/thermal_spine.svg)

- **Collar:** wire cut from 2 in 6061 bar, 200 mm long. Eight grooves hold the blades, and the glue between it and the carbon carries the strength that the slots took away. Two are needed.
- **Blade:** 2 mm sheet, 160 mm long. It goes in from outside, through its slot, once the collar is glued.
- **Shoe:** the heat shoe with two bores for the heat pipes.
- **Tube:** the full-length carbon shaft with sixteen slots. It has to be ordered with fibre round it as well as along it.

Why the parts are this shape, how carbon and aluminium are kept apart, and the order of assembly: [THERMAL_SPINE.md](THERMAL_SPINE.md#9-the-parts).

### j. Open crown

**The head to build.** Groups a, b and c are the closed head, which stays here for comparison. Of them the crown uses only the clamp bars and the trunnion pin.

<!-- table: drawn: j -->
| Part | Files | Qty | Material | How | Size, mm | g each | Fit that matters | Or |
| --- | --- | ---: | --- | --- | --- | ---: | --- | --- |
| Crown neck | [drawing](../cad/drawings/crown_neck.svg) · [stl](../cad/stl/crown_neck.stl) · [scad](../cad/scad/crown_neck.scad) | 1 | 6061-T6 aluminium | 3D print in metal | 150 × 150 × 158 | 505 | Bore +0.1/0, ears' gaps +0.1/0 | nylon for tests of ten minutes: it traps heat |
| Crown lid, OD 0.5 window | [drawing](../cad/drawings/crown_lid.svg) · [stl](../cad/stl/crown_lid.stl) · [scad](../cad/scad/crown_lid.scad) | 1 | ASA, matt black | 3D print, upside down, on its flat top, 100% infill, support under the cone | 84 × 84 × 22 | 32.2 | Glass seat +0.2/0 | — |
| Crown projector cradle | [drawing](../cad/drawings/crown_cradle.svg) · [stl](../cad/stl/crown_cradle.stl) · [step](../cad/step/crown_cradle.step) · [scad](../cad/scad/crown_cradle.scad) | 1 | 6061-T6 aluminium | CNC | 75.4 × 75.4 × 59 | 94.4 | Pin holes Ø2.0 H7, pitch ±0.05 | PA12-CF print, short bench tests only: it traps heat |
| Crown camera shelf | [drawing](../cad/drawings/crown_shelf.svg) · [stl](../cad/stl/crown_shelf.stl) · [scad](../cad/scad/crown_shelf.scad) | 1 | PA12-CF nylon | 3D print, on its column, 60% infill, support under the tray | 25.6 × 27.7 × 43.4 | 3.4 | Lens axis ±0.3 | — |
| Crown vent | [drawing](../cad/drawings/crown_vent.svg) · [stl](../cad/stl/crown_vent.stl) · [scad](../cad/scad/crown_vent.scad) | 2 | PA12-CF nylon | 3D print, on its flat face, 100% infill | 40.4 × 31 × 12.15 | 7.4 | Noses -0.15 all round | — |
| Crown fin | [drawing](../cad/drawings/crown_fin.svg) · [stl](../cad/stl/crown_fin.stl) · [step](../cad/step/crown_fin.step) · [scad](../cad/scad/crown_fin.scad) | 3 | 304 stainless sheet | laser or waterjet | 31.5 × 222.5 × 2 | 45.4 | 2.0 sheet, holes +0.1/0 | — |
| Crown fin for the cables | [drawing](../cad/drawings/crown_cable_fin.svg) · [stl](../cad/stl/crown_cable_fin.stl) · [step](../cad/step/crown_cable_fin.step) · [scad](../cad/scad/crown_cable_fin.scad) | 1 | 304 stainless sheet | laser or waterjet | 31.5 × 222.5 × 2 | 59.4 | 2.0 sheet, holes +0.1/0 | — |
| Crown hub | [drawing](../cad/drawings/crown_hub.svg) · [stl](../cad/stl/crown_hub.stl) · [scad](../cad/scad/crown_hub.scad) | 1 | PA12-CF nylon | 3D print, upside down, on its rim, 50% infill, support inside the drum | 150 × 150 × 45.5 | 101 | Bearing seat +0.05/0 | 6061, turned |
| Crown sensor deck | [drawing](../cad/drawings/crown_deck.svg) · [stl](../cad/stl/crown_deck.stl) · [step](../cad/step/crown_deck.step) · [scad](../cad/scad/crown_deck.scad) | 1 | 6061-T6 aluminium | CNC | 150 × 150 × 8 | 143 | ±0.2 | — |
| Deck camera post | [drawing](../cad/drawings/crown_post.svg) · [stl](../cad/stl/crown_post.stl) · [scad](../cad/scad/crown_post.scad) | 2 | PA12-CF nylon | 3D print, on its face, 100% infill | 30 × 32 × 11.4 | 2.8 | ±0.2 | — |
| Crown yoke | [drawing](../cad/drawings/crown_yoke.svg) · [stl](../cad/stl/crown_yoke.stl) · [scad](../cad/scad/crown_yoke.scad) | 1 | PA12-CF nylon | 3D print, upside down, on its rim, 60% infill, support under the ends of the bar | 48 × 98.7 × 90 | 35.5 | Bearing seats +0.03/0, tilt axis ±0.1 | 6061 |
| Crown mirror tray | [drawing](../cad/drawings/crown_tray.svg) · [stl](../cad/stl/crown_tray.stl) · [scad](../cad/scad/crown_tray.scad) | 1 | PA12-CF nylon | 3D print, on its near edge, tray upright, 40% infill, with a brim | 33 × 72.9 × 83.1 | 21.1 | Mirror pocket +0.2/0, cheeks parallel within 0.2 | — |
<!-- end -->

![The open crown taken apart on the left, and throwing a picture on the right](../cad/renders/open_crown.png)

The projector, neck, fins and deck stand still. Only the yoke, the tray and its mirror turn.

- **Neck:** printed in aluminium, for it has to carry the projector's heat away through its ribs ([why](UNIFIED_FIN_CROWN_THERMAL.md)). It stands on the camera ring, on the four long screws. The projector stands inside it.
- **Lid:** a safety part, like the filter holder. Bond the glass all round, fit both pins, and check in the dark that nothing leaks.
- **Fins:** cut from 2 mm stainless sheet. Three are hollow where the light goes past. The fourth keeps its full depth and carries the cables. Order five and two. They are what bends when the staff falls.
- **Hub and deck:** the hub holds the pan motor and both motor drivers. The deck is its cover, with eight pairs of M3 holes and a 1/4-20 thread.
- **Yoke and tray:** check the 2.2 mm between yoke and fins by turning the mirror by hand, after every knock.

Why there are four fins, how much light they cost, and what else would have to change: [OPEN_CROWN.md](OPEN_CROWN.md).

---

## 4. Printing

### Materials and settings

| | ASA | PA12-CF |
|---|---|---|
| Used for | Everything you see | Sleds, yoke, carrier, brackets |
| Why | Weatherproof and matt; keeps its shape in a hot car | Stiff, and does not creep under the motors |
| Nozzle | 0.4 mm, 240–260 °C | 0.4 mm **hardened**, 270–300 °C |
| Bed | 95–105 °C | 40–60 °C |
| Enclosure | Closed, fan off or low | Closed, fan off |
| Layer | 0.2 mm; 0.12 mm for the crown roof | 0.2 mm |
| Walls | 4 lines (1.8 mm) | 4 lines (1.8 mm) |
| Before printing | Dry it if it strings: 7 h at 70 °C | Dry 12 h at 80 °C, and print from a heated dry box |

Infill and orientation are in the tables above. These settings are the middle of what makers publish, and makers differ, so follow the maker of your filament: Polymaker for [ASA](https://wiki.polymaker.com/the-basics/3d-printing-materials/asa) and [PA12-CF](https://wiki.polymaker.com/polymaker-products/polymaker-filaments/fiberon-tm/fiberon-tm-pa12-cf10), or [Flashforge PA12-CF](https://enterprise.flashforge.com/products/pa12-cf) for drying. PETG will do for a first fit check of everything except the projector parts, which get too warm for it.

Carbon-filled nylon can conduct a little. Leave the cells' sleeves on, and put a fibre ring under each positive end.

In the staff itself only the service cap needs support, inside its socket well. In the open crown the lid needs it under its cone, the hub inside its drum, the yoke under the ends of its bar, and the camera shelf under its tray. The tall sleds and the two thin upright parts want a brim. The largest print is the crown shroud at 140 × 121 × 196 mm.

### Tolerances to design and check by

| Process | Expect | Set in `params.scad` |
|---|---|---|
| **FDM, tuned desktop printer** | ±0.2 mm up to 100 mm, ±0.3 mm beyond; holes print 0.1–0.3 mm small | As supplied: sliding fits have 0.25 mm a side |
| **MJF, PA12** | ±0.3 mm up to 100 mm, ±0.4% beyond ([JLC3DP](https://jlc3dp.com/fr/capabilities/3d-printing-service/multi-jet-fusion)) | `fit_slide` 0.30; ream the bearing seats |
| **SLS, PA12** | about the same as MJF | `fit_slide` 0.35; ream the bearing seats |

For MJF or SLS, order plain PA12 dyed black in place of both materials. No part has a closed cavity, so none needs an escape hole for powder. Ask for the crown shroud to be packed upright, because its large flat face can bow.

**Make these test pieces first.** They cost an evening and can save a week.

1. A 10 mm ring of each bearing seat: 52 and 58 mm in the pan housing, 16 mm in the yoke arm. The bearing should push in by thumb.
2. The bottom 30 mm of the camera ring, on the real tube.
3. One battery sled. Cells should drop in with their sleeves on, and the sled should slide through the whole tube.
4. The filter holder with its glass.

### Inserts

Plastic parts take M3 brass heat-set inserts, 4.0 mm hole and 5 to 6 mm long. Set them with the iron at about the print temperature, straight, and 0.2 mm below the surface.

---

## 5. Machining and cutting

Seven parts are machined from 6061-T6, an eighth if you fit the radiator, and three more kinds if you fit the thermal spine. The open crown has two of its own, cradle and deck. It needs no head base, no spindle and no other cradle, so three of the seven are not ordered. Send the shop the drawing and the STEP file from [`cad/step`](../cad/step). Its holes are true cylinders, but no CAD program has opened these files yet: [look at one yourself first](../manufacturing/cnc_rfq_package.md#step-files). For the flat parts that are cut from sheet, send the DXF outline from [`cad/dxf`](../cad/dxf): dock base, spine blades, crown fins. Countersinks and rounded edges are only in the drawing.

| | |
|---|---|
| General tolerance | [ISO 2768-m](https://hubs.com/knowledge-base/cnc-machining-iso-based-tolerances-and-finishes): ±0.1 mm up to 6 mm, ±0.2 to 30, ±0.3 to 120, ±0.5 to 400 |
| Bearing seats on the spindle | Ø40 and Ø45 g6 (−0.009 / −0.025), concentric within 0.03 |
| Trunnion pin | Journal Ø8 g6 (−0.005 / −0.014); spigot Ø8 h7 (0 / −0.015) |
| Projector locating pins | Holes Ø2.0 H7 (+0.010 / 0), pitch 30.50 ±0.05 |
| Heat shoe | Round face ±0.05 on radius, then lapped to the tube |
| Flatness of the head base | 0.1 mm |
| Finish | Machined, 1.6 µm on seats; black anodise. Mask the bearing seats, or allow 0.01 mm a side for the coating |
| Edges | Break 0.2 to 0.4 mm |

**Threads** are ISO metric coarse, class 6H. ISO 2768 does not cover threads, so [write the class on the order](https://www.pcbway.com/helpcenter/cnc_engineering_questions/CNC_Thread_Standards__Types__Tap_Drill_Sizes__and_Drawing_Guidelines.html).

| Thread | Tapping drill | Where | Depth |
|---|---|---|---|
| M1.6 | 1.25 | Projector cradle, video board | 4 |
| M2.5 | 2.05 | Projector cradle, clamps and filter holder | 8 |
| M3 | 2.5 | Head base, spindle, trunnion pin, ferrule | through, 8, 5, through |
| M4 | 3.3 | Heat shoe | through |
| M5 | 4.2 | Dock socket; leg tips, for the rubber feet | through; 10 |

**Radiator collar.** Bore and turn it from 3 in tube with a 0.75 in wall, then cut sixteen slots 12 mm deep with an 8 mm end mill on a rotary axis. The slot floor is 8.2 mm wide, so one pass a slot will do, with a light second one for the finish. Run a 1 mm corner-rounding cutter along every fin edge, or tumble and blast until no edge can be felt. Leave the anodising in the socket: it helps to keep the carbon off the metal.

**Dock.** The base is a 280 mm disc of 5/8 in mild steel plate, waterjet or flame cut, with both edges broken 1.5 mm. Turn the socket from 4¼ in bar, or print it solid in PA12-CF with inserts.

**Cut parts for the foot.** Legs are 8 mm mild steel and ballast rings are 3/8 in plate, both ±0.2 mm. The pivot holes are Ø6.1; ream them if the cutter leaves a taper. Paint or powder-coat the legs and allow for the thickness in the 8.6 mm slots.

**Crown fins.** Laser cut from 2 mm 304 sheet, flat within 0.3 mm. Round both long edges to R1 with a file or a linisher, and countersink two holes on the side of the cable. A sharp edge cuts the cable and throws a harder glint.

**Lower tube, carbon.** Cut to 1075 mm and drill it wet, with a diamond or carbide tool, a wooden plug inside and a dust mask on. Seal every cut edge with thin epoxy.

**Thermal spine.** Order the collars wire cut: the grooves are 2.2 mm wide with square corners, which no end mill makes. Slots in the carbon are 2.4 × 160 mm with round ends, cut wet before anything is glued. Have collars, blades and shoe hard anodised, 50 µm, with the shoe's flat face and bores masked. Have the bores nickel plated, because solder does not take to aluminium.

**Shaft tube.** Cut to 1318 mm, square within 0.2 mm. Wrap a paper template round it to mark the holes. Deburr the bore thoroughly, because battery sleeves slide past every hole.

---

## 6. Fasteners

In the order they go in. The tests slide a driver as wide as each screw's head along its path, past everything already fitted.

<!-- table: fasteners -->
| Step | Joint | Screw | Qty | Into |
|---:|---|---|---:|---|
| 1 | Ring cameras to the camera core | M2 × 6 self-tapping | 16 | plastic |
| 2 | Pan motor to the pan housing | M3 × 8 pan head | 4 | motor |
| 3 | Pan housing and camera core to the camera ring | M3 × 16 countersunk | 4 | heat-set insert |
| 4 | Pan spindle to the motor's rotor | M2.5 × 10 socket head | 4 | motor |
| 5 | Bearing cap | M2.5 × 8 self-tapping | 6 | plastic |
| 6 | Head base to the spindle | M3 × 12 countersunk | 6 | tapped 6061 |
| 7 | Projector cradle to the head base | M3 × 8 socket head, washer | 3 | tapped 6061 |
| 8 | Clamp bars over the projector | M2.5 × 10 pan head | 4 | tapped 6061 |
| 9 | Filter holder to the cradle | M2.5 × 20 socket head | 2 | tapped 6061 |
| 10 | Camera bracket to the head base | M3 × 8 socket head, washer | 2 | tapped 6061 |
| 11 | Tilt motor to its yoke arm | M3 × 6 pan head | 4 | motor |
| 12 | Yoke arms to the head base | M3 × 10 countersunk | 4 | heat-set insert |
| 13 | Crown shroud to the head base | M3 × 10 countersunk | 4 | heat-set insert |
| 14 | Heat shoe, through the shaft | M4 × 12 countersunk | 2 | tapped 6061 |
| 15 | Camera ring to the shaft | M4 × 12 countersunk | 3 | rivet nut |
| 16 | Foot hub to the shaft | M4 × 10 countersunk | 3 | rivet nut |
| 17 | Foot lid | M3 × 10 countersunk | 5 | heat-set insert |
| 18 | Service cap | M3 × 10 self-tapping, countersunk | 3 | plastic |
<!-- end -->

Steps 16 to 18 are for the foot with legs. The legless staff has these instead:

<!-- table: legless fasteners -->
| Step | Joint | Screw | Qty | Into |
|---:|---|---|---:|---|
| 1 | Ferrule to the shaft | M3 × 8 countersunk | 3 | tapped 6061 |
| 2 | Dock socket to the base, from below | M5 × 20 countersunk | 4 | tapped 6061 |
<!-- end -->

With the radiator, two of these change and the foot hub's screws are replaced by glue:

<!-- table: radiator fasteners -->
| Step | Joint | Screw | Qty | Into |
|---:|---|---|---:|---|
| 1 | Heat shoe, between two fins | M4 × 12 socket head | 2 | tapped 6061 |
| 2 | Camera ring to the radiator | M4 × 12 countersunk | 3 | tapped 6061 |
<!-- end -->

**That is the closed head.** With the open crown, which is the one to build, steps 2 to 13 are replaced by [13 of its own](OPEN_CROWN.md#8-the-parts).

The thermal spine keeps the staff's own screws, except that the shoe's two pass through [plastic sleeves in the carbon](THERMAL_SPINE.md#8-carbon-eats-aluminium).

Not counted: M2 screws and cable ties that hold boards to the sleds, 4 × M1.6 on the video board, 4 × M2.5 from the mirror carrier to the tilt motor (use a short hex key, before the mirror goes in), one M3 through the carrier into the trunnion pin, the M3 battery tie rod, and five 6 × 40 mm pivot pins with M5 grub screws. Use blue threadlocker only where metal meets metal: the spindle, head base and heat shoe. **Keep it off ASA, which it can crack**, and away from the mirror. For screws that pass through plastic, use nylon-patch screws or a dab of nail varnish on the head.

---

## 7. Assembly order

**With the open crown, the head to build, steps 2 to 9 are others:** they come [at the end of this section](#with-the-open-crown).

**Pan stage of the closed head, on the bench**

1. Fit the four cameras to the core and slide the hub board down its grooves in the camera ring. Drop the core in.
2. Glue the eight distance sensors behind their cones. Fit the pan motor from below.
3. Set the pan housing on the camera ring. Drive the four long screws down the channels in its wall.
4. Fit the lower bearing, the spindle, the upper bearing and its cap. Wind the flat cable into the space between the bearings with the head at the middle of its travel.

**Head**

5. Screw the head base to the spindle. It clamps the upper bearing.
6. Fit the cradle, projector, video board, filter and beam camera.
7. Bolt the tilt motor to its yoke arm. Screw the mirror carrier to the motor's rotor, and the trunnion pin to the carrier. Bond the mirror last, silvered face down on a clean lens tissue over a flat plate.
8. Slip the bearing arm over the trunnion pin, then screw both arms to the base from below. Check by hand that it moves freely to both stops.
9. Bond the glass to the shroud and lower the shroud over the head.

**Shaft and ferrule**

10. Fit the rivet nuts and glue on the two saddles.
11. **On the bench,** join the battery stack, the safety sled and the compute sled by their short cables into one train. Tie the two long bundles to it, one on each side. Fit the main fuse, which cannot be reached later. The key is not connected yet, and without it no board has power.
12. Tie a cord to the free ends of the bundles and draw them up the shaft as the train goes in from below. Pull the heat shoe to the wall with its two screws.
13. Draw the leads for the key and the stop button out through their holes. Solder them on outside the shaft, push the loop back and screw each switch into its saddle. Turn the switch back four turns first, so that its leads end up straight.
14. Plug the bundles into the ring board and join the pan stage to the shaft.
15. Plug in the contact board's lead, push the ferrule home and fit its three screws.
16. Screw the dock's socket to its base from below, fit the spring contacts, and glue the rubber ring underneath with its gap at the cable.

**With the optional foot,** fit the hub, ballast, legs and lid before the battery, and close the bottom with the service cap.

**With the radiator,** the wiring route is drawn but its harness is not cut to length. Glue the lower tube into the collar and the foot hub first, on a straight edge, and leave it a week at room temperature. Use a toughened epoxy with glass beads or a thin glass scrim, so that carbon never touches aluminium. The computer then goes in from below, before the switches and the battery stack, because the collar's neck is narrower than the sled.

**With the thermal spine,** follow [its own seven steps](THERMAL_SPINE.md#assembly).

### With the open crown

Steps 2 to 9 become these:

1. Screw the neck to the camera ring, and the rear vent into its window from inside. Put the head's board in, and lead all four flat cables out through their slits. Screw the fan to the other vent.
2. On the bench, fit projector, video board and clamp bars to the cradle. Lower it onto the ledge and screw it down. Lower the front vent with its fan beside the projector, press it outward into its window and fit its two screws from outside. The camera's shelf comes last, if you want it.
3. Bond the filter into the lid and check it in the dark. Screw the lid on.
4. Screw the fins to the neck's ears. Lay the cables on the fins and cover them with the black film.
5. On the bench, bond the thin bearing into the hub, fit the pan motor, then the yoke with the tilt motor, then the tray, and the mirror last.
6. Lower the hub over the fins' tabs, drive the four screws through its wall, and plug the cables in.
7. Turn the mirror by hand, all the way round and to both stops. It must touch nothing. Then fit the deck.

**Do not fit the projector's supply until the safety controller passes its wire-pull test** in [section 8 of the architecture](ARCHITECTURE.md#8-build-plan-and-bom).

---

## 8. What was checked

Every item below is a test in [`tests/`](../tests) and runs with `python3 -m pytest`.

| Check | Result |
|---|---|
| Every STL is one closed body: each edge shared by exactly two triangles, facing outward, with positive volume | All 44 |
| Every printed part fits a 220 × 220 × 220 mm printer | Yes |
| Every dimension line on every drawing ends on a visible edge or face of the part | Yes |
| No two parts occupy the same space, with the mirror and head at several angles | Yes |
| The mirror meets a hard stop just past ±55° of beam elevation | Yes |
| Every point of a radiator fin is on a 1 mm radius, and an 8 mm cutter fits every slot | Yes |
| A driver reaches every screw at the moment it is fitted | Yes. The first version of the pan housing failed this |
| With the finned radiator fitted, nothing collides and a driver still reaches every screw | Yes |
| The same for the ferrule, alone and standing in the dock | Yes |
| The same with the thermal spine: blades pass through their slots without touching the carbon | Yes |
| The same with the open crown: mirror and yoke pass the fins at every angle tried | Yes, by 2.2 mm |
| The open crown's fins leave the middle of all four walls clear, in the real meshes | Yes |
| The beam leaves the head | 100% of the picture from −22° to +18°, at least 90% from −40° to +36° |
| The four ring cameras see past the staff | Clear to ±71.9° |
| Boards, sensors, fuse, fan and both wiring bundles fit, in the plain shaft and with the spine | Yes, and either bundle could be 1 mm thicker, except where the computer's passes the fan |
| Photodiodes see the space under the filter, the filter sensor faces the glass, the dock's pins never bottom out | Yes |
| Sizes agree with the simulator, the architecture and the parts list | Yes |

**What no test can say**

- Nothing has been printed, machined or assembled. The bought parts are stand-ins drawn from data sheets, and some of their sizes are estimates.
- The long bundles are modelled, and short leads are not. Neither are the three ribbons in the turning joint.
- The circuit boards are blocks of the size that their [specification](../hardware/electrical/pcb_spec.md) allows. Only the crown board has been laid out.
- Strength was estimated for three parts only. The [radiator and its glued joint](THERMAL_RADIATOR.md#is-it-strong-enough) have a wide margin. The [slotted carbon](THERMAL_SPINE.md#7-slots-and-strength) has one only with its collar glued in. The foot lid was done by hand: about 13 MPa where a leg presses on it as the Balanced staff tips, 20 MPa on the Heavy one. Printed ASA carries the first. The second is why that staff has a metal lid.
