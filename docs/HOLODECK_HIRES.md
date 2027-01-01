# Portable Holodeck: the high-resolution roadmap

How the staff gets from its first laser window to a wall-sized picture close to the limit of eyesight. The first staff is described in [ARCHITECTURE.md](ARCHITECTURE.md). Keeping light out of people's eyes has its own page, [EYE_SAFE_ANTIMAP.md](EYE_SAFE_ANTIMAP.md).

Every calculated number comes from [`sim/holodeck.py`](../sim/holodeck.py):

```
python3 -m sim holodeck --tables     # about 10 s; figures, holodeck.json and the tables below
```

Contents: [1 Recommendation](#1-recommendation) · [2 What sharp means](#2-what-sharp-means) · [3 The options compared](#3-the-options-compared) · [4 Architecture A](#4-architecture-a-several-engines-tiled) · [5 Architecture B](#5-architecture-b-one-high-resolution-engine) · [6 Architecture C](#6-architecture-c-wide-picture-plus-steered-inset) · [7 What 4K asks of the staff](#7-what-4k-asks-of-the-staff) · [8 Roadmap](#8-roadmap) · [9 Risks](#9-risks-and-open-questions)

> **Status:** design study. No Gen 2 part has been bought, opened or measured. Prices and specifications were looked up on 26 December 2026.

---

## 1. Recommendation

| | Gen 1: first pass | Gen 2: portable holodeck |
|---|---|---|
| Engine | One 720p laser scanner (Ultimems HD309) | Three sealed 4K laser projectors, stacked and fanned |
| Picture on a wall 3 m away | 2.1 × 1.2 m | **4.5 × 2.5 m, floor to ceiling** |
| Sharpness you can see | 33 pixels per degree | **56 pixels per degree** (20/20 sight is 60) |
| Detail you can see at once | 0.9 megapixels | **9.9 megapixels**, more than a perfect 4K screen |
| Light on the wall | 4 lux, dark room only | 158 lux, about cinema brightness |
| Focus | None needed | Must follow the wall |
| Black | Truly black | A faint grey glow |
| Power | 25 W, inside the staff | 268 W; 1.7 hours from a 600 Wh floor battery |
| Head | 140 mm across | 209 mm across, 264 mm tall |
| Whole staff | 4.0 kg without legs, about $4,500 with its dock | About 16 kg, about $5,500 on top of Gen 1 |
| What it proves | Calibration, mapping, sway correction, eye masking | The picture |

**Build Gen 1 as designed, then buy one 4K laser projector and test it on the bench before designing the Gen 2 head around three of them.**

In the terms of the three architectures studied here, Gen 2 uses B's engine in A's arrangement. C stays as a later add-on. The reasons:

1. **More laser scanners do not make a sharper picture.** The search found no scanning module above 720p on open sale. Three of them give a wider picture at the same 33 pixels per degree, and still only 4 lux.
2. **Small 4K laser projectors exist, are cheap and are already certified.** The LG CineBeam Q is a 1.49 kg box for about $1,000. It is 35 times brighter on the wall than Gen 1.
3. **Turning them on their sides fills the wall.** One lying down gives a television-sized strip. Three standing upright side by side reach from floor to ceiling.
4. **The projectors must stay sealed.** Inside the LG box is a Class 4 laser module. The closed box is a Class 1 laser product. Opening it gives that up, so the head is designed around whole projectors.

The price is weight, power and stillness. Gen 2 is something you carry to a room and stand on the floor. It is not a staff you walk around with while it projects.

![Wall coverage of four options](figures/holodeck_coverage.svg)

## 2. What sharp means

**Pixels per degree** is the measure that matters, because it does not change with the size of the room. A person with 20/20 sight resolves about 60. A [2025 Cambridge study](https://arxiv.org/abs/2410.06068v1) put the real average limit for black-and-white detail at 94.

Projectors are sold by the pixels they are *sent*. What reaches the eye is less. This study counts the pixels you can *see*: finer and finer stripes are shown until their contrast falls to 25%, which is the [display industry's threshold for pictures](https://link.springer.com/article/10.1007/s10055-024-01026-8). For text the threshold is 50%.

Three things eat resolution:

- **Pixel shifting.** Every small 4K projector chip found here has 1920 × 1080 mirrors and shows [four shifted pictures in quick succession](https://www.ti.com/document-viewer/lit/html/SSZT107) to reach 3840 × 2160. The shifted pixels overlap, so the finest 4K stripes vanish completely. [Reviewers found the same softness](https://www.soundandvision.com/content/dlps-4k-really-4k-page-2) next to a true 4K chip. Of 85 pixels per degree sent, about 56 survive, or 40 for text.
- **Focus.** A lens is sharp at one distance. A scanned laser beam is not affected.
- **The spot size of a laser beam.** This is what limits Gen 1 beyond about 2 m.

The 56 rests on an assumed lens quality. A better lens gives 63, a worse one 49. The first bench test settles it.

Laser scanners deserve caution too. The model gives Gen 1 its full 33, but an [independent measurement of HoloLens 2](https://kguttag.com/2020/07/08/hololens-2-display-evaluation-part-2-comparison-to-hololens-1/), which also scans a laser, found about 20 pixels per degree where 47 were claimed.

![Sharpness of every option, and sharpness against distance](figures/holodeck_ppd.svg)

**Why not everything at once?** Covering every direction at 60 pixels per degree takes 149 million pixels. That is 41 of these 4K projectors. A staff has to choose where its pixels go.

## 3. The options compared

At 3 m, in focus, with the staff standing still:

| Crown | Pixels per degree at 3 m, sent / **seen** | Picture | Pixels sent | Megapixels seen |
|---|---|---|---|---|
| Gen 1: one laser scanner | 33 / **33** | 39° × 23° | 1,280 × 720 | 0.9 |
| A: three laser scanners side by side | 33 / **33** | 111° × 23° | 3,643 × 720 | 2.6 |
| A: four laser scanners, squeezed 2x | 64 / **49** | 71° × 12° | 4,546 × 720 | 2.0 |
| B: one 4K laser DLP | 85 / **56** | 45° × 26° | 3,840 × 2,160 | 3.6 |
| **A + B: three 4K laser DLPs, portrait** | 85 / **56** | 73° × 45° | 5,989 × 3,840 | 9.9 |
| C: 4K wide field plus 4K steered inset | 48 / **31**; inset 124 / **81** | 80° × 50° | 3,840 × 2,160 | 3.5 |

| Crown | Light | On the wall | Engines, all heat in the head | Computer | Air for a 10 °C rise | Crown diameter | Engines and what they need |
|---|---|---|---|---|---|---|---|
| Gen 1: one laser scanner | 11 lm | 4 lux | 5.5 W | 7 W | 0.5 L/s | 140 mm | $280 |
| A: three laser scanners side by side | 32 lm | 4 lux | 16.5 W | 15 W | 1.4 L/s | about 158 mm | $1,220 |
| A: four laser scanners, squeezed 2x | 43 lm | 17 lux | 22 W | 15 W | 1.9 L/s | about 180 mm | $2,050 |
| B: one 4K laser DLP | 500 lm | 158 lux | 65 W | 15 W | 5.5 L/s | 175 mm | $1,620 |
| **A + B: three 4K laser DLPs, portrait** | 1,500 lm | 158 lux | 195 W | 60 W | 16.4 L/s | 209 mm | $5,470 |
| C: 4K wide field plus 4K steered inset | 1,000 lm | 50 lux | 130 W | 40 W | 10.9 L/s | about 230 mm | $4,850 |

Costs beyond the engines are estimates: pan stage, shell, computer, cameras, battery. The 65 W is the LG projector's rated maximum. Its 500 lumens are the maker's figure; [Tom's Guide measured 263](https://tomsguide.com/tvs/lg-cinebeam-q-hu710pb-review) in one picture mode, which would halve the lux.

| Crown | Main risk |
|---|---|
| A, laser scanners | Stays dim. Each engine has to pass the scanned-laser rules, and stray sharpness losses are unmeasured |
| A, squeezed scanners | Custom beam expanders, and only a letterbox strip |
| B | Lag, focus control and running on its side are all undocumented |
| **A + B** | The same three unknowns, plus seams, weight and 195 W of heat at the top |
| C | Custom lenses. The staff often cannot see where the viewer is looking |

## 4. Architecture A: several engines, tiled

### 4.1 With laser scanners

**Side by side** they widen the picture and nothing else. The light on the wall stays at 4 lux, because each engine must stay inside the Class 2 limit by itself.

**Squeezed** through a 2x beam expander, the same scanner draws finer lines: 64 pixels per degree sent, 49 seen. The larger beam is not a way round the light limit. It allows 18 lm against 19 lm before, so the squeeze concentrates the light but does not add any. A crown with four of these paints a strip 0.6 m tall.

Filling the recommended picture this way would take about 20 scanners. The route ends here unless a finer scanner module appears. MicroVision [announced a 1440p scanner in 2018](https://kguttag.com/2019/02/27/hololens-2-first-impressions-good-ergonomics-but-the-lbs-resolution-math-fails/), but no module was found for sale.

### 4.2 The concept render: three engines sharing one mirror

The [cutaway render](renders/03-technostaff-hires-crown-cutaway.jpg) shows three engines tilted inward, all firing at one steered mirror. It is an elegant layout, and whether it works depends entirely on the engine:

| | Three bare laser scanners | Three sealed 4K projectors |
|---|---|---|
| Ring of engines, diameter | 83 mm | 292 mm |
| Engine tilt | 21° | 25° |
| Lens to mirror | 52 mm | 190 mm |
| Mirror needed | 54 × 91 mm | 315 × 581 mm |

With scanners it fits almost inside today's head. With sealed 4K projectors the bodies push the lenses apart, the beams have to travel further to meet, and they spread out on the way. The mirror ends up larger than the staff can carry.

Two other details of the renders differ from the engineering. A clear glass cylinder bends the edge of the picture by up to 5.5 milliradians, which is 27 of the fine 4K pixels, so the design uses flat windows. The carbon shaft would trap the computer's heat; the design uses aluminium, or carbon below a [finned radiator](THERMAL_RADIATOR.md).

### 4.3 The recommended layout: stacked and fanned, no mirrors

![The Gen 2 head](figures/holodeck_crown.svg)

Each projector lies on its side, so its picture stands upright. The three are stacked up the shaft line and each is turned 23.4° from the one below. Neighbouring pictures overlap by 3°.

| Property | Value |
|---|---|
| Head | 209 mm across, 264 mm tall, including 6 mm of air round each box and a 3 mm shell |
| Combined picture | 73° × 45° |
| Pictures meet | From 0.6 m outward; nearer than that there are dark gaps |
| Alternative, boxes upright | 175 mm across, 429 mm tall, 130° × 26° picture |

- **No mirrors** means no mirror errors, no dust on a tilted surface and nothing to line up twice.
- **It keeps the look:** a plain cylinder, three small windows, no exposed mechanism.
- **Eye tracking makes it a little wider.** A diverter and an infrared camera in front of each lens bring the head to between 210 and 230 mm, depending on where LG put the lens: [EYETAP_COAXIAL.md section 8](EYETAP_COAXIAL.md#8-gen-2-one-eyetap-per-4k-projector).
- **It gives up the ceiling.** The whole head pans, but it does not tilt. At 3 m the picture spans 0.35 m to 2.85 m above the floor. Reaching overhead needs a tilting head or a fourth projector aimed up.
- **The LG throws its picture entirely to one side of the lens axis.** On its side, every box therefore aims about 13° off. All three are turned to compensate.

### 4.4 Seams

Neighbouring pictures have to agree to half a pixel, which is 0.3 mm on a wall 3 m away.

| Source of error | Size |
|---|---|
| Mount warmed 1 °C more on one side | 0.06 pixel; 0.11 if a mirror were involved |
| Lenses 86 mm apart and a wall mapped 2 mm wrong | 0.09 pixel |
| Wall error that would move the seam half a pixel | 11 mm |
| Pointing error of the Phase 1 self-calibration | about half a pixel |

This is tight but known to work. Camera-based alignment of projector arrays has reached [sub-pixel accuracy across large walls](https://ics.uci.edu/~majumder/docs/hanchen.pdf) and [on curved surfaces](https://web.media.mit.edu/~raskar/CurvedScreen/curvedScreen.pdf). The method:

1. Each projector shows a fine pattern in the overlap. The beam-side cameras measure the mismatch.
2. The mismatch corrects each projector's warp. It is repeated every few minutes as the head warms up, using faint patterns.
3. In the overlap one picture fades out as the other fades in, in linear light.

**Black cannot be faded.** Each projector leaks a grey glow, and it doubles in the overlap. The fix is a soft-edged shade in front of each lens, trimmed on the bench.

A stock 75 mm mirror of ordinary flatness would blur the picture by only 0.2 pixel. If a later version needs a fold, an expensive mirror is not required.

## 5. Architecture B: one high-resolution engine

### 5.1 What can be bought

| Engine | Chip | Light | Throw | Size and weight | Power | Price | Verdict |
|---|---|---|---|---|---|---|---|
| [LG CineBeam Q HU710PB](https://www.richersounds.com/content/product_files/LGHU710PBCinebeamQ.pdf) | 1080p mirrors, shifted to 4K | 500 lm, RGB laser | 1.2 | 80 × 135 × 135 mm, 1.49 kg | 65 W | [about $1,000](https://www.bhphotovideo.com/c/product/1821281-REG/lg_hu710pb_cinebeam_q_4k_uhd.html) | **Model for this study** |
| [LG CineBeam Q PU600U](https://www.projectorcentral.com/lg-cinebeam_q_pu600u.htm) | Same class | 600 lm, RGB laser | 1.2 | Same box, 3.3 lb | 65 W | $1,000 | **Buy this one**: newer and brighter |
| [LG CineBeam S](https://www.projectorcentral.com/LG-CineBeam_S.htm) | Same class | 500 lm, RGB laser | 0.25 | 160 × 109 × 160 mm, 4.2 lb | 73 W | $1,299 | No. Built for a screen under 0.6 m away |
| [Leica Cine Compact 1](https://www.projectorcentral.com/leica-cine_compact_1.htm) | 0.47", shifted to 4K | 1,700 ISO lm | 0.99–1.29 | 9.7 lb | 120 W | $1,995 | Too big for three, possible for one |
| [JVC DLA-VS2600](https://www.jvc.com/usa/pro/projectors/dla-vs2600/) | **True 4K** LCoS, three 0.69" chips | 1,300 lm | 0.8–2.54 | 450 × 181 × 476 mm, 14.4 kg | 330 W | Not listed | Sharpest found. Heavier than the whole staff |
| [TI DLP4710 module](https://www.ti.com/tool/DLP4710EVM-LC) | True 1080p | about 450 lm, LED | varies | Bare module | not checked | Not found | Half the pixels, and LED light needs a wide lens |
| [TI DLP472TP chipset](https://www.ti.com/product/DLP472TP) | 1080p mirrors, shifted to 4K | up to 1,800 lm | custom | Chip only | | | Needs a custom optical engine |

**No small true-4K engine was found.** The true-4K LCoS chips from Sony and JVC appear inside full-size cinema projectors. No bare module was found on open sale. If one appears, the same lens would give 85 pixels per degree instead of 56, and the stacked head could take it as a straight swap.

### 5.2 Against a focus-free laser scanner

| | Laser scanner (Gen 1) | 4K laser DLP |
|---|---|---|
| Focus from 1.5 to 5 m | Sharp everywhere, nothing to adjust | One distance at a time |
| Sharpness at 3 m | 33 | 56 |
| Black | No light at all | 0.1 lux of grey glow at 3 m, assuming a typical 1,500:1 chip |
| Light on the wall | 4 lux | 158 lux |
| Speckle | Strongest: one thin beam cannot average it out | At best half as strong, because the lens is wider |
| Blur when the staff moves | None: each point is lit for nanoseconds | Up to several pixels: each frame is held for 1/60 s |
| Size, weight, power | 52 × 38 × 15 mm, 47 g, 5.5 W | 80 × 135 × 135 mm, 1,490 g, 65 W |
| Eye-safety route | Laser classes, IEC 60825-1 | Lamp-style risk groups, IEC 62471-5 |

LG advertises 450,000:1 contrast. That is reached by dimming the laser for a dark scene, so it does not help a bright figure on a black wall.

### 5.3 Focus is the real price

| Pixels per degree seen | 1.5 m | 2 m | 3 m | 4 m | 5 m |
|---|---|---|---|---|---|
| Gen 1 laser scanner | 32 | 33 | 33 | 33 | 33 |
| 4K DLP, refocused on each wall | 56 | 56 | 56 | 56 | 56 |
| 4K DLP, focus left at 3 m | 15 | 28 | 56 | 43 | 33 |

**Out of focus, the 4K projector is worse than the cheap scanner.** Set for 3 m, it drops to 28 pixels per degree on anything at 2 m.

There is a hard limit behind this. No lens that stays put, however good, can hold more than about 54 pixels per degree from 1.5 m to 5 m. A wide lens blurs out of focus, and a narrow one blurs because light spreads. So "sharp at any distance with nothing to focus" and "as sharp as the eye can see" cannot both be had. Gen 1 takes the first and Gen 2 the second.

What that means in practice:

- The staff already has a 3D map of the room. It can set focus for the wall it is about to paint, with no hunting.
- One flat wall is easy. Even the outer two pictures, which meet the wall at an angle, lose only 2 pixels per degree at their edges.
- A sofa in front of a wall is not. One picture has one focus. Fine detail should go on the surface that is in focus.
- LG states a projection distance of 1.33 to 3.19 m. Focusing at 5 m is untested, and no published way was found to command the focus from outside.

**A better lens is worth asking for.** At about f/6.6 the same 4K engine would hold 39 pixels per degree from 1.5 to 5 m with no focusing at all, which beats Gen 1. Laser light can pass through such a narrow lens [with little loss](https://www.kguttag.com/2012/01/27/laser-with-lcos-is-focus-free), but the light at the lens becomes more concentrated: by estimate it would exceed the blink-time eye limit at 10 cm. It would also have full-strength speckle, and it needs a custom optical engine.

### 5.4 Eye safety of a sealed projector

The LG manual states two ratings: Class 1 as a laser product, and **Risk Group 2** for its light. Risk groups are judged [at 1 m from the lens](https://www.seibersdorf-laboratories.at/fileadmin/user_upload/docs/le/las/publ/ILSC_2015_Biophysical_Data_Support_IEC_62471-5_Schulmeister_Daem.pdf).

The model reaches the same group from first principles, which is a useful check on it. Using the [ICNIRP limits](https://www.icnirp.org/cms/upload/publications/ICNIRPVisible_Infrared2013.pdf), with a full-white picture:

| Looking straight into the lens from | Share of the blink-time heat limit | Time to reach the blue-light limit |
|---|---|---|
| 1 m | 3% | 90 s |
| 0.5 m | 10% | 29 s |
| 0.1 m | 52% | 29 s |

- **A glance is not the danger. Staring is.** LG's manual says never to let children stare into the beam at any distance.
- This changes a Phase 1 rule. The staff goes dark when someone is nearer than 0.6 m. **Gen 2 should go dark at 1 m.**
- The FDA lets projectors use the risk-group route only if they [do not scan a collimated beam](https://www.fda.gov/regulatory-information/search-fda-guidance-documents/classification-and-requirements-laser-illuminated-projectors-lips-laser-notice-no-57). A sealed DLP qualifies. The Gen 1 scanner does not.
- These ratings belong to an unopened projector with its own lens. Adding a lens that narrows the beam can raise the risk group.

## 6. Architecture C: wide picture plus steered inset

**[FOVEATED_PROJECTION.md](FOVEATED_PROJECTION.md) now works this out in full**, with the mirror, the timing, the seam and a version for two tripods. What follows is the first sketch, and its conclusions still hold.

One projector paints the whole wall at modest sharpness. A second, narrowed to 31° × 18°, is steered by a fast mirror to wherever detail matters. The inset reaches 81 pixels per degree, the sharpest of any option here.

The idea is proven. A UC Davis group [steered a high-resolution inset over a projected wall](https://www.cs.ucdavis.edu/~hamann/StaadtAhlbornKreylosHamannVRCIA2006Final04102006.pdf) with a mirror on a pan-tilt unit.

Three things hold it back as the main design:

1. **The staff usually cannot see where you are looking.** Someone admiring the wall has their back or side to the staff. Even face-on, a single-camera remote tracker at 2.2 m was [off by 5.3° across and 7.7° up and down](https://www.ncbi.nlm.nih.gov/pmc/articles/PMC3859072/). The inset is only 9° tall either side of its centre.
2. **It serves one viewer.** Two people looking at two places need two insets.
3. **The lenses are custom.** Neither the wide nor the narrow attachment is a stock part for this projector.

**What does work is aiming the inset at the scene, not the eye:** the face of a character, the text on a scroll. The software knows where that is. That makes C a good later addition to the recommended head, for a scene that has one place worth 81 pixels per degree.

## 7. What 4K asks of the staff

**Stillness.** A scanner lights each point for an instant. A DLP holds each frame for a sixtieth of a second, and any movement in that time smears it. The gentle rocking assumed in Phase 1 slides the picture 3.2 pixels per frame and cuts 56 pixels per degree to 35, which is back at Gen 1. To keep the smear under half a pixel, the head must turn slower than **0.35° per second**. The warp correction cannot fix this, because it only acts between frames.

So Gen 2 needs:

- **A stiffer shaft.** The heavier head on today's 50.8 mm tube would sway at 3.9 Hz instead of 7.8. A 76 mm tube with a 3.2 mm wall brings it to 9.4 Hz.
- **A rigid base**, on spikes or hard pads, and a head that is locked while a scene is held.

**No legs here either.** Mick wants the staff without them. Gen 2 can follow Gen 1's [ferrule and dock](LEGLESS_STAFF.md#how-steady-is-the-dock), with the battery in the dock. But it projects only while it stands in that base, and the base has to be wider: in Gen 1's it would tip at 12°. The table below is for the first plan, with feet.

**Weight and balance.** Three projectors, a shell and a stage weigh about 6 kg at head height. A 600 Wh battery in the foot helps to balance them. The figures include the thicker shaft.

| | Gen 1 Balanced staff, on legs | Gen 2, on feet |
|---|---|---|
| Total | 6.9 kg | 15.8 kg |
| Balance point above the floor | 0.56 m | 0.81 m |
| Leans before it falls | 22° | 16° |
| Push at 1.5 m to topple it | 10 N | 23 N |

It is harder to push over, and it recovers from less of a lean.

**Power.** 268 W in all. Today's battery would last 25 minutes. A 600 Wh floor battery gives 1.7 hours, and a mains supply gives as long as you like. The LG projectors accept [65 W USB-C power](https://www.richersounds.com/content/product_files/LGHU710PBCinebeamQ.pdf), so no mains inverter is needed.

**Heat.** 195 W leaves through the head. Keeping it within 10 °C of the room takes 16 litres of air per second, through about 80 cm² of vents: a 13 mm slot round the head. LG says light output may drop once the surroundings pass 35 °C. Unlike Gen 1, it will be heard. Fins on the upper shaft cannot replace that air: at a temperature a hand can hold they shed [17 W of the 268](THERMAL_RADIATOR.md#7-gen-2-268-w). A metre of fins along the whole shaft, fed by pumped water, sheds [88 W in silence](THERMAL_SPINE.md#5-gen-2-195-w-at-the-top-160-w-for-the-pc) and cuts the head's air to 55%. Heat pipes cannot feed it, because they would have to work against gravity.

**Video.** Three 4K pictures a frame, each warped to the wall and masked for eyes. No single small board was confirmed to drive three 4K outputs, so the plan allows 60 W and $900 for a small PC in the base. That is enough to warp and mask finished pictures. Drawing a scene that [follows the viewer](HOLODECK_PARALLAX.md#7-the-computer) in 4K takes about 160 W, and shortens the 1.7 hours to 1.2.

## 8. Roadmap

| Step | Buy | Proves | Go on if |
|---|---|---|---|
| **1. Gen 1** | As planned in [ARCHITECTURE.md](ARCHITECTURE.md#8-build-plan-and-bom), about $2,800 then $5,700 | Calibration, room map, sway correction, whole-head masks, first keyholes | The picture stays put and masks follow a walking person |
| **2. One 4K projector on the bench** | One PU600U, about $1,000 | The engine | It passes the five tests below |
| **3. A pair** | A second projector | The seam | Seam within 0.3 mm at 3 m after an hour of running |
| **4. The Gen 2 head** | Third projector, frame, stage, cameras, PC, battery: about $3,500 | The holodeck | |
| **5. Later** | Steered inset, tilting head, or true-4K engines | | |

**Step 2 tests, in this order.** Any "no" changes the plan while it still costs only one projector.

1. **Lag.** Flash the input and time the light with a photodiode. Past 35 ms the eye mask has to be as big as the whole head ([why](EYE_SAFE_ANTIMAP.md#5-how-fast-the-loop-has-to-be)).
2. **Focus.** Can it be commanded from a computer, and does it reach 5 m?
3. **Orientation.** Does it run for two hours lying on its side, inside a mock shell, without dimming?
4. **Sharpness.** Photograph stripe patterns. Is it above 50 pixels per degree at 25% contrast?
5. **Automatic corrections.** Can its own keystone and focus adjustments be turned off for good?

While it is on the bench, also [find its exit pupil](EYETAP_COAXIAL.md#9-build-and-test). The eye-tracking optics of the Gen 2 head depend on it.

Gen 1 is not a detour. The room map, calibration, warping, sway estimate and eye tracking carry over unchanged. Only the head, shaft, power and computer are new.

## 9. Risks and open questions

| Risk | Why it matters | How it gets settled |
|---|---|---|
| Projector lag is long | Moving eyes outrun the mask | Step 2, test 1. If it fails, choose a gaming projector, which can reach [4 ms in 1080p mode](https://www.projectorcentral.com/benq-x3100i-led-gaming-projector-review.htm) |
| Focus cannot be commanded | Every wall but one is soft | Step 2, test 2. A motor on the focus control would mean opening the box |
| It overheats on its side | The portrait layout fails | Step 2, test 3. Fall back to the upright stack |
| The room still sways the staff | 4K smears back to Gen 1 sharpness | Measure sway with the Gen 1 gyro in step 1 |
| Grey glow spoils the illusion | A lit rectangle shows round dark scenes | Look at it in step 2. Paint edge to edge so there is no visible border |
| Speckle | Laser light sparkles on matt walls | Judge by eye in step 2 |
| Glare for bystanders | 500 lm per projector at eye level is dazzling | [Eye masking](EYE_SAFE_ANTIMAP.md), and the 1 m cut-off |
| LG changes or drops the model | The head is built round one box | Keep the frame plates simple and replaceable |
