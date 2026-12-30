"""The turning plate and its sensors, tried as blocks in the finished Gen 1 crown."""

from pathlib import Path

import pytest

from cad import assembly as asm
from cad import turret as c

PAGE = (Path(__file__).resolve().parent.parent / "docs" / "MULTISENSOR_TURRET.md").read_text(encoding="utf-8")
SECTION = PAGE.split("\n## 7.")[1].split("\n## 8.")[0]


@pytest.fixture(scope="module")
def touching(pool):
    return c.touching(pool)


def test_every_block_was_tried_against_every_part_that_turns(touching):
    assert set(c.neighbours()) | set(c.REPLACED) >= set(asm.TILT + asm.PAN)
    assert len(touching) == len(c.AZIMUTHS) + 1 + len(c.DEEP) * len(c.PLACES)
    assert touching["bearing 0"] == []


def test_plate_is_free_facing_the_window_and_not_facing_away(touching, pool):
    for azimuth in (0, 45, 315):
        assert touching[f"plate {azimuth}"] == []
    for azimuth in (90, 135, 180, 225, 270):
        assert set(touching[f"plate {azimuth}"]) == {"mirror", "mirror_carrier"}
    # "clears everything only while the beam points at least 5 degrees down"
    free = dict(zip(c.AZIMUTHS, pool.map(c.free_tilts, c.AZIMUTHS)))
    everywhere = set.intersection(*map(set, free.values()))
    assert everywhere == set(range(-55, 0, 5))
    assert "at least 5° down" in SECTION


def test_the_filter_sensor_would_have_to_move():
    eye = asm.place("filter_eye")
    touched = [a for a in c.AZIMUTHS if asm.overlap(c.raised(c.plate(a)), eye) > 0.01]
    assert len(touched) == 4 and "in four of its eight positions" in SECTION


def test_flat_sensors_fit_and_full_cameras_do_not(touching):
    for kind in ("flat module", "photodiode"):
        for azimuth in c.PLACES.values():
            assert touching[f"{kind} {azimuth:.0f}"] == [], (kind, azimuth)
    assert touching["full camera 0"] == touching["full camera 180"] == []
    assert "yoke_bearing_arm" in touching["full camera 90"]
    assert touching["full camera 270"] == ["mirror_carrier"]


def test_camera_at_270_meets_the_carrier_only_high_up():
    camera = c.raised(c.sensor(270.0, "full camera"))
    hit = [el for el in range(30, 56) if asm.overlap(camera, asm.place("mirror_carrier", float(el))) > 0.5]
    assert hit and hit == list(range(hit[0], 56))
    assert f"more than {hit[0] - 1}° up" in SECTION


def test_new_blocks_do_not_run_into_each_other():
    assert [got for got in c.among_themselves() if got[2] > 0.01] == []


def test_the_larger_plate_dims_the_picture(pool):
    low, lower, level = pool.map(c.clipped, [0.0] * 3, (-10.0, -30.0, 0.0))
    assert level == 0.0
    assert f"clips {100 * low:.0f}% of it at 10° below level and {100 * lower:.0f}% at 30° below" in SECTION


def test_a_misplaced_plate_is_noticed():
    up = c.raised(c.plate(0.0)).transform(((1.0, 0.0, 0.0, 0.0), (0.0, 1.0, 0.0, 0.0), (0.0, 0.0, 1.0, 38.0)))
    assert asm.overlap(up, asm.place("mirror", 0.0)) > 1.0
