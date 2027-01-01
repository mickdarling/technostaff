"""A camera for a room that does not exist: walls, furniture, people, the staff, and what the projectors really throw.

The films need somebody who looks on. This does nothing but look: the light on walls and people is worked out from the
very pictures that the program under test has sent, through the true place of its lens. If the program leaves a hole in
the picture, there is a hole in the light. ``room.glsl`` does the sums, on a graphics card.
"""
from __future__ import annotations

import math
import struct
from collections.abc import Sequence
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

from mapping.adapters import graphics_card
from mapping.homography import invert
from mapping.lens import Beam, Lens, View
from mapping.raster import Raster, light, np
from sim.vec import Vec, add, cross, dot, norm, scale, sub, transpose, unit

ROOM = (Path(__file__).parent / "room.glsl").read_text(encoding="utf-8")
CORNERS = """#version 330
out vec2 at;
void main() {
    at = vec2(gl_VertexID == 1 ? 3.0 : -1.0, gl_VertexID == 2 ? 3.0 : -1.0);
    gl_Position = vec4(at, 0.0, 1.0);
    at.y = -at.y;
}
"""
SOLID = """#version 330
uniform mat3 turn;
uniform vec3 shift, eye, right, down, ahead;  // right and down hold half the field
in vec3 place, facing;
out vec3 where, way;
void main() {
    where = turn * place + shift;
    way = turn * facing;
    vec3 rel = where - eye;
    float z = dot(rel, ahead);
    gl_Position = vec4(dot(rel, right) / dot(right, right), -dot(rel, down) / dot(down, down), 1.0002 * z - 0.04, z);
}
"""
SOLID_COLOUR = """#version 330
uniform float kind;
in vec3 where, way;
layout(location = 0) out vec4 body;
layout(location = 1) out vec4 skin;
void main() {
    body = vec4(where, kind);
    skin = vec4(normalize(way), 1.0);
}
"""
SHRINK = """#version 330
uniform sampler2D large;
uniform int fine;
uniform ivec2 size;
out vec4 numbers;
vec3 pixel(int x) {
    vec4 sum = vec4(0.0);
    ivec2 corner = ivec2(min(x, size.x - 1), size.y - 1 - int(gl_FragCoord.y)) * fine;
    for (int j = 0; j < fine; j++) for (int i = 0; i < fine; i++) sum += texelFetch(large, corner + ivec2(i, j), 0);
    return sum.rgb / float(fine * fine);
}
void main() {  // the top row first, and four numbers in a row, whichever pixel they belong to: the way back is quick
    int first = 4 * int(gl_FragCoord.x), a = first / 3, k = first % 3;
    vec3 here = pixel(a), next = pixel(a + 1);
    numbers = k == 0 ? vec4(here, next.r) : k == 1 ? vec4(here.gb, next.rg) : vec4(here.b, next);
}
"""
SPREAD = """#version 330
uniform sampler2D tight;
out vec4 colour;
float number(int k) { return texelFetch(tight, ivec2(k / 4, int(gl_FragCoord.y)), 0)[k % 4]; }
void main() {
    int first = 3 * int(gl_FragCoord.x);
    colour = vec4(number(first), number(first + 1), number(first + 2), 1.0);
}
"""
NYLON, ALUMINIUM, STEEL, GREY_NYLON, MIRROR, RED, CARBON = range(1, 8)
MANY_PEOPLE, MANY_BLOCKS = 3, 20  # as in room.glsl


@dataclass(frozen=True)
class Figure:
    """Somebody in the room. ``eyes`` is the middle between them."""

    eyes: Vec
    looks: Vec  # direction
    stands: float  # m, the eyes above the floor
    walks: tuple[float, float] = (0.0, 0.0)  # m/s along the floor; the body faces that way
    along: float = 0.0  # m walked so far, which sets the step
    cloth: Vec = (0.05, 0.20, 0.21)
    seen: bool = True  # not by a camera that looks out of their own eyes. They throw a shadow all the same


@dataclass(frozen=True)
class Block:
    """A rounded box: a sofa's cushion, a table top, a projector."""

    middle: Vec
    size: Vec
    tone: Vec = (0.12, 0.12, 0.13)
    round: float = 0.01


@dataclass
class Lamp:
    """A projector in the room. ``picture`` is what the program sent, as rows of red, green and blue."""

    beam: Beam  # where it truly stands
    lumens: float
    picture: Any
    glass: tuple[Vec, Vec] | None = None  # a mirror before the lens: a spot on it, and the way it faces. With one,
    # ``beam`` starts behind it, where the projector is seen in the mirror


