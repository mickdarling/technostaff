#!/usr/bin/env python3
"""Draw ``cad/renders/staff_exploded.png``: the staff to build taken apart along its length, in a studio (#93).

    python3 cad/render_exploded.py            # a few minutes; needs Blender 4.2 or later. Overnight only, see #93

The staff lies on its side in two rows, foot to the left. Above, the foot end and the tube with its cooling blades, and
what the tube hides, battery, safety board, computer, heat pipes and wiring, lifted out above it near its place. Below,
the head end, from the camera collar to the deck, with the projector and its boards lifted out of the neck. An A at the
tube's end and at the collar, and a line of words, show where the second row goes on. Each group of parts is moved
along the staff's axis. Shapes and places are the CAD model's own; only the moves are chosen, and the camera sees it
without perspective, so every part keeps its true size against the others, in both rows.
"""

from __future__ import annotations

import json
import math
import sys
import tempfile
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent))

from cad import studio  # noqa: E402

SIZE = 2400, 1150
TURN = -75.0  # degrees about the staff's own axis, so that the mirror faces the camera
ROWS = ((0.0, 0.0), (-1.61, -0.50))  # m: where each row is moved, along and down. The second starts under the first
LEFT, RIGHT = -0.40, 1.38  # m: what both rows span
# group -> (parts, metres along the axis, metres lifted out of the tube, row)
GROUPS = {
    "dock": (("dock_base", "dock_socket", "dock_contacts", "dock_mat"), -0.34, 0.0, 0),
    "foot": (("ferrule", "tip_ring", "contact_board"), -0.15, 0.0, 0),
    "tube": (("spine_tube", "spine_collars", "spine_blades", "switch_saddles", "stop_button", "key_switch"),
             0.0, 0.0, 0),
    "battery": (("battery_sleds", "cells", "battery_wires", "safety_sled", "relay", "interlock_board",
                 "protection_board", "main_fuse"), 0.0, 0.15, 0),
    "computer": (("compute_sled", "processor", "accelerator", "spine_shoe", "heat_pipes", "supply_and_fan"),
                 0.06, 0.15, 0),  # in the tube it follows the safety board directly
    "wiring": (("safety_loom", "work_loom"), 0.0, 0.09, 0),
    "collar": (("camera_ring", "camera_core", "ring_cameras", "camera_board", "ring_electronics", "ribbon_couplers",
                "tof_boards"), 0.0, 0.0, 1),
    "neck": (("crown_neck", "crown_vents", "crown_fan", "crown_lid", "filter_glass", "filter_eye", "photodiodes"),
             0.20, 0.0, 1),
    "engine": (("crown_cradle", "projector", "module_clamps", "video_board", "beam_camera", "crown_shelf",
                "crown_electronics", "reed_switches"), 0.20, 0.17, 1),
    "fins": (("crown_fins", "crown_cable_fin", "crown_films"), 0.42, 0.0, 1),
    "mirror": (("crown_yoke", "crown_tray", "crown_mirror", "trunnion_pin", "trunnion_bearing", "tilt_motor"),
               0.64, 0.0, 1),
    "hub": (("crown_hub", "top_bearing", "pan_motor", "crown_drives", "crown_board"), 0.84, 0.0, 1),
    "deck": (("crown_deck", "crown_posts", "deck_cameras"), 1.02, 0.0, 1),
}
MOVE = {item: (along + ROWS[row][0], up + ROWS[row][1]) for items, along, up, row in GROUPS.values() for item in items}
NAMES = {"dock": "dock", "foot": "ferrule", "tube": "carbon tube 132 cm long, cooling blades, stop button",
         "battery": "battery, safety board", "computer": "computer, heat pipes",
         "wiring": "projector cables", "collar": "camera collar", "neck": "neck, vents, fan inside",
         "engine": "projector and its boards", "fins": "three more fins", "mirror": "mirror and yoke",
         "hub": "hub and pan motor", "deck": "deck and its cameras"}
