"""The outlines for the laser cutter: read back from the files, they are the parts of the CAD."""

import math
import re
from pathlib import Path

import pytest

from cad import dxf
from cad.assembly import dims
from cad.parts import BY_NAME, solid, values

ROOT = Path(__file__).resolve().parent.parent
D = dims("spine")


def read(name: str) -> tuple[dict, list[dict]]:
    """A small reader of its own: group codes and values in pairs, as the format says."""
    lines = (ROOT / "cad" / "dxf" / f"{name}.dxf").read_text(encoding="ascii").splitlines()
    pairs = [(int(a), b) for a, b in zip(lines[::2], lines[1::2], strict=True)]
    header, found = {}, []
    for (_, a), (_, b) in zip(pairs, pairs[1:]):
        if a.startswith("$"):
            header[a] = b
    start = pairs.index((2, "ENTITIES"))
    for code, value in pairs[start + 1:]:
        if code == 0:
            if value == "ENDSEC":
                break
            found.append({"kind": value})
        else:
            found[-1][code] = value
    assert pairs[-1] == (0, "EOF")
    return header, found


def circles(name: str) -> list[tuple[float, float, float]]:
    """(x, y, diameter)"""
    return sorted((float(e[10]), float(e[20]), 2 * float(e[40])) for e in read(name)[1] if e["kind"] == "CIRCLE")


def edge(name: str) -> list[tuple[float, float]]:
    """Points along the outer line, arcs walked in small steps."""
    corners = [(float(e[10]), float(e[20]), float(e.get(42, 0))) for e in read(name)[1] if e["kind"] == "VERTEX"]
    out = []
    for (x0, y0, bulge), (x1, y1, _) in zip(corners, corners[1:] + corners[:1]):
        out.append((x0, y0))
        if bulge:
            sweep = 4 * math.atan(bulge)
            wide = math.hypot(x1 - x0, y1 - y0)
            r = wide / (2 * math.sin(sweep / 2))
            mx, my = (x0 + x1) / 2, (y0 + y1) / 2
            back = r * math.cos(sweep / 2)
            cx, cy = mx - (y1 - y0) / wide * back, my + (x1 - x0) / wide * back
            a = math.atan2(y0 - cy, x0 - cx)
            out += [(cx + abs(r) * math.cos(a + sweep * k / 40), cy + abs(r) * math.sin(a + sweep * k / 40))
                    for k in range(1, 40)]
    return out


def area(points: list[tuple[float, float]]) -> float:
    return 0.5 * sum(a[0] * b[1] - b[0] * a[1] for a, b in zip(points, points[1:] + points[:1]))


def test_files_are_current():
    """If this fails, run: python3 -m cad.dxf"""
    assert dxf.stale() == [] and dxf.main(["--check"]) == 0
    assert {p.stem for p in dxf.OUT.glob("*.dxf")} == set(dxf.FLAT)


def test_every_part_that_is_cut_from_a_sheet_has_a_file():
    legs = {"foot_leg", "ballast_ring"}  # not in the staff to build
    assert set(dxf.FLAT) == {p.name for p in BY_NAME.values() if p.process == "cut"} - legs


@pytest.mark.parametrize("name", dxf.FLAT)
def test_outline_times_thickness_is_the_part(name):
    """The file leaves out rounded edges and countersinks, so it holds a little more metal than the part."""
    body = solid(name)
    round_edge = [(math.pi * d**2 / 4) for _, _, d in circles(name)]
    if name == "dock_base":  # its rim is a circle as well
        whole = max(round_edge) - sum(sorted(round_edge)[:-1])
    else:
        whole = area(edge(name)) - sum(round_edge)
    assert whole == pytest.approx(sum(dxf.area(s) * (1 if n == 0 else -1) for n, s in enumerate(dxf.outline(name))),
                                  rel=1e-4)
    assert 1.0 <= whole * dxf.thickness(name) / body.mesh().volume() < 1.035


