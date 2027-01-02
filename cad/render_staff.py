#!/usr/bin/env python3
"""Draw ``cad/renders/staff_studio.png``: the whole staff to build, standing in its dock, in a studio (#93).

    python3 cad/render_staff.py            # a few minutes; needs Blender 4.2 or later. Overnight only, see #93

The shapes are the CAD model's own, as ``cad/assembly.py`` places them: the open crown, the carbon tube with its cooling
blades, and the dock. The faint light leaving the crown is traced by ``sim.staff``, as in ``render_crown.py``: scanner,
mirror and the raster's four corners. The grip of #98 and the legs of #92 are studies and are not drawn.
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

SIZE = 1100, 1800
DOCK = 0.0209  # m the docked staff stands above the floor
TURN = 21.0  # degrees the crown is turned, so that no fin hides the mirror
REACH = 0.55  # m of light drawn
HIDDEN = {"cells", "battery_sleds", "safety_sled", "relay", "compute_sled", "processor", "accelerator", "contact_board",
          "dock_contacts", "camera_board", "crown_cradle", "crown_electronics", "video_board", "crown_drives",
          "crown_board", "photodiodes", "filter_eye", "reed_switches", "camera_core", "spine_shoe", "ring_electronics",
          "ribbon_couplers", "supply_and_fan", "interlock_board", "protection_board", "main_fuse", "safety_loom",
          "work_loom", "battery_wires", "crown_shelf", "module_clamps", "top_bearing", "crown_fan", "projector",
          "filter_glass", "beam_camera", "crown_vents", "heat_pipes"}
TURNS = ("crown_yoke", "crown_tray", "crown_mirror", "trunnion_pin", "trunnion_bearing", "tilt_motor")


def jobs() -> dict[str, tuple]:
    from cad import assembly as asm

    return {i: (i, None, "built", None) for i in asm.legless("built") + asm.DOCK if i not in HIDDEN}


def light() -> dict[str, list]:
    """The light leaving the mirror, in metres above the floor, before the crown is turned."""
    from cad import render_crown

    return {k: [[p[0], p[1], p[2] + DOCK] for p in v] for k, v in render_crown.light(REACH).items()}


def _fade(material, start: list[float], reach: float, strength: float) -> None:
    """Let a glow thin out with distance, to nothing at ``reach``. Cut off square, it looked like a sheet of glass."""
    tree = material.node_tree
    new, link = tree.nodes.new, tree.links.new
    way, far, fall = new("ShaderNodeTexCoord"), new("ShaderNodeVectorMath"), new("ShaderNodeMapRange")
    far.operation = "DISTANCE"
    far.inputs[1].default_value = start
    link(way.outputs["Object"], far.inputs[0])
    link(far.outputs["Value"], fall.inputs["Value"])
    for name, value in (("From Min", 0.0), ("From Max", reach), ("To Min", strength), ("To Max", 0.0)):
        fall.inputs[name].default_value = value
    mix = next(n for n in tree.nodes if n.type == "MIX_SHADER")
    link(fall.outputs["Result"], mix.inputs[0])


def draw(meshes: Path, out: Path, share: float) -> None:
    import bpy

    from cad.render_crown import _beam, _glow

    scene = studio.fresh()
    studio.sky(scene, (0.93, 0.94, 0.96), 0.55)
    paint = {"black": studio.paint("nylon", (0.040, 0.042, 0.047), 0.5),
             "light": studio.paint("light", (0.66, 0.67, 0.69), 0.42),
             "aluminium": studio.paint("aluminium", (0.46, 0.48, 0.51), 0.32, 1.0),
             "steel": studio.paint("steel", (0.58, 0.59, 0.61), 0.22, 1.0),
             "anodised": studio.paint("anodised", (0.075, 0.080, 0.090), 0.36, 0.7),
             "carbon": studio.carbon(),
             "rubber": studio.paint("rubber", (0.018, 0.018, 0.020), 0.85),
             "plate": studio.paint("plate", (0.055, 0.057, 0.062), 0.42, 0.4),
             "red": studio.paint("stop", (0.62, 0.03, 0.02), 0.35),
             "mirror": studio.paint("mirror", (0.93, 0.95, 0.96), 0.02, 1.0)}
    look = {"camera_ring": "light", "spine_tube": "carbon", "spine_collars": "anodised", "spine_blades": "anodised",
            "ferrule": "aluminium", "switch_saddles": "anodised", "crown_neck": "black", "tilt_motor": "steel",
            "pan_motor": "steel", "trunnion_pin": "steel", "key_switch": "steel", "crown_deck": "anodised",
            "crown_mirror": "mirror", "stop_button": "red", "dock_mat": "rubber", "tip_ring": "rubber",
            "dock_base": "plate", "dock_socket": "anodised"}
    for item in jobs():
        thing = studio.load(meshes / f"{item}.stl", paint[look.get(item, "black")], (0.0, 0.0, DOCK))
        thing.rotation_euler.z = math.radians(TURN)
    for name, points in json.loads((meshes / "light.json").read_text()).items():
        glow = _glow(name, (0.25, 0.62, 1.0), 0.16)
        if name == "leaving":
            _fade(glow, [sum(p[k] for p in points[:4]) / 4 for k in range(3)], 0.98 * REACH, 0.30)
        beam = _beam(name, points, glow, (0.0, 0.0, 0.0))
        beam.rotation_euler.z = math.radians(TURN)

    floor = studio.paint("floor", (0.78, 0.79, 0.81), 0.6)
    bpy.ops.mesh.primitive_plane_add(size=40.0, location=(0.0, 0.0, 0.0))
    bpy.context.object.data.materials.append(floor)
    backdrop = studio.paint("backdrop", (0.80, 0.81, 0.83), 0.8)
    bpy.ops.mesh.primitive_plane_add(size=40.0, location=(-2.2, 2.2, 0.0), rotation=(math.radians(90), 0.0,
                                                                                    math.radians(45)))
    bpy.context.object.data.materials.append(backdrop)

    studio.soft_light("key", (2.2, -1.2, 2.6), (0.0, 0.0, 1.0), (1.2, 1.2), 160.0)
    studio.soft_light("fill", (-0.6, -2.6, 1.4), (0.0, 0.0, 0.9), (1.6, 1.6), 55.0)
    studio.soft_light("rim", (-1.4, 1.2, 2.4), (0.0, 0.0, 1.4), (0.6, 1.8), 120.0, (0.85, 0.92, 1.0))

    camera = studio.add_camera(scene, 70.0)
    studio.aim(camera, (2.95, -2.95, 1.05), (0.0, 0.0, 0.93))
    scene.render.resolution_x, scene.render.resolution_y = SIZE
    scene.render.resolution_percentage = round(100 * share)
    where = studio.cycles(scene, 256)
    scene.render.image_settings.file_format = "PNG"
    scene.render.image_settings.compression = 90
    scene.render.filepath = str(out)
    bpy.ops.render.render(write_still=True)
    print(f"drawn on the {where}: {out}")


def main(argv: list[str]) -> int:
    out = Path(argv[0]) if argv else HERE / "renders" / "staff_studio.png"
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
