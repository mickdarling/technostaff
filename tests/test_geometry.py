"""Vector algebra, solver, ray casting and the mirror kinematics."""

import math
import random

import pytest

from sim.calibration import random_build
from sim.room import Box, Cylinder, Person, Scene, Shell, Sphere, default_room
from sim.solve import levenberg_marquardt, solve_linear
from sim.staff import (
    ColinearCamera,
    Projector,
    RingCamera,
    Staff,
    StaffParams,
    aim,
    tilted,
    upright,
)
from sim.structured_light import triangulate
from sim.vec import (
    along,
    angle_between,
    azel,
    det,
    direction,
    dot,
    matmul,
    norm,
    rotation,
    segment_distance,
    sub,
    transpose,
    unit,
)

IDEAL = Staff(StaffParams())
AS_BUILT = Staff(random_build(StaffParams(), seed=5))


# --- algebra ------------------------------------------------------------------

def test_rotation_is_orthonormal_and_right_handed():
    r = rotation((0.3, -1.1, 0.7))
    product = matmul(r, transpose(r))
    for i in range(3):
        for j in range(3):
            assert product[i][j] == pytest.approx(float(i == j), abs=1e-12)
    assert det(r) == pytest.approx(1.0)


def test_segment_distance_against_brute_force():
    rng = random.Random(0)
    for _ in range(60):
        p1, q1, p2, q2 = ([rng.uniform(-1, 1) for _ in range(3)] for _ in range(4))
        brute = min(
            math.dist(along(p1, sub(q1, p1), i / 60), along(p2, sub(q2, p2), j / 60))
            for i in range(61) for j in range(61))
        exact = segment_distance(p1, q1, p2, q2)
        assert exact <= brute + 1e-12
        assert exact == pytest.approx(brute, abs=0.02)


def test_linear_solver():
    a = [[0.0, 2.0, 1.0], [1.0, -1.0, 0.0], [3.0, 0.0, -2.0]]
    x = [0.5, -1.5, 2.0]
    b = [sum(r[i] * x[i] for i in range(3)) for r in a]
    assert solve_linear(a, b) == pytest.approx(x)
    with pytest.raises(ValueError):
        solve_linear([[1.0, 2.0], [2.0, 4.0]], [1.0, 2.0])


def test_robust_fit_ignores_outliers():
    xs = [i / 10 for i in range(40)]
    ys = [2.0 * x + 1.0 + (25.0 if i % 7 == 0 else 0.0) for i, x in enumerate(xs)]
    fit, _ = levenberg_marquardt(
        lambda p: [p[0] * x + p[1] - y for x, y in zip(xs, ys)], [0.0, 0.0], [1e-6] * 2,
        cauchy=0.05, iterations=80)
    assert fit == pytest.approx([2.0, 1.0], abs=1e-2)


# --- ray casting ----------------------------------------------------------------

def test_every_ray_hits_a_closed_room_on_its_surface():
    scene, rng = default_room(), random.Random(1)
    for _ in range(400):
        d = unit(tuple(rng.gauss(0, 1) for _ in range(3)))
        hit = scene.raycast((2.6, 2.2, 1.6), d)
        assert hit is not None
        assert dot(hit.normal, d) < 0  # faces the ray
        assert norm(hit.normal) == pytest.approx(1.0)
        assert all(-1e-6 <= c <= s + 1e-6 for c, s in zip(hit.point, scene.shell.size))


@pytest.mark.parametrize("solid, expected", [
    (Box("b", (3, 0, 0), (1, 1, 1)), 2.5),
    (Box("b", (3, 0, 0), (1, 1, 1), yaw=math.pi / 4), 3 - math.sqrt(0.5)),
    (Sphere("s", (3, 0, 0), 0.5), 2.5),
    (Cylinder("c", (3, 0), 0.5, -1, 1), 2.5),
])
def test_analytic_hits(solid, expected):
    t, normal, _ = solid.hit((0, 0, 0), (1, 0, 0), 10)
    assert t == pytest.approx(expected)
    assert normal[0] < 0
    assert solid.hit((0, 0, 0), (0, 1, 0), 10) is None
    assert solid.hit((0, 0, 0), (1, 0, 0), 2.0) is None  # respects tmax


