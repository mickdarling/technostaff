# technostaff

Personal hobby project inspired by the **Techno-Mages of Babylon 5**: a self-contained, battery-powered **focus-free laser projection-mapping staff** that houses power and compute inside the shaft, steers an eye-level laser beam 360° from the staff crown/finial, and uses co-linear + 360° vision to map the surrounding room and conjure calibrated real-time projections on any wall, ceiling, or object around the wielder.

> **Status:** Personal R&D & prototyping (isolated from Dollhouse business work).

## Core Concept
- **Techno-Mage staff form factor:** Batteries and onboard computer(s) packaged inside the staff shaft (able to stand freely or be carried/positioned anywhere in a room).
- **Focus-free laser-scanning projector (LBS / MEMS):** Laser beam scanner rather than an LED/LCD optical engine so projected illusions stay razor-sharp at *any* throw distance without mechanical focus.
- **Eye-level crown mirror / optical head:** An actuated pan-tilt mirror mounted at the top of the staff at eye level so the beam can sweep 360° around the room and paint surrounding surfaces naturally.
- **Co-linear + 360° closed-loop vision:** A camera looking as co-linearly as possible along the projection axis paired with a 360° camera and lenses so the staff sees both the full room geometry and its own projected imagery in real time for automatic 3D projection mapping.

See [CONCEPT.md](CONCEPT.md) for the full design brief and initial engineering workstreams.

## Where it is going: a portable holodeck
**Gen 1** is the staff drawn here: one small laser scanner that proves the mapping, the steadying and the eye masking. **Gen 2** is the goal: three 4K laser projectors stacked in the head, filling a wall from floor to ceiling at close to the limit of eyesight, and leaving a dark keyhole over every eye in the beam.

![How much of a wall each option fills](docs/figures/holodeck_coverage.svg)

## Where it stands
A design study, a simulator, a sourced parts list and a full set of part drawings for Gen 1. Gen 2 is a costed roadmap. No hardware has been built, and no laser has been measured.

![The staff, its head, and the head with the shroud off](cad/renders/overview.png)

| Read | For |
|---|---|
| [docs/ARCHITECTURE.md](docs/ARCHITECTURE.md) | Trade study, eye safety, mathematics, build plan |
| [docs/BOM_AND_WEIGHTS.md](docs/BOM_AND_WEIGHTS.md) | What to buy, what it weighs, and the material choices |
| [docs/DRAWINGS.md](docs/DRAWINGS.md) | The 26 custom parts and 2 optional ones: drawings, STL files, tolerances, assembly |
| [docs/HOLODECK_HIRES.md](docs/HOLODECK_HIRES.md) | The road to high resolution: three architectures compared, Gen 1 to Gen 2 |
| [docs/EYE_SAFE_ANTIMAP.md](docs/EYE_SAFE_ANTIMAP.md) | Tracking eyes and keeping them dark: design, simulation, and what it cannot promise |
| [docs/EYETAP_COAXIAL.md](docs/EYETAP_COAXIAL.md) | Camera and projector looking out through one point, after Steve Mann's EyeTap |
| [docs/THERMAL_RADIATOR.md](docs/THERMAL_RADIATOR.md) | A finned aluminium radiator below the crown: which fins, how cool, what it weighs |

![A long exposure of the simulated staff painting a room](docs/figures/sweep_long_exposure.png)

The findings that change the concept:

- **It is buildable** with parts on sale today: about $950 for a bench rig, then about $3,000 more for a freestanding staff, spares and contingency included.
- **The shaft has to be aluminium where the computer is.** It is the heat sink. Carbon, wood or plastic would trap the heat.
- **One staff cannot be both light and steady.** So there are three builds: 4.1, 6.7 and 8.2 kg. Build the middle one first.
- **The laser module needs a dark filter.** By the scanned-beam safety rules it is Class 3R as sold. A fixed filter is estimated to bring it inside Class 2, leaving 11 lumens, so the staff needs a dark room.
- **The projector sits under the crown, not down in the shaft.** The picture spreads too fast to travel up the tube. Letting it turn with the mirror halves the mirror size.
- **Depth comes from the 360° cameras.** A perfectly co-linear camera sees no parallax, so it cannot measure distance. It is still the best way to check where the light lands.
- **It paints one 39° × 23° window at a time**, not the whole room at once.
- **Camera-based face blanking is the third layer of safety, never the first.** In simulation it protects people up to a very fast walk and fails for someone running.

And the findings that shape Gen 2:

- **More laser scanners give a wider picture, not a sharper one.** Nothing finer than 720p was found on sale. Small 4K laser projectors are, for about $1,000 each.
- **Sharp everywhere or sharp as sight, not both.** The 4K head has to focus on one wall at a time. The room map tells it where the wall is.
- **It is heavier and hungrier:** about 16 kg and 268 W. It has to stand still too, because 4K blurs if the head turns faster than 0.35° per second.
- **Eye masking works if it predicts.** With a 120 Hz tracker and 20 ms of delay, a mask placed where the eye was misses half the time. One placed where the eye will be misses less than 0.1% of the time, for eyes the camera has found.
- **Finding the eyes is the weak link.** The whole head stays dark unless both eyes are tracked cleanly.

