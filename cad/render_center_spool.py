#!/usr/bin/env python3
"""Draw the pictures of G1 v1.5-H, with every part named: ``cad/renders/g1-v1.5-h/``.

    python3 cad/render_center_spool.py                     # every still; needs Blender 4.2 or later, and Chrome
    python3 cad/render_center_spool.py overview spool      # some of them
    python3 cad/render_center_spool.py --share 0.4         # small and quick, to judge a change
    python3 cad/render_center_spool.py --film              # the film; needs ffmpeg as well
    python3 cad/render_center_spool.py --words             # only the words, over the pictures drawn before

Shapes and places are the CAD model's own. The cable follows the line that ``cad.center_spool`` checks, and outside the
staff it hangs as a cable of its weight hangs when the springs pull at it. The legs are the tripod of v1.3-H. Only the
light is drawn here and is not CAD. Blender draws the picture and says where each named part is on it. A browser then
sets the words: ``cad/center_spool_words.py``.
"""

from __future__ import annotations

import argparse
import json
import math
import subprocess
import sys
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent))

from cad import studio  # noqa: E402
from cad.center_spool_film import LAST, path, phases  # noqa: E402

OUT = HERE / "renders" / "g1-v1.5-h"
WORK = HERE.parent / "out" / "center_spool"  # meshes, bare pictures and film frames. Not in the repository
TURN = 50.0  # degrees that the fingers' sleeve of the grip is turned, for an average right hand
FACING = -62.0  # degrees the staff is turned for the camera: the open front looks forward and to the right
DOWN = "106.9"  # degrees from folded to open: the legs of ``sim.tripod``

# --- what is drawn, and what it is made of ----------------------------------------------------------------------------

CROWN = ("crown_neck", "crown_lid", "crown_cradle", "crown_shelf", "crown_vents", "crown_fins", "crown_cable_fin",
         "crown_films", "crown_posts", "deck_cameras", "projector", "filter_glass", "beam_camera", "module_clamps",
         "camera_ring", "ring_cameras", "stop_button")
CAM = ("cam_hub", "cam_deck", "cam_pan_motor", "cam_wheel", "cam_ring", "cam_panes", "axial_rollers", "axial_board",
       "axial_camera", "axial_tof", "cam_yoke", "cam_plate", "axial_pin", "axial_bearing", "axial_tilt_motor")
TILTS = ("cam_cradle", "cam_rails", "cam_tray", "cam_mirror", "cam_blocks", "cam_roller")
BATTERY = ("ferrule", "tip_ring", "battery_sleds", "cells", "safety_sled", "relay", "interlock_board",
           "protection_board", "main_fuse")
COMPUTER = ("compute_sled", "processor", "accelerator", "supply_and_fan", "heat_pipes", "spine_shoe")
SHELL = ("spool_base_tube", "spool_tenon", "spool_bell", "spool_collars", "spool_blades", "side_saddle", "side_key")
STILL = ("spool_foot", "spool_head", "spool_rods", "spool_high_wheels", "spool_high_bearings")
RISES = ("spool_carriage", "spool_low_wheels", "spool_low_bearings")
HAND = ("spool_head_tube", "spool_socket", "spool_lock", "spool_catch")
LEAD = ("spool_plug", "spool_board")
LEGS = ("tripod_collar", "tripod_sleeve", "tripod_forks", "tripod_legs", "tripod_feet", "tripod_struts", "tripod_hooks",
        "tripod_toe", "tripod_pins", "tripod_rest")
GRIP = ("grip_thumb_half", "grip_pod_half", "grip_hook_right", "grip_hook_left", "grip_bay_half", "grip_palm_half")
BAYS = {"thumb": ("grip_screen", "grip_dial", "grip_display", "grip_glass"),
        "fingers": ("grip_mouse", "grip_bars", "grip_wheel")}
# Cut open lengthwise for the cutaways: whatever hides the spool from the front.
CUT = ("spool_base_tube", "spool_collars", "spool_tenon", "spool_bell", "spool_blades", "spool_foot", "spool_head",
       "heat_pipes", "spool_head_tube", "spool_socket", "spool_lock", "grip_thumb_half", "grip_pod_half",
       "grip_bay_half", "grip_palm_half", "ferrule", "tip_ring", "battery_sleds")

