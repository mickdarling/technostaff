"""The program of the two motor drivers: the same C that goes into the boards, on motors made of sums.

Nobody has measured the real motors yet. So the program is tried on motors that are far off the figures it takes for
them, and with every fault that the wiring allows.
"""
import json
import math
import random
import shutil
import struct
import subprocess
from pathlib import Path

import pytest

from runtime import drives, hal, link
from runtime.mock import standing
from runtime.projection_engine import RoomMap
from runtime.system import Runtime
from sim import open_crown as oc
from tests.strict_c import STRICT

ROOT = Path(__file__).resolve().parents[1]
SOURCE = ROOT / "firmware" / "motor_drive"
README = (SOURCE / "README.md").read_text(encoding="utf-8")
SET = {name: value for name, (value, _) in drives.settings().items()}
DEG = math.pi / 180.0


class Bench:
    """One driver on a table, with a computer that sends an order every 10 ms."""

    def __init__(self, name: str, at: float = 0.1, seed: int = 1, **changed: float):
        self.d = drives.SimulatedDrive(name, at, seed, changed)
        self.reader, self.last, self.log = link.Reader(), None, []
        self.goal, self.on, self.clear, self.quiet, self.number = 0.0, True, False, False, 0
        self.fastest = self.widest = 0.0

    def run(self, seconds: float, until=None) -> float:
        start = self.d.now
        while self.d.now - start < seconds - 1e-9:
            if not self.quiet:
                self.number += 1
                self.d.write(drives.aim_frame(self.number, self.goal, self.d.middle, self.on, self.clear))
            self.d.run(0.01)
            for kind, payload in self.reader.feed(self.d.read()):
                assert kind == drives.TURNED
                self.last = drives.read_report(payload)
                if not self.log or self.log[-1][1:] != (self.last.state, self.last.fault):
                    self.log.append((self.d.now, self.last.state, self.last.fault))
            self.fastest = max(self.fastest, abs(self.d.host.rate))
            self.widest = max(self.widest, abs(self.d.shaft))
            if until and until():
                break
        return self.d.now - start

    def ready(self) -> "Bench":
        self.run(12.0, lambda: self.settled)
        assert self.settled, self.log
        return self

    @property
    def settled(self) -> bool:
        return bool(self.last and self.last.flags["settled"] and abs(self.last.angle - self.goal) < 1e-3)

    def go(self, goal: float, most: float = 6.0) -> float:
        self.goal = goal
        self.run(0.03)
        return 0.03 + self.run(most, lambda: self.settled)

    def fault(self, seconds: float = 2.0) -> str:
        self.run(seconds, lambda: self.last and self.last.state == "FAULT")
        return self.last.fault


# --- it goes where it is told -----------------------------------------------------------------------------------------

MOTORS = {
    "as taken": {}, "smooth": dict(drag=0.0005, sticky=0.0005, cogging=0.0005), "rough": dict(drag=0.008, sticky=0.006),
    "strong detent": dict(cogging=0.004), "twice the resistance": dict(ohm=5.6), "weak magnets": dict(kt=0.045),
    "weak battery": dict(supply_mv=12000), "hot": dict(ohm=3.7, kt=0.053), "wires swapped": dict(phase_order=-1),
    "strong magnets": dict(kt=0.116),
}


@pytest.mark.parametrize("motor", MOTORS)
@pytest.mark.parametrize("name", drives.AXES)
def test_every_motor_settles_on_its_mark(name, motor):
    """Four times each, because the noise of the sensor alone makes a difference. So does the maker of the processor:
    the last digit of a sum decides where a motor with strong detents comes to rest."""
    for seed in range(1, 5):
        b = Bench(name, seed=seed, **MOTORS[motor]).ready()
        slowest, errors = 0.0, []
        for goal in (0.1, 0.12, -0.2, -0.22):
            way = abs(goal - b.goal) / drives.axis(name)["speed"]
            slowest = max(slowest, b.go(goal) - way)
            assert b.settled, (seed, goal, b.last)
            for _ in range(50):
                b.run(0.01)
                errors.append(b.d.shaft - goal)
        assert slowest < 2.2, seed  # s for starting, stopping and settling. Most take 0.4
        rms = 1e3 * math.sqrt(sum(e * e for e in errors) / len(errors))
        # mrad, as the mirror really stands, not as the sensor says
        assert rms < {"pan": 0.8, "tilt": 0.35}[name] and max(map(abs, errors)) < 2e-3, (seed, rms)
        assert b.last.fault == "NONE" and b.last.bad == 0


