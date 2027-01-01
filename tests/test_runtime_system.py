"""The whole staff in simulation: firmware, projector, senses, sway and people behind the real runtime."""
import json
import math

import pytest

from runtime import firmware, hal
from runtime.mock import MockStaff, open_volts, standing, walking
from runtime.projection_engine import RoomMap
from runtime.system import Runtime
from runtime.thermal_power import (
    LIMITS,
    USABLE_WH,
    Dock,
    DockWatch,
    Gauge,
    PowerManager,
    charge_from_volts,
)

SIZE = (6.0, 5.0, 2.7)


def staff(people=(), **kw) -> tuple[MockStaff, Runtime]:
    s = hal.mock_staff(people=list(people), **kw)
    return s, Runtime(s.devices, room=RoomMap.box(s.base_xy, SIZE), cols=16, rows=9)


def lit(people=(), aim=(math.pi / 2, 0.0), **kw) -> tuple[MockStaff, Runtime]:
    """A staff that a person has armed and that shows a picture."""
    s, r = staff(people, **kw)
    s.goal = aim
    s.board.key = "run"
    r.run_for(0.8)
    s.board.key = "arm"
    assert r.run_until(lambda: r.lit and r.engine.last is not None and not r.engine.last.black, 4.0), r.why_dark()
    return s, r


def goes_dark(s: MockStaff, r: Runtime, within: float) -> float:
    """Seconds until no light leaves the projector."""
    start = r.devices.clock.now()
    assert r.run_until(lambda: not s.board.light, within), "still lit"
    return r.devices.clock.now() - start


# --- normal use ---------------------------------------------------------------------------------------------

def test_from_key_to_picture():
    s, r = lit([standing("A", -1.0, -0.5, looks_at=(0.0, 2.8, 1.5))])
    states = [e.text.split(",")[0] for e in r.events if e.kind == "interlock"]
    order = [states.index(x) for x in ("safe", "prove", "warm", "lit")]
    assert order == sorted(order)
    assert s.board.light
    assert r.telemetry()["picture"]["layers"][0]["viewer"] == "person 0"


def test_no_light_ever_touches_a_head():
    """The judge follows the real rays of the staff as built, not as the program believes it to be."""
    s, r = lit([standing("reader", -1.2, -1.0, looks_at=(0.0, 2.8, 1.4)),
                walking("walker", (1.6, 2.1), (-1.8, 2.2), 1.4)])
    r.run_for(3.5)  # the walker crosses the whole picture
    assert s.checked_rays > 5000
    assert s.closest > 0.05
    assert max(e.time for e in r.events if e.text.startswith("lit")) < r.devices.clock.now() - 3.0  # it stayed lit


def test_the_judge_can_see_a_mistake():
    """With the masks switched off the same walk has to be reported as a hit."""
    s, r = lit([walking("walker", (1.6, 1.4), (-1.8, 1.5), 1.4)])
    r.engine.mask = lambda place, optics, rays, zones: [ray is None for ray in rays]
    r.run_for(2.5)
    assert s.closest <= 0.0


def test_same_seed_same_run():
    def one(seed):
        s, r = lit([walking("walker", (1.6, 1.4), (-1.8, 1.5))], seed=seed)
        r.run_for(0.4)
        t = r.telemetry()
        t["picture"].pop("compute_ms")
        return t

    assert one(3) == one(3)
    assert one(3)["sway"] != one(4)["sway"]


def test_telemetry_is_plain_json():
    s, r = staff()
    json.dumps(r.telemetry(), allow_nan=False)  # before anything answers
    s.board.key = "run"
    r.run_for(0.3)
    assert "motion sensor" in r.telemetry()["laser"]["why_dark"]  # it is still testing itself
    r.run_for(0.5)
    d = json.loads(json.dumps(r.telemetry(), allow_nan=False))
    assert d["simulated"] is True and d["interlock"]["state"] == "safe"
    assert d["eye_safety"]["measured"] is False
    assert d["laser"]["why_dark"] == "the key is not on arm"
    assert 0.6 < d["power"]["charge"] <= 1.0


# --- reasons to go dark -------------------------------------------------------------------------------------

