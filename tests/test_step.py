"""The STEP files for machine shops: exact shapes, read back by a program that shares no code with the writer."""

import json
import math
import re
from pathlib import Path

import pytest

from cad import brep, kernel, step, step_check
from manufacturing.schedule import CROWN_MACHINED, MACHINED

ROOT = Path(__file__).resolve().parent.parent
MANIFEST = json.loads((ROOT / "cad" / "manifest.json").read_text(encoding="utf-8"))
UP = [(1, 0, 0), (0, 1, 0), (0, 0, 1)]


def around(n: int) -> list[tuple[float, float]]:
    return [(math.cos(math.tau * i / n), math.sin(math.tau * i / n)) for i in range(n)]


def rod(r: float, low: float, high: float, n: int = 48, top: float | None = None) -> kernel.Solid:
    """A round bar, or a cone if ``top`` differs."""
    body = kernel.cone(high - low, r, r if top is None else top, around(n))
    return moved(body, 0.0, 0.0, low)


def moved(body: kernel.Solid, x: float, y: float, z: float) -> kernel.Solid:
    return body.transform([(*row, at) for row, at in zip(UP, (x, y, z))])


def lying(body: kernel.Solid) -> kernel.Solid:
    """Turned so that its z axis points along x."""
    return body.transform([(0, 0, 1, 0), (1, 0, 0, 0), (0, 1, 0, 0)])


def measured(body: kernel.Solid) -> step_check.Report:
    got = step_check.check(step.write("piece", "A piece", "6061-T6", brep.understand(body)))
    assert got.problems == []
    return got


# --- shapes whose volume is known -----------------------------------------------------------------------------------

def test_a_drilled_plate_has_a_round_hole():
    got = measured(kernel.box((0, 0, 0), (30, 20, 5)) - moved(rod(3.0, -1, 6, n=24), 11, 9, 0))
    assert got.volume == pytest.approx(30 * 20 * 5 - math.pi * 9 * 5, abs=1e-3)
    assert got.area == pytest.approx(2 * (30 * 20 + 50 * 5) - 2 * math.pi * 9 + math.pi * 6 * 5, abs=1e-3)
    assert got.bores == [3.0, 3.0] and got.shafts == []  # two halves of one bore
    assert (got.faces, got.edges, got.corners) == (8, 12 + 6, 8 + 4)


def test_a_countersink_is_a_cone():
    got = measured(kernel.box((-10, -10, 0), (10, 10, 4)) - rod(1.7, -1, 5, n=24) - rod(1.7, 2.5, 5.0, n=24, top=4.2))
    sink = math.pi * 1.5 / 3 * (1.7**2 + 1.7 * 3.2 + 3.2**2)
    assert got.volume == pytest.approx(1600 - math.pi * 1.7**2 * 2.5 - sink, abs=1e-3)
    assert got.kinds["CONICAL_SURFACE"] == 2


def test_a_cross_hole_in_a_shaft():
    """Its rim is no circle and no ellipse. The volume comes from an integral along the hole's width."""
    big, small = 10.0, 4.0
    got = measured(rod(big, -15, 15, n=64) - lying(rod(small, -12, 12, n=32)))
    n = 4000
    width = small * math.tau / 2 / n
    hole = math.fsum(4 * small * math.cos(t) * math.sqrt(big**2 - (small * math.sin(t))**2) * width * math.cos(t)
                     for t in (math.pi * ((k + 0.5) / n - 0.5) for k in range(n)))
    assert got.volume == pytest.approx(math.pi * big**2 * 30 - hole, abs=0.01)
    assert got.kinds["B_SPLINE_CURVE_WITH_KNOTS"] == 8  # two rims, each cut by the seams of hole and shaft


def test_a_slanting_cut_is_an_ellipse():
    c, s = math.cos(0.5), math.sin(0.5)
    wedge = moved(kernel.box((-40, -40, 0), (40, 40, 60)).transform([(c, 0, s, 0), (0, 1, 0, 0), (-s, 0, c, 0)]),
                  0, 0, 20)
    got = measured(rod(8.0, 0, 50) - wedge)
    assert got.volume == pytest.approx(math.pi * 64 * 20, abs=1e-3)  # the cut goes through the axis at 20
    assert got.kinds["ELLIPSE"] == 2


def test_a_disc_with_a_rounded_edge():
    """The edge is half a ring. Pappus gives its volume."""
    turns = [math.pi * (k / 12 - 0.5) for k in range(13)]
    got = measured(kernel.revolve([(0, -1.5), *((8 + 1.5 * math.cos(t), 1.5 * math.sin(t)) for t in turns), (0, 1.5)],
                                  around(48)))
    half_ring = math.tau * (8 + 4 * 1.5 / (3 * math.pi)) * math.pi * 1.5**2 / 2
    assert got.volume == pytest.approx(math.pi * 64 * 3 + half_ring, rel=1e-6)
    assert got.kinds["TOROIDAL_SURFACE"] == 2


def test_a_shape_that_no_part_has_is_refused():
    """A whole ring closes on itself both ways round. Better no file than a wrong one."""
    with pytest.raises(kernel.CadError):
        brep.understand(kernel.revolve([(8 + 1.5 * x, 1.5 * y) for x, y in around(24)], around(48)))


def test_a_slot_has_flat_sides_that_touch_its_round_ends():
    ends = [(6 + 3 * math.cos(t), 3 * math.sin(t)) for t in (math.pi * (k / 12 - 0.5) for k in range(13))]
    got = measured(kernel.prism([*ends, *((-x, -y) for x, y in ends)], 0, 4))
    assert got.volume == pytest.approx((12 * 6 + math.pi * 9) * 4, abs=1e-3)
    assert got.shafts == [3.0, 3.0] and got.kinds["PLANE"] == 4


