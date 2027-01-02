# Films of the program at work

Made by `python3 -m demos.render_video_showcase`. **Simulated:** the room, the people, the sensors and the motors. **Real:** the program. It made every picture that is on a wall here, and the light is followed from the lens to the wall or the eye. No real wall has been lit yet.

Click a title and the film plays in your browser.

| Film | Shows | Design | Length | File | Made by |
|---|---|---|---:|---|---|
| [A wall turns into a window](https://mickdarling.github.io/technostaff/#living-room) | A projector finds its wall with stripes and a webcam. Then the wall is a window for whoever walks past. In the light they see their own shadow, and when they turn round no light meets their eyes | Demo · one projector on a stand, no staff | 37 s | [MP4](demo_living_room_instantiated.mp4) | `6e2d118` |
| [A sharp picture that follows your eyes](https://mickdarling.github.io/technostaff/#foveated) | Two projectors and a mirror: small print turns sharp wherever somebody looks. Then the mirror's cable is pulled | Demo · two projectors and a mirror, no staff | 26 s | [MP4](demo_foveated_steering.mp4) | `6e2d118` |
| [Dark where the eyes are](https://mickdarling.github.io/technostaff/#eye-safety) | Somebody walks through the beam and looks into the lens. Their eyes stay dark, also when the graphics card's program is broken and paints everything white | Demo · one projector on a stand, no staff | 22 s | [MP4](demo_eye_safety_masking.mp4) | `6e2d118` |
| [Knock it over, and it is dark](https://mickdarling.github.io/technostaff/#open-crown) | The staff is nudged and stays lit. It is knocked over and goes dark. A mirror's motor runs away, and it goes dark too | G1 v1.0 · crown with four posts on a plain tube | 24 s | [MP4](demo_open_crown_safety.mp4) | `6e2d118` |

## A wall turns into a window

`demo_living_room_instantiated.mp4`, 1920 x 1080, 1108 frames

![demo living room instantiated scan](demo_living_room_instantiated_scan.jpg)
![demo living room instantiated grid](demo_living_room_instantiated_grid.jpg)
![demo living room instantiated window](demo_living_room_instantiated_window.jpg)
![demo living room instantiated own shadow](demo_living_room_instantiated_own_shadow.jpg)
![demo living room instantiated into the lens](demo_living_room_instantiated_into_the_lens.jpg)
![demo living room instantiated behind](demo_living_room_instantiated_behind.jpg)
![demo living room instantiated held still](demo_living_room_instantiated_held_still.jpg)

| Measured in the film | |
|---|---:|
| Spots on the wall that the made-up webcam read from the stripes | 11718 |
| Most that the picture is off its place after the scan, mm | 0.695 |
| Usual error of the eyes that the window is drawn for, cm | 5.471 |
| The same, and only one picture in twenty is worse, cm | 15.794 |
| The processor's work for one picture, ms | 6.073 |
| Most of the picture that the walker's body took away, % | 38.055 |
| Light on the walker's eyes while they looked into the lens, lux | 0 |
| What a white pixel would have thrown there, lux | 4801.72 |

## A sharp picture that follows your eyes

`demo_foveated_steering.mp4`, 1920 x 1080, 771 frames

![demo foveated steering set up](demo_foveated_steering_set_up.jpg)
![demo foveated steering sharp](demo_foveated_steering_sharp.jpg)
![demo foveated steering cable pulled](demo_foveated_steering_cable_pulled.jpg)

| Measured in the film | |
|---|---:|
| Dots of the second projector for one of the first, along a line | 2.046 |
| Width of the sharp picture, cm | 120.383 |
| Share of the time that the sharp picture lay where the reader looked | 0.622 |

## Dark where the eyes are

`demo_eye_safety_masking.mp4`, 1920 x 1080, 658 frames

![demo eye safety masking walks through](demo_eye_safety_masking_walks_through.jpg)
![demo eye safety masking turns back](demo_eye_safety_masking_turns_back.jpg)
![demo eye safety masking white out](demo_eye_safety_masking_white_out.jpg)

| Measured in the film | |
|---|---:|
| Brightest light on an eye, lux | 0 |
| The same without the program's masks, lux | 3882.09 |
| Pictures in which somebody was in the beam | 182 |
| Pictures that the broken drawing program painted white | 37 |
| Least distance from an eye to the first light, cm | 16.829 |
| How far ahead the eyes are foreseen, ms | 72.667 |

## Knock it over, and it is dark

`demo_open_crown_safety.mp4`, 1920 x 1080, 730 frames

![demo open crown safety nudged](demo_open_crown_safety_nudged.jpg)
![demo open crown safety nudged hard](demo_open_crown_safety_nudged_hard.jpg)
![demo open crown safety falling](demo_open_crown_safety_falling.jpg)
![demo open crown safety dark](demo_open_crown_safety_dark.jpg)
![demo open crown safety mirror runs away](demo_open_crown_safety_mirror_runs_away.jpg)

| Measured in the film | |
|---|---:|
| Gentle nudge: farthest lean, degrees | 0.912 |
| Gentle nudge: what a spirit level would say, degrees | 9 |
| Gentle nudge: the laser stayed on (1 is yes) | 1 |
| Hard nudge: farthest lean, degrees | 2.735 |
| Hard nudge: what a spirit level would say, degrees | 25.44 |
| Hard nudge: the laser stayed on (1 is yes) | 1 |
| Knocked over: lean when the computer made the picture black, degrees | 12.32 |
| Knocked over: from the shove to the black picture, ms | 153 |
| Knocked over: lean when the board cut the laser's supply, degrees | 12.963 |
| Knocked over: from the shove to the cut, ms | 162 |
| Motor runs away: from the fault to the cut, ms | 11.6 |
| Motor runs away: farthest that the mirror got outside its window, degrees | 0.704 |
| Motor runs away: time that it was lit outside its window, ms | 0.8 |