@dataclass(frozen=True)
class Room:
    low: Vec
    high: Vec
    paint: Vec = (0.70, 0.69, 0.66)
    lamp: float = 4.0  # lux that are there anyway
    haze: float = 0.0
    blocks: tuple[Block, ...] = ()


@dataclass
class Solid:
    """A part of the staff as triangles, and where it is now: ``turn`` holds the images of x, y and z."""

    corners: Any  # n x 6 numbers: place and normal
    kind: int = NYLON
    turn: tuple[Vec, Vec, Vec] = ((1.0, 0.0, 0.0), (0.0, 1.0, 0.0), (0.0, 0.0, 1.0))
    shift: Vec = (0.0, 0.0, 0.0)
    _kept: dict[int, Any] = field(default_factory=dict, repr=False)  # for each stage, in the card's memory


def missing() -> str | None:
    """What stands in the way of a film here, or None."""
    if np is None:
        return "numpy is not installed: python -m pip install -r mapping/requirements-live.txt"
    return graphics_card.missing()


def camera(width: int, height: int, at: Vec, toward: Vec, degrees: float) -> View:
    return View.toward(Lens.from_field(width, height, math.radians(degrees)), at, toward)


def rows_of(beam: Beam) -> tuple[tuple[tuple[float, float, float, float], ...], float]:
    """A place in the room to the picture (0 to 1, times depth) and its depth in metres, and the square metres that the
    picture covers one metre in front of the lens."""
    m = invert(beam.rays)
    far = norm(m[2])
    rows = []
    for row, size in zip(m, (beam.width, beam.height, 1.0)):
        a = scale((row[0], row[1], row[2]), 1.0 / (far * size))
        rows.append((*a, -dot(a, beam.origin)))
    across, down, _ = transpose(beam.rays)
    return tuple(rows), norm(cross(scale(across, beam.width), scale(down, beam.height))) * far * far


class Meter:
    """What a lens throws at a place: which spot of the picture lights it, and how many lux that is."""

    def __init__(self, beam: Beam, lumens: float):
        self.rows, area = rows_of(beam)
        self.lens, self.power = beam.origin, lumens / area

    def at(self, place: Vec) -> tuple[tuple[float, float] | None, float]:
        """Where in the picture its light comes from, 0 to 1 each way, and lux for a white pixel."""
        u, v, w = (dot((r[0], r[1], r[2]), place) + r[3] for r in self.rows)
        r = norm(sub(place, self.lens))
        inside = w > 0.0 and 0.0 <= u < w and 0.0 <= v < w
        return ((u / w, v / w) if inside else None), self.power / (r * r * (w / r)**3) if w > 0.0 else 0.0

    def lux(self, picture: Raster, place: Vec) -> float:
        share, white = self.at(place)
        return lux(pixel_of(picture, share), white)


def pixel_of(picture: Raster, share: tuple[float, float] | None) -> tuple[int, int, int] | None:
    if share is None:
        return None
    return picture.pixel(min(picture.width - 1, int(share[0] * picture.width)),
                         min(picture.height - 1, int(share[1] * picture.height)))


def lux(pixel: tuple[int, int, int] | None, white: float) -> float:
    """What a pixel throws, if a white one throws so much."""
    if pixel is None:
        return 0.0
    r, g, b = (light(v) for v in pixel)
    return white * (0.2126 * r + 0.7152 * g + 0.0722 * b)


def triangles(path: Path, scaled: float = 1e-3, shift: Vec = (0.0, 0.0, 0.0)) -> Any:
    """A binary STL file as places and normals, in metres."""
    data = path.read_bytes()
    count = struct.unpack_from("<I", data, 80)[0]
    raw = np.frombuffer(data, np.dtype([("n", "<f4", 3), ("v", "<f4", (3, 3)), ("x", "<u2")]), count, 84)
    corners = raw["v"].astype(np.float32) * scaled + np.array(shift, np.float32)
    flat = np.cross(corners[:, 1] - corners[:, 0], corners[:, 2] - corners[:, 0])
    size = np.linalg.norm(flat, axis=1, keepdims=True)
    normals = np.repeat((flat / np.where(size > 0.0, size, 1.0))[:, None, :], 3, axis=1)
    return np.concatenate([corners, normals], axis=2).reshape(-1, 6).astype(np.float32)


