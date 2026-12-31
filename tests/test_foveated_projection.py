"""A sharp inset steered over a wide picture: physics, steering, mirror, seam, eyes, and what the page says."""

import json
import math
import random
import re
import xml.etree.ElementTree as ET
from dataclasses import replace
from pathlib import Path

import pytest

from mapping import foveated_renderer as m
from mapping.homography import apply, corners_of
from mapping.lens import Beam, View
from mapping.raster import BACKENDS, light
from mapping.scene import Detail, blank, hall
from sim import foveated_figures, foveated_projection
from sim import foveated_projection as f
from sim.__main__ import main
from sim.demo import finite, rounded
from sim.holodeck import CINEBEAM, effective_ppd, lux
from sim.parallax import FRONT, drawn_at, tile_toward
from sim.vec import add, angle_between, cross, dist, dot, norm, scale, sub, unit
from tests.near import difference

ROOT = Path(__file__).resolve().parent.parent
REPORT = json.loads((ROOT / "docs/figures/foveated.json").read_text())
PAGE = (ROOT / "docs/FOVEATED_PROJECTION.md").read_text()
R, STUDY = REPORT["report"], REPORT["study"]
EYE = f.VIEWER


def test_committed_numbers_match_the_code():
    assert difference(R, json.loads(json.dumps(rounded(finite(f.report()))))) is None


def test_committed_steering_study_matches_the_code(pool):
    """The counts come from thousands of random looks; another computer's last digit may move a few."""
    assert difference(STUDY, json.loads(json.dumps(rounded(finite(f.steering_study(pool))))), rel=0.03,
                      tiny=0.01) is None


# --- the eye and the gain -----------------------------------------------------------------------------

def test_the_eye_uses_less_and_less_to_the_side():
    angles = [math.radians(a) for a in range(0, 60, 5)]
    fine = [f.finest(a) for a in angles]
    assert fine == sorted(fine) and math.degrees(fine[0]) == pytest.approx(1 / 48)
    away = f.enough_beyond(30.0)
    assert 2.0 / math.degrees(f.finest(away)) == pytest.approx(30.0)  # there the eye can use just those 30
    assert f.enough_beyond(500.0) == 0.0


def test_light_and_sharpness_trade_exactly_with_the_field():
    """Same lumens in a smaller cone: brighter by the ratio of solid angles, whatever the lens."""
    narrow = f.narrowed(CINEBEAM, math.radians(20.0))
    assert lux(narrow) / lux(CINEBEAM) == pytest.approx(CINEBEAM.solid_angle / narrow.solid_angle)
    assert math.tan(narrow.fov_h / 2) / math.tan(narrow.fov_v / 2) == pytest.approx(
        math.tan(CINEBEAM.fov_h / 2) / math.tan(CINEBEAM.fov_v / 2))
    assert narrow.aperture / CINEBEAM.aperture == pytest.approx(
        math.tan(CINEBEAM.fov_h / 2) / math.tan(narrow.fov_h / 2))  # etendue: what narrows also widens the beam


def test_someone_farther_away_sees_finer_pixels():
    assert f.as_seen(50.0, thrown=2.0, viewed=3.0) == pytest.approx(75.0)
    assert f.as_seen(50.0, thrown=2.0, viewed=2.0) == pytest.approx(50.0)


@pytest.mark.parametrize("name", ["10", "15", "20", "34"])
def test_gain_adds_up(name):
    g = R["gain"][name]
    assert g["sharper"] == pytest.approx(g["narrow_ppd_seen"] / g["wide_ppd_seen"], rel=1e-3)
    assert g["brighter"] == pytest.approx(g["smaller"], rel=1e-3)  # both projectors give 500 lumens
    assert g["lumens_to_match"] == pytest.approx(500.0 / g["smaller"], rel=1e-2)


def test_nearer_mirror_path_is_a_zoom_lens():
    near = f.gain(f.SHORT_THROW, f.PLAIN, 2.1, 3.0, path=1.0)
    far = f.gain(f.SHORT_THROW, f.PLAIN, 2.1, 3.0, path=2.0)
    assert near["narrow_ppd_seen"] / far["narrow_ppd_seen"] == pytest.approx(2.0, rel=0.02)
    assert near["brighter"] / far["brighter"] == pytest.approx(4.0)


def test_a_laser_has_no_grey_frame():
    scanner = f.narrowed(f.HD309, math.radians(20.0))
    assert f.grey_frame(f.WIDE, scanner, False, 0.0) == 0.0
    bright, filtered = (f.grey_frame(f.WIDE, f.NARROW, matched, 5.0) for matched in (False, True))
    assert bright / filtered == pytest.approx(R["gain"]["34"]["brighter"], rel=0.01)


# --- the mirror ---------------------------------------------------------------------------------------

RIG = f.tripod_rig()


@pytest.mark.parametrize("yaw, pitch", [(0.0, 0.0), (0.2, -0.1), (-0.35, 0.3), (0.01, 0.4)])
def test_mirror_angles_go_out_and_come_back(yaw, pitch):
    n = RIG.mirror.normal(yaw, pitch)
    assert norm(n) == pytest.approx(1.0)
    assert RIG.mirror.angles(n) == pytest.approx((yaw, pitch))


