"""EyeTap optics: the shared viewpoint, parallax, stray light, polarisation and bright pupils."""

import json
import math
from dataclasses import replace
from pathlib import Path

import pytest

from sim import eyetap as e
from sim.demo import rounded
from sim.holodeck import CINEBEAM, HD309
from sim.staff import ColinearCamera, Staff, aim
from sim.vec import add, along, cross, dot, norm, scale, sub, unit
from tests.near import difference, drawing_difference

REPORT = json.loads((Path(__file__).resolve().parent.parent / "docs/figures/eyetap.json").read_text())
PLATE = e.Plate(e.GEN1.plate)
THIN = e.Plate(e.GEN1.plate, thickness=1e-9)
SPLITTERS = ("npbs_50", "npbs_70", "npbs_30", "pellicle")


def test_committed_numbers_match_the_code():
    assert difference(REPORT["optics"], json.loads(json.dumps(rounded(e.report())))) is None


def test_committed_tracking_study_matches_the_code(pool):
    assert difference(REPORT["study"], json.loads(json.dumps(rounded(e.tracking_study(pool))))) is None


# --- Mann's rule: camera and projector the same distance from the diverter ------------------

def test_camera_and_projector_are_equally_far_from_the_diverter():
    camera, middle = e.camera_place(THIN), (0.0, 0.0, THIN.distance)
    assert camera == pytest.approx((-THIN.distance, 0.0, THIN.distance), abs=1e-8)
    assert norm(sub(camera, middle)) == pytest.approx(THIN.distance, abs=1e-8)


def test_reflection_keeps_distances_and_undoes_itself():
    a, b = (0.003, -0.01, 0.4), (-0.02, 0.005, 1.7)
    assert PLATE.reflect(PLATE.reflect(a)) == pytest.approx(a)
    assert norm(sub(PLATE.reflect(a), PLATE.reflect(b))) == pytest.approx(norm(sub(a, b)))


def test_without_glass_the_two_agree_exactly_at_every_distance():
    camera = e.camera_place(THIN)
    for z in (0.5, 1.0, 5.0, 1000.0):
        assert e.disagreement(THIN, camera, z) < 1e-6 * z


def test_with_real_glass_they_agree_to_a_tenth_of_a_millimetre():
    camera = e.camera_place(PLATE)
    assert all(e.disagreement(PLATE, camera, z) <= 1.0e-4 for z in (0.5, 1.0, 2.0, 3.0, 5.0))
    assert e.disagreement(PLATE, camera, 50.0) < 2e-3


@pytest.mark.parametrize("gap", [2e-3, 5e-3, 15e-3, 35e-3])
@pytest.mark.parametrize("z", [0.5, 1.0, 5.0])
def test_a_camera_to_the_side_misses_by_the_textbook_amount(gap, z):
    camera = add(e.camera_place(THIN), (0.0, gap, 0.0))
    assert e.disagreement(THIN, camera, z) == pytest.approx(e.fixed_map_miss(gap, z), rel=0.03)


@pytest.mark.parametrize("elevation", [-55, -30, 0, 30, 55])
def test_viewpoint_is_shared_at_every_mirror_tilt(elevation):
    """The steering mirror comes after the diverter, so it folds both pupils alike."""
    optics = Staff().at(aim(0.0, math.radians(elevation)))
    in_diverter = PLATE.reflect(e.camera_place(PLATE))
    seen = optics.reflect_point(add(optics.origin, in_diverter))
    assert norm(sub(seen, optics.v_origin)) < 0.6e-3

    pixel, right, down = (1100.0, 90.0), 0.0, 0.0
    ray = optics.virtual_ray(*pixel)
    spots = [along(ray[0], ray[1], z) for z in (0.5, 1.0, 5.0)]
    tapped = [ColinearCamera((right, down)).observe(optics, s) for s in spots]
    beside = [ColinearCamera((0.035, 0.0)).observe(optics, s) for s in spots]
    assert all(t == pytest.approx(tapped[0], abs=1e-9) for t in tapped)
    assert abs(beside[0][0] - beside[2][0]) > 0.05


def test_glass_steps_the_axis_sideways_and_does_not_turn_it():
    point, d = PLATE.exit_ray(0.0, 0.0)
    assert d == (0.0, 0.0, 1.0)
    assert math.hypot(point[0], point[1]) == pytest.approx(e.glass_shift(PLATE.thickness, math.pi / 4))
    assert dot(sub(point, (0.0, 0.0, PLATE.distance)), PLATE.normal) == pytest.approx(0.0, abs=1e-12)


