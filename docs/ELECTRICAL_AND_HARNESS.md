# Power, safety interlock and wiring

**In short:** a 14.4 V, 144 Wh battery feeds everything through one 10 A fuse. The projector's supply passes two separate switches, on a board the computer cannot control. Any cut wire, a dead controller, the key or the stop button opens at least one of them. If both have failed, the controller turns the whole staff off. The staff draws 28.0 W while it projects, so a charge lasts about 4.4 hours.

**Status: designed and checked by calculation. Nothing is built or measured.** Of the circuit boards only the small one of the [open crown](OPEN_CROWN.md) has been laid out, and the schematics have not been simulated or reviewed by an electrical engineer. Have someone who designs boards look at them before ordering.

This page covers Gen 1 with the [ferrule and dock](LEGLESS_STAFF.md) and the [thermal spine](THERMAL_SPINE.md). The wiring is kept as data in [`hardware/electrical/`](../hardware/electrical). Every table, netlist and drawing there is generated from it with `python3 -m hardware.electrical --write`.

| File | What it is |
|---|---|
| [`block_diagram.svg`](../hardware/electrical/block_diagram.svg) | Everything, and the cables between |
| [`laser_chain.svg`](../hardware/electrical/laser_chain.svg) | The way from the battery to the projector |
| [`harness_map.svg`](../hardware/electrical/harness_map.svg) | Each cable against height |
| Schematics: [interlock](../hardware/electrical/schematic_interlock.svg), [head](../hardware/electrical/schematic_head.svg), [ring](../hardware/electrical/schematic_ring.svg), [ferrule](../hardware/electrical/schematic_contact.svg), [dock](../hardware/electrical/schematic_dock_control.svg) | The five boards to order |
| [`netlist.json`](../hardware/electrical/netlist.json) | 141 nets, every pin |
| [`harness_cutlist.csv`](../hardware/electrical/harness_cutlist.csv) | Every wire: gauge, colour, length, plugs, strain relief |
| [`laser_fault_matrix.csv`](../hardware/electrical/laser_fault_matrix.csv) | Each broken part against each way to stop |
| [`pcb_spec.md`](../hardware/electrical/pcb_spec.md), [`pcb_bom.csv`](../hardware/electrical/pcb_bom.csv), [`pcb_pins.csv`](../hardware/electrical/pcb_pins.csv) | What a board maker and layout engineer need |
| [`crown_netlist.json`](../hardware/electrical/crown_netlist.json), [`crown_harness.csv`](../hardware/electrical/crown_harness.csv), [`schematic_crown.svg`](../hardware/electrical/schematic_crown.svg) | What is different [with the open crown](#8-with-the-open-crown) |

![Block diagram](../hardware/electrical/block_diagram.svg)

## 1. The laser chain

![Laser safety chain](../hardware/electrical/laser_chain.svg)

**Two switches, driven by different things.** A solid-state switch opens in about 0.25 ms. Behind it are two contacts of a relay. Each half has its own contact on the stop button, and both are fed by the key.

| | Solid-state switch | Relay |
|---|---|---|
| Needs from the controller | A steady "on" | Pulses, from the main loop. A pin stuck high or low gives nothing |
| Needs without software | Stop contact 2, key, cover switch B | Stop contact 1, key |
| Time to no supply | about 2 ms | about 24 ms |

**The last resort, for when both have failed.** The controller measures the laser's line. If it is still live 0.17 seconds after both switches were told to open, the controller lets go of the main supply. A quarter of a second after the order nothing in the staff has power, the computer included. Linux gets no warning. A damaged file is the lesser evil.

**With any one part broken, the stop button, the key turned to *off*, a lifted cover and the controller's own "off" all still work.** The tests break 17 things in turn, and all 136 pairs of them, and try each. In 6 of the pairs both laser switches are dead, and only the last resort ends the light. As long as the controller runs, only these faults defeat a control:

| Broken | No longer works | Still works |
|---|---|---|
| The key's *arm* contact, welded | Key back to *run* | Key to *off*, stop button, cover |
| Both contacts of the stop button, welded | Stop button | Key, cover |
| Cover switch A, stuck, and one of these: switch B, the solid-state switch, its gate chip | Lifting the cover | Stop button, key |

**A crashed controller is a fault in itself.** With its pins stuck high *and* the relay welded shut, power stays on. A watchdog restarts the controller within 10 ms, and then the last resort works again. Every arming looks for a welded relay first, through its mirror contact.

**The welded *arm* contact: Gen 1 lives with it.** That is a decision, not an oversight. The controller reads the key through this very contact, so a second one on the same moving part would lie with it, and [this family of switches](https://my.c.misumi-ec.com/book/IDC1_ENG_E33/pdf/0225.pdf) has no third pole. Three things make it bearable:

- Hardly anything is left that could weld it. It switches 0.1 A at 5 V, with no capacitor behind it. The one source of sparks was the relay's coil, and that is gone ([issue 65](https://github.com/mickdarling/technostaff/issues/65)).
- The next arming is refused, so it cannot go unnoticed for long.
- The rule for whoever holds the staff: **stop with the button or with *off*, never with *run*.**

**The relay's coil must not hurt what switches it.** Its 0.1 A goes on flowing for a moment when something opens. The clamp used to help only when the transistor opened. When the stop button did, the coil would have pulled its wire hundreds of volts below ground, with a spark at the button and current out of the controller's own pin. Now the clamp lies across the coil and works both ways. The pin sees 1.5 mA, and may see 5. A second diode keeps the coil's current out of the stop signal when the key opens. Both are calculated. E21 measures it.

**What this chain cannot do.** A beam that stops moving passes the Class 2 limit in [about a microsecond](ARCHITECTURE.md#32-the-result). No switch on this page is that fast. Only the OD 0.5 filter and the projector's own circuits cover that case. The chain is for everything slower: a lifted cover, a falling staff, a dead computer.

**The projector's own `POWER_OFF` pin is not counted.** The maker's module has one, but the manual of the [HDMI board](https://akizukidenshi.com/catalog/g/g130398/) shows no such pin, only five unlabelled holes. If the bench finds it there, connector J3 on the head board is ready for it as one more way to go dark.

**Two times are guesses until measured:** how much charge the projector's board stores (470 µF assumed; with 2,200 µF the first row becomes 3 ms), and how fast the relay lets go (15 ms assumed).

### A projector behind a steered mirror

The Gen 1 staff has none. A [second, narrow projector](FOVEATED_PROJECTION.md) would get an interlock board of its own, with the same parts and the same chain. Its program also [watches the glass](../firmware/interlock_mcu/README.md#a-steered-mirror), with sensors that share no part with the drive's:

| One thing breaks | Who sees it | Fault |
|---|---|---|
| The drive pushes with all it has, whatever it is told | Sensors on the glass | `MIRROR` |
| The glass stands still while the plan goes on | Sensors on the glass | `MIRROR` |
| The drive gets a wrong order, or takes a right one wrongly | Sensors on the glass | `MIRROR` |
| The motor arrives and says so. The glass does not | Sensors on the glass | `MIRROR` |
| The motor's sensor drifts, and the drive follows it | Sensors on the glass | `MIRROR` |
| A cut wire | No message | `MIRROR_SILENT` |
| Its magnet is gone, or too far away | No good message | `MIRROR_SILENT` |
| Their processor sends its last message for ever | The message's number | `MIRROR_SILENT` |
| They always give the same angle | The range moves on, or the usual tremble is missing | `MIRROR` or `MIRROR_FROZEN` |

**Still to be drawn:** a small board with a processor of its own. It reads the two sensors, passes on what the camera ring says about distances, and adds its angles on the same line. Every pin of the interlock's controller is taken. At a thousand messages a second the line would be half full.

## 2. Power

| State | Projector | 5 V computer side | Motors, lamps | Safety board | From the battery, W | A at 14.4 V | A when nearly flat | Hours |
|---|---|---|---|---|---|---|---|---|
| Off, on the shelf | 0.0 | 0.0 | 0.0 | 0.0 | 0.0 | 0 | 0 | — |
| Docked, key off, charging | 0.0 | 0.0 | 0.0 | 0.0 | 0.0 | −2 | −2 | — |
| Idle, watching | 0.0 | 9.0 | 2.0 | 0.6 | 12.7 | 0.9 | 1.1 | 9.6 |
| Bench rig | 5.5 | 5.7 | 2.0 | 1.1 | 15.8 | 1.1 | 1.4 | bench supply |
| Gen 1, active sweep | 5.5 | 14.9 | 4.0 | 1.1 | 28.0 | 1.9 | 2.4 | 4.4 |
| Worst minute | 6.5 | 23.3 | 8.0 | 1.1 | 42.4 | 2.9 | 3.6 | — |
| Fault, latched off | 0.0 | 10.4 | 2.4 | 0.6 | 14.7 | 1.0 | 1.3 | 8.3 |

Watts at each rail, from the project's [load list](ARCHITECTURE.md#56-power). The battery column adds conversion losses. Hours use 85% of the charge.

**Battery.** Eight 21700 cells, four in series and two side by side: 14.4 V, 10 Ah. Charged at 2 A, a fifth of its rating. Four steps end a charge, each for when the one before has failed: Linux closes down at about 11.8 V, the laser goes at 11.6 V, the safety board turns the whole staff off at 11.2 V, and the protection board cuts off at 10 V.

**The charge is counted both ways.** The current sensor sits between the battery and everything else. The charging lead lands behind it, on the second row of the interlock board's battery plug. Mindscope shows how much flows in and when the battery will be full. With the key off nobody is awake to count, so after a night in the dock the voltage gives the first figure.

**Protection board.** The one chosen earlier is 65 × 50 mm and **does not fit the 46 mm bore**. Its replacement is 37 mm wide, with 4.25 V and 2.5 V limits and balancing. Its trip current is not published, so the 10 A fuse is sized to work without it.

**Fuses.** A dead short across the pack would draw about 600 A. The main fuse is a 58 V, 10 A blade that can break 1,000 A. The small fuses on the board can break only 50 A, so they rely on it.

| Fuse | Size | Protects | Peak load |
|---|---|---|---|
| Main | 10 A | All wiring after the cells | 3.5 A |
| F1 | 5 A | Computer | 2.0 A |
| F2 | 3 A | Laser supply | 0.6 A |
| F3 | 3 A | Motors and lamps | 0.7 A |
| F4 | 1 A | Safety board | 0.1 A |

**Three 5 V supplies, on purpose.** One for the computer side, one for the safety board, one for the projector. A computer fault cannot pull down the board that watches it.

**The projector's 5 V is made in the head.** Sent up the shaft as 5 V, it would lose 0.80 V in the thin cable that turns with the head, and arrive at about 4.2 V. At battery voltage the loss is 382 mV of at least 11.6 V, and a small converter in the head then makes a clean 5 V.

**The key has three positions.** *Off*: every rail is dead, and the staff can charge. *Run*: the computer and cameras work, but the laser cannot get power. *Arm*: the laser may be switched on. The key comes out only in *off*.

**The key only starts the supply. The controller holds it, and can end it.** Turning the key from *off* gives one pulse, between 0.3 and 2 seconds long. By then the controller has started and has taken over. It lets go:

| When | How soon | Laser |
|---|---|---|
| Key turned to *off* | Two seconds after Linux has said goodbye, 25 seconds at most | Off at once |
| Linux closes down by itself, whatever the key says | The same | Off at once |
| Battery under 11.2 V for ten seconds, whatever the key says | The same | Off already |
| Laser line live against the controller's order | A quarter of a second, without asking Linux | Off with the rest |

After that the staff stays dead until the key has been to *off* for a second and back. The same goes for a key that is turned on again while Linux is still closing down.

- **No working controller, no staff.** A dead one gives power for two seconds at most. A restart by the watchdog is bridged: a small capacitor holds the supply for at least 13 ms, and the chip needs one or two.
- **Only the key wakes the staff.** After a power cut the controller waits until the key has been on for 50 ms. So a supply that bounces as it dies cannot bring itself back, and neither can a USB cable on the bench.
- **A hung computer is not switched off.** The laser is dark within 17 ms, but the rest runs on until somebody turns the key or the battery is at 11.2 V. A rule for silence would also cut the power of somebody who is only installing software.

**Clamps and protection.** A transistor blocks a battery fitted backwards. Clamp diodes sit on the battery, laser and dock lines.

**A spike must not break the switch that turns the laser off.** When a small fuse opens on a short, the current in the battery leads has to go somewhere, and the voltage jumps. The first design had this wrong. Its clamp would have let the line reach 39 V, and the laser's solid-state switch breaks at 20 V. Two things changed:

- The clamp on the battery line is five times larger, so 50 A lifts the line to 24.0 V. The small fuses cannot break more than 50 A.
- The switch now stands 40 V, and so do the power transistors.

| Tightest parts | Can see | Can stand |
|---|---|---|
| Motor drivers | 24.0 V | 25.2 V, the most ST names |
| Power monitor | 24.0 V | 26 V |
| Dock control board's 5 V regulator | 23.1 V | 30 V |
| Solid-state switch, power transistors | 24.0 V | 40 V |

A test now compares every part on these lines with the voltage it can see ([`ratings.py`](../hardware/electrical/ratings.py)). If the power monitor does break, the laser goes off: the controller will not run without fresh readings. The protection board's maker gives no figure, so that part stays unproven. So do the voltages: they are calculated from data sheets, and need a short through each fuse with an oscilloscope on the line.

**The infrared lamps are safe for the eye even if their driver sticks on.** Nobody blinks at light they cannot see, so the sum takes the worst case: full current for ever, the brightest lamps sold under this number, and an eye that looks straight into one.

| Eye in front of the ring | W/m² | Of the limit for hours | Allowed for |
|---|---|---|---|
| 2 cm | 870 | 870% | 57 s |
| 5 cm | 139 | 139% | 11 min |
| 10 cm | 35 | 35% | any |
| 20 cm | 8.7 | 9% | any |
| 60 cm | 1.0 | 1% | any |

Those are the limits for the front of the eye ([ICNIRP 2013](https://www.icnirp.org/cms/upload/publications/ICNIRPVisible_Infrared2013.pdf), which IEC 62471 follows). The retina gets 19% of its limit. Nobody can focus nearer than about 10 cm, and nobody holds an eye against the ring for a minute. In normal use the lamps are lit 60% of the time at most. The [ring's program](../firmware/ring_node/README.md) puts them out half a second after the computer stops asking, and a resistor keeps them dark while no program runs. So a timer in hardware is not needed. The figures come from data sheets ([`ringlamp.py`](../sim/ringlamp.py)): measure them with the wave 1 meter set to 850 nm.

## 3. Dock

| Contact | Staff | Dock |
|---|---|---|
| Centre | Charge input. An ideal diode lets current in and never out | 16.8 V, 2 A, dead until a staff is recognised |
| Middle ring | 4.7 kΩ to ground, through a thermostat in the battery | Reads the resistor |
| Outer ring | Ground | Ground |

- **The staff's contacts are dead by themselves.** No battery voltage can reach them, key on or off.
- **It charges with the key on or off.** The charger's 34 W are a little more than the 27.6 W of a staff that projects.
- **The dock's pins are dead too,** until the seat switch closes and the resistor reads between 3.0 and 6.9 kΩ for about half a second. A wet floor or a coin does not qualify.
- **A hot battery stops the charge without any software.** The thermostat between the cells opens at 45 °C, and the staff becomes invisible to the dock.
- **There is no data line.** The staff knows it is docked from the voltage on the centre contact.
- The spring pins found on the market move 3 mm at most, so the dock must hold them 1.5 to 2.5 mm down.

Charge only while someone is there. No part of the battery has a safety certificate as an assembled pack.

## 4. The cable that turns with the head

The head swings ±200°. Three flat ribbons wind up between the pan bearings, 800 mm long, of which 570 mm is the spiral.

| Ribbon | Carries |
|---|---|
| S (violet ends) | Laser supply, photodiodes, cover and filter switches |
| W (yellow ends) | Motor supply, tilt driver, beam camera |
| V | Video, HDMI |

**The first plan did not work.** One 20-way ribbon cannot carry all this, and the 40-way ribbon that could is not sold longer than about 300 mm. Three ordinary 20-way ribbons, as used in model aircraft, can.

**S and W look the same, so the pins are arranged for mistakes.** Swap them, or buy the kind with contacts on opposite sides, and a supply meets ground and a fuse blows. No such mistake can feed the projector past the interlock. The tests try all eight combinations. Inside the shaft, the laser supply runs in a sleeve of its own for the same reason.

**Way 1 at the ring is way 20 at the head.** Both ends have the same socket, and the ribbon has its contacts on one side, so it arrives turned round. The first plans had way 1 at both ends: every wire would have met the wrong pin ([#71](https://github.com/mickdarling/technostaff/issues/71)).

**Unproven:** nobody publishes how many turns these ribbons last, or whether HDMI survives 0.9 m of cable plus 0.8 m of ribbon. Both are bench tests.

## 5. Boards and harness

| Board | Does |
|---|---|
| Interlock and distribution board | Fuses, master switch, safety controller, both laser switches |
| Head interface board | Projector's 5 V, photodiode comparators, plugs for the head |
| Ring interface board | Distance and motion sensors and the 3.3 V of the first, infrared lamps, plugs for the camera ring |
| Ferrule contact board | Three gold rings and the diode behind them |
| Dock control board | Decides whether the dock's pins may be live |

What a layout engineer needs is in the [board specification](../hardware/electrical/pcb_spec.md), with a plan of where the parts of the ring board and the head board go.

57 cables, 267 g on the staff. The first parts list allowed 150 g. Lengths come from the CAD heights, so they follow when a part moves.

| Gauge | Metres | Used for |
|---|---|---|
| 16 | 0.5 | Cells, main fuse, protection board |
| 20 | 8.0 | Battery feeds, laser supply, motors, charging |
| 22 | 0.5 | 5 V to the computer |
| 26 | 12.2 | Stop, key, motor phases, projector |
| 28 | 33.1 | Signals |

**Plugs.** Molex Micro-Fit for power, JST GH for signals. Both lock. Micro-Fit takes wire no thicker than 1.85 mm over the insulation, which rules out common 18 AWG silicone wire. GH takes 26 to 30 AWG. Buy GH leads ready crimped: the contacts are tiny.

**Route.** Two bundles run up the shaft and never share a tie. The interlock's own is 8 mm across. It passes the computer sled through a notch at the back, then goes round one side of the key switch and the stop button. The computer's bundle, 8.7 mm, goes round the other side. [The CAD tests](DRAWINGS.md#8-what-was-checked) carry both shapes through the staff.

**Strain relief.** Each cable has its own note in the cut list. The rule is a 60 mm loop at anything that unplugs, a tie within 30 mm of every plug, and ties at 700, 905, 1120 and 1300 mm in the shaft.

**Two cables are longer than their makers advise.** With the thermal spine, the computer sits 0.85 m below the camera ring. A bare camera ribbon is not recommended past 0.5 m, so the pictures travel through a pair of [ribbon-to-HDMI adapters](https://www.arducam.com/product/arducam-csi-hdmi-cable-extension-module-15pin-60mm-fpc-cable-raspberry-pi-camera-specific-pack-2-1-set/) and a thin HDMI cable. The antenna needs a 0.9 m extension, which costs about 3 to 5 dB.

## 6. What changed from the first plan, and why

| Found | Now |
|---|---|
| Protection board too wide for the bore | 37 mm board |
| Relay, controller, protection board and fuse overlapped in the sled | Web moved back 5 mm, relay and controller in front of it, the rest behind |
| Nobody can reach a nut inside the shaft to hold the key and the stop button | Threaded aluminium saddles: the switches screw in from outside |
| Computer module had no Wi-Fi, inside a closed tube | Wireless version, antenna in the plastic camera ring |
| 5 V sagged to 4.2 V at the projector | Converter in the head |
| One ribbon for some 40 signals | Three ribbons |
| No master switch | Three-position key |
| Distance sensors: all eight share one address, and each needs 84 kB of code at every start | A small processor in the ring loads and reads them. [Its program](../firmware/ring_node/README.md) is written |
| Eight sensors with 8 × 8 zones would fill 86% of their bus | 4 × 4 zones, 35% |
| Motor driver has no full SPI port for the pan encoder | Encoder's data-in tied high, so three wires are enough. To be proven on the bench |
| `POWER_OFF` pin not on the video board | Two supply switches instead |
| Tilt was read by the computer's sensor only | The safety board has its own |
| A spike could break the solid-state switch: 39 V on a part that stands 20 V | Larger clamp, 40 V switch and transistors |
| The key held the main supply. No program could end it, and an empty battery ran down to its last guard | The key starts it, the controller holds it |
| Charging current went past the sensor, so the gauge guessed in the dock | The charging lead lands behind the sensor |
| The relay coil's current had nowhere to go when the stop button or the key opened | A clamp across the coil, both ways, and a diode |
| The key's 3.3 V signal comes from a soft Zener diode. Near an empty battery it could have sunk below what the controller reads as *on* | 4.7 kΩ in front of it, not 10 |
| The [cover switches](https://www.littelfuse.com/products/sensors/fluid-level-position-sensors/reed-switches/miti-3v1) are no longer made | Longer ones, 10.5 mm, moved by 0.5 mm. The magnet is worked out in [`cover_switch.py`](../hardware/electrical/cover_switch.py) |

## 7. To check before the boards are laid out

1. Measure the key switch's contacts with a meter. Its chart was read from a poor copy.
2. Change seven solder bridges on the NUCLEO board. As delivered, five of the pins used here are not connected or are joined to something else. The [firmware page](../firmware/interlock_mcu/README.md#prepare-the-controller-board) lists them.
3. Measure the projector's current, stored charge and restart behaviour. It has a small lever switch: does it come back on by itself?
4. Try the pan encoder with three wires.
5. Run video through the full length of cable and ribbon for an hour.
6. Join the battery, its leads, a 5 A fuse and the new clamp on the bench. Short the fuse's far end once, with an oscilloscope on the battery line. It should stay under 25 V.
7. Compare Molex's drawing of the new battery plug, two rows of two, with the 9.7 mm that the board has for it.
8. Have the schematics reviewed.

## 8. With the open crown

**This is the head to build.** Sections 1 to 7 were worked out with the closed head, which turns as a whole. What differs is here. The [open crown](OPEN_CROWN.md) keeps projector and filter still, in a closed neck above the camera collar. That makes the wiring simpler and safer.

| | Closed head | Open crown |
|---|---|---|
| Laser supply | Through the turning joint | Ends in the closed neck |
| Turns with the mirror | Three ribbons | Eight thin wires of the tilt motor |
| Video | HDMI cable, then a ribbon | One HDMI cable, 6 ft, from computer to projector |
| Motor drivers | Collar and head | Both in the hub, on a [small board](../hardware/electrical/schematic_crown.svg) of their own |
| Cover switches | On the shroud | On the lid of the neck |

- **The shaft's harness is the same.** Interlock, ring, ferrule, dock and head board are too. Four sockets stay empty: J4, J5 and J20 on the head board, J17 on the ring board.
- **One ribbon goes up a fin,** ribbon W. It has no wire that could light the laser. If a fin is knocked and the ribbon tears, motors and deck camera stop.
- **Two wires of cable W16 are for the crown's deck,** and lead nowhere with the closed head. They are cheap now and impossible later.
- **A small fan hangs on the laser's supply:** cable W52 from J10 on the head board, which stays empty with the closed head. It [cools the projector](UNIFIED_FIN_CROWN_THERMAL.md#the-fan) and runs exactly when the projector can. Diode D3 lets current go to the fan and none come back, so a fan that runs down cannot light the laser. Its 0.23 W is not in the tables above.
- **The interlock does not change,** neither the board nor its program.

Open questions are tracked in the [issue list](ROADMAP_AND_ISSUES.md).
