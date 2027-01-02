#!/usr/bin/env python3
"""Draw ``cad/renders/g1-v1.3-H_tripod.png``: the three legs of G1 v1.3-H folded, and open on the floor (#92).

    python3 cad/render_tripod.py            # a few minutes; needs Blender 4.2 or later. Overnight only, see #93

Shapes and places are the CAD model's own, from ``cad/tripod.py`` and ``cad/three_fin.py``: the lower metre of the staff
with its tripod and its cooling blades. The picture carries the version and says that it is a study.
"""

from __future__ import annotations

import math
import sys
import tempfile
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent))

from cad import studio  # noqa: E402

OUT = HERE / "renders" / "g1-v1.3-H_tripod.png"
SIZE = 1900, 1500
TURN = 126.0  # degrees about the staff's axis: the pedal faces the camera, a little to the right
FOLDED, OPENED = (-0.68, 0.0), (0.16, 0.0)  # m: where the two stand
CUT = 1030.0  # mm: how much of the staff is there. The picture's edge cuts it lower
LEGS = ("collar", "sleeve", "forks", "legs", "feet", "struts", "hooks", "toe", "pins", "rest")
STAFF = ("spine_tube", "spine_collars", "spine_blades", "key_switch", "ferrule", "tip_ring")
WORDS = (("G1 v1.3-H", (-0.58, 0.30, 0.76), 0.085), ("Three spring-loaded legs", (-0.58, 0.30, 0.695), 0.043),
         ("Design study, not built", (-0.58, 0.30, 0.645), 0.036),
         ("Folded", (-0.75, -0.30, 0.015), 0.046), ("Open", (0.16, -0.30, 0.015), 0.046))


def jobs() -> list[tuple[str, str, bool]]:
    """File name, item, and whether the legs are open."""
    return [(f"{i}_{'open' if opened else 'folded'}", i, opened) for opened in (False, True) for i in LEGS + STAFF]


def _write(job: tuple) -> None:
    from cad import assembly, three_fin, tripod
    from cad.kernel import box, write_stl

    folder, (name, item, opened) = job
    if item in LEGS:
        solid = tripod.place(item, tripod.OPEN if opened and item in tripod.MOVES else 0.0)
    elif item in ("ferrule", "tip_ring"):
        solid = assembly.place(item, None, "built")
    else:
        solid = three_fin.program("assembly").solid(f"at_{item}")
        if item == "spine_tube":
            solid = solid & box((-60.0, -60.0, -5.0), (60.0, 60.0, CUT))
    write_stl(Path(folder) / f"{name}.stl", solid.mesh(), name)


def draw(meshes: Path, out: Path, share: float) -> None:
    import bpy

    from cad.tripod import D

    scene = studio.fresh()
    studio.sky(scene, (0.93, 0.94, 0.96), 0.34)
    paint = {"black": studio.paint("nylon", (0.040, 0.042, 0.047), 0.5),
             "orange": studio.paint("pedal", (0.62, 0.13, 0.025), 0.42),
             "green": studio.paint("toe", (0.01, 0.26, 0.20), 0.42),
             "aluminium": studio.paint("aluminium", (0.50, 0.52, 0.55), 0.30, 1.0),
             "blue": studio.paint("legs", (0.10, 0.17, 0.25), 0.34, 0.8),
             "steel": studio.paint("steel", (0.58, 0.59, 0.61), 0.22, 1.0),
             "anodised": studio.paint("anodised", (0.075, 0.080, 0.090), 0.36, 0.7),
             "carbon": studio.carbon(),
             "rubber": studio.paint("rubber", (0.018, 0.018, 0.020), 0.85)}
    look = {"collar": "aluminium", "sleeve": "orange", "forks": "aluminium", "legs": "blue", "feet": "rubber",
            "struts": "aluminium", "hooks": "steel", "toe": "green", "pins": "steel", "rest": "rubber",
            "spine_tube": "carbon", "spine_collars": "anodised", "spine_blades": "anodised", "key_switch": "steel",
            "ferrule": "aluminium", "tip_ring": "rubber"}
    for name, item, opened in jobs():
        x, y = OPENED if opened else FOLDED
        # Open, the staff stands on its feet and its tip hangs just above the floor.
        thing = studio.load(meshes / f"{name}.stl", paint[look[item]], (x, y, D["tp_lift"] / 1000 if opened else 0.0))
        thing.rotation_euler.z = math.radians(TURN)

    ink = studio.paint("ink", (0.008, 0.022, 0.045), 0.9)
    for text, at, size in WORDS:
        bpy.ops.object.text_add(location=at, rotation=(math.radians(90.0), 0.0, 0.0))
        thing = bpy.context.object
        thing.data.body, thing.data.size = text, size
        thing.data.offset = 0.012 * size  # a little bolder
        thing.data.materials.append(ink)
        thing.visible_shadow = False

    floor = studio.paint("floor", (0.74, 0.75, 0.77), 0.55)
    bpy.ops.mesh.primitive_plane_add(size=40.0, location=(0.0, 0.0, 0.0))
    bpy.context.object.data.materials.append(floor)
    backdrop = studio.paint("backdrop", (0.80, 0.81, 0.83), 0.8)
    bpy.ops.mesh.primitive_plane_add(size=40.0, location=(0.0, 2.6, 0.0), rotation=(math.radians(90), 0.0, 0.0))
    bpy.context.object.data.materials.append(backdrop)

    studio.soft_light("key", (1.8, -2.0, 2.4), (0.0, 0.0, 0.3), (1.2, 1.2), 130.0)
    studio.soft_light("fill", (-2.4, -2.0, 1.3), (-0.3, 0.0, 0.3), (1.6, 1.6), 50.0)
    studio.soft_light("rim", (-0.8, 1.7, 2.2), (0.0, 0.0, 0.4), (1.8, 0.6), 80.0, (0.85, 0.92, 1.0))

    camera = studio.add_camera(scene, 74.0)
    studio.aim(camera, (-0.10, -3.45, 0.98), (-0.10, 0.0, 0.355))
    scene.render.resolution_x, scene.render.resolution_y = SIZE
    scene.render.resolution_percentage = round(100 * share)
    where = studio.cycles(scene, 256 if share == 1.0 else 48)
    scene.render.image_settings.file_format = "PNG"
    scene.render.image_settings.compression = 90
    scene.render.filepath = str(out)
    bpy.ops.render.render(write_still=True)
    print(f"drawn on the {where}: {out}")


def main(argv: list[str]) -> int:
    out = Path(argv[0]) if argv else OUT
    share = argv[1] if len(argv) > 1 else "1.0"
    with tempfile.TemporaryDirectory() as folder:
        with ProcessPoolExecutor(max_workers=6) as pool:
            list(pool.map(_write, [(folder, job) for job in jobs()]))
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
