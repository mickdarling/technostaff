"""The whole path from stripes to a mapped room, with a made-up projector and camera behind the real interfaces."""

import math
import random
from dataclasses import replace

import pytest

from mapping import structured_light_live as sl
from mapping.homography import apply
from mapping.lens import Beam, Lens, View, beam_from_points, pose_on_wall
from mapping.raster import light
from mapping.synthetic import FakeCamera, FakeRoom, FakeScreen, Surface
from sim.parallax import FRONT, SIDE, Wall
from sim.recovery import Plane
from sim.vec import dist, dot, sub

W, H = 320, 180
THROW = 1.47
BLOCK = Wall((0.55, 2.4, 0.5), (1.0, 0.0, 0.0), (0.0, 0.0, 1.0), 0.5, 0.6)


def projector(origin=(-0.3, 0.6, 0.5), target=(0.4, 3.0, 1.0)) -> Beam:
    f = THROW * W
    return Beam.from_view(View.toward(Lens(W, H, f, f, 0.5 * W, 0.89 * H), origin, target))


def camera(origin=(0.6, 0.3, 1.3), target=(0.5, 3.0, 1.2)) -> View:
    return View.toward(Lens.from_field(96, 54, math.radians(60)), origin, target)


def scanned(surfaces, beam, view, **options):
    clock = [0.0]

    def wait(seconds):
        clock[0] += seconds

    screen = FakeScreen(W, H, lambda: clock[0], lag=0.08)
    eye = FakeCamera(FakeRoom(surfaces, beam), view, screen, lambda: clock[0], lag=0.05)
    patterns = sl.PatternSet(W, H)
    return sl.decode(patterns, sl.capture(patterns, screen, eye, wait=wait, average=1, **options))


@pytest.fixture(scope="module")
def flat():
    return scanned([Surface(FRONT)], projector(), camera())


CORNER_BEAM, CORNER_VIEW = projector((0.6, 0.6, 0.5), (1.7, 3.0, 1.0)), camera((1.3, 0.3, 1.3), (1.6, 3.0, 1.2))


@pytest.fixture(scope="module")
def corner():
    return scanned([Surface(FRONT), Surface(SIDE, 0.5)], CORNER_BEAM, CORNER_VIEW)


# --- the patterns ------------------------------

def test_a_full_hd_projector_needs_42_patterns():
    p = sl.PatternSet(1920, 1080)
    assert len(p) == len(p.names) == len(set(p.names)) == 42


@pytest.mark.parametrize("name", ["white", "black", "x code 0", "x code 3 inverse", "y code 2", "x wave 1", "y wave 3"])
def test_a_picture_shows_the_light_it_promises(name):
    p = sl.PatternSet(64, 40)
    picture = p.picture(name)
    for x, y in ((0, 0), (7, 9), (8, 16), (63, 39)):
        assert light(picture.pixel(x, y)[0]) == pytest.approx(p.level(name, x, y), abs=0.005)


def test_settings_that_cannot_work_are_refused():
    with pytest.raises(ValueError):
        sl.PatternSet(64, 40, cell=1)
    with pytest.raises(ValueError):
        sl.PatternSet(64, 40, steps=2)


# --- decoding ------------------------------

