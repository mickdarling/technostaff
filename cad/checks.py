"""Does the design work? Light paths from the simulator traced through the real parts.

The simulator (``sim.staff``) treats the head as ideal: a scanner, a mirror and two
cylinders. Here its rays meet the meshes that will be made, so a part that creeps
into the beam or in front of a camera shows up as lost light.
"""

from __future__ import annotations

import math
from functools import lru_cache

from sim.staff import RingCamera, Staff, aim
from sim.vec import dot, sub, unit

from . import assembly as asm
from .parts import BY_NAME, grams

MM = 1000.0
REACH = 150.0  # the head's farthest corner is nearer than this

# Things light is meant to pass or start from.
CLEAR = {"mirror", "filter_glass", "window_glass", "projector"}
HEAD = tuple(n for n in asm.TILT + asm.PAN if n not in CLEAR) + ("bearing_cap", "pan_housing", "camera_ring")


@lru_cache(maxsize=512)
def _triangles(item: str, el: float | None):
    return [(f.verts[0], f.verts[i], f.verts[i + 1])
            for f in asm.place(item, el).facets for i in range(1, len(f.verts) - 1)]


def _near(items, el, lo, hi):
    """Triangles touching a box, tagged with their item."""
    out = []
    for item in items:
        for tri in _triangles(item, el if item in asm.TILT else None):
            if all(min(p[i] for p in tri) <= hi[i] and max(p[i] for p in tri) >= lo[i] for i in range(3)):
                out.append((item, *tri))
    return out


def _hit(tri, o, d, reach) -> bool:
    """Moller-Trumbore, both faces."""
    _, a, b, c = tri
    e1 = (b[0] - a[0], b[1] - a[1], b[2] - a[2])
    e2 = (c[0] - a[0], c[1] - a[1], c[2] - a[2])
    p = (d[1] * e2[2] - d[2] * e2[1], d[2] * e2[0] - d[0] * e2[2], d[0] * e2[1] - d[1] * e2[0])
    det = e1[0] * p[0] + e1[1] * p[1] + e1[2] * p[2]
    if abs(det) < 1e-12:
        return False
    s = (o[0] - a[0], o[1] - a[1], o[2] - a[2])
    u = (s[0] * p[0] + s[1] * p[1] + s[2] * p[2]) / det
    if u < 0.0 or u > 1.0:
        return False
    q = (s[1] * e1[2] - s[2] * e1[1], s[2] * e1[0] - s[0] * e1[2], s[0] * e1[1] - s[1] * e1[0])
    v = (d[0] * q[0] + d[1] * q[1] + d[2] * q[2]) / det
    if v < 0.0 or u + v > 1.0:
        return False
    return 1e-6 < (e2[0] * q[0] + e2[1] * q[1] + e2[2] * q[2]) / det < reach


def _first_hits(legs, items, el):
    """For each ``(origin, unit direction, length)``, the name of something in the way, or None."""
    ends = [o for o, _, _ in legs] + [tuple(o[i] + r * d[i] for i in range(3)) for o, d, r in legs]
    lo = tuple(min(p[i] for p in ends) for i in range(3))
    hi = tuple(max(p[i] for p in ends) for i in range(3))
    near = _near(items, el, lo, hi)
    return [next((t[0] for t in near if _hit(t, o, d, r)), None) for o, d, r in legs]


def beam(el: float, grid: tuple[int, int] = (13, 9), spread: float = 0.75) -> dict:
    """Trace the raster at one beam elevation (degrees) through the built head.

    ``spread`` is the beam's radius in mm. Returns the fraction of the raster that
    leaves cleanly and what blocked the rest.
    """
    staff = Staff()
    optics = staff.at(aim(0.0, math.radians(el)))
    w, h = staff.proj.width, staff.proj.height
    rays, blocked = [], {}
    count = grid[0] * grid[1]
    for i in range(grid[0]):
        for j in range(grid[1]):
            got = optics.trace(i * w / (grid[0] - 1), j * h / (grid[1] - 1))
            if got is None:
                blocked["mirror size"] = blocked.get("mirror size", 0) + 1
            else:
                rays.append(got)
    start = tuple(MM * x for x in optics.origin)
    legs = []
    for q, out in rays:
        q = tuple(MM * x for x in q)
        for dy in (-spread, spread):
            s = (start[0], start[1] + dy, start[2])
            t = (q[0], q[1] + dy, q[2])
            way = sub(t, s)
            legs.append((s, unit(way), math.hypot(*way) - 0.6))
            legs.append((tuple(t[k] + 0.3 * out[k] for k in range(3)), out, REACH))
    hits = _first_hits(legs, HEAD, el)
    clean = 0
    for k in range(len(rays)):
        cause = next((c for c in hits[4 * k:4 * k + 4] if c), None)
        if cause:
            blocked[cause] = blocked.get(cause, 0) + 1
        else:
            clean += 1
    return {"el": el, "clean": clean / count, "blocked": {k: v / count for k, v in sorted(blocked.items())}}


