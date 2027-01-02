# Roadmap and issues

**In short:** the staff is designed, programmed, priced and simulated. Nothing is built or measured. Some work can go on without parts: [section 3](#3-design-work-left). **The cheapest next step is the living-room demo:** $807, a tripod and an afternoon ([section 6](#6-living-room-demo)). It shows whether a window in the wall is worth having, and needs no part of the staff. After that comes one bench rig for about $3,800. It answers whether the light is safe and whether the staff is worth carrying. Nothing else should be bought before it has.

Each line below is an issue on GitHub with the problem, the reason and what counts as done. This page puts them in the order they matter.

| Milestone | Issues | Opens when |
|---|---:|---|
| [1 Solved](#1-solved) | 39 | — |
| [2 Bench gates](#2-bench-gates) | 24 | Mick orders wave 1 |
| [3 Design work left](#3-design-work-left) | 24 | Now |
| [4 Buying and rules](#4-buying-and-rules) | 3 | Before the order it concerns |
| [5 Gen 2](#5-gen-2) | 5 | Gen 1 has passed stage 4 |
| [6 Living-room demo](#6-living-room-demo) | 11 | Now; the first four want the small cart |

## The way from here

```text
questions to makers, two free tests ......... no money
        |
living-room demo on a tripod, $807 .......... issue #51
        |-- the window is not worth having --> stop, keep a good projector
        v
wave 1: bench rig, $3,800 ................... stage 0, issue #6
        |-- light over Class 2, or a standing beam --> stop, sell the meter
        v
waves 2 and 3, $8,000 ....................... boards need layout and review first
        |
stage 1 mechanical -> stage 2 electrical -> stage 3 first light -> stage 4 first picture
        |                                        |
        |                                        +-- Class 2 gate on the finished head
        v
Gen 2, $5,500 and more ...................... only after stage 4
```

Prices are budgets from the [ordering playbook](../procurement/ORDERING_PLAYBOOK.md). The steps and pass marks of each stage are in the [build manual](BUILD_AND_COMMISSIONING_MANUAL.md).

## 1 Solved

These can be closed once the commits are on `main` at GitHub.

| Issue | Problem | In a line |
|---|---|---|
| [#1](https://github.com/mickdarling/technostaff/issues/1) | GitHub Actions for tests, CAD and documents | One quick job, then thirteen side by side, after every push. All of them passed on `3abb036`. [Pull request 7](https://github.com/mickdarling/technostaff/pull/7) holds an older version |
| [#2](https://github.com/mickdarling/technostaff/issues/2) | Volume in a Stick, two modes, several viewers | Delivered in Phase 7, now also in the runtime |
| [#3](https://github.com/mickdarling/technostaff/issues/3) | Thermal spine through a carbon shaft | Delivered in Phase 7, now with real wiring, bonding and cost |
| [#4](https://github.com/mickdarling/technostaff/issues/4) | Film of the staff in a room | Delivered in Phase 7. [Pull request 8](https://github.com/mickdarling/technostaff/pull/8) is an older draft of it |
| [#5](https://github.com/mickdarling/technostaff/issues/5) | Spinning turret with a pulsed laser flash | Answered: the light can be had, the looks cannot. [Section 4.6](MULTISENSOR_TURRET.md#46-a-pulsed-laser-instead-of-the-lamp) |
| [#9](https://github.com/mickdarling/technostaff/issues/9) | Parts chosen for the shaft did not fit its 46 mm bore | Battery board, relay, controller, fuse and wiring overlapped; switch nuts out of reach; heat pipes too long |
| [#10](https://github.com/mickdarling/technostaff/issues/10) | 5 V sagged to 4.2 V on its way to the projector | The projector's 5 V is now made in the head, from battery voltage |
| [#11](https://github.com/mickdarling/technostaff/issues/11) | One ribbon could not carry 40 signals to the turning head | Three 20-way ribbons, with pins arranged so that no wrong plug can feed the projector |
| [#12](https://github.com/mickdarling/technostaff/issues/12) | Whoever arms the staff stands inside the zone that keeps it dark | Fifteen seconds to step back, then the key has to be turned again |
| [#13](https://github.com/mickdarling/technostaff/issues/13) | No radio on the chosen computer, and a carbon tube round it | Wireless version of the module, antenna in the plastic camera ring |
| [#14](https://github.com/mickdarling/technostaff/issues/14) | The parts list was half complete, so cost doubled and weight grew | The whole build is about $11,800 with tests, shipping and reserve; the staff weighs 4.60 kg |
| [#48](https://github.com/mickdarling/technostaff/issues/48) | A spike could break the switch that turns the laser off | It stood 20 V behind a clamp that lets through 39 V. Now 40 V behind 24 V, and a test compares every part |
| [#49](https://github.com/mickdarling/technostaff/issues/49) | The interlock counted the age of a repeated face mask twice | Light dropped out after 100 ms and not after the 150 ms that the design allows |
| [#39](https://github.com/mickdarling/technostaff/issues/39) | Machine shops will ask for STEP files, and this repository cannot write them | It can now: [fourteen files](../manufacturing/cnc_rfq_package.md#step-files) with true cylinders. No CAD program has opened them yet |
| [#64](https://github.com/mickdarling/technostaff/issues/64) | Two tapped holes of the projector cradle ran into each other | The filter holder's screw moved by 4.6 mm. A test now looks for this in every machined part |
| [#38](https://github.com/mickdarling/technostaff/issues/38) | Three things the first interlock board could not do | The key only starts the staff, and the controller can end it, even with both laser switches broken. Charging is measured. A welded *arm* contact is [lived with in Gen 1](ELECTRICAL_AND_HARNESS.md#1-the-laser-chain), by decision |
| [#65](https://github.com/mickdarling/technostaff/issues/65) | The relay coil's current had nowhere to go when the stop button or the key opened | A clamp across the coil, for both ways, and a diode. To be measured in step E21 |
| [#66](https://github.com/mickdarling/technostaff/issues/66) | The open crown's mirror could be turned round and round until its wires tear | A lug on the yoke and one under the hub stop it after 350°. The program turns round 2° before that |
| [#67](https://github.com/mickdarling/technostaff/issues/67) | Rubber seals in the steering bearings would drag more than the motor pushes | All three sizes now have metal shields |
| [#69](https://github.com/mickdarling/technostaff/issues/69) | The pan encoder's error flag cannot be cleared, and two pins have hidden pull-downs | The first only raises a warning. One line in the [program](../firmware/motor_drive/README.md) switches the pull-downs off |
| [#70](https://github.com/mickdarling/technostaff/issues/70) | The interlock saw a fall too late, and a nudge as a lean | A [gyroscope](../firmware/interlock_mcu/README.md#leaning-and-falling), tested at every start. A toppling staff goes dark at 14°, and it was 28° to 32°. In simulation; the bench is #28 |
| [#71](https://github.com/mickdarling/technostaff/issues/71) | The ribbons to the head would have joined every signal to the wrong pin | The ribbons on the order list turn the pins round. The ring board's sockets now allow for it |
| [#72](https://github.com/mickdarling/technostaff/issues/72) | A picture shared by two people had the wrong depth | It was worked out for the wall of the study's room. Now it knows the wall that was mapped |
| [#73](https://github.com/mickdarling/technostaff/issues/73) | Anybody walking past the picture's edge would have switched the staff off | The strip that the photodiodes watch now changes to the other end of the line. The picture goes dark, without a fault, only if somebody fills it |
| [#74](https://github.com/mickdarling/technostaff/issues/74) | When two people share a wall, the depth jumped inside each one's picture | It now comes back in full just where the other person's view ends |
| [#61](https://github.com/mickdarling/technostaff/issues/61) | The project had no licence of its own | Mick's choice: [AGPL-3.0](../LICENSE) for programs and pages, [CERN-OHL-S](../LICENSE-HARDWARE) for the hardware |
| [#83](https://github.com/mickdarling/technostaff/issues/83) | The motor program took the sensor's noise for shaking | One start in a hundred, with twice the winding resistance. The limit is a current now, not a voltage |
| [#85](https://github.com/mickdarling/technostaff/issues/85) | The second projector's mirror trembled with the gaze that a webcam measures | Its picture lay 25 mm beside the first one's. Now the glass rests until the look has gone 2.5° further. Found by filming the demo |
| [#86](https://github.com/mickdarling/technostaff/issues/86) | On Linux, asking for OpenGL ES took the graphics card away from the rest of the program | Each way of drawing now takes its own turn, and gives it back. Found by GitHub's tests |
| [#84](https://github.com/mickdarling/technostaff/issues/84) | The shadows of the crown's fins look too thick | They were. Not the metal's thickness made them, but its depth. Three of four fins are [hollow now](OPEN_CROWN.md#2-what-a-fin-looks-like): a bar of 5 to 8 cm on a wall 3 m off, and it was 7 to 17 |
| [#75](https://github.com/mickdarling/technostaff/issues/75) | Films of the program at work, made by one command | [Four of them](../cad/renders/demos/README.md), 1080p, 109 seconds together. The room and the people are made up, every picture on a wall is the program's own |
| [#81](https://github.com/mickdarling/technostaff/issues/81) | Are the cooling fins too small, and could they grow into the crown's posts? | On the shaft they are large enough. In the crown they were missing. [Sixteen ribs](UNIFIED_FIN_CROWN_THERMAL.md) now run from the collar up into the posts. The posts themselves shed almost nothing |
| [#87](https://github.com/mickdarling/technostaff/issues/87) | The projector would overheat in the open crown's plastic neck | The neck is aluminium with ribs: 36 °C in a room at 22 °C, where plastic gave 55. Its maker allows 35 °C. #96 did the rest |
| [#96](https://github.com/mickdarling/technostaff/issues/96) | The staff would dim the open crown's picture in an ordinary room | A [quiet fan](UNIFIED_FIN_CROWN_THERMAL.md#the-fan) and two bent vents, drawn and wired. The air is at 28 °C and not 36, and the picture keeps its light in rooms up to 27 °C. To be measured in step C6 |
| [#99](https://github.com/mickdarling/technostaff/issues/99) | Two CAD tests failed on GitHub | A drawing's mark and a parts list had not followed the new neck and the new head. GitHub is green again since `4c701a1` |
| [#102](https://github.com/mickdarling/technostaff/issues/102) | In the film of the living room, the light went through whoever stood in it | They throw a shadow now, and see it themselves. At the worst it takes 38% of the picture. While they look into the lens, no light meets their eyes |
| [#103](https://github.com/mickdarling/technostaff/issues/103) | A click on a film in the README offered a download | It now leads to [a page where the films play](https://mickdarling.github.io/technostaff/), which GitHub makes after every push. It has been online since 2 January |
| [#106](https://github.com/mickdarling/technostaff/issues/106) | The distance sensors would have drawn 4 W, not 2.5 | Their boards burn what is over 3.3 V, and they were fed 5. The ring board now makes 3.3 V for them. For the bench: the current into one of them |
| [#107](https://github.com/mickdarling/technostaff/issues/107) | The ring board's parts and plugs did not fit on it | Nor did the head board's. Their backs are free with the open crown, so [a plan](../hardware/electrical/pcb_spec.md#ring-and-head-board-where-things-go) uses both sides, and four distance sensors share a plug. Every part and every plug is tried against the staff's own parts. Still to look up: three makers' drawings |

## 2 Bench gates

No calculation can close these. Each needs a part on a table and somebody to measure it.

### Stage 0: before any metal is cut

| Issue | Problem | In a line |
|---|---|---|
| [#6](https://github.com/mickdarling/technostaff/issues/6) | The bench protocol itself | Twenty tests with pass marks in `python3 -m runtime bench-protocol`. Its four first experiments are R13 to R19 |
| [#15](https://github.com/mickdarling/technostaff/issues/15) | Class 2 is only a calculation until a calibrated meter says so | The gate for all other spending: 1.00 mW or less through 7 mm, with the filter in |
| [#16](https://github.com/mickdarling/technostaff/issues/16) | What does the HD309 do when its video, supply or scan fails? | Standing beam, start-up picture, automatic restart, stored charge and `POWER_OFF` are all unknown |
| [#17](https://github.com/mickdarling/technostaff/issues/17) | Measure the time from a face to a dark patch | 77 ms budgeted; the masks grow by 2.5 mm for each millisecond more |
| [#18](https://github.com/mickdarling/technostaff/issues/18) | Does 720p60 survive 0.9 m of cable and 0.8 m of ribbon, and how long do the ribbons live? | Nobody publishes the flex life, and the video path is longer than advised |
| [#19](https://github.com/mickdarling/technostaff/issues/19) | Relay release time is a guess, and its stock is thin | 15 ms assumed; the only part with these contacts on this footprint |
| [#20](https://github.com/mickdarling/technostaff/issues/20) | Charging contacts in salt water, and 3 mm of spring travel | Bare contacts at the bottom of a walking stick |
| [#21](https://github.com/mickdarling/technostaff/issues/21) | Bench trial of a pulsed 850 nm laser flash for the eye camera | What is left of #5: a 167 µs flash with the mirror standing still |

### Stage 1: mechanical

| Issue | Problem | In a line |
|---|---|---|
| [#22](https://github.com/mickdarling/technostaff/issues/22) | Measure what arrives before ordering what fits round it | Projector holes, switch threads, motor bolts, tube bore, filter thickness |
| [#23](https://github.com/mickdarling/technostaff/issues/23) | Sixteen slots in a carbon tube, and two collars bonded blind | The scarcest service in the build and the joint nobody can see |
| [#24](https://github.com/mickdarling/technostaff/issues/24) | The projector is rated to 35 °C and sits in a closed neck | By calculation the air beside it runs [6 K over the room](UNIFIED_FIN_CROWN_THERMAL.md), its metal 13 K, and without the fan 14 and 16. Two hours with a thermocouple will show it |
| [#25](https://github.com/mickdarling/technostaff/issues/25) | Fuse, battery and plugs cannot be reached once the staff is closed | A blown 10 A fuse means taking the ferrule off and sliding the battery out |

### Stage 2: electrical, laser off

| Issue | Problem | In a line |
|---|---|---|
| [#26](https://github.com/mickdarling/technostaff/issues/26) | The controller's own code has never run on the chip | The logic is tested; the registers, seven solder bridges and the timing are not |
| [#27](https://github.com/mickdarling/technostaff/issues/27) | Linux has to answer the interlock every 5 ms | Written: a small real-time program that answers in its place. It has never run on the staff's computer |
| [#28](https://github.com/mickdarling/technostaff/issues/28) | False falls and leans while the staff is carried | In simulation, bumps, knocks and walking no longer put the light out. Swinging it by more than 12° still does. `watch-board --log` records a real staff, `lean-watch --log` plays it back |
| [#29](https://github.com/mickdarling/technostaff/issues/29) | The motor drivers' program has never turned a motor, and one encoder comes only from marketplaces | [Written](../firmware/motor_drive/README.md), and tested on simulated motors and a simulated chip. Tilt encoder MT6835 from eBay |
| [#30](https://github.com/mickdarling/technostaff/issues/30) | A hand-built 144 Wh pack without a certificate | No US pack welder found; trip current unknown; no UN 38.3 test, so it cannot be posted or freely flown |
| [#31](https://github.com/mickdarling/technostaff/issues/31) | Four-camera kit on a CM5, over HDMI adapters, is not confirmed | Arducam B0267, $309, 0.85 m from the computer |
| [#32](https://github.com/mickdarling/technostaff/issues/32) | The lamps in the ring need their own eye-safety sum | Summed: stuck on, they give 35% of the limit at 10 cm. Left to do: measure it |
| [#37](https://github.com/mickdarling/technostaff/issues/37) | The camera ring's small processor had no program | Written and tested on a computer, together with the interlock's. It has never run on the chip |

### Stages 3 and 4: light and calibration

| Issue | Problem | In a line |
|---|---|---|
| [#33](https://github.com/mickdarling/technostaff/issues/33) | Do the photodiodes see enough of the scan? | They watch a thin lit strip at the picture's edge, by scattered light under the window. Test it at both edges |
| [#34](https://github.com/mickdarling/technostaff/issues/34) | Every driver behind `hal.py` except the serial line still has to be written | Cameras, projector output, distance sensors, power monitor. The [motors](../runtime/drives.py) are done |
| [#68](https://github.com/mickdarling/technostaff/issues/68) | The tilt encoder leaves the factory with one pulse a turn | [A small program](../runtime/tilt_encoder.py) sets it, bench test M9. It has never met a real chip |
| [#35](https://github.com/mickdarling/technostaff/issues/35) | The projection engine as a real-time program, and something to show | [Shaders](../runtime/README.md#the-program-that-draws) now draw one scene, and agree with the reference pixel for pixel. Python then needs 1 to 2 ms for the rest on a laptop, so no version in C++ is planned. Nothing of it has run on the staff's computer; by count the shaders need 5 ms there at half detail. Bench test R21 measures it on any Raspberry Pi 5 |

## 3 Design work left

Nobody has to buy anything for these.

| Issue | Problem | In a line |
|---|---|---|
| [#76](https://github.com/mickdarling/technostaff/issues/76) | Project along the staff, like a giant flashlight | Worked out and drawn in [AXIAL_FLASHLIGHT_MODE.md](AXIAL_FLASHLIGHT_MODE.md); the safety program can do it, switched off by default. Open: the grip switch and its message, a socket for it, the staff's own program, and how real hands move |
| [#77](https://github.com/mickdarling/technostaff/issues/77) | A thumb stick, mouse buttons, two wheels and a touch surface on the grip | Mick's wish. Its layout is replaced by [the grip of #98](MODULAR_GRIP.md), because no thumb is long enough for it. Its program is on a branch of its own and serves the new grip as well |
| [#79](https://github.com/mickdarling/technostaff/issues/79) | It looks like a metal tube | Mick wants a shape with style that a shop can still make |
| [#80](https://github.com/mickdarling/technostaff/issues/80) | A walking staff for the street, with a small rubber tip | Mick's wish. To be worked out: the taper, shocks at every step, the dock, and dark while walking |
| [#82](https://github.com/mickdarling/technostaff/issues/82) | A picture on the pavement that stays put while Mick walks | An idea of Mick's. Needs a beam that can never rise to eye level |
| [#88](https://github.com/mickdarling/technostaff/issues/88) | A picture on the floor close to the staff | Worked out and drawn in [NEAR_GROUND.md](NEAR_GROUND.md): a fixed mirror under the hub brings the picture from 1.2 m to 15.5 cm from the staff, and takes 9° of height on the walls. Open: whether [the ring of #97](CAM_CROWN.md) replaces it, the staff's own program, and a rule for light at the feet of the person who carries the staff |
| [#89](https://github.com/mickdarling/technostaff/issues/89) | A camera that looks out along the projector's own light, in the crown's neck | Mick's wish. Drawn on a branch of its own, and not merged yet |
| [#90](https://github.com/mickdarling/technostaff/issues/90) | The picture should stay on its place while the staff tilts or falls | Mick saw in the film that it leans with the staff, until the light is cut. In work on a branch, with a new film |
| [#91](https://github.com/mickdarling/technostaff/issues/91) | A small wheel in front of the laser: clear, diffuser or shutter | Mick's choice, in place of any cover round the crown. In work on the same branch |
| [#92](https://github.com/mickdarling/technostaff/issues/92) | Legs that a foot pushes out, to stand anywhere | Three, as Mick settled on 2 January. G1 v1.3-H has them as real parts in CAD ([FREESTANDING_LEGS.md](FREESTANDING_LEGS.md)): a pedal, a spring inside each leg, a catch that the staff's weight holds shut, and feet 50 cm out. They add 721 g. Drawing them showed that the first version could not have been opened. All of it is calculated, and nothing is tried. Open: a printed model under a foot |
| [#93](https://github.com/mickdarling/technostaff/issues/93) | Photographs of the whole staff and every part, rendered by night | Since 2 January every plate shows the staff to build, with its cooling blades: whole in its dock ([staff_studio.png](../cad/renders/staff_studio.png)), taken apart ([staff_exploded.png](../cad/renders/staff_exploded.png)), and the crown's own. Two of the crown's are still held back (#105). The tripod of v1.3-H has its own, folded and open ([g1-v1.3-H_tripod.png](../cad/renders/g1-v1.3-H_tripod.png)). Open: the views that need the branches of #77, #80, #89 and #91, and the whole staff as v1.3 |
| [#94](https://github.com/mickdarling/technostaff/issues/94) | The staff's own program in Rust | Mick's decision. Python stays as the model and as the reference that Rust has to agree with. **The first of five crates is [here](../rust/README.md):** what decides whether there may be light. Next: the touch grip |
| [#95](https://github.com/mickdarling/technostaff/issues/95) | The camera of #89 and the wheel of #91 each redraw the crown's lid | They do not fit together yet: one lid has to hold both |
| [#97](https://github.com/mickdarling/technostaff/issues/97) | One crown for walls, ceiling and floor: the mirror on a cam, and a ring above it with a mirror that looks down | Worked out and drawn in [CAM_CROWN.md](CAM_CROWN.md): light straight up, on the walls up to +24°, and on the floor from 13.5 cm, without bars. The crown grows to 215 mm. Open: whether Mick wants the ring, the staff's own program, a lower hood for the camera of #89, and real slides to measure |
| [#98](https://github.com/mickdarling/technostaff/issues/98) | A grip with parts to swap, for either hand, and a saddle that carries the staff | Worked out and drawn in [MODULAR_GRIP.md](MODULAR_GRIP.md): a sleeve that turns fits it to a left or a right, a small or a large hand, two hooks carry the staff, and five modules go into two bays. Open: five people with a plastic model of it, its boards and seals, its program, and whether Mick wants the strap and a screwdriver |
| [#100](https://github.com/mickdarling/technostaff/issues/100) | The hood of #89's camera is too high for the two crowns that shine straight up | Their mirror runs into it on the way to its parked place. 6 mm lower would do. It does not hold up the first build |
| [#101](https://github.com/mickdarling/technostaff/issues/101) | No sensor looks at the floor beside the staff | The floor mirrors of #88 and #97 would put light there. [Seven more distance sensors on the tube, 70 cm up](NEAR_GROUND.md#a-floor-watch-for-the-staffs-foot), tipped down, see every crawling child and cat within 60 cm, by calculation, and the ring node's program reads them. The band fits on the staff. Open: the other parts (#104), and a black cat in daylight on the bench (L9). It does not hold up the first build |
| [#105](https://github.com/mickdarling/technostaff/issues/105) | Three Blender plates of the crown failed a blind reading | Their faults are fixed. Two are still misread by somebody who has not read the page, and stay out of the photo album: on the corner plate a fin's shadow falls on the corner, and on the floor plate the light runs behind a rib |
| [#104](https://github.com/mickdarling/technostaff/issues/104) | The floor watch of #101 has no parts yet | The printed band for the seven sensors has a model that fits (`cad/foot_band.py`). Open: a second channel switch on the ring board, and seven cables down the tube. Only with a floor mirror |
| [#36](https://github.com/mickdarling/technostaff/issues/36) | Five boards need a layout, Gerbers and an independent review | Schematics, parts lists, and for two of them a plan of where every part goes. The crown's small board has [its files](../hardware/electrical/pcb_spec.md#the-crown-boards-files), made with tools that can do the others too. It needs a review as well |
| [#108](https://github.com/mickdarling/technostaff/issues/108) | The interlock board's parts and plugs do not fit on it | Its front would be 90% full, one row of plugs is 4 mm wider than the board, and a screw lies under the relay. Comes before its layout (#36). To try: low parts on the back, and one plug for stop and key |
| [#40](https://github.com/mickdarling/technostaff/issues/40) | Nobody has seen the page in a browser | Tested through HTTP and a stand-in for the page's own code only |
| [#63](https://github.com/mickdarling/technostaff/issues/63) | A crown that stands still: fins, one turning mirror, a deck for cameras | **The head to build,** by Mick's choice. Worked out, drawn, wired and on the order sheets: [OPEN_CROWN.md](OPEN_CROWN.md). Its small board has its files. Open: somebody to review them, and every test on real parts |
| [#50](https://github.com/mickdarling/technostaff/issues/50) | A mirror over the projector needs the interlock's two sensors moved | Concerns the EyeTap and the sensor turret only, which are options. The staff to order fits |

## 4 Buying and rules

| Issue | Problem | In a line |
|---|---|---|
| [#41](https://github.com/mickdarling/technostaff/issues/41) | Import of a laser module, and only one maker | FDA form 2877 has no clean answer for a private buyer; sold by one shop in Japan |
| [#42](https://github.com/mickdarling/technostaff/issues/42) | The laser meter costs a third of wave 1, and no goggles are confirmed for this blue | $997 to buy, rental prices asked for; goggles' weak band is where the projector's blue may be |
| [#43](https://github.com/mickdarling/technostaff/issues/43) | What the finished staff is allowed to do outside Mick's home | Class 2 by the builder's own measurement is not a certificate |

## 5 Gen 2

Studied in [HOLODECK_HIRES.md](HOLODECK_HIRES.md), not designed. The [order sheet](../procurement/orders/README.md) for wave 4 only says what it would cost.

| Issue | Problem | In a line |
|---|---|---|
| [#78](https://github.com/mickdarling/technostaff/issues/78) | Something sleeker than three stacked projectors | Mick turned the stack down. To be compared: one wide and one sharp projector, lasers in the shaft with a fibre, several small ones |
| [#44](https://github.com/mickdarling/technostaff/issues/44) | Three stacked 4K projectors in one head, and 195 W to get rid of | One $999 projector for bench tests is the only sensible first step |
| [#45](https://github.com/mickdarling/technostaff/issues/45) | Three 4K pictures, each warped and masked, from something that fits a base | No small board was confirmed to drive three 4K outputs; a live scene takes about 160 W |
| [#46](https://github.com/mickdarling/technostaff/issues/46) | A wider base, a stiffer shaft and a 600 Wh battery on the floor | On the Gen 1 dock it would tip at 12° |
| [#47](https://github.com/mickdarling/technostaff/issues/47) | Masks the size of an eye need a faster loop and a proof nobody has | Eye-sized masks need under 13 ms at a walk, and 342 years of testing to call them a safety function |

## 6 Living-room demo

Ordinary projector, ordinary webcam, no staff. What to buy is in [three sizes](../procurement/TIERS_SML.md).

| Issue | Problem | In a line |
|---|---|---|
| [#51](https://github.com/mickdarling/technostaff/issues/51) | The demo has never lit a real wall | Everything ran in a made-up room. The [weekend page](WEEKEND_DEMO_QUICKSTART.md) is the test: $807 and an afternoon |
| [#54](https://github.com/mickdarling/technostaff/issues/54) | No demo projector states its laser class or risk group | The program takes them for Risk Group 2. Read the label before switching on |
| [#57](https://github.com/mickdarling/technostaff/issues/57) | Can a Mac hold a webcam's exposure and focus? | If not, the scan fails and says so; `align` needs no camera |
| [#58](https://github.com/mickdarling/technostaff/issues/58) | The face finder was measured on one portrait | Other faces, glasses, beards and dim rooms are unknown |
| [#53](https://github.com/mickdarling/technostaff/issues/53) | Distance from two cameras instead of the size of a face | Written, for two webcams or a RealSense D455. Has met only made-up cameras |
| [#52](https://github.com/mickdarling/technostaff/issues/52) | Draw the demo on the graphics card | Written: every pixel of a 1080p projector in 6 to 8 ms on an M4 Max. No ordinary laptop and no Linux card has tried |
| [#56](https://github.com/mickdarling/technostaff/issues/56) | Measure two projectors and a mirror into one picture | Written: `mirror measure`. Has met only a made-up camera |
| [#62](https://github.com/mickdarling/technostaff/issues/62) | Drive the mirror and run two projectors for real | Written: `mirror run`, [on one page](TWO_PROJECTORS.md). No real servo has moved, and the lamp projector has to stand level |
| [#59](https://github.com/mickdarling/technostaff/issues/59) | A wall shared by two viewers | Written: `run --split`. Nobody has looked at it on a real wall |
| [#55](https://github.com/mickdarling/technostaff/issues/55) | Nothing watches the mirror of a second projector | Only matters above Risk Group 2, or in the staff. The interlock's program can do it now, tested in simulation. The sensors on the glass and their board are still to be drawn |
| [#60](https://github.com/mickdarling/technostaff/issues/60) | Which way an eye points, from three metres | Webcams manage it within 1 to 2 m. Until then detail steers the sharp part |

## What no issue will fix

- **The filter is the safety part.** A beam that stops moving passes the Class 2 limit in about a microsecond. No interlock, camera or program is that fast.
- **It is a picture for dark rooms.** 34 lumens, less the filter, matches a dim living room at 3 m and no more.
- **Two people who look at the same place share one view.** Each gets their own only on a different wall, or on a side of one.
- **It does not stand by itself.** It needs a hand or its dock.
