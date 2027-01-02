# Thermal spine: metal inside the shaft, blades through the carbon

> **G1 v1.0 · Ø76 mm spine, 160 mm blades**
> [Current G1 v1.3 drawing and version guide](THREE_FIN.md) · Measurements and conclusions below apply to the configuration shown here.

Mick's idea is a carbon shaft with a metal spine inside it. Aluminium blades stand on the spine and come out through slots in the carbon, so that the whole shaft sheds heat while the carbon keeps it stiff and cool to hold. This page works out how to carry the heat, what the slots cost, and what happens where carbon meets aluminium. The parts are drawn, as an option.

Every calculated number comes from [`sim/spine.py`](../sim/spine.py), with the blades checked against solved airflow from [`sim/airflow.c`](../sim/airflow.c):

```
python3 -m sim spine --tables      # under a second; the figure, spine.json and the tables below
python3 cad/render_spine.py        # about 20 s; the picture below, needs Blender
```

Contents: [1 Summary](#1-summary) · [2 Where it fits](#2-where-it-fits) · [3 Three ways to carry the heat](#3-three-ways-to-carry-the-heat) · [4 Heat pipes and gravity](#4-heat-pipes-and-gravity) · [5 Gen 2](#5-gen-2-195-w-at-the-top-160-w-for-the-pc) · [6 The grip](#6-the-grip) · [7 Slots and strength](#7-slots-and-strength) · [8 Carbon eats aluminium](#8-carbon-eats-aluminium) · [9 The parts](#9-the-parts) · [10 Checks](#10-how-the-numbers-were-checked) · [11 Build and test](#11-build-and-test) · [12 Limits](#12-what-is-assumed)

> **Status:** calculated and drawn, not built. No slot has been cut, no heat pipe has been tested, and nothing has been left in salt water.

---

## 1. Summary

**The idea works for Gen 1, if heat pipes carry the heat and not a solid bar.** Two copper heat pipes, 6 mm thick, lift the computer's 13 W into two rows of blades. The hottest metal reaches 40 °C in a 22 °C room, with no fan and no pump. That is the coolest shaft in this study.

![The spine: whole, cut open, and without its carbon](../cad/renders/thermal_spine.png)

*G1 v1.0 · Two banks of 160 mm blades*

| Question | Answer |
|---|---|
| Solid aluminium bar? | **No.** Heat fades to about a third within 131 mm of a 6061 bar. The computer would sit at 123 °C |
| Heat pipes? | **Yes, going up.** Two pipes carry up to 111 W upright and 30 W lying level. Upside down they carry nothing |
| Pumped water? | **It works any way up, but Gen 1 does not need it.** It saves half a degree and costs 11% of the runtime |
| Can the slots be cut without ruining the tube? | **Only with a metal collar glued in behind them.** With it the shaft is 1.8 times as stiff as before. Without it, the strips between the slots bow out and fail |
| Does the carbon keep a hand cool? | **Not by itself.** Carbon glued over warm metal is as warm as the metal. The grip is cool because no metal runs behind it |
| Does the aluminium survive next to carbon? | **Only if no current can pass between them.** Anodising alone makes it worse once it is scratched |
| Does it cool Gen 2? | **It takes a quarter of the heat.** One metre of blades sheds 88 of 355 W in silence |

**Is it worth it?** Against the [finned radiator](THERMAL_RADIATOR.md) it is 3 °C cooler, 290 g heavier and $758 dearer. Fit the radiator if the lighter staff matters more, or the spine if looks and a carbon shaft from end to end matter more. Neither is needed for the staff to work: the bare aluminium shaft reaches 49 °C, and a slow fan deals with that.

## 2. Where it fits

**A spine the full length of the shaft does not fit in a 2 in tube.** The bore is 47.6 mm. The batteries and the safety board fill it from the foot to 0.45 m, and the head's cable runs up the back. The top of the shaft has to stay free for the pan bearing's screws.

So the spine runs the length that is left, and the staff is rearranged round it:

| Height above the floor | What is there |
|---|---|
| 0.04 to 0.45 m | Batteries and the safety board, as before |
| 0.48 to 0.68 m | The computer, moved down 0.47 m, with a heat shoe against its side |
| 0.50 to 1.12 m | Two heat pipes |
| 0.69 to 0.89 m | Lower collar, eight blades |
| 0.90 m | Key switch, through plain carbon |
| 0.92 to 1.12 m | Upper collar, eight blades |
| above 1.12 m | Plain carbon: the grip |

**Heat rises, so the computer goes below the blades.** That is what lets the pipes work with gravity.

## 3. Three ways to carry the heat

Hottest metal, against the two shafts this study already had:

| Hottest metal | 13 W | 15 W | 25 W |
|---|---|---|---|
| **Thermal spine** | 40 °C | 43 °C | 54 °C |
| Finned radiator, carbon below | 43 °C | 46 °C | 59 °C |
| Bare aluminium shaft | 49 °C | 53 °C | 71 °C |

What is inside decides whether the blades get any heat to shed:

| Carrier, at 13 W | Hottest metal | Its weight, g | Its power, W | Does it work? |
|---|---|---|---|---|
| **Two 6 mm heat pipes, as drawn** | **40 °C** | 119 | 0 | Yes: upright, leaning or level. Not upside down |
| Solid 6061 bar, computer below the blades | 123 °C | 398 | 0 | No. The heat fades to 37% in 131 mm |
| Solid 6061 bar, computer in the middle of the blades | 47 °C | 259 | 0 | Nearly. But the fins then sit where the computer has to go in |
| Solid 1100 bar, computer below the blades | 103 °C | 398 | 0 | No. The heat fades to 37% in 151 mm |
| Solid 1100 bar, computer in the middle of the blades | 45 °C | 259 | 0 | Nearly. But the fins then sit where the computer has to go in |
| Pumped water, same blades | 40 °C | 210 | 3.2 | Yes, any way up. Costs 11% of the runtime |

**A solid bar loses its heat before the far end sees it.** Aluminium conducts well for a metal, but 0.4 m is a long way for heat through a strip 246 mm² across. Pure 1100 aluminium conducts a third better and gains only 20 mm of reach. Doubling the metal gains 41% more reach for twice the weight.

**A heat pipe moves heat as steam.** Water boils at the warm end, condenses at the cool end and soaks back through a wick. Over this length it conducts [over a hundred times better than aluminium](https://www.electronics-cooling.com/2016/08/design-considerations-when-using-heat-pipes/) of the same size.

![Temperature up the shaft, and what each kind of pipe can lift](figures/thermal_spine_heat.svg)

*G1 v1.0 · Thermal estimates*

## 4. Heat pipes and gravity

The wick has to pull the water back to the hot end. If the hot end is at the bottom, gravity helps. If it is at the top, the wick must lift the water, and a wick can lift only so far.

| Watts for one pipe, 200 mm long | Ordinary 8 mm pipe | Ordinary 6 mm pipe | 8 mm pipe made for lifting |
|---|---|---|---|
| Upright, hot end below | 128 | 77 | 54 |
| 45°, hot end below | 110 | 66 | 50 |
| 10°, hot end below | 78 | 47 | 42 |
| Level | 68 | 41 | 40 |
| 10°, hot end above | 58 | 35 | 37 |
| 30°, hot end above | 38 | 23 | 32 |
| 45°, hot end above | 26 | 16 | 29 |
| Upright, hot end above | 8 | 5 | 25 |
| **Height the wick can lift water** | **228 mm** | **228 mm** | **545 mm** |

These follow [one maker's published tests](https://celsiainc.com/heat-sink-tech-tips/heat-pipe-performance-vs-angle-of-orientation/) at 200 mm: 127 W, 68 W and 8.3 W. Longer pipes carry less, in proportion to their length.

**For Gen 1 this is comfortable.** Upright, the two pipes could carry eight times what they are asked to. Carried level, twice. One pipe alone is enough while the staff stands, so the second is a spare. **Turned upside down they stop at once**, and the computer then has only its own slow-down to protect it. Nobody uses a staff that way, but someone will put it in a car that way with the computer on.

**For Gen 2 it is the end of the idea.** There the heat is in the crown and would have to go down, against gravity all the way:

| Heat brought down by | Ordinary 8 mm pipe, W | 8 mm pipe made for lifting, W |
|---|---|---|
| 0.15 m | 46 | 56 |
| 0.20 m | 10 | 29 |
| 0.25 m | **dry** | 17 |
| 0.30 m | **dry** | 11 |
| 0.40 m | **dry** | 5 |
| 0.50 m | **dry** | 1 |

An ordinary pipe dries out a hand's length below the crown. A pipe made for lifting reaches the upper blades with 11 W, against 195 W to move. Makers give the same warning: about [30 cm is the most a copper and water pipe is asked to lift](https://www.1-act.com/thermal-solutions/passive/heat-pipes/heat-pipes-101/).

## 5. Gen 2: 195 W at the top, 160 W for the PC

Gen 2 has a 3 in shaft, so its blades are bigger: sixteen of them, Ø102 over the tips. Leaving out a hand-hold and the base, about one metre can carry them.

| 1 m of sixteen blades, Ø102 over the tips | W at 48 °C | W at 60 °C | Share of the head's 195 W | Share of all 355 W |
|---|---|---|---|---|
| **Silent, all blades one temperature** | **88** | 140 | 45% | 25% |
| Fan sending 3 L/s up the slots, 1 m/s | 98 | 148 | 50% | 28% |
| Fan sending 6 L/s up the slots, 2 m/s | 124 | 186 | 64% | 35% |
| Fan sending 9 L/s up the slots, 3 m/s | 145 | 216 | 74% | 41% |
| Silent, fed from the top by a solid 6061 bar of 3 cm², 0.8 kg | 11 | — | 5% | 3% |
| Silent, fed from the top by a solid 6061 bar of 10 cm², 2.7 kg | 20 | — | 10% | 6% |
| Silent, fed from the top by a solid 6061 bar of 20 cm², 5.4 kg | 28 | — | 14% | 8% |

**Moving the heat is the easy part. Giving it to the air is not.**

- **A pump small enough to hide does the moving.** All 355 W need 0.67 litres of water a minute, warmed by 8 K. In a loop of 6 mm bore that takes 4 kPa of pressure. A [quiet 12 V pump of 48 g and 3.2 W](https://download.alphacool.com/datasheet/ENG_13289_Alphacool_DC-LT_2600_Ultra_low_noise_ceramic_-_12V_DC_datasheet.pdf) has some to spare. The water weighs 90 g.
- **A shaft has too little surface.** To shed 355 W in silence at 48 °C it would need 4.0 m of blades. At 60 °C, too hot to hold for long, still 2.5 m.
- **So a loop takes 88 W off the crown at best.** The crown's own air then falls to 55% of the [16 litres a second](HOLODECK_HIRES.md#7-what-4k-asks-of-the-staff) it needs today. That is a real gain in noise, and the only one on offer.

**What the loop costs:** hoses that turn with the head, cold plates inside three projectors that were not made for them, and water above mains-fed electronics. Copper and aluminium must not share the water either, or they corrode each other, so every wetted part should be aluminium, or the water needs an inhibitor.

**Leave the PC out of the shaft.** Its 160 W belong at the bottom, in the base, with their own large slow cooler. If it must use the blades, the pipes at least run the right way: an 8 mm pipe carries about 84 W up 0.9 m.

**Air through the shaft is the plainer answer.** 195 W warm 17 litres of air a second by 10 K. Down a 3 in shaft with a quarter of its bore filled that is 5.8 m/s and 70 Pa, which one good 60 to 80 mm fan in the base can do. It is not silent.

## 6. The grip

The brief hoped that the carbon would insulate the hand. **It does not.** The wall is 1.6 mm thick and epoxy lets heat through sideways well enough:

| A hand round the shaft at 13 W | Surface | Heat into the palm |
|---|---:|---:|
| Carbon glued over the warm collar | 40 °C | 912 W/m² |
| Carbon with 3 mm of air behind it | 31 °C | 55 W/m² |

The first row is what a hand feels on warm metal, near enough. The second is a grip that feels like nothing.

**So the rule is that no metal runs behind the grip.** Along its own length carbon hardly conducts. 30 mm past the last collar a third of the warmth is left, at 60 mm 13%, and at 90 mm 5%. The grip starts well above that.

## 7. Slots and strength

Sixteen slots, 2.4 mm wide and 160 mm long, in two rows of eight. The case is the usual one: someone leans on the crown with 200 N while the foot is held.

| Check | Result | Limit or comparison |
|---|---|---|
| Wall lost to eight slots | 12% | Stiffness falls by the same share |
| Bending stiffness with the collar bonded in | 1.78× | The whole carbon tube is 1 |
| Bending stress at the lower row, 200 N on the crown | 62 MPa | 95 MPa at the dock's mouth, where the tube is whole |
| Strip between slots, nothing behind it, bows at | **43 MPa** | **Fails** below the 62 MPa it has to carry |
| The same strip glued to the collar | 123 MPa or more | 2.0 times what it carries |
| Twist stiffness of one row: whole, slotted, collar | 4,632 · 556 · 22,050 N·m/rad | Slots alone leave 12%. The collar gives it back |
| Stress peak beside a slot, and beside the key's round hole | 1.06× and 5.1× | 65 and 209 MPa. The key's hole is the worse one |
| Pull across the fibres at a slot's end | 37 MPa | Too much for the resin alone: hence the hoops of fibre |
| Glue round the collar, warm and at −10 °C | 7 and 12 MPa | 31 MPa |
| Epoxy in a slot, warm and at −10 °C | 14 and 25 MPa | Too near 31 MPa: use silicone there |
| A 200 N knock on a blade's tip | 150 MPa | 276 MPa, yield of 6061-T6 |

- **Losing 12% of the wall is not the danger.** Between two slots stands a strip of carbon 17 mm wide, 1.6 mm thick and 160 mm long. Pushed from its ends it bows out sideways at two thirds of the load it has to carry.
- **The collar stops that, and more than pays for the slots.** Glued to every strip, it holds them flat. Slots without a collar behind them should stay under 95 mm.
- **A slot along the shaft hardly raises the stress. A round hole does.** Most of the fibres run past a long slot undisturbed. Beside the key's 16 mm hole the stress is five times higher. That hole is why the key sits between the rows, away from the slots.
- **The slot ends want to split.** The fix is fibre that runs round the tube. The tube has to be ordered with hoop or ±45° layers in its wall, not only lengthwise ones. If the maker cannot say what is in it, wrap a band of thin carbon tow round the shaft past each end of the slots.
- **Cut the slots before the collar goes in**, wet, with a diamond tool that leaves round ends. Wear a mask: the dust is bad for lungs and shorts out electronics.

## 8. Carbon eats aluminium

**Carbon fibre conducts, and in salt water it makes aluminium dissolve.** Sweat and winter salt are enough. The current was [measured at about 58 µA for each cm² of carbon laminate](https://pmc.ncbi.nlm.nih.gov/articles/PMC8927304/) joined to an equal area of aluminium. Cutting slots makes it worse, because the cut edge is all bare fibre ends: 83 cm² of them here.

| Slotted shaft, always wet with salt water | Aluminium lost where it is bare |
|---|---|
| Bare carbon edges, bare blades | 0.10 mm a year, spread over every blade |
| Bare carbon edges, anodised blades with one 1 cm² scratch | **66 mm a year, all of it at the scratch**: through a blade in 11 days |
| Edges sealed but for 2%, the same scratch | 1.3 mm a year |
| The same, kept indoors and damp 1% of the time | 0.013 mm a year |
| **No metal path between carbon and aluminium** | **None, wet or not** |

**Anodising the blades and stopping there is a trap.** The coat protects every spot but the one where it is scratched, and the whole current then goes through that spot.

What protects the shaft, in order of importance:

1. **No metal path.** The blades, collars, pipes, shoe and its two screws are all one piece of metal to a current. One bare screw through the carbon joins the lot. So the screws pass through plastic sleeves, and the collar's glue has 0.1 mm glass beads in it that keep the metal off the fibres. A layer of thin glass cloth inside the bore does the same job and is what aircraft use.
2. **An ohmmeter.** Once the glue has set, measure from any blade to the bare end of the carbon. Over a million ohms is a pass. Do it again after a year. It is the only item on this list that can be tested.
3. **Sealed edges.** Two coats of epoxy on every cut slot, before the blades go in.
4. **Hard anodising, 50 µm.** It is there for wear, and to slow things down if the first three fail. The usual thin anodising [cut the current by only a tenth](https://pmc.ncbi.nlm.nih.gov/articles/PMC8927304/) in the same tests.
5. **Silicone round each blade.** It keeps water out and gives when the metal grows.

A glass layer is not a cure by itself. [In one long test](https://iopscience.iop.org/article/10.1149/2.0611510jes) the aluminium still corroded wherever water bridged the glass and something else, such as a bolt, closed the circuit.

## 9. The parts

![Assembly, section and one blade in its slot](../cad/drawings/thermal_spine.svg)

*G1 v1.0 · Spine section*

[Collar drawing](../cad/drawings/thermal_spine_collar.svg) · [blade](../cad/drawings/spine_blade.svg) · [heat shoe](../cad/drawings/spine_shoe.svg) · [slotted tube](../cad/drawings/spine_tube.svg) · [collar STL](../cad/stl/thermal_spine_collar.stl) · [collar source](../cad/scad/thermal_spine_collar.scad)

<!-- table: spine parts -->
| Item | Qty | Source | $ each | g each | Size, mm | Notes |
| --- | ---: | --- | ---: | ---: | --- | --- |
| Carbon shaft, cut to 1318 and slotted | 1 | [DragonPlate](https://dragonplate.com/carbon-fiber-roll-wrapped-twill-tube-1875-id-x-72-gloss-finish) | 563.26 ᵉ | 491.1 | dia 50.8 x 1318 | 263.26 for the 72 in tube, listed, and about 300 for sixteen slots and ten holes |
| Collar | 2 | Machine shop, by quote | 225.00 ᵉ | 178.2 | dia 47.3 x 200 | Wire cut, hard anodised |
| Blade | 16 | SendCutSend | 4.00 ᵉ | 13.7 | 16.24 x 2 x 160 | Laser cut from 2 mm sheet, edges rounded at home, hard anodised as one lot |
| Heat shoe with two bores | 1 | Machine shop, by quote | 75.00 ᵉ | 50.1 | as the heat shoe | Replaces the heat shoe |
| Hard anodising, one lot | 1 | Machine shop, by quote | 100.00 ᵉ | 0 | — | Collars, blades, shoe and switch saddles together, so that the black matches |
| Two heat pipes, copper and water, sintered wick | 1 | [MyHeatSinks](https://myheatsinks.com/standard-heat-pipe/) | 50.00 ᵉ | 119 | dia 6 x 600 | Made to length by the makers. One alone carries 13 W, so the other is a spare |
| Epoxy with glass beads, silicone, sleeves, nut plates | 1 | several | 164.02 ᵉ | 41 | — |  |
| **Total** |  |  | **1,466** | **1,277** |  |  |
<!-- end -->

ᵉ estimate. The rest are listed prices.

Against the other two shafts, in the legless Balanced build without its dock:

<!-- table: spine -->
| Shaft | Shaft and cooling, g | Staff, kg | CG, m | CG below the grip, m | Wrist torque at 30°, N·m | Swing inertia, kg·m² | Hottest metal at 13 W, °C | Parts, $ |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| Bare aluminium, as it is | 964 | 4.04 | 0.95 | 0.26 | 5 | 1.43 | 49 | 4,158 |
| [Finned radiator](THERMAL_RADIATOR.md), carbon below | 987 | 4.07 | 1.00 | -0.05 | 1 | 1.20 | 43 | 4,776 |
| **Thermal spine** | 1,277 | 4.36 | 0.95 | 0.26 | 6 | 1.46 | 40 | 5,534 |
<!-- end -->

**The spine keeps the hand near the balance point no better than the bare shaft does.** The computer moves down, which helps, but the grip has to stay above the blades. The radiator lets the grip go lower.

### Assembly

1. Have the tube slotted and drilled. Wind three turns of tow round it just past each end of each row. Seal every cut edge, twice.
2. Try a blade in each groove of both collars, dry. There should be 0.1 mm on each side of its foot for glue. Take the blades out again: the collars go in without them.
3. Coat the bore with epoxy and glass beads. Slide in the lower collar, then the upper one, each with its grooves behind the slots. Push slips of waxed 2 mm sheet through four slots into the grooves to line it all up while the glue sets.
4. Push each blade in through its slot, with thermal epoxy on its foot and silicone where it passes the carbon.
5. Solder both heat pipes into the shoe's nickel-plated bores, below 140 °C. Join the battery stack, the safety sled and the computer's sled by their short cables, on the bench. Then slide shoe, pipes, computer and battery up from below as one train, with thermal grease where the pipes pass through the collars. They come out the same way.
6. Fix the shoe through the carbon, with the two screws in their sleeves:

<!-- table: spine fasteners -->
| Step | Joint | Screw | Qty | Into |
|---:|---|---|---:|---|
| 1 | Spine shoe, through the carbon | M4 × 12 countersunk | 2 | tapped 6061 |
<!-- end -->

7. Take out the ohmmeter.

**The blades do not come out again.** A bent one is straightened, or cut off and lived with. The knock in section 7 leaves a margin of 1.8, so it takes a real fall.

## 10. How the numbers were checked

- **Blades.** Six new cases were solved with the airflow program: blades 160, 400 and 1000 mm long, on both shafts. Air took 6 to 17% more heat than the quick formula says, so the tables here are on the careful side.
- **Heat pipes.** The model has two unknowns, wick strength and lifting height. With them it gives back the maker's three tests to within 1%. The heights and lengths in the second table are carried over from those, not measured.
- **Solid bar.** The formula is the textbook one for a long fin. A sum in 4,000 steps along the bar gives the same answer.
- **Slots.** Bending and twist use textbook formulas for tubes, open strips and orthotropic plates. Nobody has run a finite element model of this shaft.
- **Corrosion.** The rate is Faraday's law with the measured current. It is right about which case is worst. The millimetres are rough.
- **Shapes.** The parts are closed solids and do not run into each other or into the staff. [`tests/test_cad_spine.py`](../tests/test_cad_spine.py) checks this.

## 11. Build and test

**Build the inside first, on the bench. It costs about $70 and needs no carbon.**

1. Clamp two 6 × 600 mm heat pipes to a block with a 13 W resistor on it, and to a piece of finned aluminium at the other end. Measure both ends upright, level and upside down. If upright the ends differ by more than 5 K, the pipes are bad or badly clamped.
2. Order one short length of the tube and slot it. Load it end on, with and without a collar. The strips should bow out without it, at about 43 MPa.
3. Stand the slotted piece in salt water for a month, with a blade glued in and the ohmmeter reading noted. Scratch the blade first.
4. Only then have the long tube slotted.

## 12. What is assumed

- **Still air at 22 °C, and black blades.** The same as on the [radiator page](THERMAL_RADIATOR.md#11-what-is-assumed).
- **The computer's 13 W** is from data sheets.
- **All blades in a row are as warm as their collar.** With 2 mm blades 13 mm tall the difference is under half a degree.
- **The carbon** is taken as roll-wrapped twill: 70 GPa along it, 25 GPa round it and 5 GPa in shear. The seller does not publish the lay-up.
- **Two pipes find two bores in each collar, blind.** Countersink the lower end of each bore, and try the collars on the pipes before they are glued in.
- **The pipes are 600 mm long,** the longest that a maker lists. They stop 4 mm short of the upper blades' tops.
- **The pipes are bent nowhere and flattened nowhere.** Each bend costs a few per cent.
- **Machining prices are estimates**, not quotes. Slotting carbon is work that few shops take, so that one is the least certain.
