"""What a person takes out of a projector's light by standing in it.

Whoever stands between the lens and the wall throws a shadow, and sees it: the light that is missing on the wall is the
light that lies on their back. Seen from the lens, a body covers a part of the picture, and exactly that part does not
arrive. So one sum is enough for every place that looks on, also for the eyes of the person themselves.

The body is a heap of balls with the measures of the figure in ``showcase/room.glsl``. Everything here is plain Python.
It needs no graphics card, and the films are checked against it.
"""
from __future__ import annotations

import math
from collections.abc import Sequence

from mapping.blackout import Ball, Span, cone_spans, dark_part
from mapping.lens import Beam
from mapping.raster import Raster, darken
from sim.vec import Vec, add, cross, dist, dot, scale, sub, transpose, unit

EYES = 1.62  # m above the floor, for the person whose measures these are
HEAD_BACK = 0.088  # m from between the eyes to the middle of the head
# From, to, and the radius at both ends: to the person's right, forward and up from the floor, arms and legs hanging.
RODS: tuple[tuple[Vec, Vec, float, float], ...] = (
    ((0.0, -0.01, 1.66), (0.0, 0.0, 1.62), 0.092, 0.082), ((0.0, 0.0, 1.62), (0.0, 0.02, 1.555), 0.075, 0.055),  # head
    ((0.0, -0.022, 1.40), (0.0, 0.0, 1.55), 0.052, 0.050),  # neck
    ((-0.150, -0.020, 1.372), (0.150, -0.020, 1.372), 0.058, 0.058),  # shoulders
    *(((s * 0.062, -0.015, 1.32), (s * 0.048, -0.010, 0.94), 0.105, 0.105) for s in (-1, 1)),  # chest to hips
    *(((s * 0.192, -0.02, 1.362), (s * 0.232, -0.02, 1.10), 0.050, 0.040) for s in (-1, 1)),
    *(((s * 0.232, -0.02, 1.10), (s * 0.236, 0.03, 0.82), 0.040, 0.030) for s in (-1, 1)),
    *(((s * 0.085, -0.01, 0.90), (s * 0.092, 0.0, 0.49), 0.078, 0.056) for s in (-1, 1)),
    *(((s * 0.092, 0.0, 0.49), (s * 0.095, 0.0, 0.085), 0.056, 0.042) for s in (-1, 1)))


def standing(eyes: Vec, looks: Vec, floor: float) -> list[Ball]:
    """Somebody who stands still: between their eyes, the way they look, and the floor's height."""
    flat = math.hypot(looks[0], looks[1]) or 1.0
    ahead = looks[0] / flat, looks[1] / flat
    k = (eyes[2] - floor) / EYES

    def at(q: Vec) -> Vec:
        far = q[1] - HEAD_BACK
        return (eyes[0] + k * (q[0] * ahead[1] + far * ahead[0]), eyes[1] + k * (far * ahead[1] - q[0] * ahead[0]),
                floor + k * q[2])

    out = []
    for a, b, r0, r1 in RODS:
        n = max(1, math.ceil(dist(a, b) / (0.5 * min(r0, r1))))
        out += [(at(add(a, scale(sub(b, a), j / n))), k * (r0 + (r1 - r0) * j / n)) for j in range(n + 1)]
    return out


def before(beam: Beam, body: Sequence[Ball]) -> list[Ball]:
    """The part of a body that is in front of the lens. What is beside it or behind it takes no light."""
    across, down, _ = transpose(beam.rays)
    ahead = unit(cross(across, down))
    if dot(ahead, beam.ray(0.5 * beam.width, 0.5 * beam.height)) < 0.0:
        ahead = scale(ahead, -1.0)
    return [(m, r) for m, r in body if dot(sub(m, beam.origin), ahead) > r]


def arrives(beam: Beam, picture: Raster, body: Sequence[Ball]) -> Raster:
    """The picture as it gets to the wall, past a body."""
    out = picture.copy()
    small = beam if (beam.width, beam.height) == (out.width, out.height) else beam.scaled(out.width, out.height)
    darken(out, cone_spans(small, before(small, body), pad=0.0))
    return out


def covers(beam: Beam, body: Sequence[Ball], width: int = 160) -> list[Span]:
    """The stretches of each row that a body takes, in a picture so many pixels wide."""
    small = beam.scaled(width, round(width * beam.height / beam.width))
    return cone_spans(small, before(small, body), pad=0.0)


def taken(beam: Beam, body: Sequence[Ball], width: int = 160) -> float:
    """The share of the picture that a body takes."""
    return dark_part(beam.scaled(width, round(width * beam.height / beam.width)), covers(beam, body, width))


def in_shade(lens: Vec, spot: Vec, body: Sequence[Ball]) -> float:
    """How deep the straight way from the lens to a spot goes into a body, m. Less than nothing if it passes it by."""
    way, far = sub(spot, lens), dist(spot, lens)
    best = -math.inf
    for middle, r in body:
        rel = sub(middle, lens)
        along = min(far, max(0.0, dot(rel, way) / far))
        best = max(best, r - dist(middle, add(lens, scale(way, along / far))))
    return best
