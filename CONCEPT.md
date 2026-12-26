# Technostaff — Personal Hobby Design Brief

## Owner Vision (Mick Darling, 2026-12-25)
Inspired by the **Techno-Mages of Babylon 5** — a real-world projection staff ("technostaff" / "mage staff") that turns an entire room into an interactive projection-mapped canvas:

- **Self-contained staff body:** Batteries and onboard computer(s) housed inside the staff shaft/base, balanced for freestanding or portable room deployment.
- **Focus-free laser-scanning projection (not LED):** A MEMS laser beam scanning (LBS) RGB projector so projected images stay sharp at *any* distance across a real room (near furniture, mid walls, far corners, ceilings) with zero mechanical focusing.
- **Eye-level crown beam steering:** A mirror mounted on the top of the staff at eye level (2-axis pan-tilt mirror/gimbal inside an open or glass-shrouded Techno-Mage crown/finial) pointing the laser beam in any direction around the room to paint the environment at eye height.
- **Co-linear + 360° closed-loop vision:** A camera positioned as co-linearly as possible with the projector beam (via beam-splitter/dichroic or tightly coupled optical axis) combined with a 360° room camera and lenses so the staff sees the room and its own projected light simultaneously — enabling automatic 3D geometry recovery, self-calibration, and real-time projection mapping on everything around it.

## Engineering Workstreams (Claude Opus `xhigh`)
1. **Optical, Laser & Eye-Safety Architecture (`docs/ARCHITECTURE.md`):**
   - Survey real-world MEMS LBS / laser-scanning projector engines & dev modules (resolution, lumens, throw ratio, speckle mitigation, hackability).
   - Design the **crown optical stack**: vertical beam launch up the staff tube -> beam-splitter / co-linear camera tap -> 2-axis pan-tilt steering mirror -> 360° panoramic vision ring (avoiding occlusion by the staff shaft and mirror arms).
   - **Laser eye safety (IEC 60825-1 / FDA CDRH):** Rigorous analysis for an eye-level steerable laser unit in an occupied room — Class 1/2/3R ceilings, divergence, scan-failure interlocks, and real-time 360°-camera human/face exclusion blanking zones!
2. **Staff Mechanical, Thermal & Power Engineering:**
   - Cylindrical shaft packaging (e.g., 21700 Li-ion / LiFePO4 cells in lower shaft for low center of gravity, BMS, single-board compute such as Jetson Orin Nano / Pi 5 + AI accelerator, passive/whisper-quiet chimney cooling along the shaft).
   - Staff crown/finial 2-axis mirror kinematics (mirror aperture vs. laser cone, dead zones, magnetic encoders, silent stepper/voice-coil/galvo actuation, IMU for tilt/sway stabilization!).
3. **Closed-Loop 3D Calibration & Real-Time Projection Mapping Math:**
   - Exact ray-mirror reflection geometry (`projector pixel -> beam-splitter -> 2-axis mirror normal -> 3D room surface`).
   - Structured-light / Gray-code + continuous co-linear/360° visual feedback to recover room depth mesh and maintain lock even if the staff shifts slightly (IMU + 360° visual odometry!).
4. **Runnable Software Digital-Twin Simulator (with automated tests):**
   - Build a clean, self-contained simulator in this repo (`sim/` + `tests/`) modeling a 3D room with furniture/walls, the Technostaff shaft + eye-level 2-axis mirror, focus-free laser ray-casting, co-linear camera + 360° panoramic camera feedback, human face blanking safety interlock, automatic surface recovery, and warp-corrected "Techno-Mage illusion" room painting!
5. **Phased Build Plan & Realistic BOM:**
   - Phase 0 benchtop rig -> Phase 1 freestanding Technostaff prototype with exact parts, rough costs, and sourcing notes.