@pytest.mark.parametrize("name, change", [("pan", dict(inertia=1.5 * 2.35e-4)), ("pan", dict(deck_stiff=30.0)),
                                          ("tilt", dict(inertia=1.6e-4)), ("tilt", dict(unbalance=0.005, lean=0.5)),
                                          ("pan", dict(lean=30 * DEG))])
def test_a_heavier_mirror_a_softer_deck_and_a_leaning_staff(name, change):
    b = Bench(name, **change).ready()
    assert b.go(0.3) < 0.9
    b.run(0.5)
    assert abs(b.d.shaft - 0.3) < 1e-3


def test_long_ways_are_quick_but_not_too_quick():
    """The interlock's software goes dark above 120 degrees a second of beam. Tilt counts twice."""
    a, b = (drives.axis(n)["speed"] for n in drives.AXES)
    assert math.hypot(a, 2 * b) < 106 * DEG
    for name, far, beam in (("pan", 2.9, 1.0), ("tilt", 0.45, 2.0)):
        b = Bench(name).ready()
        b.go(-far)
        b.fastest = b.widest = 0.0
        took = b.go(far)
        assert beam * b.fastest < {"pan": 101, "tilt": 59}[name] * DEG and b.widest < far + 2e-3
        assert took < 2 * far / drives.axis(name)["speed"] + 0.45


def test_from_wherever_it_stands_when_the_power_comes():
    """Against either stop too, and however the magnets stand."""
    for seed, at in enumerate((-174.5, -90.0, 0.0, 120.0, 174.5)):
        b = Bench("pan", at * DEG, seed + 1, sensor_offset=1.3 * seed, magnet_offset=1.1 * seed)
        b.goal = 0.4
        b.ready()
        assert b.d.shaft == pytest.approx(0.4, abs=1e-3)
    for seed, at in enumerate((-27.7, -10.0, 4.9, 5.1, 27.7)):  # the zero pulse is at 5 degrees
        b = Bench("tilt", at * DEG, seed + 1, magnet_offset=1.3 * seed).ready()
        assert b.d.shaft == pytest.approx(0.0, abs=1e-3), at


def test_the_first_quarter_period_is_all_that_it_moves_unasked():
    """Finding the magnets turns the shaft by half an electrical period at most, and nothing hits a stop hard."""
    for magnets in (0.0, 1.5, 3.0, 4.5):
        b = Bench("pan", 0.0, magnet_offset=magnets)
        b.run(3.0, lambda: b.last and b.last.state == "RUN")
        assert b.last.state == "RUN" and b.widest < 26 * DEG


def test_zero_is_met_from_the_same_side_every_time():
    places = []
    for seed, at in enumerate((-20.0, 0.0, 20.0, 27.0)):
        b = Bench("tilt", at * DEG, seed + 1).ready()
        b.run(0.5)
        places.append(b.d.shaft)
    assert max(places) - min(places) < 1e-3


# --- it gives way -----------------------------------------------------------------------------------------------------

def test_a_hand_is_stronger_and_it_lets_go():
    b = Bench("pan").ready()
    b.d.host.finger = 0.2
    b.goal = 1.0
    took = b.run(1.0, lambda: b.last.state == "FAULT")
    assert b.last.fault == "BLOCKED" and took < 0.6
    b.run(0.2)
    assert b.d.host.out.on == 0 and abs(b.d.host.iq) < 1e-6
    b.d.host.finger = 0.0
    b.run(0.5)
    assert b.last.state == "FAULT"  # it does not try again by itself
    b.on, b.clear = False, True
    b.run(0.05)
    b.on, b.clear = True, False
    assert b.go(1.0) < 2.0 and b.last.state == "RUN"


