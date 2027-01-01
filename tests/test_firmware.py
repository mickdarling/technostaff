"""The interlock firmware: the same C that goes into the controller, compiled here and pushed through every fault."""

import json
import math
import random
import re
import shutil
import subprocess
from pathlib import Path

import pytest

from hardware.electrical import boards, interlock_logic, power
from runtime import firmware, link
from runtime.board import Board
from tests.strict_c import STRICT

ROOT = Path(__file__).resolve().parents[1]
SOURCE = ROOT / "firmware" / "interlock_mcu"
FAULTS = firmware.faults()


class Rig:
    """The simulated board, and a computer that answers it every 5 ms."""

    def __init__(self, **knobs):
        self.board = Board(**knobs)
        self.board.projector.boot_ms = 60
        self.mask = 0
        self.beating = self.masking = self.answering = True
        self.dark = False
        self.obeys = True  # goes black when light_ok drops
        self.honest = False  # reports how old the mask has become, and not always 30 ms
        self.mask_at = 0

    def tick(self, n: int = 1) -> None:
        b = self.board
        for _ in range(n):
            if b.now % 16 == 0 and self.masking:
                self.mask, self.mask_at = self.mask + 1, b.now
            s = b.status
            if s and self.beating and b.now % 5 == 0:
                challenge = s.challenge if self.answering else s.challenge ^ 1
                age = 0.030 + (b.now - self.mask_at) / 1000 * self.honest
                b.to_board += link.heartbeat(b.now, challenge, self.mask, age, dark=self.dark)
            if s:
                b.projector.lit = s.outs["light_ok"] and not self.dark or not self.obeys
            b.tick()

    def until(self, test, most: int = 5000) -> int:
        for n in range(most):
            if test(self.board):
                return n
            self.tick()
        raise AssertionError(f"still {self.board.program.state}, {self.board.program.fault}, {self.board.program.hold}")

    def ready(self) -> "Rig":
        self.board.key = "run"
        self.tick(800)
        assert self.board.program.state == "safe"
        assert self.board.program.fault == "NONE", self.board.program.fault
        return self

    def lit(self) -> "Rig":
        self.ready()
        self.board.key = "arm"
        self.until(lambda b: b.program.state == "lit")
        self.tick(100)
        assert self.board.program.state == "lit" and self.board.light
        return self

    @property
    def fed(self) -> bool:
        """Is the projector's supply present?"""
        return self.board.laser_v > 5.6


def off(board: Board) -> bool:
    return not board.program.out.solid and not board.program.out.pump


# --- a normal day -------------------------------------------------------------------------------------------

def test_a_normal_day():
    rig = Rig()
    rig.tick(50)
    assert rig.board.status is None and not rig.fed  # key off: nothing has power
    rig.lit()
    assert rig.fed and rig.board.status.laser_powered and rig.board.status.outs["light_ok"]
    assert rig.board.status.laser_v == pytest.approx(rig.board.pack_v, abs=0.1)
    rig.board.key = "run"
    assert rig.until(lambda b: off(b)) <= 2
    rig.tick(5)
    assert rig.board.program.state == "safe" and rig.board.program.fault != "STOP"
    rig.tick(400)
    rig.board.key = "arm"
    rig.until(lambda b: b.program.state == "lit")


def test_arming_works_the_relay_and_the_switch_one_at_a_time():
    """Until the last step of arming, the projector's line never has a voltage."""
    rig = Rig().ready()
    rig.board.key = "arm"
    seen = []
    while rig.board.program.state != "warm":
        rig.tick()
        out = rig.board.program.out
        if (out.solid, out.pump) != (seen[-1] if seen else None):
            seen.append((out.solid, out.pump))
        if not (out.solid and out.pump):
            assert rig.board.laser_v < 0.1
    assert seen == [(0, 0), (1, 0), (0, 1), (0, 0), (0, 1), (1, 1)]
    assert 15 <= rig.board.program.out.release_ms <= 30


def test_turning_the_key_straight_to_arm_does_nothing():
    rig = Rig()
    rig.board.key = "arm"
    rig.tick(3000)
    assert rig.board.program.state == "safe" and not rig.fed


def test_whoever_turns_the_key_has_time_to_step_back():
    """An arm is shorter than 0.6 m plus the staff, so someone is always too near when the key turns."""
    rig = Rig(nearest_m=0.4).ready()
    rig.board.key = "arm"
    rig.tick(6000)
    s = rig.board.status
    assert s.state == "safe" and s.hold == "near" and s.outs["waiting"] and not rig.fed
    assert not rig.board.program.out.solid and not rig.board.program.out.pump
    rig.board.nearest_m = 2.0
    clear = rig.until(lambda b: b.program.state == "prove", 1000)
    assert clear >= firmware.settings()["clear_ms"]["usual"]
    rig.until(lambda b: b.program.state == "lit")


