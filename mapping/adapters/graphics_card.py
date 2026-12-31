"""Draws the pictures on the graphics card, by way of moderngl (MIT). Optional: without it OpenCV draws.

``raster.empty(width, height, "card")`` gives a ``Canvas``. It takes the same orders as a ``Raster``, so the scene, the
soft patch and the shared wall do not know who draws them. ``raster.finished`` brings the picture back into ordinary
memory, and only there are pixels switched off for eyes. That is the same few lines of plain Python as ever, and
whatever a card or its driver gets wrong, it cannot light up a pixel after them.

No window is opened. The card draws into its own memory, and row 0 is the top row, as in a ``Raster``. The sums are
those of ``raster._paint_plain``: position to position, then straight lines between four pixels.
"""

from __future__ import annotations

import atexit
import importlib
import platform
import struct
import threading
from collections.abc import Sequence
from typing import TYPE_CHECKING, Any

from sim.vec import sub

from ..homography import Matrix, Point, multiply
from ..raster import (
    GAMMA,
    ROUND,
    STEEPEST,
    Raster,
    Slide,
    Texture,
    both_outlines,
    outline,
    shrinkage,
    slide_shrinkage,
    surround,
)

if TYPE_CHECKING:
    from ..foveated_renderer import Rule

SIDES = 32  # corners that a shape may have
MANY = 1024  # pictures that are kept in the card's memory

CORNERS = f"""
#version 330
uniform vec2 corners[{SIDES}];
uniform vec2 size;
void main() {{ gl_Position = vec4(2.0 * corners[gl_VertexID] / size - 1.0, 0.0, 1.0); }}
"""

READ = """
#version 330
uniform sampler2D source;
out vec4 light;
vec4 read(vec2 at) {  // straight lines between the middles of four pixels
    ivec2 last = textureSize(source, 0) - 1;
    at = clamp(at - 0.5, vec2(0.0), vec2(last));
    ivec2 a = ivec2(at), b = min(a + 1, last);
    vec2 s = at - vec2(a);
    return mix(mix(texelFetch(source, a, 0), texelFetch(source, ivec2(b.x, a.y), 0), s.x),
               mix(texelFetch(source, ivec2(a.x, b.y), 0), texelFetch(source, b, 0), s.x), s.y);
}
void put(vec3 p) {  // leaves the pixel alone if the place lies outside the source
    vec2 at = p.xy / p.z;
    bool inside = all(greaterThanEqual(at, vec2(0.0))) && all(lessThan(at, vec2(textureSize(source, 0))));
    if (p.z == 0.0 || !inside) discard;
    light = vec4(read(at).rgb, 1.0);
}
"""

FLAT = READ + """
uniform vec2 middle;
uniform mat3 way;
void main() { put(way * vec3(gl_FragCoord.xy - middle, 1.0)); }
"""

SLIDING = READ + f"""
uniform vec2 middle;
uniform mat3 way, other, wall;
uniform vec2 fronts, along;
float slide(float x) {{
    x = clamp(x, 0.0, 1.0);
    float near = min(x, 1.0 - x);
    float half_way = {STEEPEST} * (near < {ROUND} ? near * near / (2.0 * {ROUND}) : near - 0.5 * {ROUND});
    return x > 0.5 ? 1.0 - half_way : half_way;
}}
void main() {{
    vec3 here = vec3(gl_FragCoord.xy - middle, 1.0), spot = wall * here;
    float s = slide((spot.x / spot.z - along.x) / along.y);
    if (mix(fronts.x, fronts.y, s) <= 0.0) discard;
    put(mix(way * here, other * here, s));
}}
"""

