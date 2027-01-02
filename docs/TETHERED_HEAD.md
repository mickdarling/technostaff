# G1 v1.4-H · A detachable projector and grip

> **Replaced by [G1 v1.5-H](CENTER_SPOOL.md).** There the cable comes out of the middle of the staff and goes back in by itself. Here it hung outside and had to be wound up by hand, and that was turned down. This page stays for its weights and its list of what one USB-C lead has to do.

**Plant the heavy staff on its three legs, then lift the grip and everything above it as one unit.** The battery, computer, cooling spine and key stay on the floor. The stop, controls, cameras, projector and three-fin crown stay in hand. A single continuous USB-C cable pays out from the base. The [v1.3-L walking staff](THREE_FIN.md) stays unchanged.

![G1 v1.4-H detached configuration and release joint in three positions](figures/g1-v1.4-h.svg)

[Joint CAD](../cad/scad/tether_joint.scad) · [Load and cable model](../cad/tether.py) · [Results](figures/g1-v1.4-h.json) · [Tests](../tests/test_tether.py)

## A lighter lift, still top-heavy

[v1.3-H](THREE_FIN.md) weighs **5.47 kg** before the release hardware. That includes the [tripod as drawn in CAD](FREESTANDING_LEGS.md), 721 g with its center 110 mm above the tip when the legs are open. The proposed coupling, adapters, cable and payout pack bring the assembled estimate to **6.05 kg**. Detached, roughly **2.55 kg** travels in the hand. That saves about half the weight of lifting the original heavy staff. Walking still favors a planted tip.

| Design allowance | Low | Working estimate | High |
|---|---:|---:|---:|
| Upper hardware, including its half of the release | 100 g | 180 g | 300 g |
| Base hardware, including payout and release | 200 g | 300 g | 450 g |
| Cable mass and share borne by hand | 80 g × 25% | 100 g × 50% | 160 g × 75% |
| In hand | 2.44 kg | 2.55 kg | 2.74 kg |
| On tripod | 3.41 kg | 3.50 kg | 3.64 kg |
| Assembled | 5.85 kg | 6.05 kg | 6.38 kg |

The hand carries about 25 N at rest. The balance point sits **278 mm toward the crown from the hook**. Tilting the axis 15° creates about 1.8 N·m of gravitational moment there. Horizontal, it reaches 7.0 N·m. Keep the grip upright and steer with the existing mirror where possible. Compare two-handed support with a forearm rest on a cold dummy before committing to the grip. Keep the fingers free, the stop accessible and the cable clear of both hands.

The upper section accounts for 2.324 kg before additions. The model splits the carbon tube by length, assigns 35% of the harness, half the fasteners, half the switch saddles, half the camera link and two thirds of the circuit boards to the hand. It retains the old wiring allowance until the new harness is weighed. The [v1.3 results](figures/g1-v1.3.json) supply the neck, fin and mirror corrections, walking mass and grip C adjustment. The new upper parts are lumped at 1.15 m. Recompute with the final board designs. The range shows how the estimates change with the assumed parts.

## Unlock below the hand

The split at 1,071 mm sits between the upper radiator collar ending at 1,040 mm and the grip starting at 1,101.5 mm. The two 22 mm bands leave **9 mm below and 8.5 mm above**. The release occupies much of the old insulating gap. Check heat conduction and finger clearance again. Keep the cable on the opposite side from the sliding keeper.

1. **Plant and unload.** On an unpowered dummy, deploy and lock the three legs, support the head and free the cable from its storage guides.
2. **Release.** Move the orange keeper 40 mm sideways. Its two plates clear both grooves together. A secondary catch and a captive keeper guide still need design.
3. **Lift.** Raise the grip 22 mm to clear an 18 mm pilot. The alignment tab keeps the optical axes indexed on return. The cable stays connected outside the joint, so there is no twist or blind electrical mate.
4. **Reseat.** Support the upper unit until the tab seats and the keeper is fully retained. Stow the slack before folding the legs. A partial seat, snag or power reconnection must leave projection disabled.

