"""Matrices, pictures and scenes: the parts every projected frame is made of."""

import math
import random
import struct
import zlib

import pytest

from mapping import homography as hg
from mapping.raster import BACKENDS, Mask, Raster, Texture, darken, dim, light, number, paint, polygon_spans, shrinkage
from mapping.scene import LINES, Panel, VirtualScene, blank, hall, write
from sim.parallax import FRONT, SIDE, drawn_at, tile_toward
from sim.vec import add, dist, scale

EYE = (0.4, 0.0, 1.62)
TILE = tile_toward((1.2, 0.9, 1.2), FRONT.point(2.0, 1.1), math.radians(50), math.radians(30), 160, 90)


# --- matrices ---------------------------------------------------------------------------------------

def test_wall_to_pixel_is_the_projector():
    h = hg.wall_to_pixel(TILE, FRONT)
    rng = random.Random(1)
    for _ in range(50):
        u, v = rng.uniform(0.0, 4.5), rng.uniform(0.0, 2.5)
        assert hg.apply(h, (u, v)) == pytest.approx(TILE.pixel(FRONT.point(u, v)))


def test_a_spot_behind_the_projector_is_not_taken_for_one_in_front():
    away = tile_toward((0.0, 1.0, 1.2), (0.0, -3.0, 1.2), 1.0, 0.6, 160, 90)  # looks away from the wall
    assert hg.weight(hg.wall_to_pixel(away, FRONT), (2.0, 1.0)) < 0.0
    assert hg.corners_of(away, FRONT) is None


@pytest.mark.parametrize("wall", [FRONT, SIDE], ids=["front", "side"])
def test_a_plane_behind_the_wall_is_seen_along_straight_lines(wall):
    """The matrix from wall to plane gives the same spot as a string from the eye."""
    plane = type(wall)(add(wall.corner, scale(wall.normal, -1.7)), wall.right, wall.up, 3.0, 2.0)
    h = hg.wall_to_plane(wall, EYE, plane)
    for u, v in ((0.2, 0.3), (1.9, 1.4), (2.8, 0.1)):
        x = plane.point(u, v)
        spot = wall.coordinates(drawn_at(wall, EYE, x))
        assert hg.apply(h, spot) == pytest.approx((u, v))


def test_four_corners_make_a_matrix_and_more_points_average_out_errors():
    rng = random.Random(4)
    true = ((1.1, 0.2, 3.0), (-0.1, 0.9, 5.0), (0.001, 0.002, 1.0))
    points = [(rng.uniform(0, 100), rng.uniform(0, 100)) for _ in range(60)]
    exact = [hg.apply(true, p) for p in points]
    four = hg.from_points([(0, 0), (100, 0), (100, 100), (0, 100)],
                          [hg.apply(true, p) for p in ((0, 0), (100, 0), (100, 100), (0, 100))])
    assert all(hg.apply(four, p) == pytest.approx(q) for p, q in zip(points, exact))
    noisy = [(x + rng.gauss(0, 0.5), y + rng.gauss(0, 0.5)) for x, y in exact]
    fitted = hg.from_points(points, noisy)
    assert max(math.dist(hg.apply(fitted, p), q) for p, q in zip(points, exact)) < 0.6
    with pytest.raises(ValueError):
        hg.from_points([(0, 0), (1, 1), (2, 2), (3, 3)], [(0, 0), (1, 0), (1, 1), (0, 1)])


def test_inverse_and_product():
    h = hg.wall_to_pixel(TILE, FRONT)
    there_and_back = hg.multiply(h, hg.invert(h))
    assert hg.apply(there_and_back, (1.3, 0.4)) == pytest.approx((1.3, 0.4))


def test_overlap_of_two_shapes():
    square, other = [(0, 0), (2, 0), (2, 2), (0, 2)], [(1, 1), (3, 1), (3, 3), (1, 3)]
    assert sorted(hg.overlap(square, other)) == [(1, 1), (1, 2), (2, 1), (2, 2)]
    assert hg.overlap(square, [(5, 5), (6, 5), (6, 6)]) == []
    assert hg.edge_distance(square, (1.0, 0.5)) == pytest.approx(0.5)
    assert hg.edge_distance(square, (1.0, -0.5)) < 0


# --- pictures ---------------------------------------------------------------------------------------

