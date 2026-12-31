# A sharp picture that follows your eyes

> "Can we do something akin to foveated rendering? Since we know where the person is looking because we're doing eye tracking (as long as the staff is in front of the person), can a high-resolution projected image move around relative to a stationary staff using mirrors while having the low-resolution image cover a broader area?" (Mick, 2026-12-29)

**Yes.** The staff stands still. One projector covers the wall coarsely. A second one throws a small sharp picture at a mirror the size of a matchbox, and the mirror carries it to where you look. The wide picture goes dark under the sharp one, both edges are soft, and on the wall they add up to a single picture.

- **What it gains.** Where you look, the picture is **2.3 times as sharp**: 0.74 arcminutes per pixel instead of 1.70. The same lumens there are **8.9 times as bright**, so the second projector needs only 56 lumens to match a 500-lumen wide one.
- **What that is good for.** It does not beat the present Gen 2 plan of three 4K projectors, which has the same sharpness everywhere. It does it with **91 W instead of 195 and 2.2 kg instead of 4.5**. In the cheap demo it turns a wall you cannot read into one you can.
- **The hardest part is not the mirror. It is knowing where you look.** Our cameras find where your eyes *are*. Where they *point* is another measurement. From 3 m it takes a zoomed-in infrared camera that follows your head, or glasses. A webcam across the room sees only which way your head is turned.
- **The second hardest is the light beam.** It must fit on the mirror. Right at the projector's lens it is 14 mm wide, and 60 mm further on it is 53 mm. Every fast mirror in the catalogues is smaller than that.
- **So steer by the scene first, by the gaze second.** The program already knows where the text and the faces are. Weighing that against an unsure gaze puts the sharp patch in the right place 84% of the time with a webcam 1 m away, against 63% for the gaze alone.