SOFT = """
#version 330
uniform vec2 middle;
uniform mat3 back;               // from pixels to metres on the wall
uniform vec3 corner, right, up;  // the wall, seen from the eye
uniform vec3 toward;
uniform vec2 chords;
uniform float strength, rest, boost;
uniform vec3 wide, narrow;       // see Need and Light in foveated_renderer.py
out vec4 light;
float share() {
    vec3 spot = back * vec3(gl_FragCoord.xy - middle, 1.0);
    spot /= spot.z;
    float off = distance(normalize(corner + spot.x * right + spot.y * up), toward);
    float s = clamp((off - chords.x) / max(1e-9, chords.y - chords.x), 0.0, 1.0);
    s = strength * (1.0 - s * s * (3.0 - 2.0 * s));
    float ratio = dot(narrow, spot) / dot(wide, spot);
    return clamp(rest > 0.5 ? 1.0 - s : s * boost * ratio * ratio * ratio, 0.0, 1.0);
}
"""

DIM = SOFT + f"""
void main() {{ light = vec4(vec3(pow(share(), 1.0 / {GAMMA})), 1.0); }}
"""

LAY = SOFT + """
uniform sampler2D source;
void main() { light = vec4(texelFetch(source, ivec2(gl_FragCoord.xy), 0).rgb, share()); }
"""

EVEN = """
#version 330
uniform vec3 most;
out vec4 light;
void main() { light = vec4(most, 1.0); }
"""

PACK = """
#version 330
uniform sampler2D source;
out vec4 light;
float number(int k) { return texelFetch(source, ivec2(k / 3, int(gl_FragCoord.y)), 0)[k % 3]; }
void main() {  // four numbers in a row, whichever pixel and colour they belong to
    int first = 4 * int(gl_FragCoord.x);
    light = vec4(number(first), number(first + 1), number(first + 2), number(first + 3));
}
"""


def _columns(h: Matrix) -> bytes:
    """A matrix as the card wants it, column after column."""
    return struct.pack("9f", *(h[r][c] for c in range(3) for r in range(3)))


def _about(middle: Point, *ways: Matrix) -> list[Matrix]:
    """The same matrices for positions counted from ``middle``, and all divided by one number.

    The card's numbers have seven digits. Without this, two of them would be lost before the division.
    """
    from_here: Matrix = ((1.0, 0.0, middle[0]), (0.0, 1.0, middle[1]), (0.0, 0.0, 1.0))
    moved = [multiply(h, from_here) for h in ways]
    most = max(abs(h[2][2]) for h in moved) or 1.0
    return [tuple(tuple(v / most for v in row) for row in h) for h in moved]  # type: ignore[misc]


def _context(gl: Any) -> Any:
    """A place to draw without a window. On a Linux computer without a desktop only EGL has one."""
    try:
        return gl.create_standalone_context(require=330)
    except Exception:
        if platform.system() != "Linux":
            raise
        return gl.create_standalone_context(require=330, backend="egl")