LOOK = {
    "carbon": "spool_base_tube spool_head_tube",
    "graphite": "crown_neck crown_lid cam_hub cam_ring safety_sled compute_sled battery_sleds side_saddle crown_shelf "
                "module_clamps crown_vents cam_wheel spool_blades spool_collars tripod_sleeve",
    "dark": "cam_yoke cam_tray crown_films crown_posts ring_cameras deck_cameras grip_hook_right grip_hook_left "
            "tip_ring spool_plug",
    "rubber": "tripod_feet tripod_rest",
    "blue": "tripod_legs",
    "toe": "tripod_toe",
    "silver": "spool_tenon spool_socket cam_cradle cam_plate crown_cradle "
              "spine_shoe ferrule spool_rods tripod_collar tripod_forks tripod_struts heat_pipes",
    "steel": "crown_fins crown_cable_fin cam_pan_motor axial_tilt_motor axial_rollers axial_pin axial_bearing side_key "
             "cam_rails cam_blocks cam_roller relay spool_low_bearings spool_high_bearings tripod_hooks tripod_pins",
    "gold": "spool_lock spool_bell cam_deck",
    "light": "camera_ring",
    "grip": "grip_thumb_half grip_pod_half grip_bay_half grip_palm_half grip_screen grip_mouse grip_dial",
    "keys": "grip_bars grip_wheel",
    "screen": "grip_display grip_glass",
    "red": "stop_button spool_catch",
    "mirror": "cam_mirror cam_panes",
    "glass": "filter_glass",
    "wheel": "spool_low_wheels spool_high_wheels",
    "frame": "spool_head spool_foot",
    "board": "axial_board axial_camera axial_tof beam_camera interlock_board protection_board processor accelerator "
             "supply_and_fan spool_board",
    "cells": "cells",
    "copper": "main_fuse",
    "rides": "spool_carriage",
    "case": "projector",
}
WEARS = {item: name for name, items in LOOK.items() for item in items.split()}


# --- plain Python: meshes, lines and light ----------------------------------------------------------------------------

def _export(job: tuple[str, str, bool]) -> None:
    from cad import cam_crown, modular_grip, three_fin, tripod
    from cad import center_spool as cs
    from cad.kernel import box, write_stl

    item, name, cut = job
    bay = next((b for b, items in BAYS.items() if item in items), "")
    if item.startswith(("spool_", "side_")):
        solid = cs.place(item)
    elif item in LEGS:
        solid = tripod.place(item.removeprefix("tripod_"), float(name.split("@")[1]))
    elif item in GRIP or bay:
        solid = modular_grip.moved(modular_grip.place(item, bay, TURN), z=cs.S["gr_z"])
    elif item in TILTS:
        solid = cam_crown.place(item, cam_crown.PARK if name.endswith("_park") else 0.0)
    elif item in CAM and item not in three_fin.CHANGED["cam_assembly"] + three_fin.CHANGED["axial_assembly"]:
        solid = cam_crown.place(item)
    else:
        file = next((f for f, items in three_fin.CHANGED.items() if item in items), "assembly")
        solid = three_fin.program(file).solid(f"at_{item}")
    if cut:  # away with the half toward +x. Of the heat pipes, which lie there, only what would hide the wheels
        solid = solid - box((0.0, -200.0, 700.0 if item == "heat_pipes" else -50.0), (200.0, 200.0, 2000.0))
    write_stl(WORK / "mesh" / f"{name}.stl", solid.mesh(), name)


def export(angles) -> None:
    """Every mesh that is not there yet, in its place on the staff, in mm, and the facts beside them. ``angles``: the
    legs', in degrees from folded."""
    (WORK / "mesh").mkdir(parents=True, exist_ok=True)
    whole = (*CROWN, *CAM, *BATTERY, *COMPUTER, *SHELL, *STILL, *RISES, *HAND, *LEAD, *GRIP, *BAYS["thumb"],
             *BAYS["fingers"])
    jobs = [(i, i, False) for i in whole]
    jobs += [(i, f"{i}_park", False) for i in TILTS] + [(i, f"{i}_cut", True) for i in CUT]
    jobs += [(i, f"{i}@{a}", False) for i in LEGS for a in angles]
    with ProcessPoolExecutor(max_workers=6) as pool:
        list(pool.map(_export, [j for j in jobs if not (WORK / "mesh" / f"{j[1]}.stl").exists()]))
    (WORK / "facts.json").write_text(json.dumps(facts()))


def facts() -> dict:
    """Lines and numbers that the scenes need, in metres."""
    from cad import center_spool as cs
    from sim.axial_flashlight import HIGH, WIDE
    from sim.tripod import CHOSEN

    s = cs.S
    start = s["tilt_z"] - s["pivot_drop"]

    def raster(z: float) -> list[list[float]]:
        k = 0.9 * (z - start)  # the share of the picture that the crown lets out straight up
        return [[1e-3 * i * HIGH * k, 1e-3 * j * WIDE * k, 1e-3 * z] for i, j in ((-1, -1), (-1, 1), (1, 1), (1, -1))]

    return {"ways": [[[c / 1000 for c in p] for p in cs.inside(cs.TRAVEL * k / 60)] for k in range(61)],
            "payout": [cs.payout(cs.TRAVEL * k / 60) / 1000 for k in range(61)],
            "travel": cs.TRAVEL / 1000, "low": cs.LOW / 1000, "bell": s["cs_bell_top"] / 1000,
            "flare": s["cs_bell_r"] / 1000, "throat": s["cs_throat"][1] / 1000, "split": s["cs_split"] / 1000,
            "plug": s["cs_plug_z"] / 1000, "cable": s["cs_cable"] / 1000, "coil": [v / 1000 for v in s["cs_coil"]],
            "weight": cs.LEAD * cs.G, "pull": cs.pulls()["back_N"],
            "lift": CHOSEN.lift,
            "light": raster(1604.0) + raster(2050.0)}