def test_stop_button():
    s, r = lit()
    s.board.stop_pressed = True
    assert goes_dark(s, r, 0.1) < 0.030
    r.run_for(0.1)
    assert r.status.fault == "ESTOP" or "stop" in r.why_dark().lower()
    s.board.stop_pressed = False
    r.run_for(1.0)
    assert not r.lit and not s.board.light  # letting go of the button does not bring the light back


def test_cover():
    s, r = lit()
    s.board.cover_on = False
    assert goes_dark(s, r, 0.1) < 0.030


def test_blind_cameras():
    s, r = lit([standing("A", -1.0, -0.5)])
    s.blind = True
    assert goes_dark(s, r, 0.6) < 0.4
    s.blind = False
    assert r.run_until(lambda: s.board.light, 5.0)


def test_program_that_hangs():
    """The staff's computer stops. The board alone has to make it dark."""
    s, r = lit()
    start = s.now()
    while s.board.light and s.now() - start < 0.2:
        s.advance(0.001)  # the world goes on, the program does not
    assert s.now() - start < 0.045


def test_pictures_hang_but_heartbeats_go_on():
    """A stuck mask must not stay on the wall just because the messages still come."""
    s, r = lit([standing("A", -1.0, -0.5)])
    r.engine.clock.due = lambda now: False
    assert goes_dark(s, r, 0.6) < 0.4


def test_person_who_comes_close():
    s, r = lit()
    s.people.append(walking("A", (1.8, 0.0), (0.4, 0.4), 1.2, start=s.now()))
    assert r.run_until(lambda: r.status.hold == "near", 2.5)
    assert not s.board.light or goes_dark(s, r, 0.05) < 0.05
    assert s.closest > 0.0


def test_person_at_the_key_steps_back():
    s, r = staff([walking("A", (0.0, 0.5), (0.0, 2.6), 0.0)])
    s.goal = (0.0, 0.0)
    s.board.key = "run"
    r.run_for(0.8)
    s.board.key = "arm"
    r.run_for(1.0)
    assert r.why_dark() == "armed, but somebody is within 0.6 m of the staff" and not s.board.light
    s.people = [standing("A", 0.0, -2.0)]
    assert r.run_until(lambda: s.board.light, 4.0)


def test_dark_on_request():
    s, r = lit()
    r.set_dark(True)
    assert goes_dark(s, r, 0.2) < 0.1
    assert r.why_dark() == "asked to be dark"
    r.set_dark(False)
    assert r.run_until(lambda: s.board.light, 3.0)


def test_fall():
    s, r = lit()
    s.board.falling = True
    s.board.lean_deg = 25.0
    assert goes_dark(s, r, 0.2) < 0.1


def test_key_back_to_run_ends_the_picture():
    s, r = lit()
    s.board.key = "run"
    assert goes_dark(s, r, 0.2) < 0.1


def test_key_to_off_stops_the_program():
    s, r = lit()
    s.board.key = "off"
    assert goes_dark(s, r, 0.2) < 0.1
    r.run_for(0.3)
    assert r.halting and r.status.state == "halt" and s.board.main_on  # still has power, to close its files
    s.advance(2.5)  # its last message said "halted", then silence
    assert not s.board.main_on
    r.run_for(1.0)
    assert r.why_dark() == "the interlock board does not answer"


# --- orders -------------------------------------------------------------------------------------------------

def test_head_turns_where_it_is_told():
    s, r = lit()
    point = (1.5, 2.8, 1.6)
    r.look_at(point)
    assert r.run_until(lambda: r.devices.gimbal.read().settled, 2.0)
    o, d = r.nominal.at(s.true_pose()).virtual_ray(640, 360)
    assert math.dist(r.engine.room.hit(o, d)[1], point) < 0.05
    with pytest.raises(ValueError):
        r.look_at((0.05, 0.0, 9.0))