The nominal CAD samples 116 part pairs at successive positions. The intended path has no modeled interference. With the keeper engaged, a 2 mm lift produces 545 mm³ of interference. A 90° misalignment blocks seating. These are geometry checks only. The pilot has 0.25 mm radial clearance. The four solids would weigh about 200 g in solid aluminum, already counted within the hardware budgets. Tube bonding, wear, tolerance stack, secondary retention, impact and bending under walking loads remain open. Do not use this mock-up to support a person.

## Cable payout

Start with a removable low cassette. Wind the continuous cable in a figure eight over two fixed posts and peel the loops off by hand. This arrangement avoids spring tension, shaft twist and electrical slip rings. It needs manual restowing. A powered or spring reel would need its own force, signal and fatigue tests.

- **Stowage.** At 98 mm post spacing and a 35 mm cable centerline radius, two loops take 937 mm. The path from the 400 mm outlet to the joint takes about 678 mm. Allowing 300 mm for both ends leaves just **85 mm** for crossings and guide routing. At 40 mm radius it is **13 mm short**. Get the actual dynamic bend specification before sizing the cassette. Keep the pack clear of folded legs, the key and the hot blade banks. Use a removable pack for the first stationary trial.
- **Reach.** From 2 m of cable, reserve 300 mm at the ends and 200 mm of slack. On the upright handset, the cable attaches 128 mm below the hook. The modeled sideways reach from the base outlet is **1.34 m** at a 1.2 m hook height, **1.14 m** at 1.5 m and **0.79 m** at 1.8 m. Real drape and obstructions can reduce it.
- **Tugs.** With three feet 500 mm out, the weak edge is 250 mm from the shaft. On the [3° slope used for the tripod study](FREESTANDING_LEGS.md), the estimated horizontal force to tip the detached base rises from **7.0 N** at the joint to **18.5 N** at the low outlet. With a 45° upward tug at the low outlet the estimate drops to **14.0 N**. The calculation omits cable ballast and includes a 150 g cassette offset 100 mm. Sliding, shock and individual foot motion can occur earlier. Use these estimates only for comparing outlet positions. Measure payout drag, snags, sliding and lift with dummy loads and independent restraint.

## What one USB-C lead has to do

**The existing electronics cannot plug straight into this tether.** The [current harness](ELECTRICAL_AND_HARNESS.md) sends HDMI to the projector and carries camera signals separately. The camera ribbon adapter uses an HDMI-shaped cable for CSI signals. The [CM5 interfaces](https://www.raspberrypi.com/products/compute-module-5/) include HDMI, USB and MIPI. A USB-C socket alone supplies no video conversion.

| Function | Candidate path to test with disconnected projector power |
|---|---|
| Video to head | Base HDMI-to-DisplayPort conversion and USB-C source controller, then head-side DisplayPort-to-HDMI conversion. Measure added delay and frame timing. |
| Cameras and controls to base | Camera aggregation with a CSI-to-USB bridge and a USB hub. Test simultaneous capture, timestamps, trigger alignment and frame loss while sending video. |
| Power | Base PD source and head PD sink with local regulated rails. Measure peak load, startup, connector temperature and voltage drop on the full cable, coiled and paid out. |
| Stop and interlock | Preserve independent hardware interruption at the head and base. Resolve the two physical stop paths before any powered optical trial. A USB message alone cannot serve as the stop. |

[VESA documents simultaneous video, SuperSpeed data and power over a suitable USB-C link](https://www.displayport.org/faq/). Verify the exact cable and both endpoints in that mode. A charge rating alone does not establish data capability. The [USB-IF cable guidance](https://www.usb.org/cable_connector) is a starting point. Use a display, camera fixtures and a dummy electrical load first. Keep the laser supply disconnected. If independent protection cannot be demonstrated over this architecture, keep the detachable mode unpowered until the interface is redesigned. No change to existing firmware, arming logic or order sheets.

## Reproduce

```sh
python3 -m cad.tether > docs/figures/g1-v1.4-h.json
python3 -m cad.tether_drawing
pytest -q tests/test_tether.py
```

Open the joint file with `withdraw=0, lift=0`, then `withdraw=40, lift=0`, then `withdraw=40, lift=22`. Dimensions are millimeters. The drawing renders these three CAD positions. The whole staff and payout sketch show the intended arrangement. The electrical system, cassette and powered operation remain proposals.