def sags(span: float, rise: float, pull: float, heavy: float, n: int) -> list[tuple[float, float]]:
    from cad.center_spool import sags as hangs  # the same curve that the reach is worked out with

    return hangs(span, rise, pull, heavy, n)


def tether(facts: dict, seat, mouth, axis=(0.0, 0.0, 1.0), n: int = 60) -> tuple[list, float]:
    """The cable from the bell of a base that stands at ``seat`` to a unit whose open end is at ``mouth`` and points
    along ``axis``. It leaves over the bell's lip, hangs as the springs let it, and turns up into the open end.
    Returns the line, and its length outside the bell."""
    start = seat[0], seat[1], seat[2] + facts["bell"]
    deep = facts["plug"] - facts["split"]
    dx, dy = mouth[0] - start[0], mouth[1] - start[1]
    span = math.hypot(dx, dy)
    if span < 0.07:  # straight above: no lip, no sag
        line = [(start[0], start[1], start[2] - 0.016), tuple(m + deep * a for m, a in zip(mouth, axis))]
        return line, math.dist(line[0], line[1])
    u = dx / span, dy / span
    r, top = facts["flare"] + facts["cable"] / 2, start[2] + facts["cable"] / 2
    lead = min(0.055, 0.45 * span)  # it turns into the unit from below and beside it
    hang = sags(span - r - lead, mouth[2] - 0.05 - top, facts["pull"], facts["weight"], n)
    turns = [math.pi / 2 * k / 12 for k in range(13)]
    flat = [(0.0, start[2] - facts["flare"] - 0.001)]
    flat += [(r - r * math.cos(t), start[2] - facts["flare"] + r * math.sin(t)) for t in turns]
    flat += [(r + x, top + z) for x, z in hang[1:]]
    x0, z0 = flat[-1]
    flat += [(x0 + lead * math.sin(t), z0 + 0.05 * (1 - math.cos(t))) for t in turns[1:]]
    line = [(start[0] + x * u[0], start[1] + x * u[1], z) for x, z in flat]
    line.append(tuple(m + deep * a for m, a in zip(mouth, axis)))
    return line, sum(math.dist(p, q) for p, q in zip(line, line[1:]))


# --- inside Blender: a kit --------------------------------------------------------------------------------------------

def paints() -> dict:
    p = studio.paint
    return {"carbon": studio.carbon(), "graphite": p("graphite", (0.060, 0.066, 0.078), 0.42, 0.35),
            "dark": p("dark", (0.022, 0.023, 0.027), 0.55), "silver": p("silver", (0.52, 0.54, 0.56), 0.32, 1.0),
            "steel": p("steel", (0.50, 0.51, 0.53), 0.24, 1.0), "gold": p("gold", (0.83, 0.53, 0.17), 0.24, 1.0),
            "light": p("light", (0.72, 0.72, 0.70), 0.42), "grip": p("grip", (0.006, 0.090, 0.098), 0.55),
            "keys": p("keys", (0.86, 0.80, 0.68), 0.28, 0.0, 0.6),
            "red": p("stop", (0.70, 0.025, 0.015), 0.32, 0.0, 0.4),
            "screen": p("screen", (0.02, 0.16, 0.20), 0.08, 0.0, 1.0, 0.35),
            "mirror": p("mirror", (0.94, 0.96, 0.98), 0.02, 1.0),
            "glass": p("glass", (0.05, 0.04, 0.09), 0.05, 0.0, 1.0), "wheel": p("wheel", (0.88, 0.88, 0.85), 0.35),
            "frame": p("frame", (0.12, 0.30, 0.42), 0.5), "board": p("board", (0.03, 0.19, 0.10), 0.45),
            "cells": p("cells", (0.08, 0.26, 0.60), 0.4), "copper": p("copper", (0.72, 0.34, 0.14), 0.28, 1.0),
            "case": p("case", (0.10, 0.12, 0.16), 0.35, 0.6), "cable": p("cable", (1.0, 0.20, 0.012), 0.42),
            "rubber": p("rubber", (0.018, 0.018, 0.020), 0.85), "blue": p("blue", (0.10, 0.20, 0.34), 0.34, 0.7),
            "toe": p("toe", (0.01, 0.26, 0.20), 0.42),
            "rides": p("rides", (0.30, 0.10, 0.42), 0.4), "strip": p("strip", (0.34, 0.37, 0.42), 0.35, 0.8)}