def test_apparent_pupil_moves_by_half_a_plate():
    pupil, miss = e.apparent_pupil(PLATE)
    assert 0.4e-3 < norm(pupil) < 0.7e-3
    assert miss < 0.1e-3


def test_diverter_size_against_traced_rays():
    fold, wide = 0.5 * HD309.fov_v, 0.5 * HD309.fov_h
    size = e.footprint(0.024, fold, wide)
    n, middle = PLATE.normal, (0.0, 0.0, 0.024)
    hits = []
    for x in (-math.tan(fold), math.tan(fold)):
        for y in (-math.tan(wide), math.tan(wide)):
            d = unit((x, y, 1.0))
            hits.append(scale(d, dot(middle, n) / dot(d, n)))
    along_slope = [dot(sub(h, middle), (e.HALF, 0.0, e.HALF)) for h in hits]
    assert max(along_slope) - min(along_slope) == pytest.approx(size["slope"])
    assert max(h[1] for h in hits) - min(h[1] for h in hits) == pytest.approx(size["width"])


def test_stock_plate_covers_the_camera_view_and_the_picture():
    camera = e.footprint(e.GEN1.plate, *e.CAMERA_FIELD)
    picture = e.footprint(e.GEN1.plate, 0.5 * HD309.fov_v, 0.5 * HD309.fov_h)
    for size in (camera, picture):
        assert 2.0 * max(size["slope_low"], size["slope_high"]) < e.STOCK_PLATE[0]
        assert size["width"] < e.STOCK_PLATE[1]


def test_ghost_step_and_wedge():
    inside = math.asin(math.sin(math.pi / 4) / e.GLASS)
    flat = e.ghost(1.0e-3, 0.5, 0.01)
    assert flat["step_m"] == pytest.approx(2.0 * 1.0e-3 * math.tan(inside) * math.cos(math.pi / 4))
    assert flat["turn_rad"] == 0.0
    assert flat["step_m"] < HD309.pixel * 3.0  # hidden inside one pixel at 3 m
    square_on = e.ghost(1.0e-3, 0.5, 0.01, wedge=1e-3, incidence=0.0)
    assert square_on["turn_rad"] == pytest.approx(2.0 * e.GLASS * 1e-3)


def test_coating_edge_slides_to_the_blue_with_angle():
    edges = [e.edge_at(math.radians(a), 800.0) for a in (0, 30, 45, 60)]
    assert edges == sorted(edges, reverse=True)
    assert edges[2] == pytest.approx(800.0)
    beam = 0.5 * HD309.fov_v
    assert e.edge_at(math.pi / 4 - beam, 800.0) < e.NIR - 15.0  # the lamp still reflects
    assert e.edge_at(math.pi / 4 + beam, 725.0) > max(e.PRIMARIES) + 20.0  # red still passes


# --- parallax and mask size --------------------------------------------------------------------

@pytest.mark.parametrize("gap", e.OFFSETS)
@pytest.mark.parametrize("error", e.DEPTH_ERRORS)
@pytest.mark.parametrize("z", e.DEPTHS)
def test_parallax_formula_against_rays(gap, z, error):
    """Eye on the axis at ``z``; camera ``gap`` to the side; the range judged ``error`` too short."""
    believed = gap - gap / z * (z - error)  # where the camera's ray is at the wrong range
    lands = believed / (z - error) * z  # where the projector's ray to that point meets the eye's plane
    assert e.parallax(gap, z, error) == pytest.approx(lands, abs=1e-12)


@pytest.mark.parametrize("gap", [0.0, 0.035])
@pytest.mark.parametrize("error", [0.05, 0.2])
def test_mask_covers_the_eye_anywhere_within_the_range_error_and_is_no_bigger_than_it_must(gap, error):
    core, judged = 0.015, 1.0
    radius = e.mask_needed(core, gap, judged, error)
    spare = []
    for k in range(-10, 11):
        true = judged + error * k / 10
        aim_miss = gap * abs(true - judged) / judged
        spare.append(radius * true / judged - core - aim_miss)
    assert min(spare) == pytest.approx(0.0, abs=1e-12)


def test_eyetap_aims_without_any_range():
    for z in e.DEPTHS:
        assert e.fixed_map_miss(0.0, z) == 0.0
        assert all(e.parallax(0.0, z, err) == 0.0 for err in e.DEPTH_ERRORS)
    assert e.fixed_map_miss(0.035, 5.0) > 0.05


def test_eyetap_mask_is_never_bigger_and_the_saving_is_the_parallax():
    for by_speed in REPORT["optics"]["parallax"]["mask_mm"].values():
        for by_depth in by_speed.values():
            for z, by_error in by_depth.items():
                for err, got in by_error.items():
                    saving = 1e3 * e.parallax(0.035, float(z), float(err) / 1e3)
                    assert got["offset"] - got["eyetap"] == pytest.approx(saving, abs=0.11)  # both were rounded


