"""A mirror that steers a projector, and the interlock that looks after it."""

import math
import random
import re
from dataclasses import replace
from pathlib import Path

import pytest

from hardware.electrical.interlock_logic import MIRROR_FAULTS
from mapping import foveated_renderer as m
from mapping.mirror_window import (
    Promises,
    Watch,
    Window,
    clearance,
    turn_of_light,
    widest,
    window_for,
)
from mapping.scene import blank
from runtime import firmware, link
from runtime import mirror_watch as watch
from runtime.cli import main
from sim import foveated_projection as f
from sim.parallax import FRONT
from sim.vec import add, dot, norm, scale, sub, unit

ROOT = Path(__file__).resolve().parent.parent
DEGREE = watch.DEGREE
RIG = f.tripod_rig()
RIG = replace(RIG, mirror=replace(RIG.mirror, speed=math.radians(2000.0), settle=0.005))  # not a hobby servo
README = (ROOT / "firmware/interlock_mcu/README.md").read_text()
PAGE = (ROOT / "docs/FOVEATED_PROJECTION.md").read_text()
HARNESS = (ROOT / "docs/ELECTRICAL_AND_HARNESS.md").read_text()


# --- windows ----------------------------------------------------------------------------------------------------

def test_two_windows_share_what_both_allow():
    a, b = Window((0.0, 0.0), (0.2, 0.1)), Window((0.3, 0.05), (0.2, 0.3))
    both = a.also(b)
    assert both.at == pytest.approx((0.15, 0.0)) and both.half == pytest.approx((0.05, 0.1))
    rng = random.Random(1)
    for _ in range(300):
        turn = rng.uniform(-0.5, 0.7), rng.uniform(-0.5, 0.7)
        assert both.holds(turn) == (a.holds(turn) and b.holds(turn))
    assert a.also(Window((0.5, 0.0), (0.2, 0.1))) is None


def test_a_window_covers_the_way_before_and_after_its_picture():
    w = Watch(margin=0.01, beyond=0.02, ahead=0.01, lead=0.005)
    got = window_for(lambda t: (t, -2 * t), 1.0, 1.02, w)
    assert got.at[0] - got.half[0] == pytest.approx(0.99 - 0.01) and got.at[0] + got.half[0] == pytest.approx(1.045)
    assert got.half[1] == pytest.approx(2 * 0.0225 + 0.01) and got.outside((1.045 + 0.1, -2.0)) == pytest.approx(0.1)


def test_while_one_picture_replaces_another_both_have_to_be_good():
    p = Promises(Watch(0.0, 0.0, ahead=0.008, lead=0.004))
    a, b = Window((0.0, 0.0), (0.1, 0.1)), Window((0.1, 0.0), (0.1, 0.1))
    assert p.at(0.0) is None  # nothing promised, no light
    p.show(0.0, 0.016, a)
    p.show(0.016, 0.032, b)
    assert p.at(0.004) == a and p.at(0.030) == b
    assert p.at(0.010) == a.also(b)
    p.show(0.016, 0.032, Window((1.0, 0.0), (0.1, 0.1)))
    assert p.at(0.012) is None


def test_a_window_never_grows_on_its_way_to_the_board():
    rng = random.Random(3)
    for _ in range(500):
        w = Window((rng.uniform(-3.2, 3.2), rng.uniform(-3.2, 3.2)), (rng.uniform(0, 0.3), rng.uniform(0, 0.3)))
        a, h, b, k = link.window_counts(w)
        for at, half, want, size in ((a, h, w.at[0], w.half[0]), (b, k, w.at[1], w.half[1])):
            shift = abs(math.remainder(at / link.COUNT - want, 2 * math.pi))
            assert 0 <= at < 65536 and shift + half / link.COUNT <= size + 1e-9 or half == 0
    assert link.window_counts(Window((0.0, 0.0), (math.pi, 9.0)))[1::2] == (link.ANYWHERE,) * 2


def lowest(ray, eye):
    """Distance from an eye to a ray of light."""
    start, way = ray
    rel = sub(eye, start)
    return norm(sub(rel, scale(way, max(0.0, dot(rel, way)))))