class Scene:
    """Parts of the staff, put into place a group at a time. All in metres."""

    def __init__(self, sky: float = 0.38):
        self.scene = studio.fresh()
        self.scene.view_settings.view_transform = "Khronos PBR Neutral"  # keeps the colours that tell parts apart
        studio.sky(self.scene, (0.90, 0.93, 0.97), sky)
        self.paint = paints()
        self.facts = json.loads((WORK / "facts.json").read_text())
        self.named: dict[str, tuple] = {}

    def group(self, name: str, at=(0.0, 0.0, 0.0), turn: float = 0.0, lean: float = 0.0):
        """An empty that carries parts: turned about the staff's own axis first, then leaned to the right."""
        import bpy

        thing = bpy.data.objects.new(name, None)
        bpy.context.collection.objects.link(thing)
        thing.location, thing.rotation_mode = at, "ZYX"
        thing.rotation_euler = (0.0, math.radians(lean), math.radians(turn))
        return thing

    def put(self, items, parent, up: float = 0.0, tilt: str = "", cut: bool = False, turn: float = 0.0) -> list:
        out = []
        for item in items:
            name = f"{item}_cut" if cut and item in CUT else f"{item}{tilt}"
            thing = studio.load(WORK / "mesh" / f"{name}.stl", self.paint[WEARS[item]])
            thing.parent, thing.location.z = parent, up
            thing.rotation_euler.z = math.radians(turn)
            out.append(thing)
        return out

    def line(self, points, thick: float, material: str, parent=None, name: str = "line"):
        """A round line through points."""
        import bpy

        curve = bpy.data.curves.new(name, "CURVE")
        curve.dimensions, curve.bevel_depth, curve.bevel_resolution = "3D", thick / 2, 6
        curve.use_fill_caps = True
        path = curve.splines.new("POLY")
        path.points.add(len(points) - 1)
        for spot, p in zip(path.points, points):
            spot.co = (*p, 1.0)
        path.use_smooth = True
        curve.materials.append(self.paint[material])
        thing = bpy.data.objects.new(name, curve)
        thing.parent = parent
        bpy.context.collection.objects.link(thing)
        return thing

    def _own(self, parent, material: str, size, bevel: float = 0.0) -> None:
        """Finish the thing Blender has just made."""
        import bpy

        thing = bpy.context.object
        thing.scale, thing.parent = size, parent
        thing.data.materials.append(self.paint[material])
        if bevel:
            more = thing.modifiers.new("edge", "BEVEL")
            more.width, more.segments, more.limit_method = bevel, 3, "ANGLE"

    def legs(self, parent, angle: str = "") -> None:
        """The tripod of v1.3-H on this staff: open, or ``angle`` degrees from folded."""
        self.put(LEGS, parent, tilt=f"@{angle or DOWN}")

    def springs(self, parent, go: float) -> None:
        """Two coils and their strips, up to the carriage ``go`` m above its lowest place."""
        import bpy

        across, wide, aside, z = self.facts["coil"]
        top = self.facts["low"] + go - 0.0205
        for s in (-1, 1):
            bpy.ops.mesh.primitive_cylinder_add(radius=across / 2, depth=wide, location=(0, s * aside, z),
                                                rotation=(0, math.radians(90), 0), vertices=64)
            self._own(parent, "strip", (1, 1, 1))
            bpy.ops.object.shade_smooth_by_angle(angle=math.radians(40))
            bpy.ops.mesh.primitive_cube_add(size=1.0, location=(0, s * 0.0005, (z + top) / 2))
            self._own(parent, "strip", (wide, 0.0005, top - z))

    def way(self, go: float) -> list:
        return self.facts["ways"][round(60 * go / self.facts["travel"])]

    def hand(self, parent, lock: float = 0.0, light: bool = False) -> None:
        self.put((*CROWN, *CAM, *GRIP, *BAYS["thumb"], *BAYS["fingers"]), parent)
        self.put(("spool_head_tube", "spool_socket", "spool_catch"), parent)
        self.put(TILTS, parent, tilt="_park")
        self.ring = self.put(("spool_lock",), parent, turn=lock)[0]
        if light:
            self.beam(parent)

    def beam(self, parent) -> None:
        """The light straight up through the open middle of the crown, thinning out above it."""
        from cad.render_crown import _beam, _glow

        glow = _glow("up", (0.10, 0.55, 1.0), 0.30)
        tree = glow.node_tree
        new, link = tree.nodes.new, tree.links.new
        place, split, fall = new("ShaderNodeTexCoord"), new("ShaderNodeSeparateXYZ"), new("ShaderNodeMapRange")
        link(place.outputs["Object"], split.inputs[0])
        link(split.outputs[2], fall.inputs["Value"])
        for name, value in (("From Min", 1.60), ("From Max", 2.05), ("To Min", 0.42), ("To Max", 0.0)):
            fall.inputs[name].default_value = value
        link(fall.outputs["Result"], next(n for n in tree.nodes if n.type == "MIX_SHADER").inputs[0])
        thing = _beam("up", self.facts["light"], glow, (0, 0, 0))
        thing.rotation_euler.z, thing.parent = 0.0, parent

    def name(self, parent, **places) -> None:
        """Remember where parts are, to put names beside them: in the staff's own metres, or the room's."""
        import bpy
        from mathutils import Vector

        bpy.context.view_layer.update()
        for key, at in places.items():
            self.named[key] = tuple(parent.matrix_world @ Vector(at)) if parent else tuple(at)

    def floor(self, colour=(0.60, 0.62, 0.65), back: float = 2.4) -> None:
        """A floor that runs up into the back wall without a line."""
        import bpy

        n, r = 24, min(1.2, 0.8 * back)
        rows = [(-8.0, 0.0), (back - r, 0.0)]
        bends = [math.pi * k / 2 / n for k in range(1, n + 1)]
        rows += [(back - r + r * math.sin(b), r - r * math.cos(b)) for b in bends]
        rows += [(back, 9.0)]
        mesh = bpy.data.meshes.new("floor")
        mesh.from_pydata([(x, y, z) for y, z in rows for x in (-12.0, 12.0)], [],
                         [(2 * i, 2 * i + 1, 2 * i + 3, 2 * i + 2) for i in range(len(rows) - 1)])
        mesh.materials.append(studio.paint("floor", colour, 0.75))
        bpy.context.collection.objects.link(bpy.data.objects.new("floor", mesh))
        for p in mesh.polygons:
            p.use_smooth = True

    def lamps(self, centre, size: float, watts: float = 1.0) -> None:
        """Key from the left, fill from the front and a cool rim from behind, for things about ``size`` m high."""
        x, y, z = centre
        for name, (dx, dy, dz), (wide, high), power, colour in (
                ("key", (-1.3, -1.5, 1.1), (0.9, 0.9), 46, (1.0, 0.98, 0.95)),
                ("fill", (1.5, -1.7, 0.1), (1.2, 1.2), 15, (1.0, 1.0, 1.0)),
                ("rim", (1.0, 1.0, 1.0), (0.4, 1.4), 42, (0.86, 0.93, 1.0))):
            at = x + dx * size, y + dy * size, z + dz * size
            studio.soft_light(name, at, centre, (wide * size, high * size), power * size * size * watts, colour)

    def wall(self, watts: float, back: float) -> None:
        """Light on the wall alone, for a floor that reaches far back."""
        studio.soft_light("wall", (0.0, 1.2, 3.2), (0.0, back, 1.4), (5.0, 0.6), watts)

    def camera(self, at, toward, wide: float, lens: float = 0.0):
        """A camera ``wide`` m across the longer side of the picture, at what it looks at. ``lens``: how many times as
        far as it is wide. 0: no perspective."""
        camera = studio.add_camera(self.scene, 60.0)
        if lens:
            camera.data.lens = camera.data.sensor_width * lens
            away = [a - b for a, b in zip(at, toward)]
            far = wide * lens / math.hypot(*away)
            studio.aim(camera, tuple(b + far * d for b, d in zip(toward, away)), toward)
            return camera
        camera.data.type, camera.data.ortho_scale = "ORTHO", wide
        studio.aim(camera, at, toward)
        return camera

    def spots(self, camera) -> dict[str, list[float]]:
        """Where the named places are on the picture, as shares of its width and height from the top left."""
        import bpy
        from bpy_extras.object_utils import world_to_camera_view
        from mathutils import Vector

        bpy.context.view_layer.update()
        seen = {key: world_to_camera_view(self.scene, camera, Vector(at)) for key, at in self.named.items()}
        return {key: [round(p.x, 5), round(1 - p.y, 5)] for key, p in seen.items()}

    def shoot(self, name: str, size, camera, share: float, samples: int = 128) -> None:
        import bpy

        r = self.scene.render
        r.resolution_x, r.resolution_y, r.resolution_percentage = *size, round(100 * share)
        where = studio.cycles(self.scene, samples)
        r.image_settings.file_format, r.image_settings.quality = "JPEG", 95
        r.filepath = str(WORK / f"{name}.jpg")
        (WORK / f"{name}.json").write_text(json.dumps({"size": size, "spots": self.spots(camera)}))
        bpy.ops.render.render(write_still=True)
        print(f"drew {name} on the {where}")

    def roll(self, name: str, size, camera, share: float, pose) -> None:
        """A picture for every moment of the film. ``pose`` puts the parts in place, and lists in ``again`` what it
        made for that moment alone."""
        import bpy

        r = self.scene.render
        r.resolution_x, r.resolution_y, r.resolution_percentage = *size, round(100 * share)
        r.use_persistent_data = True
        studio.cycles(self.scene, 64)
        r.image_settings.file_format, r.image_settings.quality = "JPEG", 95
        (WORK / "film" / f"{name}.json").write_text(json.dumps({"size": size, "spots": self.spots(camera)}))
        self.again = []
        for k in range(LAST + 1):
            for thing in self.again:
                bpy.data.objects.remove(thing)
            self.again = []
            pose(path(k))
            r.filepath = str(WORK / "film" / f"{name}_{k:03d}.jpg")
            bpy.ops.render.render(write_still=True)