def test_after_fifteen_seconds_the_key_has_to_be_turned_again():
    rig = Rig(nearest_m=0.4).ready()
    rig.board.key = "arm"
    rig.tick(firmware.settings()["arm_wait_ms"]["usual"] + 100)
    assert not rig.board.status.outs["waiting"]
    rig.board.nearest_m = 2.0
    rig.tick(3000)
    assert rig.board.program.state == "safe" and not rig.fed
    rig.board.key = "run"
    rig.tick(400)
    rig.board.key = "arm"
    rig.until(lambda b: b.program.state == "lit")


@pytest.mark.parametrize("change", [lambda b: setattr(b, "key", "run"), lambda b: setattr(b, "stop_pressed", True),
                                    lambda b: setattr(b, "cover_on", False)])
def test_waiting_ends_with_the_key_or_any_fault(change):
    rig = Rig(nearest_m=0.4).ready()
    rig.board.key = "arm"
    rig.tick(300)
    assert rig.board.status.outs["waiting"]
    change(rig.board)
    rig.tick(100)
    assert not rig.board.status.outs["waiting"]
    rig.board.nearest_m, rig.board.stop_pressed, rig.board.cover_on = 2.0, False, True
    rig.tick(3000)
    assert not rig.fed


def test_the_supply_stays_up_until_linux_has_finished():
    rig = Rig().lit()
    rig.board.key = "off"
    assert rig.until(lambda b: off(b)) <= 2
    rig.tick(3000)
    assert rig.board.program.state == "halt" and rig.board.main_on
    s = rig.board.status
    rig.beating = False
    rig.board.to_board += link.heartbeat(1, s.challenge, rig.mask, 0.03, halted=True)
    gone = rig.until(lambda b: not b.main_on, 3000)
    assert 1900 <= gone <= 2100
    rig.tick(20)
    assert rig.board.status is None


def test_the_supply_goes_even_if_linux_never_answers():
    rig = Rig().ready()
    rig.beating = False
    rig.board.key = "off"
    assert rig.until(lambda b: not b.main_on, 26000) == pytest.approx(
        firmware.settings()["halt_ms"]["usual"] + power.ride_ms()[1], abs=10)


# --- the main supply: the key starts it, the controller ends it ---------------------------------------------

def _dead(rig, ms: int = 2000) -> None:
    """No supply, and none comes back while the key stays where it is."""
    for _ in range(ms):
        rig.tick()
        assert not rig.board.main_on and not rig.fed


def _start_again(rig) -> None:
    rig.board.key = "off"
    rig.tick(700)
    rig.beating = True
    rig.ready()


def test_without_a_working_controller_the_staff_stays_dead():
    rig = Rig()
    rig.board.break_part("controller stopped")
    rig.board.key = "run"
    rig.tick(100)
    assert rig.board.main_on  # the key's own pulse
    assert 100 + rig.until(lambda b: not b.main_on, 2000) == pytest.approx(power.start_ms()[0], abs=2)
    rig.board.mend()
    _dead(rig)
    _start_again(rig)


def test_a_restart_of_the_controller_does_not_cost_the_supply():
    rig = Rig().lit()
    rig.board.restart()
    for n in range(500):
        rig.tick()
        assert rig.board.main_on
        assert n < 60 or not rig.fed
    assert rig.board.program.state == "safe"  # and the key has to be turned before there is light again
    assert power.ride_ms()[0] > 10  # the chip needs one or two


BOTH = [("solid-state switch shorted", "both relay contacts welded"),
        ("gate chip output stuck high", "both relay contacts welded"),
        ("solid-state switch shorted", "relay coil transistor shorted"),
        ("controller's switch line shorted high", "relay coil transistor shorted")]


@pytest.mark.parametrize("two", BOTH, ids=lambda two: " and ".join(two))
def test_with_both_switches_broken_the_controller_takes_the_whole_supply_away(two):
    """The simulation and the table in hardware/electrical agree about pairs as well."""
    acts = {"stop button pressed": lambda r: setattr(r.board, "stop_pressed", True),
            "key turned to run": lambda r: setattr(r.board, "key", "run"),
            "key turned to off": lambda r: setattr(r.board, "key", "off"),
            "cover lifted": lambda r: setattr(r.board, "cover_on", False),
            "controller asks for off": lambda r: setattr(r, "beating", False)}
    taken = 0
    for demand, act in acts.items():
        rig = Rig().lit()
        rig.board.broken |= set(two)
        act(rig)
        gone = rig.until(lambda b: not rig.fed, 400)
        assert gone <= power.last_resort_ms() + 20  # the heartbeat may be silent for 15 ms first
        rig.tick(500)
        expected = interlock_logic.signals(interlock_logic.DEMANDS[demand], *two)
        assert not expected["laser_power"] and not rig.fed
        if not expected["main"]:
            taken += 1
            assert gone > 150
            _dead(rig, 1000)
        elif demand != "key turned to off":
            assert rig.board.main_on
    assert taken >= 1


