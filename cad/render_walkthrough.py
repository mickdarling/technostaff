#!/usr/bin/env python3
"""Film ``cad/renders/volume_in_a_stick_demo.mp4``: 16 seconds round the staff in a room.

    python3 cad/render_walkthrough.py                    # the whole film and three stills
    python3 cad/render_walkthrough.py --share 0.4        # a quick, small one
    python3 cad/render_walkthrough.py --frames 60 200    # only these frames, as PNG files
    needs Blender 4.2 or later, and ffmpeg

Every frame is drawn the way the staff would do it:

1. outside  the world behind the wall, drawn from the tracked eye through the edges of the picture.
            ``through_window`` works out that lens. A test holds it against ``sim.parallax.off_axis``
2. room     that flat picture as light on the wall, filmed by the camera. Anyone who stood in the light
            would shade it. The two people stand beside it, so both windows stay whole

So the depth in the film is not staged. If the first pass were drawn for the wrong eye, the window
would look bent. Paths, sizes and places are plain functions, which ``tests/test_walkthrough.py`` checks.

The light beams and the dark cones are drawn in to be seen. In clean air both are invisible. A dark
cone shows where the projectors may send nothing: it follows a head, whether or not a picture is there.
"""

from __future__ import annotations

import argparse
import json
import math
import subprocess
import sys
import tempfile
import time
from dataclasses import dataclass
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent))

from cad import studio  # noqa: E402

SIZE = 1920, 1080
FPS = 24
SECONDS = 5, 6, 5  # one entry for each shot
FRAMES = sum(SECONDS) * FPS
FILM = "volume_in_a_stick_demo.mp4"
STILLS = {"walkthrough_frame_01_room": 30, "walkthrough_frame_02_parallax_pov": 168,
          "walkthrough_frame_03_two_viewers": 342}
ARRIVES = 0.0, 0.5, 0.5  # s each caption takes to fade in. The first is there from frame 0, the film's thumbnail
CAPTIONS = (
    ("One staff turns a plain wall into a window",
     "Every frame is drawn for this camera. Three small 4K projectors, side by side"),
    ("Walk past it, and the view moves with you",
     "The wall stays flat. Its picture is redrawn for wherever your eyes are"),
    ("Two people, two walls, two exact windows",
     "Each wall has its own projector and is drawn for whoever faces it. "
     "Dark cones keep tracked eyes out of the light"),
)

Vec = tuple[float, float, float]
HALF_WIDE, HALF_LONG, CEILING = 2.25, 3.0, 2.6  # m: the room of sim/split_room.py
STAFF = (2.0, 0.0)
DOCK = 0.0209  # m the docked staff stands above the floor
SOURCE = (*STAFF, 1.650 + DOCK)  # where the light leaves
HEAD, BODY = 0.17, 0.25  # m: radius kept dark round the eyes, and half a body's width
SHOULDER = 1.48  # m
EYE = 1.62


# --- plain geometry ----------------------------------------------------------------------------------

@dataclass(frozen=True)
class Window:
    """A picture on a wall. ``a`` and ``b`` run along the wall, left to right as seen from the room."""

    wall: str
    a: float
    b: float
    low: float
    high: float

    @property
    def wide(self) -> float:
        return abs(self.b - self.a)

    @property
    def tall(self) -> float:
        return self.high - self.low

    def point(self, u: float, v: float, behind: float = 0.0) -> Vec:
        """``u`` and ``v`` from 0 to 1, from the bottom left; ``behind`` metres past the wall."""
        s, z = self.a + u * (self.b - self.a), self.low + v * self.tall
        return (s, HALF_LONG + behind, z) if self.wall == "north" else (-HALF_WIDE - behind, s, z)


WIDE = Window("north", -2.0, 2.0, 0.5, 2.3)  # three projectors side by side
FOR_A = Window("north", -1.8, 0.8, 0.7, 2.1)  # one projector
FOR_B = Window("west", -1.9, 0.7, 0.6, 2.1)  # one projector


def through_window(w: Window, eye: Vec) -> dict[str, float]:
    """The camera that sees exactly this window from ``eye``, looking straight at its wall.

    ``lens`` is in units of the picture's width. ``shift_x`` and ``shift_y`` move the frame off the axis,
    in the same units. That is how Blender describes an off-axis view.
    """
    if w.wall == "north":
        away, along = HALF_LONG - eye[1], eye[0]
    else:
        away, along = eye[0] + HALF_WIDE, eye[1]
    turned = 1.0 if w.b > w.a else -1.0
    return {"distance": away, "lens": away / w.wide,
            "shift_x": turned * (0.5 * (w.a + w.b) - along) / w.wide,
            "shift_y": (0.5 * (w.low + w.high) - eye[2]) / w.wide}


def seen_at(w: Window, eye: Vec, x: Vec) -> tuple[float, float]:
    """Where that camera puts a point behind the wall: 0 to 1 across and up the picture."""
    lens = through_window(w, eye)
    if w.wall == "north":
        ahead, right = x[1] - eye[1], x[0] - eye[0]
    else:
        ahead, right = eye[0] - x[0], x[1] - eye[1]
    return (0.5 + lens["lens"] * right / ahead - lens["shift_x"],
            0.5 + (lens["lens"] * (x[2] - eye[2]) / ahead - lens["shift_y"]) * w.wide / w.tall)


def ease(x: float) -> float:
    """0 to 1 with a soft start and stop."""
    x = min(1.0, max(0.0, x))
    return x * x * (3.0 - 2.0 * x)


def blend(a: Vec, b: Vec, t: float) -> Vec:
    return tuple(p + (q - p) * t for p, q in zip(a, b))


def shot(frame: int) -> tuple[int, float]:
    """(which shot, seconds into it)."""
    t = frame / FPS
    for n, long in enumerate(SECONDS):
        if t < long or n == len(SECONDS) - 1:
            return n, t
        t -= long


def camera(frame: int) -> tuple[Vec, Vec, float]:
    """(where the film's camera is, what it looks at, lens in mm on a 36 mm frame)."""
    n, t = shot(frame)
    if n == 0:  # from the blades and the crown back to the whole room, on a curve
        k = ease(t / SECONDS[0] * 0.94 + 0.03)
        side = math.sin(math.pi * k)
        return ((1.02 - 2.50 * k + 0.25 * side, -1.18 - 3.05 * k - 0.35 * side, 1.52 + 0.26 * k),
                blend((1.78, 0.20, 1.22), (0.28, 1.70, 1.16), k), 25.0)
    if n == 1:  # someone walks from right to left, looking at the window
        k = ease(t / SECONDS[1])
        step = 0.007 * math.sin(2 * math.pi * 1.7 * t) * math.sin(math.pi * t / SECONDS[1])
        at = blend((1.42, -1.65, EYE), (-1.42, -0.45, EYE), k)
        return (at[0], at[1], at[2] + step), blend((0.72, 3.0, 1.42), (-0.42, 3.0, 1.42), k), 24.0
    k = ease(t / SECONDS[2])
    return blend((5.05, -5.35, 4.75), (4.45, -5.75, 4.55), k), (-0.30, 0.30, 0.94), 28.0


def people(frame: int) -> dict[str, dict]:
    """Who is in the room. Angles are from north, to the left, in radians.

    Both face their window, point at it, and sidestep to their left beside their own light, never in it.
    """
    n, t = shot(frame)
    if n != 2:
        return {}
    k = ease(t / SECONDS[2])
    out = {}
    for name, w, start, way, long, body, points, lifts in (
            ("A", FOR_A, (-0.25, 0.80, EYE), (-1.0, 0.0), 0.60, 0.0, 1, 1.17),
            ("B", FOR_B, (0.40, -1.17, EYE), (0.0, -1.0), 0.60, math.pi / 2, -1, 1.375)):
        eye = (start[0] + way[0] * long * k, start[1] + way[1] * long * k, EYE)
        x, y, _ = w.point(0.5, 0.5)
        out[name] = {"eye": eye, "faces": math.atan2(eye[0] - x, y - eye[1]), "body": body, "points": points,
                     "lifts": lifts, "steps": STEPS * k, "stride": long / STEPS}
    return out


STEPS = 3  # sidesteps in the last shot


def turned(p: Vec, angle: float) -> Vec:
    c, s = math.cos(angle), math.sin(angle)
    return (c * p[0] - s * p[1], s * p[0] + c * p[1], p[2])