def test_no_turn_smaller_than_the_clearance_brings_the_light_to_an_eye():
    """The rule behind every window, on mirrors, eyes and turns drawn at random. All of the picture is followed."""
    rng = random.Random(5)
    narrow = RIG.narrow.scaled(8, 5)
    tried = close = 0
    for _ in range(3000):
        mirror = replace(RIG.mirror, offset=rng.uniform(0.0, 0.01), skew=(rng.uniform(-0.05, 0.05), 0.0))
        home = rng.uniform(-0.3, 0.3), rng.uniform(-0.2, 0.2)
        way = unit(tuple(rng.gauss(0.0, 1.0) for _ in range(3)))
        eye, radius = add(mirror.pivot, scale(way, rng.uniform(0.4, 5.0))), 0.1
        beam = mirror.mirrored(narrow, *home)
        corners = [beam.ray(*c) for c in ((0.0, 0.0), (8.0, 0.0), (8.0, 5.0), (0.0, 5.0))]
        free = clearance(corners, beam.origin, [(eye, radius)], mirror.pivot, mirror.offset)
        limit = Watch(0.0, 0.0, 0.0, 0.0)
        by = rng.uniform(0.0, 0.4), rng.uniform(0.0, 0.4)
        size = turn_of_light(by, limit, mirror.skew)
        if free == 0.0:
            continue
        by = by[0] * 0.999 * free / size, by[1] * 0.999 * free / size  # as far as the rule allows
        if max(by) > 0.45:
            continue
        tried += 1
        there = [h + rng.choice((-1, 1)) * b for h, b in zip(home, by)]
        turned = mirror.mirrored(narrow, *there)
        # The light starts on the glass, so an eye behind it is not in its way.
        gaps = []
        for i in range(9):
            for j in range(6):
                ray = turned.ray(float(i), float(j))
                start = add(turned.origin, scale(ray, dot(sub(mirror.pivot, turned.origin), ray)))
                gaps.append(lowest((start, ray), eye))
        assert min(gaps) >= radius - 1e-9
        close += min(gaps) < 3 * radius
    assert tried > 1000 and close > 10  # and the rule is not far too careful


def test_a_window_grows_until_the_light_could_reach_somebody():
    limit = Watch(0.0, 2.5 * DEGREE, 0.0, 0.0)
    w = Window((0.1, 0.2), (3.0 * DEGREE, 2.0 * DEGREE))
    for free in (18.0, 25.0, 60.0):
        got = widest(w, free * DEGREE, limit)
        assert got.at == w.at and free * DEGREE - 0.1 * DEGREE < turn_of_light(got.half, limit) < free * DEGREE
        assert got.half[0] - got.half[1] == pytest.approx(1.0 * DEGREE)
    assert widest(w, math.pi, limit).half == (limit.most, limit.most)
    assert widest(w, 14.0 * DEGREE, limit) is None and widest(w, 0.0, limit) is None


# --- the pictures -----------------------------------------------------------------------------------------------

def drawn(**options):
    return m.FoveatedRenderer(RIG, blank(FRONT, (186, 186, 186)), core=math.radians(3.5), wide_size=(48, 27),
                              narrow_size=(80, 45), watch=watch.WATCH, backend="python", **options)


def aimed(x, y):
    return m.Aim(FRONT.point(x, y), 0.0, 0.0, "test")


def settled(r, at, eyes, begin=1.0, frames=12):
    """The last of several pictures for the same spot: the glass has arrived, and nothing older is in the light."""
    return [r.frame(begin + k / 60, f.VIEWER, aimed(*at), eyes) for k in range(frames)][-1]


def test_with_nobody_near_the_glass_has_all_the_room_the_board_accepts():
    frame = settled(drawn(), (2.1, 1.3), [])
    assert frame.patch.strength > 0.0 and frame.window.half == pytest.approx((watch.WATCH.most,) * 2)
    assert watch.WATCH.most * link.COUNT < firmware.settings()["mirror_wide"]["usual"]


def test_somebody_behind_the_staff_does_not_hold_the_glass_back():
    """The usual case: whoever looks at the wall stands on the other side. So the time to a sharp picture stays what
    section 6 of the page says."""
    r = drawn()
    frame = settled(r, (2.1, 1.3), [(f.VIEWER, 0.1)])
    assert frame.patch.strength > 0.0 and min(frame.window.half) > 15.0 * DEGREE
    r.frame(2.0, f.VIEWER, aimed(2.1, 1.3), [(f.VIEWER, 0.1)])
    r.frame(2.0 + 1 / 60, f.VIEWER, aimed(2.5, 1.2), [(f.VIEWER, 0.1)])
    assert r.drive.began == pytest.approx(2.0 + 1 / 60)


