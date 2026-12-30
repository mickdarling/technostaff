"""The Gen 1 EyeTap blocks, tried in the finished 3D model."""

import math
import re
from itertools import combinations
from pathlib import Path

import pytest

from cad import assembly as asm
from cad import eyetap as c
from sim.eyetap import GEN1

PAGE = (Path(__file__).resolve().parent.parent / "docs" / "EYETAP_COAXIAL.md").read_text(encoding="utf-8")
SECTION = PAGE.split("\n## 7.")[1].split("\n## 8.")[0]


def row(label):
    line = next(line for line in SECTION.splitlines() if line.startswith(f"| {label}"))
    return [cell.strip(" *") for cell in line.strip("|").split("|")]


def test_only_the_lowered_filter_touches_anything_at_any_tilt(pool):
    touching = [got[:2] for got in pool.map(c.clash, c.jobs(), chunksize=6) if got[3] > 0.01]
    assert touching == [("filter", "photodiodes")]
    assert "moves down by 5 mm, onto the two photodiodes" in SECTION  # they have to move with it: issue 50


def test_a_misplaced_block_is_noticed():
    up = c.placed("plate").transform(((1.0, 0.0, 0.0, 0.0), (0.0, 1.0, 0.0, 0.0), (0.0, 0.0, 1.0, 38.0)))
    assert asm.overlap(up, asm.place("mirror", 0.0)) > 1.0
    back = c.placed("camera_board").transform(((1.0, 0.0, 0.0, -30.0), (0.0, 1.0, 0.0, 0.0), (0.0, 0.0, 1.0, 0.0)))
    assert asm.overlap(back, asm.place("crown_shell")) > 1.0


def test_new_parts_do_not_run_into_each_other():
    for a, b in combinations(c.blocks(), 2):
        assert asm.overlap(c.placed(a), c.placed(b)) < 0.01, (a, b)


def test_every_part_that_moves_with_the_head_was_tested():
    assert set(c.neighbours()) | set(c.REPLACED) >= set(asm.TILT + asm.PAN)


def test_blocks_stand_where_the_light_model_says():
    dims = asm.dims()
    forward = sum(c.TRAP[0]) - c.D  # where the level ray meets the black glass
    assert 1e3 * GEN1.trap == pytest.approx(c.D + forward, abs=1.0)
    down = c.D - (c.POCKET_FLOOR + 1.5)
    assert 1e3 * GEN1.pocket == pytest.approx(c.D + forward + down, abs=1.0)
    assert 1e3 * GEN1.mirror == pytest.approx(dims["pivot_drop"], abs=1.0)
    lamp = c.blocks()["lamp"].facets
    side = [v[1] for f in lamp for v in f.verts]
    assert min(side) < 1e3 * GEN1.lamp_side < max(side)


@pytest.fixture(scope="module")
def seen(pool):
    angles = (-42, -38, -30, 0, 30, 38)
    out, side = pool.map(c.beam, map(float, angles)), pool.map(c.side_camera, map(float, angles))
    return {"out": [got["clean"] for got in out], "side": list(side)}


def test_table_of_what_the_head_lets_out(seen):
    assert row("Picture that leaves the head, with the EyeTap")[1:] == [f"{100 * v:.0f}%" for v in seen["out"]]
    assert row("Picture the side camera sees, with the EyeTap")[1:] == [f"{100 * v:.0f}%" for v in seen["side"]]


def test_today_rows_are_the_architecture_ones():
    page = (Path(__file__).resolve().parent.parent / "docs" / "ARCHITECTURE.md").read_text(encoding="utf-8")
    old = [[cell.strip(" *") for cell in line.strip("|").split("|")][1:]
           for line in page.split("### 4.8")[1].splitlines() if line.startswith("| Picture")][:2]
    assert [row("Picture that leaves the head, today")[1:], row("Picture the side camera sees, today")[1:]] == old


def test_ninety_percent_range(pool):
    angles = (-38.0, -36.0, 36.0)
    low, inside, top = (got["clean"] for got in pool.map(c.beam, angles, [(21, 13)] * 3))
    assert low < 0.90 <= inside and top >= 0.90
    assert "**−36° to +36°**" in SECTION


def test_all_the_rejected_light_meets_the_black_glass(monkeypatch):
    got = c.rejected_light()
    assert got["caught"] == 1.0 and got["widest_y"] < c.TRAP_Y
    monkeypatch.setattr(c, "TRAP_Y", 15.0)
    assert c.rejected_light()["caught"] < 1.0


def test_positions_in_the_table():
    x, _, z = c.PUPIL
    assert row("Camera pupil")[1:3] == [f"−{-x:.1f}", f"{z:.1f}"]
    assert float(row("Diverter")[2]) == c.D
    (x0, z0), (x1, z1) = c.TRAP
    assert row("Black glass")[1:3] == [f"{x0:.0f} to {x1:.0f}", f"{z0:.0f} to {z1:.0f}"]
    assert float(re.match(r"\d+", row("Black glass")[3])[0]) == 2 * c.TRAP_Y
    pocket = z1 - c.POCKET_FLOOR
    assert f"pocket {pocket:.0f} mm deep" in PAGE
    assert math.isclose(math.dist((x, 0, z), (0, 0, c.D)), c.D, abs_tol=0.5)
