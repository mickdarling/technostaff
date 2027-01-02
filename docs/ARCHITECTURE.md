# Technostaff: engineering architecture and trade study

This document sets out how to build the staff described in [CONCEPT.md](../CONCEPT.md), what the physics allows, and where the first concept has to change. It covers Gen 1. [BOM_AND_WEIGHTS.md](BOM_AND_WEIGHTS.md) covers its parts, weight and materials, and [DRAWINGS.md](DRAWINGS.md) the parts to make. [HOLODECK_HIRES.md](HOLODECK_HIRES.md) is the road to a high-resolution Gen 2, and [EYE_SAFE_ANTIMAP.md](EYE_SAFE_ANTIMAP.md) shrinks the face blanking of section 3.4 to two keyholes. Derived numbers come from the simulator in [`sim/`](../sim) and can be reprinted with:

```
python3 -m sim trades     # trade-study numbers
python3 -m sim studies    # repeated trials of calibration and the safety interlock
python3 -m sim demo       # the full digital twin, figures and report.json
```

Contents: [1 Summary](#1-summary) · [2 Projector](#2-laser-projector) · [3 Eye safety](#3-eye-safety) · [4 Crown optics](#4-crown-optics) · [5 Mechanics, heat, power](#5-mechanics-heat-power-and-electronics) · [6 Mathematics](#6-mathematics) · [7 What the simulator shows](#7-what-the-simulator-shows) · [8 Build plan and BOM](#8-build-plan-and-bom) · [9 Risks and open questions](#9-risks-and-open-questions)

> **Status:** design study, with every custom part now drawn in 3D. Nothing here has been built or measured. The eye-safety numbers are engineering estimates, not a laser classification. Section 3 lists what must be measured before anyone stands near the beam.

---

## 1. Summary

The staff is buildable with parts on sale today, for roughly **$2,800** as a bench rig with its laser safety gear and **$5,700** more as a freestanding staff with its dock, before shipping, tax and reserve. It will paint a sharp, geometrically correct window of about 39° × 23° anywhere around it except near straight up. It needs a dark room.

**The recommended design**

| Part | Choice | Reason |
|---|---|---|
| Projector | Ultimems HD309, 720p, 34 lm laser-scanning module | Small, documented and on sale; exposes a hardware off pin and a fault signal |
| Brightness | Fixed OD 0.5 filter over the aperture: 34 lm becomes 11 lm | Without it the beam exceeds the Class 2 limit close up |
| Head | [A crown that stands still](OPEN_CROWN.md): four thin fins, one turning mirror, the projector fixed in a ribbed aluminium neck | Mick's choice. Cables and cameras on top never turn. The picture rolls, and is narrower on the side walls |
| Second camera | On the crown's deck | Above the mirror it sees the whole picture. Inside, beside a fixed projector, it would lose half of it |
| Room camera | Ring of four wide global-shutter cameras, 230 mm below the mirror | Provides the baseline that depth needs, and an unblocked 360° view |
| Face protection | Passive filter first, hardware cut-off second, camera blanking third | Cameras are not safety-rated parts |
| Power | 8 × 21700 cells low in the shaft | 144 Wh, about 4.3 hours |

**Where the concept has to change**

1. **The laser cannot run up the length of the shaft.** The picture leaves the module already spreading: it is 0.71 m wide after 1 m. The projector has to sit just under the crown. Sending an unscanned beam up the shaft would mean building our own scanner around an exposed Class 3B beam.
2. **A truly co-linear camera cannot measure depth.** It looks along the light, so nothing shifts with distance. It is still valuable, because it sees exactly what the beam hits. Depth has to come from the ring camera's vertical offset.
3. **A dichroic is the wrong splitter for a visible co-linear camera.** It would block the very laser colours the camera needs to see.
4. **It paints one window at a time, not the whole room.** One footprint covers 2.1% of the sphere around the crown. The room can be revealed by sweeping, not lit all at once.
5. **Straight up is out of reach.** A single mirror above a vertical beam goes edge-on at the zenith. With ideal parts at least 90% of the picture is available from −56° to +49° elevation. The head as drawn gives −40° to +36°.
6. **Chimney cooling is a helper, not the cooling system.** Warm air rising through the shaft removes about 1 W. The aluminium shaft wall does the real work.

---

## 2. Laser projector

### 2.1 Candidates

| Module | Pixels | Lumens | Field of view | Power | Laser class on label | Price and availability |
|---|---|---|---|---|---|---|
| **Ultimems HD309** ([datasheet](https://storage.googleapis.com/www.taiwantradeshow.com.tw/product/202503/T-25727457.pdf), [kit manual](https://akizukidenshi.com/goodsaffix/HD309D1-C1_Rev1_0_20240104_English_preliminary-version_O.pdf)) | 1280 × 720, 60 Hz | 34 ± 3 | 39° × 23° | < 4 W bare, < 5.5 W as a kit | Class 1, by way of IEC 62471-5 (see 3.2) | Akizuki Denshi: HDMI board ¥35,750 (code 130398), USB-C kit ¥51,700 (code 129535) |
| Ultimems HD506 ([product page](https://www.computextaipei.com.tw/en/product/CBA4659B8C39B7F7FAEDB3DE76B475B75A1B30AE848C000B/info.html)) | 1280 × 720, 60 Hz | 45 ± 10% | 36.5° × 21° | 5.6 W | Not stated | Through the maker |
| Nebra AnyBeam HAT ([review](https://www.tomshardware.com/reviews/nebra-anybeam-raspberry-pi-hat)) | 1280 × 720 | 30 | similar | — | — | About $270, mostly out of stock |
| Sony MP-CL1A ([archive](https://store.sony.com.au/archived-projector-portable/MPCL1AN.html)) | consumer unit | 32 | — | — | **Class 3R** | Discontinued, used only |

**Choice: HD309.** The version sold as a kit measures 52.0 × 38.4 × 15.2 mm and weighs 35 g, a little more than the bare module in the datasheet. It fits the head of the staff. Two pins matter more than its brightness:

- `POWER_OFF` (pin 6) turns the module off when driven above 1.15 V, with no software in the path. Left unconnected it means *on*, so it cannot be the only cut-off (see 3.3).
- `GPIO2` signals a fault. The module has three independent feedback circuits on its scanning mirror.

The HD506 is brighter, but the filter in section 3 removes that advantage and it adds heat. Buy one HD309 first and a spare before Phase 1; this product category has a history of disappearing.

Two warnings from the HD309 manual apply directly to this project. It says not to point the beam at a mirror, and not to modify the module. The whole staff depends on a mirror, so section 3 treats the filtered, folded beam as a new laser product that has to be assessed on its own.

### 2.2 What "focus-free" means

Each pixel is a narrow beam, so there is no lens to focus. The beam does still spread. With a 0.8 mm waist at 520 nm:

| Distance | 0.5 m | 1 m | 2 m | 3 m | 5 m |
|---|---|---|---|---|---|
| Pixel spacing | 0.27 mm | 0.53 mm | 1.06 mm | 1.60 mm | 2.66 mm |
| Beam diameter (1/e²) | 0.90 mm | 1.15 mm | 1.84 mm | 2.61 mm | 4.21 mm |

The spot stays near 1.6 pixels wide from 3 m outward. The picture keeps the same *angular* sharpness everywhere, and corners and furniture edges at different depths are all in focus together. That is the property the staff needs.

### 2.3 Throw and brightness

Picture width is 0.71 × distance and height is 0.41 × distance: 2.1 × 1.2 m at 3 m. A pixel is 0.53 mrad.

| Distance | 1 m | 2 m | 3 m | 4 m |
|---|---|---|---|---|
| Full-white illuminance, bare module | 128 lx | 32 lx | 14 lx | 8 lx |
| **With the OD 0.5 filter** | 40 lx | 10 lx | **4.5 lx** | 2.5 lx |

A dim living room is around 5 lx, so at 3 m the picture would only match the room light. **Plan for a dark room, below about 1 lx, and for line art, glyphs and sparse bright content on black.** Laser black really is black (the module claims 10,000:1), so there is no grey rectangle around the illusion. That suits the subject well.

### 2.4 Speckle

Laser light on a matte wall looks grainy because it interferes with itself. A scanned beam is a hard case: each pixel is lit for about 15 ns per frame, so there is little natural averaging.

Averaging *N* independent speckle patterns lowers the contrast by 1/√N. The options, in order of value for effort:

| Method | Contrast multiplier (theory) | Cost in this design |
|---|---|---|
| Dither the steering mirror by a fraction of a spot between frames | 0.58 for the ~3 frames the eye averages | None: motors and encoder are already there; needs quiet drives |
| Depolariser in the beam | 0.71 | Extra optic in the beam; some beam quality |
| Both | 0.41 | |
| Moving content | varies | Free, and natural for this use |
| Diffuser in the beam | strong | **Rejected:** destroys the narrow beam and the focus-free property |

These are best cases. Whether the dithered patterns are truly independent is unknown, and so is the laser linewidth, so Phase 0 measures the result.

---

## 3. Eye safety

This is the section that shapes the design. The staff puts a scanned laser at eye level in an occupied room and turns it under motor control.

### 3.1 The method

A raster is judged with the eye focused on the scanning mirror. The image on the retina then stands still while energy arrives over and over. The accessible energy is what passes through a 7 mm pupil, checked at every distance from 100 mm outward and for three durations: one line, one frame, and the 0.25 s blink time.

[`sim/eyesafety.py`](../sim/eyesafety.py) implements the IEC 60825-1:2014 limits as applied to scanned beams in Schulmeister's [2026 Seibersdorf white paper](https://www.seibersdorf-laboratories.at/fileadmin/user_upload/docs/le/las/publ/whitepaper_scanned-laser-emission.pdf). The tests reproduce its nine published worked values and agree with the power-to-lumen figures in [Buckley 2010](https://laserpointersafety.com/resources/Safety-of-scanned-picoprojectors_Buckley.pdf).

### 3.2 The result

![Exposure relative to the Class 2 limit](figures/eye_safety.svg)

The HD309's beam width at its mirror is not published. The mirror is 1.2 × 1.0 mm, so the table brackets it.

| Exposure ÷ Class 2 limit, worst distance | 0.6 mm beam | 0.8 mm beam | 1.0 mm beam |
|---|---|---|---|
| Bare module, 34 lm (153 mW) | 2.36 | 1.77 | 1.39 |
| OD 0.3 filter, 17 lm | 1.18 | 0.89 | 0.70 |
| OD 0.4 filter, 13.5 lm | 0.94 | 0.70 | 0.56 |
| **OD 0.5 filter, 10.8 lm** | **0.75** | **0.56** | **0.44** |
| Brightest white inside Class 2 | 14 lm | 19 lm | 24 lm |

- **By the scanned-beam rules the bare module is Class 3R, not Class 1.** Its label relies on IEC 62471-5, which treats a projector like a lamp. The [FDA's definition of a laser-illuminated projector](https://www.fda.gov/regulatory-information/search-fda-guidance-documents/classification-and-requirements-laser-illuminated-projectors-lips-laser-notice-no-57) covers only products that do not raster-scan a collimated beam, so that route is not open here. Sony labelled its similar 32 lm projector Class 3R.
- **Class 1 white is out of reach.** The blue laser alone limits it to about 3.4 lm.
- **Moving back barely helps.** For a scanned beam the Class 2 power limit grows only slowly with distance until about half a metre ([Buckley](https://arxiv.org/abs/1201.0402) reaches the same conclusion). A proximity sensor is therefore no substitute for the filter.
- **A stalled beam cannot be caught electronically.** If both scan axes stop, the bare beam passes the Class 2 limit in 0.4 µs and the filtered beam in about 1.3 µs. A stalled filtered beam carries about 49 mW, which is Class 3B. The staff depends here on the module's own feedback circuits, so their behaviour has to be tested, not assumed.

### 3.3 Layers of protection, in order of trust

| Layer | What it does | Fails how |
|---|---|---|
| **1. Fixed OD 0.5 filter** | Absorptive glass, glued and pinned over the aperture, tilted 5° to dump its reflection | It cannot fail by software. If it is missing, layer 2 must see it |
| **2. Hardware cut-off** | A separate safety microcontroller controls a normally-off switch in the module's 5 V supply, and drives `POWER_OFF` | Any fault, lost heartbeat or lost power opens the switch |
| **3. Camera blanking** | Blacks out pixels near every detected head | Best effort. Adds comfort and margin; never the reason the staff is called safe |

**`POWER_OFF` on its own fails the wrong way.** The module pulls that pin low internally, and low means on. A dead controller or a broken wire would leave the laser running. The supply switch is therefore the fail-safe path: it closes only while a continuous pulse train arrives from the controller, so a crash, a short or a cut wire all remove power. `POWER_OFF` is the second channel.

Layer 1 also covers what the cameras cannot see. Reflections from windows, screens and picture glass carry no more than the direct beam, so if direct viewing is within Class 2, a flat reflection is too. A concave mirror could focus it, so shaving mirrors stay out of the room.

**What turns the laser off**

| Input | Action |
|---|---|
| Emergency stop, head cover open, filter missing, module fault line, lean beyond 12°, over-temperature | Off and latched. A person must re-arm it |
| Photodiode behind the mirror edge sees no scan rhythm within two lines | Off and latched |
| Vision result older than 150 ms | Dark; recovers after 0.5 s of good data |
| Anyone nearer than 0.6 m (time-of-flight ring, independent of the cameras) | Dark; recovers |
| Beam turning faster than 120°/s | Dark until settled |

The turn-rate limit exists because a moving mirror can chase the raster and concentrate it. At 120°/s that adds 7.6%, which the filter's margin absorbs.

### 3.4 Face blanking

![Plan view of the beam parting around a head](figures/room_plan.svg)

Each detected head becomes a capsule of space that no ray may enter. Its length covers the uncertainty in range. Its radius is

$$r = r_\text{head} + \text{margin} + v_\text{max}\,(t_\text{now} + t_\text{hold} - t_\text{captured}) + 3\sigma_\text{bearing} R$$

with 0.12 m, 0.05 m, 2.5 m/s and 4 mrad. The delay term is the largest, so the latency budget is a safety number. These are design estimates to be replaced by measurements:

| Step, worst case | ms |
|---|---|
| Exposure | 4.0 |
| Wait for the next camera frame, 60 Hz | 16.7 |
| Readout | 8.0 |
| Head detection | 12.0 |
| Tracking and mask | 3.0 |
| Wait for the next video frame | 16.7 |
| Frame buffer inside the module (assumed) | 16.7 |
| **Total** | **77.1** |

How the simulated interlock performs over 60 random crossings per row (`python3 -m sim studies`):

| Walking speed | Missed detections | Crossings with a lit head | Closest lit ray |
|---|---|---|---|
| 1.4 m/s | 5% | 0 of 60 | 235 mm |
| 2.5 m/s | 5% | 0 of 60 | 147 mm |
| 2.5 m/s | 30% | 0 of 60 | 130 mm |
| 4.0 m/s | 5% | 0 of 60 | 18 mm |
| **6.0 m/s, running** | 5% | **17 of 60** | on the head |

**The camera layer fails for someone running, and that is why it is the third layer.** Two more gaps are not modelled. Someone stepping through a doorway inside the beam is unprotected until first detected, up to 77 ms, so doorways should be marked as permanent no-paint zones. And a detector can miss an unusual pose for many frames in a row, not at random.

### 3.5 Regulation

This is orientation, not legal advice.

- Changing how a certified laser product works counts as manufacturing it under [21 CFR 1040.10](https://www.law.cornell.edu/cfr/text/21/1040.10). Selling, lending or publicly showing the staff would bring in certification, reporting and labelling duties.
- [FDA Laser Notice 56](https://www.fda.gov/regulatory-information/search-fda-guidance-documents/laser-products-conformance-iec-60825-1-ed-3-and-iec-60601-2-22-ed-31-laser-notice-no-56) accepts IEC 60825-1 Edition 3 for classification.
- Lasers used for demonstration or entertainment are capped at Class IIIa, roughly 3R, without a variance. A Class 2 staff sits below that line.
- Use at home, among adults who know what it is, is the intended setting. Class 2 relies on blinking and looking away, so it is unsuitable for infants, sedated people, or anyone told to stare at it.

### 3.6 Measure before use

No one stands in front of the beam until all five pass:

1. Power through a 7 mm aperture at 100, 125, 160, 200 and 400 mm, with and without the filter, using a calibrated meter.
2. Beam diameter at the scanning mirror, to replace the bracket in 3.2.
3. Time to darkness on a fast photodiode, both from asserting `POWER_OFF` and from opening the supply switch.
4. Behaviour with the video removed, the supply dipped, and the module shaken: does light ever appear without scanning?
5. The same power test through the finished head, at every tilt.

---

## 4. Crown optics

### 4.1 Layout

![Section through the crown](figures/crown_section.svg)

The module stands upright in the head and fires upward. A flat first-surface mirror 60 mm above its scanner folds the beam out into the room. Two bearings below the head let projector, mirror, beam-side camera and window turn as one unit. The head is 139.7 mm across, which suits either a printed shroud or 5.5 in aluminium tube.

### 4.2 Launching the beam

| Option | Verdict |
|---|---|
| Module low in the shaft, picture sent up the tube | **Impossible.** The picture is 0.71 × distance wide. A 47.5 mm bore clips it after 67 mm |
| Raw laser up the shaft, scanner in the crown | Rejected: an exposed Class 3B beam and a home-built scanner with home-built fault detection |
| Fibre up the shaft, scanner in the crown | Same scanner problem. Worth another look only if a commercial fibre-fed scanner appears |
| **Module directly under the crown** | **Chosen.** 60 mm from scanner to mirror |

The weight argument for a low projector does not apply either: the module weighs 35 g.

### 4.3 Which part turns

![Mirror length against beam elevation](figures/mirror_size.svg)

| Beam elevation | −40° | −20° | 0° | +10° | +20° | +30° | +40° |
|---|---|---|---|---|---|---|---|
| Mirror length, projector pans with it | 27 mm | 30 | 36 | 40 | 46 | 56 | 71 |
| Mirror length, projector fixed in the shaft | 54 mm | 63 | 79 | 94 | 121 | 177 | 393 |

The fixed projector looks simpler, but it needs a mirror at least twice as long. Its picture also rolls as the mirror pans: a quarter turn puts the frame on its side, and the largest upright 16:9 window shrinks from 39° to 20–23° wide.

**In the closed head the projector therefore rides the pan stage.** The cost is a cable that has to turn. A loose spiral of flat flex allowing ±200° handles it, and the software unwinds during dark moments. An HDMI slip ring would allow endless rotation, but it is expensive and a likely source of video faults.

This also keeps the yoke, wiring and shroud permanently beside or *behind* the beam. Only the steepest tilts lose a corner of the picture to the window's edge (section 4.8). The crown turning to follow the magic is a free piece of theatre.

**The head to build is the other way round.** Mick chose it on 2027-01-01. In the [open crown](OPEN_CROWN.md) the projector stands still and one mirror of 80 × 60 mm turns above it, between four thin fins. It accepts the roll, and in return the cables and the cameras on top never turn. The rest of this section was worked out for the closed head; what differs is on the crown's own page.

### 4.4 Mirror

- **Size:** 72 × 72 mm of good surface, offset 10 mm toward its far edge. A stock 75 × 75 × 3 mm mirror has a guaranteed 71 mm clear area, so nothing needs cutting. Enhanced aluminium goes on the front face; a rear-surface mirror would add a ghost image.
- **Range:** the mirror alone gives at least 90% of the picture from −56° to +49°, and half of it from −85° to +71°. The window and hard stops narrow that; see [section 4.8](#48-checked-against-the-finished-parts).
- **Flatness:** 4–6 waves across 100 mm is enough, because each pixel uses only about 1 mm of the surface. The slow bend that remains acts as a small distortion that calibration absorbs.
- **Module offset:** the HD309's scanning mirror sits 8.8 mm from one side of the case and 6.7 mm above its base plate. The cradle places the *scanner* on the pan axis and lets the case hang to one side, so the kinematics need no offset. The model still carries one, as `decentre`, for build error.
- **Zenith:** the light reaches the mirror at 45° + elevation/2, which is edge-on at the zenith. Throughput is 75% at 60°, 50% at 70° and 25% at 80°. The dead disc on a 2.7 m ceiling is directly above the staff, where few people look. A second fixed mirror could cover it later.

### 4.5 Window

| Option | Effect on the beam |
|---|---|
| Open crown | No optical effect; dust on the mirror, fingers in the mechanism, and nothing for the cover interlock to sense |
| Fixed clear cylinder | Bends rays that miss its axis. A 3 mm acrylic wall at 65 mm radius turns a ray 20 mm off-axis by **5.5 mrad**, about 50 times the calibrated pointing error |
| **Flat window that pans with the head** | **Chosen.** Shifts rays sideways by about a millimetre and does not bend them |

That table is about the closed head. The [open crown](OPEN_CROWN.md#7-an-open-crown-and-safety), which is the one to build, needs no window. Its cover switches are on a sealed lid over the projector. The dust stays.

Use anti-reflection picture glass, flat and upright. Tilting it 5° was considered and dropped: the mirror already turns the beam through every angle, so for some tilt the reflection always comes back. With under 1% reflected twice, the faint ghost is masked in software where it matters. The filter does keep its 5° tilt, because the beam always meets it squarely. If the look demands a cylinder, put its two radii into the calibration model.

### 4.6 Seeing along the beam

| Option | Light reaching the wall | Light returning | Problems |
|---|---|---|---|
| 50/50 plate splitter | 50% | 50% | Only a quarter of the light survives the round trip; ghost image; longer path, so a bigger mirror |
| Dichroic | near 100% | near 0% at the laser colours | Blind to the projected picture |
| Dichroic passing visible, reflecting infrared | near 100% | infrared only | Useful for a camera that watches *people* along the beam, not the picture. Now the plan for eye tracking: [EYETAP_COAXIAL.md](EYETAP_COAXIAL.md) |
| Polarising splitter | near 100% if the lasers are polarised | about 50% | Works, but narrow acceptance angle (±20–25°), ghosts, about 35 mm more path, about $200 |
| **Small camera beside the scanner, same mirror** | **100%** | **100%** | 22 mm of parallax, known exactly once the room is mapped; sees about three quarters of the picture |

**Choice: the adjacent camera.** It sits 22 mm from the scanner along the tilt axis and looks off the same mirror. Its parallax is 22 mm divided by the distance, or 7 mrad at 3 m, and shrinks to a known correction once the map exists. Traced through the finished parts, it sees 77% of the picture between −34° and +30°, and 67–71% at the steep ends of the scan. The missing strip is always on the far side from the camera, so registration still has the centre and one full edge to work with. Keep the polarising splitter as a Phase 2 experiment.

**For eyes, the infrared version wins.** A later study compared every splitter by its own stray light as well as its losses. It keeps this camera for the picture and adds an infrared one behind a hot mirror, looking out from exactly the scanner's position. It fits the crown with a new filter holder. See [EYETAP_COAXIAL.md](EYETAP_COAXIAL.md).

### 4.7 The 360° ring

Four cameras sit in a fixed collar 230 mm below the mirror.

- **Why below:** the shaft hides nothing from a camera mounted on its outside, and the head above blocks only the view beyond 72° up. Traced through the finished parts, all four cameras are clear to ±71.9°.
- **Why 230 mm:** triangulation noise is z² × σ / b. With 0.45 mrad of combined angle noise that is 2 mm at 1 m, 18 mm at 3 m and 31 mm at 4 m for a single point. Fitting planes through thousands of points brings typical walls to 1–6 mm.
- **Why not a consumer 360° camera:** stitching adds delay that comes straight out of the safety budget, and a rolling shutter smears a scanned picture.
- **Camera:** OV9281, monochrome, 1280 × 800, global shutter, mounted in portrait behind a lens that covers 160° along the sensor's long side, such as the Commonlands CIL216. Most "160°" cameras quote the diagonal and are too narrow. That gives 0.125° per pixel with about 10° of overlap between neighbours. Arducam's quad kit (B0267) combines four onto one connector; whether it runs on a CM5 is not confirmed.
- **Seeing people in the dark:** an 850 nm flood, strobed in the 3 ms gap between laser frames. The projector is dark in that gap, so the detector sees faces without the picture painted over them. The module has no documented sync output, so a photodiode at the mirror's edge supplies the timing.
- **Seeing the picture:** the laser draws one spot at a time, so exposures must be whole multiples of 16.7 ms.

### 4.8 Checked against the finished parts

The simulator treats the head as ideal. [`cad/checks.py`](../cad/checks.py) traces the same light through the real 3D parts, corners included, with a 1.5 mm beam.

| Beam elevation | −42° | −38° | −30° | −22° to +18° | +30° | +38° |
|---|---|---|---|---|---|---|
| Picture that leaves the head | 85% | 93% | 97% | **100%** | 97% | 84% |
| Picture the beam camera sees | 71% | 76% | 77% | 77% | 76% | 68% |

The head keeps at least 90% of the picture from **−40° to +36°**. The losses are the outer corners, clipped by the sides of the window or, above +34°, by the end of the mirror. The scan in section 6.6 uses −42° to +38°, so it loses corners at its two extremes and nothing in between. The mirror's hard stops are at ±55° of beam elevation, where 50 to 60% of the picture is left.

---

## 5. Mechanics, heat, power and electronics

### 5.1 The stack

| Height | Section | Contents |
|---|---|---|
| 1.54–1.74 m | Head, turns | HD309 and its video board, filter, mirror and tilt motor, beam-side camera, window; tilt axis at 1.65 m |
| 1.44–1.54 m | Pan stage | Motor with hollow shaft and encoder, two bearings, cable spiral, time-of-flight ring |
| 1.31–1.44 m | Camera collar | Four cameras and their hub board, infrared floods, motion sensor, pan motor driver |
| 1.15–1.31 m | Grip | Plain tube, wiring only. Emergency stop at the top, on the back |
| 0.95–1.15 m | Compute | CM5, accelerator, regulators and fan on one sled, clamped to the wall |
| 0.85 m | Arming key | On the back, away from the hand |
| 0.35–0.48 m | Safety bay | Safety controller, normally-off relay, fuse, battery protection |
| 0.04–0.35 m | Battery | 8 × 21700 on two sleds. One or four sleds in the other builds |
| 0–0.04 m | Ferrule | Rubber tip and charging contacts, flush with the shaft. The dock holds it up at home |

The battery and safety sleds slide out through the bottom. The drawings are in [DRAWINGS.md](DRAWINGS.md).

The shaft is 6061 aluminium tube, 2 in (50.8 mm) outside with a 0.065 in wall, giving 47.5 mm inside.

- A **CM5** (55 × 40 mm) fits lengthwise. A Pi 5 (56 mm wide) and a Jetson developer kit do not.
- **Cells go in pairs, four layers high.** A pair is 43 mm across, leaving room for wiring and air. Three abreast would need 46.4 mm of a 47.5 mm bore, too tight for insulation and any dent in the tube.
- Each layer of two is one series group, so 4S2P needs only short links.

### 5.2 Standing up

| Base | Tips at | Push at 1.5 m that topples it |
|---|---|---|
| Three feet, 0.20 m radius | 10° | 4.5 N |
| **Five feet, 0.28 m radius** | **22°** | **10.3 N** |
| **No legs, standing in the home dock** | **22°** | **10.9 N** |

**The staff now has no legs.** It weighs 4.0 kg, ends in a rubber-tipped ferrule, and stands only in a separate weighted dock that also charges it. Away from the dock, someone has to hold it. It cannot usefully balance itself: [LEGLESS_STAFF.md](LEGLESS_STAFF.md) shows why. The rest of this section is about the foot with five folding legs, which stays in the drawings as an option.

On its legs, total mass is 6.9 kg with the centre of gravity at 0.56 m, from the [weighed parts list](BOM_AND_WEIGHTS.md). The first estimate was 5.8 kg and 0.47 m; the drawn head turned out nearly twice as heavy as guessed. Even the better base falls to a firm nudge, so the lean sensor cuts the laser at 12°, long before the staff goes over. A small tripod foot looks better but falls before the sensor trips. For any audience, add a ground spike, a heavier plate or a tether. The same goes for the dock.

The bare shaft rings at about 8 Hz with the head on top. Rubber pads at the foot and gentle motor profiles keep it from being excited.

### 5.3 Steering drive

| Option | Noise | Holding power | Verdict |
|---|---|---|---|
| Stepper with microstepping | Audible hum | High | Steps show on the wall |
| Hobby servo | Loud | Low | Backlash of several pixels |
| Galvanometer | Silent | Low | Travel far too small for a 72 mm mirror over ±50° |
| **Gimbal motor with field-oriented control** | **Silent** | **Low** | **Chosen**, direct drive, no gears |

[iPower GM3506 motors](https://shop.iflight.com/ipower-motor-gm3506-brushless-gimbal-motor-w-as5048a-encoder-pro1155) cost about $42 with an AS5048A encoder and have a hollow shaft for wiring. That 14-bit encoder resolves 0.38 mrad, which is enough for pan. Tilt error doubles on reflection, so the same encoder would move the picture 2.3 mm a step at 3 m, or about 1.4 pixels. The tilt axis therefore uses the bare motor with a 21-bit MT6835 encoder on its other end, which is also thinner and lets the motor fit inside the head. The beam-side camera re-checks registration each time the head settles.

The mirror's 10 mm offset leaves it slightly out of balance: 5 mN·m with the carrier included. That is under a tenth of the motor's rated torque, and heating goes with the square, so it costs well under 1% of the motor's rated heat. A counterweight was drawn and removed again. It added weight at the very top of the staff to solve a problem that is not there.

**No rubber seals near these motors.** The bearings on both axes are shielded with metal (ZZ). Rubber seals (2RS) on the pan bearings would drag with over 200 mN·m by [SKF's sum](https://cdn.skfmediahub.skf.com/api/public/0901d1968065e9e7), four times what the motor is counted on for here. The first parts list had them.

**The [program for both motors](../firmware/motor_drive/README.md) is written** and runs on simulated motors, from half to twice as strong as assumed. Its figures are for the [crown that stands still](OPEN_CROWN.md). The closed head is much heavier and would need its own.

### 5.4 Sway

The picture does not need moving parts to stay still. When the staff leans, only the warp changes. A gyro supplies fast motion, the ring camera supplies slow truth, and the estimate is projected forward to when the light leaves (section 6.7).

![Sway with and without compensation](figures/sway.svg)

In simulation, 12.4 mm of RMS picture motion on a wall 3.4 m away falls to 1.1 mm.

### 5.5 Heat

| Heat into the shaft | 8 W | 11 W | 15 W | 25 W |
|---|---|---|---|---|
| Rise at the source, if the heat were spread evenly round the tube | 11 K | 15 K | 20 K | 32 K |
| **Rise in front of the heat shoe, which touches one side** | **17 K** | **23 K** | **31 K** | **49 K** |

That is the shaft wall alone, by conduction round and along the tube, natural convection and radiation. The second row is from the later [radiator study](THERMAL_RADIATOR.md), and is the one to design by. Air rising through a 6 mm gap inside the shaft would add only 1.0 W at a 15 K rise and 2.8 W at 25 K.

The compute section makes about 13 W, so the shaft in front of it runs about 27 K above the room: 49 °C in a 22 °C room. Metal that is held should stay under 48 °C, so that part of the shaft needs a wrap, and the grip goes above it. Earlier versions of this page said 17–21 K. Clamp the boards to the tube with a thermal pad. A quiet 30 mm fan is cheap insurance; a 40 mm one does not fit beside the boards.

**An optional finned radiator** below the camera ring brings the hottest metal down to 43 °C and leaves the grip at room temperature. It weighs as much as the shaft it replaces, even with carbon below it: [THERMAL_RADIATOR.md](THERMAL_RADIATOR.md). A [thermal spine](THERMAL_SPINE.md), with heat pipes inside a carbon shaft and fins through slots in it, reaches 40 °C and weighs 290 g more than the radiator.

**The projector is the tighter thermal problem.** It makes up to 5.5 W inside a rotating head that cannot conduct into the shaft, and its manual gives 0–35 °C as the operating environment. The first version of this study asked for a finned aluminium shell. A closer look, with the parts drawn, says a printed shell is not the obstacle: it is thin and large enough to pass the heat. The air inside runs about 6 K above the room. The metal cradle holding the projector runs about 25 K above it, and that gap is set by still air inside the head.

So the printed shroud is the starting point if the 35 °C limit means air. If it means the module's case, a small stirring fan (15 K) or an aluminium shroud (10 K) is needed. Section 4 of [BOM_AND_WEIGHTS.md](BOM_AND_WEIGHTS.md#4-crown-materials) compares them. Phase 0 has to measure it.

### 5.6 Power

| Load | W |
|---|---|
| Projector and video board | 5.5 |
| Compute module | 7.0 |
| Neural accelerator | 3.0 |
| Camera ring | 1.6 |
| Beam-side camera | 0.5 |
| Infrared flood | 2.0 |
| Pan and tilt drives | 2.0 |
| Eight time-of-flight sensors, always on | 2.5 |
| Their own 3.3 V supply, what it loses | 0.3 |
| Safety board, relay coil, fan | 1.1 |
| **Total** | **25.5** |

Eight cells hold 144 Wh, for **4.3 hours** after 85% usable depth and 90% conversion. Twelve give 6.5 hours. [Molicel P50B](https://www.18650batterystore.com/products/molicel-21700-p50b-5000mah-50a-battery) cells are 5 Ah, 71 g and $10 each. Their 50 A rating is far beyond need; a cheaper 5 Ah cell works too.

LiFePO₄ is the calmer chemistry, but it holds roughly half the energy for the same volume. At under 2 A of total draw, a protected Li-ion pack with a fuse at the first cell, insulated ends and a rigid sleeve is a reasonable choice. Use a finished pack from a battery builder if spot-welding is unfamiliar. Never charge it inside the staff unattended.

### 5.7 Compute

| Option | Fits a 47.5 mm bore | Power | Notes |
|---|---|---|---|
| **CM5 + Hailo-8 M.2** | **Yes** | about 10 W | 26 TOPS; accelerator about $180 |
| Pi 5 + AI HAT+ | No | about 12 W | Good for the bench rig |
| Jetson Orin Nano Super | No, unless on a custom carrier | 7–25 W | Developer kit now [$399](https://www.cnx-software.com/2026/07/22/nvidia-increases-the-price-of-jetson-modules-and-devkits-by-up-to-101/) |

The warp is one textured mesh at 720p, which the CM5's GPU handles easily. Head detection on four small images is what needs the accelerator. The safety microcontroller is a separate chip with its own regulator and shares nothing with Linux except a heartbeat line and a mask-ready signal.

---

## 6. Mathematics

Each formula below is implemented in the named file and tested. Staff coordinates have their origin at the foot with *z* up the shaft.

### 6.1 Pointing · [`staff.py`](../sim/staff.py)

The beam rises along the shaft and meets a mirror whose normal has elevation β. To send the centre of the picture to azimuth φ and elevation θ:

$$\text{pan} = \varphi, \qquad \beta = \tfrac{1}{2}(\theta - 90^\circ)$$

One degree of mirror tilt moves the beam by two. With a tilt axis that is out of square by ε, the normal before panning is

$$\mathbf n = (\cos\beta,\; -\sin\beta\sin\varepsilon,\; \sin\beta\cos\varepsilon)$$

### 6.2 Reflection and the virtual projector · [`staff.py`](../sim/staff.py)

For a mirror through point **p** with unit normal **n**, directions and points reflect as

$$S = I - 2\,\mathbf n\mathbf n^\top, \qquad \mathbf d' = S\,\mathbf d, \qquad \mathbf x' = S\,\mathbf x + 2(\mathbf n\cdot\mathbf p)\,\mathbf n$$

Apply this to the projector itself instead of to every ray. The scanner's pivot **o** and its axes (right, down, forward) reflect to a *virtual* projector **o′**, (**r′**, **d′**, **f′**) standing behind the mirror. From the room's point of view that is simply an ordinary projector. This is exact, not an approximation, and holds for every pixel at once.

With $f_x = \frac{W/2}{\tan(\text{fov}_x/2)}$, pixel (u, v) emits along

$$\mathbf d(u,v) \propto \frac{u - W/2}{f_x}\,\mathbf r' + \frac{v - H/2}{f_y}\,\mathbf d' + \mathbf f'$$

and room point **x** is lit by the pixel

$$w = \mathbf f'\!\cdot(\mathbf x-\mathbf o'), \quad u = f_x\frac{\mathbf r'\!\cdot(\mathbf x-\mathbf o')}{w} + \frac W2, \quad v = f_y\frac{\mathbf d'\!\cdot(\mathbf x-\mathbf o')}{w} + \frac H2$$

This is linear in homogeneous coordinates, so mirror and all it packs into one 3 × 4 matrix that a GPU accepts unchanged. Since det S = −1, the picture arrives mirror-reversed; the module's horizontal-flip setting undoes it.

### 6.3 Mirror size · [`trades.py`](../sim/trades.py)

For a level beam, scanner distance *d* and half-angle *a* in the tilt plane, the law of sines gives the reach on each side of the tilt axis:

$$\ell_\pm = \frac{d\,\sin a}{\cos(45^\circ \pm a)}$$

With d = 60 mm and a = 11.5° that is 21.7 mm on the far side and 14.3 mm on the near side. The imbalance is the reason for the 10 mm offset. Other elevations are traced numerically.

### 6.4 Structured light · [`structured_light.py`](../sim/structured_light.py)

One ring pixel covers about four projector pixels, so a plain Gray code fails: its finest stripes blur to grey. The scan uses a hybrid.

1. **Gray code** names an 8-pixel cell. Eight planes across and seven down, each shown with its inverse so the comparison ignores surface colour.
2. **Four phase-shifted sinusoids** of period P = 16 pixels place the point inside the cell:

$$\phi = \operatorname{atan2}(I_1 - I_3,\; I_0 - I_2), \qquad p = \frac{P\phi}{2\pi}, \qquad u = p + P\,\operatorname{round}\!\left(\frac{u_\text{cell} - p}{P}\right)$$

Here $u_\text{cell}$ is the centre of the Gray-code cell. The cell is half a period, so a Gray code misread by one step at a cell edge does no harm.

That is 40 patterns per pose. At 11 lm each needs four frames of exposure, so 60 poses take **about three minutes**. The scan runs once per room.

### 6.5 Depth · [`recovery.py`](../sim/recovery.py)

A ring ray (**o₁**, **d₁**) and a projector ray (**o₂**, **d₂**) meet at closest approach. With **w** = **o₂** − **o₁** and c = **d₁**·**d₂**:

$$t_1 = \frac{\mathbf w\cdot\mathbf d_1 - c\,\mathbf w\cdot\mathbf d_2}{1-c^2}, \qquad \sigma_z \approx \frac{z^2\,\sigma_\text{angle}}{b}$$

A co-linear camera has c = 1, so the denominator vanishes. That is the algebra behind "no depth along the beam". The remaining steps:

- Matches whose rays miss each other by more than four sigmas are dropped.
- Estimates of the same ring pixel from several poses are combined by weighted median.
- Large planes are found by RANSAC, and points near corners are re-assigned using misfit along the camera ray plus the labels of their neighbours.
- Points slide along their own camera ray onto their plane, and the mesh is cut at depth jumps.

### 6.6 Self-calibration · [`calibration.py`](../sim/calibration.py)

A hand-built head is off by degrees and millimetres. Eleven numbers describe that: pan zero, tilt zero, axis skew, projector rotation (3), projector position (3), mirror face offset and tilt-axis offset. They are found from the scan itself by requiring that matching rays intersect:

$$\min_{\boldsymbol\theta} \sum_i \rho\!\left(\frac{\mathbf d_1 \cdot \widehat{(\mathbf o_1 - \mathbf o_2)\times\mathbf d_2}}{\sigma}\right) + \text{floor terms} + \sum_k \left(\frac{\theta_k - \theta_k^0}{\sigma_k}\right)^2$$

ρ is a Cauchy loss that ignores outliers, and the last term is the build tolerance. The solver is Levenberg–Marquardt with the outlier threshold tightened in stages.

**Scan at several elevations.** The baseline is vertical, so on one level sweep a tilt error looks just like a depth error. Over 12 random builds:

| Scan | Median pointing error, mrad (range) |
|---|---|
| As built, uncalibrated | 30 (7–65) |
| One level sweep | 2.0 (0.9–3.3) |
| **Five elevations** | **0.19 (0.05–0.27)** |
| Five elevations, floor not used | 0.21 (0.08–0.49) |

The floor looks like the obvious reference, but it is not what makes this work. Varied tilt does that, and the floor is a cross-check.

### 6.7 Staying locked · [`stabilize.py`](../sim/stabilize.py), [`calibration.py`](../sim/calibration.py)

For each lean axis, a filter tracks angle α and gyro bias b. The gyro integrates at 1 kHz. A camera fix captured at time $t_c$ arrives late, so it is compared with what the filter believed *then*:

$$e = \alpha_\text{cam} - \alpha(t_c), \qquad \alpha \leftarrow \alpha + 0.25\,e, \qquad b \leftarrow b - 0.6\,e$$

The warp uses the lean predicted for the moment of emission, $\alpha + \dot\alpha\,\tau$, with τ about 33 ms.

After a knock or a move, the full six-degree pose is re-solved from ring-camera sightings of mapped points:

$$\min_{R,\mathbf t}\sum_i \rho\left(\left\| \widehat{(R^\top(\mathbf x_i-\mathbf t) - \mathbf c_i)} \times \mathbf b_i \right\| / \sigma\right)$$

In test, a 1.8° and 25 mm knock is recovered to within 4 mm at 3 m, with a tenth of the landmarks deliberately wrong.

### 6.8 Warping · [`painting.py`](../sim/painting.py)

For each frame:

1. Build the 3 × 4 matrix from the encoder angles, the calibration and the predicted lean.
2. Rasterise the room mesh with it, writing room position per projector pixel, with a depth buffer. The projector is treated as a camera.
3. Colour each pixel from its room position. *World-locked* content sits on a surface like a mural. *Viewer-locked* content is computed from one person's eye, so a flat sigil looks whole even when it crosses a corner.
4. Black out unmapped pixels, then apply the face mask last.

Step 3 should also divide by surface reflectance and multiply by r²/cos(incidence), to even out brightness. The reflectance map comes free from the white and black scan frames. This is specified but not simulated.

---

## 7. What the simulator shows

The twin builds a staff with random errors at the limits of its tolerances and gives the algorithms only camera data. It then checks them against the true room.

![Before and after correction, across a chimney edge](figures/illusion_before_after.png)

*Left: the raw picture, seen from the audience. Right: after the staff has mapped the room and warped the picture for that viewer. The sigil crosses from the chimney breast to the wall 0.3 m behind it.*

![Long exposure of 21 footprints](figures/sweep_long_exposure.png)

*A long exposure of the beam visiting 21 positions. The dressing is world-locked, so each piece lands in the right place whichever position painted it.*

| Result (seed 7, [`report.json`](figures/report.json)) | Value |
|---|---|
| Pointing error, before and after calibration | 25.7 → 0.11 mrad (median) |
| Mapped surface error | 2.1 mm median, 8.2 mm at the 99th percentile |
| Where the picture lands | 1.4 mm median, 10 mm at the 90th, 13 mm at the 99th |
| The same, uncorrected | 240 mm median |
| Lit rays on heads, two people crossing | 0, against 5,284 without the interlock |
| Picture sway, RMS | 12.4 → 1.1 mm |

![Safety walk-through](figures/safety_walkthrough.svg)

**What the simulator leaves out**

| Not modelled | Likely effect |
|---|---|
| Speckle on the scan patterns | Perhaps a third of a projector pixel of extra noise |
| Shiny, black or transparent surfaces, light bouncing between walls | Holes and false points; holes are left unpainted |
| Encoder noise and motor settling | About one pixel, until the beam-side camera corrects it |
| Lens distortion beyond a 0.4 mrad residual | Depends on the lens calibration |
| Window distortion | Small for the flat window |
| Head detection itself | The model is random misses plus noise; real failures cluster |
| Brightness correction | Uneven brightness across surfaces |

---

## 8. Build plan and BOM

Prices are in US dollars, without shipping, tax and tools. Both tables are generated from the [shopping list](../procurement/master_bom.csv) by `python3 -m procurement --write`. Each seller's name leads to an order sheet with every part, its price and where the price comes from. **When to order what, and when to stop, is in the [ordering playbook](../procurement/ORDERING_PLAYBOOK.md).** What each part is for is in [BOM_AND_WEIGHTS.md](BOM_AND_WEIGHTS.md#5-parts-list).

### Phase 0: bench rig

Goal: prove the safety case, the optics and the calibration on a table, inside a closed black box, before building anything that looks like a staff.

<!-- table: phase 0 -->
| Seller | Lines | Cost |
| --- | ---: | ---: |
| [Thorlabs](../procurement/orders/wave1/thorlabs.md) | 4 | 1,199 |
| [Akizuki Denshi](../procurement/orders/wave1/akizuki-denshi.md) | 2 | 301 |
| [DigiKey](../procurement/orders/wave1/digikey.md) | 9 | 227 |
| [NoIR LaserShields](../procurement/orders/wave1/noir-lasershields.md) | 1 | 182 |
| [Edmund Optics](../procurement/orders/wave1/edmund-optics.md) | 2 | 167 |
| [Home Depot](../procurement/orders/wave1/home-depot.md) | 4 | 155 |
| [Amazon](../procurement/orders/wave1/amazon.md) | 8 | 140 |
| [Newark](../procurement/orders/wave1/newark.md) | 1 | 84 |
| [Waveshare](../procurement/orders/wave1/waveshare.md) | 2 | 78 |
| [MyHeatSinks](../procurement/orders/wave1/myheatsinks.md) | 1 | 75 |
| [iFlight](../procurement/orders/wave1/iflight.md) | 2 | 66 |
| [Laser Institute of America](../procurement/orders/wave1/laser-institute-of-america.md) | 1 | 29 |
| [eBay](../procurement/orders/wave1/ebay.md) | 1 | 28 |
| [Pololu](../procurement/orders/wave1/pololu.md) | 1 | 23 |
| [Adafruit](../procurement/orders/wave1/adafruit.md) | 1 | 20 |
| [TestEquity](../procurement/orders/wave1/testequity.md) | 1 | 13 |
| [CDW](../procurement/orders/wave1/cdw.md) | 1 | 9 |
| **Total** |  | **2,796** |
| **With 15% contingency** |  | **3,220** |
<!-- end -->

**Leave Phase 0 only when**

1. All five measurements in section 3.6 pass.
2. A calibrated picture lands within 5 mm (median) on a box and a wall 2 m away.
3. Time from camera exposure to changed light on the wall is measured and is under 77 ms.
4. The steering drive is inaudible at 1 m in a quiet room.
5. The speckle is judged acceptable, by eye, with and without mirror dither.

If test 1 fails, stop and change the projector. Nothing else in the design rescues it.

### Phase 1: freestanding staff

Builds the Balanced staff without legs, on the carbon shaft with heat pipes, and its dock. Reuses the projector, filter, motors, drivers, beam camera, motion sensor, safety parts and one time-of-flight board from Phase 0.

<!-- table: phase 1 -->
| Seller | Lines | Cost |
| --- | ---: | ---: |
| [Machine shop, by quote](../procurement/orders/wave2/machine-shop-by-quote.md) | 9 | 1,155 |
| [DragonPlate](../procurement/orders/wave2/dragonplate.md) | 3 | 653 |
| [JLC3DP](../procurement/orders/wave2/jlc3dp.md) | 12 | 370 |
| [McMaster-Carr](../procurement/orders/wave2/mcmaster-carr.md) | 26 | 198 |
| [SendCutSend](../procurement/orders/wave2/sendcutsend.md) | 3 | 135 |
| [OSH Cut](../procurement/orders/wave2/osh-cut.md) | 1 | 95 |
| [Amazon](../procurement/orders/wave2/amazon.md) | 9 | 85 |
| [Ellsworth Adhesives](../procurement/orders/wave2/ellsworth-adhesives.md) | 1 | 60 |
| [DigiKey](../procurement/orders/wave2/digikey.md) | 4 | 55 |
| [Zoro](../procurement/orders/wave2/zoro.md) | 4 | 53 |
| [First Surface Mirror](../procurement/orders/wave2/first-surface-mirror.md) | 1 | 45 |
| [Thorlabs](../procurement/orders/wave2/thorlabs.md) | 1 | 37 |
| [TestEquity](../procurement/orders/wave2/testequity.md) | 1 | 33 |
| [Aircraft Spruce](../procurement/orders/wave2/aircraft-spruce.md) | 2 | 21 |
| [Target](../procurement/orders/wave2/target.md) | 1 | 19 |
| [Home Depot](../procurement/orders/wave2/home-depot.md) | 1 | 12 |
| [Rock West Composites](../procurement/orders/wave2/rock-west-composites.md) | 1 | 12 |
| [Prusa Research](../procurement/orders/wave2/prusa-research.md) | 1 | 11 |
| [CDW](../procurement/orders/wave2/cdw.md) | 1 | 10 |
| [US Plastic](../procurement/orders/wave2/us-plastic.md) | 1 | 6 |
| [Waveshare](../procurement/orders/wave2/waveshare.md) | 1 | 6 |
| [JLCPCB](../procurement/orders/wave3/jlcpcb.md) | 45 | 660 |
| [RobotShop](../procurement/orders/wave3/robotshop.md) | 1 | 309 |
| [Pololu](../procurement/orders/wave3/pololu.md) | 4 | 306 |
| [Commonlands](../procurement/orders/wave3/commonlands.md) | 1 | 236 |
| [Amazon](../procurement/orders/wave3/amazon.md) | 18 | 232 |
| [PiShop.us](../procurement/orders/wave3/pishop-us.md) | 2 | 194 |
| [Waveshare](../procurement/orders/wave3/waveshare.md) | 3 | 193 |
| [PCBWay](../procurement/orders/wave3/pcbway.md) | 1 | 120 |
| [Battery Junction](../procurement/orders/wave3/battery-junction.md) | 1 | 114 |
| [DigiKey](../procurement/orders/wave3/digikey.md) | 17 | 111 |
| [Newark](../procurement/orders/wave3/newark.md) | 3 | 110 |
| [Home Depot](../procurement/orders/wave3/home-depot.md) | 1 | 35 |
| [BesTech Power](../procurement/orders/wave3/bestech-power.md) | 1 | 30 |
| [Jameco](../procurement/orders/wave3/jameco.md) | 1 | 13 |
| [CDW](../procurement/orders/wave3/cdw.md) | 1 | 11 |
| [Data Alliance](../procurement/orders/wave3/data-alliance.md) | 1 | 10 |
| [Adafruit](../procurement/orders/wave3/adafruit.md) | 1 | 6 |
| [IMR Batteries](../procurement/orders/wave3/imr-batteries.md) | 1 | 1 |
| **Total** |  | **5,762** |
| **With 20% contingency** |  | **6,910** |
<!-- end -->

On the plain aluminium shaft it would cost about $1,400 less. On its legs, the ferrule and dock in place of the foot add $380.

**Phase 1 is finished when**

1. The Phase 0 safety measurements are repeated through the finished head and pass.
2. Pulling any single wire on the safety board turns the laser off.
3. The staff maps an unfamiliar room unaided in under five minutes.
4. A sigil stays within 5 mm on a wall 3 m away while someone taps the shaft.
5. A mannequin head pushed through the beam at 2.5 m/s stays dark in 100 passes out of 100.
6. It runs for four hours on a charge, with the air around the projector below 35 °C.

### Later ideas

- Gen 2, with three 4K projectors: [HOLODECK_HIRES.md](HOLODECK_HIRES.md).
- Eye-sized masks in place of head-sized ones: [EYE_SAFE_ANTIMAP.md](EYE_SAFE_ANTIMAP.md).
- An event camera in place of the scan patterns. [Muglikar et al.](https://arxiv.org/abs/2111.15510) recovered depth from one 16 ms sweep of a Sony laser projector, which would let the staff follow moving surfaces.
- A second fixed mirror for the zenith.
- Two or three heads, to hold several windows at once.
- An infrared camera sharing the scanner's exact viewpoint, for eye tracking: [EYETAP_COAXIAL.md](EYETAP_COAXIAL.md). It leaves room for a polarising splitter in the same holder.

---

## 9. Risks and open questions

| Risk | Why it matters | How it gets settled |
|---|---|---|
| **The module shows a stationary beam during some fault** | Class 3B exposure, faster than any added electronics | Fault tests in 3.6, first week of Phase 0. A bad result stops the project on this module |
| The real beam is narrower than 0.6 mm | The 0.75 margin shrinks; at 0.45 mm it is gone | Measure the beam; fit OD 0.6 if needed |
| 11 lm is too dim to enjoy | It is the point of the project | Tape the filter on and look, on day one |
| Module overheats in the head | Rated only for surroundings up to 35 °C | Thermocouple in Phase 0; then a stirring fan or an aluminium shroud |
| The four-camera kit does not run on a CM5 | The depth map and the face detector both depend on it | Ask Arducam; test it on the bench with a Pi 5 before buying the CM5 |
| A printed or machined part does not fit | Every size comes from data sheets, not from parts in the hand | Buy the motors, module and cameras first, measure, then make the parts |
| Speckle spoils fine glyphs | Looks cheap up close | Judge in Phase 0; dither, bolder artwork |
| Module goes out of production | Whole head is built around it | Buy the spare early |
| Video delay inside the module is longer than one frame | Widens every blanking zone by 2.5 mm per ms | Measure with a photodiode |
| Staff is knocked over or dropped | 4.6 kg with glass at the top, down in 1.3 s once it leans 5° | [Dock](LEGLESS_STAFF.md#how-steady-is-the-dock), tether, [lean cut-off at 12°](../firmware/interlock_mcu/README.md#leaning-and-falling) |
| Charging contacts are touched or get wet | They are bare metal at the tip of a walking stick | A switch that stays off until the dock is recognised; test 4 of [the dock](LEGLESS_STAFF.md#6-build-and-test) |

**Questions for Ultimems before buying:** the beam diameter and divergence at the scanner; how fast the lasers go dark on a scan fault; whether there is a frame-sync output; how much video delay the module adds; whether the 35 °C limit is for the air or the case; and whether they have any objection to an external mirror behind a filter.