def test_it_cannot_hurt_a_finger():
    """The most that the edge of the mirror can press with, and the page says so."""
    strongest = max(1e-3 * SET["MOST_MV"] / m["ohm"] * m["kt"] for m in (drives.PAN, drives.TILT))
    newton = strongest / 0.040  # half the mirror's length away from the axis
    assert newton < 2.0 and f"{newton:.1f} N" in README


def test_it_does_not_chase_a_hand_that_turns_it_when_it_is_off():
    b = Bench("pan").ready()
    b.on = False
    b.run(0.1)
    assert b.last.state == "OFF" and b.d.host.out.on == 0
    b.d.host.shove = 0.03
    b.run(0.3)
    b.d.host.shove = -0.03
    b.run(0.3)
    b.d.host.shove = 0.0
    b.run(0.5)
    assert abs(b.last.angle - b.d.shaft) < 1.5e-3 and b.last.flags["known"]  # it has kept count
    b.on = True
    assert b.go(0.5) < 5.0 and b.log[-1][1] == "RUN"
    assert [s for _, s, _ in b.log].count("ALIGN") == 1  # the magnets have not moved


def test_quiet_line_means_stop_then_let_go():
    b = Bench("pan").ready()
    b.goal = 2.9
    b.run(0.8)
    assert b.d.host.rate > 1.5  # in full swing
    b.d.cut, b.quiet = True, True
    before = b.d.shaft
    b.d.run(0.75)
    at = b.d.shaft
    assert at - before < 1.0 and abs(b.d.host.rate) < 0.02
    b.d.run(3.0)
    assert abs(b.d.shaft - at) < 2e-3 and b.d.host.out.on
    b.d.run(1e-3 * SET["LET_GO_MS"])
    assert not b.d.host.out.on
    b.d.cut, b.quiet = False, False
    b.run(3.0, lambda: b.settled)
    assert b.settled  # it goes on as soon as somebody speaks to it


# --- what can break -------------------------------------------------------------------------------------------------

def _stuck_low(b): b.d.host.word_and = 0
def _stuck_high(b): b.d.host.word_or = 0xFFFF
def _nonsense(b): b.d.host.glitch = 9000
def _lost_counts(b): b.d.host.counts_lost = 500
def _broken_wire(b): b.d.host.open_phase = 1
def _short(b): b.d.host.shorted = 1
def _hot(b): b.d.host.board_dc = 900
def _empty(b): b.d.host.supply_mv = 9500
def _charger(b): b.d.host.supply_mv = 19000


@pytest.mark.parametrize("name, what, fault", [
    ("pan", _stuck_low, "SENSOR"), ("pan", _stuck_high, "SENSOR"), ("pan", _nonsense, "SENSOR"),
    ("tilt", _lost_counts, "SENSOR"), ("tilt", _stuck_high, "BLOCKED"),  # a counter that stands still
    ("pan", _broken_wire, "BLOCKED"), ("tilt", _broken_wire, "BLOCKED"), ("pan", _short, "CURRENT"),
    ("tilt", _short, "CURRENT"), ("pan", _hot, "HOT"), ("tilt", _empty, "SUPPLY"), ("pan", _charger, "SUPPLY")])
def test_faults_on_the_way(name, what, fault):
    b = Bench(name).ready()
    b.goal = 2.0 if name == "pan" else 0.4
    b.run(0.25)
    if what is _stuck_high and name == "tilt":
        b.d.host.word_and = 0xFFFE  # freezes the counter where it is
    else:
        what(b)
    assert b.fault(1.0) == fault, b.log
    assert not b.last.flags["settled"]
    b.run(0.1)
    if drives.faults()[fault]["brakes"]:
        assert b.d.host.out.on and list(b.d.host.out.duty) == [0, 0, 0]
    else:
        assert not b.d.host.out.on
    b.run(1.5)
    assert not b.d.host.out.on and abs(b.d.host.rate) < 0.05


