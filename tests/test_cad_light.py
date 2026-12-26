"""The projector, the beam camera and the ring cameras, traced through the finished parts."""

from pathlib import Path

import pytest

from cad import checks

PAGE = (Path(__file__).resolve().parent.parent / "docs" / "ARCHITECTURE.md").read_text(encoding="utf-8")


@pytest.fixture(scope="module")
def beams(pool):
    angles = [-55, -42, -40, -38, -30, -22, -8, 0, 8, 18, 30, 36, 38, 55]
    return dict(zip(angles, pool.map(checks.beam, map(float, angles))))


def test_beam_leaves_the_head(beams):
    for el in (-22, -8, 0, 8, 18):
        assert beams[el]["clean"] == 1.0, beams[el]
    for el in (-38, -30, 30):
        assert beams[el]["clean"] > 0.92, beams[el]
    for el in (-55, 55):
        assert 0.45 < beams[el]["clean"] < 0.65, beams[el]


def test_table_of_what_the_head_lets_out(pool, beams):
    """Section 4.8 of the architecture quotes these."""
    page = PAGE.split("### 4.8")[1]
    rows = [[c.strip(" *") for c in line.strip("|").split("|")] for line in page.splitlines()
            if line.startswith("| Picture")][:2]
    angles = (-42, -38, -30, 0, 30, 38)
    seen = pool.map(checks.beam_camera, map(float, angles))
    assert rows[0][1:] == [f"{100 * beams[el]['clean']:.0f}%" for el in angles]
    assert rows[1][1:] == [f"{100 * v:.0f}%" for v in seen]


def test_ninety_percent_range(pool):
    fine = dict(zip((-40, 36), pool.map(checks.beam, (-40.0, 36.0), [(21, 13)] * 2)))
    assert all(got["clean"] >= 0.90 for got in fine.values()), fine
    assert "**−40° to +36°**" in PAGE


def test_ring_cameras_see_past_the_staff(pool):
    for got in pool.map(checks.ring, range(4)):
        assert min(got["blocked_from"].values(), default=90.0) > 71.0, got
