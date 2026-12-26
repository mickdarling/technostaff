"""Structured light, self-calibration, reconstruction, painting and re-lock."""

import math
import random
import statistics

import pytest

from sim.calibration import calibrate, pointing_error, relock
from sim.painting import (
    BLACK,
    CYAN,
    GOLD,
    Decal,
    ViewerLocked,
    flat_screen_frame,
    landing_point,
    paint,
    percentile,
    registration_errors,
    render_positions,
    sigil,
)
from sim.recovery import find_planes, fuse
from sim.staff import Projector, RingCamera, Staff, aim, tilted
from sim.structured_light import (
    CELL,
    PERIOD,
    Scanner,
    fine_position,
    gray_decode,
    gray_encode,
    gray_level,
    pattern_count,
    scan_poses,
    scan_seconds,
    triangulate,
)
from sim.vec import along, angle_between, dot, matvec, rotation, sub, unit

MRAD = 1e-3
CHECK_POSES = [aim(math.radians(a), math.radians(e)) for a in range(0, 360, 45) for e in (-30, 0, 30)]


# --- structured light ----------------------------------------------------------

def test_gray_code_round_trip_and_single_bit_steps():
    for n in range(2048):
        assert gray_decode(gray_encode(n)) == n
        assert bin(gray_encode(n) ^ gray_encode(n + 1)).count("1") == 1


def test_full_scan_takes_about_three_minutes():
    assert pattern_count() == 2 * (8 + 7) + 8 + 2  # 160 columns and 90 rows of cells
    assert 150 < scan_seconds(len(scan_poses())) < 210


