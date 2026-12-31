# Small, medium, large: what to buy for the living-room demo

**Nothing has been ordered.** No part of this waits for a machinist, and none of it is the staff.

**In short: buy the small one.** For $807 and the computer you have, a wall turns into a window that follows your head. It needs no special eye tracker: an ordinary webcam does it. Allow an afternoon. If you like what you see, the medium cart ($1,627) buys a short throw, so that nobody walks into the beam, and the small projector then becomes the sharp half of the [two-projector rig](../docs/FOVEATED_PROJECTION.md#9-on-a-tripod). **Do not buy the large one yet** ($8,384). Your own computer may draw its 4K picture as well, and nobody has tried its stereo camera with this program.

<!-- table: demo totals -->
| | **Small** | **Medium** | **Large** |
|---|---|---|---|
| **The cart, before tax and shipping** | **$807** | **$1,627** | **$8,384** |
| Optional on the same sheet | $223 | $1,136 | $4,335 |
| Picture | 1.7 × 0.96 m | 2.2 × 1.24 m | 3.4 × 1.91 m |
| Projector stands | 2.7 m from the wall | 1.2 m from the wall | 3.6 m from the wall |
| Eyes tracked by | webcam, 60 Hz | global-shutter camera, 100 Hz | stereo camera, 90 Hz |
| From unpacking to running, my guess | 2 h | 3 h | 8 h |
| Cart | [CSV](orders/demo_tier_small.csv) | [CSV](orders/demo_tier_medium.csv) | [CSV](orders/demo_tier_large.csv) |
<!-- end -->

How to set it up: [Weekend demo on one page](../docs/WEEKEND_DEMO_QUICKSTART.md). Each cart is sorted by seller, what is optional comes last, and every line says whether its price was seen on the seller's own page. The carts leave out tax and shipping.

**Before you pay for any projector:** no maker states a laser class or risk group for these three. The program takes them for Risk Group 2, which means *do not stare into the lens*. Read the label when the box arrives. If it says Risk Group 3, Class 3R, 3B or 4, send it back.

Contents: [Projector](#projector) · [Room camera](#room-mapping-camera) · [Eye camera](#eye-tracking-camera) · [Computer](#compute) · [Pan and tilt](#pan-tilt-mount) · [Safety](#safety-interlock-and-light-meter) · [What stays useful](#what-stays-useful) · [Two people](#two-people-on-the-sofa) · [Beyond large](#beyond-large) · [Check first](#check-first)

---

## Projector

Two things matter here: how late it is, and that it does not correct the picture by itself. Cheap smart projectors fail on both. Reviewers measured 45 to 56 ms on them, and the window lags behind your head.

<!-- table: demo projector -->
| | **Small** | **Medium** | **Large** |
|---|---|---|---|
| Model | [Optoma HD146X](https://www.newegg.com/optoma-hd146x-dlp/p/0FC-000A-00477) | [Optoma GT2400HDR](https://www.pcrichard.com/optoma-short-throw-full-hd-laser-projector-black/GT2400HDR.html) | [XGIMI TITAN Noir Max](https://us.xgimi.com/products/titan-noir-max) |
| Price | $569 | $1,300 | $4,499 |
| Pixels | 1920 × 1080, one lamp | 1920 × 1080, laser and phosphor | 3840 × 2160, three lasers |
| Throw ratio | 1.47 to 1.62 | 0.496, fixed | 0.98 to 2.0, with lens shift |
| Lumens | 3,600 rated | 4,200 rated | 5,105 measured |
| Light on the wall | 1,899 lux | 1,322 lux | 673 lux |
| Fineness from the sofa | 1.0′ per pixel from 3.3 m | 1.6′ per pixel from 2.6 m | 0.8′ per pixel from 4.2 m |
| Lag at 1080p, 60 Hz | 16 ms rated | 17 ms rated, 8 ms at 120 Hz | 10 ms measured, 7 ms at 120 Hz |
| For it | Cheap, bright, no automatic keystone found on its data sheet | Nobody ever walks into its beam; becomes the wide projector of the two-projector rig | Fine enough to read from the sofa, and measured to be quick |
| Against it | Best Buy has dropped it: do not wait too long | Several weeks to arrive; coarser from the sofa than the small one, because its picture is larger and nearer | 8 kg; laser class not stated anywhere |
| Instead | NexiGo PJ40 Pro, $300, 818 lm measured, but testers disagree on its lag | XGIMI Elfin Flip 4K, $999, 12.9 ms measured, 1.5 kg, but sold out at the maker | Epson LS12000, $5,999, under 20 ms rated |
<!-- end -->

The light on the wall is more than a cinema needs. Turn the projector to its eco mode, or draw a darker scene. It also makes the demo work with a lamp on, and the webcam needs that lamp to see your face.

## Room-mapping camera

It looks at the wall while the projector shows stripes. Afterwards it stands beside the projector and watches for eyes in the beam: it only ever makes the picture darker.

<!-- table: demo room camera -->
| | **Small** | **Medium** | **Large** |
|---|---|---|---|
| Model | [Logitech C920x](https://shopsavvy.com/products/logitech-c920x-webcam), optional | [Arducam B0332](https://www.robotshop.com/products/arducam-120fps-global-shutter-usb-camera-board-1mp-ov9281-uvc-m12-lens) | [RealSense D455](https://store.realsenseai.com/buy-realsense-depth-camera-d455.html) |
| Price | $70 | $63 | $499 |
| Picture | 1920 × 1080, 30 Hz, colour | 1280 × 800, 100 Hz, grey | 1280 × 800, 30 Hz, colour; and depth |
| Shutter | rolling | global | global |
| Sees | 70° across | 70° across | 87° across |
| For it | You can do without: *align* needs no camera | Quick, so it can also guard the beam | Measures depth by itself, so furniture shows up too |
| Against it | A Mac may not let a program hold its exposure | A bare board, on backorder | The program uses it as a plain camera; its depth is not read yet |
<!-- end -->

## Eye-tracking camera

It stands under the picture and looks at the sofa. Changing it later is one word in the set-up file, `"tracker": "webcam 60"` to `"webcam pair"` or `"stereo camera"`, the new camera's picture size, and `stand` once more. The window and the dark patches read their delay and their margins from that word.

One camera guesses your distance from the size of your face, and faces differ. Two of them see it from two sides, as your own eyes do.

<!-- table: demo eye camera -->
| | **Small** | **Medium** | **Large** |
|---|---|---|---|
| Model | [Logitech C922](https://www.logitech.com/en-us/shop/p/c922-pro-stream-webcam), or your laptop's own | [Arducam B0332](https://www.robotshop.com/products/arducam-120fps-global-shutter-usb-camera-board-1mp-ov9281-uvc-m12-lens) | a second [RealSense D455](https://store.realsenseai.com/buy-realsense-depth-camera-d455.html) |
| Price | $120 | $63 | $499 |
| Rate and shutter | 60 Hz at 720p, rolling | 100 Hz, global | 90 Hz at 848 × 480, global, twice |
| Late by, camera and face finder | 50 ms | 45 ms | 25 ms |
| The same until measured | 80 ms | 75 ms | 25 ms |
| Distance comes from | the size of the face, good to 6 % | the size of the face, good to 6 % | two lenses, good to about 2 % up to 4 m |
| Dark patch it needs for a viewer in the beam | 0.72 m across | 0.72 m across | 0.65 m across |
| Works in the dark | no: leave a lamp on | no: leave a lamp on | no: leave a lamp on |
| For it | Nothing else to buy | No smear when you move | Knows how far away you are whoever you are, and says itself when it looked |
| Against it | Fine up to Class 2 or Risk Group 2, and no further | Still a face finder on the computer, still no guard for a strong laser | Linux or Windows only; its driver here has only met a made-up camera; no guard for a strong laser either |
| Instead | Two webcams half a metre apart, `webcam pair`: distance good to 1.5 % | The same | Luxonis OAK-D Pro, $429, 120 Hz and its own lamp. **Left out:** its library has parts under a proprietary licence and reports usage unless told not to |
<!-- end -->

**No tracker here protects anybody from a strong laser.** Up to Class 2 or Risk Group 2 the light is harmless unless you stare into it, and the dark patches are a comfort. For more light than that, only the staff's own infrared cameras **together with** its tested interlock may guard, and the program refuses to start without both.

## Compute

<!-- table: demo compute -->
| | **Small** | **Medium** | **Large** |
|---|---|---|---|
| Model | your own Mac or Linux computer | the same, or a [Mac mini M6](https://www.apple.com/mac-mini/specs/) | PC with a [GeForce RTX 5070 Ti](https://www.tomshardware.com/pc-components/this-discounted-gaming-desktop-comes-with-an-rtx-5070-ti-32gb-of-ddr5-and-2tb-of-storage-for-just-usd2-199-amd-ryzen-7-9700x-gigabyte-aorus-build-now-usd300-off) |
| Price | $0 | $0, or $899 | $2,446 |
| Displays | one free HDMI or USB-C port | three | four on most cards: check yours |
| For it | The program runs on it today | Stays connected when you take your laptop away | Room for 4K, and for more than one projector |
| Against it | `doctor` says how quickly it draws. Without a usable graphics card: 720 lines, not 1080 | Not timed with this program | Never tried. **Buy it last:** time your own computer first |
<!-- end -->

The staff's own computer, the CM5 with its Hailo card, is on the [wave lists](ORDERING_PLAYBOOK.md). It is not needed for this.

## Pan-tilt mount

You do not need one. The projector stands still, and the program bends the picture to fit. A mount pays only once a second, sharper projector has to follow your gaze.

<!-- table: demo pan-tilt -->
| | **Small** | **Medium** | **Large** |
|---|---|---|---|
| What moves | nothing: the sharp part moves in software | a mirror on two servos, and a fixed one before it | [Salrayworks MT-PT60B](https://avlgear.com/products/salrayworks-mt-pt60b-indoor-pan-tilt-head), which carries the whole projector |
| Price | $0 | $217, optional | $2,599, optional |
| Speed | the next picture | a jump of 10° in about 0.1 s | not stated |
| For it | Shows what a steered inset would look like, for nothing | Turns the small and the medium projector together into the rig of the [study](../docs/FOVEATED_PROJECTION.md#9-on-a-tripod) | Carries 10 kg |
| Against it | Gains no sharpness | [Built by hand](../docs/TWO_PROJECTORS.md), and no real one has moved yet | Twelve times the price of the mirrors; no program here drives it |
<!-- end -->

## Safety interlock and light meter

<!-- table: demo safety -->
| | **Small** | **Medium** | **Large** |
|---|---|---|---|
| To stop the light | black board, and *blank* on the remote | the same, and a mains paddle | the same, and the staff's stop button and relay |
| To measure it | nothing: read the label | [Senit LX1010B](https://shop.hollandcomputers.com/?p=391), lux only | [Extech LT300](https://www.extech.com/products/lt300/); a laser power meter only above Class 2 |
| Price | $4 | $63 | $339 |
| Enough for | Class 1 and 2, Risk Group 0 to 2 | the same | the same, **until** the interlock has passed its bench tests |
| Against it | Rests on a label nobody has read yet | Stops the fan too: last resort | Two parts are not an interlock: the board, its program and [32 fault tests](../firmware/interlock_mcu/README.md#faults) come with the staff |
<!-- end -->

A lux meter weighs light the way the eye sees it. It tells you whether the dark patch is dark. It cannot tell you whether a laser is safe.

---

## What stays useful

| You bought | In the next size it becomes |
|---|---|
| HD146X (small) | The sharp, narrow projector of the two-projector rig, by way of the $217 mirror kit |
| C922 or C920x (small) | The guard that looks along the beam |
| Stand, cables, tape, foam board | The same thing again, up to the 8 kg of the large projector: that one needs a sturdy table |
| B0332 (medium) | The guard camera of the large rig, and spare parts for the staff's turret experiments |
| Stop button, relay, power meter (large) | The staff's own parts. They are the same lines of its [shopping list](ORDERING_PLAYBOOK.md): buy them once |

Small first and medium later costs $2,434 at most, plus $217 for the mirror kit. That is the path I would take.

## Two people on the sofa

One picture can only be right for one place. The demo offers three ways to share, and everybody's eyes are kept dark in all of them. The figures are for two people 0.8 m apart, on the small, medium and large cart.

| Command | What each of them gets |
|---|---|
| `run` | The first one seen gets everything right. For the other it is off by 5.8, 8.3 and 4.0 degrees |
| `run --everybody` | One picture for the place between them, off by 2.9, 4.1 and 2.0 degrees for both |
| `run --split` | A side each: 30, 32 and 42% of the wall exactly right. On the seam between, far things look up to 2.5 times as wide |

**I would start with `--everybody`,** because nothing in it looks bent. `--split` pays on a wide picture, and takes about twice as long to draw. If both look at one place for a second it becomes one picture by itself, and it says so. See it without hardware: `simulate --split`.

## Beyond large

These are not on the cart, because each waits for something else.

- **Three 4K projectors in a fan.** Three LG CineBeam Q, $2,997 at the price last seen, are the staff's [Gen 2 optics](../docs/HOLODECK_HIRES.md). The demo program draws for one projector, or for two with a mirror.
- **Filming it.** No projector here can be locked to a camera's clock. Set the camera to 60 pictures a second and try shutter times until the bands disappear. Jetset Cine on an iPhone ($80 a month) tracks the camera and takes genlock. Nothing here reads it yet.
- **Frame-locked graphics.** NVIDIA lists only professional cards for it: an RTX PRO 4000 at about $2,638 with a $700 sync card. It is worth that only for several projectors on one wall.
- **The machined staff.** That is the [ordering playbook](ORDERING_PLAYBOOK.md): $11,470, and its first gate comes after wave 1.

## Check first

- **Prices were seen on 2026-12-30.** Those marked *seen only in search results* may be wrong: the HD146X, the C920x and the PC among them.
- **The B0332 is on backorder** with no date. The medium rig runs with the small rig's webcam until it comes.
- **ROBOTIS ships nothing before January 4.**
- **No thread for a tripod was found** on any of the three projectors. The stand has a tray. Strap the projector down.
- **A Mac may refuse to hold a webcam's exposure.** The scan then fails, and it says so. `align` does the same job without a camera.
- **None of this has been bought or set up.** The program has run in a made-up room only.
