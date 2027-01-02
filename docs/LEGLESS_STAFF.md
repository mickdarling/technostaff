# The staff without legs, and its dock at home

> **G1 v0.9-D · Dock and ferrule study**
> [Current G1 v1.3 drawing and version guide](THREE_FIN.md) · Measurements and conclusions below apply to the configuration shown here.

> "We will not have the legs at all unless for home storage and a charging stand." (Mick, 2026-12-26)

So the legs are gone. The shaft now ends in a plain machined ferrule with a rubber tip, and a separate weighted dock holds the staff up at home and charges it. This page gives the parts and the new weights. It also answers two further questions: could the staff balance itself, and would a heavy flywheel at the top steady it?

Weights come from the [parts list](bom.csv), and everything else from [`sim/balance.py`](../sim/balance.py):

```
python3 -m sim balance --tables    # about 2 s; the figure, balance.json and tables 3 to 6
python3 -m cad.weights --write     # the weight and parts tables
```

Contents: [1 Summary](#1-summary) · [2 Ferrule and dock](#2-the-ferrule-and-the-dock) · [3 In the hand](#3-in-the-hand) · [4 Balancing itself](#4-could-it-balance-itself) · [5 A flywheel](#5-a-flywheel-on-the-diverter) · [6 Build and test](#6-build-and-test) · [7 Limits](#7-what-is-assumed)

> **Status:** calculated and drawn, not built.

---

## 1. Summary

![Three silhouettes, the weight of a balancer, and how the parked staff rings](figures/legless_staff.svg)

*G1 v0.9-D · Dock geometry*

- **It is much better to carry.** 4.0 kg instead of 6.9 kg, balanced 0.26 m below the hand instead of 0.64 m. Holding it at a 30° lean takes 5 N·m instead of 22.
- **It cannot stand by itself, so it needs a hand or the dock.** In the dock it tips at 22° and takes a push of 11 N at shoulder height, about the same as on its legs.
- **Dropping the legs does not make balancing easier.** The torque that pulls it over is the same as before, 3.3 N·m at a 5° lean. The legs and ballast sat on the floor, where they hardly counted.
- **The version to order is heavier, and heavier at the top.** With the [thermal spine](THERMAL_SPINE.md) and the [open crown](OPEN_CROWN.md) it weighs 4.6 kg. In the same dock it tips at 20° instead of 22°, and takes the same push of 11 N. It falls just as fast, so the lean cut-off and the fall detection hold for both.
- **It should not try to balance itself.** Catching a 5° lean and a small knock takes about 10 kg of gyroscopes in a 4.0 kg staff. If the power fails they stop helping at once, and the staff falls in 1.3 s.
- **A flywheel on the diverter does not steady it.** A 100 to 300 g rim takes away less than 0.002% of the sway. The same 200 g on a soft spring cuts the parked staff's ringing to 15%.

---

## 2. The ferrule and the dock

![The staff in its dock, the dock, and the ferrule from below](../cad/renders/legless.png)

*G1 v1.0 · In its dock. The dock and the ferrule are those of v0.9-D, the head and the tube are newer*

**The ferrule** is one turned piece, flush with the shaft, held by three flush screws. A rubber ring takes the wear, like the tip of a walking stick. The charging contacts sit inside that ring, 6 mm clear of the floor. Undo the three screws and the battery slides out.

**The dock** is a steel disc 280 mm across and 16 mm thick, with a plain black sleeve. The staff drops 110 mm into it. Two rubber cords in the sleeve take up the play. There is nothing to line up: the contacts are rings, so any way round will do.

Drawings: [ferrule](../cad/drawings/ferrule.svg) · [dock base](../cad/drawings/dock_base.svg) · [dock socket](../cad/drawings/dock_socket.svg). How to make them is in [DRAWINGS.md](DRAWINGS.md#h-ferrule-and-dock).

**The ferrule's parts:**

<!-- table: ferrule -->
| Item | Source | $ | g | Size, mm | Notes |
| --- | --- | ---: | ---: | --- | --- |
| Ferrule | Machine shop, by quote | 70.00 ᵉ | 80.5 | dia 50.8 x 36 | Turned from bar, one off. Replaces the hub, the legs and the service cap |
| Rubber tip | [Zoro](https://www.zoro.com/search?q=neoprene+sheet+60a+1%2F4+6x6) | 12.00 ᵉ | 8.6 | 48 x 28 x 6 | Wears instead of the metal; replace it like a cane tip |
| Charging contacts with a switch, 25 mm board | [PCBWay](https://www.pcbway.com/) | 120.00 ᵉ | 6 | dia 25 x 1.6 | Concentric hard-gold rings, dead until the dock is recognised. Replaces the plug and socket. Price for five |
| **Total** |  | **202.00** | **95** |  |  |
<!-- end -->

**The dock's parts:**

<!-- table: dock -->
| Item | Source | $ | g | Size, mm | Notes |
| --- | --- | ---: | ---: | --- | --- |
| Base | OSH Cut | 95.00 ᵉ | 7575.1 | dia 280 x 15.9 | 5/8 in mild steel, powder coated |
| Socket | Machine shop, by quote | 110.00 ᵉ | 460 | dia 104 x 110 | Turned from bar, anodised. A solid PA12-CF print does the same for about $30 |
| Control board, spring contacts, presence switch and box | several | 77.80 ᵉ | 47.5 | dia 25 | Takes the lead of the charger already on the list |
| Rubber ring, 5 mm | Amazon | 14.00 ᵉ | 77 | 272 x 240 x 5 | Keeps it from sliding and lets the cable out |
| Four M5 x 20 screws, two rubber cords, cable gland | several | 18.58 ᵉ | 27.2 | — |  |
| **Total** |  | **315.38** | **8,187** |  |  |
<!-- end -->

ᵉ estimate. The charger already on the parts list plugs into the dock.

### Charging

**Spring pins, not a coil.** The charger gives 16.8 V at 2 A, or 34 W. Sprung contacts are sold [rated at 5 A](https://www.farnell.com/datasheets/4313164.pdf). A charging coil would sit in an aluminium ferrule that soaks up its field, and by our estimate would lose about a quarter of the power as heat next to the battery.

**No magnets either.** The staff's own 40 N of weight presses the contacts together, and a magnet at floor level collects steel dust.

**The contacts must be dead on the floor.** They are bare metal at the bottom of a walking stick, so:

- An ideal diode on the contact board lets current in and never out. No battery voltage reaches the rings, key on or off. The dock's own pins stay dead until they have read the staff's identity on the third contact.
- **It charges with the key on or off.** With the key on, the staff can also project from its dock, where it stands more safely than anywhere else. While somebody sets it down or lifts it, the laser waits. That takes a second and a half, or five on a floor so uneven that the dock leans. (Until 2026-12-31 this page said that the laser cannot run while the battery charges. The wiring never did that, and nothing needs it.)

**Stay nearby while it charges.** The cells sit in a closed tube beside the electronics, so the [old rule](ARCHITECTURE.md#56-power) still holds: never leave it charging unattended. Put one of the staff's thermistors on the cells, and let the dock stop above 45 °C.

### How steady is the dock?

The base weighs 7.6 kg. It is round, so it tips at the same angle in every direction, where the five legs were weaker between two feet.

- **A person leaning on it still wins.** Standing up to 30 N at shoulder height would take a 30 kg base. Keep the tether from the [risk list](ARCHITECTURE.md), and the 12° cut-off that stops the laser.
- **Gen 2 needs a larger base.** Even with its 600 Wh floor battery moved into the base, its staff weighs 9.7 kg and balances 1.29 m up. A dock of this size would let it tip at 12°, so it needs a wider one.

---

## 3. In the hand

<!-- table: legless -->
| Build | Staff, kg | CG, m | CG below the grip, m | Wrist torque at 30°, N·m | Swing inertia, kg·m² | With dock, kg | Tips past | Push at 1.5 m, N | Parts, $ |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| **Lightweight Handheld**, on legs | 4.28 | 0.84 | 0.37 | 8 | 2.2 | — | 15° | 6.3 | 4,028 |
| legless, with the dock | 3.46 | 1.04 | 0.17 | 3 | 1.1 | 11.6 | 23° | 10.4 | 4,147 + 315 |
| **Balanced Everyday**, on legs | 6.93 | 0.56 | 0.64 | 22 | 5.5 | — | 22° | 10.3 | 4,094 |
| legless, with the dock | 4.04 | 0.95 | 0.26 | 5 | 1.4 | 12.2 | 22° | 10.9 | 4,158 + 315 |
| **Heavy-Duty Long-Runtime**, on legs | 8.40 | 0.52 | 0.69 | 28 | 6.8 | — | 24° | 12.4 | 4,331 |
| legless, with the dock | 4.78 | 0.89 | 0.32 | 7 | 1.7 | 13.0 | 22° | 11.5 | 4,332 + 315 |
<!-- end -->

The three builds still differ in shaft, battery and runtime. Without ballast, the Heavy build weighs 4.8 kg, less than the Balanced one did on its legs. It becomes a staff to carry.

**The five-legged foot stays in the drawings** as an option for a place without the dock. One shaft takes either end. If you will never fit the legs, leave out the three lower rivet-nut holes.

**Everything else is as before:** head, cameras, computer, safety switch, height and runtime. The staff costs $64 more, because its contact board has to be made specially, and the dock $315.

---

## 4. Could it balance itself?

### 4.1 What pulls it over

An upright staff on a point falls faster the further it leans. The lean grows by a factor of 2.7 every 0.36 s.

| Lean | Torque pulling it over, N·m | Push at the grip that holds it, N | Spin a wheel must take up, N·m·s | The same with a 10 N knock, N·m·s |
|---|---|---|---|---|
| 1° | 0.7 | 0.5 | 0.3 | 2.4 |
| 2° | 1.3 | 1.1 | 0.7 | 2.7 |
| 3° | 2.0 | 1.6 | 1.0 | 3.1 |
| 5° | 3.3 | 2.7 | 1.7 | 3.7 |
| 8° | 5.2 | 4.4 | 2.6 | 4.7 |

The old 6.9 kg staff needs 3.3 N·m at 5° too. **A fingertip can hold it:** 2.7 N at the grip is a quarter of a kilogram.

**The torque is not the problem. Storing it is.** A wheel inside the staff can push only while it has room to speed up or tip further. After that it is full, and the staff falls. The last two columns are what it must hold. The knock is 10 N at shoulder height for a tenth of a second, which sets the staff turning at 17° per second.

**A steady push cannot be held at all.** Ten newtons that do not stop make 15 N·m. The staff would have to lean 23° into it.

### 4.2 Four ways to do it

| Way to balance a 5° lean and a 10 N knock | What it takes | Side effect | Worth building |
|---|---|---|---|
| Tip the diverter's own flywheel (200 g, 3,600 rpm) | 0.13 of 3.7 N·m·s needed | each degree swings the shared view 57 pixels | No |
| Two-axis gyroscope pairs low on the shaft | 10.2 kg, 8.0 kJ spinning beside a hand | staff grows to 14 kg; optics untouched | No |
| Reaction wheel low on the shaft | 3.3 kg rim for each axis | 4.7 kW at the peak | No |
| Base that drives under the staff | 12 N, 0.34 m of floor | stays at home with the dock; optics untouched | **If ever** |

**Mick's two layouts, side by side.** Keeping the diverter fixed and putting separate gyroscopes low on the shaft is the right one of the two. Tipping the diverter's wheel gives a fair push, 0.76 N·m, but only for 0.2 s. All the while the 45° mirror tips with it, and the picture and the camera's view swing off the target.

**The gyroscopes are scaled from a real machine.** The [Gyrubot](https://hal.archives-ouvertes.fr/hal-03172031) balances with a 5 kg gyroscope unit that stores 6.3 N·m·s. That unit would catch this staff from a 16° lean without a knock, and would more than double its weight. Smaller wheels are much worse, because what a wheel stores falls faster than its weight. Wheels small enough to tip inside the 47 mm bore would take 34 pairs for each axis.

**Mick's hand is the best balancer there is.** Gyroscopic canes have been [patented](https://patents.google.com/patent/US6668846), and they too steady a person's grip rather than stand alone.

**If a staff that stands by itself is ever wanted, move the dock.** A base on wheels that drives under the lean pushes against the floor and never fills up. For a 5° lean it needs 12 N and 0.34 m of clear floor, braking included. It could weigh about 3 kg, and stays at home when the staff goes out.

### 4.3 When the power fails

**There is no gentle fall.** Let go at 5°, the bare staff is at the 12° laser cut-off after 0.55 s and on the floor after 1.3 s. The head lands at 6.7 m/s with 38 J behind it, enough to break the window and hurt a foot.

With the 10 kg balancer on board the fall takes 1.1 s and carries 97 J, and the wheels may still be spinning. Braking them quickly would twist the staff. That is the strongest reason not to build it.

---

## 5. A flywheel on the diverter

Mick's idea is to give a spinning diverter a heavy brass, steel or tungsten rim, so that it steadies the staff like a gyroscope. [MULTISENSOR_TURRET.md](MULTISENSOR_TURRET.md#4-spinning-all-the-time) shows that the diverter should not spin for the cameras' sake. This section asks if it should spin for its own.

### 5.1 What a rim stores

| Rim | Spin at 1,800 / 3,600 rpm, N·m·s | Energy, J | Sway removed at 2 Hz, 3,600 rpm | Raises the CG, mm | Adds to the falling torque | Dock tips sooner by |
|---|---|---|---|---|---|---|
| 100 g at 35 mm | 0.023 / 0.046 | 2.2 / 9 | under 0.0001% | 16 | 4% | 0.6° |
| 100 g at 50 mm | 0.047 / 0.094 | 4.4 / 18 | 0.0002% | 16 | 4% | 0.6° |
| 200 g at 35 mm | 0.046 / 0.092 | 4.4 / 17 | 0.0001% | 31 | 8% | 1.2° |
| 200 g at 50 mm | 0.094 / 0.189 | 8.9 / 36 | 0.0006% | 31 | 8% | 1.2° |
| 300 g at 35 mm | 0.069 / 0.139 | 6.5 / 26 | 0.0003% | 45 | 12% | 1.7° |
| 300 g at 50 mm | 0.141 / 0.283 | 13.3 / 53 | 0.0014% | 45 | 12% | 1.7° |

**It does not steady the staff.** A gyroscope resists a sway only if it carries as much spin as the sway itself does. The staff turns about its middle with an inertia of 1.3 kg·m². At one sway a second that is 8 N·m·s, some 50 times what a 200 g rim has. To halve the sway of a walk, at 1 to 2 Hz, would take 80 to 160 N·m·s.

**It would only resist motions slower than one in 50 seconds.** Those are the ones the mirror already corrects.

**And Gen 2 needs more help than that.** A 4K picture blurs once the head turns faster than 0.35° per second. In the hand, a rhythmic push of 0.2 N at 2 Hz is enough. In the dock it takes 0.10 N at 8 Hz, where the staff rings. So Gen 2 projects from a base, not from a hand.

### 5.2 What it costs

- **A twist in the hand.** Turn a spinning wheel and it pushes sideways. Swinging the staff through 57° in a second gives 0.05 to 0.28 N·m at right angles to the swing. It is small, but it always feels wrong.
- **Weight at the worst place.** 300 g at 1.6 m raises the balance point by 45 mm and adds 12% to the torque that topples the staff.
- **Energy beside a mirror.** The largest rim holds 53 J, and its edge moves at 19 m/s. It would need a guard.
- **Power.** Reaching 3,600 rpm takes about 4 s with a small motor. Holding it there costs about 4 W in bearings, as heat in the head.

### 5.3 It has to be balanced very well

A rim whose weight sits off its axis shakes the head once per turn.

| 200 g rim, weight off centre by at most | 1,800 rpm, µm | 3,600 rpm, µm | While spinning up to 3,600, µm |
|---|---|---|---|
| Held | 254 | 218 | 18 |
| Parked | 1203 | 35 | 35 |
| Balance grade G2.5 allows | 13 | 7 | — |
| Balance grade G6.3 allows | 33 | 17 | — |

The first two rows are where the shake alone smears a 4K picture by half a pixel. Off-centre by 18 µm is enough as the wheel spins up through 40 Hz, where the held staff bends. [Balance grade](https://www.iso.org/standard/54074.html) G6.3, ordinary for fans, meets that with little to spare; G2.5 meets it easily. So it can be done, but the rim shakes the picture more than it steadies it.

### 5.4 What does work

- **A tuned damper.** Hang the same 200 g on a soft rubber spring at the top of the parked staff, tuned to 6.7 Hz. The staff rings at 7.6 Hz, and its peak falls to 15%. It has no motor, no noise and no bearing. Fixed solidly, the same weight does nothing.
- **The steering mirror.** [Gen 1's correction](ARCHITECTURE.md) already measures the sway and turns the mirror against it.
- **A shorter exposure.** The [240 Hz mode](HOLODECK_HIRES.md) of the 4K projector shows each frame for a quarter as long.

---

## 6. Build and test

1. **Carry a dummy.** Tape 4.6 kg to a tube, the weight with the [thermal spine](THERMAL_SPINE.md) and the [open crown](OPEN_CROWN.md), with the balance point at 0.99 m, and walk about with it for an hour before any metal is cut.
2. **Turn the ferrule** and glue on the rubber ring. Lean 200 N on the staff on a hard floor: the tip must not slip at 15° from upright.
3. **Build the dock.** Push at 1.5 m with a spring scale. Pass: it stands at 9 N in every direction.
4. **Test the contacts wet.** Stand the staff in 5 mm of salt water for a minute with a full battery. Pass: under 1 mA flows, and no contact shows a voltage.
5. **Tap the parked staff** and record the motion sensor. If it rings for more than a second near 8 Hz, tune the damper to it.
6. **Drop test the head** with a dummy weight from 5°, onto the floor it will be used on.

---

## 7. What is assumed

- **The staff is a stiff rod for balancing, and a simple bending beam for shaking.** The head is taken as three times as stiff as the tube.
- **A hand is a spring and a damper:** 400 N/m and 30 N·s/m. Real hands vary several times over. The conclusion about the flywheel would survive a factor of a thousand.
- **The dock's rubber ring** gives 60 kN·m for each radian of lean, by estimate. That sets the 7.6 Hz ringing. Carpet would lower it.
- **Joints and wires damp 3% of the bending.** A real staff may ring less.
- **The balancer's weight is scaled from one published robot.** A better one might weigh half as much, and still more than the staff.
- **The knock is a tenth of a second.** People lean for longer.
