"""Reads a STEP file and measures it, without any help from the code that wrote it.

    python3 -m cad.step_check cad/step/*.step

It reads the file as a shop's program has to: corners, curves and surfaces from the text alone. A file is good if

* every reference leads to something, and every edge is used by two faces, once in each direction;
* each outline closes, its curves end at its corners and lie on both faces they part;
* each face has one outer edge and shows its outside;
* the faces enclose the right volume. That is worked out from the exact surfaces, so one wrong radius or one face
  turned inside out shows.

This is a check of the geometry. It is not a certificate that any one CAD program will open the file.
"""

from __future__ import annotations

import argparse
import math
import re
from collections import defaultdict
from dataclasses import dataclass, field
from pathlib import Path

ON_CURVE = 2e-5  # mm, a corner from its curves
ON_SURFACE = 1.1e-4  # mm, a curve from its surfaces; cad.brep promises 1e-4
# Gauss's points for integrals over [-1, 1]
NODES = ((0.1834346424956498, 0.3626837833783620), (0.5255324099163290, 0.3137066458778873),
         (0.7966664774136267, 0.2223810344533745), (0.9602898564975363, 0.1012285362903763))
GAUSS = tuple((0.5 + 0.5 * s * x, 0.5 * w) for x, w in NODES for s in (-1.0, 1.0))

_TOKEN = re.compile(r"\s*(?:(#\d+)|('(?:[^']|'')*')|(-?\d+\.\d*(?:E[+-]?\d+)?|-?\d+)|(\.\w+\.)|(\w+)|([(),*$]))")


class StepError(Exception):
    """The file cannot be read."""


@dataclass(frozen=True)
class Ref:
    number: int


@dataclass
class Entity:
    kind: str
    values: list


def _value(text: str, at: int):
    """One value of an argument list, and the place after it."""
    m = _TOKEN.match(text, at)
    if not m:
        raise StepError(f"cannot read {text[at:at + 30]!r}")
    ref, string, number, enum, word, sign = m.groups()
    at = m.end()
    if ref:
        return Ref(int(ref[1:])), at
    if string:
        return string[1:-1].replace("''", "'"), at
    if number:
        return float(number), at
    if enum:
        return enum, at
    if word:
        inside, at = _value(text, at)
        return Entity(word, inside), at
    if sign != "(":
        return None, at
    out = []
    while text[at] != ")":
        if text[at] == ",":
            at += 1
        value, at = _value(text, at)
        out.append(value)
    return out, at + 1


def read(text: str) -> dict[int, Entity]:
    """Everything in the DATA section by number. An entity of several kinds keeps the list of its parts."""
    if not text.startswith("ISO-10303-21;\nHEADER;") or not text.endswith("ENDSEC;\nEND-ISO-10303-21;\n"):
        raise StepError("not a complete exchange file")
    data = text[text.index("\nDATA;\n") + 7:text.rindex("ENDSEC;")]
    out: dict[int, Entity] = {}
    for line in data.split(";\n"):
        if not line:
            continue
        number, _, body = line.partition("=")
        n = int(number[1:])
        if n in out:
            raise StepError(f"#{n} is given twice")
        value, end = _value(body, 0)
        if end != len(body):
            raise StepError(f"#{n}: something is left over")
        out[n] = value if isinstance(value, Entity) else Entity("", value)
    return out


# --- geometry --------------------------------------------------------------------------

def _dot(a, b):
    return sum(x * y for x, y in zip(a, b))


def _cross(a, b):
    return a[1] * b[2] - a[2] * b[1], a[2] * b[0] - a[0] * b[2], a[0] * b[1] - a[1] * b[0]


def _sum(*terms):
    """Sum of (factor, vector) pairs."""
    x = y = z = 0.0
    for k, v in terms:
        x, y, z = x + k * v[0], y + k * v[1], z + k * v[2]
    return x, y, z


@dataclass
class Frame:
    at: tuple
    x: tuple
    y: tuple
    z: tuple

    def local(self, p):
        d = _sum((1.0, p), (-1.0, self.at))
        return _dot(d, self.x), _dot(d, self.y), _dot(d, self.z)

    def turned(self, v):
        return _dot(v, self.x), _dot(v, self.y), _dot(v, self.z)