def test_cylinder_caps():
    t, normal, _ = Cylinder("c", (0, 0), 0.5, 0, 1).hit((0.2, 0, 3), (0, 0, -1), 10)
    assert t == pytest.approx(2.0)
    assert normal == (0.0, 0.0, 1.0)


def test_visibility_sees_furniture_and_people_block_beams():
    scene = Scene(Shell((6, 5, 2.7)), [Box("b", (3, 2.5, 1), (0.5, 0.5, 2))])
    assert not scene.visible((1, 2.5, 1), (5, 2.5, 1))
    assert scene.visible((1, 0.5, 1), (5, 0.5, 1))
    hit = scene.raycast((1, 1.0, 1.62), (1, 0, 0), extra=Person(2.0, 1.0).solids())
    assert hit.name == "person-head"


# --- mirror kinematics ------------------------------------------------------------

@pytest.mark.parametrize("az", [0, 77, 180, -120])
@pytest.mark.parametrize("el", [-45, -10, 0, 25, 45])
def test_aim_sends_the_central_ray_where_asked(az, el):
    optics = IDEAL.at(aim(math.radians(az), math.radians(el)))
    _, d = optics.trace(640, 360)
    assert angle_between(d, direction(math.radians(az), math.radians(el))) < 1e-12


@pytest.mark.parametrize("staff", [IDEAL, AS_BUILT], ids=["ideal", "as-built"])
@pytest.mark.parametrize("co_rotating", [True, False])
def test_trace_and_projection_are_exact_inverses(staff, co_rotating):
    from dataclasses import replace

    staff = Staff(replace(staff.params, co_rotating=co_rotating))
    rng, checked = random.Random(2), 0
    for _ in range(300):
        optics = staff.at(aim(rng.uniform(-3, 3), rng.uniform(-0.6, 0.5)))
        u, v = rng.uniform(0, 1280), rng.uniform(0, 720)
        ray = optics.trace(u, v)
        if ray is None:
            continue
        x = along(*ray, rng.uniform(0.3, 6))
        pu, pv, depth = optics.project(x)
        assert (pu, pv) == pytest.approx((u, v), abs=1e-7)
        assert depth > 0
        assert math.dist(optics.mirror_exit(x), ray[0]) < 1e-9
        checked += 1
    assert checked > 200


def test_law_of_reflection():
    optics = AS_BUILT.at(aim(0.4, 0.2))
    q, out = optics.trace(300, 500)
    incoming = unit(sub(q, optics.origin))
    n = optics.normal
    assert dot(incoming, n) == pytest.approx(-dot(out, n))
    assert dot(q, n) == pytest.approx(dot(optics.mirror_point, n))
    coplanar = dot(out, unit(tuple(
        incoming[(i + 1) % 3] * n[(i + 2) % 3] - incoming[(i + 2) % 3] * n[(i + 1) % 3]
        for i in range(3))))
    assert coplanar == pytest.approx(0.0, abs=1e-12)


def test_one_degree_of_tilt_moves_the_beam_two():
    from sim.staff import Pose

    a, b = IDEAL.at(Pose(0.0, -0.70)), IDEAL.at(Pose(0.0, -0.70 + math.radians(1)))
    moved = angle_between(a.v_axes[2], b.v_axes[2])
    assert moved == pytest.approx(math.radians(2))


def test_reflection_flips_handedness():
    optics = IDEAL.at(aim(0, 0))
    assert det(optics.axes) == pytest.approx(-1.0)  # module must drive a flipped image
    assert det(optics.v_axes) == pytest.approx(1.0)  # so the room sees it the right way round