def test_a_flat_battery_ends_it_with_the_key_on_run():
    rig = Rig().ready()
    rig.board.open_volts = 11.0
    rig.tick(5000)  # a sag, if a long one
    rig.board.open_volts = 15.0
    rig.tick(100)
    assert rig.board.program.state != "halt"
    rig.board.open_volts = 11.0
    assert rig.until(lambda b: b.program.state == "halt", 11000) == pytest.approx(10000, abs=20)
    rig.tick(10)
    assert rig.board.status.state == "halt" and rig.board.status.fault == "BATTERY" and rig.board.main_on
    rig.beating = False
    rig.board.to_board += link.heartbeat(1, rig.board.status.challenge, rig.mask, 0.03, halted=True)
    assert rig.until(lambda b: not b.main_on, 3000) < 2100
    _dead(rig)
    rig.board.open_volts = 15.0
    _dead(rig)
    _start_again(rig)


def test_linux_can_switch_the_staff_off():
    """Its last word, then two seconds of silence. The key is still on arm."""
    rig = Rig().lit()
    rig.beating = False
    rig.board.to_board += link.heartbeat(1, rig.board.status.challenge, rig.mask, 0.03, halted=True)
    assert rig.until(off, 20) <= 3
    assert 1900 <= rig.until(lambda b: not b.main_on, 3000) <= 2100
    _dead(rig)
    _start_again(rig)


def test_a_key_that_comes_back_too_early_does_not_stop_the_shutdown():
    rig = Rig().lit()
    rig.board.key = "off"
    rig.tick(300)
    rig.board.key = "run"
    rig.tick(300)
    assert rig.board.program.state == "halt"
    rig.beating = False
    rig.board.to_board += link.heartbeat(1, rig.board.status.challenge, rig.mask, 0.03, halted=True)
    rig.until(lambda b: not b.main_on, 3000)
    _dead(rig)
    _start_again(rig)


def test_a_controller_kept_alive_by_its_usb_plug_starts_again_with_the_key():
    lock = _bare()
    _run(lock, 400)
    _run(lock, 100, key_run=0)
    assert lock.state == "halt" and lock.out.sys_hold
    _run(lock, 25000)
    assert lock.state == "halt" and not lock.out.sys_hold
    _run(lock, 2000)
    assert not lock.out.sys_hold  # the key has been on run all the time: that is no new start
    _run(lock, 100, key_run=0)
    _run(lock, 400, key_run=1)
    assert lock.state == "safe" and lock.out.sys_hold


def test_after_a_power_cut_only_the_key_makes_the_controller_hold_the_supply():
    lock = _bare()
    _run(lock, 49)
    assert not lock.out.sys_hold  # the dying supply may bounce for some milliseconds. The key's pulse is far longer
    _run(lock, 3)
    assert lock.out.sys_hold and power.start_ms()[0] > 4 * 52
    lock = _bare()
    _run(lock, 3000, key_run=0)  # a USB cable on the bench, key on off
    assert not lock.out.sys_hold and lock.state == "safe"
    _run(lock, 60, key_run=1)
    assert lock.out.sys_hold
    lock = _bare(cut=False)  # the watchdog has restarted a running staff: there is no time to lose
    _run(lock, 1)
    assert lock.out.sys_hold


def test_the_last_resort_does_not_undo_itself():
    """Both switches broken, and the chip starts again on what is left in the capacitors, with the key still on."""
    lock = _bare()
    _run(lock, 400)
    _run(lock, 40, laser_mv=15000)
    assert not lock.out.sys_hold
    again = _bare()
    for _ in range(45):
        _run(again, 1, laser_mv=9000)
        assert not again.out.sys_hold


# --- every fault --------------------------------------------------------------------------------------------

def _set(rig, **knobs):
    for name, value in knobs.items():
        setattr(rig.board, name, value)


def _break(name):
    return lambda rig: rig.board.break_part(name)


def _projector(fault):
    return lambda rig: setattr(rig.board.projector, "fault", fault)


def _computer(**knobs):
    return lambda rig: [setattr(rig, k, v) for k, v in knobs.items()]


# Fault -> what goes wrong while the laser is lit.
WHILE_LIT = {
    "TICK": lambda rig: (rig.tick(-rig.board.now % 8), rig.board.break_part("main loop late")),
    "STOP": lambda rig: _set(rig, stop_pressed=True),
    "STOP_PAIR": _break("wire to stop contact 1 cut"),
    "COVER": lambda rig: _set(rig, cover_on=False),
    "FILTER": lambda rig: _set(rig, filter_in=False),
    "BEAM_STUCK": _projector("stalled"),
    "BEAM_GAP": _break("photodiode B dead"),
    "BEAM_RATE": _projector("slow"),
    "HEARTBEAT": _computer(beating=False),
    "LEAN": lambda rig: (_set(rig, lean_deg=11.0), rig.tick(300), _set(rig, lean_deg=15.0)),
    "FALL": lambda rig: _set(rig, falling=True),
    "MOTION": _break("motion sensor silent"),
    "POWER": _break("power monitor silent"),
    "CURRENT": _break("projector draws too much"),
    "HOT": lambda rig: _set(rig, battery_c=61.0),
    "THERMISTOR": lambda rig: _set(rig, head_c=None),
    "BATTERY": lambda rig: _set(rig, open_volts=11.5),
}
# These come after the picture has already been ordered dark.
AFTER_HOLD = {"NOT_DARK": _computer(obeys=False, dark=True), "MASK": _computer(masking=False),
              "NODE": _break("distance sensors silent")}