class _Model:
    def __init__(self, items: dict[int, Entity]):
        self.items = items

    def get(self, ref, *kinds) -> Entity:
        found = self.items.get(ref.number) if isinstance(ref, Ref) else None
        if found is None:
            raise StepError(f"{ref} leads nowhere")
        if kinds and found.kind not in kinds:
            raise StepError(f"#{ref.number} is a {found.kind}, not a {' or '.join(kinds)}")
        return found

    def triple(self, ref, kind):
        got = tuple(self.get(ref, kind).values[1])
        if len(got) != 3:
            raise StepError(f"#{ref.number} needs three numbers")
        return got

    def frame(self, ref) -> Frame:
        _, at, axis, x = self.get(ref, "AXIS2_PLACEMENT_3D").values
        z = self.triple(axis, "DIRECTION")
        x = self.triple(x, "DIRECTION")
        if abs(math.hypot(*z) - 1.0) > 1e-8 or abs(math.hypot(*x) - 1.0) > 1e-8 or abs(_dot(x, z)) > 1e-7:
            raise StepError(f"#{ref.number}: directions are not square")
        return Frame(self.triple(at, "CARTESIAN_POINT"), x, _cross(z, x), z)

    # -- curves: each is (point and speed at t, start, end)
    def curve(self, ref, start, end):
        c = self.get(ref, "LINE", "CIRCLE", "ELLIPSE", "B_SPLINE_CURVE_WITH_KNOTS")
        v = c.values
        if c.kind == "LINE":
            at = self.triple(v[1], "CARTESIAN_POINT")
            way = self.triple(self.get(v[2], "VECTOR").values[1], "DIRECTION")
            t0, t1 = (_dot(_sum((1.0, p), (-1.0, at)), way) for p in (start, end))
            return (lambda t: (_sum((1.0, at), (t, way)), way)), (t0, t1)
        if c.kind in ("CIRCLE", "ELLIPSE"):
            f, a, b = self.frame(v[1]), v[2], v[-1]

            def go(t):
                return (_sum((1.0, f.at), (a * math.cos(t), f.x), (b * math.sin(t), f.y)),
                        _sum((-a * math.sin(t), f.x), (b * math.cos(t), f.y)))

            t0, t1 = (math.atan2(q[1] / b, q[0] / a) for q in (f.local(start), f.local(end)))
            return go, (t0, t1 if t1 > t0 + 1e-9 else t1 + math.tau)
        degree, points = int(v[1]), [self.triple(p, "CARTESIAN_POINT") for p in v[2]]
        knots = [k for k, often in zip(v[7], v[6]) for _ in range(int(often))]
        if len(knots) != len(points) + degree + 1:
            raise StepError(f"#{ref.number}: {len(knots)} knots for {len(points)} points")
        slopes = [_sum((degree / (knots[i + degree + 1] - knots[i + 1]), points[i + 1]),
                       (-degree / (knots[i + degree + 1] - knots[i + 1]), points[i])) for i in range(len(points) - 1)]
        return (lambda t: (_de_boor(points, knots, degree, t), _de_boor(slopes, knots[1:-1], degree - 1, t))), \
            tuple(sorted(set(knots)))

    # -- surfaces: each is (flat coordinates of a point, gap of a point, r . (r_u x r_v), |r_u x r_v|)
    def surface(self, ref):
        s = self.get(ref, "PLANE", "CYLINDRICAL_SURFACE", "CONICAL_SURFACE", "TOROIDAL_SURFACE")
        return _Surface(s.kind, self.frame(s.values[1]), *s.values[2:])


def _de_boor(points, knots, degree, t):
    k = max(i for i in range(degree, len(points)) if knots[i] <= t or i == degree)
    d = [points[j + k - degree] for j in range(degree + 1)]
    for r in range(1, degree + 1):
        for j in range(degree, r - 1, -1):
            low, high = knots[j + k - degree], knots[j + 1 + k - r]
            a = (t - low) / (high - low)
            d[j] = _sum((1.0 - a, d[j - 1]), (a, d[j]))
    return d[degree]


