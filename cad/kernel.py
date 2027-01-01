"""Solid modelling in plain Python: exact-plane booleans and watertight meshes.

A :class:`Solid` is a closed boundary made of convex planar facets. Booleans use
binary space partition trees, built only from the facets near the overlap, so a
small hole in a large part stays cheap. Every facet remembers which plane it came
from. That makes coplanar faces an exact test instead of a guess, and lets
:meth:`Solid.mesh` merge fragments back into whole faces before triangulating.

Units are millimetres. Facets run anticlockwise seen from outside.
"""

from __future__ import annotations

import math
import struct
import sys
from collections import defaultdict
from collections.abc import Iterable, Sequence
from dataclasses import dataclass
from pathlib import Path

Point = tuple[float, float, float]

EPS = 1e-5  # a point this close to a plane is on it
SAME = 1e-6  # and a facet belongs to a plane that is known already if its corners are this close
WELD = 1e-4  # vertices this close are one vertex; far below any printed detail
_BOX = 1e-2  # clearance added around the working box of a boolean

sys.setrecursionlimit(max(sys.getrecursionlimit(), 20000))  # tree depth ~ facet count of a tool


class CadError(Exception):
    """The geometry could not be built or is not a closed solid."""


# --- planes ---------------------------------------------------------------------

_planes: list[tuple[float, float, float, float]] = [(0.0, 0.0, 0.0, 0.0)]  # ids start at 1
_plane_ids: dict[tuple[int, int, int, int], list[int]] = {}


def _plane_key(p, sign):
    return (round(sign * p[0] * 1e6), round(sign * p[1] * 1e6), round(sign * p[2] * 1e6),
            round(sign * p[3] * 1e5))


def plane_id(p: tuple[float, float, float, float], on: Iterable[Point] = ()) -> int:
    """Signed id of plane ``n.x = d``. The same plane facing the other way is ``-id``.

    The points ``on`` it have to lie on the plane that is known already, too. A part from an STL file has rounded
    corners, and so a plane that is almost that of an exact part. Far from the origin "almost" is too little: the exact
    part's facets would be off their own plane, and a boolean could lose a piece of it.
    """
    for sign in (1, -1):
        for found in _plane_ids.get(_plane_key(p, sign), ()):
            a, b, c, d = _planes[found]
            if all(-SAME < a * x + b * y + c * z - d < SAME for x, y, z in on):
                return sign * found
    _planes.append(p)
    _plane_ids.setdefault(_plane_key(p, 1.0), []).append(len(_planes) - 1)
    return len(_planes) - 1


def plane(pid: int) -> tuple[float, float, float, float]:
    n = _planes[abs(pid)]
    return n if pid > 0 else (-n[0], -n[1], -n[2], -n[3])


# --- facets ---------------------------------------------------------------------

@dataclass(frozen=True)
class Skin:
    """The round surface that a facet stands for. ``cad.step`` needs it; meshes and drawings do not.

    A point at height ``t`` over ``at`` along ``axis`` lies ``radius + slope * t`` from the axis. With a ``tube`` it is
    a ring: a tube of that radius, bent round the axis at ``radius``. ``x`` points from the axis at a corner of the
    facets.
    """

    at: Point
    axis: Point
    x: Point
    radius: float
    slope: float = 0.0
    tube: float = 0.0

    def moved(self, m) -> Skin:
        def turn(v):
            return tuple(row[0] * v[0] + row[1] * v[1] + row[2] * v[2] for row in m)
        at = tuple(a + row[3] for a, row in zip(turn(self.at), m))
        return Skin(at, turn(self.axis), turn(self.x), self.radius, self.slope, self.tube)


class Facet:
    __slots__ = ("verts", "pid", "lo", "hi", "skin")

    def __init__(self, verts: Sequence[Point], pid: int = 0, skin: Skin | None = None):
        self.verts = tuple(verts)
        self.pid = pid or _facet_plane(self.verts)
        self.skin = skin
        xs, ys, zs = zip(*self.verts)
        self.lo, self.hi = (min(xs), min(ys), min(zs)), (max(xs), max(ys), max(zs))

    def flipped(self) -> Facet:
        return Facet(self.verts[::-1], -self.pid, self.skin)


def _newell(verts):
    nx = ny = nz = 0.0
    for (x0, y0, z0), (x1, y1, z1) in zip(verts, (*verts[1:], verts[0])):
        nx += (y0 - y1) * (z0 + z1)
        ny += (z0 - z1) * (x0 + x1)
        nz += (x0 - x1) * (y0 + y1)
    return nx, ny, nz


def _facet_plane(verts) -> int:
    nx, ny, nz = _newell(verts)
    size = math.sqrt(nx * nx + ny * ny + nz * nz)
    if size < 1e-12:
        raise CadError("facet has no area")
    nx, ny, nz = nx / size, ny / size, nz / size
    k = len(verts)
    d = sum(nx * v[0] + ny * v[1] + nz * v[2] for v in verts) / k
    return plane_id((nx, ny, nz, d), verts)


