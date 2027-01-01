# The Volume in a Stick: a wall that becomes a window

> "Since we have eye tracking going on, we know where the user's eyes are because we're not shining light into them. We can use that eye tracking to give a parallax view as the person moves when the projection mapping is projected on, say, an interior wall. So as the person moves around, like a holodeck, they get the change in perspective that they would need." (Mick, 2026-12-26)

**Film studios already do this, with a building.** On ILM's [StageCraft](https://en.wikipedia.org/wiki/StageCraft) stages the actors stand inside curved walls of LED panels, and the walls are redrawn for the camera as it moves. That is called a volume. This is a volume in a stick: one staff without legs, which does the same to a wall you already have. It is locked to your eyes, or to the lens of a camera.

[![Someone walks past the projected window](../cad/renders/walkthrough_frame_02_parallax_pov.png)](https://mickdarling.github.io/technostaff/#volume-in-a-stick)

[Watch the 16-second film](https://mickdarling.github.io/technostaff/#volume-in-a-stick). The flat picture on the wall is worked out for each frame from the tracked eye, by the method below. [What is real in it, and what is not](#93-the-film).

| | LED volume | The Volume in a Stick |
|---|---|---|
| Picture | Panels that shine at the camera | Light thrown onto the wall that is there |
| Drawn for | The film camera | One pair of eyes for each wall, or a camera |
| What it takes | A hall, and a crew | A staff and its dock: 4 kg for Gen 1, 16 kg for the bright Gen 2 |
| White | [Up to 1,500 cd/m²](https://www.bhphotovideo.com/explora/video/news/intro-to-using-led-volume-walls) | 40 cd/m² from 3 m, with one Gen 2 projector |
| Lights up the actors | Yes | Hardly |
| Light in people's eyes | No beam to look into | A beam, so [every tracked eye is left dark](EYE_SAFE_ANTIMAP.md) |
| Someone in the way | Hides the wall behind them | Also throws a shadow on it |

The panels of a volume are not projected on from behind: each one is a lamp. ILM did use rear projection before that, and [tested projectors for an earlier *Star Wars* project](https://www.fxguide.com/?p=276750). The trouble was getting enough light at that size. A room at home is much smaller, and that is what makes this possible.

This page works out the mathematics, how far the picture lags, how several people can each have a window, what happens when a camera takes the viewer's place, and what computer it needs. Every calculated number comes from [`sim/parallax.py`](../sim/parallax.py), [`sim/split_room.py`](../sim/split_room.py) and [`sim/volume.py`](../sim/volume.py):

```
python3 -m sim parallax --tables   # about 3 s; one viewer, one wall
python3 -m sim volume --tables     # about 2 s; several viewers, and the camera
python3 cad/render_walkthrough.py  # about 12 minutes; the film, needs Blender and ffmpeg
```

Contents: [1 Summary](#1-summary) · [2 From eye to pixel](#2-from-eye-to-pixel) · [3 Whose eyes](#3-which-camera-sees-the-eyes) · [4 Delay](#4-delay-and-swim) · [5 Walls and depth](#5-walls-corners-and-depth) · [6 Company](#6-more-than-one-viewer) · [7 Computer](#7-the-computer) · [8 Two modes](#8-two-modes-eyes-or-a-lens) · [9 Filming it](#9-filming-it) · [10 Build and test](#10-build-and-test) · [11 Limits](#11-what-is-assumed)

> **Status:** simulated, not built. Nobody has looked at a real wall with it.

---

## 1. Summary

- **The geometry is exact.** Drawing the scene onto the wall and then warping it into the projectors puts every point within 0.02 mm of where it belongs, for Gen 1's one window and for all three Gen 2 projectors.
- **Two people who look at different walls can each have an exact window at once, without glasses.** So can two at either end of a long wall. Only where two people look at the same patch does somebody have to give way.
- **That takes a projector for each person, aimed on its own.** Gen 1's single beam cannot do it. Gen 2's three projectors in a fixed fan serve one long wall, not two opposite ones.
- **Every tracked eye is dark, whoever owns the picture.** The masks are applied last and do not ask who the light was for.
- **With a camera in place of the eyes it is a small film stage.** Gen 2 gives a clean, bright enough picture in a dark room: ISO 585 to 731 at T2.8. One lamp too many washes it out, and the actor needs their own light.
- **Prediction is what makes it usable.** At a brisk walk with 36 ms of delay, an object 1 m behind the wall is up to 12.5 mm out of place. Drawn for where the eye *will* be, it is 1.4 mm out, about two Gen 2 pixels.
- **It needs one more camera.** The staff's own eye camera looks the same way as the projector. Someone looking at the picture has their back or their side to it. A small eye camera below the picture sees both pupils, and brings the error down six times from Gen 1's ring cameras.
- **The compute module in Gen 1 can draw it only at half detail.** Gen 2 needs the small PC already in its plan.
- **It does not touch eye safety.** A wrong guess here bends a picture. The mask, the filter and the interlock work as before and do not depend on it.

![Three views of one wall, the plan, and the error while walking](figures/holodeck_parallax_view.svg)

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

A wall shows one picture. But a room has several walls, and people seldom all look at the same spot.

### 6.1 Different walls: everyone gets an exact window

**The staff gives each piece of wall to the person looking at it.** The walls are divided into patches of 10 cm. A patch belongs to whoever's gaze is nearest to it, within 40° of where they look, and is drawn for that person's eyes. Patches nobody looks at are background.

![Two people, two walls, and what happens when they look at one](figures/volume_split_room.svg)

| Who looks where | Exact, of what each looks at | The other's picture begins | Lit by Gen 1's one window | By Gen 2's three in a fixed fan | By three aimed one by one | By six, two or three for each person |
|---|---|---|---|---|---|---|
| Opposite walls | 100% | out of sight | 0% | 0% | 93% | 100% |
| Adjacent walls | 100% | 73° from the gaze | 0% | 55% | 86% | 100% |
| One long wall, 3.6 m apart | 100% | 54° from the gaze | 0% | 100% | 100% | 100% |
| The same picture, side by side | 0% | 1° from the gaze | 75% | 100% | 87% | 100% |
| Three people, three walls | 100% | 73° from the gaze | 0% | 0% | 92% | 100% |

- **Exact means exact.** In every case but the fourth, everything within 30° of each person's gaze is drawn for their eyes at full depth. The patches were checked through the same matrix as in section 2, and the difference is rounding error. The delay and tracking errors of section 4 still apply to each person.
- **The other picture stays out of the way.** With opposite walls it is behind you. With adjacent walls it begins 73° from where you look, in the corner of the eye, and it is a window that moves for someone else.
- **It is not limited to two.** Three people at three walls work just as well.

### 6.2 What it takes to light two walls

**Not Gen 1.** It has one beam and one 43° window. Its mirror would have to turn 90° and stop again inside the 3.08 ms between two frames. That takes 13 N·m, 326 times what the motor has. Sharing the frames out over time does not help either: each wall would flicker at 30 Hz or less.

**Gen 2 half does it.** Its three projectors stand in a fixed fan 73° wide. That covers one long wall for two people, and about half of two adjacent walls. It never covers two opposite ones.

**What does it is three projectors that are aimed one by one,** each behind its own turning mirror. Then every person has at least 86% of their view lit, by one projector 2.5 × 1.4 m wide at 3 m. Six projectors fill it. That is a new crown for the staff, or two or three small projectors on shelves. Neither is drawn yet.

Two more things it needs:

- **An eye camera on every wall that is used,** as in section 3.
- **The scene drawn once for each person.** The number of pixels stays the same, so the PC in section 7 still manages.

### 6.3 When two people look at one patch

Two people stand 1.2 m apart, 2.2 m from one wall, and what they look at comes closer and closer together. There are three ways to share, and none is perfect. Each entry gives the error for something 1 m behind the wall, and how much of the depth is left:

| They look at places apart by | Overlap of the two views | Split with a flat seam, each | First viewer keeps it, first and second | One shared picture, each |
|---|---|---|---|---|
| 4 m | 0% | 0.0° · 100% | 0° and 0.0° · 100% | 1.9° · 32% |
| 3.5 m | 0% | 0.0° · 100% | 0° and 0.0° · 100% | 2.0° · 32% |
| 3 m | 0% | 0.0° · 100% | 0° and 0.0° · 100% | 2.0° · 32% |
| 2.5 m | 0% | 0.0° · 99% | 0° and 0.0° · 100% | 2.0° · 32% |
| 2 m | 7% | 0.0° · 91% | 0° and 9.6° · 100% | 2.0° · 32% |
| 1.5 m | 27% | 4.4° · 78% | 0° and 9.6° · 100% | 2.0° · 32% |
| 1 m | 56% | 6.8° · 60% | 0° and 9.6° · 100% | 2.0° · 32% |
| 0.5 m | 89% | 3.0° · 18% | 0° and 9.6° · 100% | 2.0° · 32% |
| 0 m | 81% | 2.1° · 16% | 0° and 9.6° · 100% | 2.0° · 32% |

- **Split, with a flat seam.** Each keeps their own side. Toward the other's side the depth fades away, over 25° of gaze, until at the seam both see a flat picture on the wall itself. A flat picture is the same for everybody, so the two halves meet without a jump. Where the other's view ends sooner, the depth is back in full there, or the picture would be torn along that edge. It costs nothing until the gazes are 2.5 m apart, and a good deal below 1.5 m.
- **First come, first served.** The first viewer notices nothing. The second sees things up to 9.6° out of place, moving when somebody else moves, and lines that jump by 8.5° at the border.
- **One shared picture.** Both see the same thing, never more than 2° wrong, with a third of the depth.

**So the staff splits while the two views overlap by less than 45%, and shares above that.** It goes back to splitting below 30%. A new state has to last one second before anything changes, and the change is a dissolve of a second and a half. In the simulation an overlap that trembles round the limit causes no change, a one-second glance at the other's picture causes none, and someone who walks over and stays causes one. "First come" is kept as a setting, for one viewer with company who only listens.

LED stages have the same trouble with two cameras. Where their views overlap, [one is given priority](https://www.fxguide.com/?p=276750).

**Everyone at the same picture** is the hard case, because the shared view has to suit them all. Each person who is not the one it is drawn for sees it bent:

| Second person stands away by | object 0.5 m behind | object 1 m behind | object 3 m behind |
|---|---|---|---|
| 0.3 m | 0.8° | 1.4° | 2.9° |
| 0.6 m | 1.6° | 2.9° | 5.7° |
| 1 m | 2.7° | 4.8° | 9.5° |
| 2 m | 5.4° | 9.5° | 18.4° |

| Who is there | Drawn for | Depth |
|---|---|---|
| One person | their eyes, live | all of it |
| Two, 1 m apart | the point between them | 80% |
| Two, 2.4 m apart | the point between them | 30% |
| A crowd, or nobody tracked | a fixed point in the middle of the room | flat patterns on the wall itself |

The shared point is the middle of the smallest circle round everyone. The depth is cut until nobody sees anything more than 2° out of place. A pattern on the wall itself, like panelling or a painting, has no depth, and is right for everyone from everywhere. In a [study of views from the wrong place](https://pmc.ncbi.nlm.nih.gov/articles/PMC3671588) people coped better than the geometry predicts, but those viewers and pictures stood still. If the tracked person disappears, the picture holds still.

**Two private views of one patch** need shutter glasses. [Two people](https://www.uni-weimar.de/fileadmin/user/fak/medien/professuren/Virtual_Reality/documents/publications/sig97_two-user-stereo.pdf) shared a table that way in 1997, and [six people](https://dx.doi.org/10.1145/2070781.2024222) a wall in 2011. It is not planned.

### 6.4 Every eye in the room stays dark

With two beams in the room, one person's picture can shine at another person's face. So the masks do not know about ownership at all. Once everything is drawn, each projector goes through the list of every tracked eye and leaves out everything within 17 cm of it, or within 3 cm of a pupil that the EyeTap camera has found. In the simulation no ray of any projector passes closer than that to any tracked eye, whoever the picture belongs to.

**It protects the eyes that are tracked.** An eye the cameras miss is not on the list. That is why [the interlock and the power limits](EYE_SAFE_ANTIMAP.md) stay as they are.

A mask leaves a dark patch on the wall behind the head, and the body throws a shadow of its own. How much depends on where the staff stands. For two people facing opposite walls:

| Staff stands | Gaze to staff, A and B | Shadow on their wall | View lost to head masks |
|---|---|---|---|
| Between them, in the middle of the room | 180° and 180° | 2.5 m and 2.5 m | 43% and 43% |
| By the side wall, level with them | 103° and 103° | 0.0 m and 0.0 m | 0% and 0% |
| Behind one of them | 178° and 4° | 3.0 m and 0.0 m | 25% and 0% |

**Stand the staff by the side wall, level with the viewers.** Its light then passes in front of both, and nobody loses anything. In the middle it is the worst place of all.

---

## 7. The computer

| Computer | Peak, GFLOPS | Memory, GB/s | W | Outputs | Gen 1, 720p | Gen 2, 3 × 4K |
|---|---|---|---|---|---|---|
| Raspberry Pi CM5 (in Gen 1) | 77 | 17 | 7 | two at 4K60 | at half detail, 92% busy | no, 25× too slow even at half detail |
| Jetson Orin Nano Super | 2,090 | 102 | 25 | one at 4K30 | yes, 12% busy | too few outputs |
| Jetson Orin NX 16 GB | 2,400 | 102 | 25 | one port, up to 8K60 | yes, 10% busy | too few outputs |
| Small PC with a desktop graphics card, 8 GB class | 15,000 | 272 | 160 | four at 4K60 | yes, 2% busy | yes, 47% busy |

**Three 4K pictures at 60 Hz are 1.5 billion pixels a second.** 1080p at 240 Hz is exactly the same number. With a simple, evenly lit scene at 1,000 operations a pixel, that is 2,000 GFLOPS and 90 GB/s.

- **Gen 1 stays as it is.** The CM5 has about 320 operations for each pixel at full detail. That is enough for plain shapes and flat light, or for a richer scene drawn at half detail and enlarged in the warp. The [first scene](../runtime/README.md#the-program-that-draws) takes about 360 at full detail and 130 at half. One published figure for its graphics is [120 GFLOPS](https://www.cpu-monkey.com/en/benchmark-raspberry_pi_5_b_broadcom_bcm2712-bench_11) instead of the 77 counted here, which would not change the answer.
- **The Jetson boards fall down on outputs.** The [Orin Nano drives one 4K screen at 30 Hz](https://developer.nvidia.com/embedded/jetson-modules). The Orin NX has the arithmetic for half detail, but one port for three projectors.
- **Gen 2 needs a small PC,** as [its plan](HOLODECK_HIRES.md#7-what-4k-asks-of-the-staff) already says. A card of the [RTX 4060 class](https://www.tomshardware.com/uk/reviews/nvidia-geforce-rtx-4060-review-asus-dual) has room to spare. It draws up to 115 W, so the 60 W allowed for the computer is too little. Either plan for about 160 W, or draw at half detail on a smaller card.

---

## 8. Two modes: eyes or a lens

An LED stage does not draw the whole wall equally well. The part the camera sees, the [inner frustum](https://dev.epicgames.com/documentation/en-us/unreal-engine/in-camera-vfx-overview-in-unreal-engine), is drawn from the lens's position at full detail. The rest, the outer frustum, is there to light the set and to show in reflections. The staff can use the same division, with either of two things at the centre.

![The same window for a person and for a lens](figures/volume_modes.svg)

| | Personal mode | Creator mode |
|---|---|---|
| Locked to | The point between a person's eyes | The middle of the lens, from a tracker on the camera |
| Inner part | All within 30° of the gaze and 10° of margin, or within 25° in all with an eye camera | The frame of the lens and 2° more |
| Outer part | Coarser, but still drawn for the same eye, because the corner of the eye sees it | Coarse, and kept still, because only the actor and the props see it |
| Kept dark | Every tracked eye | Every tracked eye, and the lens |

How much there is to gain depends on how much of the picture is outside. The outer part is drawn at a quarter of the detail each way:

| Locked to | Projector | Picture inside | Pixels to draw, against all at full detail | Work, GFLOPS | Or a scene richer by |
|---|---|---|---|---|---|
| **A person, whole view** | Gen 1 | 100% | 100% | 72 | 1.0× |
|  | Gen 2 | 100% | 100% | 1,476 | 1.0× |
| **A person, only where the eyes point** | Gen 1 | 87% | 88% | 63 | 1.1× |
|  | Gen 2 | 72% | 74% | 1,091 | 1.4× |
| **A camera, 35 mm lens** | Gen 1 | 80% | 82% | 59 | 1.2× |
|  | Gen 2 | 45% | 49% | 719 | 2.1× |
| **A camera, 85 mm lens** | Gen 1 | 26% | 31% | 22 | 3.3× |
|  | Gen 2 | 8% | 14% | 206 | 7.2× |

- **For a person looking at the whole wall there is nothing to save.** At 3 m the picture fits inside their view. It takes an eye camera that knows where the pupils point, and then Gen 2 saves a quarter.
- **For a camera the gain is real.** With a 35 mm lens the same PC can draw a scene twice as rich, with an 85 mm lens seven times.
- **The margins hold.** In the 36 ms of delay a quick turn of the head covers 7.2°, less than the 10° allowed. A film camera panning at 20° a second covers 0.7° of its 2°.

**This moves effort, not sharpness.** An LED stage and a projector both have the pixels they have. From 3 m Gen 1 shows 32.8 pixels for each degree and Gen 2 55.8, inside the frame and outside it. A stage wall with a pixel every 2.84 mm shows 18.4. To put more pixels where someone looks, one projector has to zoom in there. That is the [steered inset](HOLODECK_HIRES.md) already studied: 107.5 pixels a degree at double zoom.

---

## 9. Filming it

**Verdict: a small, dark stage for close shots.** It is not a replacement for an LED stage. It is the first version of one that fits in a car.

### 9.1 Will the camera see a clean picture?

**Delay.** The picture has to follow the camera, or the background slides.

| Delay of | ms | Draw past the frame, for a pan at 20°/s | Slide on the wall, camera moving 0.5 m/s |
|---|---|---|---|
| Gen 1 as designed, ring cameras | 72 | 1.4° | 18 mm |
| Gen 1 with an eye camera, late warp | 36 | 0.7° | 9 mm |
| Gen 2, 4K at 60 Hz, late warp | 36 | 0.7° | 9 mm |
| Gen 2, 1080p at 240 Hz, late warp | 12 | 0.2° | 3 mm |
| A large LED stage, 8 film frames | 333 | 6.7° | 83 mm |

Large stages live with [about eight film frames](https://www.fxguide.com/?p=276750) and draw a wide margin round the frame. The staff is nine times quicker, so its margin can be small and a hand-held camera is possible.

**Shutter.** A projector builds each picture over time. The camera has to catch whole pictures, or it sees bands.

| Camera | Gen 1 laser scanner, 60 Hz | Gen 2, 60 Hz | Gen 2, 240 Hz | Frames in one exposure, 60 / 240 Hz |
|---|---|---|---|---|
| 24 fps, 1/48 s (180°) | 80% bands | **clean** | **clean** | 1.25 / 5 |
| 24 fps, 1/60 s (144°) | **clean** | **clean** | **clean** | 1 / 4 |
| 24 fps, 1/50 s (173°) | 83% bands | 12% bands | 12% bands | 1.2 / 4.8 |
| 30 fps, 1/60 s (180°) | **clean** | **clean** | **clean** | 1 / 4 |
| 60 fps, 1/60 s (360°) | **clean** | **clean** | **clean** | 1 / 4 |
| 24 fps, 1/96 s (90°) | 160% bands | 40% bands | 40% bands | 0.625 / 2.5 |

- **Set the shutter to 1/60 s.** It is clean on everything here. At 24 frames a second that is 144° instead of the usual 180°, and nobody will mind.
- **The usual 180° works too, with Gen 2 at 240 Hz**, where exactly five pictures fit. At 60 Hz it shows no bands, but it mixes one and a quarter pictures, which smears anything that moves.
- **1/50 s bands.** That is the European habit, and the one to break.
- **Lock the clocks if you can.** Two free clocks 50 parts in a million apart drift through each other once every 5.6 minutes, and a line crosses the shot. A genlock input would stop it, and no projector of this kind has one. The way round it is to time the camera, or to cut there.

**Colour.** The Gen 2 projector shows red, green and blue in turn. The table assumes four rounds for each picture. If the real one does fewer, fast shutters catch uneven colour, [as filmers of such projectors report](https://www.uniquephoto.com/community/qa/how-can-i-avoid-flicker-and-color-artifacts-when-filming-a-dlp-projector-with-a-camera). Laser and LED colours are also narrow, and cameras read them differently from daylight, as they do [LED walls](https://theasc.com/article/color-fidelity-in-led-volumes-part-two/). Film a colour chart on the wall and make a correction from it.

**Moiré.** The grid of the wall can beat against the grid of the sensor. LED panels are dots with black between them, so crews keep the wall out of focus. A projector's pixels nearly touch.

| 35 mm lens at T2.8, wall 3 m away | Pixel grid, Gen 2 projector | Pixel grid, LED wall | Blur on the wall |
|---|---|---|---|
| Focused on the wall | 2.6% | 152.0% | 0 mm |
| Focused on the actor | under 0.05% | 2.3% | 12 mm |

**This is where the projector wins.** The camera may focus on the wall itself. The paint has to be plain and matt: glossy paint shows the projector as a bright spot.

### 9.2 Is there enough light?

| Wall lit by | White, cd/m² | ISO at T2.8, 1/48 s | ISO at T2.8, 1/60 s | Light on an actor 1.5 m away, lux | Light the actor needs to match, lux |
|---|---|---|---|---|---|
| Gen 1 | 1.1 | 20,600 | 25,750 | 0.6 | 4 |
| Gen 2, one projector | 40 | 585 | 731 | 22 | 140 |
| Gen 2, three on one patch | 121 | 195 | 244 | 66 | 421 |
| LED stage | 1,500 | 16 | 20 | 818 | 5,236 |

- **Gen 2 is enough for the wall.** ISO 585 to 731 at T2.8 is ordinary for any camera made for film. An LED stage is five stops brighter.
- **Gen 1 is not.** ISO 20,600 is a setting for filming by moonlight.
- **The wall does not light the actor.** They get 22 lux from it and need 140 to look right in front of it. So they need a lamp of their own, and it must not touch the wall:

| Stray light on the wall | Gen 1 | Gen 2 | LED stage |
|---|---|---|---|
| 0 lux | very high | 1,500:1 | 5,000:1 |
| 1 lux | 5.5:1 | 144:1 | 4,748:1 |
| 5 lux | 1.9:1 | 32:1 | 3,952:1 |
| 20 lux | 1.2:1 | 8.8:1 | 2,426:1 |
| 100 lux | 1.0:1 | 2.6:1 | 794:1 |

A white wall sends back every kind of light, also the kind you did not want. LED panels are nearly black when off. **At 5 lux the staff's blacks are already grey, and at 20 lux the picture is gone.** That is one shaded reading lamp in the room. A dark, flagged set is not optional, and a grey wall would help.

**The shadow.** The actor stands between the staff and the wall unless the staff stands somewhere clever:

| Staff stands | Shadow the camera sees | Actor is in the beam | Slant on the wall |
|---|---|---|---|
| Beside the camera, 0.6 m to the right | 0.65 m wide | yes | 11° |
| Off to one side, level with the actor | none | no | 45° |
| Off to one side, ahead of the actor | none | no | 50° |
| On the lens axis, through a half mirror | none | yes | 2° |

**Put the staff to one side, level with the actor or a little ahead.** The slant costs some light and sharpness, as in section 5.1, and no shadow is seen. The light then misses the actor too, so no pattern crawls over their face.

**Protect the lens as well.** A laser into a lens can burn the sensor. The tracked camera goes on the list of eyes.

[A study with short-throw projectors](https://koreascience.or.kr/article/JAKO202215356063347.page) has made a stage this way, and [*Oblivion*](https://www.fxguide.com/?p=276750) was filmed in front of a sky from 21 projectors, so it can be done with projected light when there is enough of it.

### 9.3 The film

[The film](../cad/renders/volume_in_a_stick_demo.mp4) is made by [`cad/render_walkthrough.py`](../cad/render_walkthrough.py). It has three shots: round the staff in the room, a walk past the window at eye height, and two people at two walls.

| Worked out | Drawn in, or left out |
|---|---|
| Every wall picture, frame by frame, from the tracked eye, then put on the wall as a flat picture | No delay and no tracking error. Real ones would be those of section 4 |
| Which part of the walls the projectors can reach from where the staff stands | The staff has the Gen 1 crown, because no other is drawn. Shots 1 and 2 need Gen 2's three projectors, shot 3 needs them aimed one by one |
| Where the people stand: each beside the light for their own wall, so both pictures stay whole | The beams and the dark cones are made visible. In clean air you would not see them |
| The staff: the shapes are the CAD model's | The brightness is chosen to look right on a screen. The room would have to be darker |

In the first two shots the picture is drawn for the film's own camera, so it is Creator mode that you see. In the third it is drawn for the two people. From above, their windows look bent, and the small pictures show what each of them sees.

A dark cone marks where the projectors may never send light, whether or not a picture is there. In the film no head is in front of a picture, so you see no dark patch on a wall. [Section 6.4](#64-every-eye-in-the-room-stays-dark) has what happens when someone does step into the light.

---

## 10. Build and test

1. **On any computer, with any projector.** Draw a box behind a wall with a phone on a tripod as the "eye". Move the phone 0.5 m, type in its new place, and photograph again. Pass: straight edges stay straight, and corners land within 2 mm.
2. **Measure the delay.** Swing a lamp on a pendulum and have the picture follow it. Film both. Compare with the 72 ms above.
3. **Gen 1 with the ring cameras.** Walk past the wall. Expect visible swim of about 9 mm.
4. **Add the eye camera under the picture.** Pass: under 2 mm at a walk, by the same film.
5. **Bring a friend.** Two projectors on two shelves are enough to try opposite walls, before anyone builds a crown for it. Then look at the same wall together, and tune how quickly the shared view fades in.
6. **Try a camera.** Set 1/60 s, put its position in by hand, and film a slow slide past the wall. Look for bands, moiré and a background that slips.

No one stands in a lit beam before the [safety steps](ARCHITECTURE.md#36-measure-before-use) allow it.

---

## 11. What is assumed

- **Two eyes are treated as one point between them.** Each real eye is 32 mm from it.
- **The delays are estimates.** The projector's own lag is the largest and the least certain. [Measure it first](HOLODECK_HIRES.md#8-roadmap).
- **Ring cameras see direction to half a pixel, and distance to 2%, 60 times a second.** The range sensors do that only in their coarse 4 × 4 mode.
- **People turn smoothly.** Someone who stumbles or jumps will outrun the prediction for a moment.
- **Walls are flat and the scan is right.** Furniture in front of the wall needs its own drawing pass, as in [ARCHITECTURE.md](ARCHITECTURE.md).
- **Computer loads are counted, not measured:** 30% of the peak arithmetic, 70% of the memory speed.
- **People look within 30° of where their head or eyes point.** Someone who glances at the far wall without turning will see the edge of a picture that is not theirs.
- **The film stage figures** use a matt white wall, a Super 35 sensor, and projectors as bright as their makers say. Measured ones are usually dimmer.
- **How convincing it feels** cannot be calculated. That is what step 1 is for.
