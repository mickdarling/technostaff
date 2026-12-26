# room-painter

Personal hobby project: a self-contained, battery-powered **focus-free laser projection-mapping unit** that sits in a room, scans its surroundings with co-linear + 360° optics, and dynamically paints calibrated imagery onto any wall, ceiling, or object around eye level.

> **Status:** Personal R&D & prototyping (isolated from Dollhouse business work).

## Core Concept
- **Self-contained base:** Onboard batteries and compute inside a portable housing.
- **Focus-free laser-scanning projector (LBS / MEMS):** Laser beam scanner rather than an LED/LCD optical engine so projected imagery stays sharp at *any* throw distance without mechanical focus.
- **Eye-level steering mast + pan-tilt mirror:** A stalk/mast raising an actuated mirror (or optical head) to eye level so the beam can sweep 360° around the room and paint surrounding surfaces naturally.
- **Co-linear + 360° vision feedback:** A camera optically aligned (co-linearly, e.g., via beam-splitter or tightly coupled optical axis) with the projected beam, paired with 360° room optics/lenses, so the system sees both the room geometry and its own projected light in real time for automatic 3D projection mapping.

See [CONCEPT.md](CONCEPT.md) for the full design brief and initial engineering workstreams.
