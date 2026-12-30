"""Several sensors round one turning diverter: paths, smear, light, stepping and windows."""

import json
import math
import random
import xml.etree.ElementTree as ET
from pathlib import Path

import pytest

from sim import strobe, turret_figures
from sim import turret as t
from sim.__main__ import main
from sim.demo import finite, rounded
from sim.eyetap import GEN1, SUBTRACT, Plate, apparent_pupil, camera_place, pupil_signal
from sim.vec import cross, dist, dot, norm, scale, sub, unit
from tests.near import difference

REPORT = json.loads((Path(__file__).resolve().parent.parent / "docs/figures/turret.json").read_text())
D = GEN1.plate
BARE = Plate(D, thickness=1e-12)  # the coating alone


def test_committed_numbers_match_the_code():
    assert difference(REPORT, json.loads(json.dumps(rounded(finite(turret_figures.report()))))) is None


# --- one viewpoint --------------------------------------------------------------------------------

@pytest.mark.parametrize("count", [3, 4, 5])
def test_every_station_has_the_same_path_as_the_projector(count):
    source, _ = apparent_pupil(Plate(D))  # where the picture seems to come from, seen through the glass
    ours = 1e3 * dist(source, (0.0, 0.0, D))
    for got in t.station_check(count=count):
        assert got["camera_to_plate_mm"] == pytest.approx(ours, abs=0.01)
        assert got["path_m"] == pytest.approx(dist(source, (0.0, 0.0, 2.0)), abs=5e-5)
        assert got["miss_mm"] < 0.25


@pytest.mark.parametrize("degrees", [0, 37, 90, 180, 270])
def test_without_glass_every_station_is_the_projector(degrees):
    """By hand: reflect the camera in the tilted plane and it lands on the projector's pupil."""
    a = math.radians(degrees)
    normal = (-math.sqrt(0.5) * math.cos(a), -math.sqrt(0.5) * math.sin(a), math.sqrt(0.5))
    camera = (-D * math.cos(a), -D * math.sin(a), D)
    image = sub(camera, scale(normal, 2.0 * dot(normal, sub(camera, (0.0, 0.0, D)))))
    assert norm(image) < 1e-12
    assert dist(t.station(BARE, a), camera) < 1e-9
    assert dist(t.mirrored(BARE, a, camera), image) < 1e-12


def test_paths_are_equal_over_the_whole_picture():
    """Off the middle too: plate to camera is as long as plate to projector."""
    for slopes in ((0.15, 0.3), (-0.2, 0.1)):
        for a in (0.0, 1.0, math.pi / 2):
            camera = t.station(BARE, a)
            straight = 2.0 * norm((*slopes, 1.0))
            assert t.path_length(BARE, a, camera, 2.0, slopes) == pytest.approx(straight, abs=1e-9)


@pytest.mark.parametrize("error", [1e-4, 1e-3, 5e-3])
def test_a_wrong_angle_swings_the_view_once_and_not_twice(error):
    got = t.misaim(error)
    assert got["swing"] == pytest.approx(error, rel=1e-3)
    assert abs(got["roll"]) == pytest.approx(error, rel=1e-2)
    x, _, z = camera_place(Plate(D))
    assert got["viewpoint"] == pytest.approx((z - D - x) * error, rel=1e-3)  # by hand, for a small turn


def test_each_view_rolls_with_its_station():
    """A quarter turn of the plate turns the picture a quarter turn."""
    for quarter in range(4):
        a = quarter * math.pi / 2
        n = (-math.sqrt(0.5) * math.cos(a), -math.sqrt(0.5) * math.sin(a), math.sqrt(0.5))
        across = (-math.sin(a), math.cos(a), 0.0)  # level sideways direction at that camera
        seen = sub(across, scale(n, 2.0 * dot(across, n)))
        assert math.atan2(-seen[0], seen[1]) % math.tau == pytest.approx(a, abs=1e-9)


@pytest.mark.parametrize("count, clear", [(2, False), (3, True), (4, False), (5, False)])
def test_waste_light_misses_the_lenses_only_with_three_stations(count, clear):
    """Drawn out: directions of the waste light against the lenses, on the plan."""
    waste = [math.pi + math.radians(x) for x in (-19.5, 0.0, 19.5)]
    lens = math.atan2(7e-3, D - 3.5e-3)
    gaps = []
    for k in range(1, count):
        at = math.tau * k / count
        gaps += [abs(math.remainder(at - w, math.tau)) - lens for w in waste]
    hand = min(gaps)
    assert (hand > 0) == clear == (t.waste_clearance(count) > 0)
    if count in (3, 5):
        assert t.waste_clearance(count) == pytest.approx(hand, abs=math.radians(0.5))