# These are found while arming, with no light yet.
WHILE_ARMING = {
    "RELAY_STUCK": "one relay contact welded", "SWITCH_STUCK": "solid-state switch shorted",
    "RELAY_DEAD": "wire to stop contact 1 cut", "NO_SUPPLY": "wire to cover switch B cut"}


@pytest.mark.parametrize("fault", WHILE_LIT)
def test_each_fault_cuts_the_laser_in_time_and_latches(fault):
    rig = Rig().lit()
    WHILE_LIT[fault](rig)
    took = rig.until(lambda b: off(b), 4000)
    assert took <= FAULTS[fault]["limit_ms"]
    named = rig.until(lambda b: b.program.state == "fault", 30)  # a switch cuts first and is named a moment later
    assert rig.board.program.fault == fault and took + named <= FAULTS[fault]["limit_ms"] + 1
    # The supply is really gone soon after: the switch alone is enough, the relay follows.
    gone = rig.until(lambda b: not rig.fed, 60)
    assert gone <= PUMP_AND_RELAY_MS
    rig.tick(700)
    assert not rig.board.relay and rig.board.laser_v < 1.0
    assert rig.board.program.state == "fault"


PUMP_AND_RELAY_MS = math.ceil(power.PUMP_MS + power.RELAY_OFF_MS) + 2


@pytest.mark.parametrize("fault", AFTER_HOLD)
def test_faults_that_begin_with_a_dark_picture(fault):
    rig = Rig().lit()
    AFTER_HOLD[fault](rig)
    ordered = rig.until(lambda b: not b.program.out.light_ok, 4000)
    limits = {"NOT_DARK": 12, "MASK": 153, "NODE": 203}
    assert ordered <= limits[fault]
    took = rig.until(lambda b: off(b), 4000)
    assert rig.board.program.state == "fault" and rig.board.program.fault == fault
    assert took + (ordered if fault != "NOT_DARK" else 0) <= FAULTS[fault]["limit_ms"] + 2


@pytest.mark.parametrize("fault", WHILE_ARMING)
def test_arming_finds_a_broken_switch_before_any_light(fault):
    rig = Rig()
    rig.board.break_part(WHILE_ARMING[fault])
    rig.board.key = "run"
    rig.tick(800)
    rig.board.key = "arm"
    for _ in range(1500):
        rig.tick()
        assert not rig.fed and not rig.board.light
    assert rig.board.program.fault in (fault, "STOP_PAIR") and rig.board.program.state in ("fault", "safe")


def test_every_fault_in_the_table_is_tested():
    covered = {*WHILE_LIT, *AFTER_HOLD, *WHILE_ARMING}
    mirror = {n for f in interlock_logic.MIRROR_FAULTS.values() for n in f.named}  # tests/test_mirror_watch.py
    aim = {n for f in interlock_logic.AIM_FAULTS.values() for n in f.named}  # tests/test_flashlight_watch.py
    assert aim & covered == {"LEAN", "FALL", "NODE"}  # it can also end in a fault that every staff has
    others = {"NONE", "CONFIG", "CORRUPT", "GATE_STUCK", "SUPPLY_STUCK", "NO_BEAM"}  # each has its own test below
    assert covered | others | mirror | aim == set(FAULTS) and not covered & others
    assert not mirror & (covered | others | aim)


def test_a_projector_that_never_scans():
    rig = Rig().ready()
    rig.board.projector.fault = "stopped"
    rig.board.key = "arm"
    rig.until(lambda b: b.program.fault == "NO_BEAM", 17000)
    assert off(rig.board)


def test_a_supply_that_cannot_be_switched_off_is_reported_and_kept():
    """Both the switch and the relay stuck: two broken parts. All the board can do is say so."""
    rig = Rig().ready()
    rig.board.break_part("solid-state switch shorted")
    rig.tick(20)
    assert rig.board.program.fault == "SWITCH_STUCK"
    _wait_out(rig)
    assert rig.board.program.state == "fault"  # no turn of the key clears it


