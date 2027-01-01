# Weekend living-room demo, on one page

**In short:** projector on a stand, webcam under the picture, sofa behind both. Four pieces of tape, six commands, about two hours. Then the wall is a window: lean left and you see more of the right side. Buy the [small cart](../procurement/TIERS_SML.md) ($807), or borrow any projector you can switch to a plain, uncorrected picture.

> **Status:** the program runs from end to end in a made-up room. Nobody has pointed it at a real wall yet, so expect to adjust things.

## Tonight, with nothing bought

You need Python 3.11 or later, and on a Mac macOS 15 or later.

```
python3 -m venv .venv && source .venv/bin/activate
python -m pip install -r mapping/requirements-live.txt    # OpenCV and NumPy, exact versions
python -m pip install -r mapping/requirements-card.txt    # optional: the graphics card draws, sharper and sooner
python -m demos.living_room_demo models                   # the face finder, 0.2 MB, once
python -m demos.living_room_demo simulate --film          # look at out/demo; --film needs ffmpeg
```

## Set it up

```
        wall │                                                      side view
             │ ▒ 1.96 m  ─ ─ ─ ─ ─ ─ ─ _
             │ ▒ picture 1.70 × 0.96 m       ─ ─ ─ ─ _                eyes
             │ ▒ 1.00 m  ─ ─ ─ ─ ─ ─ ─ ─ ─ ─ ─ ─ ─ ─ ─ ▐█ lens        ◉ 1.15 m
             │     ▪ webcam 0.80 m                      ▐█ 0.80 m   ▟██ sofa
        ─────┴─────┴────────────────────────────────────┴───────────┴────
             0    0.40 m                              2.70 m      3.30 m
```

1. **Tape four marks on the wall,** 1.70 m apart across and 0.96 m up, the lower two 1.00 m above the floor. Check that both diagonals are 1.95 m.
2. **Projector** on its stand, opposite the middle of the marks: lens 2.70 m from the wall and 0.80 m above the floor. Level it. Switch **keystone off, game mode on, eco mode on**. Connect it as a *second* display, not as a mirror of the first, at 1920 × 1080.
3. **Webcam** on its mini tripod, 0.40 m in front of the wall, under the middle of the picture, 0.80 m up. It faces the sofa.
4. **Sofa behind the projector,** so that nobody sits in the beam.
5. **A small lamp beside the sofa.** It lights your face, not the wall. In the dark the webcam loses you.
6. **The black foam board within reach.** It is the off switch: hold it in front of the lens, for seconds.

**Read the label on the projector now.** Go on only if it says Class 1, Class 2 or Risk Group 0, 1 or 2. Nobody stares into the lens, and small children stay out of the beam.

## Run it

```
python -m demos.living_room_demo new --tier small    # writes room.json with the numbers above
python -m demos.living_room_demo doctor              # says what is missing
python -m demos.living_room_demo align               # arrow keys: move a cross onto each mark
python -m demos.living_room_demo check               # the lines must be 10 cm apart: use a tape measure
python -m demos.living_room_demo stand --at 0.35,3.2,0.60 --at 1.35,3.6,0.60
python -m demos.living_room_demo run
```

- **After `new`,** measure where the lens, the webcam and the sofa really stand and correct them in `room.json`. Every place is *right of the lower left mark, out from the wall, up from the lower marks*, in metres. If the wrong camera opens, change its `"index"` to 1.
- **`stand`** finds out which way the webcam faces. Stand on two spots, tell it where your *eyes* are, look at the webcam. The 0.60 is for eyes 1.60 m above the floor.
- **A Mac asks once** whether the terminal may use the camera. Say yes and start the command again.
- **While it runs:** `Space` holds the picture still, so you see what the tracking is for. `s` draws only one spot in full detail, `g` changes what steers that spot. `Escape` ends it.

## Better, when it works

| To get | Do |
|---|---|
| Less lag | Turn the webcam to the wall, run `lag`, turn it back. It measures the delay, and the program stops allowing 30 ms for not knowing it |
| Corners by camera, not by hand | `tags`, print the four pages at 100 %, tape them to the marks, then `scan` with a second webcam beside the projector |
| Dark patches for people in the beam | Leave that second webcam there and set `"guard": "webcam"` |
| Your laptop's own camera | Laptop under the picture, facing the sofa, screen dimmed, `"tracker": "webcam"` and `"rate": 30` |
| A film of it | `run --film demo.mp4` |
| Your distance right without measuring your face | A second webcam half a metre beside the first, a `"second"` entry under `"eye_camera"`, `"tracker": "webcam pair"`, then `stand` |
| A faster camera later | One word, and its picture size: `"tracker": "global shutter"`, `"stereo camera"` or `"infrared"` |
| The two-projector version | `foveate` shows it in simulation; [how to build it](TWO_PROJECTORS.md) |

## If it looks wrong

| You see | It is probably |
|---|---|
| The program's window on your own screen | Displays are mirrored, or it chose wrongly: `doctor` lists them, `--display 1` picks one |
| Lines in `check` too close or too far apart | A mark is off, or keystone is still on |
| The window moves the wrong way, or far too much | The webcam's place in `room.json`, or `stand` was skipped |
| It swims behind your head | Game mode is off, or `lag` has not been run |
| It jumps back to the middle | Your face is lost: more light on it, or come nearer than 5 m. Within about 2 m you are too tall for a webcam below the picture: step back, or put it above |
| A dark person in the picture | Your own shadow: you stand between the lens and the wall. Go behind the projector, or beside its light |
| Only one of two people sees it right | That is so by nature. `run --everybody` shares the error between them, `run --split` gives each a side ([compared](../procurement/TIERS_SML.md#two-people-on-the-sofa)) |

**What this demo cannot do:** protect eyes from a strong laser. A webcam finds you 50 ms late and loses you when you turn round. With a lamp projector that does not matter. For more light than Risk Group 2 the program refuses to start without an infrared tracker and the staff's interlock.
