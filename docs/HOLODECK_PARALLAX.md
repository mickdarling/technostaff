# The wall as a window: a picture that follows the viewer

> "Since we have eye tracking going on, we know where the user's eyes are because we're not shining light into them. We can use that eye tracking to give a parallax view as the person moves when the projection mapping is projected on, say, an interior wall. So as the person moves around, like a holodeck, they get the change in perspective that they would need." (Mick, 2026-12-26)

This works. The wall is drawn as a window onto a scene behind it, and redrawn for wherever the viewer's eyes are. Near things then slide past far ones as the viewer walks, as they do through real glass. The method is the one used in walk-in [CAVE](https://web.archive.org/web/2023/https://www.evl.uic.edu/pape/caveproj/) displays. This page works out the mathematics, how far the picture lags, who can enjoy it at once, and what computer it needs.

Every calculated number comes from [`sim/parallax.py`](../sim/parallax.py):

```
python3 -m sim parallax --tables   # about 3 s; the figure, parallax.json and the tables below
```

Contents: [1 Summary](#1-summary) · [2 From eye to pixel](#2-from-eye-to-pixel) · [3 Whose eyes](#3-which-camera-sees-the-eyes) · [4 Delay](#4-delay-and-swim) · [5 Walls and depth](#5-walls-corners-and-depth) · [6 Company](#6-more-than-one-viewer) · [7 Computer](#7-the-computer) · [8 Build and test](#8-build-and-test) · [9 Limits](#9-what-is-assumed)

> **Status:** simulated, not built. Nobody has looked at a real wall with it.

---

## 1. Summary

![Three views of one wall, the plan, and the error while walking](figures/holodeck_parallax_view.svg)

- **The geometry is exact.** Drawing the scene onto the wall and then warping it into the projectors puts every point within 0.02 mm of where it belongs, for Gen 1's one window and for all three Gen 2 projectors.
- **Prediction is what makes it usable.** At a brisk walk with 36 ms of delay, an object 1 m behind the wall is up to 12.5 mm out of place. Drawn for where the eye *will* be, it is 1.4 mm out, about two Gen 2 pixels.
- **It needs one more camera.** The staff's own eye camera looks the same way as the projector. Someone looking at the picture has their back or their side to it. A small eye camera below the picture sees both pupils, and brings the error down six times from Gen 1's ring cameras.
- **It is right for one person.** A guest one metre to the side sees things 1 m behind the wall 5° out of place. With company, the staff fades to a shared view with less depth.
- **The compute module in Gen 1 can draw it only at half detail.** Gen 2 needs the small PC already in its plan.
- **It does not touch eye safety.** A wrong guess here bends a picture. The mask, the filter and the interlock work as before and do not depend on it.

---

## 2. From eye to pixel

Four steps run for every frame.

**1. Predict the eye.** The tracker gives the point midway between the eyes, **E**(*t*). The filter from the [eye mask](EYE_SAFE_ANTIMAP.md) carries it forward to the moment the light will land, **E**(*t* + Δ*t*).

**2. Draw the scene through the wall.** The room scan gives each wall as a rectangle: its lower-left corner **c**, the directions **r** (right), **u** (up) and **n** (into the room), its width *w* and height *h*. The view from **E** through that rectangle is a pyramid that leans to one side:

```
a = c − E                                eye to the lower-left corner
d = −a·n                                 eye to the wall, straight across
left   = k (a·r)      right = k (a·r + w)        k = near / d
bottom = k (a·u)      top   = k (a·u + h)
```

Those four numbers go into the graphics card's ordinary off-centre projection matrix, with the camera axes set to **r**, **u**, **n** ([derivation](https://web.archive.org/web/2015/http://csc.lsu.edu/~kooima/pdfs/gen-perspective.pdf), [a ray-tracing version](https://arxiv.org/pdf/2311.05887)). The result is a flat picture that belongs on the wall itself.

**3. Warp it into each projector.** Every projector pixel is followed to the wall through the calibrated optics, and reads the picture there:

```
X = meet(wall, ray(projector pixel))       from the calibration and the room scan
(s, t) = ((X − c)·r / w, (X − c)·u / h)    where that is in the picture from step 2
```

The staff already does this to [paint the room](ARCHITECTURE.md). In Gen 1 there is one window. In Gen 2 there are three, fanned 23.4° apart, and all three read the same picture, so their overlaps agree by construction.

**4. Shift it once more.** Drawing takes 10 ms. Just before the frame goes out, the picture is slid to suit the newest eye position. That removes the drawing time from the delay.

**One step instead of two.** A ray tracer can skip step 2 and follow each projector pixel to the wall, then from **E** through that point into the scene. It gives the same picture without the slight blur of resampling. The two-step way is faster and lets step 4 work.

**How exact it is.** The matrix agrees with straight-line geometry to a millionth of a micrometre. The full two-step chain was tried on a virtual wall slanted at 45°, with a coarse 480 × 270 picture. The worst error was 0.011 mm. Real errors will come from the calibration and the room scan, not from this step.

---

## 3. Which camera sees the eyes

**This is where the idea needs a change.** The [EyeTap camera](EYETAP_COAXIAL.md) finds eyes that look into the beam. A person enjoying the picture looks at the wall instead.

| Where it stands | Off the line of the face by | Sees | Viewer stands in the beam | Viewer's shadow |
|---|---|---|---|---|
| Staff behind the viewer | 149° | no eyes | yes | 1.5 m of wall |
| Staff beside the viewer | 90° | no eyes | no | none |
| Staff ahead and to one side | 53° | one side of the face | no | none |
| **Small eye camera below the picture** | 20° | both pupils | — | — |

- **Put the staff ahead of the viewer and to one side.** The viewer then casts no shadow on the picture.
- **Use the ring cameras first.** They see all round, and need no new parts. They give the head's direction well and its distance roughly. From behind, they have to guess where in the head the eyes are.
- **Then add a small eye camera under the picture.** It is the same near-infrared stereo pair, with lamps, that Gen 2 already plans, on a cable or its own battery. At 3 m it sees both pupils.
- **Keep the EyeTap for what it is for.** The moment the viewer turns toward the staff, it finds the pupils and darkens them.

**Parallax is more forgiving than safety.** A mask must cover the eye. A view drawn from 10 mm to one side is a perfectly good view from a slightly different place. A steady error does not show; an error that shakes does.

| Error with prediction, mm | Standing still | Strolling, looking around | Walking, glancing about | Hurrying |
|---|---|---|---|---|
| Eye camera pair at the wall | 0.5 | 1.4 | 1.4 | 1.7 |
| Ring cameras and range sensors, seeing the face | 2.1 | 4.4 | 4.6 | 4.8 |
| Ring cameras and range sensors, from behind | 2.1 | 12.7 | 14.1 | 14.4 |

All at the same 36 ms of delay, for an object 1 m behind the wall. Ninety-five times in a hundred the error is smaller than this.

---

## 4. Delay and swim

**If the picture lags, solid things seem to swim.** The viewer moves, and the drawing is still right for where they were. For an eye *z* from the wall that moves sideways at speed *v*, with delay Δ*t*, an object *D* behind the wall is out of place on the wall by

```
v · Δt · D / (z + D)
```

| Object behind the wall | Head speed | 16 ms, mm | 30 ms, mm | 45 ms, mm | 60 ms, mm |
|---|---|---|---|---|---|
| 1 m | 0.5 m/s | 2.0 | 3.8 | 5.6 | 7.5 |
| 1 m | 1 m/s | 4.0 | 7.5 | 11 | 15 |
| 1 m | 2 m/s | 8.0 | 15 | 22 | 30 |
| very far | 0.5 m/s | 8.0 | 15 | 22 | 30 |
| very far | 1 m/s | 16 | 30 | 45 | 60 |
| very far | 2 m/s | 32 | 60 | 90 | 120 |

From 3 m away, without prediction. Something painted on the wall itself never swims. Distant scenery swims the most, because it has to keep pace with the viewer.

**A wall is kinder than a headset.** A headset must redraw whenever the head turns. A wall stays put, so only the eye's movement through the room matters.

### 4.1 Where the time goes

| Milliseconds | Gen 1 as designed, ring cameras | Gen 1 with an eye camera, late warp | Gen 2, 4K at 60 Hz, late warp | Gen 2, 1080p at 240 Hz, late warp |
|---|---|---|---|---|
| Camera | 10 | 4.5 | 4.5 | 2.25 |
| Find the viewer | 12 | 4 | 4 | 2 |
| Track | 3 | 0.5 | 0.5 | 0.3 |
| Draw the scene | 12 | 12 | 10 | 3.5 |
| Warp | 2 | 2 | 2 | 0.7 |
| Wait for video frame | 8.3 | 0 | 0 | 0 |
| Projector | 16.7 | 16.7 | 16.7 | 4.2 |
| Half a frame | 8.3 | 8.3 | 8.3 | 2.1 |
| **From eye to light** | **72** | **48** | **46** | **15** |
| **Left for the prediction to cover** | **72** | **36** | **36** | **12** |

These are typical times. The [eye mask's budget](EYE_SAFE_ANTIMAP.md#5-how-fast-the-loop-has-to-be) uses worst cases, because a mask that is late once has failed. The last row leaves out the drawing time where step 4 makes up for it.

### 4.2 What prediction does

Simulated people walked, turned and glanced about 2 to 3 m from the wall. The object is 1 m behind it.

| Error, mm, as seen → predicted | Standing still | Strolling, looking around | Walking, glancing about | Hurrying |
|---|---|---|---|---|
| Gen 1 as designed, ring cameras | 1.5 → **3.2** | 12.6 → **8.2** | 25.3 → **9.0** | 47.4 → **10.3** |
| Gen 1 with an eye camera, late warp | 0.2 → **0.5** | 6.2 → **1.4** | 12.5 → **1.4** | 23.5 → **1.7** |
| Gen 2, 4K at 60 Hz, late warp | 0.2 → **0.5** | 6.2 → **1.4** | 12.5 → **1.4** | 23.5 → **1.7** |
| Gen 2, 1080p at 240 Hz, late warp | 0.2 → **0.3** | 2.0 → **0.5** | 4.0 → **0.5** | 7.6 → **0.6** |

- **With an eye camera, prediction removes nine tenths of the swim** at a walk. The 36 ms then feels like 4.
- **With the ring cameras it removes two thirds.** Gen 1's 72 ms feels like 26.
- **It costs a little when the viewer stands still.** Prediction magnifies the tracker's noise. So the filter runs twice, once for direction and once for the much noisier distance, and backs off when the speed it sees is no more than its own doubt.

**Is that small enough?** Measured in headsets, people notice [changes of 17 ms or less](https://web.archive.org/web/2020/https://hsi.arc.nasa.gov/publications/Adelstein_2003_Head_Tracking_Latency.pdf) in delay, and the most sensitive [about 3 ms](https://techreports.cs.unc.edu/papers/10-013.pdf). By that yardstick Gen 1 will be seen to swim, an eye camera at 60 Hz will satisfy most people, and the 240 Hz mode nearly everyone. Those tests turned the head in front of a headset, so take them as a guide only.

**The last shift has a limit of its own.** It slides the whole picture as if everything were 1 m deep. If the eye has moved 10 mm since the drawing began, things 1 m deep are right, those 3 m deep are 2.5 mm out, and the horizon 7.5 mm.

---

## 5. Walls, corners and depth

### 5.1 Slanted walls

| Light meets the wall at | Pixel stretched by | Gen 1 pixel, mm | Gen 2 pixel, mm | Brightness left |
|---|---|---|---|---|
| 0° | 1.00× | 1.6 | 0.62 | 100% |
| 30° | 1.16× | 1.8 | 0.71 | 87% |
| 45° | 1.41× | 2.3 | 0.87 | 71% |
| 60° | 2.00× | 3.2 | 1.23 | 50% |
| 70° | 2.92× | 4.7 | 1.80 | 34% |

At 3 m along the beam. The warp keeps shapes right at any slant, but it cannot put back sharpness or light. **Past 60° the picture is half as sharp one way and half as bright,** so leave those walls plain. Gen 2 also has to focus: a steep wall is sharp only in a band.

### 5.2 Corners

Each wall gets its own drawing from step 2, so a scene can run round a corner of the room. Seen from the tracked eye, a straight rail stays straight across the fold. Two errors can break it:

- **A wrong eye position bends it.** 30 mm of error bends a rail 1 m beyond the corner by 0.1°, and 100 mm by 0.4°. For a guest, corners are where the illusion breaks first.
- **A wrong room scan cuts it.** If the side wall is 6 mm from where the scan puts it, the line jumps by 0.6 mrad, or 2 mm, when the staff stands ahead of the viewer. From beside the viewer's own head it hardly shows. That is the price of keeping the viewer's shadow off the wall. Measure walls near the corner closely.

### 5.3 How deep, and how far out

**Behind the wall there is no limit in the geometry.** There is one in the eyes. Both see the same picture, which tells them it is flat and at the wall. For an object 1 m behind a wall 3 m away, they expect 18 arcminutes of difference between them and get none; at the horizon, 72. Motion works against that. Projected objects [read as solid even without stereo](https://microsoft.com/en-us/research/uploads/prod/2016/12/Creating-Interactive-Projected-Augmented-Reality-Experiences.pdf) in Microsoft's room-sized experiments. Keep the main subject within about 1 m behind the wall, and let the rest be scenery.

**In front of the wall, room to move runs out.** An object can seem to stand out into the room only while wall lies behind it, as seen from the eye. It also moves against the viewer.

| Object stands out from a wall 3 m away by | On the wall it moves | Steps to each side before it runs off, Gen 1 / Gen 2 |
|---:|---|---|
| 0.5 m | 0.2 mm for each mm of the head | 5 m / 11 m |
| 1 m | 0.5 mm | 2.1 m / 4.5 m |
| 1.5 m | 1 mm | 1.1 m / 2.3 m |
| 2 m | 2 mm | 0.5 m / 1.1 m |

Up to half way, tracking errors are no larger on the wall than in the room. Beyond that they grow quickly. **Half way to the viewer is the sensible limit.**

**A window invites people to walk through it.** Fade the depth away when anyone comes within 0.7 m of the wall, so that it looks like a wall again.

---

## 6. More than one viewer

There is one picture, and it is drawn for one point. Everyone else sees it bent.

| Second person stands away by | object 0.5 m behind | object 1 m behind | object 3 m behind |
|---|---|---|---|
| 0.3 m | 0.8° | 1.4° | 2.9° |
| 0.6 m | 1.6° | 2.9° | 5.7° |
| 1 m | 2.7° | 4.8° | 9.5° |
| 2 m | 5.4° | 9.5° | 18.4° |

It is worse than that sounds, because the scene also moves whenever the tracked person does. In a [study of views from the wrong place](https://pmc.ncbi.nlm.nih.gov/articles/PMC3671588) people coped better than the geometry predicts, but those viewers and pictures stood still.

**So the staff chooses whom to draw for:**

| Who is there | Drawn for | Depth |
|---|---|---|
| One person | their eyes, live | all of it |
| Two, 1 m apart | the point between them | 80% |
| Two, 2.4 m apart | the point between them | 30% |
| A crowd, or nobody tracked | a fixed point in the middle of the room | flat patterns on the wall itself |

The shared point is the middle of the smallest circle round everyone. The depth is cut until nobody sees anything more than 2° out of place. A pattern on the wall itself, like panelling or a painting, has no depth, and is right for everyone from everywhere.

**Changes are slow.** A newcomer has to stay two seconds before the view changes, and then it drifts over in about a second and a half. When the guest leaves, the one who stays gets their window back the same way. If the tracked person disappears, the picture holds still.

**A private view for each of two people** would need two pictures at once and shutter glasses. The 240 Hz projectors could show them. It is not planned.

---

## 7. The computer

| Computer | Peak, GFLOPS | Memory, GB/s | W | Outputs | Gen 1, 720p | Gen 2, 3 × 4K |
|---|---|---|---|---|---|---|
| Raspberry Pi CM5 (in Gen 1) | 77 | 17 | 7 | two at 4K60 | at half detail, 92% busy | no, 25× too slow even at half detail |
| Jetson Orin Nano Super | 2,090 | 102 | 25 | one at 4K30 | yes, 12% busy | too few outputs |
| Jetson Orin NX 16 GB | 2,400 | 102 | 25 | one port, up to 8K60 | yes, 10% busy | too few outputs |
| Small PC with a desktop graphics card, 8 GB class | 15,000 | 272 | 160 | four at 4K60 | yes, 2% busy | yes, 47% busy |

**Three 4K pictures at 60 Hz are 1.5 billion pixels a second.** 1080p at 240 Hz is exactly the same number. With a simple, evenly lit scene at 1,000 operations a pixel, that is 2,000 GFLOPS and 90 GB/s.

- **Gen 1 stays as it is.** The CM5 has about 320 operations for each pixel at full detail. That is enough for plain shapes and flat light, or for a richer scene drawn at half detail and enlarged in the warp. One published figure for its graphics is [120 GFLOPS](https://www.cpu-monkey.com/en/benchmark-raspberry_pi_5_b_broadcom_bcm2712-bench_11) instead of the 77 counted here, which would not change the answer.
- **The Jetson boards fall down on outputs.** The [Orin Nano drives one 4K screen at 30 Hz](https://developer.nvidia.com/embedded/jetson-modules). The Orin NX has the arithmetic for half detail, but one port for three projectors.
- **Gen 2 needs a small PC,** as [its plan](HOLODECK_HIRES.md#7-what-4k-asks-of-the-staff) already says. A card of the [RTX 4060 class](https://www.tomshardware.com/uk/reviews/nvidia-geforce-rtx-4060-review-asus-dual) has room to spare. It draws up to 115 W, so the 60 W allowed for the computer is too little. Either plan for about 160 W, or draw at half detail on a smaller card.

---

## 8. Build and test

1. **On any computer, with any projector.** Draw a box behind a wall with a phone on a tripod as the "eye". Move the phone 0.5 m, type in its new place, and photograph again. Pass: straight edges stay straight, and corners land within 2 mm.
2. **Measure the delay.** Swing a lamp on a pendulum and have the picture follow it. Film both. Compare with the 72 ms above.
3. **Gen 1 with the ring cameras.** Walk past the wall. Expect visible swim of about 9 mm.
4. **Add the eye camera under the picture.** Pass: under 2 mm at a walk, by the same film.
5. **Bring a friend,** and tune how quickly the shared view fades in.

No one stands in a lit beam before the [safety steps](ARCHITECTURE.md#36-measure-before-use) allow it.

---

## 9. What is assumed

- **Two eyes are treated as one point between them.** Each real eye is 32 mm from it.
- **The delays are estimates.** The projector's own lag is the largest and the least certain. [Measure it first](HOLODECK_HIRES.md#8-roadmap).
- **Ring cameras see direction to half a pixel, and distance to 2%, 60 times a second.** The range sensors do that only in their coarse 4 × 4 mode.
- **People turn smoothly.** Someone who stumbles or jumps will outrun the prediction for a moment.
- **Walls are flat and the scan is right.** Furniture in front of the wall needs its own drawing pass, as in [ARCHITECTURE.md](ARCHITECTURE.md).
- **Computer loads are counted, not measured:** 30% of the peak arithmetic, 70% of the memory speed.
- **How convincing it feels** cannot be calculated. That is what step 1 is for.
