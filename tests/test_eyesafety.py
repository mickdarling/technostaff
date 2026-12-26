"""The AEL calculator is checked against published worked examples, then used."""

import math

import pytest

from sim.eyesafety import (
    CLASS_FACTOR,
    RasterBeam,
    ael_thermal,
    alpha_max,
    c5,
    exposure_ratio,
    slew_concentration,
    white_power,
)

# Schulmeister, "Scanned Laser Emission" (Seibersdorf 2026), section 6: a 5 mW
# visible beam rotating at 10 Hz past a 7 mm pupil, eye focused on the mirror.
OMEGA = 2 * math.pi * 10


def rotating_beam_ratio(diameter_mm: float, r_mm: float) -> float:
    t = 7.0 / (OMEGA * r_mm)
    return exposure_ratio(5e-3 * t, t, pulses=3, alpha=1e3 * diameter_mm / r_mm)


@pytest.mark.parametrize(
    "r_mm, published",
    [(100, 0.04), (150, 0.07), (200, 0.11), (300, 0.22), (399, 0.36), (400, 0.28),
     (1000, 0.55), (2000, 0.62), (2100, 0.61)],
)
def test_reproduces_published_table_10(r_mm, published):
    assert rotating_beam_ratio(2.0, r_mm) == pytest.approx(published, abs=0.006)


def test_reproduces_published_1p5_mm_beam_case():
    assert rotating_beam_ratio(1.5, 1000) == pytest.approx(0.73, abs=0.005)


def test_reproduces_published_simplified_limit():
    t = 7.0 / (OMEGA * 100)
    assert ael_thermal(t) / t == pytest.approx(3.8e-3, rel=0.01)


def test_continuous_exposure_recovers_the_1_mw_class_2_limit():
    assert ael_thermal(0.25) / 0.25 == pytest.approx(1e-3, rel=0.02)


def test_white_balance_matches_buckley_2010():
    # Buckley: 46 mW of 642/532/445 nm D65 white is about 11 lm.
    assert sum(white_power(11.0, (642.0, 532.0, 445.0))) == pytest.approx(46e-3, rel=0.05)


def test_alpha_max_is_continuous_where_the_standard_is():
    assert alpha_max(625e-6) == pytest.approx(5.0)
    assert alpha_max(0.25) == pytest.approx(100.0)


def test_c5_rules():
    assert c5(1e-6, 1e6, 50.0) == 1.0  # micro-cavitation regime, Class 2 time base
    assert c5(1e-3, 1e6, 5.0) == 1.0  # small stationary image
    assert c5(1e-3, 1e6, 6.0) == 0.4  # alpha below alpha_max
    assert c5(1e-3, 1e6, 50.0) == 0.2  # alpha above alpha_max
    assert c5(1e-3, 16, 50.0) == pytest.approx(0.5)


def test_pupil_fraction_is_inverse_square_and_bounded():
    beam = RasterBeam()
    assert beam.pupil_fraction(0.2) == pytest.approx(beam.pupil_fraction(0.1) / 4)
    assert beam.pupil_fraction(1e-4) == 1.0


def test_hd309_is_class_3r_not_class_2_by_the_scanned_beam_rules():
    """The design driver: 34 lm from a bare raster exceeds Class 2 up close."""
    ratio, distance, _ = RasterBeam().worst_ratio()
    assert 1.0 < ratio < CLASS_FACTOR["3R"]
    assert distance < 0.2


def test_od_0p5_filter_brings_the_module_inside_class_2():
    for diameter in (0.6e-3, 0.8e-3, 1.0e-3):
        filtered = RasterBeam(lumens=34.0 * 10**-0.5, beam_diameter=diameter)
        assert filtered.worst_ratio()[0] < 0.8


def test_class_1_white_is_out_of_reach_because_of_blue():
    filtered = RasterBeam(lumens=34.0 * 10**-0.5)
    assert filtered.blue_ratio(0.1) > 3.0


def test_max_lumens_is_self_consistent():
    limit = RasterBeam().max_lumens("2")
    assert RasterBeam(lumens=limit).worst_ratio()[0] == pytest.approx(1.0)


def test_no_electronics_can_rescue_a_stalled_beam():
    assert RasterBeam().stalled_time_to_limit() < 5e-6


def test_slew_limit():
    assert slew_concentration(math.radians(120)) < 1.10
    assert slew_concentration(1e6) == math.inf
