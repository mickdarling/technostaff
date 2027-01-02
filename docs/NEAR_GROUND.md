# Light on the floor at the staff's own foot

> "Near-base low-angle floor projection close to the staff" (issue #88)

**It can be done, with one small extra mirror and no extra motor.** Today the picture begins 1.17 to 1.24 m from the staff, depending on the direction. With the second mirror it starts 15.5 cm from the middle of the staff, or 16 cm in the one direction that the mirror cannot face. The dark circle round the foot shrinks from 2.5 m across to 32 cm. The dock's own plate is 28 cm.

- **The neck is in the way, and nothing else.** The projector stands under the mirror, so its own housing hides the floor. Cutting its rim back and tipping the mirror further gain about 30 cm together, no more.
- **So the light goes over the top.** The mirror that is there tips up, and sends the light to a small fixed mirror under the hub. That one sends it down, outside the neck.
- **The picture down there is the best the staff can draw.** Pixels of 1 mm, more than twice as bright as on a wall, and almost no keystone. A laser needs no focusing.
- **Each fin still draws a dark bar** across the near picture, 1 to 5 cm wide from 35 cm out and wider close in. So does each rib on the neck, and those bars are thinner. A second position of the mirrors fills them.
- **It costs height.** The second mirror hangs where pictures high on a wall or on the ceiling have to get out. The highest aim that keeps 90% of a picture falls from +30° to +21°.
- **The light stays Class 2, as everywhere on this staff. It is not Class 1.** But from any place an eye can be, it is inside the Class 1 limit by calculation, even for somebody who stares ([section 5](#5-eyes-children-and-pets)).
- **Under today's safety rules a staff in the hand stays dark.** The laser goes off when somebody is within 60 cm, and whoever holds the staff always is. So this works in the dock, with people a step away.

- **There is a newer way.** [A ring of mirrors above the crown](CAM_CROWN.md) lights the floor outside fins and ribs, so it draws no bars. It keeps more height on the walls, +24°. But it makes the crown 215 mm wide, and one position lights half as large a piece of floor.

**Your decision:** a light round the feet of the person who carries the staff needs a new rule in place of the 60 cm one. The numbers below say that the light would allow it. I have not changed the rule.

> **Status:** calculated, and tried among the real parts in the CAD model. Nothing is built, and the staff's program does not know the second mirror yet ([section 6](#6-what-it-takes)).

[![The staff in its dock with a lit patch of floor at its foot, and the crown with both mirrors](../cad/renders/near_ground_projection.png)](../cad/renders/near_ground_projection.png)

Blender draws this from the parts themselves, with the light where the model says it goes: `python3 cad/render_near_ground.py`. Brightness is chosen by eye. The picture was drawn again on the night of 1 January, with the ribbed neck ([issue #93](https://github.com/mickdarling/technostaff/issues/93)).

Two near edges are named, and they measure different things. 16 cm is where the light can begin, in the worst direction round the staff, with the mirrors turned to suit. 19 to 52 cm is what one position of the mirrors lights at once. In the cut-through on the right, the seven rays pass just beside the rib that stands in the plane of the cut: in that plane itself the rib stops the light ([#105](https://github.com/mickdarling/technostaff/issues/105)).

[![Two sections of the crown, the whole staff from the side, and the floor that each mirror lights](figures/near_ground.svg)](figures/near_ground.svg)

Every calculated number comes from [`sim/near_ground.py`](../sim/near_ground.py):

```
python3 -m sim ground --tables    # about 30 s; the figure, near_ground.json and the tables below
```

[`cad/near_ground.py`](../cad/near_ground.py) then sends the same light through the real parts. The two agree within 2% of the picture.

---

## 1. Why the staff cannot light its own foot today

Each part on its own, for light straight ahead. The angle is below level, the distance is on the floor from the middle of the staff, with the mirror's axis 1.65 m up:

| If only this were in the way | Today: steepest light, and where it lands | With the second mirror |
|---|---|---|
| Nothing but the mirror's own stop | 66.4°, 70.5 cm | 89.4°, 0 cm |
| Neck and its lid | 52.6°, 1.26 m | 86.0°, 15.5 cm |
| Camera collar | 66.4°, 70.5 cm | 88.5°, 7.5 cm |
| Bare shaft | 66.4°, 70.5 cm | 90.0°, 2.5 cm |
| Hand on the grip | 66.4°, 70.5 cm | 86.5°, 14 cm |
| Dock's plate | 66.4°, 70.5 cm | 86.1°, 14 cm |
| Fin, straight ahead | 62.0°, 87 cm | 89.4°, 1.5 cm |
| All of them, between two fins | 52.6°, 1.26 m | 86.0°, 15.5 cm |
| All of them, over a fin | 51.9°, 1.30 m | 84.6°, 19 cm |

- **The neck decides.** Without it, the mirror's own stop would be next. Collar, shaft, hand and dock are far inside.
- **Light that leaves the mirror sideways gets a little nearer,** because the neck is round. The nearest single ray lands at 1.05 m. A strip of picture 20 cm wide needs 1.17 to 1.24 m. That is what "begins" means on this page.
- **The hand** is taken as a fist 60 mm in radius round the middle of the grip, 1.2 m up. It takes nothing from today's picture. From the second mirror it takes the innermost half centimetre.
- **Height matters little.** Every 10 cm higher moves the edge out by 8 cm today and 1 cm with the second mirror. So with the second mirror it makes no visible difference whether the staff stands at 1.6 or 1.8 m.

---

## 2. The second mirror

A flat piece of first-surface mirror, 36 × 56 × 2 mm, on a black plate 1 mm larger all round. It hangs from the yoke under the hub with its face down, its outer edge 7 mm lower than its inner one: a lean of 12°. It turns with the yoke. The mirror that is there today does all the aiming.

| Direction | Begins today | Begins with the second mirror | Second mirror ends | First mirror takes over from |
|---|---|---|---|---|
| 0°, between two fins | 1.17 m | **15.5 cm** | 1.01 m | 98.5 cm |
| 15° | 1.17 m | **15.5 cm** | 1.01 m | 98.5 cm |
| 30° | 1.17 m | **15.5 cm** | 1.10 m | 98.5 cm |
| 45°, toward a fin | 1.17 m | **15.5 cm** | 1.18 m | 98.5 cm |
| 60° | 1.22 m | **15.5 cm** | 1.21 m | 96 cm |
| 75° | 1.24 m | **15.5 cm** | 1.21 m | 1.00 m |
| 90° | 1.24 m | **15.5 cm** | 1.21 m | 1.04 m |
| 225°, toward the cables | 1.17 m | **16 cm** | 1.21 m | 98.5 cm |

- **No dark ring between the two,** if the lower stop moves as well, from −55° to −65°. With today's stop a ring of up to 15 cm would stay dark, about a metre out.
- **A thicker neck would cost some of this.** With 5 mm more all round the picture begins at 19.5 cm, with 10 mm at 25 cm.
- **All round, in three or four steps.** One position lights 178° of a ring 30 cm from the staff, and 120° at 50 cm.

**The fins draw bars.** The light now comes down close to the staff's axis, so a fin stays in front of the same spot whichever way the mirror turns. On a far wall the program simply steps aside. Here it cannot, in one position:

| Stays dark | Behind a hollow fin | Behind the fin with the cables |
|---|---|---|
| 0.2 m from the staff | 9.4 cm | 9.4 cm |
| 0.3 m from the staff | 1.4 cm | 1.8 cm |
| 0.5 m from the staff | 1.8 cm | 2.2 cm |
| 0.8 m from the staff | 2.2 cm | 3.2 cm |

- **Pointed midway between two fins,** the mirrors draw both bars wider: about 5 cm at 35 cm from the staff. The picture at the top of this page shows that case.
- **No spot is dark for good.** From 16 cm out, every spot can be lit from some position. Turned aside by 20°, the bar moves by about its own width. So a picture that must be whole is drawn in two turns.
- **Close to the foot the bar is wide,** because there the ears that hold the fin stand in the way as well.
- **The neck's ribs draw stripes as well.** There are 16 of them, 1.6 mm thick, and they [cool the projector](UNIFIED_FIN_CROWN_THERMAL.md). The light comes down between them. In one position they take 17% of the light 20 cm from the staff, 8% at 30 cm and 4% at 50 cm. The widest stripe is 2 cm, and there is one every 8 cm at 20 cm from the staff.
- **Three of the fins are hollow** at the mirror's height and carry no cables ([OPEN_CROWN.md](OPEN_CROWN.md)). So their bars are narrower, most of all far out. Close in, the light passes them lower down, where they are as deep as ever.
- **The fourth fin carries the cables** and is not hollow. It stands at 225°, where the mirror cannot face, so the floor there is always lit from the side.

**Why 12°.** A steeper lean reaches nearer and stops sooner. At 13° a dark ring opens where the two mirrors should meet, for the first one takes over at 98.5 cm at best:

| Second mirror leans by | Begins | Ends, at the earliest |
|---|---|---|
| 10° | 20 cm | 1.16 m |
| 11° | 17 cm | 1.08 m |
| **12°** | 15.5 cm | 1.01 m |
| 13° | 12.5 cm | 95 cm |

**Most of the picture does not land on the floor.** The second mirror is small, so the program uses the part of the raster that meets it:

| First mirror sends the light up at | Of the picture, on the floor | Misses, and goes up | On the floor from and to | Width |
|---|---|---|---|---|
| 68° | 11% | 2% | 16 cm to 45 cm | 85 cm |
| 64° | 21% | 8% | 19 cm to 52.5 cm | 85 cm |
| 60° | 26% | 18% | 23 cm to 59 cm | 85 cm |
| 56° | 29% | 34% | 25 cm to 66 cm | 85 cm |
| 52° | 30% | 45% | 27.5 cm to 70 cm | 85.5 cm |
| 48° | 28% | 56% | 31 cm to 74 cm | 85.5 cm |
| 44° | 31% | 62% | 36 cm to 82.5 cm | 87 cm |

- **What misses goes up, out between the fins,** 30° to 60° above level. The program has to switch those pixels off. The mask that keeps light off faces does it by itself, as soon as it is given both mirrors: a pixel without a way through them is dark.
- The rest meets the neck or the mirror's own edges, and stays in the crown.

---

## 3. Other ways

|  | Between two fins | Toward a fin | To the side | Nearest single ray |
|---|---|---|---|---|
| Today's crown | 1.17 m | 1.17 m | 1.24 m | 1.05 m |
| Rim of the neck cut back | 1.05 m | 1.06 m | 1.15 m | 94.5 cm |
| Mirror tips to −65° | 98.5 cm | 98.5 cm | 1.04 m | 90 cm |
| Both | 86.5 cm | 86.5 cm | 94 cm | 81 cm |
| **Second mirror on the yoke** | 15.5 cm | 15.5 cm | 15.5 cm | 15.5 cm |

- **Cutting back the rim of the neck** gains 10 cm. The rim is the lid over the bare laser, with the cover switches under it. I would leave that alone.
- **Tipping the mirror to −65°** gains 20 cm for the price of moving one stop. It is part of the plan above.
- **A cone in place of the flat mirror** would light all round at once. But it is curved, and it blurs a pixel to 14 mm.
- **A wedge of glass** bends colours differently: red and blue land 20 mm apart.
- **Four fixed mirrors outside the fins** need not turn. They are 181 g of glass, and the crown grows from 150 to 244 mm across.
- **A small second projector** at the collar was not worked out. It would be a second laser, with a second set of everything in section 5.

---

## 4. The picture on the floor

| Where | Path of the light | Meets it at | One pixel | One laser spot | Full white |
|---|---|---|---|---|---|
| Floor, 0.2 m out, second mirror | 1.83 m | 84° | 1.0 × 1.0 mm | 1.7 mm | 10.8 lux |
| Floor, 0.3 m out, second mirror | 1.84 m | 81° | 1.0 × 1.0 mm | 1.7 mm | 10.5 lux |
| Floor, 0.5 m out, second mirror | 1.89 m | 75° | 1.1 × 1.0 mm | 1.8 mm | 9.8 lux |
| Floor, 0.8 m out, second mirror | 1.99 m | 66° | 1.2 × 1.1 mm | 1.8 mm | 8.4 lux |
| Floor, 1 m out, second mirror | 2.08 m | 61° | 1.3 × 1.1 mm | 1.9 mm | 7.4 lux |
| Floor, 2 m out, today | 2.65 m | 40° | 2.3 × 1.5 mm | 2.3 mm | 3.7 lux |
| Wall, 3 m off, today | 3.06 m | 90° | 1.7 × 1.7 mm | 2.7 mm | 4.3 lux |
| Wall, 4 m off, today | 4.06 m | 90° | 2.2 × 2.2 mm | 3.5 mm | 2.4 lux |

- **Focus:** there is none to set. The laser draws with a thin beam. Near the staff the spot is 1.7 mm wide, on a wall 2.7 mm. Each spot covers more than one pixel, so fine print is limited by the spot.
- **Keystone:** two flat mirrors and a flat floor are still one flat picture, seen from one point. A single 3 × 3 matrix straightens it, as on a wall. Before that, the picture is 1.5% wider at 60 cm than at 20 cm. From 1.5 to 3 m it is 46% today.
- **Brightness:** 10.5 lux there, against 4.3 on a wall 3 m off. The path is shorter and the light comes almost straight down. The second mirror's own loss, taken as 10%, is counted.
- **What the eye sees depends on the floor:** 2.0 cd/m² on pale tiles, 1.0 on oak and 0.27 on dark carpet. A white wall has 1.0. On dark carpet, draw with thick bright lines, in a dark room.
- **Taken, not measured:** how much light each floor gives back, and that it is matt.

**What it costs above:**

| Of an ordinary picture, aimed up | 20° | 30° | 40° | At least 90% up to |
|---|---|---|---|---|
| Today | 96% | 91% | 74% | +30° |
| With the second mirror | 91% | 78% | 58% | +21° |

A second mirror only 45 mm out instead of 49 would give back 2° of that, and would stop lighting the floor sooner.

---

## 5. Eyes, children and pets

**The class does not change.** It is decided 100 mm from the scanner, and there the filtered light is at 56% of the Class 2 limit, or 75% with the thinner beam that the laser may turn out to have. The brief asked for Class 1. That would take a darker filter, about a third of today's light ([ARCHITECTURE.md](ARCHITECTURE.md)).

**Where eyes can be, it is weaker.** All of this is for somebody who looks straight up into the light and keeps looking:

- After 179 mm of path the light is within the Class 1 limit, by my calculation. The nearest place an eye can be, just outside the fins, is at 180 mm. That is a margin of 1%, so do not build a rule on it.
- On the way to the floor it thins out fast: 15% of the Class 1 limit for a child whose eyes are 80 cm above the floor, 10% for a cat at 30 cm.

**A shiny floor** throws some of it back up. Take the worst, a perfect mirror on the floor at 30 cm. Its light meets a standing adult's eyes 55 cm from the staff, at about 4% of the Class 1 limit. It can dazzle in a dark room, and does not harm. The face mask can cover that as well: give it each face a second time, mirrored in the floor. That is a few lines, and [tested](../tests/test_near_ground.py).

**What the sensors miss down there:**

- The distance sensors look level. 30 cm from the staff they see nothing lower than 1.34 m.
- The collar's cameras do not see the floor within 50 cm. Of somebody 30 cm from the staff they see nothing lower than 60 cm.
- So today a crawling child or a cat right beside the staff may not be noticed. By the numbers above the light itself would be safe there, but the rule that nobody may be within 60 cm rests on sensors that see them. **Seven more sensors close the gap** ([below](#a-floor-watch-for-the-staffs-foot)).

### A floor watch for the staff's foot

> "No sensor looks at the floor beside the staff" (issue [#101](https://github.com/mickdarling/technostaff/issues/101))

**Seven more distance sensors of the same kind, in a band round the tube 70 cm up and tipped 56° down, see every child and every cat in the model that comes within 60 cm of the staff.** They may crawl, stand, lie down, or curl up against the dock. All of 3,000 placed at random within 60 cm put the light out. So did everybody placed on purpose where two sensors' views meet, which is the hardest place to be seen.

> **Corrected on 2 January 2027.** The first version put five sensors just below the grip. It had left out the cooling blades of the [thermal spine](THERMAL_SPINE.md), which the staff to build has, and that place is among them. With the blades in the model those five catch only 82%: 22 of their 80 zones look at a blade, and a cat against the dock is missed.

![Seven sensors on the tube, and where they see a child and a cat](figures/foot_watch.svg)

| Sensors | New | Floor seen from the axis | Children, head at 30 and 50 cm | Cats, head at 20 and 30 cm | Nearest missed |
|---|---|---|---|---|---|
| The crown's eight, level, as drawn | 0 | not at all | 0%, 0% | 0%, 0% | 6 cm |
| The crown's eight, tipped 22.5° down | 0 | not at all | 0%, 0% | 0%, 0% | 6 cm |
| Six under the collar, 65° down | 6 | 0.30 to 1.53 m | 100%, 100% | 92%, 95% | 6 cm |
| Five below the grip, 60° down | 5 | 0.20 to 1.54 m | 85%, 83% | 83%, 82% | 6 cm |
| The same in a ring 94 mm wide, outside the blades | 5 | 0.22 to 1.55 m | 100%, 100% | 100%, 100% | 43 cm |
| Five below the blades, 56° down | 5 | 0.20 to 1.16 m | 99%, 99% | 99%, 99% | 36 cm |
| Six below the blades, 56° down | 6 | 0.20 to 1.16 m | 100%, 100% | 100%, 100% | 51 cm |
| Seven below the blades, 56° down | 7 | 0.20 to 1.16 m | 100%, 100% | 100%, 100% | none |

- **How a sensor that looks down tells a cat from the floor.** It always sees something. Each of its 16 zones keeps the distance of the empty floor and the dock, worked out from where the band sits. Whatever comes 10 cm nearer than that is somebody. The zone's direction says where they are, and their distance from the staff goes to the safety controller like those of the crown's sensors. The controller's 60 cm rule stays as it is.
- **15 cm are added for a head.** A zone 1 m away is about 20 cm wide, and it reports the nearest thing that fills a quarter of it. A cat's head can reach into the circle while only its body fills a zone. So the band reports everything 15 cm nearer than it is. The price: somebody who stands up to 84 cm from a staff with a floor mirror darkens it too, where the crown's sensors allow 60.
- **Why seven.** A grid of places, and random ones, can miss the seams between two sensors. There somebody who lies straight toward the staff fills no zone well enough. So the study looks for the worst place along every seam. Five sensors below the blades miss somebody 36 cm from the staff, six 51 cm. Seven miss nobody.
- **The band fits on the staff** ([`cad/foot_band.py`](../cad/foot_band.py)). It is a printed ring, 81 mm across, 13 mm high and 16 g light, 6 mm below the blades. A sensor's board is 17.8 × 12.7 mm, so the sensors sit 35 mm from the staff's axis. 30 mm, as this page had it first, would put the boards into the tube. The wires go in at the back, through a 7 mm hole in the tube and in the aluminium collar behind it. The model finds nothing in the way, neither heat pipes nor cables.
- **A band put on a degree too steep or too flat still misses nobody;** at two degrees it misses somebody 57 cm away.
- **The legs of [#92](FREESTANDING_LEGS.md) do not disturb it.** Folded, those of G1 v1.3-H end 2.5 cm below the band. An open leg fills at most 14% of a zone, and a quarter is what counts as somebody. If the real sensors count less than that, the staff stays dark on its legs, and the bench will show it.
- **If the sensors are weaker than assumed,** and something has to fill half of a zone to be seen, nobody nearer than 48 cm is missed.
- **Why not somewhere else.** The crown's own eight would have to look almost straight down, and would then lose the people they watch today. From under the collar the grip and the blades are in the way. A ring wide enough to reach round the blades, 94 mm, would stand out like a saucer where the warm air has to rise, and its five sensors still miss somebody 43 cm away in the seams.
- **Beyond 60 cm** the collar's cameras see the floor, and the face mask covers every face they find. No rule covers a cat there, and none is needed: 30 cm above the floor the light is at a tenth of the Class 1 limit.
- **Only with a floor mirror.** The crown that gets built first lights the floor from 1.2 m out, and needs none of it.
- **What it takes:** seven VL53L5CX at $22.95, a second channel switch on the ring board beside the first, seven thin cables down the tube from the collar to the band, and the band. **The ring node's program has it:** built with `RING_FEET=7` it reads the seven, and a sensor that falls silent, a zone that sees no floor, or a floor that is too far away, counts as somebody at the foot ([its page](../firmware/ring_node/README.md#seven-more-that-look-down-for-a-floor-mirror)). A test feeds it the rays of the study: a child or a cat beside the staff, and the interlock's own program puts the light out. **Not done yet** ([#104](https://github.com/mickdarling/technostaff/issues/104)): the second switch on the board, the cables, what holds the band on the tube, what it does to the air at the blades, and what a fall does to the tube at the wires' hole.
- **Assumed, and for the bench:** that a zone reports a thing that fills a quarter of it, also a black cat in daylight 1.5 m away; that a dark carpet still shows as a floor; and the light at 30 cm and 80 cm above the floor, which so far is only calculated.

**Two other rules still hold, and both suit this.** Leaning more than 12° switches the laser off until somebody arms it again. Turning faster than 120° a second keeps it dark, so the jump from one position to the next is dark too.

---

## 6. What it takes

| Part | What changes |
|---|---|
| Second mirror | New: first-surface glass, 36 × 56 × 2 mm, cut to size |
| Plate and two pads | New: printed in black nylon, glued to the yoke |
| Yoke | Two numbers in [`params.scad`](../cad/scad/params.scad): `tilt_stop_up` from 55 to 70, `tilt_stop_down` from −55 to −65 |
| Anything else | Nothing. No motor, no wire, no new hole in the neck |

- **It fits.** 381 pairs of parts and positions were tried, and nothing touches. The new parts stay 2.9 mm from the fins and 1.5 mm from the mirror as it tips.
- **It weighs 15 g.** With the staff leaning 30°, the motor has to hold the yoke with a little more, from 12 to 15 mN·m. It has about 50.
- **The new stops work:** the mirror is free up to them and caught within one degree after them.

**Not done yet:**

1. **The staff's program.** It knows one mirror. It needs the second one for aiming, for the picture, for the mask, and for choosing between the two. The mathematics is in `sim/near_ground.py` and uses the same formulas as today.
2. **Calibration.** The second mirror's lean has to be measured on the staff. One degree off moves the picture by about 6 cm.
3. **Drawings.** Glass and plate are shapes that claim their space. They have no fastener worked out and no line in the parts list.
4. **Dust.** The glass faces down, so little settles on it. Fingers can reach it.

**First test, before any glass is ordered:** tape a piece of mirror foil to a printed plate, tip the mirror up by hand with the laser off, and shine a torch up through the neck. Light must fall on the floor beside the staff.