# --- the scenes -------------------------------------------------------------------------------------------------------

def overview(share: float) -> None:
    s = Scene()
    f, up = s.facts, s.facts["lift"]
    whole, left = s.group("whole", (-0.78, 0.10, up), FACING), s.group("base", (0.02, 0.0, up), FACING)
    for part in (whole, left):
        s.put(SHELL + ("ferrule", "tip_ring"), part)
        s.legs(part)
    s.hand(whole)
    lean = math.radians(7.0)
    away = (0.52, -0.12, -0.03)
    unit = s.group("unit", away, FACING, math.degrees(lean))
    s.hand(unit, light=True)
    axis = math.sin(lean), 0.0, math.cos(lean)
    line, _ = tether(f, (0.02, 0.0, up), tuple(a + f["split"] * b for a, b in zip(away, axis)), axis)
    s.line(line, 1.6 * f["cable"], "cable")
    s.floor(back=5.0)
    s.wall(260.0, 5.0)
    s.lamps((0.0, 0.0, 1.0), 1.5)
    s.name(whole, joint=(0.0, -0.031, 1.071), top=(0.0, 0.0, 1.80), foot=(0.0, 0.0, 0.0), leg=(-0.15, 0.26, 0.10))
    s.name(left, bell=(0.0, 0.0, 1.134), blades=(0.030, -0.032, 0.94), key=(0.0, -0.031, 0.6985),
           body=(0.0, -0.0254, 0.45), pedal=(0.03, -0.01, 0.20))
    s.name(unit, crown=(0.035, -0.061, 1.68), grip=(0.021, 0.025, 1.172), light=(0.0, 0.0, 1.88),
           ring=(0.0, -0.031, 1.071))
    s.name(None, cable=line[len(line) // 2])
    s.shoot("overview", (2000, 1640), s.camera((-0.13, -6.0, 1.45), (-0.13, 0.0, 0.885), 2.56, 2.6), share)


def handheld(share: float) -> None:
    s = Scene()
    front, back = s.group("front", (-0.335, 0.0, -0.96), -58.0), s.group("back", (0.255, 0.0, -0.96), 118.0)
    s.hand(front, light=True)
    s.hand(back)
    for unit in (front, back):
        s.line([(0, 0, 0.80), (0, 0, 1.146)], 1.25 * s.facts["cable"], "cable", unit)
    s.name(front, annulus=(0.066, -0.03, 1.763), panes=(0.085, -0.02, 1.737), fins=(0.035, -0.061, 1.68),
           mirror=(-0.012, 0.0, 1.655), ribs=(0.045, -0.035, 1.50), cameras=(0.039, 0.0, 1.42),
           keys=(0.021, 0.025, 1.172), light=(0.0, 0.0, 1.84), catch=(0.032, 0.0, 1.090))
    s.name(back, stop=(-0.042, 0.0, 1.283), screen=(-0.046, 0.0, 1.222), hooks=(0.0, -0.048, 1.204),
           lock=(-0.025, -0.02, 1.071), lead=(0.0, 0.0, 1.00), cable_fin=(-0.074, 0.0, 1.66),
           motor=(-0.064, 0.0, 1.742))
    s.floor(back=1.6)
    s.lamps((0.0, 0.0, 0.45), 0.85)
    s.shoot("handheld", (2000, 1660), s.camera((0.0, -3.0, 0.66), (0.0, 0.0, 0.475), 1.24), share)


def _opened(s: Scene, parent, go: float, hand: bool) -> None:
    """The shaft cut open round the spool."""
    s.put((*SHELL, *STILL, *COMPUTER), parent, cut=True)
    s.put(RISES, parent, up=go)
    s.springs(parent, go)
    end = s.facts["plug"] if hand else s.facts["throat"] + 0.001
    s.line([*s.way(go)[:-1], [0.0, 0.0, end]], s.facts["cable"], "cable", parent, "cable inside")
    if hand:
        s.put(("spool_head_tube", "spool_socket", "spool_lock", *LEAD, *GRIP[:2], *GRIP[4:]), parent, cut=True)


OPENED = -76.0  # degrees: the cut side faces the camera, turned a little so that the falls lie apart


def spool(share: float) -> None:
    s = Scene(0.75)
    f = s.facts
    low = f["low"]
    stowed, out = s.group("stowed", (-0.20, 0.0, -0.64), OPENED), s.group("out", (0.11, 0.0, -0.64), OPENED)
    _opened(s, stowed, 0.0, True)
    _opened(s, out, f["travel"], False)
    line, _ = tether(f, (0.11, 0.0, -0.64), (1.21, -0.05, 0.49))
    s.line(line, f["cable"], "cable")
    s.name(stowed, lock=(0.0, 0.029, 1.075), fixed=(0.005, 0.010, 1.072), loops=(0.005, 0.015, 0.93),
           carriage=(0.0, -0.006, low - 0.004), springs=(0.0, 0.012, 0.727), key=(0.0, -0.029, 0.6985),
           plug=(0.003, 0.0, 1.158), blades=(0.0, -0.036, 0.80))
    s.name(out, bell=(0.0, 0.012, 1.133), tenon=(0.0, 0.021, 1.095), risen=(0.0, 0.009, low + f["travel"]),
           strips=(0.0, 0.001, 0.86))
    s.name(None, leaves=line[24])
    s.floor(back=1.0)
    s.lamps((0.0, 0.0, 0.3), 0.62)
    s.shoot("spool", (2000, 1560), s.camera((0.0, -2.0, 0.42), (0.0, 0.0, 0.285), 0.80), share)


STEPS = {"turned": (60.0, 0.0), "lifted": (60.0, 0.105), "home": (0.0, 0.0)}  # the lock ring, and the unit's height


def step(name: str, share: float) -> None:
    lock, up = STEPS[name]
    s = Scene()
    base, unit = s.group("base", (0, 0, -1.0), FACING), s.group("unit", (0, 0, up - 1.0), FACING)
    s.put(SHELL, base)
    s.hand(unit, lock=lock)
    if up:
        s.line([(0, 0, s.facts["throat"] - 1.0), (0, 0, up + s.facts["plug"] - 1.0)], 1.15 * s.facts["cable"], "cable")
    s.name(unit, catch=(0.033, 0.0, 1.090), ring=(0.0, -0.031, 1.071))
    s.name(base, bell=(0.0, 0.0, 1.13), lugs=(0.022, -0.02, 1.067), cable=(0.0, 0.0, 1.155))
    s.floor(back=1.0)
    s.lamps((0.0, 0.0, 0.13), 0.42)
    s.shoot(f"step_{name}", (620, 900), s.camera((0.0, -2.0, 0.55), (0.0, 0.0, 0.135), 0.37), share)


def step_legs(share: float) -> None:
    s = Scene()
    base = s.group("base", (0, 0, s.facts["lift"]), 130.0)  # the pedal looks to the camera and to the right here
    s.put(SHELL + ("ferrule", "tip_ring"), base)
    s.legs(base)
    s.name(base, pedal=(-0.046, 0.0, 0.209))
    s.floor(back=2.0)
    s.lamps((0.0, 0.0, 0.3), 0.9)
    s.shoot("step_legs", (620, 900), s.camera((0.0, -2.6, 1.15), (0.02, 0.0, 0.22), 0.86, 3.0), share)


def inside(share: float) -> None:
    s = Scene(0.75)
    base = s.group("base", (-0.57, 0.0, 0.10), -90.0, 90.0)
    s.put(BATTERY, base, cut=True)
    _opened(s, base, 0.0, False)
    s.name(base, foot=(0.0, 0.02, 0.02), battery=(0.012, 0.011, 0.16), safety=(0.012, 0.0, 0.41),
           computer=(0.012, 0.0, 0.53), pipes=(0.0175, 0.0073, 0.60), key=(0.0, -0.029, 0.6985),
           spool=(0.005, 0.0, 0.92), blades=(0.0, 0.036, 0.80), bell=(0.0, 0.012, 1.13))
    s.floor(back=1.0)
    s.lamps((0.0, 0.0, 0.1), 0.95, 0.85)
    s.shoot("inside", (2400, 820), s.camera((0.0, -2.5, 0.75), (0.0, 0.0, 0.09), 1.30), share)


SHOTS = {"overview": overview, "handheld": handheld, "spool": spool, "inside": inside, "step_legs": step_legs,
         **{f"step_{k}": (lambda share, k=k: step(k, share)) for k in STEPS}}


# --- the film ---------------------------------------------------------------------------------------------------------

SEAT = (-0.70, 0.0)  # m: where the staff stands in the film


def _hung(f: dict, at: dict) -> tuple[list, float]:
    """The cable outside the bell at one moment of the film, and how far the carriage has risen for it."""
    lean = math.radians(at["lean"])
    axis = math.sin(lean), 0.0, math.cos(lean)
    seat = SEAT[0], SEAT[1], at["stands"]
    unit = seat[0] + at["aside"], seat[1] - 0.10 * at["aside"], seat[2] + at["up"]
    line, long = tether(f, seat, tuple(a + f["split"] * b for a, b in zip(unit, axis)), axis)
    paid = max(0.0, long - (f["plug"] - f["bell"] + 0.016))
    k = min(range(61), key=lambda i: abs(f["payout"][i] - paid))
    return line, f["travel"] * k / 60


def film_outside(share: float) -> None:
    """The whole staff from outside, a picture for every moment."""
    s = Scene()
    base, unit = s.group("base", turn=FACING), s.group("unit", turn=FACING)
    s.put(SHELL + ("ferrule", "tip_ring"), base)
    s.hand(unit)
    legs = {a: s.group(f"legs {a}", turn=FACING) for a in angles()}
    for a, parent in legs.items():
        s.legs(parent, a)
    s.floor(back=5.0)
    s.wall(260.0, 5.0)
    s.lamps((-0.1, 0.0, 1.0), 1.5)

    def pose(at: dict) -> None:
        base.location = *SEAT, at["stands"]
        for a, parent in legs.items():
            parent.location = (*SEAT, at["stands"]) if a == at["legs"] else (0.0, 0.0, -50.0)
        unit.location = SEAT[0] + at["aside"], SEAT[1] - 0.10 * at["aside"], at["stands"] + at["up"]
        unit.rotation_euler.y = math.radians(at["lean"])
        s.ring.rotation_euler.z = math.radians(at["turn"])
        if at["up"]:
            s.again = [s.line(_hung(s.facts, at)[0], 2.2 * s.facts["cable"], "cable")]

    pose(path(0))
    s.name(base, ring=(0.0, 0.0, 1.071))
    s.roll("outside", (1080, 940), s.camera((-0.13, -6.0, 1.45), (-0.13, 0.0, 0.93), 2.42, 2.6), share, pose)


def film_inside(share: float) -> None:
    """The same moments with the shaft cut open round the spool."""
    s = Scene(0.75)
    base, rises, unit = (s.group(n, turn=OPENED) for n in ("base", "rises", "unit"))
    s.put((*SHELL, *STILL, *COMPUTER), base, cut=True)
    s.put(RISES, rises)
    s.put(("spool_head_tube", "spool_socket", "spool_lock", *LEAD, *GRIP[:2], *GRIP[4:]), unit, cut=True)
    s.floor(back=1.0)
    s.lamps((SEAT[0], 0.0, 0.95), 0.62)

    def pose(at: dict) -> None:
        line, go = _hung(s.facts, at)
        base.location = *SEAT, at["stands"]
        rises.location = *SEAT, at["stands"] + go
        unit.location = SEAT[0] + at["aside"], SEAT[1] - 0.10 * at["aside"], at["stands"] + at["up"]
        unit.rotation_euler.y = math.radians(at["lean"])
        before = set(s.scene.objects)
        s.springs(base, go)
        s.line([*s.way(go)[:-1], [0.0, 0.0, s.facts["throat"] + 0.001]], s.facts["cable"], "cable", base)
        s.line(line, s.facts["cable"], "cable")
        s.again = [thing for thing in s.scene.objects if thing not in before]

    s.roll("inside", (420, 940), s.camera((SEAT[0], -2.0, 1.00), (SEAT[0], 0.0, 0.925), 0.58), share, pose)


def angles() -> list[str]:
    """The legs' angles in the film, in order."""
    return sorted({path(k)["legs"] for k in range(LAST + 1)}, key=float)


FILM = {"film_outside": film_outside, "film_inside": film_inside}


# --- putting it together ----------------------------------------------------------------------------------------------

def draw(names, share: float) -> int:
    """Blender, two scenes at a time."""
    waiting, running, bad = list(names), [], 0
    while waiting or running:
        while waiting and len(running) < 2:
            name = waiting.pop(0)
            log = WORK / f"{name}.log"
            running.append((name, log, studio.start(str(Path(__file__).resolve()), name, str(share), log=log)))
        name, log, process = running.pop(0)
        if process.wait():
            bad += 1
            print(f"Blender failed at {name}:\n{log.read_text()[-2500:]}")
    return bad


def main(argv: list[str]) -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("names", nargs="*", help=f"any of {', '.join(SHOTS)}")
    parser.add_argument("--share", type=float, default=1.0, help="of the full size")
    parser.add_argument("--words", action="store_true", help="only set the words again")
    parser.add_argument("--film", action="store_true", help="the film instead of the stills")
    asked = parser.parse_args(argv)
    names = [n for n in SHOTS if not asked.names or n in asked.names or n.split("_")[0] in asked.names]
    if asked.film:
        names, asked.names = list(FILM), ["--film"]
        (WORK / "film").mkdir(parents=True, exist_ok=True)
        (WORK / "film.json").write_text(json.dumps(phases()))
    if not asked.words:
        export(angles() if asked.film else (DOWN,))
        if draw(names, asked.share):
            return 1
    return subprocess.call([sys.executable, "-m", "cad.center_spool_words", *asked.names], cwd=HERE.parent)


if __name__ == "__main__":
    if "bpy" in sys.modules:
        wanted, scale = studio.arguments()
        (SHOTS | FILM)[wanted](float(scale))
    else:
        raise SystemExit(main(sys.argv[1:]))