@pytest.mark.parametrize("name, change, trouble, fault", [
    ("pan", {}, _stuck_low, "SENSOR"), ("pan", {}, _stuck_high, "SENSOR"), ("pan", {}, _broken_wire, "WINDING"),
    ("tilt", {}, _broken_wire, "WINDING"), ("pan", dict(drag=0.12), None, "ALIGNMENT"),  # rubber seals
    ("tilt", dict(steps=4), None, "ALIGNMENT"),  # as the MT6835 leaves the factory: one pulse a turn
    ("tilt", dict(zero_at=80 * DEG), None, "ZERO"),  # its zero lies outside the mirror's travel
    ("pan", dict(ohm=1.0), None, "WINDING"), ("pan", dict(ohm=0.5), None, "CURRENT"),
    ("pan", dict(supply_mv=5000), None, "SUPPLY")])
def test_faults_at_the_start(name, change, trouble, fault):
    b = Bench(name, **change)
    if trouble:
        trouble(b)
    assert b.fault(14.0) == fault, b.log
    assert b.widest < 30 * DEG and not b.last.flags["settled"]


def test_the_flag_that_cannot_be_cleared_is_only_a_warning():
    b = Bench("pan").ready()
    assert not b.last.flags["warned"]
    b.d.host.flag = 1
    b.run(0.05)
    assert b.go(1.0) < 1.5 and b.last.flags["warned"] and b.last.fault == "NONE"


def test_one_bad_reading_in_a_hundred_does_no_harm():
    b = Bench("pan").ready()
    b.d.host.glitch = 100
    worst = 0.0
    for goal in (0.5, -0.5):
        assert b.go(goal) < 1.5
        for _ in range(30):
            b.run(0.01)
            worst = max(worst, abs(b.d.shaft - goal))
    assert worst < 1e-3 and 50 < b.last.bad < 1000 and b.last.fault == "NONE"


def test_a_motor_that_is_nothing_like_the_one_expected_shakes_and_stops():
    b = Bench("pan", kt=0.15)
    b.goal = 0.3
    assert b.fault(8.0) == "SHAKES", b.log
    b = Bench("pan", inertia=2.0e-5, kt=0.15, drag=0.001, sticky=0.0005)  # and this one soon gets fast
    assert b.fault(8.0) == "RUNAWAY" and b.widest < 0.5, b.log


def test_the_noise_of_the_sensor_is_not_shaking():
    """A winding with twice the resistance needs twice the volts, for the noise as well. The mirror stood still, and yet
    one start in a hundred ended in ``SHAKES``, this one for example, while the limit was one of volts."""
    for seed in (7, 8, 9):
        b = Bench("pan", seed=seed, ohm=5.6).ready()
        b.run(3.0)
        assert b.last.fault == "NONE" and b.settled, (seed, b.log)


@pytest.mark.parametrize("ohm", [1.6, 2.8, 5.6, 11.0])
def test_real_shaking_is_seen_whatever_the_winding(ohm):
    b = Bench("pan", kt=0.2, ohm=ohm)  # more than three times as strong as it is taken to be
    b.goal = 0.3
    assert b.fault(8.0) in ("SHAKES", "RUNAWAY"), b.log


def test_a_wrong_middle_is_noticed_before_it_moves():
    b = Bench("pan", 170 * DEG)
    b.d.host.sensor_offset += 10 * DEG  # the sensor's magnet has slipped: it now says 180
    was = b.d.shaft
    middle = b.d.middle - round(10 / 360 * 16384)
    for k in range(60):
        b.d.write(drives.aim_frame(k, 0.0, middle))
        b.d.run(0.01)
    report = [drives.read_report(p) for _, p in b.reader.feed(b.d.read())][-1]
    assert report.fault == "ZERO" and abs(b.d.shaft - was) < 0.01


