# Open source: what the demo stands on

**In short:** OpenCV does the camera, the window, the tags and the faces. With moderngl the graphics card draws every pixel the projector has, about three times quicker than the processor draws half of them. Everything between the camera and the projector is our own, runs on plain Python too, and is tested without any package. MediaPipe, Open3D and moderngl are optional. MapMap, TouchDesigner and the like connect by OSC messages and are never part of the project. MediaPipe is **not** the default, for two reasons: it loses a face beyond a metre or so, and it reports usage to Google.

Contents: [1 How it fits together](#1-how-it-fits-together) · [2 What does what](#2-what-does-what) · [3 How they were chosen](#3-how-they-were-chosen) · [4 Two face finders, measured](#4-two-face-finders-measured) · [5 Other programs](#5-connecting-other-programs) · [6 Left out](#6-looked-at-and-left-out) · [7 Limits](#7-limits)

Licences, exact versions and checksums: [Other people's work](THIRD_PARTY_LICENSES.md).

---

## 1. How it fits together

```
  other people's                       ours, plain Python                          other people's
 ┌───────────────┐   ┌──────────────────────────────────────────────────────┐   ┌─────────────────┐
 │ OpenCV camera ├──►│ structured_light_live   stripes → wall, corners, mesh ├──►│ Open3D (tidy)   │
 │ OpenCV tags   │   │            ▼ room.json                                │   │ .obj / .ply     │
 │               │   │ projector_output        eye → picture → dark patches  ├──►│ OpenCV window   │
 │ OpenCV faces  ├──►│            ▲                                          ├──►│ ffmpeg film     │
 │ or MediaPipe  │   │ webcam_eye_tracker      face → head → eyes, ahead     ├──►│ OSC: MapMap,    │
 │ or OSC        │   │ foveated_renderer       gaze or detail → sharp patch  │   │ TouchDesigner … │
 └───────────────┘   └──────────────────────────────────────────────────────┘   └─────────────────┘
        mapping/adapters/                     mapping/                             mapping/adapters/
```

Two rules keep this simple:

1. **Only [`mapping/adapters/`](../mapping/adapters/__init__.py) talks to other people's code.** One folder has to change when a package does.
2. **Nothing breaks without a package.** The same steps run on lists of numbers, more slowly. NumPy and OpenCV only make the drawing quick enough to watch, and tests compare both ways of drawing pixel by pixel.

## 2. What does what

| Job | Done by | Without it |
|---|---|---|
| Read a camera, hold its exposure | OpenCV `VideoCapture` | No live demo. Tests use a made-up camera |
| Fill the projector, read keys | OpenCV window | Pictures into a folder, a film, or OSC |
| Draw the pictures | the graphics card by moderngl, or the processor by OpenCV | Plain Python draws the same, far too slowly to watch |
| Find the projector among the displays | macOS's own library, `xrandr` on Linux | `--display N` |
| Find faces across a room | OpenCV with YuNet | MediaPipe, or eyes by OSC from any tracker |
| Two-lens camera that knows its own calibration | RealSense's library, `pyrealsense2` | Two webcams side by side, `webcam pair` |
| Distance from two pictures | our own | The size of the face |
| Turn the mirror's two servos | our own, by the maker's [published protocol](https://emanual.robotis.com/docs/en/dxl/protocol2/) | One projector |
| Find irises, close up | MediaPipe | The turn of the head stands in for the gaze |
| Marks on the wall | OpenCV's ArUco tags | Four corners by arrow keys (`align`) |
| Stripe patterns, decoding, wall and corner finding, mesh | our own | — |
| Head from a face, prediction, dark patches, drawing, steering | our own | — |
| Clean a mesh | Open3D | The mesh is written as scanned |
| A film | ffmpeg, as a separate program | Pictures into a folder |

**Why our own stripes, when OpenCV has a module for them?** Its module reads whole pictures and gives points. We also need the pixels it was *unsure* of, the tilt of the wall, and the same code in tests without OpenCV. It is Gray code with a fine stripe on top, as in every textbook.

**Who draws?** Put `pip install -r mapping/requirements-card.txt` once, and the demo finds the card by itself. `"draw_with"` in the set-up file or `run --draw` says otherwise. Milliseconds for one picture with a sharp patch, on an M4 Max:

| | Quiet moments | While the Mac is busy with other work |
|---|---|---|
| Graphics card, 1920 × 1080 | 6 to 8 | 12 to 33 |
| Processor, 1280 × 720 | 16 to 23 | 36 to 73 |
| Graphics card, 3840 × 2160 | 5 to 8 | 13 to 45 |
| Both pictures of [two projectors](TWO_PROJECTORS.md), 1920 × 1080 each, card | 9 to 18 | 17 to 59 |
| The same at 1280 × 720 and 960 × 540, processor | 30 to 45 | 72 to 186 |

A picture is due every 17 ms. **An ordinary laptop has not been measured:** `doctor` times yours.

**The dark patches are not left to the card.** It draws, the finished picture comes back into ordinary memory, and only then are pixels switched off, by the same few lines of plain Python as ever. A test lets the card answer every order with full white, and the eyes stay dark.

## 3. How they were chosen

Each licence was read from its file and each project's activity checked on 2026-12-30.

| | Stars on GitHub | Last change | Licence |
|---|---|---|---|
| OpenCV | 92,319 | 2026-12-30 | Apache-2.0 |
| MediaPipe | 38,453 | 2026-12-30 | Apache-2.0 |
| NumPy | 33,793 | 2026-12-30 | BSD-3-Clause |
| Open3D | 14,415 | 2026-12-13 | MIT |
| librealsense | about 9,200 | 2026-11-15, a release | Apache-2.0 |
| moderngl | 2,385 | 2026-12-09 | MIT |

Small or unlicensed projects were read for ideas at most. No code came from them.

## 4. Two face finders, measured

One public-domain portrait was drawn at known places in a simulated webcam picture: 1920 × 1080, 78° corner to corner, with noise. **One face, looking straight ahead, on a computer busy with other work.** Take it as a first look, not as a benchmark.

| | YuNet, by OpenCV | MediaPipe, cut off from the network |
|---|---|---|
| Finds the face | from 0.7 to 5 m, 23 or 24 times of 24 | up to about 1 m by itself; as far as YuNet when YuNet cuts the face out for it |
| Eyes off sideways | 1.5 to 3 mm | 0.2 to 3.5 mm |
| Distance off | −0.4 to +6.3% | +3 to +4.8% |
| Distance jitters by | 1.3 to 3.5% | 0.3 to 0.9% |
| Time for one picture | 28 to 43 ms | 30 to 90 ms |
| Irises | no | yes, useful for the gaze within 1 to 2 m |
| Sends anything | no | tries to; the helper cannot reach the network |

- **At 1.2 m MediaPipe alone found the face 0 times of 40.** Its [model card](https://storage.googleapis.com/mediapipe-assets/MediaPipe%20BlazeFace%20Model%20Card%20(Short%20Range).pdf) says faces further than 2 metres are out of its scope. A sofa is further than that.
- **Distance is off by a few per cent because faces differ.** `stand` measures yours and removes most of it.
- **The portrait seemed to nod by 17°** although it looks straight ahead. So the turn of a head is a poor guide to the gaze until you have looked at the cross once (key `c`).

**Two cameras get the distance without knowing the face** ([`mapping/stereo.py`](../mapping/stereo.py)). The same portrait, enlarged to a head with pupils 68 mm apart, was drawn into both pictures and found by YuNet:

| | Pictures | Distance jitters by | Steadily off by |
|---|---|---|---|
| One webcam | 1920 × 1080 | 1.3 to 3.5% | 8%, until `stand` has measured you |
| Two webcams, 0.5 m apart | 1280 × 720 | 0.3 to 0.6% up to 5 m | under 2% |
| RealSense D455, 95 mm apart | 848 × 480 | 0.9 to 1.6% up to 3 m, 2.2 to 2.6% at 4 m, **nobody found at 5 m** | under 2% |

Two pictures take 9 to 10 ms on this Mac, and 40 to 60 ms while it is busy with other work. If one camera loses you, the other carries on with the size of your head. If the two pictures are exchanged, or a camera has been knocked, the demo notices and stops.

What that does to the window, in simulation: someone who walks about at 1 m/s is placed within 10 cm by a 30 Hz webcam, 95% of the time, and within 9 cm by a 60 Hz one. Without the guess ahead the first would be 15 cm. A stereo camera at 90 Hz would do it within 6 cm.

## 5. Connecting other programs

`run --osc 127.0.0.1:9000` sends, for every picture:

| Message | Numbers | Meaning |
|---|---|---|
| `/technostaff/eye` | x y z | Where to draw from, metres in the room |
| `/technostaff/level` | s | Share of full light |
| `/technostaff/view/N` | 16 | Camera matrix for wall N, row by row |
| `/technostaff/warp/N` | 9 | From metres on wall N to projector pixels |
| `/technostaff/dark` | n | How many dark balls follow |
| `/technostaff/dark/K` | x y z r | One of them |

And port 9001 listens for `/technostaff/eyes person age rx ry rz lx ly lz [gx gy gz]`. Any tracker can feed the demo that way with `--tracker osc`.

- **TouchDesigner:** an *OSC In CHOP* on port 9000, the view matrix into a camera, the warp into a corner pin. Its free edition stops at 1280 × 1280 pixels.
- **openFrameworks, Unity, Godot, Unreal:** the matrix is an ordinary off-axis projection. Transpose it if your engine wants columns.
- **MapMap or Splash:** they place finished films on a wall and do not follow an eye. Give them a film from `--film`, or use them only to line up the corners.
- **Syphon and NDI:** not built. Syphon would let another Mac program take our picture without a cable, and its Python package is MIT but very small. NDI is free of charge but proprietary.

**The other program has to draw the dark balls itself, last of all.** If it does not, nobody's eyes are kept dark. That is one more reason to stay below Risk Group 3.

## 6. Looked at and left out

| | Licence | Why not |
|---|---|---|
| [COLMAP](https://github.com/colmap/colmap) | BSD, but **one part is AGPL-3.0 and another non-commercial** | Builds rooms from photographs, without a scale. The stripes give metres |
| [Nerfstudio](https://github.com/nerfstudio-project/nerfstudio) | Apache-2.0 | No change for 17 months. Makes views, not walls |
| [MapMap](https://github.com/mapmapteam/mapmap), [Splash](https://gitlab.com/splashmapper/splash) | **GPL-3.0** | Good programs to run beside ours. Never copy from them |
| Blender | **GPL** | Used as a program for renderings, not in the demo |
| [RoomAlive](https://github.com/microsoft/RoomAliveToolkit) | MIT | The nearest thing to this project. Unmaintained since 2022, and needs Kinect cameras |
| [procam-calibration](https://github.com/kamino410/procam-calibration) | MIT | Does our scan with a printed chessboard. Unmaintained since 2022 |
| single-shot-pro-cam-calib | **research only, no commercial use** | Not touched |
| [depthai](https://pypi.org/project/depthai/), for the Luxonis OAK-D Pro | MIT, but **parts of the package are proprietary**, and its firmware may run only on Luxonis hardware | The better camera on paper: 120 Hz and its own rated lamp. 370 stars, and it reports usage unless told not to. Using it would be an exception to this project's rule, and that is Mick's to make |
| DynamixelSDK, by the servos' maker | Apache-2.0 | We need a handful of its packets, and a line that never makes the picture wait. Some 200 lines of our own do it |
| pygame-ce | **LGPL** | OpenCV's window does the job |
| [python-osc](https://github.com/attwad/python-osc) | public domain | Sixty lines of our own do it |
| [GLFW](https://github.com/glfw/glfw) | zlib | Opens windows for a graphics card. The card draws without one here, and OpenCV's shows the result |
| TouchDesigner, NDI | proprietary | Optional neighbours, by OSC |
| Lightform | proprietary | The company closed in 2022 |

## 7. Limits

- **Without moderngl the processor draws,** 720 lines, and lets the projector enlarge them. There is no ready-made moderngl for Macs with an Intel processor, nor for Linux on ARM.
- **moderngl speaks OpenGL.** Every Mac still has it, but Apple has called it outdated since 2018. On Linux nobody has tried it with this program.
- **Holding a webcam's exposure** depends on the camera and the system. On a Mac it is untested.
- **The Linux side** has been read and is tested by CI, but no Linux machine with a projector has run it.
- **The stereo camera's driver has never met a camera.** It was written from the maker's headers. Its library's file names no address to report to. Its traffic was not watched.
- **Versions move.** These are right for 2026-12-30. The pins do not change by themselves, so neither do security fixes arrive by themselves.