def test_speed_sets_the_mask_unless_the_tracker_predicts():
    loop = 0.0174
    chased = [e.core_radius(v, loop, 3.0, False) for v in e.SPEEDS]
    predicted = [e.core_radius(v, loop, 3.0, True) for v in e.SPEEDS]
    assert chased == sorted(chased) and chased[-1] > 0.1
    assert len(set(predicted)) == 1 and predicted[0] < 0.02


def test_no_strip_of_the_picture_is_hidden_from_an_eyetap():
    hidden = REPORT["optics"]["parallax"]["blind_sliver_mm"]
    assert hidden["0"] == 0.0 < hidden["2"] < hidden["35"]


# --- moving eyes -------------------------------------------------------------------------------

def test_range_error_hurts_the_side_camera_more():
    for loop, groups in REPORT["study"].items():
        near = groups["0.9 to 1.5 m"]
        grows = {who: near[who]["200"] - near[who]["0"] for who in ("side", "eyetap")}
        assert grows["side"] > 1.5 * grows["eyetap"] > 0, loop


def test_the_delay_still_decides_at_60_hz():
    slow, fast = (REPORT["study"][loop]["1.8 to 3.5 m"]["eyetap"]["0"] for loop in e.STUDY_LOOPS)
    assert slow > 2.5 * fast


def test_eyetap_direction_does_not_depend_on_the_range_it_is_told():
    trial = e.group_trials(e.STUDY_LOOPS[1], "0.9 to 1.5 m", 1)[0]
    for offset, blind in ((0.0, True), (0.2, False)):
        exact, wrong = (e.bearing_errors(e.Lone(trial, offset, err)) for err in (0.0, 0.1))
        # Take the rescaling of the disc back out: what is left is aim alone.
        ratio = max(b / a for a, b in zip(exact, wrong))
        assert (ratio <= 1.0 + 0.1 / 0.55) == blind


def test_study_people_stay_in_their_zone():
    for name, (near, far, _) in e.GROUPS.items():
        for t in e.group_trials(e.STUDY_LOOPS[0], name, 4):
            assert near <= t.motion.distance <= far


# --- polarisation ------------------------------------------------------------------------------

@pytest.fixture
def perfect(monkeypatch):
    for name, value in (("PBS_PASS_P", 1.0), ("PBS_PASS_S", 0.0), ("PBS_BACK_P", 0.0), ("PBS_BACK_S", 1.0),
                        ("FILM_PASS", 1.0), ("FILM_LEAK", 0.0)):
        monkeypatch.setattr(e, name, value)


def test_perfect_parts_give_the_textbook_answers(perfect):
    assert e.polarised_return(1.0, False) == pytest.approx(0.0)  # a mirror hides
    assert e.polarised_return(1.0, True) == pytest.approx(1.0)  # with a wave plate it all comes in
    for wave_plate in (False, True):
        assert e.polarised_return(0.0, wave_plate) == pytest.approx(0.5)  # matt: half either way


def test_wave_plate_lets_mirror_like_light_in():
    """The opposite of what one hopes for: see section 4.2."""
    crossed = [e.polarised_return(k, False) for k in (0.0, 0.4, 0.9, 1.0)]
    turned = [e.polarised_return(k, True) for k in (0.0, 0.4, 0.9, 1.0)]
    assert crossed == sorted(crossed, reverse=True) and turned == sorted(turned)
    assert crossed[-1] < 0.005 < 0.5 < turned[-1]


def test_no_diverter_makes_light():
    for d in e.DIVERTERS.values():
        shares = (d.out, d.dump, d.back, d.glint, d.dust, d.direct, d.through)
        assert all(0.0 <= s <= 1.0 for s in shares), d.name
        assert d.out + d.dump <= 1.0 + 1e-9, d.name
    for key in SPLITTERS:
        d = e.DIVERTERS[key]
        assert d.out + d.back <= 1.0 + 1e-9 and d.out * d.back <= 0.25


# --- stray light -------------------------------------------------------------------------------

def test_split_ratio_cancels_out_of_the_trap():
    seen = {key: e.stray(e.DIVERTERS[key], e.GEN1, pocket=False)["trap"] for key in SPLITTERS}
    closed = e.VELVET / 0.5 * (3.0 / e.GEN1.trap) ** 2
    assert all(v == pytest.approx(closed) for v in seen.values())
    assert closed > 100


