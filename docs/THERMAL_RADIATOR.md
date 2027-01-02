# Finned radiator: the computer's heat out at the top of the shaft

> **G1 v0.9-R · Alternative radiator**
> [Current G1 v1.3 drawing and version guide](THREE_FIN.md) · Measurements and conclusions below apply to the configuration shown here.

Mick's idea is a set of metal fins round the shaft near the crown. This page works out which way the fins should run, how much heat they shed, and what else changes if they are fitted. The part is drawn, but it is an option. The standard builds do not have it.

Every calculated number comes from [`sim/thermal.py`](../sim/thermal.py), checked against solved airflow from [`sim/airflow.c`](../sim/airflow.c):

```
python3 -m sim thermal --tables    # about 10 s; figures, radiator.json and the tables below
```

Contents: [1 Summary](#1-summary) · [2 What has to be cooled](#2-what-has-to-be-cooled) · [3 Which way the fins run](#3-which-way-the-fins-run) · [4 The whole shaft](#4-the-whole-shaft) · [5 Carbon below](#5-carbon-below-the-radiator) · [6 The projector](#6-keep-the-projector-out-of-it) · [7 Gen 2](#7-gen-2-268-w) · [8 The part](#8-the-part) · [9 Checks](#9-how-the-numbers-were-checked) · [10 Build and test](#10-build-and-test) · [11 Limits](#11-what-is-assumed)

> **Status:** calculated and drawn, not built. No fin has been cut and no temperature has been measured.

---

## 1. Summary

**Run the fins up the shaft, and fit the radiator if you want a silent staff with a cool grip.** Sixteen vertical fins, cut into a 281 mm aluminium section under the camera ring, carry away the computer's 13 W in still air. The hottest metal reaches 43 °C in a 22 °C room.

![Hottest metal and weight for seven shafts](figures/radiator_thermal_compare.svg)

*G1 v0.9-R · Heat comparison*

| Question | Answer |
|---|---|
| Vertical fins or rings? | **Vertical.** They shed 0.65 W for each degree. Rings of the same size shed 0.46, and plain tube 0.33 |
| Is Gen 1 cooled without a fan? | **The computer is:** 43 °C at 13 W and 46 °C at 15 W. **All 25 W is not:** it would reach 59 °C. It never has to, because the rest is made in the head, the camera ring and the foot |
| Can the shaft below be carbon again? | **Yes, but it saves no weight.** Radiator and carbon tube weigh 917 g together. Today's aluminium tube weighs 907 g |
| Does the projector stay under 35 °C? | Only if its heat stays out of the collar. The collar itself is at 43 °C |
| Does it cool Gen 2? | **No.** It sheds 17 W of 268 W before it is too hot to hold |

Two results were not expected:

1. **Today's bare shaft is warmer than this study said before.** The earlier figure was 21 K above the room at the heat shoe. It is about 27 K, or 49 °C, which is just over the 48 °C limit for metal held in the hand. The old sum spread the heat evenly round the tube, but the shoe touches only one side of a thin wall. [BOM_AND_WEIGHTS.md](BOM_AND_WEIGHTS.md#3-shaft-materials) and [ARCHITECTURE.md](ARCHITECTURE.md#55-heat) now carry the corrected figure.
2. **The best thing the radiator does for handling is free the middle of the shaft.** The computer moves up into the collar, so the grip can go 250 mm lower, nearer the balance point. Holding the Balanced staff at a 30° lean then takes 12 N·m instead of 22.

**Is it worth it?** It adds about $620 to the Balanced build, most of it for one machined part. If the small fan inside is acceptable, the bare shaft with a wrapped grip does the job. Buy the collar for silence, for a cool grip, or because you want some machined metal on the staff that earns its place.

## 2. What has to be cooled

| Heat | Watts | Where it goes |
|---|---:|---|
| Compute module | 7.0 | Through the heat shoe into the shaft wall |
| Accelerator, fan, regulators | 5.8 | Into the air of the compute bay, then the wall |
| **The compute bay** | **13** | **This is what the radiator is for** |
| Projector and video board | 5.5 | The head, which turns and touches the shaft only through bearings |
| Cameras, lamps, drives, distance sensors | 8.6 | The camera ring and head |
| Safety board and relay | 0.8 | The foot |

The sums below use 13 W, 15 W for a busier computer, and 25 W as if everything went through the collar. All of it goes through the shoe, which is the severe case. If the fan carries 6 W of it round the bay instead, the collar is 2 K cooler and the bare shaft 3 to 4 K cooler.

**How hot may it get?** The limits for metal in [IEC 62368-1](https://japan.ul.com/wp-content/uploads/sites/27/2014/06/1_techbrief_touchtemp.pdf) depend on how long it is touched: 48 °C beyond a minute, 51 °C up to a minute, 60 °C up to ten seconds, and 70 °C for a brush. The goals here are a little stricter: under 45 °C for metal that is held, and never over 48 °C.

**To switch the fan off for good, two more parts need a path to the metal.** The sled as drawn clamps only the processor to the shoe. The accelerator and the regulators rely on moving air, so each needs its own thermal pad.

The hand gives out before the chip. The shoe is at 43 °C, and the compute module [slows itself down](https://pip-assets.raspberrypi.com/categories/685-app-notes-guides-whitepapers/documents/RP-009520-WP-1-Thermal%20modelling%20of%20Raspberry%20Pi%20Compute%20Module%205.pdf) only when its own silicon gets far hotter than that.

## 3. Which way the fins run

The finned length alone, all at one temperature:

| 200 mm of shaft, 20 K above the room | Gap, mm | Metal in air, cm² | h by air, W/m²K | Fin efficiency | By air, W/K | Radiated, W/K | Resistance, K/W | Weight, g |
|---|---|---|---|---|---|---|---|---|
| **Vertical fins, 16** | 8.2 | 1,095 | 3.3 | 99.8% | 0.36 | 0.29 | 1.55 | 393 |
| Ring fins, 12 | 16.0 | 924 | 2.0 | 99.8% | 0.18 | 0.28 | 2.15 | 343 |
| Ring fins, 26 | 5.9 | 1,621 | 1.2 | 99.9% | 0.20 | 0.29 | 2.03 | 522 |
| Plain tube at the slots' floor, Ø52 | — | 327 | 4.5 | — | 0.15 | 0.18 | 3.05 | 190 |
| Plain tube at the fin tips, Ø76 | — | 478 | 4.5 | — | 0.21 | 0.26 | 2.11 | — |

**Vertical fins make sixteen small chimneys.** Air enters at the bottom of each slot, warms, and rises out through the open neck.

**Ring fins stop it.** Air slides up past their rims and hardly enters the gaps. In the airflow runs, 34 rings shed *less* heat to the air than a plain tube as wide as their rims, with four times its surface. Rings suit a horizontal pipe. [Published studies](https://eprints.staffs.ac.uk/8974/7/Optimisation_of_horizontal_annular_finne.pdf) of them mostly mean that case. On an upright staff they add weight and catch dust.

**Nearly half the heat leaves as radiation.** That is why the finish matters. Black anodising radiates [0.83 to 0.86](https://eta-publications.lbl.gov/publications/spectral-emissivity-anodized-aluminum) of the possible maximum, and bare metal under a tenth. The slots do not add much here, because a fin mostly radiates at the next fin. What counts is the outline.

**Fin efficiency can be ignored.** It is over 99%: a 12 mm fin of 2 mm aluminium is as warm as its root. Thinner fins would lose nothing to heat flow. Their thickness is set by the 1 mm edge radius a hand needs.

### How many

| Vertical fins | Slot at its floor, mm | Depth to width | By air, airflow model, W/K | By air, formula, W/K | With radiation, W/K | Weight, g |
|---|---|---|---|---|---|---|
| 8 | 18.4 | 0.7 | 0.27 | 0.25 | 0.52 | 292 |
| 12 | 11.6 | 1.0 | 0.32 | 0.31 | 0.59 | 342 |
| **16** | 8.2 | 1.5 | 0.37 | 0.36 | 0.65 | 393 |
| 20 | 6.2 | 1.9 | 0.38 | 0.39 | 0.68 | 444 |
| 24 | 4.8 | 2.5 | 0.36 | 0.38 | 0.68 | 495 |
| 30 | 3.4 | 3.5 | 0.32 | 0.31 | 0.61 | 571 |

Twenty fins shed the most, but only 5% more than sixteen. Sixteen leaves a slot that an ordinary 8 mm end mill can cut in one pass. Past twenty the slots choke: they become too narrow for the air to move.

### How long and how tall

| 16 fins, one size changed | Heat shed, W/K | Weight of the finned length, g | W/K per kg |
|---|---|---|---|
| Length 120 mm | 0.42 | 236 | 1.80 |
| Length 150 mm | 0.51 | 295 | 1.73 |
| **Length 200 mm** | 0.65 | 393 | 1.64 |
| Length 250 mm | 0.78 | 492 | 1.58 |
| Fin height 8 mm | 0.51 | 324 | 1.57 |
| **Fin height 12 mm** | 0.65 | 393 | 1.64 |
| Fin height 16 mm | 0.77 | 462 | 1.67 |

Taller fins would work better for their weight. They stop at 12 mm because that makes the collar flush with the 76 mm camera ring. Length is held to 200 mm by the computer, which has to fit inside, and by a foot of stock.

[Slanted fins](https://www.mdpi.com/1996-1073/9/6/391) did up to 30% better than straight ones in one set of tests. They would need a machine that turns while it cuts, so they are not drawn.

## 4. The whole shaft

The fins are only part of the path. Heat first has to spread from a shoe that covers a third of the bore.

| Shaft, 1.32 m | Weight, g | Shoe to room, K/W | Heat shoe above the room, K, at 13 / 15 / 25 W | Hottest metal, °C, at 13 / 15 / 25 W | Watts at 45 °C | Watts at 48 °C |
|---|---|---|---|---|---|---|
| Bare aluminium, 2 × 0.065 in | 907 | 2.1 | 27 / 31 / 50 | 49 / 53 / 71 | 11 | 12 |
| Bare aluminium, 2 × 0.049 in | 689 | 2.3 | 30 / 35 / 56 | 52 / 57 / 77 | 10 | 11 |
| Bare carbon, 2 × 1/16 in | 507 | 9.5 | over 100 / over 100 / over 100 | over 100 / over 100 / over 100 | 2 | 2 |
| **Vertical fins, carbon below** | 917 | 1.6 | 21 / 24 / 38 | 43 / 46 / 59 | 14 | 17 |
| Ring fins, carbon below | 867 | 2.1 | 27 / 31 / 49 | 49 / 53 / 70 | 11 | 12 |
| Same collar without fins, carbon below | 714 | 2.5 | 33 / 38 / 58 | 55 / 59 / 80 | 9 | 10 |
| Vertical fins, aluminium below | 1,244 | 1.4 | 18 / 21 / 33 | 40 / 42 / 54 | 17 | 20 |
| Vertical fins, thin aluminium below | 1,066 | 1.4 | 19 / 21 / 33 | 40 / 43 / 54 | 17 | 19 |
| Plain aluminium top half, carbon below | 702 | 2.3 | 29 / 33 / 53 | 51 / 55 / 75 | 10 | 12 |

- **Vertical fins are the only option under 48 °C at 13 W.** With carbon below, the margin is 5 °C.
- **It depends on the room.** The same staff reaches 46 °C in a 25 °C room and 51 °C in a 30 °C room. In hot weather let the fan run, or let the computer slow down.
- **Ring fins end up where the bare tube is.** They would be cheaper to turn, but they weigh nearly as much as the vertical ones.
- **Aluminium below helps by 3 °C**, because the lower tube then sheds 3 W too. It also warms the grip again, and adds 327 g.
- **All 25 W is too much for any of them.**

![Section through the collar, and temperature against height](figures/radiator_section.svg)

*G1 v0.9-R · Radiator section*

## 5. Carbon below the radiator

**Heat no longer stands in the way.** Bare carbon would pass 100 °C at the shoe. Below a radiator it carries only 0.7 W. At the middle of the grip the tube is within 1 °C of the room.

**But the weight does not come back.** The collar is 281 mm of thicker, finned metal, and it uses up what the carbon saves:

| Shaft | Weight | Against today |
|---|---:|---:|
| Balanced, today: 0.065 in aluminium | 907 g | |
| Light, today: 0.049 in aluminium | 689 g | |
| Radiator and carbon | 917 g | 10 g more than Balanced, 228 g more than Light |
| Radiator and 0.065 in aluminium | 1,244 g | 337 g more than Balanced |

[Section 9 of BOM_AND_WEIGHTS.md](BOM_AND_WEIGHTS.md#9-the-finned-radiator-an-option) has every build with and without it. The staff gains 0.24 kg in the Light build and stays the same in the others.

What does improve is where the hand goes. Today the grip has to sit above the computer, at 1.21 m, because the shaft beside it is warm. With the computer inside the radiator the grip moves to 0.95 m.

**If weight is the only goal, neither is needed.** A carbon tube with the thin aluminium of the Light build as its top half would weigh 702 g and reach 51 °C. That is no lighter than the Light shaft and too hot.

## 6. Keep the projector out of it

The projector's manual allows a surrounding temperature of up to 35 °C. The brief asked whether the collar could take the projector's heat as well.

**It should not.**

- **The collar is warmer than the projector may be.** To stay at 35 °C it could carry only 7 W, about half of what the computer makes alone. Together they would bring it to 50 °C.
- **There is no path anyway.** The head turns on bearings, and the camera ring between is plastic. It passes about 0.01 W.
- **The warm air rising from the slots does little harm.** It is about 3 K warmer than the room where it meets the crown. That warms the air in the head by 1.0 K, against 0.8 K above today's bare shaft.

So the projector keeps the cooling it has: air inside the head about 6 K above the room, which with the radiator below comes to 29 °C. If the 35 °C turns out to mean the module's own case, it is too warm with or without the radiator. The remedies are still the ones in [section 4 of BOM_AND_WEIGHTS.md](BOM_AND_WEIGHTS.md#4-crown-materials).

## 7. Gen 2: 268 W

| Hottest metal | What that temperature is | Heat the collar sheds | Share of 268 W |
|---|---|---|---|
| 35 °C | Top of the projector's operating range | 7 W | 3% |
| 45 °C | The goal for metal held for a long time | 14 W | 5% |
| 48 °C | IEC 62368-1 limit for metal held over a minute | 17 W | 6% |
| 60 °C | The limit for a touch under ten seconds | 26 W | 10% |
| 70 °C | The limit for a touch under one second | 34 W | 13% |

The brief guessed 25 to 45 W. The collar can do that, but only at 59 to 83 °C. At a temperature a hand can hold it sheds 17 W.

- **It is the wrong place for most of the heat.** The three projectors make 195 W in the head, above the collar. Heat pipes could bring it down, but they would have to cross a bearing and work against gravity.
- **More fins do not close the gap.** Fins along the whole 1.3 m of shaft would shed 81 W at 48 °C and weigh 2.6 kg.
- **A fan makes the same metal useful.** At 2 m/s through the slots it sheds about 43 W at 48 °C, two and a half times as much.

**What it is good for in Gen 2** is the quiet end of the job. It takes 17 of the computer's 60 W with nothing moving, so the computer's fan can be slow, and stop when the computer is idle. The head still needs its [16 litres of air a second](HOLODECK_HIRES.md#7-what-4k-asks-of-the-staff).

## 8. The part

![The radiator on the staff](../cad/renders/radiator.png)

*G1 v0.9-R · Upper radiator render*

[Drawing](../cad/drawings/radiator_collar.svg) · [STL](../cad/stl/radiator_collar.stl) · [OpenSCAD source](../cad/scad/radiator_collar.scad) · [Lower tube drawing](../cad/drawings/lower_tube.svg)

| | |
|---|---|
| Material | 6061-T6, turned from [3 in tube with a 0.75 in wall](https://www.speedymetals.com/p-4622-3-od-x-750-wall-tube-6061-t6-aluminum.aspx), 12 in long, $146 |
| Fins | 16, each 2.0 mm thick, 12 mm tall and 200 mm long; Ø76 over the tips, flush with the camera ring |
| Edges | Every fin edge a full half-round, R1.0; R6 where the tip meets the ends |
| Slots | 8.2 mm wide at the floor and 12 mm deep, a ratio of 1.5 to 1. Ø8 end mill on a rotary axis |
| Wall under the slots | 2.25 mm |
| Finish | Fine bead blast, then matt black anodise. Mask only the tapped holes: the coat in the socket helps keep the carbon off the metal |
| Weight and cost | 504 g; estimated at $360 for one, from $250 to $550 |

**It is meant to look like part of an instrument.** The fins are flush with the ring above. They stop short of it to leave a 13 mm shadow gap, which is also where the air gets out. They end in plain round corners. There are no points, no taper and no pattern.

**An extrusion would be cheaper in quantity.** The section is the same all the way along the fins. For one staff the tooling would cost more than the milling.

### Assembly

- The computer slides in from below, up the carbon tube, before the switches and the battery stack.
- Two M4 screws at the bottom of the front slot pull the heat shoe against the bore. Their 7 mm heads and the key fit between the fins.
- The camera ring slips over the spigot and takes three M4 screws, as it does today. They go into tapped aluminium, not rivet nuts.
- The lower tube is glued 38 mm into the collar and 76 mm into the foot. There are no holes to crush the carbon.

### Is it strong enough?

The case is someone leaning on the crown with 200 N while the foot is held. That is twenty times what topples a free-standing staff.

| Where | Stress | Strength |
|---|---:|---:|
| Collar, at the neck | 21 MPa | 276 MPa |
| Carbon tube, at the collar's rim | 30 MPa | several hundred |
| Glue, from bending | 1.2 MPa | 31 MPa |
| Glue, from the joint warming 19 °C | 8 MPa | 31 MPa, falling to 9 at 82 °C |
| Glue, carried in the car at −10 °C | 14 MPa | 31 MPa |

- **The collar is stiffer than the tube it replaces**, by 1.4 times at the neck and 4 times along the fins. The first sway mode still drops by 0.3 Hz, to 7.5 Hz, because the collar's own weight sits high.
- **Warming loads the glue more than bending does.** Aluminium grows and carbon does not. The glue has to be a toughened epoxy, about 0.15 mm thick. [3M DP420](https://cdn.shopify.com/s/files/1/0193/1996/files/3M_DP420_Epoxy_TDS.pdf) is one, and its strength was measured at that thickness. The stresses are peaks at the ends of the joint.
- **Carbon must not touch the aluminium.** In damp conditions the two together [corrode the aluminium](https://pmc.ncbi.nlm.nih.gov/articles/PMC8927304/). Put glass beads or a thin glass scrim in the glue, and seal the edge.

## 9. How the numbers were checked

Three models were used, each checked against something outside itself.

1. **Airflow.** A small program solves the warm air's movement through one slot, for 39 cases, six of them the blades of the [thermal spine](THERMAL_SPINE.md) and one the ribs of the [open crown's neck](UNIFIED_FIN_CROWN_THERMAL.md). It was tested against a plain cylinder and against [published measurements](https://www.mdpi.com/1996-1073/9/6/391) of upright fins on a cylinder.
2. **Quick formulas.** The slot and ring formulas have five constants fitted to those runs. The textbook formula for a closed channel was 25 to 30% too kind to an open slot, so it was not used.
3. **The metal.** The wall is a grid of small cells, half the way round, with the shoe pressed on through a film of grease. A separate solution by series agreed to within a few per cent.

| Shape | h, W/m²K | From | Airflow model, W/m²K | Difference |
|---|---|---|---|---|
| Lee, Kim and Kim's test piece, 9 fins, 50 K | 7.61 | their fit to measurements | 7.57 | −1% |
| Lee, Kim and Kim's test piece, 18 fins, 50 K | 7.38 | their fit to measurements | 7.57 | +3% |
| Lee, Kim and Kim's test piece, 36 fins, 50 K | 5.82 | their fit to measurements | 6.90 | +19% |
| Plain Ø76 tube | 4.46 | this study's formula | 4.59 | +3% |
| The collar as drawn | 3.29 | this study's formula | 3.41 | +4% |
| The same with 24 fins | 2.60 | this study's formula | 2.42 | −7% |
| The collar at 35 K | 3.85 | this study's formula | 4.06 | +5% |
| 260 mm long | 3.02 | this study's formula | 3.11 | +3% |
| Twelve rings | 1.98 | this study's formula | 1.96 | −1% |
| Twenty-six rings | 1.23 | this study's formula | 1.27 | +3% |

The measurements themselves are quoted as good to 15%. The model runs high at 36 fins, where the gaps are 4 mm wide at the floor and 30 mm deep. The collar's slots are twice as wide and less than half as deep, closer to the 9 and 18-fin pieces.

## 10. Build and test

**Before paying for the collar, measure the bare shaft.** It takes the real tube and heat shoe, and about $20 of other parts.

1. Clamp a power resistor running at 13 W to the heat shoe, and pull the shoe against the wall at its drawn height. Stand the tube upright, away from draughts.
2. After two hours, read the outside in front of the shoe and round the back. The model says 27 and 22 K above the room. Black tape under an infrared thermometer gives a true reading; bare metal does not.
3. If the front is under 23 K, the bare shaft is good enough and the collar is only for looks and the grip.
4. Have one collar cut in the shop's cheapest finish, and repeat the test before anodising and after. The difference shows how much of the heat is radiation. The model says close to half.
5. Glue one short test joint. Take it ten times between a freezer and 60 °C water, then try to break it.
6. Only then glue the real one.

## 11. What is assumed

- **Still air, and a staff that stands upright.** A draught helps. Lying down, the slots stop working as chimneys, and the staff has no reason to run the computer hard.
- **Steady heat.** The collar takes about 15 minutes to get two thirds of the way there, so a short burst is cooler than the table says.
- **No dust.** Slots this wide clean with a brush.
- **The computer's 13 W.** It is from data sheets. The heat the module really makes under this load has not been measured.
- **Carbon tube conducts 5 W/mK along its length and 0.7 through the wall.** [Tubes vary widely](https://pmc.ncbi.nlm.nih.gov/articles/PMC6480929). With so little heat going down it, the answer hardly changes.
- **The flow is smooth, not turbulent.** The Rayleigh number up the fins is about 10⁷, and air on an upright wall turns turbulent near 10⁹.
- **Prices** for the machining are estimates, not quotes.
