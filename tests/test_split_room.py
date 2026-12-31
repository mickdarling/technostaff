"""Several people, several walls: who owns what, how exact it is, and that every eye stays dark."""

import math
import random

import pytest

from sim import split_room as s
from sim.parallax import EYE_HEIGHT, LIMIT, off_axis, through
from sim.vec import add, angle_between, cross, dot, norm, scale, sub, unit

APART = [n for n in s.CASES if n != "The same picture, side by side"]


def nearest(source, toward, eye):
    """Metres between an eye and a ray, worked out here and not by the code under test."""
    d = unit(sub(toward, source))
    rel = sub(eye, source)
    return norm(rel) if dot(rel, d) <= 0 else norm(cross(rel, d))


# --- 1. zones --------------------

@pytest.mark.parametrize("name", s.CASES)
def test_every_patch_has_one_owner_and_it_is_the_nearest_gaze(name):
    viewers = s.CASES[name]
    drawn = s.plan(viewers)
    assert len({(p.wall, p.at) for p in drawn}) == len(drawn) == len(s.patches())
    by = {v.name: v for v in viewers}
    for p in drawn:
        nearest_gaze = min(v.off_gaze(p.at) for v in viewers)
        if p.owner is None:
            assert nearest_gaze > s.CORE + s.FADE
        else:
            assert by[p.owner].off_gaze(p.at) == nearest_gaze and p.drawn_for == by[p.owner].eye


def test_the_order_of_the_list_does_not_matter():
    for viewers in s.CASES.values():
        assert s.plan(viewers) == s.plan(tuple(reversed(viewers)))


@pytest.mark.parametrize("name", ["Opposite walls", "Adjacent walls", "Three people, three walls"])
def test_one_persons_steps_leave_the_others_picture_alone(name):
    """The point of the split: A walks, and nothing B looks at changes at all."""
    a, *rest = s.CASES[name]
    before = s.plan((a, *rest))
    for step in ((0.3, 0.0, 0.0), (-0.2, 0.1, 0.05)):
        moved = s.Viewer(a.name, add(a.eye, step), add(a.target, step))
        after = s.plan((moved, *rest))
        for other in rest:
            assert s.core_of(other, before) == s.core_of(other, after)


# --- 2. exact --------------------

@pytest.mark.parametrize("name", APART)
def test_everybody_sees_an_exact_window(name):
    viewers = s.CASES[name]
    drawn = s.plan(viewers)
    assert max(s.exactness(viewers, drawn).values()) < 1e-9  # mm
    for v in viewers:
        got = s.judged(v, drawn)
        assert got["exact"] == 1.0 and got["worst_deg"] < 1e-9


def test_exact_means_the_eye_the_wall_and_the_object_are_in_line():
    """Without the matrix or the module's own helpers: random things behind a wall, for each viewer."""
    luck = random.Random(4)
    for v in s.CASES["Opposite walls"]:
        wall = next(w for w in s.ROOM.values() if abs(dot(sub(v.target, w.corner), w.normal)) < 1e-6)
        for _ in range(200):
            u = (luck.uniform(0.2, wall.width - 0.2), luck.uniform(0.2, wall.height - 0.2))
            thing = add(wall.point(*u), scale(wall.normal, -luck.uniform(0.1, 500.0)))
            on = wall.point(*through(off_axis(wall, v.eye), wall, thing))
            assert angle_between(sub(on, v.eye), sub(thing, v.eye)) < 1e-6


def test_a_picture_drawn_for_someone_else_is_not_exact():
    a, b = s.CASES["Opposite walls"]
    drawn = [s.Patch(p.wall, p.at, "B", b.eye) for p in s.plan((a, b)) if p.owner == "A"]
    assert max(math.degrees(s.error(a, p)) for p in drawn) > 5.0


# --- 3. overlap --------------------

def test_apart_all_three_rules_leave_both_alone_or_nearly():
    far = s.meeting(4.0)
    assert far["overlap"] == 0.0
    for rule in ("seam", "lock"):
        for who in "AB":
            assert far[rule][who]["worst_deg"] < 1e-6 and far[rule][who]["depth"] == 1.0


def test_the_seam_never_jumps_and_the_lock_does():
    for gap in (2.0, 1.0, 0.5):
        m = s.meeting(gap)
        assert m["seam"]["jump_deg"] < 0.01
        assert m["lock"]["jump_deg"] > 4.5


@pytest.mark.parametrize("gap", [3.0, 2.5, 1.5, 1.0, 0.5, 0.0])
def test_no_tear_inside_anybodys_picture(gap):
    """The other person used to drop out of the sum all at once, 40 degrees from their gaze."""
    pair, wall = s.converging(gap), s.ROOM["west"]
    by, most = {v.name: v for v in pair}, 0.0
    for height in (0.8, 1.45):
        line = [s.split(pair, wall.point(0.004 * k, height), "west") for k in range(int(wall.width / 0.004))]
        for p, q in zip(line, line[1:]):
            if p.owner and p.owner == q.owner and by[p.owner].off_gaze(p.at) < s.CORE + 0.7 * s.FADE:
                most = max(most, abs(p.depth - q.depth))
    assert 0.0 < most < 0.08  # over 4 mm of wall


