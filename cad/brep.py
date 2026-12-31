"""From facets back to exact faces: planes, cylinders, cones and rings, with true edges between them.

The kernel cuts flat facets, and each facet remembers the round surface that it stands for (:class:`cad.kernel.Skin`).
Facets of one surface that hang together are one face here. Where faces meet, the corners and edges are worked out again
on the true surfaces, so a hole is round and has its nominal size. ``cad.step`` writes the result to a file.

A round face that goes all the way round is cut into two halves, so every edge has two ends and two different faces.
"""

from __future__ import annotations

import math
from collections import defaultdict
from dataclasses import dataclass
from functools import cached_property

from .kernel import CadError, Point, Skin, Solid, _drop_repeats, _heal_t_junctions, _Welder, plane

FINE = 1e-5  # mm, corners, lines and circles lie this close to their surfaces
CURVE = 1e-4  # mm, the same for edges that have no simple formula
MOVES = 0.15  # mm, further than this and a corner has gone somewhere else than its facets say


def add(a, b, times: float = 1.0) -> Point:
    return a[0] + times * b[0], a[1] + times * b[1], a[2] + times * b[2]


def dot(a, b) -> float:
    return a[0] * b[0] + a[1] * b[1] + a[2] * b[2]


def cross(a, b) -> Point:
    return a[1] * b[2] - a[2] * b[1], a[2] * b[0] - a[0] * b[2], a[0] * b[1] - a[1] * b[0]


def unit(a) -> Point:
    size = math.hypot(*a)
    return a[0] / size, a[1] / size, a[2] / size


# --- surfaces -------------------------------------------------------------------------

@dataclass(frozen=True)
class Plane:
    normal: Point
    offset: float

    def gap(self, p: Point) -> tuple[float, Point]:
        """How far ``p`` is above the surface, and which way is up there."""
        return dot(self.normal, p) - self.offset, self.normal


@dataclass(frozen=True)
class Round:
    skin: Skin

    @cached_property
    def side(self) -> Point:
        return cross(self.skin.axis, self.skin.x)

    @cached_property
    def seam(self) -> Plane:
        """The plane through the axis that cuts a whole turn into two halves."""
        return Plane(self.side, dot(self.side, self.skin.at))

    def split(self, p: Point) -> tuple[float, float, Point]:
        """Height along the axis, distance from it, and the direction away from it."""
        d = add(p, self.skin.at, -1.0)
        t = dot(d, self.skin.axis)
        out = add(d, self.skin.axis, -t)
        r = math.hypot(*out)
        return t, r, (unit(out) if r > 1e-9 else self.skin.x)

    def gap(self, p: Point) -> tuple[float, Point]:
        s = self.skin
        t, r, out = self.split(p)
        if s.tube:
            far = math.hypot(r - s.radius, t)
            return far - s.tube, unit(add(tuple((r - s.radius) * v for v in out), s.axis, t))
        c = 1.0 / math.hypot(1.0, s.slope)
        return (r - s.radius - s.slope * t) * c, tuple(c * v for v in add(out, s.axis, -s.slope))

    def flat(self, p: Point, about: float = 0.0) -> tuple[float, float]:
        """The surface rolled out: the angle round the axis from ``about``, and the height, or the angle in the tube."""
        t, r, out = self.split(p)
        angle = math.atan2(dot(out, self.side), dot(out, self.skin.x))
        return math.remainder(angle - about, math.tau), math.atan2(t, r - self.skin.radius) if self.skin.tube else t

    def point(self, angle: float, t: float) -> Point:
        s = self.skin
        r = s.radius + (s.tube * math.cos(t) if s.tube else s.slope * t)
        out = add(tuple(math.cos(angle) * v for v in s.x), self.side, math.sin(angle))
        return add(add(s.at, out, r), s.axis, s.tube * math.sin(t) if s.tube else t)

    def is_also(self, other: Round) -> bool:
        if bool(self.skin.tube) != bool(other.skin.tube):
            return False
        places = [(a, t) for a in (0.3, 2.4, 4.5) for t in (0.0, 0.7)]
        return all(abs(other.gap(self.point(*at))[0]) < 1e-5 for at in places)


Surface = Plane | Round


