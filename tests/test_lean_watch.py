"""Falls, nudges and carrying: what a motion sensor in the shaft feels, and what the interlock makes of it."""

import copy
import csv
import math
from pathlib import Path

import pytest

from runtime import lean_watch as watch
from runtime.cli import main
from sim import knocks
from sim.knocks import DEG, MOTIONS, G, Motion, felt

README = (Path(__file__).resolve().parents[1] / "firmware/interlock_mcu/README.md").read_text(encoding="utf-8")
BODY = knocks.Body()


@pytest.fixture(scope="module")
def outcomes():
    return {o.name: o for o in watch.watch()}


# --- what is felt -----------------------------------------------------------------------------------------------
def test_a_staff_at_rest_feels_its_weight_along_its_own_axis():
    assert felt(0.0).force == (0.0, 0.0, 1.0)
    x, _, z = felt(10 * DEG).force
    assert math.degrees(math.atan2(-x, z)) == pytest.approx(10.0)


@pytest.mark.parametrize("at", [knocks.nudged(3 * DEG), knocks.topples(rate=1.0)], ids=["rocks", "topples"])
def test_the_force_is_what_the_sensors_path_through_the_room_asks_for(at):
    d = 0.002

    def place(t: float) -> tuple[float, float]:
        return knocks.AT * math.sin(at(t).lean), knocks.AT * math.cos(at(t).lean)

    for t in (0.1, 0.25, 0.4):
        a, b, c = place(t - d), place(t), place(t + d)
        side, up = ((c[k] - 2 * b[k] + a[k]) / d**2 for k in (0, 1))
        s, k = math.sin(at(t).lean), math.cos(at(t).lean)
        x, _, z = at(t).force
        assert x * G == pytest.approx(side * k - (up + G) * s, abs=0.1)
        assert z * G == pytest.approx(side * s + (up + G) * k, abs=0.1)
        assert at(t).turning[1] == pytest.approx((at(t + d).lean - at(t - d).lean) / (2 * d), abs=0.02)


def test_a_fall_keeps_its_energy():
    m, c = BODY.mass, BODY.cg
    foot, floor = knocks.topples(), knocks.slides()
    for t in (0.3, 0.5, 0.7):
        a, w = foot(t + 0.5).lean, foot(t + 0.5).turning[1]
        assert 0 < a < 80 * DEG
        assert BODY.inertia * w * w / 2 == pytest.approx(BODY.topple * (math.cos(0.5 * DEG) - math.cos(a)), rel=0.02)
        a, w = floor(t).lean, floor(t).turning[1]
        assert 0 < a < 80 * DEG
        assert (BODY.inertia_cg + m * (c * math.sin(a)) ** 2) * w * w / 2 == pytest.approx(
            m * G * c * (math.cos(3 * DEG) - math.cos(a)), rel=0.02)


def test_a_falling_staff_feels_two_thirds_of_its_lean():
    at = knocks.topples()
    f = next(at(k / 1000) for k in range(2500) if at(k / 1000).lean > 5 * DEG)
    share = math.atan2(f.force[0], f.force[2]) / -f.lean
    assert share == pytest.approx(watch.height_share(), abs=0.01)
    assert share == pytest.approx(0.65, abs=0.01)
    assert watch.height_share(2 * watch.height_share.__defaults__[0]) < 0.35  # higher up it would be worse


def test_a_nudged_staff_feels_ten_times_its_lean():
    at = knocks.nudged(1 * DEG)
    most = max(abs(math.atan2(at(k / 1000).force[0], at(k / 1000).force[2])) for k in range(500))
    lean = max(abs(at(k / 1000).lean) for k in range(500))
    assert 8 < most / lean < 12


# --- what the interlock does ------------------------------------------------------------------------------------
def test_there_are_enough_falls_and_enough_bumps():
    assert sum(m.dark for m in MOTIONS) >= 6 and sum(not m.dark for m in MOTIONS) >= 8
    assert len({m.name for m in MOTIONS}) == len(MOTIONS)


def test_every_fall_goes_dark_in_time_and_no_bump_does(outcomes):
    assert [n for n, o in outcomes.items() if not o.right] == []
    assert max(o.lean for o in outcomes.values() if o.wanted) < 16 * DEG


def test_the_firmwares_page_shows_this_table(outcomes):
    for line in watch.report(list(outcomes.values())):
        assert line in README, line


def test_a_nudge_of_four_degrees_is_still_no_fall():
    [o] = watch.watch((Motion("is nudged", False, 2.0, knocks.nudged(4 * DEG)),))
    assert o.right and "may rock by 4° in its dock" in README