def test_a_live_laser_line_is_a_fault_of_its_own():
    lock = _bare()
    _run(lock, 400)
    lock.inputs.laser_mv = 5000
    _run(lock, 10)
    assert lock.fault == "SUPPLY_STUCK" and firmware.faults()["SUPPLY_STUCK"]["release"] == "power off and on"
    assert lock.state == "fault" and lock.out.sys_hold  # it waits a moment, in case the reading was wrong
    _run(lock, 15)
    assert lock.fault == "SUPPLY_STUCK" and lock.state == "halt" and not lock.out.sys_hold


def test_the_wired_gate_is_proved_when_the_cover_is_off():
    """Trying to arm with the cover off tests that the cover's second contact blocks the switch by itself."""
    rig = Rig().ready()
    rig.board.cover_on = False
    rig.tick(300)
    rig.board.key = "arm"
    rig.until(lambda b: b.program.state == "proof")
    assert rig.board.program.out.solid and not rig.board.program.out.pump
    rig.until(lambda b: b.program.state == "safe")
    rig.tick(10)
    assert rig.board.status.proved_cover and not rig.board.status.proved_stop and not rig.fed


def test_a_cover_contact_that_does_not_block_is_found():
    rig = Rig().ready()
    rig.board.break_part("cover switch B stuck closed")
    rig.board.cover_on = False
    rig.tick(300)
    rig.board.key = "arm"
    rig.until(lambda b: b.program.fault == "GATE_STUCK")
    rig.tick(5)
    assert not rig.fed and off(rig.board)


def test_the_stop_contact_is_proved_in_the_same_way():
    rig = Rig().ready()
    rig.board.stop_pressed = True
    rig.board.key = "arm"
    rig.until(lambda b: b.program.state == "proof")
    rig.until(lambda b: b.program.state == "safe")
    rig.tick(10)
    assert rig.board.status.proved_stop


# --- getting going again ------------------------------------------------------------------------------------

def _wait_out(rig):
    rig.board.key = "run"
    rig.tick(500)


def test_an_emergency_stop_needs_the_button_out_and_the_key_turned_twice():
    rig = Rig().lit()
    rig.board.stop_pressed = True
    rig.tick(500)
    rig.board.stop_pressed = False
    rig.tick(3000)
    assert rig.board.program.state == "fault" and rig.board.program.fault == "STOP"  # letting go is not enough
    _wait_out(rig)
    assert rig.board.program.state == "safe" and not rig.fed  # nor is the key on run
    rig.board.key = "arm"
    rig.until(lambda b: b.program.state == "lit")


def test_a_fault_stays_while_its_cause_does():
    rig = Rig().lit()
    rig.board.cover_on = False
    rig.tick(100)
    _wait_out(rig)
    assert rig.board.program.state == "fault"
    rig.board.cover_on = True
    rig.tick(500)
    assert rig.board.program.state == "safe"


@pytest.mark.parametrize("reason,start,stop", [
    ("near", lambda r: _set(r, nearest_m=0.5), lambda r: _set(r, nearest_m=2.0)),
    ("asked", _computer(dark=True), _computer(dark=False)),
    ("mask", _computer(masking=False), _computer(masking=True)),
])
def test_a_hold_goes_dark_and_comes_back_by_itself(reason, start, stop):
    rig = Rig().lit()
    start(rig)
    rig.until(lambda b: b.program.hold == reason, 200)
    assert not rig.board.program.out.light_ok
    rig.tick(80)
    assert not rig.board.light and rig.board.program.state == "hold" and rig.fed
    stop(rig)
    back = rig.until(lambda b: b.program.out.light_ok, 3000)
    assert back >= firmware.settings()["clear_ms"]["usual"] - 5
    rig.until(lambda b: b.program.state == "lit", 400)


def test_a_long_hold_ends_with_the_supply_off():
    rig = Rig().lit()
    rig.dark = True
    rig.until(lambda b: b.program.state == "safe", 61000)
    rig.tick(100)
    assert not rig.fed


def test_a_projector_that_shows_its_own_picture_at_start_is_stopped_if_someone_is_near():
    rig = Rig().ready()
    rig.board.projector.boot_ms, rig.board.projector.boot_light = 1500, True
    rig.board.key = "arm"
    rig.until(lambda b: b.program.state == "warm")
    rig.board.nearest_m = 0.4
    rig.until(lambda b: b.program.fault == "NOT_DARK", 2000)


@pytest.mark.parametrize("missing", ["one distance sensor missing", "distance sensors silent"])
def test_a_gap_in_the_ring_of_distance_sensors_counts_as_silence(missing):
    rig = Rig().lit()
    rig.board.break_part(missing)
    rig.until(lambda b: b.program.hold == "node", 250)


# --- the computer cannot talk its way past ------------------------------------------------------------------

def test_wrong_answers_count_as_silence():
    rig = Rig().lit()
    rig.answering = False
    assert rig.until(lambda b: off(b), 200) <= 45  # an old answer stays good for two challenges
    assert rig.board.program.fault == "HEARTBEAT"


