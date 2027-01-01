"""Everything the shaders need for one picture, as one block of numbers: ``uniform vec4 order[SIZE]``.

The sums that need many digits are done here, in double precision. The block's layout is written once, in ``PARTS``, and
the shaders get it as ``#define`` lines. A picture that does not fit is refused, never cut short: a head that was left
out would be lit.
"""
from __future__ import annotations

import math
from array import array
from pathlib import Path

from sim import split_room
from sim.room import Cylinder
from sim.split_room import CORE, FADE, SEAM
from sim.staff import Plate
from sim.vec import Vec, cross, dist, dot, sub

from .. import edge_strip
from ..projection_engine import REACH, Mode, Order, Surface

CELL = 8  # pixels: the mask is made of squares of this size
PEOPLE, SURFACES, NEVER, BLOCKERS, SPOTS = 8, 6, 6, 12, 16  # most of each
GAMMA = 2.2  # from a share of the light to the number a pixel gets
DIM = 0.25  # light on a wall that nobody looks at, as a share of the picture's
DEPTH = 4.0  # m from the wall to the far end of the hall behind it

# name: (how many, vec4s for each)
PARTS = {
    "RASTER": (1, 1),  # width, height, cell, how far light is followed (m)
    "LENS": (1, 1),  # middle of the picture, and 1 / focal length: from a pixel to a slope
    "MANY": (1, 1),  # zones, eye spots, blockers, surfaces that may never be lit
    "ALSO": (1, 1),  # surfaces, viewers, this picture's stamp, width of the edge strip
    "DETAIL": (1, 1),  # 1, or 2 if one pixel of the scene stands for 2 x 2 of the picture
    "STAFF": (4, 1),  # in the staff's frame: where the light seems to come from; the picture's right, down and forward
    "ROOM": (4, 1),  # the same in the room, with the staff leaning as it will
    "MIRROR": (4, 1),  # a point of it + shift; normal + half length; long side + half width; short side + corner
    "ZONE": (PEOPLE, 2),  # near end + radius; far end
    "SPOT": (SPOTS, 1),  # eyes that the camera in the beam sees: x, y, radius, all in pixels
    "BLOCKER": (BLOCKERS, 3),  # 0, x, y, radius; from, to  -  or 1, cos, sin, half thickness; inner, outer; its waist,
                               # the height of that, and the heights below and above at which it is at its full depth
    "BAN": (NEVER, 3),  # a door or a window: three rows from slope to place on it + 0, width, height
    "SURFACE": (SURFACES, 8),  # the same three rows + 0, width, height; corner + plain light; right + rule;
    #                            up + picture's light; shared eye + share of depth; normal
    "VIEWER": (PEOPLE, 2),  # eye; gaze
}
START: dict[str, int] = {}
SIZE = 0
for _name, (_many, _each) in PARTS.items():
    START[_name] = SIZE
    SIZE += _many * _each

NOBODY, SPLIT, LOCK, ONE, ALWAYS = range(5)  # how a surface chooses whose eyes it is drawn for
HERE = Path(__file__).resolve().parent
SHADERS = ("mask", "scene", "last", "small")
HEADS = {"desktop": "#version 330", "old": "#version 140", "es": "#version 300 es"}


class DoesNotFit(ValueError):
    """More heads, walls or blockers than the block has room for."""


def _code(share: float) -> float:
    return min(1.0, max(0.0, share)) ** (1.0 / GAMMA)


def growth(order: Order, cell: float = CELL) -> float:
    """Radians from the middle of a cell to its corners, and a tenth more."""
    p = order.optics.proj
    return 0.5 * math.hypot(p.fov_h * cell / p.width, p.fov_v * cell / p.height) * 1.1


def rows(s: Surface, origin: Vec, axes: tuple[Vec, Vec, Vec]) -> tuple[Vec, Vec, Vec] | None:
    """Three rows that turn a pixel's slope (x, y, 1) into (u, v, 1) / distance on the surface. None if it faces away.

    The last is one over the way the light goes, so of two surfaces the one with the larger number is the nearer.
    """
    normal = cross(s.right, s.up)
    from_corner = sub(origin, s.corner)
    height = dot(from_corner, normal)
    if height <= 1e-6:
        return None
    a, b = dot(from_corner, s.right), dot(from_corner, s.up)
    down = tuple(-dot(axis, normal) / height for axis in axes)
    u = tuple(a * w + dot(axis, s.right) for axis, w in zip(axes, down))
    v = tuple(b * w + dot(axis, s.up) for axis, w in zip(axes, down))
    return u, v, down  # type: ignore[return-value]


def _in_picture(three: tuple[Vec, Vec, Vec], s: Surface, order: Order) -> bool:
    """False only if the surface lies wholly beyond one side of the picture. The block has no room for those."""
    p = order.optics.proj
    x, y = 0.5 * p.width / p.fx, 0.5 * p.height / p.fy
    u, v, w = three
    sides = (w, u, v, tuple(s.width * c - a for a, c in zip(u, w)), tuple(s.height * c - b for b, c in zip(v, w)))
    return all(abs(a) * x + abs(b) * y + c > 0.0 for a, b, c in sides)


def _choice(order: Order, s: Surface) -> tuple[int, Vec, float]:
    """How this surface is shared, and the one eye and depth if there is just one."""
    none = (0.0, 0.0, 0.0)
    if s.use != "picture":
        return NOBODY, none, 0.0
    if order.mode is Mode.CAMERA:
        return (ALWAYS, order.lens.eye, 1.0) if order.lens else (NOBODY, none, 0.0)
    if order.rule == "shared":
        wall = s.wall
        here = [v for v in order.viewers if split_room.looks_at(v, wall)]
        if len(here) >= 2:
            return ONE, *split_room.common(tuple(v.eye for v in here), wall)
    return (LOCK if order.rule == "lock" else SPLIT), none, 0.0


