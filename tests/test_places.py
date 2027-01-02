"""Every part of a board has a place, every plug can be plugged in, and the staff leaves the room for it (#107)."""
from dataclasses import replace
from pathlib import Path

import pytest

from cad import assembly as asm
from cad.assembly import dims
from cad.kernel import box
from hardware.electrical import boards, harness, places, power
from hardware.electrical.places import BACK, FRONT, PLANS, ROOM, covered, edge_needed, mouths, outline, problems, spots

ROOT = Path(__file__).resolve().parent.parent
SPEC = (ROOT / "hardware" / "electrical" / "pcb_spec.md").read_text(encoding="utf-8")
DONE = tuple(PLANS)


@pytest.mark.parametrize("name", DONE)
def test_every_part_has_a_place_and_every_plug_can_be_reached(name):
    assert problems(name) == []


@pytest.mark.parametrize("name", DONE)
def test_the_tracks_get_their_share_of_both_sides(name):
    assert max(covered(name).values()) <= places.FULL


def test_the_check_finds_what_is_wrong(monkeypatch):
    """Each of these is a mistake somebody could make while moving parts about."""
    plan = PLANS["ring"]

    def said(side, ref, at, **more):
        moved = {s: dict(p) for s, p in plan.at.items()}
        moved[FRONT].pop(ref, None), moved[BACK].pop(ref, None)
        if at:
            moved[side][ref] = at
        monkeypatch.setitem(PLANS, "ring", replace(plan, at=moved, **more))
        return " / ".join(problems("ring"))

    assert said(FRONT, "J6", None) == "J6 has no place"
    assert "J6 reaches over" in said(FRONT, "J6", (30.0, -15.3, 0))
    assert "want the same place" in said(FRONT, "J6", (3.0, -15.3, 0))
    assert "J2 is 8 mm high, and the front has 6" in said(FRONT, "J2", (-5.0, -4.0, 0))  # no power plug in front
    assert "in the way of what goes into J6" in said(FRONT, "J6", (14.5, -15.3, 2))  # its mouth looks into the board
    assert "J5 and J3 want the same place on the front" in said(BACK, "J3", (0.0, -10.5, 0))  # its pins
    assert "U1 is in the way of what goes into J17" in said(BACK, "J17", (-6.0, 2.0, 1))
    assert "J6 lies where the board is held" in said(FRONT, "J6", (16.5, -15.3, 0), held=((15.0, -20.0, 23.0, -14.0),))


def test_a_turn_takes_the_mouth_with_it():
    at = {k: places.turned((-1.0, -4.0, 2.0, 0.5), 10.0, 20.0, k) for k in range(4)}
    assert at == {0: (9.0, 16.0, 12.0, 20.5), 1: (9.5, 19.0, 14.0, 22.0),
                  2: (8.0, 19.5, 11.0, 24.0), 3: (6.0, 18.0, 10.5, 21.0)}


def test_eight_plugs_for_the_distance_sensors_would_not_find_enough_edge():
    """Why four sensors share one. The board's upright sides stand in the collar's grooves."""
    ring = boards.BOARDS["ring"]
    left, _, right, _ = PLANS["ring"].usable
    both_sides = 4 * (right - left)
    need = edge_needed(ring)
    one, two = (places.OUTLINES[f"gh_hdr_{n}"].box for n in (4, 10))
    before = need + 8 * (one[2] - one[0] + 2 * ROOM) - 2 * (two[2] - two[0] + 2 * ROOM)
    assert need < both_sides < before
    assert need > 0.5 * both_sides  # one side alone is not enough either
    assert f"{before:.0f} mm of edge, where both sides together have {both_sides:.0f}" in SPEC


def test_what_goes_up_leaves_upward_and_what_comes_from_the_shaft_enters_from_below():
    h = harness.heights("crown")
    turn = {ref: at[2] for parts in PLANS["ring"].at.values() for ref, at in parts.items()}
    middle = h["ring"]
    for c in harness.CROWN_CABLES:
        for end, other in ((c.a, c.b), (c.b, c.a)):
            if end.at.startswith("ring.J"):
                assert turn[end.at.split(".")[1]] == (2 if h[other.height] > middle else 0), c.id


def test_a_ground_pin_stands_between_the_laser_line_and_the_next_plug():
    """Three equal plugs in a row, all the same way round. So from either side LASER_V has ground beside it."""
    ring, at = boards.BOARDS["ring"].components, PLANS["ring"].at[BACK]
    row = sorted((at[r][0], r) for r in ("J2", "J3", "J7"))
    assert [r for _, r in row][0] == "J2" and len({at[r][1:] for _, r in row}) == 1
    assert all(list(ring[r].pins.values())[1] == "GND" for _, r in row)
    assert row[1][0] - row[0][0] - 3.0 > 7.0  # mm from LASER_V to VMOT, if they are the nearer two


