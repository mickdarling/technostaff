"""Switch off every projector pixel whose light would pass near an eye.

``sim/antimap.py`` does this for a projector with a data sheet. This one takes any ``Beam``: a projector
that was measured, throws its picture upwards, or stands askew.

Seen from the lens, a ball is a round cone. On the projector's chip that cone cuts out an ellipse, or a
shape that runs off to one side. Each row crosses it in one stretch, found by one quadratic equation.
"""

from __future__ import annotations

import math
from collections.abc import Iterable, Sequence

from sim.vec import Vec, dot, matvec, norm, sub, transpose

from .lens import Beam

Ball = tuple[Vec, float]  # (middle, radius) in metres
Span = tuple[int, float, float]  # (row, from, to) in pixels


class _Cone:
    """``a x^2 + b x y + c y^2 + d x + e y + f >= 0`` holds inside it, and inside its mirror image behind the lens."""

    def __init__(self, beam: Beam, middle: Vec, radius: float):
        rel = sub(middle, beam.origin)
        k = dot(rel, rel) - radius * radius
        columns = transpose(beam.rays)
        m = self.m = matvec(columns, rel)  # how far along the line to the eye each pixel's ray runs
        g = [[m[i] * m[j] - k * dot(columns[i], columns[j]) for j in range(3)] for i in range(3)]
        size = max(1e-300, *(abs(v) for row in g for v in row))
        self.a, self.b, self.c = g[0][0] / size, 2.0 * g[0][1] / size, g[1][1] / size
        self.d, self.e, self.f = 2.0 * g[0][2] / size, 2.0 * g[1][2] / size, g[2][2] / size

    def across(self, y: float) -> tuple[float, float] | None:
        """The stretch of a row at exactly this height, or None."""
        a, b = self.a, self.b * y + self.d
        c = (self.c * y + self.e) * y + self.f
        disc = b * b - 4.0 * a * c
        m = self.m
        if disc < 0.0:
            return None
        root = math.sqrt(disc)
        if a < 0.0:
            lo, hi = (-b + root) / (2.0 * a), (-b - root) / (2.0 * a)
            ahead = m[0] * 0.5 * (lo + hi) + m[1] * y + m[2]
            return (lo, hi) if ahead > 0.0 else None
        if a == 0.0:
            return -math.inf, math.inf
        # The row itself runs inside the cone's directions, so the dark stretch never ends on one side.
        lo, hi = (-b - root) / (2.0 * a), (-b + root) / (2.0 * a)
        return (hi, math.inf) if m[0] > 0.0 else (-math.inf, lo)

    def turning_points(self) -> tuple[list[float], tuple[float, float] | None]:
        """Heights at which the outline turns back, and the lowest and highest one if it is closed."""
        out = []
        # Top and bottom: there the quadratic in x has one root. Left and right: the same with x and y exchanged.
        p = self.b**2 - 4.0 * self.a * self.c
        ends = _roots(p, 2.0 * self.b * self.d - 4.0 * self.a * self.e, self.d**2 - 4.0 * self.a * self.f)
        out += ends
        if self.c:
            for x in _roots(p, 2.0 * self.b * self.e - 4.0 * self.c * self.d, self.e**2 - 4.0 * self.c * self.f):
                out.append(-(self.b * x + self.e) / (2.0 * self.c))
        closed = p < 0.0 and self.a < 0.0 and len(ends) == 2
        return out, (min(ends), max(ends)) if closed else None


def _roots(a: float, b: float, c: float) -> list[float]:
    if a == 0.0:
        return [-c / b] if b else []
    disc = b * b - 4.0 * a * c
    if disc < 0.0:
        return []
    root = math.sqrt(disc)
    return [(-b - root) / (2.0 * a), (-b + root) / (2.0 * a)]


def cone_spans(beam: Beam, balls: Iterable[Ball], pad: float = 0.5) -> list[Span]:
    """Every stretch of pixels to switch off. Any part of a pixel counts, and ``pad`` pixels more on each side.

    An eye that touches the lens makes the whole picture dark.
    """
    out: list[Span] = []
    w, h = float(beam.width), beam.height
    for middle, radius in balls:
        if norm(sub(middle, beam.origin)) <= radius * 1.001:
            return [(y, 0.0, w) for y in range(h)]
        cone = _Cone(beam, middle, radius)
        turns, ends = cone.turning_points()
        first, last = 0, h - 1
        if ends:
            first, last = max(0, math.floor(ends[0] - pad)), min(h - 1, math.floor(ends[1] + pad))
        turns = [t for t in turns if -1.0 <= t <= h + 1.0]
        below = None  # the stretch at this row's upper edge, carried over from the row before
        for y in range(first, last + 1):
            top = below if y > first else cone.across(y - pad)
            below = cone.across(y + 1 - pad)
            hits = [s for s in (top, below, cone.across(y + 1 + pad), *(cone.across(t) for t in turns
                                                                      if y - pad <= t <= y + 1 + pad)) if s]
            if hits:
                x0, x1 = max(0.0, min(s[0] for s in hits) - pad), min(w, max(s[1] for s in hits) + pad)
                if x1 > x0:
                    out.append((y, x0, x1))
    return out


def dark_part(beam: Beam, spans: Sequence[Span]) -> float:
    """The share of the picture that is given up."""
    rows: dict[int, list[tuple[float, float]]] = {}
    for y, a, b in spans:
        rows.setdefault(y, []).append((a, b))
    total = 0.0
    for stretches in rows.values():
        end = 0.0
        for a, b in sorted(stretches):
            total += max(0.0, b - max(a, end))
            end = max(end, b)
    return total / (beam.width * beam.height)
