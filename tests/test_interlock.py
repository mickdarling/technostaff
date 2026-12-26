"""Blanking zones, the interlock state machine, and closed-loop walk-throughs."""

import math
import random
from dataclasses import replace

import pytest

from sim.interlock import (
    Detection,
    Detector,
    Inputs,
    Interlock,
    SafetyConfig,
    State,
    Walk,
    Zone,
    blank_mask,
    exclusion_zone,
    simulate,
)
from sim.staff import RingCamera, Staff, StaffParams, aim, upright
from sim.trades import VISION_LATENCY_MS
from sim.vec import along, segment_distance

CFG = SafetyConfig()
BASE = upright((2.6, 2.2))
OPTICS = Staff(StaffParams()).at(aim(0.0, 0.0))  # beam along +x, at eye level
DT = 1 / 60


def seen(now, rng=2.0, person=0, y=0.0):
    return Detection(person, (2.6, 2.2, 1.42), (math.cos(y), math.sin(y), 0.0), rng, now)


def running(interlock=None, until=1.0):
    """An interlock that has been armed and has seen an empty room for a while."""
    lock = interlock or Interlock()
    lock.arm()
    cmd = None
    for n in range(round(until / DT) + 1):
        cmd = lock.update(Inputs(n * DT, n * DT))
    return lock, cmd, until


# --- state machine ------------------------------------------------------------------

def test_starts_dark_and_needs_arming():
    lock = Interlock()
    assert not lock.update(Inputs(0.0, 0.0)).beam_on
    assert lock.state is State.OFF


def test_light_only_after_a_clear_interval():
    lock = Interlock()
    lock.arm()
    on_at = next(n * DT for n in range(200) if lock.update(Inputs(n * DT, n * DT)).beam_on)
    assert on_at == pytest.approx(CFG.clear_time, abs=2 * DT)


@pytest.mark.parametrize("fault", [
    {"estop": True}, {"module_ok": False}, {"shroud_closed": False},
    {"lean": math.radians(15)}, {"temperature": 75.0},
])
def test_faults_cut_the_beam_at_once_and_latch(fault):
    lock, cmd, t = running()
    assert cmd.beam_on
    assert not lock.update(Inputs(t + DT, t + DT, **fault)).beam_on
    for n in range(2, 300):  # fault gone, still dark
        assert not lock.update(Inputs(t + n * DT, t + n * DT)).beam_on
    assert lock.state is State.FAULT
    lock.arm()
    later = t + 6
    states = [lock.update(Inputs(later + n * DT, later + n * DT)).beam_on for n in range(60)]
    assert not states[0] and states[-1]


@pytest.mark.parametrize("cause, reason", [
    ({"detector_time": 0.80}, "vision stale"),
    ({"detector_time": 9.0}, "vision clock error"),
    ({"nearest_tof": 0.4}, "proximity sensor"),
    ({"slew": math.radians(200)}, "mirror slewing"),
    ({"detections": (seen(1.0, rng=0.5),)}, "person too close"),
])
def test_holds_go_dark_then_recover(cause, reason):
    lock, _, t = running()
    inputs = replace(Inputs(t + DT, t + DT), **cause)
    cmd = lock.update(inputs)
    assert (cmd.beam_on, cmd.state, cmd.reason) == (False, State.HOLD, reason)


def test_hold_recovers_without_a_human():
    lock, _, t = running()
    lock.update(Inputs(t + DT, t + DT, slew=9.0))
    results = [lock.update(Inputs(t + n * DT, t + n * DT)).beam_on for n in range(2, 60)]
    assert not results[0] and results[-1]


def test_vanished_person_first_grows_a_zone_then_blacks_out():
    lock, _, t = running()
    first = lock.update(Inputs(t, t, (seen(t),)))
    later = lock.update(Inputs(t + 0.3, t + 0.3))
    assert first.beam_on and later.beam_on
    assert later.zones[0].radius == pytest.approx(first.zones[0].radius + 0.3 * CFG.max_head_speed)
    gone = lock.update(Inputs(t + 0.5, t + 0.5))
    assert not gone.beam_on and gone.reason == "person lost"


def test_late_results_never_overwrite_newer_ones():
    lock, _, t = running()
    lock.update(Inputs(t, t, (seen(t, y=0.5),)))
    cmd = lock.update(Inputs(t + DT, t, (seen(t - 0.1, y=-0.5),)))
    assert cmd.zones[0].near[1] > BASE.t[1]


