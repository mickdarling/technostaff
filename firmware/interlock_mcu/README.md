# Laser interlock firmware

Decides, once a millisecond, whether the projector may have power. Anything it does not like opens two switches. If that does not help, it turns the whole staff off.

**Status: passes its tests on a computer. It has never run on the chip.** The logic (`interlock_fsm.c`) is tested against every fault in the table below. The part that touches the chip (`port_stm32g431/`) only compiles. Its register settings were typed from ST's manuals and have to be proved on the bench, with the laser unplugged.

**What it cannot do.** A beam that stops moving passes the Class 2 limit in about a microsecond. This program needs one or two thousand. Only the OD 0.5 filter and the projector's own circuits are in time for that. See [ARCHITECTURE.md](../../docs/ARCHITECTURE.md#33-layers-of-protection-in-order-of-trust).

| File | What it holds |
|---|---|
| `interlock_fsm.c`, `.h` | The decisions. Plain C99, no hardware, no memory allocation |
| `motion.c` | What to say to the motion sensor: its settings, its self-test, its axes |
| `sense.c` | Photodiode pulses into gaps, thermistor readings into degrees |
| `link.c` | Frames on the two serial lines |
| `main.c`, `board.h` | The loop, and what a board has to offer it |
| `port_stm32g431/` | The controller on the interlock board |
| `port_host/` | A board made of memory, for the tests and the simulated staff |

`make` checks the code on this computer. `make target` builds `interlock.bin` and needs `arm-none-eabi-gcc`. `make flash` copies it to the board. **Shut Linux down first:** while the chip is being loaded, nobody holds the staff's main supply, and it goes.

## States

```text
start -> safe -> prove -> warm -> lit <-> hold
          |  ^                      \       /
          v  |                       fault
         proof                     halt (from anywhere: key off, battery flat, Linux closing down)
```

- **safe.** Laser off. Waits for the key to go from *run* to *arm*. A key already on *arm* at power-up does nothing, and neither does one that gets there within the first second, while the motion sensor still tests itself. Whoever turns the key stands within reach of the staff, so within the 0.6 m where nobody may be. The board gives them 15 seconds to step back. After that the key has to be turned again.
- **prove.** Works the switch and the relay one at a time and looks for one that is stuck. Until its last step, the projector's line never has a voltage.
- **warm.** Supply on. Waits up to 15 seconds for a steady scan on both photodiodes.
- **lit.** Everything in the table is watched.
- **hold.** The picture must be black, and light returns by itself after half a second of good data. If the photodiodes still see light after 70 ms, that is a fault.
- **proof.** If someone tries to arm with the cover off or the stop button in, the board uses the moment to test that this contact blocks the switch by itself. The relay stays open.
- **halt.** Laser off at once. The main supply stays up until Linux has gone silent, or for 25 seconds. Then the staff is dead until the key has been to *off* and back.

## The main supply