def test_the_beam_turns_twice_as_far_as_the_glass():
    forward = m.ahead_of(RIG.narrow)

    def beam(yaw, pitch):
        n = RIG.mirror.normal(yaw, pitch)
        return sub(forward, scale(n, 2.0 * dot(forward, n)))

    tilt = 1e-4
    along, across = (angle_between(beam(0, 0), b) / tilt for b in (beam(0.0, tilt), beam(tilt, 0.0)))
    assert along == pytest.approx(2.0, rel=1e-3) == pytest.approx(f.optical(1.0)[0])
    # Turning about the incoming beam only swings the outgoing one round: once, not twice.
    assert across == pytest.approx(1.0, rel=1e-3)
    n, side = RIG.mirror.normal(0, 0), unit((1.0, 0.0, 0.0))
    tipped = unit(add(n, scale(side, tilt)))
    out = sub(forward, scale(tipped, 2.0 * dot(forward, tipped)))
    assert angle_between(beam(0, 0), out) / tilt == pytest.approx(f.optical(1.0)[1], rel=1e-3)


def test_the_middle_of_the_narrow_picture_lands_where_it_is_sent():
    for u in (0.4, 1.5, 2.9, 4.1):
        for v in (0.3, 1.2, 2.2):
            target = FRONT.point(u, v)
            seen = RIG.mirror.mirrored(RIG.narrow, *RIG.mirror.aim(RIG.narrow, target))
            assert dist(FRONT.meet(seen.origin, m.ahead_of(seen)), target) < 1e-6


def test_the_mirrored_projector_is_the_folded_ray():
    """Follow single rays to the glass and off it. They land where the projector behind the glass sends them."""
    yaw, pitch = 0.17, -0.08
    n = RIG.mirror.normal(yaw, pitch)
    face = add(RIG.mirror.pivot, scale(n, RIG.mirror.offset))
    seen = RIG.mirror.mirrored(RIG.narrow, yaw, pitch)
    for a, b in ((0.5, 0.5), (1900.0, 40.0), (300.0, 1000.0)):
        ray = RIG.narrow.ray(a, b)
        t = dot(sub(face, RIG.narrow.origin), n) / dot(ray, n)
        spot = add(RIG.narrow.origin, scale(ray, t))
        bounced = sub(ray, scale(n, 2.0 * dot(ray, n)))
        assert dist(FRONT.meet(spot, bounced), FRONT.meet(seen.origin, seen.ray(a, b))) < 1e-9


def test_mirror_stops_at_its_limits():
    small = replace(RIG.mirror, yaw_limit=0.1, pitch_limit=0.05)
    assert small.within(0.5, -0.5) == (0.1, -0.05) and small.within(0.02, 0.01) == (0.02, 0.01)


def test_mirror_moves_smoothly_and_can_be_redirected():
    drive = m.MirrorDrive(RIG.mirror)
    drive.send(0.0, 0.2, 0.0)
    path = [drive.at(0.001 * k)[0] for k in range(200)]
    assert path[0] == 0.0 and path[-1] == pytest.approx(0.2) and path == sorted(path)
    fastest = max(b - a for a, b in zip(path, path[1:])) / 0.001
    assert fastest <= 1.02 * RIG.mirror.speed
    halfway = 0.5 * drive.lasts
    here = drive.at(halfway)
    drive.send(halfway, -0.1, 0.05)
    assert drive.at(halfway) == pytest.approx(here) and drive.left(halfway) > 0.1
    assert drive.at(9.0) == pytest.approx((-0.1, 0.05)) and drive.left(9.0) == pytest.approx(0.0)


def test_a_pinhole_needs_little_glass_and_distance_needs_more():
    sizes = [f.footprint(f.NARROW, d) for d in (0.0, 0.03, 0.06)]
    assert all(a[0] < b[0] and a[1] < b[1] for a, b in zip(sizes, sizes[1:]))
    # Straight on, the beam is the opening plus the picture's own spread, by hand.
    along, across = f.footprint(f.NARROW, 0.05, incidence=0.0)
    assert across == pytest.approx(f.NARROW.aperture + 0.1 * math.tan(f.NARROW.fov_h / 2), rel=0.01)
    assert along == pytest.approx(f.NARROW.aperture + 0.1 * math.tan(f.NARROW.fov_v / 2), rel=0.01)


def test_light_that_fits_really_fits():
    for g in f.MIRRORS:
        share = f.light_through(f.NARROW, g, 0.0, 0.1)
        along, across = f.footprint(replace(f.NARROW, aperture=f.NARROW.aperture * math.sqrt(share)), 0.0, extra=0.1)
        assert along <= 1.001 * g.along and across <= 1.001 * g.across
    tiny = replace(f.MIRRORS[0], along=1e-3, across=1e-3)
    assert f.light_through(f.NARROW, tiny, 0.06) == 0.0


def level_projector():
    """The plain projector itself, taken back out of the fixed mirror, that mirror's spot and the way it faces."""
    seen = f.under_the_mirror(RIG.mirror.pivot)
    spot = sub(RIG.mirror.pivot, (0.0, 0.0, f.RISE))
    level = View(seen.lens, (0.0, 0.0, 0.0), ((1.0, 0.0, 0.0), (0.0, 0.0, -1.0), (0.0, 1.0, 0.0)))
    middle = level.ray((960.0, 540.0))
    n = m.folding(sub(spot, middle), spot, RIG.mirror.pivot)
    return m.reflected(seen, spot, n), spot, n