def limbs(who: dict) -> dict[str, list[tuple]]:
    """A plain figure without a face: part -> rods ``(angle, from, to, radius, radius, flat)``, front along +y.

    Its back must not look like its front, because the film sees both people from behind. So it has hair on the
    back of the head, a nose, shoes with toes, and an arm held out to the window.
    """
    head, body, side, high = who["faces"], who["body"], who["points"], who["lifts"]
    out = {"shirt": [], "trousers": [], "skin": [], "hair": [], "shoes": []}

    def add(part, angle, a, b, ra, rb, flat=1.0):
        out[part].append((angle, a, b, ra, rb, flat))

    # Heights add up to an eye at 1.62 m.
    add("skin", head, (0, 0.012, 1.605), (0, 0.022, 1.685), 0.068, 0.080)
    add("skin", head, (0, 0.040, 1.575), (0, 0.045, 1.60), 0.050, 0.055)
    add("skin", head, (0, 0.092, 1.648), (0, 0.112, 1.622), 0.012, 0.016)
    for s in (-1, 1):
        add("skin", head, (s * 0.080, 0.010, 1.655), (s * 0.080, 0.006, 1.625), 0.017, 0.013)
    add("hair", head, (0, -0.026, 1.615), (0, -0.002, 1.700), 0.066, 0.086)
    if side < 0:  # one of them ties it back
        add("hair", head, (0, -0.096, 1.665), (0, -0.128, 1.630), 0.030, 0.034)
        add("hair", head, (0, -0.128, 1.630), (0, -0.120, 1.470), 0.034, 0.014)
    add("skin", body, (0, -0.010, 1.42), (0, 0.004, 1.56), 0.054, 0.050)
    add("shirt", body, (0, 0.0, 1.03), (0, 0.0, 1.27), 0.143, 0.165, 0.66)
    add("shirt", body, (0, 0.0, 0.925), (0, 0.0, 1.03), 0.166, 0.145, 0.74)
    add("shirt", body, (-0.135, -0.005, 1.375), (0.135, -0.005, 1.375), 0.066, 0.066)
    add("trousers", body, (0, 0.0, 0.87), (0, 0.0, 0.91), 0.140, 0.138, 0.72)
    # A sidestep to the left: the left foot goes out in the first half, the right one follows in the second.
    n = who["steps"] % 1.0
    for s, part in ((-1, min(1.0, 2.0 * n)), (1, max(0.0, 2.0 * n - 1.0))):
        x = s * 0.090 - who["stride"] * (ease(part) - n)
        lift = 0.045 * math.sin(math.pi * part)
        hip, knee, ankle = (s * 0.072, 0.0, 0.88), (0.5 * (s * 0.080 + x), 0.030 + lift, 0.49 + 0.5 * lift), (
            x, -0.020, 0.095 + lift)
        add("trousers", body, hip, knee, 0.078, 0.059)
        add("trousers", body, knee, ankle, 0.057, 0.045)
        add("shoes", body, (x, -0.035, 0.042 + lift), (x + s * 0.012, 0.150, 0.036 + lift), 0.044, 0.038)
        if s == side:
            shoulder, elbow, wrist, tip = (s * 0.190, -0.005, 1.375), (s * 0.225, 0.190, 0.5 * high + 0.547), (
                s * 0.175, 0.440, high - 0.045), hand(who, turn=False)
        else:
            shoulder, elbow, wrist, tip = (s * 0.190, -0.005, 1.375), (s * 0.228, -0.030, 1.115), (
                s * 0.215, 0.055, 0.885), (s * 0.208, 0.080, 0.805)
        middle = tuple(a + 0.72 * (b - a) for a, b in zip(shoulder, elbow))
        add("shirt", body, shoulder, middle, 0.056, 0.050)
        add("skin", body, shoulder, elbow, 0.040, 0.038)
        add("skin", body, elbow, wrist, 0.038, 0.027)
        add("skin", body, wrist, tip, 0.032, 0.018)
    return out


def hand(who: dict, turn: bool = True) -> Vec:
    """The end of the arm that points, in the room or, without ``turn``, on the figure."""
    tip = (who["points"] * 0.150, 0.560, who["lifts"])
    if not turn:
        return tip
    x, y, z = turned(tip, who["body"])
    return (who["eye"][0] + x, who["eye"][1] + y, z)


def windows(frame: int) -> dict[str, tuple[Window, Vec]]:
    """Name -> (picture, the eye it is drawn for)."""
    if shot(frame)[0] < 2:
        return {"wide": (WIDE, camera(frame)[0])}
    who = people(frame)
    return {"A": (FOR_A, who["A"]["eye"]), "B": (FOR_B, who["B"]["eye"])}


def pixels(w: Window) -> tuple[int, int]:
    """Size of a wall picture: 600 pixels a metre, about what a Gen 2 projector gives at 3.5 m on this wall."""
    return 2 * round(300 * w.wide), 2 * round(300 * w.tall)


def staff_items() -> dict[str, tuple]:
    """The legless staff with its blades, in its dock, without what cannot be seen."""
    from cad import assembly as asm

    hidden = {"cells", "battery_sleds", "safety_sled", "relay", "compute_sled", "processor", "accelerator",
              "contact_board", "dock_contacts", "heat_pipes", "low_bearing", "top_bearing", "camera_board"}
    return {i: (i, None, "spine", None) for i in asm.legless("spine") + asm.DOCK if i not in hidden}


# --- the world outside, inside Blender -----------------------------------------------------------------

def _noise(x, y, seed: int):
    """Smooth random hills between 0 and 1, one per unit."""
    import numpy as np

    table = np.random.default_rng(seed).random((256, 256))
    i, j = np.floor(x).astype(int), np.floor(y).astype(int)
    u, v = x - i, y - j
    u, v = u * u * u * (u * (6 * u - 15) + 10), v * v * v * (v * (6 * v - 15) + 10)

    def at(a, b):
        return table[a % 256, b % 256]

    return ((1 - u) * (1 - v) * at(i, j) + u * (1 - v) * at(i + 1, j)
            + (1 - u) * v * at(i, j + 1) + u * v * at(i + 1, j + 1))


def _layers(x, y, seed: int, count: int, ridged: bool = False):
    """Noise on noise. ``ridged`` folds it into crests."""
    total, size, weight = 0.0, 1.0, 1.0
    out = 0.0
    for n in range(count):
        a = _noise(x * size + 17.3 * n, y * size - 9.1 * n, seed + n)
        if ridged:
            a = (1.0 - abs(2.0 * a - 1.0)) ** 2 * weight
            weight = (a * 1.6).clip(0.0, 1.0)
            out = out + a * 0.52**n
        else:
            out = out + a * 0.5**n
        total += 0.52**n if ridged else 0.5**n
        size *= 2.03
    return out / total


LAKE = -46.0  # m


def ground(x, y):
    """Height of the land in metres: a slope down to a lake, then hills to the west and high peaks to the north."""
    import numpy as np

    r, way = np.hypot(x, y), np.arctan2(y, x)  # way: 90 degrees is north, 180 west
    rough = _layers(x / 60.0, y / 60.0, 5, 6)
    near = -1.6 - (r - 6.0).clip(0) * 0.30 + 9.0 * (rough - 0.5) * (r / 60.0).clip(0, 1)
    near = np.maximum(near, LAKE - 8.0)
    north = np.exp(-(((np.degrees(way) - 88.0) / 42.0) ** 4))
    crest = _layers(x / 2600.0 + 3.7, y / 2600.0 + 1.2, 50, 10, True)
    soft = _layers(x / 900.0, y / 900.0, 80, 8)
    shore = 950.0 + 260.0 * (_layers(x / 500.0, y / 500.0, 23, 3) - 0.5)
    rise = ((r - shore) / 3800.0).clip(0, 1.25)
    far = LAKE - 6.0 + rise**0.9 * (north * (1230.0 * crest - 30.0) + (1 - north) * (620.0 * soft + 20.0))
    far = far + 26.0 * soft * (rise * 12).clip(0, 1)
    mix = ((r - 300.0) / 400.0).clip(0, 1)
    return near * (1 - mix) + far * mix


def _mesh(name: str, verts, faces, material, smooth: bool = True):
    import bpy

    made = bpy.data.meshes.new(name)
    made.from_pydata(verts, [], faces)
    made.materials.append(material)
    if smooth:
        made.shade_smooth()
    thing = bpy.data.objects.new(name, made)
    bpy.context.scene.collection.objects.link(thing)
    return thing


def _box(name: str, low: Vec, high: Vec, material, soft: float = 0.0):
    import bpy

    x, y, z = ((min(a, b), max(a, b)) for a, b in zip(low, high))
    verts = [(p, q, r) for p in x for q in y for r in z]
    sides = [(0, 1, 3, 2), (4, 6, 7, 5), (0, 4, 5, 1), (2, 3, 7, 6), (0, 2, 6, 4), (1, 5, 7, 3)]
    thing = _mesh(name, verts, sides, material, False)
    if soft:
        bevel = thing.modifiers.new("soft", "BEVEL")
        bevel.width, bevel.segments = soft, 4
        thing.data.shade_smooth()
        weighted = thing.modifiers.new("even", "WEIGHTED_NORMAL")
        weighted.keep_sharp = True
    return bpy.data.objects[thing.name]


class Nodes:
    """Short names for wiring a material."""

    def __init__(self, tree):
        self.tree = tree

    def add(self, kind: str, **settings):
        node = self.tree.nodes.new("ShaderNode" + kind)
        for name, value in settings.items():
            setattr(node, name, value)
        return node

    def put(self, socket, value) -> None:
        if hasattr(value, "links"):
            self.tree.links.new(value, socket)
        elif value is not None:
            socket.default_value = value

    def math(self, kind: str, *values, clamp: bool = False):
        node = self.add("Math", operation=kind, use_clamp=clamp)
        for socket, value in zip(node.inputs, values):
            self.put(socket, value)
        return node.outputs[0]

    def vector(self, kind: str, *values, scalar: bool = False):
        node = self.add("VectorMath", operation=kind)
        for socket, value in zip(node.inputs, values):
            self.put(socket, value)
        return node.outputs["Value" if scalar else "Vector"]

    def ramp(self, value, low: float, high: float):
        """0 below ``low``, 1 above ``high``, smooth between."""
        node = self.add("MapRange", interpolation_type="SMOOTHSTEP")
        for socket, v in zip(node.inputs, (value, low, high, 0.0, 1.0)):
            self.put(socket, v)
        return node.outputs[0]

    def mix(self, share, a, b):
        node = self.add("Mix", data_type="RGBA")
        self.put(node.inputs["Factor"], share)
        for socket, value in ((node.inputs[6], a), (node.inputs[7], b)):
            self.put(socket, value if hasattr(value, "links") else (*value, 1.0))
        return node.outputs[2]

    def noise(self, scale: float, detail: float = 4.0, place=None, stretch: Vec | None = None):
        node = self.add("TexNoise")
        if stretch:
            place = self.vector("MULTIPLY", place, stretch)
        self.put(node.inputs["Vector"], place)
        node.inputs["Scale"].default_value, node.inputs["Detail"].default_value = scale, detail
        return node.outputs["Fac" if "Fac" in node.outputs else 0]

    def place(self, kind: str = "Object"):
        return self.add("TexCoord").outputs[kind]


