# G1 v1.3 · Three-fin crown and grip clearance

**Start with the tip planted.** This is a walking staff first. Lift it between plants, or open the tripod for longer stationary use. Three posts give the mirror more room to aim forward. For a straight shot through the annulus, park the mirror to the side at zero pan and start with the central 90% of each image dimension. The two load cases share the same head and thermal spine.

![G1 v1.3 plan, section through the rear fin and parked mirror, radiator clearance and load cases](figures/g1-v1.3.svg)

[Calculated results](figures/g1-v1.3.json) · [CAD study](../cad/three_fin.py) · [Tests](../tests/test_three_fin.py)

## Which drawing am I looking at?

Hardware numbers identify a drawing family independently of the software version. Put the number and variant on each new plate, render, video title and filename. A component study retains its own number when reused.

**It is printed on every one of them.** Figures and older plates have a line underneath, sheets have it in their title, and films have it on every frame. [`sim/versions.py`](../sim/versions.py) holds the list, and [a test](../tests/test_versions.py) fails if a picture is missing from it. Older plates keep their picture as it was. After drawing a plate, run `python3 -m cad.label`. Outlines for a laser cutter carry no words, since the laser would cut them.

| ID | How to recognize it | Role |
|---|---|---|
| G1 v0.9 | Closed head that turns, with a window all round | The first head. Studies that hold for any of the three below |
| [G1 v0.9-F](ARCHITECTURE.md) | Closed head, aluminium tube, five folding steel legs | The first staff |
| [G1 v0.9-D](LEGLESS_STAFF.md) / [v0.9-R](THERMAL_RADIATOR.md) | Plain ferrule in a dock / single top radiator | Earlier alternatives |
| [G1 v1.0](OPEN_CROWN.md) | Four posts on diagonals, solid deck | Reference for the [order sheets](BOM_AND_WEIGHTS.md), [overview](../cad/renders/overview.png) and [spine](THERMAL_SPINE.md) |
| [G1 v1.1](AXIAL_FLASHLIGHT_MODE.md) | Four posts, open center, swinging mirror | Axial prototype study |
| [G1 v1.2](CAM_CROWN.md) | Four posts, cam slide and four reflector panes | Direct comparison for the optics |
| **G1 v1.3-L** | Three posts, rear cable fin, touch pad, plain foot | Walking, tip planted between swings |
| **G1 v1.3-H** | Same head, round screen, three spring-loaded legs | Supported, floor mock-up |
| [G1 v1.4-H](TETHERED_HEAD.md) | Keyed release below grip and low USB-C payout | Detachable head on the tripod version |
| G1 | No staff in the picture, only its light | True for every G1: the same projector and filter |
| [G2](HOLODECK_HIRES.md) | Three 4K projectors | Study of a larger head, without a number yet |
| [Demo](WEEKEND_DEMO_QUICKSTART.md) | Projectors from a shop on a stand or tripod | The program at work, no staff |
| Early concept | Painted pictures, not from the CAD | Ideas from before the numbers |

## Steering and straight light

The posts sit at 60°, 180° and 300°. The rear post carries the cables. The stop follows it. The neck has 18 cooling ribs. The annular reflector still has four panes. These counts serve different purposes. The hub tabs, neck ears, rollers and deck fastener move with the design. The four camera-collar screws retain their original pattern.

- **Level wall.** The opening between the front posts grows from 90° to 120°. With the same projector and 24 × 14 sample points, the first shadow occurs at ±22° of pan, previously ±9°. The scan advances in whole degrees from center. A separate fin-only calculation gives a more conservative ±19° versus ±5.75°. Use the conservative range for planning. The projector’s instantaneous field of view stays the same.
- **Axial shot.** At zero pan the cam offsets the glass by 11 mm at a 12° mirror normal. The central ray passes straight up. The nominal 2.09 mm glass clearance alone misses edge clipping by the yoke and posts. On a 41 × 41 grid including corners, 97.86% of points clear at full field, 99.52% at 95% linear scale and 100% at 90%. Each point tests its center and four offsets of 0.75 mm. Keeping 90% in both directions uses 81% of the raster area. At 90° pan the full field clears only 79.42%. Require a verified forward park before evaluating axial mode.
- **Remaining checks.** The ten selected fixed-part pairs have zero modeled overlap to 0.001 mm³. Still check the entire moving sweep, cable flex, tolerances, vent paths, stiffness and the floor reflection through the new fin positions. The four-fin vibration and cooling results apply only to the older build. No firmware or interlock changes accompany this study.

## Walking comes first

With the tip planted on a level surface and the hand only guiding sideways, the ground takes the vertical weight. With a 5° lean the guiding force at the hook is about **3.4 N** on v1.3-L. The force rises with lean.

| Lean from vertical | 0° | 5° | 10° | 15° |
|---|---:|---:|---:|---:|
| Sideways hand force, v1.3-L | 0 N | 3.4 N | 6.8 N | 10.3 N |

