# Circuit boards: what to lay out and order

**Status: schematics and parts lists only. There are no Gerber files.** Someone still has to lay these boards out, in KiCad or as a paid service. This page gives them the connections, sizes, rules and parts. Do not send it to a board maker as it is: a maker needs Gerbers.

Sources: [`netlist.json`](netlist.json) for connections, [`pcb_bom.csv`](pcb_bom.csv) for parts, [`pcb_pins.csv`](pcb_pins.csv) for pins, and the schematics beside them. All are generated from [`boards.py`](boards.py).

## Boards

| Board | Size, mm | Layers | Thickness | Finish | Where |
|---|---|---|---|---|---|
| Interlock and distribution board | 39 × 100 | 4 | 1.6 | ENIG | Safety sled |
| Head interface board | 34 × 40 | 2 | 1.6 | ENIG | Head base |
| Ring interface board | 45 × 40 | 4 | 1.6 | ENIG | Camera ring |
| Ferrule contact board | ⌀25 | 2 | 1.6 | Hard gold, 0.8 µm or more, on the rings | Ferrule |
| Dock control board | 32 × 45 | 2 | 1.6 | HASL or ENIG | Box on the charger's lead |

Order five of each, which is the usual minimum, with the surface-mount parts fitted on one side. Solder the relay, the controller's sockets and the plugs by hand.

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
- `CAM_DP` and `CAM_DM`: 90 Ω pair, matched within 2 mm.
- Photodiode loads (`PDK_A`, `PDK_B`): under 10 mm of track, away from the switching supply.
- Conformal coating on the interlock and ferrule boards, not on the rings or plugs.
- Print the board name, version, and pin 1 of every plug. Print "RIBBON S" and "RIBBON W" beside their sockets, with a violet and a yellow block.

## Interlock board: where things go

```text
top edge, toward the computer
+---------------------------------------+
| J2 COMPUTER  J3 MOTORS  J4 LASER      |   Micro-Fit, side entry
| J7 HEAD  J8 LINK  J5 STOP  J6 KEY     |   GH, side entry
|  U1 controller, on two 15-way sockets |   beam side
|  K1 relay, on the other side, through |   the body passes the hole in the sled
|  the sled's hole                      |
|  U4 U5 U7, fuses F1 to F4             |
| J1 PACK                    J9 BATTERY |
+---------------------------------------+
bottom edge, toward the battery
```

- Four M2.5 holes, 3.5 mm in from the long edges.
- Nothing taller than 12 mm on the beam side, and nothing taller than 17 mm on the relay side.
- Within 3 mm of the long edges, parts may be 6 mm tall at most: the shaft wall curves in.

## Controller pins

The controller is a NUCLEO-G431KB, so the names are the ones printed on it.

| Pin | Net | Direction | Meaning |
|---|---|---|---|
| D0 | LINK_RX | in | From the computer: heartbeat and mask-ready |
| D1 | LINK_TX | out | To the computer: state and faults |
| D2 | KEY_ARM | in | Key on arm |
| D3 | SYS_HOLD | out | Keeps the supply on while Linux shuts down |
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
- **P-channel transistor, SI4459ADY.** Marked "not for new designs". The AO4407A is a fallback with slightly more resistance.
- **Lamp driver, AL8860.** Replaces the AL8805, which is no longer made. Check its footprint and dimming input.
- **Clamps, SMBJ18A.** They let through up to 29 V, one volt under the transistors' rating.
- **Ribbon sockets, Hirose FH12, 20-way.** Contacts face the board. Check that the ribbon has its contacts on the matching side at both ends.

## First power-up

Use a bench supply set to 14.4 V and 0.5 A. Leave the projector unplugged. The full procedure, with pass marks, is in the [build manual](../../docs/BUILD_AND_COMMISSIONING_MANUAL.md).