SKY_LOW, SKY_HIGH, SUNSET = (0.42, 0.58, 0.80), (0.055, 0.17, 0.50), (0.80, 0.43, 0.21)


def _haze(material, reach: float = 21000.0) -> None:
    """Far things fade into the sky."""
    n = Nodes(material.node_tree)
    out = next(x for x in n.tree.nodes if x.type == "OUTPUT_MATERIAL")
    body = out.inputs["Surface"].links[0].from_socket
    far = n.add("CameraData").outputs["View Distance"]
    share = n.math("SUBTRACT", 1.0, n.math("EXPONENT", n.math("DIVIDE", far, -reach)))
    air = n.add("Emission")
    air.inputs["Color"].default_value = (0.40, 0.55, 0.78, 1.0)
    both = n.add("MixShader")
    for socket, value in zip(both.inputs, (share, body, air.outputs[0])):
        n.put(socket, value)
    n.put(out.inputs["Surface"], both.outputs[0])


def planks(name: str, light, deep, wide: float, long: float, rough: float, along: str = "y"):
    """Boards with their own shade each and a fine grain."""
    made = studio.paint(name, light, rough)
    n = Nodes(made.node_tree)
    split = n.add("SeparateXYZ")
    n.put(split.inputs[0], n.place())
    x, y = (split.outputs[0], split.outputs[1]) if along == "y" else (split.outputs[1], split.outputs[0])
    row = n.math("DIVIDE", x, wide)
    each = n.math("FLOOR", row)
    shift = n.math("FRACT", n.math("MULTIPLY", n.math("SINE", n.math("MULTIPLY", each, 127.1)), 437.5))
    end = n.math("ADD", n.math("DIVIDE", y, long), shift)
    board = n.add("CombineXYZ")
    n.put(board.inputs[0], each)
    n.put(board.inputs[1], n.math("FLOOR", end))
    white = n.add("TexWhiteNoise", noise_dimensions="3D")
    n.put(white.inputs["Vector"], board.outputs[0])
    stretch = (24.0, 1.6, 1.0) if along == "y" else (1.6, 24.0, 1.0)
    grain = n.noise(2.4, 5.0, n.vector("ADD", n.place(), n.vector("SCALE", white.outputs["Color"], (0, 0, 0))),
                    stretch)
    shade = n.math("ADD", n.math("MULTIPLY", white.outputs["Value"], 0.55), n.math("MULTIPLY", grain, 0.45))
    colour = n.mix(shade, light, deep)
    edge = n.math("MINIMUM", n.math("PINGPONG", row, 0.5), n.math("MULTIPLY", n.math("PINGPONG", end, 0.5),
                                                                  long / wide))
    gap = n.ramp(edge, 0.008, 0.022)
    colour = n.mix(gap, tuple(0.25 * c for c in deep), colour)
    n.put(n.tree.nodes["Principled BSDF"].inputs["Base Color"], colour)
    return made


def build_outside(scene, shown: tuple[Window, ...]) -> None:
    """Terrace, trees, lake and mountains, all behind the walls of the room."""
    import bpy
    import numpy as np

    scene.world.use_nodes = True
    n = Nodes(scene.world.node_tree)
    split = n.add("SeparateXYZ")
    n.put(split.inputs[0], n.place("Generated"))
    up = split.outputs[2]
    blue = n.mix(n.math("POWER", n.math("MULTIPLY", up, 2.6, clamp=True), 0.62), SKY_LOW, SKY_HIGH)
    west = n.math("MULTIPLY", n.ramp(n.math("MULTIPLY", split.outputs[0], -1.0), 0.45, 1.0),
                  n.math("SUBTRACT", 1.0, n.ramp(up, 0.0, 0.30)))
    blue = n.mix(n.math("MULTIPLY", west, 0.85), blue, SUNSET)
    streaks = n.noise(2.1, 7.0, n.place("Generated"), (1.0, 1.0, 5.5))
    cloud = n.math("MULTIPLY", n.ramp(streaks, 0.56, 0.80), n.ramp(up, 0.05, 0.16))
    colour = n.mix(n.math("MULTIPLY", cloud, 0.65), blue, (0.95, 0.93, 0.92))
    node = n.tree.nodes["Background"]
    n.put(node.inputs["Color"], colour)
    node.inputs["Strength"].default_value = 1.0

    sun = bpy.data.objects.new("sun", bpy.data.lights.new("sun", "SUN"))
    sun.data.energy, sun.data.color, sun.data.angle = 5.2, (1.0, 0.84, 0.64), math.radians(1.2)
    sun.rotation_euler = (math.radians(62.0), 0.0, math.radians(-128.0))  # low in the west-south-west
    scene.collection.objects.link(sun)

    # Land, finer near the house.
    ways, steps = 1300, 620
    way = np.radians(np.linspace(-6.0, 236.0, ways))
    far = 6.4 * (9500.0 / 6.4) ** np.linspace(0.0, 1.0, steps)
    a, r = np.meshgrid(way, far)
    x, y = r * np.cos(a), r * np.sin(a)
    z = ground(x, y)
    verts = np.stack([x, y, z], -1).reshape(-1, 3)
    i = (np.arange(steps - 1)[:, None] * ways + np.arange(ways - 1)[None, :]).ravel()
    faces = np.stack([i, i + 1, i + ways + 1, i + ways], -1)
    land = bpy.data.meshes.new("land")
    land.vertices.add(len(verts))
    land.vertices.foreach_set("co", verts.astype("f4").ravel())
    land.loops.add(4 * len(faces))
    land.loops.foreach_set("vertex_index", faces.astype("i4").ravel())
    land.polygons.add(len(faces))
    land.polygons.foreach_set("loop_start", (4 * np.arange(len(faces))).astype("i4"))
    land.update(calc_edges=True)
    land.shade_smooth()
    earth = studio.paint("earth", (0.06, 0.09, 0.035), 0.95)
    n = Nodes(earth.node_tree)
    geo = n.add("NewGeometry")
    at, tilt = n.add("SeparateXYZ"), n.add("SeparateXYZ")
    n.put(at.inputs[0], geo.outputs["Position"])
    n.put(tilt.inputs[0], geo.outputs["Normal"])
    blotch = n.noise(0.004, 9.0, geo.outputs["Position"])
    fine = n.noise(0.045, 6.0, geo.outputs["Position"])
    woods = n.mix(n.ramp(fine, 0.35, 0.65), (0.018, 0.038, 0.020), (0.055, 0.085, 0.032))
    meadow = n.mix(n.ramp(fine, 0.3, 0.7), (0.10, 0.13, 0.045), (0.17, 0.17, 0.07))
    green = n.mix(n.ramp(blotch, 0.50, 0.60), woods, meadow)
    stone = n.mix(fine, (0.115, 0.108, 0.112), (0.30, 0.285, 0.28))
    high = n.math("ADD", at.outputs[2], n.math("MULTIPLY", n.math("SUBTRACT", blotch, 0.5), 420.0))
    rock = n.math("MAXIMUM", n.ramp(high, 170.0, 290.0), n.ramp(tilt.outputs[2], 0.80, 0.66))
    colour = n.mix(rock, green, stone)
    snow = n.math("MULTIPLY", n.ramp(high, 260.0, 420.0), n.ramp(tilt.outputs[2], 0.50, 0.72))
    colour = n.mix(snow, colour, (0.86, 0.89, 0.94))
    n.put(n.tree.nodes["Principled BSDF"].inputs["Base Color"], colour)
    _haze(earth)
    land.materials.append(earth)
    scene.collection.objects.link(bpy.data.objects.new("land", land))

    water = studio.paint("water", (0.010, 0.035, 0.050), 0.045)
    n = Nodes(water.node_tree)
    bump = n.add("Bump")
    bump.inputs["Strength"].default_value, bump.inputs["Distance"].default_value = 0.10, 0.4
    n.put(bump.inputs["Height"], n.noise(0.10, 5.0, n.add("NewGeometry").outputs["Position"], (1.0, 0.35, 1.0)))
    n.put(n.tree.nodes["Principled BSDF"].inputs["Normal"], bump.outputs[0])
    _haze(water)
    bpy.ops.mesh.primitive_circle_add(vertices=96, radius=2400.0, fill_type="NGON", location=(0, 0, LAKE))
    bpy.context.object.data.materials.append(water)

    # Pines: a few shapes, many copies.
    needles = studio.paint("needles", (0.022, 0.050, 0.024), 0.9)
    n = Nodes(needles.node_tree)
    tone = n.add("ObjectInfo").outputs["Random"]
    n.put(n.tree.nodes["Principled BSDF"].inputs["Base Color"],
          n.mix(tone, (0.012, 0.034, 0.018), (0.045, 0.080, 0.030)))
    _haze(needles)
    bark = studio.paint("bark", (0.10, 0.06, 0.04), 0.95)
    kinds = [_pine(k, needles, bark) for k in range(5)]
    luck = np.random.default_rng(3)
    grove = bpy.data.collections.new("trees")
    scene.collection.children.link(grove)
    # Distance, compass (90 is north) and height. Those close by are placed by hand, to leave the view open.
    near = [(15.0, 121.0, 9.6), (12.5, 128.0, 7.4), (18.0, 58.0, 10.8), (14.5, 49.0, 8.0), (27.0, 83.0, 9.8),
            (24.0, 104.0, 8.6), (13.5, 153.0, 8.4), (17.0, 160.0, 10.4), (16.0, 203.0, 9.6), (26.0, 176.0, 9.2),
            (13.0, 214.0, 7.6)]
    count = 3000
    spread = [(34.0 * (290.0 / 34.0) ** luck.random(), luck.uniform(25.0, 226.0), luck.uniform(6.0, 11.5))
              for _ in range(count)]
    clump = _noise(np.array([r * math.cos(math.radians(w)) / 22.0 for r, w, _ in spread]) + 40,
                   np.array([r * math.sin(math.radians(w)) / 22.0 for r, w, _ in spread]) + 40, 61)
    keep = near + [s for s, c in zip(spread, clump) if c > 0.46 or s[0] > 120.0]
    spots = np.array([(r * math.cos(math.radians(w)), r * math.sin(math.radians(w))) for r, w, _ in keep])
    for (px, py), pz, (_, _, tall) in zip(spots, ground(spots[:, 0], spots[:, 1]), keep):
        if pz < LAKE + 0.6:
            continue
        copy = bpy.data.objects.new("pine", kinds[luck.integers(len(kinds))])
        copy.location = (px, py, pz - 0.2)
        copy.scale = (tall * luck.uniform(0.85, 1.1), tall * luck.uniform(0.85, 1.1), tall)
        copy.rotation_euler.z = luck.uniform(0.0, 6.28)
        grove.objects.link(copy)

    _terrace(shown)


