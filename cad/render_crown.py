#!/usr/bin/env python3
"""Draw ``cad/renders/open_crown.png``: the crown that stands still, throwing a picture, and taken apart.

    python3 cad/render_crown.py            # about 40 s; needs Blender 4.2 or later

The shapes are the CAD model's own, and the light is traced by ``sim.staff``: scanner, mirror, and the
raster's four corners. So the picture changes when ``cad/scad`` or the optics do.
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

SIZE = 1500, 1300
LOW = 1310.0  # mm: the staff is cut here
BOX = (-400.0, -400.0, LOW), (400.0, 400.0, 1900.0)
PAN, EL = 0.0, 0.0  # the mirror of the whole one: straight at a wall, between two fins
TURN = 21.0  # degrees both are turned, so that no fin hides the mirror
REACH = 0.24  # m of light drawn

# What moves up when the crown is taken apart, in mm. Everything else stays.
HEAD = ("crown_hub", "crown_drives", "crown_board", "pan_motor", "top_bearing", "crown_yoke", "crown_tray",
        "crown_mirror", "trunnion_pin", "trunnion_bearing", "tilt_motor")
DECK = ("crown_deck", "crown_posts", "deck_cameras")
NECK = ("camera_ring", "ring_cameras", "shaft_tube", "crown_neck", "crown_lid", "crown_cradle", "projector",
        "filter_glass", "crown_shelf", "beam_camera", "module_clamps", "crown_fins", "crown_cable_fin",
        "crown_films", "crown_vents", "crown_fan")
TURNS = ("crown_yoke", "crown_tray", "crown_mirror", "trunnion_pin", "trunnion_bearing", "tilt_motor")
UP = {item: up for items, up in ((HEAD, 125.0), (DECK, 205.0)) for item in items}

LOOK = {"light": "camera_ring", "nylon": "crown_neck crown_hub", "anodised": "crown_deck crown_cradle",
        "carbon": "shaft_tube", "steel": "crown_cable_fin pan_motor top_bearing trunnion_bearing tilt_motor "
                                           "trunnion_pin",
        "black": "crown_lid crown_fins crown_films crown_yoke crown_tray crown_posts crown_shelf module_clamps "
                 "ring_cameras crown_vents crown_fan",
        "board": "crown_drives crown_board deck_cameras beam_camera", "case": "projector", "glass": "filter_glass",
        "mirror": "crown_mirror"}
WEARS = {item: name for name, items in LOOK.items() for item in items.split()}


def jobs() -> dict[str, tuple]:
    from cad import assembly as asm

    return {i: (i, BOX, "crown" if i in asm.CROWN_MOVED else "", None) for i in (*NECK, *HEAD, *DECK)}


def light(reach: float = REACH) -> dict[str, list]:
    """Two solids of light, in metres on the staff: scanner to mirror, mirror to the room. The edge is the raster's."""
    from cad import assembly as asm
    from sim.open_crown import GEN1
    from sim.staff import aim

    staff = GEN1.staff()
    optics = staff.at(aim(math.radians(PAN), math.radians(EL)))
    w, h, raised = staff.proj.width, staff.proj.height, asm.dims()["tilt_z"] / 1000
    corners = [optics.trace(u, v) for u, v in ((0, 0), (w, 0), (w, h), (0, h))]

    def up(p):
        return [p[0], p[1], p[2] + raised]

    glass = [up(q) for q, _ in corners]
    far = [up(tuple(q[k] + reach * d[k] for k in range(3))) for q, d in corners]
    return {"rising": [up(optics.origin)] * 4 + glass, "leaving": glass + far}


def _beam(name: str, points: list, material, at):
    import bpy

    faces = [(0, 1, 5, 4), (1, 2, 6, 5), (2, 3, 7, 6), (3, 0, 4, 7), (4, 5, 6, 7)]
    mesh = bpy.data.meshes.new(name)
    mesh.from_pydata(points, [], faces)
    mesh.materials.append(material)
    thing = bpy.data.objects.new(name, mesh)
    thing.location, thing.rotation_euler.z = at, math.radians(TURN)
    thing.visible_shadow = False
    bpy.context.collection.objects.link(thing)
    return thing


def _glow(name: str, colour, strength: float):
    """Light in the air: it adds to what is behind it and hides nothing."""
    import bpy

    made = bpy.data.materials.new(name)
    made.use_nodes = True
    tree = made.node_tree
    tree.nodes.clear()
    clear, shine = tree.nodes.new("ShaderNodeBsdfTransparent"), tree.nodes.new("ShaderNodeEmission")
    both, out = tree.nodes.new("ShaderNodeMixShader"), tree.nodes.new("ShaderNodeOutputMaterial")
    shine.inputs["Color"].default_value = (*colour, 1.0)
    shine.inputs["Strength"].default_value = 1.0
    both.inputs[0].default_value = strength
    tree.links.new(clear.outputs[0], both.inputs[1])
    tree.links.new(shine.outputs[0], both.inputs[2])
    tree.links.new(both.outputs[0], out.inputs["Surface"])
    return made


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

    across = (0.7071, 0.7071)
    for column, x in (("whole", 0.085), ("apart", -0.145)):
        at = (x * across[0], x * across[1], -LOW / 1000)
        for item, name in WEARS.items():
            up = UP.get(item, 0.0) / 1000 if column == "apart" else 0.0
            thing = studio.load(meshes / f"{item}.stl", paint[name], (at[0], at[1], at[2] + up))
            pan = 0.0 if item not in TURNS else PAN  # the same in both, so they read as one mechanism
            thing.rotation_euler.z = math.radians(TURN + pan)
        if column == "whole":
            for name, points in json.loads((meshes / "light.json").read_text()).items():
                _beam(name, points, _glow(name, (0.25, 0.62, 1.0), 0.18), at)
    bpy.ops.mesh.primitive_plane_add(size=80.0, location=(0, 0, 0))
    bpy.context.object.data.materials.append(floor)

    studio.soft_light("key", (1.3, -0.2, 1.5), (0, 0, 0.25), (0.9, 0.9), 24.0)
    studio.soft_light("fill", (0.1, -1.6, 0.8), (0, 0, 0.3), (1.2, 1.2), 9.0)
    studio.soft_light("rim", (-1.0, 0.9, 1.3), (0, 0, 0.35), (0.5, 1.4), 24.0)

    camera = studio.add_camera(scene, 97.0)
    studio.aim(camera, (1.62, -1.62, 0.90), (0.0, 0.0, 0.335))
    scene.render.resolution_x, scene.render.resolution_y = SIZE
    scene.render.resolution_percentage = round(100 * share)
    where = studio.cycles(scene, 200)
    scene.render.image_settings.file_format = "PNG"
    scene.render.image_settings.compression = 90
    scene.render.filepath = str(out)
    bpy.ops.render.render(write_still=True)
    print(f"drawn on the {where}: {out}")


def main(argv: list[str]) -> int:
    out = Path(argv[0]) if argv else HERE / "renders" / "open_crown.png"
    share = argv[1] if len(argv) > 1 else "1.0"
    with tempfile.TemporaryDirectory() as folder:
        studio.export(Path(folder), jobs())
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
