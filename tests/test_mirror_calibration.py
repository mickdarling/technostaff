"""A second projector and its mirror, found from dots on the wall."""

import math
import random
from dataclasses import replace
from pathlib import Path

import pytest

from demos import living_room_demo as demo
from demos.second_projector import as_it_stands, by_tape, misplaced
from mapping import mirror_calibration as mc
from mapping.foveated_renderer import SteeringMirror, onto
from mapping.homography import apply, invert
from mapping.lens import Beam, Lens, View
from mapping.raster import BACKENDS, Raster, paint
from mapping.structured_light_live import Grey, Match, PatternSet
from sim.foveated_projection import SERVO_STEP
from sim.vec import add, dist, dot, scale, sub, unit

PAGE = (Path(__file__).resolve().parent.parent / "docs/FOVEATED_PROJECTION.md").read_text()
RIG, VIEW = by_tape()
WALL = RIG.wall
needs_numpy = pytest.mark.skipif("numpy" not in BACKENDS, reason="needs numpy")


# --- the dots ----------------------------------------------------------------------------------------------------

SMALL = mc.Dots(320, 180, size=0.022)


def seen(dots=SMALL, h=((1.4, 0.05, 20.0), (0.02, 1.3, 15.0), (1e-4, 5e-5, 1.0)), size=(480, 270), lamp=20, spoil=None):
    """The dots as a camera sees them, with some lamplight."""
    out = {}
    for name in dots.names:
        shown = Raster(*size)
        paint(shown, dots.picture(name), invert(h))
        if spoil:
            spoil(name, shown)
        out[name] = Grey(*size, bytes(min(255, lamp + v * 2 // 3) for v in shown.data[::3]))
    return out, h


def test_every_dot_spells_its_number():
    dots = mc.Dots(1920, 1080)
    assert dots.names == ["black", "all", "bit 0", "bit 1", "bit 2", "bit 3"] and len(dots.places()) == 15
    assert not any(dots.picture("black").data)
    pictures = {n: dots.picture(n) for n in dots.names}
    for n, (x, y) in dots.places().items():
        on = [pictures[f"bit {k}"].pixel(int(x), int(y))[0] == 255 for k in range(4)]
        assert sum(1 << k for k, v in enumerate(on) if v) == n and pictures["all"].pixel(int(x), int(y)) == (255,) * 3
    lit = sum(v > 0 for v in pictures["all"].data[::3])
    assert lit == pytest.approx(15 * math.pi * dots.radius**2, rel=0.01)


def test_dots_are_found_and_named():
    pictures, h = seen()
    found = mc.read_dots(SMALL, pictures)
    assert len(found) == 15 and [p for p, _ in found] == list(SMALL.places().values())
    assert max(math.dist(q, apply(h, p)) for p, q in found) < 0.25


def test_a_dot_that_is_cut_off_or_covered_is_left_out():
    off = ((1.4, 0.05, -85.0), (0.02, 1.3, 15.0), (1e-4, 5e-5, 1.0))  # the three on the left hang over the edge
    found = mc.read_dots(SMALL, seen(h=off)[0])
    assert len(found) == 12 and min(p[0] for p, _ in found) > 40

    def sunbeam(name, picture):  # a bright patch that comes with every picture but the black one
        if name != "black":
            picture.fill(150, 100, 120, 60, (255, 255, 255))

    left = mc.read_dots(SMALL, seen(spoil=sunbeam)[0])
    h = seen()[1]
    assert 10 <= len(left) < 15 and max(math.dist(q, apply(h, p)) for p, q in left) < 0.25


def test_a_dark_wall_has_no_dots():
    black = Grey(64, 36, bytes(64 * 36))
    assert mc.read_dots(SMALL, {n: black for n in SMALL.names}) == []


# --- by way of the first projector ---------------------------------------------------------------------------------

def test_a_bent_lens_does_not_matter():
    """The camera bows straight lines by up to 5 pixels, some 15 mm. Read through the stripes nothing is left of it."""
    to_pixel = onto(RIG.wide, WALL)
    lens = replace(Lens.from_field(960, 540, math.radians(75.0)), k1=-0.04)
    camera = View.toward(lens, add(WALL.point(1.9, 1.4), scale(WALL.normal, 3.2)), WALL.point(2.25, 1.25))
    rng, matches = random.Random(1), []
    for i in range(110):
        for j in range(62):
            spot = 0.3 + 0.036 * i, 0.15 + 0.036 * j
            at, lit = camera.pixel(WALL.point(*spot)), apply(to_pixel, spot)
            matches.append(Match(at, (lit[0] + rng.gauss(0, 0.2), lit[1] + rng.gauss(0, 0.2)), 1.0))
    through = mc.Through(matches, to_pixel)
    straight = replace(camera, lens=replace(lens, k1=0.0))
    for spot in ((0.6, 0.4), (3.8, 2.1), (2.2, 1.2), (1.1, 1.9)):
        at = camera.pixel(WALL.point(*spot))
        assert math.dist(through.wall(at), spot) < 5e-4 and math.dist(through.pixel(spot), at) < 0.2
    assert math.dist(straight.pixel(WALL.point(0.6, 0.4)), camera.pixel(WALL.point(0.6, 0.4))) > 4.0
    assert through.wall((5.0, 5.0)) is None and through.pixel((-0.5, 0.2)) is None


# --- the mirror ----------------------------------------------------------------------------------------------------

def test_leaning_axes_are_undone():
    m = SteeringMirror((0.3, 1.0, 0.9), unit((0.2, 0.9, -0.5)), unit((0.05, 0.02, 1.0)), 0.004, (0.02, -0.013))
    square = replace(m, skew=(0.0, 0.0))
    assert dot(square.pitch_axis, unit(square.yaw_axis)) == pytest.approx(0.0, abs=1e-12)
    assert abs(dot(m.pitch_axis, unit(m.yaw_axis))) > 0.01
    for yaw, pitch in ((0.0, 0.0), (0.4, -0.2), (-0.7, 0.3), (0.1, 0.4)):
        assert m.angles(m.normal(yaw, pitch)) == pytest.approx((yaw, pitch), abs=1e-9)


def test_a_measured_projector_is_mirrored_like_one_from_a_data_sheet():
    tile, beam = RIG.narrow, Beam.from_view(VIEW)
    spot = WALL.point(2.0, 1.4)
    angles = RIG.mirror.aim(tile, spot)
    assert RIG.mirror.aim(beam, spot) == pytest.approx(angles, abs=1e-9)
    a, b = (invert(onto(RIG.mirror.mirrored(p, *angles), WALL)) for p in (tile, beam))
    for p in ((0.0, 0.0), (1920.0, 0.0), (960.0, 540.0), (100.0, 1000.0)):
        assert math.dist(apply(a, p), apply(b, p)) < 1e-9


def readings(real, view, angles, rng, noise=5e-4, step=0.0, sign=(1, 1), knock=None):
    """What a camera would report: the servos feel the nearest step and stand within half of one."""
    out = []
    for k, a in enumerate(angles):
        felt = [round(v / step) * step if step else v for v in a]
        true = [s * (v + rng.uniform(-0.5, 0.5) * step) for s, v in zip(sign, felt)]
        mirror = knock(real.mirror) if knock and k >= len(angles) // 2 else real.mirror
        to_wall = mc.lands(view, mirror, WALL, *true)
        spots = [(p, (s[0] + rng.gauss(0, noise), s[1] + rng.gauss(0, noise)))
                 for p in mc.Dots(1920, 1080).places().values()
                 if (s := apply(to_wall, p)) and 0.0 < s[0] < WALL.width and 0.0 < s[1] < WALL.height]
        out.append(mc.Reading(felt[0], felt[1], tuple(spots)))
    return out


@pytest.mark.parametrize("seed", range(4))
def test_a_centimetre_and_three_degrees_off_become_two_millimetres(seed):
    rng = random.Random(seed)
    real, view = as_it_stands(RIG, VIEW, rng)
    assert 0.005 < dist(view.origin, VIEW.origin) < 0.04  # moved until its light fell on the middle of the glass
    face, n, side, along = real.mirror.glass(0.0, 0.0)
    start, ray = sub(view.origin, face), view.ray((960.0, 540.0))
    hit = sub(start, scale(ray, dot(start, n) / dot(ray, n)))
    assert max(abs(dot(hit, side)), abs(dot(hit, along))) < 0.0031
    dozen, _ = mc.settings(VIEW, RIG.mirror, WALL, 4, 3)
    got = mc.fit(VIEW, RIG.mirror, WALL, readings(real, view, dozen, rng))
    before = misplaced(RIG, VIEW, real, view)[1]
    after = misplaced(replace(RIG, mirror=got.mirror), got.view, real, view)[1]
    assert before > 0.25 and after < 0.002 and got.error < 0.001
    assert got.spots > 120 and max(got.moved.values()) < 4.0


def test_servos_that_know_their_angle_to_a_step():
    worst = []
    for seed in range(4):
        rng = random.Random(seed)
        real, view = as_it_stands(RIG, VIEW, rng)
        learn, test = mc.settings(VIEW, RIG.mirror, WALL)
        got = mc.judged(VIEW, RIG.mirror, WALL, readings(real, view, [*learn, *test], rng, step=SERVO_STEP), 3,
                        SERVO_STEP)
        assert got.good, got.remarks
        assert got.settings == len(learn) + len(test) == 27 and got.fit.error < 0.001 < got.check < 0.007
        worst.append(misplaced(replace(RIG, mirror=got.fit.mirror), got.fit.view, real, view)[1])
    assert max(worst) < 0.003 and sorted(worst)[1] < 0.002


def test_a_dot_cut_in_half_does_no_harm():
    """A dot on the wall's upper edge: half of it is missing, so its middle is read 12 mm too low."""
    rng = random.Random(8)
    real, view = as_it_stands(RIG, VIEW, rng)
    some = readings(real, view, sum(mc.settings(VIEW, RIG.mirror, WALL), []), rng)
    cut = [replace(r, spots=tuple((p, (s[0], s[1] - 0.012 * (s[1] > 2.47))) for p, s in r.spots)) for r in some]
    assert cut != some
    got = mc.judged(VIEW, RIG.mirror, WALL, cut)
    assert got.good and 0.0 < got.fit.strays < 0.05
    assert misplaced(replace(RIG, mirror=got.fit.mirror), got.fit.view, real, view)[1] < 0.002


def test_it_says_when_something_moved():
    rng = random.Random(5)
    real, view = as_it_stands(RIG, VIEW, rng)
    angles = sum(mc.settings(VIEW, RIG.mirror, WALL), [])
    knocked = readings(real, view, angles, rng, step=SERVO_STEP,
                       knock=lambda m: replace(m, pivot=add(m.pivot, (0.01, 0.0, 0.01))))
    got = mc.judged(VIEW, RIG.mirror, WALL, knocked, 3, SERVO_STEP)
    assert not got.good and " meanwhile" in " ".join(got.remarks)


@pytest.mark.parametrize("sign, name", [((-1, 1), "outer"), ((1, -1), "inner")])
def test_it_names_the_motor_that_turns_the_wrong_way(sign, name):
    rng = random.Random(6)
    real, view = as_it_stands(RIG, VIEW, rng)
    angles = sum(mc.settings(VIEW, RIG.mirror, WALL, 4, 3), [])
    got = mc.judged(VIEW, RIG.mirror, WALL, readings(real, view, angles, rng, step=SERVO_STEP, sign=sign), 3,
                    SERVO_STEP)
    assert not got.good and f"the motor on the mirror's {name} axis turns the other way round" in got.remarks[0]
    assert sum("other way round" in r for r in got.remarks) == 1


def test_it_says_when_too_little_was_seen():
    rng = random.Random(7)
    real, view = as_it_stands(RIG, VIEW, rng)
    angles = sum(mc.settings(VIEW, RIG.mirror, WALL), [])
    some = readings(real, view, angles, rng)
    blind = [replace(r, spots=()) if k % 3 == 0 or k > 23 else r for k, r in enumerate(some)]
    got = mc.judged(VIEW, RIG.mirror, WALL, blind)
    text = " ".join(got.remarks)
    assert "showed too few dots" in text and "no dots were seen at the settings kept for checking" in text
    with pytest.raises(ValueError, match="at least four settings"):
        mc.judged(VIEW, RIG.mirror, WALL, [replace(r, spots=()) for r in some])


# --- brightness ----------------------------------------------------------------------------------------------------

def test_equal_numbers_give_the_share_whatever_the_camera_makes_of_light():
    for curve in (1.0, 1.8, 2.2, 2.6):
        def sees(share, curve=curve):
            return 255.0 * (0.02 + 0.6 * share) ** (1.0 / curve)

        greys = [sees(s) for s in mc.SHARES]
        for share in (0.08, 0.2, 0.33, 0.5, 0.95):
            assert mc._equal(sees(share), greys) == pytest.approx(share, rel=0.10 if curve == 1.0 else 0.03)
        assert mc._equal(sees(1.2), greys) == pytest.approx(1.2, rel=0.06)
    assert mc._equal(254.0, [10, 20, 30, 40, 50, 60, 70]) is None  # white is burnt out
    assert mc._equal(200.0, [90, 130, 180, 252, 255, 255, 255]) is None  # between the last good grey and a burnt one
    assert mc._equal(150.0, [90, 130, 180, 252, 255, 255, 255]) == pytest.approx(0.17, abs=0.02)


def test_a_wrong_filter_is_named():
    def said(needed, most, uneven=0.02):
        return " ".join(mc.LightMatch(900.0, (1.0, 1.0, 1.0), needed, most, uneven).remarks())

    assert said(0.7, 1.4) == "" and "would need 1.6 times its light" in said(1.6, 3.0)
    assert "grey filter of density 0.7" in said(0.1, 0.2) and "uneven by 12 %" in said(0.7, 0.9, 0.12)


def test_a_yellow_projector_gets_its_colours_held_back():
    light = mc.LightMatch(700.0, (0.82, 0.87, 1.0), 0.6, 0.9, 0.02)
    fit = mc.MirrorFit(VIEW, RIG.mirror, 0.001, 300, 0.0, {})
    rig = mc.paired(RIG, fit, light)
    assert rig.tint == light.tint and rig.narrow_lumens == 700.0 and isinstance(rig.narrow, Beam)
    assert mc.paired(RIG, fit).narrow_lumens == RIG.narrow_lumens


def test_the_page_tells_the_same_story():
    learn, test = mc.settings(VIEW, RIG.mirror, WALL)
    assert f"shows {len(mc.Dots(1920, 1080).places())} numbered dots at {len(learn) + len(test)} mirror angles" in PAGE
    assert "Three of the 27 angles are kept back" in PAGE and len(test) == 3
    seconds = 0.25 * (27 * len(mc.Dots(1920, 1080).names) + len(PatternSet(1920, 1080)) + 3 * (1 + len(mc.SHARES)))
    assert 50 < seconds < 65  # and the mirror has to turn, and the solver to think
    assert "about a minute and a half on a real rig, most of it waiting for the projector" in PAGE


# --- all of it, by photographs -------------------------------------------------------------------------------------

@needs_numpy
def test_the_whole_routine_with_a_made_up_camera(tmp_path):
    from demos.second_projector import TINTED, second_projector

    heard = []
    got = second_projector(tmp_path, pixels=640, say=heard.append)
    assert got["before_mm"] > 200.0 and got["after_mm"] < 4.5 and got["after_median_mm"] < 1.0
    assert got["dots"] > 330 and got["check_mm"] < 7.0 and got["remarks"] == 0
    assert got["blue"] == 1.0 and got["red"] == pytest.approx(TINTED[2], abs=0.03) and got["uneven"] < 0.05
    assert (tmp_path / "calibrated.png").exists() and "Careful" not in " ".join(heard)


def test_the_command_is_wired(tmp_path, monkeypatch):
    from demos import second_projector as sp

    asked = []
    monkeypatch.setattr(sp, "second_projector", lambda folder, say: asked.append(folder))
    assert demo.main(["foveate", "--calibrate", "--out", str(tmp_path)]) == 0 and asked == [tmp_path]


@pytest.mark.skipif("numpy" in BACKENDS, reason="only without numpy")
def test_without_numpy_it_says_what_to_install(tmp_path):
    said = []
    assert demo.main(["foveate", "--calibrate", "--out", str(tmp_path)], say=said.append) == 2
    assert "requirements-live.txt" in " ".join(said)
