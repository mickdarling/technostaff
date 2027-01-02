# Legs that a foot pushes out

> **G1 v1.3-H · Tripod reference, stability calculated on the earlier 4.602 kg body**
> [Current G1 v1.3 drawing and version guide](THREE_FIN.md) · Measurements and conclusions below apply to the configuration shown here.

> "Maybe we should have push-down legs so it can stand on its own wherever it goes … you just push down a little, I can push it down with my foot even, and the legs would go out from the staff." (issue [#92](https://github.com/mickdarling/technostaff/issues/92))

**It can be done, with three legs.** They are hinged low on the tube and fold up along it for walking. Step on a sleeve above them and push it down until it clicks: the legs swing out and the staff stands on them. The feet land 50 cm from the staff, and each leg is 48 cm long. Four legs could be 35 cm long, but four rock on a floor that is not flat.

> **Corrected on 2 January 2027.** The first version advised four legs. It was wrong in three ways. It stood an older, lighter staff on them, 4.0 kg where the one to build has 4.6. It said that all feet touch on any floor, and only three do. And it compared legs on a sloping floor with the dock on a level one.

![How hard a push tips the staff on three, four or five legs, and three legs folded and open](figures/legs.svg)

*G1 v1.3-H · Tripod comparison on the original 4.602 kg body*

- **Why three.** Three feet stand firm on any floor. With four, one foot hangs in the air as soon as its spot is more than 2.5 mm too high or too low; up to there the legs bend enough. Then the staff rocks to and fro at a touch. With one foot on the edge of an 8 mm rug it rocks by 0.9°, and the picture on a wall 3 m away moves 5 cm up and down. Three feet on the same rug lean the staff by 0.6°, and there it stays.
- **What three cost.** The staff tips over the line between two feet. With three, that line passes half the feet's distance from the staff, with four 71% of it. So three have to reach 50 cm out instead of 35.5: more to trip over.
- **The test it has to pass,** on a floor that slopes 3°: lean 12° further than it stands, take a steady push of 5 N at shoulder height, and a knock of 1 N s there, which is 10 N for a tenth of a second. The interlock turns the light off at 12° from plumb, so well before the staff falls.
- **It is two thirds as steady as in its dock.** On the same slope, a steady 6.6 N at shoulder height tips it on its legs, 9.7 N in the dock. The dock weighs 8.2 kg, and the legs add 423 g. Nobody should lean on it. The 12° cut-off and the fall detection stay as they are.
- **It sways a little.** Legs bend. After a touch the staff swings about 3 times a second. While somebody pushes with 5 N it leans 0.2°, which is 1 cm on a wall 3 m away. So the legs are tubes of 5/8 in, 16 mm. Tubes of 12 mm, as in the first version, would sway only 1.6 times a second.

|  | Feet from the axis | Each leg | Folded, they end at | Steady push that tips it | Knock that tips it | Every foot touches on a floor uneven by | Sways | Adds |
|---|---|---|---|---|---|---|---|---|
| 3 legs | 50.0 cm | 48 cm | 61 cm | 6.6 N | 2.4 N s | any | 2.9 times a second | 423 g |
| 4 legs | 35.5 cm | 35 cm | 48 cm | 6.7 N | 2.4 N s | up to 2.5 mm | 4.6 times a second | 435 g |
| 5 legs | 30.5 cm | 30 cm | 43 cm | 6.6 N | 2.4 N s | up to 0.7 mm | 6.0 times a second | 481 g |
| The dock, for comparison | 13.6 cm | — | — | 9.7 N | 3.5 N s | — | — | 8.2 kg |

## How a foot opens them

- **Low hinges.** The legs hinge on a sleeve round the tube, 12.8 cm above the staff's tip. The dock takes the tube 11 cm deep, so its lowest 12 cm must stay bare. Folded, the three legs lie along the tube up to 61 cm.
- **A sleeve above them,** joined to each leg by a steel strut. Step on it and push it down from 35 to 17 cm above the floor until a catch clicks. The legs swing out and down, 106° from straight up, and lift the staff's tip 5 mm off the floor. So it stands on its feet alone.
- **To fold them,** lift the staff a little and touch the catch with a toe. A light spring pulls the sleeve up, and the legs with it.
- **Shorter struts, less to push:** with struts of 72 mm the sleeve goes from 26 to 15 cm. Each strut then carries 1,074 N in place of 646 N, and both sleeves have to be metal.

## Is it strong enough?

With the whole staff on one foot, which is worse than just before it tips:

- **Each strut** carries 646 N. A steel rod 4 mm thick and 12 cm long buckles at 1,723 N.
- **Each leg,** an aluminium tube 15.9 × 1.5 mm, sees 83 MPa where the strut meets it. 6061-T6 yields at 276 MPa. In the 12 mm tube it would be 202 MPa.
- **The hinges** take the strut's force too: steel pins in a metal sleeve.

## What it changes

- **The dock still fits,** with the legs folded: nothing stands out in its last 12 cm.
- **The foot of the staff gets thicker.** Legs folded on the tube make it about 8 cm across from 13 to 61 cm, where it is 5 cm today. A sleeve with grooves for them could make that part of the look (#79).
- **The floor watch** ([#101](NEAR_GROUND.md#a-floor-watch-for-the-staffs-foot)) fits above them: its band sits at 70 cm. But it would take the open legs for somebody, and keep the light off. A staff with a floor mirror that also stands on legs needs a second table of the empty floor, with the legs in it. The first crown has no floor mirror.
- **The walking tip of #80** lies below the hinges and is not changed. That work is on a branch of its own: check it again when it is merged.
- **Rubber feet,** 16 mm across. On waxed wood or tile they grip at least half of their load, far more than the push that tips the staff, so it tips before it slides.

## Not done, and not proven

- **A hard floor, and joints without play.** On thick carpet the feet sink, and the staff leans a little. Loose hinges add to the sway; feet that grip take some away. A real knock is not 10 N for exactly a tenth of a second.
- **No CAD yet.** The sleeves, hinges, legs, struts, catch and spring need drawing, and a printed model needs trying by foot. Photographs wait for a quiet night (#93).
- **The staff's program** does not know the legs. On legs it is neither docked nor held, and no rule is needed for that.

**Selected for G1 v1.3-H** — three spring-loaded legs with feet 50 cm from the axis. Recheck stability with the revised mass distribution and test the latch before relying on it.

> **Status:** calculated with `python3 -m sim legs`. Nothing is drawn, built or tried.
