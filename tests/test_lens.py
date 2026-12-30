"""Finding cameras and projectors from what they see, and keeping their light off eyes."""

import math
import random

import pytest

from mapping.blackout import cone_spans, dark_part
from mapping.lens import Beam, Lens, View, beam_from_points, calibrate_lens, pose_on_wall, turned_by
from sim.parallax import FRONT, SIDE, Wall, tile_toward
from sim.vec import add, angle_between, dist, scale, sub, unit

LENS = Lens(1280, 720, 905.0, 902.0, 652.0, 351.0, -0.06, 0.02)
CAMERA = View.toward(LENS, (0.7, 0.2, 1.1), (0.1, 3.0, 1.3))
# A home cinema projector: its picture rises, so the middle of the lens is near the picture's lower edge.
RISING = Lens(1920, 1080, 2822.0, 2822.0, 960.0, 1200.0)
PROJECTOR = Beam.from_view(View.toward(RISING, (0.9, 0.6, 0.4), (0.2, 3.0, 1.5)))


# --- lenses and places --------------------------------------------------------------------------------

def test_a_bowed_lens_undoes_its_own_bow():
    for p in ((3.0, 5.0), (640.0, 360.0), (1275.0, 700.0)):
        assert LENS.to_pixel(*LENS.slopes(p)) == pytest.approx(p, abs=1e-6)


def test_a_smaller_picture_has_the_same_lens():
    half = LENS.scaled(640, 360)
    assert half.slopes((100.0, 60.0)) == pytest.approx(LENS.slopes((200.0, 120.0)))


def test_field_of_view_across_and_corner_to_corner():
    a = Lens.from_field(1920, 1080, math.radians(70.42))
    b = Lens.from_diagonal(1920, 1080, math.radians(78.0))  # what a Logitech C920x states
    assert a.fx == pytest.approx(b.fx, rel=1e-3)


@pytest.mark.parametrize("noise,mm,degrees", [(0.0, 1e-3, 1e-4), (0.3, 12.0, 0.3)])
def test_marks_on_the_wall_tell_where_the_camera_stands(noise, mm, degrees):
    rng = random.Random(1)
    marks = [((u, w), tuple(q + rng.gauss(0.0, noise) for q in CAMERA.pixel(FRONT.point(u, w))))
             for u in (0.7, 2.2, 3.6) for w in (0.4, 1.9)]
    got, error = pose_on_wall(LENS, FRONT, marks)
    assert 1e3 * dist(got.origin, CAMERA.origin) < mm
    assert math.degrees(turned_by(got.axes, CAMERA.axes)) < degrees
    assert error < 0.01 + 1.5 * noise


def test_six_tilted_looks_at_a_board_give_the_lens():
    rng = random.Random(3)
    board = Wall((0.0, 0.0, 0.0), (1.0, 0.0, 0.0), (0.0, 0.0, 1.0), 1.0, 1.0)
    looks = []
    for _ in range(6):
        at = (rng.uniform(-0.5, 0.8), rng.uniform(-0.9, -0.5), rng.uniform(-0.4, 0.6))
        c = View.toward(LENS, at, (0.1, 0.0, 0.07))
        dots = [(0.03 * i, 0.03 * j) for i in range(8) for j in range(5)]
        looks.append([(d, tuple(q + rng.gauss(0.0, 0.1) for q in c.pixel(board.point(*d)))) for d in dots])
    got, error = calibrate_lens(1280, 720, looks)
    assert got.fx == pytest.approx(LENS.fx, rel=0.006) and got.fy == pytest.approx(LENS.fy, rel=0.006)
    assert math.dist((got.cx, got.cy), (LENS.cx, LENS.cy)) < 8.0
    assert error < 0.2
    with pytest.raises(ValueError, match="three or more"):
        calibrate_lens(1280, 720, looks[:2])


# --- projectors ----------------------------------------------------------------------------------------

