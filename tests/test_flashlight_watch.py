"""A staff that is held level: does the interlock know a hand from a fall?"""

import math
from pathlib import Path

import pytest

from hardware.electrical.interlock_logic import AIM_FAULTS, AIM_PARTS
from runtime import firmware, link
from runtime import flashlight_watch as watch
from runtime.board import Board
from runtime.cli import main
from sim import flashlight_grip as grip
from sim import knocks
from sim.balance import Body
from sim.flashlight_grip import HELD, LEVEL, OPEN, PLAYS, Hand, posed
from sim.knocks import DEG, G

ROOT = Path(__file__).resolve().parents[1]
README = (ROOT / "firmware/interlock_mcu/README.md").read_text(encoding="utf-8")
FAULTS, SETTINGS = firmware.faults(), firmware.settings()


@pytest.fixture(scope="module")
def outcomes():
    return {o.play.name: o for o in watch.watch()}


@pytest.fixture(scope="module")
def level():
    return watch.benches(starts=("dock", "level"))["level"]


# --- what is felt ---------------------------------------------------------------------------------------------------

def test_a_staff_turned_about_its_tip_feels_what_the_older_model_says():
    for lean, rate, gain in ((0.3, 1.0, 4.0), (1.4, -2.0, 7.0)):
        old, new = knocks.felt(lean, rate, gain), posed(lean, rate, gain, height=knocks.AT)
        assert new.force == pytest.approx(old.force) and new.turning == pytest.approx(old.turning)


@pytest.mark.parametrize("name", ["is aimed at something else", "slips from the front hand", "sweeps along a wall"])
def test_the_force_is_what_the_sensors_path_through_the_room_asks_for(name):
    """The same motion written as a place in the room, differentiated twice."""
    play = next(p for p in PLAYS if p.name == name)
    reach = 0.35 if "sweeps" in name else 0.0
    d, heading, steps = 0.004, [0.0], 1000
    for k in range(steps):  # how far the person has turned
        heading.append(heading[-1] - play.at((k + 0.5) * 0.001).turning[0] / math.sin(play.at((k + 0.5) * 0.001).lean)
                       * 0.001)

    def place(t: float) -> tuple[float, float, float]:
        lean, psi = play.at(t).lean, heading[round(t * 1000)]
        out = reach + grip.FROM_REAR * math.sin(lean)
        return out * math.cos(psi), out * math.sin(psi), grip.FROM_REAR * math.cos(lean)

    for t in (0.1, 0.3, 0.4):
        a, b, c = place(t - d), place(t), place(t + d)
        x, y, z = ((c[k] - 2 * b[k] + a[k]) / d**2 for k in range(3))
        size = math.hypot(x, y, z + G) / G
        assert math.hypot(*play.at(t).force) == pytest.approx(size, abs=0.03), t


def test_out_of_both_hands_it_feels_nothing():
    assert math.hypot(*grip.drops()(0.2).force) == pytest.approx(0.0, abs=1e-9)
    assert math.hypot(*grip.drops(4.0)(0.2).force) < 1.0  # turning, its end feels a little


def test_a_staff_that_swings_out_of_one_hand_keeps_its_energy():
    body, at = Body(), grip.hangs(grip.REAR_HAND)
    arm = body.cg - grip.REAR_HAND
    about = body.inertia_cg + body.mass * arm * arm
    for t in (0.2, 0.4):
        f = at(t)
        assert about * f.turning[1] ** 2 / 2 == pytest.approx(-body.mass * G * arm * math.cos(f.lean), rel=0.02)


# --- a hand or a fall? ----------------------------------------------------------------------------------------------

def test_every_motion_ends_as_it_should(outcomes):
    assert [n for n, o in outcomes.items() if not o.right] == []
    kinds = [p.wanted for p in PLAYS]
    assert kinds.count("lit") >= 7 and kinds.count("off") >= 12 and "black" in kinds
    assert len({p.name for p in PLAYS}) == len(PLAYS)


def test_a_hand_that_opens_takes_the_light_with_it(outcomes):
    for name in ("falls out of both hands", "is knocked out of the hands", "slips from the front hand"):
        assert outcomes[name].dark <= watch.LATE and outcomes[name].turned < 10 * DEG
    assert outcomes["goes down with its holder"].dark <= 0.2 + watch.LATE


def test_a_stuck_switch_does_not_hide_a_fall(outcomes):
    late = [o for o in outcomes.values() if o.play.broken]
    assert len(late) == 4 and all(o.off < math.inf and o.turned <= watch.FAR for o in late)
    assert outcomes["falls out of both hands, switch stuck"].off < 0.06


def test_a_standing_staff_nobody_holds_has_its_old_limit(outcomes):
    for name in ("topples, and nobody holds it", "leans with its switch taped down"):
        assert outcomes[name].why == "LEAN" and outcomes[name].turned < 16 * DEG


def test_the_firmwares_page_shows_this_table(outcomes):
    for line in watch.report(list(outcomes.values())):
        assert line in README, line


def test_the_light_comes_back_to_a_hand_but_not_for_ever(level, outcomes):
    assert outcomes["is let go and held again"].why == "grip"
    bench = watch.copy.deepcopy(level)
    bench.hands(OPEN)
    bench.tick(SETTINGS["regrip_ms"]["usual"] - 200)
    assert bench.board.program.state == "hold" and bench.board.program.hold == "grip" and not bench.board.light
    bench.tick(400)
    assert bench.board.program.state == "fault" and bench.board.program.fault == "LEAN"