def test_virtual_pivot_sits_behind_the_mirror():
    optics = IDEAL.at(aim(0.0, 0.0))
    d = IDEAL.params.proj_distance
    assert optics.v_origin == pytest.approx((-d, 0.0, IDEAL.params.mirror_height))


def test_image_roll_only_without_co_rotation():
    from dataclasses import replace

    def roll(co, pan):
        right = Staff(replace(StaffParams(), co_rotating=co)).at(aim(pan, 0.0)).v_axes[0]
        return math.degrees(math.asin(min(1.0, abs(right[2]))))

    assert roll(True, math.pi / 2) == pytest.approx(0.0, abs=1e-9)
    assert roll(False, math.pi / 2) == pytest.approx(90.0)
    assert roll(False, math.pi / 6) == pytest.approx(30.0)


def test_gpu_matrix_equals_projection_for_a_tilted_staff():
    optics = AS_BUILT.at(aim(1.0, -0.1))
    pose = tilted(upright((2.6, 2.2), 0.3), (0.02, -0.03, 0.0), (0.01, 0.0, 0.0))
    m = optics.matrix(pose)
    x_staff = along(*optics.virtual_ray(900, 200), 3.0)
    x = (*pose.point(x_staff), 1.0)
    h = [sum(a * b for a, b in zip(row, x)) for row in m]
    assert (h[0] / h[2], h[1] / h[2]) == pytest.approx((900, 200), abs=1e-6)


def test_staff_shadows_its_own_beam_only_when_aimed_at_its_foot():
    assert IDEAL.at(aim(0.0, math.radians(-40))).trace(640, 360)
    steep = IDEAL.at(aim(0.0, math.radians(-80)))
    assert steep.trace(640, 650) is None


def test_zenith_is_unreachable():
    """At 90 degrees the mirror is edge-on to the beam."""
    from sim.trades import raster_throughput

    assert raster_throughput(IDEAL, math.radians(45)) > 0.9
    assert raster_throughput(IDEAL, math.radians(80)) < 0.3
    assert raster_throughput(IDEAL, math.radians(89)) < 0.05


# --- cameras ----------------------------------------------------------------------

def test_ring_camera_round_trip_covers_360_degrees():
    ring = RingCamera()
    seen = set()
    for i in range(72):
        x = along((0, 0, 1.4), direction(math.radians(5 * i), 0.2), 2.5)
        cam, ix, iy = ring.project(x)
        seen.add(cam)
        o, d = ring.ray(cam, ix, iy)
        assert angle_between(d, sub(x, o)) < 1e-9
    assert seen == {0, 1, 2, 3}


def test_co_linear_camera_has_no_parallax_and_therefore_no_depth():
    optics = IDEAL.at(aim(0.3, 0.05))
    o, d = optics.virtual_ray(400, 300)
    camera = ColinearCamera()
    seen = [camera.observe(optics, along(o, d, z)) for z in (0.5, 2.0, 6.0)]
    assert seen[0] == pytest.approx(seen[1])
    assert seen[1] == pytest.approx(seen[2])
    assert triangulate(o, d, o, d) is None


def test_adjacent_camera_parallax_falls_off_with_distance():
    optics = IDEAL.at(aim(0.3, 0.05))
    o, d = optics.virtual_ray(640, 360)
    camera = ColinearCamera((0.018, 0.0))
    shift = [abs(camera.observe(optics, along(o, d, z))[0]) for z in (1.0, 2.0, 4.0)]
    assert shift == pytest.approx([0.018, 0.009, 0.0045], rel=1e-6)


def test_projector_intrinsics():
    p = Projector()
    assert math.degrees(2 * math.atan(640 / p.fx)) == pytest.approx(39)
    assert p.solid_angle == pytest.approx(p.fov_h * p.fov_v, rel=0.03)


def test_azel_round_trip():
    assert azel(direction(1.2, -0.4)) == pytest.approx((1.2, -0.4))