# --- spinning -------------------------------------------------------------------------------------

@pytest.mark.parametrize("rpm, seconds, degrees", [(1800, 2e-3, 21.6), (3600, 1e-5, 0.216), (60, 1.0, 360.0)])
def test_smear_is_turn_rate_times_flash(rpm, seconds, degrees):
    assert math.degrees(t.sweep(rpm, seconds)) == pytest.approx(degrees)
    assert t.smear(rpm, seconds) == pytest.approx(math.radians(degrees) / t.EYE_PIXEL)


def test_limits_undo_each_other():
    for rpm in t.SPINS:
        flash = t.longest_flash(rpm)
        assert t.smear(rpm, flash) == pytest.approx(t.SHARP)
        assert t.fastest(flash) == pytest.approx(rpm)


def test_short_flash_is_the_long_one_with_less_light():
    assert t.flash_snr(t.STROBE)["snr"] == pytest.approx(pupil_signal(3.0)["snr"])
    readings = [t.flash_snr(s)["snr"] for s in (1e-6, 1e-5, 1e-4, 1e-3, 2e-3)]
    assert readings == sorted(readings)
    assert t.flash_snr(1e-5, 5.0)["electrons"] == pytest.approx(t.flash_snr(5e-5)["electrons"])
    # Too dim to see at any useful spin, even with the lamp at its limit.
    for rpm in (1800, 3600, 7200):
        assert t.flash_snr(t.longest_flash(rpm), t.DRIVE)["snr"] < 0.1


def test_frame_lock_fits_the_dark_gap():
    lock = t.frame_lock(3600)
    assert lock["looks_per_s"] == 60
    assert lock["gap_deg"] + lock["frame_deg"] == pytest.approx(360.0)  # one turn a frame
    assert lock["gap_deg"] == pytest.approx(360 * 60 * t.GAP)
    assert t.frame_lock(7200)["looks_per_s"] == 120


def test_only_the_photodiode_can_spin():
    speeds = {s.name: t.fastest(s.dwell, s.pixel) for s in t.SENSORS}
    assert speeds.pop("Photodiode") > 7200
    assert max(speeds.values()) < 300


def test_colour_wheel_disc_by_turning_it():
    """Turn a two-sector disc in small steps and see when a joint lies on the beam's patch."""
    across, wide = 0.0252, 0.0356
    for hub in (0.020, 0.040):
        count = 7200
        clean = 0
        for k in range(count):
            a = math.pi * k / count  # two joints, opposite each other: half a turn covers everything
            # The joint is the line at angle a - 90 degrees; does it cross the rectangle?
            corners = [(x, y) for x in (hub, hub + across) for y in (-wide / 2, wide / 2)]
            sides = [x * math.cos(a) + y * math.sin(a) for x, y in corners]
            clean += min(sides) > 0 or max(sides) < 0
        got = t.disc_wheel(hub)
        assert got["clean_share"] == pytest.approx(clean / count, abs=0.002)
        assert got["diameter"] == pytest.approx(2 * max(math.hypot(*c) for c in corners))


# --- a laser flash (issue #5) ----------------------------------------------------------------------

def test_module_beam_by_adding_up_small_squares():
    a, b = (math.tan(0.5 * x) for x in strobe.MODULE_FIELD)
    n, total = 200, 0.0
    for i in range(n):
        for j in range(n):
            x, y = a * (2 * (i + 0.5) / n - 1), b * (2 * (j + 0.5) / n - 1)
            total += 4 * a * b / n**2 / (1 + x * x + y * y) ** 1.5
    assert strobe.pyramid(*strobe.MODULE_FIELD) == pytest.approx(total, rel=1e-3)
    # All of the light that lands in the beam, put back together.
    assert strobe.intensity() * total == pytest.approx(4.22 * 0.80 * 0.81, rel=1e-3)


@pytest.mark.parametrize("rpm", [300, 1800, 7200])
def test_a_spinning_mirror_needs_todays_light_in_less_time(rpm):
    got = strobe.spinning(rpm)
    assert got["modules"] * strobe.intensity() * got["flash_us"] * 1e-6 == pytest.approx(2e-3)  # J/sr
    assert t.smear(rpm, 1e-6 * got["flash_us"]) == pytest.approx(0.5)
    assert got["head_moves_m"] == pytest.approx(1.4 * 60 / rpm)
    assert got["looks_per_s"] * got["modules"] ** -1 == pytest.approx(5 / strobe.spinning(300)["modules"])