def _pine(seed: int, needles, bark):
    """A conifer one metre tall: rings of drooping boughs."""
    import bpy
    import numpy as np

    luck = np.random.default_rng(100 + seed)
    verts, faces, looks = [], [], []
    rows = 15
    for k in range(rows):
        t = k / (rows - 1)
        z, reach = 0.14 + 0.83 * t, 0.185 * (1.0 - t) ** 0.85 + 0.012
        points = 13
        top = len(verts)
        verts.append((0.0, 0.0, z + 0.085 * (1.05 - 0.6 * t)))
        for j in range(2 * points):
            turn = math.pi * j / points + luck.uniform(-0.10, 0.10) + k
            out = reach * (luck.uniform(0.85, 1.12) if j % 2 == 0 else luck.uniform(0.42, 0.60))
            verts.append((out * math.cos(turn), out * math.sin(turn),
                          z - (0.050 if j % 2 == 0 else 0.004) * (1.2 - t) + luck.uniform(-0.008, 0.008)))
        for j in range(2 * points):
            faces.append((top, top + 1 + j, top + 1 + (j + 1) % (2 * points)))
            looks.append(0)
    foot = len(verts)
    for z, wide in ((0.0, 0.016), (0.9, 0.003)):
        verts += [(wide * math.cos(a), wide * math.sin(a), z) for a in np.linspace(0, 2 * math.pi, 7)[:-1]]
    for j in range(6):
        faces.append((foot + j, foot + (j + 1) % 6, foot + 6 + (j + 1) % 6, foot + 6 + j))
        looks.append(1)
    made = bpy.data.meshes.new(f"pine{seed}")
    made.from_pydata(verts, [], faces)
    made.materials.append(needles)
    made.materials.append(bark)
    made.polygons.foreach_set("material_index", looks)
    return made


DECK, RAIL = 4.2, 1.02  # m the terrace reaches past the wall, and the height of its rail


def _terrace(shown: tuple[Window, ...]) -> None:
    """What stands close behind the wall. Near things are what make a change of place plain to see."""
    import bpy

    wood = planks("deck", (0.40, 0.27, 0.16), (0.24, 0.15, 0.085), 0.145, 2.6, 0.6, "y")
    black = studio.paint("frame", (0.018, 0.019, 0.021), 0.35, 0.6)
    oak = studio.paint("oak", (0.46, 0.31, 0.18), 0.5)
    stone = studio.paint("pot", (0.55, 0.53, 0.50), 0.8)
    cloth = studio.paint("cushion", (0.70, 0.66, 0.58), 0.95)
    accent = studio.paint("accent", (0.62, 0.17, 0.06), 0.9)
    leaves = studio.paint("leaves", (0.055, 0.115, 0.035), 0.7)
    n0, w0 = HALF_LONG + 0.02, -HALF_WIDE - 0.02
    n1, w1 = HALF_LONG + DECK, -HALF_WIDE - DECK
    _box("deck_north", (w1, n0, -0.12), (5.2, n1, -0.02), wood)
    _box("deck_west", (w1, -5.0, -0.12), (w0, n0, -0.02), wood)
    # Rail: posts, a flat handrail and five thin cables, along the outer edge.
    rows = [((w1 + 0.05, n1 - 0.05), (5.2, n1 - 0.05)), ((w1 + 0.05, -5.0), (w1 + 0.05, n1 - 0.05))]
    for (x0, y0), (x1, y1) in rows:
        long = math.hypot(x1 - x0, y1 - y0)
        for k in range(round(long / 1.4) + 1):
            s = k / round(long / 1.4)
            x, y = x0 + s * (x1 - x0), y0 + s * (y1 - y0)
            _box("post", (x - 0.02, y - 0.02, -0.02), (x + 0.02, y + 0.02, RAIL), black)
        _box("rail", (x0 - 0.035, y0 - 0.035, RAIL), (x1 + 0.035, y1 + 0.035, RAIL + 0.04), oak)
        for k in range(5):
            z = 0.14 + 0.17 * k
            _box("cable", (x0 - 0.004, y0 - 0.004, z), (x1 + 0.004, y1 + 0.004, z + 0.008), black)
    # Pergola: oak posts and beams.
    for x in (-3.9, -1.05, 1.8, 4.6):
        _box("column", (x - 0.075, HALF_LONG + 2.45, -0.02), (x + 0.075, HALF_LONG + 2.60, 2.62), oak, 0.006)
        _box("beam", (x - 0.05, n0, 2.62), (x + 0.05, HALF_LONG + 3.1, 2.80), oak)
    _box("lintel", (-4.7, HALF_LONG + 2.44, 2.80), (5.2, HALF_LONG + 2.61, 2.98), oak)
    for y in (-3.6, -0.55, 2.4):
        _box("column", (-HALF_WIDE - 2.60, y - 0.075, -0.02), (-HALF_WIDE - 2.45, y + 0.075, 2.62), oak, 0.006)
        _box("beam", (-HALF_WIDE - 3.1, y - 0.05, 2.62), (w0, y + 0.05, 2.80), oak)
    _box("lintel", (-HALF_WIDE - 2.61, -5.0, 2.80), (-HALF_WIDE - 2.44, 3.9, 2.98), oak)
    # Seats, a table and planters, one set on each side.
    _chair((-0.75, HALF_LONG + 1.55), math.radians(200.0), oak, cloth, accent)
    _chair((0.55, HALF_LONG + 1.75), math.radians(158.0), oak, cloth, None)
    _chair((-HALF_WIDE - 1.60, -0.35), math.radians(275.0), oak, cloth, accent)
    for x, y in ((-0.12, HALF_LONG + 1.35), (-HALF_WIDE - 1.30, -1.25)):
        bpy.ops.mesh.primitive_cylinder_add(vertices=64, radius=0.23, depth=0.035, location=(x, y, 0.45))
        bpy.context.object.data.materials.append(black)
        bpy.ops.mesh.primitive_cylinder_add(vertices=24, radius=0.02, depth=0.45, location=(x, y, 0.21))
        bpy.context.object.data.materials.append(black)
        bpy.ops.mesh.primitive_cone_add(vertices=48, radius1=0.045, radius2=0.075, depth=0.20,
                                        location=(x + 0.04, y, 0.565))
        bpy.context.object.data.materials.append(accent)
    for k, (x, y, tall) in enumerate(((1.45, HALF_LONG + 0.75, 1.05), (-1.80, HALF_LONG + 0.95, 1.30),
                                      (3.0, HALF_LONG + 1.4, 1.2), (-HALF_WIDE - 0.80, 0.18, 1.10),
                                      (-HALF_WIDE - 0.95, -2.35, 1.25))):
        _box("planter", (x - 0.17, y - 0.17, -0.02), (x + 0.17, y + 0.17, 0.42), stone, 0.012)
        _tuft((x, y, 0.40), tall, leaves, 40 + k)
    # Each window has a frame behind it: a deep oak lining and dark bars.
    for w in shown:
        _lining(w, oak, black)


