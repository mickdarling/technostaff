# The program on the staff's computer

It runs from start to finish today, but only on a simulated staff. **There is one driver for real hardware**, the serial
line to the interlock board, and it has never seen a wire. The others wait for hardware to write them against. Everything
that touches a part goes through one interface in `hal.py`.

```
python3 -m runtime preflight                   may the staff be used today?
python3 -m runtime selftest                    works every part once, laser off
python3 -m runtime calibrate                   scans the room, stores a profile
python3 -m runtime run-mock --seconds 5        a reader and a walker in the room; prints what happened
python3 -m runtime bench-protocol              the hand tests with their pass marks
python3 -m runtime mindscope                   the operator's screen
python3 -m runtime watch-board /dev/ttyUSB0    shows what a real interlock board thinks; --log FILE keeps its motion
python3 -m runtime steer /dev/ttyUSB0 --axis pan --to 10 -10    moves one real motor on the bench, and times it
python3 -m runtime tilt-encoder /dev/spidev0.0 programs the tilt axis's angle sensor, before it is built in
python3 -m runtime mirror-watch                breaks a steered mirror in every way, and times the interlock
python3 -m runtime lean-watch                  lets the staff fall, bumps into it, and looks at what the interlock does
python3 -m runtime flashlight-watch            aims a staff that is held level, drops it, and looks at the interlock
python3 -m runtime picture                     draws what the simulated staff projects, into out/picture.png
make -C runtime/heartbeat_c                    builds the program that answers the board; `make install` on the staff only
```

Profile and bench results go to `out/runtime`; `--store FOLDER` before the command changes that. `--seed N` gives another
staff, with other building errors, sway and noise. `--crown still` puts on the [open crown](../docs/OPEN_CROWN.md), whose
projector does not turn.

| Module | What it does |
|---|---|
| `hal.py` | One small interface for each part, and `mock_staff()` |
| `mock.py` | The simulated staff: a wrongly built one that sways, in a room with people. It follows every real light ray and measures how close it comes to a head |
| `board.py`, `firmware.py` | The simulated interlock board. It runs the real C program from `firmware/interlock_mcu` |
| `link.py` | Messages between the computer and the board |
| `serial_line.py` | The real serial port, and the bench tool that watches the board through it |
| `drives.py`, `steer.py` | The [two motor drivers](../firmware/motor_drive/README.md): the real driver behind `hal.Gimbal`, both boards on simulated motors, and the bench tool |
| `tilt_encoder.py` | Sets that sensor's resolution and zero pulse for good, over the SPI port of a Raspberry Pi |
| `heartbeat.py`, `heartbeat_c/` | A small C program that answers the board while the main loop is busy, and the memory they share |
| `system.py` | The main loop: answers the board every 5 ms, makes a picture 60 times a second, looks at heat and battery 10 times a second |
| `projection_engine.py` | Sway correction, the view for each person or for a film camera, sharing the wall between people, dark masks round heads |
| `edge_strip.py` | The lit strip by which the interlock board sees the scan: at the end of each line that no head hides |
| `picture/` | The program that draws: four small shaders, and a second look at every finished picture. See [below](#the-program-that-draws) |
| `calibration_pipeline.py` | Start-up test, room scan, solution, stored profile. A profile that is damaged, old, simulated or from another staff is refused |
| `thermal_power.py` | Charge, heat, dock. Does less when parts get warm, stops before the board has to |
| `bench.py` | The hand tests in five stages and the record of their results |

## What it does not do

- **It is not the safety system.** The filter keeps the light within Class 2, by calculation until someone measures it. The
  interlock board cuts the laser. The masks here keep light out of people's eyes for comfort, and as a second line.
- **Nobody knows yet whether it is fast enough for the real staff.** A picture is due every 16.7 ms. With the shaders in
  `picture/`, Python needs 1 to 2 ms for it on a fast laptop, also while the mirror turns. The staff's computer is several
  times slower. Without the shaders the engine works out coarse tiles as well, and that takes up to 25 ms.
- **One loop here, three programs there.** Linux may pause any program for longer than the 15 ms that the board waits. So
  the answer to the board has [a program of its own](heartbeat_c/main.c) with real-time priority. In the simulation it
  carries the light through a pause of 40 ms that would otherwise cut the laser. On the staff's computer it has never run;
  that is bench test E12. Pictures and slow work still share one loop.
- **It draws one plain scene only,** a hall behind the wall, and only on a laptop so far.

## The program that draws

![The hall behind the wall, drawn for one person. On the left the thin strip for the photodiodes. It is a little crooked because the staff leans, and on the wall it is straight](../docs/figures/drawn_hall.png)

`python3 -m runtime picture` made this one. On a desktop it needs [moderngl](../docs/THIRD_PARTY_LICENSES.md) and OpenGL
3.3. On a Raspberry Pi it needs no package: `--by es` goes straight to the OpenGL ES library of the system. For each picture the engine hands over an `Order`: the staff's lean, the mirror, the walls, the people. From
that, four shaders draw:

1. **The mask.** For each square of 8 × 8 pixels: would its light go near a head, a door or a window, or not leave the crown?
2. **The scene.** For each pixel: where on which wall it lands, whose eyes that place is drawn for, and what they would see
   through it. It knows nothing about heads.
3. **The last step.** Scene times mask, and the strip for the photodiodes. No scene can get past it.
4. **The small copy.** The brightest pixel of every square.

Then the processor looks at the small copy. It puts every head into the picture by another way of calculating, and if
anything is lit there, the picture stays black. The same happens if the strip is missing, if a step did not run, if the
graphics driver fails, or if a picture takes longer than 12 ms. The masks allow for what a head can move in that time. The board is told, so the laser goes off without a fault and comes back once the pictures are right.
In the simulation the judge follows the light of the cells that were really drawn.

**What has been checked.** The scene agrees with a reference that follows each ray over the mirror, pixel for pixel and
within half a pixel at edges, on 15 made-up and 8 recorded poses. The mask agrees with the engine's own. Leaving out a
head, a mask from an earlier picture, a mirror that is 4° off and a scene that lights everything are all caught. OpenGL ES
draws the same pictures, tried with the driver ANGLE on a Mac.

**What has not.** The program has never run on the staff's computer, and the last step onto its video output is not written.
A count of the compiled shaders' arithmetic gives about 360 operations for a pixel at full detail and 130 at half. If 30%
of the CM5's peak can be used, as [the plan assumes](../docs/HOLODECK_PARALLAX.md#7-the-computer), that is 14 ms and 5 ms
for a picture. So plan with `--detail 2`. Bench test R21 measures it, and any Raspberry Pi 5 will do for that:

```
sudo apt install libegl1 libgles2
python3 -m runtime picture --by es --detail 2 --time 500
```

It has to name "V3D", the Pi's graphics unit. If it names "llvmpipe", the processor did the drawing, and the time means
nothing.
