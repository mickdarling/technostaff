# technostaff

Personal hobby project inspired by the **Techno-Mages of Babylon 5**: a self-contained, battery-powered **focus-free laser projection-mapping staff** that houses power and compute inside the shaft, steers an eye-level laser beam 360° from the staff crown/finial, and uses co-linear + 360° vision to map the surrounding room and conjure calibrated real-time projections on any wall, ceiling, or object around the wielder.

**Latest design: [G1 v1.5-H, the staff whose grip lifts off on a cable from its middle →](docs/CENTER_SPOOL.md)** ([see it move](#latest-design-g1-v15-h--the-cable-lives-inside-the-staff))

> **Status:** Personal R&D & prototyping (strictly isolated from Dollhouse business and research work).
>
> **Why Claude is building this (and why it’s a hobby sandbox):** I’m canceling my Claude subscription because I can no longer trust Claude on legitimate math or software development — it wastes too much time, routinely fails to obey instructions when it actually matters, and Anthropic has shown a pattern of adding telemetry/spyware into literally everything they deploy. Rather than let my remaining paid tokens go to waste before the cancellation takes effect, I handed Claude Opus a harmless, zero-danger sci-fi hobby project and let it run. I give it creative direction, constraints, and design critiques (for instance, when I reviewed the first generation of CAD renders, I hated the plain "metal tube" look and bulky triple-projector stack, so I sent it back with a stack of industrial-design, tactile-control, axial-flashlight, walking-staff, thermal-fin-post, and live-video-demo notes in [#75](https://github.com/mickdarling/technostaff/issues/75)–[#82](https://github.com/mickdarling/technostaff/issues/82)).

## What I Actually Work On (A Sampling — [Full Public Directory →](https://github.com/mickdarling))

This repo is just a hobby sandbox. Below is a sampling of my actual public projects and published research — see **[my GitHub profile directory (`github.com/mickdarling`)](https://github.com/mickdarling)** for the full list across all organizations:

### Published Papers & Formal Mathematics ([Dollhouse Research](https://dollhouseresearch.com/))
- **Erlang / Multi-Agent Systems Paper (MAS-GAIN ’26):** [*Sufficiently Advanced Agents Are Indistinguishable from Erlang: An Operational Mapping from OTP to Multi-agent LLM Systems*](https://dollhouseresearch.com/research/sufficiently-advanced-agents/) ([Author PDF](https://dollhouseresearch.com/assets/research/masgain-2026/paper-author-version.pdf))
- **Mathematical Tooling & Formal Verification:** [dollhouseresearch.com/research/mathematical-tooling](https://dollhouseresearch.com/research/mathematical-tooling/)
- **7 Public Lean 4 Machine-Checked Math Proof Repos:** [pi-exchange-complexity](https://github.com/DollhouseMCP/pi-exchange-complexity) · [pi-same-base](https://github.com/DollhouseMCP/pi-same-base) · [arctan-partly-smooth](https://github.com/DollhouseMCP/arctan-partly-smooth) · [lemniscate-partly-smooth](https://github.com/DollhouseMCP/lemniscate-partly-smooth) · [cm-periods-ridout](https://github.com/DollhouseMCP/cm-periods-ridout) · [ridout2-beta-digit-bounds](https://github.com/DollhouseMCP/ridout2-beta-digit-bounds) · [omega-base2-digits-lean](https://github.com/DollhouseMCP/omega-base2-digits-lean)

### Core AI Infrastructure & Open Standards
- **[DollhouseMCP](https://github.com/DollhouseMCP)** ([dollhousemcp.com](https://dollhousemcp.com/)) — [mcp-server](https://github.com/DollhouseMCP/mcp-server), [collection](https://github.com/DollhouseMCP/collection), [visidelta](https://github.com/DollhouseMCP/visidelta), and [developer-kit](https://github.com/DollhouseMCP/developer-kit)
- **[MCP-AQL](https://github.com/MCPAQL)** — Model Context Protocol Adaptive Query Language ([spec](https://github.com/MCPAQL/spec), [mcpaql-adapter](https://github.com/MCPAQL/mcpaql-adapter), [adapter-generator](https://github.com/MCPAQL/adapter-generator), [evaluations](https://github.com/MCPAQL/evaluations), [pi-bridge](https://github.com/MCPAQL/pi-bridge))
- **[AILIS](https://github.com/DollhouseMCP/AILIS)** — AI Layer Interface Specification, a proposed 16-layer architectural model for the AI stack ([Zenodo DOI](https://doi.org/10.5281/zenodo.21398506))

### Voice, Audio & Personal Engineering
- [hailing-station](https://github.com/mickdarling/hailing-station) · [rightyo](https://github.com/mickdarling/rightyo) · [voice-designer](https://github.com/mickdarling/voice-designer) · [holler](https://github.com/mickdarling/holler) · [makerperks](https://github.com/mickdarling/makerperks) · [rig2print](https://github.com/mickdarling/rig2print) · [merview](https://github.com/mickdarling/merview) · [project-atlas](https://github.com/mickdarling/project-atlas) · [orbital-lifeboats](https://github.com/mickdarling/orbital-lifeboats) — **[see the full list on `github.com/mickdarling` →](https://github.com/mickdarling)**

## Core Concept
- **Techno-Mage staff form factor:** Batteries and onboard computer(s) packaged inside the staff shaft (carried anywhere in a room; it stands and charges in a separate dock at home).
- **Focus-free laser-scanning projector (LBS / MEMS):** Laser beam scanner rather than an LED/LCD optical engine so projected illusions stay razor-sharp at *any* throw distance without mechanical focus.
- **Eye-level crown mirror / optical head:** An actuated pan-tilt mirror mounted at the top of the staff at eye level so the beam can sweep 360° around the room and paint surrounding surfaces naturally.
- **Co-linear + 360° closed-loop vision:** A camera looking as co-linearly as possible along the projection axis paired with a 360° camera and lenses so the staff sees both the full room geometry and its own projected imagery in real time for automatic 3D projection mapping.

See [CONCEPT.md](CONCEPT.md) for the full design brief and initial engineering workstreams.

## Where it is going: the Volume in a Stick
Film studios put actors inside a **volume**: a hall of curved LED walls, redrawn for the camera as it moves, like ILM's StageCraft. The Volume in a Stick is a design to do that from one staff without legs, on the walls you already have. A wall turns into a window that follows your eyes, or the lens of a camera. No glasses, and every eye it can see is left dark.

[![Someone walks past the projected window](cad/renders/walkthrough_frame_02_parallax_pov.png)](https://mickdarling.github.io/technostaff/#volume-in-a-stick)

**[Watch the 16-second film](https://mickdarling.github.io/technostaff/#volume-in-a-stick)** ([MP4](cad/renders/volume_in_a_stick_demo.mp4)). It is a computer animation of what the study predicts, not a recording. [What is real in it](docs/HOLODECK_PARALLAX.md#93-the-film).

**Gen 1** is the staff drawn here: one small laser scanner that proves the mapping, the steadying and the eye masking. **Gen 2** is the goal, a portable holodeck: three 4K laser projectors stacked in the head, filling a wall from floor to ceiling at close to the limit of eyesight, and leaving a dark keyhole over every eye in the beam.

![How much of a wall each option fills](docs/figures/holodeck_coverage.svg)

## Watch the program at work
Four short films, 1080p. Click one and it plays. The room, the people and the sensors are simulated. Every picture on a wall comes out of the real program, and so does every decision to go dark. [What was measured in them](cad/renders/demos/README.md).

| | |
|---|---|
| [![A window in the wall, seen by the person who walks past](cad/renders/demos/demo_living_room_instantiated_window.jpg)](https://mickdarling.github.io/technostaff/#living-room) | [![Small print that turns sharp where somebody looks](cad/renders/demos/demo_foveated_steering_sharp.jpg)](https://mickdarling.github.io/technostaff/#foveated) |
| **[A wall turns into a window](https://mickdarling.github.io/technostaff/#living-room)**, 37 s ([MP4](cad/renders/demos/demo_living_room_instantiated.mp4)). It finds the wall with a webcam, then follows your eyes. Stand in the light, and you see your own shadow | **[A sharp picture that follows your eyes](https://mickdarling.github.io/technostaff/#foveated)**, 26 s ([MP4](cad/renders/demos/demo_foveated_steering.mp4)). Two projectors and a mirror |
| [![Somebody in the beam, with a dark patch over the eyes](cad/renders/demos/demo_eye_safety_masking_walks_through.jpg)](https://mickdarling.github.io/technostaff/#eye-safety) | [![The staff falls, a moment before its light goes out](cad/renders/demos/demo_open_crown_safety_falling.jpg)](https://mickdarling.github.io/technostaff/#open-crown) |
| **[Dark where the eyes are](https://mickdarling.github.io/technostaff/#eye-safety)**, 22 s ([MP4](cad/renders/demos/demo_eye_safety_masking.mp4)). Somebody walks through the beam and looks into the lens | **[Knock it over, and it is dark](https://mickdarling.github.io/technostaff/#open-crown)**, 24 s ([MP4](cad/renders/demos/demo_open_crown_safety.mp4)). The open crown's two safety boards |

To make them again: `python3 -m demos.render_video_showcase`. It needs OpenCV, moderngl and FFmpeg. [The page where they play](https://mickdarling.github.io/technostaff/) is made by `demos/site.py` after every push.

## Try it on a wall this weekend
The window needs no staff. An ordinary projector, a webcam and a laptop are enough: **$807** with nothing borrowed.

| Read | For |
|---|---|
| [docs/WEEKEND_DEMO_QUICKSTART.md](docs/WEEKEND_DEMO_QUICKSTART.md) | One page: where everything stands, and every command |
| [procurement/TIERS_SML.md](procurement/TIERS_SML.md) | Small, medium or large: what to buy, with a cart for each |
| [docs/FOVEATED_PROJECTION.md](docs/FOVEATED_PROJECTION.md) | The step after: a small sharp picture, steered by a mirror to where you look |
| [docs/TWO_PROJECTORS.md](docs/TWO_PROJECTORS.md) | One page: how to build that with two projectors from a shop |
| [docs/OPEN_SOURCE_STACK.md](docs/OPEN_SOURCE_STACK.md) | What it stands on, and [under which licences](docs/THIRD_PARTY_LICENSES.md) |

`python3 -m demos.living_room_demo simulate` shows it in a made-up room, with nothing to install. On a real wall it has not run yet.

## Latest design: G1 v1.5-H · The cable lives inside the staff

[![Legs down, ring turned, grip and crown lifted off, and the cable running out of the middle of the staff and back in](cad/renders/g1-v1.5-h/g1-v1.5-h-film.gif)](docs/CENTER_SPOOL.md)

The heavy staff stands on its legs. Turn the gold ring, and the grip lifts off with the controls and the projector crown: **2.6 kg in the hand** in place of 6.0. Its USB-C cable comes **out of the middle of the staff**, up to 1.6 m. Springs pull it back in, and nothing of it is left to see.

[![The staff joined, the base on its legs, and the unit in the hand, with every part named](cad/renders/g1-v1.5-h/g1-v1.5-h-overview.jpg)](docs/CENTER_SPOOL.md)

**[Every part, how it comes apart, and what is still open](docs/CENTER_SPOOL.md).** It is a design study: checked for fit in CAD, not built. It needs a thinner, softer cable than any found so far. The walking staff without legs, [v1.3-L](docs/THREE_FIN.md), stays the one to carry.

## G1 v1.3 · Walking staff and original tripod

[![G1 v1.3 three-fin plan, parked mirror cross-section, grip clearance and two load cases](docs/figures/g1-v1.3.svg)](docs/THREE_FIN.md)

**G1 v1.3-L** is the walking staff at an estimated 4.73 kg. With the tip planted, the ground carries the weight and the hand guides it. **G1 v1.3-H** adds three spring-loaded legs and a screen for supported use at 5.47 kg. Both have a 120° front opening and a clear central path through the annulus. The full axial image still clips at the edges. [See the tests, limits and version guide](docs/THREE_FIN.md).

## Where it stands
Gen 1 is designed, programmed, priced and simulated: parts, wiring, safety firmware, the staff's own program, an operator's screen, order sheets and a build manual. Gen 2 is a costed roadmap. **No hardware has been built, and no laser has been measured.** What is left, and in which order, is in the [roadmap](docs/ROADMAP_AND_ISSUES.md).

**G1 v1.0 · Archived four-fin reference used by the order sheets**

![The original open crown on a carbon tube with two rows of cooling blades and an open crown. Then the crown, and the crown with its fins off](cad/renders/overview.png)

| Read | For |
|---|---|
| [docs/ARCHITECTURE.md](docs/ARCHITECTURE.md) | Trade study, eye safety, mathematics, build plan |
| [docs/BOM_AND_WEIGHTS.md](docs/BOM_AND_WEIGHTS.md) | What to buy, what it weighs, and the material choices |
| [docs/DRAWINGS.md](docs/DRAWINGS.md) | The 24 custom parts of the staff and its dock, and 21 optional ones: drawings, STL files, tolerances, assembly |
| [docs/HOLODECK_HIRES.md](docs/HOLODECK_HIRES.md) | The road to high resolution: three architectures compared, Gen 1 to Gen 2 |
| [docs/EYE_SAFE_ANTIMAP.md](docs/EYE_SAFE_ANTIMAP.md) | Tracking eyes and keeping them dark: design, simulation, and what it cannot promise |
| [docs/EYETAP_COAXIAL.md](docs/EYETAP_COAXIAL.md) | Camera and projector looking out through one point, after Steve Mann's EyeTap |
| [docs/THERMAL_RADIATOR.md](docs/THERMAL_RADIATOR.md) | A finned aluminium radiator below the crown: which fins, how cool, what it weighs |
| [docs/MULTISENSOR_TURRET.md](docs/MULTISENSOR_TURRET.md) | Several sensors round one turning mirror: what works and what the spin spoils |
| [docs/LEGLESS_STAFF.md](docs/LEGLESS_STAFF.md) | The staff without legs, its charging dock, and whether it could balance itself |
| [docs/HOLODECK_PARALLAX.md](docs/HOLODECK_PARALLAX.md) | The Volume in a Stick: a wall as a window for one person, for several at once, or for a film camera |
| [docs/THERMAL_SPINE.md](docs/THERMAL_SPINE.md) | Heat pipes inside a carbon shaft, with fins through slots in it |
| [docs/CENTER_SPOOL.md](docs/CENTER_SPOOL.md) | **Latest:** G1 v1.5-H, whose grip and crown lift off on a cable that lives inside the shaft |
| [docs/TETHERED_HEAD.md](docs/TETHERED_HEAD.md) | G1 v1.4-H, the earlier detachable grip with its cable outside. Replaced by v1.5-H |
| [docs/THREE_FIN.md](docs/THREE_FIN.md) | G1 v1.3 three-fin crown, axial image, hand clearance and load cases |
| [docs/OPEN_CROWN.md](docs/OPEN_CROWN.md) | G1 v1.0, a crown that stands still: thin fins, one turning mirror, and a deck for cameras on top |
| [docs/UNIFIED_FIN_CROWN_THERMAL.md](docs/UNIFIED_FIN_CROWN_THERMAL.md) | Where the staff's heat is made, and ribs that carry the projector's out of the crown's neck |
| [docs/AXIAL_FLASHLIGHT_MODE.md](docs/AXIAL_FLASHLIGHT_MODE.md) | The same crown as a giant flashlight: light straight out of the top, a crown that clicks round, and how the staff tells a hand from a fall |
| [docs/FREESTANDING_LEGS.md](docs/FREESTANDING_LEGS.md) | Legs that a foot pushes out, so the staff stands anywhere: how many, how far, and how a foot opens them |
| [docs/NEAR_GROUND.md](docs/NEAR_GROUND.md) | Light on the floor at the staff's own foot: a second small mirror in the open crown, and what it means for eyes |
| [docs/CAM_CROWN.md](docs/CAM_CROWN.md) | One crown for walls, ceiling and floor: the mirror on a cam, and a ring of mirrors above it |
| [docs/MODULAR_GRIP.md](docs/MODULAR_GRIP.md) | A grip for a left or a right hand: thumbstick, mouse buttons, touch surface and screen to swap, and a hook that carries the staff |

And to build it:

| Read | For |
|---|---|
| [docs/ROADMAP_AND_ISSUES.md](docs/ROADMAP_AND_ISSUES.md) | Every open question, sorted by what it holds up |
| [procurement/ORDERING_PLAYBOOK.md](procurement/ORDERING_PLAYBOOK.md) | What to order, when, from whom, and when to stop. An order sheet for each seller |
| [docs/BUILD_AND_COMMISSIONING_MANUAL.md](docs/BUILD_AND_COMMISSIONING_MANUAL.md) | From the bench rig to the first picture, with a pass mark for every step |
| [docs/ELECTRICAL_AND_HARNESS.md](docs/ELECTRICAL_AND_HARNESS.md) | Battery, laser interlock, boards, every wire |
| [manufacturing/](manufacturing/cnc_rfq_package.md) | What to send to the shops: [machined parts](manufacturing/cnc_rfq_package.md), [carbon tube](manufacturing/cfrp_tube_and_galvanic_spec.md), [printed parts](manufacturing/3d_print_sls_package.md), [optics](manufacturing/optics_and_filter_spec.md) |
| [firmware/interlock_mcu/](firmware/interlock_mcu/README.md) | The program that may cut the laser, and its 36 faults |
| [firmware/ring_node/](firmware/ring_node/README.md) | The program in the camera ring: distance sensors, motion sensor, infrared lamps |
| [firmware/motor_drive/](firmware/motor_drive/README.md) | The program that turns and tips the mirror |
| [runtime/](runtime/README.md) and [docs/MINDSCOPE.md](docs/MINDSCOPE.md) | The program on the staff's computer, and the operator's screen |
| [rust/](rust/README.md) | That program moves to Rust, piece by piece. The first piece decides whether there may be light |

![A long exposure of the simulated staff painting a room](docs/figures/sweep_long_exposure.png)

The findings that change the concept:

- **It is buildable** with parts on sale today: about $2,800 for a bench rig with its laser safety gear, then about $5,700 for the staff and its dock. With shipping, tax and a reserve, plan for about $11,800. Earlier versions of this page said $950 and $3,000; they left out the laser meter, the circuit boards, the spares and most of the machining.
- **The shaft has to be aluminium where the computer is.** It is the heat sink. Carbon, wood or plastic would trap the heat.
- **Earlier dock study (G1 v0.9-D).** The legs came off. The staff weighs 4.0 kg in the hand instead of 6.9, and stands in a weighted dock at home. The version to order has a carbon shaft with heat pipes and a crown that stands still, and weighs 4.6.
- **The laser module needs a dark filter.** By the scanned-beam safety rules it is Class 3R as sold. A fixed filter is estimated to bring it inside Class 2, leaving 11 lumens, so the staff needs a dark room.
- **The projector sits under the crown, not down in the shaft.** The picture spreads too fast to travel up the tube. In the crown to build it stands still and only the mirror turns.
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

- **Camera and projector can share one viewpoint, in infrared.** A hot mirror in front of each lens does it with one camera instead of two, and it fits the Gen 1 crown with a new filter holder. It costs 15% of the light.
- **In visible light, stray light spoils it.** Through a half-mirror, light scattered inside the head outshines the picture 21 to 1 even when clean. So a small camera beside the scanner keeps watching the picture.
- **It fixes aim, not delay.** The mask no longer needs to know how far away someone is to point the right way. How big it must be still depends on the projector's lag.

And from the study of a finned radiator below the crown:

![Hottest metal and weight for seven shafts](docs/figures/radiator_thermal_compare.svg)

- **Fins must run up the shaft.** Sixteen vertical ones hold the computer's 13 W to 43 °C with nothing moving outside. Rings of the same size do no better than bare tube, because the air slides past them.
- **It allows carbon below, but saves no weight.** The collar uses up what the carbon gives back. What it buys is a cool grip nearer the balance point.
- **It cannot cool Gen 2.** At a temperature a hand can hold it sheds 17 W of 268.
- **It corrected an earlier figure.** The bare shaft runs about 27 K above the room beside the computer, not 21. That is just over the limit for metal that is held, so it needs a wrap there.

And from the studies of the turret, the legless staff and the window:

![Three views of one wall, the plan, and the error while walking](docs/figures/holodeck_parallax_view.svg)

- **A wall can be a window that follows your eyes.** With prediction, an object 1 m behind the wall stays within 1.4 mm of its place while the viewer walks past. That takes a small eye camera below the picture. The staff's own cameras alone give 9 mm.
- **Four sensors can share the projector's viewpoint, but not on a spinning mirror.** The view turns with the mirror. A strong pulsed laser could freeze it, but the camera would still see an eye only once a turn, five times a second and not 120. The mirror stays still, and a $15 photodiode in the light trap checks the beam.
- **The staff cannot usefully balance itself.** A 5° lean and a small knock take about 10 kg of gyroscopes. A heavy rim on the mirror's spindle removes less than 0.002% of the sway; the same weight on a soft spring works far better.

**G1 v0.9-D · Dock study**

![The staff in its dock, the dock, and the ferrule from below](cad/renders/legless.png)

And from the latest ones, on two people, film cameras and a thermal spine:

![Two people, two walls, and what happens when they look at one](docs/figures/volume_split_room.svg)

- **Two people can each have an exact window at once, without glasses,** as long as they look at different walls, or at different ends of one long wall. Where they look at the same patch, somebody gives way.
- **That takes a projector for each person, aimed on its own.** Gen 1 has one beam. Gen 2's three projectors stand in a fixed fan 73° wide, so they reach one long wall and never two opposite ones.
- **It can be a small film stage.** Gen 2 needs ISO 731 at T2.8 with a 1/60 s shutter, on a dark set. At 20 lux of stray light the picture is gone, and the actor needs a lamp of their own.
- **A thermal spine works for Gen 1, with heat pipes.** Two of them lift the computer's 13 W to sixteen fins through the carbon, and hold it to 40 °C in silence. A solid aluminium bar would let it reach 123 °C.
- **It does not cool Gen 2.** Ordinary heat pipes run dry 0.25 m below the crown. Pumped water gets further, but a metre of fins sheds only 88 of 355 W in silence.

**G1 v1.0 · Original thermal spine**

![The spine: whole, cut open, and without its carbon](cad/renders/thermal_spine.png)

**G1 v1.0 · Original open crown with four posts**

![The open crown taken apart on the left, and throwing a picture on the right](cad/renders/open_crown.png)

- **The outside of the head need not turn.** One mirror of 80 × 60 mm hangs inside four steel fins, 2 mm thick and hollow where the light passes, and 161 g turn instead of 949 g.
- **The fins cost under 3% of the light.** Pointed at the corners of the room, they leave the middle of all four walls clear. Toward a corner, one casts a dark bar 5 to 8 cm wide at 3 m.
- **The price is the picture on the side walls,** 23° wide there and not 39°, because the picture rolls as the mirror turns.
- **Its neck has to be metal.** In plastic the projector would stand in air of 55 °C. Sixteen aluminium ribs bring that to 36 °C, and they run up into the fins. A [quiet fan](docs/UNIFIED_FIN_CROWN_THERMAL.md#the-fan) brings it to 28 °C, and then the picture keeps all its light in any room up to 27 °C.

## Run the simulator
Python 3.10 or newer. No packages needed except pytest for the tests.

```
python3 -m sim demo       # about 15 s; writes figures and report.json to out/
python3 -m sim trades     # every derived number in the trade study
python3 -m sim studies    # repeated trials of calibration and the safety interlock
python3 -m sim holodeck   # about 10 s; Gen 2 optics and eye masking, figures to out/
python3 -m sim eyetap     # about 10 s; shared-viewpoint optics, figures to out/
python3 -m sim thermal    # about 10 s; the finned radiator, figures to out/
python3 -m sim turret     # about 1 s; several sensors round one mirror
python3 -m sim balance    # about 2 s; the legless staff, balancing and flywheels
python3 -m sim parallax   # about 3 s; the wall as a window
python3 -m sim foveated --fast  # about 15 s; the steered sharp inset
python3 -m sim volume     # about 2 s; several viewers, and a film camera
python3 -m sim spine      # under a second; heat pipes and fins through carbon
python3 -m sim crown      # about 10 s; the crown that stands still
python3 -m sim crownheat  # a few seconds; the heat of that crown and of the whole staff
```

The tests need pytest: `python3 -m venv .venv && .venv/bin/pip install -e ".[test]"`, then `.venv/bin/python -m pytest`. Those that rebuild the solids are slow, so allow an hour or more for all of them. `-k "not cad"` leaves most of those out.

## Run the staff
The staff's own program runs from start to finish on a simulated staff, with the real interlock firmware inside it. That needs a C compiler (`cc`).

```
python3 -m runtime mindscope                then open http://127.0.0.1:8765
python3 -m runtime run-mock --seconds 5     # two people in the room; prints what happened
python3 -m runtime bench-protocol           # the hand tests with their pass marks
python3 -m procurement                      # is the shopping list still one with the design?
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
| `turret.py`, `turret_figures.py` | Sensors round a turning diverter: paths, smear, stepping, thermal windows |
| `strobe.py` | A pulsed laser flash for the eye camera: light, Class 1 limits, spinning and still mirrors |
| `balance.py`, `balance_figures.py` | The legless staff: falling, catching, gyroscopes, flywheel rims, bending |
| `parallax.py`, `parallax_figures.py` | Drawing for a moving eye: projection, warp, delay, corners, one shared view |
| `split_room.py` | Which wall belongs to whose eyes, what happens when gazes meet, and a mask for every eye |
| `volume.py`, `volume_figures.py` | Eyes or a lens: inner and outer picture, shutter, exposure, moiré, shadows |
| `spine.py`, `spine_figures.py` | Bars, heat pipes and pumped water in the shaft; slotted carbon; corrosion |
| `open_crown.py`, `open_crown_figures.py` | The crown that stands still: shadows of its fins, the picture's roll, stiffness, cables |
| `thermal_fin_crown.py`, `thermal_fin_crown_figures.py` | The crown's heat: its neck with and without ribs, posts as fins, the whole staff's ledger |
| `airflow.c`, `airflow.py` | Solved airflow past fins, which the heat formulas are fitted to. `python3 -m sim airflow` reruns it, with a C compiler, in about ten minutes |
| `demo.py`, `drawings.py`, `render.py`, `figures.py` | The end-to-end run and its pictures |

## Rebuild the parts
Dimensions live in [`cad/scad/params.scad`](cad/scad/params.scad), prices and weights in [`docs/bom.csv`](docs/bom.csv). Also plain Python, nothing to install:

```
python3 cad/generate_parts.py     # about 40 s; every STL, drawing and render
python3 -m cad.weights --write    # recompute the weight, cost and part tables in docs/
python3 -m cad.dxf                # outlines of the flat parts, for the laser cutter
python3 -m cad.step               # exact solids of the machined parts, for a machine shop
```

The film and the picture of the spine need [Blender](https://www.blender.org) as well, and the film needs ffmpeg:

```
python3 cad/render_spine.py        # about 20 s
python3 cad/render_crown.py        # about 40 s
python3 cad/render_crown_room.py   # about 5 minutes
python3 cad/render_staff.py        # the whole staff in its dock, about 3 minutes
python3 cad/render_exploded.py     # the staff taken apart, about 4 minutes
python3 cad/render_tripod.py       # the three legs of G1 v1.3-H, folded and open, about 3 minutes
python3 cad/render_center_spool.py # G1 v1.5-H with every part named. --film draws its film. Needs Chrome and FFmpeg too
python3 cad/render_walkthrough.py  # about 12 minutes on an Apple M4 Max; --share 0.4 for a small draft in half that
```

| Module | What it does |
|---|---|
| `scad/*.scad` | The parts themselves, editable in OpenSCAD |
| `scad.py`, `kernel.py` | Read those files and turn them into closed solids |
| `parts.py`, `drawings.py`, `views.py`, `pictures.py` | Materials, dimensioned sheets and renders |
| `dxf.py` | Outlines of the parts that are cut from sheet, with true arcs, for a laser or waterjet shop |
| `assembly.py`, `fasteners.py`, `checks.py` | Collisions, screwdriver access, and light traced through the finished head |
| `crown_grip.py` | How much neck and hub give under the open crown's fins. Needs numpy; its results are kept |
| `eyetap.py`, `turret.py` | Block shapes that test whether the EyeTap and turret parts fit the finished head |
| `weights.py` | Weight, balance, heat, runtime and cost for each build and material |
| `render_walkthrough.py`, `render_spine.py`, `render_crown.py`, `render_crown_room.py`, `render_staff.py`, `render_exploded.py`, `render_tripod.py`, `studio.py` | The film and the pictures of spine, open crown and tripod, drawn in Blender from the same parts |

## License

Copyright (c) 2026 Mick Darling.

- **Software, firmware, simulations, scripts, and documentation:** licensed under the **GNU Affero General Public License v3.0** (`AGPL-3.0-only`). See [LICENSE](LICENSE).
- **Hardware designs (CAD, OpenSCAD, STEP, DXF, STL, PCB layouts, schematics, and mechanical drawings):** licensed under the **CERN Open Hardware Licence Version 2 — Strongly Reciprocal** (`CERN-OHL-S-2.0`). See [LICENSE-HARDWARE](LICENSE-HARDWARE).

Both licenses require **attribution** (preserving copyright and license notices) and **strong reciprocity** (sharing modifications under the same license when redistributed or made available). Third-party notices and dependency licenses are documented in [docs/THIRD_PARTY_LICENSES.md](docs/THIRD_PARTY_LICENSES.md).
