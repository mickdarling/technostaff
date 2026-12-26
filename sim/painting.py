"""World-locked illusions: warp content through the recovered mesh and mirror.

Two directions of travel:

* ``render_positions`` is the real-time path. It rasterises the recovered mesh
  through ``Optics.matrix`` (mirror included) into projector pixels, so each
  pixel knows which room point it is about to light. A GPU does this in one pass.
* ``landing_point`` is the physics. It traces the emitted pixel through the true
  optics into the true room. Registration error is the gap between the two.
"""

from __future__ import annotations

import math
from collections.abc import Callable
from dataclasses import dataclass

from .recovery import RoomMesh
from .room import Hit, Scene
from .staff import Optics, Projector
from .vec import Rigid, Vec, add, cross, dot, norm, scale, sub, unit

Colour = tuple[float, float, float]
BLACK: Colour = (0.0, 0.0, 0.0)


@dataclass
class Frame:
    """A projector framebuffer at reduced resolution, with room positions."""

    width: int
    height: int
    step_u: float  # projector pixels per framebuffer pixel
    step_v: float
    position: list  # room point per pixel, or None where the map has a hole
    colour: list

    def pixel_centre(self, i: int, j: int) -> tuple[float, float]:
        return (i + 0.5) * self.step_u, (j + 0.5) * self.step_v

    def sample(self, u: float, v: float) -> Colour:
        i, j = int(u / self.step_u), int(v / self.step_v)
        if 0 <= i < self.width and 0 <= j < self.height:
            return self.colour[j * self.width + i]
        return BLACK


def render_positions(mesh: RoomMesh, optics: Optics, staff_to_room: Rigid,
                     width: int = 160, height: int = 90) -> Frame:
    """Rasterise the mesh into the projector with a z-buffer.

    Interpolates room position perspective-correctly. Pixels no triangle covers
    stay ``None`` and are painted black: never project onto an unmapped surface.
    """
    proj: Projector = optics.proj
    sx, sy = width / proj.width, height / proj.height
    m = optics.matrix(staff_to_room)
    projected = []
    for x, y, z in mesh.vertices:
        w = m[2][0] * x + m[2][1] * y + m[2][2] * z + m[2][3]
        if w < 0.05:
            projected.append(None)
            continue
        projected.append((
            (m[0][0] * x + m[0][1] * y + m[0][2] * z + m[0][3]) / w * sx - 0.5,
            (m[1][0] * x + m[1][1] * y + m[1][2] * z + m[1][3]) / w * sy - 0.5,
            1.0 / w))
    depth = [0.0] * (width * height)  # stores 1/w, larger is nearer
    position: list = [None] * (width * height)
    vertices = mesh.vertices
    for ia, ib, ic in mesh.triangles:
        a, b, c = projected[ia], projected[ib], projected[ic]
        if a is None or b is None or c is None:
            continue
        x_lo, x_hi = min(a[0], b[0], c[0]), max(a[0], b[0], c[0])
        y_lo, y_hi = min(a[1], b[1], c[1]), max(a[1], b[1], c[1])
        if x_hi < 0 or y_hi < 0 or x_lo > width - 1 or y_lo > height - 1:
            continue
        area = (b[0] - a[0]) * (c[1] - a[1]) - (b[1] - a[1]) * (c[0] - a[0])
        if abs(area) < 1e-12:
            continue
        pa, pb, pc = vertices[ia], vertices[ib], vertices[ic]
        for j in range(max(0, math.ceil(y_lo)), min(height - 1, math.floor(y_hi)) + 1):
            for i in range(max(0, math.ceil(x_lo)), min(width - 1, math.floor(x_hi)) + 1):
                wa = ((b[0] - i) * (c[1] - j) - (b[1] - j) * (c[0] - i)) / area
                wb = ((c[0] - i) * (a[1] - j) - (c[1] - j) * (a[0] - i)) / area
                wc = 1.0 - wa - wb
                if wa < -1e-9 or wb < -1e-9 or wc < -1e-9:
                    continue
                qa, qb, qc = wa * a[2], wb * b[2], wc * c[2]
                inv_w = qa + qb + qc
                k = j * width + i
                if inv_w > depth[k]:
                    depth[k] = inv_w
                    position[k] = tuple(
                        (qa * pa[n] + qb * pb[n] + qc * pc[n]) / inv_w for n in range(3))
    return Frame(width, height, 1.0 / sx, 1.0 / sy, position, [BLACK] * (width * height))


def paint(frame: Frame, content: Callable[[Vec], Colour]) -> Frame:
    """Colour each pixel by the room point it will light."""
    frame.colour = [BLACK if p is None else content(p) for p in frame.position]
    return frame


