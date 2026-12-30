# Several sensors round one mirror

> "If we spin the diverter we can have several cameras around the staff looking at the splitter with the same light path length... I was thinking multi-sensor." (Mick, 2026-12-26)

The [EyeTap study](EYETAP_COAXIAL.md) puts one infrared camera at the projector's own viewpoint, with a hot mirror at 45°. This page asks what happens if that mirror can turn about the beam and hand the same view to a ring of sensors that stand still.

Every calculated number comes from [`sim/turret.py`](../sim/turret.py), and the fit in the crown from [`cad/turret.py`](../cad/turret.py):

```
python3 -m sim turret --tables     # about 1 s; the figure, turret.json and the tables below
```

Contents: [1 Summary](#1-summary) · [2 One viewpoint](#2-one-viewpoint-at-every-station) · [3 Waste light](#3-where-the-waste-light-goes) · [4 Spinning](#4-spinning-all-the-time) · [5 Stepping](#5-stepping-from-station-to-station) · [6 The stations](#6-the-four-stations) · [7 Size and fit](#7-size-and-fit) · [8 Build and test](#8-build-and-test) · [9 Limits](#9-what-is-assumed)

> **Status:** calculated, not built. Nothing here changes the rule that the staff must be safe with every camera switched off.

---

## 1. Summary

**The geometry works. The turning does not earn its place.** All four stations see the room from exactly the projector's viewpoint, at the same distance. But a mirror that turns about the beam sweeps the view as it goes, and the light is too weak for flashes short enough to freeze it. Three of the four jobs can be done with the mirror standing still.

![Four stations round one plate, the smear, and the timing](figures/eyetap_multisensor_turret.svg)

| Station | Idea | Result | Build |
|---|---|---|---|
| 0° | Infrared eye camera | Works, as in the EyeTap study | **Yes. The mirror stays here** |
| 90° | Coaxial colour camera | Sharp, but stray light leaves it worse than the camera beside the lens | No. Keep the side camera |
| 180° | Photodiode that checks the beam | Works, and needs no turning: the waste light already lands there | **Yes, in the light trap** |
| 270° | Thermal or range sensor | A gold mirror would reflect body heat, but the staff's glass front window stops it | **Yes, but in the camera collar**, with its own hole |

**A pulsed laser instead of the lamp does fix the light, but not the rest.** At 300 rpm some 52 small laser modules would freeze the view. But the camera behind the mirror then sees an eye five times a second, not 120. The same laser is worth having with the mirror standing still: [4.6](#46-a-pulsed-laser-instead-of-the-lamp).

**What to keep from the timing idea.** Locking the camera shutter and the infrared flash to the laser's 3 ms dark gap is right, and it needs no moving part. The flash decides when the picture is taken, and the mirror stays put.

**A stepping version is worth building once, on the bench.** It is the cheapest way to compare mirrors and sensors at one viewpoint. In a finished staff it could move only while the picture is dark.

---

## 2. One viewpoint at every station

The rule is Mann's: the camera's entrance pupil and the projector's must be the same distance from the middle of the mirror. In Gen 1 that is 23.6 mm. Turning the mirror about the beam carries the camera's place round a circle and changes nothing else.

| Station | Sensor | Pupil to plate, mm | Pupil to a spot 2 m out, m | Most it disagrees with the projector, 0.5 to 5 m, mm |
|---|---|---|---|---|
| 0° | Infrared eye camera | 23.56 | 2.000 | 0.10 |
| 90° | Colour camera | 23.56 | 2.000 | 0.20 |
| 180° | Photodiode | 23.56 | 2.000 | 0.10 |
| 270° | Thermal or range sensor | 23.56 | 2.000 | 0.20 |

The path is 2.000 m from each station's pupil to a lit spot 2 m away, the same as the projector's own. What disagreement remains comes from the thickness of the glass, which shifts the beam sideways by 0.35 mm in a direction that turns with the plate.

**Three things do change as it turns.**

- **The picture rolls.** Each station sees the room turned by its own angle, as in any [scanner with a turning 45° mirror](https://wp.optics.arizona.edu/optomech/wp-content/uploads/sites/53/2016/10/DeBruin-1992.pdf). Software turns it back.
- **An error in the angle moves the view by the same angle, not by twice it.** One milliradian swings the view by 1 mrad and rolls it by 1 mrad, and slides the viewpoint by 0.023 mm. Tilting the mirror would double the angle. Turning it about the beam does not.
- **The mirror has to be larger.** It must catch the picture whichever way it faces: 34 mm square, against 20 × 27 mm at one fixed station.

---

## 3. Where the waste light goes

**A 45° mirror throws the light it rejects straight away from the camera it faces.** The hot mirror rejects a tenth of the picture, 4.9 mW of 48.5 mW. With an even number of stations, another sensor stands exactly in that light.

| Stations | Gap between the waste light and the nearest lens |
|---:|---|
| 2 or 4 | none: it shines into the opposite sensor |
| **3** | **22° clear** |
| 5 | overlaps by 2° |

So if a ring is ever built, it should have **three** stations. The light trap cannot stay where it is either. It would have to turn with the mirror.

---

## 4. Spinning all the time

> "Time the system in sync with the frequency of the cameras, and mirror position." (Mick)

A spindle locked to the laser's 60 frames a second could face each station in turn, fire the camera's trigger from its encoder, and flash the infrared lamp in the dark gap between two frames. That gap is 3.08 ms.

### 4.1 The view sweeps

The mirror turns the view as fast as it turns itself. An eye-camera pixel is 0.61 mrad wide, or 0.035°.

| Spin, rpm | 1 µs, px | 10 µs, px | 100 µs, px | 500 µs, px | 2 ms, px |
|---|---|---|---|---|---|
| 15 | 0.0026 | 0.026 | 0.26 | 1.3 | 5.1 |
| 60 | 0.01 | 0.1 | 1 | 5.1 | 20 |
| 300 | 0.051 | 0.51 | 5.1 | 26 | 102 |
| 1,800 | 0.31 | 3.1 | 31 | 154 | 614 |
| 3,600 | 0.61 | 6.1 | 61 | 307 | 1,229 |
| 7,200 | 1.2 | 12 | 123 | 614 | 2,458 |

At 1,800 rpm the present 2 ms flash smears the view across 22°. At 3,600 rpm the dark gap alone is 67° of turn.

### 4.2 A flash short enough has too little light

For half a pixel of smear, the flash may last 1.6 µs at 1,800 rpm and 0.8 µs at 3,600 rpm. The pupil of an eye 3 m away gives a signal-to-noise ratio of 7.1 with today's 2 ms flash. At 10 µs it gives 0.08.

A stronger lamp does not close the gap. The [data sheet of the lamp](https://look.ams-osram.com/m/17f34037dffb9adb/original/SFH-4715AS-A01.pdf) allows 5 A for short pulses, five times the present current. Even if light rose in step with current, which it does not quite do, the ratio would be 0.4 at 10 µs and 0.03 at 3,600 rpm. That is 490 times less light than the flash has now.

### 4.3 What each sensor could stand

| Sensor | How long it must look | Fastest continuous spin, rpm | One step there and back, ms | Walking head moves meanwhile, m |
|---|---|---|---|---|
| Eye camera, 850 nm, today's flash | 2 ms flash | 1.5 | 218 | 0.30 |
| Eye camera, shortest useful flash | 10 µs flash at the lamp's limit | 293 | 218 | 0.30 |
| Colour camera | one whole laser frame: each spot is lit once in it | 0.18 | 218 | 0.30 |
| Photodiode | one laser line; it forms no picture | 22,080 | 218 | 0.30 |
| Thermal camera, uncooled | pixels take 12 ms to warm or cool | 2.5 | 266 | 0.37 |
| Range sensor, 8 × 8 zones | one 15 Hz reading | 7 | 268 | 0.37 |

**Only the photodiode is content on a spinning mirror**, because it forms no picture. A global shutter does not help the eye camera. It starts and stops all rows together, but the view still moves while they are open.

**The colour camera is the worst off.** The laser lights each spot once per frame, so the camera must look for a whole 16.7 ms frame to see a whole picture.

**The thermal camera cannot be strobed at all.** Its pixels are small plates that warm up, with a time constant [on the order of 12 ms](https://cdn.sparkfun.com/assets/f/6/3/4/c/Lepton_Engineering_Datasheet_Rev200.pdf) (FLIR quotes [8 to 12 ms](https://www.flir.com/discover/rd-science/high-speed-thermal-cameras--the-need-for-speed/) for the type). In one 3 ms gap a pixel gets only 23% of the way to its new reading. It needs 55 ms to come within 1%.

**It also looks less often.** Each station gets one look per turn. The eye tracker needs 120 looks a second, which is 7,200 rpm.

### 4.4 The timing would be the easy part

At 3,600 rpm a quarter of a pixel is 0.4 µs. A hardware timer can do that. The present 14-bit encoder has steps of 0.6 pixel, so its reading would have to be smoothed over the turn. Friction would cost 2 W at 1,800 rpm and 4 W at 3,600 rpm, for an assumed 10 mN·m of drag. All of it would become heat beside the projector.

### 4.5 A way to spin that does not smear

**Turn the plate about its own face instead of about the beam, like a colour wheel.** The face never tilts, so the view stands perfectly still. Only the coating that passes through the beam changes: hot mirror, then clear, then polariser.

It has two limits. Every sector sends its light the same way, so it chooses between coatings, not between places. And it is large: with two sectors, a 97 mm disc is clean for 54% of the time, and a 135 mm disc for 73%. The rest is joints crossing the beam. Any wobble counts double: 1 mrad moves the view 3.3 pixels.

### 4.6 A pulsed laser instead of the lamp

> Re-evaluate the spinning turret with microsecond pulsed 850 nm laser strobes. ([Issue #5](https://github.com/mickdarling/technostaff/issues/5))

Section 4.2 ruled out the lamp. Laser arrays, called VCSELs, are stronger for their size, and the light they need is not dangerous when it comes from a broad enough face. This section uses a real part, the [EGA2000-850-N](https://look.ams-osram.com/m/5c8c3bb3d2585f97/original/EGA2000-850-N-Industrial-High-Power-Flood-Illuminator.pdf): 4.1 mm square, with its own diffuser, 3.6 to 4.8 W at 5 A in pulses of 100 µs. One shop [asks about $6](https://dasenic.com/product/ams-osram-asbx-00). The numbers come from [`sim/strobe.py`](../sim/strobe.py).

| Spin, rpm | Eye pictures a second | Walking head moves between two, m | Longest sharp flash, µs | Laser modules for today's light | Light at the peak, W | Of the Class 1 limit, one flash |
|---|---|---|---|---|---|---|
| 300 | 5 | 0.28 | 9.8 | 52 | 216 | 4% |
| 600 | 10 | 0.14 | 4.9 | 103 | 431 | 2% |
| 1,800 | 30 | 0.05 | 1.6 | 307 | 1,294 | 0.5% |
| 3,600 | 60 | 0.02 | 0.81 | 614 | 2,588 | 0.3% |
| 7,200 | 120 | 0.01 | 0.41 | 1,227 | 5,176 | 0.1% |

**The light can be had.** Today's flash puts out 2 mJ for each steradian. In 10 µs that takes 52 modules, a patch about 30 mm square that costs some $310. Eye safety does not forbid it: one flash is 4% of the Class 1 limit, because the light comes from many broad faces and not from a point.

**The looks cannot.** A mirror that turns shows an eye to its camera once a turn, however bright the flash is. At 300 rpm that is five times a second, and a walking head moves 0.28 m between two looks. The dark disc round a head is 0.17 m in radius. For 120 looks a second the mirror has to turn at 7,200 rpm, where the flash may last 0.41 µs and takes 1,227 modules.

**No other sensor gains from it.** The colour camera watches the projector's own light, which no flash can hurry: at 300 rpm its picture would smear by 853 pixels. The thermal camera cannot be strobed. The photodiode needs no picture. So the flash would help only the one sensor that is best served by a mirror standing still.

**And the picture would flicker.** All of the projector's light passes through the turning plate. A coating at 45° passes the two directions of polarisation differently, and laser light is polarised, so the brightness would rise and fall twice a turn. At 300 rpm that is 10 times a second, near where eyes are most sensitive to it. How much is not known: the HD309's polarisation is not published.

| Scheme | Eye pictures a second | Flash, µs | Smear from turning, pixels | Signal to noise, eye at 3 m | Laser modules | Places a sensor can stand |
|---|---|---|---|---|---|---|
| **Mirror stands still, today's lamp** | 120 | 2,000 | 0 | 7.1 | — | 1 |
| **Mirror stands still, laser flash** | 120 | 167 | 0 | 5.6 | 2 | 1 |
| Disc turning in its own plane | 60 | 2,000 | 0 | 7.1 | — | 1 |
| 45° mirror spinning at 300 rpm, laser flash | 5 | 9.8 | 0.5 | 7.1 | 52 | 4 |
| 45° mirror spinning at 600 rpm, laser flash | 10 | 4.9 | 0.5 | 7.1 | 103 | 4 |
| 45° mirror spinning at 7,200 rpm, laser flash | 120 | 0.41 | 0.5 | 7.1 | 1,227 | 4 |

**Use the laser with the mirror standing still.** Two modules, one each side of the window where the lamps are now, give 67% of today's light in a flash of 167 µs instead of 2 ms. That buys two things:

- **Sharp eyes while the head turns.** Today's flash smears an eye by half a pixel once the head pans faster than 9° per second. The short one allows 106° per second.
- **12 times less room light.** The camera's shutter can close with the flash. The [camera's data sheet](https://community.infineon.com/gfawx74859/attachments/gfawx74859/jpusbsuperspeed/235/2/OmniVision_OV9281.pdf) allows exposures down to one row of the picture, about 9 µs at 120 pictures a second.

The price is a signal-to-noise ratio of 5.6 instead of 7.1, and a laser more in the safety case. By our estimate it is far inside Class 1: 8% of the limit for one flash, 6% for the average, and a driver that sticks on needs 2.6 s to reach it. That is arithmetic, not a classification. The driver should still store only one flash in a capacitor, so that it cannot stick on at all.

**Verdict on issue #5:** the spinning turret stays out, now because of the looks and no longer because of the light. Try the two modules on the EyeTap bench rig before the lamps are bought for the crown.

---

## 5. Stepping from station to station

A stop-and-go mirror has no smear. A small ring motor turns it, and three magnets pull a ball into a notch.

| | |
|---|---|
| Turning part | 45 g at 24 mm radius |
| Quarter turn, 40 mN·m left over for speed | 64 ms |
| The same, with settling and one check picture | 100 ms |
| Half turn, moving only | 90 ms |
| Notch repeats to 10 µm | 0.42 mrad: 0.7 pixel, or 1.25 mm on a wall 3 m away |
| Power at rest | none; the notch holds it |

**One trip to the next station and back leaves the eye tracker blind for 218 ms.** A walking head moves 0.30 m in that time. The dark disc drawn round a head is 0.17 m in radius, so a head can walk out of it. The mirror may therefore move only while the picture is off: at start-up, between scenes, or while the room is being measured.

---

## 6. The four stations

### Station 1, 0°: infrared eyes

This is the [EyeTap camera](EYETAP_COAXIAL.md#6-bright-pupils) as designed. The mirror stands here whenever a picture is being shown.

### Station 2, 90°: colour

The colour camera would watch the projector's own picture on the wall, to learn the wall's colour and the projector's. Its trouble is [stray light](EYETAP_COAXIAL.md#5-stray-light-the-real-enemy): laser light scattered by dust on shared glass goes straight back into it.

| Colour camera looks through | Picture reaching the wall | Stray light against the picture | Signal to noise, one frame | Best after averaging | Frames to reach 20 | Best on 7% dark paint |
|---|---|---|---|---|---|---|
| The hot mirror itself | 27% | 92.81× | 0.3 | 1.1 | never | 0.2 |
| 50/50 facet | 16% | 20.62× | 1.2 | 4.9 | never | 0.7 |
| Polariser facet, crossed film | 27% | 3.16× | 2.9 | 32 | 79 | 4.4 |
| Hot mirror in front, polariser behind | 23% | 4.19× | 2.0 | 24 | 337 | 3.3 |
| **Today's camera beside the lens** | 32% | 0.94× | 8.0 | 106 | 6 | 15 |

**A turning carrier does solve the trade-off that a fixed plate has.** With a hot mirror on one facet and a [polarising plate](EYETAP_COAXIAL.md#4-the-diverters-compared) with a crossed film on the other, the eye camera keeps its light and the colour camera gets a usable picture of pale walls: a ratio of 20 after 79 frames, or 1.3 seconds.

**A two-sided plate does nearly as well without turning.** The hot coating faces the room and the polariser faces the projector. It costs 15% of the picture for good, and needs 337 frames.

**The small camera beside the lens still beats both.** It reaches 20 in 6 frames, because its light never touches the shared glass. On dark paint it comes closest too: 15, against 4.4 for the best shared path. It sees the wall from 22 mm to one side, and that does not matter for colour. A mirror turned to 90° would even block part of its view.

### Station 3, 180°: is the beam healthy?

**This station needs no turning, because the waste light lands on it all the time.** A bare 5 mm photodiode in the light trap would see about 79 µA whenever a full white picture is on.

| It can tell | How |
|---|---|
| The dark filter is missing | The reading jumps 3.2 times |
| A colour of laser has faded or failed | One plain colour at a time, compared with the first day |
| The mirror has slipped or cracked | The reading falls away |

**It must not be called eye protection.** It needs one scan line to notice anything, 38 µs. A beam that stops scanning passes the Class 2 limit in 1.3 µs. The filter and the module's own shut-off remain the safety parts, as [ARCHITECTURE.md](ARCHITECTURE.md) section 3 sets out. The photodiode is a start-up check that costs $15.

### Station 4, 270°: heat or distance

Body heat is light at 8 to 14 µm. **Ordinary glass stops all of it.** [FLIR says the same](https://www.flir.com/discover/home-outdoor/can-thermal-imaging-see-through-walls/) of its cameras and windows.

| Material |  | Visible | 850 nm | 8 to 14 µm (body heat) |
|---|---|---|---|---|
| Ordinary or anti-reflection glass | passes | 98% | 95% | 0 |
| Fused silica hot mirror | passes | 85% | 3% | 0 |
| Germanium, uncoated | passes | 0 | 0 | 47% |
| Zinc selenide, uncoated | passes | 67% | 69% | 71% |
| Clear zinc sulphide, uncoated | passes | 71% | 73% | 75% |
| Protected gold mirror | reflects | 60% | 96% | 98% |
| Aluminium mirror | reflects | 90% | 85% | 97% |

**A metal mirror facet does fix the diverter.** [Protected gold](https://www.newport.com/p/10D20ER.4) reflects over 98% from 1.7 to 20 µm, and the staff's aluminium steering mirror does nearly as well.

**It does not fix the window.** The heat still has to come in through the crown's glass front. Off a gold facet the share that arrives is:

- **0%** with the present glass window
- **72%** with a window of [clear zinc sulphide](https://www.edmundoptics.com/f/zinc-sulfide-cleartran-windows/14004). Stock ones stop at 50 mm across and [cost about $660](https://www.edmundoptics.com/p/50mm-diameter-3-12mum-ar-zinc-sulfide-window/18854/). The crown needs one two to three times as wide
- **100%** through its own small hole in the camera collar, with no mirror at all

**And it has no need of the shared viewpoint.** A small thermal camera of the Lepton class sees 19 mm to a pixel at 3 m. A head is 8 pixels wide and an eye is a fifth of one. It can say "a warm person is there, not a photograph". It cannot aim a mask. Being 200 mm below the beam costs it nothing.

**Distance sensors belong in the collar too.** The [VL53L8CX](https://www.st.com/resource/en/datasheet/vl53l8cx.pdf) already chosen sees 45° in 8 × 8 zones at up to 15 readings a second. Eight of them look all round the staff there. One behind a mirror would see one way.

---

## 7. Size and fit

**Gen 1: the ring has to ride on the pan stage.** The projector, its steering mirror and the window already turn together, and a ring fixed to the shaft would lose sight of the mirror. So the ring saves no slip rings and no ribbons: today's cameras cross the pan joint on the same flat cable already.

| | Diameter |
|---|---|
| Gen 1, full camera boards at opposite stations | 110 mm, inside the 140 mm crown |
| Gen 2, the same | 128 mm, where the projectors stack every 86 mm |

Block shapes of the plate, a ring bearing and the sensors were tried in the finished Gen 1 crown:

- **A 36 mm plate that turns through all angles** clears everything only while the beam points at least 5° down. Turned away from the window, it meets the steering mirror or its carrier when the beam points higher.
- **A full camera at 90°** cuts into the bearing arm of the mirror yoke. At 270° it touches the mirror carrier when the beam points more than 40° up.
- **Flat 9 mm modules and photodiodes** fit at every station.
- **The sensor that checks the filter would have to move.** The plate touches it in four of its eight positions. The laser interlock does not work without it, so a new filter holder has to give it another place: [issue #50](https://github.com/mickdarling/technostaff/issues/50).
- **The larger plate also dims the picture.** It clips 6% of it at 10° below level and 18% at 30° below.

**Gen 2: it does not fit between the projectors.** Each of the three would need its own ring, 128 mm across, in an 86 mm space.

**Power hardly changes.** The thermal camera takes about 0.15 W and a range sensor about 0.2 W, out of the staff's 25 W. A plate that spins all the time would add 2 to 4 W of friction.

| Part | $, estimated | g |
|---|---|---|
| Photodiode, amplifier and velvet pocket, on the EyeTap's trap | 15 | 4 |
| Thermal camera, Lepton 3.5 class, with its board, in the camera collar | 260 | 4 |
| Turning plate carrier, 36 mm square hot mirror | 250 | 25 |
| Ring bearing, about 42 mm bore, and three-magnet detent | 45 | 40 |
| Flat ring motor, driver and encoder ring | 180 | 90 |
| Colour camera with crossed film, bonded polariser | 330 | 20 |

The first two rows are recommended. The other four are the turret: about $805 and 175 g at the top of the staff, to do what the side camera does better. Mick's idea of giving the turning part a heavy rim, as a flywheel, is worked out in [LEGLESS_STAFF.md](LEGLESS_STAFF.md#5-a-flywheel-on-the-diverter).

---

## 8. Build and test

1. **Add the photodiode** to the EyeTap bench rig. Log it for a week with the filter in, then lift the filter out with the beam in a trap. Pass: it reads three times higher within one frame.
2. **Time the flash.** Trigger the camera and the lamp from the projector's frame signal. Pass: no laser light in the infrared picture, over an hour.
3. **Turn the mirror by hand** to 90° on the bench and swap plates there. Measure stray light for the hot mirror, the polariser and the two-sided plate. This checks the least certain numbers on this page.
4. **Only if step 3 beats the side camera,** build the stepping mirror with three stations.

---

## 9. What is assumed

- **Stray light is the largest unknown.** It depends on dust and polish. The figures use the EyeTap study's values for clean, ordinary optics.
- **Moving parts are estimates:** the weight of the carrier, its 40 mN·m of spare torque, 20 ms to settle and a notch that repeats to 10 µm.
- **The lamp is assumed to brighten in step with its current.** It really brightens less, so the short flashes are flattered.
- **The laser modules** are taken at the middle of their stated power. Their glowing face, 2.1 mm, is scaled from a drawing. We assume 80% of their light lands in the stated field and 81% gets past the steering mirror and the window. No data sheet states their power for flashes shorter than 100 µs. Looking at them through a magnifier was not worked out.
- **Uncoated crystal windows** are worked out from their index alone. Coated ones pass more, at a price.
- **The crown fit uses blocks,** not finished parts, and leaves out screws and wires.
- **A silicon photodiode's response** is a typical figure for each colour, not a measured part.