def test_fast_turns_are_dark_but_no_fault():
    """The vision layer darkens the picture while the head turns fast. The board has to know, or it calls the
    missing scan a broken projector."""
    s, r = lit()
    for az in (0.0, math.pi / 2, -2.0):
        r.devices.gimbal.move(az, 0.0)
        r.run_for(1.2)
        assert r.status.fault == "NONE", r.status.fault
    assert "dark" in [e.kind for e in r.events]
    assert r.run_until(lambda: s.board.light, 2.0)


def test_beam_follows_a_gaze():
    s, r = lit([standing("A", -0.5, -1.0, looks_at=(2.5, 2.8, 1.5))])
    r.follow = 0
    r.run_for(1.5)
    assert abs(s.az - r.engine.aim_for((2.5, 2.8, 1.5))[0]) < math.radians(8)


# --- battery, heat, dock ------------------------------------------------------------------------------------

def test_charge_curve_is_its_own_inverse():
    for share in (0.0, 0.03, 0.2, 0.55, 0.99, 1.0):
        assert charge_from_volts(open_volts(share)) == pytest.approx(share, abs=1e-9)
    assert charge_from_volts(5.0) == 0.0 and charge_from_volts(20.0) == 1.0


def test_gauge_counts_an_hour_of_work():
    g, truth, amps = Gauge(share=0.9), 0.8, 1.8  # it starts out wrong by a tenth
    spent = 0.0
    for _ in range(3600):
        volts = open_volts(truth) - 0.06 * amps
        g.update(volts, amps, 1.0)
        spent += volts * amps / 3600
        truth -= volts * amps / 3600 / USABLE_WH
    assert g.used_wh == pytest.approx(spent, rel=1e-6)
    assert g.share == pytest.approx(truth, abs=0.03)
    assert g.hours_left() == pytest.approx((truth - 0.04) * USABLE_WH / (volts * amps), rel=0.08)


def test_gauge_counts_an_hour_of_charging():
    """Half full by its own count, 45% by the truth. In the dock 1 A more flows in than out."""
    g, truth = Gauge(share=0.5), 0.45
    for _ in range(3600):
        volts = open_volts(truth) + 0.06
        g.update(volts, -1.0, 1.0)
        truth += volts / 3600 / USABLE_WH
    assert g.charging and g.used_wh == 0.0 and g.hours_left() is None
    assert truth > 0.56 and g.share == pytest.approx(truth, abs=0.03)
    assert g.hours_to_full() == pytest.approx((1 - truth) * USABLE_WH / volts, rel=0.08)


def cool() -> dict[str, float | None]:
    return {name: 25.0 for name in LIMITS}


def manage(m: PowerManager, seconds: float, temps, volts=15.5, amps=1.8, dock=0.0, lean=0.2, start=0.0):
    n = round(seconds * 10)
    for k in range(n):
        m.update(start + k / 10, 0.1, temps, volts, amps, dock, lean)
    return m.orders


def test_cool_staff_works_at_full_speed():
    o = manage(PowerManager(), 5, cool())
    assert (o.brightness, o.detector_rate, o.laser, o.shut_down, o.reasons) == (1.0, 1.0, True, False, ())


@pytest.mark.parametrize("name", LIMITS)
def test_hot_part_means_less_work_then_none(name):
    m, limit = PowerManager(), LIMITS[name]
    warm = manage(m, 2, cool() | {name: 0.5 * (limit.easy + limit.full)})
    assert warm.laser and 0.6 < warm.brightness < 0.8 and warm.fan > 0.5
    hot = manage(m, 1, cool() | {name: limit.stop + 0.1}, start=2)
    assert not hot.laser and "too hot" in hot.reasons and not hot.shut_down
    assert not manage(m, 1, cool() | {name: limit.easy + 0.5}, start=3).laser  # not back before it has cooled down
    back = manage(m, 1, cool(), start=4)
    assert back.laser and back.brightness < 0.5  # and then slowly
    assert manage(m, 60, cool(), start=5).brightness == 1.0


def test_dead_thermometer_counts_as_heat():
    m = PowerManager()
    assert manage(m, 4, cool() | {"spine": None}).brightness == 1.0
    o = manage(m, 3, cool() | {"spine": None}, start=4)
    assert o.brightness == pytest.approx(0.4) and "spine: no temperature" in o.reasons


