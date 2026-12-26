# Anti-projection mapping: painting the room, not the eyes

Projection mapping puts light exactly where it is wanted. This is the same mathematics turned round: find every eye, work out which pixels would reach it, and leave those dark. The projectors themselves are covered in [HOLODECK_HIRES.md](HOLODECK_HIRES.md) and the laser limits in [ARCHITECTURE.md](ARCHITECTURE.md#3-eye-safety).

Every calculated number comes from [`sim/antimap.py`](../sim/antimap.py):

```
python3 -m sim holodeck --tables     # about 10 s; figures, holodeck.json and the tables below
```

Contents: [1 Summary](#1-summary) · [2 The principle](#2-the-principle) · [3 The pipeline](#3-the-pipeline) · [4 How big the dark spot must be](#4-how-big-the-dark-spot-must-be) · [5 How fast the loop has to be](#5-how-fast-the-loop-has-to-be) · [6 What the simulation shows](#6-what-the-simulation-shows) · [7 When in doubt, go dark](#7-when-in-doubt-go-dark) · [8 Not the safety system](#8-why-this-is-not-the-safety-system) · [9 Limits](#9-what-the-simulation-leaves-out) · [10 Build and test](#10-build-and-test) · [11 Earlier work](#11-earlier-work)

> **Status:** simulated, not built. **Eye tracking here is for comfort and extra margin. The staff must be safe with it switched off.** Section 8 explains why, and what it would take to change that.

---

## 1. Summary

**It works on paper, it is well worth building, and it must not be what makes the beam safe.**

![One person in the beam: no mask, whole head dark, two keyholes](figures/antimap_mask.svg)

1. **Two small keyholes can replace a blacked-out head.** For a person 1.9 m away, darkening the whole head costs 8.3% of the picture. Two 22 mm keyholes cost 0.33%.
2. **Predicting the eye matters more than a faster camera.** At 120 Hz and 20 ms of latency, a mask placed where the eye *was* misses half the time. Placed where the eye *will be*, it misses less than 0.1% of the time.
3. **The projector is the slow part.** A 4K projector at 60 Hz needs a 66 mm mask, which joins both eyes into one dark patch. Separate keyholes need a fast display mode, and the one found gives up 4K for it.
4. **Finding the eyes is the weak link.** Published eye detectors get several percent wrong. That is far more than timing costs, so the default is always the whole head. Keyholes have to be earned.
5. **Gen 1 can start this work but not finish it.** Its wide ring cameras see a pupil at 3 m as less than one pixel. It needs infrared cameras at the lens: the pair described here, or one camera looking out *through* the lens's own position, as in [EYETAP_COAXIAL.md](EYETAP_COAXIAL.md).

The same prediction has a second use: redrawing the wall as a window for whoever is looking at it, in [HOLODECK_PARALLAX.md](HOLODECK_PARALLAX.md).

## 2. The principle

**If the lens can light an eye, a camera at the lens can see that eye.** Light travels the same path in both directions. Three useful things follow:

- **Reflections take care of themselves.** Light that reaches an eye by way of a window or a mirror comes from the direction where the camera sees that eye's reflection. Darkening that direction is the right answer. So an eye that seems to be behind a wall must never be thrown out as a mistake.
- **Direction matters, distance hardly does.** The mask is a cone from the lens. An eye placed 16 mm too far away along the cone is still in the cone.
- **The camera belongs beside the lens.** The further away it sits, the more the two see round different edges. A ring camera 230 mm below cannot do this job.

A camera 30 mm from the lens is close, but not perfect. With a door edge at 1.5 m and an eye at 3 m, there is a strip 30 mm wide where the lens sees the eye and that camera does not. The answer is one camera on each side of the lens, and to mask any eye that either of them sees.

## 3. The pipeline

| Step | What it does | Rate |
|---|---|---|
| 1. Ring cameras, 360° | Find people and heads, all round, before they reach the picture | 60 Hz |
| 2. Infrared pair beside each lens | Find pupils inside the picture | 120–240 Hz |
| 3. Predict | Say where each eye will be while the next mask is showing | every camera frame |
| 4. Mask | Turn each eye into dark pixels | every video frame |
| 5. Check | Look at where the dark spots actually landed | every camera frame |

### 3.1 Cameras

A pair of 1280 × 800 global-shutter cameras, 120 mm apart, one on each side of the lens. They see only near-infrared at 850 nm, through a filter that blocks the picture. Projected images would otherwise confuse them, and the infrared lamps light a dark room with no more than a faint red glow at the lamp. Ordinary colour cameras stay on the ring for finding people.

> **Update:** a later study replaces the pair with one camera per lens that shares the lens's exact viewpoint: [EYETAP_COAXIAL.md](EYETAP_COAXIAL.md). It needs no range to aim the mask, and no eye in the picture can be hidden from it. The numbers below are for the pair.

| Distance | Pupil on the sensor | Error across the beam (1σ) | Error in range (1σ) |
|---|---|---|---|
| 1 m | 6.5 pixels | 0.4 mm | 2 mm |
| 2 m | 3.3 pixels | 0.9 mm | 7 mm |
| 3 m | 2.2 pixels | 1.3 mm | 16 mm |
| 4 m | 1.6 pixels | 1.7 mm | 29 mm |
| 5 m | 1.3 pixels | 2.2 mm | 45 mm |

This assumes a 4 mm pupil, a 45° field of view and camera-to-projector alignment within 0.4 milliradians. Beyond about 3 m the pupil is only a speck. The design then relies on contrast rather than shape, which is what the next step provides.

### 3.2 Finding pupils

A pupil lit from right beside the camera glows, like red-eye in a flash photo. Lit from further to the side, it stays dark. "Further" means at least 3°, or 160 mm at 3 m, so the second lamp belongs on the camera ring rather than at the far camera of the pair ([why](EYETAP_COAXIAL.md#6-bright-pupils)). Take one picture with each lamp and subtract, and [little but the pupils is left](https://www.ime.usp.br/~hitoshi/framerate/node2.html).

- The method needs two exposures per result. A 120 Hz sensor gives 60 pairs a second. For more, track known eyes in single frames and use pairs to find new ones, or buy a faster sensor.
- The lamps have their own limit: [100 W/m² at the eye](https://www.icnirp.org/cms/upload/publications/ICNIRPVisible_Infrared2013.pdf) for long exposure. The lamps must be fixed so that no fault can exceed it at the window.

### 3.3 Predicting

Each eye has a constant-acceleration Kalman filter holding its position, speed and acceleration. It aims for the middle of the time the mask will be showing, not for the moment the camera fired:

$$\hat x(t+\Delta) = x + v\,\Delta + \tfrac12 a\,\Delta^2$$

The three axes share one gain. That keeps the large error in range pointing along the beam, where it does no harm.

**Gaze is not used to shrink the mask.** Where someone is looking changes faster than the loop can follow. The eye radius below already includes 2 mm for a flick of the eyes. Moving the head is what counts.

### 3.4 Making the mask

A pixel is dark when its ray passes within the mask radius $r$ of an eye at distance $D$, in unit direction $\hat e$:

$$\hat d \cdot \hat e \;\ge\; \cos\!\left(\arcsin\frac{r}{D} + \text{half a pixel}\right)$$

Along one line of the picture this is a quadratic with two roots: the column where the dark starts and the column where it ends. **The whole mask is two numbers per line per eye.** It needs no picture buffer, so it can be applied at the last moment before the pixels leave.

The edge is worked out in the lens's own geometry, not on the wall, so it is as sharp as the projector allows. Nearby surfaces stay lit right up to it. Little is lost on the wall either: most of a keyhole falls where the head already casts a shadow.

With three projectors there are three lenses, so there are three sets of cones. An eye in an overlap must be dark in both pictures.

### 3.5 Closing the loop

The beam-side camera from Phase 1 sees visible light, so it can see the dark spots on a face. Two things come from that:

- **A correction.** The gap between where the spot was meant to land and where it did shows alignment drift and delay. Both are fed back.
- **An alarm.** If a tracked eye is ever seen brightly lit, that person's whole head goes dark at once.

This part is designed but not simulated.

## 4. How big the dark spot must be

$$r_\text{mask} = r_\text{eye} + v\,t + \tfrac12 a\,t^2 + 3\sigma$$

| Term | Value used | Why |
|---|---|---|
| $r_\text{eye}$ | 8 mm | Half the width of the cornea, 6 mm, plus 2 mm for a flick of the eyes |
| $v$ | 1–6 m/s | Slow walk to a run. The fastest head turn on record in [one study, 780° per second](https://link.springer.com/doi/10.1007/BF00247595), moves the eyes at 1.4 m/s |
| $a$ | 10 m/s², or 30 for hard turns | Heads [stay below about 3 g](https://pmc.ncbi.nlm.nih.gov/articles/PMC7210075) when walking or running |
| $t$ | 5–33 ms | From the camera shutter to the *last* light of that mask, including the time it is held |
| $\sigma$ | 1.3 mm at 3 m | From the table in 3.1 |

Mask radius in millimetres, 3 m from the lens:

| Loop | 1 m/s | 1.4 m/s | 2.5 m/s | 4 m/s | 6 m/s | fastest head turn | Predicted, 10 m/s² | Predicted, 30 m/s² |
|---|---|---|---|---|---|---|---|---|
| **5 ms** | 17 | 19 | 25 | 32 | 42 | 19 | **12** | **13** |
| **10 ms** | 22 | 26 | 37 | 52 | 72 | 27 | **13** | **14** |
| **16 ms** | 29 | 36 | 53 | 77 | 109 | 38 | **15** | **18** |
| **33 ms** | 50 | 64 | 100 | 149 | 215 | 73 | **24** | **35** |

![Mask radius against speed and loop time](figures/antimap_budget.svg)

- **31.5 mm is the line that matters.** Eyes sit 63 mm apart, so larger spots touch and become one dark band.
- **Without prediction, two keyholes need a loop under 18 ms** for someone moving at 1 m/s, 13 ms at a walk, 8 ms at 2.5 m/s and 3 ms at a run.
- **Prediction removes the speed term.** What is left is only the acceleration that nobody could foresee, and it is small. This holds for a tracked eye. A newly found eye has no history and gets no discount.

## 5. How fast the loop has to be

The formula says what a given loop time costs. This table shows the loop times that real parts give, and the mask each one needs with prediction switched on:

| Worst case, ms | Gen 1 as designed | Bought parts, 4K at 60 Hz | Bought parts, 1080p at 240 Hz | Research-grade fast projector |
|---|---|---|---|---|
| Exposure | 4 | 1 | 0.5 | 0.3 |
| Wait for camera frame | 16.7 | 8.3 | 4.2 | 1 |
| Readout | 8 | 4 | 2 | 1 |
| Find heads, or eyes | 12 | 4 | 2 | 1 |
| Track and mask | 3 | 0.5 | 0.3 | 0.2 |
| Wait for video frame | 16.7 | 0 | 0 | 0 |
| Projector buffer | 16.7 | 16.7 | 4.2 | 3 |
| Mask held | 16.7 | 16.7 | 4.2 | 1 |
| **Total** | **94** | **51** | **17** | **8** |
| **Mask radius that covers the eye 99.9% of the time** | **243 mm** | **66 mm** | **17 mm** | **11 mm** |

These are design estimates except the projector rows. [One gaming projector is rated](https://www.projectorcentral.com/benq-x3100i-led-gaming-projector-review.htm) at 16.7 ms in 4K at 60 Hz and 4.2 ms in 1080p at 240 Hz. [DynaFlash](https://www.vision.ict.e.titech.ac.jp/projects/dynaflash/index.html), a laboratory projector, reaches 1,000 frames a second with 3 ms of delay. "Wait for video frame" is zero when the camera is triggered in step with the projector.

**Gen 1 as designed cannot do keyholes.** Its mask would be bigger than a head. It keeps the whole-head mask of [ARCHITECTURE.md section 3.4](ARCHITECTURE.md#34-face-blanking). With the infrared pair and a camera locked to the video, it moves to the second column.

**A better tracker brings 66 mm down to 45 mm.** The pair's error in range spoils its predictions. Following each eye by direction alone avoids that, with either camera layout: [EYETAP_COAXIAL.md section 3.3](EYETAP_COAXIAL.md#33-in-simulation). Two keyholes still need the fast mode.

**In 4K the choice is sharp or fast.** At 60 Hz the mask is a patch about 195 mm wide and 130 mm tall over the upper face. That is still far better than a dark head-sized disc, and it is comfortable. Two true keyholes need the 240 Hz mode, where the picture drops from 56 pixels per degree to 42. A person standing in the beam is a good reason to switch for as long as they are there.

**The delay inside the LG projector is not published**, and it decides which column Gen 2 lands in:

| Projector lag at 4K, 60 Hz | 4.2 ms | 16.7 ms | 25 ms | 35 ms | 50 ms |
|---|---|---|---|---|---|
| Mask radius needed | 44 mm | 66 mm | 87 mm | 120 mm | 188 mm |

At 35 ms the mask is as big as a head and keyholes gain nothing. That is why lag is the [first thing to test](HOLODECK_HIRES.md#8-roadmap) on the first projector.

## 6. What the simulation shows

Simulated people walk, stop, turn their heads and glance about while a camera with realistic noise tracks them. A mask counts as a miss when any part of the cornea is lit. The keyholes are 30 mm in radius, just small enough to stay separate. Latency here runs from the shutter to the first light, and the mask is then held for one tracker frame.

![Share of the time that light reaches a tracked eye](figures/antimap_hit_rate.svg)

| Mask goes | Tracker | 5 ms latency | 10 ms latency | 20 ms latency | 30 ms latency |
|---|---|---|---|---|---|
| where the eye was | 30 Hz | 37% | 45% | 56% | 59% |
| where the eye was | 60 Hz | 21% | 35% | 53% | 57% |
| where the eye was | 120 Hz | 6.6% | 22% | 50% | 56% |
| where the eye was | 240 Hz | 0.4% | 17% | 47% | 55% |
| **where it will be** | 30 Hz | 8.3% | 8.6% | 9.7% | 12% |
| **where it will be** | 60 Hz | 0.1% | 0.3% | 1.6% | 5.5% |
| **where it will be** | 120 Hz | none seen | under 0.1% | under 0.1% | 1.7% |
| **where it will be** | 240 Hz | none seen | none seen | none seen | 0.5% |

The same thing by kind of movement, with prediction:

| Movement | 60 Hz, 30 ms | 120 Hz, 15 ms | 240 Hz, 5 ms |
|---|---|---|---|
| Standing, looking around | 0.6% | none seen | none seen |
| Walking, glancing about | 3.6% | under 0.1% | none seen |
| Standing, fastest head turns | 4.1% | under 0.1% | none seen |
| Hurrying, sharp glances | 12% | under 0.1% | none seen |
| Running | 29% | 1.9% | none seen |

- **Aim for 120 Hz and 20 ms or better, with prediction.** Going to 240 Hz helps mainly with people who run.
- **"None seen" is not "never".** Each entry covers only a few minutes of simulated movement. Section 8 shows how far that is from proof.
- **These are misses on eyes the camera has already found.** The keyhole is used all the time here, so the fallback in section 7 gets no credit.

## 7. When in doubt, go dark

Eyes are harder to find than heads. In [one careful study](https://sites.ecse.rpi.edu/~cvrl/Publication/pdf/Zhu2005a.pdf) the best eye classifier was right 95.5% of the time. Their infrared tracker coped with most glasses, but lost the eyes when glare hid the pupils. An error rate of 4.5% is far worse than any entry for a good loop in section 6. **Timing is the solved half of this problem and detection is not.**

So the mask starts large and shrinks only while everything is going well:

| What is known | What goes dark |
|---|---|
| A person, but no head found | The whole person |
| A head, but not both eyes | The whole head, 170 mm radius |
| Both eyes tracked cleanly for 0.1 s | Two keyholes, sized for the loop |
| An eye not seen for 25 ms, or 20 mm from where it was expected | Back to the whole head at once |
| Tracking results stop arriving | Everything, by the hardware cut-off |
| Someone inside the near limit: 0.6 m in Gen 1, 1 m in Gen 2 | Everything, by the separate distance sensor |

`MaskPolicy` in the simulator covers the second, third and fourth rows. Someone with dark glasses, closed eyes or a turned head simply keeps the large mask. Nobody has to cooperate, and nobody is asked to wear anything.

## 8. Why this is not the safety system

### 8.1 What it is good for

**(a) Comfort and a second line of defence.** These benefits come at once and need no safety claim:

- **No dazzle.** A Class 2 beam is legal partly because people blink and turn away. A mask means they do not have to. It helps even more with Gen 2, where three 500-lumen lenses sit at eye level.
- **Less light in total.** For lamp-like projectors such as the LG, a glance is harmless and long staring is the danger ([table](HOLODECK_HIRES.md#54-eye-safety-of-a-sealed-projector)). A dark spot over the eye cuts the light by up to about 1,500 times while it is there, assuming a typical chip. Scatter inside the lens will reduce that. A laser scanner emits nothing at all in the dark spot.
- **Better pictures.** Faces are not painted by accident, and people can stand in the scene without squinting.

**(b) Permission to use a stronger beam** is something else entirely, and this system does not give it.

### 8.2 The fault tree

Laser classes are judged [with foreseeable single faults included](https://www.seibersdorf-laboratories.at/fileadmin/user_upload/docs/le/las/publ/2013_ilsc_risk_analysis_relevant_laser_products_iec_60825-1_schulmeister_01.pdf). So the question is: how many things have to go wrong before light above the limit reaches an open eye? [`fault_tree`](../sim/antimap.py) works out every smallest combination:

| Design | One fault is enough | Smallest combination |
|---|---|---|
| **Gen 1:** fixed filter, eye tracking as an extra | None | Two: a scan mirror stops *and* the module's own cut-off fails |
| **Stronger beam, eye tracking as the protection** | **Five:** eye not detected; eye hidden from the camera; mask too late; camera out of line; software hangs | One |
| **Stronger beam behind rated safety hardware** | None | Two: both channels of a presence sensor fail unnoticed |

In the second row, "eye not detected" is not even a fault. It is an ordinary day with glare on someone's glasses. That alone rules the design out.

In the first row, every failure of the eye tracker needs two more failures beside it: the filter missing, and the switch that checks for the filter failing too. **That is what makes it safe to experiment with eye tracking on Gen 1.**

### 8.3 The beam that stands still

No camera can deal with this one. If the scan mirrors stop, all the light lands in one spot. The unfiltered Gen 1 beam passes the Class 2 limit in 0.4 µs and the filtered beam in 1.3 µs.

| Protection | How fast it acts |
|---|---|
| Beam passes the limit | **0.0004–0.0013 ms** |
| Light-show scan monitor ([Pangolin PASS](https://forums.pangolin.com/threads/p-a-s-s.2589/latest)) | 1–1.5 ms as usually set |
| Laser shutter ([Thorlabs](https://www.thorlabs.com/catalogpages/Obsolete/2022/SH05.pdf)) | about 4 ms |
| The best eye tracker in section 5 | 8 ms |
| Rated safety scanner ([SICK microScan3](https://www.sick.com/media/pdf/3/23/223/dataSheet_MICS3-CBAZ40EN1_1108227_en.pdf)) | 95 ms |

Only the module's own electronics are close enough to act in time. That is why its fault behaviour is [measured before anyone stands in front of it](ARCHITECTURE.md#36-measure-before-use). Gen 2 avoids the problem: a sealed DLP projector has no scanned beam to stall.

### 8.4 What a real safety claim would need

| Requirement | Why | What exists |
|---|---|---|
| **Rated presence detection** that darkens the area when *anyone* enters | It looks for people, not eyes, so glasses and pose stop mattering | Safety laser scanners such as the one above reach Performance Level d, but watch one flat slice. The only rated 3D camera found, [SICK safeVisionary2](https://www.sick.com/us/en/sick-launches-first-3d-time-of-flight-performance-level-c-safety-sensor-on-the-market/w/press-safevisionary2PR), reaches level c |
| **Two independent channels** that check each other, of different kinds | One bug or one dirty window must not blind both | Has to be designed |
| **Scan-fault cut-off within about 1 µs**, inside the laser driver | See 8.3 | None found with a published rating for a module this small |
| **Two separate supply switches and a shutter that springs shut** | Any one can stick; power loss must mean dark | [Normally closed shutters](https://www.lasermet.com/?p=19152) are standard parts |
| **Alignment checked all the time**, dark on any mismatch | A bumped camera masks the wrong place | The check in 3.5, rebuilt on rated hardware |
| **Proof** | See below | |
| **Independent review and a new laser classification** | The person who designed it is the wrong one to judge it | A test house. In the USA, FDA product reporting too, and a variance for demonstrations above roughly Class 3R |

**How much proof?** Performance Level d means [less than one dangerous failure in a million hours](https://www.sick.com/us/en/w/blog-safety-standard-performance-levels/). To show that by testing alone, with 95% confidence, takes three million hours without a single failure: **342 years**. The simulation in section 6 covers a few minutes per entry. Real safety functions are therefore built from rated parts with calculated failure rates, not tested into being safe.

**Rated sensors are also slow.** In 95 ms, someone running at 6 m/s covers 0.6 m. A stronger beam would need a clear strip at least that wide around the picture.

**Recommendation: do not go down this road.** Gen 2 gets its brightness from sealed projectors that are already certified, 35 times brighter on the wall than Gen 1. There is no need for a stronger open beam.

## 9. What the simulation leaves out

| Gap | What happens | What the design does |
|---|---|---|
| Eyes never detected | Lit until found | Whole-head mask by default; ring cameras find people before they reach the picture |
| Glare on glasses | Pupil hidden | Whole-head mask |
| Dark glasses | May block infrared, or not | Whole-head mask |
| Closed eyes opening | No pupil to see, then one | A keyhole needs both pupils, so the head stays dark until then |
| An eye that only one camera sees | Range unknown | Mask by direction, with a larger radius |
| Someone appearing round a door edge | Lit for one loop before the first mask | Doorways marked as never painted |
| Binoculars or a camera lens in the beam | Collects more light than an eye | The eye limits do not cover this. House rule: none in the beam |
| Pets and small children | Eyes the detector was not trained on | Anything that moves gets a whole-body mask. Not for use with infants present |
| Missed detections in runs | Simulated misses are random, 2% of frames; real ones cluster | Whole-head mask after 25 ms |
| Light scattered inside the lens | A faint glow remains in the dark spot | Measure it |

The real numbers for detection have to come from real people of different ages, eye colours and skin tones, with and without glasses. Published detectors do not settle it for this camera, these distances and a dark room.

## 10. Build and test

**Parts for one lens**, to add to Gen 1. The version with a shared viewpoint costs about $160 more ([list](EYETAP_COAXIAL.md#7-gen-1-inside-the-140-mm-crown)):

| Part | Example | About |
|---|---|---|
| Two global-shutter mono cameras without infrared filters | OV9281 modules: [Waveshare](https://www.waveshare.com/ov9281-1mp-usb-camera-a.htm), 120 fps; or [Innomaker](https://www.newegg.com/p/3C6-02X3-01958), with trigger input and lamp output | $25–62 each |
| Two 850 nm band-pass filters | Must match the lens mount | $60 (estimate) |
| Lamps beside and away from the lens, with a fixed current limit | 850 nm LEDs and driver | $40 (estimate) |
| Rigid bracket | 120 mm, aluminium, no adjusters | $30 (estimate) |

Take the version with the trigger input. The camera has to run in step with the projector and the lamps.

The detection runs on small grey pictures and should fit on the computer already planned. An [event camera](https://www.prophesee.ai/event-based-evk/), with under 150 µs of delay, is a possible upgrade once the projector is no longer the slow part.

**Steps.** No person stands in a lit beam before step 6.

| Step | Test | Go on if |
|---|---|---|
| 1. Delay | Photodiode on the wall, LED in front of the camera: LED on, to pixel dark | Within 20% of the table in section 5 |
| 2. Alignment | Mask a small reflective ball on a slow rail | Centre within 2 mm at 3 m |
| 3. Moving target | Dummy head with glass eyes and a photodiode in each, on a motorised arm up to 2.5 m/s | Eye lit less than 0.1% of the time |
| 4. Fallback | Cover a camera, pull its cable, stop the software, add glasses, add a mirror | Whole head or everything dark, every time |
| 5. People | Projector off, tracker running, volunteers with and without glasses | Eye found in at least 95% of frames, and *no* keyhole ever drawn in the wrong place |
| 6. People in the beam | Only with the Class 2 filter fitted and [section 3.6](ARCHITECTURE.md#36-measure-before-use) passed | Comfortable, by their own account |

## 11. Earlier work

Keeping projected light off a presenter's eyes is an old wish, patented since at least 2006. What this design adds is prediction, a mask sized from the measured loop time, and a rule for when a keyhole is allowed. For a personal project the patents are background. Before selling anything, a professional patent search would be needed.

| Work | What it shows |
|---|---|
| [CMU smart headlight](https://www.cs.cmu.edu/smartheadlight/), 2014 | A headlight that dims round other drivers' eyes, with [1 to 2.5 ms of total delay](https://www.cmu.edu/traffic21/pdfs/tnccrkn-eccv14-compressed.pdf). The same idea on the road, and proof that such speed is possible |
| SMART Technologies, US [7,984,995](https://image-ppubs.uspto.gov/dirsearch-public/print/downloadPdf/7984995) and [7,686,460](https://image-ppubs.uspto.gov/dirsearch-public/print/downloadPdf/7686460), filed 2006 and 2007 | A camera finds the person in front of a projected picture and masks a region that covers at least the eyes |
| Agere Systems, US [7,972,005](https://image-ppubs.uspto.gov/dirsearch-public/print/downloadPdf/7972005), filed 2007 | Blacks out the part of the picture that would fall on a face |
| IBM, US [10,027,934](https://image-ppubs.uspto.gov/dirsearch-public/print/downloadPdf/10027934), filed 2017 | A blackout region across the face, placed at the lens |
| Kilburn Live, US [10,685,478](https://image-ppubs.uspto.gov/dirsearch-public/print/downloadPdf/10685478), filed 2018 | "Real-time dynamic shadow masking" against projector glare. The closest to this design |
| [Pangolin audience scanning](https://pangolin.com/audience-scanning-safety-2) | The light-show approach: limit the beam and watch the scanners |
