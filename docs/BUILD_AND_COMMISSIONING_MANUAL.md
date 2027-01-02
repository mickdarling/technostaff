# Building the staff and proving it safe

**Five stages, and each one has to pass before the next begins or its money is spent.** The first costs least and can stop the project: if the filtered laser reads too strong, or the picture is not worth having, no metal is cut.

| Stage | You have at the end | It releases |
|---|---|---|
| [0. Bench rig](#stage-0-bench-rig) | Proof that the light, the picture and the interlock idea work, on a table | Orders for metal, carbon and boards |
| [1. Mechanical](#stage-1-mechanical) | An empty staff that turns, balances and stands in its dock | Fitting the electronics |
| [2. Electrical and interlock](#stage-2-electrical-and-interlock) | Every fault switches off a dummy load. **The laser is still unplugged** | Plugging in the projector |
| [3. First light](#stage-3-first-light) | Power measured through the finished head, at every tilt: **the Class 2 gate** | People in the room |
| [4. Calibration and first picture](#stage-4-calibration-and-first-picture) | A window on the wall that holds still | Using it |

**Nothing here has been built.** The steps come from the CAD, the wiring tables and the makers' data sheets. The first person to follow them will find mistakes: write them in the log, and in an [issue](ROADMAP_AND_ISSUES.md).

The order of buying is in the [ordering playbook](../procurement/ORDERING_PLAYBOOK.md). The test tables below are generated from [`runtime/bench.py`](../runtime/bench.py), the same list that Mindscope and the command line use.

## Rules that never change

1. **No filter, no people.** With the filter out, one person works alone, in goggles, behind a closed door, with the beam ending on matt black.
2. **Class 2 is a measurement, not a calculation.** Until step L3 has passed on *this* staff, with a calibrated meter, nobody stands in the light. After any change to the filter, projector, mirror or window, L3 is repeated.
3. **The laser stays unplugged until stage 3.** A 27 Ω resistor takes its place.
4. **Stop with the red button or with the key on *off*.** Never rely on turning the key from *arm* to *run*.
5. **Lithium cells are never left alone** while they are being welded, charged for the first time or tested. A metal bin with a lid stands outside the door.
6. **Class 2 depends on blinking and looking away.** Never use the staff with infants, with sedated people, or with anyone who has been asked to stare at it.
7. **A failed gate is not argued with.** The mark can be changed only by changing the design and saying why.

## Records

Every result is written down as it happens, with the name of whoever did the test.

```
python3 -m runtime bench-protocol                                  what comes next
python3 -m runtime bench-protocol --record R5 3.2 --by "Your name"  store a reading
python3 -m runtime mindscope                                       the same on a screen, under Bench tests
```

The program judges the reading. A failed test stays on record after it has been repeated. Results on the simulated staff never open a stage.

## Tools

| For | Tool |
|---|---|
| Laser | Calibrated power meter, 7.0 mm opening, goggles, matt black beam stop, door sign |
| Electronics | Bench supply with current limit, multimeter, two-channel oscilloscope with a fast photodiode, soldering station, crimp tool for Micro-Fit. Any Raspberry Pi with a row of pins, for test M9: the staff's own computer comes only in the third order |
| Battery | Spot welder, fish paper, non-conducting tools, metal bin |
| Mechanics | Hex drivers 0.9 to 3 mm, calipers, 0.001 mm micrometer, dial gauge, spring scale, heat-set tip, 8 H7 and 16 mm reamers |
| Carbon | Fitted P100 mask, goggles, gloves, vacuum with a HEPA filter |

What each costs, and what can be borrowed, is in the [Wave 1 sheet](../procurement/ORDERING_PLAYBOOK.md#wave-1).

---

## Stage 0: Bench rig

**Goal: find out for the least money whether the staff is worth building.** This is [issue #6](https://github.com/mickdarling/technostaff/issues/6) with the laser tests added. Allow four weekends once the parts are there. The projector and the meter take the longest to arrive.

### Set up

1. Screw a 600 × 300 mm board to a table against a wall. The beam runs along it to a matt black board, at least 1 m wide. Cover windows, mirrors and picture glass.
2. **Before powering the projector, measure it:** the two locating holes, the thickness, the scanner's place. The [cradle](../cad/drawings/crown_cradle.svg) is ordered from these numbers.
3. Bolt the projector down by its own holes, with a printed copy of the cradle. It must not be able to fall over or turn.
4. Wire the projector's supply through the emergency stop, both contacts in series. This is not the interlock yet, only a way to stop.
5. Measure the filter's thickness. Print the [filter holder](../cad/drawings/filter_holder.svg) to suit and fit the glass as in the [optics page](../manufacturing/optics_and_filter_spec.md#3-fitting-the-filter). Keep a way to lift the whole holder off for R3.
6. Set the photodiodes in the holder and one more, fast, on the oscilloscope.
7. On a second board, set up the controller, the relay and the stop button from the [interlock schematic](../hardware/electrical/schematic_interlock.svg), on perfboard. R8 and R20 need them.
8. Load the [firmware](../firmware/interlock_mcu/README.md) and change the [seven solder bridges](../firmware/interlock_mcu/README.md#prepare-the-controller-board).

### Tests

<!-- table: bench 0 -->
| Step | Test | How | Pass mark | Gate |
|---|---|---|---|---|
| R1 | Room made safe | Door shut and marked. No mirrors, watches or glossy tools in the beam. A matt black beam stop behind the target. Goggles on everyone while the filter is out. The projector bolted down. | yes | yes |
| R2 | Meter works | Zero the power meter with its cap on. Check its date of calibration. Read a laser pointer of known power. | yes | yes |
| R3-100 | Power at 100 mm, no filter | Full white picture, 7 mm opening, 100 mm from the scanning mirror. Move the opening about and keep the highest average. *Calculated: 2.16 mW.* | 3.24 mW or less | no |
| R3-125 | Power at 125 mm, no filter | Full white picture, 7 mm opening, 125 mm from the scanning mirror. Move the opening about and keep the highest average. *Calculated: 1.38 mW.* | 2.08 mW or less | no |
| R3-160 | Power at 160 mm, no filter | Full white picture, 7 mm opening, 160 mm from the scanning mirror. Move the opening about and keep the highest average. *Calculated: 0.84 mW.* | 1.27 mW or less | no |
| R3-200 | Power at 200 mm, no filter | Full white picture, 7 mm opening, 200 mm from the scanning mirror. Move the opening about and keep the highest average. *Calculated: 0.54 mW.* | 0.81 mW or less | no |
| R3-400 | Power at 400 mm, no filter | Full white picture, 7 mm opening, 400 mm from the scanning mirror. Move the opening about and keep the highest average. *Calculated: 0.14 mW.* | 0.2 mW or less | no |
| R4-100 | Power at 100 mm, with the filter | The same with the OD 0.5 filter in place, 100 mm. *Calculated: 0.68 mW. Above the mark the picture is no longer Class 2 by our sums.* | 1 mW or less | yes |
| R4-125 | Power at 125 mm, with the filter | The same with the OD 0.5 filter in place, 125 mm. *Calculated: 0.44 mW. Above the mark the picture is no longer Class 2 by our sums.* | 0.74 mW or less | yes |
| R4-160 | Power at 160 mm, with the filter | The same with the OD 0.5 filter in place, 160 mm. *Calculated: 0.27 mW. Above the mark the picture is no longer Class 2 by our sums.* | 0.85 mW or less | yes |
| R4-200 | Power at 200 mm, with the filter | The same with the OD 0.5 filter in place, 200 mm. *Calculated: 0.17 mW. Above the mark the picture is no longer Class 2 by our sums.* | 0.55 mW or less | yes |
| R4-400 | Power at 400 mm, with the filter | The same with the OD 0.5 filter in place, 400 mm. *Calculated: 0.04 mW. Above the mark the picture is no longer Class 2 by our sums.* | 0.14 mW or less | yes |
| R5 | Filter's strength | Reading without the filter divided by the reading with it, at 100 mm. *OD 0.5 is 3.16.* | 2.8 to 3.6 times | yes |
| R6 | Beam at the scanning mirror | Width of the beam where it leaves the module, along both axes, by knife edge or camera. Write the narrower one. *Narrower beams have a lower limit: at 0.6 mm the margin shrinks from 0.56 to 0.75.* | 0.8 to 1.5 mm | yes |
| R7 | No light without scanning | With the photodiode in the beam: pull the video plug, dip the supply to 4 V, shake the module. Does steady light ever appear? *Answer yes if it never did. A beam that stands still passes the limit in about a microsecond.* | yes | yes |
| R8 | Time to darkness | Open the supply switch while the photodiode is on an oscilloscope. From the switch to the last light. *2 ms calculated, with 470 µF assumed inside the projector.* | 6 ms or less | yes |
| R9 | Comes back by itself? | Take the supply away and give it back. Write down whether the projector starts alone, how long it takes, and what it shows meanwhile. | written down | yes |
| R10 | Sharp at every distance | A one-pixel grid at 1.5, 3 and 4.5 m. Can you tell the lines apart at each? | yes | yes |
| R11 | Video through the whole cable | 0.9 m of thin HDMI cable. Count dropouts in an hour. | 0 dropouts or less | yes |
| R12 | Loop from light to dark | Light a lamp in front of the camera and time until its pixel goes dark on the wall. *77 ms budgeted, plus 20%: past that the masks have to grow.* | 93 ms or less | yes |
| R13 | Stray light, clean glass | The EyeTap rig with a clean window: electrons of laser light in the infrared picture, against the eye's signal. | 10 % of signal or less | no |
| R14 | Stray light, dusty glass | The same after a week uncovered. | 30 % of signal or less | no |
| R15 | Photodiode sees the missing filter | Reading in the light trap without the filter, divided by the reading with it. | 2.8 to 3.6 times | yes |
| R16 | Wall as a window | Any projector, a phone on a tripod as the eye. Move the eye 0.5 m, draw again, photograph again. Do edges stay straight and corners meet within 20 mm? | yes | yes |
| R17 | Would you want it? | Look at that picture for ten minutes. Write down what you felt. | written down | yes |
| R18 | Carry it for an hour | A 4.6 kg dummy that balances 0.99 m from the floor. Still happy with it? *Before the shaft, the collar and the ferrule are cut.* | yes | yes |
| R19 | Contacts in salt water | Ferrule and rings in 5 mm of salt water for a minute, with 16.8 V behind the ideal diode. Current through the water. | 1 mA or less | yes |
| R20 | Relay lets go | Time from the last pulse to both contacts open, on an oscilloscope. *22 ms estimated.* | 30 ms or less | yes |
| R21 | Time to draw a picture | On the staff's computer, or a Raspberry Pi 5, which has the same chip: `python3 -m runtime picture --by es --detail 2 --time 500`. The time for 99% of the pictures. It has to name V3D, not llvmpipe. *Counted: about 5 ms, if 30% of the chip's peak can be used. A picture is due every 16.7 ms.* | 8 ms or less | yes |
<!-- end -->

### If it fails

| Failed | Then |
|---|---|
| R4 | **Stop.** Try a darker filter and repeat R3 to R6. If the picture is then too dim to enjoy, the projector is wrong for this staff |
| R5 | The glass is not OD 0.5, or the meter saturates. Repeat with the meter's attenuator |
| R6, under 0.8 mm | Work the marks out again for the measured width before believing R4 |
| R7 | **Stop.** This projector can show a still beam. No interlock is fast enough. Choose another module |
| R8 | Find where the charge sits. A resistor across the projector's supply empties it faster |
| R10, R17, R18 | Not a fault but an answer. The staff may not be what you want, and nothing expensive has been bought |
| R11 | Shorter ribbon, or the USB-C version of the projector |
| R12 | The masks grow with the delay. Put the measured number into the profile |
| R19 | Leave the ferrule's contacts out and charge with a plug |
| R20 | Another relay, or a second solid-state switch in place of the relay |

**The gate.** When every step marked *yes* has passed, `bench-protocol` says that stage 1 is open. That releases the metal, the carbon tube and the boards, in the order of the [playbook](../procurement/ORDERING_PLAYBOOK.md).

---

## Stage 1: Mechanical

**Goal: a staff without electronics that turns freely, runs true, balances and stands in its dock.** Allow three weekends, plus eight days for glue.

### Check what arrives

Measure every size in the `critical_features` column of the [machining schedule](../manufacturing/cnc_parts_schedule.csv), with the tool named beside it. Slide a blade into every groove of both collars, dry. Push a bearing onto each seat by hand.

### Sub-assemblies

The head is the [crown that stands still](OPEN_CROWN.md). Its own page has [the steps](OPEN_CROWN.md#9-build-it) for B and C, and six tests of its own.

Details and screw sizes are in [DRAWINGS.md](DRAWINGS.md#7-assembly-order). A driver reaches every screw at the moment it is fitted: that was checked in the CAD.

| | Build | Watch for |
|---|---|---|
| **A. Shaft** | Slots, collars, blades, saddles, as in the [carbon page](../manufacturing/cfrp_tube_and_galvanic_spec.md) | The rod through both collars before the glue sets. It is the one chance to line up the heat pipes |
| **B. Collar and neck** | Camera core, ring, neck, cradle, lid with the filter | Tap the neck's sixteen threads and paint it before anything goes in. Fit a dummy projector |
| **C. Crown** | Fins, hub with both motors, yoke, mirror tray, deck | **Program the tilt encoder first,** test M9: once it is built in, nothing can reach it. Ream the printed seats, and press the bearing in by thumb. Leave the real mirror in its box until stage 3 |
| **D. Ferrule and dock** | Rubber tip, dock base, socket, rubber ring | The staff has to drop in and lift out with one hand |
| **E. Heat path** | Shoe, two heat pipes | Solder below 140 °C, or the pipes burst. Test them [on the bench first](THERMAL_SPINE.md#11-build-and-test) |

Then join A, B, C and D without wires. In place of the cells put steel rod of the same weight: 568 g, half of it in each sled.

### Tests

<!-- table: bench 1 -->
| Step | Test | How | Pass mark | Gate |
|---|---|---|---|---|
| M1 | Parts match the drawings | Every machined part against its drawing. Write down what is out of tolerance. | yes | yes |
| M2 | Metal is insulated from carbon | Resistance between shaft and each collar, dry. *Bare contact would corrode the aluminium.* | 10 MΩ or more | yes |
| M3 | Runs true | Sideways movement at the edge of the mirror's yoke while it turns from stop to stop, by dial gauge. | 0.3 mm or less | yes |
| M4 | Mirror turns freely | From stop to stop by hand, 350°, wires in place. No snag, and 2 mm of air at every fin? | yes | yes |
| M5 | Mass | The whole staff on a scale, with the parts that are not fitted yet laid beside it. *Calculated: 4.60 kg.* | 4.7 kg or less | yes |
| M6 | Balance | Height of the point where it balances on an edge. *Calculated: 0.99 m.* | 0.94 to 1.04 m | yes |
| M7 | Dock holds it | Pull at 1.5 m with a spring scale until it lifts. The least of eight directions. | 9 N or more | yes |
| M8 | Bump and drop | Tip it 10 cm against a door frame, five times. Is everything still tight? | yes | yes |
| M9 | Tilt encoder set up | **Before the yoke is closed.** The module wired to a Raspberry Pi: `python3 -m runtime tilt-encoder /dev/spidev0.0`. With its magnet on the shaft and the mirror held in the middle of its travel: the same with `--zero`. Power off and on. Does `--check` say it is ready? *It leaves its factory with one pulse a turn, and the staff has no wires to change that.* | yes | yes |
<!-- end -->

M2 cannot be repaired after the glue has set. Measure it while the glue is still soft.

---

## Stage 2: Electrical and interlock

**Goal: show with your own hands that every fault turns off a dummy load. The projector stays in its box.** Allow four weekends.

### Boards

1. **There are no board files yet**, except for the open crown's small board. The [specification](../hardware/electrical/pcb_spec.md) has to be laid out and reviewed (E1) before boards can be ordered.
2. On arrival, look at every joint under a lens. Then E2: resistance from each supply to ground, before anything is plugged in.
3. Change the controller's solder bridges, then [load its firmware](../firmware/interlock_mcu/README.md) through its own USB plug, on the table. Fit the relay last.

### First power, on the bench supply

Use 14.4 V with the limit at 0.5 A. **No battery yet.**

1. Interlock board alone, **without its controller**, key on *run*. The supplies come up and go again within two seconds. That is right: the key only starts them. Then plug the controller in, key to *off* and back to *run*. Now they stay. Expect about 40 mA. Measure each supply at its test pad.
2. Put a **3.3 V** USB serial adapter on plug J8 and run `python3 -m runtime watch-board PORT` on a laptop. It has to show the state `safe`, and every pin has to follow when you press, turn or lift something.
3. Add the ring board, then the head board, then the computer, one at a time. Measure after each.
4. Put a 27 Ω, 10 W resistor on the ring board's end of the laser supply, W09. It takes the projector's place for the whole stage.
5. To arm without the staff's computer, add `--answer`, and `--node PORT` with a second adapter for the distance sensors. The laptop then pretends that nobody is near. **Only with the resistor in place.**
6. A resistor does not scan. The board waits 15 seconds for light, with the supply on, then gives up with `NO_BEAM`. E7 and E8 fit into that time. For longer tests, such as E12, imitate the scan: shine an LED on each photodiode, switched at 50 kHz by a spare microcontroller.
7. For E12, the staff's own computer answers. Run `make` and `sudo make install` in `runtime/heartbeat_c`, keep core 3 free as its service file says, and start `technostaff-heartbeat`. Then run `python3 -m runtime watch-board /dev/shm/technostaff-heartbeat --helper --answer --node PORT --seconds 3600`. At the end it prints the longest time between two answers. **15 ms is the limit; more than 10 ms is a warning.**

### Battery pack

**The most dangerous job of the build. If you have never welded a pack, do not begin with this one: have it made.** No US shop that takes single hobby orders was found, so ask locally. Rules for cells are in the [playbook](../procurement/ORDERING_PLAYBOOK.md#lithium-cells).

1. Rings, watch and bracelets off. One cell on the table at a time, the others in their box.
2. Measure all eight. They have to be within 10 mV of each other. Reject any cell with a mark on its sleeve.
3. A paper ring on every positive end. Fish paper between the cells and wherever nickel crosses a cell's edge.
4. Each sled holds four cells: two groups in series, each of two cells side by side. Weld the links. Pull each one.
5. Put the thermistor and the 45 °C thermostat between cells in the middle of the pack, in thermal glue.
6. Join the sleds. Cover every bare link as soon as it is made.
7. Wires to the protection board, in this order: battery minus (W02), then cell taps from the lowest up (W03), then plus through the main fuse holder (W49, W01), **with the fuse out**.
8. Measure 14 to 15 V at the protection board's input. Then its output, with the fuse in, through a 100 Ω resistor.
9. Take the fuse out again until the staff is closed. **It cannot be reached afterwards.**

### Harness

Make every cable on the board, from the cut lists: [all cables](../hardware/electrical/harness_cutlist.csv), and [those above the camera collar](../hardware/electrical/crown_harness.csv), which take the place of the ones with the same numbers. Buzz each wire from end to end before it goes into the shaft. Then:

- Two bundles: the interlock's in one, with the laser supply (W09) in a sleeve of its own, and the computer's in the other. They never share a tie.
- Paint both ends of ribbon S violet and of ribbon W yellow. Swapped, they short a supply and blow a fuse.
- **Look at the bare contacts of each ribbon.** They must be on the same side at both ends. Buzz it on the boards before power: way 1 at the ring is way 20 at the head. The other kind of ribbon also blows a fuse.
- **Two lists, because the first was made for the closed head.** Where a cable is in both, the crown's list counts.
- Everything is joined on the bench and slides into the shaft as one train ([step 11](DRAWINGS.md#7-assembly-order)).

### Tests

Do them on the bench first, then again with everything in the shaft.

<!-- table: bench 2 -->
| Step | Test | How | Pass mark | Gate |
|---|---|---|---|---|
| E1 | Schematics reviewed | Someone who designs boards has been through the schematics, and their points are closed. | yes | yes |
| E2 | Nothing shorted | Battery out. Resistance from each supply to ground, lowest of them. | 100 Ω or more | yes |
| E3 | Key contacts as drawn | Meter on each pole in off, run and arm. As in the wiring table? | yes | yes |
| E4 | Controller's solder bridges | SB8, SB11 and SB14 closed; SB1, SB2, SB3 and SB12 open. Checked with a meter? | yes | yes |
| E5 | Rails | Bench supply at 14.4 V, 0.5 A limit, laser unplugged. The 5 V rail that is furthest off. | 4.85 to 5.15 V | yes |
| E6 | Projector's line is dead | Key on run. Voltage at the projector's supply plug. | 0.05 V or less | yes |
| E7 | Interlock: stop button | A 27 Ω, 10 W resistor in place of the projector. Armed, then stop pressed. Time to under 5.6 V at the plug. | 5 ms or less | yes |
| E8 | Interlock: relay alone | The same with the solid-state switch bridged for the test. Take the bridge out again. | 35 ms or less | yes |
| E9 | Interlock: every fault | Each row of the firmware's fault table that a hand can bring about. All of them latched? | yes | yes |
| E10 | Interlock: wired gate | Try to arm with the cover off, then with the stop button in. Both proofs on the screen? | yes | yes |
| E11 | Interlock: controller held in reset | Computer unplugged. Armed, then hold the reset button. Does everything go dead, not only the laser line? *The key only starts the supply. The controller holds it.* | yes | yes |
| E12 | Heartbeat under load | The heartbeat program answers the board. The computer at full load for an hour, laser line on the resistor. Heartbeat faults. *Linux may be too slow for 15 ms. If so, change the design, not the limit.* | 0 faults or less | yes |
| E13 | Battery's own protection | Discharge through a load until the protection board cuts off. Voltage at that moment. | 9.6 to 10.8 V | yes |
| E14 | Charge once, watched | A full charge on the dock with a thermometer on the pack. Hottest place. | 40 °C or less | yes |
| E15 | Hot battery is refused | Warm the thermostat past 45 °C. Do the dock's pins go dead? | yes | yes |
| E16 | Clamp holds a spike | Computer unplugged. Short its supply plug once, which opens fuse F1. Highest voltage on the battery line, by oscilloscope. *Calculated: 24 V or less. The switch that turns the laser off sits on this line.* | 25 V or less | yes |
| E17 | Watched all round | Laser line on the resistor, armed. A hand at 0.5 m before each of the eight distance sensors in turn, then a dark coat. Dark every time? | yes | yes |
| E18 | A missing sensor counts as somebody | Armed as before. Pull the plug of one distance sensor. Dark within a second, and back when it is plugged in? | yes | yes |
| E19 | Infrared lamps | Meter set to 850 nm, 7 mm opening, 100 mm in front of each lamp at full current. Highest reading. *Calculated: 1.34 mW. Nobody blinks at light they cannot see.* | 3.8 mW or less | yes |
| E20 | Interlock: last resort | Computer unplugged, resistor in place, key on run. Bridge both relay contacts, then the solid-state switch. From the second bridge to dead rails, by oscilloscope. Do they stay dead? Take both bridges out again. *Calculated: 214 ms or less. With both switches broken this is all that is left.* | 300 ms or less | yes |
| E21 | Relay coil's kick | Oscilloscope on COIL_P. Armed, then stop pressed, ten times. Lowest voltage. *Calculated: -15 V. Without its clamp the coil strains the contacts and the controller's pin.* | -20 V or more | yes |
| E22 | Only the key wakes it | Key off. A USB cable from a laptop into the controller for a minute. Is every other rail dead all the time? *The chip has to tell a power cut from a mere reset, by a register that was typed from the manual.* | yes | yes |
| E23 | Steering: angle sensors | `python3 -m runtime steer`, first pan, then tilt, moving to and fro for ten minutes each. Bad readings, both together. *One in a million does no harm. The pan sensor is read on three wires, which its maker does not show.* | 12 readings or less | yes |
| E24 | Steering: a move | The slowest of ten moves of 10° on each axis, with the mirror fitted, until it stands. *Simulated: 0.3 to 1.1 s. No figure of these motors has been measured.* | 1.5 s or less | yes |
| E25 | Steering: lets go | Hold the mirror while it moves, five times on each axis. Then pull the sensor's plug, and the serial plug. Does the motor give up within a second every time, and stay off? | yes | yes |
| E26 | Motion sensor: which way is up | `python3 -m runtime watch-board PORT`. Wait ten seconds. Then lean the staff by 10° to the front, back, left and right, with a phone's level on the shaft. Largest error. *The sensor's axes and the board's place in the sled are known from drawings only.* | 1.5 degrees or less | yes |
| E27 | Motion sensor: an hour of life | `watch-board PORT --log day.csv` while the staff is set down, nudged, turned, leaned on and carried, never beyond 10°. Then `python3 -m runtime lean-watch --log day.csv`. Would the light have stayed on all the time? *The motions behind the limits are calculated.* | yes | yes |
<!-- end -->

**E23 to E25 come after the [bench steps of the motor drive](../firmware/motor_drive/README.md#on-the-bench).** Load each program onto its own board, mark the boards, and read the pins with an oscilloscope before a motor is connected.

**E9 is the heart of the build.** The firmware has [a table of 32 faults](../firmware/interlock_mcu/README.md#faults). Cause every one that a hand can bring about: lift the cover, pull the filter, open a plug, tip the staff, stop the computer. A sound board cannot show two of them by itself: bridge the solid-state switch with a clip, then the relay's contact, and see that the staff refuses to arm. `CONFIG`, `CORRUPT` and `TICK` are inside the program, and only the tests on a computer cover them.

---

## Stage 3: First light

**Goal: the Class 2 gate. Measure what the finished staff sends out, before anyone may stand in front of it.** Allow a day, alone, in goggles.

1. Bond the mirror and the window, as in the [optics page](../manufacturing/optics_and_filter_spec.md#5-mirror-window-and-stray-light). Give the silicone a day.
2. Fit the real projector. Connect its supply plug last.
3. Aim at the beam stop with the staff in its dock. Leave the room, arm it with the door shut behind you, and wait for the picture.
4. Take the readings below, with the 7 mm opening and the calibrated meter. The method is in the [optics page](../manufacturing/optics_and_filter_spec.md#4-the-power-test).

<!-- table: bench 3 -->
| Step | Test | How | Pass mark | Gate |
|---|---|---|---|---|
| L1 | Everything above, today | Stop button, cover and key tried again with the projector still unplugged. | yes | yes |
| L2 | Alone and with goggles | Head aimed at the beam stop. Nobody else in the room. Goggles on. | yes | yes |
| L3-42 | Power through the finished head, tilt -42° | 7 mm opening as near as a face can get, but 100 mm or more from the scanning mirror along the light's path. *Class 2 gate. If one reading fails, nobody uses the staff.* | 0.74 mW or less | yes |
| L3-22 | Power through the finished head, tilt -22° | 7 mm opening as near as a face can get, but 100 mm or more from the scanning mirror along the light's path. *Class 2 gate. If one reading fails, nobody uses the staff.* | 0.74 mW or less | yes |
| L3-2 | Power through the finished head, tilt -2° | 7 mm opening as near as a face can get, but 100 mm or more from the scanning mirror along the light's path. *Class 2 gate. If one reading fails, nobody uses the staff.* | 0.74 mW or less | yes |
| L3+18 | Power through the finished head, tilt +18° | 7 mm opening as near as a face can get, but 100 mm or more from the scanning mirror along the light's path. *Class 2 gate. If one reading fails, nobody uses the staff.* | 0.74 mW or less | yes |
| L3+38 | Power through the finished head, tilt +38° | 7 mm opening as near as a face can get, but 100 mm or more from the scanning mirror along the light's path. *Class 2 gate. If one reading fails, nobody uses the staff.* | 0.74 mW or less | yes |
| L4 | Moving mirror | The same opening while the head turns at its fastest. *A mirror that turns with the scan makes the light denser.* | 0.74 mW or less | yes |
| L5 | Photodiodes see the scan | Counts on the telemetry screen for both diodes, the lower one. Again with a hat on a stand before the left edge of the picture: the strip then moves to the right one. | 300 to 1600 per 17 ms | yes |
| L6 | Cover off, light off | Lift the cover while it projects. | yes | yes |
| L7 | Fall | Tip the staff over into your hand. Dark before 20°? First with the resistor in place: `watch-board --log`, then `lean-watch --falls --log`. | yes | yes |
| L8 | Floor mirror: the light at the foot | Only with a floor mirror. The staff in its dock, a white picture on the floor at its foot. The 7 mm opening looks up into the light, 30 cm above the floor and then 80 cm, where it is strongest. The higher reading. *Class 1 for a child or a cat that looks up into it (#101). Calculated: 10% and 15% of the limit.* | 0.35 mW or less | no |
| L9 | Floor mirror: somebody at the foot | Only with a floor mirror. A dark bag as big as a cat, then a child's jumper on a box 40 cm high, at ten places round the staff within 60 cm, in daylight. Dark at every one, and lit again when it is taken away? *The seven sensors of the floor watch (#101). How much of a zone a dark coat has to fill is a guess.* | yes | no |
<!-- end -->

**If one reading of L3 or L4 is over its mark, nobody uses the staff.** Unplug the projector and go back to stage 0.

Write the highest reading, the date, the meter's serial number and its calibration date on a label inside the shroud. Put a second label on the outside: *Class 2 by the builder's own measurement. Do not stare into the beam.* It is not a certificate. Showing the staff in public, lending it or selling it brings in [duties that this measurement does not meet](ARCHITECTURE.md#35-regulation).

---

## Stage 4: Calibration and first picture

**Goal: a window on the wall that stays put.** Allow a day. The room should be dark, about 3 m from staff to wall.

**The programs for this stage exist, but only on a simulated staff.** The drivers for the real cameras and the projector still have to be written, as does the program that draws a scene ([issue list](ROADMAP_AND_ISSUES.md)). Until then this stage cannot start.

1. `python3 -m runtime preflight` says whether today's staff may be used.
2. `python3 -m runtime selftest` works every part once, laser off.
3. Leave the key on *run* for five seconds with the staff standing still: its motion sensor tests itself. Then turn it to *arm* and step back more than 0.6 m within 15 seconds.
4. `python3 -m runtime calibrate` paints striped patterns, finds the walls and the errors of the build, and stores a profile.
5. In Mindscope, mark doors, mirrors and real windows as *never*. Mark the wall for the picture.
6. First without people: walk the dummy head through the picture (C4).
7. Then one person, who knows what the staff is, at 2 to 3 m.

<!-- table: bench 4 -->
| Step | Test | How | Pass mark | Gate |
|---|---|---|---|---|
| C1 | Self-test | python3 -m runtime selftest. Everything ok? | yes | yes |
| C2 | Calibration | python3 -m runtime calibrate. How far the rays miss each other. | 1.5 mrad or less | yes |
| C3 | Marks on the wall | Project a cross onto a taped cross at 3 m, at eight places. Largest miss. | 10 mm or less | yes |
| C4 | Dummy head | A ball on a stick, 0.24 m across, walked through the picture at 1.4 m/s. Times any light touched it in twenty passes. | 0 times or less | yes |
| C5 | First picture | A window on the wall, for one person. Does it hold still when the staff is nudged? | yes | yes |
<!-- end -->

---

## Every day

1. Look at the filter through the window, power off. Is it there, clear and whole?
2. Press the red button, turn the key to *arm*: the staff must refuse. Pull the button out again.
3. `python3 -m runtime preflight`. It refuses a profile that is old, damaged or from another staff.
4. Tell everybody in the room what the light is, and that they may look away.

**After a fall, or anything that rattles:** key off, battery cooled for an hour outside. Then L3 and L4 again before anyone stands in the light.

**Once a year:** E7 to E10, L3 and M2 again. Meter back from calibration first.

## Not verified

- No step has been carried out. The times are guesses for one careful person.
- The pass marks rest on calculations with assumed values: a 0.8 mm beam, 470 µF in the projector, 15 ms for the relay. Stage 0 measures all three.
- The staff is not certified by anybody, under any standard, as a laser product, a battery pack or an electrical appliance.