class Stage:
    """Takes photographs of ``width`` x ``height``. ``fine`` looks for each pixel, each way, soften the edges."""

    def __init__(self, width: int, height: int, fine: int = 2):
        why = missing()
        if why:
            raise RuntimeError(why)
        self.width, self.height, self.fine = width, height, fine
        self.card = graphics_card.card()
        self.card.take()
        ctx = self.ctx = self.card.ctx
        size = self.size = width * fine, height * fine
        self.program = ctx.program(vertex_shader=CORNERS, fragment_shader="#version 330\n" + ROOM)
        self.shape = ctx.vertex_array(self.program, [])
        self.solid = ctx.program(vertex_shader=SOLID, fragment_shader=SOLID_COLOUR)
        self.body, self.skin = (ctx.texture(size, 4, dtype="f4") for _ in range(2))
        for t in (self.body, self.skin):
            t.filter = ctx.NEAREST, ctx.NEAREST
        self.depth = ctx.framebuffer([self.body, self.skin], ctx.depth_renderbuffer(size))
        self.large = ctx.texture(size, 4)
        self.frame = ctx.framebuffer([self.large])
        self.packed = (3 * width + 3) // 4
        self.small = ctx.framebuffer([ctx.texture((self.packed, height), 4)])
        self.shrink = ctx.program(vertex_shader=CORNERS, fragment_shader=SHRINK)
        self.shrunk = ctx.vertex_array(self.shrink, [])
        self.spread = ctx.program(vertex_shader=CORNERS, fragment_shader=SPREAD)
        self.spreading = ctx.vertex_array(self.spread, [])

    def _set(self, name: str, value: Any) -> None:
        if name in self.program:  # a driver forgets what is never read
            self.program[name].value = value

    def _several(self, name: str, form: str, values: Sequence[Sequence[float]], most: int) -> None:
        if len(values) > most:
            raise ValueError(f"room.glsl has places for {most} under {name!r}, and here are {len(values)}")
        if name in self.program:
            width = len(form)
            flat = [float(v) for row in values for v in row]
            self.program[name].write(struct.pack(f"{most * width}f", *flat, *[0.0] * (most * width - len(flat))))

    def _picture(self, k: int, picture: Any) -> Handed:
        """Hands a projected picture to the card, once for all stages."""
        h, w = picture.shape[:2]
        there = SHOWN.get((k, w, h))
        if there is None:
            t = self.ctx.texture((w, h), 4, internal_format=0x8C43)  # sRGB: read back as light
            t.filter = self.ctx.LINEAR_MIPMAP_LINEAR, self.ctx.LINEAR
            t.anisotropy = 8.0
            there = SHOWN[k, w, h] = Handed(self.ctx.texture(((3 * w + 3) // 4, h), 4), t, self.ctx.framebuffer([t]))
        if there.picture is not picture:
            rows = picture if w % 4 == 0 else np.pad(picture.reshape(h, 3 * w), ((0, 0), (0, -3 * w % 4)))
            there.packed.write(np.ascontiguousarray(rows))
            there.frame.use()
            self.ctx.disable(self.ctx.BLEND)
            there.packed.use(0)
            self.spreading.render(self.ctx.TRIANGLES, vertices=3)
            there.texture.build_mipmaps()
            some = LIGHT[picture[::8, ::8]].mean(axis=(0, 1))
            there.picture, there.mean = picture, (float(some[0]), float(some[1]), float(some[2]))
        return there

    def photograph(self, view: View, room: Room, lamps: Sequence[Lamp] = (), figures: Sequence[Figure] = (),
                   solids: Sequence[Solid] = (), exposure: float = 0.01, screen: Vec = (0.0, 0.0, 0.0),
                   soft: float = 0.28, edges: float = 0.0) -> Any:
        """Rows of red, green and blue. ``exposure`` is one over the lux that come out nearly white, and
        ``soft`` how gently the brightest spots end. A camera that measures has 0 there. ``edges``: lux of a film
        lamp that lights only the staff, from behind, so that black parts show in a dark room."""
        if sum(not p.seen for p in figures) > 1:
            raise ValueError("a camera looks out of one head only")
        self.card.take()
        ctx, n = self.ctx, view.lens
        r, d, f = view.axes
        half_r, half_d = scale(r, 0.5 * n.width / n.fx), scale(d, 0.5 * n.height / n.fy)
        self.depth.use()
        self.depth.clear()
        if solids:
            ctx.enable_only(ctx.DEPTH_TEST)
            ctx.disable(ctx.BLEND)
            for name, v in (("eye", view.origin), ("right", half_r), ("down", half_d), ("ahead", f)):
                self.solid[name].value = v
            for s in solids:
                kept = s._kept.get(id(self))
                if kept is None:
                    kept = s._kept[id(self)] = ctx.vertex_array(
                        self.solid, [(ctx.buffer(s.corners.tobytes()), "3f 3f", "place", "facing")])
                self.solid["turn"].write(struct.pack("9f", *(v for column in s.turn for v in column)))
                self.solid["shift"].value = s.shift
                self.solid["kind"].value = float(s.kind)
                kept.render(ctx.TRIANGLES)
            ctx.disable(ctx.DEPTH_TEST)
        self._set("meshes", bool(solids))
        numbers: dict[str, Any] = {
            "eye": view.origin, "right": half_r, "down": half_d, "ahead": f, "low": room.low, "high": room.high,
            "paint": room.paint, "lamp": room.lamp, "haze": room.haze, "exposure": exposure, "soft": soft,
            "screen_at": screen, "lights": len(lamps), "people": len(figures), "blocks": len(room.blocks), "shown0": 0,
            "shown1": 1, "body": 2, "skin": 3, "edges": edges,
            "looker": next((k for k, p in enumerate(figures) if not p.seen), -1)}
        for name, value in numbers.items():
            self._set(name, value)
        rows: list[tuple[float, ...]] = []
        lenses, panes, power, glow = [], [], [], []
        handed = [self._picture(k, lamp.picture) for k, lamp in enumerate(lamps)]
        for k, (lamp, there) in enumerate(zip(lamps, handed)):
            three, area = rows_of(lamp.beam)
            rows += three
            lenses.append(lamp.beam.origin)
            power.append((lamp.lumens / area,) * 3)
            glow.append(there.mean)
            there.texture.use(k)
            panes.append((*lamp.glass[1], -dot(*lamp.glass)) if lamp.glass else (0.0, 0.0, 0.0, 1.0))
        for name, form, each, most in (("beam", "ffff", rows, 6), ("lens", "fff", lenses, 2),
                                       ("pane", "ffff", panes, 2), ("power", "fff", power, 2),
                                       ("glow", "fff", glow, 2)):
            self._several(name, form, each, most)
        self._several("head", "ffff", [(*p.eyes, p.stands) for p in figures], MANY_PEOPLE)
        self._several("face", "fff", [unit(p.looks) for p in figures], MANY_PEOPLE)
        self._several("gait", "ffff", [self._gait(p) for p in figures], MANY_PEOPLE)
        self._several("cloth", "fff", [p.cloth for p in figures], MANY_PEOPLE)
        self._several("block_at", "fff", [b.middle for b in room.blocks], MANY_BLOCKS)
        self._several("block_half", "fff", [scale(b.size, 0.5) for b in room.blocks], MANY_BLOCKS)
        self._several("block_tone", "fff", [b.tone for b in room.blocks], MANY_BLOCKS)
        self._several("block_round", "f", [(b.round,) for b in room.blocks], MANY_BLOCKS)
        self.body.use(2)
        self.skin.use(3)
        self.frame.use()
        ctx.disable(ctx.BLEND)
        self.shape.render(ctx.TRIANGLES, vertices=3)
        self.small.use()
        self.large.use(0)
        self.shrink["large"].value, self.shrink["fine"].value = 0, self.fine
        self.shrink["size"].value = self.width, self.height
        self.shrunk.render(ctx.TRIANGLES, vertices=3)
        out = np.empty((self.height, 4 * self.packed), np.uint8)
        self.small.read_into(out, components=4)
        return out[:, :3 * self.width].reshape(self.height, self.width, 3)

    @staticmethod
    def _gait(p: Figure) -> tuple[float, float, float, float]:
        speed = math.hypot(*p.walks)
        if speed > 0.05:
            x, y = p.walks[0] / speed, p.walks[1] / speed
        else:
            flat = math.hypot(p.looks[0], p.looks[1]) or 1.0
            x, y = p.looks[0] / flat, p.looks[1] / flat
        return x, y, math.pi * p.along / 0.68, 0.36 * min(1.0, speed / 1.2)


LIGHT: Any = np.array([light(n) for n in range(256)], np.float32) if np is not None else None


@dataclass
class Handed:
    """A projected picture in the card's memory."""

    packed: Any
    texture: Any
    frame: Any
    picture: Any = None
    mean: tuple[float, float, float] = (0.0, 0.0, 0.0)


SHOWN: dict[tuple[int, int, int], Handed] = {}


def leaning(way: Vec, angle: float) -> tuple[Vec, Vec, Vec]:
    """What becomes of x, y and z when something upright leans by ``angle`` toward ``way``."""
    axis = unit(cross((0.0, 0.0, 1.0), way))
    c, s = math.cos(angle), math.sin(angle)

    def turned(v: Vec) -> Vec:
        return add(add(scale(v, c), scale(cross(axis, v), s)), scale(axis, dot(axis, v) * (1.0 - c)))

    return turned((1.0, 0.0, 0.0)), turned((0.0, 1.0, 0.0)), turned((0.0, 0.0, 1.0))


def seen_at(view: View, place: Vec) -> tuple[float, float] | None:
    """The pixel of a photograph where a place turns up."""
    return view.pixel(place)


def toward(a: Vec, b: Vec) -> Vec:
    return unit(sub(b, a))
