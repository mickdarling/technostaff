"""Eye tracking and the anti-projection mask."""

import json
import math
import random
from pathlib import Path

import pytest

from sim import antimap as a
from sim.demo import rounded
from sim.holodeck import CINEBEAM
from sim.staff import Projector, Staff, StaffParams, aim
from sim.vec import add, along, cross, dot, norm, scale, sub, unit
from tests.near import difference

REPORT = json.loads((Path(__file__).resolve().parent.parent / "docs/figures/holodeck.json").read_text())


def optics(proj=Projector(), az=0.0, el=0.0):
    return Staff(StaffParams(mirror_half_len=1.0, mirror_half_wid=1.0), proj).at(aim(az, el))


def in_front(o, distance, right=0.0, down=0.0):
    r, d, f = o.v_axes
    return add(o.v_origin, add(scale(f, distance), add(scale(r, right), scale(d, down))))


# --- the formula --------------------------------------------------------------------

def test_mask_radius_is_the_stated_sum():
    r = a.mask_radius(speed=2.0, loop=0.010, accel=10.0, sigma=1.5e-3, eye=8e-3)
    assert r == pytest.approx(0.008 + 0.020 + 0.0005 + 0.0045)


def test_prediction_removes_the_speed_term_only():
    loop, sigma = 0.016, 1.5e-3
    assert a.predicted_radius(loop, 10.0, sigma, speed_sigma=0.0) == pytest.approx(
        a.mask_radius(0.0, loop, 10.0, sigma))
    assert a.predicted_radius(loop, 30.0, sigma) < a.mask_radius(1.0, loop, 30.0, sigma)


def test_longest_loop_inverts_the_formula():
    for speed in (1.0, 2.5, 6.0):
        loop = a.loop_for_radius(a.HALF_PUPIL_GAP, speed)
        assert a.mask_radius(speed, loop) == pytest.approx(a.HALF_PUPIL_GAP)
        assert a.keyholes_merge(a.mask_radius(speed, loop * 1.01))


def test_camera_errors_grow_with_distance_and_range_hardly_matters():
    cam = a.EyeCamera()
    assert cam.sigma_3d(1.0) < cam.sigma_3d(3.0) < cam.sigma_3d(5.0)
    # Range is known 30 times worse than direction, yet adds little across the beam.
    assert cam.range_sigma(3.0) > 30 * cam.lateral_sigma(3.0)
    blind = a.EyeCamera(offset=0.0)
    assert cam.sigma_3d(3.0) < 1.02 * blind.sigma_3d(3.0)


# --- the mask, checked against real rays -------------------------------------------------

@pytest.mark.parametrize("proj", [
    Projector(width=160, height=90),
    Projector(width=120, height=160, fov_h=math.radians(100), fov_v=math.radians(110)),
], ids=["gen1", "wide"])
def test_spans_agree_with_a_ray_by_ray_check(proj):
    o, rng = optics(proj, 0.4, -0.2), random.Random(5)
    for _ in range(12):
        eye = in_front(o, rng.uniform(0.5, 4.0), rng.uniform(-2, 2), rng.uniform(-2, 2))
        radius = rng.uniform(0.02, 0.4)
        spans = list(a.keyhole_spans(o, [(eye, radius)]))
        for v in range(0, proj.height, 3):
            for u in range(0, proj.width, 2):
                origin, d = o.virtual_ray(u + 0.5, v + 0.5)
                rel = sub(eye, origin)
                reaches = dot(rel, d) > 0 and a.closest_approach(origin, d, eye) < radius
                if reaches:
                    assert a.spans_cover(spans, u + 0.5, v + 0.5), (u, v)


def test_mask_is_no_bigger_than_it_needs_to_be():
    o = optics()
    eye, radius = in_front(o, 2.0, 0.2, -0.1), 0.03
    pixels = sum(u1 - u0 for _, u0, u1 in a.keyhole_spans(o, [(eye, radius)]))
    disc = math.pi * (radius / 2.0 * o.proj.fx) ** 2
    assert disc < pixels < 1.15 * disc


