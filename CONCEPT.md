# Technostaff — Personal Hobby Design Brief

## Owner Vision (Mick Darling, 2026-12-25)
Inspired by the **Techno-Mages of Babylon 5** — a real-world projection staff ("technostaff" / "mage staff") that turns an entire room into an interactive projection-mapped canvas:

- **Self-contained staff body:** Batteries and onboard computer(s) housed inside the staff shaft/base, balanced for freestanding or portable room deployment.
- **Focus-free laser-scanning projection (not LED):** A MEMS laser beam scanning (LBS) RGB projector so projected images stay sharp at *any* distance across a real room (near furniture, mid walls, far corners, ceilings) with zero mechanical focusing.
- **Eye-level crown beam steering:** A mirror mounted on the top of the staff at eye level (2-axis pan-tilt mirror/gimbal inside an open or glass-shrouded Techno-Mage crown/finial) pointing the laser beam in any direction around the room to paint the environment at eye height.
- **Co-linear + 360° closed-loop vision:** A camera positioned as co-linearly as possible with the projector beam (via beam-splitter/dichroic or tightly coupled optical axis) combined with a 360° room camera and lenses so the staff sees the room and its own projected light simultaneously — enabling automatic 3D geometry recovery, self-calibration, and real-time projection mapping on everything around it.

## Look and Feel (Mick, 2026-12-26)
**Clean, understated and functional. Not garish, not overwrought.** A precision optical instrument in the spirit of Dieter Rams, on a plain monolithic staff:

- Clean cylinders, flush joints, small chamfers, hidden fasteners.
- No fantasy spikes, fake runes, LED decoration or surface clutter.
- Easy to make: desktop 3D prints up to 220 × 220 × 220 mm with little support, plus a few simple CNC parts.

## The Volume in a Stick (Mick, 2026-12-26)
Film studios have **the volume**: a hall with curved LED walls that are redrawn for the camera as it moves, like ILM's StageCraft. **This is a volume in a stick.** One staff without legs throws the picture onto the walls that are already there, drawn for the place of the tracked eye or lens, and leaves every eye it can see dark.

