"""runtime/calibration_pipeline.py: start-up test, scan, solution, room and stored profile."""
import json
import math
from dataclasses import replace

import pytest

from runtime import hal
from runtime.calibration_pipeline import (
    FEWEST,
    GOOD_MRAD,
    MAX_AGE_DAYS,
    QUICK,
    CalibrationError,
    calibrate_staff,
    load,
    seal,
    self_test,
)
from runtime.projection_engine import RoomMap
from runtime.system import Runtime

NOW = 1_800_000_000.0


@pytest.fixture(scope="module")
def done(tmp_path_factory):
    """One quick calibration of a badly built staff, shared by the tests below."""
    s = hal.mock_staff(seed=5, spread=0.8)
    r = Runtime(s.devices, room=RoomMap.box(s.base_xy, s.scene.shell.size), cols=16, rows=9)
    s.board.key = "run"
    r.run_for(0.6)
    s.board.key = "arm"
    path = tmp_path_factory.mktemp("store") / "profile.json"
    report = calibrate_staff(r, poses=QUICK, path=path, wall_clock=NOW, seconds=0.02)
    return s, r, report, path


def test_solution_is_better_than_the_drawing(done):
    _, _, report, _ = done
    s = report.solution
    assert s.after_mrad < GOOD_MRAD < s.before_mrad
    assert s.matches > FEWEST


def test_solution_is_the_truth_and_not_just_a_fit(done):
    """Where the corrected model says the beam lands is where the staff as built really sends it."""
    s, r, report, _ = done
    for az in (0.3, 1.5, -2.0):
        s.az, s.el = az, 0.0
        real, model = s.truth.at(s.true_pose()), report.solution.staff.at(s.true_pose())
        for px in ((200, 200), (640, 360), (1100, 600)):
            (o, d), (mo, md) = real.virtual_ray(*px), model.virtual_ray(*px)
            at, mat = r.engine.room.hit(o, d), r.engine.room.hit(mo, md)
            if at and mat and at[0] == mat[0]:
                assert math.dist(at[1], mat[1]) < 0.02


def test_walls_of_the_scan_are_the_walls_of_the_room(done):
    s, _, report, _ = done
    room = RoomMap.box(s.base_xy, s.scene.shell.size)
    walls = {}
    for found in report.profile.room.surfaces:
        n = found.wall.normal
        best = min(room.surfaces, key=lambda w: math.dist(w.wall.normal, n))
        walls[best.name] = abs(sum(a * (b - c) for a, b, c in zip(best.wall.normal, found.corner, best.corner)))
    assert len(walls) == 4 and max(walls.values()) < 0.03


def test_profile_is_used_and_can_be_read_again(done):
    _, r, report, path = done
    assert r.profile == report.profile and r.engine.staff.params == report.solution.staff.params
    again = load(path, r.staff_id, NOW + 86400, simulated=True)
    assert again.params == report.profile.params and again.room == report.profile.room
    assert not list(path.parent.glob("*.new"))


def spoil(path, tmp_path, **change):
    d = json.loads(path.read_text()) | change
    d["seal"] = seal(d)
    p = tmp_path / "p.json"
    p.write_text(json.dumps(d))
    return p


def test_a_doubtful_profile_is_refused(done, tmp_path):
    _, r, _, path = done
    me = r.staff_id

    def says(text, p=path, who=me, now=NOW, simulated=True):
        with pytest.raises(CalibrationError, match=text):
            load(p, who, now, simulated=simulated)

    says("no profile yet", tmp_path / "none.json")
    says("belongs to staff", who="gen1-002")
    says("made by the simulation", simulated=False)
    says("days old", now=NOW + (MAX_AGE_DAYS + 1) * 86400)
    says("days old", now=NOW - 86400)  # a clock that was set back
    says("version 0", spoil(path, tmp_path, version=0))
    says("not good enough", spoil(path, tmp_path, miss_mrad=9.0))
    says("cannot be read", spoil(path, tmp_path, params={"nonsense": 1}))
    params = json.loads(path.read_text())["params"]
    says("build tolerance", spoil(path, tmp_path, params=params | {"axis_skew": 0.1}))
    says("does not measure", spoil(path, tmp_path, params=params | {"mirror_height": params["mirror_height"] + 0.1}))
    damaged = tmp_path / "damaged.json"
    damaged.write_text(path.read_text().replace('"matches": ', '"matches": 1'))
    says("check sum", damaged)
    half = tmp_path / "half.json"
    half.write_text(path.read_text()[:300])
    says("cannot be read", half)


def test_failed_save_leaves_the_old_profile(done, monkeypatch, tmp_path):
    _, _, report, _ = done
    p = tmp_path / "profile.json"
    report.profile.save(p)
    before = p.read_bytes()
    monkeypatch.setattr("os.replace", lambda a, b: (_ for _ in ()).throw(OSError("power cut")))
    with pytest.raises(OSError):
        replace(report.profile, notes="new").save(p)
    assert p.read_bytes() == before and len(list(tmp_path.iterdir())) == 1


# --- when it cannot work ------------------------------------------------------------------------------------

def fresh(**kw):
    s = hal.mock_staff(**kw)
    r = Runtime(s.devices, room=RoomMap.box(s.base_xy, s.scene.shell.size), cols=16, rows=9)
    s.board.key = "run"
    return s, r


def failed(checks):
    return [c.name for c in checks if c.needed and not c.ok]


def test_self_test_passes_on_a_sound_staff():
    _, r = fresh()
    checks = self_test(r)
    assert failed(checks) == []
    assert {"interlock board", "battery", "camera ring", "pan and tilt"} <= {c.name for c in checks}


@pytest.mark.parametrize("fault, name", [
    (lambda s: setattr(s, "stuck_axis", True), "pan and tilt"),
    (lambda s: setattr(s, "blind", True), "camera ring"),
    (lambda s: s.set_charge(0.0), "battery"),
    (lambda s: setattr(s.board, "key", "off"), "interlock board"),
    (lambda s: setattr(s, "room_c", 70.0) or s.temperatures.update(spine=70.0), "temperature, spine"),
])
def test_self_test_names_what_is_broken(fault, name):
    s, r = fresh()
    fault(s)
    assert name in failed(self_test(r))


def test_no_scan_without_light():
    s, r = fresh()
    with pytest.raises(CalibrationError, match="did not come on: the key is not on arm"):
        calibrate_staff(r, poses=QUICK[:2], patience=1.0)


def test_scan_stops_when_the_stop_button_is_pressed():
    s, r = fresh()
    r.run_for(0.6)
    s.board.key = "arm"

    def watch(text):
        if text.startswith("direction 2"):
            s.board.stop_pressed = True

    with pytest.raises(CalibrationError, match="stopped at direction 3"):
        calibrate_staff(r, poses=QUICK, seconds=0.05, progress=watch)
    assert r.profile is None


def test_too_few_matches_is_no_calibration():
    s, r = fresh(stride=200)
    r.run_for(0.6)
    s.board.key = "arm"
    with pytest.raises(CalibrationError, match="matches"):
        calibrate_staff(r, poses=QUICK[:2], seconds=0.02)
