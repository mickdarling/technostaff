"""Trade calculators: limits, hand checks and valid JSON."""

import json
import math

import pytest

from sim import trades
from sim.staff import Projector, Staff, StaffParams


def test_report_is_strict_json():
    text = json.dumps(trades.report(), allow_nan=False)
    assert json.loads(text)["power"]["total_W"] == pytest.approx(sum(trades.LOADS_W.values()))


def test_level_mirror_footprint_matches_the_law_of_sines():
    d, a = 0.06, math.radians(11.5)
    low, high, wide = trades.mirror_footprint(0.0, d)
    assert high == pytest.approx(d * math.sin(a) / math.cos(math.pi / 4 + a))
    assert low == pytest.approx(-d * math.sin(a) / math.cos(math.pi / 4 - a))
    assert wide > d * math.tan(math.radians(19.5))


def test_footprint_scales_with_distance():
    one, two = (trades.mirror_footprint(0.2, d) for d in (0.05, 0.10))
    assert two == pytest.approx(tuple(2 * x for x in one))


def test_projector_riding_the_pan_stage_shrinks_the_mirror():
    el = math.radians(30)
    low, high, _ = trades.mirror_footprint(el, 0.06, True)
    spans = [trades.mirror_footprint(el, 0.06, False, math.radians(p)) for p in range(0, 91, 15)]
    fixed = max(s[1] for s in spans) - min(s[0] for s in spans)
    assert fixed > 2.5 * (high - low)


def test_default_mirror_covers_the_working_range():
    staff = Staff(StaffParams())
    for deg in (-50, -30, 0, 20, 40):
        assert trades.raster_throughput(staff, math.radians(deg), grid=12) > 0.9


def test_upright_window():
    p = Projector()
    assert trades.upright_window(p, 0.0) == pytest.approx(39.0)
    assert trades.upright_window(p, math.pi / 2) == pytest.approx(23.0)
    assert min(trades.upright_window(p, math.radians(r)) for r in range(0, 91, 5)) < 21


def test_spot_grows_from_waist_to_diffraction_limit():
    assert trades.spot_diameter(0.0) == pytest.approx(0.8e-3)
    far = trades.spot_diameter(100.0) / 100.0
    assert far == pytest.approx(4 * 520e-9 / (math.pi * 0.8e-3), rel=1e-3)


def test_tip_over_hand_check():
    out = trades.tip_over({"mass": (5.0, 0.5)}, foot_radius=0.2, feet=3, push_height=1.5)
    assert out["tip_angle_deg"] == pytest.approx(math.degrees(math.atan(0.1 / 0.5)))
    assert out["push_to_tip_N"] == pytest.approx(5 * 9.81 * 0.1 / 1.5)


def test_wall_brightness_is_inverse_square_and_filtered():
    assert trades.wall_lux(2.0) == pytest.approx(trades.wall_lux(1.0) / 4)
    assert trades.wall_lux(1.0) == pytest.approx(trades.wall_lux(1.0, Projector(filter_od=0)) * 10**-0.5)


def test_curved_window_bends_off_axis_rays():
    """Checked against Snell's law applied step by step."""
    h, r1, r2, n = 0.020, 0.062, 0.065, 1.49
    x, y, d = -math.sqrt(r1**2 - h**2), h, (-1.0, 0.0)
    for radius, ratio in ((r1, 1 / n), (r2, n)):
        b = x * d[0] + y * d[1]
        t = -b + math.sqrt(max(0.0, b * b - (x * x + y * y - radius**2)))
        x, y = x + t * d[0], y + t * d[1]
        nx, ny = x / radius, y / radius
        cos_i = d[0] * nx + d[1] * ny
        cos_t = math.sqrt(1 - ratio**2 * (1 - cos_i**2))
        d = tuple(ratio * a + (cos_t - ratio * cos_i) * m for a, m in zip(d, (nx, ny)))
    bend = abs(math.atan2(d[1], -d[0]))
    assert trades.window_deviation(h, r1, r2) == pytest.approx(bend, rel=1e-6)
    assert 4e-3 < bend < 7e-3  # dozens of times the calibrated pointing error
    assert trades.window_deviation(0.0, r1, r2) == 0.0


def test_heat_balance_is_monotonic_and_plausible():
    rises = [trades.shaft_rise(w) for w in (5, 10, 20)]
    assert rises == sorted(rises)
    assert 5 < rises[1] < 25
    # Buoyancy through the shaft is a helper, not the cooling system.
    assert trades.chimney_watts(20.0) < 0.3 * 11


def test_runtime():
    assert trades.runtime_hours(8, load=22.0) == pytest.approx(8 * 18 * 0.85 * 0.9 / 22)