def _lining(w: Window, oak, black, deep: float = 0.20) -> None:
    lo, hi = min(w.a, w.b), max(w.a, w.b)

    def slab(s0, s1, z0, z1, d0, d1, material):
        if w.wall == "north":
            _box("lining", (s0, HALF_LONG + d0, z0), (s1, HALF_LONG + d1, z1), material)
        else:
            _box("lining", (-HALF_WIDE - d1, s0, z0), (-HALF_WIDE - d0, s1, z1), material)

    e = 0.03
    slab(lo - e, lo, w.low - e, w.high + e, 0.001, deep, oak)
    slab(hi, hi + e, w.low - e, w.high + e, 0.001, deep, oak)
    slab(lo - e, hi + e, w.low - e, w.low, 0.001, deep, oak)
    slab(lo - e, hi + e, w.high, w.high + e, 0.001, deep, oak)
    panes = 3 if w.wide > 3.0 else 2
    for k in range(panes + 1):
        s = lo + (hi - lo) * k / panes
        slab(s - 0.022, s + 0.022, w.low, w.high, deep - 0.05, deep - 0.005, black)
    slab(lo, hi, w.low, w.low + 0.03, deep - 0.05, deep - 0.005, black)
    slab(lo, hi, w.high - 0.03, w.high, deep - 0.05, deep - 0.005, black)


def _chair(at, turn: float, frame, cloth, pillow) -> None:
    """A low lounge chair."""
    from mathutils import Matrix

    spot = Matrix.Translation((*at, 0.0)) @ Matrix.Rotation(turn, 4, "Z")
    parts = [_box("leg", (s * 0.30 - 0.02, -0.34, -0.02), (s * 0.30 + 0.02, 0.34, 0.03), frame) for s in (-1, 1)]
    for s in (-1, 1):
        parts += [_box("leg", (s * 0.30 - 0.02, y - 0.02, 0.0), (s * 0.30 + 0.02, y + 0.02, 0.56), frame)
                  for y in (-0.32, 0.32)]
        parts.append(_box("arm", (s * 0.30 - 0.035, -0.36, 0.56), (s * 0.30 + 0.035, 0.36, 0.59), frame, 0.008))
    parts.append(_box("seat", (-0.27, -0.32, 0.27), (0.27, 0.33, 0.42), cloth, 0.04))
    back = _box("back", (-0.27, -0.07, 0.0), (0.27, 0.07, 0.52), cloth, 0.04)
    back.matrix_world = Matrix.Translation((0.0, -0.33, 0.38)) @ Matrix.Rotation(math.radians(14.0), 4, "X")
    parts.append(back)
    if pillow:
        cushion = _box("pillow", (-0.19, -0.05, 0.0), (0.19, 0.05, 0.30), pillow, 0.045)
        lean = Matrix.Rotation(math.radians(18.0), 4, "X")
        cushion.matrix_world = Matrix.Translation((0.03, -0.19, 0.42)) @ lean
        parts.append(cushion)
    for p in parts:
        p.matrix_world = spot @ p.matrix_world


def _tuft(at: Vec, tall: float, material, seed: int, blades: int = 150):
    """Long arching leaves from one spot."""
    import numpy as np

    luck = np.random.default_rng(seed)
    verts, faces = [], []
    for _ in range(blades):
        way, lean = luck.uniform(0, 2 * math.pi), luck.uniform(0.10, 0.55) * tall
        high, wide = tall * luck.uniform(0.65, 1.0), luck.uniform(0.005, 0.010)
        cx, cy = 0.09 * luck.normal(), 0.09 * luck.normal()
        c, s = math.cos(way), math.sin(way)
        first = len(verts)
        for k in range(7):
            t = k / 6
            out, z = lean * t**2.1, high * (t - 0.30 * t**3)
            half = wide * (1.0 - t) ** 0.6
            x, y = at[0] + cx + out * c, at[1] + cy + out * s
            verts += [(x - half * s, y + half * c, at[2] + z), (x + half * s, y - half * c, at[2] + z)]
        faces += [(first + 2 * k, first + 2 * k + 1, first + 2 * k + 3, first + 2 * k + 2) for k in range(6)]
    return _mesh("tuft", verts, faces, material)


def draw_outside(folder: Path, frames: list[int], share: float) -> None:
    """First pass: ``<window>_<frame>.png`` for each frame."""
    import bpy

    scene = studio.fresh()
    shown = tuple({w: None for f in frames for w, _ in windows(f).values()})
    build_outside(scene, shown)
    eye = studio.add_camera(scene)
    eye.data.sensor_fit, eye.data.sensor_width = "HORIZONTAL", 36.0
    eye.data.clip_end = 30000.0
    studio.eevee(scene, 24) if OUTSIDE_BY == "eevee" else studio.cycles(scene, 40)
    scene.render.use_persistent_data = True
    scene.view_settings.look = "AgX - Medium High Contrast"
    scene.view_settings.exposure = 0.15
    scene.render.image_settings.file_format = "PNG"
    scene.render.image_settings.compression = 15
    for f in frames:
        for name, (w, at) in windows(f).items():
            got = through_window(w, at)
            eye.location = at
            eye.rotation_euler = (math.pi / 2, 0.0, 0.0 if w.wall == "north" else math.pi / 2)
            eye.data.lens = 36.0 * got["lens"]
            eye.data.shift_x, eye.data.shift_y = got["shift_x"], got["shift_y"]
            eye.data.clip_start = 0.98 * got["distance"]
            scene.render.resolution_x, scene.render.resolution_y = pixels(w)
            scene.render.resolution_percentage = round(100 * share)
            scene.render.filepath = str(folder / f"{name}_{f:04d}.png")
            bpy.ops.render.render(write_still=True)


OUTSIDE_BY = "eevee"


# --- the room, inside Blender ----------------------------------------------------------------------------

class Person:
    """One of the two figures of ``limbs``. Rebuilt for each frame, since it walks."""

    def __init__(self, name: str, colour, hair):
        import bpy

        looks = {"shirt": (colour, 0.8), "trousers": (tuple(0.30 * c + 0.012 for c in colour), 0.85),
                 "skin": ((0.60, 0.47, 0.38), 0.55), "hair": (hair, 0.5),
                 "shoes": ((0.66, 0.65, 0.63), 0.6)}
        self.things = {}
        for part, (paint, rough) in looks.items():
            mesh = bpy.data.meshes.new(f"{name} {part}")
            mesh.materials.append(studio.paint(f"{name} {part}", paint, rough))
            thing = self.things[part] = bpy.data.objects.new(f"{name} {part}", mesh)
            bpy.context.scene.collection.objects.link(thing)
            joined = thing.modifiers.new("one skin", "REMESH")
            joined.mode, joined.use_smooth_shade = "VOXEL", True
            joined.voxel_size = 0.007 if part in ("skin", "hair") else 0.010
            soft = thing.modifiers.new("soft", "SMOOTH")
            soft.factor, soft.iterations = 0.5, 3 if part in ("skin", "hair") else 6

    def hide(self, hidden: bool) -> None:
        for thing in self.things.values():
            thing.hide_render = hidden

    def pose(self, who: dict) -> None:
        for part, rods in limbs(who).items():
            verts, polygons = [], []
            for rod in rods:
                self._rod(verts, polygons, *rod)
            mesh = self.things[part].data
            mesh.clear_geometry()
            mesh.from_pydata(verts, [], polygons)
            self.things[part].location = (*who["eye"][:2], 0.0)

    @staticmethod
    def _rod(verts, polygons, angle, a, b, ra, rb, flat, steps=10, round_=14) -> None:
        """A rounded, tapered rod from ``a`` to ``b``, thinned front to back by ``flat``, then turned."""
        from mathutils import Vector

        a, b = Vector(a), Vector(b)
        way = (b - a).normalized() if (b - a).length > 1e-6 else Vector((0, 0, 1))
        side = way.cross(Vector((0, 1, 0)))
        side = side.normalized() if side.length > 1e-3 else Vector((1, 0, 0))
        front = way.cross(side)
        first, rings = len(verts), []
        for k in range(steps + 1):
            up = -math.pi / 2 + math.pi * k / steps
            centre, r = (a, ra) if up < 0 else (b, rb)
            rings.append((centre + way * r * math.sin(up), r * max(1e-4, math.cos(up))))
        for c, r in rings:
            for j in range(round_):
                t = 2 * math.pi * j / round_
                verts.append(turned(c + side * r * math.cos(t) + front * r * flat * math.sin(t), angle))
        for k in range(len(rings) - 1):
            for j in range(round_):
                p, q = first + k * round_ + j, first + k * round_ + (j + 1) % round_
                polygons.append((p, q, q + round_, p + round_))
        polygons.append(tuple(first + j for j in reversed(range(round_))))
        polygons.append(tuple(first + (len(rings) - 1) * round_ + j for j in range(round_)))