class Card:
    """The card, its programs, and the pictures it has seen."""

    def __init__(self) -> None:
        gl = importlib.import_module("moderngl")
        self.gl, self.thread = gl, threading.get_ident()
        self.ctx = ctx = _context(gl)
        ctx.gc_mode = "auto"  # what Python forgets, the card forgets too
        self.name = str(ctx.info["GL_RENDERER"])
        self.programs = {name: ctx.program(vertex_shader=CORNERS, fragment_shader=text) for name, text in (
            ("flat", FLAT), ("sliding", SLIDING), ("dim", DIM), ("lay", LAY), ("even", EVEN), ("pack", PACK))}
        self.shapes = {name: ctx.vertex_array(p, []) for name, p in self.programs.items()}
        self.known: dict[int, tuple[Raster, Any]] = {}
        self.plain: dict[bytes, Raster] = {}
        self.free: dict[tuple[int, int], list[tuple[Any, Any]]] = {}

    def close(self) -> None:
        self.known.clear()
        self.free.clear()
        self.shapes.clear()
        self.programs.clear()
        self.ctx.release()

    def take(self) -> None:
        """From now on this one draws. Another part of the program may have used OpenGL since, or OpenGL ES, and a
        thread has only one context at a time."""
        if threading.get_ident() != self.thread:
            raise RuntimeError("the graphics card draws only for the thread that asked it first")
        self.ctx.__enter__()

    def canvas(self, width: int, height: int) -> Canvas:
        self.take()
        spare = self.free.setdefault((width, height), [])
        if spare:
            texture, frame = spare.pop()
        else:
            texture = self.ctx.texture((width, height), 4)
            frame = self.ctx.framebuffer([texture])
        return Canvas(self, width, height, texture, frame)

    def picture(self, source: Raster, keep: bool) -> Any:
        """``source`` in the card's memory. With ``keep`` it is taken along only once, and must not change."""
        if source.width * source.height == 1:  # a plain colour, made anew for every picture
            source, keep = self.plain.setdefault(bytes(source.data), source), True
        there = self.known.get(id(source))
        if there is not None:
            return there[1]
        texture = self.ctx.texture((source.width, source.height), 3, source.data)
        if keep:
            if len(self.known) >= MANY:
                self.known.clear()
            self.known[id(source)] = source, texture
        return texture

    def render(self, name: str, target: Canvas, shape: Sequence[Point], box: tuple[int, int, int, int],
               mix: tuple[Any, Any] | None = None) -> None:
        program, ctx = self.programs[name], self.ctx
        program["corners"].write(struct.pack(f"{2 * SIDES}f", *(v for p in shape for v in p),
                                             *([0.0] * (2 * (SIDES - len(shape))))))
        program["size"].value = target.width, target.height
        target.frame.use()
        target.frame.scissor = box[0], box[1], box[2] - box[0], box[3] - box[1]
        if mix:
            ctx.enable(self.gl.BLEND)
            ctx.blend_func = mix
        else:
            ctx.disable(self.gl.BLEND)
        self.shapes[name].render(self.gl.TRIANGLE_FAN, vertices=len(shape))