def test_png_can_be_read_back():
    r = Raster(3, 2)
    r.data[:] = bytes(range(18))
    png = r.png()
    assert png[:8] == b"\x89PNG\r\n\x1a\n" and struct.unpack(">II", png[16:24]) == (3, 2)
    length = struct.unpack(">I", png[33:37])[0]
    rows = zlib.decompress(png[41:41 + length])
    assert rows == b"\0" + bytes(range(9)) + b"\0" + bytes(range(9, 18))


def test_a_picture_of_the_wrong_length_is_refused():
    with pytest.raises(ValueError):
        Raster(2, 2, bytearray(11))


def noise(w, h, seed=2):
    rng = random.Random(seed)
    return Raster(w, h, bytearray(rng.randrange(256) for _ in range(3 * w * h)))


def test_painting_with_no_change_copies_the_picture():
    source, target = noise(20, 12), Raster(20, 12)
    paint(target, source, hg.IDENTITY, backend="python")
    assert target.data == source.data


def test_only_the_inside_of_the_clip_is_touched():
    source, target = Raster(20, 12, fill=(9, 9, 9)), Raster(20, 12)
    paint(target, source, hg.IDENTITY, [(5, 3), (15, 3), (15, 9), (5, 9)], "python")
    assert sum(b > 0 for b in target.data) == 3 * 10 * 6
    assert target.pixel(5, 3) == (9, 9, 9) and target.pixel(4, 3) == (0, 0, 0)


@pytest.mark.parametrize("backend", [b for b in BACKENDS if b != "python"])
def test_every_way_of_painting_gives_the_same_picture(backend):
    """OpenCV rounds its positions to 1/32 pixel, so on a smooth picture it may be a level or two off."""
    smooth = Raster(64, 48)
    for y in range(48):
        for x in range(64):
            smooth.data[3 * (64 * y + x):3 * (64 * y + x) + 3] = bytes((4 * x, 5 * y, 2 * (x + y)))
    h = ((0.7, 0.08, 3.0), (-0.05, 0.8, 5.0), (0.0004, 0.0006, 1.0))
    plain, fast = Raster(70, 50), Raster(70, 50)
    clip = [(6, 4), (60, 8), (55, 44), (9, 40)]
    paint(plain, smooth, h, clip, "python")
    paint(fast, smooth, h, clip, backend)
    off = sorted(abs(a - b) for a, b in zip(plain.data, fast.data))
    assert off[int(0.97 * len(off))] <= 2  # the rest is the outermost row of pixels


def test_shrinking_uses_a_smaller_copy():
    """A fine pattern of black and white, shrunk eight times, is even grey and not glitter."""
    checks = Raster(256, 256)
    for y in range(256):
        for x in range(256):
            if (x + y) % 2:
                checks.data[3 * (256 * y + x):3 * (256 * y + x) + 3] = b"\xff\xff\xff"
    h = ((8.0, 0.0, 0.0), (0.0, 8.0, 0.0), (0.0, 0.0, 1.0))
    assert shrinkage(h, 3.0, 3.0) == pytest.approx(8.0)
    target = Raster(32, 32)
    paint(target, Texture(checks), h, backend="python")
    assert min(target.data) > 120 and max(target.data) < 135


def test_spans_of_a_shape():
    assert polygon_spans([(1, 1), (4, 1), (4, 3), (1, 3)], 10, 10) == [(1, 1, 4), (2, 1, 4)]
    assert polygon_spans([(-5, -5), (50, -5), (50, 50), (-5, 50)], 4, 2) == [(0, 0, 4), (1, 0, 4)]


@pytest.mark.parametrize("backend", BACKENDS)
def test_dimming_is_in_light_not_in_numbers(backend):
    r = Raster(40, 40, fill=(200, 100, 50))
    dim(r, Mask(40, 40, fill=0.5), backend)
    for got, was in zip(r.pixel(20, 20), (200, 100, 50)):
        assert light(got) == pytest.approx(0.5 * light(was), abs=0.012)
    assert number(light(77)) == pytest.approx(77)
    with pytest.raises(ValueError):
        dim(r, Mask(3, 3), backend)


def test_darkening_rounds_outward_and_stays_inside():
    r = Raster(10, 3, fill=(255, 255, 255))
    darken(r, [(1, 2.9, 5.1), (0, -4.0, 0.5), (7, 0.0, 9.0), (2, 9.2, 99.0)])
    assert [x for x in range(10) if r.pixel(x, 1) == (0, 0, 0)] == [2, 3, 4, 5]
    assert [x for x in range(10) if r.pixel(x, 0) == (0, 0, 0)] == [0]
    assert [x for x in range(10) if r.pixel(x, 2) == (0, 0, 0)] == [9]


