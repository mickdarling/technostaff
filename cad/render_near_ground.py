#!/usr/bin/env python3
"""Draw ``cad/renders/near_ground_projection.png``: light on the floor at the staff's own foot, and how it gets there.

    python3 cad/render_near_ground.py            # a few minutes; needs Blender 4.2 or later
    python3 cad/render_near_ground.py out.png 0.5 meshes    # half size; keeps the parts in meshes/ for next time

On the left the docked staff and the floor round it. The light is one position of the two mirrors: a point that
shines through the picture, from where the scanner seems to stand after both mirrors, with every pixel switched
off that ``sim.near_ground`` says does not reach the floor. On the right the crown that does it, cut down its middle,
with seven rays, and the lit floor from nearer by. Parts and light are the model's own; only brightness, and the glow in
the air, are chosen by eye.
"""

from __future__ import annotations

import json
import math
import os
import sys
import tempfile
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent))

from cad import studio  # noqa: E402
from cad.render_crown_room import DOCK, HIDDEN, _through  # noqa: E402

SIZE = 2000, 1250
# The three pictures on the page, as (left, top, width, height).
PANELS = {"floor": (30, 150, 1090, 1070), "crown": (1140, 150, 830, 620), "patch": (1140, 790, 830, 430)}
EL = 64.0  # degrees up, where the first mirror sends the light
TEXELS = 960, 540
ROWS = 20  # rows of the slide that one worker draws at a time
NEW = ("glass", "plate", "pads")  # the second mirror, from cad/near_ground.py
CUT = ("crown_neck", "crown_lid", "crown_fins", "crown_cable_fin", "crown_films", "crown_hub", "crown_deck",
       "crown_yoke", "crown_cradle", "crown_tray", "crown_mirror", "pan_motor", "plate",
       "glass")  # only the half behind the light is drawn
WHOLE = ("tilt_motor", "projector", "pads")
# What can throw a shadow on the near floor.
SHADES = ("crown_fins", "crown_cable_fin", "crown_films", "crown_neck", "crown_lid")
WARM, COOL = (1.0, 0.45, 0.12), (0.16, 0.50, 1.0)


# --- plain Python ----------------------------------------------------------------------------------

def items() -> tuple[str, ...]:
    from cad import assembly as asm

    return tuple(i for i in asm.legless("built") + asm.DOCK if i not in HIDDEN) + NEW


def _write(job: tuple[str, str, bool]) -> str:
    """One part as an STL file, with both mirrors where this picture has them. ``half`` leaves out the near half."""
    from cad import assembly as asm
    from cad import near_ground
    from cad import open_crown as crown
    from cad.kernel import box, write_stl

    item, path, half = job
    if not Path(path).exists():
        solid = (near_ground.part(item) if item in NEW else near_ground.yoke() if item == "crown_yoke" else
                 crown.place(item, EL) if item in asm.CROWN_TILT else asm.place(item, None, "built"))
        if half:
            solid = solid & box((-200.0, 0.0, 1400.0), (200.0, 200.0, 1900.0))
        write_stl(Path(path), solid.mesh(), item)
    return item


def pattern(x: float, y: float) -> tuple[float, float, float]:
    """What the staff draws round its foot: rings, marks every 5 degrees, and arrows that point away from it."""
    far, turn = math.hypot(x, y), math.degrees(math.atan2(y, x))
    for ring, half in ((0.23, 0.0025), (0.37, 0.0015), (0.49, 0.0025)):
        if abs(far - ring) < half:
            return 0.35, 0.95, 1.0
    off = abs((turn + 2.5) % 5.0 - 2.5) * math.pi / 180.0 * far
    whole = abs((turn + 7.5) % 15.0 - 7.5) < 2.5
    if off < (0.0018 if whole else 0.001) and 0.23 < far < (0.262 if whole else 0.246):
        return 0.35, 0.95, 1.0
    for lane in (0.0, 24.0, -24.0):  # three arrows
        a = math.radians(turn - lane)
        u, v = far * math.cos(a) - 0.275, abs(far * math.sin(a))
        if (0.0 <= u < 0.038 and v < 0.009) or (0.038 <= u <= 0.082 and v < 0.55 * (0.082 - u)):
            return 1.0, 0.62, 0.10
    return 0.05, 0.085, 0.13