def test_stray_light_grows_with_distance_squared_and_with_dust():
    d = e.DIVERTERS["npbs_50"]
    near, far = (e.stray(d, e.GEN1, z=z)["total"] for z in (1.5, 3.0))
    assert far == pytest.approx(4.0 * near)
    clean, dusty = (e.stray(d, e.GEN1, dust=x) for x in (0.05, 0.10))
    assert dusty["plate dust"] == pytest.approx(2.0 * clean["plate dust"])


def test_two_bounce_trap_beats_a_velvet_wall():
    assert e.trap_glow(e.GEN1, e.CLEAN, False) > 50 * e.trap_glow(e.GEN1, e.CLEAN, True)


def test_glass_reflection_formula():
    assert e.fresnel(0.0) == pytest.approx((0.52 / 2.52) ** 2)
    assert 0.045 < e.fresnel(math.pi / 4) < 0.06


def test_averaging_never_beats_the_error_left_by_subtraction():
    for key in ("npbs_50", "pbs", "hot_visible"):
        ratio = e.stray(e.DIVERTERS[key], e.GEN1)["total"]
        ceiling = 1.0 / (e.SUBTRACT * ratio)
        by_frames = [e.snr(n * 50.0, n * 50.0 * ratio) for n in (1, 100, 10**6)]
        assert by_frames == sorted(by_frames) and by_frames[-1] < ceiling
        assert by_frames[-1] == pytest.approx(ceiling, rel=0.01)


def test_snr_without_stray_light_is_plain_photon_noise():
    assert e.snr(1e6, 0.0) == pytest.approx(1e3, rel=1e-3)
    assert e.snr(100.0, 0.0, 4.0) == pytest.approx(2.0 * e.snr(100.0, 0.0))


def test_only_the_polarising_plates_are_usable_in_visible_light():
    for gen in ("gen1", "gen2"):
        rows = REPORT["optics"]["light"][gen]
        totals = {k: r["stray"]["total"] for k, r in rows.items() if "stray" in r and k != "side"}
        assert set(sorted(totals, key=totals.get)[:2]) == {"pbs", "pbs_qwp"}
        assert max(rows, key=lambda k: rows[k].get("snr", 0.0)) == "side"


def test_infrared_camera_does_not_see_the_projector():
    leaks = [e.visible_leak(layout) for layout in (e.GEN1, e.GEN2)]
    assert all(0.0 < leak < 1.0 for leak in leaks)
    assert e.lamp_stray(e.GEN1, behind_plate=True) > 1.8 * e.lamp_stray(e.GEN1)


def test_a_shutter_cannot_part_the_flash_from_the_picture():
    stray = REPORT["optics"]["stray"]
    assert stray["pixel_ns"] < stray["flight_ns"] < 1e3
    assert 2.0 < stray["laser_gap_ms"] < 5.0


# --- light and laser safety --------------------------------------------------------------------

def test_no_diverter_lets_more_light_out_than_today():
    for key, row in REPORT["optics"]["light"]["gen1"].items():
        assert row["to_wall"] <= e.GEN1.limit + 1e-3, key


def test_half_mirrors_would_be_safety_parts_and_the_hot_mirror_is_not():
    rows = e.light_budget(e.GEN1)
    leaning = {k for k, r in rows.items() if r.get("plate_is_safety_part")}
    assert leaning == set(SPLITTERS)
    for key in ("pbs", "pbs_qwp", "hot_nir"):
        # Take the plate away: the filter alone still holds the limit.
        assert rows[key]["filter"] <= e.GEN1.limit + 1e-9


def test_gen2_has_no_filter_to_hide_the_loss():
    rows = e.light_budget(e.GEN2)
    whole = rows["side"]["lux_3m"]
    for key, d in e.DIVERTERS.items():
        assert rows[key]["filter"] == 1.0
        assert rows[key]["lux_3m"] == pytest.approx(d.out * whole)


# --- bright pupils -----------------------------------------------------------------------------

def test_glow_matches_the_two_published_anchors():
    z = 3.0
    assert e.pupil_glow(z * math.tan(math.radians(0.5)), z) > 0.88
    assert e.pupil_glow(z * math.tan(math.radians(3.0)), z) < 0.02
    assert e.pupil_glow(0.0, z) == 1.0


def test_lamps_sit_on_the_right_side_of_the_cone():
    dark = Staff().params.mirror_height - Staff().params.ring_height
    assert dark == pytest.approx(0.230)
    for z in (1.0, 2.0, 3.0):
        assert e.pupil_glow(e.GEN1.lamp_side, z) > 0.6
        assert e.pupil_glow(dark, z) < 0.001
    assert e.pupil_glow(0.120, 5.0) > 0.4  # why the second camera's lamp is too close