class Canvas:
    """A picture in the card's memory. All black at first."""

    def __init__(self, card: Card, width: int, height: int, texture: Any, frame: Any):
        self.card, self.width, self.height, self.texture, self.frame = card, width, height, texture, frame
        self.box = 0, 0, width, height
        frame.scissor = self.box
        frame.clear(0.0, 0.0, 0.0, 1.0)

    def __del__(self) -> None:
        self.card.free.setdefault((self.width, self.height), []).append((self.texture, self.frame))

    def _whole(self) -> list[Point]:
        return [(0.0, 0.0), (self.width, 0.0), (self.width, self.height), (0.0, self.height)]

    def copy(self) -> Canvas:
        out = self.card.canvas(self.width, self.height)
        self.card.ctx.copy_framebuffer(out.frame, self.frame)
        return out

    def _source(self, source: Any, level: int) -> tuple[Any, Any]:
        """What to read, and its texture."""
        if isinstance(source, Canvas):
            return source, source.texture
        if isinstance(source, Texture):
            return source.levels[level], self.card.picture(source.levels[level], True)
        return source, self.card.picture(source, False)

    def _go(self, name: str, source: Any, level: int, ways: Sequence[Matrix], box: tuple[int, int, int, int],
            clip: Sequence[Point] | None, wall: Matrix | None = None) -> None:
        read, texture = self._source(source, level)
        kx, ky = read.width / source.width, read.height / source.height
        middle = 0.5 * (box[0] + box[2]), 0.5 * (box[1] + box[3])
        program = self.card.programs[name]
        own = _about(middle, *((tuple(kx * v for v in h[0]), tuple(ky * v for v in h[1]), h[2]) for h in ways))
        for word, h in zip(("way", "other"), own):
            program[word].write(_columns(h))
        if wall is not None:
            program["wall"].write(_columns(_about(middle, wall)[0]))
        program["middle"].value = middle
        texture.use(0)
        shape = clip if clip is not None else [(box[0], box[1]), (box[2], box[1]), (box[2], box[3]), (box[0], box[3])]
        self.card.render(name, self, shape, box)

    # -- the orders a Raster takes, under the same names as the functions in raster.py

    def paint(self, source: Any, h: Matrix, clip: Sequence[Point] | None = None) -> None:
        box = surround(self, outline(source, h), clip)
        if box is None:
            return
        x, y = 0.5 * (box[0] + box[2]), 0.5 * (box[1] + box[3])
        level = source.level_for(shrinkage(h, x, y)) if isinstance(source, Texture) else 0
        self._go("flat", source, level, (h,), box, clip)

    def paint_sliding(self, source: Any, pair: tuple[Matrix, Matrix], fronts: tuple[float, float], way: Slide,
                      clip: Sequence[Point] | None = None) -> None:
        box = surround(self, both_outlines(source, pair), clip)
        if box is None:
            return
        x, y = 0.5 * (box[0] + box[2]), 0.5 * (box[1] + box[3])
        level = source.level_for(slide_shrinkage(pair, way, x, y)) if isinstance(source, Texture) else 0
        program = self.card.programs["sliding"]
        program["fronts"].value = fronts
        program["along"].value = way.start, way.width
        self._go("sliding", source, level, pair, box, clip, way.to_wall)

    def _softly(self, name: str, mask: Rule, mix: tuple[Any, Any]) -> None:
        p, patch, wall = self.card.programs[name], mask.patch, mask.patch.wall
        middle = 0.5 * self.width, 0.5 * self.height
        p["middle"].value, p["back"].value = middle, struct.unpack("9f", _columns(_about(middle, mask.back)[0]))
        p["corner"].value, p["right"].value, p["up"].value = sub(wall.corner, patch.eye), wall.right, wall.up
        p["toward"].value, p["chords"].value = patch.toward, patch.chords()
        p["strength"].value, p["rest"].value = patch.strength, float(mask.rest)
        if mask.gain is None:
            p["boost"].value, p["wide"].value, p["narrow"].value = 1.0, (0.0, 0.0, 1.0), (0.0, 0.0, 1.0)
        else:
            wide, narrow = mask.gain.wide, mask.gain.narrow
            p["boost"].value = mask.gain.boost * wide.strength / narrow.strength
            p["wide"].value, p["narrow"].value = wide.row, narrow.row
        self.card.render(name, self, self._whole(), self.box, mix)

    def dim(self, mask: Rule) -> None:
        self._softly("dim", mask, (self.card.gl.ZERO, self.card.gl.SRC_COLOR))

    def blend(self, over: Canvas, mask: Rule) -> None:
        over.texture.use(0)
        self._softly("lay", mask, (self.card.gl.SRC_ALPHA, self.card.gl.ONE_MINUS_SRC_ALPHA))

    def colour(self, shares: Sequence[float]) -> None:
        self.card.programs["even"]["most"].value = tuple(min(1.0, max(0.0, s)) ** (1.0 / GAMMA) for s in shares)
        self.card.render("even", self, self._whole(), self.box, (self.card.gl.ZERO, self.card.gl.SRC_COLOR))

    def fetch(self) -> Raster:
        """The finished picture, back in ordinary memory."""
        out = bytearray(3 * self.width * self.height)
        if self.width % 4 == 0:  # cards hand over four numbers at a time far quicker than three
            packed = self.card.canvas(3 * self.width // 4, self.height)
            self.texture.use(0)
            self.card.render("pack", packed, packed._whole(), packed.box)
            packed.frame.read_into(out, components=4, alignment=1)
        else:
            self.frame.read_into(out, components=3, alignment=1)
        error = self.card.ctx.error
        if error != "GL_NO_ERROR":
            raise RuntimeError(f"the graphics card failed: {error}")
        return Raster(self.width, self.height, out)


_card: Card | None = None


def card() -> Card:
    """The one card there is. Raises what moderngl raises if there is none, or if moderngl is missing."""
    global _card
    if _card is None:
        _card = Card()
        atexit.register(_card.close)  # before Python takes moderngl apart
    return _card


def missing() -> str | None:
    """Why the graphics card cannot draw here, in a few words. None if it can."""
    try:
        card()
    except ImportError:
        return "moderngl is not installed: python -m pip install -r mapping/requirements-card.txt"
    except Exception as e:  # noqa: BLE001 - drivers fail in every way there is
        return f"no OpenGL 3.3 here ({e})"
    return None
