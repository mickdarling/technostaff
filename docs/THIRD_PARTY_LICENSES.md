# Other people's work, and its licences

**In short:** this repository contains almost nothing written by others: ten numbers of a head's shape, from one Apache-2.0 file. Everything else is fetched by `pip`, only for the live demo, in exact versions. The packages this project calls are Apache-2.0, BSD or MIT. **Four parts inside or beside them are not permissive** ([section 3](#3-what-is-not-permissive)). Using them at home asks nothing of you. Giving the project to somebody *together with* these packages does.

Read from the licence files themselves on 2026-12-30. This is an engineer's reading, not legal advice.

> **Project licenses:** Copyright (c) 2026 Mick Darling. Software, firmware, simulations, scripts, and documentation in this repository are licensed under **AGPL-3.0-only** ([LICENSE](../LICENSE)). Hardware designs (CAD, OpenSCAD, STEP, DXF, STL, PCB layouts, schematics, and mechanical drawings) are licensed under **CERN-OHL-S-2.0** ([LICENSE-HARDWARE](../LICENSE-HARDWARE)). Both require attribution and strongly reciprocal sharing of modifications.

## 1. What is in this repository

| What | From | Licence | Changed |
|---|---|---|---|
| `HEAD` in [`mapping/webcam_eye_tracker.py`](../mapping/webcam_eye_tracker.py): ten points of an average head | MediaPipe, [`canonical_face_model.obj`](https://raw.githubusercontent.com/google-ai-edge/mediapipe/a908d668c730da128dfa8d9f6bd25d519d006692/mediapipe/modules/face_geometry/data/canonical_face_model.obj) at commit `a908d668c730da128dfa8d9f6bd25d519d006692`, SHA-256 `8bac80443397e113f41a8b565ea72c59390bc031d9defab289dba7bc0c54e618` | [Apache-2.0](licenses/Apache-2.0.txt), Google | Eight of its 468 points were kept and two pupils added between them. All were scaled to metres and to 63 mm between the pupils |

The programs for OSC messages, PNG files, homographies and stripe patterns were written here. No code was copied for them.

## 2. What `pip` fetches

Only for the live demo. The staff's own programs, the simulations and the tests run on plain Python.

| Package | Version | Licence | For | Needed? |
|---|---|---|---|---|
| [opencv-contrib-python](https://pypi.org/project/opencv-contrib-python/) | 5.1.0.95 | Apache-2.0; its packaging MIT | Camera, window, face finder, tags | Yes, `requirements-live.txt` |
| [numpy](https://pypi.org/project/numpy/) | 2.4.6 | BSD-3-Clause | OpenCV, quick drawing, and `cad/crown_grip.py` | Yes, `requirements-live.txt` |
| [mediapipe](https://pypi.org/project/mediapipe/) | 1.5.0 | Apache-2.0 | Irises, close to the camera | No, `requirements-faces.txt` |
| [open3d](https://github.com/isl-org/Open3D) | 0.20.0 | MIT | Tidying a scanned mesh | No, `requirements-scan.txt` |
| [pyrealsense2](https://github.com/realsenseai/librealsense) | 2.59.2.11152 | Apache-2.0 | Two-lens eye camera | No, `requirements-stereo.txt` |
| [moderngl](https://github.com/moderngl/moderngl) | 5.13.0 | MIT | Drawing on the graphics card | No, `requirements-card.txt` |
| [glcontext](https://pypi.org/project/glcontext/) | 3.3.0 | MIT | moderngl needs it to find the card | No, `requirements-card.txt` |

`pip` checks the SHA-256 of the first two and the last two by itself, for every file PyPI has for macOS and Linux. The other files are pinned by version only. These were downloaded, checked and opened:

| File | SHA-256 |
|---|---|
| opencv-contrib-python 5.1.0.95, macOS arm64 | `a5394a2c5351f44d69e787a9674f4bce451ea8ae5f7762901f7140c283fd8cdc` |
| opencv-contrib-python 5.1.0.95, Linux x86_64 (2.28) | `7f116724aca4bf599bd1ae0bae0a7ae25c2d0f2ae3c54c3d13da08d045e513a5` |
| numpy 2.4.6, macOS 14 arm64, Python 3.12 | `3213d622a0283a39a93d188f3cf72b26862df52fbb4ca3697f51705016523d41` |
| numpy 2.4.6, Linux x86_64, Python 3.12 | `90f9849678c75fe7afa2d348ac842c168b0a4d3d61919687216dfc547976d853` |
| mediapipe 1.5.0, macOS arm64 | `bc0e7f2d19f75b8ff87ec6f160d7957e86ad6c03dc798ca1bb71700014605e72` |
| mediapipe 1.5.0, Linux x86_64 | `1d1b1ef3be8037627342b19cfb8b16e482a406850d8c3f8439664b59774b6223` |
| open3d 0.20.0, macOS arm64, Python 3.12 | `4732b5ae90a5183792c8c45280c1dd6299cb2a87726a21e0cd2ec3408bd54bb9` |
| pyrealsense2 2.59.2.11152, Linux x86_64, Python 3.11 | `26fda8dac66ba838916e4457b2a639199c494ac876a9748008ca18668f0adf78` |
| moderngl 5.13.0, macOS arm64, Python 3.11 | `7cd9a6bf7274c3b3618b7fdffe52175201c194eba0ffd95fcdd7ed8de5d99dbb` |
| glcontext 3.3.0, macOS arm64, Python 3.11 | `efa6acba3940b0025f9d57e999003ead152922ee0fe895c28dcf942d58bc7f90` |

### Two small neural networks

`living_room_demo models` fetches them, and keeps them only if size and SHA-256 are right.

| File | From | Licence | SHA-256 |
|---|---|---|---|
| `face_detection_yunet_2026may.onnx`, 229,738 bytes | [OpenCV Zoo](https://github.com/opencv/opencv_zoo/tree/48b10fa505aeb51fbd127fc60a5c660040e823b7/models/face_detection_yunet), commit `48b10fa505aeb51fbd127fc60a5c660040e823b7` | MIT | `ebafce4e3c118d6554634be5c27ab333b4c047a9a8c3faf1d7cf93101c22f0f0` |
| `face_landmarker.task`, 3,758,596 bytes, only with `--gaze` | [Google](https://storage.googleapis.com/mediapipe-models/face_landmarker/face_landmarker/float16/1/face_landmarker.task) | Apache-2.0 | `64184e229b263107bc2b804c6625db1341ff2bb731874b0bcc2fe6544e0bc9ff` |

### What they bring along

This project calls none of these. Versions are in the requirement files.

| Licence | With MediaPipe | With Open3D |
|---|---|---|
| Apache-2.0 | absl-py, flatbuffers, packaging, tzdata | asttokens, importlib-metadata, janus, lazy-importer, packaging, requests, retrying |
| MIT, MIT-0, MIT-CMU | cffi, fonttools, pillow, pyparsing, sounddevice | annotated-types, attrs, blinker, charset-normalizer, configargparse, dash, executing, jedi, jsonschema, jsonschema-specifications, narwhals, parso, platformdirs, plotly, pure-eval, pydantic, pydantic-core, referencing, rpds-py, setuptools, stack-data, typing-inspection, urllib3, wcwidth, zipp |
| BSD | contourpy, cycler, kiwisolver, pycparser, python-dateutil | click, comm, fastjsonschema, flask, idna, ipython, ipython-pygments-lexers, ipywidgets, itsdangerous, jinja2, jupyter-core, jupyterlab-widgets, markupsafe, matplotlib-inline, nbformat, nest-asyncio, prompt-toolkit, psutil, pygments, traitlets, werkzeug, widgetsnbextension |
| ISC | — | pexpect, ptyprocess |
| PSF | matplotlib | typing-extensions |
| **MPL-2.0** | **certifi** | **certifi** |

## 3. What is not permissive

| Part | Where | Licence | What it asks if you pass it on |
|---|---|---|---|
| **FFmpeg** | inside every OpenCV package | LGPL-2.1-or-later | Say so, include the licence, and let people swap that library |
| **Qt 5.15.19** | inside OpenCV for Linux with windows | LGPL-3.0 | The same |
| **libquadmath** | inside OpenCV and NumPy for Linux | LGPL-2.1-or-later | The same |
| **libzmq** | inside Open3D | LGPL-3.0 with an exception for linking | Changes to libzmq itself |
| Eigen; certifi | inside MediaPipe and Open3D; beside both | MPL-2.0 | Changes to those very files |
| libusb | **beside** pyrealsense2 on Linux: the system's own copy | LGPL-2.1-or-later | Nothing, as long as it comes from the system |
| GCC runtime | inside several Linux packages | GPL-3.0 with the runtime exception | Nothing, for normal use |

**So do not put these packages into a download, an app or a disk image.** A requirements file that lets each person fetch them avoids the whole subject, and that is how this project does it.

**MediaPipe reports to Google.** Its notice says that it sends usage figures, and a maintainer wrote that there will be no switch ([issue 6291](https://github.com/google-ai-edge/mediapipe/issues/6291)). Pictures stay on the computer, it says. The demo does not use MediaPipe unless you ask, and then runs it in a helper that the operating system cuts off from the network ([`mediapipe_faces.py`](../mapping/adapters/mediapipe_faces.py)).

## 4. Tools for building and testing

| Tool | Version | Licence |
|---|---|---|
| pytest | 9.2.0 | MIT |
| ruff | 0.17.8 | MIT |
| mypy | 2.5.0 | MIT |
| actions/checkout, actions/setup-python | v4, v5 | MIT |
| [Rust](https://github.com/rust-lang/rust), with Cargo, Clippy and rustfmt | 1.101.0 | MIT or Apache-2.0 |
| [glslang](https://github.com/KhronosGroup/glslang), only its checker for shaders | the one in Ubuntu's `glslang-tools` | BSD-3-Clause, parts Apache-2.0 and MIT |

**The Rust crates in [`rust/`](../rust/) need no other packages.** Only their tests read JSON, and for that Cargo fetches [serde_json](https://github.com/serde-rs/json). [`Cargo.lock`](../rust/Cargo.lock) has each version and checksum:

| Licence | Packages |
|---|---|
| MIT or Apache-2.0 | serde_json 1.0.158, serde_core 1.0.230, itoa 1.0.19 |
| MIT | zmij 1.0.23 |
| MIT or the Unlicense | memchr 2.8.4 |
| Listed there, but not fetched or built | serde 1.0.230, serde_derive 1.0.230, syn 3.0.15, quote 1.0.47, proc-macro2 1.0.113, unicode-ident 1.0.27 |

Blender, FFmpeg and `cc` are separate programs that must be installed by hand. They are used by way of their command line, or in Blender's case by scripts that run inside it, and nothing of them is in this repository. Blender is under the GPL, and so are many builds of FFmpeg. How the other mapping programs are licensed is in [the open-source page](OPEN_SOURCE_STACK.md#6-looked-at-and-left-out).

## 5. If you add something

1. Read the licence file itself, not the badge. One projector-camera tool with 200 stars allows only non-commercial research.
2. Look inside the package. All four in section 3 came with one that calls itself permissive.
3. Pin the exact version, and the SHA-256 if the demo needs it.
4. Add it here. A test compares this page with the requirement files.