# What stands round each board in the staff to build.
ROUND = {"ring": ("camera_ring", "camera_board", "camera_core", "ribbon_couplers", "ring_cameras", "spine_tube"),
         "head": ("crown_neck", "crown_cradle", "crown_vents", "crown_fan", "projector", "video_board", "camera_core")}


def _in_the_staff(name, side, at, tall):
    """A piece of a board's plan as a block in the staff, as high as its side allows or a plug is."""
    d = dims("crown")
    thick, left, right = 1.6, at[0], at[2]
    if name == "ring":
        x, z, front = d["ring_board_x"], d["tube_top_z"] + 5 + 20, 1
    else:  # under the cradle, its front toward the back of the staff: so its left is the staff's right
        x, z, front, left, right = -12.0, d["deck_z"] - d["base_t"] - 3 - 20, -1, -at[2], -at[0]
    ahead = (front > 0) == (side == FRONT)
    low, high = (x + thick, x + thick + tall) if ahead else (x - tall, x)
    return box((low, left, z + at[1]), (high, right, z + at[3]))


@pytest.mark.parametrize("name", DONE)
def test_the_staff_leaves_the_height_on_both_sides_and_the_way_into_every_plug(name):
    """Two plugs of the head board once looked up against the cradle, and two of the ring board met the tube's rim."""
    plan, things = PLANS[name], {i: asm.place(i, None, "built") for i in ROUND[name]}
    for side in (FRONT, BACK):
        block = _in_the_staff(name, side, plan.usable, plan.tall[side])
        assert {i: asm.overlap(block, s) for i, s in things.items() if asm.overlap(block, s) > 0.5} == {}, side
    for ref, (lane, _) in mouths(name).items():
        side = next(s for s, p in plan.at.items() if ref in p)
        way = _in_the_staff(name, side, lane, outline(boards.BOARDS[name].components[ref]).tall)
        hit = {i: asm.overlap(way, s) for i, s in things.items()}
        assert max(hit.values()) < 5.0, (ref, hit)  # mm3: a corner, which wires leave free by themselves


def test_the_head_boards_parts_would_not_fit_on_one_side():
    """Its back was to stay free for a motor driver. With the open crown that driver is in the hub."""
    plan, share = PLANS["head"], covered("head")
    pins = sum((s.box[2] - s.box[0] + 2 * ROOM) * (s.box[3] - s.box[1] + 2 * ROOM) for s in spots("head") if s.pins)
    whole = (plan.usable[2] - plan.usable[0]) * (plan.usable[3] - plan.usable[1])
    assert share[FRONT] + share[BACK] - pins / whole > 1.0


def test_four_sensors_do_not_overload_the_one_pin_that_feeds_them():
    peak = 0.15  # A, Pololu's figure for one board
    for ref in ("J8", "J9"):
        fed = [c for c in harness.CABLES if c.a.at == f"ring.{ref}"]
        assert len(fed) == 4 and sum(n == "3V3_TOF" for c in fed for n, _ in c.wires) == 1
        assert 4 * peak <= 0.7 * power.PLUG_AMPS["gh"] and 4 * peak <= power.AMPACITY[28]


def test_a_cut_supply_wire_silences_sensors_and_so_darkens_the_staff():
    """The chain has no second way in: behind a break nothing is fed, and fewer than eight sensors read as somebody."""
    joins = [(c.a.at.split(".")[0], c.b.at.split(".")[0]) for c in harness.CABLES if "3V3_TOF" in dict(c.wires)]
    for cut in joins:
        fed, todo = {"ring"}, ["ring"]
        while todo:
            at = todo.pop()
            for a, b in joins:
                if a == at and (a, b) != cut and b not in fed:
                    fed.add(b)
                    todo.append(b)
        assert len(fed - {"ring"}) < 8, cut
    page = (ROOT / "firmware" / "ring_node" / "README.md").read_text(encoding="utf-8")
    assert "fewer than eight sensors" in page


def test_the_specification_gives_the_plan():
    """The table in the page is the plan, part by part, with the sides' share."""
    for name in DONE:
        for side, share in covered(name).items():
            assert f"{side}: {share:.0%}" in SPEC.replace("**", ""), (name, side)
        assert f"plan_{name}.svg" in SPEC
    assert places.estimated("ring") == ["mf_hdr_2", "ring_node"]
    assert places.estimated("head") == ["buck_laser", "smd_passives"]
    assert "Plug J17 in before the board goes into its grooves" in SPEC.replace("`", "")


def test_a_lane_is_as_wide_as_its_plug():
    for ref, (lane, _) in mouths("ring").items():
        x = outline(boards.BOARDS["ring"].components[ref]).box
        assert sorted((round(lane[2] - lane[0], 6), round(lane[3] - lane[1], 6))) == sorted(
            (round(x[2] - x[0], 6), places.PUSH)), ref


def test_spots_count_the_pins_that_come_through():
    there = [s for s in spots("ring") if s.pins]
    assert {s.ref for s in there} == {"J2", "J3", "J7"} and {s.side for s in there} == {FRONT}