def in_front(x, y, away):
    """An eye between the mirror and a spot on the wall."""
    spot = FRONT.point(x, y)
    return add(spot, scale(unit(sub(RIG.mirror.pivot, spot)), away))


def test_somebody_in_the_light_or_near_it_ends_the_sharp_picture_and_only_that():
    r = drawn()
    eyes = [(in_front(2.1, 1.3, 0.8), 0.1)]
    frame = r.frame(1.0, f.VIEWER, aimed(2.1, 1.3), eyes)
    assert not any(frame.narrow.data) and frame.patch.strength == 0.0
    # The wide picture is whole again apart from the eye's own dark spot: no hole where the patch was.
    alone = m.FoveatedRenderer(RIG, r.scene, wide_size=(48, 27), narrow_size=(80, 45), backend="python").frame(
        1.0, f.VIEWER, None, eyes)
    assert frame.wide.data == alone.wide.data
    # A step aside is not enough: the glass might turn before the light is off.
    beside = [(in_front(2.1 + 0.9, 1.3, 0.8), 0.1)]
    assert not any(r.frame(2.0, f.VIEWER, aimed(2.1, 1.3), beside).narrow.data)


def test_a_glass_that_may_not_jump_at_once_waits_for_the_picture_that_knows():
    r = drawn()
    eyes = [(in_front(4.3, 0.4, 0.3), 0.1)]
    frame = settled(r, (0.9, 1.6), eyes)
    assert frame.patch.strength > 0.0 and min(frame.window.half) < watch.WATCH.most
    before = r.drive.at(1.5)
    r.frame(1.5, f.VIEWER, aimed(2.9, 1.0), eyes)
    wait = r.lag + watch.WATCH.wait
    assert r.drive.began == pytest.approx(1.5 + wait) and r.drive.at(1.5 + 0.9 * wait) == before


def test_no_eye_is_lit_wherever_the_glass_may_be():
    """The whole promise, end to end: a window, any glass inside it or a little beyond, and all of the picture."""
    rng = random.Random(8)
    lit = 0
    for _ in range(24):
        eyes = [(in_front(rng.uniform(0.0, 4.5), rng.uniform(0.2, 2.3), rng.uniform(0.2, 1.5)), 0.1), (f.VIEWER, 0.1)]
        at = rng.uniform(0.6, 3.9), rng.uniform(0.6, 1.9)
        frame = settled(drawn(), at, eyes)
        if not any(frame.narrow.data):
            continue
        lit += 1
        narrow = RIG.narrow.scaled(80, 45)
        for _ in range(8):
            turn = tuple(a + rng.uniform(-1, 1) * (h + watch.WATCH.beyond) for a, h in zip(frame.window.at,
                                                                                         frame.window.half))
            seen = RIG.mirror.mirrored(narrow, *turn)
            for eye, _ in eyes:
                spot = seen.pixel(eye)
                assert spot is None or not (0 <= spot[0] < 80 and 0 <= spot[1] < 45)
    assert lit > 5


def test_a_glass_under_way_keeps_to_its_way_until_the_next_order_counts():
    drive = m.MirrorDrive(RIG.mirror)
    drive.send(0.0, 0.2, 0.0)
    way = [drive.at(0.0005 * k) for k in range(20)]
    drive.send(0.002, -0.1, 0.1, wait=0.03)
    drive.send(0.004, -0.2, 0.1, wait=0.03)
    assert [drive.at(0.0005 * k) for k in range(20)] == way
    assert drive.at(0.0335) == pytest.approx(drive.at(0.034), abs=0.05) and drive.at(1.0) == pytest.approx((-0.2, 0.1))


# --- the board's program -----------------------------------------------------------------------------------------

@pytest.mark.parametrize("name", MIRROR_FAULTS)
def test_every_broken_mirror_is_dark_in_time(name):
    """The table in hardware/electrical/interlock_logic.py, with the real program and the glass at its worst moments."""
    v = watch.verdict(name, 8)
    assert v.named and set(v.named) <= set(MIRROR_FAULTS[name].named)
    assert v.furthest <= watch.WATCH.beyond and v.slowest <= 0.012


def test_a_sound_mirror_keeps_its_light():
    assert watch.quiet(20.0) == ""


