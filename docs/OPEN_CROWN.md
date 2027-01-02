# A crown that stands still, with fins and one turning mirror

> **G1 v1.0 · Four-fin open crown**
> [Current G1 v1.3 drawing and version guide](THREE_FIN.md) · Measurements and conclusions below apply to the configuration shown here.

> "Do **not** rotate the entire outer head assembly. Only the internal steering mirror(s) rotate inside the open optical zone." "Replace solid/half-closed housing walls with thin **radially oriented structural fins**." "A clean, easy-to-access **top mounting deck/platform** above the optical zone capable of carrying **cameras and/or sensors**." (Mick, 2026-12-30, [issue #63](https://github.com/mickdarling/technostaff/issues/63))

> **This is the head to build,** from the first staff on. Mick chose it on 2027-01-01: "The Technostaff is meant to be sculptural and artistic, not an industrial enclosure." The closed head, where projector, mirror and shroud turn together, stays in the project for comparison only.

**It works, and four fins are the right number.** The projector is bolted into the neck and shines straight up. One mirror on two axes hangs from a fixed deck and throws the picture out between the fins. The deck, its cameras and every cable to them stand still.

- **Thin fins cost little light, but each casts a bar.** They take 2.4% of it, and 2.9% counting the cable's corner. The laser starts from a point, so a fin does not blur away as it does in a telescope: it leaves a dark bar 5 to 8 cm wide on a wall 3 m off. As first drawn it was 7 to 17 cm. [Section 2](#2-what-a-fin-looks-like) says what made it so wide.
- **Four fins suit a room with four walls.** Set toward the corners of the room, they leave the middle of every wall clear. With three, one wall is always spoiled.
- **No spot is always dark.** Turn the mirror a few degrees and the bar moves away from the spot.
- **The real price is the picture's shape.** With the projector still, the picture rolls over as the mirror turns. In front and behind, the widest upright picture is 39°, as with the closed head. On the side walls it is 23°: 1.2 m wide at 3 m and not 2.1 m. Turning the staff a quarter in its dock swaps the walls.
- **The deck is steady enough for cameras.** With 300 g of sensors on it, its slowest shake is at about 29 Hz, with the give of neck and hub counted. The staff itself rings at about 8 Hz.
- **It is heavier and dearer, because its neck has to cool the projector.** The new head weighs 1,532 g and the closed one 1,287 g, for $793 against $552. Only 161 g turn, not 949 g.
- **The neck is aluminium with ribs, and the ribs run up into the posts.** In a closed plastic neck the projector would stand in air of about 55 °C, and its maker allows 35 °C. With the ribs it is 36 °C in a room at 22 °C.
- **A quiet fan in the neck does the rest.** It brings that air to 28 °C, and the picture keeps all its light in any room up to 27 °C. The air goes in and out through two bent vents that let almost no light out ([the fan](UNIFIED_FIN_CROWN_THERMAL.md#the-fan)).

**What I would do.** Build it as you described. Keep the projector on a round flange, so that a small motor can turn it later. That would give back the wide picture everywhere, and the crown would still stand still ([section 3](#3-the-picture-rolls)).

> **Status:** thirteen parts drawn, checked for collisions and traced with light on a computer. The wiring, one new circuit board and the lid's switches are designed as well. Nothing is built ([section 9](#9-build-it)).

[![The crown from above at a wall and toward a corner, the light the fins take, and the widest upright picture](figures/open_crown.svg)](figures/open_crown.svg)

*G1 v1.0 · Four-post geometry*

Every calculated number comes from [`sim/open_crown.py`](../sim/open_crown.py):

```
python3 -m sim crown --tables    # about 10 s; the figure, open_crown.json and the tables below
```

[`cad/open_crown.py`](../cad/open_crown.py) then sends the same light through the real parts. The two agree.

---

## 1. How many fins

| Fins | Light lost, average | Worst direction | Directions without any shadow | Walls clear at their middle |
|---|---|---|---|---|
| 3 | 2.3% | 7% | 40% | 3 of 4 |
| **4** | 2.9% | 7% | 21% | 4 of 4 |
| 5 | 3.5% | 10% | 5% | 0 of 4 |
| 6 | 4.1% | 12% | 0% | 0 of 4 |

- **Point the fins at the corners of the room.** Turned an eighth of a turn, the same four fins spoil all four walls.
- **At a wall there is a little room to move:** 5.75° each way in front and behind, 14° on the side walls, where the picture stands on end. The walls stay clear from 20° down to 20° up.
- **If you use only one wall, take three fins.** Then there are 19° to spare each way.

**Lighting a spot behind a fin.** The light seems to start 60 mm behind the axis, and that point moves when the mirror turns. So a fin hides a spot from one mirror angle and not from the next:

| The spot you want to light is | Turn the mirror aside by | Clean picture round it, at least 3° to each side |
|---|---|---|
| straight behind a fin | 8.2° | 14° |
| 5° beside it | 2.0° | 18° |
| 10° beside it | 4.2° | 29° |
| 20° beside it | 16.5° | 39° |

| Straight at a wall | Turned to a corner, the worst direction |
|---|---|
| [![A whole picture on the wall](../cad/renders/open_crown_wall.png)](../cad/renders/open_crown_wall.png) | [![A smaller picture across the corner, with a black bar down the middle](../cad/renders/open_crown_corner.png)](../cad/renders/open_crown_corner.png) |

Both are drawn in Blender, with the real parts throwing the shadows: `python3 cad/render_crown_room.py`. The room is 6 m square, the staff stands in its middle, and the bars then fall into its four corners. The brightness is chosen by eye. The real picture is dim and wants a dark room. The bars are as wide as they will be, for the parts themselves cast them. Their edges are drawn too hard: Blender's lamp is a point.

A picture that sweeps round the room will show each bar as it passes.

**The staff's program knows the fins.** It switches off what would hit one, so that the fin does not glow. It knows how deep each fin is at every height. Ask it for a spot behind a fin, and it turns the mirror aside until the spot has clean picture round it. In simulation it calibrates this crown as well as today's head, without the camera beside the projector. Try it: `python3 -m runtime --crown still run-mock`.

---

## 2. What a fin looks like

> "The shadow it's casting with the radial fins looks really thick compared to what it should be." "They just need to be stiff." (Mick, 2026-12-31, [issue #84](https://github.com/mickdarling/technostaff/issues/84))

**You were right: it was not the metal.** The light seems to start 60 mm behind the axis, and a radial fin points at the axis. So only a fin straight ahead is seen edge-on. One at the picture's edge shows its side, and that made most of the bar:

| What makes it wide | As first drawn | Now |
|---|---|---|
| 2 mm of steel | 1.0° | 0.9° |
| What covers it | 0.3° | 0.0° |
| Its depth, seen a little from the side | 2.0° | 0.6° |
| **The bar** | **3.3°, 17 cm** | **1.5°, 8 cm** |

Both for a fin 40° beside the beam, where the bar is widest, and a wall 3 m off.

- **Deep and thin was the wrong way round.** Stiffening a fin by making it deeper makes its shadow wider, wherever it does not stand straight ahead.
- **So the fins are hollow now.** A post held at both ends bends most at its ends and not at all near its middle, and the middle is where the light goes past. There only 6 mm of the 15 are left. The deck twists at 38 Hz instead of 45.
- **One fin keeps its full depth, for the cables.** It stands at the rear right, behind the mirror's stop, where the picture never faces straight. The other three carry nothing but paint.
- **A wall 3 m away shows each millimetre of fin as 24 mm.** That is the limit: at 2.2 mm with its paint, a fin straight ahead leaves 5 cm.
- **The edges are soft.** The beam itself is 0.8 mm wide there, so the bar's edges fade over 0.35°, 2 cm on that wall. A fin as thin as the beam would leave no black at all, but 0.8 mm of steel would wobble.

| Three fins that are | Thick, mm | Bar, fin straight ahead | Bar, fin 40° beside | Light lost | Deck twists at, Hz | Deck sways at, Hz | Bends for good at, N |
|---|---|---|---|---|---|---|---|
| 15 mm deep all the way, as first drawn | 2.0 | 1.3° | 3.3° | 4.2% | 45 | 145 | 111 |
| hollow, 10 mm left | 2.0 | 1.0° | 2.2° | 2.9% | 42 | 112 | 79 |
| hollow, 8 mm left | 2.0 | 1.0° | 1.8° | 2.7% | 40 | 97 | 65 |
| **hollow, 6 mm left** | 2.0 | 1.0° | 1.5° | 2.4% | 38 | 80 | 51 |
| hollow, 4 mm left | 2.0 | 1.0° | 1.2° | 2.2% | 36 | 61 | 36 |
| knife edges, 15 mm deep | 2.4 | 1.2° | 2.3° | 2.7% | 38 | 84 | 43 |
| knife edges, 6 mm left | 2.8 | 1.3° | 1.3° | 2.7% | 38 | 52 | 29 |
| 6 mm deep all the way | 2.3 | 1.1° | 1.6° | 2.6% | 38 | 40 | 53 |

- **Chosen: flat steel, 2 mm thick, hollowed to 6 mm, all edges rounded.** Any laser-cutting shop can make it, for the same price as a straight one. Matt black paint, two thin coats.
- **A knife edge would not be better.** To be as stiff it has to be 2.8 mm thick in the middle, and loses 2.7% where ours loses 2.4%. Straight ahead only the thickness counts. It would also have to be milled.
- **A wider crown helps.** At 160 mm across the loss is 2.6%, at 180 mm 2.3%, counting the cable's corner. The drawn one is 150 mm: 10 mm more than the closed head, because the mirror's yoke has to turn inside the fins.

| All four of | Bar, fin straight ahead | Light lost | Deck twists at, Hz | Deck sways at, Hz | A hollow fin bends for good at, N | All fins, g |
|---|---|---|---|---|---|---|
| 1.5 mm stainless steel 304 | 0.8° | 2.0% | 25 | 70 | 30 | 74 |
| 1.88 mm stainless steel 304 | 0.9° | 2.3% | 35 | 77 | 45 | 92 |
| **2 mm stainless steel 304** | 1.0° | 2.4% | 38 | 80 | 51 | 97 |
| 2.5 mm stainless steel 304 | 1.2° | 2.8% | 53 | 89 | 77 | 120 |
| 2 mm aluminium 6061-T6 | 1.0° | 2.4% | 23 | 48 | 65 | 33 |
| 3 mm aluminium 6061-T6 | 1.4° | 3.2% | 41 | 58 | 137 | 48 |

- **The shop's sheet will do.** [SendCutSend](https://sendcutsend.com/materials/stainless-steel/) has no 2.0 mm. Its nearest is .074 in, 1.88 mm: that loses 2.3%, twists at 35 Hz and bends for good at about 45 N. Order that one. The next thinner, .060 in, makes the bar a fifth narrower, and then the deck twists at 25 Hz.
- **The cables' fin is 2.8 mm over all,** with cables and film. Cables lie on its face, not in grooves. Grooves for them, 0.5 mm deep, would take more than half the stiffness out of a 3 mm fin.
- **Do not lift the staff by the crown.** A hollow fin starts to bend for good at about 51 N on its middle. A straight one took 111 N. That is the price of the thin shadow: a firm grab bends it.
- **It will not survive a fall.** The head lands at 6.7 m/s with about 540 times the energy the fins can spring back from. They would bend, the mirror would break, and the fins are cheap to replace.
- **The fins do not cool anything,** and never did. For each degree of difference they take 8 mW down, and 12 as first drawn. The motors' heat leaves through the deck. What cools the projector are the ribs below them, which [end under the light](UNIFIED_FIN_CROWN_THERMAL.md#3-could-the-posts-be-fins).

**The hub is nylon, and it gives.** The table above takes both ends of a fin as rigid. [`cad/crown_grip.py`](../cad/crown_grip.py) cuts neck and hub into 120,000 small cubes, works out how much each end of a fin can move, and puts fins and deck on top:

| Neck and hub | Deck twists at, Hz | Deck sways at, Hz |
|---|---|---|
| Rigid, as in the table above | 38 | 80 |
| Aluminium neck, nylon hub, fins of 2 mm | 31 | 30 |
| The same, as ordered, fins of 1.88 mm | 29 | 30 |
| Both of aluminium | 38 | 59 |

- **A nylon hub will do.** The slowest shake falls to 29 Hz, and it is a twist. That is still nearly four times the 7.6 Hz of the staff itself. Leaning the staff by 12° tips the mirror by 0.01 mrad: less than a tenth of a millimetre on a wall 3 m away.
- **If pictures from the deck shake all the same,** aluminium for the hub too gives 38 Hz.
- **Taken, not known:** nylon as stiff as 1.7 GPa, an estimate for sintered PA12. It softens when warm and creeps under a steady load. The hub stays at about 30 °C. The fins are held at their screws only, the deck itself is rigid, and 300 g stand on it.
- To try it: `python3 -m cad.crown_grip`, with numpy. It takes seconds for new fins, and a few minutes once neck or hub have changed.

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

Today's head keeps 90% from −40° to +36°. These figures leave out the fins and average over the roll. Below −28° the rim of the neck gets in the way. It is 84 mm wide, so that the camera beside the projector still fits. So on the floor a picture begins about 1.2 m from the staff. [A second small mirror](NEAR_GROUND.md) would bring it to the staff's foot.

---

## 4. The mirror

- **80 × 60 × 3 mm, corners cut by 14 mm.** With square corners its tray would hit the fins. No shop has it in stock. [First Surface Mirror](https://www.firstsurfacemirror.com/glass-first-surface-mirror/) cuts 3 mm glass to size within 1.6 mm. Ask whether they cut corners, and how flat the glass is.
- **It hangs from the hub under the deck.** The motor that turns it sits in the hub, the one that tilts it on the yoke. Nothing stands between projector and mirror.
- **A thin bearing round the motor takes the knocks,** the same size as one in the closed head. If the motor's screws let go, it still holds the mirror.
- **That bearing must be a ZZ, with metal shields.** The parts list had a 2RS, with rubber seals. By [SKF's sum](https://cdn.skfmediahub.skf.com/api/public/0901d1968065e9e7) those drag with at least 122 mN·m, and the motor has about 50 to give: the mirror might never have turned. Corrected in every list. The shielded one costs the same.
- **The yoke passes the fins with 2.2 mm to spare.** A bent fin will touch it. Turn the mirror by hand after every knock.
- **The mirror is not balanced about the staff's axis.** Upright, that does not matter. With the staff leaning 30° it asks 12 mN·m of the motor, about a fifth of what it can give.
- **Only the tilt motor's eight wires have to turn.** They hang loose in the hollow shaft of the pan motor, 3.4 mm thick in a hole of [8.6 mm](https://shop.iflight.com/gimbal-motors-cat44/ipower-motor-gm3506-brushless-gimbal-motor-w-as5048a-encoder-pro1155), and twist by 175° each way. That takes up 0.3 mm of their length. Today three ribbons turn, with HDMI and the laser's supply in them.
- **It turns most of a circle, and then it stops.** A lug on the yoke meets one under the hub after 175° to either side. Without them, anybody turning the mirror by hand could wind those wires up until they tear, and the motor's angle sensor, which starts again after every turn, would not know. The program itself stops 2° earlier.
- **The stop is behind the rear right fin,** where a picture is spoilt anyway. Every spot in the room can still be lit. Close to that one fin, a spot has 3° of clean picture beside it instead of 5°. From one side of the stop to the other the mirror goes the long way round, close to 4 seconds.
- **Look into the motor when it arrives.** Its page does not say whether the angle sensor's case leaves that hole open. If not, the wires need a flat spiral in the hub.

---

## 5. What goes up the fins

**One flat cable, on the one fin that is not hollow.** The first plan had four. The laser's supply and the video now end in the closed neck, because the projector stands there. So nothing on a fin can light the laser, whatever happens to the cable.

| Flat cable | Carries | Ways | Wide, mm | Length sold, mm |
|---|---|---|---|---|
| Ribbon W | battery voltage for both motors and their serial lines, a USB camera, a serial port for a sensor | 20 | 10.5 | 800 |
| Camera cable, if wanted | one more camera, straight to the four-camera board in the collar | 22 | 11.5 | 500 |

- **They fit:** at most 11.5 mm on a flat face of 13 mm. They come out of the neck through a slit, lie on one face of the rear right fin, one over the other, and go up through a slot in the hub. Slit and slot leave 0.7 mm for both.
- **Ribbon W is one that the closed head needs too.** It runs from the camera collar up that fin to a small board in the hub. The way is 407 mm in straight lines. The rest is folded in the neck.
- **The camera beside the projector moves up to the deck.** It is a USB camera, and its wires are in ribbon W. It then watches the picture on every wall.
- **More cameras: one each for one in the collar.** The computer takes four, through one board. A camera that looks back needs 448 mm of its [500 mm cable](https://www.waveshare.com/Pi5-Camera-Cable.htm). One that looks forward needs 495 mm, which is too tight to promise: give the USB camera the front.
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
- **There is a second top, as a study.** It has a hole where this one has its pan motor, and its mirror can swing out of the beam. Then the staff shines [straight ahead, like a flashlight](AXIAL_FLASHLIGHT_MODE.md). A third one puts the mirror [on a cam, under a ring of mirrors](CAM_CROWN.md), and lights the floor at the staff's foot as well.

---

## 7. An open crown and safety

- **It may project while it charges.** Mick wants the full picture with the staff in its dock, and nothing in the wiring or the program forbids it.
- **No cover round the crown.** Switching the laser off electrically is the first line of defence. If a mechanical shutter is ever wanted, it goes inside the neck, between the projector and the filter ([issue #91](https://github.com/mickdarling/technostaff/issues/91)).
- **The bare laser stays closed in.** The filter becomes the window of a sealed lid over the projector. Only filtered light, inside Class 2 by calculation, enters the open part.
- **The cover switches are on that lid.** In the closed head they watch the shell round it. Whoever opens the lid must find the laser off.
- **They were drawn wrong, and that is corrected.** A magnet that stands upright over the middle of a reed switch [hardly works it](https://www.kjmagnetics.com/blog/reed-switches-and-hall-effect-sensors): the staff would never have armed. Now the magnet lies along them, 5 mm above.
- **They let go in time, by calculation.** The laser is off when the lid has risen 5.2 mm. The lid's skirt leaves the neck at 7 mm. The magnet's pull on real switches is uncertain by about half ([`cover_switch.py`](../hardware/electrical/cover_switch.py)), so try both before the glue: closed with the lid down, open at 6 mm. They can sit anywhere from 3 to 7 mm below the magnet.
- **Nobody can get an eye closer than the rule assumes.** At the fins, light has travelled 135 mm from the scanner. The rule starts at 100 mm.
- **Fingers can get in.** They meet filtered light and a light mirror that turns slowly. The mirror's edge needs a rim.
- **Dust is the daily nuisance.** The filter now looks up, 8 mm from the scanner, where a hair can cover a pixel. Wipe it, and put a cap over the crown when the staff is not in use.
- **No camera beside the projector.** It would stand still as well, so its view through the mirror swings round the picture as the mirror turns. It sees 56% of the picture in front, 30% on one side wall and 66% on the other. In the closed head it sees 77%. Its window is also the one opening in the lid without a filter. On the deck it watches the picture better. The lid and the shelf are still drawn for it: close that window with a black disc.

---

## 8. The parts

[![The open crown taken apart on the left, and throwing a picture on the right](../cad/renders/open_crown.png)](../cad/renders/open_crown.png)

*G1 v1.0 · Four-fin render*

Blender draws this from the parts themselves, with the light where the model says it goes: `python3 cad/render_crown.py`. They were drawn again on the night of 1 January, with the neck as it is now: metal, ribbed, with its vents and fan ([issue #93](https://github.com/mickdarling/technostaff/issues/93)).

Thirteen new parts, a fan and a small circuit board take the place of eleven. Projector, filter, both motors, one of the two thin bearings and every sensor in the collar stay as they are.

<!-- table: crown -->
| Head | Above the camera ring, g | Staff, kg | CG, m | Wrist torque at 30°, N·m | Swing inertia, kg·m² | Parts, $ |
| ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| **Open crown**, nothing on its deck | 1,532 | 4.60 | 0.99 | 5 | 1.55 | 5,776 |
| Closed head that turns | 1,287 | 4.36 | 0.95 | 6 | 1.46 | 5,534 |
<!-- end -->

<!-- table: crown parts -->
| Item | Qty | Source | $ each | g each | Size, mm | Notes |
| --- | ---: | --- | ---: | ---: | --- | --- |
| Neck | 1 | [JLC3DP](https://jlc3dp.com/) | 240.00 ᵉ | 504.8 | 150 x 150 x 158 | Aluminium 6061, printed in metal. The projector stands inside, sixteen places for ribs and two windows for air outside. The price is a guess: ask for a quote |
| Lid with the filter's seat | 1 | Printed at home | 0.00 ᵉ | 32.2 | 84 x 84 x 22 | Black ASA from the filament already on the list. Must not leak light |
| Projector cradle on a round flange | 1 | Machine shop, by quote | 150.00 ᵉ | 94.4 | 75.4 x 75.4 x 59 | Also the projector's heat path |
| Shelf for the beam camera | 1 | [JLC3DP](https://jlc3dp.com/) | 3.00 ᵉ | 3.4 | 25.6 x 28.5 x 43.4 | Leave it out with the camera |
| Vent that lets air through and no light | 2 | [JLC3DP](https://jlc3dp.com/) | 4.00 ᵉ | 7.4 | 40.4 x 31 x 12.2 | Two alike, in the neck's wall: one in front, one low at the back |
| Quiet 30 mm fan, 2.5 CFM, 10 dBA | 1 | [DigiKey](https://www.digikey.com/en/products/detail/sunon-fans/MF30100V3-1000U-A99/20195663) | 9.00 ᵉ | 7.8 | 30 x 30 x 10 | On the front vent: sends room air past the projector. The same type as in the shaft |
| Fin, 2 mm stainless, hollow where light passes | 3 | SendCutSend | 9.00 ᵉ | 45.4 | 31.5 x 222.5 x 2 | Laser cut, 1.88 mm at this shop. Round the long edges, countersink two holes and paint it black at home. Order five: they bend first |
| Fin for the cables, 2 mm stainless | 1 | SendCutSend | 9.00 ᵉ | 59.4 | 31.5 x 222.5 x 2 | The one behind the mirror's stop. Laser cut with the others, and one spare |
| Hub, a shallow drum | 1 | [JLC3DP](https://jlc3dp.com/) | 38.00 ᵉ | 100.6 | 150 x 150 x 45.5 | Holds pan motor, thin bearing and both motor drivers |
| Sensor deck | 1 | Machine shop, by quote | 70.00 ᵉ | 142.6 | 150 x 150 x 8 | Turned from 6061 plate, drilled, tapped, anodised |
| Camera post for the deck | 2 | [JLC3DP](https://jlc3dp.com/) | 3.00 ᵉ | 2.8 | 30 x 32 x 11.4 | For a 25 mm board camera |
| Yoke | 1 | [JLC3DP](https://jlc3dp.com/) | 12.00 ᵉ | 35.5 | 48 x 98.7 x 90 | One piece: both arms and the seat of the thin bearing |
| Mirror tray | 1 | [JLC3DP](https://jlc3dp.com/) | 8.00 ᵉ | 21.1 | 33 x 72.9 x 83.1 |  |
| First-surface mirror, 80 x 60 x 3, corners cut 14 x 45 deg | 1 | [First Surface Mirror](https://www.firstsurfacemirror.com/glass-first-surface-mirror/) | 45.00 ᵉ | 33.2 | 80 x 60 x 3 | Cut within 1.6 mm. Ask whether they cut corners, and how flat 3 mm glass is. Seam the edges |
| Board in the hub, 38 x 26 mm | 1 | [JLCPCB](https://jlcpcb.com/) | 70.00 ᵉ | 5 | 38 x 26 x 6 | Joins ribbon W to both motor drivers, a USB camera and a serial port. Files in hardware/pcb/crown |
| 6 ft HDMI cable, short ribbon, one camera cable | 1 | several | 15.89 ᵉ | 24 | several | The ribbon up the fin is one of today's. The camera cable is only for a second camera on the deck |
| Matt black film, foam, cover glass, pins, a magnet and five packs of screws | 1 | several | 73.00 ᵉ | 23.75 | — |  |
| **Total** |  |  | **784** | **1,244** |  |  |
<!-- end -->

ᵉ marks an estimate. Cameras for the deck are not in these figures. The drawings are in [DRAWINGS.md, group j](DRAWINGS.md#j-open-crown).

The screws, in the order they go in. A model of a screwdriver reaches every one:

<!-- table: crown fasteners -->
| Step | Joint | Screw | Qty | Into |
|---:|---|---|---:|---|
| 1 | Crown neck and camera core to the camera ring | M3 × 16 countersunk | 4 | heat-set insert |
| 2 | Fan to the front vent, blowing away from it | M2.5 × 16 self-tapping, pan head | 3 | plastic |
| 3 | Rear vent to the neck, from outside | M2.5 × 8 self-tapping, countersunk | 2 | plastic |
| 4 | Clamp bars over the projector | M2.5 × 10 pan head | 4 | tapped 6061 |
| 5 | Head board's brackets to the cradle, from below | M3 × 6 pan head | 2 | tapped 6061 |
| 6 | Cradle to the neck's ledge | M3 × 10 countersunk | 4 | tapped 6061 |
| 7 | Front vent and fan to the neck, from outside | M2.5 × 8 self-tapping, countersunk | 2 | plastic |
| 8 | Camera shelf to the cradle | M3 × 8 socket head | 2 | tapped 6061 |
| 9 | Lid to the neck | M2.5 × 8 self-tapping, countersunk | 4 | plastic |
| 10 | Fins to the neck, through both ears | M3 × 16 pan head | 8 | tapped 6061 |
| 11 | Fins to the tall ears, under the cable | M3 × 8 countersunk | 4 | tapped 6061 |
| 12 | Pan motor to the hub | M3 × 8 pan head | 4 | motor |
| 13 | Crown board to the hub's two posts | M2 × 6 self-tapping | 2 | plastic |
| 14 | Yoke to the pan motor's rotor | M2.5 × 8 socket head | 4 | motor |
| 15 | Tilt motor to the yoke | M3 × 6 pan head | 4 | motor |
| 16 | Fins to the hub, through its wall | M3 × 8 countersunk | 4 | heat-set insert |
| 17 | Deck to the hub | M3 × 8 countersunk | 4 | heat-set insert |
| 18 | Camera posts to the deck | M3 × 6 pan head, washer | 4 | tapped 6061 |
<!-- end -->

- **Nothing collides:** every pair of parts was tried, with the mirror at five tilts and six turns.
- **The cameras in the collar see as much as under the closed head.** The feet of the fins slope upward, out of their view.
- **The hub gives a little.** [Section 2](#2-what-a-fin-looks-like) has the sums. Not checked: how strong its plastic tabs are, and what warmth and time do to them.

---

## 9. Build it

**It is on the order sheets,** in waves 2 and 3 of the [playbook](../procurement/ORDERING_PLAYBOOK.md). What the closed head would need instead is on [a page of its own](../procurement/orders/closed_head/README.md). The metal and the prints have [their](../manufacturing/crown_cnc_schedule.csv) [schedules](../manufacturing/crown_print_schedule.csv), and the fins their files for the laser cutter: [three hollow](../cad/dxf/crown_fin.dxf), [one straight](../cad/dxf/crown_cable_fin.dxf).

**The bench rig comes first all the same.** It tests the projector, its filter, the motors and the laser cut-off. The shaft and everything in it are the same for both heads. Of the 57 cables 14 differ, all above the camera collar.

Build the staff by the [manual](BUILD_AND_COMMISSIONING_MANUAL.md), and in place of its head this one:

1. **Before the neck is ordered:** two hours with the projector on its cradle, and a free quote for the metal ([the heat page](UNIFIED_FIN_CROWN_THERMAL.md#9-measure-this-first)). **Before the nylon is ordered:** measure the bolt circles of both motors. Look into the pan motor. Its hole has to be open from end to end, 5 mm or more.
2. **Lid switches, on the table.** Hold both to the wall of the neck, 5 mm below the magnet. Lid down: both closed. Lid raised on 6 mm spacers: both open. If not, slide them up or down between 3 and 7 mm. Only then glue switches and magnet.
3. **Cradle.** Projector, clamp bars and video board as in the [manual's head](BUILD_AND_COMMISSIONING_MANUAL.md). The head board hangs below the flange on its two brackets. Three of its sockets stay empty: J4, J5 and J20. Feed the small plug of the video cable down through the cradle.
4. **Neck.** Bore it true, file the four gaps until a fin slides in, tap sixteen M3, blow all powder out and paint it matt black inside and out. Keep paint off the ledge: there the cradle hands over its heat, through a thin coat of thermal paste. Then ribbon S, violet ends, from the ring board up to the head board. Lay the spare 0.7 m of video cable in the neck, as four turns 60 mm across. Rear vent first, then the cradle. Lower the front vent with its fan beside the projector, 4 mm off the wall, and press it outward into its window. Black silicone goes round the edge of both, and black foam round the wires in the cradle's front opening: without it the air passes the projector by. The fan plugs into J10 on the head board. Then the camera's shelf and the lid. The lid's wires have a loop of 120 mm, so that it can lie beside the neck.
5. **Fins.** Paint the three hollow ones first, but not where the ears hold them. Ribbon W, yellow ends, comes out of the slit at the rear right and lies flat on the fin that is not hollow. Black film over both its faces.
6. **Hub, on the table.** Pan motor, thin bearing, both drivers and the crown board. Then the yoke with the tilt motor. Turn the yoke half way between its two stops: the mirror then faces the front left fin. Now its eight wires go up through the pan motor, tied above and below it with 5 mm to spare.
7. **Join.** Hub on the fins, ribbon W into the crown board, then mirror and deck.

Then try these, together with the manual's own tests:

| Step | Try | Pass mark |
|---|---|---|
| C1 | Turn the mirror by hand from stop to stop, ten times. Look at the wires in the motor and at the gap to each fin | It stops on both sides of the rear right fin. Nothing catches, and 2 mm of air at every fin |
| C2 | Armed, with a resistor in the projector's place: lift the lid slowly, with a ruler beside it | Off before the lid has risen 7 mm |
| C3 | Pull ribbon W while armed | The motors stop. The supply on the resistor does not change |
| C4 | Dark room, a bright lamp in the neck, lid on | Light comes out of the filter, and nowhere else. After ten minutes in the dark you may just see the slots of the vents, never a bright point in them |
| C5 | Both motors at full speed for ten minutes | Ribbon W is no more than hand-warm |
| C6 | White picture, lid on, two hours in still air, the projector on a bench supply. One thermocouple on its metal, one in the air beside it | The air is no more than 10 K above the room, the metal no more than 18 K. Calculated: 7 and 15. Then the same with the fan unplugged: 15 and 18 |

**The crown board can be made.** Its [files](../hardware/electrical/pcb_spec.md#the-crown-boards-files) agree with the wiring, by a program that reads them back. Have somebody look at them before you order.

[![Crown board, front and back](../hardware/pcb/crown/crown.svg)](../hardware/pcb/crown/crown.svg)

*G1 v1.0 · Crown circuit board*

**Not done yet:** the head board has no copper drawn. The [board specification](../hardware/electrical/pcb_spec.md) says what it needs.
