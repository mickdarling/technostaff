"""High-resolution crown options: sharpness, light, geometry and the committed numbers."""

import json
import math
from dataclasses import replace
from pathlib import Path

import pytest

from sim import holodeck as h
from sim.demo import rounded
from sim.trades import spot_diameter
from tests.near import difference

REPORT = json.loads((Path(__file__).resolve().parent.parent / "docs/figures/holodeck.json").read_text())


def test_committed_numbers_match_the_code():
    assert difference(REPORT["optics"], json.loads(json.dumps(rounded(h.report())))) is None


# --- the sharpness model against cases with known answers ------------------------

def test_perfect_square_pixels_reach_their_addressed_resolution():
    ideal = replace(h.CINEBEAM, shift=1, aperture=0.05)
    assert h.effective_ppd(ideal, 1000.0) == ideal.nominal_ppd


def test_shifted_pixels_lose_all_contrast_at_the_4k_limit():
    limit = 0.5 / h.CINEBEAM.pixel  # one bright, one dark 4K pixel
    assert h.contrast_at(h.CINEBEAM, limit, 3.0) == pytest.approx(0.0, abs=1e-9)
    assert h.contrast_at(replace(h.CINEBEAM, shift=1), limit, 3.0) > h.PICTURE_CONTRAST


def test_scanner_contrast_is_the_transform_of_its_gaussian_spot():
    e, z, f = h.HD309, 3.0, 400.0
    d = spot_diameter(z, e.aperture) / z
    step = d / 200
    xs = [(-600 + k) * step for k in range(1201)]
    weight = [math.exp(-8 * x * x / d**2) for x in xs]
    direct = sum(w * math.cos(2 * math.pi * f * x) for w, x in zip(weight, xs)) / sum(weight)
    pixel = math.sin(math.pi * f * e.pixel) / (math.pi * f * e.pixel)
    assert h.contrast_at(e, f, z) == pytest.approx(direct * pixel, rel=1e-4)


def test_defocus_disc_matches_its_series_and_first_zero():
    for x in (0.1, 0.7, 2.0):
        series = sum((-1) ** k * (x / 2) ** (2 * k) / math.factorial(k) / math.factorial(k + 1) for k in range(12))
        assert h._disc(x) == pytest.approx(series, rel=1e-6)
    assert h._disc(3.8317) == pytest.approx(0.0, abs=1e-4)


def test_effective_resolution_never_beats_the_pixels_sent():
    for e in (h.HD309, h.CINEBEAM, h.NATIVE_4K, h.LED_1080P):
        for z in (1.0, 3.0, 5.0):
            assert 0 < h.effective_ppd(e, z) <= e.nominal_ppd


def test_only_the_lens_needs_focus():
    assert h.effective_ppd(h.HD309, 1.5, focus=5.0) == h.effective_ppd(h.HD309, 1.5)
    assert h.effective_ppd(h.CINEBEAM, 1.5, focus=3.0) < 0.35 * h.effective_ppd(h.CINEBEAM, 1.5)


def test_no_fixed_lens_beats_the_focus_free_limit():
    limit, aperture = h.focus_free_limit()
    focus = 2.0 / (1 / 1.5 + 1 / 5.0)
    for scale in (0.3, 0.6, 1.7, 3.0):
        e = replace(h.IDEAL, aperture=aperture * scale)
        assert min(h.effective_ppd(e, z, focus) for z in (1.5, 5.0)) < limit
    assert limit < h.ACUITY_20_20  # so real 20/20 sharpness over a whole room needs refocusing


def test_squeezing_a_scanner_sharpens_it_but_buys_no_light():
    fine = h.HD309.zoomed(2.0)
    assert fine.nominal_ppd == pytest.approx(2 * h.HD309.nominal_ppd, rel=0.04)
    assert h.effective_ppd(h.HD309) < h.effective_ppd(fine) < fine.nominal_ppd
    assert h.scanned_class2_lumens(fine) < 1.05 * h.scanned_class2_lumens(h.HD309)


def test_rocking_staff_costs_more_than_a_third_of_the_4k_detail():
    still, rocking = h.effective_ppd(h.CINEBEAM), h.effective_ppd(h.CINEBEAM, smear=h.sway_smear())
    assert rocking < 0.67 * still


# --- light and eyes ---------------------------------------------------------------

def test_throw_matches_the_owners_manual_table():
    for distance, width, height in ((1328, 1107, 623), (2125, 1771, 996), (3188, 2657, 1494)):
        assert 2 * distance * math.tan(h.CINEBEAM.fov_h / 2) == pytest.approx(width, rel=2e-3)
        assert 2 * distance * math.tan(h.CINEBEAM.fov_v / 2) == pytest.approx(height, rel=2e-3)