def test_named_faults_and_their_words():
    faults = firmware.faults()
    for fault in MIRROR_FAULTS.values():
        assert set(fault.named) <= set(faults) and "glass" in fault.seen_by or "window" in fault.seen_by
        assert "motor" not in fault.seen_by and "drive" not in fault.seen_by  # never the drive's own sensor


@pytest.mark.parametrize("fault,part", [("MIRROR_SILENT", "mirror sensors silent"),
                                        ("MIRROR_SILENT", "one mirror sensor in error"),
                                        ("MIRROR_SILENT", "mirror message repeated"),
                                        ("MIRROR_FROZEN", "mirror sensors frozen")])
def test_a_dead_sensor_is_found_in_time_even_if_nothing_moves(fault, part):
    bench = watch.Bench(4).lit()
    bench.plan.jumps = [(0.0, (0.0, 0.0), (0.0, 0.0))]
    bench.tick(100)
    bench.board.break_part(part)
    took = bench.until(lambda b: not b.program.out.solid, 1000)
    assert bench.board.program.fault == fault and took <= firmware.faults()[fault]["limit_ms"]


def test_the_glass_out_of_its_window_is_dark_within_three_milliseconds():
    for seed in range(12):
        bench = watch.Bench(seed).lit()
        bench.plan.jumps = [(0.0, (0.0, 0.0), (0.0, 0.0))]
        bench.tick(100)
        bench.since = bench.now + seed / 12000
        bench.way = lambda t: (0.0, 4.0 * DEGREE)
        took = bench.until(lambda b: not b.program.out.solid, 50)
        assert bench.board.program.fault == "MIRROR" and took <= firmware.faults()["MIRROR"]["limit_ms"]


def test_no_light_before_the_mirror_has_been_seen_to_turn():
    bench = watch.Bench(2)
    bench.sweeps = False
    bench.board.key = "arm"
    bench.tick(3000)
    s = bench.board.status
    assert s.state == "safe" and s.hold == "mirror" and s.outs["waiting"] and bench.board.laser_v < 0.1
    bench.sweeps = True
    assert bench.until(lambda b: b.program.state == "lit", 4000) is not None


@pytest.mark.parametrize("wrong", [lambda a, b: (b, a), lambda a, b: (-a, b), lambda a, b: (a, 0.5 * b),
                                   lambda a, b: (a, 0.0)], ids=["swapped", "runs backwards", "slips", "loose"])
def test_a_sensor_that_does_not_follow_the_glass_is_found_before_any_light(wrong):
    bench = watch.Bench(2)
    bench.board.glass = lambda t: wrong(*bench.truth(t))
    bench.board.key = "arm"
    for _ in range(5000):
        bench.tick()
        assert bench.board.laser_v < 0.1
    assert bench.board.program.state == "safe"


def test_every_arming_needs_its_own_swing():
    bench = watch.Bench(2).lit()
    bench.board.key = "run"
    bench.tick(400)
    bench.sweeps, bench.plan, bench.swept = False, None, -1.0
    bench.board.key = "arm"
    bench.tick(2000)
    assert bench.board.program.hold == "mirror" and bench.board.program.state == "safe"


def bare(**changed):
    lock = firmware.Interlock(seed=7, mirror_axes=2, **changed)
    i = lock.inputs
    i.key_run = i.cover_ok = i.filter_ok = i.relay_nc = 1
    i.az, i.pack_mv, i.battery_dc, i.head_dc, i.node_mm = 4096, 15000, 240, 250, 2500
    i.mirror_good, i.beat_window = 3, 1
    return lock


def step(lock, turn=(0, 0), at=(0, 0), half=(300, 300), **fixed):
    i = lock.inputs
    i.now_ms += 1
    i.motion_new = i.power_new = i.node_new = i.beat_new = i.mirror_new = 1
    i.ax = i.gx = i.now_ms % 5
    i.mask_seq = i.now_ms // 16 & 0xFFFF
    i.beat_answer = firmware.answer(lock.out.challenge, i.mask_seq)
    i.mirror_count = i.now_ms & 0xFF
    for k in range(2):
        i.mirror_turn[k], i.window_at[k], i.window_half[k] = turn[k] & 0xFFFF, at[k] & 0xFFFF, half[k]
    for name, value in fixed.items():
        setattr(i, name, value)
    lock.step()