def pack(order: Order, stamp: int = 0, cell: int = CELL, detail: int = 1) -> array:
    """The block, as 32-bit numbers. ``stamp`` marks whose mask and whose picture this is, from 0 to 255."""
    optics, place, p = order.optics, order.place, order.optics.proj
    out = array("f", bytes(16 * SIZE))
    origin = place.point(optics.v_origin)
    axes: tuple[Vec, Vec, Vec] = tuple(place.dir(a) for a in optics.v_axes)  # type: ignore[assignment]

    def put(part: str, k: int, *vectors: tuple[float, ...]) -> None:
        many, each = PARTS[part]
        if k >= many:
            raise DoesNotFit(f"more than {many} in the part {part} of the order")
        at = 4 * (START[part] + k * each)
        for n, v in enumerate(vectors):
            if not all(map(math.isfinite, v)):
                raise ValueError(f"{part} {k} holds something that is not a number")
            out[at + 4 * n:at + 4 * n + len(v)] = array("f", v)

    if p.width % cell or p.height % cell:
        raise ValueError(f"cells of {cell} pixels do not fill {p.width} x {p.height}")
    half = growth(order, cell)
    never = [(s, r) for s in order.room.surfaces if s.use == "never"
             if (r := rows(s, origin, axes)) and _in_picture(r, s, order)]
    # The first in the list wins where two surfaces are at the same place, as in RoomMap.hit.
    shown = sorted(((s, r) for s in order.room.surfaces if s.use != "never"
                    if (r := rows(s, origin, axes)) and _in_picture(r, s, order)),
                   key=lambda e: e[0].width * e[0].height)
    put("RASTER", 0, (p.width, p.height, cell, REACH))
    put("DETAIL", 0, (detail,))
    put("LENS", 0, (0.5 * p.width, 0.5 * p.height, 1.0 / p.fx, 1.0 / p.fy))
    put("MANY", 0, (len(order.zones), len(order.spots), len(optics.occluders), len(never)))
    put("ALSO", 0, (len(shown), len(order.viewers), stamp, edge_strip.WIDE))
    for k, v in enumerate((optics.v_origin, *optics.v_axes)):
        put("STAFF", k, v)
    for k, v in enumerate((origin, *axes)):
        put("ROOM", k, v)
    put("MIRROR", 0, (*optics.mirror_point, optics.shift))
    put("MIRROR", 1, (*optics.normal, optics.half_len))
    put("MIRROR", 2, (*optics.mirror_long, optics.half_wid))
    put("MIRROR", 3, (*optics.mirror_wide, optics.half_len + optics.half_wid - optics.corner))
    for k, z in enumerate(order.zones):
        put("ZONE", k, (*z.near, z.radius + half * (dist(origin, z.far) + z.radius)), z.far)
    for k, (x, y) in enumerate(order.spots):
        put("SPOT", k, (x, y, order.around + half * p.fx))
    for k, b in enumerate(optics.occluders):
        if isinstance(b, Cylinder):
            put("BLOCKER", k, (0.0, *b.xy, b.radius), (b.z0, b.z1))
        elif isinstance(b, Plate):
            put("BLOCKER", k, (1.0, math.cos(b.azimuth), math.sin(b.azimuth), 0.5 * b.thick), (b.inner, b.outer),
                (b.waist, b.slim, b.low, b.high))
        else:
            raise DoesNotFit(f"the shaders do not know the shape of {b}")
    for k, (s, (u, v, w)) in enumerate(never):
        put("BAN", k, u, (*v, s.width), (*w, s.height))
    for k, (s, (u, v, w)) in enumerate(shown):
        rule, eye, share = _choice(order, s)
        put("SURFACE", k, u, (*v, s.width), (*w, s.height), (*s.corner, _code(DIM * order.brightness)),
            (*s.right, rule), (*s.up, _code(order.brightness)), (*eye, share), cross(s.right, s.up))
    for k, viewer in enumerate(order.viewers):
        put("VIEWER", k, viewer.eye, viewer.gaze)
    return out


def head(kind: str = "desktop") -> str:
    """The lines before every shader. Whole numbers and fractions are never mixed in them, or OpenGL ES would refuse."""
    fractions = {"LIMIT": CORE + FADE, "SEAM": SEAM, "DEPTH": DEPTH}
    return "\n".join([HEADS[kind], "precision highp float;", "precision highp int;",
                      *(f"#define {name} {at}" for name, at in START.items()),
                      f"#define SURFACE_ROWS {PARTS['SURFACE'][1]}",
                      *(f"#define {name} {value:.9f}" for name, value in fractions.items()),
                      *(f"#define {name} {k}" for k, name in enumerate(("NOBODY", "SPLIT", "LOCK", "ONE", "ALWAYS"))),
                      f"uniform vec4 order[{SIZE}];", ""])


def shader(name: str, kind: str = "desktop") -> str:
    """One complete fragment shader. ``kind``: desktop, or "es" for the staff's computer. The text is the same."""
    return head(kind) + (HERE / f"{name}.glsl").read_text()


def corners(kind: str = "desktop") -> str:
    """The vertex shader for all four: one triangle that covers everything. Row 0 is the picture's top row."""
    return HEADS[kind] + """
void main() {
    vec2 at = vec2(gl_VertexID == 1 ? 3.0 : -1.0, gl_VertexID == 2 ? 3.0 : -1.0);
    gl_Position = vec4(at, 0.0, 1.0);
}
"""


