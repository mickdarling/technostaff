#!/usr/bin/env python3
"""Draw the open crown at work in a room: straight at a wall, and turned to a corner, its worst direction.

    python3 cad/render_crown_room.py            # about two minutes; needs Blender 4.2 or later

The room is 6 m square and the staff stands in its middle, so each wall is 3 m off. One point of light
shines through the picture, from where the scanner seems to stand in the mirror. Blender finds the
shadows of the real fins, deck and neck by itself. The picture is the one ``sim.staff`` says the
projector can send: upright, inside a frame that rolls as the mirror turns, and with the pixels that
would hit a fin switched off. Only the brightness is chosen by eye.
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

SIZE = 1200, 900
HALF, CEILING = 3.0, 2.6  # m: half the room's side, and its height
DOCK = 0.0209  # m the docked staff stands above the floor
VIEWS = {"open_crown_wall": 0.0, "open_crown_corner": 45.0}  # degrees the mirror has turned
LENS = {"open_crown_wall": 28.0, "open_crown_corner": 38.0}  # mm: the picture in the corner is smaller, so nearer
EXPOSURE = {"open_crown_wall": 0.0, "open_crown_corner": 0.9}  # stops: and dimmer, spread over two walls
TEXELS = 1600, 900
EYE = (-1.20, -0.76, 1.74)  # m, behind the staff and to one side; it goes round with the mirror
LOOKS_AT = (3.0, 0.22, 1.50)

HIDDEN = {"cells", "battery_sleds", "safety_sled", "relay", "compute_sled", "processor", "accelerator", "contact_board",
          "dock_contacts", "camera_board", "crown_cradle", "crown_electronics", "video_board", "crown_drives",
          "crown_board", "photodiodes", "filter_eye", "reed_switches", "camera_core", "heat_shoe", "ring_electronics",
          "ribbon_couplers", "supply_and_fan", "interlock_board", "protection_board", "main_fuse", "safety_loom",
          "work_loom", "battery_wires", "crown_shelf", "module_clamps", "top_bearing"}
TURNS = ("crown_yoke", "crown_tray", "crown_mirror", "trunnion_pin", "trunnion_bearing", "tilt_motor")
SHADES = ("crown_fins", "crown_cable_fin", "crown_films", "crown_hub", "crown_deck", "crown_neck", "crown_lid")


# --- plain Python ----------------------------------------------------------------------------------

def scene_at(x: float, y: float) -> tuple[float, float, float]:
    """A lake at dusk, for x and y from -1 to 1, y up. Something with an obvious way up."""
    def ridge(seed: float, rough: float) -> float:
        return sum(math.sin(x * f * 2.3 + seed * f + f * f) / f for f in (1.0, 2.1, 4.3, 8.9, 17.0)) * rough

    def sky(y: float) -> tuple[float, float, float]:
        t = max(0.0, min(1.0, (y + 0.15) / 1.15))
        glow = math.exp(-((x - 0.35) ** 2 * 2.5 + (y + 0.12) ** 2 * 14.0))
        low, high = (0.95, 0.42, 0.16), (0.03, 0.07, 0.26)
        c = [a + (b - a) * t ** 0.6 for a, b in zip(low, high)]
        sun = 1.0 if math.hypot(x - 0.35, (y - 0.06) * 0.5625) < 0.055 else 0.0
        return tuple(min(1.0, v + 0.45 * glow * w + sun * w) for v, w in zip(c, (1.0, 0.72, 0.38)))

    shore = -0.22
    water = y < shore
    at = 2 * shore - y if water else y
    hills = ((-0.12 + ridge(0.7, 0.055), (0.015, 0.03, 0.055)), (0.10 + ridge(2.9, 0.075), (0.06, 0.10, 0.19)),
             (0.26 + ridge(5.1, 0.095), (0.20, 0.20, 0.33)))
    for height, tone in hills:
        if at < height:
            colour = tone
            break
    else:
        colour = sky(at)
    if water:
        wave = 0.62 + 0.16 * math.sin(60.0 * y + 7.0 * math.sin(5.0 * x + 30.0 * y))
        colour = tuple(wave * v + w for v, w in zip(colour, (0.004, 0.010, 0.022)))
    return colour


def slide(pan: float) -> tuple[list[tuple[float, float, float]], dict]:
    """What the projector shows when the mirror has turned ``pan`` degrees, and where its light seems to start."""
    from cad import assembly as asm
    from sim.open_crown import GEN1, shadows, upright
    from sim.staff import aim
    from sim.vec import cross

    turn = math.radians(pan)
    optics = GEN1.staff().at(aim(turn, 0.0))
    right, _, ahead = optics.v_axes
    up = cross(right, ahead)  # maybe upside down: the slide is drawn for whatever way each of its points shines
    wide, high = math.tan(0.5 * optics.proj.fov_h), math.tan(0.5 * optics.proj.fov_v)
    half = math.tan(math.radians(0.5 * upright(pan)))
    dark = shadows(GEN1, turn)
    level = (math.sin(turn), -math.cos(turn), 0.0)  # to the right of someone who looks along the beam
    pixels = []
    for j in range(TEXELS[1]):
        b = high * (1.0 - 2.0 * (j + 0.5) / TEXELS[1])
        for i in range(TEXELS[0]):
            a = wide * (2.0 * (i + 0.5) / TEXELS[0] - 1.0)
            d = tuple(ahead[k] + a * right[k] + b * up[k] for k in range(3))
            out = d[0] * ahead[0] + d[1] * ahead[1]
            x, y = (d[0] * level[0] + d[1] * level[1]) / out, d[2] / out
            side = -math.atan(x)  # azimuth from the beam, counted to the left
            if abs(x) > half or abs(y) > half * 9 / 16 or any(p <= side <= q for p, q in dark):
                pixels.append((0.0, 0.0, 0.0))
            else:
                pixels.append(scene_at(x / half, y / (half * 9 / 16)))
    start = [*optics.v_origin[:2], optics.v_origin[2] + asm.dims()["tilt_z"] / 1000 + DOCK]
    return pixels, {"start": start, "right": right, "up": up, "ahead": ahead, "wide": wide, "high": high,
                    "pan": pan}


def jobs() -> dict[str, tuple]:
    from cad import assembly as asm

    return {i: (i, None, "crown" if i in asm.CROWN_MOVED else "", None)
            for i in asm.legless("crown") + asm.DOCK if i not in HIDDEN}


# --- inside Blender ----------------------------------------------------------------------------------

def _through(slide: Path, light: dict, strength: float):
    """A point of light that shines through a picture, wherever it stands."""
    import bpy

    lamp = bpy.data.lights.new("scanner", "SPOT")
    lamp.energy, lamp.shadow_soft_size, lamp.spot_blend = strength, 0.0004, 0.0
    lamp.spot_size = 2.05 * math.atan(math.hypot(light["wide"], light["high"]))
    lamp.use_nodes = True
    tree = lamp.node_tree
    new, link = tree.nodes.new, tree.links.new
    shine = tree.nodes["Emission"]
    way, split = new("ShaderNodeTexCoord"), new("ShaderNodeSeparateXYZ")
    link(way.outputs["Normal"], split.inputs[0])

    def across(axis: str, half: float):
        """0 to 1 over the picture. Dividing by z makes the sign of the direction drop out."""
        ratio, place = new("ShaderNodeMath"), new("ShaderNodeMath")
        ratio.operation, place.operation = "DIVIDE", "MULTIPLY_ADD"
        link(split.outputs[axis], ratio.inputs[0])
        link(split.outputs["Z"], ratio.inputs[1])
        link(ratio.outputs[0], place.inputs[0])
        place.inputs[1].default_value, place.inputs[2].default_value = -0.5 / half, 0.5
        return place.outputs[0]

    both, film = new("ShaderNodeCombineXYZ"), new("ShaderNodeTexImage")
    link(across("X", light["wide"]), both.inputs[0])
    link(across("Y", light["high"]), both.inputs[1])
    film.image = bpy.data.images.load(str(slide))
    film.extension = "CLIP"
    link(both.outputs[0], film.inputs["Vector"])
    link(film.outputs["Color"], shine.inputs["Color"])
    shine.inputs["Strength"].default_value = 1.0
    return lamp


def draw(folder: Path, name: str, out: Path, share: float) -> None:
    import bpy
    from mathutils import Matrix, Vector

    light = json.loads((folder / f"{name}.json").read_text())
    turn = math.radians(light["pan"])
    scene = studio.fresh()
    studio.sky(scene, (0.0, 0.0, 0.0), 0.0)
    wall = studio.paint("wall", (0.66, 0.65, 0.63), 0.9)
    oak = studio.paint("floor", (0.20, 0.13, 0.085), 0.5)
    trim = studio.paint("trim", (0.55, 0.54, 0.52), 0.6)
    black = studio.paint("nylon", (0.045, 0.047, 0.052), 0.5)
    light_grey = studio.paint("light", (0.62, 0.63, 0.65), 0.45)
    steel = studio.paint("steel", (0.55, 0.56, 0.58), 0.24, 1.0)
    grey = studio.paint("aluminium", (0.42, 0.44, 0.47), 0.34, 1.0)
    red = studio.paint("stop", (0.62, 0.03, 0.02), 0.35)
    mirror = studio.paint("mirror", (0.92, 0.94, 0.96), 0.02, 1.0)
    look = {"tilt_motor": steel, "pan_motor": steel, "camera_ring": light_grey,
            "shaft_tube": grey, "ferrule": grey, "trunnion_pin": steel, "stop_button": red, "key_switch": steel,
            "crown_mirror": mirror, "switch_saddles": grey}

    room = bpy.data.collections.new("lit by the projector")
    staff = bpy.data.collections.new("staff")
    shades = bpy.data.collections.new("in its way")
    for item in jobs():
        thing = studio.load(folder / f"{item}.stl", look.get(item, black), (0, 0, DOCK))
        staff.objects.link(thing)
        if item in TURNS:
            thing.rotation_euler.z = turn
        if item in SHADES:
            shades.objects.link(thing)
            room.objects.link(thing)

    def slab(low, high, material):
        bpy.ops.mesh.primitive_cube_add(size=1.0, location=[0.5 * (a + b) for a, b in zip(low, high)])
        thing = bpy.context.object
        thing.scale = [b - a for a, b in zip(low, high)]
        thing.data.materials.append(material)
        room.objects.link(thing)

    for s in (-1, 1):
        a, b = sorted((s * HALF, s * (HALF + 0.1)))
        slab((a, -HALF - 0.1, 0), (b, HALF + 0.1, CEILING), wall)
        slab((-HALF, a, 0), (HALF, b, CEILING), wall)
        a, b = sorted((s * HALF, s * (HALF - 0.015)))
        slab((a, -HALF, 0), (b, HALF, 0.09), trim)
        slab((-HALF, a, 0), (HALF, b, 0.09), trim)
    slab((-HALF, -HALF, -0.1), (HALF, HALF, 0), oak)
    slab((-HALF, -HALF, CEILING), (HALF, HALF, CEILING + 0.1), wall)

    lamp = bpy.data.objects.new("scanner", _through(folder / f"{name}.png", light, 1150.0))
    right, up, ahead = (Vector(light[k]) for k in ("right", "up", "ahead"))
    lamp.matrix_world = Matrix.Translation(light["start"]) @ Matrix((right, up, -ahead)).transposed().to_4x4()
    scene.collection.objects.link(lamp)
    lamp.light_linking.receiver_collection = room  # the mirror's own parts stand behind this light, not in it
    lamp.light_linking.blocker_collection = shades

    def round_(p):
        return Matrix.Rotation(turn, 3, "Z") @ Vector(p)

    # One weak lamp for the room, and two that only the staff sees, so that its edges show in the dark.
    studio.soft_light("lamp", round_((-1.7, 1.2, 2.5)), round_((-1.7, 1.2, 0.0)), (0.7, 0.7), 16.0, (1.0, 0.82, 0.62))
    for k, (at, size, watts, colour) in enumerate((((0.9, 1.5, 2.2), (0.3, 0.9), 10.0, (0.72, 0.84, 1.0)),
                                                   ((-0.8, -1.7, 2.1), (0.5, 0.5), 5.0, (1.0, 0.86, 0.70)))):
        rim = studio.soft_light(f"rim {k}", round_(at), round_((0.0, 0.0, 1.55)), size, watts, colour)
        rim.light_linking.receiver_collection = staff
    camera = studio.add_camera(scene, LENS[name])
    studio.aim(camera, round_(EYE), round_(LOOKS_AT))
    scene.view_settings.exposure = EXPOSURE[name]
    scene.render.resolution_x, scene.render.resolution_y = SIZE
    scene.render.resolution_percentage = round(100 * share)
    where = studio.cycles(scene, 384)
    scene.render.image_settings.file_format = "PNG"
    scene.render.image_settings.compression = 90
    scene.render.filepath = str(out / f"{name}.png")
    bpy.ops.render.render(write_still=True)
    print(f"drawn on the {where}: {name}")


def main(argv: list[str]) -> int:
    from sim.figures import png_bytes

    out = Path(argv[0]) if argv else HERE / "renders"
    share = argv[1] if len(argv) > 1 else "1.0"
    views = argv[2].split(",") if len(argv) > 2 else list(VIEWS)  # some of them only
    with tempfile.TemporaryDirectory() as folder:
        folder = Path(folder)
        studio.export(folder, jobs())
        for name, pan in VIEWS.items():
            if name not in views:
                continue
            picture, light = slide(pan)
            (folder / f"{name}.png").write_bytes(png_bytes(*TEXELS, picture))
            (folder / f"{name}.json").write_text(json.dumps(light))
        code = 0
        for name in views:  # one after the other: they share the graphics chip
            log = folder / f"{name}.log"
            code = studio.start(str(Path(__file__).resolve()), str(folder), name, str(out.resolve()), share,
                                log=log).wait()
            if code:
                print(log.read_text()[-3000:])
                break
    print(f"wrote {', '.join(views)} to {out}" if not code else "Blender failed")
    return code


if __name__ == "__main__":
    if "bpy" in sys.modules:
        given, which, picture, part = studio.arguments()
        draw(Path(given), which, Path(picture), float(part))
    else:
        raise SystemExit(main(sys.argv[1:]))