def test_empty_battery_stops_in_three_steps():
    m = PowerManager()
    for share, laser, down in ((0.14, True, False), (0.07, False, False), (0.03, False, True)):
        m.gauge.share = share
        o = manage(m, 0.1, cool(), volts=open_volts(share) - 0.1)
        assert (o.laser, o.shut_down) == (laser, down)
        assert any("battery" in r for r in o.reasons)
    m.gauge.share = 0.03  # on the dock an empty battery is no reason to stop
    assert not manage(m, 3, cool(), volts=open_volts(0.03), dock=16.8).shut_down


def test_dock_handshake():
    d = DockWatch()
    seen = []
    for k in range(120):
        t = k / 10
        volts = 16.8 if 2.0 <= t < 8.0 else 0.0
        state = d.update(t, volts, 0.5, 15.0)
        if not seen or seen[-1] is not state:
            seen.append(state)
    assert seen == [Dock.AWAY, Dock.LANDING, Dock.DOCKED, Dock.LIFTING, Dock.AWAY]


def test_full_means_that_the_current_has_fallen_too():
    d = DockWatch()
    for k in range(40):
        d.update(k / 10, 16.8, 0.5, 16.75, -1.2)
    assert d.state is Dock.DOCKED  # the charger alone lifts the voltage that far
    assert d.update(4.0, 16.8, 0.5, 16.75, -0.1) is Dock.FULL


def test_bouncing_contact_is_no_dock():
    d = DockWatch()
    for k in range(100):
        assert d.update(k / 10, 16.8 if k % 2 else 0.0, 0.5, 15.0) not in (Dock.DOCKED, Dock.FULL)


def test_a_leaning_staff_gets_more_time_to_settle():
    """Somebody may still be setting it down. But a dock on a sloping floor must not keep the picture dark for good."""
    d = DockWatch()
    seen = [d.update(k / 10, 16.8, 5.0, 15.0) for k in range(60)]
    assert seen[:49] == [Dock.LANDING] * 49 and seen[-1] is Dock.DOCKED


@pytest.mark.parametrize("lean", [0.2, 5.0])
def test_the_picture_stays_on_for_as_long_as_the_staff_charges(lean):
    """The owner's decision: no lockout of the laser while it is plugged in. An hour on the charger."""
    m = PowerManager()
    manage(m, 6, cool(), volts=15.6, amps=-2.0, dock=19.0, lean=lean)
    for start in range(6, 3606, 60):
        o = manage(m, 60, cool(), volts=15.6, amps=-2.0, dock=19.0, lean=lean, start=start)
        assert m.dock.state is Dock.DOCKED and m.gauge.charging
        assert o.laser and o.brightness == 1.0 and not o.reasons


def test_the_interlock_does_not_even_know_about_the_dock():
    assert not [name for name, _ in firmware.Inputs._fields_ if "dock" in name or "charg" in name]


def test_whole_staff_shuts_down_when_empty():
    s, r = lit()
    s.set_charge(0.02)
    r.power.gauge.share = 0.02
    assert goes_dark(s, r, 0.5) < 0.3
    r.run_for(0.3)
    assert r.halting and not r.lit and r.why_dark() == "shutting down"
    assert any("battery empty" in e.text for e in r.events)
    assert r.status.state == "halt" and s.board.key == "arm"
    s.advance(2.5)
    assert not s.board.main_on  # and nothing goes on emptying it


def test_whole_staff_waits_while_it_is_lifted_from_the_dock():
    s, r = staff()
    s.goal = (math.pi / 2, 0.0)
    s.set_charge(0.5)
    s.board.dock_volts = 16.8
    s.board.key = "run"
    r.run_for(2.2)
    assert r.power.dock.state is Dock.DOCKED
    assert r.status.pack_a < -0.5 and r.telemetry()["power"]["hours_to_full"] > 3
    s.board.key = "arm"
    assert r.run_until(lambda: s.board.light, 4.0)
    s.board.dock_volts = 0.0
    assert goes_dark(s, r, 0.5) < 0.3
    assert r.run_until(lambda: s.board.light, 5.0)
    assert r.power.dock.state is Dock.AWAY