**What I would build.** *This weekend:* the whole thing in software on one projector, then two shop projectors and a servo mirror on tripods ([section 9](#9-on-a-tripod)). *For the Gen 2 crown:* one wide 4K projector, one small narrow one and a 55 mm mirror on two direct-drive motors ([section 10](#10-in-the-crown)).

> **Status:** calculated and simulated. No mirror has moved and nobody has looked at a real wall with it. The drawing and steering code is real, and it is the code the demo runs.

[![Two projectors' pictures, the wall, and a close-up with and without the inset](figures/foveated_view.svg)](figures/foveated_view.svg)

Every calculated number comes from [`sim/foveated_projection.py`](../sim/foveated_projection.py), which runs the steering in [`mapping/foveated_renderer.py`](../mapping/foveated_renderer.py):

```
python3 -m sim foveated --tables    # about a minute; --fast takes 15 s
```

Unless it says otherwise, the staff is 2.1 m from a 4.5 m wall and you are 3 m from it.

Contents: [1 Every frame](#1-every-frame) · [2 Gain](#2-what-it-gains) · [3 Patch](#3-how-big-the-patch-must-be) · [4 Steering](#4-three-ways-to-steer) · [5 Mirror](#5-the-mirror) · [6 Time](#6-time) · [7 Edge](#7-hiding-the-edge) · [8 Warping](#8-warping-and-eye-safety) · [9 Tripod](#9-on-a-tripod) · [10 Crown](#10-in-the-crown) · [11 Others](#11-who-has-done-this) · [12 Limits](#12-what-is-assumed)

---

## 1. Every frame

1. **Decide where the patch belongs:** the gaze, a detail of the scene, or both weighed.
2. **Turn that spot into two mirror angles** and send them.
3. **Read where the mirror really is.** Seen from the wall, the narrow projector then stands *behind* the glass, like your own image in a bathroom mirror. From there it is just another projector.
4. **Draw the scene for both projectors**, each through its own geometry.
5. **Share the light.** The narrow projector gets a round patch with a soft edge. The wide one gets exactly what is left over.
6. **Switch off every pixel that would hit an eye**, in both pictures, last of all.

If the mirror is late or lost, the patch fades and the wide picture fills the hole by itself. Nothing on the wall depends on the mirror being right.

---

## 2. What it gains

The wide picture here is one 4K projector (LG CineBeam Q, 500 lumens) behind a strong wide lens. The inset is a 1080p projector behind a narrow one.

|  | Pixels per degree, as seen | Arcminutes per pixel | Sharper by | Smaller by | Lumens needed |
|---|---|---|---|---|---|
| The wide picture, 100° | 35 | 1.7′ | 1× | 1× | 500 |
| Inset 34° wide | 81 | 0.74′ | 2.3× | 8.9× | 56 |
| Inset 20° wide | 137 | 0.44′ | 3.9× | 26× | 19 |
| Inset 15° wide | 183 | 0.33′ | 5.2× | 46× | 11 |
| Inset 10° wide | 274 | 0.22′ | 7.8× | 103× | 5 |

**How sharp is sharp enough?** Straight ahead a good eye can use 96 pixels per degree. Five degrees to the side it can use 15, and at 20° only 4 ([Guenter 2012](https://www.microsoft.com/en-us/research/wp-content/uploads/2012/11/foveated_final15.pdf)). So the wide picture is already as fine as you can see from 1.6° outward. The inset only has to serve the middle, and one narrower than about 28° is finer than any eye.

**This is why it works at all.** Filling the wall at 96 pixels per degree would take 31 million pixels. For one fixed gaze, the eye uses 130,000 of them.

**Brightness is a gift you mostly cannot use.** Squeezed into 34°, a projector's light lands on 8.9 times less wall. But the patch has to match its surroundings, or you see a spotlight that follows you about. So the gain is best taken as a *smaller, cooler* second projector. The program can also make the patch a little brighter on purpose, as a highlight.

There is a catch in it. An inset projector that is 8.9 times too bright must be dimmed in software to 11% of its light, and that leaves 94 of its 255 steps. **Put a grey filter on it instead.** That also keeps its black black ([section 7](#7-hiding-the-edge)).

---

## 3. How big the patch must be

The patch has to cover what the eye sees sharply, 2.5° each way, **plus whatever the tracker gets wrong**. The second part is the larger one.

| How the gaze is found | Sharp radius needed | Picture that holds it | Arcminutes per pixel |
|---|---|---|---|
| Glasses or a zoomed infrared camera, 120 Hz | 4.5° | 37° × 21° | 0.8′ |
| Webcam 1 m from the face, 60 Hz | 10.4° | 62° × 38° | 1.4′ |
| Webcam 1 m from the face, 30 Hz | 10.4° | 62° × 38° | 1.4′ |
| Webcam across the room, 30 Hz: the head only | 23.6° | 104° × 71° | 2.3′ |

The picture includes a 3° soft edge all round. A projector's picture is wide and low, so its *height* sets the limit for a round patch.

**The last row is no gain at all:** that inset would be coarser than the wide picture. Someone who cannot be tracked better needs [another way to steer](#4-three-ways-to-steer).

**Why distance is so hard.** When your gaze moves by one degree, your pupil moves 0.07 mm. An ordinary camera with a 45° lens at 3 m sees that as 0.04 pixels. To measure one degree from there, the lens may be at most 12° wide, and then it has to follow your head. At 0.7 m the same camera sees 0.16 pixels, which is just enough for four degrees. **So for the demo the webcam belongs on the coffee table in front of you, not on the wall.**

---

## 4. Three ways to steer

- **By gaze.** The patch follows the tracked eyes. Right for one person with a good tracker.
- **By detail.** The program lists what is worth a close look, such as text, faces and whoever is speaking, and points the patch at the best of them. It needs no tracker, and it suits a room full of people, because everybody sees the same sharp face.
- **By both.** The tracker says "about there, give or take". The scene says "there is a face two degrees left of that". One rule weighs them. With a perfect tracker it becomes pure gaze, with none pure detail.

How often the eyes rest on the sharp patch, if it is sharp within 5° of its middle:

| How the gaze is found | Steered to details | To the gaze | To both |
|---|---|---|---|
| No tracker | 24% | — | — |
| Glasses or a zoomed infrared camera, 120 Hz | — | 97% | 98% |
| Webcam 1 m from the face, 60 Hz | — | 63% | 84% |
| Webcam 1 m from the face, 30 Hz | — | 56% | 76% |
| Webcam across the room, 30 Hz: the head only | — | 14% | 35% |

This is a simulated person who looks at one of six details 70% of the time and anywhere else the rest. That share is assumed. The best detail draws less than a third of those looks, so steering by detail alone scores low here. With only one thing worth looking at, it would reach 70% by the same assumption.

**It calibrates itself.** A webcam is usually wrong by the same few degrees all evening. If one small shift would bring look after look onto a detail, the tracker is probably off by that shift. The program keeps every possible shift in the running and lets the evidence decide, so one odd look does no lasting harm. Within 40 seconds a 3.2° error shrinks to about half a degree.

![Sharpness, delay, and how often the patch is in the right place](figures/foveated_numbers.svg)

The demo runs all three (`--steer`, or `g` while it runs). So does the staff's own program: the operator's screen has a [switch for them](MINDSCOPE.md), and says where the mirror of a second projector would have to stand.

---

## 5. The mirror

**It turns half as far as the light.** Tilt the glass by one degree and the beam swings by two. Across the fold it is less: 1.41° for glass standing at 45°. To carry a 34° inset over the whole wall, the light must swing 51° sideways and 36° up and down. The glass tilts **±13°** each way.

**The beam has to fit.** A projector's light leaves through an opening and spreads at once. What decides the size of the mirror is how far it sits from that opening:

| Mirror stands | 0 mm | 30 mm | 60 mm | 100 mm |
|---|---|---|---|---|
| Glass needed, mm | 14 × 9 | 27 × 31 | 42 × 53 | 62 × 83 |

This is the étendue problem in plain clothes: light that carries many pixels is wide, or spreads, or both, and no lens can make it otherwise. A small fast mirror works only where the beam is thinnest. In a shop projector that place is *inside* the lens, out of reach.

| Mirror | Kind | Glass, mm | Tilt | Share of the sweep needed | Light it takes, at the lens | 60 mm from it | Time | Price |
|---|---|---|---|---|---|---|---|---|
| Mirrorcle 5 mm | MEMS | 5 | ±5° | 39% | 9% | no | not stated | $1,059 each, two at least, plus driver |
| Mirrorcle 7.5 mm | MEMS | 7.5 | ±1.15° | 9% | 25% | no | not stated | $1,379 each, two at least, plus driver |
| Optotune MR-15-30 | Voice coil | 15 | ±25° | 100% | 47% | no | 7 ms for 10° of the glass | about C$4,088, plus $1,015 controller |
| PI V-931 | Voice coil | 25.4 | ±2° | 16% | 100% | no | 20 ms for its whole travel | on request |
| Newport FSM-300 | Voice coil | 25.4 | ±1.5° | 12% | 100% | no | not stated | $12,667 |
| Thorlabs GVS012 | Two galvos | 14 × 10 | ±5° | 39% | 73% | no | 0.4 ms for a small step | not stated |
| ScannerMAX Compact 506, two | Two galvos | 25.4 | ±25° | 100% | 100% | no | 0.8 ms for 2.5° with 10 mm glass | $350 to $800, plus drivers |
| Laser show set, 20 kpps | Two galvos | 11 × 5 | not stated | not stated | 24% | no | not stated | $123 |
| Two Dynamixel XL330 and a 152 mm mirror | Servos | 152 | ±90° | 100% | 100% | 100% | about 60 to 120 ms, estimated | $55, plus $20 to $62 |

"No" means the picture is cut off even through a pinhole. Two galvos have a second problem that the table leaves out: their mirrors sit one behind the other, so the second must be larger still. The prices of the Optotune, the ScannerMAX and the servos come from search results, not from a shop page I could open.

**MEMS mirrors are out.** They are made for a thin laser beam. They belong *inside* a laser scanner, and that is [where Gen 1 already has one](#10-in-the-crown).

**The mirror to build is dull.** A round glass 55 mm across and 2 mm thick needs only 8 millinewton-metres to turn 5° and stop within 10 ms. A small direct-drive gimbal motor with a good encoder on each axis does that. Nobody was found who sells it ready-made.

**Focus is the other limit.** Swinging across the wall, the light travels between 2.1 m and 4.3 m. With its lens wide open the inset is sharp only from 1.95 to 2.27 m. There are two ways out. Stop the lens down to 2.4 mm, which leaves 8% of the light and 74 pixels per degree. Or let the focus follow the mirror. A laser scanner has no focus to follow.

---

## 6. Time

Eyes move in jumps, two or three a second. A 10° jump lasts 64 ms and reaches 293° per second at its fastest; a 20° one lasts 91 ms and reaches 412° ([Baloh's formula](https://mdpi.com/1995-8692/10/3/17)). During the jump you see next to nothing. **So the mirror need not follow the eye. It only has to be there soon after the eye lands.**

How soon? In [one careful test](https://www.k-state.edu/psych/vcl/documents/Loschky_Wolverton_2007_How%20late%20can%20you%20update%20GCMRDs%20without%20detection.pdf), nobody noticed a sharp picture that came up to 60 ms late. At 80 ms they did.

| Milliseconds | To find the gaze | Fast steering mirror, 240 Hz projector | Fast steering mirror, 60 Hz, one frame of lag | Servo pan and tilt, 60 Hz, one frame of lag |
|---|---|---|---|---|
| Glasses or a zoomed infrared camera, 120 Hz | 12 | 22 | 45 | 132 |
| Webcam 1 m from the face, 60 Hz | 53 | 64 | 86 | 173 |
| Webcam 1 m from the face, 30 Hz | 87 | 97 | 120 | 207 |

- **120 Hz infrared passes**, even with an ordinary 60 Hz projector.
- **A webcam does not.** You will see the picture snap into focus just after you look. That is a pleasant effect in a demo and a flaw in a holodeck. Measured webcams took [105](https://makehardware.com/2016/03/29/finding-a-low-latency-webcam/) to [112 ms](https://ligerbots.org/docs/whitepapers/LigerBots_Camera_Latency_Whitepaper.pdf) at 30 frames per second from the scene to a screen, so these rows are not pessimistic.
- **The mirror is not the bottleneck.** To keep up with the *eye* during a 20° jump the glass would have to turn 294° per second. Any of the fast mirrors can. A servo needs 51 ms for a 10° jump by the laws of physics, and 60 to 120 ms in practice.

**Two tricks help.** The eye cannot change its aim during a jump, and how fast it moves at its fastest gives away how far it will go. So a 120 Hz tracker can send the mirror to the *end* of the jump before the eye gets there. And while the eyes move, the patch grows by the distance they will cover before the light arrives, as far as the narrow picture reaches. Then it fades rather than smear.

---

## 7. Hiding the edge

**Share, do not overlay.** Where the narrow projector gives a share *s* of the light, the wide one gives 1 − *s*. The share falls from one to zero over 3°, smoothly. It is worked out in light, not in pixel numbers, and corrects for how far and how slanted each beam is.

**The two pictures must land on each other.** If they are out of place by 0.05°, the light at the seam ripples by 2.5%. The eye begins to notice [about 1% at this brightness](https://dicom.nema.org/medical/dicom/2024c/output/chtml/part14/chapter_7.html), in stripes finer than this. So the mirror angle has to be known to a few hundredths of a degree. The glass may point a little wrong, as long as the program *knows* by how much.

**Black is the hard part.** A chip projector never quite shuts its light off. Its whole frame glows faintly, a grey rectangle round the invisible patch. With one lamp on in the room, a bright inset projector makes that rectangle 8% lighter than its surroundings, and you will see it. With a grey filter that matches its white to the wide picture it is 0.9%. In a completely dark room it is still there. **A laser scanner has no such glow, because its black is off.** A round stop near the mirror also hides the corners.

**Colour.** Two projectors have two whites. Match them with a camera before the first showing, and expect lasers and lamps never to agree perfectly for every eye.

---

## 8. Warping and eye safety

**One matrix per picture.** On a flat wall, everything between the scene and a projector's pixels is a chain of 3 × 3 matrices: the scene through your eye onto the wall, the wall into the projector. For the narrow one the projector is first mirrored in the glass at its measured angles. That one step contains the keystone, the turning and the flip. The narrow picture in the figure above is twisted and bent, and it lands straight.

**Eyes stay dark in both pictures.** The [eye mask](EYE_SAFE_ANTIMAP.md) works on the mirrored projector as on any other. It is applied last, after all blending. It matters *more* here: at 1 m, a 500-lumen projector squeezed into 34° exceeds the no-hazard blue-light limit (Risk Group 1) by a factor of 2.0. The small one proposed for the crown stays at 0.30 of it.

**A moving mirror needs its own watchdog.** If the glass sticks, slips or runs away, the light goes where nobody planned it, and the dark spots lie beside the eyes. On tripods, with a shop projector, that is a nuisance. In the staff it would be a hazard. So the [interlock](../firmware/interlock_mcu/README.md#a-steered-mirror) now has a watch for it:

- **The computer says where the glass may be,** two hundred times a second. The interlock looks with two sensors of its own on the glass, and cuts the light when the two disagree.
- **It is in time, in simulation.** The interlock's real program was run against a glass that breaks in nine ways. The worst is a drive that runs away. In 500 tries, at random moments, the light was off before the glass had got 2.3° too far. 2.5° are kept free for that.
- **The price is distance.** The sharp picture goes black while anybody's eyes are within 14° of its light, or of its way. The wide picture is whole again at that moment. Whoever stands behind the staff and looks at the wall costs nothing.
- **A fast mirror costs more than it brings.** This is how much room it needs between its light and the nearest eye:

| 5° of glass in | Room round an eye |
|---|---|
| 10 ms | 29° |
| 15 ms | 18° |
| 20 ms | 13° |
| 30 ms | 10° |

So take 20 ms, not the 10 ms of [section 5](#5-the-mirror), and set the drive's current limit so that the glass cannot be pushed more than half as hard again. **None of this has been built.** The sensors on the glass have no board, no part number and no bench test yet.

**One gap in the demo.** There the glass starts at once, while a picture drawn for its old place may still be on the wall for a fiftieth of a second. A watched mirror waits for the new picture if anybody is near. The tripod rig does not, so its dark spots can lag behind the glass. It is one more reason to use harmless projectors there.

---

## 9. On a tripod

**Step 0: one projector, no mirror.** The program draws the whole wall as coarsely as the wide projector would, and the patch in full detail. That tests everything except the glass: how the steering feels, whether you notice the edge, how much the delay disturbs. It needs nothing beyond the projector and the camera of the [weekend demo](WEEKEND_DEMO_QUICKSTART.md):

```
python -m demos.living_room_demo run --sharp-patch --steer hybrid    # g: gaze, detail, hybrid. c: look at a cross
python -m demos.living_room_demo foveate --steer hybrid              # simulated pictures for both projectors
python -m demos.living_room_demo foveate --calibrate                 # how a camera measures the two into one picture
```

**Step 1: two projectors and two mirrors.** [Parts and prices](../procurement/TIERS_SML.md#pan-tilt-mount), and [how to build it, on one page](TWO_PROJECTORS.md). The cheap zoom lens is distance. A short-throw projector close to the wall makes the wide picture. An ordinary one beside it makes the narrow one:

- **Wide:** Optoma GT2400HDR, 2.1 m from the wall. Its picture is 4.2 m wide, at **30 pixels per degree** for you.
- **Narrow:** Optoma HD146X, with 2.0 m of light path by way of the mirrors. Its picture is 1.3 m wide, at **78 pixels per degree**: 2.6 times as sharp.
- **It has to stand level.** It has a lamp, and [its manual](https://library.ecu.edu/wp-content/pv-uploads/sites/242/2017/06/Optoma-Projector-Manual-16528640_hd146x.pdf) says: "The tilt angle of the projector should not exceed 15 degrees", or the lamp may die early. So it cannot look up into a mirror by itself. A fixed mirror stands 6 cm before its lens and turns the light straight up, and the steered one hangs 16 cm above that, as in a periscope. A projector whose maker allows any position needs only the steered one.
- **Steered mirror:** 152 × 152 mm of first-surface glass on two servos; the fixed one is another of the same. The patch's light makes an oval of 100 × 140 mm on it, and 178 mm high when the glass is tilted as far as it goes. That leaves out the outermost 5% of the patch's radius, which is almost dark. So the square hangs **on one corner**, with its middle 16 mm above the axes. That way it may tilt by 10° before light misses it; lying on a side it would be 2°. It stands 40 cm to the right of the wall's middle, clear of the wide projector's light. The servos turn it 47° to the left, 31° to the right and ±10° up and down. The patch then sweeps the wall's whole width and 2.0 m of its 2.4 m of height. Sideways the light follows the glass one for one here, because it comes straight up. The picture turns on the wall as well, and the program turns it back.
- **Grey filter:** density 0.6 on the narrow one, a sheet that lets a quarter through. Straight ahead it is 5.7 times too bright, and without a filter its grey frame is plain to see. A filter that takes away all of that would be too much: toward the ends of the wall the light falls slantwise and thins out, up to 4.4 times. With density 0.6 the patch has its full share over 82% of its way. At the far left it carries 60%, and the wide picture under it the rest.

The patch may be 6.8° in radius, soft edge included. That is 3.8° of sharp picture, so steer by detail or by both. The servos know their angle to half a step, and that puts the narrow picture up to 3 mm out of place on the wall. The seam then ripples by 2.9%: you will find it if you look for it.

**Step 2: let a camera measure it.** With a tape and a level you will be a centimetre and a few degrees off. In nine made-up rigs that put the worst spot of the sharp patch **18 to 67 cm** beside its place. So the second projector shows 15 numbered dots at 27 mirror angles, the scan's camera looks, and [`mapping/mirror_calibration.py`](../mapping/mirror_calibration.py) works out where the projector stands, how its lens throws, how the mirror's two axes run and how far the glass lies in front of them:

[![The sharp patch on the wall, measured by tape and measured by camera](figures/mirror_calibration.png)](figures/mirror_calibration.png)

- **How well.** Afterwards the same nine lay **0.4 to 0.8 mm** off, and 1.3 to 3.5 mm at the worst spot of its rim. The servos' half steps come on top. A dozen angles would do for a mirror that knows its angle exactly, and leave under 2 mm everywhere; the rest average the servos' steps away.
- **The camera's own faults cancel.** It reads the dots through the first projector's stripes. A webcam bends straight lines by several millimetres, but it bends both projectors' light alike.
- **Brightness and colour** come from a few plain greys. For every spot the program finds the grey of the second projector that gives the same number as the first one's white. So it does not matter how the camera turns light into numbers, as long as its exposure is held.
- **It says when not to trust it.** Three of the 27 angles are kept back for checking. It leaves out dots that a picture frame cuts in half. It notices a knocked mirror, names a motor that turns the wrong way round, and asks for another filter if the light does not fit.

It takes about a minute and a half on a real rig, most of it waiting for the projector. **It has met only a made-up camera.**

**Step 3: run it.** `mirror run` draws both pictures, turns the servos and reads them back sixty times a second. If they fall silent, the sharp picture is black in the next frame and the wide one is whole. [One page](TWO_PROJECTORS.md) has every command. No real servo has moved yet.

Neither projector states a risk group. Treat both as Group 2: nobody looks into either lens, **or into the mirror**.

**What the weekend should tell us:**

1. Does the edge disappear for someone who does not know it is there?
2. Does steering by detail alone already feel right? Then Gen 2 may not need gaze at all.
3. How late may the patch be before it annoys? Compare with 60 ms.
4. Is the grey frame visible with the lamp on?

---

## 10. In the crown

| In the crown | W | kg | Litres | Pixels per degree, where one looks | Elsewhere |
|---|---|---|---|---|---|
| Three 4K projectors side by side (the present plan) | 195 | 4.5 | 4.4 | 80 | 80 |
| One wide 4K, one small narrow one with a mirror | 91 | 2.2 | 1.7 | 81 | 35 |
| One 4K projector, its picture shared by two lenses | 71 | 1.9 | 1.5 | 81 | 27 |
| One wide 4K, one laser scanner with a mirror | 74 | 1.7 | 1.5 | 57 | 35 |

**Two engines, not one.** A single projector can feed both pictures: half its pixels go through a wide lens, half through a narrow one and the mirror. It is the lightest. But no such split lens can be bought, the wide picture loses half its rows, and one chip's stray light glows in both pictures. A plain beamsplitter is worse still: it sends the *same* picture both ways. A lens that squeezes the picture's middle, an anamorphic one, gives a sharp centre that cannot move.

**The laser scanner is the interesting one.** Gen 1's HD309 needs no focus, its black is truly black, and its beam fits an 8 mm spot 15 mm from the scanner, so it can use a small fast mirror. It is also cheap. Two things hold it back. Its thin beam allows 57 pixels per degree and no more. And at 20° wide it must stay under 18 lumens to remain [Class 2](EYE_SAFE_ANTIMAP.md), when matching the wide picture takes 19.

**My recommendation for Gen 2:**

1. **Keep the three-projector plan until step 0 has been seen.** It serves everybody in the room and moves nothing.
2. **If the patch convinces, build the second row of the table.** It halves the power and the weight at the top of the staff, which is what [heat](HOLODECK_HIRES.md#7-what-4k-asks-of-the-staff) and balance ask for.
3. **Steer it by detail first.** Add gaze with glasses for one person, or with a zoomed infrared camera in front of them.

---

## 11. Who has done this

- **UC Davis, 2006:** a sharp inset [steered over a projected wall](https://www.cs.ucdavis.edu/~hamann/StaadtAhlbornKreylosHamannVRCIA2006Final04102006.pdf) by a mirror on a pan-tilt unit, aimed with a laser pointer. The closest relative. Its authors say the edge was clearly visible.
- **Flight simulators, 1980s:** an [eye-tracked inset turned by a mirror](https://patents.google.com/patent/US4634384A/en) on a screen (General Electric), and [one in a helmet](https://patents.google.com/patent/US4743200) (CAE). Both patents ran out long ago.
- **Tokyo, 2011:** the [Saccade Mirror](https://www.jstage.jst.go.jp/article/jrsj/29/2/29_2_201/_article/-char/en) turns a camera's view 60° in [about 3.5 ms](https://phys.org/news/2012-07-1ms-pan-tilt-camera-tracks-balls.pdf). The same group later steered a projector with it.
- **NVIDIA, 2019:** [Foveated AR](https://www.kaanaksit.com/assets/pdf/KimEtAl_Siggraph2019_Foveated_ar_dynamically_foveated_augmented_reality_display.pdf), a headset with a moving inset 16° to 33° wide. Its gaze tracker answered in 9 ms and was off by 2°.

I found no published wall projection whose inset follows the *gaze* by mirror with a stated delay. That is a limit of my search, not proof that there is none.

---

## 12. What is assumed

- **Tracker errors** are round figures: 1° for glasses, 4° for a webcam at 1 m, and 8° for how far eyes stray from where the head points. A single camera at 2.2 m was [measured at 5.3° across and 7.7° up and down](https://www.ncbi.nlm.nih.gov/pmc/articles/PMC3859072/).
- **The small engine for the crown** is a guess: 150 lumens, 20 W, 350 g. So are the 6 W and 350 g for its mirror and lens.
- **Lens openings and contrast** are typical of the kind, not published. Measure the exit pupil first. The mirror's size depends on it.
- **The narrow and wide lenses** for the 4K projector are not stock parts.
- **The 60 ms** comes from people looking at photographs on a monitor. A wall may be kinder or harsher.
- **The simulated person** has been tuned to nobody.
- **Speckle** differs between a laser and a lamp. The patch may show a sparkle that its surroundings do not.
- **People walk.** Every frame allows for that in the drawing, but the study in section 4 has them stand still.
