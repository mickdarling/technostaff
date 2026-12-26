"""From structured-light matches to a clean room mesh in the staff frame.

The camera ring does not move during a scan, so the room is a depth map over
ring pixels. Every pose that lit a pixel contributes one range estimate; they are
fused by weighted median, snapped to large planes and triangulated.
"""

from __future__ import annotations

import math
import random
from dataclasses import dataclass, field

from .staff import RingCamera, Staff
from .structured_light import Correspondence, ray_noise_to_depth, triangulate
from .vec import Vec, along, cross, dot, norm, sub, unit

RAY_NOISE = 0.45e-3  # rad: lens residual plus pattern phase noise


@dataclass
class Vertex:
    point: Vec
    range: float
    sigma: float
    plane: int = -1


@dataclass
class Plane:
    """``normal . x = offset`` with the normal facing the staff."""

    normal: Vec
    offset: float
    support: int = 0


@dataclass
class RoomMesh:
    vertices: list[Vec]
    triangles: list[tuple[int, int, int]]
    planes: list[Plane] = field(default_factory=list)
    vertex_plane: list[int] = field(default_factory=list)


def _weighted_median(pairs: list[tuple[float, float]]) -> float:
    pairs = sorted(pairs)
    half = 0.5 * sum(w for _, w in pairs)
    acc = 0.0
    for value, w in pairs:
        acc += w
        if acc >= half:
            return value
    return pairs[-1][0]


def fuse(corr: list[Correspondence], staff: Staff, ring: RingCamera,
         max_miss: float = 4.0) -> dict[tuple[int, int, int], Vertex]:
    """Triangulate every match with the calibrated staff and fuse per ring pixel.

    A match whose rays pass each other by more than ``max_miss`` sigmas is a
    decoding error and is dropped.
    """
    optics: dict = {}
    estimates: dict = {}
    for c in corr:
        if c.pose not in optics:
            optics[c.pose] = staff.at(c.pose)
        po, pd = optics[c.pose].virtual_ray(c.u, c.v)
        o, d = ring.ray(c.cam, c.ix, c.iy)
        solved = triangulate(o, d, po, pd)
        if solved is None:
            continue
        t, tp, miss = solved
        if not 0.15 < t < 12.0 or tp <= 0.0 or miss > max_miss * RAY_NOISE * (t + tp):
            continue
        sigma = ray_noise_to_depth(t, d, sub(po, o), RAY_NOISE)
        estimates.setdefault((c.cam, c.ix, c.iy), []).append((t, 1.0 / (sigma * sigma)))
    grid = {}
    for key, values in estimates.items():
        t = _weighted_median(values)
        o, d = ring.ray(*key)
        grid[key] = Vertex(along(o, d, t), t, 1.0 / math.sqrt(max(w for _, w in values)))
    return grid


def _fit_plane(points: list[Vec], weights: list[float]) -> Plane | None:
    """Weighted least-squares plane: power iteration on the inverse-like matrix."""
    total = sum(weights)
    c = tuple(sum(w * p[i] for p, w in zip(points, weights)) / total for i in range(3))
    s = [[0.0] * 3 for _ in range(3)]
    for p, w in zip(points, weights):
        q = sub(p, c)
        for i in range(3):
            for j in range(3):
                s[i][j] += w * q[i] * q[j]
    # The normal is orthogonal to the best-conditioned pair of scatter rows.
    rows = [tuple(r) for r in s]
    trace = s[0][0] + s[1][1] + s[2][2]
    if trace <= 0.0:
        return None
    best = max((cross(rows[i], rows[j]) for i, j in ((0, 1), (1, 2), (0, 2))), key=norm)
    if norm(best) < 1e-14 * trace * trace:
        return None
    n = unit(best)
    # Refine: iterate on (trace*I - S), whose top eigenvector is the normal.
    for _ in range(30):
        n = unit(tuple(trace * n[i] - dot(rows[i], n) for i in range(3)))
    return Plane(n, dot(n, c))


def find_planes(grid: dict, seed: int = 0, max_planes: int = 14, tries: int = 90,
                min_share: float = 0.012, gate: float = 3.0,
                viewpoint: Vec = (0.0, 0.0, 1.42)) -> list[Plane]:
    """Sequential RANSAC with hypotheses drawn from neighbouring vertices."""
    rng = random.Random(seed)
    keys = list(grid)
    if len(keys) < 30:
        return []
    cols = sorted({k[1] for k in keys})
    stride = cols[1] - cols[0] if len(cols) > 1 else 1
    free = set(keys)
    planes: list[Plane] = []

    def inliers(plane: Plane, pool) -> list:
        n, off = plane.normal, plane.offset
        out = []
        for k in pool:
            vx = grid[k]
            p = vx.point
            tol = gate * vx.sigma + 0.004
            if abs(n[0] * p[0] + n[1] * p[1] + n[2] * p[2] - off) < tol:
                out.append(k)
        return out

    while len(planes) < max_planes and len(free) > 30:
        pool = list(free)
        pool.sort()
        sample = rng.sample(pool, min(900, len(pool)))
        best, best_count = None, 0
        for _ in range(tries):
            cam, ix, iy = rng.choice(pool)
            step = rng.choice((2, 4, 6)) * stride
            tri = [(cam, ix, iy), (cam, ix + step, iy), (cam, ix, iy + step)]
            if any(k not in free for k in tri):
                continue
            a, b, c = (grid[k].point for k in tri)
            n = cross(sub(b, a), sub(c, a))
            if norm(n) < 1e-9:
                continue
            n = unit(n)
            count = len(inliers(Plane(n, dot(n, a)), sample))
            if count > best_count:
                best, best_count = Plane(n, dot(n, a)), count
        if best is None:
            break
        for _ in range(4):
            members = inliers(best, pool)
            if len(members) < 12:
                break
            fitted = _fit_plane([grid[k].point for k in members],
                                [grid[k].sigma ** -2 for k in members])
            if fitted is None:
                break
            best = fitted
        members = inliers(best, pool)
        if len(members) < max(25, min_share * len(keys)):
            break
        if dot(best.normal, viewpoint) < best.offset:  # face the camera ring
            best = Plane(tuple(-c for c in best.normal), -best.offset)
        best.support = len(members)
        for k in members:
            grid[k].plane = len(planes)
        free.difference_update(members)
        planes.append(best)
    return planes


