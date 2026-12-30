"""Straight lines stay straight: the 3 x 3 matrices that carry one flat picture onto another.

Wall to projector pixel, wall to a virtual plane behind it as one eye sees it, camera to wall:
each is one matrix, and several in a row are one matrix again. That is why a picture can go from
the scene straight into the projector's own pixels in a single step.
"""

from __future__ import annotations

import math
from collections.abc import Sequence
from typing import Protocol

from sim.parallax import Tile, Wall
from sim.solve import solve_linear
from sim.vec import Vec, dot, sub


class Projector(Protocol):
    """What ``corners_of`` asks of a projector: ``Tile`` and ``lens.Beam`` both know it."""

    @property
    def origin(self) -> Vec: ...

    @property
    def width(self) -> int: ...

    @property
    def height(self) -> int: ...

    def ray(self, u: float, v: float, /) -> Vec: ...


Matrix = tuple[tuple[float, float, float], tuple[float, float, float], tuple[float, float, float]]
Point = tuple[float, float]
IDENTITY: Matrix = ((1.0, 0.0, 0.0), (0.0, 1.0, 0.0), (0.0, 0.0, 1.0))


def _matrix(rows: Sequence[Sequence[float]]) -> Matrix:
    (a, b, c), (d, e, f), (g, h, i) = rows
    return (a, b, c), (d, e, f), (g, h, i)


def multiply(*steps: Matrix) -> Matrix:
    """The matrix that does the last step first, as written in formulas: ``multiply(a, b)`` is a after b."""
    out = steps[0]
    for m in steps[1:]:
        out = _matrix([[sum(out[i][k] * m[k][j] for k in range(3)) for j in range(3)] for i in range(3)])
    return out


def apply(h: Matrix, p: Point) -> Point | None:
    """Where ``h`` puts a point. None if that is at the horizon."""
    x, y = p
    w = h[2][0] * x + h[2][1] * y + h[2][2]
    if abs(w) < 1e-12:
        return None
    return (h[0][0] * x + h[0][1] * y + h[0][2]) / w, (h[1][0] * x + h[1][1] * y + h[1][2]) / w


def weight(h: Matrix, p: Point) -> float:
    """The divisor at ``p``. For wall-to-pixel matrices it is positive in front of the lens."""
    return h[2][0] * p[0] + h[2][1] * p[1] + h[2][2]


def invert(h: Matrix) -> Matrix:
    (a, b, c), (d, e, f), (g, i, j) = h
    det = a * (e * j - f * i) - b * (d * j - f * g) + c * (d * i - e * g)
    if abs(det) < 1e-300:
        raise ValueError("this matrix flattens the picture to a line")
    return _matrix([[v / det for v in row] for row in (
        (e * j - f * i, c * i - b * j, b * f - c * e),
        (f * g - d * j, a * j - c * g, c * d - a * f),
        (d * i - e * g, b * g - a * i, a * e - b * d))])


def clipped(h: Matrix, region: Sequence[Point], width: int, height: int) -> list[Point] | None:
    """Where ``h`` puts a convex shape inside a picture. Empty if outside it, None if part of it is behind the lens."""
    if not all(weight(h, c) > 1e-9 for c in region):
        return None
    seen = [p for p in (apply(h, c) for c in region) if p is not None]
    return overlap(seen, [(0.0, 0.0), (float(width), 0.0), (float(width), float(height)), (0.0, float(height))])


def normalised(h: Matrix) -> Matrix:
    """The same matrix scaled so its largest entry is 1. Scale has no meaning here."""
    top = max(abs(v) for row in h for v in row)
    return _matrix([[v / top for v in row] for row in h])


def _centred(points: Sequence[Point]) -> tuple[Matrix, list[Point]]:
    """Points moved and scaled to lie around the origin, which keeps the arithmetic accurate."""
    n = len(points)
    cx, cy = sum(p[0] for p in points) / n, sum(p[1] for p in points) / n
    size = sum(math.hypot(x - cx, y - cy) for x, y in points) / n
    if size == 0.0:
        raise ValueError("all points are in one place")
    k = math.sqrt(2.0) / size
    return ((k, 0.0, -k * cx), (0.0, k, -k * cy), (0.0, 0.0, 1.0)), [(k * (x - cx), k * (y - cy)) for x, y in points]


