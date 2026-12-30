# EyeTap optics: light out and sight in through one point

Steve Mann's EyeTap puts a camera exactly where the wearer's eye is, by looking through a tilted half-mirror. This page applies the same geometry to the staff, so that the camera looks out from exactly the point the picture comes from. What it is for is described in [EYE_SAFE_ANTIMAP.md](EYE_SAFE_ANTIMAP.md): finding every eye in the beam and keeping it dark.

Every calculated number comes from [`sim/eyetap.py`](../sim/eyetap.py), and the fit in the crown from [`cad/eyetap.py`](../cad/eyetap.py):

```
python3 -m sim eyetap --tables     # about 10 s; figures, eyetap.json and the tables below
```

Contents: [1 Summary](#1-summary) · [2 Mann's geometry](#2-manns-geometry) · [3 What it buys](#3-what-it-buys-and-what-it-does-not) · [4 The diverters](#4-the-diverters-compared) · [5 Stray light](#5-stray-light-the-real-enemy) · [6 Bright pupils](#6-bright-pupils) · [7 Gen 1](#7-gen-1-inside-the-140-mm-crown) · [8 Gen 2](#8-gen-2-one-eyetap-per-4k-projector) · [9 Build and test](#9-build-and-test) · [10 Limits](#10-what-is-assumed)

> **Status:** calculated and simulated, not built. No diverter, lamp or camera has been bought or measured. Like all eye tracking on this staff it is for comfort and extra margin. The staff must be safe with it switched off.

---

## 1. Summary

**Yes: build it, in infrared.** Put a hot mirror at 45° in front of each projector lens. It lets the picture straight through and turns 850 nm infrared sideways into a camera. The camera's viewpoint then coincides with the projector's at every distance. Mann's own thermal EyeTap was built the same way, with a ["45 degree hot mirror"](https://ixdf.org/literature/book/the-encyclopedia-of-human-computer-interaction-2nd-ed/wearable-computing) as its diverter.

![Light paths in both generations](figures/eyetap_optical_path.svg)

| | Gen 1: one laser scanner | Gen 2: three 4K projectors |
|---|---|---|
| Diverter | 25 × 36 mm hot mirror, 24 mm above the scanner | About 30 × 45 mm hot mirror in front of each sealed box |
| Cameras for eyes | **One** instead of two | **Three** instead of six |
| Fits? | Yes, inside the present 140 mm crown, with a new filter holder | Head grows from 209 to between 210 and 230 mm |
| Light lost from the picture | 15%: 4.5 becomes 3.8 lux at 3 m | 15%: 158 becomes 134 lux at 3 m |
| Aim lost | 90% of the picture from −36° instead of −40° | None |
| Extra cost over the Phase 3 camera pair | About $160 | About $160 a projector, before a larger head |

What the study found:

1. **The geometry works.** Camera and picture agree to 0.1 mm from 0.5 m to 5 m with one calibration and no range measurement. A camera 35 mm to the side would miss by up to 53 mm in the same test.
2. **The gain is largest close up and when range is poor.** With the range 200 mm wrong, people about a metre away need a 15 mm mask instead of 22 mm. With a good range measurement at 3 m there is hardly any difference.
3. **It does not make the loop faster.** Delay is still what makes masks big. Nothing in the optics changes that.
4. **Stray light is the real enemy, and it rules out most diverters.** Seen through an ordinary half-mirror, a trap of black velvet glows 107 times brighter than the picture on the wall. Dust on the half-mirror itself is almost as bad.
5. **Infrared gets round it.** The projector makes no infrared, so its stray light is filtered out. What is left comes from the lamp, does not change with the picture, and can be subtracted.
6. **To see the *picture* along the same line, use polarisation.** A polarising plate with a crossed film is the only visible-light diverter that survives its own stray light. Leave out the quarter-wave plate: it steers reflections *into* the camera.
7. **Keep today's small camera beside the scanner.** It sees the picture better than any visible diverter does.

## 2. Mann's geometry

### 2.1 The rule

Mann calls the tilted mirror a *diverter*. His patent states the condition: the camera's [effective centre of projection, "as imaged by the diverter", is at the centre of projection of the wearer's eye](https://patents.google.com/patent/CA2256918C/en). In practice that is one measurement. The distance from diverter to eye must be [exactly equal to the distance from diverter to camera](http://wearcam.org/carpe/carpe.pdf). Mann calls it the eyetap distance, *d*.

The staff has no wearer. **The projector takes the place of the eye:**

| EyeTap glasses | Technostaff |
|---|---|
| Centre of the eye's lens | Projector's exit pupil: the scanning mirror in Gen 1, the lens pupil in Gen 2 |
| Diverter | Hot mirror at 45° |
| Camera | Infrared camera, entrance pupil at distance *d* from the diverter |
| *Aremac*, which redraws each ray of light along its own line | The projector itself |
| Light from the room to the eye | The same lines, used in both directions |

A ray that leaves the projector and one that arrives at the camera then lie on the same line, all the way from the diverter to the wall. The steering mirror in Gen 1 comes after the diverter, so it folds both alike and the match holds at every tilt.

The arrangement is known to work for projectors. [Fujii, Grossberg and Nayar](https://mlanthology.org/cvpr/2005/fujii2005cvpr-projector) built a projector and camera sharing one axis through a beam splitter in 2005, for exactly this reason: which camera pixel sees which projector pixel no longer depends on the scene.

### 2.2 How exact it has to be

| Question | Answer |
|---|---|
| Where does the camera's pupil go? | 23.6 mm behind and 23.6 mm above the scanner, for a diverter 24 mm up |
| Why not exactly 24? | The picture passes through 1.1 mm of glass, which moves its apparent source by 0.6 mm. The infrared reflects off the front of the glass and is not moved |
| How well do the lines agree then? | Within 0.05 mm at 0.5 m and 0.10 mm at 5 m, calibrated once at 2 m |
| How far off may the camera be? | 2 mm sideways or 5 mm lengthwise. Anything fixed is calibrated out; only the part that changes with distance is left |
| Does the glass blur or double the picture? | A second reflection inside the plate is 0.1% as bright and lands 0.9 mm to the side, less than one pixel at 3 m |

**Buy a plate with parallel faces.** Many beam splitters are ground with a slight wedge to throw the second image clear. Here that would be a mistake: a 30-arcminute wedge puts the ghost 59 pixels away, where it can be seen.

## 3. What it buys, and what it does not

![What a gap between camera and lens costs](figures/eyetap_parallax_vs_offset.svg)

### 3.1 Aim

A camera at distance *b* from the lens sees an eye in a slightly different direction. To correct that, it must know the range. If the range is wrong by *e*, the mask misses by

$$\text{miss} = \frac{b\,e}{z-e}$$

Miss in millimetres at the eye, with the range judged 200 mm too short. The last two columns use one fixed calibration made at 2 m and no range at all:

| Eye at | 0 mm (EyeTap) | 2 mm | 5 mm | 15 mm | 35 mm | 2 mm, no range at all | 35 mm, no range at all |
|---|---|---|---|---|---|---|---|
| 0.5 m | 0.0 | 1.3 | 3.3 | 10.0 | 23.3 | 1.5 | 26.2 |
| 1 m | 0.0 | 0.5 | 1.2 | 3.8 | 8.8 | 1.0 | 17.5 |
| 2 m | 0.0 | 0.2 | 0.6 | 1.7 | 3.9 | 0.0 | 0.0 |
| 3 m | 0.0 | 0.1 | 0.4 | 1.1 | 2.5 | 1.0 | 17.5 |
| 5 m | 0.0 | 0.1 | 0.2 | 0.6 | 1.5 | 3.0 | 52.5 |

The last column is the strongest case for the EyeTap. **It can aim without knowing how far away anyone is.** A camera to the side cannot.

### 3.2 Mask size

The mask also has to be the right size, and that needs the range in *both* designs. If the eye is *e* closer than judged, the disc comes out too small. The extra radius is

$$\text{extra} = (r + b)\,\frac{e}{z-e}$$

where *r* is the radius the eye needs anyway and *z* the judged range. The EyeTap removes *b* from the sum. It does not remove *r*.

Mask radius in millimetres, camera 35 mm to the side / **EyeTap**, with prediction and a 17 ms loop:

| Eye at | range exact | range wrong by 50 mm | range wrong by 100 mm | range wrong by 200 mm |
|---|---|---|---|---|
| 0.5 m | 15 / **15** | 20 / **16** | 27 / **18** | 48 / **25** |
| 1 m | 15 / **15** | 18 / **16** | 20 / **17** | 27 / **19** |
| 2 m | 15 / **15** | 17 / **16** | 18 / **16** | 21 / **17** |
| 3 m | 16 / **16** | 17 / **16** | 18 / **17** | 20 / **17** |
| 5 m | 18 / **18** | 18 / **18** | 19 / **18** | 20 / **19** |

The same with the range 100 mm wrong, for different walking speeds:

| Mask goes | Eye at | 1 m/s | 2 m/s | 4 m/s | 6 m/s |
|---|---|---|---|---|---|
| where the eye was | 1 m | 35 / **31** | 55 / **51** | 93 / **89** | 132 / **128** |
| where the eye was | 3 m | 33 / **32** | 51 / **50** | 87 / **86** | 123 / **122** |
| **where it will be** | 1 m | 20 / **17** | 20 / **17** | 20 / **17** | 20 / **17** |
| **where it will be** | 3 m | 18 / **17** | 18 / **17** | 18 / **17** | 18 / **17** |

- **Speed swamps everything else** unless the tracker predicts. At 6 m/s an unpredicted mask is about 130 mm in radius with either camera.
- **Running straight at the staff is a range error too.** In a 51 ms loop someone at 6 m/s comes 0.31 m closer. At 1 m a side camera then misses by another 11 mm. The EyeTap does not notice.

### 3.3 In simulation

Simulated people stand, walk and hurry, as in [the Phase 3 study](EYE_SAFE_ANTIMAP.md#6-what-the-simulation-shows). Each entry is the mask radius that covers a tracked eye 99.9% of the time: one camera 35 mm to the side / **EyeTap**.

| Loop | People at | Phase 3 pair | One camera, range exact | One camera, range wrong by 50 mm | One camera, range wrong by 100 mm | One camera, range wrong by 200 mm |
|---|---|---|---|---|---|---|
| 4K at 60 Hz | 0.9 to 1.5 m | 47 mm | 34 / **34** mm | 35 / **35** mm | 37 / **36** mm | 43 / **39** mm |
| 4K at 60 Hz | 1.8 to 3.5 m | 66 mm | 45 / **45** mm | 46 / **46** mm | 46 / **46** mm | 47 / **47** mm |
| 1080p at 240 Hz | 0.9 to 1.5 m | 14 mm | 13 / **13** mm | 14 / **13** mm | 17 / **14** mm | 22 / **15** mm |
| 1080p at 240 Hz | 1.8 to 3.5 m | 17 mm | 16 / **16** mm | 16 / **16** mm | 17 / **16** mm | 18 / **16** mm |

- **Close by, the EyeTap holds steady when range is poor:** 13 to 15 mm at 240 Hz, where the side camera goes from 13 to 22 mm.
- **At 60 Hz the delay decides.** The two cameras differ by 4 mm at most.
- **A useful by-product.** The Phase 3 pair tracks eyes in 3D, and its range noise leaks into its predictions. Tracking *direction* instead brings the 4K, 60 Hz mask at 1.8 to 3.5 m from 66 to 45 mm. That is a better tracker, not better optics: the pair would gain the same way. The EyeTap does it naturally, because its directions already are the projector's.

### 3.4 What else changes

| | Camera pair beside the lens | EyeTap |
|---|---|---|
| Eyes the lens can reach but the camera cannot see | A strip as wide as the camera's offset, with an edge halfway | **None** |
| Cameras per lens | Two, and both must find the same pupil | One |
| Calibration between camera and projector | Depends on range | One fixed map |
| Measures range | Yes | **No** |
| Dust and glass in front of the camera | Window only | Diverter and window, 24 mm away |

**Range has to come from elsewhere.** A camera that looks along the beam sees no parallax, so it can never measure distance. That was true in Phase 1 and still is. The ring cameras and the distance sensors keep that job. If range is lost, the mask is sized for the nearest distance allowed, which at 3 m makes it five times too big. That is the safe way to be wrong.

Do not use the spacing of the two pupils as a range measurement by itself. A turned head looks further away than it is, and the mask would come out too small.

## 4. The diverters compared

![Light budget of each diverter](figures/eyetap_throughput_snr.svg)

A white wall that returns half its light, 3 m away, full-white picture, one 1/60 s frame:

| Diverter | Picture light let out | On the wall at 3 m, Gen 1 / Gen 2 | Light from a matt wall that reaches the camera | Electrons per pixel per frame, Gen 1 / Gen 2 | Signal to noise, one frame |
|---|---|---|---|---|---|
| 50/50 plate | 50% | 4.5 / 79 lux | 50% | 69 / 1,213 | 1.7 / 7 |
| 70/30 plate, most to the wall | 70% | 4.0 / 110 lux | 30% | 36 / 1,019 | 1.0 / 5 |
| 30/70 plate, most to the camera | 30% | 4.3 / 47 lux | 70% | 92 / 1,019 | 2.2 / 8 |
| 55/45 pellicle | 55% | 3.9 / 87 lux | 45% | 54 / 1,201 | 1.4 / 6 |
| Polarising plate, crossed film | 85% | 3.8 / 134 lux | 34% | 40 / 1,420 | 2.9 / 21 |
| Polarising plate + quarter-wave | 85% | 3.8 / 134 lux | 42% | 49 / 1,736 | 3.1 / 21 |
| Hot mirror, visible leak | 85% | 3.8 / 134 lux | 10% | 12 / 412 | 0.3 / 2 |
| **Hot mirror, infrared** | 85% | 3.8 / 134 lux | 97% of the infrared, 37% with crossed films | sees eyes, not the picture | — |
| Camera beside the lens, no diverter | 100% | 4.5 / 158 lux | 100% | 138 / 4,853 | 8.0 / 50 |

**Gen 1 hides the cost of a splitter.** Its laser already has to be dimmed to 32% to stay in Class 2. A half-mirror can do part of that dimming, so every option ends near 4 lux. It is a trap all the same. If the diverter does the dimming, a cracked diverter makes the laser *brighter*. The present dark filter fails safe behind a switch, so **the filter must keep doing the whole job** and the diverter must not be counted. Only the hot mirror and the polarising plates allow that.

**In Gen 2 every lost percent shows on the wall.** That alone rules out half-mirrors there.

### 4.1 Ordinary half-mirror, or a pellicle

| | Glass plate, 1 mm | Pellicle, 2 to 5 µm film |
|---|---|---|
| Example | [Thorlabs 25 × 36 mm](https://www.thorlabs.com/25-mm-x-36-mm-plate-beamsplitters?tabName=Beamsplitting+Tutorial), 50:50, 70:30 or 30:70, $144 | [Thorlabs 45:55 in a cube](https://www.thorlabs.us/catalogpages/237.pdf), $250 in an old catalogue |
| Round trip, out and back | 25% at 50:50; 21% at 70:30 | 25% |
| Ghost | 0.5% as bright, 0.8 mm to the side: hidden inside one pixel | None |
| Vibration | None that matters | The film is a drum. [Glass is advised](https://www.newport.com/f/pellicle-beamsplitter) wherever there is noise or moving air, and hundreds of nanometres of movement [have been measured near 1 kHz](https://arxiv.org/pdf/2411.06658) |
| Handling | Can be wiped | [Damp loosens it](https://www.edmundoptics.eu/f/pellicle-beamsplitters/12443/); it cannot be wiped |
| Stray light | **21 times the picture** | **23 times the picture** |

The ghost is not a reason to choose a pellicle here. A fan, a motor and a shaft that sways are good reasons not to.

### 4.2 Polarising plate, with or without a quarter-wave plate

This is the only diverter that sees the *picture* and controls its own stray light, so it deserves care. Two versions are often confused:

**Crossed (no quarter-wave plate).** The plate sends one polarisation out. A matt wall scrambles it, and half comes back in the other polarisation, which the plate reflects to the camera. Anything mirror-like keeps its polarisation and goes back to the projector instead. A second film in front of the camera blocks what leaks.

**With a quarter-wave plate.** Light goes out circular. A *mirror-like* surface returns it with the opposite handedness, and the wave plate turns that into exactly the polarisation the camera receives. This is how a disc player collects light from the disc. Reflections from anything *behind* the wave plate are rejected. Reflections from anything *in front of it* are collected: the steering mirror's dust, the window, and every pane of glass in the room.

So the quarter-wave plate does the opposite of what is wanted here. What each camera makes of a surface, compared with white plaster of the same brightness:

| Surface | Ordinary splitter | Polarising, crossed | Polarising with quarter-wave plate |
|---|---|---|---|
| Matt white plaster | 1.0 | 1.0 | 1.0 |
| Dark matt paint | 1.0 | 0.7 | 1.3 |
| Silver screen or foil | 1.0 | 0.1 | 1.7 |
| Mirror or window pane | 1.0 | black | 1.8 |

| | Consequence |
|---|---|
| Matt plaster and paint | Work well. The camera gets about a third of the light, against half with a 50/50 plate |
| Dark paint | Scrambles less, as [dark surfaces generally do](https://en.wikipedia.org/wiki/Umov_effect), so it looks darker than it is. Colour correction would be wrong by about a third |
| Mirrors, windows, glossy tiles | **Invisible.** The projected light goes on to somewhere else and the camera does not know. The room map has to flag them |
| Silver projection screens | Nearly black to the camera |
| Laser scanner | In a similar scanner the [green laser was polarised at right angles to red and blue](https://kaanaksit.github.io/assets/pdf/AksitEtAl_JoDT2012_Portable_3d_laser_projector_using_mixed_polarization_technique.pdf). A polarising plate would then throw away green, or everything but green. A $10 film settles it |
| 4K projector | Its polarisation is not published. The plate could cost half the light and shift the colours. **Not for Gen 2** |
| Angles | [Wire-grid plates](https://qd-europe.com/fileadmin/Mediapool/products/moxtek/_pdf/Polarizing_beam_splitter_plate_PBS_PBF_series_fr.pdf) are specified to ±15° and usable to ±20°, just enough for the scanner's ±19.5° |

A quarter-wave plate for the whole visible range costs [$975](https://www.newport.com/p/10RP54-1B). The [$332 version](https://www.edmundoptics.com/p/450-600nm-lambda4-polymer-achromatic-waveplate/30472/) stops at 600 nm, short of the red laser.

### 4.3 Hot mirror: picture through, infrared to the camera

| | Asked for | Stock parts found |
|---|---|---|
| Visible light passed | 98% or more | **85% guaranteed**, from [Edmund's short-pass dichroic](https://www.edmundoptics.com/p/800nm-252-x-356mm-dichroic-shortpass-filter/23560/) and its [45° hot mirrors](https://www.edmundoptics.com/p/50mm-square-45deg-aoi-hot-mirror/5426/) |
| 850 nm reflected | 95% or more | 97% (dichroic), 90% (hot mirror) |
| Size | 25 × 36 mm | 25.2 × 35.6 mm, 1.1 mm thick; or 25 and 50 mm square, 3.3 mm thick |
| Price | | About $200; $53 and $64 |

**No stock part was found that passes 98%.** The guaranteed figure is a worst case across the whole spectrum, and at three laser colours a real part may do better. Measure it. A custom coating could reach the target.

**Watch the edge.** A coating's cut-off slides with the angle of the light. For the dichroic with its edge at 800 nm at 45°, the picture's own rays arrive at anything from 33.5° to 56.5°, and the edge moves from 831 to 768 nm. The lamp at 850 nm is clear of that by only 19 nm on one side of the picture. If that side looks dim, the plain hot mirror has more room. Red laser light at 640 nm is safe with either.

**Use 850 nm, not 940.** The camera in question is [half as sensitive at 940 nm](https://community.infineon.com/gfawx74859/attachments/gfawx74859/jpusbsuperspeed/235/2/OmniVision_OV9281.pdf), and light of that colour is [largely absorbed inside the eyeball](https://patents.google.com/patent/US9760774B2/en), so the pupil stays dark. The price is a faint red glimmer at the window in a dark room.

### 4.4 Can the hot mirror also show the picture?

It reflects a little visible light, about 10%, so in principle one camera could take infrared and visible frames in turn. **It does not work.** In Gen 1 the picture would give 12 electrons per pixel under 93 times as much stray light. No amount of averaging gets the signal above the error left in the subtraction. In Gen 2 it is only slightly better.

| Job | Camera |
|---|---|
| Eyes | EyeTap, infrared |
| Where the picture landed, alignment, dark spots on faces | Today's small visible camera beside the scanner (signal to noise 8 in one frame, 3 at best through a visible diverter), and the ring cameras |
| Range and room map | Ring cameras |
| True colour and reflectance of walls | The camera beside the lens. Once the room is mapped, its offset is a known correction |
| Later experiment | Polarising plate and crossed film in the same holder |

## 5. Stray light: the real enemy

### 5.1 Why it is so bad

The camera is after light that travelled 3 m to a wall and scattered back. The same camera looks through or at surfaces a few centimetres away that are lit by the same beam. Brightness falls with the square of distance, so anything 41 mm away has a head start of **5,354 to 1**, and dust on the diverter at 24 mm has 15,620 to 1.

And the geometry makes it worse. **An EyeTap camera looks straight through the diverter at the very spot where the diverter throws its rejected light.** For any ordinary splitter the ratio is

$$\frac{\text{stray}}{\text{picture}} = \frac{\rho_\text{trap}}{\rho_\text{wall}}\left(\frac{z}{d_\text{trap}}\right)^2$$

The split ratio cancels out. No choice of 50/50 or 70/30 helps. To keep the trap at a tenth of the picture it would have to reflect less than one part in 100,000. Black velvet reflects [about 1 in 100](https://www.edmundoptics.com/knowledge-center/application-notes/lab-and-production/acktar-advanced-coatings/). Even [Vantablack](https://arxiv.org/html/2601.05094v1), at 1 in 2,900, would leave the trap 4 times brighter than the picture.

### 5.2 Where it comes from

Gen 1, as multiples of the picture seen on the wall at 3 m, with the two-bounce trap of section 5.3. "Wiped clean" means 0.05% of each surface covered by dust, "left dusty" 1%:

| Gen 1, camera sees the picture | Trap | Dust on the diverter | Dust on mirror and window | **All stray light, wiped clean** | Left dusty | Best signal to noise after any averaging |
|---|---|---|---|---|---|---|
| 50/50 plate | 1.6× | 18× | 0.94× | **21×** | 411× | 5 |
| 70/30 plate, most to the wall | 1.6× | 30× | 0.94× | **33×** | 652× | 3 |
| 30/70 plate, most to the camera | 1.6× | 13× | 0.94× | **15×** | 308× | 6 |
| 55/45 pellicle | 1.6× | 20× | 0.94× | **23×** | 451× | 4 |
| Polarising plate, crossed film | under 0.01× | 2.7× | 0.49× | **3.2×** | 63× | 32 |
| Polarising plate + quarter-wave | under 0.01× | 2.2× | 1.3× | **3.5×** | 70× | 29 |
| Hot mirror, visible leak | 1.6× | 90× | 0.94× | **93×** | 1,855× | 1 |
| Camera beside the lens, no diverter | — | — | 0.94× | **0.94×** | 19× | 106 |

The dust figures scale a [published calculation for telescope mirrors](https://meetings.iac.es/AO4ELT5/media/proceedings/proceeding-138.pdf): 1% cover scatters about 0.0013 of the light per steradian far from the mirror direction.

**This also matters for Gen 1 as already designed.** The camera beside the scanner looks at the same steering mirror. Clean, the mirror's dust glows as brightly as the picture. Neglected, it is 19 times brighter. Wipe the mirror.

### 5.3 What stops it

| Measure | Design | Effect |
|---|---|---|
| **Two-bounce trap** | Black glass at 45° in front of the diverter, folding the rejected light down into a velvet-lined pocket 29 mm deep. The camera sees velvet only by way of a 5% reflection | Trap falls from 107 to 1.6 times the picture |
| **Colour filter** | Picture is visible, camera sees 850 nm only, filter blocks visible light 10,000 to 1 | Projector's stray light falls to under one electron per frame. **This is what makes the hot mirror work** |
| **Crossed films** | One film on the lamp, one on the camera at right angles | Cuts reflections of the lamp in the window, on glasses and on wet eyes by about 1,000. Costs about 70% of the pupil's glow |
| **Lamp beyond the diverter** | Lamp on the unused end of the plate, facing the mirror, not in a ring round the camera lens | The lamp no longer lights the diverter's dust. Halves the stray infrared |
| **Subtraction** | Store a picture of the stray light for each mirror tilt, aimed at an open doorway | Removes all but about 1% of what is left. In infrared it does not depend on the picture |
| **Baffles** | Every surface the camera can see round the diverter is matt black: pocket, holder edges, underside of the mirror frame. Edges of the glass blackened | Stops second bounces |
| **Clean glass** | Wipe before each session; the store-and-subtract picture shows when it is due | 20 times less stray light than a neglected head |

### 5.4 What does not stop it

- **Switching between projector and camera in time.** For visible light the stray flash arrives with the picture, on the same pixel. Light takes 20 nanoseconds to reach the wall and return. The scanner paints a pixel in 9. No camera shutter can part them. For *infrared* timing does help: the lamp can fire in the 3 ms when the laser is off between frames, as a second barrier behind the filter.
- **Tilting the window by a few degrees.** Gen 1's flat window reflects the scanner straight back at itself when the picture is level: a spot 0.8° across, over 100,000 times brighter than the wall. The steering mirror sweeps through every angle, so a small tilt only moves the spot. Turning the window by 21° would clear the picture but break the clean front of the head. So the spot stays, and it matters only to a visible camera.
- **The lamp's own reflection.** In infrared the crossed films bring it down to a dot 1.6° wide, 5° from straight ahead, bright enough to use up most of the sensor's range. An eye behind that dot counts as not seen, so the whole head goes dark.

In Gen 2 both reflections can be removed for good. Nothing steers there, so each window can be tilted 16° from the middle of its picture once and for all. Since the LG throws its picture to one side anyway, that is only 3° from the front of the box.

## 6. Bright pupils

An eye focuses a lamp to a point and sends part of the light back the way it came. Seen from the lamp, the pupil glows. Seen from a few degrees away it is black.

**That glow is more than a marker. It is the hazard itself.** A pupil glows in an EyeTap camera only if light from the lens's own position goes in and reaches the retina. So the eyes that glow are precisely the eyes this projector could dazzle.

How much of the glow is left, by the gap between lamp and camera:

| Lamp to camera | 0.5 m | 1 m | 2 m | 3 m | 5 m |
|---|---|---|---|---|---|
| 18 mm: this design | 15% | 62% | 89% | 95% | 98% |
| 35 mm: beside the lens housing | under 0.1% | 17% | 64% | 82% | 93% |
| 120 mm: the far camera of the Phase 3 pair | under 0.1% | under 0.1% | 0.5% | 10% | 43% |
| 230 mm: the camera ring below the head | under 0.1% | under 0.1% | under 0.1% | under 0.1% | 5% |

The curve is assumed. It is set to match a [patent's test result](https://patents.google.com/patent/US10984236B2/en): within 0.5° every tested user's pupils glowed, and photographers' advice is that red-eye needs 3° to disappear.

- **The bright lamp belongs within 18 mm of the axis.** Under a metre the glow fades, but the pupil then covers 30 pixels or more.
- **The dark lamp belongs on the camera ring, 230 mm below.** [Subtracting](https://www.ime.usp.br/~hitoshi/framerate/node2.html) a frame lit from there leaves little but the pupils. This corrects Phase 3, which did not say how far away "to the side" was. At 120 mm the pupil still keeps 10% of its glow at 3 m and 43% at 5 m, and the subtraction would eat the signal. A [lamp of about 950 nm in the same place](https://patents.google.com/patent/US6082858A/en) is another way to get the dark frame, but the camera's filter must then pass both colours.
- **It does not need an EyeTap.** Any camera with a lamp beside it sees bright pupils. What the EyeTap adds is that they are *this lens's* pupils, with nothing hidden and nothing to convert.

Signal to noise for one pupil in one 2 ms flash. About 5 is the least a detector can work with:

| Eye at | Pupil area in pixels | Gen 1, 4 mm pupil | Gen 1, 6 mm pupil | 4 mm, optics dusty | Gen 2, 4 mm pupil | 4 mm, camera beside the lens |
|---|---|---|---|---|---|---|
| 0.5 m | 133.5 | 22 | **50** | 13.1 | 1 | 23 |
| 1 m | 33.4 | 50 | **126** | 20.7 | 26 | 54 |
| 2 m | 8.3 | 18 | **48** | 6.6 | 17 | 20 |
| 3 m | 3.7 | 7 | **20** | 2.5 | 8 | 9 |
| 5 m | 1.3 | 2 | **6** | 0.6 | 3 | 3 |

- **Good to 3 m, marginal at 5 m.** Dark rooms help twice over: pupils open to 6 mm or more, and glow with the fourth power of their width once they are smaller than a pixel.
- **The EyeTap costs some reach.** The camera beside the lens does a little better, because it looks past no diverter.
- **Dust costs a third of the reach.** For a 4 mm pupil it falls from about 3.5 m to 2.2 m.
- **People differ.** The glow [varies significantly from person to person](https://research.ibm.com/publications/differences-in-the-infrared-bright-pupil-response-of-human-eyes). Reflective jackets and road signs glow too. That is harmless: they get a dark spot they do not need.

**The lamp's own safety.** At the window the flashes average 35 W/m², against a [long-term limit of 100](https://www.icnirp.org/cms/upload/publications/ICNIRPVisible_Infrared2013.pdf). If the driver stuck on it would reach 145 W/m², which is allowed for 10 minutes with an eye pressed to the window. A driver that limits both current and flash length keeps it under the limit in every case.

## 7. Gen 1: inside the 140 mm crown

**It fits, once two small sensors have moved.** The diverter, camera, lamp and light trap were placed as solid blocks in the [real 3D model](../cad/eyetap.py) and tested against every part of the head at five mirror tilts. None of them touches anything. But the filter moves down by 5 mm, onto the two photodiodes that watch the laser for the interlock. They came later, in Phase 8. The sensor that looks for the filter has to follow it down too. So the EyeTap needs a new filter holder, which is not drawn: [issue #50](https://github.com/mickdarling/technostaff/issues/50). The outside of the staff does not change at all.

Positions in millimetres from the scanner, *forward* being toward the window:

| Item | Forward | Up | Size |
|---|---|---|---|
| Dark filter, the present one | 0 | 13 (was 18) | 25 mm disc, still tilted 5° |
| Diverter, middle of the coated face | 0 | 24 | 25.2 × 35.6 × 1.1 mm at 45°, coating upward |
| Camera pupil | −23.6 | 23.6 | Lens 14 mm across, board 25 × 25 mm |
| Lamp | −3.5 | 28 | 18 mm to the side of the axis |
| Black glass of the trap | 10 to 29 | 32 to 13 | 39 mm wide, 45° |
| Trap pocket | 10 to 30 | 13 to −16 | Velvet lined |

- **The diverter needs 20 × 27 mm** to give the camera a 45° × 30° view, somewhat wider than the picture. The stock plate covers it.
- **All of the rejected light lands on the black glass.** With a hot mirror that is about 1 lumen. It has to be caught anyway, or it would leave through the window as a second, misplaced picture.
- **The filter does not change.** It still does all the dimming. If the diverter breaks, the light on the wall rises by 18%, back to what it is today and still inside Class 2.

What the head lets out, compared with [section 4.8 of the architecture](ARCHITECTURE.md#48-checked-against-the-finished-parts):

| Beam elevation | −42° | −38° | −30° | 0° | +30° | +38° |
|---|---|---|---|---|---|---|
| Picture that leaves the head, today | 85% | 93% | 97% | 100% | 97% | 84% |
| Picture that leaves the head, with the EyeTap | 80% | 87% | 97% | 100% | 97% | 84% |
| Picture the side camera sees, today | 71% | 76% | 77% | 77% | 76% | 68% |
| Picture the side camera sees, with the EyeTap | 54% | 59% | 64% | 64% | 63% | 57% |

At least 90% of the picture leaves from **−36° to +36°**, instead of −40° to +36°. The trap clips the lowest rows when the staff paints the floor close to its foot. The diverter's edge hides part of the side camera's view.

**Parts for Gen 1:**

| Part | About |
|---|---|
| Short-pass dichroic plate, 25.2 × 35.6 mm | $200, or $53 for a 25 mm hot mirror that trims the camera's view |
| OV9281 camera [with trigger input](https://www.newegg.com/p/3C6-02X3-01958) | $62 |
| Lens and 850 nm band-pass filter | $60 (estimate) |
| Lamps, bright and dark, with fixed-current driver | $40 (estimate) |
| Two pieces of infrared polarising film | $30 (estimate) |
| Black glass, velvet, printed holder | $25 (estimate) |
| **Total** | **$417** |
| Phase 3 camera pair that it replaces | $254 |

Weight: about 40 g more at the top of the staff, by estimate.

## 8. Gen 2: one EyeTap per 4K projector

Each of the three projectors gets its own diverter, camera and lamp, **in front of the sealed box**. The box is not opened, so its [laser and lamp ratings](HOLODECK_HIRES.md#54-eye-safety-of-a-sealed-projector) stand, and the plate only takes light away.

| Point | How it works |
|---|---|
| Each lens guards its own light | Every eye in a tile is masked from that tile's own viewpoint, with no parallax. Together the three cover the whole 4.5 × 2.5 m wall |
| Where pictures overlap | An eye there is seen by two cameras and must go dark in both pictures. Each does its own part without asking the other |
| Which way to fold | Sideways, across the 26° side of the picture. Folding across the 45° side would put light on the plate at up to 70° from square |
| Neighbouring lamps | Three cameras and three lamps, flashed in turn, so that no camera sees a neighbour's lamp by surprise |
| Visible check | One visible camera beside the lenses, or the ring |

Two dimensions decide the size, and **LG publishes neither**: how deep the lens's exit pupil lies behind the front of the box, and where the lens sits on it. The search found no teardown either. The table covers the likely range:

| LG lens | Pupil to diverter | Glass needed | Head, lens 0 mm off centre | Head, lens 20 mm off centre | Head, lens 35 mm off centre |
|---|---|---|---|---|---|
| Pupil 10 mm deep | 23 mm | 21 × 31 mm | 216 mm | 210 mm | 216 mm |
| Pupil 20 mm deep | 33 mm | 30 × 45 mm | 220 mm | 215 mm | 221 mm |
| Pupil 35 mm deep | 48 mm | 43 × 65 mm | 230 mm | 222 mm | 229 mm |

Compare 209 mm for the [head without diverters](HOLODECK_HIRES.md#43-the-recommended-layout-stacked-and-fanned-no-mirrors). A camera board narrower than 25 mm brings the numbers down.

- **Put the camera on the side the picture turns away from.** LG throws its picture about 13° to one side. With the camera on the other side of the lens, the sizes above hold. On the side the picture turns toward, the head grows by another 12 to 40 mm.
- **A pupil 20 mm deep needs more glass than the 25 × 36 mm plate.** The 50 mm hot mirror, cut to 30 mm, covers it.
- **Mind the front of the box.** LG's [focus sensor](https://www.projectorcentral.com/lg-cinebeam-q-hu710pb-laser-projector-review.htm) is there too. The diverter must not cover it, or automatic focus has to be off.
- **The mask is still as slow as the projector.** At 4K and 60 Hz the simulation needs a 45 mm radius with direction tracking, so both eyes share one dark patch. Two separate keyholes need the 240 Hz mode.

**Cost:** about $280 to $420 a lens, or $840 to $1,250 for three, against about $760 for three Phase 3 pairs.

### One mirror for several sensors?

Mick asked if the diverter could turn, so that several cameras share its viewpoint. The geometry works, and [MULTISENSOR_TURRET.md](MULTISENSOR_TURRET.md) works it out. The result is a fixed mirror, as here, with one addition: **a $15 photodiode in the light trap**. It sees the tenth of the picture that the hot mirror throws away, and tells at start-up whether the filter is in place and the laser is healthy.

## 9. Build and test

No person stands in a lit beam before the [Phase 3 steps](EYE_SAFE_ANTIMAP.md#10-build-and-test) allow it.

| Step | Test | Go on if |
|---|---|---|
| 1. Polarisation, $10 | Turn a polarising film in front of the scanner, one colour at a time | Only for information. All colours alike: the polarising experiment is open. Different: forget it |
| 2. Half an EyeTap | Hot mirror, camera and scanner on a flat board. Measure the visible light with and without the plate | At least 85% gets through, in every corner |
| 3. Find the pupil | Two striped cards, at 0.5 m and 3 m. Slide the camera until its view of the near stripes against the picture matches the far ones | Less than 5 camera pixels of shift, which means within 2 mm |
| 4. Fix it | Glue the camera down. Calibrate at 2 m. Check at 0.5, 1, 3 and 5 m | Within 1 mm at every distance |
| 5. Stray light | Aim at an open doorway in the dark. Record the image clean, then with a week's dust | Sensor less than half full; the stored picture still valid after an hour |
| 6. Glow | Projector **off**, lamps on. People with different eyes, with and without glasses, 1 to 5 m | Pupils found in 95% of frames to 3 m |
| 7. Into the crown | Print the holder. Repeat 4 and 5 at five mirror tilts | Same results. Filter switch still trips when the filter is pulled |
| 8. Gen 2 | On the first 4K projector, before the head is designed: find its exit pupil with step 3 | The two unknown dimensions of section 8 are known |

Step 8 costs nothing extra and should join the [bench tests of the first 4K projector](HOLODECK_HIRES.md#8-roadmap).

## 10. What is assumed

| Assumption | Used for | If it is wrong |
|---|---|---|
| Camera: 60% of visible and 35% of 850 nm photons counted, 5 electrons of read noise, 10,000 electrons when full | All signal-to-noise figures | OmniVision does not publish these. All options shift together; the ranking stays |
| Eye returns 5% of 850 nm light in a 1.5° cone and keeps 30% of its polarisation | Section 6 | No measured values were found for this set-up. Step 6 decides |
| Dust covers 0.05% clean, 1% neglected, and keeps polarisation as [desert dust does](https://www.doi.org/10.1111/J.1600-0889.2008.00396.X) | Section 5 | Stray light scales directly with it |
| Stored stray-light picture is good to 1% | Best possible signal-to-noise | Visible diverters get worse still |
| White plaster keeps 10% of polarisation, dark paint 40%, foil 90% | Polarising plate | Only the general trend was found, no figures for plaster |
| Hot mirror passes 85% and reflects 10% of visible light | Light on the wall, trap | 85% is guaranteed; the rest is a guess at where the loss goes |
| Entrance pupil 3.5 mm behind the front of the lens | Crown layout | Step 3 finds it |
| Lamp of 1 W/sr after its film | Section 6 | Set by the driver |

Not modelled: scatter inside the projector's own lens, second bounces in the pocket, eyelashes and half-closed eyes, sunlight, how well a real detector copes with faint pupils, and the polarisation change at the metal steering mirror for rays far from the middle.

The crown check uses blocks, not a finished part. A printable holder has still to be drawn, with its screws, cable and glue surfaces.
