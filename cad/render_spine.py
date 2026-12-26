#!/usr/bin/env python3
"""Draw ``cad/renders/thermal_spine.png``: the slotted shaft whole, cut open, and without its carbon.

    python3 cad/render_spine.py            # about 20 s; needs Blender 4.2 or later

The shapes are the CAD model's own, so the picture changes when ``cad/scad`` does.
"""

from __future__ import annotations

import sys
import tempfile
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent))

from cad import studio  # noqa: E402

SIZE = 1500, 1300
LOW, HIGH = 474.0, 1130.0  # mm of shaft shown
BOX = (-60.0, -60.0, LOW), (60.0, 60.0, HIGH)
NOTCH = (0.0, -60.0, 560.0), (60.0, 0.0, 1080.0)  # the quarter of carbon taken off the middle one
COLUMNS = {"whole": -0.17, "open": 0.0, "bare": 0.17}  # m across the picture
METAL = ("spine_collars", "spine_blades", "heat_pipes", "spine_shoe")


def jobs() -> dict[str, tuple]:
    out = {item: (item, BOX, "spine", None) for item in ("spine_tube", *METAL)}
    return out | {"spine_tube_open": ("spine_tube", BOX, "spine", NOTCH)}


def draw(meshes: Path, out: Path, share: float) -> None:
    import bpy

    scene = studio.fresh()
    studio.sky(scene, (0.92, 0.94, 1.0), 0.28)
    weave = studio.carbon()
    black = studio.paint("anodised", (0.028, 0.030, 0.034), 0.34, 0.55)
    grey = studio.paint("aluminium", (0.62, 0.64, 0.67), 0.30, 1.0)
    copper = studio.paint("copper", (0.80, 0.36, 0.20), 0.26, 1.0)
    floor = studio.paint("floor", (0.80, 0.81, 0.83), 0.55)
    look = {"spine_blades": black, "spine_collars": grey, "spine_shoe": grey, "heat_pipes": copper}

    # Turned a little, so that light shows the blades as blades.
    turn, across = -0.10, (0.7071, 0.7071)
    for name, x in COLUMNS.items():
        at = (x * across[0], x * across[1], -LOW / 1000)
        parts = {i: look[i] for i in METAL}
        if name != "bare":
            parts["spine_tube" if name == "whole" else "spine_tube_open"] = weave
        for item, material in parts.items():
            studio.load(meshes / f"{item}.stl", material, at).rotation_euler.z = turn
    bpy.ops.mesh.primitive_plane_add(size=80.0, location=(0, 0, 0))
    bpy.context.object.data.materials.append(floor)

    studio.soft_light("key", (1.3, -0.1, 1.5), (0, 0, 0.3), (0.9, 0.9), 26.0)
    studio.soft_light("fill", (0.1, -1.6, 0.8), (0, 0, 0.35), (1.2, 1.2), 9.0)
    studio.soft_light("rim", (-1.0, 0.9, 1.3), (0, 0, 0.4), (0.5, 1.4), 24.0)

    camera = studio.add_camera(scene, 97.0)
    studio.aim(camera, (1.55, -1.55, 0.86), (0.0, 0.0, 0.317))
    scene.render.resolution_x, scene.render.resolution_y = SIZE
    scene.render.resolution_percentage = round(100 * share)
    where = studio.cycles(scene, 160)
    scene.render.image_settings.file_format = "PNG"
    scene.render.image_settings.compression = 90
    scene.render.filepath = str(out)
    bpy.ops.render.render(write_still=True)
    print(f"drawn on the {where}: {out}")


def main(argv: list[str]) -> int:
    out = Path(argv[0]) if argv else HERE / "renders" / "thermal_spine.png"
    share = argv[1] if len(argv) > 1 else "1.0"
    with tempfile.TemporaryDirectory() as folder:
        studio.export(Path(folder), jobs())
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