def test_a_measured_projector_agrees_with_one_from_a_data_sheet():
    tile = tile_toward((1.2, 0.9, 1.2), FRONT.point(2.0, 1.1), math.radians(50), math.radians(30), 160, 90)
    beam = Beam.from_tile(tile)
    for u, v in ((0.0, 0.0), (80.0, 45.0), (151.5, 12.25)):
        assert angle_between(beam.ray(u, v), tile.ray(u, v)) < 1e-7
        x = add(tile.origin, scale(tile.ray(u, v), 2.0))
        assert beam.pixel(x) == pytest.approx((u, v), abs=1e-6)
    assert beam.pixel(sub(tile.origin, tile.axes[2])) is None  # behind it


def test_throw_ratio_is_the_data_sheets_even_with_a_shifted_lens():
    assert PROJECTOR.throw() == pytest.approx(2822.0 / 1920.0)


def test_one_flat_wall_and_a_tape_measure_give_the_whole_projector():
    """Where pixels land on the wall comes from the camera. Where the lens is takes three numbers from a tape."""
    got = Beam.from_wall(1920, 1080, PROJECTOR.origin, FRONT, PROJECTOR.wall_to_pixel(FRONT))
    for x in ((0.1, 2.0, 1.0), (1.5, 1.9, 0.9), (0.3, 2.99, 1.9)):
        assert got.pixel(x) == pytest.approx(PROJECTOR.pixel(x), abs=1e-6)


def test_a_tape_error_moves_the_mask_less_than_the_error():
    off = add(PROJECTOR.origin, (0.012, -0.012, 0.012))  # 21 mm away from the truth
    got = Beam.from_wall(1920, 1080, off, FRONT, PROJECTOR.wall_to_pixel(FRONT))
    for x in ((0.1, 1.5, 1.0), (0.3, 2.5, 1.3)):
        ray = got.ray(*PROJECTOR.pixel(x))
        rel = sub(x, got.origin)
        beside = math.sin(angle_between(ray, rel)) * dist(x, got.origin)
        assert beside < 0.021


def test_a_projector_is_found_from_places_in_a_room_but_not_from_one_flat_wall():
    rng = random.Random(2)
    places = [FRONT.point(rng.uniform(1.0, 4.0), rng.uniform(0.5, 2.2)) for _ in range(60)]
    places += [(rng.uniform(-0.5, 0.5), rng.uniform(1.6, 1.9), rng.uniform(1.0, 1.6)) for _ in range(40)]
    pairs = [(p, tuple(q + rng.gauss(0.0, 0.3) for q in PROJECTOR.pixel(p))) for p in places]
    got, error = beam_from_points(1920, 1080, pairs)
    assert dist(got.origin, PROJECTOR.origin) < 0.003
    assert got.throw() == pytest.approx(PROJECTOR.throw(), rel=0.005)
    assert error < 0.6
    with pytest.raises(ValueError, match="one plane"):
        beam_from_points(1920, 1080, pairs[:60])
    with pytest.raises(ValueError, match="six"):
        beam_from_points(1920, 1080, pairs[:5])


# --- eyes stay dark ---------------------------------------------------------------------------------------