def test_rubbish_on_the_line_moves_nothing():
    dice = random.Random(5)
    b = Bench("pan", 0.7)
    for _ in range(200):
        b.d.write(dice.randbytes(20))
        b.d.write(link.frame(drives.AIM, dice.randbytes(7)) + link.frame(link.BEAT, dice.randbytes(8)))
        b.d.run(0.01)
    assert b.d.shaft == pytest.approx(0.7, abs=2e-3) and not b.d.host.turned_on  # the detent pulls it a little


# --- the driver behind hal.Gimbal ------------------------------------------------------------------------------------

def _steering(**options) -> tuple[drives.SimulatedSteering, drives.Gimbal]:
    s = drives.SimulatedSteering(**options)
    s.gimbal.move(0.0, 0.0)
    _until(s, lambda: s.gimbal.read().settled, 12.0)
    assert s.gimbal.read().settled, s.gimbal.trouble()
    return s, s.gimbal


def _until(s, done, most: float) -> float:
    start = s.drives[0].now
    while s.drives[0].now - start < most:
        s.wait(1 / 60)
        if done():
            break
    return s.drives[0].now - start


def test_the_gimbal_is_what_the_program_expects():
    s, g = _steering()
    assert isinstance(g, hal.Gimbal)
    for az, el in ((40.0, 20.0), (-120.0, -45.0), (210.0, 30.0), (235.0, 0.0), (180.0, 50.0)):
        g.move(az * DEG, el * DEG)
        assert not g.read().settled  # not on the word of the order before
        took = _until(s, lambda: g.read().settled, 5.0)
        beam, turned = s.beam, g.read()
        for got in ((turned.azimuth, turned.elevation), beam):
            assert abs(math.remainder(got[0] - az * DEG, math.tau)) < 1.2e-3, (az, el, took)
            assert got[1] == pytest.approx(el * DEG, abs=1.5e-3)
        assert took < 4.0 and turned.rate < 0.3
    g.move(225 * DEG, 0.0)  # behind the fin
    _until(s, lambda: g.read().settled, 5.0)
    assert math.degrees(g.read().azimuth) % 360 == pytest.approx(oc.GEN1.swing[1], abs=0.1)


@pytest.mark.parametrize("axis", [0, 1])
def test_a_silent_driver_makes_the_picture_dark(axis):
    s, g = _steering()
    s.drives[axis].cut = True
    _until(s, lambda: g.read().rate >= drives.LOST, 0.2)
    turned = g.read()
    assert turned.rate >= drives.LOST and not turned.settled and "silent" in g.trouble()


def test_swapped_cables_move_nothing():
    s = drives.SimulatedSteering()
    g = drives.Gimbal(s.drives[1], s.drives[0], now=lambda: s.drives[0].now)
    s.gimbal = g
    s.wait(0.05)
    g.read()
    before = s.drives[0].shaft, s.drives[1].shaft
    g.move(1.0, 0.3)
    _until(s, lambda: g.read().settled, 2.0)
    assert g.swapped and "swapped" in g.trouble() and g.read().rate >= drives.LOST
    assert (s.drives[0].shaft, s.drives[1].shaft) == pytest.approx(before, abs=2e-3)
    assert not s.drives[0].host.turned_on and not s.drives[1].host.turned_on


def test_a_sensor_that_counts_the_other_way_round():
    s = drives.SimulatedSteering()
    s.gimbal.sense = (-1, 1)
    s.gimbal.move(75 * DEG, 0.0)
    _until(s, lambda: s.gimbal.read().settled, 12.0)
    assert math.degrees(s.gimbal.read().azimuth) == pytest.approx(75.0, abs=0.1)
    assert math.degrees(s.drives[0].shaft) == pytest.approx(-30.0, abs=0.1)


def test_after_a_fault_somebody_has_to_say_go_on():
    s, g = _steering()
    s.drives[0].host.finger = 0.3
    g.move(60 * DEG, 0.0)
    _until(s, lambda: g.read().rate >= drives.LOST, 1.0)
    assert g.trouble() == "pan: something holds the mirror"
    s.drives[0].host.finger = 0.0
    g.clear()
    assert _until(s, lambda: g.read().settled, 5.0) < 3.0 and not g.trouble()