def test_a_copied_staff_goes_on_like_the_first_and_leaves_it_alone():
    first = watch.Bench()
    twin, third = copy.deepcopy(first), copy.deepcopy(first)
    twin.board.lean_deg = 40.0
    twin.tick(800)
    assert twin.board.program.fault == "LEAN" and first.board.program.state == "lit"
    for _ in range(100):
        first.tick()
        third.tick()
        assert first.board.sent == third.board.sent
    assert bytes(first.board.program.memory) == bytes(third.board.program.memory)


def test_a_late_light_counts_as_wrong():
    late = watch.Outcome("falls", True, "LEAN", 0.5, watch.LATE + 0.01)
    assert not late.right and "**wrong**" in watch.report([late])[-1]
    assert watch.Outcome("falls", True, "LEAN", 0.5, watch.LATE - 0.01).right
    assert not watch.Outcome("stands", False, "LEAN", 0.5, 0.0).right
    assert not watch.Outcome("falls", True, "", math.inf, 1.5).right


# --- recordings -------------------------------------------------------------------------------------------------
def _write(path, motion: Motion, lean: bool = True, start: float = 100.0):
    with open(path, "w", newline="") as f:
        out = csv.writer(f)
        out.writerow([*watch.COLUMNS, *(["lean"] if lean else [])])
        for k in range(round(200 * motion.seconds)):
            t = k / 200
            one = motion.at(t)
            out.writerow([start + t, *one.force, *map(math.degrees, one.turning), *([math.degrees(one.lean)] * lean)])


def test_a_recording_gives_what_the_motion_gave(tmp_path, outcomes, capsys):
    fall = next(m for m in MOTIONS if m.name == "slides away")
    _write(tmp_path / "slide.csv", fall)
    code = main(["lean-watch", "--falls", "--log", str(tmp_path / "slide.csv")])
    shown = capsys.readouterr()
    mine = watch.watch((watch.recording(tmp_path / "slide.csv", True),))[0]
    assert mine.fault == outcomes["slides away"].fault
    assert mine.after == pytest.approx(outcomes["slides away"].after, abs=0.02)
    assert code == 0 and mine.right and f"{mine.after:.2f} s  LEAN, at a lean of" in shown.out
    assert "SIMULATED" in shown.err


def test_a_recording_without_the_true_lean_says_so(tmp_path):
    _write(tmp_path / "drop.csv", next(m for m in MOTIONS if m.name == "is dropped"), lean=False)
    [o] = watch.watch((watch.recording(tmp_path / "drop.csv", True),))
    assert o.fault == "FALL" and math.isnan(o.lean) and "| – | `FALL` |" in watch.report([o])[-1]


def test_a_long_recording_lists_every_time_the_light_goes(tmp_path):
    """Nudged, leaned over, upright again, nudged, dropped. In between somebody arms again."""
    def at(t: float):
        if 4.0 <= t < 6.0:
            return felt(20 * DEG * math.sin(math.pi * (t - 4.0) / 2) ** 2,
                        10 * DEG * math.pi * math.sin(math.pi * (t - 4.0)))
        if 16.0 <= t < 16.3:
            return felt(0.0, up=-G)
        return knocks.nudged(3 * DEG)(t % 8.0)

    day = Motion("day", False, 18.0, at)
    _write(tmp_path / "day.csv", day)
    played = watch.recording(tmp_path / "day.csv")
    cuts = watch.Bench().replay(played)
    assert [o.fault for o in cuts] == ["LEAN", "FALL"]
    assert 4.5 < cuts[0].after < 5.0 and 16.03 < cuts[1].after < 16.08
    assert "goes 2 times" in watch.log_report(played, cuts)[0]
    assert main(["lean-watch", "--log", str(tmp_path / "day.csv")]) == 1


@pytest.mark.parametrize("text, says", [
    ("", "needs the columns"), ("t,ax\n0,1\n", "needs the columns"),
    ("t,ax,ay,az,gx,gy,gz\n0,0,0,1,0,0,x\n", "could not convert"), ("t,ax,ay,az,gx,gy,gz\n0,0,0\n", "NoneType"),
    ("t,ax,ay,az,gx,gy,gz\n1,0,0,1,0,0,0\n0,0,0,1,0,0,0\n", "backwards")])
def test_a_broken_recording_is_refused(tmp_path, capsys, text, says):
    (tmp_path / "log.csv").write_text(text)
    assert main(["lean-watch", "--log", str(tmp_path / "log.csv")]) == 2
    assert says in capsys.readouterr().err
