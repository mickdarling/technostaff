#!/usr/bin/env python3
"""Draw ``cad/renders/axial_flashlight.png``: the same crown twice, lighting a wall and shining straight out.

    python3 cad/render_flashlight.py       # some minutes; needs Blender 4.2 or later, and the parts in cad/axial/

The shapes are those that ``cad.axial_crown`` checks. The light is traced: by ``sim.staff`` over the mirror on the
right, and straight from the scanner through the open top on the left. It is drawn as if the air were full of dust.
"""

from __future__ import annotations

import json
import math
import sys
import tempfile
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent))

from cad import render_crown, studio  # noqa: E402

SIZE = 1500, 1300
LOW = render_crown.LOW
TURN = render_crown.TURN  # degrees both are turned, so that no fin hides the mirror
REACH = 0.22  # m of light drawn past the crown
MODES = {"wall": 0.125, "straight": -0.125}  # m to the right of the middle

LOOK = {"light": "camera_ring", "nylon": "crown_neck axial_hub", "anodised": "axial_deck crown_cradle axial_wheel",
        "carbon": "shaft_tube", "steel": "axial_pan_motor axial_rollers axial_bearing axial_tilt_motor axial_pin",
        "black": "crown_fins crown_cable_fin crown_lid crown_films axial_yoke axial_tray crown_shelf module_clamps "
                 "ring_cameras axial_cable",
        "board": "axial_board axial_camera axial_tof deck_cameras beam_camera", "case": "projector",
        "glass": "filter_glass", "mirror": "axial_mirror"}
WEARS = {item: name for name, items in LOOK.items() for item in items.split()}


def _write(job: tuple[str, str, float]) -> None:
    from cad import axial_crown as ax
    from cad.kernel import write_stl

    folder, item, el = job
    write_stl(Path(folder), ax.place(item, el if item in ax.TILT else None).mesh(), item)


def export(folder: Path) -> None:
    """Meshes in the staff's own place, in mm. What tilts comes twice, once for each mode."""
    from cad import axial_crown as ax

    old = {i: j for i, j in render_crown.jobs().items() if i in WEARS and not i.startswith("axial_")}
    studio.export(folder, old)
    new = [(str(folder / f"{i}.stl"), i, 0.0) for i in WEARS if i not in old and i not in ax.TILT]
    new += [(str(folder / f"{i}_{mode}.stl"), i, el) for i in ax.TILT for mode, el in (("wall", 0.0),
                                                                                      ("straight", ax.PARK))]
    with ProcessPoolExecutor(max_workers=4) as pool:
        list(pool.map(_write, new))


def light() -> dict[str, list]:
    """Solids of light in metres on the staff. The edges are the raster's.

    Straight up, the light is drawn from the top of the deck on: inside the crown the fins would show it through solid
    parts. Its footprint there is the deck's window, which is cut to the same raster."""
    from cad import axial_crown as ax
    from sim.axial_flashlight import FLASH, HIGH, WIDE
    from sim.staff import aim

    staff, raised = FLASH.staff(), ax.D["tilt_z"] / 1000
    optics = staff.at(aim(0.0, 0.0))
    w, h = staff.proj.width, staff.proj.height
    corners = [optics.trace(u, v) for u, v in ((0, 0), (w, 0), (w, h), (0, h))]

    def up(p):
        return [p[0], p[1], p[2] + raised]

    glass = [up(q) for q, _ in corners]
    far = [up(tuple(q[k] + REACH * d[k] for k in range(3))) for q, d in corners]
    start = up(optics.origin)
    deck = (ax.D["oc_deck_z"] + ax.D["oc_deck_t"]) / 1000 - start[2]

    def across(high: float) -> list[list[float]]:
        return [[start[0] + i * HIGH * high, start[1] + j * WIDE * high, start[2] + high]
                for i, j in ((-1, -1), (-1, 1), (1, 1), (1, -1))]

    return {"wall": [[start] * 4 + glass, glass + far], "straight": [across(deck) + across(deck + REACH)]}


def draw(meshes: Path, out: Path, share: float) -> None:
    import bpy

    scene = studio.fresh()
    studio.sky(scene, (0.92, 0.94, 1.0), 0.30)
    paint = {"light": studio.paint("light", (0.68, 0.69, 0.71), 0.45),
             "nylon": studio.paint("nylon", (0.060, 0.063, 0.070), 0.55),
             "anodised": studio.paint("anodised", (0.075, 0.080, 0.090), 0.36, 0.7),
             "steel": studio.paint("steel", (0.55, 0.56, 0.58), 0.24, 1.0),
             "black": studio.paint("black", (0.030, 0.032, 0.036), 0.5),
             "board": studio.paint("board", (0.04, 0.17, 0.09), 0.45),
             "case": studio.paint("case", (0.10, 0.12, 0.15), 0.35, 0.6),
             "glass": studio.paint("glass", (0.05, 0.04, 0.09), 0.05, 0.0, 1.0),
             "mirror": studio.paint("mirror", (0.94, 0.95, 0.96), 0.01, 1.0),
             "carbon": studio.carbon()}
    floor = studio.paint("floor", (0.80, 0.81, 0.83), 0.55)
    beams = json.loads((meshes / "light.json").read_text())
    for mode, x in MODES.items():
        at = (0.7071 * x, 0.7071 * x, -LOW / 1000)
        for item, name in WEARS.items():
            own = meshes / f"{item}_{mode}.stl"
            thing = studio.load(own if own.exists() else meshes / f"{item}.stl", paint[name], at)
            thing.rotation_euler.z = math.radians(TURN)
        for k, points in enumerate(beams[mode]):
            render_crown._beam(f"{mode} {k}", points, render_crown._glow(f"{mode} {k}", (0.25, 0.62, 1.0), 0.20), at)
    bpy.ops.mesh.primitive_plane_add(size=80.0, location=(0, 0, 0))
    bpy.context.object.data.materials.append(floor)

    studio.soft_light("key", (1.3, -0.2, 1.5), (0, 0, 0.25), (0.9, 0.9), 24.0)
    studio.soft_light("fill", (0.1, -1.6, 0.8), (0, 0, 0.3), (1.2, 1.2), 9.0)
    studio.soft_light("rim", (-1.0, 0.9, 1.3), (0, 0, 0.35), (0.5, 1.4), 24.0)

    camera = studio.add_camera(scene, 97.0)
    studio.aim(camera, (1.62, -1.62, 1.05), (0.0, 0.0, 0.345))
    scene.render.resolution_x, scene.render.resolution_y = SIZE
    scene.render.resolution_percentage = round(100 * share)
    where = studio.cycles(scene, 200)
    scene.render.image_settings.file_format = "PNG"
    scene.render.image_settings.compression = 90
    scene.render.filepath = str(out)
    bpy.ops.render.render(write_still=True)
    print(f"drawn on the {where}: {out}")


def main(argv: list[str]) -> int:
    out = Path(argv[0]) if argv else HERE / "renders" / "axial_flashlight.png"
    share = argv[1] if len(argv) > 1 else "1.0"
    with tempfile.TemporaryDirectory() as folder:
        export(Path(folder))
        (Path(folder) / "light.json").write_text(json.dumps(light()))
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