def small(beam: Beam, by: int) -> Beam:
    """The same projector with fewer, larger pixels."""
    rays = tuple((row[0] * by, row[1] * by, row[2]) for row in beam.rays)
    return Beam(beam.width // by, beam.height // by, beam.origin, rays)


def lit_too_near(beam: Beam, spans, ball) -> int:
    """How many pixels stay lit although some of their light passes through the ball."""
    dark = {}
    for y, a, b in spans:
        dark.setdefault(y, []).append((math.floor(a), math.ceil(b)))
    middle, radius = ball
    rel = sub(middle, beam.origin)
    half = math.asin(min(1.0, radius / dist(middle, beam.origin)))
    bad = 0
    for y in range(beam.height):
        for x in range(beam.width):
            if any(a <= x < b for a, b in dark.get(y, ())):
                continue
            corners = ((x + p, y + q) for p in (0.0, 0.5, 1.0) for q in (0.0, 0.5, 1.0))
            bad += any(angle_between(beam.ray(*c), rel) < half for c in corners)
    return bad


BEAM = small(PROJECTOR, 12)


@pytest.mark.parametrize("ball", [
    ((0.5, 1.6, 0.95), 0.05), ((0.55, 2.2, 1.1), 0.17), ((0.85, 0.9, 0.55), 0.08),  # in the beam, and near the lens
    ((0.9, 0.75, 0.42), 0.12), ((1.5, 1.2, 0.8), 0.25), ((0.2, 2.9, 2.4), 0.3),  # over an edge of the picture
    ((0.7, 1.4, 0.8), 0.004),  # smaller than one pixel
], ids=["eye", "head", "near", "at the lens", "side edge", "top edge", "tiny"])
def test_no_pixel_that_reaches_the_ball_stays_lit(ball):
    spans = cone_spans(BEAM, [ball])
    assert lit_too_near(BEAM, spans, ball) == 0


def test_random_balls_from_random_projectors():
    rng = random.Random(8)
    for _ in range(40):
        fx, fy, cx, cy = (rng.uniform(*r) for r in ((20.0, 90.0), (20.0, 90.0), (0.0, 48.0), (0.0, 40.0)))
        lens = Lens(48, 27, fx, fy, cx, cy)
        place = (rng.uniform(-2.0, 2.0), rng.uniform(-1.0, 1.0), rng.uniform(0.0, 2.0))
        beam = Beam.from_view(View.toward(lens, place, (rng.uniform(-1.0, 1.0), 3.0, rng.uniform(0.5, 2.0))))
        ball = ((rng.uniform(-2.0, 2.0), rng.uniform(-1.0, 3.0), rng.uniform(0.0, 2.0)), rng.uniform(0.03, 0.4))
        assert lit_too_near(beam, cone_spans(beam, [ball]), ball) == 0, (beam, ball)


def test_the_mask_is_not_much_larger_than_it_must_be():
    ball = ((0.55, 1.8, 1.0), 0.17)
    spans, coarse = cone_spans(PROJECTOR, [ball]), small(PROJECTOR, 8)
    rel = sub(ball[0], PROJECTOR.origin)
    half = math.asin(ball[1] / dist(ball[0], PROJECTOR.origin))
    inside = sum(angle_between(coarse.ray(x + 0.5, y + 0.5), rel) < half
                 for y in range(coarse.height) for x in range(coarse.width))
    share = inside / (coarse.width * coarse.height)
    assert 0.05 < share < dark_part(PROJECTOR, spans) < 1.03 * share


def test_nobody_in_the_beam_costs_nothing_and_an_eye_at_the_lens_costs_everything():
    behind = add(PROJECTOR.origin, scale(unit(sub(PROJECTOR.origin, (0.2, 3.0, 1.5))), 1.0))
    assert cone_spans(PROJECTOR, [(behind, 0.2)]) == []
    assert cone_spans(PROJECTOR, []) == []
    at_lens = cone_spans(PROJECTOR, [((0.4, 1.5, 1.0), 0.1), (add(PROJECTOR.origin, (0.01, 0.0, 0.0)), 0.05)])
    assert dark_part(PROJECTOR, at_lens) == 1.0


def test_two_overlapping_balls_are_counted_once():
    one = cone_spans(PROJECTOR, [((0.55, 1.8, 1.0), 0.1)])
    assert dark_part(PROJECTOR, one * 2) == pytest.approx(dark_part(PROJECTOR, one))


def test_it_agrees_with_the_staffs_own_mask():
    from mapping.foveated_renderer import dark_spans

    tile = tile_toward((1.2, 0.0, 1.2), FRONT.point(2.0, 1.1), math.radians(50), math.radians(30), 320, 180)
    balls = [((0.6, 1.5, 1.2), 0.06)]
    old = {y: (a, b) for y, a, b in dark_spans(tile, balls)}
    new = {y: (a, b) for y, a, b in cone_spans(Beam.from_tile(tile), balls)}
    assert set(old) <= set(new) or len(set(old) ^ set(new)) <= 2
    for y in set(old) & set(new):
        assert new[y] == pytest.approx(old[y], abs=2.5)


def test_side_wall_gets_its_own_matrix():
    h = PROJECTOR.wall_to_pixel(SIDE)
    x = SIDE.point(0.3, 1.0)
    w = h[2][0] * 0.3 + h[2][1] * 1.0 + h[2][2]
    assert w > 0.0
    assert ((h[0][0] * 0.3 + h[0][1] + h[0][2]) / w, (h[1][0] * 0.3 + h[1][1] + h[1][2]) / w) == pytest.approx(
        PROJECTOR.pixel(x))