[Watch the 16-second film](https://mickdarling.github.io/technostaff/#volume-in-a-stick), an animation of what the study predicts. The study is in [`docs/HOLODECK_PARALLAX.md`](docs/HOLODECK_PARALLAX.md).

| | Personal mode | Creator mode |
|---|---|---|
| Locked to | A person's eyes | The lens of a film camera |
| For | Being in the room | Turning a small dark room into a film stage |
| Needs | An eye camera on each wall that is used | A tracker on the camera, a 1/60 s shutter and a lamp for the actor |
| Shares the wall into | Where the eyes point, and the rest | What the lens frames, and the rest |

## The Goal: a Portable Holodeck (Mick, 2026-12-26)
> "I want as high resolution as possible. I also think we can use eye tracking to 'anti-projection map' the laser so it never projects into eyes. Either multiple projectors with some level of complicated beam pathing or a very high resolution projector. A lower res projector would be fine for a first pass but the goal is very high res images because it can effectively be a portable holodeck."

The staff therefore comes in two generations. The studies are in [`docs/HOLODECK_HIRES.md`](docs/HOLODECK_HIRES.md) and [`docs/EYE_SAFE_ANTIMAP.md`](docs/EYE_SAFE_ANTIMAP.md).

| | Gen 1: first pass | Gen 2: portable holodeck |
|---|---|---|
| Purpose | Prove calibration, room mapping, sway correction and eye masking | The picture |
| Engine | One 720p laser scanner | Three sealed 4K laser projectors, stacked and fanned, no mirrors |
| Picture at 3 m | 2.1 × 1.2 m at 33 pixels per degree | 4.5 × 2.5 m at 56 pixels per degree. 20/20 sight is 60 |
| Light on the wall | 4 lux, dark room only | 158 lux, about cinema brightness |
| Focus | None needed at any distance | Set for each wall from the room map |
| Staff | 4.0 kg, 25 W, carried anywhere, no legs | About 16 kg, 268 W, carried to a room and stood in a base |
| Cost | About $2,800 for the bench and its safety gear, then $5,700 | About $5,500 on top of Gen 1 |

**What the goal costs.** "Sharp at any distance with no focusing" and "as sharp as the eye can see" cannot both be had: no fixed lens can hold more than about 54 pixels per degree from 1.5 to 5 m. Gen 1 keeps the first. Gen 2 takes the second.

**Anti-projection mapping.** Infrared cameras beside each lens find every eye, predict where it will be when the light lands, and leave those pixels dark. A person can stand in the picture without being dazzled. It is comfort and a second line of defence. The staff has to be safe with it switched off.

## One Shared Viewpoint (Mick, 2026-12-26)
> "Look at Mann's bionic eye AR overlay device EyeTap to understand how I'd like to do the coaxial projection and camera with light paths as close as identical to each other."

Steve Mann's EyeTap puts a camera exactly where the wearer's eye is, by way of a tilted half-mirror. The staff does the same with the projector in the eye's place. The study is in [`docs/EYETAP_COAXIAL.md`](docs/EYETAP_COAXIAL.md).

- **Eyes:** a hot mirror in front of each lens passes the picture and turns 850 nm infrared into a camera. Camera and picture agree to 0.1 mm from 0.5 to 5 m without measuring range.
- **Picture:** the small visible camera beside the scanner stays. Light scattered inside a shared visible path would outshine the wall 20 times or more through an ordinary half-mirror.
- **Look:** nothing changes outside on Gen 1. It fits the 140 mm crown.

## A Finned Radiator Below the Crown (Mick, 2026-12-26)
> "Possibly add metal fins around the shaft near the crown for a radiator"

It is drawn, as an option: a 281 mm aluminium section under the camera ring with sixteen vertical fins, flush with the ring and round on every edge. The study is in [`docs/THERMAL_RADIATOR.md`](docs/THERMAL_RADIATOR.md).

- **Heat:** the computer's 13 W leaves with the hottest metal at 43 °C, against 49 °C on the bare shaft. Fins round the shaft, like rings, would do no better than bare tube.
- **Weight:** it lets the shaft below be carbon, but the two together weigh the same as today's aluminium tube.
- **Hand:** the computer moves up into it, so the grip moves down, stays cool, and sits nearer the balance point.
- **Gen 2:** it can carry 17 W of 268 W. The head still needs moving air.

## A Metal Spine Through a Carbon Shaft (Mick, 2026-12-26)
Mick's next idea: run metal along the inside of the carbon shaft, and bring aluminium blades out through slots in it. It is drawn, as a second option. The study is in [`docs/THERMAL_SPINE.md`](docs/THERMAL_SPINE.md).

- **It works for Gen 1 with heat pipes.** Two of them lift the computer's 13 W to sixteen blades, and the hottest metal is 40 °C. A solid aluminium bar would let the computer reach 123 °C.
- **The slots are safe only with a metal collar glued in behind them.** Without it, the strips of carbon between them bow out and fail.
- **Carbon and aluminium must never touch.** Glass beads in the glue and plastic sleeves on the screws keep them apart, and an ohmmeter proves it.
- **Gen 2:** heat pipes cannot carry the crown's heat downward. Pumped water can, but a metre of blades sheds only 88 of 355 W in silence.

## Several Sensors at One Viewpoint (Mick, 2026-12-26)
> "If we spin the diverter we can have several cameras around the staff looking at the splitter with the same light path length... I was thinking multi-sensor."

The study is in [`docs/MULTISENSOR_TURRET.md`](docs/MULTISENSOR_TURRET.md).

- **The geometry works.** Four stations round one 45° plate all see the room from the projector's own viewpoint, at the same 23.6 mm.
- **Spinning does not.** The view turns with the plate. A flash short enough to freeze it leaves too little light to find an eye.
- **What stays:** a fixed plate for the eyes, a photodiode in the light trap to check the beam at start-up, and heat and range sensors in the camera collar with holes of their own.
- **What also stays:** Mick's timing idea. The shutter and the infrared flash lock to the laser's dark gap.

## No Legs (Mick, 2026-12-26)
> "We will not have the legs at all unless for home storage and a charging stand."

The study is in [`docs/LEGLESS_STAFF.md`](docs/LEGLESS_STAFF.md), with the parts drawn.

- **The staff ends in a plain ferrule** with a rubber tip. It weighs 4.0 kg instead of 6.9, and balances 0.26 m below the hand instead of 0.64.
- **It stands in a separate steel dock at home,** which charges it through spring contacts.
- **It should not balance itself.** That would take about 10 kg of gyroscopes. A flywheel on the diverter would remove less than 0.002% of the sway.

## The Wall as a Window (Mick, 2026-12-26)
> "We can use that eye tracking to give a parallax view as the person moves when the projection mapping is projected on, say, an interior wall. So as the person moves around, like a holodeck, they get the change in perspective that they would need."

The study is in [`docs/HOLODECK_PARALLAX.md`](docs/HOLODECK_PARALLAX.md).

- **It works for one person.** With prediction, an object 1 m behind the wall stays within 1.4 mm of its place while the viewer walks.
- **It needs one more camera,** below the picture. The staff's own eye camera sees people who look at the staff, and this viewer looks at the wall.
- **Two people at different walls each get an exact view of their own,** at the same time and without glasses. That takes a projector for each person, aimed on its own, which neither generation has yet.
- **Two people at the same picture** share it. The view fades to one that suits everybody, with less depth.

## A Crown That Stands Still (Mick, 2026-12-30)
> "Do **not** rotate the entire outer head assembly. Only the internal steering mirror(s) rotate inside the open optical zone, keeping wiring, structural load paths, and top-mounted sensors completely stationary."

![The open crown taken apart on the left, and throwing a picture on the right](cad/renders/open_crown.png)

The study is in [`docs/OPEN_CROWN.md`](docs/OPEN_CROWN.md), with the parts drawn.

- **Four thin steel fins carry a deck for cameras,** 11 cm above the mirror's axis. Set toward the corners of the room, they leave the middle of every wall clear. On average they take 2.9% of the light. Three are hollow where the light passes, because a deep fin throws a wide shadow. The fourth has the cables.
- **Only the mirror turns,** 160 g and not 949 g. Cables to the deck lie flat on one fin and never move.
- **The picture pays.** With the projector still, it rolls as the mirror turns. In front and behind it stays 39° wide. On the side walls the widest upright picture is 23°.
- **It is the head to build,** by Mick's choice of 2027-01-01. Order sheets, shop schedules and wiring are made for it. Its neck is aluminium with ribs that run up into the fins, because in a plastic one the projector would [run too warm](docs/UNIFIED_FIN_CROWN_THERMAL.md).

![The open crown in a dark room, with a whole picture on the wall in front of it](cad/renders/open_crown_wall.png)

## Engineering Workstreams (Claude Opus `xhigh`)
1. **Optical, Laser & Eye-Safety Architecture (`docs/ARCHITECTURE.md`):**
   - Survey real-world MEMS LBS / laser-scanning projector engines & dev modules (resolution, lumens, throw ratio, speckle mitigation, hackability).
   - Design the **crown optical stack**: vertical beam launch up the staff tube -> beam-splitter / co-linear camera tap -> 2-axis pan-tilt steering mirror -> 360° panoramic vision ring (avoiding occlusion by the staff shaft and mirror arms).
   - **Laser eye safety (IEC 60825-1 / FDA CDRH):** Rigorous analysis for an eye-level steerable laser unit in an occupied room — Class 1/2/3R ceilings, divergence, scan-failure interlocks, and real-time 360°-camera human/face exclusion blanking zones!
2. **Staff Mechanical, Thermal & Power Engineering:**
   - Cylindrical shaft packaging (e.g., 21700 Li-ion / LiFePO4 cells in lower shaft for low center of gravity, BMS, single-board compute such as Jetson Orin Nano / Pi 5 + AI accelerator, passive/whisper-quiet chimney cooling along the shaft).
   - Staff crown/finial 2-axis mirror kinematics (mirror aperture vs. laser cone, dead zones, magnetic encoders, silent stepper/voice-coil/galvo actuation, IMU for tilt/sway stabilization!).
3. **Closed-Loop 3D Calibration & Real-Time Projection Mapping Math:**
   - Exact ray-mirror reflection geometry (`projector pixel -> beam-splitter -> 2-axis mirror normal -> 3D room surface`).
   - Structured-light / Gray-code + continuous co-linear/360° visual feedback to recover room depth mesh and maintain lock even if the staff shifts slightly (IMU + 360° visual odometry!).
4. **Runnable Software Digital-Twin Simulator (with automated tests):**
   - Build a clean, self-contained simulator in this repo (`sim/` + `tests/`) modeling a 3D room with furniture/walls, the Technostaff shaft + eye-level 2-axis mirror, focus-free laser ray-casting, co-linear camera + 360° panoramic camera feedback, human face blanking safety interlock, automatic surface recovery, and warp-corrected "Techno-Mage illusion" room painting!
5. **Phased Build Plan & Realistic BOM:**
   - Phase 0 benchtop rig -> Phase 1 freestanding Technostaff prototype with exact parts, rough costs, and sourcing notes.
6. **Sourced Parts, Weight and Materials (`docs/BOM_AND_WEIGHTS.md`, `docs/bom.csv`):**
   - Real parts with part numbers, sellers, prices, weights, sizes and power for every subsystem.
   - A material and weight matrix for the shaft and crown across three builds: Lightweight Handheld, Balanced Everyday and Heavy-Duty Long-Runtime.
7. **Parametric CAD and Production Drawings (`cad/`, `docs/DRAWINGS.md`):**
   - Editable `.scad` source for every fabricated part, a pure-Python generator, closed STL meshes and dimensioned drawings.
   - Tests that hold the meshes, the fit, the light path and the documents to one set of dimensions.

8. **High-Resolution Optical Roadmap (`docs/HOLODECK_HIRES.md`, `sim/holodeck.py`):**
   - Tiled engines, one 4K engine and a steered high-resolution inset compared on visible sharpness, light, power, heat, size, cost and risk.
   - A two-generation plan with a test at each step that can stop it cheaply.
9. **Eye-Tracking Anti-Projection Mapping (`docs/EYE_SAFE_ANTIMAP.md`, `sim/antimap.py`):**
   - Pupil finding, prediction, per-line keyhole masks, a closed-form safety margin and measured loop budgets.
   - A fault tree that shows why eye tracking adds comfort and margin but cannot be what makes the beam safe.
10. **EyeTap Shared-Viewpoint Optics (`docs/EYETAP_COAXIAL.md`, `sim/eyetap.py`, `cad/eyetap.py`):**
   - Pupil matching through a diverter, and what any remaining offset costs in aim and mask size.
   - Half-mirrors, pellicles, polarising plates and hot mirrors compared on light, stray light and cost, with light traps and baffles.
   - Bright-pupil eye finding, and the fit in the Gen 1 crown and the Gen 2 head.
11. **Finned Radiator (`docs/THERMAL_RADIATOR.md`, `sim/thermal.py`, `cad/scad/radiator_collar.scad`):**
   - Vertical fins, ring fins and bare tube compared by solved airflow, with radiation, fin efficiency and touch temperature.
   - What it does for Gen 1, for a carbon lower shaft, for the projector and for Gen 2, with a machinable part, its drawing and its joint.
12. **Multi-Sensor Turret (`docs/MULTISENSOR_TURRET.md`, `sim/turret.py`, `cad/turret.py`):**
   - Four sensors round one turning diverter: path lengths, waste light, smear against spin and flash, stepping times, and which windows pass body heat.
   - The fit in the Gen 1 crown and between the Gen 2 projectors.
13. **Legless Staff, Dock and Balance (`docs/LEGLESS_STAFF.md`, `sim/balance.py`, `cad/scad/ferrule.scad`, `cad/scad/dock_base.scad`, `cad/scad/dock_socket.scad`):**
   - Weight, balance and feel without legs, and a dock that stands and charges the staff.
   - What balancing itself would take, what a flywheel rim does, and how the staff falls.
14. **Head-Coupled Parallax (`docs/HOLODECK_PARALLAX.md`, `sim/parallax.py`):**
   - Off-centre projection through a real wall, warped into one or three projectors, with prediction and a last shift before each frame.
   - Swim, slanted walls, corners, several viewers, and the computer it needs.
15. **Split Room (`docs/HOLODECK_PARALLAX.md` section 6, `sim/split_room.py`):**
   - Walls shared out by where people look, with an exact view for each, and three ways to settle it when their gazes meet.
   - Masks for every tracked eye from every projector, and which projectors can reach two walls at once.
16. **Two Modes (`docs/HOLODECK_PARALLAX.md` sections 8 and 9, `sim/volume.py`):**
   - An inner and an outer picture, locked to eyes or to a lens, and what that saves.
   - Shutter, exposure, colour, moiré, stray light and shadows for a film camera.
17. **Thermal Spine (`docs/THERMAL_SPINE.md`, `sim/spine.py`, `cad/scad/thermal_spine_collar.scad`):**
   - Solid bars, heat pipes and pumped water compared for both generations, with the angles and heights at which a pipe runs dry.
   - Strength of slotted carbon, corrosion against aluminium, and parts, drawings and assembly.
18. **Animated Walkthrough (`cad/render_walkthrough.py`):**
   - A film of the staff in a room, made from the CAD shapes and the same projection mathematics as the simulator.
19. **Firmware (`firmware/interlock_mcu/`, `firmware/ring_node/`):**
   - A small C program that alone may let the laser on: 32 faults, each with its own time limit, tested on a computer.
   - Another in the camera ring that watches eight distance sensors and tells the first one how near the nearest person is.
20. **The Staff's Own Program (`runtime/`) and the Operator's Screen (`mindscope/`, `docs/MINDSCOPE.md`):**
   - Self-test, room scan, picture, masks, heat, battery and dock, run from end to end on a simulated staff with the real firmware inside.
   - A page to watch it, aim it, map the room and walk through the hand tests.
21. **Electrical Package (`hardware/electrical/`, `docs/ELECTRICAL_AND_HARNESS.md`):**
   - Schematics, netlist, power budget, every wire with its length and plugs, and the specification of five boards.
22. **Manufacturing, Orders and Build Manual (`manufacturing/`, `procurement/`, `docs/BUILD_AND_COMMISSIONING_MANUAL.md`):**
   - What to send to each shop, order sheets in four waves, and a proof that list, CAD and wiring agree to the cent and the gram.
   - Five stages from the bench rig to the first picture, with a gate before money is spent on metal.
23. **Open Questions (`docs/ROADMAP_AND_ISSUES.md`):**
   - Every issue on GitHub, sorted by what it holds up.

## Where the Design Settled
The studies above changed parts of the first idea. The current Gen 1 design is:

| First idea | Now | Why |
|---|---|---|
| Laser sent up the staff tube | Projector directly under the crown, turning with the mirror | The picture spreads too fast to travel up a tube, and a turning projector halves the mirror |
| Co-linear camera through a beam-splitter or dichroic | Two cameras. For the picture: a small one 22 mm beside the scanner, sharing the tilt mirror. For eyes: an infrared one behind a hot mirror, at exactly the scanner's viewpoint (planned, not yet in the drawings) | Stray light swamps a visible camera that shares the path. In infrared the projector is dark |
| Bare laser module | Fixed OD 0.5 filter right after it | By calculation the module is Class 3R as sold. The filter is estimated to bring it inside Class 2 |
| Software decides when the laser is on | A normally-off switch in the shaft, held closed only while everything is healthy | A crash, a cut wire or a dead battery must leave the laser off |
| Shaft in any material | 6061 aluminium. Optionally a finned aluminium section round the computer with carbon below, or carbon from end to end with heat pipes inside | The metal round the computer is its heat sink. Carbon, wood and plastic would trap the heat |
| A whole head that turns with the mirror | A crown that stands still, with four thin fins, one turning mirror and a deck for cameras. It is the head to build | Mick asked for it. Cameras on top need no cable that turns, and the picture on the side walls gets narrower |
| One staff for carrying and standing | A staff without legs, and a dock at home | What steadies it on the floor is what makes it heavy in the hand |

**Build first:** the Balanced staff without legs, and its dock. The staff is 1.74 m tall and 4.0 kg, balances 0.95 m above the floor, and runs 4.3 hours. The two have about $4,500 of parts in them, or $6,100 and 4.6 kg with the thermal spine and the open crown. **Then buy one 4K laser projector and test it on the bench** before designing the Gen 2 head around three. None of this has been built or measured yet.
