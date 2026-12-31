# The two motor drivers

One [B-G431B-ESC1](https://www.st.com/en/evaluation-tools/b-g431b-esc1.html) turns the mirror (pan), another tips it (tilt). This is their program.

> **Status:** tested on simulated motors, compiled for the chip, **never run on one.** No figure of the real motors has been measured. Prove it on the bench with the laser unplugged, in the order [below](#on-the-bench).

It cannot switch the laser on, and nobody relies on it to switch the laser off. That is the [interlock's](../interlock_mcu/README.md) work.

## What it does

1. **Finds the magnets.** At switch-on the shaft swings by up to half a pole pair, 16°, then walks 8° on and 8° back. From that the program knows how the motor's magnets stand, which way round its wires are, and how much resistance they have.
2. **Finds its place.** The pan sensor says at once where it is: the mirror's travel is [less than a full turn](../../docs/OPEN_CROWN.md#4-the-mirror). The tilt axis moves slowly until the sensor's zero pulse comes, always from below.
3. **Goes where it is told,** with rounded starts and stops. Pan turns the beam by 92° a second at most and tilt by 50°, so that both together stay under the 120° at which the software goes dark.
4. **Reports every 5 ms** where it is, how fast, and what is wrong.

| In simulation | Pan | Tilt |
|---|---|---|
| A move of 6° or 11°, until settled | 0.3 to 1.1 s, and up to 1.9 s with strong detents | 0.5 to 1.2 s |
| Error once settled, root mean square | 0.3 mrad, or 0.9 mm on a wall at 3 m; 0.7 mrad at worst | under 0.3 mrad |
| Ready after switch-on | 2.5 s | 3 to 8 s |

The simulated motors had half to twice the resistance, a fifth to three times the friction, magnets from a quarter too weak to twice too strong, strong detents, a soft deck and a leaning staff.

## Why it pushes with a voltage

Most such programs control the current. This board measures it with shunts of [3 mΩ](https://nuttx.apache.org/docs/latest/platforms/arm/stm32g4/boards/b-g431b-esc1/index.html), made for 40 A: one step of its converter is 29 mA, and the mirror needs about 100 mA. So the program sets a voltage, which at these low speeds comes to the same, and uses the current only to measure the winding once and to notice a short circuit.

It never sets more than 3 V. The edge of the mirror then presses with 1.6 N at most, the weight of a small apple. If something holds the mirror for a tenth of a second, the motor lets go.

## Faults

After a fault it stays off until the computer clears it. It does not try again by itself.

| Fault | What it means | What it does |
|---|---|---|
| `SENSOR` | The angle sensor is silent, frozen or talks nonsense | Shorts the windings for a second, then lets go |
| `BLOCKED` | Something holds the mirror | Lets go |
| `RUNAWAY` | The mirror is faster than it should ever be | Shorts the windings for a second, then lets go |
| `SHAKES` | It shakes: this motor and mirror are not what the program takes them for | Shorts the windings for a second, then lets go |
| `ALIGNMENT` | The shaft does not follow the windings | Lets go |
| `WINDING` | A motor wire is broken or shorted | Lets go |
| `CURRENT` | Too much current | Lets go |
| `SUPPLY` | The supply is too low or too high | Lets go |
| `HOT` | The board is too hot | Lets go |
| `ZERO` | No zero pulse on the whole way, or a reading where the mirror cannot be | Lets go |

- **`ALIGNMENT` has three likely causes:** a bearing with rubber seals, a tilt sensor still at its factory setting, or a magnet that has come off.
- **A warning is not a fault.** The pan sensor's error flag [cannot be cleared](https://github.com/mickdarling/technostaff/issues/69) with three wires, so it only sets a bit in the report. A reading counts if its parity is right and it is close to the last one.
- **Shorted windings slow the mirror a little.** They need no sensor and no program, only that the board has power.

## Settings

| Setting | Value | Meaning |
|---|---:|---|
| `QUIET_MS` | 200 | No order for this long: stop gently and stay |
| `LET_GO_MS` | 10,000 | No order for this long: let go |
| `REPORT_MS` | 5 | Between two reports |
| `MOST_MV` | 3,000 | The most it ever pushes with, in millivolts across a winding |
| `ALIGN_MV` | 2,500 | Voltage while it finds out how the magnets stand |
| `RAMP_MS` | 400 | Time to bring that up |
| `WALK_MS` | 300 | Time to lead the magnets a quarter period on |
| `REST_MS` | 200 | Time to let them come to rest |
| `BLOCKED_MS` | 100 | Held fast for this long: let go |
| `SHAKE_MA` | 286 | Pushing back and forth by more current than this in a winding is shaking |
| `SHAKES_MOST` | 12 | So many changes of direction like that, one soon after the other, are a fault |
| `SHAKE_MS` | 200 | The longest time between two of them |
| `BAD_MOST` | 20 | So many bad readings one after the other are a fault |
| `JUMP` | 80 | A reading farther than this from the last is a bad one, in steps of the pan sensor |
| `FROZEN_MS` | 200 | The pan sensor is noisy: the same number for so long means that it is dead |
| `BRAKE_MS` | 1,000 | After some faults the windings are shorted for this long, which slows the mirror |
| `SUPPLY_LEAST_MV` | 10,000 | Less than this is no battery |
| `SUPPLY_MOST_MV` | 18,000 | More than this is not our battery |
| `HOT_DC` | 850 | Board temperature that ends it, in tenths of a degree |
| `AMPS_MOST_MA` | 3,000 | More current than this is a short circuit |
| `OHM_LEAST_MOHM` | 1,500 | Less resistance than this in a winding is a short circuit |
| `OHM_MOST_MOHM` | 12,000 | More than this is a broken wire |
| `SETTLED_MS` | 20 | On its mark for this long: settled, until it is twice as far off |

What belongs to one axis, such as its speed and the mirror's inertia, is at the top of [`drive.c`](drive.c).

## The serial line

230,400 baud, frames as on [the staff's other lines](../interlock_mcu/link.h). Numbers are little-endian.

| Frame | From, to | Payload |
|---|---|---|
| `0x70` | computer, drive | number, flags (1 on, 2 clear the fault), goal in millionths of a radian (4 bytes), what the sensor says in the middle of the travel (2 bytes) |
| `0x71` | drive, computer | number of the last order, state and axis, fault, flags (1 settled, 2 knows its place, 4 no orders, 8 warned), angle (4 bytes), speed, distance from its plan, push, supply, board temperature, bad readings (2 bytes each) |

- **Everything is in every order.** A driver that restarts knows all it needs 20 ms later.
- **If the two cables are swapped,** the reports name the wrong axis, and the computer moves nothing.
- The computer's side is [`runtime/drives.py`](../../runtime/drives.py).

## Build it

```
make                     # compile the logic for this computer, every warning on
make target AXIS=PAN     # build/drive_pan.bin; needs arm-none-eabi-gcc
make target AXIS=TILT    # build/drive_tilt.bin
```

**Put each program on its own board, and mark the boards.** With the pan program, two pins are outputs. The tilt sensor drives the same two pins.

The boards' USB sockets take the file as a USB drive does. Unplug the motor first.

## Tested without a chip

- **The logic** runs on [simulated motors](port_host/port.c), and on two million steps of nonsense: [`fuzz_drive.c`](../../tests/fuzz_drive.c).
- **The part for the chip** runs on a [simulated chip](../../tests/fake_chip.c), from its first register to a mirror on its mark. Twelve slips of the pen, each of which compiles without a warning, are all noticed. A wrong idea of the chip would not be.

## On the bench

Laser unplugged, supply limited to 1 A. A 3.3 V serial adapter goes on the pads TX, RX and GND. From step 4 on, one command does the work and keeps every report in a file:

```
python3 -m runtime steer /dev/ttyUSB0 --axis pan --free                            # names the middle of the travel
python3 -m runtime steer /dev/ttyUSB0 --axis pan --middle 1234 --to 10 -10 --log moves.csv
```

0. **Boot pin.** The encoder's third wire, PB8, is also the pin that can start the chip's own loader. [ST switches that off](https://community.st.com/stm32-mcus-boards-and-hardware-tools-26/normal-boot-when-boot0-pull-up-in-b-g431b-esc1-board-30606) on this board: `nSWBOOT0` = 0 and `nBOOT0` = 1. Read both with STM32CubeProgrammer before anything else.
1. **Pins, motor unplugged.** Oscilloscope on the three phases: 20 kHz, and never both transistors of one phase on. The gap between them should be about 0.8 µs. With a debugger, read `longest`: a step should take less than 7,200 cycles, half of its time.
2. **Pan sensor.** Turn the shaft by hand. The angle in the report follows, and the count of bad readings stays at zero for ten minutes. Then again with the motor running.
3. **Tilt sensor.** Program it first, on a table: it leaves its factory with one pulse a turn. [`python3 -m runtime tilt-encoder`](../../runtime/tilt_encoder.py) does it over the SPI port of a Raspberry Pi and says which wire goes where. Then one turn is 65,536 counts, and the zero pulse comes inside the mirror's travel.
4. **Bare motor.** It finds its magnets five times out of five, and the winding it reports is within 10% of a multimeter's.
5. **Middle of the travel.** With `--free`, turn the mirror by hand to both stops. It takes the mean.
6. **With the mirror.** Moves of 1°, 10° and 100°. Record the reports: they are the first real data for the simulation.
7. **Hold the mirror.** The motor lets go within half a second.
8. **Pull each wire,** one after the other: sensor, serial, supply. The mirror stops every time.

## Not known

- The motor's inductance, torque, detent and friction, and whether 5.57 Ω is from wire to wire. The simulation says where each of its figures comes from: `MOTOR` in [`runtime/drives.py`](../../runtime/drives.py).
- **The motor is sold for 2 or 3 cells, and the staff has 4.** The program never puts more than 3 V across a winding, so it should not mind. The insulation has not been asked.
- How fast the clock may go out through the board's own resistors. The program uses 1 MHz.
- Whether it is silent. 20 kHz is above hearing.
