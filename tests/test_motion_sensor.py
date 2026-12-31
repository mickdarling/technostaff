"""The interlock's motion sensor: what the program says to the chip, the self-test, the axes, and the sense of "up"."""

import ctypes as ct
import math
from pathlib import Path

import pytest

from runtime import firmware, link, motion_chip
from runtime import lean_watch as watch
from runtime.board import Board
from runtime.motion_chip import MotionChip, Talk, converse
from sim import knocks
from sim.knocks import DEG, Felt, Motion, felt

STILL = felt(0.0)
README = (Path(__file__).resolve().parents[1] / "firmware/interlock_mcu/README.md").read_text(encoding="utf-8")


class Line:
    """The program's side and the chip, with no interlock behind them."""

    def __init__(self, **chip):
        self.talk, self.chip, self.pins, self.broken = Talk(), MotionChip(**chip), firmware.Inputs(), set()

    def say(self, now: Felt = STILL) -> bool:
        return converse(self.talk, self.chip, now, self.broken, self.pins)

    def ready(self, most: int = 200) -> int | None:
        return next((n for n in range(most) if self.say()), None)


# --- the dialogue -----------------------------------------------------------------------------------------------
def test_the_sensor_is_tested_and_set_within_half_a_second():
    line = Line()
    messages = line.ready()
    assert 0.35 < 0.005 * messages < 0.55
    # 208 readings a second, 4 g, 500 degrees a second, no push, whole numbers: LSM6DSOX data sheet, tables 50 to 62
    assert line.chip.registers == {0x12: 0x44, 0x14: 0x00, 0x10: 0x58, 0x11: 0x54}
    assert line.talk.failures == 0 and all(line.say() for _ in range(50))


def test_the_push_comes_at_the_wide_range_after_time_to_settle():
    line, seen = Line(), []
    for _ in range(100):
        before = dict(line.chip.registers)
        line.say()
        if line.chip.registers != before:
            seen.append((_, line.chip.registers.get(0x11), line.chip.registers.get(0x14)))
    on, off = (next(s for s in seen if s[1:] == (0x5C, push) and s[0] > 10) for push in (0x04, 0x00))
    assert 5 * on[0] >= 100 and 5 * (off[0] - on[0]) >= 100 + 5 * 5  # ST waits 100 ms and takes five readings


@pytest.mark.parametrize("push", [0.0, 100.0, 140.0, 720.0, 1500.0])
def test_a_gyroscope_that_answers_the_push_wrongly_never_reports(push, monkeypatch):
    monkeypatch.setattr(motion_chip, "PUSH", push)
    line = Line()
    assert line.ready(400) is None and line.talk.failures >= 5


@pytest.mark.parametrize("push", [160.0, 690.0])
def test_the_data_sheets_limits_pass(push, monkeypatch):
    monkeypatch.setattr(motion_chip, "PUSH", push)
    assert Line().ready() is not None


def test_a_deaf_gyroscope_trembles_but_never_reports():
    line = Line()
    line.broken = {"gyroscope deaf"}
    assert line.ready(400) is None
    assert len({line.chip.read(STILL, line.broken)[:6] for _ in range(10)}) > 5  # its numbers alone look alive
    line.broken = set()
    assert line.ready() is not None


def test_one_deaf_axis_is_enough(monkeypatch):
    line, read = Line(), MotionChip.read

    def lame(chip, now, broken):
        raw = bytearray(read(chip, now, broken))
        raw[2:4] = b"\x05\x00"
        return bytes(raw)

    monkeypatch.setattr(MotionChip, "read", lame)
    assert line.ready(400) is None and line.talk.failures >= 5


def test_a_sensor_that_loses_its_supply_is_set_and_tested_again():
    line = Line()
    line.ready()
    line.chip.power_cut()
    assert not line.say()  # nothing but zeros is not a reading
    assert line.ready() > 60 and line.chip.registers[0x11] == 0x54