class Picture:
    """The light on one wall: a flat picture, dark wherever a person is in its way."""

    def __init__(self, name: str, w: Window, count: int):
        import bpy

        self.name, self.w = name, w
        corners = [w.point(u, v, -0.002) for u, v in ((0, 0), (1, 0), (1, 1), (0, 1))]
        made = studio.paint(f"picture_{name}", WALL, 0.92)
        self.thing = _mesh(f"picture_{name}", corners, [(0, 1, 2, 3)], made, False)
        layer = self.thing.data.uv_layers.new(name="flat")
        for loop, uv in zip(layer.data, ((0, 0), (1, 0), (1, 1), (0, 1))):
            loop.uv = uv
        n = Nodes(made.node_tree)
        self.image = n.add("TexImage", extension="EXTEND", interpolation="Cubic")
        at = n.add("UVMap", uv_map="flat").outputs[0]
        n.put(self.image.inputs["Vector"], at)
        split = n.add("SeparateXYZ")
        n.put(split.inputs[0], at)
        light = n.math("MULTIPLY", *(n.ramp(n.math("MULTIPLY", n.math("PINGPONG", split.outputs[k], 0.5), size),
                                            0.0, 0.012) for k, size in ((0, w.wide), (1, w.tall))))
        self.eyes = []
        for _ in range(count):
            light = n.math("MULTIPLY", light, self._clear(n))
        glow = n.tree.nodes["Principled BSDF"]
        n.put(glow.inputs["Emission Color"], self.image.outputs["Color"])
        n.put(glow.inputs["Emission Strength"], n.math("MULTIPLY", light, PICTURE))
        self.bpy = bpy

    def _clear(self, n: Nodes):
        """1 where the way from the staff is free, 0 behind one person's head or body."""
        eye = n.add("CombineXYZ")
        self.eyes.append(eye)
        spot = n.add("NewGeometry").outputs["Position"]
        ray = n.vector("NORMALIZE", n.vector("SUBTRACT", spot, SOURCE))
        to = n.vector("SUBTRACT", eye.outputs[0], SOURCE)
        miss = n.vector("LENGTH", n.vector("CROSS_PRODUCT", to, ray), scalar=True)
        head = n.ramp(miss, HEAD, HEAD + 0.02)
        # The body: an upright post under the head. Only the way from above counts, then the height there.
        flat = n.vector("MULTIPLY", n.vector("SUBTRACT", spot, SOURCE), (1.0, 1.0, 0.0))
        along = n.vector("NORMALIZE", flat)
        level = n.vector("MULTIPLY", to, (1.0, 1.0, 0.0))
        aside = n.vector("LENGTH", n.vector("CROSS_PRODUCT", level, along), scalar=True)
        share = n.math("DIVIDE", n.vector("DOT_PRODUCT", level, along, scalar=True),
                       n.vector("LENGTH", flat, scalar=True))
        rise = n.add("SeparateXYZ")
        n.put(rise.inputs[0], n.vector("SUBTRACT", spot, SOURCE))
        height = n.math("ADD", SOURCE[2], n.math("MULTIPLY", rise.outputs[2], share))
        above = n.math("MAXIMUM", n.math("SUBTRACT", height, SHOULDER - BODY), 0.0)  # round at the shoulders
        gap = n.math("SQRT", n.math("ADD", n.math("MULTIPLY", aside, aside), n.math("MULTIPLY", above, above)))
        return n.math("MULTIPLY", head, n.ramp(gap, BODY, BODY + 0.02))

    def show(self, folder: Path, frame: int, eyes: list[Vec]) -> None:
        old = self.image.image
        self.image.image = self.bpy.data.images.load(str(folder / f"{self.name}_{frame:04d}.png"))
        if old:
            self.bpy.data.images.remove(old)
        for node, eye in zip(self.eyes, eyes):
            for socket, value in zip(node.inputs, eye):
                socket.default_value = value


WALL = (0.70, 0.69, 0.67)
PICTURE = 1.9  # brightness of the light on the wall
BLUE, ORANGE = (0.13, 0.33, 0.62), (0.72, 0.29, 0.10)  # the two people, as in the plans of sim/volume_figures.py


def _glass(name: str, tint: float, glow, strength: float, fades: bool = False):
    """See-through: takes ``tint`` off what is behind it and adds a little light of its own, most at its edges.

    With ``fades`` the glow is even, and thins out along the way as a spreading beam does.
    """
    import bpy

    made = bpy.data.materials.new(name)
    made.use_nodes = True
    n = Nodes(made.node_tree)
    for old in list(n.tree.nodes):
        n.tree.nodes.remove(old)
    clear, light, both = n.add("BsdfTransparent"), n.add("Emission"), n.add("AddShader")
    clear.inputs["Color"].default_value = (tint, tint, tint, 1.0)
    light.inputs["Color"].default_value = (*glow, 1.0)
    edge = n.add("LayerWeight")
    edge.inputs["Blend"].default_value = 0.35
    rim = n.math("MULTIPLY", n.math("POWER", edge.outputs["Facing"], 2.5), 0.25 if fades else 1.0)
    bright = n.math("MULTIPLY", n.math("ADD", rim, 0.30 if fades else 0.12), strength)
    if fades:
        spot = n.add("NewGeometry").outputs["Position"]
        far = n.vector("LENGTH", n.vector("SUBTRACT", spot, SOURCE), scalar=True)
        bright = n.math("MULTIPLY", bright, n.math("ADD", 0.55, n.math("DIVIDE", 0.9, n.math("ADD", far, 0.35))))
    n.put(light.inputs["Strength"], bright)
    n.put(both.inputs[0], clear.outputs[0])
    n.put(both.inputs[1], light.outputs[0])
    n.put(n.add("OutputMaterial").inputs["Surface"], both.outputs[0])
    return made


def _shade(name: str, tint: float):
    """Pure shadow: takes light away and adds none. It fades out as the second flat coordinate goes to 1."""
    import bpy

    made = bpy.data.materials.new(name)
    made.use_nodes = True
    n = Nodes(made.node_tree)
    for old in list(n.tree.nodes):
        n.tree.nodes.remove(old)
    split = n.add("SeparateXYZ")
    n.put(split.inputs[0], n.add("UVMap", uv_map="along").outputs[0])
    clear = n.add("BsdfTransparent")
    n.put(clear.inputs["Color"], n.mix(n.ramp(split.outputs[1], 0.0, 1.0), (tint,) * 3, (1.0,) * 3))
    n.put(n.add("OutputMaterial").inputs["Surface"], clear.outputs[0])
    return made


def _only_seen(thing) -> None:
    """A mark for the viewer of the film: it neither lights nor shades the room."""
    for name in ("visible_diffuse", "visible_glossy", "visible_transmission", "visible_shadow",
                 "visible_volume_scatter"):
        setattr(thing, name, False)


def beam(w: Window, material):
    """The light on its way: a thin pyramid from the staff to the picture."""
    corners = [w.point(u, v, -0.004) for u, v in ((0, 0), (1, 0), (1, 1), (0, 1))]
    thing = _mesh("beam", [SOURCE, *corners], [(0, 1, 2), (0, 2, 3), (0, 3, 4), (0, 4, 1)], material, False)
    _only_seen(thing)
    return thing


PAST = 0.12, 0.75  # m behind the head where the drawn cone starts to fade, and where nothing is left of it


def cone_to(eye: Vec, round_: int = 96) -> tuple[list[Vec], list[tuple], list[float]]:
    """The dark cone round one person's eyes: corners, faces, and how far each corner has faded, 0 to 1.

    It runs from the staff, round the head, and fades out behind it. It has no end to be seen.
    """
    to = [e - s for e, s in zip(eye, SOURCE)]
    long = math.sqrt(sum(c * c for c in to))
    way = [c / long for c in to]
    flat = math.hypot(way[0], way[1])
    side = (way[1] / flat, -way[0] / flat, 0.0)
    up = (side[1] * way[2], -side[0] * way[2], side[0] * way[1] - side[1] * way[0])
    half = math.asin(HEAD / long)
    verts, gone = [], []
    for reach, faded in ((0.02, 0.0), (long + PAST[0], 0.0), (long + PAST[1], 1.0)):
        for j in range(round_):
            t = 2 * math.pi * j / round_
            aside = [math.cos(t) * b + math.sin(t) * c for b, c in zip(side, up)]
            verts.append(tuple(s + reach * (math.cos(half) * a + math.sin(half) * d)
                               for s, a, d in zip(SOURCE, way, aside)))
            gone.append(faded)
    faces = []
    for r in (0, round_):
        for j in range(round_):
            k = (j + 1) % round_
            faces.append((r + j, r + k, r + round_ + k, r + round_ + j))
    return verts, faces, gone


class Cone:
    """That cone in the room. It moves with the head."""

    def __init__(self, name: str, material):
        verts, faces, gone = cone_to((0.0, 1.0, EYE))
        self.thing = _mesh(f"dark cone {name}", verts, faces, material)
        layer = self.thing.data.uv_layers.new(name="along")
        for loop, spot in zip(self.thing.data.loops, layer.data):
            spot.uv = (0.0, gone[loop.vertex_index])
        _only_seen(self.thing)

    def follow(self, eye: Vec) -> None:
        mesh = self.thing.data
        mesh.vertices.foreach_set("co", [c for v in cone_to(eye)[0] for c in v])
        mesh.update()


