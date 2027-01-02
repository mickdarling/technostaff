# One crown, two modes: round the walls, and straight ahead like a flashlight

> **G1 v1.1 · Axial flashlight study**
> [Current G1 v1.3 drawing and version guide](THREE_FIN.md) · Measurements and conclusions below apply to the configuration shown here.

> "With the radial-vane version of the crown (#63), the crown does not need to rotate like the previous one did, though it could still rotate if we wanted it to in certain circumstances. Come up with some interesting optical routing to actually project linearly along the staff itself — straight up/away from the crown — if one was holding the staff like a giant flashlight." (Mick, 2026-12-31, [issue #76](https://github.com/mickdarling/technostaff/issues/76))

**It works, and the simplest way is the best: a hole in the top, and a mirror that swings out of the beam.** In the [open crown](OPEN_CROWN.md) the projector already shines straight up the staff. Only the mirror and what hangs over it are in the way. Here the mirror hangs in an open ring, and its own tilt motor folds it back beside the beam. The light then leaves without meeting any glass after the projector's filter.

- **99.4% of the picture gets out,** all of its 39° × 23°. Two metres from the deck it is 1.5 × 0.9 m, at 8 lux of white. That wants a dark room, as the walls do.
- **A periscope round a solid middle is no match.** In a crown of the same size it lets 61% out. For the whole picture the crown would have to be 315 mm across.
- **Fine aim is your wrist.** Prisms that steer by 15° weigh 1.6 kg and split the colours. A picture of half the width can move by ±10° inside the big one, with no part at all.
- **The walls keep their mode, but lose light above level.** 98% at level and 90% at 20° up, against 100% and 96% today.
- **The crown can turn by hand, in clicks of 7.5°.** It stands still until somebody wants a fin out of a picture. Then every direction gets a clean picture at least 37° wide.
- **A held staff and a falling one can be told apart.** The staff may lean only while a hand holds a three-position switch, the mirror is parked, the staff has its weight, and it turns slowly. In simulation, light that has lost its hand is gone within 0.06 s. With the switch stuck closed as well, a staff lost while aiming goes dark within 0.34 s.

- **There is a further step.** With [the mirror on a cam](CAM_CROWN.md) the walls get back most of that light, and a ring above it lights the floor at the staff's foot.

**What I would do.** Build the open crown first, as it is drawn. Then make this as a second top for it: neck, lid, fins, projector and both motors stay. Leave out the clicks until a fin really annoys you. **And do not aim the lit staff by hand before the switch, the parking sensors and the distance sensor on top exist.** Until then the staff goes dark when it leans by 12°, and that is right.

> **Status:** eight parts drawn, checked for collisions and traced with light on a computer. The safety program can do it, and it is switched off by default. Nothing is built, and no real hand has held it ([section 9](#9-not-known-and-not-done)).

[![Two sections through the crown: the mirror sends the light to a wall, and the mirror parked beside a beam that goes straight up. Below, the deck from above and the light by direction](figures/axial_flashlight_modes.svg)](figures/axial_flashlight_modes.svg)

*G1 v1.1 · Mirror positions*

[![The same crown twice: on the left its light goes straight out of the top, on the right to a wall](../cad/renders/axial_flashlight.png)](../cad/renders/axial_flashlight.png)

*G1 v1.1 · Axial crown render*

The picture was drawn again on the night of 1 January, with the ribbed neck ([issue #93](https://github.com/mickdarling/technostaff/issues/93)).

The calculated numbers come from [`sim/axial_flashlight.py`](../sim/axial_flashlight.py), and those of the real parts from [`cad/axial_crown.py`](../cad/axial_crown.py):

```
python3 -m sim flashlight --tables      # the figures, axial_flashlight.json and the tables below
python3 -m runtime flashlight-watch     # a hand or a fall, and what the safety program does
python3 -m cad.axial_crown              # some minutes; the parts, and whether they fit
python3 cad/render_flashlight.py        # the picture above; needs Blender
```

---

## 1. Three ways to let the light out

|  | **A. Hole and flip mirror** | B. Periscope | C. Steering optics |
|---|---|---|---|
| Light out, in a crown 150 mm across | **99.4%** | 61% | 63% if the scanner bends it by 15°, or as much as A with prisms on top |
| Crown that lets all of it out | **150 mm** | 315 mm | 150 mm, with prisms of 143 mm on top |
| Mirrors after the filter | **none** | two | none, but two prisms |
| Largest whole 16:9 picture | **39° × 23°** | 17° × 10° | 39° × 23° |
| Adds to the crown | a wider hub, a friction wheel, four rollers | 31 g of glass, its holder, and something that moves it off the wall beam | 1.6 kg of prisms |
| Colours stay together | **yes** | yes | no: red and blue 10 dots apart |

[![Sections through the three crowns with their rays](figures/axial_flashlight_options.svg)](figures/axial_flashlight_options.svg)

*G1 v1.1 · Optical alternatives*

- **Today's mirror cannot get out of the way.** Its glass lies on the axis it turns about. Even edge-on it stands in the middle of the light and lets 52% past at best. And the hub above it is solid.
- **The periscope's trouble is the picture's size, not its mirrors.** The picture grows by 0.71 mm for each mm of path, and beside a middle of 48 mm there is no room for it. A middle of only 24 mm still needs a crown 280 mm across. The largest picture that comes out whole is 17° × 10°.
- **Heat is no argument.** The whole beam carries about 49 mW. Two mirrors that each take 5% warm up by 5 mW together. The second glass weighs 31 g, and it needs a holder and a motor of its own, because it stands in the way of the wall mode.
- **If something has to sit in the middle of the deck,** put it beside the window. There is room for a camera, a distance sensor and small boards on the front and rear edge.

---

## 2. The mirror that steps aside

The glass sits 12 mm behind the axis it tilts about, and that axis lies 16 mm lower than today's. In wall mode the mirror works as before. Turned on past the vertical, it stands 12° off upright beside the beam, with 3.1 mm to spare.

- **No extra motor.** The tilt motor that aims the mirror also parks it.
- **The ring has to stand at the front or at the back,** within 7°. The projector stands still, so its picture does not turn with the mirror. The parked mirror may stand beyond the picture's top or bottom edge, but not to its left or right, where the picture reaches further out. There the parked mirror would catch 15% of the light and throw it to the side, where no face mask expects it. So *parked* means both: folded back, and ring in place. Magnets have to say so, and the angle sensors of both axes as well.
- **The first place I chose was wrong.** In a cut along the staff the tray cleared the projector's lid. But it is 63 mm wide, and the real parts met. Now the glass is 10 mm shorter at its near end, 70 × 60 mm, where it caught no light anyway. The tray passes 1.5 mm over the lid.
- **The window has the picture's own shape,** 70 × 122 mm at the deck and a gap round it. A round hole of 106 mm would let 80% through. Lower down, the mirror's ring has a round bore, and it clips the picture's four corners a little.

| Direction above level | −40° | −30° | −20° | −10° | 0° | 10° | 20° | 30° | 40° |
|---|---|---|---|---|---|---|---|---|---|
| Today's open crown | 75% | 89% | 97% | 100% | 100% | 99% | 96% | 91% | 74% |
| **This crown, wall mode** | 73% | 87% | 96% | 100% | 98% | 96% | 90% | 76% | 56% |

- **The walls stay above 90% from −27° to 20°,** averaged over the picture's roll. In the open crown that is −28° to 30°.
- **Between 42° and 78.5° neither mode reaches.** Lean the staff.

| From the deck | Picture | White, no other light |
|---|---|---|
| 1 m | 0.8 × 0.5 m | 27 lux |
| 2 m | 1.5 × 0.9 m | 8 lux |
| 3 m | 2.2 × 1.3 m | 4 lux |
| 5 m | 3.7 × 2.1 m | 1.4 lux |

The light gets thinner as the picture grows, as with any projector. There is nothing to focus: it is a laser.

---

## 3. Fine aim, up to 15° to a side

| Way | What comes out |
|---|---|
| Bend the light at the scanner by 5° | 89% of the light, or 97% the short way |
| Bend the light at the scanner by 10° | 76% of the light, or 85% the short way |
| Bend the light at the scanner by 15° | 63% of the light, or 63% the short way |
| Use 75% of the picture's width and move it inside | 30° × 17° that moves by ±5° and ±3°, 960 × 540 dots |
| Use 50% of the picture's width and move it inside | 20° × 12° that moves by ±10° and ±6°, 640 × 360 dots |
| Use 33% of the picture's width and move it inside | 13° × 8° that moves by ±13° and ±8°, 422 × 238 dots |

- **A mirror cannot do it.** Near the staff's axis the light only grazes the glass. To send the whole picture 30° off the axis the glass must be 163 mm long, and for 25° 524 mm. For 15° no length is enough.
- **Bending the light at the scanner** throws the picture against the crown's own ring.
- **Two prisms that turn against each other** (a Risley pair) have to sit on top of the deck, where the picture is 143 mm across its corners. Each would be 39 mm thick at its strong side. Red and blue would land 10 dots apart, and the program would have to correct that.
- **So: a smaller picture that moves inside the big one.** It could cancel the tremble of the hands as well, because the motion sensor feels it. The program for that is not written.

---

## 4. A top with a hole

The mirror's ring runs with its sharp edge in four grooved rollers under the hub. A small wheel with rubber rings turns it, eight turns for one. The same pan motor as today drives that wheel, from beside the window. A flat cable for the tilt motor rolls from the ring's wall to the hub's.

- **Why rollers.** One thin ball bearing of this size is dearer than all the rest: a [KA040](https://www.coolenbearings.com/kaydon/ball-bearings/thin-section/ka040cp0) lists for [about $680](https://www.motion.com/products/sku/00109487).
- **Nothing touches.** Every pair of parts that share any room was tried, at nine tilts and up to 25 turns.
- **The real parts let 100% of a raster of 240 points out.** With points on the picture's very edge as well it is 97%: the ring's bore takes the corners.
- **It weighs 115 g less** than the open crown's top, screws not counted: the thin bearing, the motor's plate and the middle of the deck are gone. The clicks of the next section add 123 g.
- **The part that turns weighs** 156 g, against 161 g in the open crown. But the glass now hangs beside its axis. To hold it takes up to 10 mN·m, of the 50 that the motors are counted on for, and the tilt driver has to be tuned again.
- **The hole makes the top itself up to two fifths softer sideways.** But most of the give is where the nylon hub holds the fins, so the slowest sway only falls from 30 to 28 Hz with the same weight on it. This top is lighter, and sways at about 30 Hz with 300 g on the deck. The staff itself rocks at 7.6 Hz.

| Top of the crown | Sideways, front, N/mm | Sideways, side, N/mm | Twist, N·m per degree |
|---|---|---|---|
| Closed, deck loose | 136 | 136 | 2.4 |
| Closed, deck glued | 182 | 182 | 2.5 |
| Hollow, deck loose | 84 | 97 | 2.4 |
| Hollow, deck glued | 130 | 121 | 2.5 |

*Loose* means that the deck and the drum under it only lie on each other, *glued* that they bend as one. Screws give something between. The fins' ends are taken as held firmly here; what hub and neck add to the give is in the 30 Hz.

| Part | Made of | Size, mm | Weight |
|---|---|---|---|
| Ring and arms that carry the mirror | printed nylon with carbon | 115 × 115 × 114 | 38 g |
| Mirror tray, glass set back from the axis | printed nylon with carbon | 74 × 73 × 35 | 18 g |
| Hub with a window | printed nylon with carbon | 162 × 150 × 48 | 80 g |
| Deck with a window | aluminium | 162 × 150 × 3 | 70 g |
| Friction wheel, without its O-rings | aluminium | 31 × 31 × 14 | 7 g |
| Puck: still half | aluminium | 76 × 76 × 11 | 55 g |
| Puck: turning half | aluminium | 76 × 76 × 10 | 59 g |
| Puck: cap | aluminium | 55 × 55 × 3 | 10 g |

The files are in [`cad/axial/`](../cad/axial/), the sources in [`cad/scad/`](../cad/scad/). They are a study: they are not on the order sheets.

---

## 5. A crown that clicks round

[![Plans of the crown with a fin in the picture and turned until it is free, and the widest clean picture by direction](figures/axial_flashlight_clicks.svg)](figures/axial_flashlight_clicks.svg)

*G1 v1.1 · Control timing*

| Crown | Directions with a clean picture | Widest upright picture, average | Worst direction |
|---|---|---|---|
| Fixed | 20% | 5° | 0° |
| **Turned by clicks** | 100% | 38° | 37° |

- **A puck 14 mm high goes between camera ring and neck.** Four spring balls drop into 48 grooves. A hand turns the whole crown, projector and all. No motor is needed, and no clutch: the balls are the clutch.
- **Clicks of 7.5° always find a clean place.** They could be as coarse as 11.5°, since three of the fins are [hollow](OPEN_CROWN.md).
- **It cures the open crown's real fault as well.** There the side walls get an upright picture of 23° and not 39°, because the picture rolls. If the projector turns with the crown, it does not.
- **The stops are at 95° to either side,** for the cables run through the middle. A quarter turn each way is enough, because front and back are alike.
- **How hard the clicks should hold:** a level staff tries to roll its crown with 0.1 N·m, and a hand on one fin starts to bend it at 3 N·m. Set the springs to 1 N·m, and never above 2.
- **Straight ahead no fin is in the light.** There the clicks turn the picture about its middle, to line it up with a seam in the ceiling.
- **The staff's program has to know the click.** The ribs in the ring can be counted by a sensor, or a hand types it in. Neither is made.

---

## 6. A hand or a fall

Today the staff goes dark when it leans by 12°. A flashlight is level. So the 12° rule may rest, **but only while something better is true.** [`interlock_fsm.c`](../firmware/interlock_mcu/interlock_fsm.c) asks for all of this at once:

1. **A hand holds the switch.** It is an [enabling switch](https://www.farnell.com/datasheets/2621836.pdf) as on robots: let go, held, clenched. Only *held* counts, and a hand that cramps lets go as well. It must have been seen open since the key was turned, so that tape does not help.
2. **The mirror is parked,** by magnets and by the angle sensors of both axes, and the computer's face masks are the ones for straight ahead.
3. **The staff has its weight,** more than 0.7 g. What falls has none.
4. **It turns by less than 90° a second** across its axis. Rolling about the axis does not move the light and does not count.
5. **Gyroscope and weight agree** on which way is up.
6. **It points no more than 30° below level.**

[![Felt weight and turning rate, in good hands and in three accidents](figures/axial_flashlight_grip.svg)](figures/axial_flashlight_grip.svg)

*G1 v1.1 · Load and movement*

**A calm hand that opens is no accident.** The light goes at once, and it is back half a second after the hand is. Only a staff that then falls or swings, or lies about for ten seconds, needs the key again.

**22 motions were simulated** against the real program, in C, with noise on every sensor. Every one ends as it should. The table is on [the program's own page](../firmware/interlock_mcu/README.md#held-level-like-a-flashlight). And this is what happens when a part breaks:

| What goes wrong | What it means | What notices it | Name |
|---|---|---|---|
| a contact welds | it stays closed when the hand lets go | black at once, for one open contact is enough; then the two disagree | `GRIP` |
| a wire of the switch breaks | one contact never closes | the two disagree as soon as somebody squeezes | `GRIP` |
| the switch is taped down | somebody finds holding it a nuisance | it was not seen open since the key was turned, so it counts for nothing | `LEAN` |
| the mirror leaves its rest | a bump, or its motor | both resting sensors | `AIM`, `LEAN` |
| a resting sensor sticks | the magnet sensor says yes for ever | the mirror's own angle sensor, as soon as the mirror moves | `AIM`, `LEAN` |
| their line breaks | switch and sensors are silent | no good message | `AIM_SILENT` |
| their processor hangs | it sends its last message for ever | the message's number stands still | `AIM_SILENT` |
| nobody looks ahead | the distance sensor on the deck fails | black after 0.2 s, no supply after 2 s | `NODE` |
| the computer mixes up its masks | masks for the walls, light straight ahead | every heartbeat says which way its masks are for | `AIM` |
| it is swung about | or knocked out of the hands | the gyroscope | `SWING`, `FALL` |

- **What is weakest:** a staff that topples out of its dock *while its switch is stuck closed* is dark only at 36° of lean, not at 14°. Two things have to fail for that.
- **Lower it in two seconds, not in one.** A quick swing from the ceiling to the wall passes 90° a second and ends in the dark.
- **Why the firmware and not the computer:** the computer may hang. This program has 36 named faults, and a random test of 400,000 steps did not get it to break one of its rules.
- **The switch fits a 16 mm hole** ([IDEC HE5B](https://www.mouser.in/en/new/idec/idec-he5b-enabling-switches/)), 1.2 m above the foot, under the fingers of the front hand. The norm for such switches is [IEC 60947-5-8](https://webstore.iec.ch/publication/59589). The shaft then has one more hole, and nobody has calculated that.

---

## 7. Eyes, ahead of the beam

- **It stays inside Class 2, by calculation.** Where a person can first reach the light, it has 28% of the limit. On the wall side it has 52%, and at the nearest distance that the rule assumes, 100 mm, 56%. Sweeping the staff at 120° a second adds 8% to that.
- **Swinging the staff paints faces.** With a wall mode the light goes where the program sends it. A flashlight goes where a hand points it, and that will be somebody's face. Class 2 counts on the blink.
- **The collar's cameras are blind here.** They see 10% to 13% of the picture. So one camera sits on the deck beside the window. From 12 cm on it sees all of it. It stands 59 mm beside the light, and that shifts a face mask by about 1 mm.
- **A distance sensor looks ahead too,** and the light stays off if anybody is nearer than 0.6 m. It covers the whole picture only from 1.5 m. Nearer than that, the picture's outermost sides are watched by the camera alone.
- **Without both of them there is no flashlight.** The program will not light it.

---

## 8. In the hands

The staff weighs 4.6 kg and balances 0.99 m above its foot. With one hand at the switch and one near the key, the front one carries 2.6 kg and the rear one 2.0 kg. One hand alone would have to hold 10 N·m, and no wrist does that. **So it is a flashlight for two hands, or for a rest:** a shoulder, a strap, the back of a chair.

Straight up at a ceiling it needs no hands. In its dock it is upright, and the 12° rule holds as ever.

---

## 9. Not known and not done

- **Nothing is built.** The motions of section 6 are made up. How a real hand trembles, walks and drops things has to be measured before the limits mean anything.
- **How stiff the switch is** and whether a hand can hold it for ten minutes: its data sheet does not say it plainly. Try one.
- **The camera ring's program does not send the switch's message yet,** and no board has a socket for it. The pins of the safety processor are not assigned either.
- **The staff's own program does not know the second mode.** Masks, pictures and the moving small picture are still for the walls. The picture should also be dark while the mirror swings over.
- **One board for both motor drivers** is only a block in the drawing.
- **The rubber wheel can slip.** The ring needs an angle sensor of its own, and a magnet for its place at the front. Neither is drawn. Without them nobody may call the mirror parked.
- **How long the flat cable lasts,** rolling to and fro, nobody has tested.
- **What the puck does to the stiffness** is not in the numbers.
- **The deck camera and the distance sensor stand 22 mm proud,** with nothing round them. A knock at the ceiling hits them first.