def test_angles_wrap():
    """The glass's zero may lie anywhere on the sensor's circle, so also in the middle of a window."""
    lock = bare()
    for n in range(400):
        step(lock, (65500 + n % 80, 30 - n % 60), (65530, 10))
    assert lock.fault == "NONE"
    step(lock, (400, 0), (65530, 10))
    assert lock.fault == "MIRROR"


def test_a_fast_glass_counts_as_outside_before_it_is():
    def trip(lead):
        lock = bare(mirror_lead_ms=lead)
        for n in range(300):
            step(lock, (n % 3, 0))
        turn = 0
        while lock.fault == "NONE":
            turn += 60  # a third of a degree in a millisecond
            step(lock, (turn, 0))
        return turn

    assert trip(0) == 360 and trip(4) == 120


def test_a_window_as_wide_as_everything_gets_no_light():
    wide = firmware.settings()["mirror_wide"]["usual"]
    for half, hold in ((wide, "none"), (wide + 1, "mirror"), (link.ANYWHERE, "mirror")):
        lock = bare()
        for n in range(3000):  # led to and fro in a narrow window first
            swing = abs(n % 800 - 400) * 4
            step(lock, (swing, swing + n % 2), (swing, swing))
        for n in range(700):
            step(lock, (n % 3, n % 2), half=(half, 300))
        assert lock.hold == hold, half


@pytest.mark.parametrize("axes,told", [(0, True), (2, False)])
def test_both_sides_have_to_know_of_the_mirror(axes, told):
    """A board without one that hears of a mirror, or the other way round: silence, so no light."""
    program = firmware.Program(1, axes)
    p = program.pins
    p.key_run = p.cover_ok = p.filter_ok = p.relay_nc = 1
    window = Window((0.0, 0.0), (0.1, 0.1)) if told else None
    for n in range(1, 300):
        beat = link.heartbeat(n, program.out.challenge, n // 16, 0.03, window=window)
        p.motion_new, p.az, p.gx, p.ax, p.power_new, p.pack_mv = 1, 4096, n % 7, n % 5, 1, 15000
        p.battery_dc = p.head_dc = 250
        program.tick(n, beat, link.distances(n, 8, 2.0) + link.mirror(n, (0.001 * (n % 2), 0.001 * (n % 2))))
    assert program.fault == "HEARTBEAT"


# --- the page ---------------------------------------------------------------------------------------------------

def test_what_a_fast_mirror_costs():
    """A glass that turns in half the time needs more than twice the distance from every eye."""
    fast, usual = (watch.darkness(j) for j in (0.010, watch.JUMP))
    assert fast[1] > 4.0 * DEGREE and usual[1] < watch.WATCH.beyond and usual[0] <= watch.WATCH.margin
    room = {ms: float(re.search(rf"\| {ms} ms \| (\d+)° \|", PAGE)[1]) for ms in (10, 15, 20, 30)}
    assert room[10] > 2.0 * room[20] and sorted(room.values(), reverse=True) == list(room.values())
    for ms, got in ((10, fast), (20, usual)):  # the page has the worst of 200 tries, so a few give a little less
        assert room[ms] - 5.0 < math.degrees(watch.around_an_eye(*got)) < room[ms] + 0.5


def test_the_command_prints_the_table(capsys):
    assert main(["mirror-watch", "--tries", "1"]) == 0
    out = capsys.readouterr().out
    assert all(name in out for name in MIRROR_FAULTS) and "within 14 degrees" in out


def test_the_pages_quote_the_numbers():
    s = firmware.settings()
    assert f"looks {s['mirror_lead_ms']['usual']} ms ahead" in README
    assert f"swings in the dark,** {s['mirror_swing']['usual'] / 182:.0f}°" in README
    for page in (README, PAGE):
        assert f"{watch.WATCH.beyond / DEGREE:.1f}° are kept free for that" in page
    assert "mirror-watch" in README
    away = math.degrees(watch.around_an_eye(watch.WATCH.margin, watch.WATCH.beyond))
    assert f"within {away:.0f}° of its light" in PAGE
    assert "nine ways" in README and "nine ways" in PAGE and len(MIRROR_FAULTS) == 9
    for name, fault in MIRROR_FAULTS.items():
        assert any(fault.text in line and f"`{fault.named[0]}`" in line for line in HARNESS.splitlines()), name
