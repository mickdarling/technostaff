"""Closed-loop self-calibration and re-lock.

``calibrate`` recovers the crown's build errors from structured light alone, using
two kinds of residual:

* Epipolar: the ring ray and the projector ray must intersect. Needs no scene
  knowledge. The baseline is vertical, so a single level sweep barely sees
  elevation error (it passes for a depth change). Sweeping several elevations
  fixes that: off-axis pixels then move in azimuth as elevation changes. Tilt
  diversity in the scan is what makes this calibration work.
* Floor: the staff stands on the floor, so the floor is a free, known target. It
  is an independent cross-check on scale and elevation, not a necessity.

``relock`` recovers the staff's pose after a bump from landmarks already mapped.
"""

from __future__ import annotations

import math
import random
from dataclasses import replace

from .solve import levenberg_marquardt
from .staff import Pose, RingCamera, Staff, StaffParams
from .structured_light import Correspondence
from .vec import Rigid, Vec, add, along, cross, dot, matmul, rotation, sub

DEG = math.pi / 180.0
MM = 1e-3

# (name, prior sigma = build tolerance, finite-difference step)
PARAMETERS = (
    ("pan_zero", 2.0 * DEG, 1e-6),
    ("tilt_zero", 1.0 * DEG, 1e-6),
    ("axis_skew", 0.5 * DEG, 1e-6),
    ("boresight_x", 1.5 * DEG, 1e-6),
    ("boresight_y", 1.5 * DEG, 1e-6),
    ("boresight_z", 1.5 * DEG, 1e-6),
    ("decentre_x", 2.0 * MM, 1e-6),
    ("decentre_y", 2.0 * MM, 1e-6),
    ("proj_distance", 2.0 * MM, 1e-6),
    ("surface_offset", 1.0 * MM, 1e-6),
    ("axis_offset", 1.0 * MM, 1e-6),
)


def pack(p: StaffParams) -> list[float]:
    return [p.pan_zero, p.tilt_zero, p.axis_skew, *p.boresight, *p.decentre,
            p.proj_distance, p.surface_offset, p.axis_offset]


def unpack(x: list[float], like: StaffParams) -> StaffParams:
    return replace(like, pan_zero=x[0], tilt_zero=x[1], axis_skew=x[2],
                   boresight=tuple(x[3:6]), decentre=tuple(x[6:8]),
                   proj_distance=x[8], surface_offset=x[9], axis_offset=x[10])


def random_build(nominal: StaffParams, seed: int, spread: float = 0.6) -> StaffParams:
    """A staff as actually built: every parameter off by a fraction of tolerance."""
    rng = random.Random(seed)
    x = [v + rng.uniform(-spread, spread) * sigma
         for v, (_, sigma, _) in zip(pack(nominal), PARAMETERS)]
    return unpack(x, nominal)


def floor_candidates(corr: list[Correspondence], ring: RingCamera,
                     max_range: float = 2.2) -> list[tuple[Correspondence, Vec]]:
    """Samples whose ring ray would meet the floor nearby, with that floor point.

    Some really hit furniture. The robust loss rejects those.
    """
    out = []
    for c in corr:
        o, d = ring.ray(c.cam, c.ix, c.iy)
        if d[2] < -0.25:
            t = -o[2] / d[2]
            if t * math.hypot(d[0], d[1]) <= max_range:
                out.append((c, along(o, d, t)))
    return out


def calibrate(nominal: Staff, ring: RingCamera, corr: list[Correspondence],
              samples: int = 500, seed: int = 0, use_floor: bool = True) -> Staff:
    """Estimate the staff's true parameters from structured-light matches."""
    rng = random.Random(seed)
    pick = rng.sample(corr, min(samples, len(corr)))
    floor = floor_candidates(corr, ring) if use_floor else []
    floor = rng.sample(floor, min(samples, len(floor)))
    rays = [(c, *ring.ray(c.cam, c.ix, c.iy)) for c in pick]
    like, proj = nominal.params, nominal.proj
    sigma = 0.45e-3  # rad, expected angular noise of one match

    def residuals(x: list[float]) -> list[float]:
        staff = Staff(unpack(x, like), proj)
        cache: dict[Pose, object] = {}

        def optics(pose: Pose):
            if pose not in cache:
                cache[pose] = staff.at(pose)
            return cache[pose]

        r = []
        for c, o, d in rays:
            po, pd = optics(c.pose).virtual_ray(c.u, c.v)
            plane = cross(sub(o, po), pd)
            r.append(dot(d, plane) / math.sqrt(dot(plane, plane)) / sigma)
        for c, target in floor:
            px = optics(c.pose).project(target)
            if px is None:
                r += [50.0, 50.0]
            else:
                r.append((px[0] - c.u) / proj.fx / sigma)
                r.append((px[1] - c.v) / proj.fy / sigma)
        return r

    x = nominal_x = pack(like)
    prior = [s for _, s, _ in PARAMETERS]
    steps = [h for _, _, h in PARAMETERS]
    # Anneal the outlier threshold: wide while the build error dominates.
    for cauchy in (100.0, 20.0, 4.0):
        x, _ = levenberg_marquardt(residuals, x, steps, prior, cauchy,
                                   prior_mean=nominal_x, iterations=12)
    return Staff(unpack(x, like), proj)


def pointing_error(truth: Staff, estimate: Staff, poses: list[Pose],
                   distance: float = 3.0) -> list[float]:
    """Angle (rad) between where a pixel goes and where the model says it goes.

    Judged by outcome, not by parameters: some parameter pairs (tilt zero and
    in-plane boresight) do nearly the same thing and only their sum matters.
    """
    errors = []
    w, h = truth.proj.width, truth.proj.height
    for pose in poses:
        a, b = truth.at(pose), estimate.at(pose)
        for u, v in ((0.15 * w, 0.2 * h), (0.5 * w, 0.5 * h), (0.85 * w, 0.8 * h)):
            pa, pb = along(*a.virtual_ray(u, v), distance), along(*b.virtual_ray(u, v), distance)
            errors.append(math.dist(pa, pb) / distance)
    return errors


def relock(landmarks: list[Vec], bearings: list[Vec], centres: list[Vec], guess: Rigid,
           noise: float = 0.5e-3) -> Rigid:
    """Six-degree-of-freedom staff pose from bearings to mapped room points.

    ``landmarks`` are room-frame points, ``bearings`` unit rays in the staff
    frame from the ring centres ``centres``. Robust to moved furniture.
    """

    def compose(x: list[float]) -> Rigid:
        return Rigid(matmul(rotation(tuple(x[:3])), guess.R), add(guess.t, tuple(x[3:])))

    def residuals(x: list[float]) -> list[float]:
        pose = compose(x)
        r = []
        for point, ray, centre in zip(landmarks, bearings, centres):
            rel = sub(pose.inv_point(point), centre)
            n = math.sqrt(dot(rel, rel))
            miss = cross(rel, ray)
            r += [miss[0] / n / noise, miss[1] / n / noise, miss[2] / n / noise]
        return r

    x = [0.0] * 6
    for cauchy in (60.0, 5.0):
        x, _ = levenberg_marquardt(residuals, x, [1e-6] * 6, None, cauchy, iterations=15)
    return compose(x)