def test_4k_keyholes_leave_everything_else_lit():
    o = optics(Projector(3840, 2160, CINEBEAM.fov_h, CINEBEAM.fov_v))
    eyes = [(in_front(o, 2.5, s * a.HALF_PUPIL_GAP), 0.022) for s in (-1, 1)]
    assert a.dark_share(o, eyes) < 0.002
    whole_head = a.dark_share(o, [(in_front(o, 2.5), 0.17)])
    assert whole_head > 20 * a.dark_share(o, eyes)
    spans = list(a.keyhole_spans(o, eyes))
    u, v, _ = o.project(in_front(o, 2.5))  # the bridge of the nose
    assert not a.spans_cover(spans, u, v)


def test_overlapping_keyholes_are_counted_once():
    o = optics()
    eye = (in_front(o, 2.0), 0.03)
    assert a.dark_share(o, [eye, eye]) == pytest.approx(a.dark_share(o, [eye]))


def test_eye_behind_the_lens_or_on_top_of_it():
    o = optics()
    assert list(a.keyhole_spans(o, [(in_front(o, -2.0), 0.03)])) == []
    assert a.dark_share(o, [(in_front(o, 0.01), 0.03)]) == 1.0


def test_an_eye_seen_in_a_mirror_is_masked_at_its_mirror_image():
    """Light that reflects into an eye left the lens heading for the eye's reflection."""
    o = optics()
    lens, eye = o.v_origin, in_front(o, 1.5, 0.9, 0.05)
    wall, normal = in_front(o, 3.0), scale(o.v_axes[2], -1.0)
    ghost = a.mirror_image(eye, wall, normal)
    d = unit(sub(ghost, lens))
    hit = along(lens, d, dot(sub(wall, lens), normal) / dot(d, normal))
    bounced = sub(d, scale(normal, 2 * dot(d, normal)))
    assert a.closest_approach(hit, bounced, eye) < 1e-9
    u, v, _ = o.project(ghost)
    assert a.spans_cover(list(a.keyhole_spans(o, [(ghost, 0.03)])), u, v)


# --- prediction -----------------------------------------------------------------------------

def test_filter_follows_constant_acceleration():
    f = a.EyeFilter(noise=1e-4)
    path = lambda t: (2.0 + 0.5 * t, 1.4 * t + 3.0 * t * t, 1.6)  # noqa: E731
    for k in range(80):
        f.update(k / 120, path(k / 120))
    now = 79 / 120
    assert math.dist(f.predict(now + 0.03), path(now + 0.03)) < 1e-3


def test_range_error_stays_on_the_line_of_sight():
    f, rng = a.EyeFilter(), random.Random(1)
    sight = unit((2.0, 1.0, 0.1))
    for k in range(100):
        f.update(k / 120, scale(sight, 2.5 + rng.gauss(0, 0.02)))
    p = f.predict(100 / 120 + 0.01)
    assert norm(cross(p, sight)) < 1e-9


def test_motion_is_as_fast_as_people_are():
    turn = a.HeadMotion(0.0, math.radians(780))
    speed, accel = a.peak_motion(turn, 2.0)
    assert 1.3 < speed < 1.5 and 25 < accel < 35  # about 3 g, as measured for running
    speed, accel = a.peak_motion(a.HeadMotion(6.0, 0.0), 4.0)
    assert speed == pytest.approx(6.0, abs=0.05) and accel < 12


def test_walk_never_jumps():
    m = a.HeadMotion(2.5, math.radians(200), phase=0.3)
    path = [m.eye(0.001 * k, 1.0) for k in range(6000)]
    assert max(math.dist(p, q) for p, q in zip(path, path[1:])) < 0.004


# --- hit rate ----------------------------------------------------------------------------------

def rate(hz, latency, name="walking, glancing about", **options):
    trials = a.scenario_trials(name, hz, latency, 3, **options)
    return sum(map(a.hit_rate, trials)) / len(trials)


def test_faster_and_earlier_is_safer():
    assert rate(30, 0.02) > rate(60, 0.02) > rate(240, 0.02)
    assert rate(60, 0.03) > rate(60, 0.01)


def test_prediction_beats_chasing():
    assert rate(120, 0.015, predict=False) > 0.2
    assert rate(120, 0.015, predict=True) < 0.002


def test_bigger_keyhole_is_safer():
    assert rate(60, 0.03, radius=0.06) < rate(60, 0.03, radius=0.03) < rate(60, 0.03, radius=0.02)


def test_trials_repeat_exactly():
    trial = a.scenario_trials("running", 120, 0.015, 1)[0]
    assert a.eye_errors(trial) == a.eye_errors(trial)


# --- policy: a keyhole is earned, doubt means the whole head ---------------------------------------

