"""3D room, furniture and people as analytic ray-castable primitives.

World frame: metres, z up, floor at z = 0, room corner at the origin.
"""

from __future__ import annotations

import math
from dataclasses import dataclass, field

from .vec import Mat, Vec, along, matvec, rot_z, transpose

EPS = 1e-7


@dataclass(frozen=True)
class Hit:
    t: float
    point: Vec
    normal: Vec
    name: str
    albedo: float


@dataclass(frozen=True)
class Shell:
    """Axis-aligned room seen from the inside: four walls, floor, ceiling."""

    size: Vec
    albedo: float = 0.75

    FACES = ("wall-x0", "wall-x1", "wall-y0", "wall-y1", "floor", "ceiling")

    def hit(self, o: Vec, d: Vec, tmax: float):
        best, face, sign = tmax, -1, 0.0
        for axis in range(3):
            v = d[axis]
            if v > 1e-12:
                t = (self.size[axis] - o[axis]) / v
                if EPS < t < best:
                    best, face, sign = t, 2 * axis + 1, -1.0
            elif v < -1e-12:
                t = -o[axis] / v
                if EPS < t < best:
                    best, face, sign = t, 2 * axis, 1.0
        if face < 0:
            return None
        n = [0.0, 0.0, 0.0]
        n[face // 2] = sign
        return best, tuple(n), self.FACES[face]


@dataclass(frozen=True)
class Box:
    """Solid box, optionally yawed about the vertical axis."""

    name: str
    center: Vec
    size: Vec
    yaw: float = 0.0
    albedo: float = 0.6
    _to_world: Mat = field(init=False, repr=False)
    _to_box: Mat = field(init=False, repr=False)

    def __post_init__(self):
        r = rot_z(self.yaw)
        object.__setattr__(self, "_to_world", r)
        object.__setattr__(self, "_to_box", transpose(r))

    def hit(self, o: Vec, d: Vec, tmax: float):
        rel = (o[0] - self.center[0], o[1] - self.center[1], o[2] - self.center[2])
        if self.yaw:
            rel, d = matvec(self._to_box, rel), matvec(self._to_box, d)
        t0, t1, axis_in = EPS, tmax, -1
        for a in range(3):
            half, v, p = 0.5 * self.size[a], d[a], rel[a]
            if abs(v) < 1e-12:
                if abs(p) > half:
                    return None
                continue
            ta, tb = (-half - p) / v, (half - p) / v
            if ta > tb:
                ta, tb = tb, ta
            if ta > t0:
                t0, axis_in = ta, a
            if tb < t1:
                t1 = tb
            if t0 > t1:
                return None
        if axis_in < 0:  # origin inside the box
            return None
        n = [0.0, 0.0, 0.0]
        n[axis_in] = -1.0 if d[axis_in] > 0 else 1.0
        normal = matvec(self._to_world, tuple(n)) if self.yaw else tuple(n)
        return t0, normal, self.name


@dataclass(frozen=True)
class Sphere:
    name: str
    center: Vec
    radius: float
    albedo: float = 0.6

    def hit(self, o: Vec, d: Vec, tmax: float):
        c, r = self.center, self.radius
        ox, oy, oz = o[0] - c[0], o[1] - c[1], o[2] - c[2]
        b = ox * d[0] + oy * d[1] + oz * d[2]
        disc = b * b - (ox * ox + oy * oy + oz * oz - r * r)
        if disc <= 0.0:
            return None
        t = -b - math.sqrt(disc)
        if not EPS < t < tmax:
            return None
        return t, ((ox + t * d[0]) / r, (oy + t * d[1]) / r, (oz + t * d[2]) / r), self.name


@dataclass(frozen=True)
class Cylinder:
    """Vertical solid cylinder between ``z0`` and ``z1``."""

    name: str
    xy: tuple[float, float]
    radius: float
    z0: float
    z1: float
    albedo: float = 0.6

    def hit(self, o: Vec, d: Vec, tmax: float):
        r = self.radius
        ox, oy = o[0] - self.xy[0], o[1] - self.xy[1]
        a = d[0] * d[0] + d[1] * d[1]
        best = None
        if a > 1e-14:
            b = ox * d[0] + oy * d[1]
            disc = b * b - a * (ox * ox + oy * oy - r * r)
            if disc <= 0.0:
                return None
            t = (-b - math.sqrt(disc)) / a
            if EPS < t < tmax and self.z0 <= o[2] + t * d[2] <= self.z1:
                best = (t, ((ox + t * d[0]) / r, (oy + t * d[1]) / r, 0.0), self.name)
        if abs(d[2]) > 1e-12:  # end caps
            z_cap, nz = (self.z1, 1.0) if d[2] < 0 else (self.z0, -1.0)
            t = (z_cap - o[2]) / d[2]
            if EPS < t < (best[0] if best else tmax):
                x, y = ox + t * d[0], oy + t * d[1]
                if x * x + y * y <= r * r:
                    best = (t, (0.0, 0.0, nz), self.name)
        return best


@dataclass
class Scene:
    shell: Shell
    objects: list = field(default_factory=list)

    def raycast(self, o: Vec, d: Vec, tmax: float = 50.0, extra=()) -> Hit | None:
        """Nearest hit along unit direction ``d``. ``extra`` adds dynamic objects."""
        best, owner = self.shell.hit(o, d, tmax), self.shell
        limit = best[0] if best else tmax
        for group in (self.objects, extra):
            for obj in group:
                h = obj.hit(o, d, limit)
                if h:
                    best, owner, limit = h, obj, h[0]
        if best is None:
            return None
        return Hit(best[0], along(o, d, best[0]), best[1], best[2], owner.albedo)

    def visible(self, a: Vec, b: Vec, slack: float = 2e-3) -> bool:
        """True if nothing in the scene blocks the open segment ``a -> b``."""
        d = (b[0] - a[0], b[1] - a[1], b[2] - a[2])
        length = math.sqrt(d[0] * d[0] + d[1] * d[1] + d[2] * d[2])
        if length <= slack:
            return True
        u = (d[0] / length, d[1] / length, d[2] / length)
        limit = length - slack
        if self.shell.hit(a, u, limit):
            return False
        return all(obj.hit(a, u, limit) is None for obj in self.objects)


@dataclass(frozen=True)
class Person:
    """Standing person. The head sphere is what must never be lit."""

    x: float
    y: float
    eye_height: float = 1.62
    head_radius: float = 0.12

    @property
    def head(self) -> Vec:
        return (self.x, self.y, self.eye_height)

    def solids(self) -> list:
        neck = self.eye_height - self.head_radius
        return [
            Sphere("person-head", self.head, self.head_radius, 0.5),
            Cylinder("person-body", (self.x, self.y), 0.20, 0.0, neck, 0.35),
        ]


def default_room() -> Scene:
    """6.0 x 5.0 x 2.7 m living room with boxes, curves and a rotated cabinet."""
    return Scene(
        Shell((6.0, 5.0, 2.7)),
        [
            Box("sofa", (0.50, 2.60, 0.40), (0.90, 2.00, 0.80), albedo=0.45),
            Box("bookshelf", (5.82, 1.00, 1.00), (0.36, 1.20, 2.00), albedo=0.55),
            Box("chimney", (3.00, 4.85, 1.35), (1.20, 0.30, 2.70), albedo=0.70),
            Box("cabinet", (1.20, 4.20, 0.55), (0.80, 0.45, 1.10), yaw=math.radians(25)),
            Box("table", (4.70, 3.80, 0.73), (1.20, 0.70, 0.04), albedo=0.65),
            Cylinder("table-leg", (4.70, 3.80), 0.05, 0.0, 0.71, 0.4),
            Sphere("globe", (1.20, 4.20, 1.28), 0.18, 0.6),
            Cylinder("lamp", (5.40, 4.50), 0.16, 1.35, 1.70, 0.8),
        ],
    )