Balance moments about the tip. The horizontal hand force is the weight times the balance height divided by the hook height, times the tangent of lean. The tip must resist the same horizontal force. This is a static model of the staff’s own weight. A step, a slipping tip, a user leaning on it or an offset mass changes the result. It gives no body-weight support rating.

**First mock-up test.** Compare a planted hold, short lift and replant, and a two-hand horizontal hold with a weighted dummy. Check that landing the tip does not fire a key, the grip stays neutral through the swing, and the folded legs stay latched and clear of the stride. Measure peak hand force, tip slip and switch errors. Recheck tripod stability separately with the legs deployed.

## Make the fingers available

Yamaha describes how a [saxophone shares support between several contact points](https://www.yamaha.com/en/musical_instrument_guide/saxophone/play/). Its [clarinet guide](https://data.yamaha.com/files/download/other_assets/0/335910/clarinet_en_om_b0.pdf) shows an adjustable thumb rest and strap ring. The useful principle here is to let the player release a key without shifting the instrument.

Keep the existing [reversible saddle](MODULAR_GRIP.md) over the base of the index finger. Adjust the sleeve rotation for fingertip reach independently of the load support. Compare two saddle heights with removable pads on a cold mock-up. Keep the thumb free to steer or touch the screen, index and middle fingers on the pad or two keys, and ring and little fingers loose for stability. Try a releasable back-of-hand strap for retention. Let the tip take the load when planted. For sustained lifted use, share the weight across two hands. Avoid hanging the staff from a thumb or neck.

Test both hands with an inert, supported dummy. Check whether the user can release every control without shifting aim, reach the stop with the other hand, open the hand to exit, and keep knuckles, gloves and strap clear of hot surfaces. The original grip study already found a reach problem for the stop. Resolve that before powered use.

| Estimate | v1.3-L | v1.3-H |
|---|---:|---:|
| Grip | B, 186 g | C, 208 g |
| Tripod | omitted | 721 g, 500 mm foot radius |
| Mass | 4.73 kg | 5.47 kg |
| Weight when lifted | 46.4 N | 53.6 N |
| Balance above tip | 997 mm | 910 mm folded, 881 mm open |
| Moment if held horizontally at the 1,199 mm hook | 9.34 N·m | 15.48 N·m, legs folded |

**The tripod accounts for 721 of the 743 g difference.** The difference matters most when lifting and swinging the staff. Moving a hand toward the balance point reduces leverage, but both balance points fall in the cooling zone. Keep hands off the blades. Test a separate insulated support below the lower bank if horizontal use matters. The supported estimate uses the [tripod as drawn in CAD](FREESTANDING_LEGS.md), with its weight folded and open. An earlier estimate of 423 g and 5.17 kg came from a simple model before the parts were drawn.

The calculation starts with the 4.602 kg open build. The axial top saves 115 g and the cam adds 135.8 g. Removing one steel post saves 45.4 g. The new neck adds about 27 g and the two radiator banks together save about 64 g. The grip and tripod are added once. Small mounting changes, wiring, pipe length and tube slot differences retain the old allowances. No indexing puck, dock or auxiliary support is included. Weigh the assembled parts before selecting a carry arrangement.

## Room for the hand

| From the tip unless stated | G1 v1.0 with grip overlaid | G1 v1.3 |
|---|---:|---:|
| Lower collar | 690–890 mm | 690–850 mm |
| Key center | 905 mm | 865 mm |
| Upper collar | 920–1,120 mm | 880–1,040 mm |
| Bare tube to grip at 1,101.5 mm | 18.5 mm overlap | 61.5 mm clear |
| Exposed blade to grip | 1.5 mm | 81.5 mm |
| Diameter over blades | 76 mm | 88 mm |
| Length of each of 16 blades | 160 mm | 120 mm |
| Approximate exposed broad faces | 645 cm² | 714 cm² |

The shorter banks move the upper edge down. Each blade projects 18.6 mm beyond the tube, up from 12.6 mm. That adds 10.7% broad-face area before corner rounding. The heat pipes shorten from 600 to 540 mm. Increased area alone cannot establish touch temperature. Check airflow, pipe contact, key access, snagging and sustained surface temperatures with an instrumented heater mock-up. Keep metal out from under the grip. The board fit tracked in #108 remains open.

## Reproduce

From the repository root with Python 3.10 or later, run the following. The study sets `v13=1`, `crown=1` and `spine=1` in the CAD evaluator. Legacy exports retain their original defaults so that their drawings remain reproducible.

```sh
python3 -m cad.three_fin > docs/figures/g1-v1.3.json
python3 -m cad.three_fin_drawing
pytest -q tests/test_three_fin.py
```

The drawing uses a CAD section through the rear fin and parked mirror. The plan and hand envelope are schematic. All results are simulated. The study has no build release or optical, thermal or mechanical safety sign-off.
