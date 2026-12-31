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
| `calibration_pipeline.py` | Start-up test, room scan, solution, stored profile. A profile that is damaged, old, simulated or from another staff is refused |
| `thermal_power.py` | Charge, heat, dock. Does less when parts get warm, stops before the board has to |
| `bench.py` | The hand tests in five stages and the record of their results |

## What it does not do

- **It is not the safety system.** The filter keeps the light within Class 2, by calculation until someone measures it. The
  interlock board cuts the laser. The masks here keep light out of people's eyes for comfort, and as a second line.
- **It is not fast enough for the real staff.** Python takes about 25 ms for one picture on a laptop's slow cores, and a
  picture is due every 16.7 ms. `projection_engine.py` says what to compute, and is the reference for the version in C++ and
  shaders. `to_json` writes exactly what that version has to receive.
- **One loop here, three programs there.** Linux may pause any program for longer than the 15 ms that the board waits. So
  the answer to the board has [a program of its own](heartbeat_c/main.c) with real-time priority. In the simulation it
  carries the light through a pause of 40 ms that would otherwise cut the laser. On the staff's computer it has never run;
  that is bench test E12. Pictures and slow work still share one loop.
- **It draws no scene.** Each picture is a list: which view, which matrix, how bright, for each tile. What is shown there
  comes from a scene program that does not exist yet.
