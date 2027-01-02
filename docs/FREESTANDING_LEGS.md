# Legs that a foot pushes out

> "Maybe we should have push-down legs so it can stand on its own wherever it goes … you just push down a little, I can push it down with my foot even, and the legs would go out from the staff." (issue [#92](https://github.com/mickdarling/technostaff/issues/92))

**It can be done, and four legs beat three.** Legs hinged low on the tube fold up along it for walking. Step on a sleeve above them and push it down until it clicks: the legs swing out and the staff stands on them. With four, the feet land 33.5 cm from the staff and each leg is 33 cm long. Three need 47.5 cm and legs of 46 cm for the same steadiness.

![How hard a push tips the staff on three, four or five legs, and four legs folded and open](figures/legs.svg)

- **The test it has to pass,** on a floor that slopes 3°: stand 12° of lean, which is where the interlock turns the light off anyway, a steady push of 5 N at shoulder height, and a knock of 1 N s there: 10 N for a tenth of a second.
- **Even so it is half as steady as its dock.** A steady 5.4 N at shoulder height tips it on legs, 10.9 N in the dock. The dock is a 7.6 kg steel plate, and the legs add about 308 g. Nobody should lean on it. The 12° cut-off and the fall detection stay as they are.
- **Why more legs help:** a staff tips over the line between two feet. With three that line passes half the feet's distance from the staff, with four 71% of it, and with five 81%.

|  | Feet from the axis | Each leg | Tips at, on a 3° floor | Steady push that tips it | Knock that tips it | The sleeve, folded → open | Adds |
|---|---|---|---|---|---|---|---|
| 3 legs | 47.5 cm | 46 cm | 12.0° | 5.4 N | 2.0 N s | 35 → 17 cm | 290 g |
| 4 legs | 33.5 cm | 33 cm | 12.0° | 5.4 N | 2.0 N s | 35 → 17 cm | 308 g |
| 5 legs | 29.5 cm | 29 cm | 12.2° | 5.5 N | 2.0 N s | 35 → 16 cm | 346 g |
| The dock, for comparison | 13.6 cm | — | 22.3° | 10.9 N | 3.6 N s | — | 7.6 kg |

## How a foot opens them

- **Low hinges.** The legs hinge on a sleeve round the tube, 12.8 cm above the staff's tip. The dock takes the tube 11 cm deep, so its lowest 12 cm must stay bare. Folded, four legs lie along the tube up to 46 cm, three up to 59 cm.
- **A sleeve above them,** joined to each leg by a steel strut. Step on it and push it down from 35 to 17 cm above the floor until a catch clicks. The legs swing out and down, 114° from straight up, and lift the staff's tip 5 mm off the floor. So it stands on its feet alone, and all of them touch on any floor.
- **To fold them,** lift the staff a little and touch the catch with a toe. A light spring pulls the sleeve up, and the legs with it.
- **Shorter struts, less to push:** with struts of 72 mm the sleeve goes from 26 to 15 cm. Each strut then carries 751 N in place of 453 N, and both sleeves have to be metal.

## Is it strong enough?

With the whole staff on one foot, as just before it tips:

- **Each strut** carries 453 N with four legs. A steel rod 4 mm thick and 12 cm long buckles at 1,723 N.
- **Each leg,** an aluminium tube 12 × 1 mm, sees 102 MPa where the strut meets it. 6061-T6 yields at 276 MPa. The longer legs of a tripod see 167 MPa, which leaves little to spare.
- **The hinges** take the strut's force too: steel pins in a metal sleeve.

## What it changes

- **The dock still fits,** with the legs folded: nothing stands out in its last 12 cm.
- **The foot of the staff gets thicker.** Legs folded on the tube make it about 8 cm across from 13 to 46 cm, where it is 5 cm today. A sleeve with grooves for them could make that part of the look (#79).
- **The walking tip of #80** lies below the hinges and is not changed. That work is on a branch of its own: check it again when it is merged.
- **Rubber feet,** 12 mm across. On waxed wood or tile they grip at least half of their load, far more than the push that tips the staff, so it tips before it slides.

## Not done, and not proven

- **Rigid parts on a hard floor.** On thick carpet the feet sink, and the staff leans a little. A real knock is not 10 N for exactly a tenth of a second.
- **No CAD yet.** The sleeves, hinges, legs, struts, catch and spring need drawing, and a printed model needs trying by foot. Photographs wait for a quiet night (#93).
- **The staff's program** does not know the legs. On legs it is neither docked nor held, and no rule is needed for that.

**Your decision:** three legs as you asked, at 47.5 cm with legs of 46 cm, or four at 33.5 cm with legs of 33 cm? I would take four.

> **Status:** calculated with `python3 -m sim legs`. Nothing is drawn, built or tried.