class _Surface:
    def __init__(self, kind, frame, *sizes):
        self.kind, self.f = kind, frame
        self.r = sizes[0] if sizes else 0.0
        self.slope = math.tan(sizes[1]) if kind == "CONICAL_SURFACE" else 0.0
        self.tube = sizes[1] if kind == "TOROIDAL_SURFACE" else 0.0
        if min(sizes, default=1.0) < 0.0 or (sizes and max(sizes) == 0.0):
            raise StepError(f"{kind} with sizes {sizes}")

    def flat(self, p):
        x, y, z = self.f.local(p)
        if self.kind == "PLANE":
            return x, y
        r = math.hypot(x, y)
        return math.atan2(y, x) % math.tau, math.atan2(z, r - self.r) if self.tube else z

    def speed_u(self, p, way):
        """How fast the first flat coordinate changes on the way along a curve."""
        x, y, _ = self.f.local(p)
        dx, dy, _ = self.f.turned(way)
        return dx if self.kind == "PLANE" else (x * dy - y * dx) / (x * x + y * y)

    def gap(self, p):
        x, y, z = self.f.local(p)
        if self.kind == "PLANE":
            return abs(z)
        r = math.hypot(x, y)
        if self.tube:
            return abs(math.hypot(r - self.r, z) - self.tube)
        return abs(r - self.r - self.slope * z) / math.hypot(1.0, self.slope)

    def density(self, u, v):
        """Three times the volume, and the area, that belong to a small patch du dv."""
        if self.kind == "PLANE":
            return _dot(self.f.at, self.f.z), 1.0
        out = _sum((math.cos(u), self.f.x), (math.sin(u), self.f.y))
        if self.tube:
            ring = self.r + self.tube * math.cos(v)
            normal = _sum((math.cos(v), out), (math.sin(v), self.f.z))
            p = _sum((1.0, self.f.at), (ring, out), (self.tube * math.sin(v), self.f.z))
            return _dot(p, normal) * self.tube * ring, self.tube * ring
        ring = self.r + self.slope * v
        normal = _sum((1.0, out), (-self.slope, self.f.z))
        p = _sum((1.0, self.f.at), (ring, out), (v, self.f.z))
        return _dot(p, normal) * ring, ring * math.hypot(1.0, self.slope)

    def column(self, u, v):
        """The density added up from 0 to ``v``."""
        a = b = 0.0
        for t, w in GAUSS:
            flux, area = self.density(u, t * v)
            a, b = a + w * v * flux, b + w * v * area
        return a, b


@dataclass
class Report:
    problems: list[str] = field(default_factory=list)
    faces: int = 0
    edges: int = 0
    corners: int = 0
    volume: float = 0.0  # mm3
    area: float = 0.0  # mm2
    lo: tuple = ()
    hi: tuple = ()
    kinds: dict = field(default_factory=dict)  # how many of each surface and curve
    bores: list[float] = field(default_factory=list)  # radius of each hollow cylinder's face, smallest first
    shafts: list[float] = field(default_factory=list)  # and of each solid one's
    met: list[tuple[float, float, float]] = field(default_factory=list)  # bores that run into each other: both
    #                                                                      radii, and how far their axes are apart


