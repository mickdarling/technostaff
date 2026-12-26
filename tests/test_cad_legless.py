"""The staff without legs: its ferrule fits, its dock holds it, and it lifts straight out."""

import json
import math
from itertools import combinations
from pathlib import Path

import pytest

from cad import assembly as asm
from cad import fasteners
from cad.parts import BY_NAME
from cad.scad import Program

D = asm.dims()
MANIFEST = json.loads((asm.SCAD.parent / "manifest.json").read_text(encoding="utf-8"))
PAGE = (Path(__file__).resolve().parent.parent / "docs" / "LEGLESS_STAFF.md").read_text(encoding="utf-8")
NEW = asm.FERRULE + asm.DOCK
LOW = ("shaft_tube", "battery_sleds", "cells", "safety_sled", "relay")


def _shared(pair):
    a, b = pair
    return pair, asm.overlap(asm.place(a), asm.place(b))


def test_nothing_collides_in_the_dock(pool):
    jobs = [(a, b) for a, b in combinations(NEW + LOW, 2) if a in NEW or b in NEW]
    hits = {pair: round(v, 1) for pair, v in pool.map(_shared, jobs) if v > asm.TOUCH_MM3}
    assert hits == {}


def test_the_legless_staff_is_the_old_one_with_another_end():
    assert set(asm.ITEMS) - set(asm.LEGLESS) == set(asm.LEGS)
    assert set(asm.LEGLESS) - set(asm.ITEMS) == set(asm.FERRULE)


def test_the_model_draws_the_legless_staff_unless_told_otherwise():
    standing = Program(asm.SCAD / "assembly.scad", {"legless": 0.0}).values()
    assert Program(asm.SCAD / "assembly.scad").values()["legless"] == 1 and standing["legless"] == 0


@pytest.mark.parametrize("k", range(len(fasteners.LEGLESS_SCREWS)))
def test_a_driver_reaches_every_screw(k):
    assert fasteners.blocked(fasteners.LEGLESS_SCREWS[k]) == {}


def test_ferrule_is_flush_with_the_shaft():
    tip, tube = asm.place("ferrule"), asm.place("shaft_tube")
    assert tip.hi[0] == pytest.approx(tube.hi[0], abs=0.02) and tip.lo[0] == pytest.approx(tube.lo[0], abs=0.02)
    assert asm.place("tip_ring").hi[0] < tip.hi[0]
    assert asm.place("tip_ring").lo[2] == pytest.approx(0.0)
    height = max(asm.place(i).hi[2] for i in ("crown_shell", "head_base"))
    assert height == pytest.approx(D["head_z"] + D["head_h"], abs=0.1)  # as tall as before


def test_ferrule_leaves_room_for_the_battery_and_slides_in():
    assert D["ferrule_top_z"] < D["battery_z"]
    plug = BY_NAME["ferrule"]
    assert MANIFEST["ferrule"]["size_mm"][0] == pytest.approx(D["tube_od"])
    assert "47.3" in plug.fit and 47.3 < D["tube_id"]


def test_contacts_stay_off_the_floor_and_meet_the_dock():
    board = asm.place("contact_board")
    assert board.lo[2] == pytest.approx(D["tip_t"])
    assert f"{board.lo[2]:.0f} mm clear of the floor" in PAGE
    assert D["contact_d"] < D["tip_id"]  # inside the rubber
    pins = asm.place("dock_contacts")
    assert pins.hi[2] == pytest.approx(board.lo[2], abs=0.1)  # the springs end where the rings are


@pytest.mark.parametrize("raised", [0.0, 15.0, 60.0, 105.0])
def test_the_staff_lifts_straight_out(raised):
    dock = [asm.place(i) for i in asm.DOCK]
    for item in ("shaft_tube", "ferrule", "tip_ring"):
        up = asm.place(item).transform(((1, 0, 0, 0), (0, 1, 0, 0), (0, 0, 1, raised)))
        assert max(asm.overlap(up, d) for d in dock) < asm.TOUCH_MM3, item


def test_a_staff_that_leans_in_its_dock_touches_the_sleeve():
    """The sleeve does hold it: three degrees of lean is far more than the play."""
    c, s = math.cos(math.radians(3.0)), math.sin(math.radians(3.0))
    leaning = asm.place("shaft_tube").transform(((c, 0, s, 0), (0, 1, 0, 0), (-s, 0, c, 0)))
    assert asm.overlap(leaning, asm.place("dock_socket")) > 100.0


def test_dock_is_round_and_low():
    base, sleeve = asm.place("dock_base"), asm.place("dock_socket")
    assert base.hi[2] == pytest.approx(0.0) and base.lo[2] == pytest.approx(-D["dock_t"])
    assert base.hi[0] - base.lo[0] == pytest.approx(D["dock_od"]) == 280
    assert sleeve.hi[2] == pytest.approx(D["dock_depth"]) == 110
    for quote in ("280 mm across and 16 mm thick", "drops 110 mm into it"):
        assert quote in PAGE
