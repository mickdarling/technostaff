# One crown for walls, ceiling and the floor at its foot

> **G1 v1.2 · Four-fin cam and four reflector panes**
> [Current G1 v1.3 drawing and version guide](THREE_FIN.md) · Measurements and conclusions below apply to the configuration shown here.

> "Mount the crown steering mirror on a non-circular cam and restore the top crown ring with a downward-facing mirror surface" (Mick, 2027-01-01, [issue #97](https://github.com/mickdarling/technostaff/issues/97))

**It works, by calculation and on the real parts in the CAD model, and it needs no third motor.** A slot cut in a plate slides the mirror while the tilt motor turns it. Near its axis the mirror lights walls and ceiling. Far back it looks steeply down. At the end it stands beside the beam, and the light goes straight up. Aimed steeply up, it lights a ring of four flat mirrors round the crown's top, and they send the light down to the staff's foot.

- **Straight up:** 99% of the picture goes straight up. The parked mirror stands 2.1 mm beside the beam.
- **At the foot:** the picture begins 13.5 cm from the middle of the staff, ahead and behind, and 18.5 cm at the sides. Today it begins at 1.2 m. And **no fin and no rib draws a dark bar there**, as they do with [the mirror under the yoke](NEAR_GROUND.md).
- **On the walls:** the highest aim that still shows 90% of the picture falls from +30° to +24°. With the [flashlight crown](AXIAL_FLASHLIGHT_MODE.md) it is +20°, and with the mirror under the yoke +21°. The cam by itself would keep +28°. The ring takes the rest.
- **The picture stays put.** The program knows how far the mirror has slid, and the same formulas correct for it. What is left is smaller than one pixel.
- **The cam does not aim any finer.** That hope does not come true ([section 2](#2-how-well-it-holds-the-picture)).
- **The price:** the crown grows from 150 to 215 mm across, and it weighs 136 g more than the flashlight crown.

**What I would do.** Build the open crown first, as it is drawn. This is a second top for the same neck. Make the cam first and the ring later: the ring is a part of its own, held by seven screws, and everything else works without it.

**Your decision:** do you want a ring 215 mm across round the top? If it is too wide for you, the mirror under the yoke also lights the floor, from 15.5 cm on. It even makes a picture twice as large without a break ([section 4](#4-the-floor-at-the-foot)). But it draws dark bars, and nobody has tried yet whether it fits together with the cam.

> **Status:** calculated, drawn as parts and tried for collisions. Nothing is built, nothing is on the order sheets, and the staff's program does not know this crown.

[![Three sections of the crown: the mirror aimed at a wall, drawn back beside the beam, and aimed up at the ring, which sends the light down. Below them the cam plate, and the ring from below](figures/cam_crown_states.svg)](figures/cam_crown_states.svg)

*G1 v1.2 · Four-fin cam positions*

[![Three charts: how far the cam holds the mirror behind its axis, how much of the picture leaves four different crowns, and where on the floor a picture can lie](figures/cam_crown.svg)](figures/cam_crown.svg)

*G1 v1.2 · Cam geometry and clearances*

Photographs by Blender have to wait for a quiet night: [issue #93](https://github.com/mickdarling/technostaff/issues/93). The numbers come from [`sim/cam_crown.py`](../sim/cam_crown.py), and those of the real parts from [`cad/cam_crown.py`](../cad/cam_crown.py):

```
python3 -m sim cam --tables       # about a minute; the charts, cam_crown.json and the tables below
python3 -m cad.cam_crown          # some minutes; the parts, whether they fit, and the drawing
python3 -m cad.cam_crown --draw   # only the drawing
```

---

## 1. The cam

The mirror sits on a tray. The tray slides in two small ball slides, straight back from the mirror's face. A roller behind it runs in a slot, and the slot is in a plate that does not tilt. So every angle has its own distance from the axis:

| Aim | Mirror behind its axis | Why |
|---|---|---|
| 50° below level and lower | 21.5 to 28 mm | The mirror sees past the rim of the neck |
| Level | 5.5 mm | On the way from one to the other |
| 20° up to 58° up, and the ring | 3.5 mm | As near as tray and axle allow. Here the most light gets out |
| Parked, for straight up | 11 mm | The glass is out of the beam |

- **The stroke is 24 mm.** The slot pushes at no more than 53° at the steepest place, and with ball slides that is fine. With plain sliding surfaces it would jam.
- **The roller is 5 mm thick,** and the slot's radius is 5.4 mm where it bends most. My first curve had a corner there that the roller would have jumped over. A test now guards against it.
- **The mirror is out of the light 2.5° before its parked place.** So a small miss does no harm.
- **The slot's two ends are the hard stops.** The mirror cannot turn round and tear its wires.
- **The motor has enough strength.** Weight and slides together ask up to 35 mN·m of its 50. From level to straight up takes about 0.2 s, if the driver gives it all it has.
- **The glass is 52 mm wide and not 60.** That makes room for the slides and costs no light.

---

## 2. How well it holds the picture

A mirror that slides shifts the picture sideways, by up to 11 mm. It does not turn it, so the shift is the same on a near wall and on a far one. The program corrects it with the formulas that it has today. It only needs the mirror's true distance, and that follows from the angle.

On a wall 3 m away:

| Aim | Shift by the cam, if nobody corrected it | Left: the slot, 0.03 mm | Left: the slides, 0.15 mrad | Left: the encoder | One pixel |
|---|---|---|---|---|---|
| -60° | 10.3 mm | 0.03 mm | 0.9 mm | 0.6 mm | 1.7 mm |
| -40° | 10.9 mm | 0.03 mm | 0.9 mm | 0.6 mm | 1.7 mm |
| -20° | 6.6 mm | 0.04 mm | 0.9 mm | 0.6 mm | 1.7 mm |
| 0° | 0.7 mm | 0.04 mm | 0.9 mm | 0.6 mm | 1.7 mm |
| +20° | 2.4 mm | 0.05 mm | 0.9 mm | 0.6 mm | 1.7 mm |

- **The slot need not be exact.** An error of 0.03 mm in it is an error of 0.03 to 0.05 mm on the wall.
- **The slides matter most.** If they let the glass tip by 0.15 mrad, that is half a pixel at 3 m. Buy them with preload. The 0.15 mrad are my estimate from data sheets, and the first thing to measure.
- **The cam gives no finer aim.** One degree of the glass moves the picture on that wall by 10 cm or more, because the light turns with it. The cam adds less than 1 mm to that. Fine steps come from the encoder, and below them from the program, which shifts the picture inside the scan.
- **What the cam does give is range:** more light at 50° down than any of the other crowns, more than the flashlight crown high up, and the way out of the beam.

---

## 3. Walls and ceiling

Share of an ordinary picture that gets out. The fins are left out, and the average is over the directions:

| Aim | The crown to be built | Flashlight crown, #76 | Mirror under the yoke, #88 | Cam and ring, #97 |
|---|---|---|---|---|
| -50° | 59% | 56% | 59% | 66% |
| -40° | 75% | 73% | 75% | 79% |
| -30° | 89% | 87% | 89% | 89% |
| -20° | 97% | 96% | 97% | 96% |
| -10° | 100% | 100% | 100% | 100% |
| 0° | 100% | 98% | 100% | 100% |
| +10° | 99% | 96% | 98% | 99% |
| +20° | 96% | 90% | 91% | 95% |
| +25° | 94% | 85% | 85% | 90% |
| +30° | 91% | 76% | 78% | 82% |
| +40° | 74% | 56% | 58% | 57% |
| highest aim with 90% | +30° | +20° | +21° | +24° |

- **Yes, the ring keeps more height than the mirror under the yoke:** +24° against +21°. It lies higher and further out.
- **Above 40° the light meets the ring.** So between there and straight up, a ceiling gets its picture only through the hole in the top.
- **Straight up** the real parts let 100% of a raster of 240 points out. In the model 0.6% is lost at the very corners, in the yoke's round bore.

---

## 4. The floor at the foot

Four flat mirrors, 96 cm² of glass together, hang outside the fins and face down. Each leans by 16.5°, its outer edge lower. They stand in front, behind and on both sides.

**Where a strip of picture 20 cm wide can lie:**

| Direction | The ring's light begins | and ends | Direct light begins | Dark between them |
|---|---|---|---|---|
| ahead | 13.5 cm | 58.5 cm | 75.5 cm | 17 cm |
| 15° | 16 cm | 58 cm | 75.5 cm | 17.5 cm |
| 30° | 23 cm | 87.5 cm | 75.5 cm | nothing |
| 45°, over a fin | 30.5 cm | 73 cm | 75.5 cm | 2.5 cm |
| 60° | 26 cm | 87.5 cm | 75.5 cm | nothing |
| 75° | 19.5 cm | 58 cm | 75.5 cm | 17.5 cm |
| to the side | 18.5 cm | 58.5 cm | 78.5 cm | 20 cm |
| behind | 13.5 cm | 58.5 cm | 75.5 cm | 17 cm |

The direct light comes this near because the cam draws the mirror so far back. With the crown to be built it begins at 1.17 to 1.24 m.

**How much of a circle round the staff can be lit at all,** if the mirror may turn and tilt as it likes:

| Circle on the floor | By the ring | Directly | By one or the other |
|---|---|---|---|
| 15 cm | 36% | 0% | 36% |
| 20 cm | 93% | 0% | 93% |
| 30 cm | 100% | 0% | 100% |
| 40 cm | 100% | 0% | 100% |
| 50 cm | 100% | 0% | 100% |
| 60 cm | 92% | 0% | 92% |
| 70 cm | 93% | 62% | 96% |
| 80 cm | 97% | 100% | 100% |
| 1.00 m | 58% | 100% | 100% |

- **The dark gap** ahead and at the sides is for a whole strip. Smaller things can be drawn in most of it, as the second table shows.
- **No bars.** A fin's shadow falls where two mirrors meet, and no light is meant to go there. In no position do the fins take more than 6% of the light for the floor. The neck's ribs take nothing, because the light comes down outside them.
- **But the ring is narrow,** 20 mm of glass, so one position lights a narrow strip:

| One position | Largest piece without a break | From the staff | Share of the picture used |
|---|---|---|---|
| Mirror under the yoke, #88 | 36 × 84 cm | 30 to 66 cm | 29% |
| Ring, ahead | 16 × 88 cm | 26 to 42 cm | 20% |
| Ring, to the side | 16 × 80 cm | 26 to 42 cm | 12% |
| Ring, over a fin | 18 × 18 cm | 44 to 62 cm | 11% |

- **So it suits a line of light round the feet, an arrow or a row of words.** For a larger picture the program has to draw strip after strip, with the mirror moving between them.

**What becomes of a whole picture that is sent up:**

| Mirror turned | Aimed up at | On the floor | Past the ring, up | Stays in the crown |
|---|---|---|---|---|
| ahead | 44° | 16% | 52% | 32% |
| ahead | 52° | 17% | 28% | 55% |
| ahead | 60° | 18% | 5% | 76% |
| over a fin | 44° | 13% | 43% | 44% |
| over a fin | 52° | 14% | 22% | 64% |
| over a fin | 60° | 11% | 5% | 84% |
| to the side | 44° | 10% | 38% | 52% |
| to the side | 52° | 12% | 20% | 68% |
| to the side | 60° | 13% | 0% | 87% |

**The program has to switch off every pixel that misses the ring.** Otherwise it goes up past people's faces. The face mask does that by itself once it knows both mirrors: a pixel without a way through them is dark.

**How it looks down there:**

| Where | Pixel, outward × across | Width of the light | Full white |
|---|---|---|---|
| Floor, 20 cm | 1.1 × 1.0 mm | 1.8 mm | 9.7 lx |
| Floor, 30 cm | 1.1 × 1.1 mm | 1.8 mm | 9.6 lx |
| Floor, 40 cm | 1.1 × 1.1 mm | 1.8 mm | 9.4 lx |
| Floor, 50 cm | 1.1 × 1.1 mm | 1.8 mm | 9.1 lx |
| Wall, 3 m | 1.7 × 1.7 mm | 2.7 mm | 4.3 lx |

- **Sharper and brighter than on a wall,** and almost without keystone: the light meets the floor at 77° to 86°. Two flat mirrors and a flat floor still make one flat picture, so the same correction works.
- **Why flat mirrors, and not a round one:** a curved ring would spread each pixel to more than ten times its width.

**Why 16.5°.** Every step nearer to the foot widens the dark gap further out:

| Lean of the mirrors | The ring's light begins | and ends | Dark after it | Highest aim at a wall with 90% |
|---|---|---|---|---|
| 14.5° | 26 cm | 71.5 cm | 4 cm | +24° |
| 15.5° | 20 cm | 65 cm | 10.5 cm | +24° |
| 16.5° | 13.5 cm | 58.5 cm | 17 cm | +24° |
| 17.5° | 7.5 cm | 52.5 cm | 23 cm | +24° |
| 18.5° | 5.5 cm | 46.5 cm | 29 cm | +24° |

If you would rather have no gap than light close to the shaft, choose 14.5°. It is one number in [`params.scad`](../cad/scad/params.scad).

---

## 5. Eyes and sensors

- **The laser class stays as it is:** Class 2, and not Class 1. It is decided 100 mm from the scanner, and nothing changes there.
- **The ring is no worse than a wall.** The first place where an eye can meet the light is just outside the fins, after 15 cm of path. There it has 1.4 times the Class 1 limit for somebody who keeps staring into it. It has 1.8 times on the way to a wall, in the crown that is to be built.
- **From 18 cm of path on** it is inside the Class 1 limit, by my calculation.
- **A face that bends over the staff,** 1.5 m above the floor and under the ring, meets 28% of that limit.
- **The mirror under the yoke is a little better here.** Its light first meets an eye at 18 cm, just inside the limit.
- **The sensors see what they saw before.** Those on the deck look up, and the ring lies below them. Those on the collar look level, far under it. So their blind spot stays as well: a crawling child or a cat beside the staff is not seen. [Seven more sensors on the tube](NEAR_GROUND.md#a-floor-watch-for-the-staffs-foot) see them, for either floor mirror ([#101](https://github.com/mickdarling/technostaff/issues/101)).
- **The 60 cm rule stays.** In the hand the staff is dark, because whoever holds it is nearer than that. So the ring works in the dock, with people a step away.

---

## 6. The parts

| Part | Made of | Size, mm | Weight |
|---|---|---|---|
| Cam plate, cut from sheet | aluminium | 49 × 3 × 69 | 11 g |
| Yoke whose free arm carries the cam plate | printed nylon with carbon | 115 × 115 × 112 | 38 g |
| Cradle with the two rails | aluminium | 36 × 69 × 60 | 20 g |
| Sliding tray for the glass | printed nylon with carbon | 73 × 59 × 24 | 9 g |
| The flashlight crown's hub, drilled for the ring | printed nylon with carbon | 157 × 150 × 48 | 79 g |
| The flashlight crown's deck, its motor turned too | aluminium | 157 × 150 × 3 | 70 g |
| Ring with four mirrors on its underside | printed nylon with carbon | 199 × 199 × 19 | 63 g |

To buy: two ball slides of size 3, one roller 5 mm thick, five pieces of first-surface mirror 2 mm thick, and the screws. I have not looked up prices. The files are in [`cad/cam/`](../cad/cam/), the sources in [`cad/scad/`](../cad/scad/).

- **Nothing touches.** 757 pairs of parts and positions were tried, from one end of the slot to the other. What turns stays 2.2 mm inside the fins. The tray passes 1.7 mm over the lid in the model, and 1.4 mm with the real parts.
- **The ring is 215 mm across** its corners and 199 mm across its flats. It fits a printer with a bed of 220 mm.
- **The ring with its glass is 111 g.** The whole top is 136 g more than the flashlight crown and 21 g more than the crown to be built. It sways at about 28 Hz, far above the staff's own 8 Hz.
- **The pan motor moves.** It now stands 22° from straight behind, next to the fin with the cables, where the mirror cannot look anyway. The rear mirror has a bite out of its edge for it.
- **The real parts and the model agree:** at the foot for every ray that was tried, and on the walls within 4% of the picture, from 30° below level to 30° above. At 50° down, straight ahead, the cradle takes another 5%, which the model does not know.

---

## 7. Together with your other ideas

| Idea | Fits? |
|---|---|
| Hollow fins ([#84](https://github.com/mickdarling/technostaff/issues/84)) and ribbed neck ([#81](https://github.com/mickdarling/technostaff/issues/81)) | Yes, both are in these numbers |
| The EyeTap camera in the neck ([#89](https://github.com/mickdarling/technostaff/issues/89)) | **Not yet.** I tried the hood from that branch here: it stands 6 mm too high, and the tray runs into it on the way to the parked place. The flashlight crown has the same trouble ([#100](https://github.com/mickdarling/technostaff/issues/100)) |
| The wheel with diffuser and shutter ([#91](https://github.com/mickdarling/technostaff/issues/91), [#95](https://github.com/mickdarling/technostaff/issues/95)) | Not tried. It raises the filter by 1.7 mm, and only 1.4 mm are free over the lid |
| A sculpted crown ([#79](https://github.com/mickdarling/technostaff/issues/79)) | The ring is back, and its upper side is free for any shape. Its lower side has to stay as it is |

**The hood should come down, not the mirror up.** With the tilt axis 6 mm higher it would clear the hood. But then the highest aim falls to +19°, or +20° without the ring, and most of what the cam wins is lost.

---

## 8. Not known, and not done

- **Estimated, not measured:** how far the slides let the glass tip (0.15 mrad), the push to move them (0.6 N), the slot's error (0.03 mm), and 10% of the light lost at each mirror.
- **Wear.** The roller turns to and fro over the same few millimetres for hours. I do not know how long it lasts.
- **Noise.** A roller in a slot has to have a little play. When it changes sides, it may click.
- **The glass with the bite** has to be cut by water jet, or the rear mirror made from two pieces.
- **Dust and fingers.** The ring's glass faces down, so little settles on it. But it lies open at the height of a hand that reaches over the staff.
- **The staff's program:** it needs the cam's curve, the second mirror, and the choice between them. The mathematics is in `sim/cam_crown.py`.
- **The parking sensors, the distance sensor on top and the grip switch** of the flashlight crown are needed here too, before the light may go straight up [while the staff is in a hand](AXIAL_FLASHLIGHT_MODE.md#6-a-hand-or-a-fall).

**First test, for the price of some filament:** print plate, tray and yoke, put a steel pin in place of the roller, and turn the mirror by hand with the laser off. If it runs smoothly from one end to the other, and a torch under the neck shines straight out of the top at one end and onto a card beside the crown at the other, order the real slides.
