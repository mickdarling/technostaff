"""The solid modeller and the .scad reader, checked against shapes with known answers."""

import math
import random

import pytest

from cad import kernel
from cad.kernel import CadError, Mesh, box, cone, prism, read_stl, revolve, triangulate, write_stl
from cad.scad import Program, ScadError


def ring(r, n):
    return [(r * math.cos(2 * math.pi * k / n), r * math.sin(2 * math.pi * k / n)) for k in range(n)]


def polygon_area(r, n):
    return 0.5 * n * r * r * math.sin(2 * math.pi / n)


def sound(solid, volume):
    mesh = solid.mesh()
    assert mesh.problems() == []
    assert mesh.volume() == pytest.approx(volume, rel=1e-6)
    return mesh


# --- solids ---------------------------------------------------------------------------

def test_primitives_have_exact_volumes():
    sound(box((0, 0, 0), (2, 3, 4)), 24)
    sound(prism(ring(5, 32), 0, 10), 10 * polygon_area(5, 32))
    a, b = polygon_area(6, 24), polygon_area(3, 24)
    sound(cone(9, 6, 3, ring(1, 24)), 3 * (a + b + math.sqrt(a * b)))
    # A ring turned from a 1 x 2 rectangle: area times path, with a polygon for the path.
    sound(revolve([(4, 0), (5, 0), (5, 2), (4, 2)], ring(1, 48)), 2 * (polygon_area(5, 48) - polygon_area(4, 48)))


def test_booleans_add_up():
    a, b = box((0, 0, 0), (10, 10, 10)), box((6, 5, 4), (16, 15, 14))
    sound(a | b, 2000 - 4 * 5 * 6)
    sound(a & b, 4 * 5 * 6)
    sound(a - b, 1000 - 4 * 5 * 6)


def test_faces_that_only_touch_are_joined_cleanly():
    side = box((0, 0, 0), (1, 1, 1)) | box((1, 0, 0), (2, 1, 1))
    assert sound(side, 2).shells() == 1
    assert len(side.mesh().triangles) == 12  # one plain box: the shared wall is gone
    step = box((0, 0, 0), (4, 4, 1)) | box((1, 1, 1), (3, 3, 2))
    assert sound(step, 20).shells() == 1
    flush = box((0, 0, 0), (4, 4, 4)) - box((1, 1, 2), (3, 3, 4))
    sound(flush, 56)
    assert not (box((0, 0, 0), (1, 1, 1)) & box((1, 0, 0), (2, 1, 1)))


def test_drilled_block():
    hole = prism(ring(2, 48), -1, 11)
    mesh = sound(box((-5, -5, 0), (5, 5, 10)) - hole, 1000 - 10 * polygon_area(2, 48))
    assert mesh.shells() == 1
    assert mesh.centroid() == pytest.approx((0, 0, 5), abs=1e-6)


def test_booleans_agree_with_point_membership():
    """The definition of a boolean, tried at random points on turned, awkwardly placed shapes."""
    rng = random.Random(7)
    c, s = math.cos(0.4), math.sin(0.4)
    a = box((-5, -4, -3), (5, 4, 3))
    b = prism(ring(3, 20), -6, 6).transform(((c, 0, s, 1.0), (0, 1, 0, 0.5), (-s, 0, c, 0.2)))
    union, both, less = a | b, a & b, a - b
    for _ in range(400):
        p = tuple(rng.uniform(-7, 7) for _ in range(3))
        in_a, in_b = a.contains(p), b.contains(p)
        assert union.contains(p) == (in_a or in_b)
        assert both.contains(p) == (in_a and in_b)
        assert less.contains(p) == (in_a and not in_b)
    assert union.volume() + both.volume() == pytest.approx(a.volume() + b.volume(), rel=1e-6)


def test_mesh_faults_are_found():
    good = box((0, 0, 0), (1, 1, 1)).mesh()
    assert good.problems() == []
    tri = good.triangles
    assert any("without an opposite" in p for p in Mesh(good.points, tri[1:], []).problems())
    turned = [tri[0][::-1], *tri[1:]]
    assert any("same direction" in p for p in Mesh(good.points, turned, []).problems())
    assert any("inwards" in p for p in Mesh(good.points, [t[::-1] for t in tri], []).problems())
    assert Mesh([], [], []).problems() == ["no triangles"]


def test_triangulation_of_a_plate_with_holes():
    outer = [(0, 0), (10, 0), (10, 6), (0, 6)]
    holes = [[(1, 1), (1, 3), (3, 3), (3, 1)], [(5, 2), (5, 5), (8, 5), (8, 2)]]
    points = [p for loop in (outer, *holes) for p in loop]
    area = 0.0
    for a, b, c in triangulate([outer, *holes]):
        (x0, y0), (x1, y1), (x2, y2) = points[a], points[b], points[c]
        piece = 0.5 * ((x1 - x0) * (y2 - y0) - (x2 - x0) * (y1 - y0))
        assert piece > 0
        area += piece
    assert area == pytest.approx(60 - 4 - 9)