def landing_point(optics: Optics, staff_to_room: Rigid, scene: Scene,
                  u: float, v: float, extra=()) -> Hit | None:
    """Trace projector pixel ``(u, v)`` through the real optics into the room."""
    traced = optics.trace(u, v)
    if traced is None:
        return None
    return scene.raycast(staff_to_room.point(traced[0]), staff_to_room.dir(traced[1]), extra=extra)


def registration_errors(frame: Frame, optics: Optics, staff_to_room: Rigid,
                        scene: Scene, stride: int = 4) -> list[float]:
    """Metres between where content was meant to go and where it lands.

    Measured along the surface actually hit: moving a point through the wall
    does not move the picture on it.
    """
    errors = []
    for j in range(stride // 2, frame.height, stride):
        for i in range(stride // 2, frame.width, stride):
            want = frame.position[j * frame.width + i]
            if want is None:
                continue
            hit = landing_point(optics, staff_to_room, scene, *frame.pixel_centre(i, j))
            if hit is None:
                continue
            gap = sub(want, hit.point)
            errors.append(norm(sub(gap, scale(hit.normal, dot(gap, hit.normal)))))
    return errors


def percentile(values: list[float], q: float) -> float:
    if not values:
        return math.nan
    s = sorted(values)
    pos = q * (len(s) - 1)
    lo = math.floor(pos)
    hi = min(lo + 1, len(s) - 1)
    return s[lo] + (pos - lo) * (s[hi] - s[lo])


# --- content ------------------------------------------------------------------

CYAN: Colour = (0.25, 0.85, 1.0)
GOLD: Colour = (1.0, 0.72, 0.22)


def sigil(x: float, y: float) -> Colour:
    """A techno-mage sigil on the unit disc: rings, a seven-star, tick runes."""
    r = math.hypot(x, y)
    if r > 1.0:
        return BLACK
    a = math.atan2(y, x)
    if 0.94 < r or 0.70 < r < 0.74:
        return CYAN
    if 0.76 < r < 0.92:  # rune band: deterministic glyph cells
        cell = int((a + math.pi) / (2 * math.pi) * 28)
        fx = (a + math.pi) / (2 * math.pi) * 28 - cell
        fy = (r - 0.76) / 0.16
        code = (cell * 2654435761) >> 7
        on = (code >> (int(fx * 3) + 3 * int(fy * 3))) & 1
        return GOLD if on and 0.08 < fx < 0.92 else BLACK
    for k in range(7):  # star chords
        t0, t1 = 2 * math.pi * k / 7 + math.pi / 2, 2 * math.pi * (k + 3) / 7 + math.pi / 2
        ax, ay, bx, by = (0.7 * f(t) for t in (t0, t1) for f in (math.cos, math.sin))
        dx, dy = bx - ax, by - ay
        if abs((x - ax) * dy - (y - ay) * dx) / math.hypot(dx, dy) < 0.018 and r < 0.70:
            return CYAN
    return GOLD if r < 0.07 else BLACK


@dataclass(frozen=True)
class Decal:
    """A picture pinned to a place in the room, ignoring surfaces far from it."""

    centre: Vec
    normal: Vec
    up: Vec
    radius: float
    picture: Callable[[float, float], Colour] = sigil
    thickness: float = 0.08

    def __call__(self, p: Vec) -> Colour:
        rel = sub(p, self.centre)
        if abs(dot(rel, self.normal)) > self.thickness:
            return BLACK
        right = cross(self.up, self.normal)
        return self.picture(dot(rel, right) / self.radius, dot(rel, self.up) / self.radius)


@dataclass(frozen=True)
class ViewerLocked:
    """An anamorphic illusion: correct from one eye point, across any geometry."""

    eye: Vec
    target: Vec
    half_angle: float  # tangent of the picture's half width
    picture: Callable[[float, float], Colour] = sigil

    def coordinates(self, p: Vec) -> tuple[float, float] | None:
        f = unit(sub(self.target, self.eye))
        right = unit(cross(f, (0.0, 0.0, 1.0)))
        up = cross(right, f)
        rel = sub(p, self.eye)
        w = dot(rel, f)
        if w <= 1e-6:
            return None
        return dot(rel, right) / w / self.half_angle, dot(rel, up) / w / self.half_angle

    def __call__(self, p: Vec) -> Colour:
        xy = self.coordinates(p)
        return BLACK if xy is None else self.picture(*xy)


def flat_screen_frame(optics: Optics, staff_to_room: Rigid, distance: float,
                      width: int = 160, height: int = 90) -> Frame:
    """What an uncorrected projector assumes: a flat screen square to the beam."""
    proj = optics.proj
    frame = Frame(width, height, proj.width / width, proj.height / height, [],
                  [BLACK] * (width * height))
    o, axis = optics.v_origin, optics.v_axes[2]
    for j in range(height):
        for i in range(width):
            _, d = optics.virtual_ray(*frame.pixel_centre(i, j))
            frame.position.append(staff_to_room.point(add(o, scale(d, distance / dot(d, axis)))))
    return frame
