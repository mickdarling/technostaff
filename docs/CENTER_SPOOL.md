# G1 v1.5-H · The cable lives inside the staff

**This is the latest design of the heavy staff.** Put the legs down, turn a gold ring, and the grip lifts off with its controls and the projector crown. A USB-C cable follows it out of the middle of the shaft. Set the unit back, and springs pull the cable in until nothing of it is left to see.

![The staff from outside and cut open: legs down, ring turned, unit lifted off, cable out and back in](../cad/renders/g1-v1.5-h/g1-v1.5-h-film.gif)

It takes the place of [v1.4-H](TETHERED_HEAD.md), whose cable hung outside and had to be wound up by hand. The [walking staff v1.3-L](THREE_FIN.md) has no joint and stays as it is.

> **A design study.** The parts are drawn and checked for fit by calculation. Nothing is built, and no cable has been tried. [One question decides whether it works](#the-open-question-the-cable): the cable has to be thinner and softer than any found on sale so far.

## Which part is which?

![The staff joined, the base on its legs, and the unit in the hand, with every part named](../cad/renders/g1-v1.5-h/g1-v1.5-h-overview.jpg)

| In the pictures | Part | What it does | Stays or goes |
|---|---|---|---|
| Black, with three thin posts | Projector crown | Throws the picture. Mirror, ring of mirrors and three fins, as in v1.3 | In the hand |
| White band | Cameras all round | See the room, and people | In the hand |
| Dark green | Grip with the controls | Keys and wheel for the fingers, a screen for the thumb, hooks for the weight | In the hand |
| Red, above the grip | Stop button | Cuts the light | In the hand |
| **Gold ring, red catch** | Lock ring | Holds the two halves together. A 60° turn lets go | In the hand |
| **Gold, on top of the base** | Bell | A smooth flare that the cable slides over, whichever way you walk | On the legs |
| **Orange** | USB-C cable | Power and picture | Between them |
| Dark blades | Cooling blades | The computer's heat, as in v1.3 | On the legs |
| Blue | Three spring-loaded legs | A foot opens them. [The tripod of v1.3-H](FREESTANDING_LEGS.md) | On the legs |

![The unit in the hand, from the front and from the back](../cad/renders/g1-v1.5-h/g1-v1.5-h-handheld.jpg)

## How it comes off

![Legs down, turn the gold ring, lift it off, set it back](../cad/renders/g1-v1.5-h/g1-v1.5-h-steps.jpg)

The joint is that of a clarinet. A long metal tenon on the base goes into a sleeve in the grip and takes the bending. The gold ring only keeps it from coming out. One tooth lets the unit seat in a single position, so the mirror points the same way every time.

**The ring must not turn while the legs are folded.** Otherwise the staff could come apart in the hand of somebody walking. That needs a pin in the joint, pulled by the last few millimetres of the pedal's travel, and a broken wire has to leave it locked. This pin is not drawn yet.

## Where the cable goes

![The spool cut open, with the cable in and with the cable out](../cad/renders/g1-v1.5-h/g1-v1.5-h-spool.jpg)

There is no drum. Three wheels ride on a carriage in the shaft, and two stand still at the top. The cable runs up and down between them six times. Pull at it, and the carriage rises: **1 cm of its travel gives 6 cm of cable**. Two flat springs, like those in a tape measure, always pull the carriage down.

The cable is one piece from the computer to the plug. It never twists and has no sliding contacts. The whole spool is a cartridge that slides out of the top of the base.

![The base cut open from foot to joint: battery, safety boards, computer, heat pipes, key, spool and bell](../cad/renders/g1-v1.5-h/g1-v1.5-h-inside.jpg)

It lies where the shaft was nearly empty, between the cooling blades. Two things had to move. The lower blades sit 25 mm higher, and the arming key is now below them, on the side. The heat pipes, the battery and the computer stay where they were. The pipes run on up to the blades, beside the spool. Both cutaways leave that part of them out, because it would hide the wheels.

## In numbers

| | |
|---|---:|
| Cable that comes out | 1.64 m |
| Reach to the side, grip at 1.2 m, a little slack kept | 1.37 m |
| Pull to get it out, straight up / sideways over the bell | 2.6 N / 3.6 N |
| Pull with which it goes back | 1.3 N |
| The same, if one of the two springs breaks | 0.3 N |
| Lift before the unit is free | 64 mm |
| Weight together, legs down | 6.03 kg |
| Weight in the hand, with half of the cable | 2.57 kg |
| Weight left on the legs | 3.44 kg |
| Added by joint and spool: base / hand | 354 g / 219 g |
| Level pull at the bell that tips the base, on a level floor / on a 3° slope | 7.4 N / 6.6 N |

The unit weighs about as much as in v1.4-H and is still **top-heavy**: it balances 275 mm above the hooks. Carry it upright, with two hands for anything longer than a moment.

The pull to tip the base is only about twice the pull of the cable. Somebody who walks on when the cable has ended can pull the base over. So the last 30 cm of the cable should have another colour, and a sensor on one wheel could warn earlier.

The pulls stand on a guess: that the cable is 2 N·mm harder to bend than to let straighten. Up to 4.4 N·mm the springs still bring it home. Cable weight, wheel friction and everything electrical are estimates as well.

## What is checked, and what is not

**Checked by calculation**, in [`cad/center_spool.py`](../cad/center_spool.py), with [results](figures/g1-v1.5-h.json) and [tests](../tests/test_center_spool.py):

- 648 pairs of parts, with the cable in, half out and out, while the ring turns, while the unit lifts, and with the legs folded. None overlap.
- The cable touches only its wheels, the guide at the top and the bell. To everything else it keeps at least 0.5 mm, and 1.1 mm to itself.
- Locked, the unit cannot rise by 1 mm. Unlocked, nothing holds it. Turned by 120°, it does not go in.
- Held level by the grip alone, with its legs folded, the staff bends the joint with 19 N·m. At 40 N·m the tenon is stressed to 16 MPa, a small part of what aluminium bears. A stumble or a fall can do more, and has not been worked out.

**Not checked. Only hardware can tell:**

- Whether any suitable cable lives with these bends, and for how long.
- Whether the cable runs back in by itself, also slowly, sideways, and after a year.
- Play and wear in the joint, glue, shocks, dust, and a hand in the way.
- How long the springs last, and what happens when one breaks.
- Heat. The cartridge fills part of the shaft between the blades, and the cable lies close to the warm heat pipes.
- Everything electrical.

## The open question: the cable

The wheels bend the cable to a radius of **15 mm**. More does not fit in the shaft. The drawn cable is 4 mm thick. What makers promise is far from that:

| Cable | Thickness | Smallest bend |
|---|---:|---:|
| [Newnex, high-flex USB 3](https://newnex.com/high-flex-active-usb-3-cable.php), for six million bends | 6.3 mm | 12 times its thickness, 75 mm |
| [Delock 84255](https://www.tme.eu/Document/3c98faa2964afe0356270270b094a541/DELOCK-84255_EN.pdf), optical USB-C | 6.5 mm | 60 mm |
| [Delock 81607](https://www.tme.eu/Document/32e9a390596f3cf9d2de8a4037813070/DELOCK-81607_EN.pdf), glass fibre and copper, USB-C to DisplayPort | 4.8 mm | 48 mm |
| [Cicoil, flat USB](https://cicoil.com/usb-cable/flex), for ten million bends | flat | 38 mm |
| **Needed here** | **4 mm** | **15 mm** |

Newnex and Cicoil speak of millions of bends, and this staff needs thousands. But L-com, which sells both kinds, says that an [ordinary USB cable fails after about a thousand](https://l-com.com/usb-usb-30-high-flex-type-a-male-to-type-c-male-cable). Each trip out and back bends it up to ten times, so that would be a hundred trips. Length is a second limit: the lead is 2.6 m, and passive USB-C cables for 5 Gb/s [end at about 2 m](https://cablematters.com/blog/USB-C/how-long-can-a-usb-c-cable-be).

Three ways on, in this order:

1. **Ask a cable maker** for a bundle of very thin coaxial wires with two soft supply wires, in a silicone jacket of 4 mm, and for its life at 15 mm.
2. **Send less.** A plain USB 2 lead is thinner and softer. The picture would have to be compressed in the base and unpacked in the hand. That costs time, and the [dark patch over the eyes](EYE_SAFE_ANTIMAP.md) has to follow a face quickly. Measure that first.
3. **Pay out less.** With two riding wheels in place of three, about 1.1 m comes out of a lead of about 2 m. The bends stay as tight.

If all three fail, this spool does not work in this shaft, and a wider shaft or a wireless picture has to be looked at.

## Why not a drum?

| Way to hide 1.6 m of cable in a 47 mm bore | Why it was not chosen |
|---|---|
| A drum round the axis, with slip rings | Sliding contacts for 5 Gb/s, and something has to lay the cable in even turns |
| A basket, with the cable pulled from its middle | Every turn that comes out twists the cable once, about nine times a metre |
| A coiled cable, as on a telephone | It pulls harder the further you go, and hangs in curls. Simple, so a good first mock-up |
| A weight in place of the springs | About 1 kg more, and it only works upright |
| **Wheels and springs** | **Chosen.** One whole cable, no twist, an even pull. The price is five tight bends |

## Safety and wiring

**Detached, this is a cold mock-up. The laser supply stays disconnected.** No firmware, arming rule or order sheet changes here.

- **Stop, covers and key are one hardwired chain today**, and a USB-C cable has no spare wires for it. A message over USB cannot take its place. Stop, covers, photodiodes and motion sensor are all in the unit in the hand. So the next study should move the interlock board there too, and leave the key in the base as the switch of its supply.
- **The unit has no battery.** Cut or unplug the cable, and its supply is gone. Whether the light goes with it fast enough has to be measured, not assumed.
- **Picture and power over one USB-C lead** need a converter at each end. [The list for v1.4-H](TETHERED_HEAD.md#what-one-usb-c-lead-has-to-do) still holds.
- **The springs hold energy.** Together they pull with 12 N. Hold the carriage before opening the cartridge, and never let the plug fly back.

## First things to try

None of these needs the laser, and the first costs almost nothing.

1. **Bend it.** Hang a cable over a 30 mm wheel with a weight on each end. Add weight to one side until it moves. That gives the number on which all the pulls stand. If it takes more than 60 g, the springs will not bring this cable home.
2. **Wear it.** Run the same cable over that wheel ten thousand times, with a tester on its wires.
3. **Build the cartridge alone**, with printed wheels and a dead cable, in a clear tube of 47.6 mm bore. Try it upright, tilted and lying.
4. **Build the joint alone** and hang weights on it. Then try the ring with cold, wet and gloved hands.
5. **Tip the base on purpose**, with a dead weight for the battery and a spring balance at the bell.

## Make it again

```sh
python3 -m cad.center_spool              # parts, checks and results, about 3 minutes
python3 cad/render_center_spool.py       # the pictures. Needs Blender, Chrome and FFmpeg
python3 cad/render_center_spool.py --film
pytest -q tests/test_center_spool.py
```

The parts are in [`cad/scad/center_spool.scad`](../cad/scad/center_spool.scad), and as STL files in [`cad/spool/`](../cad/spool). The lock ring is drawn in one piece. To go over its sleeve it has to be two halves, screwed together.