def test_stl_round_trip(tmp_path):
    mesh = (box((0, 0, 0), (3, 3, 3)) - box((1, 1, -1), (2, 2, 4))).mesh()
    path = tmp_path / "a.stl"
    write_stl(path, mesh, "a")
    back = read_stl(path)
    assert back.problems() == []
    assert back.volume() == pytest.approx(24, rel=1e-6)
    path.write_bytes(path.read_bytes()[:-10])
    with pytest.raises(CadError):
        read_stl(path)


def test_almost_the_same_plane_is_another_plane():
    """A part from an STL file has rounded corners, and so planes that are only almost those of an exact part. One of
    the cam crown's four mirrors was gone in a process that had read the ring's file first: tests/test_cad_cam_crown.py.
    """
    exact, turn = (0.6, 0.0, 0.8, 50.0), 2.4e-7
    rounded = (0.6 + 0.8 * turn, 0.0, 0.8 - 0.6 * turn, 50.0)
    assert kernel._plane_key(exact, 1.0) == kernel._plane_key(rounded, 1.0)

    def corners(p, far):
        return [(50.0 * p[0] - u * p[2], v, 50.0 * p[2] + u * p[0]) for u, v in ((-far, 0.0), (far, -far), (far, far))]

    first = kernel.plane_id(rounded, corners(rounded, 150.0))
    other = kernel.plane_id(exact, corners(exact, 150.0))
    assert abs(first) != abs(other) and kernel.plane(other) == pytest.approx(exact, abs=1e-12)
    assert kernel.plane_id(exact, corners(exact, 150.0)) == other  # found again, and the other way round as well
    assert kernel.plane_id(tuple(-c for c in exact), corners(exact, 150.0)) == -other
    assert abs(kernel.plane_id(exact, corners(exact, 1.0))) == abs(first)  # so near to it nobody can tell


# --- .scad files ------------------------------------------------------------------------

@pytest.fixture
def scad(tmp_path):
    def run(text, **overrides):
        path = tmp_path / "t.scad"
        path.write_text(text)
        return Program(path, overrides)
    return run


def total(program):
    solids = program.pieces()
    whole = solids[0]
    for s in solids[1:]:
        whole = whole | s
    return whole.volume()


@pytest.mark.parametrize("text, volume", [
    ("cube([2, 3, 4]);", 24),
    ("cube(2, center = true);", 8),
    ("difference() { cube(10); translate([2, 2, -1]) cube([3, 3, 20]); }", 910),
    ("intersection() { cube(10); translate([5, 5, 5]) cube(10); }", 125),
    ("for (i = [0:2]) translate([3 * i, 0, 0]) cube(1);", 3),
    ("for (x = [0, 5], y = [0, 5]) translate([x, y, 0]) cube(1);", 4),
    ("cylinder(h = 2, r = 3, $fn = 6);", 2 * polygon_area(3, 6)),
    ("$fn = 12; cylinder(h = 2, d = 6);", 2 * polygon_area(3, 12)),
    ("linear_extrude(5) polygon([[0, 0], [4, 0], [0, 3]]);", 30),
    ("rotate_extrude($fn = 24) translate([4, 0]) square([1, 2]);",
     2 * (polygon_area(5, 24) - polygon_area(4, 24))),
    ("linear_extrude(1) hull() { square(1); translate([3, 0]) square(1); }", 4),
    ("module post(h = 1) { cube([1, 1, h]); } post(); translate([5, 0, 0]) post(h = 4);", 5),
    ("module twice() { children(); translate([9, 0, 0]) children(); } twice() cube(1);", 2),
    ("function half(x) = x / 2; cube(half(4));", 8),
    ("a = 3; b = a > 2 ? 1 : 9; if (b == 1) cube(a); else cube(1);", 27),
    ("w = [2, 5]; s = [for (v = w) v * 2]; cube([s[0], s[1], len(s)]);", 80),
    ("rotate([90, 0, 0]) cube([1, 2, 3]);", 6),
    ("mirror([1, 0, 0]) cube([1, 2, 3]);", 6),
])
def test_scad_text_makes_the_expected_solid(scad, text, volume):
    assert total(scad(text)) == pytest.approx(volume, rel=1e-6)


def test_scad_rotation_runs_the_right_way(scad):
    (solid,) = scad("rotate([90, 0, 0]) translate([0, 0, 1]) cube([1, 2, 3]);").pieces()
    assert solid.lo == pytest.approx((0, -4, 0), abs=1e-9)  # z goes to -y, y goes to z
    assert solid.hi == pytest.approx((1, -1, 2), abs=1e-9)


def test_names_can_be_used_before_they_are_set_and_overridden_from_outside(scad):
    text = "cube(a); a = 2;"
    assert total(scad(text)) == pytest.approx(8)
    assert total(scad(text, a=3)) == pytest.approx(27)


@pytest.mark.parametrize("text", [
    "cube(1)", "cube(nowhere);", "teapot();", "assert(1 > 2, \"no\");", "cube([1, 2]);", "sphere(3);",
    "minkowski() { cube(1); cube(1); }", "cylinder(h = 1, radius = 3);", "a = 1; a = 2; cube(a);",
])
def test_scad_mistakes_are_errors_not_guesses(scad, text):
    with pytest.raises(ScadError):
        scad(text).pieces()
