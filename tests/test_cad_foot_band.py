"""The floor watch's band (#101, #104): it fits on the staff to build, and its sensors see past it."""

import math
import re
from pathlib import Path

import pytest

from cad import assembly as asm
from cad import foot_band as fb
from sim import foot_watch as study
from sim.legs import Umbrella

ROOT = Path(__file__).resolve().parents[1]


def test_the_band_sits_where_the_study_looks_from():
    first = study.CHOSEN.sensors[0]
    assert (1e-3 * fb.OUT, 1e-3 * fb.UP + study.LIFT) == pytest.approx((first.at[0], first.at[2]))
    assert len(fb.TURNS) == len(study.CHOSEN.sensors) == 7
    # the board's face looks the way the study's sensor does: from its back to its front
    back, front = fb._laid(fb.box((-1, -1, 9), (1, 1, 10))), fb._laid(fb.box((-1, -1, -1), (1, 1, 0)))
    way = [0.5 * (front.lo[k] + front.hi[k] - back.lo[k] - back.hi[k]) for k in range(3)]
    assert [x / 10.0 for x in way] == pytest.approx(first.axis, abs=1e-6)


def test_the_ring_is_one_whole_part():
    ring = fb.ring()
    assert ring.mesh().problems() == [] and ring.mesh().shells() == 1


def test_the_boards_fit_in_the_ring_and_beside_each_other():
    """Seven in a circle: the first two stand for every pair."""
    assert asm.overlap(fb.ring(), fb.board(0)) < 0.01 and asm.overlap(fb.ring(), fb.board(3)) < 0.01
    assert asm.overlap(fb.board(0), fb.board(1)) == 0.0


def test_the_band_touches_nothing_on_the_staff():
    shared = fb.clash()
    assert {"spine_tube", "spine_collars", "safety_loom", "work_loom"} <= set(shared)  # it did look at them
    assert all(v < asm.TOUCH_MM3 for v in shared.values()), shared


def test_the_wires_hole_goes_through_the_tube_and_its_collar_only():
    """``clash`` takes the hole out of every part first, so a hole through a heat pipe would not show there."""
    assert {item for item, mm3 in fb.drilled().items() if mm3 > 0.0} == {"spine_tube", "spine_collars"}


def test_nearer_the_tube_a_board_would_be_in_it():
    """The first version of the study had the sensors 30 mm from the axis. Nobody could have built that."""
    assert asm.overlap(fb.board(0, 30.0), asm.place("spine_tube")) > 50.0
    assert asm.overlap(fb.board(0), asm.place("spine_tube")) == 0.0


def test_the_edges_of_the_view_leave_the_ring_freely():
    s = study.CHOSEN.sensors[0]
    edge = [s.way(u * study.HALF, v * study.HALF) for u in (-1, 0, 1) for v in (-1, 0, 1)]
    assert all(fb.sees_out(d) for d in edge)
    grazing = s.way(math.radians(80.0), 0.0)  # only 1.2 mm of ring is in front of the sensor
    assert not fb.sees_out(grazing), "the check does notice the ring"


def test_it_stays_clear_of_the_blades_and_of_the_folded_legs():
    s = fb.sizes()
    assert s["below_blades"] > 5.0
    assert s["low"] - 1000.0 * Umbrella.for_reach(0.50).folded_top > 60.0  # room for rubber feet and the catch


def test_the_page_quotes_the_band():
    page = re.sub(r"\[([^]]+)\]\([^)]+\)", r"\1", (ROOT / "docs/NEAR_GROUND.md").read_text().replace("*", ""))
    s = fb.sizes()
    for quote in (f"{s['across']:.0f} mm across, {s['high']:.0f} mm high and {s['grams']:.0f} g light",
                  f"{s['below_blades']:.0f} mm below the blades",
                  f"A sensor's board is {fb.WIDE:g} × {fb.DEEP:g} mm",
                  f"the sensors sit {fb.OUT:.0f} mm from the staff's axis",
                  f"a {fb.HOLE:.0f} mm hole"):
        assert quote in page, quote