def _range_to(plane: Plane, ray: tuple[Vec, Vec]) -> float | None:
    """Distance along a ring ray to ``plane``; None at grazing incidence."""
    closing = dot(ray[1], plane.normal)
    return None if abs(closing) < 0.03 else (plane.offset - dot(ray[0], plane.normal)) / closing


def settle_labels(grid: dict, planes: list[Plane], ring: RingCamera, stride: int,
                  gate: float = 3.5, agreement: float = 4.0, rounds: int = 5) -> None:
    """Re-decide which plane each vertex near an intersection belongs to.

    Planes are extracted largest first and judged by perpendicular distance, so
    near every corner the bigger one takes vertices that belong to its neighbour.
    Distance along the camera ray is the honest test. Each contested vertex weighs
    that misfit (in variances) against the labels of its four lattice neighbours.
    The planes are then refitted without the strays.
    """
    contested = {}
    for key, vx in grid.items():
        if vx.plane < 0:
            continue
        options = {}
        for i, plane in enumerate(planes):
            t = _range_to(plane, ring.ray(*key))
            if t is not None and abs(t - vx.range) < gate * vx.sigma + 0.004:
                options[i] = ((t - vx.range) / vx.sigma) ** 2
        if set(options) != {vx.plane}:
            contested[key] = options
    for _ in range(rounds):
        changed = 0
        for key, options in contested.items():
            cam, ix, iy = key
            around = [grid[k].plane for k in ((cam, ix - stride, iy), (cam, ix + stride, iy),
                                              (cam, ix, iy - stride), (cam, ix, iy + stride)) if k in grid]
            best = min(options, key=lambda i: options[i] - agreement * around.count(i), default=-1)
            changed += best != grid[key].plane
            grid[key].plane = best
        if not changed:
            break
    members: dict[int, list[Vertex]] = {}
    for vx in grid.values():
        members.setdefault(vx.plane, []).append(vx)
    for i, plane in enumerate(planes):
        own = members.get(i, [])
        fitted = _fit_plane([v.point for v in own], [v.sigma**-2 for v in own]) if len(own) > 12 else None
        if fitted:
            flip = -1.0 if dot(fitted.normal, plane.normal) < 0 else 1.0
            plane.normal, plane.offset = tuple(flip * c for c in fitted.normal), flip * fitted.offset
        plane.support = len(own)


def snap_to_planes(grid: dict, planes: list[Plane], ring: RingCamera) -> None:
    """Slide each member vertex along its own camera ray onto its plane."""
    for key, vx in grid.items():
        if vx.plane < 0:
            continue
        o, d = ring.ray(*key)
        t = _range_to(planes[vx.plane], (o, d))
        if t is not None and abs(t - vx.range) < 6.0 * vx.sigma + 0.02:
            vx.range, vx.point = t, along(o, d, t)


def build_mesh(grid: dict, planes: list[Plane], ring: RingCamera, stride: int) -> RoomMesh:
    """Triangulate the ring-pixel lattice, cutting it at depth discontinuities."""
    index = {k: i for i, k in enumerate(grid)}
    cols = list(range(stride // 2, ring.cols, stride))
    lattice = [(cam, ix) for cam in range(ring.count) for ix in cols]
    rows = range(stride // 2, ring.rows - stride, stride)
    triangles = []

    def joined(a: Vertex, b: Vertex) -> bool:
        if a.plane >= 0 and a.plane == b.plane:
            return True
        return abs(a.range - b.range) < 0.06 * min(a.range, b.range) + 0.02

    for i, left in enumerate(lattice):
        right = lattice[(i + 1) % len(lattice)]
        for iy in rows:
            quad = [(*left, iy), (*right, iy), (*right, iy + stride), (*left, iy + stride)]
            verts = [grid.get(k) for k in quad]
            for tri in ((0, 1, 2), (0, 2, 3)):
                vs = [verts[j] for j in tri]
                if None in vs:
                    continue
                if joined(vs[0], vs[1]) and joined(vs[1], vs[2]) and joined(vs[0], vs[2]):
                    triangles.append(tuple(index[quad[j]] for j in tri))
    return RoomMesh([v.point for v in grid.values()], triangles, planes,
                    [v.plane for v in grid.values()])


def reconstruct(corr: list[Correspondence], staff: Staff, ring: RingCamera,
                stride: int, seed: int = 0) -> tuple[RoomMesh, dict]:
    """Whole pipeline: fuse, find planes, settle labels, snap, triangulate."""
    grid = fuse(corr, staff, ring)
    planes = find_planes(grid, seed)
    settle_labels(grid, planes, ring, stride)
    snap_to_planes(grid, planes, ring)
    return build_mesh(grid, planes, ring, stride), grid