def _split(facet: Facet, node_pid: int):
    """Split by a plane. Returns ``(coplanar, front, back)``; two of them are None or False."""
    if abs(facet.pid) == abs(node_pid):
        return True, None, None
    nx, ny, nz, d = _planes[node_pid] if node_pid > 0 else plane(node_pid)
    lo, hi = facet.lo, facet.hi
    # Fast reject on the bounding box before touching every vertex.
    centre = (0.5 * (nx * (lo[0] + hi[0]) + ny * (lo[1] + hi[1]) + nz * (lo[2] + hi[2]))) - d
    reach = 0.5 * (abs(nx) * (hi[0] - lo[0]) + abs(ny) * (hi[1] - lo[1]) + abs(nz) * (hi[2] - lo[2]))
    if centre > reach + EPS:
        return False, facet, None
    if centre < -reach - EPS:
        return False, None, facet
    verts = facet.verts
    side = [nx * v[0] + ny * v[1] + nz * v[2] - d for v in verts]
    top, bottom = max(side), min(side)
    if top <= EPS and bottom >= -EPS:
        return True, None, None
    if bottom >= -EPS:
        return False, facet, None
    if top <= EPS:
        return False, None, facet
    front, back = [], []
    for i, v in enumerate(verts):
        s = side[i]
        if s >= -EPS:
            front.append(v)
        if s <= EPS:
            back.append(v)
        j = i + 1 if i + 1 < len(verts) else 0
        t = side[j]
        if (s > EPS and t < -EPS) or (s < -EPS and t > EPS):
            w = verts[j]
            # Same answer whichever facet asks: always interpolate from the lower vertex.
            a, b, sa, sb = (v, w, s, t) if v < w else (w, v, t, s)
            f = sa / (sa - sb)
            cut = (a[0] + f * (b[0] - a[0]), a[1] + f * (b[1] - a[1]), a[2] + f * (b[2] - a[2]))
            front.append(cut)
            back.append(cut)
    return False, Facet(front, facet.pid, facet.skin), Facet(back, facet.pid, facet.skin)


# --- trees ----------------------------------------------------------------------

IN, OUT = "in", "out"


class _Node:
    __slots__ = ("pid", "front", "back")

    def __init__(self, pid, front, back):
        self.pid, self.front, self.back = pid, front, back


