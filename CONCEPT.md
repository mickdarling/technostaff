# Room Painter — Personal Hobby Design Brief

## Owner Vision (Mick Darling, 2026-12-25)
- **Self-contained unit:** Batteries and onboard computer(s) housed inside the base.
- **Laser-scanning projection (not LED):** Use a focus-free laser-scanning projector (MEMS LBS / RGB laser scanner) so the image stays sharp across arbitrary distances in a real room (near furniture, mid walls, far corners, ceilings) without refocusing.
- **Eye-level beam steering:** Mount a mirror on a mast/stick at eye level so the beam can be steered in any direction around the room to paint the surrounding environment naturally at eye height.
- **Co-linear + 360° closed-loop vision:** Pair a camera looking as co-linearly as possible along the projection axis with a 360° camera and optics so the unit continuously sees the exact room surfaces and the exact light it is projecting — enabling automatic calibration, self-localization, and real-time 3D projection mapping on everything around it.

## Initial Engineering Workstreams (Claude Opus `xhigh`)
1. **Optical & Laser Architecture Trade Study:**
   - Compare real-world MEMS LBS / laser-scanning projector cores & dev kits (resolution, lumens, throw angle, speckle mitigation, availability, hackability).
   - Design the **co-linear camera + beam-splitter / dichroic / periscope** optical path vs. small-baseline stereo calibration, plus how the **360° room camera** fuses global room geometry with the narrow-FOV steerable projector patch.
   - **Laser eye safety (Class 1 / Class 2 / Class 3R):** Explicitly analyze IEC 60825-1 / FDA CDRH safety for an eye-level steerable laser projector in an occupied room (beam divergence, scan-failure interlocks, person/face blanking using the 360° camera, safe output power ceiling).
2. **Mechanical & Kinematic Architecture:**
   - Base packaging (LiFePO4 / Li-ion pack, BMS, thermal dissipation, compute module such as Jetson Orin Nano / Apple Silicon / Pi 5 + NPU).
   - Eye-level mast (telescoping/rigid tripod or column) + 2-axis pan-tilt mirror/galvo/gimbal kinematics (dead zones, mirror size vs. throw cone, repeatability, acoustic noise, homing encoders).
3. **Closed-Loop 3D Calibration & Projection Mapping Pipeline:**
   - Structured-light / Gray-code + AprilTag / continuous feature-tracking self-calibration from the co-linear + 360° cameras.
   - Real-time homography / 3D mesh warping (`projector <-> mirror pose <-> room mesh`) so painting smoothly pans across corners, doors, shelves, and curved walls.
4. **Runnable Software Prototype / Digital Twin Simulator:**
   - Build a clean, self-contained software simulator right in this repo (Python/WebGL/Three.js or OpenCV/PyTorch) that simulates a 3D room, a focus-free laser projector bouncing off an eye-level 2-axis mirror, a co-linear camera + 360° camera, automatic structured-light surface recovery, and live warp-corrected projection mapping!
5. **Phased Build Plan & Realistic BOM:**
   - Benchtop v0 (off-the-shelf LBS pico projector + cheap pan-tilt mirror + webcam + 360 camera) -> Integrated v1 battery mast prototype.