LOOKS_DOWN = 23.6  # degrees: the camera's, so that the words face it
LOOK = {"aluminium": "ferrule dock_socket",
        "carbon": "spine_tube",
        "light": "camera_ring",
        "steel": "tilt_motor pan_motor trunnion_pin trunnion_bearing top_bearing key_switch relay",
        "anodised": "crown_deck crown_cradle spine_shoe spine_collars spine_blades switch_saddles",
        "plate": "dock_base",
        "rubber": "dock_mat tip_ring",
        "red": "stop_button",
        "mirror": "crown_mirror filter_glass filter_eye",
        "board": "camera_board ring_electronics ribbon_couplers tof_boards video_board beam_camera crown_electronics "
                 "crown_drives crown_board interlock_board protection_board processor accelerator contact_board "
                 "deck_cameras ring_cameras photodiodes dock_contacts reed_switches",
        "cells": "cells",
        "copper": "battery_wires main_fuse heat_pipes",
        "purple": "safety_loom",  # the two cables: neither may look like a heat pipe
        "blue": "work_loom",
        "case": "projector supply_and_fan"}
WEARS = {item: name for name, items in LOOK.items() for item in items.split()}


WORDS_AHEAD = 0.2  # m: the words stand this far in front of the parts, so that none cuts through them
JOINT = {"tube": 1, "collar": -1}  # the collar goes on the tube's upper end: an A at both
JOINED = "A goes into the collar at A"
CABLE_FIN = "cable fin"  # the straight one, on top: it has a name of its own, or it looks like a mistake
LETTER = 0.0128  # m: how wide a letter is on average
OVER = {"battery", "computer", "engine", "deck"}  # named above: lifted out, or close to its neighbour


def labels() -> list[tuple[str, float, float]]:
    """Each group's name, and where its baseline goes, in metres: under the group, or over it.

    Without perspective a part round the axis shows as a band as high as it is wide, round its middle. The words stand
    in front of it, so the camera, which looks down, sees them lower by that much: it is added back."""
    from cad import assembly as asm

    down = math.radians(LOOKS_DOWN)
    out = []
    for group, (items, along, up, row) in GROUPS.items():
        boxes = [asm.place(i, None, "built") for i in items]
        low, high = min(b.lo[2] for b in boxes) / 1000, max(b.hi[2] for b in boxes) / 1000
        reach = max(max(abs(b.lo[0]), abs(b.hi[0]), abs(b.lo[1]), abs(b.hi[1])) for b in boxes) / 1000
        x = 0.5 * (low + high) + along + ROWS[row][0]
        middle = (up + ROWS[row][1]) * math.cos(down)  # on the screen, in metres
        beside = (middle - 0.013 + WORDS_AHEAD * math.sin(down)) / math.cos(down)  # at the height of the axis
        if group == "wiring":  # over their upper ends, past the heat pipes
            out.append((NAMES[group], RIGHT + 0.03 - 0.5 * LETTER * len(NAMES[group]), beside + 0.050))
            continue
        edge = middle + reach + 0.03 if group in OVER else middle - reach - 0.03 - 0.026  # a letter is 26 mm high
        out.append((NAMES[group], x, (edge + WORDS_AHEAD * math.sin(down)) / math.cos(down)))
        if group == "fins":
            over = middle + reach + 0.042
            out.append((CABLE_FIN, x, (over + WORDS_AHEAD * math.sin(down)) / math.cos(down)))
        if group in JOINT:  # the two ends that go together, where one row stops and the other begins
            end = (high + 0.03 if JOINT[group] > 0 else low - 0.03) + along + ROWS[row][0]
            out.append(("A", end, beside))
            if JOINT[group] > 0:  # level with the tube's own name, as far right as the picture goes
                out.append((JOINED, RIGHT + 0.03 - 0.5 * LETTER * len(JOINED), out[-2][2]))
    return out


def jobs() -> dict[str, tuple]:
    from cad import assembly as asm

    return {i: (i, None, "built", None) for i in asm.legless("built") + asm.DOCK}


