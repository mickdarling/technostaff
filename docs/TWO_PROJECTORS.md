# Two projectors, one picture

**In short:** the medium demo's projector fills the wall. The small one stands behind two mirrors and draws a patch **twice as sharp** wherever there is something to see. A camera finds out where everything stands, so a tape measure is good enough for the building. You need both projectors, the [mirror kit](../procurement/TIERS_SML.md#pan-tilt-mount) ($217), some wood, and an evening. Why it works is in the [study](FOVEATED_PROJECTION.md#9-on-a-tripod).

> **Status:** all of it runs in a made-up room, down to every byte the servos send. **No real servo has moved and no real mirror has been lit.** Run the [medium demo](WEEKEND_DEMO_QUICKSTART.md) with one projector first.

## Where things stand

```
   wall │                                        crossbar ═╤═
        │                                       servo 1 ───┤  turns sideways
        │ ◄── to the wall ───────────────── ◇ servo 2      tilts. Glass on its corner, facing down and to the wall
        │                                   ▲ 16 cm
        │                                   ╱◄─ 6 cm ─▐████  sharp projector, level, facing the wall
        │      ▐███ wide projector      fixed glass
   ─────┴──────┴────────────────────────────┴──────────────
        0     1.18 m                       1.43 m    1.49 m
```

For a picture 2.20 m wide, `mirror new` prints these places. They count like all others: right of the lower left mark, out from the wall, up from the lower marks.

| | Right | Out | Up |
|---|---|---|---|
| Steered glass, where its two axes cross | 1.50 m | 1.43 m | 0.62 m |
| Fixed glass, where the light falls on it | 1.50 m | 1.43 m | 0.46 m |
| Sharp projector, front of its lens | 1.50 m | 1.49 m | 0.43 m |

- **The sharp projector stands level.** It has a lamp, and its [manual](https://library.ecu.edu/wp-content/pv-uploads/sites/242/2017/06/Optoma-Projector-Manual-16528640_hd146x.pdf) forbids tilting it by more than 15°. The fixed glass turns its light up instead. Keep 30 cm free beside its exhaust.
- **The fixed glass** leans 38° from upright, its upper edge toward the wall. Its middle lies 1 cm below the light's spot. Set higher, it would stand in the way of the light that comes back over it.
- **The steered glass hangs on its corner,** its middle 16 mm further up its slope than the axes. That way the same square lets it tilt 10° instead of 2°. At rest it leans 45°. The picture needs 6°. If the light falls 5 mm beside the middle, half of all rigs are left with less. So take your time over `mirror light`.
- **Both are front-surface mirrors.** An ordinary mirror shows everything twice. Hold them by their edges, and use a blower, not a cloth.
- **The grey sheet** goes before the sharp projector's lens with a finger's width of air. Feel it after ten minutes.

## Wire it

1. **Never 12 volts.** These servos take 3.7 to 6 V. Join the 5 V supply to the screw terminals of the power board. Check plus and minus twice.
2. USB adapter to the computer, adapter to the power board, servos to the power board.
3. **Both servos leave the factory as number 1.** Plug in one, say `mirror id 1`, and it is the one for sideways. Unplug it, plug in the other, say `mirror id 2`. Then plug in both.
4. Say `mirror turn 0 0` before you screw anything on. The servos go to the middle of their travel. Mount the glass so that it points straight at the wall there.
5. Switch keystone off on both projectors. Connect both as displays of their own.

## Run it

```
python -m demos.living_room_demo scan                # the wide projector alone. align does it too
python -m demos.living_room_demo mirror new          # writes the places above into room.json
python -m demos.living_room_demo mirror id 1         # with only that servo plugged in; then the other as 2
python -m demos.living_room_demo mirror turn 10 5    # right and up? If not, set that servo's "sign" to -1
python -m demos.living_room_demo mirror light        # a grey disc: bring its cross to the middle of both mirrors
python -m demos.living_room_demo mirror measure      # dots and greys, about a minute and a half
python -m demos.living_room_demo mirror run          # s, g, space and escape as before
```

- **After `mirror light`,** measure the three places again and correct them in `room.json`. Two centimetres are good enough.
- **During `mirror measure`** the room is dark, the camera stands still, and nobody walks through the light. At the end it says how well it fits, and what to put right if it does not.
- **The glass does not follow every glance.** It turns when you look more than 2.5° away from where it points. Until then the sharp patch moves inside its picture. Otherwise the noise of the webcam would keep it trembling.
- **With more than two displays** the program asks which one is the sharp projector: `"display"` under `"mirror"`.
- **Whenever something is knocked,** measure again. A degree at the glass is 5 cm on the wall.

## If it looks wrong

| You see | It is probably |
|---|---|
| No sharp patch, but the wide picture is whole | The servos do not answer. That is how it should fail. Is the 5 V supply on? |
| Everything twice, a little apart | Something has moved: `mirror measure` |
| A bite out of the patch's edge | The light misses a glass: `mirror light`, then `mirror measure` |
| The patch is brighter or darker than its surroundings | The camera did not hold its exposure. Measure again in the dark |
| A faint grey rectangle round the patch | The grey sheet is missing |
| The patch comes late, or everything is jerky | Two pictures are much to draw for a processor. `doctor` says how long one takes, and whether the graphics card can do it. If not, set `"draw_width"` under `"mirror"` to 640 |

## Safety

- **Nobody looks into either lens or into a mirror.** The dark patches follow eyes in front of the wall. **They do not protect anyone who puts their head between the lens and the mirrors.** Put cardboard round that space, open toward the wall and away from the exhaust.
- **Only Class 1 or 2, or Risk Group 0 to 2.** Nothing but the servos themselves says where the glass points. The [watch for a steered mirror](FOVEATED_PROJECTION.md#8-warping-and-eye-safety) needs sensors that this rig does not have ([#55](https://github.com/mickdarling/technostaff/issues/55)). The program refuses anything stronger here. Neither maker states a risk group for these two, so read the labels.
- **If a servo falls silent, the sharp picture goes black with the next frame.** If the program dies, the servos stop within half a second, **but the last picture may stay on the wall**. The switch is the black board.
- **The servos push with a finger's force and no more.** They hold to that by themselves. The angle is limited only by the program, so leave the glass room to swing, and take the 5 V away before you reach in.

## Not known yet

Whether the bought frames carry the glass without shaking. How warm the grey sheet gets. Where in the lens the light really starts: 5 cm behind its front is a guess, and `mirror measure` corrects it. Whether you will like it: that is what the evening is for.