def _tree(facets: list[Facet], fallback):
    """Partition tree of a closed boundary; leaves say IN or OUT."""
    if not facets:
        return fallback
    best = facets[0]
    if len(facets) > 8:  # sample a few planes and keep the one that cuts least
        score = None
        step = max(1, len(facets) // 6)
        sample = facets[::max(1, len(facets) // 40)]
        for cand in facets[::step]:
            cuts = front = back = 0
            for f in sample:
                same, a, b = _split(f, cand.pid)
                if not same:
                    front += a is not None
                    back += b is not None
                    cuts += a is not None and b is not None
            value = 6 * cuts + abs(front - back)
            if score is None or value < score:
                best, score = cand, value
    front, back = [], []
    for f in facets:
        same, a, b = _split(f, best.pid)
        if same:
            continue
        if a is not None:
            front.append(a)
        if b is not None:
            back.append(b)
    return _Node(best.pid, _tree(front, OUT), _tree(back, IN))


def _clip(facet: Facet, node, want: str, side: int) -> list[Facet]:
    """Pieces of ``facet`` lying in ``want`` space.

    For a facet in a face plane, ``side`` picks which of its two sides is tested:
    +1 the outside of the facet, -1 the material behind it.
    """
    if node is IN or node is OUT:
        return [facet] if node is want else []
    same, a, b = _split(facet, node.pid)
    if same:
        n, m = plane(facet.pid), plane(node.pid)
        ahead = (n[0] * m[0] + n[1] * m[1] + n[2] * m[2]) * side > 0.0
        return _clip(facet, node.front if ahead else node.back, want, side)
    if b is None:
        return _clip(a, node.front, want, side)
    if a is None:
        return _clip(b, node.back, want, side)
    fa, fb = _clip(a, node.front, want, side), _clip(b, node.back, want, side)
    if len(fa) == 1 and fa[0] is a and len(fb) == 1 and fb[0] is b:
        return [facet]  # nothing was removed, so do not keep the cut
    return fa + fb


def _box_facets(lo: Point, hi: Point) -> list[Facet]:
    x0, y0, z0 = lo
    x1, y1, z1 = hi
    return [
        Facet(((x0, y0, z0), (x0, y1, z0), (x1, y1, z0), (x1, y0, z0))),
        Facet(((x0, y0, z1), (x1, y0, z1), (x1, y1, z1), (x0, y1, z1))),
        Facet(((x0, y0, z0), (x1, y0, z0), (x1, y0, z1), (x0, y0, z1))),
        Facet(((x0, y1, z0), (x0, y1, z1), (x1, y1, z1), (x1, y1, z0))),
        Facet(((x0, y0, z0), (x0, y0, z1), (x0, y1, z1), (x0, y1, z0))),
        Facet(((x1, y0, z0), (x1, y1, z0), (x1, y1, z1), (x1, y0, z1))),
    ]


def _apart(lo_a, hi_a, lo_b, hi_b, gap=0.0) -> bool:
    return any(hi_a[i] < lo_b[i] - gap or hi_b[i] < lo_a[i] - gap for i in range(3))


class Solid:
    """A closed polyhedron with boolean operations."""

    __slots__ = ("facets", "lo", "hi", "colour")

    def __init__(self, facets: Iterable[Facet], colour=None):
        self.facets = list(facets)
        self.colour = colour
        if self.facets:
            self.lo = tuple(min(f.lo[i] for f in self.facets) for i in range(3))
            self.hi = tuple(max(f.hi[i] for f in self.facets) for i in range(3))
        else:
            self.lo = self.hi = (0.0, 0.0, 0.0)

    def __bool__(self):
        return bool(self.facets)

    # -- queries
    def volume(self) -> float:
        total = 0.0
        for f in self.facets:
            v = f.verts
            for i in range(1, len(v) - 1):
                total += _det(v[0], v[i], v[i + 1])
        return total / 6.0

    def contains(self, p: Point) -> bool:
        """Winding number test, exact for closed boundaries."""
        total = 0.0
        for f in self.facets:
            v = f.verts
            for i in range(1, len(v) - 1):
                total += _solid_angle(p, v[0], v[i], v[i + 1])
        return total > 2.0 * math.pi

    def _region_tree(self, other: Solid):
        """Tree answering 'inside self?' for any facet of ``other``."""
        lo = tuple(max(self.lo[i], other.lo[i]) - _BOX for i in range(3))
        hi = tuple(min(self.hi[i], other.hi[i]) + _BOX for i in range(3))
        walls = _box_facets(lo, hi)
        near = [f for f in self.facets if not _apart(f.lo, f.hi, lo, hi)]
        for w in walls:
            kept = []
            for f in near:
                same, _, b = _split(f, w.pid)
                if not same and b is not None:
                    kept.append(b)
            near = kept
        if near:
            node = _tree(near, OUT)
        else:
            node = IN if self.contains(tuple(0.5 * (lo[i] + hi[i]) for i in range(3))) else OUT
        for w in walls:
            node = _Node(w.pid, OUT, node)
        return node

    # -- booleans
    def __or__(self, other: Solid) -> Solid:
        if not self or not other:
            return self or other
        if _apart(self.lo, self.hi, other.lo, other.hi, EPS):
            return Solid(self.facets + other.facets, self.colour)
        in_b, in_a = other._region_tree(self), self._region_tree(other)
        out = [p for f in self.facets for p in _clip(f, in_b, OUT, 1)]
        out += [q for f in other.facets for p in _clip(f, in_a, OUT, 1) for q in _clip(p, in_a, OUT, -1)]
        return Solid(out, self.colour)

    def __sub__(self, other: Solid) -> Solid:
        if not self or not other or _apart(self.lo, self.hi, other.lo, other.hi):
            return self
        in_b, in_a = other._region_tree(self), self._region_tree(other)
        out = [p for f in self.facets for p in _clip(f, in_b, OUT, -1)]
        out += [q.flipped() for f in other.facets
                for p in _clip(f, in_a, IN, 1) for q in _clip(p, in_a, IN, -1)]
        return Solid(out, self.colour)

    def __and__(self, other: Solid) -> Solid:
        if not self or not other or _apart(self.lo, self.hi, other.lo, other.hi):
            return Solid([])
        in_b, in_a = other._region_tree(self), self._region_tree(other)
        out = [p for f in self.facets for p in _clip(f, in_b, IN, -1)]
        out += [q for f in other.facets for p in _clip(f, in_a, IN, 1) for q in _clip(p, in_a, IN, -1)]
        return Solid(out, self.colour)

    # -- placement
    def transform(self, m: Sequence[Sequence[float]]) -> Solid:
        """Apply a 3x4 matrix. Mirrored parts keep outward winding."""
        a, b, c = m
        det = (a[0] * (b[1] * c[2] - b[2] * c[1]) - a[1] * (b[0] * c[2] - b[2] * c[0])
               + a[2] * (b[0] * c[1] - b[1] * c[0]))
        out = []
        skins: dict[Skin | None, Skin | None] = {None: None}
        for f in self.facets:
            v = [(a[0] * x + a[1] * y + a[2] * z + a[3], b[0] * x + b[1] * y + b[2] * z + b[3],
                  c[0] * x + c[1] * y + c[2] * z + c[3]) for x, y, z in f.verts]
            if f.skin not in skins:
                skins[f.skin] = f.skin.moved(m)
            out.append(Facet(v if det > 0 else v[::-1], skin=skins[f.skin]))
        return Solid(out, self.colour)

    def mesh(self) -> Mesh:
        return _build_mesh(self.facets)


def _det(a, b, c) -> float:
    return (a[0] * (b[1] * c[2] - b[2] * c[1]) - a[1] * (b[0] * c[2] - b[2] * c[0])
            + a[2] * (b[0] * c[1] - b[1] * c[0]))


def _solid_angle(p, a, b, c) -> float:
    """Signed solid angle of a triangle seen from ``p`` (van Oosterom and Strackee)."""
    a = (a[0] - p[0], a[1] - p[1], a[2] - p[2])
    b = (b[0] - p[0], b[1] - p[1], b[2] - p[2])
    c = (c[0] - p[0], c[1] - p[1], c[2] - p[2])
    la, lb, lc = math.hypot(*a), math.hypot(*b), math.hypot(*c)
    ab = a[0] * b[0] + a[1] * b[1] + a[2] * b[2]
    bc = b[0] * c[0] + b[1] * c[1] + b[2] * c[2]
    ca = c[0] * a[0] + c[1] * a[1] + c[2] * a[2]
    return 2.0 * math.atan2(_det(a, b, c), la * lb * lc + ab * lc + bc * la + ca * lb)


# --- primitives -------------------------------------------------------------------

def box(lo: Point, hi: Point) -> Solid:
    if any(hi[i] - lo[i] <= 0 for i in range(3)):
        raise CadError(f"box has no volume: {lo} {hi}")
    return Solid(_box_facets(lo, hi))


ROUND = 12  # a polygon with at least this many corners stands for a circle


def _arcs(loop) -> list[tuple[float, float, float] | None]:
    """For each edge of a polygon the circle it is a chord of, or None: centre and radius.

    Three edges or more of one length, each turned by the same angle from the last, are an arc."""
    n = len(loop)
    edge = [(loop[(i + 1) % n][0] - loop[i][0], loop[(i + 1) % n][1] - loop[i][1]) for i in range(n)]
    size = [math.hypot(*e) for e in edge]
    turn: list[float | None] = []  # at the end of each edge
    for i in range(n):
        a, b = edge[i], edge[(i + 1) % n]
        angle = math.atan2(a[0] * b[1] - a[1] * b[0], a[0] * b[0] + a[1] * b[1])
        same = abs(size[i] - size[(i + 1) % n]) < 1e-6 * size[i] and 1e-3 < abs(angle) < 2.0 * math.pi / ROUND + 1e-6
        turn.append(angle if same else None)

    out: list[tuple[float, float, float] | None] = [None] * n
    for i in range(n):
        for j in (i - 2, i - 1, i):  # edge i is the last, the middle or the first of three
            here, after = turn[j], turn[(j + 1) % n]
            if here is None or after is None or abs(here - after) > 1e-6:
                continue
            (x, y), (ex, ey) = loop[j], edge[j]
            r = 0.5 * size[j] / math.sin(0.5 * here)  # to the left, if the arc turns left
            deep = r * math.cos(0.5 * here) / size[j]
            out[i] = (x + 0.5 * ex - deep * ey, y + 0.5 * ey + deep * ex, abs(r))
            break
    return out


def prism(loop: Sequence[tuple[float, float]], z0: float, z1: float) -> Solid:
    """Extrude a simple polygon, convex or not."""
    loop = _clean_loop(loop)
    n = len(loop)
    convex = all(_cross2(loop[i - 1], loop[i], loop[(i + 1) % n]) >= -1e-9 for i in range(n))
    caps = [tuple(range(n))] if convex else triangulate([loop])
    facets, arcs = [], _arcs(loop)
    for cap in caps:
        facets.append(Facet([(*loop[i], z1) for i in cap]))
        facets.append(Facet([(*loop[i], z0) for i in reversed(cap)]))
    for i in range(n):
        (x0, y0), (x1, y1) = loop[i], loop[(i + 1) % n]
        skin = None
        if (arc := arcs[i]) is not None:
            cx, cy, r = arc
            skin = Skin((cx, cy, z0), (0.0, 0.0, 1.0), ((x0 - cx) / r, (y0 - cy) / r, 0.0), r)
        facets.append(Facet(((x0, y0, z0), (x1, y1, z0), (x1, y1, z1), (x0, y0, z1)), skin=skin))
    return Solid(facets)


def cone(h: float, r0: float, r1: float, directions: Sequence[tuple[float, float]]) -> Solid:
    """Frustum on z in [0, h]; ``directions`` are the unit vectors of its facets' corners."""
    n = len(directions)
    low = [(r0 * c, r0 * s, 0.0) for c, s in directions]
    top = [(r1 * c, r1 * s, h) for c, s in directions]
    facets = []
    if r0 > 0:
        facets.append(Facet(low[::-1]))
    if r1 > 0:
        facets.append(Facet(top))
    skin = None if n < ROUND else Skin((0.0, 0.0, 0.0), (0.0, 0.0, 1.0), (*directions[0], 0.0), r0, (r1 - r0) / h)
    for i in range(n):
        j = (i + 1) % n
        if r0 <= 0:
            facets.append(Facet((low[i], top[j], top[i]), skin=skin))
        elif r1 <= 0:
            facets.append(Facet((low[i], low[j], top[i]), skin=skin))
        else:
            facets.append(Facet((low[i], low[j], top[j], top[i]), skin=skin))
    return Solid(facets)


def _turned_skins(loop, directions) -> list[Skin | None]:
    """The surface that each edge of a profile sweeps out: cylinder, cone or ring. None if it is flat."""
    (c0, s0), (c1, s1) = directions[0], directions[1]
    if math.atan2(abs(c0 * s1 - s0 * c1), c0 * c1 + s0 * s1) > 2.0 * math.pi / ROUND + 1e-6:
        return [None] * len(loop)
    up, x = (0.0, 0.0, 1.0), (c0, s0, 0.0)
    out: list[Skin | None] = []
    for arc, (r0, z0), (r1, z1) in zip(_arcs(loop), loop, (*loop[1:], loop[0])):
        if arc and arc[0] > 1e-6:
            out.append(Skin((0.0, 0.0, arc[1]), up, x, arc[0], tube=arc[2]))
        elif abs(z1 - z0) < 1e-9:
            out.append(None)
        else:
            out.append(Skin((0.0, 0.0, z0), up, x, r0, (r1 - r0) / (z1 - z0)))
    return out


def revolve(loop: Sequence[tuple[float, float]], directions, closed: bool = True) -> Solid:
    """Revolve an (r, z) polygon through the given facet directions."""
    loop = _clean_loop(loop)
    if any(r < -1e-9 for r, _ in loop):
        raise CadError("profile crosses the axis of revolution")
    n, k = len(loop), len(directions)
    facets, skins = [], _turned_skins(loop, directions)
    for a in range(k if closed else k - 1):
        (c0, s0), (c1, s1) = directions[a], directions[(a + 1) % k]
        for i in range(n):
            (r0, z0), (r1, z1) = loop[i], loop[(i + 1) % n]
            corners = [(r0 * c0, r0 * s0, z0), (r0 * c1, r0 * s1, z0),
                       (r1 * c1, r1 * s1, z1), (r1 * c0, r1 * s0, z1)]
            if r0 <= 1e-9 and r1 <= 1e-9:
                continue
            if r0 <= 1e-9:
                corners.pop(1)
            elif r1 <= 1e-9:
                corners.pop(3)
            facets.append(Facet(corners, skin=skins[i]))
    if not closed:
        for tri in triangulate([loop]):
            for (c, s), order in ((directions[0], tri), (directions[-1], tri[::-1])):
                facets.append(Facet([(loop[i][0] * c, loop[i][0] * s, loop[i][1]) for i in order]))
    return Solid(facets)


# --- polygons with holes ------------------------------------------------------------

def _cross2(a, b, c) -> float:
    return (b[0] - a[0]) * (c[1] - a[1]) - (b[1] - a[1]) * (c[0] - a[0])


def _area2(loop) -> float:
    return 0.5 * sum(a[0] * b[1] - a[1] * b[0] for a, b in zip(loop, (*loop[1:], loop[0])))


def _clean_loop(loop):
    out = [p for i, p in enumerate(loop) if math.dist(p, loop[i - 1]) > 1e-9]
    if len(out) < 3 or abs(_area2(out)) < 1e-12:
        raise CadError("polygon has no area")
    return out if _area2(out) > 0 else out[::-1]


def _in_triangle(p, a, b, c, slack: float) -> bool:
    """Is ``p`` inside, or within ``slack`` of the edge?"""
    return (_cross2(a, b, p) >= -slack * math.dist(a, b) and _cross2(b, c, p) >= -slack * math.dist(b, c)
            and _cross2(c, a, p) >= -slack * math.dist(c, a))


def _crosses(a, b, c, d) -> bool:
    """Do segments ab and cd touch anywhere other than at a shared endpoint?"""
    if a in (c, d) or b in (c, d):
        shared = a if a in (c, d) else b
        p, q = (b if shared == a else a), (d if shared == c else c)
        along = (p[0] - shared[0]) * (q[0] - shared[0]) + (p[1] - shared[1]) * (q[1] - shared[1])
        return abs(_cross2(shared, p, q)) < 1e-9 and along > 0
    d1, d2, d3, d4 = _cross2(c, d, a), _cross2(c, d, b), _cross2(a, b, c), _cross2(a, b, d)
    if ((d1 > 1e-12) != (d2 > 1e-12) or min(abs(d1), abs(d2)) <= 1e-12) and (
            (d3 > 1e-12) != (d4 > 1e-12) or min(abs(d3), abs(d4)) <= 1e-12):
        def spans(lo0, hi0, lo1, hi1):
            return max(min(lo0, hi0), min(lo1, hi1)) <= min(max(lo0, hi0), max(lo1, hi1)) + 1e-12
        return spans(a[0], b[0], c[0], d[0]) and spans(a[1], b[1], c[1], d[1])
    return False


def triangulate(loops: Sequence[Sequence[tuple[float, float]]]) -> list[tuple[int, int, int]]:
    """Ear-clip one outer loop (anticlockwise) with holes (clockwise).

    Indices refer to the concatenation of all loops. Every input vertex is used,
    including those in the middle of straight edges.
    """
    points = [p for loop in loops for p in loop]
    ring = list(range(len(loops[0])))
    holes, start = [], len(loops[0])
    for loop in loops[1:]:
        holes.append(list(range(start, start + len(loop))))
        start += len(loop)
    holes.sort(key=lambda h: -max(points[i][0] for i in h))
    for n, hole in enumerate(holes):
        k = max(range(len(hole)), key=lambda i: points[hole[i]])
        m = points[hole[k]]
        walls = [(points[r[i - 1]], points[r[i]]) for r in (ring, *holes[n:]) for i in range(len(r))]
        for pos in sorted(range(len(ring)), key=lambda i: math.dist(points[ring[i]], m)):
            p = points[ring[pos]]
            before, after = points[ring[pos - 1]], points[ring[(pos + 1) % len(ring)]]
            # The bridge must leave p into the interior angle, not along a duplicate vertex's far side.
            if _cross2(before, p, after) >= 0:
                inside = _cross2(before, p, m) > 0 and _cross2(p, after, m) > 0
            else:
                inside = _cross2(before, p, m) > 0 or _cross2(p, after, m) > 0
            if inside and not any(_crosses(p, m, a, b) for a, b in walls):
                break
        else:
            raise CadError("no bridge to hole")
        ring = ring[:pos + 1] + hole[k:] + hole[:k + 1] + ring[pos:]

    triangles = []
    while len(ring) > 3:
        # Keep clear of vertices on straight edges first; relax only if that leaves no ear.
        best = next((i for i in (_ear(points, ring, slack) for slack in (2 * WELD, 1e-9)) if i is not None), None)
        if best is None:  # everything left is on one line
            best = min(range(len(ring)), key=lambda i: abs(_cross2(
                points[ring[i - 1]], points[ring[i]], points[ring[(i + 1) % len(ring)]])))
        triangles.append((ring[best - 1], ring[best], ring[(best + 1) % len(ring)]))
        ring.pop(best)
    triangles.append(tuple(ring))
    return _fix_flat(points, triangles)


def _ear(points, ring, slack: float) -> int | None:
    """Position of a well-shaped ear, or None."""
    size = len(ring)
    corner = [_cross2(points[ring[i - 1]], points[ring[i]], points[ring[(i + 1) % size]]) for i in range(size)]
    span = [math.dist(points[ring[i - 1]], points[ring[(i + 1) % size]]) for i in range(size)]
    blunt = {ring[i] for i in range(size) if corner[i] <= slack * span[i]}
    best, best_score = None, 0.0
    for i in range(size):
        if corner[i] <= slack * span[i]:
            continue
        a, b, c = points[ring[i - 1]], points[ring[i]], points[ring[(i + 1) % size]]
        score = corner[i] / max(math.dist(a, b), math.dist(b, c), span[i]) ** 2
        if score <= best_score:
            continue
        if any(points[r] not in (a, b, c) and _in_triangle(points[r], a, b, c, slack) for r in blunt):
            continue
        best, best_score = i, score
        if score > 0.35:
            break
    return best


def _fix_flat(points, triangles):
    """Swap edges until no triangle is a sliver of zero area (a vertex on a straight edge)."""
    tiny = set()  # real triangles, just very small
    for _ in range(2 * len(triangles)):
        flat = next((t for t in triangles if t not in tiny
                     and _cross2(points[t[0]], points[t[1]], points[t[2]]) <= 1e-6), None)
        if flat is None:
            return triangles
        spin = max(range(3), key=lambda i: math.dist(points[flat[i]], points[flat[(i + 1) % 3]]))
        a, b, mid = flat[spin], flat[(spin + 1) % 3], flat[(spin + 2) % 3]
        for t in triangles:
            for i in range(3):
                if t is not flat and t[i] == b and t[(i + 1) % 3] == a:
                    far = t[(i + 2) % 3]
                    triangles.remove(t)
                    triangles.remove(flat)
                    triangles += [(b, mid, far), (mid, a, far)]
                    break
            else:
                continue
            break
        else:
            if abs(_cross2(*(points[i] for i in flat))) < 1e-10:
                raise CadError("flat triangle on a boundary")
            tiny.add(flat)
    raise CadError("flat triangles remain")


# --- meshes -----------------------------------------------------------------------

@dataclass
class Mesh:
    """Indexed triangles plus the face plane each triangle belongs to."""

    points: list[Point]
    triangles: list[tuple[int, int, int]]
    faces: list[int]

    @property
    def lo(self) -> Point:
        return tuple(min(p[i] for p in self.points) for i in range(3))

    @property
    def hi(self) -> Point:
        return tuple(max(p[i] for p in self.points) for i in range(3))

    @property
    def size(self) -> Point:
        lo, hi = self.lo, self.hi
        return tuple(hi[i] - lo[i] for i in range(3))

    def volume(self) -> float:
        p = self.points
        return math.fsum(_det(p[a], p[b], p[c]) for a, b, c in self.triangles) / 6.0

    def area(self) -> float:
        return math.fsum(0.5 * math.hypot(*_normal(*(self.points[i] for i in t))) for t in self.triangles)

    def centroid(self) -> Point:
        total, moment = 0.0, [0.0, 0.0, 0.0]
        for t in self.triangles:
            a, b, c = (self.points[i] for i in t)
            v = _det(a, b, c)
            total += v
            for i in range(3):
                moment[i] += v * (a[i] + b[i] + c[i]) / 4.0
        return tuple(m / total for m in moment)

    def problems(self) -> list[str]:
        """Everything that would stop this being a printable solid; empty is good."""
        found = []
        if not self.triangles:
            return ["no triangles"]
        edges = defaultdict(int)
        for t in self.triangles:
            if len(set(t)) < 3:
                found.append(f"triangle repeats a vertex: {t}")
            for i in range(3):
                edges[t[i], t[(i + 1) % 3]] += 1
        doubled = sum(n > 1 for n in edges.values())
        lonely = sum((b, a) not in edges for a, b in edges)
        flat = sum(math.hypot(*_normal(*(self.points[i] for i in t))) < 1e-9 for t in self.triangles)
        if doubled:
            found.append(f"{doubled} edges used twice in the same direction")
        if lonely:
            found.append(f"{lonely} edges without an opposite partner")
        if flat:
            found.append(f"{flat} triangles with no area")
        if self.volume() <= 0:
            found.append("volume is not positive, so faces point inwards")
        return found

    def shells(self) -> int:
        """Number of separate bodies of triangles joined by edges."""
        owner = {}
        parent = list(range(len(self.triangles)))

        def root(i):
            while parent[i] != i:
                parent[i] = parent[parent[i]]
                i = parent[i]
            return i

        for n, t in enumerate(self.triangles):
            for i in range(3):
                key = frozenset((t[i], t[(i + 1) % 3]))
                if key in owner:
                    parent[root(n)] = root(owner[key])
                else:
                    owner[key] = n
        return len({root(i) for i in range(len(parent))})


def _normal(a, b, c):
    u = (b[0] - a[0], b[1] - a[1], b[2] - a[2])
    v = (c[0] - a[0], c[1] - a[1], c[2] - a[2])
    return (u[1] * v[2] - u[2] * v[1], u[2] * v[0] - u[0] * v[2], u[0] * v[1] - u[1] * v[0])


class _Welder:
    """Gives nearby points one index."""

    def __init__(self):
        self.points: list[Point] = []
        self.grid: dict[tuple[int, int, int], list[int]] = {}

    def index(self, p: Point) -> int:
        cell = 4.0 * WELD
        spans = []
        for x in p:
            k = math.floor(x / cell)
            frac = x / cell - k
            spans.append((k, k - 1) if frac < 0.25 else (k, k + 1) if frac > 0.75 else (k,))
        for i in spans[0]:
            for j in spans[1]:
                for k in spans[2]:
                    for n in self.grid.get((i, j, k), ()):
                        if math.dist(self.points[n], p) <= WELD:
                            return n
        self.points.append(p)
        self.grid.setdefault((spans[0][0], spans[1][0], spans[2][0]), []).append(len(self.points) - 1)
        return len(self.points) - 1


def _drop_repeats(loop):
    loop = [v for i, v in enumerate(loop) if v != loop[i - 1]]
    return loop


def _build_mesh(facets: list[Facet]) -> Mesh:
    weld = _Welder()
    loops = []  # (plane id, vertex indices)
    for f in facets:
        loop = _drop_repeats([weld.index(v) for v in f.verts])
        if len(loop) >= 3:  # keep slivers: their neighbours count on them to close the outline
            loops.append((f.pid, loop))
    points = weld.points

    loops = _heal_t_junctions(points, loops)

    # Inside one face plane, edges shared by two fragments cancel. What is left is the outline.
    outline: dict[int, dict[int, list[int]]] = defaultdict(lambda: defaultdict(list))
    for pid, loop in loops:
        edges = outline[pid]
        for a, b in zip(loop, (*loop[1:], loop[0])):
            if a in edges.get(b, ()):
                edges[b].remove(a)
            else:
                edges[a].append(b)

    links = defaultdict(set)
    for edges in outline.values():
        for a, ends in edges.items():
            for b in ends:
                links[a].add(b)
                links[b].add(a)
    spare = set()  # vertices in the middle of a straight edge that nothing else needs
    for v, ends in links.items():
        if len(ends) == 2:
            a, b = ends
            if math.hypot(*_normal(points[a], points[v], points[b])) < 1e-7 * math.dist(points[a], points[b]):
                spare.add(v)

    triangles, faces = [], []
    for pid, edges in outline.items():
        n = plane(pid)
        for outer, holes in _regions(points, edges, n, spare):
            ids = [i for loop in (outer, *holes) for i in loop]
            flat = [_to_plane(points[i], n) for i in ids]
            sizes, at, parts = [len(outer), *map(len, holes)], 0, []
            for s in sizes:
                parts.append(flat[at:at + s])
                at += s
            for a, b, c in triangulate(parts):
                triangles.append((ids[a], ids[b], ids[c]))
                faces.append(pid)

    used = sorted({i for t in triangles for i in t})
    rename = {old: new for new, old in enumerate(used)}
    return Mesh([points[i] for i in used], [tuple(rename[i] for i in t) for t in triangles], faces)


def _to_plane(p: Point, n) -> tuple[float, float]:
    """Drop the coordinate the plane faces most, keeping anticlockwise order."""
    ax, ay, az = abs(n[0]), abs(n[1]), abs(n[2])
    if az >= ax and az >= ay:
        return (p[0], p[1]) if n[2] > 0 else (p[1], p[0])
    if ax >= ay:
        return (p[1], p[2]) if n[0] > 0 else (p[2], p[1])
    return (p[2], p[0]) if n[1] > 0 else (p[0], p[2])


def _heal_t_junctions(points, loops):
    """Insert vertices that lie on another fragment's edge, so edges match one to one."""
    directed = defaultdict(int)
    for _, loop in loops:
        for a, b in zip(loop, (*loop[1:], loop[0])):
            directed[a, b] += 1
    ragged = {(a, b) for (a, b), n in directed.items() if directed.get((b, a), 0) != n}
    if not ragged:
        return loops
    cell = 5.0
    grid = defaultdict(list)
    for v in {i for e in ragged for i in e}:
        p = points[v]
        grid[math.floor(p[0] / cell), math.floor(p[1] / cell), math.floor(p[2] / cell)].append(v)

    cache: dict[tuple[int, int], list[int]] = {}

    def between(a: int, b: int) -> list[int]:
        """Vertices strictly inside segment ab, in order. Same answer for ba, reversed."""
        if a > b:
            return between(b, a)[::-1]
        if (a, b) in cache:
            return cache[a, b]
        p, q = points[a], points[b]
        length = math.dist(p, q)
        d = tuple((q[i] - p[i]) / length for i in range(3))
        steps = max(1, math.ceil(length / cell))
        cells = set()
        for s in range(steps + 1):
            at = [p[i] + d[i] * length * s / steps for i in range(3)]
            base = [math.floor(at[i] / cell) for i in range(3)]
            cells.update((base[0] + i, base[1] + j, base[2] + k)
                         for i in (-1, 0, 1) for j in (-1, 0, 1) for k in (-1, 0, 1))
        found = []
        for c in cells:
            for v in grid.get(c, ()):
                if v in (a, b):
                    continue
                r = tuple(points[v][i] - p[i] for i in range(3))
                t = r[0] * d[0] + r[1] * d[1] + r[2] * d[2]
                if 0.0 < t < length:
                    off = math.dist(r, (d[0] * t, d[1] * t, d[2] * t))
                    if off <= 1.5 * WELD:
                        found.append((t, v))
        cache[a, b] = [v for _, v in sorted(found)]
        return cache[a, b]

    healed = []
    for pid, loop in loops:
        out = []
        for a, b in zip(loop, (*loop[1:], loop[0])):
            out.append(a)
            if (a, b) in ragged:
                out.extend(between(a, b))
        healed.append((pid, out))
    return healed


def _regions(points, edges, n, spare):
    """Walk outline edges into outer loops, each with the holes it contains."""
    left = {a: list(ends) for a, ends in edges.items() if ends}
    loops = []
    while left:
        start = min(left)
        loop, here, came = [], start, None
        while True:
            ends = left.get(here)
            if not ends:
                raise CadError("open outline; the solid is not closed")
            if len(ends) == 1 or came is None:
                nxt = ends[0]
            else:  # several loops touch here: turn as sharply right as possible to separate them
                p, q = _to_plane(points[came], n), _to_plane(points[here], n)
                back = math.atan2(p[1] - q[1], p[0] - q[0])

                def turn(e):
                    r = _to_plane(points[e], n)
                    return (math.atan2(r[1] - q[1], r[0] - q[0]) - back) % (2.0 * math.pi) or 2.0 * math.pi

                nxt = max(ends, key=turn)
            ends.remove(nxt)
            if not ends:
                del left[here]
            loop.append(here)
            came, here = here, nxt
            if here == start:
                break
        loops.append(loop)

    # A walk can pass through one vertex twice; cut such loops into simple ones.
    simple = []
    for loop in loops:
        stack, seen = [], {}
        for v in loop:
            if v in seen:
                k = seen[v]
                piece = stack[k:]
                for w in piece[1:]:
                    del seen[w]
                del stack[k + 1:]
                simple.append(piece)
            else:
                seen[v] = len(stack)
                stack.append(v)
        simple.append(stack)

    outers, holes = [], []
    for loop in simple:
        loop = [v for v in loop if v not in spare]
        if len(loop) < 3:
            continue
        flat = [_to_plane(points[v], n) for v in loop]
        area = _area2(flat)
        if area > 0:
            outers.append((area, loop, flat, []))
        elif area < 0:
            holes.append((loop, flat))
    outers.sort(key=lambda o: o[0])
    for loop, flat in holes:
        for _, _, border, mine in outers:
            if _inside(flat, border):
                mine.append(loop)
                break
        else:
            raise CadError("hole without a surrounding face")
    return [(loop, mine) for _, loop, _, mine in outers]


def _inside(hole, border) -> bool:
    """Is the hole within the border? Judged at an edge midpoint nudged into the hole."""
    a, b = hole[0], hole[1]
    size = math.dist(a, b)
    x = 0.5 * (a[0] + b[0]) + 1e-6 * (b[1] - a[1]) / size
    y = 0.5 * (a[1] + b[1]) - 1e-6 * (b[0] - a[0]) / size
    odd = False
    for (x0, y0), (x1, y1) in zip(border, (*border[1:], border[0])):
        if (y0 > y) != (y1 > y) and x < x0 + (y - y0) * (x1 - x0) / (y1 - y0):
            odd = not odd
    return odd


# --- STL --------------------------------------------------------------------------

def write_stl(path: Path, mesh: Mesh, name: str) -> None:
    """Binary STL. The header names the part and avoids the word that marks ASCII files."""
    out = bytearray(f"technostaff {name} mm".encode()[:80].ljust(80, b" "))
    out += struct.pack("<I", len(mesh.triangles))
    for t in mesh.triangles:
        a, b, c = (mesh.points[i] for i in t)
        n = _normal(a, b, c)
        size = math.hypot(*n) or 1.0
        out += struct.pack("<12fH", n[0] / size, n[1] / size, n[2] / size, *a, *b, *c, 0)
    path.write_bytes(bytes(out))


def read_stl(path: Path) -> Mesh:
    """Read a binary STL, joining only vertices whose stored coordinates are identical."""
    data = path.read_bytes()
    if len(data) < 84:
        raise CadError(f"{path.name}: too short to be a binary STL")
    (count,) = struct.unpack_from("<I", data, 80)
    if len(data) != 84 + 50 * count:
        raise CadError(f"{path.name}: {len(data)} bytes does not match {count} triangles")
    index: dict[Point, int] = {}
    points, triangles = [], []
    for k in range(count):
        v = struct.unpack_from("<9f", data, 84 + 50 * k + 12)
        tri = []
        for p in (v[0:3], v[3:6], v[6:9]):
            if p not in index:
                index[p] = len(points)
                points.append(p)
            tri.append(index[p])
        triangles.append(tuple(tri))
    return Mesh(points, triangles, [0] * count)