def test_the_lamp_projector_stands_level():
    """Its manual allows no more than 15 degrees, and no other way than on a table or under a ceiling."""
    real, spot, n = level_projector()
    for got, want in zip(real.axes, ((1.0, 0.0, 0.0), (0.0, 0.0, -1.0), (0.0, 1.0, 0.0))):
        assert got == pytest.approx(want, abs=1e-9)
    assert dist(real.origin, spot) == pytest.approx(f.FOLD)
    assert m.ahead_of(RIG.narrow) == pytest.approx((0.0, 0.0, 1.0), abs=1e-9)  # and its light goes straight up
    assert "The tilt angle of the projector should not exceed 15 degrees" in PAGE


def test_a_square_glass_holds_the_light_best_on_its_corner():
    flat = max(replace(RIG.mirror, pitch_limit=math.radians(25.0)).tilt_within(
        RIG.narrow, m.Pane(f.PANE.wide, f.PANE.high, 1e-3 * k)) for k in range(0, 24, 2))
    assert math.degrees(flat) == pytest.approx(2.4, abs=0.2) and "lying on a side it would be 2°" in PAGE
    assert RIG.mirror.pitch_limit > 4.0 * flat
    most = 0.99 * RIG.mirror.pitch_limit
    for pitch in (-most, 0.0, most):
        for yaw in (-0.8, 0.0, 0.5):  # turning about the light that comes up changes nothing
            assert all(f.PANE.holds(*h) for h in RIG.mirror.patch_on(RIG.narrow, yaw, pitch))
    assert not f.PANE.holds(0.1, 0.0) and f.PANE.holds(0.0, 0.12) and not m.Pane(0.152, 0.152).holds(0.0, 0.08)


def test_nothing_stands_in_the_light():
    """On its way to the wall it passes over the fixed glass, and the steered glass clears everything below it."""
    real, spot, n = level_projector()
    slope = unit(cross(n, (1.0, 0.0, 0.0)))
    slope = slope if slope[2] > 0.0 else scale(slope, -1.0)
    half, lowered = 0.5 * f.PANE.wide, 0.010  # the light's spot is one centimetre above that glass' middle
    lit = m.RIM * 540.0  # outside of that the patch is almost dark
    top = add(spot, scale(slope, half - lowered))
    for tilt in (-1.0, 0.0, 1.0):
        for yaw in (-0.8, 0.0, 0.5):
            out = RIG.mirror.mirrored(RIG.narrow, yaw, tilt * RIG.mirror.pitch_limit)
            for along in (-half, -0.5 * half, 0.0, 0.5 * half, half):
                x, y = out.pixel(add(top, (along, 0.0, 0.0)))
                assert math.hypot(x - 960.0, y - 540.0) > lit, (tilt, yaw, along)
            face, _, side, up = RIG.mirror.glass(yaw, tilt * RIG.mirror.pitch_limit)
            corner = add(face, scale(up, f.PANE.above - math.sqrt(2.0) * half))
            assert corner[2] > max(top[2], real.origin[2] + 0.050) + 0.01  # the case is 5 cm higher than its lens
    # The fixed glass catches all of the light, and its lower edge clears the lens.
    for start, ray in m.patch_light(m.Beam.from_view(real)):
        hit = sub(add(start, scale(ray, dot(sub(spot, start), n) / dot(ray, n))), spot)
        assert abs(dot(hit, slope) + lowered) < half and abs(hit[0]) < half
    foot = add(spot, scale(slope, -half - lowered))
    assert foot[1] - (real.origin[1] + 0.05) > 0.003


def test_servo_time_is_the_shortest_there_is():
    """Pushing half the way and braking the other half, unless it reaches its top speed first."""
    # A square plate about an axis half way between one in its plane and the one square to it.
    mass = 2500.0 * f.PANE.wide**2 * f.PANE_THICK
    inertia = 0.5 * (mass * f.PANE.wide**2 / 12.0 + mass * f.PANE.wide**2 / 6.0)
    assert f.pane_inertia() == pytest.approx(inertia)
    small = math.radians(1.0)
    assert f.servo_seconds(small) == pytest.approx(2.0 * math.sqrt(small * inertia / f.SERVO_TORQUE))
    assert f.servo_seconds(math.radians(90.0)) > math.radians(90.0) / f.SERVO_SPEED
    assert f.torque(1e-6, 0.1, 0.01) == pytest.approx(1e-6 * 0.1 / (0.005**2))


# --- jumps ----------------------------------------------------------------------------------------------

def test_jump_length_can_be_told_from_its_fastest_moment():
    for a in (1.0, 5.0, 12.0, 30.0):
        assert math.degrees(m.jump_from_speed(m.jump_speed(math.radians(a)))) == pytest.approx(a)
    assert m.jump_speed(0.0) == 0.0
    # The published curve for the peak speed, 551 (1 - exp(-A / 14)), is within a tenth of ours.
    for a in (5.0, 10.0, 20.0):
        assert math.degrees(m.jump_speed(math.radians(a))) == pytest.approx(551 * (1 - math.exp(-a / 14)), rel=0.13)


def looks(path, rate=240.0, noise=0.0, bias=0.0, seconds=None):
    """What a tracker says, for ``path(t)`` in degrees across."""
    out = []
    for k in range(int(seconds * rate)):
        t = k / rate
        a = math.radians(path(t))
        out.append(m.Look(t, EYE, unit((math.sin(a), math.cos(a), 0.0)), noise, bias))
    return out