def test_the_whole_staff_on_the_real_drive_program():
    """Interlock, heartbeat, picture and mirror: three of the staff's own C programs and its runtime, together."""
    s = hal.mock_staff(design=oc.GEN1.params, steering="program", people=[standing("reader", -1.2, -1.0)])
    r = Runtime(s.devices, room=RoomMap.box(s.base_xy, s.scene.shell.size), cols=16, rows=9, nominal=s.nominal)
    s.board.key = "run"
    r.run_for(1.0)
    s.board.key = "arm"
    assert r.run_until(lambda: r.lit and r.devices.gimbal.read().settled, 12.0), r.why_dark()
    r.look_at((0.0, 2.0, 1.5))
    assert r.run_until(lambda: r.devices.gimbal.read().settled, 3.0)
    assert abs(math.remainder(s.az - r.engine.aim_for((0.0, 2.0, 1.5))[0], math.tau)) < 2e-3
    assert not r.engine.last.black
    s.motors.drives[0].cut = True  # the pan driver's cable comes off
    assert r.run_until(lambda: r.engine.last.black, 0.3) and r.engine.last.reason == "mirror slewing"
    r.run_for(0.1)
    assert not r.lit
    assert s.closest > 0.0


# --- small sums, the chip and the page --------------------------------------------------------------------------------

def test_sines_and_readings():
    lib = drives.library()
    for k in range(0, 2**32, 2**32 // 997):
        assert lib.drive_sin(k) == pytest.approx(math.sin(k / 2**32 * math.tau), abs=1e-4)
    angle = drives.ct.c_uint16()
    for word, says, value in ((0x0000, 1, 0), (0x8001, 1, 1), (0x0001, 0, 1), (0xC000, 3, 0), (0xFFFF, 3, 0x3FFF),
                              (0x4001, 3, 1), (0x0003, 1, 3)):
        assert (lib.drive_as5048(word, drives.ct.byref(angle)), angle.value) == (says, value), hex(word)


def test_a_report_says_what_it_should():
    frame = drives.aim_frame(300, 1.25, -5, True, False)
    assert frame[1:3] == bytes((0x70, 8)) and struct.unpack("<BBih", frame[3:11]) == (44, 1, 1_250_000, -5)
    assert drives.read_report(b"\0" * 19) is None and drives.read_report(b"\xff" * 20) is None


def _compile(tmp_path, *arguments):
    done = subprocess.run([shutil.which("cc"), *arguments], capture_output=True, text=True, cwd=tmp_path)
    assert done.returncode == 0, done.stderr
    return done


def test_compiles_without_a_single_warning(tmp_path):
    for name in drives.LOGIC:
        _compile(tmp_path, "-std=c99", *STRICT, "-c", str(SOURCE / name), "-o", "x.o")


def test_no_undefined_behaviour_under_random_input(tmp_path):
    _compile(tmp_path, "-std=c99", "-g", "-O1", "-fsanitize=undefined,address,float-cast-overflow",
             "-fno-sanitize-recover=all", "-I", str(SOURCE), *(str(SOURCE / n) for n in drives.LOGIC[:2]),
             str(ROOT / "tests" / "fuzz_drive.c"), "-lm", "-o", "fuzz")
    done = subprocess.run([str(tmp_path / "fuzz")], capture_output=True, text=True, timeout=300)
    assert done.returncode == 0, done.stdout + done.stderr[-2000:]
    counts = json.loads(done.stdout)
    assert counts["broken_rules"] == 0 and counts["steps"] == 2_000_000
    assert min(counts["states"]) > 1000, counts


def test_the_page_quotes_the_tables_in_the_code():
    for name, (value, text) in drives.settings().items():
        assert f"| `{name}` | {value:,} | {text[0].upper() + text[1:]} |" in README, name
    for name, fault in drives.faults().items():
        if name != "NONE":
            does = "Shorts the windings for a second, then lets go" if fault["brakes"] else "Lets go"
            assert f"| `{name}` | {fault['text'][0].upper() + fault['text'][1:]} | {does} |" in README, name
    assert "never run" in README