def build_room(scene) -> dict:
    """Walls, floor, a few pieces of furniture and soft evening light."""
    import bpy

    plaster = studio.paint("plaster", WALL, 0.92)
    trim = studio.paint("trim", (0.80, 0.79, 0.77), 0.5)
    oak = planks("floor", (0.44, 0.30, 0.185), (0.30, 0.19, 0.11), 0.19, 1.9, 0.42, "y")
    x, y, h, thick = HALF_WIDE, HALF_LONG, CEILING, 0.12
    _box("floor", (-x - thick, -y - thick, -0.10), (x + thick, y + thick, 0.0), oak)
    walls = {"north": _box("north", (-x - thick, y, 0.0), (x + thick, y + thick, h), plaster),
             "west": _box("west", (-x - thick, -y - thick, 0.0), (-x, y + thick, h), plaster),
             "east": _box("east", (x, -y - thick, 0.0), (x + thick, y + thick, h), plaster),
             "south": _box("south", (-x, -y - thick, 0.0), (x, -y, h), plaster),
             "ceiling": _box("ceiling", (-x - thick, -y - thick, h), (x + thick, y + thick, h + thick), plaster)}
    _box("skirting", (-x, y - 0.012, 0.0), (x, y, 0.08), trim)
    _box("skirting", (-x, -y, 0.0), (-x + 0.012, y, 0.08), trim)
    walls["east_skirting"] = _box("skirting", (x - 0.012, -y, 0.0), (x, y, 0.08), trim)

    rug = studio.paint("rug", (0.36, 0.35, 0.34), 1.0)
    _box("rug", (-1.75, -1.35, 0.0), (1.05, 1.35, 0.012), rug, 0.004)
    # Sofa against the south wall.
    cloth, dark = studio.paint("sofa", (0.16, 0.185, 0.21), 0.95), studio.paint("legs", (0.05, 0.04, 0.035), 0.5)
    _box("sofa", (-1.75, -2.90, 0.12), (0.55, -2.05, 0.30), cloth, 0.03)
    for a, b in ((-1.58, -0.62), (-0.58, 0.38)):
        _box("seat", (a, -2.66, 0.30), (b, -2.03, 0.45), cloth, 0.045)
        _box("back", (a, -2.86, 0.42), (b, -2.62, 0.80), cloth, 0.06)
    for a, b in ((-1.75, -1.60), (0.40, 0.55)):
        _box("arm", (a, -2.90, 0.12), (b, -2.05, 0.58), cloth, 0.045)
    for px in (-1.65, 0.45):
        for py in (-2.82, -2.13):
            _box("leg", (px - 0.02, py - 0.02, 0.0), (px + 0.02, py + 0.02, 0.13), dark)
    # A long low bench with two books under the big window, below its light. A plant in the corner, beside it.
    pale = planks("bench", (0.50, 0.36, 0.23), (0.38, 0.26, 0.16), 0.40, 3.0, 0.45, "x")
    _box("bench", (-1.55, 2.60, 0.10), (0.75, 2.97, 0.36), pale, 0.006)
    _box("plinth", (-1.45, 2.66, 0.0), (0.65, 2.97, 0.10), dark)
    for k, (tone, turn) in enumerate((((0.60, 0.55, 0.47), 0.10), ((0.12, 0.20, 0.25), -0.14))):
        book = _box("book", (-0.13, -0.10, 0.0), (0.13, 0.10, 0.028), studio.paint("book", tone, 0.8), 0.003)
        book.location, book.rotation_euler.z = (-0.95, 2.78, 0.36 + 0.029 * k), turn
    pot = studio.paint("pot", (0.52, 0.50, 0.47), 0.85)
    bpy.ops.mesh.primitive_cylinder_add(vertices=64, radius=0.17, depth=0.40, location=(-1.98, 1.75, 0.20))
    bpy.context.object.data.materials.append(pot)
    _tuft((-1.98, 1.75, 0.38), 0.95, studio.paint("house plant", (0.045, 0.11, 0.035), 0.55), 9, 90)
    studio.sky(scene, (0.10, 0.10, 0.11), 0.30)
    studio.soft_light("ceiling glow", (0.7, -1.7, 2.56), (0.7, -1.7, 0.0), (2.2, 2.0), 32.0, (1.0, 0.92, 0.82))
    lamp = studio.soft_light("on the staff", (0.35, -2.0, 2.45), (2.0, 0.1, 1.1), (0.7, 0.7), 8.0,
                             (1.0, 0.93, 0.85))
    lamp.data.spread = math.radians(80.0)
    return walls


def build_staff(meshes: Path) -> None:
    """The CAD model's own shapes, black and carbon, turned to face the window."""
    from cad import assembly as asm

    black = studio.paint("satin black", (0.024, 0.025, 0.028), 0.40, 0.0, 0.25)
    fins = studio.paint("black anodised", (0.150, 0.158, 0.175), 0.33, 0.85)
    steel = studio.paint("blacked steel", (0.045, 0.047, 0.052), 0.36, 0.8)
    grey = studio.paint("aluminium", (0.55, 0.57, 0.60), 0.30, 1.0)
    rubber = studio.paint("rubber", (0.012, 0.012, 0.012), 0.9)
    lens = studio.paint("lens", (0.010, 0.012, 0.018), 0.05, 0.0, 1.0)
    red = studio.paint("stop", (0.62, 0.03, 0.02), 0.35)
    mirror = studio.paint("mirror", (0.92, 0.94, 0.96), 0.03, 1.0)
    weave = studio.carbon()
    look = {"spine_tube": weave, "spine_blades": fins, "spine_collars": fins, "spine_shoe": grey, "ferrule": grey,
            "tip_ring": rubber, "dock_mat": rubber, "dock_base": steel, "dock_socket": steel, "ring_cameras": lens,
            "beam_camera": lens, "stop_button": red, "key_switch": grey, "mirror": mirror, "head_base": grey,
            "trunnion_pin": grey}
    window = _glass("window", 0.86, (0.6, 0.8, 1.0), 0.05)
    turn = math.radians(123.0)
    names = [i for i in asm.legless("spine") + asm.DOCK if (meshes / f"{i}.stl").exists()]
    for item in names:
        material = window if item == "window_glass" else look.get(item, black)
        thing = studio.load(meshes / f"{item}.stl", material, (*STAFF, DOCK))
        thing.rotation_euler.z = turn


def draw_room(folder: Path, out: Path, frames: list[int], share: float, eyes: bool) -> None:
    """Second pass: what the film's camera sees, or with ``eyes`` what the two people see."""
    import bpy

    scene = studio.fresh()
    scene.view_settings.view_transform = "Khronos PBR Neutral"
    walls = build_room(scene)
    build_staff(folder / "staff")
    last = {shot(f)[0] == 2 for f in frames}
    assert len(last) == 1, "one process draws either the first two shots or the last"
    two = last.pop()
    cool, strong = ((0.50, 0.74, 1.0), 0.095) if two else ((0.75, 0.86, 1.0), 0.035)
    glow = _glass("beam", 1.0, cool, strong, two)
    who = {"A": Person("person A", BLUE, (0.33, 0.19, 0.085)),
           "B": Person("person B", ORANGE, (0.045, 0.028, 0.020))} if two else {}
    shown = {name: Picture(name, w, len(who)) for name, (w, _) in windows(frames[0]).items()}
    marks = [beam(p.w, glow) for p in shown.values()]
    dark = _shade("dark cone", 0.55)
    cones = {name: Cone(name, dark) for name in who}
    # Seen from above, the near walls would hide the room. They still bounce light.
    for name in ("east", "east_skirting", "south", "ceiling"):
        walls[name].visible_camera = eyes or (name != "south" and not two)
    view = studio.add_camera(scene)
    view.data.clip_start = 0.05
    view.data.sensor_width = 36.0
    if eyes:
        for thing in (*marks, *(c.thing for c in cones.values())):
            thing.hide_render = True
    size = INSET if eyes else SIZE
    scene.render.resolution_x, scene.render.resolution_y = size
    scene.render.resolution_percentage = 100 if eyes else round(100 * share)
    if eyes:
        scene.render.resolution_x, scene.render.resolution_y = (2 * round(0.5 * share * s) for s in size)
    studio.cycles(scene, 20)
    scene.cycles.adaptive_threshold = 0.03
    scene.cycles.max_bounces, scene.cycles.diffuse_bounces, scene.cycles.transparent_max_bounces = 4, 2, 12
    scene.render.use_persistent_data = True
    scene.render.image_settings.file_format = "PNG"
    scene.render.image_settings.compression = 15
    for f in frames:
        there = people(f)
        for name, p in there.items():
            who[name].pose(p)
            cones[name].follow(p["eye"])
        for p in shown.values():
            p.show(folder, f, [v["eye"] for v in there.values()])
        if not eyes:
            for thing in marks:
                thing.hide_render = shot(f)[0] == 1  # the walker sees what they would see
            at, toward, lens = camera(f)
            studio.aim(view, at, toward)
            view.data.lens = lens
            view.data.shift_x = -0.145 if two else 0.0  # leaves room for the two small pictures
            scene.render.filepath = str(out / f"film_{f:04d}.png")
            bpy.ops.render.render(write_still=True)
            continue
        for name, p in there.items():
            w = windows(f)[name][0]
            studio.aim(view, p["eye"], w.point(0.5, 0.5))
            view.data.lens = INSET_LENS[name]
            who[name].hide(True)
            scene.render.filepath = str(out / f"sees{name}_{f:04d}.png")
            bpy.ops.render.render(write_still=True)
            who[name].hide(False)


INSET = 448, 252
INSET_LENS = {"A": 22.0, "B": 28.0}  # mm: each shows that person's whole window, and not the other person
INSET_AT = {"A": (62, 62), "B": (62, 372)}  # px from the top left of a full-size frame


