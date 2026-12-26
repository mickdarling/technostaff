"""Repeated-trial studies: how often, not just whether once.

Run ``python3 -m sim studies``. Uses several processes; takes under a minute.
"""

from __future__ import annotations

import math
import os
import random
import statistics
from multiprocessing import Pool

from .calibration import calibrate, pointing_error, random_build
from .interlock import Detector, Interlock, SafetyConfig, Walk, simulate
from .room import default_room
from .staff import RingCamera, Staff, StaffParams, aim, upright
from .structured_light import Scanner, scan_poses

BASE = upright((2.6, 2.2))
LEVEL_SWEEP = scan_poses(30.0, (-2.0,))
FULL_SCAN = scan_poses(30.0)
WALKS = ((1.4, 0.05), (2.5, 0.05), (2.5, 0.30), (4.0, 0.05), (6.0, 0.05))  # (m/s, missed share)


def calibration_trial(seed: int) -> dict[str, float]:
    """Median pointing error (mrad) of one random build under each scan recipe."""
    nominal = Staff(StaffParams())
    ring = RingCamera(nominal.params)
    truth = Staff(random_build(nominal.params, seed, spread=1.0))
    poses = [aim(math.radians(a), math.radians(e)) for a in range(0, 360, 45) for e in (-30, 0, 30)]

    def error(staff: Staff) -> float:
        return 1e3 * statistics.median(pointing_error(truth, staff, poses))

    out = {"as built": error(nominal)}
    for name, schedule in (("one level sweep", LEVEL_SWEEP), ("five elevations", FULL_SCAN)):
        matches = Scanner(default_room(), truth, ring, BASE, 21, seed).scan(schedule)
        out[name] = error(calibrate(nominal, ring, matches))
        out[f"{name}, no floor"] = error(calibrate(nominal, ring, matches, use_floor=False))
    return out


def walk_trial(job: tuple[float, float, int]) -> tuple[int, int, float]:
    """One straight walk across the level beam: (lit head rays, unprotected, gap m)."""
    speed, miss_rate, seed = job
    rng = random.Random(seed)
    while True:
        height = rng.uniform(1.45, 1.80)
        a, b = (rng.uniform(0.3, 5.7), -0.3, height), (rng.uniform(0.3, 5.7), 5.3, height)
        if a[0] + (b[0] - a[0]) * (BASE.t[1] - a[1]) / (b[1] - a[1]) > 3.4:
            break  # crosses in front of the crown, not through the staff
    path = (a, b) if rng.random() < 0.5 else (b, a)
    lock = Interlock(SafetyConfig())
    lock.arm()
    detector = Detector(RingCamera(), BASE, rng, miss_rate=miss_rate)
    run = simulate(Staff().at(aim(0.0, 0.0)), BASE, [Walk(path, speed)], detector, lock,
                   duration=min(4.0, math.dist(a, b) / speed + 0.5))
    return run.lit_head_rays, run.unprotected_rays, min(run.clearance)


def report(builds: int = 12, walks: int = 60) -> dict:
    with Pool(max(1, (os.cpu_count() or 2) // 2)) as pool:
        trials = pool.map(calibration_trial, range(builds))
        jobs = [(speed, miss, seed) for speed, miss in WALKS for seed in range(walks)]
        results = pool.map(walk_trial, jobs, chunksize=2)
    calibration = {
        name: {"min": min(v), "median": statistics.median(v), "max": max(v)}
        for name in trials[0] for v in [[t[name] for t in trials]]
    }
    crossings = []
    for k, (speed, miss) in enumerate(WALKS):
        rows = [r for r in results[k * walks:(k + 1) * walks] if r[1]]
        crossings.append({
            "speed_m_s": speed,
            "missed_detections": miss,
            "crossings": len(rows),
            "with_a_lit_head": sum(r[0] > 0 for r in rows),
            "closest_lit_ray_mm": 1e3 * min((r[2] for r in rows), default=0.0),
        })
    return {"calibrated_pointing_error_mrad": calibration, "walks_through_the_beam": crossings}
