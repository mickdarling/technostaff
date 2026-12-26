# Technostaff: parts, weights and materials

What to buy, what it weighs, and what changes when the staff is made from something else. The design is in [ARCHITECTURE.md](ARCHITECTURE.md) and the fabricated parts are in [DRAWINGS.md](DRAWINGS.md).

Every number below is worked out from [`bom.csv`](bom.csv), which has one row per part. Change a price, weight or quantity there, then run:

```
python3 -m cad.weights --write
```

Contents: [1 Recommendation](#1-recommendation) · [2 Three builds](#2-three-builds) · [3 Shaft materials](#3-shaft-materials) · [4 Crown materials](#4-crown-materials) · [5 Parts list](#5-parts-list) · [6 Considered and left out](#6-considered-and-left-out) · [7 Cost](#7-cost) · [8 How the numbers were made](#8-how-the-numbers-were-made) · [9 The finned radiator, an option](#9-the-finned-radiator-an-option)

> **Status:** nothing here has been bought, weighed or built. Prices were looked up on 26 December 2026.

---

## 1. Recommendation

**Build the Balanced staff: a 6061 aluminium shaft, 8 cells, steel legs and two ballast rings.** It weighs 6.7 kg, runs 4.4 hours and costs about $2,900 in parts, of which $600 is already spent on the bench rig.

Four findings shape that choice:

1. **The shaft has to be aluminium, because it is the computer's heat sink.** Carbon, wood and printed shafts insulate. With the computer running, the heat shoe inside them would pass 60 K above the room, against 27 K in aluminium. A finned radiator at the top gets round that, but the pair weighs no less ([section 9](#9-the-finned-radiator-an-option)).
2. **Shaft material hardly changes the weight.** Carbon saves 400 g of 6.7 kg. The batteries, legs and ballast decide how heavy the staff is and where it balances.
3. **One staff cannot be both light in the hand and hard to knock over.** Every kilogram that steadies it on the floor sits a metre below the hand that has to lift it. That is why there are three builds and not one.
4. **Most of the money is in the cameras and electronics.** The three builds differ by only $220.

**Carry it without its legs.** Mick has since dropped them: the staff ends in a plain ferrule and stands in a separate dock at home. That takes the Balanced staff from 6.7 to 3.8 kg, for $216 more with the dock. Everything on this page still holds for the staff on its legs, which is now the option. The legless figures are in [LEGLESS_STAFF.md](LEGLESS_STAFF.md#3-in-the-hand).

If a warm grip matters, put a wooden sleeve where the hand goes and keep the aluminium underneath.

![The staff, its head, and the head with the shroud off](../cad/renders/overview.png)

---

## 2. Three builds

All three share the same head, cameras, computer and safety system. Only the shaft wall, battery, legs and ballast change. The drawings cover all of them.

<!-- table: variants -->
|  | Lightweight Handheld | Balanced Everyday | Heavy-Duty Long-Runtime |
| --- | ---: | ---: | ---: |
| Shaft | 6061-T6, 2 × 0.049 in | 6061-T6, 2 × 0.065 in | 6061-T6, 2 × 0.065 in |
| Cells | 4 (4S1P, 72 Wh) | 8 (4S2P, 144 Wh) | 16 (4S4P, 288 Wh) |
| Legs and ballast | aluminium legs, no ballast | steel legs, 2 rings | steel legs, 3 rings |
| **Total weight** | **4.1 kg** | **6.7 kg** | **8.2 kg** |
| **Centre of gravity above the floor** | **0.83 m** | **0.55 m** | **0.50 m** |
| Tips when leaned past | 15° | 22° | 24° |
| Push at 1.5 m that topples it | 6.0 N | 10.0 N | 12.1 N |
| Weight above the grip | 1.6 kg | 1.6 kg | 1.6 kg |
| Centre of gravity below the grip | 0.38 m | 0.66 m | 0.71 m |
| Wrist torque to hold a 30° lean | 8 N·m | 22 N·m | 28 N·m |
| Swing inertia about the grip | 2.2 kg·m² | 5.5 kg·m² | 6.8 kg·m² |
| First sway mode, rigid foot | 7.0 Hz | 7.8 Hz | 7.8 Hz |
| **Runtime** | **2.2 h** | **4.4 h** | **8.7 h** |
| Heat shoe above room temperature | 30 K | 27 K | 27 K |
| **Parts cost, USD** | **2,816** | **2,856** | **3,039** |
<!-- end -->

**Lightweight Handheld** is for carrying and pointing. One hand can hold it upright. Holding it at a 30° lean takes about 8 N·m, like a 1.6 kg weight at half a metre. It stands on its legs but starts to fall at 15°, only 3° after the lean sensor has cut the laser, so never leave it standing near people. One ballast ring raises that to 17°.

**Balanced Everyday** is the one to build first. It stands on its own and moves from room to room in two hands. It is a poor wand: a 30° lean needs 22 N·m, which is two-handed work.

**Heavy-Duty Long-Runtime** is a fixture for a long evening. The 288 Wh battery is four sleds stacked under the safety bay. It needs the aluminium foot lid, because each leg presses on the lid with up to 650 N as the staff starts to tip.

None of them is safe to bump into. The best takes 12 N at shoulder height to topple, a little more than the weight of a litre of water. For an audience, add a tether.

---

## 3. Shaft materials

<!-- table: shafts -->
| Shaft, 1318 mm | g | Sway, Balanced load | Heat shoe above room | $ | Verdict |
| --- | ---: | ---: | ---: | ---: | --- |
| 6061-T6, 2 × 0.065 in | 907 | 7.8 Hz | 27 K | 30 | **Balanced and Heavy.** Cheapest, and the wall is the heat sink |
| 6061-T6, 2 × 0.049 in | 689 | 7.0 Hz | 30 K | 106 | **Light.** Saves 217 g; dents more easily |
| Carbon, roll-wrapped, 2 × 1/16 in | 507 | 8.0 Hz | over 60 K | 263 | Lightest and stiff, but it insulates the computer. Only below a finned radiator (section 9) |
| Titanium grade 2, 2 × 0.035 in | 824 | 7.4 Hz | over 60 K | 385 | Tough, handsome and warm to hold. Conducts too little to cool the computer |
| Walnut, bored or staved | 1,091 | 8.4 Hz | over 60 K | 90 | Beautiful, fat, moves with humidity, and insulates. Use it for a grip sleeve instead |
| Ash, bored or staved | 1,199 | 8.5 Hz | over 60 K | 80 | As walnut, a little stiffer and heavier |
| PA12-CF, seven printed sections | 724 | 2.8 Hz | over 60 K | 130 | A wobbly mast with six joints. Good for the sleds and yoke, wrong for the shaft |
| ASA, seven printed sections | 731 | 2.0 Hz | over 60 K | 20 | Mock-ups only |
<!-- end -->

The heat shoe column is how warm the shoe gets where it presses on the shaft wall, with all 13 W going through it. Earlier versions of this page gave 21 K for the Balanced shaft, by spreading the heat evenly round the tube. The shoe touches only one side, so it runs warmer: about 49 °C in a 22 °C room, just over the [48 °C limit for metal that is held](THERMAL_RADIATOR.md#2-what-has-to-be-cooled). **Wrap the shaft beside the computer, or fit the radiator.** The processor itself runs hotter than the shoe. Sway is the first bending mode with the foot held rigid, so the real one will be lower.

**Every material in every build.** Each cell gives total weight, centre of gravity above the floor, wrist torque at a 30° lean, push at 1.5 m that topples it, and parts cost. The builds as specified are in bold.

<!-- table: matrix -->
| Shaft | Lightweight Handheld | Balanced Everyday | Heavy-Duty Long-Runtime |
| --- | ---: | ---: | ---: |
| 6061-T6, 2 × 0.065 in | 4.3 kg · 0.82 m · 8 N·m · 6.4 N · $2,741 | **6.7 kg · 0.55 m · 22 N·m · 10.0 N · $2,856** | **8.2 kg · 0.50 m · 28 N·m · 12.1 N · $3,039** |
| 6061-T6, 2 × 0.049 in | **4.1 kg · 0.83 m · 8 N·m · 6.0 N · $2,816** | 6.5 kg · 0.54 m · 21 N·m · 9.6 N · $2,932 | 8.0 kg · 0.50 m · 28 N·m · 11.8 N · $3,115 |
| Carbon, roll-wrapped, 2 × 1/16 in | 3.9 kg · 0.84 m · 7 N·m · 5.8 N · $2,974 | 6.3 kg · 0.54 m · 21 N·m · 9.4 N · $3,089 | 7.8 kg · 0.49 m · 27 N·m · 11.5 N · $3,273 |
| Titanium grade 2, 2 × 0.035 in | 4.2 kg · 0.82 m · 8 N·m · 6.2 N · $3,096 | 6.6 kg · 0.55 m · 22 N·m · 9.8 N · $3,211 | 8.1 kg · 0.50 m · 28 N·m · 12.0 N · $3,394 |
| Walnut, bored or staved | 4.5 kg · 0.81 m · 9 N·m · 6.6 N · $2,801 | 6.9 kg · 0.55 m · 22 N·m · 10.2 N · $2,916 | 8.4 kg · 0.50 m · 29 N·m · 12.4 N · $3,099 |
| Ash, bored or staved | 4.6 kg · 0.81 m · 9 N·m · 6.8 N · $2,791 | 7.0 kg · 0.55 m · 23 N·m · 10.4 N · $2,906 | 8.5 kg · 0.51 m · 29 N·m · 12.6 N · $3,089 |
| PA12-CF, seven printed sections | 4.1 kg · 0.83 m · 8 N·m · 6.1 N · $2,841 | 6.5 kg · 0.54 m · 21 N·m · 9.7 N · $2,956 | 8.0 kg · 0.50 m · 28 N·m · 11.9 N · $3,139 |
| ASA, seven printed sections | 4.1 kg · 0.83 m · 8 N·m · 6.1 N · $2,731 | 6.5 kg · 0.54 m · 21 N·m · 9.7 N · $2,846 | 8.0 kg · 0.50 m · 28 N·m · 11.9 N · $3,029 |
<!-- end -->

Three notes on that table:

- **Carbon is the tempting one.** It costs $160 more than the thin aluminium tube to save 180 g, and the computer cannot shed its heat through it. [Section 9](#9-the-finned-radiator-an-option) puts an aluminium radiator above it. That solves the heat and uses up the 180 g.
- **The wooden shafts are 63.5 mm across.** They need their own foot column and camera collar, which are not drawn.
- **A 2 × 0.125 in aluminium tube looks like the obvious heavy-duty choice, but the cells do not fit.** Its bore is 44.5 mm.

**Accents that do earn their place**

| Accent | Weight | Why |
|---|---:|---|
| Walnut or ash sleeve over the grip, 58 mm outside, 115 mm long | 42 g | Warm to hold, hides the wrap, costs a few dollars of offcut |
| Delrin foot lid in place of the printed one | 94 g | Slides quietly as the legs lock; tougher than ASA |
| Titanium screws on the outside | saves about 10 g | Looks only |

---

## 4. Crown materials

<!-- table: shells -->
| Crown shroud | Shroud, g | Staff, kg | CG, m | Push to topple | Air in the head | Projector cradle | $ | Verdict |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | --- |
| ASA, printed | 278 | 6.72 | 0.55 | 10.0 N | 6 K | 25 K | 7 | **Chosen.** Light, one print, no supports, easy to change |
| ASA, printed, with a 30 mm fan inside | 278 | 6.72 | 0.55 | 10.0 N | 7 K | 15 K | 25 | **First remedy** if the projector runs hot. The fan fits behind the mirror |
| PA12-CF, printed | 276 | 6.72 | 0.55 | 10.0 N | 6 K | 25 K | 48 | Tougher and matt black; dearer, no cooler |
| 6061 tube, 5.5 × 0.125 in, with a bonded roof | 702 | 7.14 | 0.61 | 10.6 N | 7 K | 10 K | 160 | Second remedy: coolest and silent, 420 g more at the top |
| Carbon tube, 5.5 in class | 403 | 6.85 | 0.57 | 10.1 N | 6 K | 24 K | 300 | Heavier than the hollow-filled print, and forty times the price |
<!-- end -->

The first design assumed a printed head could not work and asked for finned aluminium. The estimate now says otherwise. The shroud is large and thin, so even plastic passes heat easily. What holds the heat in is the still air between the projector and the shroud.

The projector's manual gives 0–35 °C as its *operating environment*, which is the air around it. On that reading, a printed head works in a room up to about 28 °C. If Ultimems says the limit applies to the module's case, it does not, and one of the two remedies is needed. **Ask them, and tape a thermocouple to the module in Phase 0.**

---

## 5. Parts list

ᵉ marks an estimate. ᶜ marks a price converted from another currency. Unmarked prices were on a US-dollar listing, and unmarked weights come from the maker or from the CAD model. Quantities with slashes are Light / Balanced / Heavy.

### Projector and filter

<!-- table: parts: Projector and filter -->
| Item | Part number | Source | Qty | $ each | g each | Size, mm | W |
| --- | --- | --- | ---: | ---: | ---: | --- | ---: |
| Laser projector module with HDMI board, 720p, 34 lm | HD309D1-H1 (Akizuki 130398) | [Akizuki Denshi](https://akizukidenshi.com/catalog/g/g130398/) | 1 | 223.44 ᶜ | 47 ᵉ | 52.0 x 38.4 x 15.2 (module) | 5.5 |
| Absorptive filter, OD 0.5, 25 mm | 48-089 | [Edmund Optics](https://www.edmundoptics.com/p/05-od-25mm-dia-absorptive-nd-filter/8290/) | 1 | 51.50 | 3.7 | dia 25 x 3 | — |
| Projector cradle | cad/scad/projector_cradle.scad | CNC service | 1 | 130.00 ᵉ | 54.8 | 38.9 x 53.2 x 54 | — |
| Projector clamp bar | cad/scad/module_clamp.scad | print at home | 2 | 0.25 ᵉ | 0.9 | 45.6 x 7 x 3 | — |
| Filter holder, OD 0.5 | cad/scad/filter_holder.scad | print at home | 1 | 0.32 ᵉ | 12.3 | 29.6 x 16.4 x 43.7 | — |
<!-- end -->

### Mirror, window and crown

<!-- table: parts: Mirror, window and crown -->
| Item | Part number | Source | Qty | $ each | g each | Size, mm | W |
| --- | --- | --- | ---: | ---: | ---: | --- | ---: |
| First-surface mirror, enhanced aluminium, 4-6 waves | 48-452 | [Edmund Optics](https://www.edmundoptics.com/p/75-x-75mm-enhanced-aluminum-4-6lambda-mirror/8698/) | 1 | 60.00 ᵉ | 42.4 | 75 x 75 x 3 | — |
| Anti-reflection glass, cut to 95 x 186 | UltraVue UV70, 2.0 mm, 8 x 10 in | [Frame Destination](https://www.framedestination.com/prod/sh/ultravue-uv70-picture-frame-glass.html) | 1 | 27.11 | 88.3 | 95 x 186 x 2 | — |
| Crown head shroud | cad/scad/crown_shell.scad | print at home | 1 | 7.24 ᵉ | 278.3 | 120.85 x 139.7 x 196 | — |
| Tilt mirror carrier | cad/scad/mirror_carrier.scad | print at home | 1 | 4.22 ᵉ | 24.1 | 33 x 88.4 x 78.1 | — |
<!-- end -->

### Pan and tilt

<!-- table: parts: Pan and tilt -->
| Item | Part number | Source | Qty | $ each | g each | Size, mm | W |
| --- | --- | --- | ---: | ---: | ---: | --- | ---: |
| Gimbal motor with 14-bit encoder, hollow shaft | GM3506 + AS5048A | [iFlight](https://shop.iflight.com/ipower-motor-gm3506-brushless-gimbal-motor-w-as5048a-encoder-pro1155) | 1 | 41.90 | 72 | dia 40 x 25.8 | 1 |
| The same motor without an encoder | GM3506 | [iFlight EU](https://iflight-rc.eu/en/products/ipower-gm3506-gimbal-motor) | 1 | 31.50 ᶜ | 64 | dia 40 x 17.8 | 1 |
| 21-bit magnetic encoder module with its magnet | MT6835 module | [Fruugo sellers](https://www.fruugo.ca/mt6835-magnetic-encoder-module-21-bit-high-precision-pwmspi-interface-for-brushless-motor-replace-for-as5048-c/p-428862455) | 1 | 20.00 ᵉ | 3 ᵉ | about 14 x 14 | — |
| Field-oriented motor driver | B-G431B-ESC1 | [through Octopart](https://octopart.com/part/stmicroelectronics/B-G431B-ESC1) | 2 | 39.76 | 10 ᵉ | 41 x 30 | — |
| Thin bearing, 40 x 52 x 7 | 6808-2RS | [Zoro](https://www.zoro.com/tritan-radial-ball-bearing-ps-40mm-61808-2rs-61808-2rs-prx/i/G2098236/) | 1 | 10.95 | 29 | 40 x 52 x 7 | — |
| Thin bearing, 45 x 58 x 7 | 6809-2RS | [Zoro](https://www.zoro.com/tritan-radial-ball-bearing-ps-45mm-61809-2rs-61809-2rs-prx/i/G2727649) | 1 | 12.95 | 38 | 45 x 58 x 7 | — |
| Miniature bearing, 8 x 16 x 5 | 688-2RS | [Acorn](https://acorn-ind.co.uk/p/688-2rs-neutral) | 1 | 1.58 | 4 ᵉ | 8 x 16 x 5 | — |
| Flat-flex spiral for video, power and signals | 20-pin 0.5 mm FFC and end boards | [Waveshare](https://www.waveshare.com/product/accessories/adapters-cables-antennas/ffc/ffc-20pin-0.5pitch-0.5m-opposite-side-contact.htm) | 1 | 25.00 ᵉ | 20 ᵉ | 22 wide | — |
| Head base | cad/scad/head_base.scad | CNC service | 1 | 120.00 ᵉ | 169.2 | 117.07 x 132.15 x 10 | — |
| Pan spindle | cad/scad/spindle.scad | CNC service | 1 | 110.00 ᵉ | 112.8 | 48 x 48 x 66 | — |
| Bearing cap | cad/scad/bearing_cap.scad | print at home | 1 | 0.25 ᵉ | 3.4 | 66 x 66 x 3 | — |
| Pan housing | cad/scad/pan_housing.scad | print at home | 1 | 3.24 ᵉ | 124.7 | 76 x 76 x 100 | — |
| Yoke arm, motor side | cad/scad/yoke_motor_arm.scad | print at home | 1 | 2.57 ᵉ | 14.7 | 31.2 x 119.6 x 18.6 | — |
| Yoke arm, bearing and encoder side | cad/scad/yoke_bearing_arm.scad | print at home | 1 | 3.68 ᵉ | 21 | 34 x 121 x 18.5 | — |
| Trunnion pin | cad/scad/trunnion_pin.scad | CNC service | 1 | 35.00 ᵉ | 1.8 | 12 x 12 x 12.2 | — |
<!-- end -->

### Cameras and sensors

<!-- table: parts: Cameras and sensors -->
| Item | Part number | Source | Qty | $ each | g each | Size, mm | W |
| --- | --- | --- | ---: | ---: | ---: | --- | ---: |
| Four synchronised global-shutter cameras and their hub board | Arducam B0267 | [RobotShop](https://robotshop.com/en/arducam-1mp4-quadrascopic-monochrome-camera-bundle-kit.html) | 1 | 296.44 | 60 ᵉ | 65 x 55 hub, 25 x 24 cameras | 1.6 |
| Fisheye M12 lens, about 159 x 100 degrees on this sensor | CIL216 | [Commonlands](https://commonlands.com/products/195degree-fisheye-m12-lens-cil216) | 4 | 59.00 | 7.6 ᵉ | M12 | — |
| USB global-shutter camera beside the projector | OV9281-1MP-USB-Camera-A | [Waveshare](https://www.waveshare.com/product/modules/cameras-audio-video/usb-cameras/ov9281-1mp-usb-camera-a.htm) | 1 | 25.99 | 8 ᵉ | 25 x 25 | 0.5 |
| Infrared floods, 850 nm, four with a driver | SFH 4715AS | [through Octopart](https://octopart.com/part/osram/SFH%204715AS) | 1 | 25.00 ᵉ | 12 ᵉ | 3.9 x 3.9 each | 2 |
| Time-of-flight distance sensor, 8 x 8 zones | 3417 (VL53L5CX) | [Pololu](https://www.pololu.com/product/3417) | 8 | 22.95 | 0.5 | 13 x 18 | 0.31 |
| Six-axis motion sensor | ADA4502 (ISM330DHCX) | [Pimoroni](https://shop.pimoroni.com/products/adafruit-ism330dhcx-6-dof-imu-accelerometer-and-gyroscope-stemma-qt-qwiic) | 1 | 21.12 ᶜ | 1.7 ᵉ | 26 x 18 | — |
| 360° camera ring and lens mount | cad/scad/camera_ring.scad | print at home | 1 | 3.95 ᵉ | 151.8 | 76 x 76 x 132 | — |
| Camera core | cad/scad/camera_core.scad | print at home | 1 | 1.84 ᵉ | 10.5 | 53.39 x 53.39 x 32 | — |
| Beam camera bracket | cad/scad/camera_bracket.scad | print at home | 1 | 1.12 ᵉ | 6.4 | 49.1 x 25.6 x 27.7 | — |
<!-- end -->

### Compute

<!-- table: parts: Compute -->
| Item | Part number | Source | Qty | $ each | g each | Size, mm | W |
| --- | --- | --- | ---: | ---: | ---: | --- | ---: |
| Compute module, 8 GB, no storage | CM5008000 | [PiShop.us](https://www.pishop.us/product/raspberry-pi-compute-module-5-8gb-ram-lite-cm5008000/) | 1 | 165.00 | 12 ᵉ | 55 x 40 x 4.7 | 7 |
| Narrow carrier board | Waveshare CM5-NANO-B | [RobotShop](https://www.robotshop.com/products/waveshare-nano-base-board-b-raspberry-pi-compute-module-5) | 1 | 20.86 | 20 ᵉ | 55 x 41 | — |
| High-endurance memory card, 64 GB | any A2 card | any | 1 | 12.00 ᵉ | 1 ᵉ | 15 x 11 | — |
| Neural accelerator, 26 TOPS | Hailo-8 M.2 | [Waveshare](https://www.waveshare.com/hailo-8.htm) | 1 | 179.99 | 10 ᵉ | 22 x 42 | 3 |
| PCIe ribbon to M.2 adapter | Pi5 Connector Adapter (C) | [Waveshare](https://www.waveshare.com/product/raspberry-pi/pi5-connector-adapter-c.htm) | 1 | 9.99 | 10 ᵉ | 86 x 35.5 | — |
| Step-down regulator, 5 V, 5.5 A | 4091 (D36V50F5) | [Pololu](https://www.pololu.com/product/4091) | 2 | 34.95 | 7 | 25.4 x 25.4 | — |
| Quiet 30 mm fan, 2.5 CFM, 10 dBA | Sunon MF30100V3-1000U-A99 | [OnlineComponents](https://www.onlinecomponents.com/en/sunon/mf30100v31000ua99-50432413.html) | 1 | 18.00 ᵉ | 8 ᵉ | 30 x 30 x 10 | 0.3 |
| Thermal pads and grease | 1 mm pad, 6 W/mK | any | 1 | 8.00 ᵉ | 5 ᵉ | — | — |
| Compute sled | cad/scad/compute_sled.scad | print at home | 1 | 7.97 ᵉ | 45.5 | 46.4 x 46.4 x 200 | — |
| Heat shoe | cad/scad/heat_shoe.scad | CNC service | 1 | 60.00 ᵉ | 59.7 | 12.55 x 41.64 x 60 | — |
<!-- end -->

### Battery and charging

<!-- table: parts: Battery and charging -->
| Item | Part number | Source | Qty | $ each | g each | Size, mm | W |
| --- | --- | --- | ---: | ---: | ---: | --- | ---: |
| 21700 lithium-ion cell, 5 Ah | Molicel INR21700-P50B | [18650 Battery Store](https://www.18650batterystore.com/products/molicel-21700-p50b-5000mah-50a-battery) | 4 / 8 / 16 | 10.00 | 71 | dia 21.55 x 70.15 | — |
| Battery sled, four cells | cad/scad/battery_sled.scad | print at home | 1 / 2 / 4 | 10.09 ᵉ | 57.6 | 152 x 46.4 x 30.4 | — |
| 4S protection board with balancing, 30 A | BAT-C-18650-S4 | [Abra Electronics](https://abra-electronics.com/batteries-holders/battery-chargers-testers/bat-c-18650-s4.html) | 1 | 8.87 | 17 ᵉ | about 65 x 50 x 4 | — |
| Fuse, nickel links, sleeves, fishpaper, tie rod | per sled | any | 1 / 2 / 4 | 10.00 ᵉ | 25 ᵉ | — | — |
| Four-pin locking connector, pair | GX16-4 | [Olimex](https://olimex.com/Products/Components/Connectors/CONNECTOR-GX16-4) | 1 | 1.04 ᶜ | 15 ᵉ | dia 16 | — |
| Charger, 16.8 V, 2 A (stays off the staff) | Mascot 2544 | [RS](https://uk.rs-online.com/web/p/battery-chargers/2861727) | 1 | 51.73 ᶜ | 0 | — | — |
| Service and charging cap | cad/scad/service_endcap.scad | print at home | 1 | 0.72 ᵉ | 27.6 | 64 x 64 x 26 | — |
<!-- end -->

### Laser safety

<!-- table: parts: Laser safety -->
| Item | Part number | Source | Qty | $ each | g each | Size, mm | W |
| --- | --- | --- | ---: | ---: | ---: | --- | ---: |
| Separate safety controller | NUCLEO-G431KB | [Future Electronics](https://futureelectronics.com/p/development-tools--development-tool-hardware/nucleo-g431kb-stmicroelectronics-5152935) | 1 | 12.60 | 10 ᵉ | 50 x 18 | 0.3 |
| Safety relay with force-guided contacts, 5 V coil | Panasonic SF2D-DC5V | [RS](https://uk.rs-online.com/web/p/force-guided-relays/5284023) | 1 | 33.46 ᶜ | 37 | 53.3 x 25 x 16 | 0.5 |
| Emergency stop, two normally-closed contacts, 16 mm hole | E1E19-F620RA-F41 | [DigiKey](https://www.digikey.co.uk/en/products/detail/mean-well-usa-inc/E1E19-F620RA-F41/22534783) | 1 | 12.74 ᶜ | 20 ᵉ | 16 mm panel | — |
| Arming key switch, 16 mm hole | any 16 mm keylock, spring return | any | 1 | 10.00 ᵉ | 20 ᵉ | 16 mm panel | — |
| Scan photodiodes, cover and filter sensors, thermistors | 2 x BPW34 class, 2 x Hall switch | any | 1 | 12.00 ᵉ | 5 ᵉ | — | — |
| Safety switch sled | cad/scad/safety_sled.scad | print at home | 1 | 5.06 ᵉ | 28.9 | 46.4 x 46.4 x 130 | — |
| Switch saddle | cad/scad/switch_saddle.scad | print at home | 2 | 0.25 ᵉ | 0.6 | 24 x 24 x 4.21 | — |
<!-- end -->

### Shaft

<!-- table: parts: Shaft -->
| Item | Part number | Source | Qty | $ each | g each | Size, mm | W |
| --- | --- | --- | ---: | ---: | ---: | --- | ---: |
| 6061-T6 tube, 2 x 0.065 in, cut to 1318 | 4604 | [Speedy Metals](https://speedymetals.com/p-4604-2-od-x-065-wall-tube-6061-t6-aluminum.aspx) | 0 / 1 / 1 | 29.86 | 904.1 | dia 50.8 x 1318 | — |
| 6061-T6 tube, 2 x 0.049 in, cut to 1318 | 4603 | [Speedy Metals](https://speedymetals.com/p-4603-2-od-x-049-wall-tube-6061-t6-aluminum.aspx) | 1 / 0 / 0 | 105.60 | 687 | dia 50.8 x 1318 | — |
| Grip wrap, cork or leather, 115 mm of shaft | handlebar tape | any | 1 | 12.00 ᵉ | 30 ᵉ | — | — |
| Wiring, connectors, heat-shrink | — | any | 1 | 45.00 ᵉ | 150 ᵉ | — | — |
| Screws, inserts, rivet nuts, pins | see docs/DRAWINGS.md | any | 1 | 15.00 ᵉ | 60 ᵉ | — | — |
<!-- end -->

### Foot

<!-- table: parts: Foot -->
| Item | Part number | Source | Qty | $ each | g each | Size, mm | W |
| --- | --- | --- | ---: | ---: | ---: | --- | ---: |
| Foot hub | cad/scad/foot_hub.scad | print at home | 1 | 8.00 ᵉ | 307.6 | 164 x 164 x 76 | — |
| Foot lid | cad/scad/foot_lid.scad | print at home | 1 / 1 / 0 | 1.85 ᵉ | 71.2 | 163.72 x 164 x 4 | — |
| Foot lid, 6061 plate | cad/scad/foot_lid.scad | [laser cutting service](https://www.sendcutsend.com/materials) | 0 / 0 / 1 | 35.00 ᵉ | 179.8 | dia 164 x 4 | — |
| Folding leg | cad/scad/foot_leg.scad | laser cutting service | 0 / 5 / 5 | 11.00 ᵉ | 252.5 | 222 x 42 x 8 | — |
| Folding leg, 8 mm 6061 | cad/scad/foot_leg.scad | [laser cutting service](https://www.sendcutsend.com/materials) | 5 / 0 / 0 | 12.00 ᵉ | 86.8 | 222 x 42 x 8 | — |
| Ballast ring | cad/scad/ballast_ring.scad | laser cutting service | 0 / 2 / 3 | 30.00 ᵉ | 619.9 | 118 x 118 x 9.52 | — |
| Five M6 pivot pins and nuts | M6 x 40 | any | 1 | 6.00 ᵉ | 45 ᵉ | — | — |
| Five screw-in rubber feet | M5 stud, 6 mm high | any | 1 | 5.00 ᵉ | 15 ᵉ | — | — |
<!-- end -->

**Check before ordering**

| Part | What to check |
|---|---|
| Arducam camera kit, $296 | Whether it runs on a Pi 5 or CM5. An [Arducam forum thread](https://forum.arducam.com/t/camarray-hat-wont-connect-to-raspberry-pi-5/8281) reports trouble. This is the largest open risk in the list |
| Edmund mirror | That stock number 48-452 is the 75 × 75 × 3 mm mirror; it came from a badly laid-out price list |
| GM3506 motors | Measure the bolt pattern on the real motors before cutting any metal |
| CM5-NANO-B carrier | That it has a memory-card slot, since the module has no storage |
| HD309 | Buy a spare. Nothing else on sale fits the head |

---

## 6. Considered and left out

<!-- table: alternatives -->
| Subsystem | Considered | $ | g | Why not |
| --- | --- | ---: | ---: | --- |
| Projector and filter | [The same module with a USB-C board](https://akizukidenshi.com/goodsaffix/HD309D1-C1_Rev1_0_20240104_English_preliminary-version_O.pdf) | 323 | — | JPY 51,700. Costs $100 more and USB-C video is harder to take round the pan axis |
| Projector and filter | [Ultimems HD506, 45 lm](https://www.computextaipei.com.tw/en/product/CBA4659B8C39B7F7FAEDB3DE76B475B75A1B30AE848C000B/info.html) | — | — | No retail listing found. The filter would have to be darker, so nothing is gained |
| Projector and filter | [Nebra AnyBeam pocket projector, 30 lm](https://www.pishop.ca/product/nebra-anybeam-mems-laser-pocket-cinema-projector/) | 270 | — | A finished product to be taken apart; no documented off pin |
| Projector and filter | [1/2 in absorptive filter, OD 0.5](https://www.3doptix.com/catalog/optics/filter/thorlabs/NE505B-B) | 20 | — | Too small: the raster is 13 mm wide where the filter sits, before any tolerance |
| Mirror, window and crown | [Larger mirror](https://www.edmundoptics.com/p/1016-x-1016mm-enhanced-aluminum-4-6lambda-mirror/46408/) | 64 | 78 | Used on the bench rig. In the staff it would need a 190 mm head or a cut |
| Mirror, window and crown | [Polarising plate beam-splitter](https://www.edmundoptics.com/p/25mm-square-broadband-polarizing-plate-beamsplitter/8791/) | 201 | — | For a truly co-linear camera. Costs light, ghosts and path length; kept as a later experiment |
| Mirror, window and crown | Wire-grid polarising beam-splitter | 222 | — | Wider acceptance angle than the plate, same other drawbacks. Price from a data sheet; no shop page opened |
| Pan and tilt | [Smart servo](https://robotis.us/dynamixel-xl330-m288-t) | 27 | 18 | Light and simple, but its gears are audible and its 12-bit encoder moves the picture 9 mm a step at 3 m |
| Pan and tilt | [0.9 degree stepper](https://oyostepper.com/goods-11-Round-Nema-14-Stepper-Motor-Bipolar-09-deg-5Ncm-708ozin-05A-85V-%CE%A636x12mm-4-Wires.html) | 19 | 50 | Holds without an encoder, but hums and draws current all the time |
| Pan and tilt | [20 kpps galvanometer pair](https://www.alibaba.com/product-introduction/Factory-Wholesale-Dc-Analog-Signal-20kpps_1600880197134.html) | 100 | — | $74-123 a set. Swings about +/-20 degrees with a 10 mm mirror; this mirror is 75 mm |
| Cameras and sensors | [Waveshare 160 degree camera](https://www.waveshare.com/product/raspberry-pi/cameras/ov9281-160-camera.htm) | 30 | — | 160 degrees is the diagonal. The short side is too narrow for four cameras to overlap |
| Cameras and sensors | [Arducam USB camera](https://robotshop.com/products/arducam-120fps-global-shutter-usb-camera-board-1mp-ov9281-uvc-m12-lens) | 60 | — | Too large to sit beside the projector |
| Cameras and sensors | [Consumer 360 degree camera](https://www.insta360.com/specs/x5) | 550 | 200 | Rolling shutter smears a scanned picture, and stitching delay comes out of the safety budget |
| Cameras and sensors | [Consumer 360 degree camera](https://verdict-reviews.pages.dev/compare/insta360-x5--vs--ricoh-theta-x/) | 597 | 170 | Same two problems |
| Compute | [Jetson Orin Nano Super developer kit](https://www.sparkfun.com/nvidia-jetson-orin-nano-developer-kit.html) | 249 | 174 | Twice the width of the bore, two to three times the power. Out of stock at this price; $399 elsewhere |
| Compute | [The same CM5 on a smaller two-camera carrier](https://arkelectron.com/product/ark-just-a-pi/) | 335 | 19.5 | $335-475 by bundle. Two camera ports instead of one; the first upgrade if USB for the beam camera proves slow |
| Compute | [Pi 5 with AI HAT+](https://www.raspberrypi.com/products/ai-hat/) | 245 | — | About $175 plus $70. Right for the bench; 56 mm is too wide for the shaft |
| Shaft | [Carbon tube, 1.875 in bore, 72 in](https://dragonplate.com/carbon-fiber-roll-wrapped-twill-tube-1875-id-x-72-gloss-finish) | 263 | 508 | 1.554 lb for 72 in. Cannot carry the compute heat away |
| Shaft | [Carbon tube, 50 x 47](https://www.easycomposites.co.uk/50mm-roll-wrapped-carbon-fibre-tube-metric) | 70 | 480 | GBP 53.90 before tax, 364 g/m; the page does not say whether that is for 1 m or 2 m. Bore 0.5 mm under this design's |
| Shaft | [Titanium tube, grade 2, 2 x 0.035 in](https://www.onlinemetals.com/en/buy/titanium/2-od-x-0-035-wall-x-1-93-id-titanium-round-tube-grade-2-seamless/pid/26378) | 331 | 824 | Price for 48 in; the staff needs 52. No lighter than thin aluminium, conducts ten times less |
| Shaft | [6061 tube, 2 x 0.125 in](https://speedymetals.com/p-4605-2-od-x-0125-wall-tube-6061-t6-aluminum.aspx) | 55 | 1690 | 44.5 mm bore: the cells and boards do not fit |
<!-- end -->

---

## 7. Cost

<!-- table: costs -->
| Subsystem | Light, $ | g | Balanced, $ | g | Heavy, $ | g |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| Projector and filter | 406 | 120 | 406 | 120 | 406 | 120 |
| Mirror, window and crown | 99 | 433 | 99 | 433 | 99 | 433 |
| Pan and tilt | 498 | 698 | 498 | 698 | 498 | 698 |
| Cameras and sensors | 795 | 285 | 795 | 285 | 795 | 285 |
| Compute | 552 | 185 | 552 | 185 | 552 | 185 |
| Battery and charging | 122 | 426 | 183 | 793 | 303 | 1,526 |
| Laser safety | 86 | 122 | 86 | 122 | 86 | 122 |
| Shaft | 178 | 927 | 102 | 1,144 | 102 | 1,144 |
| Foot | 81 | 873 | 136 | 2,941 | 199 | 3,670 |
| **Total** | **2,816** | **4,068** | **2,856** | **6,720** | **3,039** | **8,182** |
<!-- end -->

This covers one staff with no spares, shipping, tax or tools. Allow another 20%. [ARCHITECTURE.md](ARCHITECTURE.md#8-build-plan-and-bom) splits it into what the bench rig needs first and what comes later.

The largest single saving is the machined parts, about $460 as a one-off service order. Three of them (head base, spindle and tilt pin) can be printed in PA12-CF for early tests. The projector cradle can too, but only for short runs, because it carries the projector's heat.

---

## 8. How the numbers were made

**Prices.** Each link was seen on 26 December 2026, either by opening the page or in a search listing. Edmund Optics, Arducam and Insta360 refused automated visits, Waveshare timed out, and iFlight EU, 18650 Battery Store and Commonlands turned visits away after a few. Prices for those come from the search listing and could be out of date. Foreign prices were converted at ¥160, £0.77 and €0.92 to the dollar.

**Weights.** Printed parts are counted as a 1.8 mm solid skin around a part-filled core, using maker densities for [PA12-CF](https://shop.polymaker.com/products/fiberon-pa12-cf10) (1.06 g/cm³) and ASA (1.07 g/cm³). Weigh the first print and correct the infill. Wiring, at 150 g, is the loosest guess.

**Balance.** Heights come from the CAD assembly. "Tips at" uses the shortest distance from the centre to the line between two feet, 227 mm on a 280 mm foot circle. The push is slow and steady at 1.5 m; a sudden bump needs less.

**Heat.** The compute bay makes 12.8 W, including 10% lost in the regulators. [`sim/thermal.py`](../sim/thermal.py) spreads it from the shoe round and along the tube wall, through a film of grease, and sheds it by natural convection and radiation from a black anodised surface. The head model has two bodies, the metal around the projector and the air in the head, with 7 W going in.

**Material properties** are ordinary handbook figures, not a maker's data for that tube. Carbon tube varies most: 5 W/mK along the tube suits ordinary fibre, while special pitch fibre [can conduct as well as aluminium](https://www.physics.purdue.edu/jung/tc-data/index.html) at many times the price.

**Runtime** uses 85% of the cells' 18 Wh and 90% conversion, at a steady 25.2 W. The load has risen since the first estimate of 22.1 W. The eight distance sensors draw [216 to 313 mW each](https://community.st.com/t5/imaging-sensors/vl53l5cx-power-consumption/m-p/613585) in continuous mode, and the [safety relay's coil](https://www.datasheets.com/panasonic/sf2d-dc5v) takes half a watt.

---

## 9. The finned radiator, an option

A finned aluminium section under the camera ring takes over from the shaft wall as the computer's heat sink. The computer moves up inside it, the grip moves down below it, and the tube underneath can be carbon. [THERMAL_RADIATOR.md](THERMAL_RADIATOR.md) has the study, and [DRAWINGS.md](DRAWINGS.md#g-finned-radiator-an-option) the parts. Nothing above this section includes it. The alternative, [heat pipes inside a slotted carbon shaft](THERMAL_SPINE.md), runs 3 °C cooler, and is heavier and dearer still.

<!-- table: radiator -->
| Build | Shaft | Shaft, g | Staff, kg | CG, m | Push to topple, N | Grip above CG, m | Wrist torque, N·m | Hottest metal, K above room | Parts, $ |
| --- | --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| **Lightweight Handheld** | as it is | 689 | 4.07 | 0.83 | 6.0 | 0.38 | 8 | 30 | 2,816 |
|  | collar, carbon below | 917 | 4.31 | 0.87 | 6.4 | 0.08 | 2 | 21 | 3,359 |
|  | collar, aluminium below | 1,066 | 4.46 | 0.86 | 6.6 | 0.09 | 2 | 18 | 3,202 |
| **Balanced Everyday** | as it is | 907 | 6.72 | 0.55 | 10.0 | 0.66 | 22 | 27 | 2,856 |
|  | collar, carbon below | 917 | 6.74 | 0.58 | 10.0 | 0.37 | 12 | 21 | 3,474 |
|  | collar, aluminium below | 1,244 | 7.07 | 0.58 | 10.5 | 0.37 | 13 | 18 | 3,241 |
| **Heavy-Duty Long-Runtime** | as it is | 907 | 8.18 | 0.50 | 12.1 | 0.71 | 28 | 27 | 3,039 |
|  | collar, carbon below | 917 | 8.21 | 0.53 | 12.2 | 0.43 | 17 | 21 | 3,658 |
|  | collar, aluminium below | 1,244 | 8.53 | 0.53 | 12.6 | 0.42 | 18 | 18 | 3,424 |
<!-- end -->

The last temperature column is for 13 W, the same heat in every row.

- **It saves no weight.** The collar uses up everything the carbon gives back. The Light build gains 240 g.
- **It is much easier to hold at an angle.** The grip drops from 1.21 to 0.95 m, closer to the balance point. The Light build then nearly balances in the hand.
- **It runs cooler**, and the part you hold is at room temperature.
- **In the Balanced build, aluminium below is $233 cheaper than carbon**, 3 K cooler and 327 g heavier, and it warms the grip a little.

What it adds to the parts list:

<!-- table: option -->
| Item | Source | $ | g | Size, mm | Notes |
| --- | --- | ---: | ---: | --- | --- |
| Finned radiator collar | CNC service | 360.00 ᵉ | 503.6 | dia 76 x 281 | Turned, sixteen slots on a rotary axis, blasted and anodised, one off. Get quotes: 250 to 550 |
| Lower shaft, carbon, cut to 1075 | [DragonPlate](https://dragonplate.com/carbon-fiber-roll-wrapped-twill-tube-1875-id-x-72-gloss-finish) | 263.26 | 413 | dia 50.8 x 1075 | Price for 72 in |
| Toughened epoxy for both ends of the lower shaft | any | 25.00 ᵉ | 10 | — | Replaces three rivet nuts and their screws at the foot |
| Instead of the Balanced Everyday shaft, 6061-T6, 2 × 0.065 in |  | −29.86 | −907 |  |  |
| Instead of the Lightweight Handheld shaft, 6061-T6, 2 × 0.049 in |  | −105.60 | −689 |  |  |
<!-- end -->

The collar's price is an estimate for a single piece. Ask three shops, and send them the drawing: an unusual setup can double it.