def settle(p: Point, surfaces) -> Point:
    """The point nearest to ``p`` that lies on all these surfaces. The first three that say something new count."""
    for _ in range(40):
        step: Point = (0.0, 0.0, 0.0)
        rows: list[Point] = []
        for s in surfaces:
            gap, normal = s.gap(p)
            rest = normal
            for row in rows:
                rest = add(rest, row, -dot(rest, row))
            size = math.hypot(*rest)
            if size < 0.02 or len(rows) == 3:  # it touches the others here instead of crossing them
                continue
            step = add(step, rest, -(gap + dot(normal, step)) / size**2)
            rows.append(unit(rest))
        p = add(p, step)
        if math.hypot(*step) < 1e-12:
            break
    return p


# --- edges ----------------------------------------------------------------------------

@dataclass(frozen=True)
class Line:
    start: Point
    way: Point


@dataclass(frozen=True)
class Arc:
    """Part of a circle, or of an ellipse if ``ry`` differs. It runs anticlockwise about ``axis``; ``x`` is where the
    first half-axis points."""

    centre: Point
    axis: Point
    x: Point
    rx: float
    ry: float


@dataclass(frozen=True)
class Spline:
    """Cubic B-spline with one knot at each end four times and every other one twice."""

    points: tuple[Point, ...]
    knots: tuple[float, ...]


Curve = Line | Arc | Spline


@dataclass
class Edge:
    start: int
    end: int
    curve: Curve


def _line(path: list[Point]) -> Line | None:
    way = unit(add(path[-1], path[0], -1.0))
    off = max(math.hypot(*cross(add(p, path[0], -1.0), way)) for p in path)
    return Line(path[0], way) if off < FINE else None