def test_a_repeated_heartbeat_does_not_keep_the_laser_on():
    """A crashed program whose last message is sent over and over."""
    rig = Rig().lit()
    same = link.heartbeat(1, rig.board.status.challenge, rig.mask, 0.03)
    rig.beating = False
    for n in range(60):
        if n % 5 == 0:
            rig.board.to_board += same
        rig.tick()
    assert rig.board.program.fault == "HEARTBEAT"


@pytest.mark.parametrize("honest", [True, False])
def test_a_mask_grows_old_at_the_speed_of_the_clock(honest):
    """Once per millisecond: not twice when the computer counts too, and not never when it does not."""
    rig = Rig().lit()
    rig.honest = honest
    rig.until(lambda b: b.now == rig.mask_at + 1, 40)
    rig.masking = False
    took = rig.until(lambda b: b.program.hold == "mask", 300)
    limit = firmware.settings()["mask_ms"]["usual"]
    assert limit - 30 - 6 <= took <= limit - 30 + 6


def test_noise_on_the_line_neither_arms_nor_blocks():
    rng = random.Random(4)
    rig = Rig().ready()
    rig.beating = False
    for _ in range(400):
        rig.board.to_board += bytes(rng.randrange(256) for _ in range(20))
        rig.tick()
    assert rig.board.program.fault == "HEARTBEAT" and not rig.fed


def test_a_crashed_controller_drops_the_relay():
    """Its pins freeze high. The pulses stop, so the relay opens, by hardware alone."""
    rig = Rig().lit()
    rig.board.break_part("controller stopped")
    gone = rig.until(lambda b: not rig.fed, 100)
    assert gone <= PUMP_AND_RELAY_MS


# --- the state machine on its own ---------------------------------------------------------------------------

def _bare(cut: bool = True, **config) -> firmware.Interlock:
    """Inputs of a healthy staff with the key on run."""
    lock = firmware.Interlock(seed=7, cut=cut, **config)
    i = lock.inputs
    i.key_run = i.cover_ok = i.filter_ok = i.relay_nc = 1
    i.az, i.pack_mv, i.battery_dc, i.head_dc, i.node_mm = 4096, 15000, 240, 250, 2500
    return lock


def _run(lock, ms, now=None, **fixed):
    i = lock.inputs
    for _ in range(ms):
        i.now_ms = (i.now_ms + 1) & 0xFFFFFFFF
        i.motion_new = i.power_new = i.node_new = i.beat_new = 1
        i.ax = i.gx = i.now_ms % 5
        i.mask_seq = i.now_ms // 16 & 0xFFFF
        i.beat_answer = firmware.answer(lock.out.challenge, i.mask_seq)
        for name, value in fixed.items():
            setattr(i, name, value)
        lock.step()


def test_settings_outside_their_limits_stop_the_board():
    for name, s in firmware.settings().items():
        for value in (s["least"] - 1, s["most"] + 1):
            lock = _bare(**{name: value})
            assert not lock.config_ok(), (name, value)
            _run(lock, 400)
            assert lock.state == "fault" and lock.fault == "CONFIG"
    assert _bare().config_ok()


def test_the_settings_agree_with_the_design():
    s = {n: v["usual"] for n, v in firmware.settings().items()}
    from sim.interlock import SafetyConfig
    sim = SafetyConfig()
    assert s["mask_ms"] == round(1000 * sim.stale_after) and s["clear_ms"] == round(1000 * sim.clear_time)
    assert s["near_mm"] == round(1000 * sim.near_field) and s["hot_dc"] == round(10 * sim.max_temperature)
    assert s["lean_cos2_ppm"] == round(1e6 * math.cos(sim.max_lean) ** 2)
    assert firmware.settings()["heartbeat_ms"]["most"] < 20
    assert s["pack_mv"] == round(1000 * power.PACK_STOP) and s["flat_mv"] == round(1000 * power.PACK_FLAT)
    assert power.PACK_MIN < power.PACK_FLAT < power.PACK_STOP


def test_a_damaged_state_word_stops_the_laser():
    lock = _bare()
    _run(lock, 400)
    assert lock.state == "safe"
    at = 4 * len(firmware.settings())
    lock.memory[at] = 5  # "lit", as a flipped bit or a stray pointer might write it
    _run(lock, 1)
    assert lock.fault == "CORRUPT" and not lock.out.solid and not lock.out.pump


def test_the_clock_may_wrap():
    lock = _bare()
    lock.inputs.now_ms = 0xFFFFFFFF - 700
    _run(lock, 1500)
    assert lock.state == "safe" and lock.fault == "NONE"


