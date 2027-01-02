# Camera ring firmware

Runs on the small processor in the camera ring, a XIAO RP2040. It reads eight distance sensors and tells the interlock board how near the nearest person is. It also passes on the motion sensor and switches the infrared lamps.

**Status: passes its tests on a computer. It has never run on the chip.** `ring.c` is tested with eight simulated sensors, and together with the interlock's own program. `port_rp2040/` has only been compiled, against the headers of Pico SDK 2.1.1 and ST's sensor driver 1.1.1.

**Without this program the staff never arms.** Silence, or fewer than eight sensors, reads as "somebody may be near".

| File | What it holds |
|---|---|
| `ring.c`, `.h` | The decisions. Plain C99, no hardware, no memory allocation |
| `port.h` | What a processor has to offer |
| `port_rp2040/` | The processor in the ring, and the hooks ST's driver asks for |
| `port_host/` | A processor made of memory, with sensors and a bus that take as long as real ones |

Frames have the same form as the interlock's: see [`link.h`](../interlock_mcu/link.h).

## How it works

- **Two loops on two cores.** Loading a sensor takes about two seconds. One core does that. The other never waits, so motion samples, lamps and the interlock's line go on.
- **All eight are ready after 18 seconds.** Each needs 84 kB of code at every start, and they load one after the other.
- **A new distance leaves within 87 ms** of somebody stepping near. Up to 67 of those are the sensor's own rhythm.
- **Old news is never sent as good news.** A sensor counts only if its last reading is less than 120 ms old. The interlock ignores the frame unless all eight count.
- **A silent sensor is loaded again,** at once the first time, then after 1, 2, 4 seconds and so on. The others are not blamed for the pause.
- **A doubtful reading counts if it stays.** The sensor marks measurements it does not trust. Those count when the same zone was in doubt in the reading before.
- **Lamps need asking.** They go out half a second after the computer's last request, and never burn more than 60% of the time.

## Sixteen zones, not sixty-four

The sensors can divide their view into 4 × 4 or 8 × 8 zones. The multiplexer between them and the processor allows 400 kHz. At 15 readings a second from eight sensors, 8 × 8 would fill 86% of that before the first question "is a reading ready?". 4 × 4 needs 35%. At 1 m a zone is then 20 cm wide, about a face.

## Seven more that look down, for a floor mirror

A floor mirror ([#88, #97](../../docs/NEAR_GROUND.md#a-floor-watch-for-the-staffs-foot)) lights the floor beside the staff's foot, where the eight sensors in the crown do not look. For it the program is built with `RING_FEET=7`: seven more sensors, in a band on the tube just below the cooling blades, 70 cm up and tipped 56° down, on a second switch at address 0x71 ([#101](https://github.com/mickdarling/technostaff/issues/101)). Built without, it is the program it was.

- **They look at the floor, so they always see something.** [`feet.h`](feet.h) holds what each zone sees of the empty floor and the dock, from `sim/foot_watch.py`. Whatever comes 100 mm nearer is somebody.
- **Where that somebody is.** A zone does not say where in it the thing is, so the program takes the one of its middle and corners that is nearest the staff, and then 150 mm nearer still, for a head that reaches in ahead of the body that the zone sees. That distance goes to the interlock with the crown's, and its 60 cm rule decides.
- **Fail dark.** One of these whose reading is old counts as somebody at the foot. So does a floor that is 250 mm farther than it should be: then the staff is not standing in its dock. And so does a zone that sees nothing twice running, or in the first reading after a start: there is always a floor to see, and what hides the floor hides a cat too. A covered window does that, and perhaps a very dark carpet, which the bench has to show.
- **The interlock is not changed.** It still counts the crown's eight.
- **The price:** all fifteen need 65% of the bus, and are ready after 34 seconds.

## Settings

| Setting | Value | Meaning |
|---|---:|---|
| `PERIOD_MS` | 67 | Between two readings of one sensor |
| `ASK_MS` | 55 | After a reading, leave the sensor alone for this long |
| `FRESH_MS` | 120 | An older reading counts as no answer |
| `SILENT_MS` | 400 | After this long without a reading, load the sensor again |
| `RETRY_MS` | 1,000 | First wait between two loads of the same sensor; doubles each time |
| `RETRY_MOST_MS` | 32,000 | Longest wait between two loads |
| `SEND_MS` | 20 | Between two frames to the interlock |
| `REPORT_MS` | 50 | Between two full reports to the computer |
| `LAMP_MS` | 500 | Lamps go out this long after the computer last asked for them |
| `LAMP_MOST` | 60 | Brightest the lamps may be set, in percent |
| `STALL_MS` | 5,000 | A sensor core that hangs this long restarts the processor |
| `FOOT_MARGIN_MM` | 100 | Floor watch: this much nearer than the empty floor is somebody |
| `FOOT_AHEAD_MM` | 150 | Floor watch: report them this much nearer, for a head in front of the body |
| `FOOT_SLACK_MM` | 250 | Floor watch: this much farther than the floor means the staff is not in its dock |

## Build it

1. Install the [Pico SDK](https://github.com/raspberrypi/pico-sdk) and `arm-none-eabi-gcc`.
2. Get ST's driver, [STSW-IMG023](https://www.st.com/en/embedded-software/stsw-img023.html). It is not stored here. ST offers it under the BSD 3-clause licence or its own, at your choice.
3. In `port_rp2040/`, run `cmake -B build -DULD=/path/to/VL53L5CX_ULD_API`, then `cmake --build build`.
4. Hold the board's BOOT button while plugging it in, and copy `build/ring_node.uf2` to the drive that appears.

## To prove on the bench

1. All eight sensors load, and how long that takes.
2. Pull one sensor's plug: the report names it within 0.2 seconds, and the interlock goes dark.
3. Hold a hand at 0.5 m in front of each sensor in turn. Then a dark coat, which reflects little infrared.
4. The sensors behind their cones do not see the cones themselves. If they do, ST's crosstalk calibration is needed.
5. Motion samples arrive 416 times a second while a sensor loads.
6. With a floor mirror: stand the staff in its dock on a wooden floor, on tile, and on a dark carpet. Every zone of the floor watch reads within 100 mm of `feet.h`. Cover one corner of each window with a card: the right zone changes.
7. A black cat, or a dark bag of the size of one, beside the staff in daylight: the light goes out.