def test_what_each_rule_costs_as_the_gazes_close_in():
    got = {g: s.meeting(g) for g in (3.0, 2.0, 1.0, 0.0)}
    depths = [m["seam"]["B"]["depth"] for m in got.values()]
    assert depths == sorted(depths, reverse=True) and depths[0] == 1.0 and depths[-1] < 0.2
    for m in got.values():
        assert m["lock"]["A"]["worst_deg"] < 1e-6  # the first one never notices
        for who in "AB":
            assert m["shared"][who]["worst_deg"] <= math.degrees(LIMIT) + 0.05
            assert m["seam"][who]["worst_deg"] < 7.5
    assert got[1.0]["lock"]["B"]["worst_deg"] > 9.0


def test_the_split_changes_gradually_as_they_close_in():
    depth = [s.meeting(0.1 * k)["seam"]["A"]["depth"] for k in range(30, 9, -2)]
    assert max(abs(p - q) for p, q in zip(depth, depth[1:])) < 0.14


# --- 4. changes --------------------

def run(overlap, seconds=10.0, rate=60):
    d = s.Director()
    seen = [d.step(k / rate, overlap(k / rate)) for k in range(int(seconds * rate) + 1)]
    return d, seen


def test_the_director_does_not_flicker():
    assert run(lambda t: 0.44 + 0.05 * math.sin(9.0 * t))[0].changes == []
    assert run(lambda t: 0.9 if 3.0 < t < 3.9 else 0.0)[0].changes == []
    # Between the two limits it keeps what it has.
    d, _ = run(lambda t: 0.9 if t < 4.0 else 0.38)
    assert [rule for _, rule in d.changes] == ["shared"]


def test_the_director_changes_once_and_dissolves():
    d, seen = run(lambda t: 0.9 if 3.0 < t < 7.0 else 0.0)
    assert [rule for _, rule in d.changes] == ["shared", "seam"]
    assert d.changes[0][0] == pytest.approx(3.0 + d.patience, abs=0.05)
    mixing = [m for rule, m in seen if rule == "shared"]
    assert mixing[0] < 0.05 and max(b - a for a, b in zip(mixing, mixing[1:])) < 0.02 and max(mixing) == 1.0


# --- 5. eyes --------------------

@pytest.mark.parametrize("rule", s.RULES)
def test_no_light_reaches_any_tracked_eye_whoever_owns_the_wall(rule):
    """Random people, random projector places, every rule: checked with a closest approach of our own."""
    luck = random.Random(11)
    kept = 0
    for _ in range(6):
        viewers = tuple(s.Viewer(n, (luck.uniform(-1.8, 1.8), luck.uniform(-2.5, 2.5), luck.uniform(1.2, 1.8)),
                                 luck.choice([(0.0, 3.0, 1.5), (0.0, -3.0, 1.5), (-2.25, 0.0, 1.5)]))
                        for n in "ABC")
        source = (luck.uniform(-2.0, 2.0), luck.uniform(-2.8, 2.8), 1.65)
        drawn = s.plan(viewers, rule)
        # One more person whom no picture is drawn for, who is only tracked.
        eyes = [v.eye for v in viewers] + [(luck.uniform(-2, 2), luck.uniform(-2.8, 2.8), 1.1)]
        for radius in (s.HEAD, s.EYE):
            shown = s.lit(source, drawn, eyes, radius)
            kept += len(shown)
            for p in shown:
                assert min(nearest(source, p.at, e) for e in eyes) > radius - 1e-9
    assert kept > 10_000  # and the walls are not simply off


def test_the_whole_pupil_is_covered_at_both_eyes():
    """The mask round the point between the eyes covers each real eye, 32 mm to the side."""
    v = s.CASES["Adjacent walls"][1]
    source = s.STAFF
    side = unit(cross(v.gaze, (0.0, 0.0, 1.0)))
    for p in s.lit(source, s.plan((v,)), [v.eye]):
        for way in (-0.032, 0.032):
            assert nearest(source, p.at, add(v.eye, scale(side, way))) > 0.13


def test_where_the_staff_stands_decides_what_the_masks_cost():
    got = s.places()
    beside, between = got["By the side wall, level with them"], got["Between them, in the middle of the room"]
    behind = got["Behind one of them"]
    for who in "AB":
        assert beside[who]["masked"] == 0.0 and beside[who]["shadow_m"] == 0.0
        assert between[who]["masked"] > 0.3
    assert behind["B"]["facing_deg"] < 10.0  # the light comes straight at a face: the mask is not optional


# --- 6. projectors --------------------

@pytest.mark.parametrize("name", APART)
def test_what_it_takes_to_light_everybodys_wall(name):
    one, fan, three, six = s.served(s.CASES[name]).values()
    assert one < 0.05  # Gen 1 leaves somebody in the dark
    assert three > 0.85 and six > 0.99
    assert (fan > 0.99) == (name == "One long wall, 3.6 m apart")


def test_gen_1s_mirror_cannot_serve_two_walls_in_turn():
    assert s.flip_torque() > 100 * (s.MOTOR - s.DRAG)
    # Bang-bang: half the turn speeding up, half slowing down.
    inertia = 0.042 * 0.075**2 / 12
    speed = s.flip_torque() / inertia * s.GAP / 2
    assert speed * s.GAP / 2 == pytest.approx(math.pi / 2)


def test_one_projector_on_a_wall():
    wide, tall = s.picture_at(3.0)
    assert 2.4 < wide < 2.6 and wide / tall == pytest.approx(16 / 9, rel=0.01)
    assert s.converging(2.0)[0].eye[2] == EYE_HEIGHT