# --- geometry -----------------------------------------------------------------------

def test_zone_grows_with_age():
    d = seen(0.0)
    young, old = exclusion_zone(d, 0.05, DT, CFG), exclusion_zone(d, 0.15, DT, CFG)
    assert old.radius - young.radius == pytest.approx(0.1 * CFG.max_head_speed)


def test_zone_contains_every_head_the_noise_model_allows():
    rng, ring = random.Random(3), RingCamera()
    detector = Detector(ring, BASE, rng, miss_rate=0.0)
    for _ in range(500):
        head = (rng.uniform(3.6, 5.8), rng.uniform(0.3, 4.7), rng.uniform(1.0, 1.9))
        (det,) = detector.look([head], 0.0)
        zone = exclusion_zone(det, 0.0, 0.0, CFG)
        assert segment_distance(head, head, zone.near, zone.far) + CFG.head_radius < zone.radius


def test_no_corner_of_a_lit_tile_enters_a_zone():
    zone = Zone((4.4, 2.3, 1.6), (5.2, 2.35, 1.62), 0.3)
    cols, rows = 32, 18
    mask = blank_mask(OPTICS, BASE, (zone,), cols=cols, rows=rows)
    assert 0 < sum(mask) < len(mask)
    for j in range(rows):
        for i in range(cols):
            if mask[j * cols + i]:
                continue
            for du, dv in ((0.01, 0.01), (0.99, 0.01), (0.01, 0.99), (0.99, 0.99)):
                ray = OPTICS.trace((i + du) * 1280 / cols, (j + dv) * 720 / rows)
                if ray is None:
                    continue
                a = BASE.point(ray[0])
                assert not zone.blocks(a, along(a, BASE.dir(ray[1]), 8.0))


def test_simulated_latency_is_no_kinder_than_the_budget():
    """Detector, wait for a video frame, and the module's own frame buffer."""
    simulated = Detector.latency + 2 * DT
    assert simulated >= sum(VISION_LATENCY_MS.values()) / 1e3
    assert CFG.stale_after > simulated


# --- closed loop --------------------------------------------------------------------

def walk_through(seed, cfg=CFG, speed=2.0, walks=None, **detector):
    rng = random.Random(seed)
    if walks is None:
        x, h = rng.uniform(3.8, 5.4), rng.uniform(1.45, 1.80)
        walks = [Walk(((x, -0.4, h), (x + rng.uniform(-0.4, 0.4), 4.8, h)), speed)]
    lock = Interlock(cfg)
    lock.arm()
    eyes = Detector(RingCamera(), BASE, rng, **detector)
    return simulate(OPTICS, BASE, walks, eyes, lock, duration=3.0)


@pytest.mark.parametrize("seed", range(6))
def test_nobody_walking_through_the_beam_is_lit(seed):
    run = walk_through(seed)
    assert run.unprotected_rays > 200  # they really did cross it
    assert run.lit_head_rays == 0
    assert min(run.clearance) > 0.0


def test_still_projects_around_people():
    """Safe because it is always dark would be cheating."""
    run = walk_through(1)
    lit = [b for b, s in zip(run.blanked, run.states) if s == "emit"]
    assert len(lit) > 0.6 * len(run.states)
    assert sum(lit) / len(lit) < 0.6


def test_two_people_at_once():
    walks = [Walk(((4.0, 0.2, 1.6), (4.0, 4.6, 1.6)), 1.5),
             Walk(((5.2, 4.4, 1.7), (5.2, 0.4, 1.7)), 1.2)]
    run = walk_through(9, walks=walks)
    assert run.unprotected_rays > 400
    assert run.lit_head_rays == 0


def test_heavy_dropouts_are_survivable():
    run = walk_through(2, miss_rate=0.35)
    assert run.lit_head_rays == 0


def test_a_blind_detector_would_be_caught_only_by_other_layers():
    """Vision alone cannot protect someone it never saw. This is why the beam
    itself must be Class 2 and why proximity sensing is independent."""
    run = walk_through(1, miss_rate=1.0)
    assert run.lit_head_rays > 0


def test_ignoring_latency_would_light_faces():
    """Negative control: the motion term in the zone is doing real work."""
    naive = replace(CFG, max_head_speed=0.0, shoulder_margin=0.0, range_error=0.05, sigmas=0.0)
    hits = sum(walk_through(s, cfg=naive).lit_head_rays for s in range(3))
    assert hits > 0