def test_phase_repairs_a_gray_step_misread_at_a_cell_edge():
    for x in (0.3, 7.9, 8.1, 500.25, 1279.6):
        phase = math.remainder(2 * math.pi * x / PERIOD, 2 * math.pi)
        cell = int(x // CELL)
        nearest_neighbour = cell + (1 if x / CELL - cell > 0.5 else -1)
        for guess in (cell, nearest_neighbour):
            assert fine_position(guess, phase) == pytest.approx(x)


def test_wide_camera_pixels_blur_gray_edges_but_not_cells():
    blur = 1 + RingCamera().pitch * Projector().fx
    assert 4 < blur < CELL  # one ring pixel spans several projector pixels
    for cell in range(1, 40):
        middle = (cell + 0.5) * CELL
        for bit in range(6):
            assert gray_level(middle, bit, 160, blur) == (gray_encode(cell) >> bit) & 1
    assert gray_level(8.0, 0, 160, blur) == pytest.approx(0.5)  # exactly on an edge


def test_scanner_refuses_a_camera_too_coarse_for_the_code(twin):
    with pytest.raises(ValueError):
        Scanner(twin.scene, twin.truth, RingCamera(pitch=math.radians(0.4)), twin.base)


def test_dimmer_beam_finds_less_of_the_room(twin):
    pose = [aim(0.0, 0.0)]
    counts = []
    for od in (0.5, 2.0):
        staff = Staff(twin.truth.params, Projector(filter_od=od))
        counts.append(len(Scanner(twin.scene, staff, twin.ring, twin.base, 15).scan(pose)))
    assert counts[1] < 0.5 * counts[0]


def test_decoding_is_accurate_to_a_pixel(twin):
    optics, errors = {}, []
    for c in random.Random(0).sample(twin.matches, 400):
        o = optics.setdefault(c.pose, twin.truth.at(c.pose))
        ray = twin.ring.ray(c.cam, c.ix, c.iy)
        hit = twin.scene.raycast(twin.base.point(ray[0]), twin.base.dir(ray[1]))
        px = o.project(twin.base.inv_point(hit.point))
        errors.append(math.hypot(px[0] - c.u, px[1] - c.v))
    assert statistics.median(errors) < 1.5


def test_triangulate_recovers_a_known_point():
    x = (1.0, 2.0, 0.5)
    o1, o2 = (0.0, 0.0, 1.4), (0.0, 0.0, 1.65)
    t1, t2, miss = triangulate(o1, unit(sub(x, o1)), o2, unit(sub(x, o2)))
    assert along(o1, unit(sub(x, o1)), t1) == pytest.approx(x)
    assert miss < 1e-12


# --- calibration -----------------------------------------------------------------

def test_calibration_removes_build_errors(twin):
    before = pointing_error(twin.truth, twin.nominal, CHECK_POSES)
    after = pointing_error(twin.truth, twin.estimate, CHECK_POSES)
    assert statistics.median(before) > 8 * MRAD  # the problem was real
    assert statistics.median(after) < 0.6 * MRAD  # about one projector pixel
    assert max(after) < 1.5 * MRAD


def test_calibration_needs_tilt_diversity(twin):
    """One level sweep leaves elevation errors hiding as depth errors."""
    level = [c for c in twin.matches if abs(c.pose.beta - aim(0, math.radians(-2)).beta) < 1e-9]
    assert len(level) > 1000
    blind = calibrate(twin.nominal, twin.ring, level)
    one_level = statistics.median(pointing_error(twin.truth, blind, CHECK_POSES))
    all_levels = statistics.median(pointing_error(twin.truth, twin.estimate, CHECK_POSES))
    assert one_level > 3 * all_levels


def test_floor_is_a_cross_check_not_a_crutch(twin):
    epipolar = calibrate(twin.nominal, twin.ring, twin.matches, use_floor=False)
    assert statistics.median(pointing_error(twin.truth, epipolar, CHECK_POSES)) < 0.6 * MRAD


# --- reconstruction ----------------------------------------------------------------

def test_mesh_lies_on_the_real_surfaces(twin):
    errors = []
    for key in random.Random(1).sample(list(twin.grid), 600):
        o, d = twin.ring.ray(*key)
        hit = twin.scene.raycast(twin.base.point(o), twin.base.dir(d))
        gap = sub(twin.base.point(twin.grid[key].point), hit.point)
        errors.append(abs(dot(gap, hit.normal)))
    assert statistics.median(errors) < 0.008
    assert percentile(errors, 0.9) < 0.015
    assert percentile(errors, 0.99) < 0.040


def test_corner_points_end_up_on_the_right_wall(twin):
    """Largest-first extraction alone lets big planes steal their neighbours' points."""

    def strays(grid, planes) -> int:
        """Vertices on a plane that misses the true surface by over 25 mm."""
        count = 0
        for key, vx in grid.items():
            if vx.plane < 0:
                continue
            o, d = twin.ring.ray(*key)
            hit = twin.scene.raycast(twin.base.point(o), twin.base.dir(d))
            p, spot = planes[vx.plane], twin.base.inv_point(hit.point)
            count += abs(dot(p.normal, spot) - p.offset) > 0.025
        return count

    greedy = fuse(twin.matches, twin.estimate, twin.ring)
    planes = find_planes(greedy)
    before = strays(greedy, planes)
    after = strays(twin.grid, twin.mesh.planes)
    assert before > 100
    assert after < 0.4 * before


def test_main_planes_are_found_square_and_in_place(twin):
    size = twin.scene.shell.size
    wanted = {
        "floor": ((0, 0, 1), 0.0), "ceiling": ((0, 0, -1), -size[2]),
        "x1": ((-1, 0, 0), -(size[0] - twin.base.t[0])), "y0": ((0, 1, 0), -twin.base.t[1]),
    }
    for name, (normal, offset) in wanted.items():
        best = min(twin.mesh.planes, key=lambda p: angle_between(p.normal, normal)
                   + abs(p.offset - offset))
        assert math.degrees(angle_between(best.normal, normal)) < 0.5, name
        assert abs(best.offset - offset) < 0.015, name


def test_scan_covers_most_of_the_reachable_room(twin):
    """Of ring pixels within the elevations the beam was aimed at."""
    from conftest import STRIDE

    ring, reachable = twin.ring, 0
    for iy in range(STRIDE // 2, ring.rows, STRIDE):
        el = math.degrees(ring.el_min + (iy + 0.5) * ring.pitch)
        reachable += ring.count * len(range(STRIDE // 2, ring.cols, STRIDE)) * (-50 < el < 46)
    seen = sum(-50 < math.degrees(ring.el_min + (k[2] + 0.5) * ring.pitch) < 46 for k in twin.grid)
    assert seen / reachable > 0.85


# --- painting ----------------------------------------------------------------------

def frame_at(twin, az, el, staff=None, width=96, height=54):
    staff = staff or twin.estimate
    pose = aim(math.radians(az), math.radians(el))
    return pose, render_positions(twin.mesh, staff.at(pose), _identity(), width, height)


def _identity():
    from sim.vec import Rigid

    return Rigid()  # the map lives in the staff frame at scan time


def errors_at(twin, az, el):
    pose, frame = frame_at(twin, az, el)
    # Judge in the room frame, through the true optics.
    frame.position = [None if p is None else twin.base.point(p) for p in frame.position]
    return registration_errors(frame, twin.truth.at(pose), twin.base, twin.scene)


@pytest.mark.parametrize("az, el", [(0, 0), (90, 10), (200, -15), (270, 5), (45, 35)])
def test_painted_content_lands_where_intended(twin, az, el):
    errors = errors_at(twin, az, el)
    assert len(errors) > 150
    assert statistics.median(errors) < 0.006
    assert percentile(errors, 0.9) < 0.030


def test_uncorrected_projection_is_far_worse(twin):
    pose = aim(math.radians(45), math.radians(10))
    naive = flat_screen_frame(twin.nominal.at(pose), twin.base, 3.0, 96, 54)
    bad = registration_errors(naive, twin.truth.at(pose), twin.base, twin.scene)
    good = errors_at(twin, 45, 10)
    assert statistics.median(bad) > 25 * statistics.median(good)


def test_mesh_rasteriser_agrees_with_ray_tracing(twin):
    """Same room point whether reached by the GPU matrix or by tracing rays."""
    pose, frame = frame_at(twin, 270, 0)
    optics = twin.estimate.at(pose)
    plane = min(twin.mesh.planes, key=lambda p: angle_between(p.normal, (0, 1, 0)))
    checked = 0
    for j in range(6, 48, 6):
        for i in range(6, 90, 6):
            p = frame.position[j * 96 + i]
            if p is None or abs(dot(p, plane.normal) - plane.offset) > 1e-6:
                continue
            o, d = optics.virtual_ray(*frame.pixel_centre(i, j))
            t = (plane.offset - dot(o, plane.normal)) / dot(d, plane.normal)
            assert math.dist(p, along(o, d, t)) < 1e-5
            checked += 1
    assert checked > 40


def test_unmapped_surfaces_stay_dark(twin):
    pose, frame = frame_at(twin, 0, 0)
    frame.position[10] = None
    paint(frame, lambda p: GOLD)
    assert frame.colour[10] == BLACK
    assert frame.colour.count(GOLD) > 0.8 * len(frame.colour)


def test_viewer_locked_illusion_is_right_from_the_viewers_eye(twin):
    """Across the chimney corner, light must arrive on the intended sight line."""
    eye = (1.0, 0.8, 1.65)
    illusion = ViewerLocked(eye, (3.4, 4.85, 1.6), 0.18)
    pose = aim(math.radians(75), 0.0)
    frame = render_positions(twin.mesh, twin.estimate.at(pose), _identity(), 96, 54)
    optics, off, names = twin.truth.at(pose), [], set()
    for j in range(3, 54, 5):
        for i in range(3, 96, 5):
            p = frame.position[j * 96 + i]
            hit = p and landing_point(optics, twin.base, twin.scene, *frame.pixel_centre(i, j))
            if not hit or illusion.coordinates(twin.base.point(p)) is None:
                continue
            if max(map(abs, illusion.coordinates(twin.base.point(p)))) > 1:
                continue
            off.append(angle_between(sub(twin.base.point(p), eye), sub(hit.point, eye)))
            names.add(hit.name)
    assert len(off) > 30
    assert len(names) >= 2  # really does cross a depth edge
    assert statistics.median(off) < 3 * MRAD


def test_decal_only_paints_its_own_surface():
    decal = Decal((0, 0, 1), (1, 0, 0), (0, 0, 1), 0.5, picture=lambda x, y: CYAN)
    assert decal((0.02, 0.1, 1.1)) == CYAN
    assert decal((0.50, 0.1, 1.1)) == BLACK
    assert sigil(2.0, 0.0) == BLACK
    assert sigil(0.96, 0.0) == CYAN


# --- re-lock -------------------------------------------------------------------------

def test_relock_after_a_bump(twin):
    """Staff knocked 1.8 degrees and 25 mm: ring bearings to the map recover it."""
    from sim.vec import Rigid

    rng = random.Random(4)
    before = Rigid()
    after = tilted(before, (0.02, -0.015, 0.018), (0.020, -0.015, 0.0))
    landmarks, bearings, centres = [], [], []
    for key in rng.sample(list(twin.grid), 60):
        x = twin.grid[key].point
        cam, ix, iy = twin.ring.project(after.inv_point(x))
        o, d = twin.ring.ray(cam, ix, iy)
        jitter = rotation(tuple(rng.gauss(0, 0.5 * MRAD) for _ in range(3)))
        landmarks.append(x)
        bearings.append(matvec(jitter, d))
        centres.append(o)
    for i in range(6):  # moved furniture
        bearings[i] = unit((bearings[i][0] + 0.2, bearings[i][1], bearings[i][2]))
    found = relock(landmarks, bearings, centres, before)
    probe = (3.0, 0.0, 1.6)
    assert math.dist(before.point(probe), after.point(probe)) > 0.03
    assert math.dist(found.point(probe), after.point(probe)) < 0.004
