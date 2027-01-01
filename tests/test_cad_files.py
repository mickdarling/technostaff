"""The STL files as a slicer would see them.

Nothing here uses the CAD code: the files are read and judged from their bytes, so a
mistake in the generator cannot hide itself. Every file must be a closed body, fit the
printer, and be the size the manifest says.
"""

import json
import math
import struct
import xml.etree.ElementTree as ET
from collections import Counter
from pathlib import Path

import pytest

CAD = Path(__file__).resolve().parent.parent / "cad"
MANIFEST = json.loads((CAD / "manifest.json").read_text(encoding="utf-8"))
MESHED = [name for name, entry in MANIFEST.items() if "stl" in entry]
PRINTER = 220.0  # mm, each way


def triangles(path: Path):
    """``[(normal, (a, b, c))]`` straight from the file."""
    data = path.read_bytes()
    (count,) = struct.unpack_from("<I", data, 80)
    assert len(data) == 84 + 50 * count, "length does not match the triangle count"
    out = []
    for k in range(count):
        v = struct.unpack_from("<12f", data, 84 + 50 * k)
        out.append((v[:3], (v[3:6], v[6:9], v[9:12])))
    return out


def cross(a, b, c):
    u, v = [b[i] - a[i] for i in range(3)], [c[i] - a[i] for i in range(3)]
    return (u[1] * v[2] - u[2] * v[1], u[2] * v[0] - u[0] * v[2], u[0] * v[1] - u[1] * v[0])


def volume(mesh):
    return sum(a[0] * (b[1] * c[2] - b[2] * c[1]) + a[1] * (b[2] * c[0] - b[0] * c[2])
               + a[2] * (b[0] * c[1] - b[1] * c[0]) for _, (a, b, c) in mesh) / 6.0


def edges(mesh):
    return Counter((t[i], t[(i + 1) % 3]) for _, t in mesh for i in range(3))


def bodies(mesh):
    """Number of pieces that share no edge."""
    beside = {}
    for n, (_, t) in enumerate(mesh):
        for i in range(3):
            beside.setdefault(frozenset((t[i], t[(i + 1) % 3])), []).append(n)
    near = [set() for _ in mesh]
    for group in beside.values():
        for n in group:
            near[n].update(group)
    left, count = set(range(len(mesh))), 0
    while left:
        count += 1
        todo = [left.pop()]
        while todo:
            fresh = near[todo.pop()] & left
            left -= fresh
            todo += fresh
    return count


def test_every_part_has_its_files():
    on_disk = {p.stem for p in (CAD / "stl").glob("*.stl")}
    assert on_disk == set(MESHED)
    assert {p.stem for p in (CAD / "drawings").glob("*.svg")} == {*MANIFEST, "assembly", "thermal_spine"}
    assert all((CAD / "scad" / f"{name}.scad").exists() for name in MANIFEST)
    assert set(MANIFEST) - set(MESHED) == {"shaft_tube", "lower_tube", "spine_tube"}  # bought, then cut


@pytest.mark.parametrize("name", MESHED)
def test_mesh_is_one_closed_solid(name):
    mesh = triangles(CAD / "stl" / f"{name}.stl")
    assert len(mesh) >= 12
    assert all(math.isfinite(x) for n, t in mesh for x in (*n, *t[0], *t[1], *t[2]))

    used = edges(mesh)
    # Each edge joins exactly two triangles that run along it in opposite directions.
    # Every edge once each way means no hole, no third sheet and no flipped neighbour.
    assert set(used.values()) == {1}
    assert all((b, a) in used for a, b in used)
    assert all(a != b for a, b in used)

    assert volume(mesh) > 0, "inside out"
    for normal, t in mesh:
        n = cross(*t)
        size = math.hypot(*n)
        assert size > 1e-9, "triangle with no area"
        assert sum(normal[i] * n[i] for i in range(3)) / size > 0.99, "stored normal disagrees with the winding"
    assert bodies(mesh) == 1


@pytest.mark.parametrize("name", MESHED)
def test_mesh_fits_the_printer_and_stands_on_the_bed(name):
    points = [p for _, t in triangles(CAD / "stl" / f"{name}.stl") for p in t]
    lo, hi = ([f(p[i] for p in points) for i in range(3)] for f in (min, max))
    size = [hi[i] - lo[i] for i in range(3)]
    entry = MANIFEST[name]
    assert size == pytest.approx(entry["size_mm"], abs=0.01)
    assert lo[2] == pytest.approx(0.0, abs=1e-3)
    if entry["process"] == "print":
        assert max(size) <= PRINTER
    else:  # cut from plate and turned from bar: the only five longer than a printer bed
        assert max(size) <= PRINTER or name in ("foot_leg", "radiator_collar", "dock_base", "crown_fin",
                                                "crown_cable_fin")


@pytest.mark.parametrize("name", MESHED)
def test_mesh_volume_matches_the_manifest(name):
    mesh = triangles(CAD / "stl" / f"{name}.stl")
    assert len(mesh) == MANIFEST[name]["triangles"]
    assert volume(mesh) / 1000.0 == pytest.approx(MANIFEST[name]["volume_cm3"], abs=0.006)


@pytest.mark.parametrize("name", [n for n in MESHED if MANIFEST[n]["process"] == "print"])
def test_print_has_a_flat_base(name):
    """Enough area touches the bed for the part to stay on it."""
    down = 0.0
    for _, t in triangles(CAD / "stl" / f"{name}.stl"):
        if all(abs(p[2]) < 1e-3 for p in t):
            down += 0.5 * math.hypot(*cross(*t))
    assert down > 40.0 and down > 0.02 * MANIFEST[name]["size_mm"][0] * MANIFEST[name]["size_mm"][1]


@pytest.mark.parametrize("path", sorted((CAD / "drawings").glob("*.svg")), ids=lambda p: p.stem)
def test_drawing_is_a_readable_a3_sheet(path):
    root = ET.parse(path).getroot()
    assert (root.get("width"), root.get("height")) == ("420mm", "297mm")
    words = " ".join(t.text or "" for t in root.iter("{http://www.w3.org/2000/svg}text"))
    assert "Technostaff" in words
    if path.stem in MANIFEST:
        assert MANIFEST[path.stem]["title"] in words
        # Notes start at 13 mm and the title block at 240 mm. A letter takes 1.64 mm.
        notes = [t for t in root.iter("{http://www.w3.org/2000/svg}text") if t.get("x") == "13.00"]
        assert all(len(t.text or "") <= 138 and float(t.get("y", 0)) < 285 for t in notes)
        assert "mm" in words