@pytest.mark.parametrize("name", ["crown_fin", "crown_cable_fin"])
def test_the_fin_has_its_size_and_its_holes(name):
    fin = values(name)
    x, y = zip(*edge(name))
    assert max(x) - min(x) == pytest.approx(fin.out_x - fin.seat_x, abs=0.01)
    assert max(y) - min(y) == pytest.approx(fin.tab_top, abs=0.01)
    foot = [(fin.foot_hole_x, z) for z in fin.foot_holes]
    want = sorted([*foot, ((fin.tab_x[0] + fin.tab_x[1]) / 2, fin.tab_hole)])
    got = circles(name)
    assert len(got) == 4
    for (x0, y0, d), at in zip(got, want):
        assert (x0, y0) == pytest.approx(at, abs=0.02) and d == pytest.approx(3.2, abs=0.05)


def test_only_the_inner_edge_of_three_fins_is_hollow():
    """The same blank. At the mirror's height 6 mm are left of the one, and all 15 of the other."""
    d = dims("crown")
    hollow, straight = edge("crown_fin"), edge("crown_cable_fin")
    for z, want in ((d["tilt_z"] - d["oc_foot_z"], d["oc_waist"]), (40.0 + d["tilt_z"] - d["oc_foot_z"], None)):
        deep = []
        for line in (hollow, straight):
            cut = [x0 + (x1 - x0) * (z - y0) / (y1 - y0) for (x0, y0), (x1, y1) in zip(line, line[1:] + line[:1])
                   if (y0 <= z) != (y1 <= z)]
            assert len(cut) == 2 and max(cut) == pytest.approx(0.5 * d["oc_across"], abs=0.02)
            deep.append(max(cut) - min(cut))
        assert deep[1] == pytest.approx(15.0, abs=0.02)
        assert deep[0] == pytest.approx(want, abs=0.05) if want else 6.5 < deep[0] < 10.0


def test_the_blade_and_the_dock_have_theirs():
    x, y = zip(*edge("spine_blade"))
    assert sorted((max(x) - min(x), max(y) - min(y))) == pytest.approx([16.24, D["sp_len"]], abs=0.02)
    assert not circles("spine_blade")
    d = sorted(c[2] for c in circles("dock_base"))
    assert d == pytest.approx([5.5] * 4 + [D["dock_hole"], 280.0], abs=0.15)


@pytest.mark.parametrize("name", dxf.FLAT)
def test_a_shop_can_read_it(name):
    header, found = read(name)
    assert header["$ACADVER"] == "AC1009" and header["$INSUNITS"] == "4"  # release 12, millimetres
    kinds = [e["kind"] for e in found]
    assert set(kinds) <= {"POLYLINE", "VERTEX", "SEQEND", "CIRCLE"} and kinds.count("POLYLINE") <= 1
    assert all(e[8] == "CUT" for e in found)
    assert all(e[70] == "1" for e in found if e["kind"] == "POLYLINE")  # closed
    if kinds.count("POLYLINE"):  # few corners, so the machine does not stutter round the arcs
        assert kinds.count("VERTEX") < 40 and area(edge(name)) > 0
    assert re.search(rf"{dxf.thickness(name):g} mm thick", (dxf.OUT / f"{name}.dxf").read_text())


def test_arcs_are_found_and_corners_are_kept():
    square = [(0.0, 0.0), (10.0, 0.0), (10.0, 10.0), (0.0, 10.0)]
    assert dxf.shape(square) == dxf.Outline(tuple((*p, 0.0) for p in square))
    ring = [(5 * math.cos(math.tau * k / 48), 5 * math.sin(math.tau * k / 48)) for k in range(48)]
    got = dxf.shape(ring)
    assert isinstance(got, dxf.Circle) and got.radius == pytest.approx(5) and got.at == pytest.approx((0, 0), abs=1e-9)
    slot = [(10 * s + 3 * math.cos(math.radians(a)), 3 * math.sin(math.radians(a)))
            for s, first in ((1, -90), (-1, 90)) for a in range(first, first + 181, 10)]
    got = dxf.shape(slot)
    assert isinstance(got, dxf.Outline) and len(got.corners) <= 6
    assert dxf.area(got) == pytest.approx(math.pi * 9 + 20 * 6, rel=2e-3)
