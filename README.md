# technostaff

Personal hobby project inspired by the **Techno-Mages of Babylon 5**: a self-contained, battery-powered **focus-free laser projection-mapping staff** that houses power and compute inside the shaft, steers an eye-level laser beam 360° from the staff crown/finial, and uses co-linear + 360° vision to map the surrounding room and conjure calibrated real-time projections on any wall, ceiling, or object around the wielder.

> **Status:** Personal R&D & prototyping (isolated from Dollhouse business work).

## Core Concept
- **Techno-Mage staff form factor:** Batteries and onboard computer(s) packaged inside the staff shaft (able to stand freely or be carried/positioned anywhere in a room).
- **Focus-free laser-scanning projector (LBS / MEMS):** Laser beam scanner rather than an LED/LCD optical engine so projected illusions stay razor-sharp at *any* throw distance without mechanical focus.
- **Eye-level crown mirror / optical head:** An actuated pan-tilt mirror mounted at the top of the staff at eye level so the beam can sweep 360° around the room and paint surrounding surfaces naturally.
- **Co-linear + 360° closed-loop vision:** A camera looking as co-linearly as possible along the projection axis paired with a 360° camera and lenses so the staff sees both the full room geometry and its own projected imagery in real time for automatic 3D projection mapping.

See [CONCEPT.md](CONCEPT.md) for the full design brief and initial engineering workstreams.

## Where it stands
A design study, a simulator, a sourced parts list and a full set of part drawings. No hardware has been built, and no laser has been measured.

![The staff, its head, and the head with the shroud off](cad/renders/overview.png)

| Read | For |
|---|---|
| [docs/ARCHITECTURE.md](docs/ARCHITECTURE.md) | Trade study, eye safety, mathematics, build plan |
| [docs/BOM_AND_WEIGHTS.md](docs/BOM_AND_WEIGHTS.md) | What to buy, what it weighs, and the material choices |
| [docs/DRAWINGS.md](docs/DRAWINGS.md) | The 26 custom parts: drawings, STL files, tolerances, assembly |

![A long exposure of the simulated staff painting a room](docs/figures/sweep_long_exposure.png)

The findings that change the concept:

- **It is buildable** with parts on sale today: about $950 for a bench rig, then about $3,000 more for a freestanding staff, spares and contingency included.
- **The shaft has to be aluminium.** It is the computer's heat sink. Carbon, wood or plastic would trap the heat.
- **One staff cannot be both light and steady.** So there are three builds: 4.1, 6.7 and 8.2 kg. Build the middle one first.
- **The laser module needs a dark filter.** By the scanned-beam safety rules it is Class 3R as sold. A fixed filter is estimated to bring it inside Class 2, leaving 11 lumens, so the staff needs a dark room.
- **The projector sits under the crown, not down in the shaft.** The picture spreads too fast to travel up the tube. Letting it turn with the mirror halves the mirror size.
- **Depth comes from the 360° cameras.** A perfectly co-linear camera sees no parallax, so it cannot measure distance. It is still the best way to check where the light lands.
- **It paints one 39° × 23° window at a time**, not the whole room at once.
- **Camera-based face blanking is the third layer of safety, never the first.** In simulation it protects people up to a very fast walk and fails for someone running.

## Run the simulator
Python 3.10 or newer. No packages needed except pytest for the tests.

```
python3 -m sim demo       # about 15 s; writes figures and report.json to out/
python3 -m sim trades     # every derived number in the trade study
python3 -m sim studies    # repeated trials of calibration and the safety interlock
python3 -m pytest         # the tests, about 2 minutes
```

| Module | What it does |
|---|---|
| `staff.py`, `room.py` | Mirror and projector geometry, cameras, room and people |
| `structured_light.py`, `calibration.py`, `recovery.py` | Scan the room, correct the staff's own build errors, build the mesh |
| `painting.py`, `stabilize.py` | Warp the picture onto the room and hold it still while the staff sways |
| `interlock.py`, `eyesafety.py` | Face blanking, fault handling and laser exposure limits |
| `trades.py`, `studies.py` | Sizing calculations and repeated trials |
| `demo.py`, `drawings.py`, `render.py`, `figures.py` | The end-to-end run and its pictures |

## Rebuild the parts
Dimensions live in [`cad/scad/params.scad`](cad/scad/params.scad), prices and weights in [`docs/bom.csv`](docs/bom.csv). Also plain Python, nothing to install:

```
python3 cad/generate_parts.py     # about 25 s; every STL, drawing and render
python3 -m cad.weights --write    # recompute the weight, cost and part tables in docs/
```

| Module | What it does |
|---|---|
| `scad/*.scad` | The parts themselves, editable in OpenSCAD |
| `scad.py`, `kernel.py` | Read those files and turn them into closed solids |
| `parts.py`, `drawings.py`, `views.py`, `pictures.py` | Materials, dimensioned sheets and renders |
| `assembly.py`, `fasteners.py`, `checks.py` | Collisions, screwdriver access, and light traced through the finished head |
| `weights.py` | Weight, balance, heat, runtime and cost for each build and material |