def test_lux_is_lumens_over_the_lit_area():
    e = h.CINEBEAM
    centre = h.lux(e, 3.0)
    area = 4 * 9 * math.tan(e.fov_h / 2) * math.tan(e.fov_v / 2)
    assert 0.9 < centre / (e.lumens / area) < 1.2
    assert h.black_lux(h.HD309) == 0.0 < h.black_lux(e)


def test_model_lands_in_the_risk_group_printed_on_the_projector():
    """The owner's manual says Risk Group 2, which is judged at 1 m."""
    at_1m = h.lens_hazard(h.CINEBEAM, 1.0)
    assert at_1m["thermal_ratio"] < 1.0 < at_1m["blue_ratio_to_group_1"]
    assert at_1m["blue_radiance"] < 4e6  # the Risk Group 2 blue limit
    assert h.lens_hazard(h.CINEBEAM, 0.1)["thermal_ratio"] < 1.0


def test_radiance_stops_rising_once_the_lens_fills_the_measuring_field():
    near, nearer = (h.lens_hazard(h.CINEBEAM, r)["blue_radiance"] for r in (0.5, 0.25))
    assert near == pytest.approx(nearer)
    assert h.lens_hazard(h.CINEBEAM, 2.0)["blue_radiance"] == pytest.approx(
        h.lens_hazard(h.CINEBEAM, 1.0)["blue_radiance"] / 4)


# --- tiles and geometry --------------------------------------------------------------

def test_three_portrait_tiles_reach_from_floor_to_ceiling():
    t = h.Tiling(h.CINEBEAM, 3, portrait=True)
    width, height = t.field
    assert width == pytest.approx(3 * h.CINEBEAM.fov_v - 2 * t.overlap)
    assert 2 * 3 * math.tan(height / 2) == pytest.approx(2.5, abs=0.01)
    assert t.pixels[1] == 3840 and 5900 < t.pixels[0] < 6100


def test_stack_diameter_encloses_every_box_corner():
    t = h.Tiling(h.CINEBEAM, 3, portrait=True)
    crown = h.stack_crown(t)
    _, tall, length = h.CINEBEAM.box
    assert crown["diameter_mm"] / 2e3 > math.hypot(tall / 2, length / 2) + 0.008
    assert crown["height_mm"] > 3 * 80


def test_fanned_tiles_meet_where_rays_cross():
    t = h.Tiling(h.CINEBEAM, 2, portrait=True)
    radius, fov, turn = 0.0675, h.CINEBEAM.fov_v, t.spacing
    # Trace the facing edges of two neighbours and intersect them.
    (x1, y1), a = (radius, 0.0), fov / 2
    (x2, y2), b = (radius * math.cos(turn), radius * math.sin(turn)), turn - fov / 2
    det = math.cos(a) * -math.sin(b) + math.cos(b) * math.sin(a)
    s = ((x2 - x1) * -math.sin(b) + math.cos(b) * (y2 - y1)) / det
    meet = (x1 + s * math.cos(a), y1 + s * math.sin(a))
    assert h.tiles_meet(t, radius) == pytest.approx(math.hypot(*meet), rel=0.01)


def test_shared_mirror_suits_scanners_and_not_sealed_4k_boxes():
    small, large = h.shared_mirror_crown(h.HD309), h.shared_mirror_crown(h.CINEBEAM)
    today = 139.7
    assert small["ring_diameter_mm"] < today < large["ring_diameter_mm"]
    assert large["mirror_width_mm"] > 500
    assert h.stack_crown(h.Tiling(h.CINEBEAM, 3, True))["diameter_mm"] < large["ring_diameter_mm"]


def test_gen2_staff_balance_power_and_stiffness():
    g = h.gen2_staff()
    assert g["gen2"]["tip_angle_deg"] < g["today"]["tip_angle_deg"]
    assert g["gen2"]["push_to_tip_N"] > g["today"]["push_to_tip_N"]
    assert 1.0 < g["runtime_h_600Wh"] < 3.0
    modes = g["shaft_mode_hz"]
    assert modes["same 50.8 mm shaft"] < 0.6 * modes["today"] < modes["76.2 mm shaft, 3.2 mm wall"]


def test_whole_room_at_20_20_is_out_of_reach():
    assert h.sphere_megapixels() == pytest.approx(41253 * 3600 / 1e6, rel=1e-3)
    assert h.sphere_megapixels() / h.Tiling(h.CINEBEAM, 1).effective_megapixels() > 30