def test_no_sequence_of_inputs_lights_the_laser_against_a_switch():
    """Ten thousand random milliseconds from each of several starts, checked against the rules that matter most."""
    rng = random.Random(11)
    for seed in range(6):
        lock = _bare()
        _run(lock, 400)
        i = lock.inputs
        for _ in range(1700):
            if rng.random() < 0.03:
                name = rng.choice(["key_run", "key_arm", "stop1_ok", "stop2_ok", "cover_ok", "filter_ok", "relay_nc"])
                setattr(i, name, rng.random() < 0.8)
            if rng.random() < 0.02:
                i.switch_mv, i.laser_mv = rng.choice([0, 15000]), rng.choice([0, 0, 15000])
            _run(lock, 1, relay_nc=int(not lock.out.pump) if rng.random() < 0.9 else 1)
            both = lock.out.solid and lock.out.pump
            allowed = i.key_run and i.key_arm and i.stop1_ok and i.stop2_ok and i.cover_ok and i.filter_ok
            assert allowed or not lock.out.pump
            assert allowed or not lock.out.solid or lock.state == "proof"
            assert not both or lock.state in ("prove", "warm", "lit", "hold")
            assert not lock.out.light_ok or both
            if lock.state in ("fault", "halt", "start", "safe"):
                assert not lock.out.solid and not lock.out.pump


# --- link and sensors ---------------------------------------------------------------------------------------

def test_both_ends_of_the_line_use_the_same_check_sum():
    lib = firmware.library()
    lib.link_crc.restype = firmware.ct.c_uint16
    crc = 0xFFFF
    for byte in b"123456789":
        crc = lib.link_crc(firmware.ct.c_uint16(crc), firmware.ct.c_uint8(byte))
    assert crc == link.crc16(b"123456789") == 0x29B1  # the published check value of CRC-16/CCITT-FALSE


def test_the_status_survives_the_trip():
    rig = Rig(nearest_m=1.234, battery_c=-3.5, head_c=None, dock_volts=16.8, lean_deg=1.0)
    rig.board.key = "run"
    rig.tick(300)
    s = rig.board.status
    assert s.nearest_m == 1.234 and s.battery_c == -3.5 and s.head_c is None and s.dock_v == 16.8
    assert s.pins["docked"] and s.pins["key_run"] and not s.pins["key_arm"] and s.pins["relay_open"]
    assert s.pack_v == pytest.approx(rig.board.pack_v, abs=0.01)
    assert s.pack_a == pytest.approx(1.0 - power.CHARGE_A)  # in the dock more flows in than out
    assert s.fault == "THERMISTOR" or s.state == "safe"


def test_the_reader_finds_frames_in_rubbish():
    reader = link.Reader()
    good = link.frame(link.NODE, b"\x01\x08\x10\x00")
    noise = bytes((0xA5, 0x20, 0xFF, 0xA5, 0x30, 0x04, 1, 2, 3))
    got = [f for part in (noise, good[:3], good[3:], b"\x00\xA5", good) for f in reader.feed(part)]
    assert got == [(link.NODE, b"\x01\x08\x10\x00")] * 2 and reader.bad >= 2
    with pytest.raises(ValueError):
        link.frame(1, bytes(33))


def test_thermistor_table():
    ntc = firmware.library().sense_ntc
    for celsius in range(-15, 118, 3):
        ohm = 10e3 * math.exp(3977 * (1 / (273.15 + celsius) - 1 / 298.15))
        assert ntc(round(4096 * ohm / (ohm + 10e3))) / 10 == pytest.approx(celsius, abs=0.9)
    assert ntc(4095) == ntc(0) == firmware.TEMP_BAD


def test_photodiode_pulses_become_gaps():
    ct = firmware.ct
    lib = firmware.library()
    diode, out = (ct.c_uint32 * 3)(), firmware.Light()
    for t in range(1000, 2000, 19):
        lib.sense_pulse(diode, ct.c_uint32(t))
    lib.sense_take(diode, ct.c_uint32(2000), 0, ct.byref(out))
    assert out.edges == 53 and out.high_us == 0
    lib.sense_take(diode, ct.c_uint32(3000), 0, ct.byref(out))
    assert out.edges == 0 and 1000 <= out.gap_us <= 1020
    lib.sense_pulse(diode, ct.c_uint32(3100))
    lib.sense_take(diode, ct.c_uint32(4000), 1, ct.byref(out))
    assert out.high_us == 900 and out.gap_us == 1112


# --- the source itself --------------------------------------------------------------------------------------

def _compile(tmp_path, *arguments):
    done = subprocess.run([shutil.which("cc"), *arguments], capture_output=True, text=True, cwd=tmp_path)
    assert done.returncode == 0, done.stderr
    return done


def test_compiles_without_a_single_warning(tmp_path):
    for name in firmware.LOGIC:
        _compile(tmp_path, "-std=c99", *STRICT, "-c", str(SOURCE / name), "-o", "x.o")