And from the study of a shared viewpoint:

![The camera looks out exactly where the light goes out](docs/figures/eyetap_optical_path.svg)

- **Camera and projector can share one viewpoint, in infrared.** A hot mirror in front of each lens does it with one camera instead of two, and it fits the Gen 1 crown as drawn. It costs 15% of the light.
- **In visible light, stray light spoils it.** Through a half-mirror, light scattered inside the head outshines the picture 21 to 1 even when clean. So a small camera beside the scanner keeps watching the picture.
- **It fixes aim, not delay.** The mask no longer needs to know how far away someone is to point the right way. How big it must be still depends on the projector's lag.

And from the study of a finned radiator below the crown:

![Hottest metal and weight for seven shafts](docs/figures/radiator_thermal_compare.svg)

- **Fins must run up the shaft.** Sixteen vertical ones hold the computer's 13 W to 43 °C with nothing moving outside. Rings of the same size do no better than bare tube, because the air slides past them.
- **It allows carbon below, but saves no weight.** The collar uses up what the carbon gives back. What it buys is a cool grip nearer the balance point.
- **It cannot cool Gen 2.** At a temperature a hand can hold it sheds 17 W of 268.
- **It corrected an earlier figure.** The bare shaft runs about 27 K above the room beside the computer, not 21. That is just over the limit for metal that is held, so it needs a wrap there.

## Run the simulator
Python 3.10 or newer. No packages needed except pytest for the tests.

```
python3 -m sim demo       # about 15 s; writes figures and report.json to out/
python3 -m sim trades     # every derived number in the trade study
python3 -m sim studies    # repeated trials of calibration and the safety interlock
python3 -m sim holodeck   # about 10 s; Gen 2 optics and eye masking, figures to out/
python3 -m sim eyetap     # about 10 s; shared-viewpoint optics, figures to out/
python3 -m sim thermal    # about 10 s; the finned radiator, figures to out/
python3 -m pytest         # the tests, about 3 minutes
```

| Module | What it does |
|---|---|
| `staff.py`, `room.py` | Mirror and projector geometry, cameras, room and people |
| `structured_light.py`, `calibration.py`, `recovery.py` | Scan the room, correct the staff's own build errors, build the mesh |
| `painting.py`, `stabilize.py` | Warp the picture onto the room and hold it still while the staff sways |
| `interlock.py`, `eyesafety.py` | Face blanking, fault handling and laser exposure limits |
| `trades.py`, `studies.py` | Sizing calculations and repeated trials |
| `holodeck.py` | High-resolution engines: visible sharpness, focus, light, seams, crown size |
| `antimap.py` | Eye tracking, prediction, keyhole masks, safety margin and fault tree |
| `holodeck_figures.py`, `holodeck_tables.py` | The pictures and tables of the two Gen 2 documents |
| `eyetap.py` | Shared-viewpoint optics: pupil matching, parallax, diverters, stray light, bright pupils |
| `eyetap_figures.py`, `eyetap_tables.py` | The pictures and tables of the EyeTap document |
| `thermal.py` | Heat from the computer to the room: fins, shaft, touch temperature, joint strength |
| `thermal_figures.py`, `thermal_tables.py` | The pictures and tables of the radiator document |
| `airflow.c`, `airflow.py` | Solved airflow past fins, which the heat formulas are fitted to. `python3 -m sim airflow` reruns it, with a C compiler, in about ten minutes |
| `demo.py`, `drawings.py`, `render.py`, `figures.py` | The end-to-end run and its pictures |

## Rebuild the parts
Dimensions live in [`cad/scad/params.scad`](cad/scad/params.scad), prices and weights in [`docs/bom.csv`](docs/bom.csv). Also plain Python, nothing to install:

```
python3 cad/generate_parts.py     # about 30 s; every STL, drawing and render
python3 -m cad.weights --write    # recompute the weight, cost and part tables in docs/
```

| Module | What it does |
|---|---|
| `scad/*.scad` | The parts themselves, editable in OpenSCAD |
| `scad.py`, `kernel.py` | Read those files and turn them into closed solids |
| `parts.py`, `drawings.py`, `views.py`, `pictures.py` | Materials, dimensioned sheets and renders |
| `assembly.py`, `fasteners.py`, `checks.py` | Collisions, screwdriver access, and light traced through the finished head |
| `eyetap.py` | Block shapes that test whether the EyeTap parts fit the finished head |
| `weights.py` | Weight, balance, heat, runtime and cost for each build and material |
