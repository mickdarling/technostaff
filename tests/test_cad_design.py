"""The committed CAD files are what the source makes, to the dimensions everything else uses."""

import json
import math
import re
from pathlib import Path

import pytest

from cad import assembly as asm
from cad.drawings import misplaced
from cad.generate_parts import build
from cad.kernel import read_stl
from cad.parts import BY_NAME, PARTS
from sim import drawings as figures
from sim.staff import Projector, RingCamera, StaffParams

ROOT = Path(__file__).resolve().parent.parent
CAD = ROOT / "cad"
MANIFEST = json.loads((CAD / "manifest.json").read_text(encoding="utf-8"))
NAMES = [p.name for p in PARTS]
D = asm.dims()


# --- the committed files are what the source makes --------------------------------------

@pytest.fixture(scope="module")
def rebuilt(pool, tmp_path_factory):
    out = tmp_path_factory.mktemp("cad")
    for folder in ("stl", "drawings"):
        (out / folder).mkdir()
    jobs = {name: pool.submit(build, name, out) for name in NAMES}
    return out, {name: job.result() for name, job in jobs.items()}


NUMBER = re.compile(r"-?\d+\.?\d*")


def test_manifest_lists_every_part():
    assert list(MANIFEST) == NAMES


@pytest.mark.parametrize("name", NAMES)
def test_rebuilding_gives_the_committed_files(rebuilt, name):
    out, entries = rebuilt
    new, old = entries[name], MANIFEST[name]
    assert new.keys() == old.keys()
    for key, value in old.items():
        assert new[key] == (pytest.approx(value, abs=0.011) if key != "title" else value), key
    if "stl" in old:
        a, b = read_stl(out / old["stl"]), read_stl(CAD / old["stl"])
        assert len(a.triangles) == len(b.triangles)
        assert a.centroid() == pytest.approx(b.centroid(), abs=1e-3)
    fresh, kept = ((d / "drawings" / f"{name}.svg").read_text(encoding="utf-8") for d in (out, CAD))
    assert NUMBER.sub("#", fresh) == NUMBER.sub("#", kept)
    assert [float(x) for x in NUMBER.findall(fresh)] == pytest.approx(
        [float(x) for x in NUMBER.findall(kept)], abs=0.02)


def test_drawing_marks_all_land_on_the_part(pool):
    jobs = {name: pool.submit(misplaced, BY_NAME[name]) for name in NAMES}
    assert {name: job.result() for name, job in jobs.items() if job.result()} == {}


# --- one set of dimensions ------------------------------------------------------------------

def test_dimensions_match_the_simulator():
    p, ring = StaffParams(), RingCamera()
    assert D["tilt_z"] == pytest.approx(1000 * p.mirror_height)
    assert D["pivot_drop"] == pytest.approx(1000 * p.proj_distance)
    assert D["mirror_shift"] == pytest.approx(1000 * p.mirror_shift)
    assert D["ring_z"] == pytest.approx(1000 * p.ring_height)
    assert D["ring_r"] == pytest.approx(1000 * p.ring_radius)
    assert D["tube_od"] == pytest.approx(2000 * p.neck_radius)
    assert ring.count == 4 and p.co_rotating
    # The stock mirror covers the reflector the simulator uses.
    assert D["mirror_size"] >= 2000 * max(p.mirror_half_len, p.mirror_half_wid)


def test_dimensions_match_the_crown_figure():
    assert 1000 * figures.HEAD_RADIUS == pytest.approx(D["head_od"] / 2)
    assert 1000 * figures.WINDOW_FACE == pytest.approx(D["front_x"])
    assert 1000 * figures.BODY_RADIUS == pytest.approx(D["body_od"] / 2)
    assert 1000 * figures.HEAD_FLOOR == pytest.approx(D["head_z"])
    assert 1000 * figures.HEAD_TOP == pytest.approx(D["head_z"] + D["head_h"])


def test_optical_parts_are_where_the_architecture_puts_them():
    """The projector's scanner on the pan axis, the mirror on the tilt axis, the camera beside it."""
    scanner = D["tilt_z"] - D["pivot_drop"]
    lo, hi = asm.place("projector").lo, asm.place("projector").hi
    assert lo[0] < 0 < hi[0] and lo[1] < 0 < hi[1] and lo[2] < scanner < hi[2]
    assert hi[2] - scanner == pytest.approx(D["mod_pivot_end"], abs=0.1)
    # The silvered face passes through the tilt axis; the glass is behind it.
    face = asm.place("mirror", 0.0).mesh()
    normal = (math.cos(math.radians(45)), 0.0, -math.sin(math.radians(45)))  # sends straight up to level
    ahead = max(sum((p[i] - (0, 0, D["tilt_z"])[i]) * normal[i] for i in range(3)) for p in face.points)
    assert ahead == pytest.approx(0.0, abs=0.01)
    # The filter sits between the projector and the mirror, and does not turn with the mirror.
    glass = asm.place("filter_glass")
    assert hi[2] < glass.lo[2] and glass.hi[2] < asm.place("mirror", 0.0).lo[2]
    assert "filter_holder" in asm.PAN and "filter_glass" in asm.PAN
    camera = asm.place("beam_camera")
    assert camera.lo[1] < -D["beam_cam_offset"] < camera.hi[1]
    # The projector rides the pan stage, not the shaft.
    assert "projector" in asm.PAN and "projector_cradle" in asm.PAN


def test_shaft_order_from_the_floor_up():
    heights = [asm.place(n).mesh().centroid()[2] for n in
               ("ballast", "cells", "relay", "processor", "camera_ring", "pan_housing", "projector", "mirror")]
    assert heights == sorted(heights)


def test_the_filter_covers_the_whole_scan():
    """Every ray of the raster crosses the glass well inside its rim."""
    proj = Projector()
    top = D["mod_pivot_end"] + D["filter_h"] + D["filter_t"]
    half_y = top * (proj.width / 2) / proj.fx
    half_x = top * (proj.height / 2) / proj.fy
    reach = math.hypot(half_x, half_y + abs(D["filter_y"])) + 0.75
    assert reach < D["filter_d"] / 2 - 1.0
