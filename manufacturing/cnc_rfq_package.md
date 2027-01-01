# Machined parts: request for quotation

**Status: ready to quote, not ready to cut.** Eleven different parts, 31 pieces with spares. Two things come first:

1. **Bench test passed.** Gate [R4](../docs/BUILD_AND_COMMISSIONING_MANUAL.md#stage-0-bench-rig) decides whether the projector and its filter are usable at all. No metal before that.
2. **The carbon tube measured.** Five parts fit in it or on it, and its size is not certain enough to guess.

Sizes and tolerances of every part: [`cnc_parts_schedule.csv`](cnc_parts_schedule.csv). It is generated from the CAD by `python3 -m manufacturing --write`.

## What to order, and when

<!-- table: lots -->
| Lot | Parts | Pieces, with spares | When | Estimate |
| --- | --- | ---: | --- | ---: |
| A | Head base, pan spindle, trunnion pin | 4 | After the bench test | $300 |
| B | Dock base, steel | 1 | With lot A, from a laser or waterjet service | $95 |
| C | Projector cradle | 1 | After the projector's pin holes have been measured | $130 |
| D | Switch saddles | 2 | After both switches have been measured | $60 |
| E | Spine shoe, collars, blades, ferrule, dock socket | 23 | After the tube has been measured | $777 |
<!-- end -->

Prices are estimates for one-off quantities from low-cost shops. A US shop may ask two to three times as much. The wire-cut collars are the least certain: $300 to $900 for the pair.

## What to send for each part

- The [STEP file](#step-files) from [`cad/step`](../cad/step). **For flat parts, the DXF file** in [`cad/dxf`](../cad/dxf): dock base, spine blades, crown fins.
- The PDF or SVG drawing from [`cad/drawings`](../cad/drawings). It carries the tolerances, which a STEP file does not.
- Its row of the schedule: datums, geometry, threads, finish and masking.

Text for the request:

> Material 6061-T6 with certificate. Drawing governs over model. Untoleranced sizes ISO 2768-m. Fits marked g6, h7 and H7 to ISO 286, measured **after** finishing. Masked areas bare, as listed. Tapped holes 6H, full thread to the depth given. Deburr all edges 0.2 to 0.5. Please report the measured size of every toleranced diameter.

**Ask in writing about fits.** An instant quote without a drawing is cut to about ±0.13 mm ([Xometry's default](https://www.xometry.com/resources/machining/what-every-designer-needs-to-know-about-cnc-part-tolerances)). A bearing seat needs 0.016 mm.

## The fits that matter

<!-- table: fits -->
| Part | Feature | Finished size, mm | If it is wrong |
| --- | --- | --- | --- |
| Pan spindle | Lower bearing seat, 40 g6 | 39.975 to 39.991 | The head wobbles or the bearing binds |
| Pan spindle | Upper bearing seat, 45 g6 | 44.975 to 44.991 | The same |
| Trunnion pin | Journal, 8 g6 | 7.986 to 7.995 | Backlash in the tilt axis |
| Projector cradle | Two pin holes, 2 H7, 30.5 apart | 2.000 to 2.010 | The scanner sits off the pan axis |
| Thermal spine collar | Outside, after the coat | 47.275 to 47.325 | It will not enter the tube, or the glue is too thick |
| Dock socket | Bore | 51.500 to 51.600 | The staff sticks or rocks |
<!-- end -->

## Anodising

- **Hard coat grows.** At 50 µm, a diameter gains about 50 µm and a bore loses the same ([Aluminum Anodizers Council](https://cdn.ymaws.com/anodizing.site-ym.com/resource/resmgr/Docs/Technical_Bulletin_2-05_Hard.pdf)). That is three times a g6 band. Mask every bearing seat. The collar's outside is given as a finished size.
- **Threads.** NASA's process does not hard-coat them ([PRC-5006](https://www.nasa.gov/wp-content/uploads/2023/03/prc-5006-current.pdf)). Mask them, or cut them afterwards.
- **Sharp edges get almost no coat.** Round them first.
- **One lot.** Collars, blades, shoe and saddles go in the bath together, so that the black matches. The shop charges per lot, about $100.
- **It is not insulation.** Hard coat is scratched too easily to keep carbon and aluminium apart. [The glue layer does that](cfrp_tube_and_galvanic_spec.md).

## Measure these before ordering

| Measure | Why | Then |
|---|---|---|
| Carbon tube, bore at both collar positions | Sold at ±0.15 mm. The glue gap is only 0.15 on the radius | Order the collar's outside at the smallest bore less 0.30, finished |
| Carbon tube, outside, at both ends | Sold at ±0.5 mm | Dock socket's bore: largest outside plus 0.7. Camera ring's socket: outside plus 0.3 |
| Projector's two locating holes | The drawing is the maker's, but the part may differ | Pin pitch on the cradle |
| Thread of the key switch and the stop button | Taken as M16 × 1. Neither maker's drawing was found | Thread in the saddle |
| Bearings, bore and outside | Cheap bearings vary | Seats, if they are out of class |

Tolerances of the tube are from [Rock West's sheet](https://www.rockwestcomposites.com/media/downloads/RW-PS-071-Stock-Tube-Tolerance-Sheet.pdf). DragonPlate publishes none.

## The crown that stands still

An option, in place of the head base, the spindle and the projector cradle: [what to order and what to leave out](../procurement/orders/crown/README.md). Schedule: [`crown_cnc_schedule.csv`](crown_cnc_schedule.csv).

<!-- table: crown -->
| Part | Stock | Pieces, with spares | When | Estimate |
| --- | --- | ---: | --- | ---: |
| Crown projector cradle | 6061-T6 bar, Ø3.25 in | 1 | After the projector has been measured | $150 |
| Crown sensor deck | 6061-T6 plate, Ø6 in × 3/8 | 1 | With the cradle | $70 |
| Crown fin | 304 stainless sheet, .074 in | 5 | First | $45 |
| Crown fin for the cables | 304 stainless sheet, .074 in | 2 | With the other fins, from one sheet | $18 |
<!-- end -->

- **Fins:** the drawing says 2.0 mm. [SendCutSend](https://sendcutsend.com/stainless-steel) sells 304 in .074 in, 1.88 mm, and then .100 in. Take the thinner one: [the crown stays stiff enough](../docs/OPEN_CROWN.md#2-what-a-fin-looks-like).
- **Their countersinks are yours to make.** The shop does [not countersink steel](https://sendcutsend.com/services/countersinking/). Use a 90° cutter, slowly, with oil: this steel hardens under a blunt tool.
- **Cradle:** the same pins and back wall as the one for the turning head. A shop that has quoted for one can quote for the other.

## Hard to buy

- **Collars.** A wire cut 200 mm tall is beyond many machines. Ask for the height first. Fallback: two 100 mm lengths per collar, pinned in line, at some loss of strength at the joint.
- **Dock base.** SendCutSend stops at 1/2 in steel. OSH Cut and Xometry list up to 1 in. Fallback: two 5/16 in discs.
- **Tapped M16 × 1.** An unusual tap. The shop may prefer to cut it on the lathe.

## STEP files

There is one for each of the fourteen parts that a shop makes, in [`cad/step`](../cad/step). Holes are true cylinders of their nominal size, countersinks are true cones, and nothing is made of flats. Format: AP214, millimetres, one solid each.

```
python3 -m cad.step                       # write the files again after a change
python3 -m cad.step_check cad/step/*.step # read them back and measure them
```

- **Open one yourself before you send any.** No CAD program has opened these files: none is installed on the computer that wrote them. Any free viewer will do. Look for 1 solid, and measure one bore.
- **What was checked:** a second program, which shares no code with the first, reads each file. Every outline closes, every edge joins two faces, every curve lies on both within 0.0001 mm. The volume agrees with [`cad/manifest.json`](../cad/manifest.json) to 0.3%, and the rest is the flats of the mesh: with finer flats the difference shrinks as it should.
- **Threads are plain holes** of the tapping size. The drawing and the schedule name the thread.
- **Fits are at nominal size.** A 40 g6 seat is 40.000 in the file. The collar's outside is 47.325, its upper limit. The drawing and the schedule govern.
- **The crown fin is 2.0 mm thick in the file,** as in its drawing, and 1.88 mm as the shop sells it.
- If a shop cannot open them, its own CAD service can redraw the parts from the drawings.

## Inspect on arrival

Gate [M1](../docs/BUILD_AND_COMMISSIONING_MANUAL.md#stage-1-mechanical) in the bench runner. Check every size in the schedule's `critical_features` with the tool in `inspect_with`. Reject a spindle whose seats are out: nothing later corrects it.
