"""Shared by the slower tests: one scanned and mapped room, and a pool of worker processes."""

from __future__ import annotations

import os
from concurrent.futures import ProcessPoolExecutor
from dataclasses import dataclass

import pytest

from sim.calibration import calibrate, random_build
from sim.recovery import RoomMesh, reconstruct
from sim.room import Scene, default_room
from sim.staff import RingCamera, Staff, StaffParams, upright
from sim.structured_light import Scanner, scan_poses
from sim.vec import Rigid

STRIDE = 15
BASE_XY = (2.6, 2.2)


@dataclass
class Twin:
    scene: Scene
    base: Rigid
    ring: RingCamera
    nominal: Staff  # the drawing
    truth: Staff  # as built; algorithms never read it
    estimate: Staff  # after self-calibration
    matches: list
    mesh: RoomMesh
    grid: dict


@pytest.fixture(scope="session")
def twin() -> Twin:
    scene, base = default_room(), upright(BASE_XY)
    nominal = Staff(StaffParams())
    truth = Staff(random_build(nominal.params, seed=4, spread=1.0))
    ring = RingCamera(nominal.params)
    matches = Scanner(scene, truth, ring, base, STRIDE, seed=3).scan(scan_poses())
    estimate = calibrate(nominal, ring, matches)
    mesh, grid = reconstruct(matches, estimate, ring, STRIDE)
    return Twin(scene, base, ring, nominal, truth, estimate, matches, mesh, grid)


@pytest.fixture(scope="session")
def worker_count() -> int:
    """How many processes the CAD checks may start. ``TEST_WORKERS=4`` spares a busy computer."""
    return int(os.environ.get("TEST_WORKERS") or min(12, os.cpu_count() or 1))


@pytest.fixture(scope="session")
def pool(worker_count):
    """Worker processes for the CAD checks, started only if a test asks."""
    with ProcessPoolExecutor(max_workers=worker_count) as workers:
        yield workers
