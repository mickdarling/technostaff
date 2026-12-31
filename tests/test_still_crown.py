"""The staff's own program with the open crown: it knows the fins, looks past them, and calibrates as before."""

import json
import math
from pathlib import Path

import pytest

from runtime import hal
from runtime.calibration_pipeline import GOOD_MRAD, QUICK, CalibrationError, calibrate_staff, load
from runtime.cli import main
from runtime.mock import standing, walking
from runtime.projection_engine import RoomMap
from runtime.system import Runtime
from sim import open_crown as oc
from sim.staff import Plate, Staff, StaffParams, aim

STILL = Staff(oc.GEN1.params)
NOW = 1_800_000_000.0


def started(cols: int = 16, rows: int = 9, **options) -> tuple:
    s = hal.mock_staff(design=oc.GEN1.params, **options)
    r = Runtime(s.devices, room=RoomMap.box(s.base_xy, s.scene.shell.size), cols=cols, rows=rows, nominal=s.nominal)
    s.board.key = "run"
    r.run_for(1.0)
    s.board.key = "arm"
    assert r.run_until(lambda: r.lit, 5.0), r.why_dark()
    return s, r


# --- the fins in the model ------------------------------------------------------------------------------------------

def test_a_plate_stops_what_runs_into_it():
    fin = Plate("fin", math.radians(90.0), 0.060, 0.075, 0.002)
    assert fin.hit((0.0, 0.0, 1.0), (0.0, 1.0, 0.0), 5.0)
    assert fin.hit((0.0009, 0.0, 1.0), (0.0, 1.0, 0.0), 5.0) and not fin.hit((0.0011, 0.0, 1.0), (0.0, 1.0, 0.0), 5.0)
    assert not fin.hit((0.0, 0.0, 1.0), (0.0, -1.0, 0.0), 5.0)  # behind the light
    assert not fin.hit((0.0, 0.0, 1.0), (0.0, 1.0, 0.0), 0.05)  # out of reach
    assert fin.hit((0.1, 0.065, 1.0), (-1.0, 0.0, 0.0), 5.0) and not fin.hit((0.1, 0.080, 1.0), (-1.0, 0.0, 0.0), 5.0)


@pytest.mark.parametrize("pan", [0.0, 30.0, 45.0, 61.0, 90.0])
def test_program_and_study_lose_the_same_light(pan):
    """The program's fins have square edges and the study's round ones, so a fin is a hair wider here."""
    ours, study = STILL.at(aim(math.radians(pan), 0.0)), oc.GEN1.staff().at(aim(math.radians(pan), 0.0))
    spots = [(8.0 * i + 4.0, 8.0 * j + 4.0) for i in range(160) for j in range(90)]
    a = [ours.trace(*s) is None for s in spots]
    b = [oc.obstacle(oc.GEN1, study, *s) is not None for s in spots]
    assert not any(y and not x for x, y in zip(a, b))
    assert (sum(a) - sum(b)) / len(spots) < 0.006


def test_the_staff_with_a_turning_head_has_no_fins():
    assert StaffParams().fins == 0 and StaffParams().mirror_corner == 0.0
    assert [o.name for o in Staff().occluders()] == ["neck", "ring"]
    assert [o.name for o in STILL.occluders()][2:] == ["fin 1", "fin 2", "fin 3", "fin 4"]


# --- where it aims -------------------------------------------------------------------------------------------------

def test_it_turns_aside_only_near_a_fin():
    turns = {deg: oc.step_aside(oc.GEN1, deg) for deg in range(0, 360, 5)}
    assert all(turns[wall] == 0.0 for wall in (0, 90, 180, 270))
    assert max(map(abs, turns.values())) < 20.0
    for deg, turn in turns.items():  # the crown is the same after half a turn, and so is the picture's frame
        if min(abs(deg - 45), abs(deg - 225)) > 15:  # but only one fin has the mirror's stop behind it
            assert abs(turn) == abs(oc.step_aside(oc.GEN1, (deg + 180) % 360))


@pytest.mark.parametrize("distance", [1000.0, 3000.0, 6000.0])
def test_every_direction_gets_clean_picture_round_the_spot(distance):
    for deg in range(0, 360, 7):
        turn = oc.step_aside(oc.GEN1, deg, distance)
        optics = STILL.at(aim(math.radians(deg + turn), 0.0))
        near = 2.8 if abs(deg - 225) < 10 else 4.0  # the stop is behind this fin
        for beside in (-near, -2.0, 0.0, 2.0, near):
            a = math.radians(deg + beside)
            u, v, _ = optics.project((1e-3 * distance * math.cos(a), 1e-3 * distance * math.sin(a), 1.65))
            assert 0.0 <= u <= 1280.0 and 0.0 <= v <= 720.0 and optics.trace(u, v) is not None, (deg, beside)


def test_the_mirror_turns_most_of_a_circle_and_comes_back():
    low, high = oc.GEN1.swing
    assert (low, high) == (-128.0, 218.0) and 0.5 * (low + high) == oc.GEN1.first  # the wires hang straight there
    for deg in range(-720, 720, 3):
        at = math.degrees(oc.GEN1.reach(math.radians(deg)))
        assert low - 1e-9 <= at <= high + 1e-9
        off = abs(math.remainder(at - deg, 360.0))
        assert off < 1e-6 or (off <= oc.GEN1.stop_half and at == pytest.approx(low if at < 0 else high))