def test_the_end_of_a_jump_is_foreseen():
    size, lasts = 20.0, m.jump_seconds(math.radians(20.0))
    steering = m.Steering("gaze")
    foreseen = None
    for look in looks(lambda t: size * m.eased((t - 0.1) / lasts), noise=math.radians(0.05), seconds=0.3):
        steering.see(look)
        aim = steering.aim(look.time, [], EYE)
        if foreseen is None and aim.why == "gaze, landing foreseen":
            foreseen = (look.time - 0.1, math.degrees(math.atan2(aim.at[0], aim.at[1])))
    assert foreseen is not None and foreseen[0] < 0.75 * lasts  # well before the eyes get there
    assert foreseen[1] == pytest.approx(size, abs=2.0)
    end = steering.aim(0.3, [], EYE)
    assert end.why == "gaze" and end.speed == 0.0
    assert math.degrees(math.atan2(end.at[0], end.at[1])) == pytest.approx(size, abs=0.1)


# --- steering -----------------------------------------------------------------------------------------------

LEFT = Detail("left", (-1.0, 3.5, 1.6), 1.0, 0.1)
RIGHT = Detail("right", (1.0, 3.5, 1.6), 0.6, 0.1)


def steady(steering, toward, count=60, start=0.0, noise=1.5, bias=4.0, wander=0.0):
    for k in range(count):
        steering.see(m.Look(start + k / 60, EYE, unit(toward), math.radians(noise), math.radians(bias),
                            math.radians(wander)))
    return start + (count - 1) / 60


def toward(detail, off=0.0):
    x, y, z = sub(detail.at, EYE)
    a = math.radians(off)
    return (x * math.cos(a) + y * math.sin(a), y * math.cos(a) - x * math.sin(a), z)


def test_an_unknown_mode_is_refused():
    with pytest.raises(ValueError, match="gaze, detail, hybrid"):
        m.Steering("nose")


def test_detail_mode_needs_no_tracker_and_does_not_flicker():
    s = m.Steering("detail", dwell=1.0)
    assert s.aim(0.0, [LEFT, RIGHT], EYE).why == "left"
    louder = replace(RIGHT, weight=1.2)
    assert s.aim(0.5, [LEFT, louder], EYE).why == "left"  # hardly better: stay
    loudest = replace(RIGHT, weight=9.0)
    assert s.aim(0.6, [LEFT, loudest], EYE).why == "left"  # much better, but it has only just arrived
    assert s.aim(1.1, [LEFT, loudest], EYE).why == "right"
    assert s.aim(1.2, [LEFT], EYE).why == "left"  # gone: move at once
    assert s.aim(1.3, [], EYE) is None


def test_gaze_mode_follows_the_gaze_and_nothing_else():
    s = m.Steering("gaze")
    assert s.aim(0.0, [LEFT, RIGHT], EYE) is None
    t = steady(s, toward(LEFT, 4.0))
    aim = s.aim(t, [LEFT, RIGHT], EYE)
    assert aim.why == "gaze" and angle_between(sub(aim.at, EYE), toward(LEFT, 4.0)) < 1e-9
    assert s.aim(t + 1.0, [LEFT, RIGHT], EYE) is None  # the tracker has fallen silent


def test_hybrid_takes_an_unsure_gaze_to_the_thing_beside_it():
    s = m.Steering("hybrid")
    t = steady(s, toward(LEFT, 4.0))
    aim = s.aim(t, [LEFT, RIGHT], EYE)
    assert aim.why == "left" and angle_between(sub(aim.at, EYE), sub(LEFT.at, EYE)) < math.radians(0.6)


def test_hybrid_believes_a_good_tracker():
    s = m.Steering("hybrid")
    t = steady(s, toward(LEFT, 9.0), noise=0.2, bias=0.5)
    aim = s.aim(t, [LEFT, RIGHT], EYE)
    assert aim.why == "gaze" and angle_between(sub(aim.at, EYE), toward(LEFT, 9.0)) < math.radians(0.01)


def test_hybrid_without_a_tracker_is_detail_mode():
    s = m.Steering("hybrid")
    assert s.aim(0.0, [LEFT, RIGHT], EYE).why == "left"


def test_an_error_new_with_every_look_is_not_averaged_away():
    """Watching only the head, a longer look is not a surer one."""
    head, eyes = (m.Steering("gaze") for _ in range(2))
    t = steady(head, toward(LEFT), wander=8.0, bias=0.1)
    steady(eyes, toward(LEFT), bias=0.1)
    assert math.degrees(head.aim(t, [LEFT], EYE).doubt) == pytest.approx(8.0, rel=0.01)
    assert math.degrees(eyes.aim(t, [LEFT], EYE).doubt) < 0.5


@pytest.mark.parametrize("seed", range(6))
def test_it_finds_the_trackers_steady_error(seed):
    """Six details, looks going to them seven times in ten, a tracker that is always 5 degrees off."""
    rng = random.Random(seed)
    s, spots, t = m.Steering("hybrid"), f.details(), 0.0
    for _ in range(60):
        d = rng.choices(spots, [p.weight for p in spots])[0]
        at = d.at if rng.random() < 0.7 else FRONT.point(rng.uniform(0.3, 4.2), rng.uniform(0.3, 2.2))
        look = unit(sub(at, EYE))
        across, up = s._sideways(look)
        seen = unit(add(look, add(scale(across, math.radians(4.0)), scale(up, math.radians(-3.0)))))
        for k in range(20):
            jitter = [rng.gauss(0.0, math.radians(1.0)) for _ in range(3)]
            s.see(m.Look(t, EYE, unit(add(seen, tuple(jitter))), math.radians(1.0), math.radians(3.0)))
            s.aim(t, spots, EYE)
            t += 1 / 60
    left = math.hypot(s._shift[0] + math.radians(4.0), s._shift[1] - math.radians(3.0))
    assert math.degrees(left) < 1.2 and math.degrees(s.steady_error) < 1.0