def test_a_piece_may_lie_at_any_angle_and_in_a_mirror():
    body = kernel.box((0, 0, 0), (30, 20, 5)) - moved(rod(3.0, -1, 6, n=24), 11, 9, 0)
    a, b = 0.4, 1.1
    turn = [(math.cos(a), -math.sin(a), 0, 3), (math.sin(a) * math.cos(b), math.cos(a) * math.cos(b), -math.sin(b), 5),
            (math.sin(a) * math.sin(b), math.cos(a) * math.sin(b), math.cos(b), -7)]
    want = 30 * 20 * 5 - math.pi * 9 * 5
    assert measured(body.transform(turn)).volume == pytest.approx(want, abs=2e-3)
    assert measured(body.transform([(-1, 0, 0, 0), (0, 1, 0, 0), (0, 0, 1, 0)])).volume == pytest.approx(want, abs=1e-3)


def test_two_bores_that_run_into_each_other_are_named():
    block = kernel.box((-10, -10, -10), (10, 10, 10)) - moved(rod(1.0, 0, 11, n=24), 0, 1.5, 0)
    assert measured(block).met == []
    got = measured(block - lying(rod(0.7, -11, 11, n=24)))
    assert got.met == [(0.7, 1.0, 1.5)]


# --- the reader finds faults ----------------------------------------------------------------------------------------

@pytest.fixture(scope="module")
def plate() -> str:
    body = kernel.box((0, 0, 0), (30, 20, 5)) - moved(rod(3.0, -1, 6, n=24), 11, 9, 0)
    return step.write("plate", "Plate with Ø6", "6061-T6", brep.understand(body))


def test_a_wrong_radius_is_found(plate):
    assert any("off the surface" in p for p in step_check.check(plate.replace(",3.);", ",3.01);", 1)).problems)


def test_a_face_turned_inside_out_is_found(plate):
    line = re.search(r"#\d+=ADVANCED_FACE.*\.T\.\);", plate)[0]
    assert any("wrong way" in p for p in step_check.check(plate.replace(line, line.replace(".T.)", ".F.)"))).problems)


def test_a_missing_face_is_found(plate):
    shell = re.search(r"CLOSED_SHELL\('',\((#\d+),", plate)
    found = step_check.check(plate.replace(shell[0], shell[0].replace(shell[1] + ",", ""))).problems
    assert any("used 1 times" in p for p in found) and any("never used" in p for p in found)


def test_a_moved_corner_is_found(plate):
    corner = re.search(r"#(\d+)=VERTEX_POINT\('',#(\d+)\)", plate)
    line = re.search(rf"#{corner[2]}=CARTESIAN_POINT\('',\((.*?),", plate)
    moved_line = line[0].replace(f"({line[1]},", f"({float(line[1]) + 0.01},")
    assert any("from its corner" in p for p in step_check.check(plate.replace(line[0], moved_line)).problems)


def test_half_a_file_is_refused(plate):
    with pytest.raises(step_check.StepError):
        step_check.check(plate[:len(plate) // 2])


def test_the_text_is_plain_ascii(plate):
    assert plate.isascii() and r"Plate with \X2\00D8\X0\6" in plate
    assert step._string("Mick's") == "'Mick''s'"


def test_last_digits_do_not_count_as_a_change(plate):
    assert step.same(plate, plate.replace(",3.);", ",3.00001);"))
    assert not step.same(plate, plate.replace(",3.);", ",3.001);"))
    assert not step.same(plate, plate.replace(".T.", ".F.", 1))


# --- the files in the repository ------------------------------------------------------------------------------------

def test_there_is_a_file_for_every_part_that_a_shop_makes():
    ordered = {m.part for m in (*MACHINED, *CROWN_MACHINED)}
    assert set(step.NAMES) == ordered == {p.stem for p in step.OUT.glob("*")}


@pytest.fixture(scope="module")
def reports(pool) -> dict[str, step_check.Report]:
    texts = [(step.OUT / f"{name}.step").read_text(encoding="ascii") for name in step.NAMES]
    return dict(zip(step.NAMES, pool.map(step_check.check, texts)))


@pytest.mark.parametrize("name", step.NAMES)
def test_each_file_is_one_closed_solid_of_the_right_size(name, reports):
    got, made = reports[name], MANIFEST[name]
    assert got.problems == []
    assert got.volume / 1000.0 == pytest.approx(made["volume_cm3"], rel=0.003, abs=0.006)
    assert [b - a for a, b in zip(got.lo, got.hi)] == pytest.approx(made["size_mm"], abs=0.04)
    holes = got.edges - got.corners - got.faces  # Euler: an even number, or a face has lost an edge
    inner = got.kinds.get("FACE_BOUND", 0)
    assert (holes + inner) % 2 == 0


def test_no_two_holes_run_into_each_other(reports):
    """Drilled from two sides, they looked fine in every view of the drawing."""
    crossing = {name: got.met for name, got in reports.items() if got.met}
    # On purpose: screws and pins that go through the wall of a bore, square to its axis.
    assert all(apart == 0.0 for met in crossing.values() for *_, apart in met), crossing


def test_seats_and_bores_have_their_nominal_size(reports):
    def has(radii, *diameters):
        return all(any(abs(2 * r - d) < 1e-6 for r in radii) for d in diameters)

    assert has(reports["spindle"].shafts, 40, 45)
    assert has(reports["head_base"].bores, 30)
    assert has(reports["trunnion_pin"].shafts, 8)
    assert sum(abs(r - 1.0) < 1e-6 for r in reports["projector_cradle"].bores) == 2 * 2  # two pins, in halves
    assert has(reports["thermal_spine_collar"].shafts, 47.325)  # the largest that the schedule allows
