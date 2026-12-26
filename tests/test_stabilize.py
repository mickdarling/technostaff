"""Sway compensation, judged at the wall through the full mirror optics."""

import math

import pytest

from sim.stabilize import LeanFilter, SensorNoise, Sway, simulate_sway
from sim.staff import Staff, StaffParams, upright

STAFF = Staff(StaffParams())
BASE = upright((2.6, 2.2))
WALL_POINT = (6.0, 2.4, 1.5)  # 3.4 m away


def rms(values):
    return math.sqrt(sum(v * v for v in values) / len(values))


def settled(run, after=1.0):
    pairs = [(r, c) for t, r, c in zip(run.times, run.raw, run.corrected) if t > after]
    return [r for r, _ in pairs], [c for _, c in pairs]


def test_no_sway_no_error():
    still = Sway(amplitude=0.0, bump=0.0)
    perfect = SensorNoise(0.0, 0.0, 0.0)
    run = simulate_sway(STAFF, BASE, WALL_POINT, still, perfect, duration=0.5)
    assert max(run.raw) < 1e-9
    assert max(run.corrected) < 1e-9


def test_compensation_cuts_picture_motion_by_an_order_of_magnitude():
    raw, fixed = settled(simulate_sway(STAFF, BASE, WALL_POINT))
    assert rms(raw) > 0.010  # over a centimetre: clearly visible
    assert rms(fixed) < rms(raw) / 10
    assert max(fixed) < 0.008


def test_prediction_matters_as_much_as_sensing():
    raw, fixed = settled(simulate_sway(STAFF, BASE, WALL_POINT))
    _, late = settled(simulate_sway(STAFF, BASE, WALL_POINT, predict=False))
    assert rms(late) > 3 * rms(fixed)


def test_filter_learns_the_gyro_bias():
    f, bias = LeanFilter(), math.radians(0.3)
    for n in range(6000):
        f.gyro(n * 1e-3, bias, 1e-3)
        if n % 33 == 0 and n > 40:
            f.vision(n * 1e-3 - 0.04, 0.0)
    assert f.bias == pytest.approx(bias, rel=0.05)
    assert abs(f.angle) < 0.3e-3