def test_enough_looks_and_few_enough_modules_never_meet():
    for rpm in range(100, 10000, 100):
        got = strobe.spinning(rpm)
        assert got["looks_per_s"] < 60 or got["modules"] > 500


def test_class1_share_by_hand():
    """A short flash from one broad face: 0.77 uJ times 3.33 for size, doubled for 850 nm, times 0.4 for repeats."""
    strength, seconds = 100.0, 1e-6  # W/sr, s
    into_pupil = strength * seconds * math.pi * 3.5**2 / 100**2
    counted = into_pupil * (math.pi / 4 * 0.5**2) / 2.1**2  # a 0.5 mm disc of the 2.1 mm square
    limit = 7.7e-8 * 1.995 * (5 / 1.5) * 0.4
    got = strobe.class1_share(strength, seconds, 120.0)
    assert got["flash"] == pytest.approx(counted / limit, rel=0.01)
    assert got["pupil_uj"] == pytest.approx(1e6 * into_pupil, rel=1e-3)
    steady = 7e-4 * 1.995 * 14 * (10 * 10 ** (19.5 / 98.5)) ** -0.25
    assert got["average"] == pytest.approx(into_pupil * 120 / steady, rel=0.01)


def test_the_same_light_from_a_point_would_not_be_safe():
    """The broad face is what makes it safe: from 0.1 mm the flash at 300 rpm would be far over."""
    got = strobe.spinning(300)
    everything = strobe.intensity(got["modules"])
    assert strobe.class1_share(everything, 1e-6 * got["flash_us"], 5.0, face=1e-4)["flash"] > 5.0
    assert got["class1_flash"] < 0.1


def test_a_stuck_driver_reaches_the_limit_late():
    strength = strobe.intensity(2)
    late = strobe.stuck_on(strength, 2)

    def share(seconds):
        """One flash alone, so without the factor for repeats."""
        return 0.2 * strobe.class1_share(strength, seconds, 0.0, modules=2)["flash"]

    assert share(0.99 * late) < 1.0 < share(1.01 * late)
    assert late > 1000 * strobe.still_flash()


def test_a_still_mirror_with_two_modules():
    got = strobe.still()
    assert got["flash_us"] * 1e-6 * 120 == pytest.approx(strobe.MODULE_DUTY)
    assert 4.0 < got["snr"] < got["snr_lamp"]
    assert got["pan_deg_s"] / got["pan_lamp_deg_s"] == pytest.approx(got["room_light"])
    assert got["lamp_5a_light"] < 0.1 < got["light"]  # the lamp cannot do the same trick


# --- stepping -------------------------------------------------------------------------------------

@pytest.mark.parametrize("angle", [math.pi / 2, math.pi])
def test_index_time_by_small_steps(angle):
    dt, a, w, now = 1e-6, 0.0, 0.0, 0.0
    push = (t.MOTOR - t.DRAG) / t.carrier_inertia()
    while w >= 0.0:
        w += (push if a < angle / 2 else -push) * dt
        a += w * dt
        now += dt
    assert a == pytest.approx(angle, rel=1e-3)
    assert t.index_time(angle) == pytest.approx(now, rel=1e-3)


def test_a_trip_is_two_moves_a_wait_and_a_look():
    eye, thermal = t.SENSORS[0], t.SENSORS[4]
    assert t.excursion(eye) == pytest.approx(2 * t.switch_time() + t.FRAME)
    assert t.excursion(thermal) - t.excursion(eye) == pytest.approx(4 * t.LEPTON_TAU)
    assert t.drift(t.excursion(eye)) > 0.17  # farther than the dark disc round a head


# --- the stations ---------------------------------------------------------------------------------

def test_side_camera_beats_every_shared_colour_path():
    for wall in (0.5, 0.07):
        rows = t.colour_station(wall)
        side = rows.pop("side")
        assert side["snr"] > max(r["snr"] for r in rows.values())
        assert side["best"] > max(r["best"] for r in rows.values())
        assert side["frames"] <= min(r["frames"] for r in rows.values())
        ranked = sorted(rows, key=lambda k: -rows[k]["best"])
        assert ranked == ["pbs", "both", "npbs_50", "hot_visible"]


def test_frames_to_average_by_adding_noise():
    """Random frames of one pixel, less a stored picture that is one per cent wrong."""
    signal, veil, goal = 200.0, 600.0, 15.0
    n = t.frames_to(goal, signal, veil)
    error = SUBTRACT * veil
    noise = math.sqrt((signal + veil + t.READ_NOISE**2) / n)
    assert signal / math.hypot(noise, error) == pytest.approx(goal)
    rng = random.Random(1)
    sigma = math.sqrt(signal + veil + t.READ_NOISE**2)
    whole = round(n)
    trials = [sum(rng.gauss(signal, sigma) for _ in range(whole)) / whole + rng.gauss(0.0, error)
              for _ in range(4000)]
    mean = sum(trials) / len(trials)
    spread = math.sqrt(sum((x - mean) ** 2 for x in trials) / len(trials))
    assert mean / spread == pytest.approx(goal, rel=0.06)
    assert t.frames_to(goal, signal, signal / goal / SUBTRACT * 1.01) == math.inf