def test_after_a_fault_the_staff_has_to_stand_up_before_it_shines_again(level):
    bench = watch.copy.deepcopy(level)
    b = bench.board
    b.moved = lambda ms: posed(LEVEL, turn=3.0)
    bench.tick(200)
    assert b.program.fault == "SWING"
    b.moved = lambda ms: posed(LEVEL)
    for hand in (HELD, OPEN, HELD):  # let go, held again, and still level
        bench.hands(hand)
        b.key = "run"
        bench.tick(700)
        b.key = "arm"
        bench.tick(1500)
        assert not bench.powered
    b.moved = lambda ms: posed(2 * DEG)
    bench.hands(OPEN)
    b.key = "run"
    bench.tick(6000)
    b.key = "arm"
    bench.tick(4000)
    assert b.program.state == "lit"


# --- mirror, sensors and computer -----------------------------------------------------------------------------------

@pytest.mark.parametrize("name", AIM_FAULTS)
def test_each_thing_that_can_go_wrong_ends_in_its_fault(name, level, outcomes):
    fault = AIM_FAULTS[name]
    got = (outcomes["leans with its switch taped down"].why if "taped" in name else watch.breaks(name, level))
    assert got in fault.named


def test_every_part_that_can_break_is_in_the_table_and_on_the_page():
    twins = {"grip contact A welded", "grip wire B cut"}  # the same as B and A
    assert {f.part for f in AIM_FAULTS.values() if f.part} | twins == set(AIM_PARTS)
    assert set(AIM_PARTS) <= set(Board.SENSOR_FAULTS)
    page = (ROOT / "docs/AXIAL_FLASHLIGHT_MODE.md").read_text(encoding="utf-8")
    for name, fault in AIM_FAULTS.items():
        row = next(line for line in page.splitlines() if line.lower().startswith(f"| {name} |"))
        assert all(f"`{n}`" in row for n in fault.named), row


@pytest.mark.parametrize("part, fault, other", [
    ("grip and rest silent", "AIM_SILENT", None), ("grip and rest message repeated", "AIM_SILENT", None),
    ("", "AIM", Hand((True, True), (False, True)))])
def test_they_are_in_time(part, fault, other, level):
    for wait in (3, 6, 11):
        bench = watch.copy.deepcopy(level)
        bench.tick(wait)
        if part:
            bench.board.break_part(part)
        else:
            bench.hands(other)
        took = next(ms for ms in range(3000) if not bench.powered or bench.tick())
        assert bench.board.program.fault == fault and took <= FAULTS[fault]["limit_ms"]


def test_the_two_contacts_disagree_only_for_a_moment(level):
    bench = watch.copy.deepcopy(level)
    bench.hands(Hand((False, True)))
    took = next(ms for ms in range(3000) if not bench.powered or bench.tick())
    assert bench.board.program.fault == "GRIP" and 100 <= took <= FAULTS["GRIP"]["limit_ms"]


def test_whoever_stands_in_the_light_makes_it_black(level):
    """The eight sensors round the crown see only the person who holds it, so they do not count here."""
    bench = watch.copy.deepcopy(level)
    bench.board.nearest_m = 0.2
    bench.tick(300)
    assert bench.board.program.state == "lit" and bench.board.status.nearest_m == grip.AHEAD
    assert bench.board.status.outs["stowed"] and bench.board.status.outs["gripped"]
    bench.hands(Hand((True, True), ahead_m=0.4))
    bench.tick(120)
    assert bench.board.program.hold == "near" and not bench.board.light and bench.powered


def test_with_the_mirror_in_the_light_the_old_rules_hold():
    """Wall mode of the same staff: the switch gives no leave to lean, and the ring of eight counts."""
    bench = watch.Bench.__new__(watch.Bench)
    bench.straight, bench.board, bench.taped = False, Board(), False
    b = bench.board
    b.hand = lambda ms: Hand((False, False), (False, False))
    b.projector.boot_ms, b.key = 60, "run"
    bench.tick(7000)
    b.key = "arm"
    bench.tick(3000)
    assert b.program.state == "lit"
    b.hand = lambda ms: Hand((True, True), (False, False))
    bench.tick(600)
    assert b.program.state == "lit"
    b.lean_deg = 20.0
    bench.tick(300)
    assert b.program.fault == "LEAN"


def test_board_and_computer_have_to_agree_that_there_is_such_a_mode():
    board = Board()
    board.projector.boot_ms, board.key = 60, "run"
    for straight in (False, True):
        for _ in range(900):
            s = board.status
            if s and board.now % 5 == 0:
                board.to_board += link.heartbeat(board.now, s.challenge, board.now // 16, 0.03, straight=straight)
            board.tick()
        assert board.program.fault == ("HEARTBEAT" if straight else "NONE")


def test_the_usual_staff_knows_nothing_of_all_this():
    assert SETTINGS["aim_mode"] == {**SETTINGS["aim_mode"], "least": 0, "usual": 0, "most": 1}
    port = (ROOT / "firmware/interlock_mcu/port_stm32g431/port.c").read_text()
    assert "#define AIM_MODE 0u" in port and "AIM_MODE ?= 0" in (ROOT / "firmware/interlock_mcu/Makefile").read_text()
    program = firmware.Program(1)
    assert program.host.aim_mode == 0


def test_the_command_prints_the_table(capsys):
    assert main(["flashlight-watch"]) == 0
    out = capsys.readouterr().out
    assert "topples with its switch stuck" in out and "wrong" not in out