def test_a_bad_line_costs_one_reading_or_starts_over():
    line = Line()
    line.ready()
    line.broken = {"motion sensor silent"}
    assert not line.say()
    line.broken = set()
    assert line.say()
    line = Line()
    line.say()
    line.broken = {"motion sensor silent"}
    assert not line.say() and line.talk.step == 0
    line.broken = set()
    assert line.ready() is not None


# --- axes and units ---------------------------------------------------------------------------------------------
@pytest.mark.parametrize("axis", [0, 1, 2])
def test_each_axis_comes_back_right_way_round(axis):
    """The board stands on end in the shaft. A mirror image would keep every lean and turn every rotation round."""
    line = Line(zero=(0.0, 0.0, 0.0))
    line.ready()
    one = tuple(float(k == axis) for k in range(3))
    for sign in (1.0, -1.0):
        assert line.say(Felt(0.0, tuple(sign * v for v in one), tuple(sign * v for v in one)))
        p = line.pins
        assert (p.ax, p.ay, p.az) == pytest.approx([sign * 4096 * v for v in one], abs=8)
        assert (p.gx, p.gy, p.gz) == pytest.approx([sign * math.degrees(v) / 0.0175 for v in one], abs=5)


def test_the_mounting_is_a_turn_and_not_a_mirror():
    x, y, z = (motion_chip._mounted(v) for v in ((1, 0, 0), (0, 1, 0), (0, 0, 1)))
    across = (x[1] * y[2] - x[2] * y[1], x[2] * y[0] - x[0] * y[2], x[0] * y[1] - x[1] * y[0])
    assert across == z


def test_more_than_the_sensor_can_measure_stays_at_the_end_of_its_scale():
    line = Line()
    line.ready()
    line.say(Felt(0.0, (40.0, 40.0, -40.0), (100.0, 100.0, -100.0)))
    p = line.pins
    assert min(p.ax, p.ay, -p.az) > 16300 and min(p.gx, p.gy, -p.gz) >= 32767  # 4 g, 573 degrees a second


# --- up ---------------------------------------------------------------------------------------------------------
def _times(a, b):
    return [[sum(a[i][k] * b[k][j] for k in range(3)) for j in range(3)] for i in range(3)]


def _about(axis, angle):
    c, s = math.cos(angle), math.sin(angle)
    return [[c, -s, 0], [s, c, 0], [0, 0, 1]] if axis == "z" else [[c, 0, s], [0, 1, 0], [-s, 0, c]]


def circling(lean: float, turn: float, spin: float = 0.0, start: float = 1.0) -> Motion:
    """The head goes round in a circle, ``turn`` rad/s, and the staff turns about itself. All three axes at once."""
    def place(t):
        a = lean * min(1.0, max(0.0, t) / start)
        return _times(_times(_about("z", turn * t), _about("y", a)), _about("z", (spin - turn) * t))

    def at(t):
        d = 1e-4
        r, change = place(t), [[(b - a) / (2 * d) for a, b in zip(*rows)] for rows in zip(place(t - d), place(t + d))]
        w = _times([list(col) for col in zip(*r)], change)  # the turning in the staff's own axes, as a matrix
        return Felt(math.acos(min(1.0, r[2][2])), (r[2][0], r[2][1], r[2][2]), (w[2][1], w[0][2], w[1][0]))

    return Motion("circles", False, 6.0, at)


@pytest.fixture(scope="module")
def lit():
    return watch.Bench()


def _feel(lit, motion, **kw):
    import copy
    bench = copy.deepcopy(lit)
    for name in kw.get("broken", ()):
        bench.board.break_part(name)
    return bench.feel(motion)


@pytest.mark.parametrize("turn, spin", [(3.0, 0.0), (-3.0, 0.0), (2.0, 5.0), (0.5, -6.0), (0.0, 8.0)])
def test_up_is_found_while_all_three_axes_turn(lit, turn, spin):
    inside, outside = (_feel(lit, circling(a * DEG, turn, spin)) for a in (11.0, 13.5))
    assert not inside.fault and outside.fault == "LEAN"
    assert 11.5 * DEG < outside.lean < 13.6 * DEG