def test_the_chip_port_compiles_for_the_chip(tmp_path):
    """Clang can build for the controller without its libraries. This finds typing mistakes, not wrong registers."""
    probe = tmp_path / "probe.c"
    probe.write_text("int f(void) { return 1; }\n")
    target = ["--target=thumbv7em-none-eabi", "-mcpu=cortex-m4", "-mfloat-abi=soft", "-ffreestanding"]
    if subprocess.run([shutil.which("cc"), *target, "-c", str(probe), "-o", str(tmp_path / "p.o")],
                      capture_output=True).returncode:
        pytest.skip("this compiler cannot build for ARM")
    for name in (*firmware.LOGIC[:4], "port_stm32g431/port.c", "port_stm32g431/startup.c"):
        _compile(tmp_path, *target, "-std=c99", "-Os", "-Wall", "-Wextra", "-Werror", "-DINTERLOCK_TARGET", "-c",
                 str(SOURCE / name), "-o", "x.o")


def test_no_undefined_behaviour_under_random_input(tmp_path):
    """The whole program under the sanitizers, with rubbish on every pin and both serial lines."""
    _compile(tmp_path, "-std=c99", "-g", "-O1", "-fsanitize=undefined,address", "-fno-sanitize-recover=all",
             "-I", str(SOURCE), *(str(SOURCE / n) for n in firmware.LOGIC), str(ROOT / "tests" / "fuzz_interlock.c"),
             "-o", "fuzz")
    done = subprocess.run([str(tmp_path / "fuzz")], capture_output=True, text=True, timeout=300)
    assert done.returncode == 0, done.stderr[-2000:]
    counts = json.loads(done.stdout)
    assert counts["ticks"] == 400000 and counts["broken_rules"] == 0
    assert min(counts["states"]) > 0  # every state was visited
    assert counts["lit_with_mirror"] > 1000 and counts["lit_when_level"] > 1000


def test_the_port_uses_the_pins_of_the_board():
    """Each net of the board's drawing against the pin the port reads or drives, by the module maker's table."""
    port = (SOURCE / "port_stm32g431" / "port.c").read_text()
    chip = dict(zip("D0 D1 D2 D3 D4 D5 D6 D7 D8 D9 D10 D11 D12 D13 A0 A1 A2 A3 A4 A5 A6 A7".split(),
                    "PA10 PA9 PA12 PB0 PB7 PA15 PB6 PF0 PF1 PA8 PA11 PB5 PB4 PB3 "
                    "PA0 PA1 PA3 PA4 PA5 PA6 PA7 PA2".split()))
    pins = boards.BOARDS["interlock"].components["U1"].pins
    inputs = {"KEY_ARM": "KEY_ARM", "ESTOP2_OK": "ESTOP2_OK", "COIL_OK": "COIL_OK", "KEY_RUN": "KEY_RUN",
              "PD_A": "PD_A", "PD_B": "PD_B", "COVER_A": "COVER_A", "FILTER_OK": "FILTER_OK", "RELAY_NC": "RELAY_NC"}
    for arduino, net in pins.items():
        if arduino not in chip:
            continue
        name = chip[arduino]
        if net in inputs:
            assert re.search(rf"#define {net} \(IDR\({name[:2]}\) & BIT\({name[2:]}\)\)", port), net
        assert re.search(rf"pin\({name[:2]}, {name[2:]},", port), (net, name)
    start = port[port.index("void board_init"):]
    order = ("was_cut = (RCC_CSR & BIT(27))", "RCC_CSR |= BIT(23)", "set(PB, 0, !was_cut)", "pin(PB, 0, OUT",
             "sensors_start()")
    assert [start.index(a) for a in order] == sorted(start.index(a) for a in order)
    for net, call in (("SOLID", "set(PB, 5, out->solid)"), ("SYS_HOLD", "set(PB, 0, out->sys_hold)"),
                      ("LASER_ON_N", "set(PA, 11, !out->light_ok)")):
        assert net in pins.values() and call in port


def test_the_simulated_board_and_the_wiring_table_agree():
    """Every broken part against every way to stop: the simulation and hardware/electrical say the same."""
    acts = {"stop button pressed": lambda b: setattr(b, "stop_pressed", True),
            "key turned to run": lambda b: setattr(b, "key", "run"),
            "cover lifted": lambda b: setattr(b, "cover_on", False)}
    for fault in interlock_logic.FAULTS:
        for demand, act in acts.items():
            rig = Rig().lit()
            act(rig.board)
            rig.board.broken.add(fault)
            rig.tick(60)
            expected = interlock_logic.signals(interlock_logic.DEMANDS[demand], fault)["laser_power"]
            assert rig.fed == expected, (fault, demand)


def test_the_page_quotes_the_tables_in_the_code():
    page = (SOURCE / "README.md").read_text()
    for name, f in FAULTS.items():
        if name != "NONE":
            row = next(line for line in page.splitlines() if line.startswith(f"| `{name}` |"))
            assert f["text"].lower() in row.lower() and f"| {f['limit_ms'] or 'while arming'} |" in row
    for name, s in firmware.settings().items():
        row = next(line for line in page.splitlines() if line.startswith(f"| `{name}` |"))
        assert f"| {s['least']:,} | **{s['usual']:,}** | {s['most']:,} |" in row
    assert "never run" in page
