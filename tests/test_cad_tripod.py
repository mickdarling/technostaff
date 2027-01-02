"""The tripod of G1 v1.3-H as parts (#92): nothing touches, folded, on the way, open and letting go."""

import math
from collections import defaultdict

import pytest

from cad import assembly as asm
from cad import tripod
from cad.kernel import read_stl
from sim.tripod import CHOSEN


def test_nothing_collides(pool):
    """Every pair that could meet, in fourteen positions of the legs, in the dock, and with the hooks held open."""
    worst = defaultdict(float)
    tried = [f for some in pool.map(tripod.clashes, tripod.positions()) for f in some]
    for found in tried:
        if tripod.collides(found):
            worst[found[:2]] = max(worst[found[:2]], round(found[4], 1))
    assert worst == {}
    assert len(tried) == len(tripod.jobs()) == tripod.json.loads(tripod.RESULTS.read_text())["pairs"]


def test_every_item_is_tried():
    seen = {i for j in tripod.jobs() for i in j[:2]}
    assert seen == {*tripod.ITEMS, *tripod.STAFF, *tripod.DOCKED}
    assert tripod.ANGLES[0] == 0.0 and tripod.OPEN in tripod.ANGLES and max(tripod.ANGLES) > tripod.OPEN
    past = CHOSEN.sleeve_at(tripod.OPEN) - CHOSEN.sleeve_at(max(tripod.ANGLES))
    assert CHOSEN.lip < past < tripod.D["tp_over"] / 1000


@pytest.mark.parametrize("name", tripod.BY_NAME)
def test_the_files_are_the_drawn_parts(name):
    mesh = read_stl(tripod.FOLDER / f"{name}.stl")
    drawn = tripod.program("tripod_parts").solid(name).mesh()
    assert mesh.problems() == [] and mesh.shells() == 1
    assert mesh.volume() == pytest.approx(drawn.volume(), rel=1e-3) and mesh.size == pytest.approx(drawn.size, abs=0.01)


def test_the_drawn_struts_reach_the_sleeves_pins():
    """The angle and the height come from two formulas. Both ends of a strut have to meet its pins."""
    for t in (0.0, 50.0, tripod.OPEN):
        strut, pins, sleeve = (tripod.place(i, t) for i in ("struts", "pins", "sleeve"))
        assert strut.hi[2] == pytest.approx(tripod.sleeve_at(t) + tripod.D["tp_strut_w"] / 2, abs=0.05)
        assert asm.overlap(strut, pins) < asm.TOUCH_MM3 and asm.overlap(sleeve, pins) < asm.TOUCH_MM3


def test_the_hooks_hold_the_pin_and_have_to_be_turned_to_let_it_by():
    """Lift the sleeve with the hooks in place, and its pin is stopped. Turned away, they let it by."""
    up = tripod.OPEN - 4.0  # the pin is 3 mm higher
    assert asm.overlap(tripod.place("hooks"), tripod.place("pins", tripod.OPEN)) < 0.5
    assert asm.overlap(tripod.place("hooks"), tripod.place("pins", up)) > 15.0
    assert asm.overlap(tripod.place("hooks", 0.0, tripod.PRESSED), tripod.place("pins", up)) < 0.5


def test_open_feet_touch_the_floor_and_the_tip_does_not():
    feet = tripod.place("feet", tripod.OPEN)
    assert feet.lo[2] == pytest.approx(-tripod.D["tp_lift"], abs=0.05)
    tip = tripod.place("tip_ring")
    assert tip.lo[2] == pytest.approx(0.0, abs=0.01)
    far = max(math.hypot(*v[:2]) for f in feet.facets for v in f.verts)
    assert tripod.D["tp_reach"] < far < tripod.D["tp_reach"] + tripod.D["tp_ball"] + 1.0
