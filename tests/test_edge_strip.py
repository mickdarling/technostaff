"""The strip for the photodiodes: a pulse for every line, never through a head, and no false alarm at the board."""
import math

import pytest

from runtime import edge_strip, firmware, hal
from runtime.edge_strip import ACTIVE_MS, FRAME_MS, LEFT, NONE, RIGHT
from runtime.mock import standing, walking
from runtime.projection_engine import Surface
from sim.interlock import blank_mask
from sim.staff import aim
from sim.vec import along
from tests.test_runtime_engine import ALICE, NORTH, ROOM, engine, run
from tests.test_runtime_system import lit

PAUSE = FRAME_MS - ACTIVE_MS


# --- the rules ------------------------------------------------------------------------------------------------------

@pytest.mark.parametrize("left,right,end", [(0, 0, LEFT), (0, 2, LEFT), (2, 0, RIGHT), (1, 0, RIGHT), (0, 1, LEFT),
                                            (1, 1, LEFT), (1, 2, LEFT), (2, 1, RIGHT), (2, 2, NONE)])
def test_the_free_end_is_lit_and_the_left_one_if_both_are(left, right, end):
    assert edge_strip.side(left, right) == end


@pytest.mark.parametrize("strip,gap", [
    ([LEFT] * 18, PAUSE), ([LEFT, RIGHT] * 9, PAUSE), ([NONE] + [LEFT] * 17, PAUSE + ACTIVE_MS / 18),
    ([LEFT] * 17 + [NONE], PAUSE + ACTIVE_MS / 18), ([NONE] + [LEFT] * 16 + [NONE], PAUSE + ACTIVE_MS / 9),
    ([LEFT] * 6 + [NONE] * 6 + [LEFT] * 6, ACTIVE_MS / 3), ([LEFT] * 9 + [NONE] + [LEFT] * 8, PAUSE),
    ([NONE] * 18, FRAME_MS), ([], FRAME_MS)])
def test_longest_gap(strip, gap):
    assert edge_strip.longest_gap_ms(strip) == pytest.approx(gap)


def test_the_limits_lie_inside_the_boards():
    cfg = firmware.settings()
    assert 1000 * edge_strip.MOST_GAP_MS <= cfg["gap_us"]["usual"] - 400
    assert 100 * edge_strip.MOST_MISSING <= cfg["rate_percent"]["usual"] - 4
    assert edge_strip.enough([LEFT] * 18) and not edge_strip.enough([])
    assert edge_strip.enough([LEFT] * 9 + [NONE] + [LEFT] * 8)
    assert not edge_strip.enough([NONE, NONE] + [LEFT] * 16), "the pause between two frames grows past the limit"
    assert not edge_strip.enough([LEFT, LEFT, NONE] * 6), "no long gap, but a third of the pulses"


# --- the engine -----------------------------------------------------------------------------------------------------

def beside(e, u, v, far):
    """A place in the room that this pixel lights, ``far`` metres out."""
    optics, _ = e.rays(NORTH)
    ray = optics.trace(u, v)
    return along(*ray, far)


def test_a_head_at_the_left_edge_moves_the_strip_to_the_right():
    e = engine()
    head = beside(e, 4, 360, 2.0)
    p = run(e, ALICE, head)
    assert not p.black and set(p.strip) >= {RIGHT} and NONE not in p.strip
    cols, zones = e.cols, e.zones
    dark = blank_mask(e.staff.at(aim(NORTH.azimuth, NORTH.elevation)), e.place(e.delay), zones, cols=cols, rows=e.rows)
    for j, end in enumerate(p.strip):
        assert not dark[j * cols + (0 if end == LEFT else cols - 1)], "no strip through a head"
        assert end == LEFT or dark[j * cols], "the left end wherever it is free"


def test_with_a_head_at_each_edge_the_picture_waits_in_the_dark():
    e = engine()
    p = run(e, beside(e, 4, 360, 2.0), beside(e, 1276, 360, 2.0))
    assert p.black and p.reason == "both edges of the picture have to stay dark" and not e.may_show
    q = run(e, ALICE, start=1.5)
    assert not q.black and e.may_show, "and comes back by itself"