def check(text: str) -> Report:
    """Read one file and measure its solid."""
    report = Report()
    say = report.problems.append
    model = _Model(read(text))
    kinds: dict[str, int] = defaultdict(int)
    for e in model.items.values():
        kinds[e.kind] += 1
    report.kinds = dict(kinds)
    pointed = {r.number for e in model.items.values() for r in _refs(e)}
    for n in sorted(pointed - set(model.items)):
        say(f"#{n} is used but not given")
    ends = {"APPLICATION_PROTOCOL_DEFINITION", "PRODUCT_RELATED_PRODUCT_CATEGORY", "SHAPE_DEFINITION_REPRESENTATION"}
    for n, e in model.items.items():
        if n not in pointed and e.kind not in ends:
            say(f"#{n} {e.kind} is never used")
    bodies = [e for e in model.items.values() if e.kind == "MANIFOLD_SOLID_BREP"]
    if len(bodies) != 1:
        raise StepError(f"{len(bodies)} solids")

    used: dict[int, list[bool]] = defaultdict(list)
    curves: dict[int, tuple] = {}
    corners: set[int] = set()
    across: set[int] = set()
    hollow: dict[int, list[_Surface]] = defaultdict(list)  # edge -> the bores on it
    seen = []
    shell = model.get(bodies[0].values[1], "CLOSED_SHELL")
    for face_ref in shell.values[1]:
        _, bounds, surface_ref, sense = model.get(face_ref, "ADVANCED_FACE").values
        surface = model.surface(surface_ref)
        flux = area = 0.0
        outer = 0
        mine: set[int] = set()
        for bound_ref in bounds:
            bound = model.get(bound_ref, "FACE_OUTER_BOUND", "FACE_BOUND")
            if bound.values[2] != ".T.":
                raise StepError("a turned bound; this reader expects none")
            outer += bound.kind == "FACE_OUTER_BOUND"
            loop_flux, loop_area = 0.0, 0.0
            tip = first = before = None
            for side_ref in model.get(bound.values[1], "EDGE_LOOP").values[1]:
                _, _, _, edge_ref, onward = model.get(side_ref, "ORIENTED_EDGE").values
                onward = onward == ".T."
                used[edge_ref.number].append(onward)
                mine.add(edge_ref.number)
                _, a, b, curve_ref, along = model.get(edge_ref, "EDGE_CURVE").values
                if along != ".T.":
                    raise StepError("a turned curve; this reader expects none")
                corners |= {a.number, b.number}
                start, end = (a.number, b.number) if onward else (b.number, a.number)
                if tip is not None and tip != start:
                    say(f"#{side_ref.number}: the outline has a gap")
                first, tip = start if first is None else first, end
                if edge_ref.number not in curves:
                    p, q = (model.triple(model.get(v, "VERTEX_POINT").values[1], "CARTESIAN_POINT") for v in (a, b))
                    go, spans = model.curve(curve_ref, p, q)
                    off = max(math.dist(go(spans[0])[0], p), math.dist(go(spans[-1])[0], q))
                    if off > ON_CURVE or spans[-1] - spans[0] < 1e-6:
                        say(f"#{edge_ref.number}: the curve ends {off:.6f} mm from its corner")
                    if len(spans) == 2:  # circles need more than one stretch for the integral
                        spans = [spans[0] + k / 6.0 * (spans[1] - spans[0]) for k in range(7)]
                    curves[edge_ref.number] = go, spans
                    seen += [go(t)[0] for t in spans]
                go, spans = curves[edge_ref.number]
                worst = 0.0
                for low, high in zip(spans, spans[1:]):
                    for t, w in sorted(GAUSS, reverse=not onward):
                        at, way = go(low + t * (high - low))
                        worst = max(worst, surface.gap(at))
                        u, v = surface.flat(at)
                        if surface.tube and before is not None:
                            v = before + math.remainder(v - before, math.tau)
                        if surface.kind != "PLANE" and not 1e-3 < u < math.tau - 1e-3:
                            across.add(face_ref.number)
                        before = v
                        flux_v, area_v = surface.column(u, v)
                        du = surface.speed_u(at, way) * w * (high - low) * (1.0 if onward else -1.0)
                        loop_flux -= flux_v * du
                        loop_area -= area_v * du
                if worst > ON_SURFACE:
                    say(f"#{edge_ref.number}: {worst:.6f} mm off the surface of #{face_ref.number}")
            if tip != first:
                say(f"#{bound_ref.number}: the outline is open")
            shown = loop_area if sense == ".T." else -loop_area
            if (shown > 0.0) != (bound.kind == "FACE_OUTER_BOUND"):
                say(f"#{bound_ref.number}: a {bound.kind} that runs the wrong way round")
            flux += loop_flux
            area += loop_area
        if outer != 1:
            say(f"#{face_ref.number}: {outer} outer edges")
        if surface.kind == "CYLINDRICAL_SURFACE":
            (report.shafts if sense == ".T." else report.bores).append(surface.r)
            if sense != ".T.":
                for n in mine:
                    hollow[n].append(surface)
        report.volume += flux / 3.0
        report.area += abs(area)
    for n, senses in used.items():
        if sorted(senses) != [False, True]:
            say(f"#{n}: an edge used {len(senses)} times, {sum(senses)} of them forwards")
    for n in sorted(across):
        say(f"#{n}: the face lies across the place where its angles start again")
    if len(used) != kinds["EDGE_CURVE"]:
        say("an edge belongs to no face")
    report.faces, report.edges, report.corners = len(shell.values[1]), len(used), len(corners)
    met = set()
    for a, b in (both for both in hollow.values() if len(both) == 2):
        between, way = _sum((1.0, b.f.at), (-1.0, a.f.at)), _cross(a.f.z, b.f.z)
        size = math.hypot(*way)
        apart = abs(_dot(between, way)) / size if size > 1e-6 else math.hypot(*_cross(between, a.f.z))
        if size > 1e-6 or apart > 1e-4:
            met.add((round(min(a.r, b.r), 3), round(max(a.r, b.r), 3), round(apart, 3)))
    report.met = sorted(met)
    report.bores.sort()
    report.shafts.sort()
    report.lo, report.hi = (tuple(f(p[i] for p in seen) for i in range(3)) for f in (min, max))
    if report.volume <= 0.0:
        say("the solid is inside out")
    return report


def _refs(value):
    if isinstance(value, Ref):
        yield value
    elif isinstance(value, Entity):
        yield from _refs(value.values)
    elif isinstance(value, list):
        for v in value:
            yield from _refs(v)


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(prog="python3 -m cad.step_check", description=(__doc__ or "").split("\n")[0])
    parser.add_argument("files", nargs="+", type=Path)
    bad = False
    for path in parser.parse_args(argv).files:
        got = check(path.read_text(encoding="ascii"))
        size = " x ".join(f"{b - a:.2f}" for a, b in zip(got.lo, got.hi))
        print(f"{path.stem:22s} {got.faces:3d} faces {got.edges:4d} edges  {got.volume / 1000.0:8.2f} cm3  {size} mm")
        for line in got.problems:
            print("    " + line)
        bad = bad or bool(got.problems)
    return 1 if bad else 0


if __name__ == "__main__":
    raise SystemExit(main())