@pytest.mark.parametrize("way", range(0, 360, 45))
def test_a_fall_is_seen_whichever_way_it_goes(lit, way):
    c, s = math.cos(way * DEG), math.sin(way * DEG)

    def round_(v):
        return v[0] * c - v[1] * s, v[0] * s + v[1] * c, v[2]

    fall = knocks.topples(rate=1.0)
    seen = _feel(lit, Motion("falls", True, 1.5, lambda t: Felt(fall(t).lean, round_(fall(t).force),
                                                                round_(fall(t).turning))))
    assert seen.fault == "LEAN" and 12 * DEG < seen.lean < 17 * DEG


def _with_zero(zero, wait=12_000):
    board = Board(seed=2)
    board.motion.zero = zero
    board.projector.boot_ms = 60
    board.key = "run"
    board.run(wait)
    return board


def test_a_gyroscope_out_of_tune_is_learned_or_refused():
    good, bad = _with_zero((4.0, -4.0, 4.0)), _with_zero((6.0, 0.0, 0.0), 20_000)
    assert good.program.fault == "HEARTBEAT"  # the next thing it misses: no computer answers here
    assert bad.program.fault == "MOTION" and good.program.state == bad.program.state == "safe"


def test_up_is_right_ten_seconds_after_the_start():
    for zero in ((1.5, 1.5, 0.0), (-1.5, 0.0, 1.5)):
        board, leans = _with_zero(zero, 0), {}
        reader = link.Reader()
        for _ in range(12_000):
            board.tick()
            for kind, payload in reader.feed(board.sent):
                if kind == link.FELT:
                    leans[board.now] = link.read_felt(payload).lean
        assert max(leans.values()) < 2.0 and "wrong by up to 2°" in README
        assert max(a for ms, a in leans.items() if ms > 5_000) < 0.6


def test_a_deaf_gyroscope_is_found_before_anyone_can_arm():
    board = Board()
    board.projector.boot_ms = 60
    board.break_part("gyroscope deaf")
    board.key = "run"
    board.run(1500)
    board.key = "arm"
    for _ in range(3000):
        board.tick()
        assert not board.light and board.program.state == "safe" and board.program.fault == "MOTION"


@pytest.mark.parametrize("broken, faults, within", [
    ("motion sensor silent", {"MOTION"}, 0.12), ("motion sensor frozen", {"MOTION"}, 0.12),
    ("gyroscope frozen", {"MOTION"}, 0.12), ("gyroscope off its zero", {"LEAN", "MOTION"}, 0.7)])
def test_a_sensor_that_breaks_puts_the_light_out(lit, broken, faults, within):
    seen = _feel(lit, Motion("stands", False, 3.0, knocks._sways), broken=[broken])
    assert seen.fault in faults and seen.after < within


def test_a_brown_out_of_the_sensor_puts_the_light_out(lit):
    import copy
    bench = copy.deepcopy(lit)
    bench.board.motion.power_cut()
    bench.tick(110)
    assert bench.board.program.fault == "MOTION" and not bench.board.program.out.solid


def test_the_second_way_still_works_if_the_gyroscope_goes_deaf_later(lit):
    """The one case the self-test cannot see until the next start. Late, but the light goes."""
    seen = [_feel(lit, m, broken=["gyroscope deaf"]) for m in knocks.MOTIONS if m.dark and m.name != "is dropped"]
    leans = [round(math.degrees(o.lean)) for o in seen if o.name != "is leaned over slowly"]
    assert all(o.fault == "LEAN" for o in seen[:4]) and len(leans) == 4
    assert f"at a true lean of {min(leans)}° to {max(leans)}°" in README


def test_the_structures_agree():
    lib, talk, order = firmware.library(), Talk(), (ct.c_uint8 * 2)()
    assert lib.motion_ask(ct.byref(talk), order) == 1 and tuple(order) == (0x12, 0x44)
    assert ct.sizeof(Talk) == 4 * 9