def test_a_run_can_be_repeated():
    run = f.Run("hybrid", f.TRACKERS[1], math.radians(5.0), seconds=5.0, seed=3)
    assert f.follow(run) == f.follow(run) != f.follow(replace(run, seed=4))


# --- the patch ------------------------------------------------------------------------------------------------

def patch(core=4.0, feather=3.0, at=(2.1, 1.3), strength=1.0):
    return m.Patch(FRONT, EYE, unit(sub(FRONT.point(*at), EYE)), math.radians(core), math.radians(feather), strength)


def test_the_patch_is_round_for_the_viewer():
    p = patch()
    for k in range(12):
        a = 2.0 * math.pi * k / 12
        for angle, want in ((3.9, 1.0), (7.1, 0.0), (5.5, 0.5)):
            side = unit((math.cos(a), 0.0, math.sin(a)))
            side = unit(sub(side, scale(p.toward, dot(side, p.toward))))
            d = add(scale(p.toward, math.cos(math.radians(angle))), scale(side, math.sin(math.radians(angle))))
            uv = FRONT.coordinates(FRONT.meet(EYE, d))
            assert p.share(*uv) == pytest.approx(want, abs=0.01)


def test_the_outline_holds_the_patch_and_little_more():
    p = patch()
    out = p.outline()
    middle = FRONT.coordinates(FRONT.meet(EYE, p.toward))
    widest = max(math.dist(c, middle) for c in out)
    assert all(p.share(*c) == 0.0 for c in out)
    assert widest < 1.15 * 3.05 * math.tan(math.radians(7.0))


def test_a_patch_near_the_edge_shrinks_instead_of_being_cut():
    seen = RIG.mirror.mirrored(RIG.narrow, *RIG.mirror.aim(RIG.narrow, FRONT.point(2.1, 1.3)))
    shape = corners_of(seen, FRONT)
    big = patch(core=20.0).fitted(shape)
    assert big.core < math.radians(20.0) and big.feather == pytest.approx(math.radians(3.0))
    rim = [(a[0] + (b[0] - a[0]) * k / 40, a[1] + (b[1] - a[1]) * k / 40)
           for a, b in zip(shape, [*shape[1:], shape[0]]) for k in range(40)]
    assert max(big.share(*c) for c in rim) < 0.01
    outside = patch(at=(4.3, 0.2)).fitted(shape)
    assert outside.strength == 0.0
    small = patch(core=2.0, feather=1.0)
    assert small.fitted(shape) is small


def test_the_patch_grows_while_the_eyes_move():
    still = m.Aim((0, 3, 1), 0.01, 0.0, "gaze")
    assert m.grown(0.07, still, 0.045) == pytest.approx(0.07 + 2.45 * 0.01)
    assert m.grown(0.07, replace(still, speed=5.0), 0.045) == pytest.approx(0.07 + 0.0245 + 0.225)


# --- light and the seam ------------------------------------------------------------------------------------------

def test_light_adds_up_to_the_projectors_lumens():
    """Lux over the whole picture times its area is the lumens that went in."""
    tile, total, n = RIG.wide, 0.0, 200
    size = (FRONT.width / n) * (FRONT.height / n)
    for i in range(n):
        for j in range(n):
            u, v = (i + 0.5) / n * FRONT.width, (j + 0.5) / n * FRONT.height
            total += m.illuminance(tile, 1000.0, FRONT, u, v) * size
    caught = sum(1 for i in range(n) for j in range(n)
                 if (p := tile.pixel(FRONT.point((i + 0.5) / n * FRONT.width, (j + 0.5) / n * FRONT.height)))
                 and 0 <= p[0] <= tile.width and 0 <= p[1] <= tile.height)
    assert caught > 0.8 * n * n and total == pytest.approx(1000.0, rel=0.08)


def test_masks_agree_in_every_backend():
    p = patch()
    seen = RIG.mirror.mirrored(RIG.narrow, *RIG.mirror.aim(RIG.narrow, FRONT.point(2.1, 1.3)))
    tile = sized(seen, 320, 180)
    masks = [m.soft_mask(p, tile, lambda u, v: 0.5, b) for b in BACKENDS]
    masks.append(m.soft_mask(p, sized(tile, 30, 17), lambda u, v: 0.5, "python"))
    back = m.invert(m.onto(tile, FRONT))
    for mask in masks[:-1]:
        for x, y in ((160, 90), (40, 90), (110, 60), (200, 140), (6, 6)):
            want = 0.5 * p.share(*apply(back, (x + 0.5, y + 0.5)))
            assert mask.at(x, y) == pytest.approx(want, abs=0.02)
    assert masks[-1].at(15, 8) == pytest.approx(0.5, abs=1e-6)


def sized(p, width, height):
    """The same projector with fewer pixels."""
    return p.scaled(width, height) if isinstance(p, Beam) else replace(p, width=width, height=height)


def small_rig(wide_lumens=1000.0, narrow_lumens=220.0):
    rig = replace(RIG, wide_lumens=wide_lumens, narrow_lumens=narrow_lumens)
    return dict(rig=rig, core=math.radians(3.5), wide_size=(480, 270), narrow_size=(480, 270))


def shown(scene, at, late_glass=None, **options):
    r = m.FoveatedRenderer(scene=scene, **{**small_rig(), **options})
    aim = m.Aim(at, 0.0, 0.0, "test")
    glass = RIG.mirror.aim(RIG.narrow, drawn_at(FRONT, EYE, at))
    return r, r.frame(1.0, EYE, aim, glass=glass if late_glass is None else late_glass)


