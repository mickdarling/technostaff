# A crown that stands still, with fins and one turning mirror

> "Do **not** rotate the entire outer head assembly. Only the internal steering mirror(s) rotate inside the open optical zone." "Replace solid/half-closed housing walls with thin **radially oriented structural fins**." "A clean, easy-to-access **top mounting deck/platform** above the optical zone capable of carrying **cameras and/or sensors**." (Mick, 2026-12-30, [issue #63](https://github.com/mickdarling/technostaff/issues/63))

**It works, and four fins are the right number.** The projector is bolted into the neck and shines straight up. One mirror on two axes hangs from a fixed deck and throws the picture out between the fins. The deck, its cameras and every cable to them stand still.

- **Fins cost little light but cast a hard bar.** Four fins of 2 mm steel take 4.2% on average. The laser starts from a point, so a fin does not blur away as it does in a telescope: it leaves a black bar 7 to 12 cm wide on a wall 3 m off.
- **Four fins suit a room with four walls.** Set toward the corners of the room, they leave the middle of every wall clear. With three, one wall is always spoiled.
- **No spot is always dark.** Turn the mirror a few degrees and the bar moves away from the spot.
- **The real price is the picture's shape.** With the projector still, the picture rolls over as the mirror turns. In front and behind, the widest upright picture is 39°, as today. On the side walls it is 23°: 1.2 m wide at 3 m and not 2.1 m. Turning the staff a quarter in its dock swaps the walls.
- **The deck is steady enough for cameras.** With 300 g of sensors on it, its slowest shake is at about 28 Hz, with the give of the plastic ears counted. The staff itself rings at about 8 Hz.
- **It costs no weight, and $42.** The new head weighs 1,240 g and today's 1,287 g, for $562 against $520. Only 161 g turn, not 949 g.

**What I would do.** Build it as you described. Keep the projector on a round flange, so that a small motor can turn it later. That would give back the wide picture everywhere, and the crown would still stand still ([section 3](#3-the-picture-rolls)).

> **Status:** ten parts drawn, checked for collisions and traced with light on a computer. The wiring, one new circuit board and the lid's switches are designed as well. Nothing is built ([section 9](#9-build-it)).

[![The crown from above at a wall and toward a corner, the light the fins take, and the widest upright picture](figures/open_crown.svg)](figures/open_crown.svg)

Every calculated number comes from [`sim/open_crown.py`](../sim/open_crown.py):

```
python3 -m sim crown --tables    # about 10 s; the figure, open_crown.json and the tables below
```

[`cad/open_crown.py`](../cad/open_crown.py) then sends the same light through the real parts. The two agree.

---

## 1. How many fins

| Fins | Light lost, average | Worst direction | Directions without any shadow | Walls clear at their middle |
|---|---|---|---|---|
| 3 | 3.1% | 7% | 36% | 3 of 4 |
| **4** | 4.2% | 7% | 18% | 4 of 4 |
| 5 | 5.2% | 11% | 2% | 0 of 4 |
| 6 | 6.3% | 15% | 0% | 0 of 4 |

- **Point the fins at the corners of the room.** Turned an eighth of a turn, the same four fins spoil all four walls.
- **At a wall there is a little room to move:** 3.75° each way in front and behind, 13° on the side walls, where the picture stands on end. The walls stay clear from 20° down to 20° up.
- **If you use only one wall, take three fins.** Then there are almost 16° to spare each way.

**Lighting a spot behind a fin.** The light seems to start 60 mm behind the axis, and that point moves when the mirror turns. So a fin hides a spot from one mirror angle and not from the next:

| The spot you want to light is | Turn the mirror aside by | Clean picture round it, at least 3° to each side |
|---|---|---|
| straight behind a fin | 8.5° | 14° |
| 5° beside it | 2.5° | 17° |
| 10° beside it | 2.8° | 27° |
| 20° beside it | 13.2° | 36° |

| Straight at a wall | Turned to a corner, the worst direction |
|---|---|
| [![A whole picture on the wall](../cad/renders/open_crown_wall.png)](../cad/renders/open_crown_wall.png) | [![A smaller picture across the corner, with a black bar down the middle](../cad/renders/open_crown_corner.png)](../cad/renders/open_crown_corner.png) |

Both are drawn in Blender, with the real parts throwing the shadows: `python3 cad/render_crown_room.py`. The room is 6 m square, the staff stands in its middle, and the bars then fall into its four corners. The brightness is chosen by eye. The real picture is dim and wants a dark room.

A picture that sweeps round the room will show each bar as it passes.

**The staff's program knows the fins.** It switches off what would hit one, so that the fin does not glow. Ask it for a spot behind a fin, and it turns the mirror aside until the spot has clean picture round it. In simulation it calibrates this crown as well as today's head, without the camera beside the projector. Try it: `python3 -m runtime --crown still run-mock`.

---

## 2. What a fin looks like

**Radial fins point at the axis, and the light does not come from there.** A fin straight ahead is seen edge-on. One further round shows some of its side:

| Edge of the fin | Fin straight ahead | Fin 10° beside the beam | Fin 20° beside the beam | Fin 30° beside the beam | Fin 40° beside the beam |
|---|---|---|---|---|---|
| plate | 1.3° | 1.8° | 2.4° | 3.0° | 3.6° |
| round | 1.3° | 1.7° | 2.2° | 2.7° | 3.3° |
| knife | 1.3° | 1.3° | 1.3° | 1.7° | 2.3° |

- **Chosen: flat steel, 2 × 15 mm, with rounded edges.** Any laser-cutting shop can make it. The cables lie flat on its faces under a matt black film, 2.8 mm over all.
- **A knife edge is the better second version.** Thick enough to be as stiff, 2.8 mm in the middle, it loses 3.4% and not 4.2%. It has to be milled, and a flat cable does not lie on it.
- **A wider crown helps as well.** At 160 mm across the loss is 3.8%, at 180 mm 3.2%. The drawn one is 150 mm: 10 mm more than today's head, because the mirror's yoke has to turn inside the fins.

| Four fins of | Light lost | Deck twists at, Hz | Deck sways at, Hz | A fin gives under 50 N, mm | Of its yield point | All fins, g |
|---|---|---|---|---|---|---|
| 1.5 mm stainless steel 304 | 3.8% | 29 | 126 | 1.1 | 81% | 106 |
| **2 mm stainless steel 304** | 4.2% | 45 | 145 | 0.5 | 47% | 141 |
| 3 mm stainless steel 304 | 5.0% | 82 | 175 | 0.2 | 21% | 208 |
| 2 mm aluminium 6061-T6 | 4.2% | 27 | 86 | 1.4 | 36% | 47 |
| 3 mm aluminium 6061-T6 | 5.0% | 49 | 105 | 0.4 | 17% | 70 |
| 4 mm aluminium 6061-T6 | 5.8% | 74 | 120 | 0.2 | 10% | 92 |

- **Radial fins are weakest when the deck twists,** because all of them then bend the thin way. Steel is worth its 94 g for that.
- **Cables on the faces, not in grooves.** Grooves for them, 0.5 mm deep, would take more than half the stiffness out of a 3 mm fin.
- **The shop's sheet will do.** [SendCutSend](https://sendcutsend.com/stainless-steel) has no 2.0 mm. Its nearest is .074 in, 1.88 mm: that loses 4.1%, twists at 41 Hz and bends for good at about 95 N. Order that one.
- **Do not lift the staff by the crown.** A fin starts to bend for good at about 108 N on its middle, a firm grab.
- **It will not survive a fall.** The head lands at 6.7 m/s with about 170 times the energy the fins can spring back from. They would bend, the mirror would break, and the fins are cheap to replace.

**The ears are nylon, and they give.** The table above takes both ends of a fin as rigid. [`cad/crown_grip.py`](../cad/crown_grip.py) cuts neck and hub into 290,000 small cubes, works out how much each end of a fin can move, and puts fins and deck on top:

| Neck and hub | Deck twists at, Hz | Deck sways at, Hz |
|---|---|---|
| Rigid, as in the table above | 45 | 144 |
| Nylon, fins of 2 mm | 33 | 28 |
| Nylon, as ordered, fins of 1.88 mm | 31 | 28 |
| Neck and hub of aluminium | 44 | 88 |

- **Order nylon.** The slowest shake falls to 28 Hz, and it is a sway, for the neck's wall gives where the ears pull on it. That is still over three times the 7.6 Hz of the staff itself. Leaning the staff by 12° tips the mirror by 0.1 mrad: under a millimetre on a wall 3 m away.
- **If pictures from the deck shake all the same,** aluminium for the neck alone gives 35 Hz, for the hub alone 34, for both 44.
- **Taken, not known:** nylon as stiff as 1.7 GPa, an estimate for sintered PA12. It softens when warm and creeps under a steady load. The fins are held at their screws only, the deck itself is rigid, and 300 g stand on it.
- To try it: `python3 -m cad.crown_grip`, a few minutes, with numpy.

---

## 3. The picture rolls

A projector that stands still sees the mirror turn above it. The picture comes out turned by the same angle: upright in front, on its side at the side walls. The program can draw everything upright, but only inside the turned frame.

| Mirror turned by | 0° | 15° | 30° | 45° | 60° | 90° |
|---|---|---|---|---|---|---|
| Widest upright 16:9 picture | 39° | 29° | 23° | 21° | 20° | 23° |

Three ways to live with it:

1. **As you asked, mirror only.** Front and back get the wide picture. A quarter turn of the staff in its dock gives it to the side walls. The fins are the same after a quarter turn, so nothing else changes.
2. **Later: the projector turns too, inside the still crown.** A frame looks the same after half a turn, so it never needs more than 90° each way. A cable can twist that far; no slip ring. The picture is then 39° wide everywhere.
3. **Three small mirrors that turn the picture back** do not fit. They could take a picture that widens by 0.60 mm for each mm of path. This one widens by 0.82.

A still projector also needs a larger mirror and loses more at steep angles, because its corners swing round:

|  | −50° | −40° | −30° | −20° | −10° | 0° | 10° | 20° | 30° | 40° | At least 90% |
|---|---|---|---|---|---|---|---|---|---|---|---|
| Mirror only | 59% | 75% | 89% | 97% | 100% | 100% | 99% | 96% | 91% | 74% | −28° to +30° |
| Projector turns too | 65% | 85% | 100% | 100% | 100% | 100% | 100% | 100% | 99% | 87% | −37° to +38° |

Today's head keeps 90% from −40° to +36°. These figures leave out the fins and average over the roll. Below −28° the rim of the neck gets in the way. It is 84 mm wide, so that the camera beside the projector still fits.

---

## 4. The mirror

- **80 × 60 × 3 mm, corners cut by 14 mm.** With square corners its tray would hit the fins. No shop has it in stock. [First Surface Mirror](https://www.firstsurfacemirror.com/glass-first-surface-mirror/) cuts 3 mm glass to size within 1.6 mm. Ask whether they cut corners, and how flat the glass is.
- **It hangs from the hub under the deck.** The motor that turns it sits in the hub, the one that tilts it on the yoke. Nothing stands between projector and mirror.
- **A thin bearing round the motor takes the knocks,** the same size as one that today's head uses. If the motor's screws let go, it still holds the mirror.
- **That bearing must be a ZZ, with metal shields.** The parts list had a 2RS, with rubber seals. By [SKF's sum](https://cdn.skfmediahub.skf.com/api/public/0901d1968065e9e7) those drag with at least 122 mN·m, and the motor has about 50 to give: the mirror might never have turned. Corrected in every list. The shielded one costs the same.
- **The yoke passes the fins with 2.2 mm to spare.** A bent fin will touch it. Turn the mirror by hand after every knock.
- **The mirror is not balanced about the staff's axis.** Upright, that does not matter. With the staff leaning 30° it asks 12 mN·m of the motor, about a fifth of what it can give.
- **Only the tilt motor's eight wires have to turn.** They hang loose in the hollow shaft of the pan motor, 3.4 mm thick in a hole of [8.6 mm](https://shop.iflight.com/gimbal-motors-cat44/ipower-motor-gm3506-brushless-gimbal-motor-w-as5048a-encoder-pro1155), and twist by 175° each way. That takes up 0.3 mm of their length. Today three ribbons turn, with HDMI and the laser's supply in them.
- **It turns most of a circle, and then it stops.** A lug on the yoke meets one under the hub after 175° to either side. Without them, anybody turning the mirror by hand could wind those wires up until they tear, and the motor's angle sensor, which starts again after every turn, would not know. The program itself stops 2° earlier.
- **The stop is behind the rear right fin,** where a picture is spoilt anyway. Every spot in the room can still be lit. Close to that one fin, a spot has 3° of clean picture beside it instead of 5°. From one side of the stop to the other the mirror goes the long way round, close to 4 seconds.
- **Look into the motor when it arrives.** Its page does not say whether the angle sensor's case leaves that hole open. If not, the wires need a flat spiral in the hub.

---

## 5. What goes up the fins

**One flat cable, on one fin.** The first plan had four. The laser's supply and the video now end in the closed neck, because the projector stands there. So nothing on a fin can light the laser, whatever happens to the cable.

| Flat cable | Carries | Ways | Wide, mm | Length sold, mm |
|---|---|---|---|---|
| Ribbon W | battery voltage for both motors and their serial lines, a USB camera, a serial port for a sensor | 20 | 10.5 | 800 |
| Camera cable, if wanted | one more camera, straight to the four-camera board in the collar | 22 | 11.5 | 500 |

- **They fit:** at most 11.5 mm on a flat face of 13 mm. Each comes out of the neck through a slit, lies on one face of its fin, and goes up through a slot in the hub.
- **Ribbon W is one that today's head needs too.** It runs from the camera collar up a front fin to a small board in the hub. The way is 405 mm in straight lines. The rest is folded in the neck.
- **The camera beside the projector moves up to the deck.** It is a USB camera, and its wires are in ribbon W. It then watches the picture on every wall.
- **More cameras: one each for one in the collar.** The computer takes four, through one board. A camera that looks back needs 448 mm of its [500 mm cable](https://www.waveshare.com/Pi5-Camera-Cable.htm). One that looks forward needs 474 mm, which is too tight to promise: give the USB camera the front.
- **Both motors starting at once draw 2 A,** all that their four ways [may carry](https://uk.rs-online.com/web/p/ribbon-cable/2193379). On average they take a tenth of that. Camera and sensor together may take 0.5 A.
- **Motor drivers lie in the hub,** so no motor wire goes up a fin.
- **Not known:** how wide a camera cable is between its ends (more than 12 mm, and it does not pass the hub), how thick it is, taken as 0.3 mm, and whether camera pictures survive the way down to the computer. All three can be tried on a table, for $3.

**Every wire is in [`crown_harness.csv`](../hardware/electrical/crown_harness.csv).** The shaft's harness is the same for both heads, so make it as the [cut list](../hardware/electrical/harness_cutlist.csv) says and choose later.

---

## 6. The deck

A flat round plate, 150 mm across, 0.11 m above the mirror's axis. It is the lid of the hub: four screws from above, and it is off. On top: eight pairs of M3 holes, four cable slots, and a 1/4-20 thread in the middle, as on any tripod.

- **It may carry 300 g.** The stiffness above includes that.
- **Its cameras see the whole room without a fin in the way,** because they stand above the fins.
- **Ready to plug in:** one USB camera and one serial port with 5 V, both on the board under the deck. A second [ring processor](../firmware/ring_node/README.md) with a motion sensor could use that port.
- **Good first use: two or four wide cameras.** They stand 359 mm above the ones in the collar, not 230 mm as mirror and collar do now. That cuts the depth error at 3 m from 18 mm to 11 mm for a single point. Two posts for them are drawn.
- **Keep the weight down.** Everything on the deck is at the top of the staff, 1.76 m up.

---

## 7. An open crown and safety

- **The bare laser stays closed in.** The filter becomes the window of a sealed lid over the projector. Only filtered light, inside Class 2 by calculation, enters the open part.
- **The cover switches move to that lid.** Today they watch the shell round the head, which will be gone. Whoever opens the lid must find the laser off.
- **They were drawn wrong, and that is corrected.** A magnet that stands upright over the middle of a reed switch [hardly works it](https://www.kjmagnetics.com/blog/reed-switches-and-hall-effect-sensors): the staff would never have armed. Now the magnet lies along them, 5 mm above.
- **They let go in time, by calculation.** The laser is off when the lid has risen 5.2 mm. The lid's skirt leaves the neck at 7 mm. The magnet's pull on real switches is uncertain by about half ([`cover_switch.py`](../hardware/electrical/cover_switch.py)), so try both before the glue: closed with the lid down, open at 6 mm. They can sit anywhere from 3 to 7 mm below the magnet.
- **Nobody can get an eye closer than the rule assumes.** At the fins, light has travelled 135 mm from the scanner. The rule starts at 100 mm.
- **Fingers can get in.** They meet filtered light and a light mirror that turns slowly. The mirror's edge needs a rim.
- **Dust is the daily nuisance.** The filter now looks up, 8 mm from the scanner, where a hair can cover a pixel. Wipe it, and put a cap over the crown when the staff is not in use.
- **No camera beside the projector.** It would stand still as well, so its view through the mirror swings round the picture as the mirror turns. It sees 56% of the picture in front, 30% on one side wall and 66% on the other. Today it sees 77%. Its window is also the one opening in the lid without a filter. On the deck it watches the picture better. The lid and the shelf are still drawn for it: close that window with a black disc.

---

## 8. The parts

[![The open crown taken apart on the left, and throwing a picture on the right](../cad/renders/open_crown.png)](../cad/renders/open_crown.png)

Blender draws this from the parts themselves, with the light where the model says it goes: `python3 cad/render_crown.py`.

Ten new parts and a small circuit board take the place of eleven. Projector, filter, both motors, one of the two thin bearings and every sensor in the collar stay as they are.

<!-- table: crown -->
| Head | Above the camera ring, g | Staff, kg | CG, m | Wrist torque at 30°, N·m | Swing inertia, kg·m² | Parts, $ |
| ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| Head that turns, as today | 1,287 | 4.36 | 0.95 | 6 | 1.46 | 5,535 |
| **Open crown**, nothing on its deck | 1,240 | 4.31 | 0.96 | 5 | 1.53 | 5,577 |
<!-- end -->

<!-- table: crown parts -->
| Item | Qty | Source | $ each | g each | Size, mm | Notes |
| --- | ---: | --- | ---: | ---: | --- | --- |
| Neck | 1 | [JLC3DP](https://jlc3dp.com/) | 56.00 ᵉ | 194.7 | 84 x 84 x 158 | The projector stands inside; the fins are screwed to its ears |
| Lid with the filter's seat | 1 | Printed at home | 0.00 ᵉ | 32.2 | 84 x 84 x 22 | Black ASA from the filament already on the list. Must not leak light |
| Projector cradle on a round flange | 1 | Machine shop, by quote | 150.00 ᵉ | 94.4 | 75.4 x 75.4 x 59 | Also the projector's heat path |
| Shelf for the beam camera | 1 | [JLC3DP](https://jlc3dp.com/) | 3.00 ᵉ | 4.4 | 25.6 x 28.5 x 43.4 | Leave it out with the camera |
| Fin, 2 mm stainless | 4 | SendCutSend | 9.00 ᵉ | 59.4 | 31.5 x 222.5 x 2 | Laser cut, 1.88 mm at this shop. Round the long edges and countersink two holes at home. Order six: they bend first |
| Hub, a shallow drum | 1 | [JLC3DP](https://jlc3dp.com/) | 38.00 ᵉ | 100.6 | 150 x 150 x 45.5 | Holds pan motor, thin bearing and both motor drivers |
| Sensor deck | 1 | Machine shop, by quote | 70.00 ᵉ | 142.6 | 150 x 150 x 8 | Turned from 6061 plate, drilled, tapped, anodised |
| Camera post for the deck | 2 | [JLC3DP](https://jlc3dp.com/) | 3.00 ᵉ | 2.8 | 30 x 32 x 11.4 | For a 25 mm board camera |
| Yoke | 1 | [JLC3DP](https://jlc3dp.com/) | 12.00 ᵉ | 35.5 | 48 x 98.7 x 90 | One piece: both arms and the seat of the thin bearing |
| Mirror tray | 1 | [JLC3DP](https://jlc3dp.com/) | 8.00 ᵉ | 21.1 | 33 x 72.9 x 83.1 |  |
| First-surface mirror, 80 x 60 x 3, corners cut 14 x 45 deg | 1 | [First Surface Mirror](https://www.firstsurfacemirror.com/glass-first-surface-mirror/) | 45.00 ᵉ | 33.2 | 80 x 60 x 3 | Cut within 1.6 mm. Ask whether they cut corners, and how flat 3 mm glass is. Seam the edges |
| Board in the hub, 38 x 26 mm | 1 | [JLCPCB](https://jlcpcb.com/) | 70.00 ᵉ | 5 | 38 x 26 x 6 | Joins ribbon W to both motor drivers, a USB camera and a serial port. [Files](../hardware/electrical/pcb_spec.md#the-crown-boards-files) |
| 6 ft HDMI cable, short ribbon, one camera cable | 1 | several | 15.89 ᵉ | 24 | several | The ribbon up the fin is one of today's. The camera cable is only for a second camera on the deck |
| Matt black film, cover glass, pins, a magnet and four packs of screws | 1 | several | 52.00 ᵉ | 21.25 | — |  |
| **Total** |  |  | **562** | **952** |  |  |
<!-- end -->

ᵉ marks an estimate. Cameras for the deck are not in these figures. The drawings are in [DRAWINGS.md, group j](DRAWINGS.md#j-open-crown-an-option).

The screws, in the order they go in. A model of a screwdriver reaches every one:

<!-- table: crown fasteners -->
| Step | Joint | Screw | Qty | Into |
|---:|---|---|---:|---|
| 1 | Crown neck and camera core to the camera ring | M3 × 16 countersunk | 4 | heat-set insert |
| 2 | Clamp bars over the projector | M2.5 × 10 pan head | 4 | tapped 6061 |
| 3 | Camera shelf to the cradle | M3 × 8 socket head, washer | 2 | tapped 6061 |
| 4 | Head board's brackets to the cradle, from below | M3 × 6 pan head | 2 | tapped 6061 |
| 5 | Cradle to the neck's ledge | M3 × 10 countersunk | 4 | heat-set insert |
| 6 | Lid to the neck | M2.5 × 8 self-tapping, countersunk | 4 | plastic |
| 7 | Fins to the neck, through both ears | M3 × 16 pan head | 8 | heat-set insert |
| 8 | Fins to the tall ears, under the cable | M3 × 8 countersunk | 4 | heat-set insert |
| 9 | Pan motor to the hub | M3 × 8 pan head | 4 | motor |
| 10 | Crown board to the hub's two posts | M2 × 6 self-tapping | 2 | plastic |
| 11 | Yoke to the pan motor's rotor | M2.5 × 8 socket head | 4 | motor |
| 12 | Tilt motor to the yoke | M3 × 6 pan head | 4 | motor |
| 13 | Fins to the hub, through its wall | M3 × 8 countersunk | 4 | heat-set insert |
| 14 | Deck to the hub | M3 × 8 countersunk | 4 | heat-set insert |
| 15 | Camera posts to the deck | M3 × 6 pan head, washer | 4 | tapped 6061 |
<!-- end -->

- **Nothing collides:** every pair of parts was tried, with the mirror at five tilts and six turns.
- **The cameras in the collar see as much as today.** The feet of the fins slope upward, out of their view.
- **The plastic ears give a little.** [Section 2](#2-what-a-fin-looks-like) has the sums. Not checked: how strong they are, and what warmth and time do to them.

---

## 9. Build it

**The order sheets are ready:** [what to buy, and what to leave out](../procurement/orders/crown/README.md). Buy one head, not both. The metal and the prints have [their](../manufacturing/crown_cnc_schedule.csv) [schedules](../manufacturing/crown_print_schedule.csv), and the fins a [file for the laser cutter](../cad/dxf/crown_fin.dxf).

**You can decide late.** The bench rig of wave 1 is the same for both: it tests the projector, its filter, the motors and the laser cut-off, and all of them stay. Only one $28 cable of it is for today's head. The shaft and everything in it are the same too. Of its 50 cables, 13 differ, all above the camera collar.

Build the staff by the [manual](BUILD_AND_COMMISSIONING_MANUAL.md), and in place of its head this one:

1. **Before the nylon is ordered:** measure the bolt circles of both motors. Look into the pan motor. Its hole has to be open from end to end, 5 mm or more.
2. **Lid switches, on the table.** Hold both to the wall of the neck, 5 mm below the magnet. Lid down: both closed. Lid raised on 6 mm spacers: both open. If not, slide them up or down between 3 and 7 mm. Only then glue switches and magnet.
3. **Cradle.** Projector, clamp bars and video board as in today's head. The head board hangs below the flange on its two brackets. Three of its sockets stay empty: J4, J5 and J20. Feed the small plug of the video cable down through the cradle.
4. **Neck.** Ribbon S, violet ends, from the ring board up to the head board. Lay the spare 0.7 m of video cable in the neck, as four turns 60 mm across. Then neck, cradle and lid. The lid's wires have a loop of 120 mm, so that it can lie beside the neck.
5. **Fins.** Ribbon W, yellow ends, comes out of the slit at the front left and lies flat on that fin. Black film over both faces of all four.
6. **Hub, on the table.** Pan motor, thin bearing, both drivers and the crown board. Then the yoke with the tilt motor. Turn the yoke half way between its two stops: the mirror then faces the front left fin. Now its eight wires go up through the pan motor, tied above and below it with 5 mm to spare.
7. **Join.** Hub on the fins, ribbon W into the crown board, then mirror and deck.

Then try these, together with the manual's own tests:

| Step | Try | Pass mark |
|---|---|---|
| C1 | Turn the mirror by hand from stop to stop, ten times. Look at the wires in the motor and at the gap to each fin | It stops on both sides of the rear right fin. Nothing catches, and 2 mm of air at every fin |
| C2 | Armed, with a resistor in the projector's place: lift the lid slowly, with a ruler beside it | Off before the lid has risen 7 mm |
| C3 | Pull ribbon W while armed | The motors stop. The supply on the resistor does not change |
| C4 | Dark room, a bright lamp in the neck, lid on | Light comes out of the filter, and nowhere else |
| C5 | Both motors at full speed for ten minutes | Ribbon W is no more than hand-warm |

**The crown board can be made.** Its [files](../hardware/electrical/pcb_spec.md#the-crown-boards-files) agree with the wiring, by a program that reads them back. Have somebody look at them before you order.

[![Crown board, front and back](../hardware/pcb/crown/crown.svg)](../hardware/pcb/crown/crown.svg)

**Not done yet:** the head board has no copper drawn. The [board specification](../hardware/electrical/pcb_spec.md) says what it needs.
