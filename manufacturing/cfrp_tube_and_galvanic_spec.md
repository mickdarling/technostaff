# Carbon shaft: slots, bonding and insulation

**One tube, sixteen slots, ten holes, two aluminium collars glued inside.** Carbon and aluminium corrode each other when they touch and get wet. Every step below is there to keep them apart.

The reasons are in [THERMAL_SPINE.md](../docs/THERMAL_SPINE.md#8-carbon-eats-aluminium). The drawing: [spine_tube.svg](../cad/drawings/spine_tube.svg).

## 1. The tube

| | Wanted | Accept |
|---|---|---|
| Size | 1.875 in bore, 2.000 in outside, 72 in long | Bore 47.47 to 47.78, outside 50.3 to 51.3 |
| Kind | Roll-wrapped, prepreg, twill outside | Not pultruded: it splits along the slots |
| Fibre | Some round the tube as well as along it | At least a quarter of the plies at 90° |
| First choice | [DragonPlate FDPT1.875*2.0*72](https://dragonplate.com/carbon-fiber-roll-wrapped-twill-tube-1875-id-x-72-gloss-finish), $263 | Ask for the lay-up and tolerances |
| Second source | [Rock West 45009](https://www.rockwestcomposites.com/45009.html), $265 | Lay-up published, outside only ±0.5 mm |

**Buy it from the shop that will slot it.** Neither seller says that it machines tubes supplied by the customer.

## 2. Cutting

Lengths are from the lower end. Cut length 1,318 mm.

<!-- table: cuts -->
| Feature | Where, mm | Size, mm | Tolerance |
| --- | --- | --- | --- |
| Lower row, 8 slots at 45° | 692 to 852 | 2.4 wide, 160 long, full round ends | Width +0.1/0, in line within 0.2, angle ±0.2° |
| Upper row, 8 slots at 45° | 922 to 1082 | The same | The same |
| Ferrule screws, 3 at 60, 180 and 300° | 12 | Ø3.4, countersunk Ø6 | ±0.2 |
| Heat shoe screws, 2 at 0° | 489 and 525 | Ø4.3, opened to fit the plastic sleeves | ±0.2 |
| Arming key, 1 at 180° | 887 | Ø16.2 | ±0.2 |
| Stop button, 1 at 180° | 1265 | Ø16.2 | ±0.2 |
| Camera ring screws, 3 at 60, 180 and 300° | 1304 | Ø4.3 | ±0.2 |
<!-- end -->

0° is the front, along the beam, in the middle of a slot. Mark it on the tube before anything is cut.

- Diamond or carbide burr, 15,000 rpm or more, cut wet.
- On a mandrel or a snug foam plug, taped over, so that the inside does not fray.
- Quote as a separate job: $150 to $500 for one, by estimate. No shop has confirmed it.

**Dust.** Carbon dust conducts and is bad for lungs. Cut wet or under a HEPA vacuum rated for conductive dust. Wear a fitted P100, goggles and gloves. Keep the tube away from every circuit board and battery until it has been washed ([Monash](https://www.monash.edu/hsw/info-docs/chemical-management/carbon-fibre-composites-ohs-information-sheet), [NIOSH](https://stacks.cdc.gov/view/cdc/172534)).

## 3. Before any glue

1. Measure the bore at both collar positions, in four directions. Order the collars to the smallest: outside = bore − 0.30.
2. Wind three turns of glass tow in epoxy round the outside, just past each end of each row. Let it cure.
3. Seal every cut edge with two coats of thin epoxy. Look at them with a lamp: a bare edge looks dull and black.
4. Slide the dry collars through. They must pass without a push.

## 4. Bonding the collars

| | |
|---|---|
| Glue | 3M DP420, 2:1, 20 minutes to work, a day to handle, a week to full strength |
| Spacer | 0.1 mm glass beads, 2 to 3% by weight |
| Insulation | One ply of 1080 glass cloth, 0.05 mm, wetted out on the collar and reaching 5 mm past each end |
| Gap | 0.15 mm on the radius: beads plus cloth fill it. **If the bore came out small, leave the cloth out and keep the beads** |

1. Abrade the bore with 180 grit where the collars go. Abrade the collars lightly: do not break the hard coat. Wipe both with isopropyl until the cloth stays clean.
2. Wet the cloth out on the collar. Thin glue in the bore.
3. Lower collar first, from below, grooves behind the slots. Then the upper one.
4. Push waxed 2 mm strips through four slots into the grooves. They hold the angle while the glue sets.
5. Run a waxed 6 mm rod through both collars' pipe bores. If it does not slide, turn the upper collar now.
6. Wipe squeezed-out glue from the pipe bores and grooves.
7. Leave it upright for a day at 20 °C or more, and a week before loading.

**The rod in step 5 decides whether the heat pipes will ever go in.** It is the one alignment that cannot be corrected later.

## 5. Every other place where metal meets carbon

| Joint | Insulation |
|---|---|
| Blades in their slots | 0.2 mm of soft silicone each side, glue only at the foot |
| Heat shoe | Glass tape, 0.1 mm, on the round face. Glass-filled nylon sleeves round both M4 screws |
| M4 nut plates, camera ring | Aluminium strips tapped M4, over cloth and glue |
| Switch saddles | Glue with beads. The switch's plastic body passes the carbon |
| Ferrule | A wrap of Kapton on the plug. Its three screws touch carbon: wet-set them in epoxy, stainless only |

**The ferrule cannot be taken off dry carbon for ever.** Its screws are the weakest spot of this list. Check them each spring.

## 6. Test it

Gate [M2](../docs/BUILD_AND_COMMISSIONING_MANUAL.md#stage-1-mechanical): **10 MΩ or more** between the carbon and every collar, blade, shoe and saddle. Touch the carbon on sanded edge, not on the gloss.

- Under 1 MΩ: find the contact before the glue is a day old. Afterwards the tube is scrap.
- Repeat after a year, and after any fall.

## Not verified

- Strength: hand formulas for a slotted tube, checked against no test. The [first piece to order](../docs/THERMAL_SPINE.md#11-build-and-test) is a short length to break.
- The glue's life with heat cycles between 20 and 45 °C.
- Whether 0.15 mm of glue gap is enough when a tube comes at the small end of its tolerance. That is why the collars wait for the measurement.