def test_the_glass_rests_while_the_aim_trembles():
    at = FRONT.point(0.5 * FRONT.width, 0.5 * FRONT.height)
    far = dist(at, EYE)
    places = [add(at, (far * math.tan(math.radians(a)), 0.0, 0.0)) for a in (0.0, 1.0, -1.0, 3.0, 2.0)]
    orders = {}
    for rest in (0.0, 2.0):
        r = m.FoveatedRenderer(scene=blank(FRONT), rest=math.radians(rest), **small_rig())
        made = [r.frame(0.5 * k, EYE, m.Aim(p, 0.0, 0.0, "test")) for k, p in enumerate(places)]
        orders[rest] = [frame.order for frame in made]
        for frame, p in zip(made, places):  # the sharp part goes where it is wanted all the same
            assert angle_between(frame.patch.toward, sub(p, EYE)) < 1e-9
    assert len(set(orders[0.0])) == 5
    assert orders[2.0] == [orders[0.0][k] for k in (0, 0, 0, 3, 3)]


EVEN = 0.08  # these coarse pictures are read to the nearest pixel, 0.08 degrees off at worst in the wide one
SPOTS = [(0.9 + 0.13 * i, 0.4 + 0.12 * j) for i in range(20) for j in range(14)]


@pytest.mark.parametrize("backend", BACKENDS)
def test_two_pictures_add_up_to_one(backend):
    """An even grey stays even across the seam. The narrow projector here has the light it needs and little more."""
    r, frame = shown(blank(FRONT, (186, 186, 186)), FRONT.point(2.1, 1.3), backend=backend)
    assert 0.4 < frame.gain < 1.0 and frame.patch.strength == 1.0
    for lit in r.wall_light(frame, SPOTS):
        assert lit[1] == pytest.approx(light(186), rel=EVEN)
    middle = frame.wide.pixel(*(int(c) for c in apply(
        m.onto(sized(RIG.wide, 480, 270), FRONT), (2.1, 1.3))))
    assert middle == (0, 0, 0)  # the wide picture really is dark under the patch


def test_a_dim_inset_carries_what_it_can():
    r, frame = shown(blank(FRONT, (186, 186, 186)), FRONT.point(2.1, 1.3), **small_rig(narrow_lumens=100.0))
    assert frame.gain > 1.0 and frame.patch.strength == pytest.approx(1.0 / frame.gain)
    for lit in r.wall_light(frame, SPOTS):
        assert lit[1] == pytest.approx(light(186), rel=EVEN)


def test_a_mirror_out_of_place_shows_at_the_seam_as_foretold():
    """The pictures are drawn for one angle and the glass stands at another. The ripple is the study's."""
    at = FRONT.point(2.1, 1.3)
    r, frame = shown(blank(FRONT, (255, 255, 255)), at)
    slip = math.radians(0.3)
    yaw, pitch = frame.glass
    wrong = replace(frame, seen=RIG.mirror.mirrored(sized(RIG.narrow, 480, 270), yaw, pitch + slip))
    spots = [(2.1, 0.75 + 0.01 * k) for k in range(110)]
    lights = [lit[1] for lit in r.wall_light(wrong, spots)]
    moved = angle_between(sub(FRONT.meet(wrong.seen.origin, m.ahead_of(wrong.seen)), EYE), sub(at, EYE))
    assert max(abs(x - 1.0) for x in lights) == pytest.approx(f.ripple(moved), rel=0.25)


def test_the_patch_lands_on_the_detail():
    scene = hall(per_metre=24, text_per_metre=80)
    page = scene.details()[0]
    r, frame = shown(scene, page.at)
    spot = FRONT.coordinates(drawn_at(FRONT, EYE, page.at))
    narrow = sized(frame.seen, 480, 270)
    middle = apply(m.onto(narrow, FRONT), spot)
    assert middle == pytest.approx((240.0, 135.0), abs=1.0)
    assert any(frame.narrow.pixel(240, 135)) and not any(frame.narrow.pixel(4, 4))


def test_nothing_to_look_at_leaves_the_wide_picture_whole():
    r = m.FoveatedRenderer(scene=blank(FRONT, (200, 200, 200)), **small_rig())
    frame = r.frame(0.0, EYE, None)
    assert not any(frame.narrow.data) and frame.patch.strength == 0.0
    assert frame.wide.pixel(240, 135) == (200, 200, 200)


def test_a_mirror_that_is_elsewhere_makes_no_hole():
    """The glass is stuck far away: the wide picture has no gap, and the narrow one is dark."""
    r, frame = shown(blank(FRONT, (186, 186, 186)), FRONT.point(3.6, 1.6),
                     late_glass=RIG.mirror.aim(RIG.narrow, FRONT.point(0.8, 0.8)))
    assert frame.patch.strength == 0.0 and not any(frame.narrow.data)
    for lit in r.wall_light(frame, SPOTS):
        assert lit[1] == pytest.approx(light(186), rel=0.01)


def test_a_sliding_picture_fades():
    assert m.steadiness(0.0, 0.05) == 1.0 and m.steadiness(0.05, 0.05) == 0.0
    assert 0.0 < m.steadiness(0.0125, 0.05) < 1.0
    r = m.FoveatedRenderer(scene=blank(FRONT), **small_rig(narrow_lumens=1000.0))
    aim = m.Aim(FRONT.point(1.0, 1.3), 0.0, 0.0, "a")
    r.frame(0.0, EYE, aim)
    assert r.frame(1.0, EYE, aim).patch.strength > 0.9
    moving = r.frame(1.001, EYE, replace(aim, at=FRONT.point(3.0, 1.3)))
    assert moving.patch.strength < 0.1
    assert r.frame(2.0, EYE, replace(aim, at=FRONT.point(3.0, 1.3))).patch.strength > 0.9