def from_points(source: Sequence[Point], target: Sequence[Point]) -> Matrix:
    """The matrix that carries ``source`` onto ``target``: exact for four points, least squares for more."""
    if len(source) != len(target) or len(source) < 4:
        raise ValueError("four or more pairs of points are needed")
    ta, a = _centred(source)
    tb, b = _centred(target)
    ata = [[0.0] * 8 for _ in range(8)]
    atb = [0.0] * 8
    for (x, y), (u, v) in zip(a, b):
        for row, want in (((x, y, 1.0, 0.0, 0.0, 0.0, -u * x, -u * y), u),
                          ((0.0, 0.0, 0.0, x, y, 1.0, -v * x, -v * y), v)):
            for i, ri in enumerate(row):
                atb[i] += ri * want
                for j, rj in enumerate(row):
                    ata[i][j] += ri * rj
    try:
        h = solve_linear(ata, atb)
    except ValueError:
        h = [math.inf]
    if max(map(abs, h)) > 1e7:
        raise ValueError("the points lie on one line")
    middle: Matrix = ((h[0], h[1], h[2]), (h[3], h[4], h[5]), (h[6], h[7], 1.0))
    return normalised(multiply(invert(tb), middle, ta))


# --- the three that the demo is made of -------------------------------------------------------------

def wall_to_pixel(tile: Tile, wall: Wall) -> Matrix:
    """Metres along the wall and up it, to the projector's pixels.

    Works for a projector seen in a mirror too: its axes are then left-handed, and the matrix
    flips the picture so that it arrives on the wall the right way round.
    """
    r, d, f = tile.axes
    columns = (wall.right, wall.up, sub(wall.corner, tile.origin))
    a, b = math.tan(0.5 * tile.fov_h), math.tan(0.5 * tile.fov_v)
    forward = [dot(q, f) for q in columns]
    return _matrix([[0.5 * tile.width * (w + dot(q, r) / a) for q, w in zip(columns, forward)],
                    [0.5 * tile.height * (w + dot(q, d) / b) for q, w in zip(columns, forward)], forward])


def wall_to_plane(wall: Wall, eye: Vec, plane: Wall) -> Matrix:
    """From a spot on the wall, along the sight line from ``eye``, to metres on a virtual ``plane``.

    This is the window: it says which part of a picture behind the wall shows at which spot on it.
    """
    n = plane.normal
    columns = (wall.right, wall.up, sub(wall.corner, eye))
    toward = [dot(q, n) for q in columns]
    k = dot(sub(plane.corner, eye), n)
    offset = sub(eye, plane.corner)
    return _matrix([*([dot(offset, axis) * w + k * dot(q, axis) for q, w in zip(columns, toward)]
                      for axis in (plane.right, plane.up)), toward])


def metres_to_texture(width: float, height: float, columns: int, rows: int) -> Matrix:
    """From metres on a rectangle, counted from its lower left, to picture pixels counted from the top left."""
    return ((columns / width, 0.0, 0.0), (0.0, -rows / height, float(rows)), (0.0, 0.0, 1.0))


def corners_of(tile: Projector, wall: Wall) -> list[Point] | None:
    """Where the four corners of the picture land on the wall's plane, in metres. None if one misses it."""
    out = []
    for u, v in ((0, 0), (tile.width, 0), (tile.width, tile.height), (0, tile.height)):
        spot = wall.meet(tile.origin, tile.ray(float(u), float(v)))
        if spot is None:
            return None
        out.append(wall.coordinates(spot))
    return out


def overlap(shape: Sequence[Point], other: Sequence[Point]) -> list[Point]:
    """The part two convex shapes share. Empty if they do not touch."""
    pairs = list(zip(other, [*other[1:], other[0]]))
    turn = 1.0 if sum(a[0] * b[1] - b[0] * a[1] for a, b in pairs) > 0 else -1.0
    out = list(shape)
    for a, b in pairs:
        sides = [turn * ((b[0] - a[0]) * (p[1] - a[1]) - (b[1] - a[1]) * (p[0] - a[0])) for p in out]
        kept: list[Point] = []
        for k, p in enumerate(out):
            q, s, t = out[k - 1], sides[k], sides[k - 1]
            if (s >= 0.0) != (t >= 0.0):
                f = t / (t - s)
                kept.append((q[0] + f * (p[0] - q[0]), q[1] + f * (p[1] - q[1])))
            if s >= 0.0:
                kept.append(p)
        out = kept
        if len(out) < 3:
            return []
    return out


def edge_distance(shape: Sequence[Point], p: Point) -> float:
    """Distance from a point to the nearest edge line of a convex shape; negative outside."""
    pairs = list(zip(shape, [*shape[1:], shape[0]]))
    turn = 1.0 if sum(a[0] * b[1] - b[0] * a[1] for a, b in pairs) > 0 else -1.0
    return min(turn * ((b[0] - a[0]) * (p[1] - a[1]) - (b[1] - a[1]) * (p[0] - a[0]))
               / math.hypot(b[0] - a[0], b[1] - a[1]) for a, b in pairs)