def test_photodiode_sees_a_missing_filter_but_is_too_slow_to_guard():
    got = t.power_station()
    assert got["filter_missing_times"] == pytest.approx(10**0.5, rel=0.01)
    assert got["trap_mw"] == pytest.approx(0.1 * got["beam_mw"], rel=0.02)
    assert got["line_us"] > 20 * got["stalled_limit_us"]
    on_it_uw = 1e3 * got["trap_mw"] * got["diode_share"]
    assert 0.18 * on_it_uw < got["current_ua"] < 0.40 * on_it_uw  # silicon: blue to red, A/W


@pytest.mark.parametrize("index", [2.2, 2.4, 4.0])
def test_window_formula_by_adding_up_bounces(index):
    r = ((index - 1) / (index + 1)) ** 2
    total, inside = 0.0, 1 - r
    for _ in range(200):
        total += inside * (1 - r)
        inside *= r * r
    assert t.slab(index) == pytest.approx(total)


def test_glass_stops_body_heat_whatever_the_mirror_is_made_of():
    paths = t.thermal_paths()
    assert [v for k, v in paths.items() if "glass front" in k] == [0.0, 0.0]
    assert 0.6 < paths["off a gold facet, zinc sulphide front window"] < 0.8
    assert paths["its own hole in the camera collar"] == 1.0
    assert t.MIRRORS["Protected gold"][2] >= 0.98


def test_a_thermal_pixel_follows_its_time_constant():
    warm, dt = 0.0, 1e-6
    for _ in range(int(t.GAP / dt)):
        warm += (1.0 - warm) / t.LEPTON_TAU * dt
    assert t.warmed(t.GAP) == pytest.approx(warm, abs=1e-4)
    assert t.warmed(1e-3 * t.thermal_view()["settled_99_ms"]) == pytest.approx(0.99)


# --- size -----------------------------------------------------------------------------------------

def test_turning_plate_holds_the_whole_view_at_every_station():
    """Trace the corners of the camera's view back to the plate."""
    size, half = t.swept(), t.CAMERA_FIELD[1]
    k = math.tan(half)
    reach = side = 0.0
    for x, y in ((k, k), (k, -k), (-k, k), (-k, -k), (k, 0), (-k, 0)):
        s = D / (1.0 - x)  # the plate is z = D + x
        reach = max(reach, abs(s - size["low"]) * math.sqrt(2.0))
        side = max(side, 2.0 * abs(s * y))
        assert size["low"] - 1e-9 <= s <= size["high"] + 1e-9
    assert size["slope"] == pytest.approx(reach, rel=1e-6)
    assert size["width"] == pytest.approx(side, rel=1e-6)
    ways = t.one_way()
    assert size["slope"] > max(w["slope"] for w in ways.values()) - 1e-9


def test_ring_fits_gen1_and_not_gen2():
    ring = REPORT["ring_mm"]
    assert ring["gen1"] < 140.0
    assert ring["gen2"] > ring["gen2_pitch"]


def test_camera_place_is_station_zero():
    plate = Plate(D)
    assert dist(t.station(plate, 0.0), camera_place(plate)) < 1e-15
    around = [t.station(plate, k * math.pi / 2) for k in range(4)]
    assert {round(p[2], 12) for p in around} == {round(around[0][2], 12)}
    assert norm(cross(unit((*around[0][:2], 0.0)), unit((*around[2][:2], 0.0)))) < 1e-9


def test_command_rebuilds_the_committed_figure(tmp_path, capsys):
    """If this fails, run: python3 -m sim turret --out docs/figures"""
    figures = Path(__file__).resolve().parent.parent / "docs/figures"
    assert main(["turret", "--out", str(tmp_path), "--tables"]) == 0
    assert capsys.readouterr().out.count("|---") > 5
    assert difference(json.loads((tmp_path / "turret.json").read_text()), REPORT) is None
    text = (tmp_path / "eyetap_multisensor_turret.svg").read_text()
    assert ET.fromstring(text).tag.endswith("svg") and "nan" not in text
    assert len(text) == pytest.approx(len((figures / "eyetap_multisensor_turret.svg").read_text()), rel=0.02)
