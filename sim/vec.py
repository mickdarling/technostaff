"""Minimal 3-vector / 3x3-matrix algebra on plain tuples.

Pure standard library on purpose: the simulator has to run anywhere a bare
Python runs (laptop, Pi, CI) without a numerical stack. Vectors are 3-tuples,
matrices are 3-tuples of row tuples.
"""

from __future__ import annotations

import math

Vec = tuple[float, float, float]
Mat = tuple[Vec, Vec, Vec]

IDENTITY: Mat = ((1.0, 0.0, 0.0), (0.0, 1.0, 0.0), (0.0, 0.0, 1.0))
ZERO: Vec = (0.0, 0.0, 0.0)


def add(a: Vec, b: Vec) -> Vec:
    return (a[0] + b[0], a[1] + b[1], a[2] + b[2])


def sub(a: Vec, b: Vec) -> Vec:
    return (a[0] - b[0], a[1] - b[1], a[2] - b[2])


def scale(a: Vec, s: float) -> Vec:
    return (a[0] * s, a[1] * s, a[2] * s)


def along(o: Vec, d: Vec, t: float) -> Vec:
    """Point ``o + t d``."""
    return (o[0] + t * d[0], o[1] + t * d[1], o[2] + t * d[2])


def dot(a: Vec, b: Vec) -> float:
    return a[0] * b[0] + a[1] * b[1] + a[2] * b[2]


def cross(a: Vec, b: Vec) -> Vec:
    return (
        a[1] * b[2] - a[2] * b[1],
        a[2] * b[0] - a[0] * b[2],
        a[0] * b[1] - a[1] * b[0],
    )


def norm(a: Vec) -> float:
    return math.sqrt(a[0] * a[0] + a[1] * a[1] + a[2] * a[2])


def dist(a: Vec, b: Vec) -> float:
    return math.dist(a, b)


def unit(a: Vec) -> Vec:
    n = norm(a)
    if n == 0.0:
        raise ValueError("cannot normalise a zero vector")
    return (a[0] / n, a[1] / n, a[2] / n)


def angle_between(a: Vec, b: Vec) -> float:
    """Angle in radians, well conditioned for tiny angles."""
    return math.atan2(norm(cross(a, b)), dot(a, b))


def matvec(m: Mat, v: Vec) -> Vec:
    return (dot(m[0], v), dot(m[1], v), dot(m[2], v))


def matmul(a: Mat, b: Mat) -> Mat:
    bt = transpose(b)
    return tuple(tuple(dot(row, col) for col in bt) for row in a)  # type: ignore[return-value]


def transpose(m: Mat) -> Mat:
    return (
        (m[0][0], m[1][0], m[2][0]),
        (m[0][1], m[1][1], m[2][1]),
        (m[0][2], m[1][2], m[2][2]),
    )


def det(m: Mat) -> float:
    return dot(m[0], cross(m[1], m[2]))


def rotation(rotvec: Vec) -> Mat:
    """Rodrigues rotation matrix from a rotation vector (radians)."""
    theta = norm(rotvec)
    if theta < 1e-15:
        return IDENTITY
    x, y, z = scale(rotvec, 1.0 / theta)
    c, s = math.cos(theta), math.sin(theta)
    k = 1.0 - c
    return (
        (c + x * x * k, x * y * k - z * s, x * z * k + y * s),
        (y * x * k + z * s, c + y * y * k, y * z * k - x * s),
        (z * x * k - y * s, z * y * k + x * s, c + z * z * k),
    )


def rot_z(a: float) -> Mat:
    c, s = math.cos(a), math.sin(a)
    return ((c, -s, 0.0), (s, c, 0.0), (0.0, 0.0, 1.0))


def direction(az: float, el: float) -> Vec:
    """Unit vector at azimuth ``az`` and elevation ``el`` (radians, z up)."""
    c = math.cos(el)
    return (c * math.cos(az), c * math.sin(az), math.sin(el))


def azel(d: Vec) -> tuple[float, float]:
    return math.atan2(d[1], d[0]), math.atan2(d[2], math.hypot(d[0], d[1]))


def segment_distance(p1: Vec, q1: Vec, p2: Vec, q2: Vec) -> float:
    """Shortest distance between segments ``p1q1`` and ``p2q2``."""
    d1, d2, r = sub(q1, p1), sub(q2, p2), sub(p1, p2)
    a, e, f = dot(d1, d1), dot(d2, d2), dot(d2, r)
    eps = 1e-15
    if a <= eps and e <= eps:
        return norm(r)
    if a <= eps:
        s, t = 0.0, min(1.0, max(0.0, f / e))
    else:
        c = dot(d1, r)
        if e <= eps:
            t, s = 0.0, min(1.0, max(0.0, -c / a))
        else:
            b = dot(d1, d2)
            denom = a * e - b * b
            s = min(1.0, max(0.0, (b * f - c * e) / denom)) if denom > eps * a * e else 0.0
            t = (b * s + f) / e
            if t < 0.0:
                t, s = 0.0, min(1.0, max(0.0, -c / a))
            elif t > 1.0:
                t, s = 1.0, min(1.0, max(0.0, (b - c) / a))
    return dist(along(p1, d1, s), along(p2, d2, t))


class Rigid:
    """Rigid transform ``x_out = R x_in + t``."""

    __slots__ = ("R", "t", "_Rt")

    def __init__(self, R: Mat = IDENTITY, t: Vec = ZERO):
        self.R, self.t = R, t
        self._Rt = transpose(R)

    def point(self, x: Vec) -> Vec:
        return add(matvec(self.R, x), self.t)

    def dir(self, d: Vec) -> Vec:
        return matvec(self.R, d)

    def inv_point(self, x: Vec) -> Vec:
        return matvec(self._Rt, sub(x, self.t))

    def inv_dir(self, d: Vec) -> Vec:
        return matvec(self._Rt, d)