def test_camera_pixels_learn_their_projector_pixels(flat):
    beam, view = projector(), camera()
    miss = sorted(math.dist(m.lit, beam.pixel(FRONT.meet(view.origin, view.ray(m.at)))) for m in flat)
    assert len(flat) > 1000
    assert miss[len(miss) // 2] < 0.35
    assert miss[int(0.95 * len(miss))] < 1.0


def test_dark_and_missing_pictures_are_noticed():
    p = sl.PatternSet(64, 40)
    dark = sl.Grey(8, 8, bytes(64))
    assert sl.decode(p, {n: dark for n in p.names}) == []
    with pytest.raises(ValueError, match="missing"):
        sl.decode(p, {"white": dark})
    with pytest.raises(ValueError, match="differ in size"):
        sl.decode(p, {n: (dark if n != "x wave 0" else sl.Grey(4, 4, bytes(16))) for n in p.names})


def test_burnt_out_pixels_are_not_trusted():
    p = sl.PatternSet(64, 40)
    burnt = {n: sl.Grey(1, 1, bytes([255 if n == "white" else 0])) for n in p.names}
    assert sl.decode(p, burnt) == []


def test_a_picture_taken_too_early_spoils_the_scan():
    """Why ``settle`` has to be longer than the projector and camera take together."""
    late = scanned([Surface(FRONT)], projector(), camera(), settle=0.05)
    beam, view = projector(), camera()
    good = sum(math.dist(m.lit, beam.pixel(FRONT.meet(view.origin, view.ray(m.at)))) < 2.0 for m in late)
    assert good < 200


# --- a flat wall ------------------------------

def test_four_marks_and_a_scan_give_the_whole_wall(flat):
    beam, view = projector(), camera()
    fit = sl.flat_wall(flat)
    assert fit.error < 0.6 and fit.share > 0.97
    marks = [((u, v), view.pixel(FRONT.point(u, v))) for u, v in ((1.8, 0.4), (3.9, 0.4), (3.9, 1.7), (1.8, 1.7))]
    h, true = sl.wall_to_projector(marks, fit), beam.wall_to_pixel(FRONT)
    worst = max(math.dist(apply(h, (u, v)), apply(true, (u, v))) for u in (2.1, 2.7, 3.2) for v in (0.6, 1.0, 1.5))
    assert worst < 0.5
    # On the wall that is under 3 mm.
    spot = apply(sl.invert(true), apply(h, (2.7, 1.0)))
    assert math.dist(spot, (2.7, 1.0)) < 0.003


def test_a_webcam_that_bends_lines_does_no_harm():
    """Four marks read close around themselves, against one matrix for the camera's whole picture."""
    beam, straight = projector(), camera()
    view = replace(straight, lens=replace(straight.lens, k1=-0.20))
    matches = scanned([Surface(FRONT)], beam, view)
    spots = ((2.0, 0.95), (3.5, 0.95), (3.5, 1.6), (2.0, 1.6))
    marks = [(s, view.pixel(FRONT.point(*s))) for s in spots]
    true = beam.wall_to_pixel(FRONT)
    near = sl.from_points(spots, [sl.lit_at(matches, p) for _, p in marks])
    whole = sl.wall_to_projector(marks, sl.flat_wall(matches))

    def worst(h):
        return max(math.dist(apply(h, (u, v)), apply(true, (u, v))) for u in (2.0, 2.7, 3.5) for v in (0.95, 1.6))

    assert worst(near) < 0.25 < 0.7 < worst(whole)


def test_a_mark_beside_the_light_is_not_guessed_at(flat):
    view = camera()
    lit = [m.at for m in flat]
    with pytest.raises(ValueError, match="does not reach"):
        sl.lit_at(flat, (min(x for x, _ in lit) - 6.0, 27.0))
    with pytest.raises(ValueError, match="too few"):
        sl.lit_at(flat[:5], view.pixel(FRONT.point(2.0, 1.0)))


def test_a_corner_in_the_picture_is_not_taken_for_a_flat_wall(corner):
    assert sl.flat_wall(corner).share < 0.95


def test_too_little_to_go_by_is_said_plainly():
    with pytest.raises(ValueError, match="too few spots"):
        sl.flat_wall([])
    rng = random.Random(0)
    noise = [sl.Match((rng.uniform(0, 96), rng.uniform(0, 54)), (rng.uniform(0, W), rng.uniform(0, H)), 0.5)
             for _ in range(200)]
    with pytest.raises(ValueError, match="any flat wall"):
        sl.flat_wall(noise)


def test_marks_that_are_not_quite_square_need_five_lengths():
    assert sl.quadrangle(2.0, 1.2, 2.0, 1.2, math.hypot(2.0, 1.2)) == [
        pytest.approx(p) for p in sl.rectangle(2.0, 1.2)]
    true = [(0.0, 0.0), (1.98, 0.0), (2.02, 1.21), (0.03, 1.17)]
    got = sl.quadrangle(math.dist(true[0], true[1]), math.dist(true[1], true[2]), math.dist(true[2], true[3]),
                        math.dist(true[3], true[0]), math.dist(true[0], true[2]))
    assert all(a == pytest.approx(b) for a, b in zip(got, true))
    with pytest.raises(ValueError, match="do not close"):
        sl.quadrangle(2.0, 1.0, 2.0, 1.0, 9.0)


def test_corner_pins_need_no_camera():
    pins = sl.CornerPins(W, H, sl.rectangle(2.0, 1.2))
    beam = projector()
    want = [beam.pixel(FRONT.point(1.4 + u, 0.4 + v)) for u, v in pins.marks]
    want = [(min(W, max(0, x)), min(H, max(0, y))) for x, y in want]
    for x, y in want:
        pin = pins.pins[pins.now]
        pins.nudge(x - pin[0], y - pin[1])
        pins.step()
    for spot, pixel in zip(pins.marks, want):
        assert apply(pins.matrix(), spot) == pytest.approx(pixel, abs=1e-6)
    bright = pins.picture()
    x, y = (round(v) for v in pins.pins[pins.now])
    assert max(bright.pixel(min(W - 1, x), min(H - 1, y))) == 255
    with pytest.raises(ValueError):
        sl.CornerPins(W, H, [(0.0, 0.0)])


# --- a room that is not flat ------------------------------

def test_two_walls_and_their_corner_are_found(corner):
    scan = sl.scan_room(corner, CORNER_VIEW, CORNER_BEAM, 1)
    assert len(scan.planes) == 2 and scan.miss < 0.003
    for wall in (FRONT, SIDE):
        plane = max(scan.planes, key=lambda p: dot(p.normal, wall.normal))
        assert dot(plane.normal, wall.normal) > math.cos(math.radians(1.0))
        assert abs(plane.offset - dot(wall.corner, wall.normal)) < 0.02
    at, way = sl.corner_line(*scan.planes)
    foot = at[0] - way[0] / way[2] * (at[2] - 1.0), at[1] - way[1] / way[2] * (at[2] - 1.0)
    assert math.dist(foot, (2.25, 3.0)) < 0.02  # the true corner, a metre above the floor


def test_a_plane_becomes_a_wall_of_the_right_size(corner):
    scan = sl.scan_room(corner, CORNER_VIEW, CORNER_BEAM, 1)
    n = max(range(2), key=lambda k: dot(scan.planes[k].normal, FRONT.normal))
    on_it = [scan.points[k] for k, p in scan.of_plane.items() if p == n]
    wall = sl.wall_from_plane(scan.planes[n], on_it)
    assert dot(wall.normal, FRONT.normal) > 0.999 and wall.up[2] > 0.999
    inside = sum(-0.02 <= wall.coordinates(p)[0] <= wall.width + 0.02 for p in on_it)
    assert inside > 0.97 * len(on_it)
    with pytest.raises(ValueError, match="floor"):
        sl.wall_from_plane(Plane((0.0, 0.0, 1.0), 0.0, 10), on_it)


def test_a_box_in_front_of_the_wall_stands_out():
    beam, view = projector(), camera()
    matches = scanned([Surface(FRONT), Surface(BLOCK, 0.4)], beam, view)
    scan = sl.scan_room(matches, view, beam, 1)
    offsets = sorted(-dot(p.normal, sub(FRONT.corner, (0.0, 0.0, 0.0))) - -p.offset for p in scan.planes)
    assert len(scan.planes) == 2
    assert offsets[-1] - offsets[0] == pytest.approx(0.6, abs=0.02)  # the box stands 60 cm before the wall


def test_nearly_parallel_planes_have_no_corner():
    a = Plane((0.0, -1.0, 0.0), -3.0, 10)
    lean = math.radians(1.0)
    assert sl.corner_line(a, Plane((math.sin(lean), -math.cos(lean), 0.0), -2.0, 10)) is None


def test_rays_that_never_meet_mean_a_wrong_calibration(flat):
    turned = Beam.from_view(View.toward(Lens(W, H, 470.0, 470.0, 160.0, 160.0), (-0.3, 0.6, 0.5), (-0.3, -3.0, 0.5)))
    with pytest.raises(ValueError, match="pass each other"):
        sl.scan_room(flat, camera(), turned, 1)


# --- the whole way: camera from marks, projector from a held-up board, room from both ------------------------------

def test_a_room_with_a_corner_calibrates_the_projector_by_itself(corner):
    """The camera's place comes from marks on the first wall. Both walls together then give the projector."""
    marks = [((u, v), CORNER_VIEW.pixel(FRONT.point(u, v))) for u in (3.2, 3.8, 4.4) for v in (0.6, 1.5)]
    view, _ = pose_on_wall(CORNER_VIEW.lens, FRONT, marks)
    pairs = []
    for m in corner[::7]:
        ray = view.ray(m.at)
        spots = [s for w in (FRONT, SIDE) if (s := w.meet(view.origin, ray)) and s[0] < 2.2501 and s[1] < 3.0001]
        if spots:
            pairs.append((min(spots, key=lambda s: dist(s, view.origin)), m.lit))
    beam, error = beam_from_points(W, H, pairs)
    assert dist(beam.origin, CORNER_BEAM.origin) < 0.02
    assert beam.throw() == pytest.approx(THROW, rel=0.02)
    assert error < 1.0


# --- the mesh ------------------------------

def test_the_mesh_opens_in_other_programs(corner, tmp_path):
    mesh = sl.mesh_of(sl.scan_room(corner, CORNER_VIEW, CORNER_BEAM, 1))
    assert len(mesh.vertices) > 1000 and len(mesh.triangles) > 1500
    assert len(mesh.colours) == len(mesh.vertices)
    sl.write_obj(mesh, tmp_path / "room.obj")
    sl.write_ply(mesh, tmp_path / "room.ply")
    lines = (tmp_path / "room.obj").read_text().splitlines()
    assert sum(x.startswith("v ") for x in lines) == len(mesh.vertices)
    faces = [tuple(map(int, x.split()[1:])) for x in lines if x.startswith("f ")]
    assert len(faces) == len(mesh.triangles) and min(map(min, faces)) >= 1
    assert max(map(max, faces)) <= len(mesh.vertices)
    ply = (tmp_path / "room.ply").read_text().splitlines()
    head = ply.index("end_header")
    assert ply[0] == "ply" and f"element vertex {len(mesh.vertices)}" in ply[:head]
    assert len(ply) == head + 1 + len(mesh.vertices) + len(mesh.triangles)


def test_no_triangle_bridges_the_gap_behind_a_box():
    beam, view = projector(), camera()
    mesh = sl.mesh_of(sl.scan_room(scanned([Surface(FRONT), Surface(BLOCK, 0.4)], beam, view), view, beam, 1))
    longest = max(dist(mesh.vertices[a], mesh.vertices[b]) for t in mesh.triangles for a, b in (t[:2], t[1:]))
    assert longest < 0.2  # the box stands 0.6 m off the wall


# --- how late everything is ------------------------------

@pytest.mark.parametrize("delay", [0.031, 0.113, 0.240])
def test_a_flicker_measures_the_delay(delay):
    rng = random.Random(4)
    moments = sl.flicker(8.0)
    seen = [(t, 0.2 + 0.5 * (sum(m <= t - delay for m in moments) % 2) + rng.gauss(0.0, 0.05))
            for t in (k / 30 for k in range(240))]
    got, sure = sl.measure_lag(moments, seen)
    assert got == pytest.approx(delay, abs=0.004)
    assert sure > 0.9


def test_a_camera_that_looks_elsewhere_is_noticed():
    moments = sl.flicker(8.0)
    with pytest.raises(ValueError, match="does not flicker"):
        sl.measure_lag(moments, [(k / 30, 0.4) for k in range(240)])
    with pytest.raises(ValueError, match="too few"):
        sl.measure_lag(moments, [(0.0, 0.4)])
    rng = random.Random(1)
    _, sure = sl.measure_lag(moments, [(k / 30, rng.random()) for k in range(240)])
    assert sure < 0.5