def test_pupil_signal_behaves():
    reach = [e.pupil_signal(z)["snr"] for z in (1.0, 2.0, 3.0, 5.0)]
    assert reach == sorted(reach, reverse=True)
    assert reach[2] > 5.0 > reach[3]
    assert e.pupil_signal(5.0, 6e-3)["snr"] > 5.0
    assert e.pupil_signal(3.0, dust=e.DUSTY)["snr"] < 0.5 * reach[2]
    assert e.pupil_signal(3.0, coaxial=False)["snr"] > reach[2]


def test_glow_goes_with_pupil_area():
    assert e.pupil_gain(8e-3) == pytest.approx(4.0 * e.pupil_gain(4e-3))


def test_lamp_is_safe_even_with_an_eye_on_the_window():
    lamp = e.lamp_exposure()
    assert lamp["average_w_m2"] < 0.5 * lamp["limit_w_m2"]
    assert lamp["stuck_on_minutes_allowed"] > 10.0
    assert lamp["stuck_on_retina_share"] < 0.5


def test_lamp_reflection_does_not_fill_the_sensor():
    assert 0.3 * e.FULL_WELL < e.lamp_dot()["electrons"] < 0.9 * e.FULL_WELL


# --- Gen 2 head --------------------------------------------------------------------------------

def test_gen2_plate_clears_the_box_and_the_camera_clears_the_front():
    for got, recess in ((e.gen2_head(y, r), r) for y in (0.0, 0.02, 0.035) for r in (0.01, 0.02, 0.035)):
        fold = 0.5 * CINEBEAM.fov_v + math.radians(3.0)
        assert 1e-3 * got["distance_mm"] / (1.0 + math.tan(fold)) >= recess + 0.002 - 1e-9
        assert 1e-3 * got["distance_mm"] >= recess + 0.0125
        assert 209.0 < got["diameter_mm"] < 231.0


def test_gen2_head_grows_with_a_deeper_pupil():
    for y in (0.0, 0.02, 0.035):
        sizes = [e.gen2_head(y, r)["diameter_mm"] for r in (0.01, 0.02, 0.035)]
        assert sizes == sorted(sizes)


def test_camera_belongs_on_the_side_the_picture_turns_away_from():
    away, toward = e.head_growth(1), e.head_growth(-1)
    assert max(away) < 2.0
    assert min(toward) > 10.0


def test_folding_across_the_long_side_would_be_too_steep():
    assert math.degrees(math.pi / 4 + 0.5 * CINEBEAM.fov_h) > 65.0
    assert math.degrees(math.pi / 4 + 0.5 * CINEBEAM.fov_v) < 60.0


# --- the command -------------------------------------------------------------------------------

def test_fast_run_writes_everything(tmp_path):
    from sim.eyetap_figures import run

    assert run(str(tmp_path), fast=True) == 0
    assert {p.name for p in tmp_path.iterdir()} == {
        "eyetap.json", "eyetap_optical_path.svg", "eyetap_parallax_vs_offset.svg", "eyetap_throughput_snr.svg"}
    assert difference(json.loads((tmp_path / "eyetap.json").read_text())["optics"], REPORT["optics"]) is None


def test_optical_path_figure_is_the_committed_one(tmp_path):
    from sim.eyetap_figures import draw_optical_path

    committed = Path(__file__).resolve().parent.parent / "docs/figures/eyetap_optical_path.svg"
    draw_optical_path(tmp_path / committed.name)
    assert drawing_difference((tmp_path / committed.name).read_text(), committed.read_text()) is None


def test_side_camera_model_agrees_with_a_ray_through_the_mirror():
    """Offset rays really do cross the projector's rays at one distance only."""
    here = (0.0, 0.035, 0.0)
    eye = (0.0, 0.0, 2.0)
    d = unit(sub(eye, here))
    assert norm(cross(sub(eye, here), d)) == pytest.approx(0.0, abs=1e-12)
    past = along(here, d, norm(sub(eye, here)) * 1.5)
    assert abs(past[1]) == pytest.approx(e.fixed_map_miss(0.035, 3.0), rel=1e-6)


def test_layout_is_consistent_with_a_thicker_plate():
    thick = e.Plate(e.GEN1.plate, thickness=3.3e-3)
    moved = norm(e.apparent_pupil(thick)[0])
    assert moved == pytest.approx(3.0 * norm(e.apparent_pupil(PLATE)[0]), rel=0.05)
    assert e.disagreement(thick, e.camera_place(thick), 5.0) < 0.5e-3
    assert replace(thick, thickness=PLATE.thickness) == PLATE