def test_keyholes_need_proof_and_vanish_with_doubt():
    p = a.MaskPolicy()
    assert p.choose(0.00, [0.0, 0.0], [0, 0]) == "head"
    assert p.choose(0.05, [0.05, 0.05], [0, 0]) == "head"
    assert p.choose(0.11, [0.11, 0.11], [0, 0]) == "eyes"
    assert p.choose(0.12, [0.09, 0.12], [0, 0]) == "head"  # one eye 30 ms old
    assert p.choose(0.13, [0.13, 0.13], [0, 0]) == "head"  # and trust starts again
    assert p.choose(0.24, [0.24, 0.24], [0, 0]) == "eyes"


@pytest.mark.parametrize("seen, surprise", [([0.5], [0]), ([], []), ([0.5, 0.5], [0, 0.05]), ([0.6, 0.6], [0, 0])],
                         ids=["one eye", "no eyes", "jumped", "from the future"])
def test_any_doubt_masks_the_head(seen, surprise):
    p = a.MaskPolicy(_good_since=0.0)
    assert p.choose(0.5, seen, surprise) == "head"


# --- faults ------------------------------------------------------------------------------------------

def test_cut_sets_on_a_known_tree():
    tree = a.Gate("any", (a.Gate("all", ("x", "y")), "z", a.Gate("all", ("z", "w"))))
    assert a.cut_sets(tree) == {frozenset("xy"), frozenset("z")}


def test_only_the_tracker_design_fails_on_a_single_fault():
    smallest = {d: min(map(len, a.cut_sets(a.fault_tree(d)))) for d in ("filtered", "tracker", "rated")}
    assert smallest == {"filtered": 2, "tracker": 1, "rated": 2}
    singles = [s for s in a.cut_sets(a.fault_tree("tracker")) if len(s) == 1]
    assert len(singles) == 5
    # In the design that is safe without vision, no fault of the tracker is enough even with one other fault.
    vision = set(a.TRACKER_MISSES.inputs)
    assert all(len(s) >= 3 for s in a.cut_sets(a.fault_tree("filtered")) if s & vision)
    assert not any(s & vision for s in a.cut_sets(a.fault_tree("rated")))


def test_cameras_are_far_too_slow_for_a_stalled_beam():
    from sim.eyesafety import RasterBeam

    fastest = min(sum(stages.values()) for stages in a.LOOPS_MS.values()) / 1e3
    assert fastest > 1000 * RasterBeam().stalled_time_to_limit()


# --- the committed study -------------------------------------------------------------------------------

def test_committed_closed_form_matches_the_code():
    committed = {k: v for k, v in REPORT["antimap"].items() if k != "mask_share"}
    assert difference(committed, json.loads(json.dumps(rounded(a.closed_form())))) is None


def test_committed_study_can_be_repeated(pool):
    label = ("sweep", True, 60, 0.030)
    trials = next(t for name, t in a.study_jobs(12) if name == label)
    value = sum(pool.map(a.hit_rate, trials, chunksize=4)) / len(trials)
    assert REPORT["study"]["sweep"]["predicted"]["60 Hz"]["30 ms"] == rounded(value)


def test_committed_study_supports_the_document():
    sweep = REPORT["study"]["sweep"]
    for kind in sweep.values():
        for line in kind.values():
            values = list(line.values())
            assert values == sorted(values)  # later light is never safer
    assert sweep["predicted"]["120 Hz"]["10 ms"] < 1e-4 < sweep["no prediction"]["120 Hz"]["10 ms"]
    needed = REPORT["study"]["radius_for_99.9_percent_mm"]
    assert needed["Bought parts, 1080p at 240 Hz"] < 1e3 * a.HALF_PUPIL_GAP < needed["Bought parts, 4K at 60 Hz"]


def test_fast_run_writes_everything(tmp_path):
    from sim.holodeck_figures import run

    assert run(str(tmp_path), fast=True) == 0
    names = {p.name for p in tmp_path.iterdir()}
    assert {"holodeck.json", "holodeck_ppd.svg", "holodeck_coverage.svg", "holodeck_crown.svg",
            "antimap_mask.svg", "antimap_budget.svg", "antimap_hit_rate.svg"} == names
    shares = json.loads((tmp_path / "holodeck.json").read_text())["antimap"]["mask_share"]
    assert shares["none"] == 0 < shares["eyes"] < shares["head"] / 10