def test_the_long_way_round():
    """From one side of the stop to the other the mirror goes back through the front, and arrives."""
    s = hal.mock_staff(design=oc.GEN1.params)
    g = s.devices.gimbal
    g.move(math.radians(210.0), 0.0)
    s.advance(4.0)
    assert g.read().settled and math.degrees(s.az) == pytest.approx(210.0, abs=0.1)
    g.move(math.radians(235.0), 0.0)
    seen = []
    while not seen or not g.read().settled:
        s.advance(0.05)
        seen.append(math.degrees(s.az))
    assert min(abs(a - 45.0) for a in seen) < 6.0 and seen[-1] == pytest.approx(-125.0, abs=0.1)
    assert 2.9 < 0.05 * len(seen) < 3.5
    g.move(math.radians(225.0), 0.0)  # behind the fin: it stops short, and says that it is there
    s.advance(0.5)
    assert g.read().settled and math.degrees(s.az) == pytest.approx(-128.0, abs=0.1)


def test_a_spot_behind_a_fin_is_lit():
    s, r = started(people=[standing("reader", -1.2, -1.0, looks_at=(-0.6, 2.8, 1.4))])
    for deg in (-45, 0, 45, 90, 135):  # the reader stands at 220 degrees
        a = math.radians(deg)
        r.look_at((2.0 * math.cos(a), 2.0 * math.sin(a), 1.65))
        r.run_for(1.2)
        spot, lands = r.engine.room.hit((0.0, 0.0, 1.65), (math.cos(a), math.sin(a), 0.0))[1], r.engine.lands()
        gap, near = min((math.dist(at[1], spot), i) for i, at in enumerate(lands) if at)
        assert gap < 0.15 and r.engine.last.light[near] > 0.0, (deg, gap, r.engine.last.reason)
    assert s.closest > 0.0


def test_pixels_behind_a_fin_are_switched_off():
    _, r = started(cols=64, rows=36)
    r.devices.gimbal.move(math.radians(45.0), 0.0)  # straight at a fin: ``look_at`` would never do this
    r.run_for(1.2)
    picture, rays = r.engine.last, r.engine._rays[2]
    behind = [i for i, ray in enumerate(rays) if ray is None]
    assert 0.02 < len(behind) / len(rays) < 0.12
    assert not picture.black and all(picture.light[i] == 0.0 for i in behind)


def test_faces_stay_dark():
    s, r = started(people=[walking("walker", (1.4, 1.2), (-1.8, 1.5)), standing("reader", -1.2, -1.0)])
    for deg in (40.0, 120.0, 220.0):
        r.look_at((2.0 * math.cos(math.radians(deg)), 2.0 * math.sin(math.radians(deg)), 1.6))
        r.run_for(1.5)
    assert s.checked_rays > 5000 and s.closest > 0.0


# --- calibration --------------------------------------------------------------------------------------------------

@pytest.fixture(scope="module")
def solved(tmp_path_factory):
    s, r = started(seed=5, spread=0.8)
    path = tmp_path_factory.mktemp("store") / "profile.json"
    return s, calibrate_staff(r, poses=QUICK, path=path, wall_clock=NOW, seconds=0.02), path


def test_calibration_finds_the_staff_as_built(solved):
    s, report, _ = solved
    assert report.solution.after_mrad < GOOD_MRAD < report.solution.before_mrad
    for az in (0.3, 1.5, -2.0):
        real, model = s.truth.at(aim(az, 0.0)), report.solution.staff.at(aim(az, 0.0))
        for px in ((200, 200), (640, 360), (1100, 600)):
            (o, d), (mo, md) = real.virtual_ray(*px), model.virtual_ray(*px)
            assert math.dist(o, mo) < 0.004 and math.dist(d, md) < 0.004


def test_a_profile_fits_only_its_own_crown(solved):
    *_, path = solved
    kept = load(path, "gen1-001", NOW, oc.GEN1.params, simulated=True).params
    assert kept.fins == 4 and not kept.co_rotating and kept.mirror_corner == pytest.approx(0.014)
    with pytest.raises(CalibrationError, match="does not measure"):
        load(path, "gen1-001", NOW, simulated=True)


# --- the commands --------------------------------------------------------------------------------------------------

def test_command_line_runs_it(capsys, tmp_path):
    assert main(["--crown", "still", "--store", str(tmp_path), "run-mock", "--seconds", "0.5", "--json"]) == 0
    assert json.loads(capsys.readouterr().out)["picture"]["number"] > 10


def test_console_runs_it():
    from mindscope.server import simulated_console

    console = simulated_console(design=oc.GEN1.params)
    assert console.run.engine.staff.params.fins == 4 and console.run.nominal.params == oc.GEN1.params


def test_page_says_that_the_program_knows_it():
    root = Path(__file__).resolve().parent.parent
    assert "--crown still" in (root / "docs/OPEN_CROWN.md").read_text()
    assert "--crown still" in (root / "runtime/README.md").read_text()