def _light():
    from sim import near_ground as study
    from sim.vec import cross

    at = study.setting(study.GEN1, study.SECOND, 0.0, EL)
    right, _, ahead = at.last.v_axes
    return study, at, right, cross(right, ahead), ahead


def rows(first: int) -> list[tuple[float, float, float]]:
    """``ROWS`` rows of the slide, in linear colours. Dark wherever the light would not reach the floor."""
    study, at, right, up, ahead = _light()
    o, proj = at.last.v_origin, at.last.proj
    wide, high = math.tan(0.5 * proj.fov_h), math.tan(0.5 * proj.fov_v)
    out = []
    for j in range(first, min(first + ROWS, TEXELS[1])):
        b = high * (1.0 - 2.0 * (j + 0.5) / TEXELS[1])
        for i in range(TEXELS[0]):
            a = wide * (2.0 * (i + 0.5) / TEXELS[0] - 1.0)
            seen = at.last.project(tuple(o[k] + ahead[k] + a * right[k] + b * up[k] for k in range(3)))
            assert seen is not None
            fate, q, d = study.follow(at, seen[0], seen[1], study.SECOND)
            out.append(pattern(*study.lands(q, d)) if fate == "floor" else (0.0, 0.0, 0.0))
    return out


def _shadow(far: float) -> list[float]:
    """The middle of a fin's dark bar on the floor, ``far`` metres from the staff."""
    study, at, *_ = _light()
    bare = study.setting(study.without_fins(study.GEN1), study.SECOND, 0.0, EL)
    spots = [(far * math.cos(a), far * math.sin(a)) for a in (math.radians(0.2 * k) for k in range(100, 350))]
    dark = [s for s in spots if study.pixel(bare, *s) and not study.pixel(at, *s)]
    return [*dark[len(dark) // 2], 0.0]


def beside_the_rib(study, at) -> float:
    """The column of the picture nearest its middle whose light gets down past the neck, behind the cut.

    The middle column lies in the plane of a rib, which stops it. The first column beside the rib sends down as many
    rays as it would with no rib at all."""
    proj = at.last.proj
    bare = study.setting(study.without_fins(study.GEN1), study.SECOND, 0.0, EL)

    def down(setting, u: float) -> list:
        return [(q, d) for fate, q, d in (study.follow(setting, u, float(v), study.SECOND)
                                           for v in range(2, proj.height, 4)) if fate == "floor"]

    for k in range(1, 100):
        for u in (0.5 * proj.width - k, 0.5 * proj.width + k):
            real = down(at, u)
            if real and len(real) == len(down(bare, u)) and study.lands(*real[0])[1] > 0.0:
                return u
    raise ValueError("no light gets past the neck behind the cut")


def describe() -> dict:
    """Where the light starts and goes, in metres with the floor at 0. ``legs`` are clouds of points to wrap."""
    from sim import near_ground as study

    _, at, right, up, ahead = _light()
    o, proj = at.last.v_origin, at.last.proj
    lift = study.HEIGHT / 1000 + DOCK

    def raised(p) -> list[float]:
        return [p[0], p[1], p[2] + lift]

    start = [raised(at.first.origin)]
    ones, twos, ground = [], [], []
    for i in range(0, 65):
        for j in range(0, 37):
            u, v = min(i * proj.width / 64, proj.width - 0.01), min(j * proj.height / 36, proj.height - 0.01)
            fate, q, d = study.follow(at, u, v, study.SECOND)
            if fate == "floor":
                hit = at.first.trace(u, v)
                assert hit is not None
                x, y = study.lands(q, d)
                ones.append(raised(hit[0]))
                twos.append(raised(tuple(c / 1000 for c in q)))
                ground.append([x, y, 0.002])
    middle = []  # a rib stands in the plane of the cut and stops the light there; take the light just beside it
    column = beside_the_rib(study, at)
    for v in range(2, proj.height, 4):
        fate, q, d = study.follow(at, column, float(v), study.SECOND)
        if fate == "floor":
            hit = at.first.trace(column, float(v))
            assert hit is not None
            middle.append([start[0], raised(hit[0]), raised(tuple(c / 1000 for c in q)), [*study.lands(q, d), 0.002]])
    rays = [middle[round(k * (len(middle) - 1) / 6)] for k in range(7)]
    size = study.spread(at, study.SECOND)
    return {"start": raised(o), "right": right, "up": up, "ahead": ahead, "wide": math.tan(0.5 * proj.fov_h),
            "high": math.tan(0.5 * proj.fov_v), "legs": [start + ones, ones + twos, twos + ground], "rays": rays,
            "near": size["near_m"], "far": size["far_m"], "width": size["wide_m"], "shadow": _shadow(0.40)}


def rings() -> dict[str, float]:
    """The worst direction of each crown, in metres: where a strip of picture 20 cm wide begins."""
    r = json.loads((HERE.parent / "docs/figures/near_ground.json").read_text())["reach"].values()
    return {"today": max(v["today_m"] for v in r), "now": max(v["from_m"] for v in r)}


def _dock() -> float:
    from sim import near_ground as study

    return study.DOCK


def labels(light: dict, ring: dict) -> dict[str, list]:
    """The words on each panel: (text, where it stands in the panel, its mark in the scene, colour)."""
    _, low, high, _ = light["rays"][0]
    edge = light["rays"][-1][2] if light["rays"][-1][2][0] > high[0] else high
    down = light["rays"][0] if light["rays"][0][3][0] < light["rays"][-1][3][0] else light["rays"][-1]
    past = [down[2][k] + 0.04 * (down[3][k] - down[2][k]) for k in range(3)]  # above the neck, where it shows
    spot = max(light["legs"][2][len(light["legs"][1]) // 2:], key=lambda p: p[0] + p[1])
    return {
        "floor": [
            ("Today the picture begins here,\n%.2f m from the staff" % ring["today"], (40, 500), "today", COOL),
            ("With a second mirror it begins here,\n%.3g cm from the staff" % (100 * ring["now"]), (40, 390), "now",
             WARM),
            ("One position of the mirrors lights\n%.0f to %.0f cm out, %.0f cm wide" % (
                100 * light["near"], 100 * light["far"], 100 * light["width"]), (690, 390),
             [0.9 * spot[0], 0.9 * spot[1], 0.0], WARM),
        ],
        "crown": [
            ("Second mirror,\nfixed, face down", (590, 190), [edge[0] + 0.002, 0.0, edge[2]], WARM),
            ("First mirror,\ntipped up", (36, 300), [low[0] - 0.006, 0.0, low[2] - 0.006], WARM),
            ("Past the neck\nand down", (590, 430), past, WARM),
            ("Projector", (36, 520), light["rays"][0][0], WARM),
        ],
        "patch": [
            ("A fin's shadow. A second\nposition fills it", (530, 48), light["shadow"], WARM),
            ("The dock's plate,\n%.0f cm across" % (200 * _dock()), (36, 48), [0.02, -0.5 * _dock(), 0.02], WARM),
        ]}


# --- inside Blender ----------------------------------------------------------------------------------

def _paints() -> dict:
    black = studio.paint("nylon", (0.050, 0.052, 0.058), 0.5)
    steel = studio.paint("steel", (0.55, 0.56, 0.58), 0.24, 1.0)
    grey = studio.paint("aluminium", (0.42, 0.44, 0.47), 0.34, 1.0)
    mirror = studio.paint("mirror", (0.92, 0.94, 0.96), 0.02, 1.0)
    light = studio.paint("light", (0.62, 0.63, 0.65), 0.45)
    return {None: black, "tilt_motor": steel, "pan_motor": steel, "trunnion_pin": steel,
            "trunnion_bearing": steel, "key_switch": steel, "camera_ring": light, "spine_tube": studio.carbon(),
            "ferrule": grey, "crown_mirror": mirror, "glass": mirror,
            "stop_button": studio.paint("stop", (0.62, 0.03, 0.02), 0.35),
            "dock_base": studio.paint("dock", (0.10, 0.11, 0.125), 0.4, 0.6)}


def _glow(name: str, colour, strength: float):
    """Light in the air: it adds to what is behind it and hides nothing."""
    import bpy

    made = bpy.data.materials.new(name)
    made.use_nodes = True
    tree = made.node_tree
    tree.nodes.clear()
    clear, shine = tree.nodes.new("ShaderNodeBsdfTransparent"), tree.nodes.new("ShaderNodeEmission")
    both, out = tree.nodes.new("ShaderNodeAddShader"), tree.nodes.new("ShaderNodeOutputMaterial")
    shine.inputs["Color"].default_value = (*colour, 1.0)
    shine.inputs["Strength"].default_value = strength
    tree.links.new(clear.outputs[0], both.inputs[0])
    tree.links.new(shine.outputs[0], both.inputs[1])
    tree.links.new(both.outputs[0], out.inputs["Surface"])
    return made


def _wrap(name: str, points: list, material) -> None:
    """The smallest solid without hollows round a cloud of points."""
    import bmesh
    import bpy

    shape = bmesh.new()
    for p in points:
        shape.verts.new(p)
    found = bmesh.ops.convex_hull(shape, input=shape.verts)
    bmesh.ops.delete(shape, geom=list({v for v in found["geom_interior"] + found["geom_unused"]
                                       if isinstance(v, bmesh.types.BMVert)}), context="VERTS")
    mesh = bpy.data.meshes.new(name)
    shape.to_mesh(mesh)
    shape.free()
    mesh.materials.append(material)
    thing = bpy.data.objects.new(name, mesh)
    thing.visible_shadow = thing.visible_glossy = thing.visible_diffuse = False
    bpy.context.collection.objects.link(thing)


def _ring(radius: float, colour, width: float, dashes: int = 0) -> None:
    """A line on the floor, whole or in dashes."""
    import bpy

    n, points, faces = 720, [], []
    for k in range(n):
        a = math.tau * k / n
        points += [(r * math.cos(a), r * math.sin(a), 0.0015) for r in (radius - 0.5 * width, radius + 0.5 * width)]
    for k in range(n):
        if not dashes or (k * dashes * 2 // n) % 2 == 0:
            a, b = 2 * k, 2 * ((k + 1) % n)
            faces.append((a, a + 1, b + 1, b))
    mesh = bpy.data.meshes.new("ring")
    mesh.from_pydata(points, [], faces)
    mesh.materials.append(studio.paint(f"ring {radius:.2f}", colour, 0.8, glow=1.1))
    thing = bpy.data.objects.new("ring", mesh)
    thing.visible_shadow = thing.visible_diffuse = False
    bpy.context.collection.objects.link(thing)


def _thread(points: list, material, radius: float) -> None:
    """A ray as a thin bent wire."""
    import bpy

    curve = bpy.data.curves.new("ray", "CURVE")
    curve.dimensions, curve.bevel_depth = "3D", radius
    line = curve.splines.new("POLY")
    line.points.add(len(points) - 1)
    for p, at in zip(line.points, points):
        p.co = (*at, 1.0)
    curve.materials.append(material)
    thing = bpy.data.objects.new("ray", curve)
    thing.visible_shadow = thing.visible_diffuse = thing.visible_glossy = False
    bpy.context.collection.objects.link(thing)


def draw(folder: Path, panel: str, share: float) -> None:
    import bpy
    from bpy_extras.object_utils import world_to_camera_view
    from mathutils import Matrix, Vector

    light = json.loads((folder / "light.json").read_text())
    scene = studio.fresh()
    studio.sky(scene, (0.30, 0.42, 0.62), 0.16 if panel == "crown" else 0.0)
    scene.world.cycles_visibility.camera = False  # black behind everything
    paints = _paints()
    close = panel == "crown"
    if close:  # both mirrors stand on edge here, so they get a colour of their own
        paints["crown_mirror"] = paints["glass"] = studio.paint("glass", (0.02, 0.62, 0.48), 0.4, glow=0.55)
        paints[None] = studio.paint("nylon, lighter", (0.17, 0.18, 0.20), 0.55)
    room, shades, staff = (bpy.data.collections.new(n) for n in ("lit by the projector", "in its way", "staff"))
    for name in [*(f"half_{i}" for i in CUT), *WHOLE] if close else light["items"]:
        item = name.removeprefix("half_")
        thing = studio.load(folder / f"{name}.stl", paints.get(item, paints[None]), (0, 0, DOCK))
        staff.objects.link(thing)
        if item in SHADES:
            shades.objects.link(thing)
    if close:
        ray = studio.paint("ray", WARM, 0.8, glow=1.6)
        for points in light["rays"]:
            _thread(points, ray, 0.0002)
    elif panel == "floor":
        warm = _glow("warm", WARM, 0.010)
        for k, points in enumerate(light["legs"]):
            _wrap(f"leg {k}", points, warm)

    scene.render.resolution_x, scene.render.resolution_y = PANELS[panel][2:]
    if close:
        middle = light["rays"][0][0][2] + 0.040
        camera = studio.add_camera(scene, 132.0)
        studio.aim(camera, (0.16, -1.16, middle + 0.10), (0.005, 0.0, middle + 0.021))
        studio.soft_light("key", (0.6, -1.0, 2.4), (0, 0, 1.68), (0.6, 0.6), 34.0)
        studio.soft_light("fill", (-0.9, -0.9, 1.7), (0, 0, 1.68), (0.9, 0.9), 16.0, (0.75, 0.86, 1.0))
        studio.soft_light("rim", (-0.5, 0.9, 2.1), (0, 0, 1.68), (0.4, 1.0), 16.0, (0.75, 0.86, 1.0))
    else:
        bpy.ops.mesh.primitive_plane_add(size=400.0, location=(0, 0, 0))
        floor = bpy.context.object
        floor.data.materials.append(studio.paint("floor", (0.34, 0.33, 0.32), 0.62))
        room.objects.link(floor)
        lamp = bpy.data.objects.new("scanner", _through(folder / "slide.png", light, 1500.0))
        right, up, ahead = (Vector(light[k]) for k in ("right", "up", "ahead"))
        lamp.matrix_world = Matrix.Translation(light["start"]) @ Matrix((right, up, -ahead)).transposed().to_4x4()
        scene.collection.objects.link(lamp)
        lamp.light_linking.receiver_collection = room  # both mirrors stand between this light and its source
        lamp.light_linking.blocker_collection = shades
        _ring(light["rings"]["today"], COOL, 0.012, 60)
        _ring(light["rings"]["now"], WARM, 0.007, 24)
        if panel == "floor":
            camera = studio.add_camera(scene, 46.0)
            studio.aim(camera, (2.55, -2.95, 2.35), (0.03, 0.0, 0.66))
        else:
            camera = studio.add_camera(scene, 50.0)
            studio.aim(camera, (1.25, 0.0, 1.05), (0.11, 0.0, 0.0))
        for name, at, size, watts, colour in (("key", (1.8, -1.0, 3.2), (1.0, 1.0), 26.0, (1.0, 0.90, 0.78)),
                                              ("rim", (-1.4, 1.5, 2.3), (0.4, 1.8), 40.0, (0.70, 0.83, 1.0)),
                                              ("side", (1.7, 1.2, 1.2), (0.4, 1.8), 12.0, (0.70, 0.83, 1.0))):
            only = studio.soft_light(name, at, (0.0, 0.0, 0.9), size, watts, colour)
            only.light_linking.receiver_collection = staff
        studio.soft_light("lamp", (-0.3, 0.3, 3.4), (0, 0, 0), (1.5, 1.5), 20.0, (1.0, 0.90, 0.80))
    bpy.context.view_layer.update()

    turns = {"today": math.radians(185.0), "now": math.radians(170.0)}
    spots = {k: [light["rings"][k] * math.cos(a), light["rings"][k] * math.sin(a), 0.0] for k, a in turns.items()}
    marks = []
    for _, _, mark, _ in light["labels"][panel]:
        at = world_to_camera_view(scene, scene.camera, Vector(spots[mark] if isinstance(mark, str) else mark))
        marks.append([at.x * PANELS[panel][2], (1.0 - at.y) * PANELS[panel][3]])
    (folder / f"{panel}_marks.json").write_text(json.dumps(marks))
    scene.render.resolution_percentage = round(100 * share)
    where = studio.cycles(scene, 256)
    scene.cycles.transparent_max_bounces = 24
    scene.render.image_settings.file_format = "PNG"
    scene.render.filepath = str(folder / f"{panel}.png")
    bpy.ops.render.render(write_still=True)
    print(f"drawn on the {where}: {panel}")


def compose(folder: Path, out: Path, share: float) -> None:
    """The panels on one page, with their words.

    Stops if two pieces of text touch, if one leaves its panel, or if one lies on anything bright."""
    import bpy
    from mathutils import Vector

    light = json.loads((folder / "light.json").read_text())
    scene = studio.fresh()
    scene.view_settings.view_transform = "Standard"
    studio.sky(scene, (0.0, 0.0, 0.0), 0.0)
    unit, (wide, high) = 0.01, SIZE
    fonts = Path(bpy.utils.system_resource("DATAFILES", path="fonts"))
    inter = fonts / "Inter.woff2"
    font = bpy.data.fonts.load(str(inter)) if inter.exists() else None
    boxes: list[tuple[str, tuple[float, float, float, float]]] = []

    def at(x: float, y: float, z: float) -> tuple[float, float, float]:
        return unit * (x - 0.5 * wide), unit * (0.5 * high - y), z

    def shine(name: str, colour):
        made = bpy.data.materials.new(name)
        made.use_nodes = True
        tree = made.node_tree
        tree.nodes.clear()
        glow, end = tree.nodes.new("ShaderNodeEmission"), tree.nodes.new("ShaderNodeOutputMaterial")
        glow.inputs["Color"].default_value = (*colour, 1.0)
        tree.links.new(glow.outputs[0], end.inputs["Surface"])
        return made, tree, glow

    def sheet(x: float, y: float, w: float, h: float, z: float, material) -> None:
        mesh = bpy.data.meshes.new("sheet")
        mesh.from_pydata([at(x, y + h, z), at(x + w, y + h, z), at(x + w, y, z), at(x, y, z)], [], [(0, 1, 2, 3)])
        mesh.uv_layers.new()
        for loop, uv in zip(mesh.uv_layers[0].data, ((0, 0), (1, 0), (1, 1), (0, 1))):
            loop.uv = uv
        mesh.materials.append(material)
        scene.collection.objects.link(bpy.data.objects.new("sheet", mesh))

    def say(words: str, x: float, y: float, size: float, material) -> tuple[float, float, float, float]:
        """``x, y`` is the left end of the first line's foot. Returns the box it fills on the page."""
        curve = bpy.data.curves.new("words", "FONT")
        curve.body, curve.size, curve.space_line = words, unit * size * 1.38, 0.92
        if font:
            curve.font = font
        curve.materials.append(material)
        thing = bpy.data.objects.new("words", curve)
        thing.location = at(x, y, 0.3)
        scene.collection.objects.link(thing)
        bpy.context.view_layer.update()
        corners = [thing.matrix_world @ Vector(c) for c in thing.bound_box]
        box = (min(c.x for c in corners) / unit + 0.5 * wide, 0.5 * high - max(c.y for c in corners) / unit,
               max(c.x for c in corners) / unit + 0.5 * wide, 0.5 * high - min(c.y for c in corners) / unit)
        boxes.append((words, box))
        return box

    def line(a, b, width: float, material) -> None:
        (ax, ay), (bx, by) = a, b
        long = math.hypot(bx - ax, by - ay)
        nx, ny = -(by - ay) / long * width / 2, (bx - ax) / long * width / 2
        mesh = bpy.data.meshes.new("line")
        mesh.from_pydata([at(ax + nx, ay + ny, 0.2), at(bx + nx, by + ny, 0.2), at(bx - nx, by - ny, 0.2),
                          at(ax - nx, ay - ny, 0.2)], [], [(0, 1, 2, 3)])
        mesh.materials.append(material)
        scene.collection.objects.link(bpy.data.objects.new("line", mesh))

    def dot(x: float, y: float, r: float, material) -> None:
        mesh = bpy.data.meshes.new("dot")
        mesh.from_pydata([at(x + r * math.cos(a), y + r * math.sin(a), 0.25)
                          for a in (math.tau * k / 40 for k in range(40))], [], [tuple(range(40))])
        mesh.materials.append(material)
        scene.collection.objects.link(bpy.data.objects.new("dot", mesh))

    white, soft = shine("white", (0.93, 0.94, 0.96))[0], shine("soft", (0.42, 0.46, 0.52))[0]
    tint = {tuple(c): shine(f"tint {k}", c)[0] for k, c in enumerate((WARM, COOL))}
    sheet(0, 0, wide, high, -0.2, shine("page", (0.0045, 0.0055, 0.008))[0])
    say("Light on the floor at the staff's own foot", 36, 64, 40, white)
    say(light["subtitle"], 36, 112, 22.5, soft)
    for panel, (x, y, w, h) in PANELS.items():
        material, tree, glow = shine(panel, (1, 1, 1))
        film = tree.nodes.new("ShaderNodeTexImage")
        film.image = bpy.data.images.load(str(folder / f"{panel}.png"))
        tree.links.new(film.outputs["Color"], glow.inputs["Color"])
        sheet(x, y, w, h, 0.0, material)
        across, down = film.image.size
        shown = film.image.pixels[:]  # four numbers for each pixel, row by row from the bottom up
        marks = json.loads((folder / f"{panel}_marks.json").read_text())
        for (words, place, _, colour), (mx, my) in zip(light["labels"][panel], marks):
            box = say(words, x + place[0], y + place[1], 23, white)
            assert x + 8 < box[0] and box[2] < x + w - 8 and y + 8 < box[1] and box[3] < y + h - 8, (words, box)
            left, top, right, foot = ((box[0] - x) / w, (box[1] - y) / h, (box[2] - x) / w, (box[3] - y) / h)
            starts = (4 * ((down - 1 - j) * across + i) for j in range(int(top * down), int(foot * down) + 1)
                      for i in range(int(left * across), int(right * across) + 1))
            under = sorted(max(shown[k:k + 3]) for k in starts)
            assert under[int(0.995 * len(under))] < 0.45, f"{words!r} lies on something bright"
            mx, my = mx + x, my + y
            assert x < mx < x + w and y < my < y + h, (words, mx, my)
            # From the end of the words that is nearer to the mark.
            side = box[0] - 12 if mx < box[0] else box[2] + 12 if mx > box[2] else min(max(mx, box[0]), box[2])
            foot = 0.5 * (box[1] + box[3]) if side in (box[0] - 12, box[2] + 12) else (
                box[3] + 12 if my > box[3] else box[1] - 12)
            line((side, foot), (mx, my), 2.2, tint[tuple(colour)])
            dot(mx, my, 6.5, tint[tuple(colour)])
    for k, (words, a) in enumerate(boxes):
        for others, b in boxes[k + 1:]:
            apart = a[2] + 6 < b[0] or b[2] + 6 < a[0] or a[3] + 6 < b[1] or b[3] + 6 < a[1]
            assert apart, f"these touch: {words!r} and {others!r}"
    camera = studio.add_camera(scene)
    camera.data.type, camera.data.ortho_scale = "ORTHO", unit * wide
    camera.location = (0.0, 0.0, 5.0)
    scene.render.resolution_x, scene.render.resolution_y = SIZE
    scene.render.resolution_percentage = round(100 * share)
    scene.render.dither_intensity = 0.0
    studio.cycles(scene, 48)
    scene.cycles.use_denoising = False
    scene.cycles.max_bounces = 0
    scene.render.image_settings.file_format = "PNG"
    scene.render.image_settings.color_mode = "RGB"
    scene.render.image_settings.compression = 90
    scene.render.filepath = str(out)
    bpy.ops.render.render(write_still=True)


def main(argv: list[str]) -> int:
    from sim.figures import png_bytes

    out = Path(argv[0]) if argv else HERE / "renders" / "near_ground_projection.png"
    share = argv[1] if len(argv) > 1 else "1.0"
    with tempfile.TemporaryDirectory() as made:
        folder = Path(argv[2]) if len(argv) > 2 else Path(made)
        folder.mkdir(parents=True, exist_ok=True)
        light = describe()
        light |= {"rings": rings(), "items": items(), "subtitle": "Calculated, not built. The projector shines up; "
                  "the first mirror sends its light to a second one, and that sends it down past the neck."}
        light["labels"] = labels(light, light["rings"])
        (folder / "light.json").write_text(json.dumps(light))
        with ProcessPoolExecutor(int(os.environ.get("TEST_WORKERS") or min(8, os.cpu_count() or 1))) as pool:
            parts = pool.map(_write, [(i, str(folder / f"{i}.stl"), False) for i in (*items(), *WHOLE)]
                             + [(i, str(folder / f"half_{i}.stl"), True) for i in CUT])
            slide = [p for some in pool.map(rows, range(0, TEXELS[1], ROWS)) for p in some]
            list(parts)
        (folder / "slide.png").write_bytes(png_bytes(*TEXELS, slide))
        code = 0
        for task in (*PANELS, "compose"):  # one after the other: they share the graphics chip
            log = folder / f"{task}.log"
            code = studio.start(str(Path(__file__).resolve()), str(folder.resolve()), task, str(out.resolve()), share,
                                log=log).wait()
            if code:
                print(log.read_text()[-3000:])
                break
    print(f"wrote {out}" if not code else "Blender failed")
    return code


if __name__ == "__main__":
    if "bpy" in sys.modules:
        given, which, picture, part = studio.arguments()
        if which == "compose":
            compose(Path(given), Path(picture), float(part))
        else:
            draw(Path(given), which, float(part))
    else:
        raise SystemExit(main(sys.argv[1:]))
