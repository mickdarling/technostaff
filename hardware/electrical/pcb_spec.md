# Circuit boards: what to lay out and order

**Status: the crown board has its [Gerber files](#the-crown-boards-files). The five boards of the staff do not.** Someone still has to lay those out, in KiCad, with [`hardware/pcb`](../pcb) or as a paid service. This page gives them the connections, sizes, rules and parts. No board has been made, and nobody else has looked at any of them.

Sources: [`netlist.json`](netlist.json) for connections, [`pcb_bom.csv`](pcb_bom.csv) for parts, [`pcb_pins.csv`](pcb_pins.csv) for pins, and the schematics beside them. The crown board has files of its own: [`crown_netlist.json`](crown_netlist.json), [`crown_pcb_bom.csv`](crown_pcb_bom.csv) and [`crown_pcb_pins.csv`](crown_pcb_pins.csv). All are generated from [`boards.py`](boards.py).

## Boards

| Board | Size, mm | Layers | Thickness | Finish | Where |
|---|---|---|---|---|---|
| Interlock and distribution board | 39 × 100 | 4 | 1.6 | ENIG | Safety sled, 2 mm off its web |
| Head interface board | 34 × 40 | 2 | 1.6 | ENIG | Upright on the head base, on two brackets |
| Ring interface board | 52 × 40 | 4 | 1.6 | ENIG | Camera ring, in two grooves |
| Ferrule contact board | ⌀25 | 2 | 1.6 | Hard gold, 0.8 µm or more, on the rings | Ferrule |
| Dock control board | 32 × 45 | 2 | 1.6 | HASL or ENIG | Box on the charger's lead |
| Crown board, only for the [open crown](../../docs/OPEN_CROWN.md) | 38 × 26 | 2 | 1.6 | HASL or ENIG | Hub of the crown, on two posts |

Order five of each, which is the usual minimum, with the surface-mount parts fitted on the front. Solder the relay, the controller's sockets and the plugs by hand, and on the ring and head boards everything on the back.

## Rules for the layout

**These protect the interlock. Treat them as requirements.**

1. Keep `LASER_V`, `LAS_SW`, `LAS_S` and `LAS_M` at least 1.0 mm from every other supply (`PACK_F`, `VPACK`, `VPACK_S`, `VSW`, `VMOT`, `VSYS_F`, `5V_SAFE`). Put a ground track between them where they run side by side.
2. No via or track of another supply may pass under the relay's contact pins.
3. `GATE_OUT`, `PUMP`, `SOLID` and `ESTOP2_OK` stay on the top layer, over solid ground, with their pull-down resistors beside the part they protect.
4. The two stop-button contacts run on opposite halves of the board.
5. No jumper, solder bridge or test pad may join either side of the solid-state switch or the relay.

**General.**

- Inner layers of the four-layer boards: ground, then supplies.
- Tracks for `PACK_F`, `VPACK`, `VPACK_S` and `VSW`: 3 mm wide in 1 oz copper, or a filled area. `VMOT`, `VSYS_F` and the laser path: 1.5 mm.
- Four-wire connections to the two current shunts.
- `CAM_DP` and `CAM_DM`: 90 Ω pair, matched within 2 mm. On a two-layer board the ground beside the tracks sets it, not the one on the back: 0.3 mm wide, 0.2 mm apart and 0.25 mm from the ground copper make about 97 Ω.
- Photodiode loads (`PDK_A`, `PDK_B`): under 10 mm of track, away from the switching supply.
- Ring board: `U4` with `C4`, `L2`, `C5`, `C6` and `C7` in one tight group, `TOF_SW` as short as it goes, and no sensor signal beneath it. It switches 1.1 million times a second.
- Conformal coating on the interlock and ferrule boards, not on the rings or plugs.
- Print the board name, version, and pin 1 of every plug. Print "RIBBON S" and "RIBBON W" beside their sockets, with a violet and a yellow block.

## Ring and head board: where things go

[![Plan of the ring board: plugs along the upper and lower edges of both sides, the controller on the back](plan_ring.svg)](plan_ring.svg)

[![Plan of the head board: plugs along the lower edge and the sides, the projector's supply on the back](plan_head.svg)](plan_head.svg)

**The parts of these two boards do not fit on one side** ([#107](https://github.com/mickdarling/technostaff/issues/107)). Both backs were once kept clear for a motor driver of the closed head. The open crown has its drivers in the hub, so the backs are free, and the plans use them. [`places.py`](places.py) has the place of every part. [Its test](../../tests/test_places.py) looks for parts that want the same place, and for anything in the staff that stands in the way of a part or of a plug.

| | Ring board | Head board |
|---|---|---|
| Covered, of what is usable | front: 48%, back: 58% | front: 52%, back: 56% |
| Highest part, front | 6 mm | 8 mm |
| Highest part, back | 10 mm | 12 mm |
| Plugs look | up to the crown, down to the shaft | down and to both sides. Never up: the cradle is 3 mm above |
| Held by | grooves, 2.4 mm at each side | two brackets at the upper corners, 7 × 7 mm |

- **Four distance sensors share a plug.** With a plug for each, the ring board's plugs needed 205 mm of edge, where both sides together have 189. Now `J8` and `J9` have ten ways. The supply goes to the first sensor of each four, and from there on from board to board. If that wire breaks, sensors fall silent and the staff goes dark.
- **The power plugs of the ring board stand on its back,** because nothing higher than 8 mm fits between its front and the camera hub. Their pins come out between the plugs in front.
- Plug `J17` in before the board goes into its grooves, if the closed head is ever built. That head also needs another place for both motor drivers.
- The ring controller's USB socket looks to the side, into a groove. Load its program before the board goes in.
- **Not certain:** the outlines of the Micro-Fit plugs, whose drawing I could not read, of the controller board and of the 100 µF can, and on which edge the supply module has its pins. Look at the makers' drawings first. The places are a proposal. Nobody has drawn a track yet.

## Interlock board: where things go

**Do not lay the board out from this sketch: it does not fit yet ([#108](https://github.com/mickdarling/technostaff/issues/108)).** The parts would cover 90% of the front, the row with HEAD, LINK, STOP and KEY is 42.8 mm wide on a board of 39, and the lower left screw lies 2 mm under the relay.

```text
top edge, toward the computer
+---------------------------------------+
| J2 COMPUTER  J3 MOTORS  J4 LASER      |   Micro-Fit, side entry, under the controller's overhang
| J7 HEAD  J8 LINK  J5 STOP  J6 KEY     |   GH, side entry
|  U1 controller on two 15-way sockets, |   U4 U5 U7 and the fuses F1 to F4 fit beneath it
|  from 55 mm up; overhangs 5 mm        |
|  K1 relay, 25 mm wide   | J9 BATTERY  |   strip 9.7 mm wide beside the relay
|  from 1 to 54 mm up     | J1 PACK     |   two rows: battery and charge
+---------------------------------------+
bottom edge, toward the battery
```

- **Every part goes on the beam side.** The back sits 2 mm off the sled, so trim leads there to 1.5 mm.
- Four M2.5 holes, 3.5 mm in from the long edges and 14 mm in from the short ones.
- The shaft wall curves in. Nothing may reach more than 23.2 mm from the shaft's axis, which lies 0.1 mm behind the board's front. That allows 16.5 mm of height within 16 mm of the centre line and 12 mm at the very edge.
- The relay stands off centre, from 15.5 mm on one side to 9.5 mm on the other.

## Crown board

- Parts and plugs on top only, no higher than 4.6 mm: the wires need the 6.3 mm between them and the metal deck. The back sits 2.5 mm above nylon.
- Two holes of 2.2 mm at opposite corners, 31 × 19 mm apart.
- The ribbon's socket faces the short side toward the fin. The plugs for both drivers face the long side toward the motor.
- `VMOT` and `GND` to both drivers: 1.5 mm wide. The 47 µF capacitor sits between their plugs. Take a flat polymer one, KEMET T521V476M035ATE100: the usual round can is 6 mm tall and stands in the way of the wires.
- The camera's data pair keeps its 90 Ω and passes its clamp first. So does the serial pair of the deck's plug.
- No laser net comes near this board, so the rules above do not touch it.

### The crown board's files

[![Crown board, front and back: the ribbon's socket at the right, both drivers' plugs below, camera and sensor plugs above](../pcb/crown/crown.svg)](../pcb/crown/crown.svg)

They are in [`hardware/pcb/crown`](../pcb/crown). To order:

1. `python3 -m hardware.pcb` compares them with the netlist and with what a maker can make. It has to say that the copper is the netlist.
2. `python3 -m hardware.pcb --zip crown crown.zip` packs what the maker's page asks for: 2 layers, 1.6 mm, 38 × 26 mm.
3. For the fitting, upload [`crown-parts.csv`](../pcb/crown/crown-parts.csv) and [`crown-positions.csv`](../pcb/crown/crown-positions.csv). Choose the two capacitors by hand.
4. **Look at the maker's preview, part by part.** Makers count a part's turn from their own zero. The mouth of every plug has to look off the board, the bar on C1 has to be at the end toward the middle of the board, and pin 1 of D1 and D2 at the printed dot.

**How it is checked.** The check does not trust the program that drew the board. It reads the finished files back, follows the copper through the holes, and compares every pin with the netlist. It also looks for narrow gaps, thin tracks, thin rings, loose copper, a wrong solder mask and print on pads. [`test_pcb.py`](../../tests/test_pcb.py) spoils the files in 14 ways, and the check finds each. Another program, [gerbonara](https://pypi.org/project/gerbonara/) 1.6.3, read the same shapes and holes from them.

**What nobody knows yet**

- **No person has reviewed it.** Let somebody who designs boards look at the files before money is spent. Five boards are cheap; a wrong one costs three weeks.
- **The ribbon socket's drawing** comes from an old catalogue, and its small triangle was taken for way 1. Lay the real socket on a 1:1 print first.
- **The camera's pair** has 97 Ω by formula, within the 15 percent that USB allows round 90. Nobody has measured it. The half metre of ribbon before it matters more.
- **Heat:** 1.5 mm of track carries 3.2 A for 10 K, by the usual chart. Both motors together take less.

## Controller pins

The controller is a NUCLEO-G431KB, so the names are the ones printed on it.

| Pin | Net | Direction | Meaning |
|---|---|---|---|
| D0 | LINK_RX | in | From the computer: heartbeat and mask-ready |
| D1 | LINK_TX | out | To the computer: state and faults |
| D2 | KEY_ARM | in | Key on arm |
| D3 | SYS_HOLD | out | Holds the main supply. The key only starts it |
| D4 | I2C_SDA | both | Lean sensor and power monitor |
| D5 | I2C_SCL | out | The same |
| D6 | ESTOP2_OK | in | Stop contact 2 closed |
| D7 | COIL_OK | in | Stop contact 1 closed |
| D8 | KEY_RUN | in | Key on run or arm |
| D9 | PULSE | out | Charge pump for the relay |
| D10 | LASER_ON_N | open drain | Low lets the projector light, if its pin can be reached |
| D11 | SOLID | out | Solid-state switch |
| D12 | NODE_TX | in | Nearest distance, from the camera ring |
| D13 | LED_BEAT | out | Blinks while the main loop runs |
| A0 | PD_A | in, timer | Photodiode A |
| A1 | COVER_A | in | Cover switch A |
| A2 | DOCK_V | in, analogue | Voltage on the dock contact |
| A3 | BAT_T | in, analogue | Battery temperature |
| A4 | HEAD_T | in, analogue | Head temperature |
| A5 | PD_B | in, timer | Photodiode B |
| A6 | FILTER_OK | in | Filter in place |
| A7 | RELAY_NC | in | Relay's mirror contact |

A cut wire reads as the safe answer on every one of these: pull-down resistors make a missing signal mean "not ready".

**Change seven solder bridges on the NUCLEO board before use.** As delivered, D7, D8 and A2 do not reach the header, A4 and A5 are joined to the I²C pins, and A7 and A2 to the USB link. Close SB8, SB11 and SB14. Open SB1, SB2, SB3 and SB12 ([ST UM2397](https://www.st.com/resource/en/user_manual/um2397-stm32g4-nucleo32-board-mb1430-stmicroelectronics.pdf), table 9). A forgotten bridge keeps the laser off, not on. A second version of this board should carry the bare STM32G431KBT6 instead.

## Parts that need care

- **Relay, SF2D-DC5V.** Stock is thin, and nothing else fits the same holes. Buy it before the layout starts. The TE SR4D4005 does the same job on other holes, with a coil that takes 0.8 W.
- **Supply modules.** They are on unless told otherwise. That is why the laser's switches come before its converter and not on its enable pin.
- **Solid-state switch, TPS27S100A.** 40 V, 80 mΩ. Solder its pad to ground copper. Order version A: version B has other pins. The TPS22810 of the first design breaks at 20 V and must not be fitted.
- **P-channel transistor, AO4485.** 40 V. The Vishay SI4401DDY has the same pins.
- **Lamp driver, AL8860.** Replaces the AL8805, which is no longer made. Check its footprint and dimming input.
- **Clamp on the battery line, SMDJ17A.** The 3 kW size, at the PACK plug, with short wide tracks to `PACK_F` and `GND`. A 600 W part of the same voltage does not protect the board.
- **Clamp across the relay coil, SMAJ12CA.** The letters CA matter: it has to work both ways. The one-way SMAJ12A would short the coil. Put it and D13 beside the relay.
- **Battery plug, J1.** Two rows of two ways (Molex 43045-0400), so that the charging lead can land behind the shunt. Its width has not been checked against the 9.7 mm strip beside the relay: look at Molex's drawing before the layout.
- **What the key starts: C13, C14, D4, D12, R5.** They decide how long the supply lives without the controller. Do not change a value without [`power.py`](power.py), `start_ms()` and `ride_ms()`. C13 loses part of its size under voltage: take X5R or X7R, 10 V or more, 0805 or larger.
- **Other clamps, SMBJ18A.** They stay under 24 V at the currents of their lines, which are small.
- **Power monitor, INA3221.** Its inputs break at 26 V. Keep the five 10 Ω resistors beside it.
- **Ribbon sockets, Hirose FH12, 20-way.** Contacts face the board. The ribbons have their contacts on the same side at both ends, and such a ribbon joins way 1 to way 20. So the ring board's two sockets have their pins in the opposite order to the head's and the crown's: follow the pin tables. A ribbon of the other kind, with contacts on opposite sides, blows a fuse.

## First power-up

Use a bench supply set to 14.4 V and 0.5 A. Leave the projector unplugged. The full procedure, with pass marks, is in the [build manual](../../docs/BUILD_AND_COMMISSIONING_MANUAL.md).