def test_the_strip_keeps_off_places_that_must_never_be_lit():
    """A mirror covers the left end of the north wall."""
    e = engine(room=ROOM.with_surface(Surface("mirror", (-2.6, 2.8, 0.0), (1.0, 0.0, 0.0), (0.0, 0.0, 1.0), 2.4, 2.7,
                                              "never")))
    p = run(e, ALICE)
    assert not p.black and set(p.strip) == {RIGHT}


def test_it_is_known_even_while_the_picture_is_dark():
    """Or the picture would come back, find a head again, and blink twice a second."""
    e = engine()
    heads = beside(e, 4, 360, 2.0), beside(e, 1276, 360, 2.0)
    for n in range(4):
        assert run(e, *heads, start=1.5 * n).black
        assert NONE in e.strip and not e.may_show


# --- the whole staff ------------------------------------------------------------------------------------------------

def passing():
    """Somebody walks along the north wall, past the left edge of the picture and into its middle."""
    return walking("passer-by", (-1.5, 2.5), (0.3, 2.5), 0.7)


def test_somebody_walks_past_the_edge_and_the_laser_stays_on():
    s, r = lit([passing()], aim=(math.pi / 2, 0.0))
    used = set()
    r.between = lambda: used.update(r.engine.last.strip if r.engine.last else ())
    r.run_for(2.5)
    assert {LEFT, RIGHT} <= used, "the head did hide the left end for a while"
    assert r.status.state == "lit" and r.status.fault == "NONE", r.why_dark()
    assert s.closest > 0.05


def test_a_strip_at_the_left_only_would_have_stopped_the_staff():
    """What the simulation did not show before: the board counts too few pulses and latches the laser off."""
    s, r = lit([passing()], aim=(math.pi / 2, 0.0))
    show = s.devices.projector.show

    def left_only(picture: hal.DrawList) -> None:
        show(picture)
        s.board.projector.strip = tuple(LEFT if end == LEFT else NONE for end in picture.strip)

    s.devices.projector.show = left_only
    r.run_for(2.5)
    assert r.status.fault in ("BEAM_RATE", "BEAM_GAP"), r.status


def test_somebody_walks_through_the_beam_close_by():
    """For a moment they fill the picture. Then nothing is left to show, and nothing to count."""
    s, r = lit([walking("close", (-1.6, 1.1), (1.6, 1.1), 1.4)], aim=(math.pi / 2, 0.0))
    seen = []
    r.between = lambda: seen.append((bool(r.engine.last and r.engine.last.black), r.status and r.status.fault))
    r.run_for(4.0)
    blacks = [black for black, _ in seen]
    assert True in blacks and False in blacks[blacks.index(True):], "dark, and light again"
    assert {fault for _, fault in seen} == {"NONE"}
    assert s.closest > 0.05


@pytest.mark.parametrize("y", [0.9, 1.5, 2.1])
@pytest.mark.parametrize("x", [0.0, 0.2, 0.6])
def test_dark_only_where_nothing_would_be_left_to_see(x, y):
    e = engine()
    p = run(e, (x, y, 1.62))
    optics, rays = e.rays(NORTH)
    left = 1.0 - sum(e.mask(e.place(e.delay), optics, rays, e.zones)) / len(rays)
    assert p.black == (left < 0.02)


def test_two_people_at_both_edges_and_no_fault():
    """The picture goes black in good order, and the key does not have to be turned again."""
    s, r = lit([], aim=(math.pi / 2, 0.0))
    s.people += [standing("left", -0.75, 2.05), standing("right", 0.75, 2.05)]
    r.run_for(1.0)
    assert r.engine.last.black and "both edges" in r.engine.why and "both edges" in r.why_dark()
    assert r.status.fault == "NONE" and not s.board.light
    s.people.clear()
    assert r.run_until(lambda: r.lit and not r.engine.last.black and s.board.light, 3.0), r.why_dark()
    assert r.status.fault == "NONE"