# --- eyes stay dark --------------------------------------------------------------------------------------------------

def light_near(tile, picture, eye):
    """The brightest pixel whose ray passes within 25 mm of the eye."""
    worst, found = 0, 0
    for y in range(picture.height):
        for x in range(picture.width):
            ray = tile.ray(x + 0.5, y + 0.5)
            along = dot(sub(eye, tile.origin), ray)
            if along > 0 and dist(add(tile.origin, scale(ray, along)), eye) < 0.025:
                worst, found = max(worst, *picture.pixel(x, y)), found + 1
    return worst, found


def test_eyes_in_either_beam_are_dark():
    at = FRONT.point(2.1, 1.3)
    seen = RIG.mirror.mirrored(RIG.narrow, *RIG.mirror.aim(RIG.narrow, at))
    in_wide = add(RIG.wide.origin, scale(RIG.wide.ray(700.0, 500.0), 1.2))
    in_narrow = add(seen.origin, scale(seen.ray(960.0, 540.0), 1.4))
    r = m.FoveatedRenderer(scene=blank(FRONT), **small_rig())
    aim = m.Aim(at, 0.0, 0.0, "test")
    glass = RIG.mirror.aim(RIG.narrow, at)
    lit = r.frame(0.0, EYE, aim, glass=glass)
    dark = r.frame(0.1, EYE, aim, [(in_wide, 0.03), (in_narrow, 0.03)], glass=glass)
    wide, narrow = (sized(t, 480, 270) for t in (RIG.wide, dark.seen))
    for tile, which, eye in ((wide, "wide", in_wide), (narrow, "narrow", in_narrow)):
        before, _ = light_near(tile, getattr(lit, which), eye)
        after, count = light_near(tile, getattr(dark, which), eye)
        assert before > 100 and after == 0 and count > 20


# --- the command, the figures and the page ----------------------------------------------------------------

def test_figures_are_drawings(tmp_path, monkeypatch):
    monkeypatch.setattr(foveated_projection, "steering_study", lambda pool, count: STUDY)
    monkeypatch.setattr(foveated_figures, "pictures", lambda job: {
        k: foveated_figures.png_bytes(2, 1, [(0.1, 0.2, 0.3)] * 2) for k in ("wide", "narrow", "wall", "before",
                                                                             "after")})
    foveated_figures.draw_view(foveated_figures.pictures((True, True)), REPORT, tmp_path / "a.svg")
    foveated_figures.draw_numbers(REPORT, tmp_path / "b.svg")
    for name in ("a.svg", "b.svg"):
        assert len(ET.parse(tmp_path / name).getroot()) > 30


def test_quick_pictures():
    """The study's own pictures at a quarter of the size: text is blurred without the inset and clearer with it."""
    shots = {**foveated_figures.pictures((True, True)), **foveated_figures.pictures((False, True))}
    assert set(shots) == {"wide", "narrow", "wall", "before", "after"}
    assert all(png[:4] == b"\x89PNG" for png in shots.values())


def test_command_is_known(capsys):
    with pytest.raises(SystemExit):
        main(["--help"])
    assert "foveated" in capsys.readouterr().out


@pytest.mark.parametrize("make", foveated_figures.TABLES, ids=lambda t: t.__name__)
def test_tables_on_the_page_match(make):
    for line in make(REPORT):
        assert line in PAGE, line