def _circle(path: list[Point]) -> Arc | None:
    a, b, c = path[0], path[len(path) // 2], path[-1]
    u, v = add(b, a, -1.0), add(c, a, -1.0)
    w = cross(u, v)
    size = dot(w, w)
    if size < 1e-12 * dot(v, v) ** 2:
        return None
    rise = cross(add(tuple(dot(u, u) * k for k in v), u, -dot(v, v)), w)
    centre = add(a, rise, 0.5 / size)
    axis, r = unit(w), math.dist(centre, a)
    if any(abs(math.dist(p, centre) - r) > FINE or abs(dot(add(p, centre, -1.0), axis)) > FINE for p in path):
        return None
    return Arc(centre, axis, unit(add(a, centre, -1.0)), r, r)


def _ellipse(path: list[Point], surfaces) -> Arc | None:
    """Where a plane cuts a cylinder at a slant."""
    flat = next((s for s in surfaces if isinstance(s, Plane)), None)
    tube = next((s for s in surfaces if isinstance(s, Round) and not s.skin.slope and not s.skin.tube), None)
    if flat is None or tube is None:
        return None
    lean = dot(flat.normal, tube.skin.axis)
    if abs(lean) < 1e-6:
        return None
    centre = add(tube.skin.at, tube.skin.axis, -flat.gap(tube.skin.at)[0] / lean)
    x = unit(add(tube.skin.axis, flat.normal, -lean))
    axis = flat.normal
    a, b = add(path[0], centre, -1.0), add(path[len(path) // 2], centre, -1.0)
    c = add(path[-1], centre, -1.0)
    if dot(cross(a, b), axis) + dot(cross(b, c), axis) < 0.0:
        axis = tuple(-v for v in axis)
    rx, ry = tube.skin.radius / abs(lean), tube.skin.radius
    y = cross(axis, x)
    for p in path:
        d = add(p, centre, -1.0)
        if abs(dot(d, axis)) > FINE or abs(math.hypot(dot(d, x) / rx, dot(d, y) / ry) - 1.0) * ry > FINE:
            return None
    return Arc(centre, axis, x, rx, ry)


def _spline(path: list[Point], surfaces) -> Spline:
    """A curve through settled points that is never further than ``CURVE`` from either surface."""
    def heading(i: int) -> Point:
        way = cross(surfaces[0].gap(path[i])[1], surfaces[1].gap(path[i])[1])
        along = add(path[min(i + 1, len(path) - 1)], path[max(i - 1, 0)], -1.0)
        if math.hypot(*way) < 0.02:
            return unit(along)
        return unit(way) if dot(way, along) > 0.0 else tuple(-v for v in unit(way))

    for _ in range(12):
        ways = [heading(i) for i in range(len(path))]
        out, extra = [path[0]], {}
        for i, (p, q) in enumerate(zip(path, path[1:])):
            third = math.dist(p, q) / 3.0
            a, b = add(p, ways[i], third), add(q, ways[i + 1], -third)
            out += [a, b]
            for t in (0.25, 0.5, 0.75):
                k = ((1 - t) ** 3, 3 * t * (1 - t) ** 2, 3 * t * t * (1 - t), t**3)
                at = tuple(k[0] * p[n] + k[1] * a[n] + k[2] * b[n] + k[3] * q[n] for n in range(3))
                if max(abs(s.gap(at)[0]) for s in surfaces) > 0.5 * CURVE:
                    extra[i] = settle(tuple(0.5 * (p[n] + q[n]) for n in range(3)), surfaces)
        if not extra:
            knots = [0.0]
            for p, q in zip(path, path[1:]):
                knots.append(knots[-1] + math.dist(p, q))
            return Spline((*out, path[-1]), tuple(knots))
        path = [p for i, at in enumerate(path) for p in ((at, extra[i]) if i in extra else (at,))]
    raise CadError("an edge does not settle on its two surfaces")


def _meeting(a: Surface, b: Surface) -> list[Surface]:
    """The two surfaces at an edge. If a plane only touches a ring, also the cylinder through the ring's crest: with no
    crossing, the two alone do not say where the edge runs."""
    flat, ring = (a, b) if isinstance(a, Plane) else (b, a)
    if isinstance(flat, Plane) and isinstance(ring, Round) and ring.skin.tube:
        s = ring.skin
        if abs(dot(flat.normal, s.axis)) > 1.0 - 1e-9 and abs(abs(flat.gap(s.at)[0]) - s.tube) < FINE:
            return [a, b, Round(Skin(s.at, s.axis, s.x, s.radius))]
    return [a, b]


def curve_through(path: list[Point], surfaces) -> Curve:
    return _line(path) or _circle(path) or _ellipse(path, surfaces) or _spline(path, surfaces)


# --- faces ----------------------------------------------------------------------------

@dataclass
class Face:
    """``loops`` hold edge numbers with their sense, the outer one first; the face is on their left from outside."""

    surface: Surface
    outward: bool  # does the surface's own normal point out of the material?
    loops: list[list[tuple[int, bool]]]
    about: float = 0.0  # round faces: the angle of their middle, measured from the skin's x


@dataclass
class Shape:
    corners: list[Point]
    edges: list[Edge]
    faces: list[Face]
    moved: float  # the furthest that a corner went from its place in the facets


def _without_spurs(loop: list[int]) -> list[int]:
    """Without the places where the line goes out to a point and straight back."""
    loop, i = list(loop), 0
    while len(loop) > 2 and i < len(loop):
        if loop[i - 1] == loop[(i + 1) % len(loop)]:
            for k in sorted({i, (i + 1) % len(loop)}, reverse=True):
                loop.pop(k)
            i = 0
        else:
            i += 1
    return loop


class _Outline:
    """The facets' corners, joined up, and which facet lies left of each directed edge."""

    def __init__(self, body: Solid):
        weld = _Welder()
        loops = []
        for n, f in enumerate(body.facets):
            loop = _drop_repeats([weld.index(v) for v in f.verts])
            if len(loop) >= 3:
                loops.append((n, loop))
        self.points = weld.points
        healed = ((n, _without_spurs(loop)) for n, loop in _heal_t_junctions(self.points, loops))
        self.loops = {n: loop for n, loop in healed if len(loop) >= 3}
        self.owner: dict[tuple[int, int], int] = {}
        self.after: dict[tuple[int, int], int] = {}
        for n, loop in self.loops.items():
            for i, b in enumerate(loop):
                a, c = loop[i - 1], loop[(i + 1) % len(loop)]
                if (a, b) in self.owner:
                    raise CadError("two pieces touch along an edge")
                self.owner[a, b], self.after[a, b] = n, c
        if any((b, a) not in self.owner for a, b in self.owner):
            raise CadError("the facets do not close")

    def groups(self, key: dict[int, object]) -> dict[int, int]:
        """Facets that hang together and have the same key get the same number."""
        found: dict[int, int] = {}
        for first in self.loops:
            if first in found:
                continue
            found[first] = first
            todo = [first]
            while todo:
                n = todo.pop()
                loop = self.loops[n]
                for i, b in enumerate(loop):
                    m = self.owner[b, loop[i - 1]]
                    if m not in found and key[m] == key[n]:
                        found[m] = first
                        todo.append(m)
        return found


def _spans(outline: _Outline, surface: Round, facets) -> list[tuple[float, float]]:
    """The gaps that these facets leave on the way round the axis: start and end angle, the widest first."""
    spans = []
    for n in facets:
        points = [outline.points[i] for i in outline.loops[n]]
        middle = surface.flat(tuple(sum(p[k] for p in points) / len(points) for k in range(3)))[0]
        turns = [surface.flat(p, middle)[0] for p in points if surface.split(p)[1] > 1e-6]
        spans.append((middle + min(turns), middle + max(turns)))
    spans.sort()
    gaps, reach = [], spans[0][1]
    for low, high in spans[1:]:
        if low > reach + 1e-3:
            gaps.append((reach, low))
        reach = max(reach, high)
    if spans[0][0] + math.tau > reach + 1e-3:
        gaps.append((reach, spans[0][0] + math.tau))
    return sorted(gaps, key=lambda g: g[0] - g[1])


def _surfaces(body: Solid, outline: _Outline) -> dict[int, Surface]:
    """One object for each surface, however many facets and skins it has."""
    flats: dict[int, Plane] = {}
    skins: dict[Skin, Round] = {}
    out: dict[int, Surface] = {}
    for n in outline.loops:
        f = body.facets[n]
        if f.skin is None:
            if f.pid not in flats:
                a, b, c, d = plane(f.pid)
                flats[f.pid] = Plane((a, b, c), d)
            out[n] = flats[f.pid]
        else:
            if f.skin not in skins:
                new = Round(f.skin)
                skins[f.skin] = next((old for old in skins.values() if new.is_also(old)), new)
            out[n] = skins[f.skin]
    return out


def understand(body: Solid) -> Shape:
    """The solid's faces, edges and corners on their true surfaces."""
    outline = _Outline(body)
    points, owner = outline.points, outline.owner
    on = _surfaces(body, outline)

    # Faces: facets of one surface that hang together. Whole turns are cut into halves at the seam.
    key: dict[int, object] = {n: id(s) for n, s in on.items()}
    members = defaultdict(list)
    for n, face in outline.groups(key).items():
        members[face].append(n)
    for face, facets in members.items():
        surface = on[face]
        if isinstance(surface, Round) and not _spans(outline, surface, facets):
            for n in facets:
                turns = [surface.flat(points[i])[0] for i in outline.loops[n] if surface.split(points[i])[1] > 1e-6]
                sides = [math.sin(t) for t in turns if abs(math.sin(t)) > 1e-4]
                if min(sides) < 0.0 < max(sides):
                    raise CadError("a facet crosses the seam")
                key[n] = id(surface), sides[0] > 0.0
    face_of = outline.groups(key)

    # Corners: where the pair of faces along the outline changes.
    pairs = defaultdict(set)
    count: dict[int, int] = defaultdict(int)
    touching: dict[int, dict[int, Surface]] = defaultdict(dict)  # vertex -> its surfaces, seams last
    seams: dict[int, dict[int, Surface]] = defaultdict(dict)
    for (a, b), n in owner.items():
        f, g = face_of[n], face_of[owner[b, a]]
        if f == g:
            continue
        for v in (a, b):
            touching[v][id(on[n])] = on[n]
            if on[n] is on[owner[b, a]] and isinstance(on[n], Round):
                seams[v][id(on[n])] = on[n].seam
        pairs[a].add(frozenset((f, g)))
        pairs[b].add(frozenset((f, g)))
        count[a] += 1
        count[b] += 1  # each edge is seen from both sides, so four in all for a point in the middle of one
    corner_of: dict[int, int] = {}
    corners: list[Point] = []
    moved = 0.0

    def next_edge(a: int, b: int) -> tuple[int, int]:
        face = face_of[owner[a, b]]
        c = outline.after[a, b]
        while face_of[owner[c, b]] == face:
            c = outline.after[c, b]
        return b, c

    ends = {v for v in pairs if len(pairs[v]) > 1 or count[v] != 4}
    around = {e for e, n in owner.items() if face_of[n] != face_of[owner[e[1], e[0]]]}
    left = set(around)
    while left:  # a closed edge with no corner on it gets two
        first = here = min(left)
        ring = []
        while True:
            left.discard(here)
            ring.append(here[0])
            here = next_edge(*here)
            if here == first:
                break
        if ends.isdisjoint(ring):
            ends |= {ring[0], ring[len(ring) // 2]}

    for v in sorted(ends):
        surfaces = [*touching[v].values(), *seams[v].values()]
        at = settle(points[v], surfaces)
        off = max(abs(s.gap(at)[0]) for s in surfaces)
        if off > FINE:
            raise CadError(f"no corner on all {len(surfaces)} surfaces near {points[v]}: {off:.6f} mm away")
        moved = max(moved, math.dist(at, points[v]))
        corner_of[v] = len(corners)
        corners.append(at)
    if moved > MOVES:
        raise CadError(f"a corner moved by {moved:.3f} mm")

    # Edges: from corner to corner along the outline of each face.
    edges: list[Edge] = []
    known: dict[tuple[int, ...], int] = {}
    faces: list[Face] = []

    def edge(chain: tuple[int, ...], surfaces) -> tuple[int, bool]:
        if chain[::-1] in known:
            return known[chain[::-1]], False
        start, end = corner_of[chain[0]], corner_of[chain[-1]]
        path = [corners[start]]
        for a, b in zip(chain, chain[1:]):
            path.append(settle(tuple(0.5 * (points[a][k] + points[b][k]) for k in range(3)), surfaces))
            path.append(settle(points[b], surfaces))
        path[-1] = corners[end]
        known[chain] = len(edges)
        edges.append(Edge(start, end, curve_through(path, surfaces)))
        return known[chain], True

    outlines = defaultdict(list)  # face -> its loops, each a list of vertex chains
    left = {e for e in around if e[0] in corner_of}
    while left:
        first = here = min(left)
        chains, chain = [], [here[0]]
        while True:
            left.discard(here)
            chain.append(here[1])
            if here[1] in corner_of:
                chains.append(tuple(chain))
                chain = [here[1]]
            here = next_edge(*here)
            if here == first:
                break
        outlines[face_of[owner[first]]].append(chains)

    rest = defaultdict(list)
    for n, face in face_of.items():
        rest[face].append(n)
    for face, facets in sorted(rest.items()):
        surface = on[face]
        some = max(facets, key=lambda n: _size(points, outline.loops[n]))
        middle = tuple(sum(points[i][k] for i in outline.loops[some]) / len(outline.loops[some]) for k in range(3))
        outward = dot(plane(body.facets[some].pid)[:3], surface.gap(middle)[1]) > 0.0
        about = 0.0
        if isinstance(surface, Round):
            low, high = _spans(outline, surface, facets)[0]
            about = math.remainder(0.5 * (low + high) + math.pi, math.tau)
        loops = []
        for chains in outlines[face]:
            ring = []
            for chain in chains:
                other = on[owner[chain[1], chain[0]]]
                both = _meeting(surface, other if other is not surface else surface.seam)
                ring.append(edge(chain, both))
            area = _rolled_out(points, surface, about, [v for chain in chains for v in chain[:-1]])
            loops.append((area if outward else -area, ring))
        # The outer edge, then the holes in the order of their edges. Two holes of one size must not change places:
        # the last digits of their areas depend on what the same process built before.
        loops.sort(key=lambda one: (one[0] < 0.0, one[1]))
        if loops[0][0] <= 0.0 or (len(loops) > 1 and loops[1][0] >= 0.0):
            raise CadError("a face needs one outer edge")
        faces.append(Face(surface, outward, [ring for _, ring in loops], about))
    return Shape(corners, edges, faces, moved)


def _size(points, loop) -> float:
    total = (0.0, 0.0, 0.0)
    for a, b in zip(loop[1:], loop[2:]):
        total = add(total, cross(add(points[a], points[loop[0]], -1.0), add(points[b], points[loop[0]], -1.0)))
    return math.hypot(*total)


def _rolled_out(points, surface: Surface, about: float, ring: list[int]) -> float:
    """Area inside a closed line on the surface. Positive if it runs anticlockwise seen from above the surface."""
    if isinstance(surface, Plane):
        total = (0.0, 0.0, 0.0)
        for a, b in zip(ring, (*ring[1:], ring[0])):
            total = add(total, cross(points[a], points[b]))
        return 0.5 * dot(total, surface.normal)
    flat = [surface.flat(points[i], about) for i in ring]
    return 0.5 * sum(a[0] * b[1] - a[1] * b[0] for a, b in zip(flat, (*flat[1:], flat[0])))