The key only starts it, with one pulse. From then on this program holds it with pin D3, so it can also end it ([why, and how fast](../../docs/ELECTRICAL_AND_HARNESS.md#2-power)). Three things make it do so:

- **halt** has run its course, as above.
- **The battery is flat:** under 11.2 V for ten seconds. That leads to *halt*, whatever the key says, with the fault `BATTERY` as the reason.
- **The laser's line is live, though both switches were told to open.** That is the fault `SUPPLY_STUCK`, and two parts have failed. The program waits 0.17 seconds in all, for the line to empty and for a reading to repeat itself. Then it lets go at once, without asking Linux.

**After a power cut it holds nothing until the key has been on for 50 ms.** The key's pulse lasts at least 295 ms, so there is time. Without this rule, two things could switch the staff on by themselves: the last bounce of a supply that has just been let go, and a USB cable plugged into the controller with the key on *off*. After a mere reset, by the watchdog for one, the program holds at once. The chip keeps a record of what started it (`RCC_CSR`, bit 27).

## Faults

Times are from the event to both outputs off. The projector's supply is gone about 2 ms after that. If only the relay works, it takes about 24 ms.

*Key* means: remove the cause, turn the key to *run*, then to *arm*. *Power off* means the board does not trust itself until it has restarted.

| Fault | Meaning | Within, ms | Cleared by |
|---|---|---|---|
| `CONFIG` | Settings outside their limits | 1 | Power off |
| `CORRUPT` | State word damaged | 1 | Power off |
| `TICK` | Main loop ran late | 10 | Key |
| `SUPPLY_STUCK` | Laser supply present with everything switched off | 172 | Power off |
| `SWITCH_STUCK` | Solid-state switch does not open | 172 | Power off |
| `RELAY_STUCK` | Relay does not let go | 152 | Power off |
| `GATE_STUCK` | Open cover or stop button does not block the switch by itself | 41 | Power off |
| `STOP` | Stop button | 2 | Key |
| `STOP_PAIR` | The two stop contacts disagree | 23 | Key |
| `COVER` | Head cover open | 2 | Key |
| `FILTER` | Filter not in place | 2 | Key |
| `BEAM_STUCK` | Light on a photodiode without a break: the beam may be standing still | 2 | Key |
| `BEAM_GAP` | Scan rhythm lost | 7 | Key |
| `BEAM_RATE` | Scan rhythm wrong | 36 | Key |
| `NOT_DARK` | Picture still lit after darkness was ordered | 72 | Key |
| `NO_BEAM` | Projector never started to scan | while arming | Key |
| `HEARTBEAT` | Computer silent, or answering wrongly | 17 | Key |
| `MASK` | No new face mask for too long | 1002 | Key |
| `NODE` | Distance sensors silent | 2002 | Key |
| `LEAN` | Staff leaning too far | 32 | Key |
| `FALL` | Staff falling | 52 | Key |
| `MOTION` | Motion sensor silent, frozen or out of tune | 107 | Key |
| `POWER` | Power monitor silent | 102 | Key |
| `CURRENT` | Projector draws too much | 32 | Key |
| `HOT` | Battery or head too hot | 1002 | Key |
| `THERMISTOR` | Temperature sensor open or shorted | 1002 | Key |
| `BATTERY` | Battery empty | 2012 | Key |
| `RELAY_DEAD` | Relay does not pull in | while arming | Key |
| `NO_SUPPLY` | Laser supply does not come up | while arming | Key |
| `MIRROR` | Steered mirror outside the angles its face mask was made for | 3 | Key |
| `MIRROR_SILENT` | The mirror's own angle sensors silent | 8 | Key |
| `MIRROR_FROZEN` | The mirror's own angle sensors frozen | 502 | Key |
| `SWING` | Staff held level, and turning too fast | 42 | Key |
| `GRIP` | The two contacts of the grip switch disagree | 113 | Key |
| `AIM` | Crown mirror not where the computer's face masks expect it | 13 | Key |
| `AIM_SILENT` | Grip switch and the mirror's resting place silent | 62 | Key |

The three with `MIRROR` exist only for [a projector behind a steered mirror](#a-steered-mirror), and the last four only for [a staff that may be held level](#held-level-like-a-flashlight). The Gen 1 staff is neither.

One gap is known, and Gen 1 lives with it. If the key's *arm* contact welds, turning the key back to *run* does not stop the laser. *Off* and the stop button do. See [ELECTRICAL_AND_HARNESS.md](../../docs/ELECTRICAL_AND_HARNESS.md#1-the-laser-chain).

## The computer's part

Every 5 ms the board sends its state and a number. The computer has to answer with a sum made from that number and the count of face masks computed so far. A last message sent again and again cannot do that. After 15 ms without a right answer the laser is off.

Linux is not a real-time system and may pause a large program for longer than 15 ms. So a [small program](../../runtime/heartbeat_c/heartbeat.h) gives the answers, with priority over everything else and a processor core to itself. It does not hide a picture program that hangs:

- It makes up no masks. It passes on the number and the true age of the last one.
- When the picture program has written nothing for 50 ms, it orders black.
- If the picture does not go black within 70 ms, the laser is cut. That is 120 ms after the hang.

**The price:** without the small program, a hang would cut the laser after 15 ms. With it, the mask on the wall can be up to 220 ms old when the light goes, counted from its camera frame: 150 ms until the board orders black, 70 ms to obey. That is the limit for every other delay too.

It has run on a desktop computer against the simulated board, never on the staff's. Whether it keeps up for an hour at full load is bench test E12.

## Leaning and falling

An accelerometer alone cannot tell a lean from a push. In this staff it was wrong both ways:

- **A falling staff feels only 65% of its lean,** because it hurries after its own weight. The light went out at 28° to 32°, and not at the 12° that the setting says.
- **A nudged staff feels ten times its lean,** because the sensor is shaken to and fro. Rocking by 3° in the dock put the light out. So did walking with the staff.

So the board has a gyroscope as well. It turns the sense of "up" from reading to reading. The accelerometer only pulls that straight, over two seconds, and so finds how far the gyroscope's zero is off. This is what the program now makes of fourteen simulated motions:

| The staff | | Light | True lean when it is gone | Fault |
|---|---|---|---:|---|
| topples from upright | let go at 0.5°, foot stays | off after 1.46 s | 14° | `LEAN` |
| is knocked over | 57° a second to begin with | off after 0.22 s | 14° | `LEAN` |
| slides away | smooth floor, let go at 3° | off after 0.43 s | 14° | `LEAN` |
| goes over with its dock | a hard push at shoulder height | off after 0.17 s | 13° | `LEAN` |
| is dropped | 0.4 m, onto a cushion | off after 0.04 s | 0° | `FALL` |
| is leaned over slowly | 20° in 3 s, by hand | off after 1.73 s | 12° | `LEAN` |
| stands in its dock | sways by 0.35° | stays on | – |  |
| is nudged a little | rocks by 1° | stays on | – |  |
| is nudged hard | rocks by 3° | stays on | – |  |
| is knocked with a ring | 6 g for 5 ms | stays on | – |  |
| is set down | 5 g, then rocks by 1° | stays on | – |  |
| is leaned a little | 8° in 1 s, by hand | stays on | – |  |
| is turned by hand | once round in a second | stays on | – |  |
| is carried upright | walking, swings by 5° | stays on | – |  |

`python3 -m runtime lean-watch` makes this table.

**Real motion can be recorded and played back.** The board sends every reading to the computer, 200 a second. `python3 -m runtime watch-board PORT --log FILE` writes them down, and `lean-watch --log FILE` plays them through this program and lists every moment when the light would have gone. That is bench test E27.

**It needs five seconds after power comes** to learn the gyroscope's zero. In the first two its lean can be wrong by up to 2°.

**If the sensor breaks:**

- **Silent, or always the same numbers:** the light is off within 107 ms.
- **Deaf,** with numbers that still tremble: at every start the sensor has to push its own gyroscope, and the answer has to be right on all three axes. Otherwise nobody can arm. The same happens after a dip in its supply.
- **Zero off by more than 5° a second:** `MOTION`, and no arming. A good sensor is within 1° or 2°.
- **Deaf only later, with the light on:** this one stays hidden until the next start. If the staff also falls, the accelerometer's own limit of 25° still cuts the light, but late, at a true lean of 26° to 52°.

**Limits.** All of this is calculated. The falls are those of a stiff staff on a hard floor, and no real one has been recorded. The staff may rock by 4° in its dock. A shove that rocks it by 6° puts the light out. Someone who swings it by more than 12° while walking gets no light either, and that is meant.

## A steered mirror

A second, narrow projector can [throw its picture at a mirror](../../docs/FOVEATED_PROJECTION.md) that carries it to where somebody looks. Its picture leaves the eyes dark at some angles of the glass and not at others. So a mirror that sticks, slips or runs away is a danger that no camera sees in time.

Such a projector gets an interlock board of its own, with this program built as `make target MIRROR_AXES=2`. Then:

- **The computer says where the glass may be.** Every heartbeat carries the middle and the width of that range for both axes. It is the range where [no picture on the wall can reach an eye](../../mapping/mirror_window.py). A heartbeat without it counts as silence. So does one *with* it on a board that knows of no mirror.
- **The board looks for itself,** a thousand times a second, with two sensors on the glass. The drive has others, on the motors. A slipped coupling or a lying sensor makes the two disagree.
- **It looks 4 ms ahead.** A glass that will have left its range by then counts as outside already.
- **Before every arming the glass swings in the dark,** 6° on each axis, inside a narrow range that moves along with it. A sensor that is loose, swapped or runs the wrong way cannot follow, and the laser does not start.

`python3 -m runtime mirror-watch` breaks the mirror in nine ways and measures how far it gets. The worst is a drive that runs away. In 500 tries, at random moments, the light was off before the glass was 2.3° outside its range. 2.5° are kept free for that.

**Not there yet:** the two sensors, and a small processor that reads them. Every pin of the interlock's controller is taken, so their readings have to come in on the camera ring's line. No board for that is drawn, no part ordered and no such mirror built. The board also expects a scanning laser. A lamp or chip projector would need other limits for the two photodiodes.

## Held level, like a flashlight

A [crown with a hole in its top](../../docs/AXIAL_FLASHLIGHT_MODE.md) can shine straight out along the staff. To aim it, somebody has to hold the staff level, and there the 12° rule would cut the light at once. With `make target AIM_MODE=1` the staff may lean by more than 12°, **but only while all of this is true:**

- **A hand holds the grip switch.** It has three positions: let go, held, clenched. Only the middle one closes its two contacts. It has to have been held for 0.3 s, and it has to have been seen open since the key was turned, so tape does not help.
- **The mirror stands beside the beam,** folded back, and its ring turned to the front or the back. Two unlike ways have to say so: magnets at the resting place, and the angle sensors of both axes. And the computer has to say that its face masks are for light that goes straight out.
- **The staff has its weight:** more than 0.7 g. The old limit of 0.4 g holds everywhere.
- **It turns by less than 90° a second** across its own axis. Turning about that axis does not move the light and does not count.
- **The gyroscope and the weight agree** on which way is up, within 25°.
- **It points no more than 30° below level.**

| What happens | What the board does |
|---|---|
| The hand opens, and the staff stays calm | Black at once, supply on. It lights again half a second after the hand is back. After 10 s: `LEAN` |
| The hand opens, and the staff falls or swings | Black at once, then `FALL` or `SWING` |
| The switch sticks, and the staff falls or swings | `FALL` or `SWING` |
| Nobody ever held the switch | The 12° rule, as on every staff |

This is what the program makes of simulated motions. In the last four, two things fail at once: the hand has lost the staff, and the switch does not open.

| The staff | | Light | Turned by then | Supply | Why |
|---|---|---|---:|---|---|
| shines at the ceiling from its dock | nobody holds it | stays on | – | stays on |  |
| is held level | trembles, wanders by 3° | stays on | – | stays on |  |
| is raised to the ceiling | 85° in 2 s | stays on | – | stays on |  |
| is aimed at something else | 15° in 0.5 s | stays on | – | stays on |  |
| sweeps along a wall | 60° a second | stays on | – | stays on |  |
| is carried level | walking, nods by 3° | stays on | – | stays on |  |
| is knocked with a ring, level | 6 g for 5 ms | stays on | – | stays on |  |
| is let go and held again | hand open for 2 s, the staff lies on an arm | gone after 1.04 s, then back | 2° | stays on | `grip` |
| falls out of both hands | from level | gone after 0.04 s | 0° | off after 0.04 s | `FALL` |
| is knocked out of the hands | 230° a second | gone after 0.03 s | 8° | off after 0.03 s | `SWING` |
| slips from the front hand | swings down about the rear one | gone after 0.06 s | 1° | off after 0.28 s | `SWING` |
| slips from the rear hand | swings up about the front one | gone after 0.04 s | 0° | off after 0.04 s | `FALL` |
| goes down with its holder | a stumble, the hand clenches | gone after 0.24 s | 15° | off after 0.34 s | `FALL` |
| points at the floor | 45° below level, in 2 s | gone after 1.24 s | 31° | off after 1.24 s | `LEAN` |
| is swung about | 150° a second | gone after 0.33 s | 0° | off after 0.33 s | `SWING` |
| loses its mirror | it leaves its rest after 0.5 s | gone after 0.51 s | 3° | off after 0.51 s | `AIM` |
| topples, and nobody holds it | let go at 0.5° | gone after 1.45 s | 13° | off after 1.45 s | `LEAN` |
| leans with its switch taped down | 20° in 3 s | gone after 1.73 s | 12° | off after 1.73 s | `LEAN` |
| falls out of both hands, switch stuck | two things fail | gone after 0.04 s | 0° | off after 0.04 s | `FALL` |
| slips from the front hand, switch stuck | two things fail | gone after 0.28 s | 14° | off after 0.28 s | `SWING` |
| goes down with its holder, switch held | two things fail | gone after 0.34 s | 22° | off after 0.34 s | `FALL` |
| topples with its switch stuck | two things fail | gone after 1.81 s | 36° | off after 1.81 s | `SWING` |

`python3 -m runtime flashlight-watch` makes this table.

**Nearness is measured straight ahead in this mode.** The eight sensors round the crown see only the person who holds it. One more on top looks where the light goes, and nobody may be nearer than 0.6 m there.

**The staff is armed upright.** A level staff with its light off has no leave to lean, so the key does nothing there.

**Limits:**

- **Lower it in two seconds, not in one.** Going from upright to level in one second passes 90° a second and ends in `SWING`.
- **A staff that topples from its dock with its switch stuck closed** goes dark only at a lean of about 36°, not at 14°.
- **One processor passes everything on,** the camera ring's. If it hangs or its line breaks, the light goes within 62 ms. If it lies about the switch, only the motion rules are left.
- **Nothing of this is built.** There is no switch, no magnet and no sensor on top, the camera ring's program does not send the message yet, and no real hand has been measured. The motions are made up.

## Settings

A setting outside its limits stops the board at power-up. The limits belong to the safety case.

| Setting | Least | Usual | Most | Meaning |
|---|---|---|---|---|
| `heartbeat_ms` | 8 | **15** | 19 | Silence allowed from the computer |
| `mask_ms` | 50 | **150** | 150 | Oldest face mask that may be shown |
| `mask_lost_ms` | 200 | **1,000** | 1,000 | After this long without a new mask, latch off |
| `dark_ms` | 40 | **70** | 100 | Time for the picture to go black when ordered |
| `clear_ms` | 500 | **500** | 60,000 | Good data needed before light returns |
| `hold_max_ms` | 1,000 | **60,000** | 300,000 | Longest wait in the dark before the supply is cut |
| `arm_wait_ms` | 0 | **15,000** | 30,000 | Time for whoever turned the key to step back |
| `near_mm` | 600 | **600** | 5,000 | Nearest anyone may be |
| `node_ms` | 40 | **200** | 200 | Oldest distance reading that counts |
| `node_lost_ms` | 200 | **2,000** | 2,000 | After this long without a distance, latch off |
| `gap_us` | 3,300 | **4,500** | 6,000 | Longest gap in the scan rhythm; the gap between frames is about 3100 |
| `stuck_us` | 50 | **200** | 500 | Longest unbroken light on a photodiode |
| `edges_min` | 250 | **300** | 2,000 | Fewest photodiode pulses in 17 ms |
| `edges_max` | 400 | **1,600** | 4,000 | Most photodiode pulses in 17 ms |
| `rate_percent` | 5 | **15** | 25 | Change allowed from the rate learned at the start |
| `boot_ms` | 1,000 | **15,000** | 30,000 | Time for the projector to start scanning |
| `wake_ms` | 50 | **300** | 500 | Time for light to return after a hold |
| `steady_ms` | 100 | **200** | 2,000 | Steady rhythm needed before the scan is trusted |
| `lean_cos2_ppm` | 956,773 | **956,773** | 999,000 | Cosine squared of the greatest lean, 12 degrees, in millionths |
| `lean_ms` | 10 | **20** | 100 | How long a lean has to last |
| `felt_cos2_ppm` | 821,394 | **821,394** | 956,773 | The same for the accelerometer alone, 25 degrees |
| `felt_ms` | 50 | **100** | 200 | How long that has to last |
| `fall_counts` | 1,000 | **1,640** | 2,500 | Acceleration below this is a fall; 4096 is 1 g |
| `fall_ms` | 20 | **40** | 80 | How long a fall has to last |
| `motion_ms` | 20 | **100** | 100 | Silence allowed from the motion sensor |
| `power_ms` | 20 | **100** | 200 | Silence allowed from the power monitor |
| `laser_ma` | 300 | **1,000** | 1,500 | Greatest supply current, at battery voltage |
| `hot_dc` | 300 | **600** | 600 | Greatest temperature, in tenths of a degree Celsius |
| `pack_mv` | 11,000 | **11,600** | 13,000 | Battery counts as empty below this |
| `flat_mv` | 10,400 | **11,200** | 11,600 | Below this the staff turns itself off, whatever the key says |
| `halt_ms` | 2,000 | **25,000** | 60,000 | Longest time the supply is held up for Linux |
| `mirror_axes` | 0 | **0** | 2 | Axes of a steered mirror to watch; 0 without one |
| `mirror_ms` | 2 | **5** | 10 | Silence allowed from the mirror's own sensors |
| `mirror_lead_ms` | 0 | **4** | 5 | How far ahead the glass's turning is followed |
| `mirror_wide` | 182 | **4,551** | 6,372 | The most the computer may allow the glass to either side; 182 is one degree |
| `mirror_swing` | 546 | **1,092** | 3,640 | How far each axis has to turn in the dark before the laser starts |
| `aim_mode` | 0 | **0** | 1 | 1 for a staff that may be held level and shine straight ahead |
| `aim_ms` | 20 | **60** | 100 | Silence allowed from the grip switch and the mirror's resting place |
| `grip_ms` | 200 | **300** | 2,000 | How long the grip switch has to be held before the staff may lean |
| `regrip_ms` | 0 | **10,000** | 30,000 | How long a level staff may wait in the dark for the grip switch |
| `dip_sin2_ppm` | 0 | **250,000** | 500,000 | Sine squared of how far below level it may point, 30 degrees, in millionths |
| `swing_counts` | 2,857 | **5,143** | 6,857 | Fastest turn while it leans, 90 degrees a second |
| `swing_ms` | 10 | **30** | 100 | How long that has to last |
| `weight_counts` | 2,048 | **2,867** | 3,482 | Acceleration below this, while it leans, is a fall; 4096 is 1 g |
| `weight_ms` | 20 | **40** | 80 | How long that fall has to last |

## Prepare the controller board

The NUCLEO-G431KB leaves the factory with seven solder bridges in the wrong position for this pin map ([ST UM2397](https://www.st.com/resource/en/user_manual/um2397-stm32g4-nucleo32-board-mb1430-stmicroelectronics.pdf), table 9).

| Bridge | Change | Because |
|---|---|---|
| SB8, SB11 | Close | D7 and D8 do not reach the header otherwise |
| SB14 | Close | The same for A2 |
| SB2, SB3 | Open | They join A4 and A5 to the I²C pins |
| SB1, SB12 | Open | They join A7 and A2 to the USB link |

Forgetting one is safe but annoying: the board refuses to arm.