def test_prose_on_the_page_matches():
    g, t, c = R["gain"]["34"], R["tripod"], R["crowns"]
    plan, pair = list(c.values())[:2]
    seen = {
        "2.3 times as sharp": g["sharper"], "8.9 times as bright": g["brighter"],
        "only 56 lumens": g["lumens_to_match"],
        "91 W instead of 195": pair["watts"], "2.2 kg instead of 4.5": pair["kg"],
        "from 1.6° outward": g["eye_content_beyond_deg"], "leaves 94 of its 255 steps": g["levels_left"],
        "use 96 pixels per degree": R["eye"]["finest_ppd"], "it can use 15": R["eye"]["ppd_by_angle"]["5"],
        "only 4 (": R["eye"]["ppd_by_angle"]["20"], "take 31 million pixels": R["eye"]["uniform_megapixels"],
        "most 12° wide": R["gaze_camera"]["field_for_1_degree_at_3m_deg"],
        "sees that as 0.04 pixels": R["gaze_camera"]["pixels_per_degree_at_3m_45deg"],
        "sees 0.16 pixels": R["gaze_camera"]["pixels_per_degree_at_0.7m_45deg"],
        "swing 51° sideways": R["coverage"]["pan_deg"], "and 36° up and down": R["coverage"]["lift_deg"],
        "**±13°** each way": R["coverage"]["tilt_pan_deg"], "it is less: 1.41°": R["optical_deg_per_deg"][1],
        "only 8 millinewton-metres": R["crown_mirror"]["for_10_deg_mNm"],
        "only from 1.95 to": R["focus"]["depth_full_pupil_m"][0],
        "to 2.27 m": R["focus"]["depth_full_pupil_m"][1] - 0.005,
        "down to 2.4 mm": 1e3 * R["focus"]["best_fixed"]["aperture_m"],
        "light and 74 pixels": R["focus"]["best_fixed"]["ppd"], "lasts 64 ms": R["jump"]["10"]["ms"],
        "reaches 293°": R["jump"]["10"]["deg_s"], "one lasts 91 ms": R["jump"]["20"]["ms"],
        "reaches 412°": R["jump"]["20"]["deg_s"], "turn 294° per second": R["jump"]["20"]["glass_deg_s"],
        "needs 51 ms for": t["servo_ms_for_10_deg"], "ripples by 2.5%": 100 * R["ripple"]["0.05"],
        "8% lighter than": 100 * R["black"]["chip"]["unfiltered"],
        "wide picture it is 0.9%": 100 * R["black"]["chip"]["filtered"] + 0.01,
        "by a factor of 2.0": R["hazard"]["narrow"]["blue_ratio_to_group_1"],
        "stays at 0.30 of it": R["hazard"]["small"]["blue_ratio_to_group_1"],
        "is 4.2 m wide": t["wide_width_m"], "**30 pixels per degree**": t["wide_ppd_seen"],
        "is 1.3 m wide": t["narrow_width_m"], "**78 pixels per degree**": t["narrow_ppd_seen"],
        "2.6 times as sharp": t["sharper"],
        "turn it 47° to the left": t["pan_deg"][0], "left, 31° to the right": t["pan_deg"][1],
        "and ±10° up": t["tilt_deg"], "and 2.0 m of its": t["swept_height_m"],
        "of its 2.4 m of height": t["wide_height_m"],
        "It stands 40 cm to": 100 * f.MIRROR_ASIDE, "With density 0.6 the": f.FILTER,
        "up to 4.4 times": t["needed"][1] / t["needed"][0], "full share over 82% of": 100 * t["full_patch"],
        "it carries 60%": 100 * t["weakest_patch"],
        "it is 5.7 times too bright": t["brighter"], "may be 6.8° in radius": t["radius_with_edge_deg"],
        "That is 3.8° of": t["radius_with_edge_deg"] - math.degrees(f.FEATHER),
        "up to 3 mm out": t["servo_misplaced_mm"], "ripples by 2.9%": 100 * t["servo_ripple"],
        "stay under 18 lumens": R["hazard"]["scanner_class2_lumens"],
        "picture takes 19": R["gain"]["20"]["lumens_to_match"],
        "oval of 100 ×": t["patch_on_glass_mm"][0], "× 140 mm": t["patch_on_glass_mm"][1],
        "and 178 mm high": t["patch_on_glass_tilted_mm"][1], "stands 6 cm before": 100 * f.FOLD - 5,
        "hangs 16 cm above": 100 * f.RISE, "middle 16 mm above": 1e3 * f.PANE.above,
        "it is 14 mm wide": R["footprint_mm"]["0"][0], "on it is 53 mm": R["footprint_mm"]["60"][1],
    }
    for words, value in seen.items():
        assert words in PAGE, words
        number = re.findall(r"\d+\.?\d*", words)[0]
        digits = len(number.partition(".")[2])
        assert round(value, digits) == pytest.approx(float(number)), (words, value)
    assert plan["watts"] == 195.0 and round(plan["kg"], 1) == 4.5
    assert f"{g['narrow_arcmin']:.2f} arcminutes per pixel instead of {g['wide_arcmin']:.2f}" in PAGE
    assert 100 * R["focus"]["best_fixed"]["aperture_m"]**2 / (1e-3 * R["pupil_mm"]["34"]["full"])**2 == pytest.approx(
        8.0, abs=0.5)
    glasses, webcam = (STUDY[w.name] for w in (f.TRACKERS[0], f.TRACKERS[1]))
    assert f"{100 * webcam['hybrid']['sharp']:.0f}% of the time with a webcam 1 m away, against " \
           f"{100 * webcam['gaze']['sharp']:.0f}% for the gaze alone" in PAGE
    assert webcam["gaze"]["steady_error_deg"] == pytest.approx(3.2, abs=0.05)
    assert webcam["hybrid"]["steady_error_deg"] == pytest.approx(0.5, abs=0.1) and glasses["gaze"]["noticed"] < 0.01
    row = "| Glass needed, mm | " + " | ".join(
        f"{a:.0f} × {b:.0f}" for a, b in R["footprint_mm"].values()) + " |"
    assert row in PAGE
    # "one narrower than about 28 degrees is finer than any eye"
    ends = [f.as_seen(effective_ppd(f.narrowed(f.FULL_HD, math.radians(a)), f.STAFF_AWAY)) for a in (28.0, 29.0)]
    assert ends[0] > R["eye"]["finest_ppd"] > ends[1]


def test_the_tripod_rig_is_the_one_on_the_page():
    assert dist(RIG.wide.origin, FRONT.meet(RIG.wide.origin, scale(FRONT.normal, -1.0))) == pytest.approx(f.WIDE_AWAY)
    lens_to_glass = dist(RIG.narrow.origin, RIG.mirror.pivot)  # by way of the fixed mirror
    to_wall = dot(sub(RIG.mirror.pivot, FRONT.corner), FRONT.normal)
    assert lens_to_glass + to_wall == pytest.approx(f.PATH) and lens_to_glass == pytest.approx(f.TO_GLASS)
    again = tile_toward(RIG.wide.origin, FRONT.point(2.25, 1.25), RIG.wide.fov_h, RIG.wide.fov_v, 1920, 1080)
    assert again == RIG.wide