def draw(meshes: Path, out: Path, share: float) -> None:
    import bpy

    scene = studio.fresh()
    studio.sky(scene, (0.62, 0.64, 0.68), 0.22)
    paint = {"black": studio.paint("nylon", (0.040, 0.042, 0.047), 0.5),
             "light": studio.paint("light", (0.66, 0.67, 0.69), 0.42),
             "aluminium": studio.paint("aluminium", (0.46, 0.48, 0.51), 0.32, 1.0),
             "steel": studio.paint("steel", (0.58, 0.59, 0.61), 0.22, 1.0),
             "anodised": studio.paint("anodised", (0.075, 0.080, 0.090), 0.36, 0.7),
             "carbon": studio.carbon(),
             "plate": studio.paint("plate", (0.055, 0.057, 0.062), 0.42, 0.4),
             "rubber": studio.paint("rubber", (0.018, 0.018, 0.020), 0.85),
             "red": studio.paint("stop", (0.62, 0.03, 0.02), 0.35),
             "mirror": studio.paint("mirror", (0.93, 0.95, 0.96), 0.02, 1.0),
             "board": studio.paint("board", (0.04, 0.17, 0.09), 0.45),
             "cells": studio.paint("cells", (0.10, 0.30, 0.62), 0.4),
             "copper": studio.paint("copper", (0.55, 0.30, 0.12), 0.35, 1.0),
             "purple": studio.paint("safety loom", (0.36, 0.20, 0.55), 0.5),
             "blue": studio.paint("work loom", (0.03, 0.12, 0.42), 0.5),
             "case": studio.paint("case", (0.10, 0.12, 0.15), 0.35, 0.6)}
    for item in jobs():
        along, up = MOVE[item]
        thing = studio.load(meshes / f"{item}.stl", paint[WEARS.get(item, "black")], (along, 0.0, up))
        thing.rotation_mode = "ZYX"  # first round the staff's own axis, then laid on its side
        thing.rotation_euler = (0.0, math.radians(90.0), math.radians(TURN))

    words = studio.paint("words", (1.0, 1.0, 1.0), 0.9, glow=2.5)
    for text, x, z in json.loads((meshes / "labels.json").read_text()):
        bpy.ops.object.text_add(location=(x, -WORDS_AHEAD, z), rotation=(math.radians(90.0 - LOOKS_DOWN), 0.0, 0.0))
        word = bpy.context.object
        word.data.body, word.data.size, word.data.align_x = text, 0.032, "CENTER"
        word.data.materials.append(words)
        word.visible_shadow = False

    floor = studio.paint("floor", (0.30, 0.31, 0.33), 0.7)  # darker than the silver parts, so they stand out
    bpy.ops.mesh.primitive_plane_add(size=60.0, location=(1.0, 0.0, ROWS[1][1] - 0.16))
    bpy.context.object.data.materials.append(floor)

    left, right = LEFT, RIGHT
    middle = 0.5 * (left + right)
    studio.soft_light("key", (middle + 0.6, -2.2, 2.2), (middle, 0.0, 0.0), (2.4, 1.2), 150.0)
    studio.soft_light("fill", (middle - 1.2, -2.6, 0.6), (middle, 0.0, 0.0), (2.0, 1.6), 45.0)
    studio.soft_light("rim", (middle, 2.0, 1.8), (middle, 0.0, 0.0), (3.0, 0.6), 90.0, (0.85, 0.92, 1.0))

    camera = studio.add_camera(scene, 50.0)
    camera.data.type = "ORTHO"
    camera.data.ortho_scale = 1.08 * (right - left)
    studio.aim(camera, (middle, -5.0, 1.95), (middle, 0.0, 0.5 * ROWS[1][1] + 0.02))
    scene.render.resolution_x, scene.render.resolution_y = SIZE
    scene.render.resolution_percentage = round(100 * share)
    where = studio.cycles(scene, 256)
    scene.render.image_settings.file_format = "PNG"
    scene.render.image_settings.compression = 90
    scene.render.filepath = str(out)
    bpy.ops.render.render(write_still=True)
    print(f"drawn on the {where}: {out}")


def main(argv: list[str]) -> int:
    out = Path(argv[0]) if argv else HERE / "renders" / "staff_exploded.png"
    share = argv[1] if len(argv) > 1 else "1.0"
    with tempfile.TemporaryDirectory() as folder:
        studio.export(Path(folder), jobs())
        (Path(folder) / "labels.json").write_text(json.dumps(labels()))
        code = studio.start(str(Path(__file__).resolve()), folder, str(out.resolve()), share,
                            log=Path(folder) / "blender.log").wait()
        if code:
            print((Path(folder) / "blender.log").read_text()[-3000:])
    print(f"wrote {out}" if not code else "Blender failed")
    return code


if __name__ == "__main__":
    if "bpy" in sys.modules:
        meshes, picture, share = studio.arguments()
        draw(Path(meshes), Path(picture), float(share))
    else:
        raise SystemExit(main(sys.argv[1:]))