def draw_words(out: Path, share: float) -> None:
    """One see-through picture for each shot's words."""
    import bpy

    for n, (title, words) in enumerate(CAPTIONS):
        scene = studio.fresh()
        scene.render.film_transparent = True
        scene.view_settings.view_transform = "Standard"
        view = studio.add_camera(scene)
        view.data.type, view.data.ortho_scale, view.location = "ORTHO", 1.92, (0.96, 0.54, 5.0)
        lines = [(title, 0.050, (0.062, 0.112), 1.0), (words, 0.0285, (0.062, 0.062), 0.86),
                 ("Simulation", 0.0225, (1.752, 1.012), 0.80)]
        if n == 2:
            for name, (x, y) in INSET_AT.items():
                colour = {"A": "blue", "B": "orange"}[name]
                under = x / 1000, 1.080 - (y + INSET[1] + 32) / 1000
                lines.append((f"What the {colour} person sees", 0.0225, under, 0.95))
        if n == 2:
            _scrim(scene)
        for text, size, at, bright in lines:
            for dx, z, colour, alpha in ((0.0, 0.1, (bright,) * 3, 1.0), (0.0016, 0.0, (0.0, 0.0, 0.0), 0.75)):
                made = bpy.data.curves.new("words", "FONT")
                made.body, made.size = text, size
                if colour == (0.0, 0.0, 0.0):
                    made.offset = 0.0012
                thing = bpy.data.objects.new("words", made)
                thing.location = (at[0] + dx, at[1] - dx, z)
                look = bpy.data.materials.new("words")
                look.use_nodes = True
                k = Nodes(look.node_tree)
                for old in list(k.tree.nodes):
                    k.tree.nodes.remove(old)
                clear, light, both = k.add("BsdfTransparent"), k.add("Emission"), k.add("MixShader")
                light.inputs["Color"].default_value = (*colour, 1.0)
                for socket, value in zip(both.inputs, (alpha, clear.outputs[0], light.outputs[0])):
                    k.put(socket, value)
                k.put(k.add("OutputMaterial").inputs["Surface"], both.outputs[0])
                made.materials.append(look)
                scene.collection.objects.link(thing)
        scene.render.resolution_x, scene.render.resolution_y = SIZE
        scene.render.resolution_percentage = round(100 * share)
        studio.cycles(scene, 16)
        scene.cycles.use_denoising = False
        scene.render.image_settings.file_format = "PNG"
        scene.render.image_settings.color_mode = "RGBA"
        scene.render.filepath = str(out / f"words_{n}.png")
        bpy.ops.render.render(write_still=True)


def _scrim(scene) -> None:
    """Shade along the bottom of the picture, so that white words stand out from a sunlit floor."""
    import bpy

    tall = 0.30
    thing = _mesh("scrim", [(0, 0, -0.1), (1.92, 0, -0.1), (1.92, tall, -0.1), (0, tall, -0.1)], [(0, 1, 2, 3)],
                  bpy.data.materials.new("scrim"), False)
    look = thing.data.materials[0]
    look.use_nodes = True
    n = Nodes(look.node_tree)
    for old in list(n.tree.nodes):
        n.tree.nodes.remove(old)
    split = n.add("SeparateXYZ")
    n.put(split.inputs[0], n.add("NewGeometry").outputs["Position"])
    clear, black, both = n.add("BsdfTransparent"), n.add("Emission"), n.add("MixShader")
    black.inputs["Color"].default_value = (0.0, 0.0, 0.0, 1.0)
    share = n.math("MULTIPLY", n.math("SUBTRACT", 1.0, n.ramp(split.outputs[1], 0.03, tall)), 0.74)
    for socket, value in zip(both.inputs, (share, clear.outputs[0], black.outputs[0])):
        n.put(socket, value)
    n.put(n.add("OutputMaterial").inputs["Surface"], both.outputs[0])


# --- plain Python: run it all ------------------------------------------------------------------------------

def shares(frames: list[int], count: int) -> list[list[int]]:
    """Runs of frames of about equal length, none of them across the cut to the last shot."""
    cut = sum(SECONDS[:2]) * FPS
    out = []
    for part in ([f for f in frames if f < cut], [f for f in frames if f >= cut]):
        n = min(len(part), max(1, round(count * len(part) / len(frames))))
        out += [part[len(part) * k // n:len(part) * (k + 1) // n] for k in range(n)]
    return out


def together(folder: Path, jobs: list[dict]) -> None:
    """Run Blender once for each job, all at the same time."""
    running = []
    for n, job in enumerate(jobs):
        note, log = folder / f"job_{job['do']}_{n}.json", folder / f"job_{job['do']}_{n}.log"
        note.write_text(json.dumps(job))
        running.append((studio.start(str(Path(__file__).resolve()), str(note), log=log), log))
    for run, log in running:
        if run.wait():
            raise SystemExit(log.read_text()[-4000:] + "\nBlender failed")


def encode(folder: Path, out: Path, share: float) -> None:
    """Join frames, insets and words. H.264 in yuv420p plays on phones and in browsers."""
    wide, high = (2 * round(0.5 * share * s) for s in SIZE)
    cut = sum(SECONDS[:2]) * FPS
    rate = str(FPS)
    command = ["ffmpeg", "-y", "-loglevel", "error", "-framerate", rate, "-i", str(folder / "film_%04d.png")]
    for name in "AB":
        command += ["-framerate", rate, "-start_number", str(cut), "-i", str(folder / f"sees{name}_%04d.png")]
    for n in range(len(CAPTIONS)):
        still = str(folder / f"words_{n}.png")
        command += ["-framerate", rate, "-loop", "1", "-t", str(sum(SECONDS)), "-i", still]
    steps, now = [f"[0:v]scale={wide}:{high}[v0]"], "v0"
    for k, (name, spot) in enumerate(INSET_AT.items()):
        at = ":".join(str(round(share * v)) for v in spot)
        steps.append(f"[{k + 1}:v]setpts=PTS+{cut / FPS}/TB,pad=iw+4:ih+4:2:2:white[in{name}]")
        steps.append(f"[{now}][in{name}]overlay={at}:eof_action=pass:enable='gte(t,{cut / FPS})'[v{name}]")
        now = f"v{name}"
    start = 0.0
    for n, long in enumerate(SECONDS):
        arrive = f"fade=in:st={start + 0.25}:d={ARRIVES[n]}:alpha=1," if ARRIVES[n] else ""
        steps.append(f"[{3 + n}:v]format=rgba,{arrive}"
                     f"fade=out:st={start + long - 0.4}:d=0.35:alpha=1[t{n}]")
        steps.append(f"[{now}][t{n}]overlay=enable='between(t,{start},{start + long - 0.03})'[w{n}]")
        now, start = f"w{n}", start + long
    # The frames say sRGB, and that would win over the options below. Phones expect bt709 throughout.
    steps.append(f"[{now}]scale=out_color_matrix=bt709:out_range=tv,format=yuv420p,"
                 "setparams=range=tv:color_primaries=bt709:color_trc=bt709:colorspace=bt709[out]")
    command += ["-filter_complex", ";".join(steps), "-map", "[out]", "-frames:v", str(FRAMES), "-c:v", "libx264",
                "-profile:v", "high", "-level:v", "4.1", "-preset", "slow", "-crf", "19", "-pix_fmt", "yuv420p",
                "-r", rate,
                "-colorspace", "bt709", "-color_primaries", "bt709", "-color_trc", "bt709", "-color_range", "tv",
                "-movflags", "+faststart", str(out)]
    subprocess.run(command, check=True)


def take_stills(out: Path) -> None:
    for name, f in STILLS.items():
        subprocess.run(["ffmpeg", "-y", "-loglevel", "error", "-ss", f"{f / FPS:.6f}", "-i", str(out / FILM),
                        "-frames:v", "1", str(out / f"{name}.png")], check=True)


def main(argv: list[str]) -> int:
    ask = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ask.add_argument("--out", type=Path, default=HERE / "renders")
    ask.add_argument("--share", type=float, default=1.0, help="size of the picture, 1 for 1920 x 1080")
    ask.add_argument("--frames", type=int, nargs="*", help="only these, as PNG files")
    ask.add_argument("--work", type=Path, help="keep the working files here")
    ask.add_argument("--at-once", type=int, default=3, help="Blenders running side by side")
    a = ask.parse_args(argv)
    clock = time.time()

    def say(what: str) -> None:
        print(f"{time.time() - clock:5.0f} s  {what}", flush=True)

    with tempfile.TemporaryDirectory() as scratch:
        folder = (a.work or Path(scratch)).resolve()
        folder.mkdir(parents=True, exist_ok=True)
        frames = sorted(set(a.frames)) if a.frames else list(range(FRAMES))
        common = {"folder": str(folder), "share": a.share}
        studio.export(folder / "staff", staff_items())
        say("the staff's shapes are written")
        parts = [common | {"frames": part} for part in shares(frames, a.at_once)]
        together(folder, [p | {"do": "outside"} for p in parts])
        say("the world outside is drawn, once for each tracked eye")
        cut = sum(SECONDS[:2]) * FPS
        jobs = [p | {"do": "room"} for p in parts] + [common | {"do": "words", "frames": []}]
        if any(f >= cut for f in frames):
            jobs.append(common | {"do": "eyes", "frames": [f for f in frames if f >= cut]})
        together(folder, jobs)
        say("the room is filmed")
        a.out.mkdir(parents=True, exist_ok=True)
        if a.frames:
            for f in frames:
                (a.out / f"frame_{f:04d}.png").write_bytes((folder / f"film_{f:04d}.png").read_bytes())
            return 0
        encode(folder, a.out / FILM, a.share)
        say(f"wrote {a.out / FILM}")
        take_stills(a.out)
        say("wrote three stills")
    return 0


if __name__ == "__main__":
    if "bpy" in sys.modules:
        job = json.loads(Path(studio.arguments()[0]).read_text())
        where = Path(job["folder"])
        if job["do"] == "outside":
            draw_outside(where, job["frames"], job["share"])
        elif job["do"] == "words":
            draw_words(where, job["share"])
        else:
            draw_room(where, where, job["frames"], job["share"], job["do"] == "eyes")
    else:
        raise SystemExit(main(sys.argv[1:]))