# --- scenes -----------------------------------------------------------------------------------------

def draw(scene, eye=EYE, only=None, tile=TILE):
    out = Raster(tile.width, tile.height)
    count = scene.draw(out, FRONT, eye, hg.wall_to_pixel(tile, FRONT), "python", only)
    return out, count


SMALL = hall(per_metre=24, text_per_metre=80)


def test_things_in_the_scene_land_where_the_viewer_must_see_them():
    """The middle of every block's near face has the block's colour, in the pixel that lights that spot."""
    picture, _ = draw(SMALL)
    for name, wins in (("near", 0), ("tall", 2), ("far", 1)):
        face = next(p for g in SMALL.solids for p in g if p.name == name and p.place.normal[1] < -0.9)
        off = add(face.middle, (0.06, 0.0, 0.06))  # off the painted lines
        at = TILE.pixel(drawn_at(FRONT, EYE, off))
        rgb = picture.pixel(int(at[0]), int(at[1]))
        assert max(range(3), key=lambda c: rgb[c]) == wins, name


def test_a_near_thing_hides_a_far_one_from_either_side():
    red = blank(FRONT, (200, 0, 0)).backdrop[0].picture
    green = blank(FRONT, (0, 200, 0)).backdrop[0].picture
    def at(depth, picture, name):
        corner = add(FRONT.point(1.5, 0.8), scale(FRONT.normal, -depth))
        return [Panel(name, type(FRONT)(corner, FRONT.right, FRONT.up, 1.0, 0.8), picture)]
    for groups in ([at(1.0, red, "a"), at(2.0, green, "b")], [at(2.0, green, "b"), at(1.0, red, "a")]):
        scene = VirtualScene([], groups)
        picture, _ = draw(scene)
        spot = TILE.pixel(drawn_at(FRONT, EYE, add(FRONT.point(1.9, 1.1), scale(FRONT.normal, -1.0))))
        assert picture.pixel(int(spot[0]), int(spot[1])) == (200, 0, 0)


def test_a_part_of_the_picture_is_that_part_of_the_whole():
    whole, _ = draw(SMALL)
    box = [(1.2, 0.8), (2.2, 0.8), (2.2, 1.6), (1.2, 1.6)]
    part, _ = draw(SMALL, only=box)
    h = hg.invert(hg.wall_to_pixel(TILE, FRONT))
    inside = 0
    for y in range(TILE.height):
        for x in range(TILE.width):
            u, v = hg.apply(h, (x + 0.5, y + 0.5))
            if 1.2 < u < 2.2 and 0.8 < v < 1.6:
                inside += 1
                assert max(abs(a - b) for a, b in zip(part.pixel(x, y), whole.pixel(x, y))) <= 40  # other copy sizes
            elif not (1.19 < u < 2.21 and 0.79 < v < 1.61):
                assert part.pixel(x, y) == (0, 0, 0)
    assert inside > 500


def test_what_is_hidden_is_not_drawn():
    page = SMALL.solids[-1][0]
    middle = FRONT.coordinates(drawn_at(FRONT, EYE, page.middle))
    box = [(middle[0] + a, middle[1] + b) for a, b in ((-0.05, -0.05), (0.05, -0.05), (0.05, 0.05), (-0.05, 0.05))]
    part, count = draw(SMALL, only=box)
    order = [p.name for p in SMALL.panels(EYE)]
    assert count == len(order) - order.index("scroll") and any(part.data)  # the page, and what is nearer than it
    assert draw(SMALL)[1] == 1 + len(order)


def test_a_box_elsewhere_draws_nothing():
    assert draw(SMALL, only=[(9.0, 9.0), (10.0, 9.0), (10.0, 10.0)])[1] == 0


def test_details_are_listed_best_first():
    assert [d.name for d in SMALL.details()] == ["scroll", "tall", "far", "near"]
    page = SMALL.details()[0]
    assert dist(page.at, SMALL.solids[-1][0].middle) == 0.0 and page.weight == 1.0


def test_letters_are_five_by_seven():
    r = Raster(14, 9)
    end = write(r, "T.", 1, 1, 1, (255, 255, 255))
    assert end == 13
    rows = ["".join("#" if r.pixel(x, y)[0] else "." for x in range(14)) for y in range(9)]
    assert rows[1] == ".#####........" and rows[7] == "...#....##...." and rows[0] == rows[8] == "." * 14
    assert len(LINES) == 6