def beam_camera(el: float, distance: float = 2.5, grid: tuple[int, int] = (13, 9)) -> float:
    """Fraction of the raster on a wall ``distance`` metres away that the beam camera can see."""
    d = asm.dims()
    staff = Staff()
    optics = staff.at(aim(0.0, math.radians(el)))
    lens = (0.0, -d["beam_cam_offset"], MM * optics.origin[2])
    n = optics.normal
    m = tuple(MM * x for x in optics.mirror_point)
    behind = tuple(lens[i] - 2.0 * dot(n, sub(lens, m)) * n[i] for i in range(3))
    w, h = staff.proj.width, staff.proj.height
    legs, tried = [], 0
    for i in range(grid[0]):
        for j in range(grid[1]):
            tried += 1
            o, ray = optics.virtual_ray(i * w / (grid[0] - 1), j * h / (grid[1] - 1))
            spot = tuple(MM * (o[k] + distance * ray[k]) for k in range(3))
            way = unit(sub(spot, behind))
            t = dot(sub(m, behind), n) / dot(way, n)
            q = tuple(behind[k] + t * way[k] for k in range(3))
            if not optics.on_mirror(tuple(x / MM for x in q)):
                continue
            back = sub(lens, q)
            far = math.hypot(*back)
            legs.append((tuple(q[k] + 0.3 * way[k] for k in range(3)), way, REACH))
            legs.append((q, unit(back), far - 6.0))
    items = tuple(n for n in HEAD if n != "beam_camera")
    hits = _first_hits(legs, items, el)
    seen = sum(hits[2 * k] is None and hits[2 * k + 1] is None for k in range(len(legs) // 2))
    return seen / tried


MIRROR_DENSITY = 2.51  # g/cm3, float glass


def tilt_imbalance() -> float:
    """Moment of the tilting parts about the tilt axis, g mm. Motor rotor and pin are symmetrical."""
    axis = asm.dims()["tilt_z"]
    x = z = 0.0
    carrier = asm.place("mirror_carrier").mesh()
    glass = asm.place("mirror").mesh()
    for mesh, mass in ((carrier, grams(BY_NAME["mirror_carrier"], carrier)),
                       (glass, glass.volume() / 1000.0 * MIRROR_DENSITY)):
        c = mesh.centroid()
        x += mass * c[0]
        z += mass * (c[2] - axis)
    return math.hypot(x, z)


def ring(camera: int, step: float = 4.0) -> dict:
    """What one ring camera sees of its own staff.

    Steps through its 90 degree sector and +-72 degrees of elevation. ``blocked_from``
    is the lowest elevation, up or down, at which each item gets in the way.
    """
    cams = RingCamera()
    items = tuple(n for n in asm.ITEMS if n not in ("ring_cameras", "camera_core", "camera_board"))
    stride = max(1, round(step / math.degrees(cams.pitch)))
    rays, lost, found = 0, 0, {}
    for ix in [*range(0, cams.cols, stride), cams.cols - 1]:
        rows = [*range(0, cams.rows, stride), cams.rows - 1]
        for half in ([iy for iy in rows if 2 * iy < cams.rows], [iy for iy in rows if 2 * iy >= cams.rows]):
            legs = []
            for iy in half:
                o, d = cams.ray(camera, ix, iy)
                legs.append((tuple(MM * x for x in o), d, 300.0 / math.hypot(d[0], d[1])))
            for iy, cause in zip(half, _first_hits(legs, items, None)):
                rays += 1
                if cause:
                    lost += 1
                    el = abs(math.degrees(cams.el_min + (iy + 0.5) * cams.pitch))
                    found[cause] = min(el, found.get(cause, 90.0))
    return {"rays": rays, "lost": lost, "blocked_from": found}
