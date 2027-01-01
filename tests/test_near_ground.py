"""The floor round the staff's foot: how near light gets, what it looks like there, and whether eyes are safe."""

import json
import math
import random
import re
import xml.etree.ElementTree as ET
from dataclasses import replace
from pathlib import Path

import pytest

from sim import near_ground as ng
from sim import near_ground_figures as figures
from sim import open_crown as oc
from sim.__main__ import main
from sim.interlock import SafetyConfig, Zone, blank_mask
from sim.vec import Rigid, dot, sub, unit
from tests.near import difference

ROOT = Path(__file__).resolve().parent.parent
REPORT = json.loads((ROOT / "docs/figures/near_ground.json").read_text())
GEN1, SECOND = ng.GEN1, ng.SECOND
FLOOR = -ng.HEIGHT / 1000.0


def scatter(at, n=14, m=9, second=SECOND):
    """Pixels all over the picture with what becomes of each."""
    proj = at.last.proj
    for i in range(n):
        for j in range(m):
            u, v = (i + 0.5) * proj.width / n, (j + 0.5) * proj.height / m
            yield u, v, *ng.follow(at, u, v, second)


def test_command_rebuilds_the_committed_figure_and_numbers(tmp_path, capsys):
    """If this fails, run: python3 -m sim ground --out docs/figures"""
    assert main(["ground", "--out", str(tmp_path), "--tables"]) == 0
    assert capsys.readouterr().out.count("|---") > 6
    assert difference(json.loads((tmp_path / "near_ground.json").read_text()), REPORT) is None
    text = (tmp_path / "near_ground.svg").read_text()
    assert ET.fromstring(text).tag.endswith("svg") and "nan" not in text
    assert len(text) == pytest.approx(len((ROOT / "docs/figures/near_ground.svg").read_text()), rel=0.02)


# --- two mirrors ------------------------------------------------------------------------------------------------

@pytest.mark.parametrize("pan, el", [(0.0, 64.0), (30.0, 50.0), (200.0, 58.0)])
def test_light_obeys_the_law_of_reflection_at_both_mirrors(pan, el):
    """By hand, from the scanner on. And the picture's origin is as far away as the light's path is long."""
    at = ng.setting(GEN1, SECOND, pan, el)
    a = math.radians(pan)
    facing = SECOND.facing[0] * math.cos(a), SECOND.facing[0] * math.sin(a), SECOND.facing[2]
    seen = 0
    for u, v, fate, q, d in scatter(at):
        if fate != "floor":
            continue
        seen += 1
        one, way = at.first.trace(u, v)
        two = tuple(c / 1000 for c in q)
        assert unit(sub(two, one)) == pytest.approx(way, abs=1e-9)  # straight from mirror to mirror
        came = unit(sub(one, at.first.origin))
        for before, after, normal in ((came, way, at.first.normal), (way, d, facing)):
            assert dot(after, normal) == pytest.approx(-dot(before, normal), abs=1e-9) and dot(after, normal) > 0.0
            assert sub(after, before) == pytest.approx(tuple(2.0 * dot(after, normal) * n for n in normal), abs=1e-9)
        x, y = ng.lands(q, d)
        spot = (x, y, FLOOR)
        path = math.dist(at.first.origin, one) + math.dist(one, two) + math.dist(two, spot)
        assert path == pytest.approx(math.dist(at.last.v_origin, spot), abs=1e-9)
    assert seen > 20


@pytest.mark.parametrize("second, pan, el", [(None, 0.0, -50.0), (None, 70.0, -55.0), (SECOND, 0.0, 66.0),
                                             (SECOND, 45.0, 56.0), (SECOND, 110.0, 44.0)])
def test_the_pixel_for_a_spot_is_the_one_whose_light_lands_there(second, pan, el):
    at = ng.setting(GEN1, second, pan, el)
    lit = 0
    for u, v, fate, q, d in scatter(at):
        if fate == "floor":
            assert ng.pixel(at, *ng.lands(q, d)) == pytest.approx((u, v), abs=1e-6)
            lit += 1
        elif d[2] < -0.1 and fate in ("neck", "fins", "shaft"):
            assert ng.pixel(at, *ng.lands(q, d)) is None
    assert lit > 15


def test_one_small_matrix_straightens_the_picture():
    for at in (ng.best(GEN1, SECOND, 0.3), ng.setting(GEN1, SECOND, 45.0, 60.0), ng.best(GEN1, None, 2.0)):
        rows = ng.floor_matrix(at)
        for u, v, fate, q, d in scatter(at):
            if fate == "floor":
                spot = (*ng.lands(q, d), 1.0)
                a, b, c = (dot(r, spot) for r in rows)
                assert (a / c, b / c) == pytest.approx((u, v), abs=1e-6)


def test_the_second_mirror_is_an_ordinary_rectangle_just_outside_the_first_ones_circle():
    assert SECOND.length == pytest.approx(math.hypot(35.0, SECOND.height(14.0) - SECOND.height(49.0)))
    assert SECOND.height(SECOND.inner) > SECOND.height(SECOND.outer)  # its outer edge is the lower one
    half = 0.5 * GEN1.mirror_long
    assert SECOND.gap > math.hypot(half + GEN1.mirror_shift, 0.0)  # the far end of the glass as it tips


# --- what stands in the way ----------------------------------------------------------------------------------------

def test_round_things_by_walking_along_the_light():
    rng = random.Random(5)
    agreed = 0
    for _ in range(400):
        q = (rng.uniform(-50, 50), rng.uniform(-50, 50), rng.uniform(0, 60))
        a, steep = rng.uniform(0, math.tau), rng.uniform(0.5, 1.5)
        d = (math.cos(a) * math.cos(steep), math.sin(a) * math.cos(steep), -math.sin(steep))
        ring = rng.uniform(15, 60), rng.uniform(-60, -40), rng.uniform(-200, -70)
        walk = [tuple(q[k] + 0.25 * s * d[k] for k in range(3)) for s in range(1600)]
        want = any(ring[2] <= z <= ring[1] and math.hypot(x, y) < ring[0] for x, y, z in walk)
        near = any(ring[2] - 1 <= z <= ring[1] + 1 and math.hypot(x, y) < ring[0] + 1 for x, y, z in walk)
        if want == near:  # leave out those that only just touch
            agreed += 1
            assert ng._meets(ring, q, d) is want
    assert agreed > 300


@pytest.mark.parametrize("pan, el", [(20.0, -40.0), (45.0, -40.0), (62.0, -25.0), (45.0, -20.0), (240.0, -30.0)])
def test_fins_by_walking_along_the_light(pan, el):
    """Three fins are hollow, and the one at 225 degrees is not."""
    at = ng.setting(GEN1, None, pan, el)
    turns = [(math.cos(a), math.sin(a), fin, 0.5 * fin.thick + fin.cover) for a, fin in GEN1.standing]
    assert [fin.waist for *_, fin, _ in turns] == [6.0, 6.0, 0.0, 6.0]
    hit = missed = 0
    for _, _, fate, q, d in scatter(at, 30, 6):
        if fate == "mirror" or d[2] > -0.05:
            continue
        inside = False
        for step in range(450):  # 180 mm, which is past every fin
            x, y, z = (q[k] + 0.4 * step * d[k] for k in range(3))
            for c, s, fin, thick in turns:
                out, side = x * c + y * s, y * c - x * s
                if out < 40.0 or abs(side) > 8.0:
                    continue
                inside |= 75.0 - fin.depth(z) < out < 75.0 and abs(side) < thick and ng.UPRIGHT < z < 92.0
                inside |= any(all(lo < c < hi for lo, c, hi in zip(low, (out, side, z), high))
                              for low, high in (*ng.FOOT, *ng.EARS))
        hit += inside
        if inside:
            assert ng._meets_fin(GEN1, q, d)
        else:  # the walk may step over a corner, so ask for a little more than a touch
            slim = replace(GEN1, fin=replace(GEN1.fin, cover=0.0, inner=60.5, outer=74.5, waist=5.0),
                           cable=replace(GEN1.cable, cover=0.2, inner=60.5, outer=74.5))
            missed += ng._meets_fin(slim, q, d)
    assert hit > 2 and missed <= 1


def test_ribs_by_walking_along_the_light():
    """Thin plates all round the neck, deepest 33 mm under its rim. Four of them end where a fin begins."""
    assert [ng.rib_edge(z) for z in (-52.0, -85.0, -178.0, -180.0)] == pytest.approx([42.0, 75.0, 42.0, 42.0])
    hit = missed = 0
    for el, pan in ((68.0, 11.0), (60.0, 30.0), (56.0, 80.0)):
        for _, _, fate, q, d in scatter(ng.setting(GEN1, SECOND, pan, el), 40, 22, SECOND):
            if fate not in ("floor", "ribs"):
                continue
            inside = False
            for step in range(700):
                x, y, z = (q[k] + 0.4 * step * d[k] for k in range(3))
                turn = math.atan2(y, x) - math.radians(45.0)
                k = round(turn / math.tau * 16)
                side = math.hypot(x, y) * math.sin(turn - k * math.tau / 16)
                top = -116.0 if k % 4 == 0 else -52.0
                inside |= abs(side) < 0.8 and 42.0 < math.hypot(x, y) < ng.rib_edge(z) and -178.0 < z < top
            hit += inside and fate == "ribs"
            missed += inside != (fate == "ribs")
    assert hit > 20 and missed <= 2  # the walk may step over a corner


def test_ribs_stripe_the_near_picture():
    for who, far in (("second", "0.2"), ("second", "0.3"), ("today", "1.2")):
        r = REPORT["ribs"][who][far]
        assert 0.0 < r["share"] < 0.4 and 0.0 < r["stripe_m"] < 0.5 * r["every_m"]
    assert REPORT["ribs"]["second"]["0.2"]["share"] > REPORT["ribs"]["second"]["0.8"]["share"]
    assert REPORT["ribs"]["today"]["2"]["share"] == 0.0  # so far out the light clears them


def test_the_rim_hides_the_floor_by_plain_trigonometry():
    """From the mirror to the neck's rim, 42 mm out and 51 mm down: no light straight ahead is steeper."""
    deg, out = REPORT["limits"]["neck and its lid"]["today"]
    steepest = 0.0
    for low in range(0, 30):
        at = ng.setting(GEN1, None, 0.0, ng.DOWN + low)
        for v in range(0, 720, 2):
            got = at.first.trace(640.0, float(v))
            if got:
                q, d = tuple(1000 * c for c in got[0]), got[1]
                here = math.degrees(math.atan2(-d[2], d[0]))
                rim = math.degrees(math.atan2(q[2] + 51.2, 42.0 - q[0]))
                lid = math.degrees(math.atan2(q[2] + 46.5, 33.0 - q[0])) if q[0] < 33.0 else 90.0
                if here < min(rim, lid):
                    steepest = max(steepest, here)
    assert deg == pytest.approx(steepest, abs=0.15)
    assert out == pytest.approx(1.65 / math.tan(math.radians(deg)), abs=0.02)


def test_limits_come_in_the_right_order():
    limits = REPORT["limits"]
    worst = limits["all of them, between two fins"]
    for name, row in limits.items():
        for who in ("today", "second"):
            deg, out = row[who]
            assert 0.0 < deg < 90.0 and (name.endswith("over a fin") or out <= worst[who][1] + 1e-9)
    # Today it is the neck and nothing else. With the second mirror it is the neck as well, 1.1 m nearer.
    assert limits["neck and its lid"] == worst
    bare = REPORT["ways"]["Second mirror on the yoke"]["first_light_m"]
    assert bare < REPORT["with_hand_m"] < bare + 0.007  # a fist takes half a centimetre


def test_height_moves_the_edge_by_little():
    for name, per_metre in (("today", 0.80), ("second", 0.10)):
        rows = REPORT["by_height"]
        assert (rows["1.8"][name] - rows["1.6"][name]) / 0.2 < per_metre
        assert rows["1.65"][name] == pytest.approx(REPORT["limits"]["all of them, over a fin"][name][1], rel=1e-3)
    flat = ng.at_height((45.0, 2.0), 1.75)
    assert flat == pytest.approx(2.1)


# --- how near -------------------------------------------------------------------------------------------------------

def test_first_light_by_trying_very_many_rays():
    """No ray of many thousands lands nearer than the search says, and some land close to it."""
    for second, name in ((None, "Today's crown"), (SECOND, "Second mirror on the yoke")):
        want, nearest = REPORT["ways"][name]["first_light_m"], math.inf
        for el in ([-55.0, -53.0, -50.0, -45.0] if second is None else [70.0, 68.0, 66.0, 62.0]):
            for pan in (0.0, 90.0):
                for _, _, fate, q, d in scatter(ng.setting(GEN1, second, pan, el), 64, 36, second):
                    if fate == "floor":
                        nearest = min(nearest, math.hypot(*ng.lands(q, d)))
        assert want - 0.001 < nearest < want + 0.03


def test_no_dark_ring_if_the_lower_stop_moves_too():
    for room, r in REPORT["reach"].items():
        assert r["to_m"] >= r["first_from_m"], room
        assert r["from_m"] < 0.165 < 1.1 < r["today_m"]
        assert r["hole_m"] == pytest.approx(r["today_m"] - r["to_m"], abs=0.002)
    assert max(r["hole_m"] for r in REPORT["reach"].values()) > 0.14  # with today's stop there would be one


def test_toward_the_cables_the_light_comes_from_the_side():
    """The mirror cannot face the fin that carries the cables. Turned aside, it still lights the floor there."""
    assert [ng.faces(GEN1, p) for p in (-135.0, 217.0, 219.0, 225.0, 231.0, 233.0, 585.0)] == [
        False, True, False, False, False, True, False]
    for second, far in ((SECOND, 0.161), (None, 1.17)):
        pan, el = ng.strip(GEN1, second, GEN1.stop, far)
        assert ng.faces(GEN1, pan) and GEN1.stop_half <= abs(pan - GEN1.stop) < 45.0
        at = ng.setting(ng.without_fins(GEN1), second, pan, el)
        c = -math.cos(math.radians(45.0))
        assert all(ng.pixel(at, far * c - 0.01 * k * c, far * c + 0.01 * k * c) for k in range(-10, 11))


def test_a_thicker_neck_costs_floor():
    """The light that lands nearest just clears the neck's foot, so a neck that stands out further takes it away."""
    now = max(r["from_m"] for r in REPORT["reach"].values())
    thick = REPORT["thick_neck_m"]
    assert now + 0.03 < thick["5"] < thick["10"] - 0.04 and thick["10"] < 0.3
    fat = ng.thicker(GEN1, 10.0)
    assert ng.rims(fat)[-3] == (52.0, GEN1.lid[-1][1], ng.NECK_FOOT) and fat.fin == GEN1.fin
    assert ng.strip(fat, SECOND, 0.0, thick["10"] - 0.02) is None


@pytest.mark.parametrize("second, far", [(SECOND, 0.16), (SECOND, 0.30), (None, 1.25)])
def test_a_strip_is_lit_from_end_to_end_but_for_the_fins(second, far):
    """Every 2 mm. What is dark is behind a fin, and nothing else."""
    found = ng.strip(GEN1, second, 45.0, far)
    assert found is not None
    bare, real = (ng.setting(crown, second, *found) for crown in (ng.without_fins(GEN1), GEN1))
    c, dark = math.cos(math.radians(45.0)), 0
    for k in range(-50, 51):
        spot = far * c - 0.002 * k * c, far * c + 0.002 * k * c
        assert ng.pixel(bare, *spot)
        dark += ng.pixel(real, *spot) is None
    assert 0.002 * dark >= ng.bar(GEN1, second, far) - 1e-9


def test_a_fin_leaves_a_bar_that_another_position_fills():
    """Two positions, 30 cm out behind a fin: each has its bar, and no spot is in both."""
    c = math.cos(math.radians(45.0))
    spots = [(0.3 * c - 0.002 * k * c, 0.3 * c + 0.002 * k * c) for k in range(-40, 41)]
    dark = {(aside, el): {k for k, spot in enumerate(spots)
                          if not ng.pixel(ng.setting(GEN1, SECOND, 45.0 + aside, el), *spot)}
            for aside in (-20.0, 20.0) for el in (62.0,)}
    a, b = dark.values()
    assert 3 < len(a) < 30 and 3 < len(b) < 30 and not a & b
    bars, cables = REPORT["fins"]["bar_m"], REPORT["fins"]["bar_cables_m"]
    assert 0.01 < bars["0.3"] < bars["0.5"] < bars["0.8"] < 0.025 and cables["0.8"] < 0.035 < bars["0.2"]
    assert all(bars[far] <= cables[far] for far in bars) and cables["0.8"] > 1.4 * bars["0.8"]  # hollow helps far out
    assert min(REPORT["fins"]["bar_beside_m"]) > bars["0.5"]
    assert REPORT["fins"]["whole_from_m"] == pytest.approx(0.16) and REPORT["fins"]["bar_today_m"] == 0.0
    assert ng.around(GEN1, SECOND, 0.25, 1.0) == 1.0


def test_every_direction_can_be_lit_and_four_positions_make_a_ring():
    assert set(REPORT["ring_lit"].values()) == {1.0}
    once = REPORT["ring_at_once_deg"]
    assert all(once[far] > 110.0 for far in ("0.2", "0.3", "0.5")) and once["1"] < 45.0
    low, high = GEN1.swing
    at = [ng.setting(GEN1, SECOND, pan, 64.0) for pan in (-90.0, 0.0, 90.0, 180.0)]
    assert all(low <= pan <= high for pan in (-90.0, 0.0, 90.0, 180.0))
    dark = [a for a in range(0, 360, 2) if not any(
        ng.pixel(s, 0.3 * math.cos(math.radians(a)), 0.3 * math.sin(math.radians(a))) for s in at)]
    assert len(dark) <= 8  # a fin's own shadow here and there; another turn of the mirror fills it


def test_the_other_ways_fall_short():
    near = {name: max(w["strip_m"].values()) for name, w in REPORT["ways"].items()}
    assert near["Second mirror on the yoke"] < 0.3 * min(v for k, v in near.items() if "Second" not in k)
    assert near["Both"] < near["Mirror tips to −65°"] < near["Rim of the neck cut back"] < near["Today's crown"]
    others = REPORT["others"]
    assert others["cone_mm"] > 8 * REPORT["picture"]["floor"]["0.3"]["beam"] and others["prism_mm"] > 10
    assert ng.glass_index(587.6) == pytest.approx(1.5168, abs=1e-4)  # the catalogue's figure for N-BK7


def test_steeper_reaches_nearer_and_ends_sooner():
    rows = [REPORT["by_tilt"][t] for t in ("10", "11", "12", "13")]
    for a, b in zip(rows, rows[1:]):
        assert max(b["from_m"]) < min(a["from_m"]) and b["to_m"] < a["to_m"]
    takes_over = min(r["first_from_m"] for r in REPORT["reach"].values() if r["to_m"] < 1.1)
    assert rows[3]["to_m"] < takes_over < rows[2]["to_m"]  # so 13 degrees would leave a dark ring and 12 do not


# --- the picture -----------------------------------------------------------------------------------------------------

def test_size_of_a_pixel_by_lighting_its_neighbour():
    at = ng.best(ng.without_fins(GEN1), SECOND, 0.3)
    u, v = ng.pixel(at, 0.3, 0.0)
    here = at.first.trace(u, v) and ng.follow(at, u, v, SECOND)
    down, side = ng.follow(at, u, v + 1.0, SECOND), ng.follow(at, u + 1.0, v, SECOND)
    x0, x1, x2 = (ng.lands(q, d) for _, q, d in (here, down, side))
    want = REPORT["picture"]["floor"]["0.3"]
    assert sorted((1000 * math.dist(x0, x1), 1000 * math.dist(x0, x2))) == pytest.approx(
        sorted((want["along"], want["across"])), rel=0.01)


def test_the_near_floor_is_sharper_brighter_and_squarer_than_today():
    p = REPORT["picture"]
    near, today, wall = p["floor"]["0.3"], p["floor_2m"], p["wall"]["3"]
    assert near["along"] < 0.5 * today["along"] and near["beam"] < 0.7 * wall["beam"] and near["lux"] > 2 * wall["lux"]
    assert p["keystone"]["second mirror, 0.2 to 0.6 m"] < 1.03 < 1.4 < p["keystone"]["today, 1.5 to 3 m"]
    lux = [row["lux"] for row in p["floor"].values()]
    assert lux == sorted(lux, reverse=True)
    assert p["glow"]["dark carpet"] < 0.3 * p["glow"]["wall, matt white"]


def test_what_it_costs_upward():
    """The plate hangs where a picture aimed high has to get out. Fewer pixels pass it, never more."""
    for el in (20.0, 35.0):
        bare, with_it = (ng.ceiling(GEN1, s, el, (0.0, 90.0), (12, 8)) for s in (None, SECOND))
        assert with_it < bare
    assert ng.ceiling(GEN1, SECOND, 0.0, (0.0, 90.0), (12, 8)) == ng.ceiling(GEN1, None, 0.0, (0.0, 90.0), (12, 8))
    limit = {k: v["limit_deg"] for k, v in REPORT["ceiling"].items()}
    assert limit == {"today": 30, "second": 21}
    page = json.loads((ROOT / "docs/figures/open_crown.json").read_text())["aim"]
    assert next(iter(page.values()))["limits_deg"][1] == limit["today"]  # the crown's own study agrees


# --- eyes ----------------------------------------------------------------------------------------------------------

def test_the_light_gets_weaker_on_the_way_to_any_eye():
    eyes = REPORT["eyes"]
    assert all(v < 1.0 for v in eyes["class_2_worst"].values())  # Class 2 by calculation, as everywhere on this staff
    for d in ng.BEAMS:
        beam = replace(ng.FILTERED, beam_diameter=d * 1e-3)
        assert ng.class_1_ratio(0.1, beam) > 1.0  # not Class 1: that is decided at 100 mm
        assert all(ng.class_1_ratio(0.18 * 1.1**k, beam) < 1.0 for k in range(40))
    assert eyes["nearest_eye_m"] > max(eyes["class_1_from_m"].values())
    at = eyes["class_1_at_eye"]
    assert at["0.3"] < at["0.8"] < at["1.2"] < 0.3


def test_nobody_is_nearer_than_the_nearest_eye():
    """Every ray that reaches the floor, followed to where it leaves the fins behind."""
    least = math.inf
    for el in (70.0, 66.0, 60.0, 52.0, 44.0):
        at = ng.setting(GEN1, SECOND, 0.0, el)
        for _, _, fate, q, d in scatter(at, 30, 16):
            if fate == "floor":
                t = 0.0
                while q[2] + t * d[2] > ng.FOOT[0][0][2] and math.hypot(q[0] + t * d[0], q[1] + t * d[1]) < 75.0:
                    t += 0.5
                end = tuple((q[k] + t * d[k]) / 1000 for k in range(3))
                least = min(least, math.dist(at.last.v_origin, end))
    assert least == pytest.approx(REPORT["eyes"]["nearest_eye_m"], abs=0.003)


@pytest.mark.parametrize("head", [(0.45, 0.10, -0.95), (0.60, -0.05, -0.15), (0.40, 0.25, -1.30)])
def test_a_shiny_floor_cannot_send_light_into_a_masked_face(head):
    """The interlock's own mask, given a face and that face's image in the floor: nothing meets the face either way."""
    at = ng.setting(GEN1, SECOND, 0.0, 58.0)
    face = Zone(head, head, 0.15)
    zones = (face, ng.in_floor(face, FLOOR))
    mask = blank_mask(at.second, Rigid(), zones)
    lit = near = 0
    for k, dark in enumerate(mask):
        u, v = (k % 64 + 0.5) * 20.0, (k // 64 + 0.5) * 20.0
        fate, q, d = ng.follow(at, u, v, SECOND)
        if fate != "floor":
            continue
        start = tuple(c / 1000 for c in q)
        spot = (*ng.lands(q, d), FLOOR)
        up = tuple(spot[i] + 3.0 * c for i, c in enumerate((d[0], d[1], -d[2])))
        meets = face.blocks(start, spot) or face.blocks(spot, up)
        near += meets
        lit += not dark
        assert dark or not meets
    assert near > 0 and lit > 0
    assert not all(blank_mask(at.second, Rigid(), ()))


def test_the_mask_darkens_whatever_misses_the_second_mirror():
    at = ng.setting(GEN1, SECOND, 0.0, 52.0)
    mask = blank_mask(at.second, Rigid(), ())
    up = [k for k in range(len(mask))
          if ng.follow(at, (k % 64 + 0.5) * 20.0, (k // 64 + 0.5) * 20.0, SECOND)[0] in ("up", "black")]
    assert len(up) > 500 and all(mask[k] for k in up)


def test_what_misses_goes_well_above_level():
    """Over the heads of people on the same floor: the page says 30 to 60 degrees."""
    for el in ng.POSITIONS:
        up = [math.degrees(math.asin(d[2])) for _, _, fate, _, d in scatter(ng.setting(GEN1, SECOND, 0.0, el))
              if fate == "up"]
        assert all(30.0 < a < 60.0 for a in up)
    assert "30° to 60° above level" in PAGE.read_text()


def test_what_the_sensors_cannot_see():
    """A cat beside the staff is below what the distance sensors see, and in part below what the cameras see."""
    s = REPORT["sensors"]
    assert s["near_rule_m"] == SafetyConfig().near_field == 0.6
    assert s["unseen_floor_m"] < 0.6 and s["distance_sensors_see_m"]["0.3"] > 1.2
    z, r, down = ng.RING
    for far, low in s["cameras_see_m"].items():
        angle = math.degrees(math.atan2(ng.HEIGHT + z - 1000 * low, 1000 * float(far) - r))
        assert angle == pytest.approx(down, abs=0.1)
    assert s["cameras_see_m"]["0.2"] > s["cameras_see_m"]["0.3"] > s["cameras_see_m"]["0.4"]


def test_glare_from_a_wet_floor():
    for far, g in REPORT["eyes"]["glare"].items():
        assert float(far) < g["at_m"] < 1.0 and g["path_m"] > 3.0 and g["class_1"] < 0.05


# --- the page ------------------------------------------------------------------------------------------------------

PAGE = ROOT / "docs/NEAR_GROUND.md"


@pytest.mark.parametrize("make", figures.TABLES, ids=lambda f: f.__name__)
def test_page_has_the_tables(make):
    assert "\n".join(make(REPORT)) in PAGE.read_text(), "paste the output of: python3 -m sim ground --tables"


def test_page_quotes_the_model():
    text = re.sub(r"\[([^]]+)\]\([^)]+\)", r"\1", PAGE.read_text().replace("*", ""))
    r, p, eyes, sensors = REPORT, REPORT["picture"], REPORT["eyes"], REPORT["sensors"]
    reach, near = r["reach"], p["floor"]["0.3"]
    today = max(v["today_m"] for v in reach.values())
    now = max(v["from_m"] for v in reach.values())
    panes, height, today_s = r["others"]["panes"], r["by_height"], "Today's crown"
    for quote in (
        f"begins {min(v['today_m'] for v in reach.values()):.2f} to {today:.2f} m from the staff",
        f"{100 * min(r['fins']['bar_m'].values()):.0f} to {100 * max(r['fins']['bar_beside_m']):.0f} cm wide "
        "from 35 cm out",
        f"wider: about {100 * max(r['fins']['bar_beside_m']):.0f} cm at 35 cm",
        f"starts {100 * min(v['from_m'] for v in reach.values()):.1f} cm from the middle of the staff, or "
        f"{100 * now:.0f} cm in the one direction that the mirror cannot face",
        f"With 5 mm more all round the picture begins at {100 * r['thick_neck_m']['5']:.3g} cm, with 10 mm at "
        f"{100 * r['thick_neck_m']['10']:.3g} cm",
        f"The nearest single ray lands at {r['ways'][today_s]['first_light_m']:.2f} m",
        f"From {100 * r['fins']['whole_from_m']:.0f} cm out, every spot can be lit from some position",
        f"{100 * min(v['first_from_m'] for v in reach.values() if v['to_m'] < 1.1):.1f} cm at best",
        f"from {2 * today:.1f} m across to {200 * now:.0f} cm",
        f"from +{r['ceiling']['today']['limit_deg']}° to +{r['ceiling']['second']['limit_deg']}°",
        f"{r['second']['length']:.0f} × {2 * SECOND.half:.0f} × 2 mm",
        f"a ring of up to {100 * max(v['hole_m'] for v in reach.values()):.0f} cm would stay dark",
        f"{100 * (height['1.7']['today'] - height['1.6']['today']):.0f} cm today and "
        f"{100 * (height['1.7']['second'] - height['1.6']['second']):.0f} cm with the second mirror",
        f"The widest stripe is {100 * max(v['stripe_m'] for v in r['ribs']['second'].values()):.0f} cm, and there is "
        f"one every {100 * r['ribs']['second']['0.2']['every_m']:.0f} cm at 20 cm from the staff",
        f"they take {100 * r['ribs']['second']['0.2']['share']:.0f}% of the light 20 cm from the staff, "
        f"{100 * r['ribs']['second']['0.3']['share']:.0f}% at 30 cm and "
        f"{100 * r['ribs']['second']['0.5']['share']:.0f}% at 50 cm",
        f"lights {r['ring_at_once_deg']['0.3']:.0f}° of a ring 30 cm from the staff, and "
        f"{r['ring_at_once_deg']['0.5']:.0f}° at 50 cm",
        f"{near['lux']:.1f} lux there, against {p['wall']['3']['lux']:.1f} on a wall 3 m off",
        f"{100 * (p['keystone']['second mirror, 0.2 to 0.6 m'] - 1):.1f}% wider",
        f"{100 * (p['keystone']['today, 1.5 to 3 m'] - 1):.0f}% today",
        f"{p['glow']['pale tile']:.1f} cd/m² on pale tiles, {p['glow']['oak']:.1f} on oak and "
        f"{p['glow']['dark carpet']:.2f} on dark carpet",
        f"{100 * eyes['class_2_worst']['0.8']:.0f}% of the Class 2 limit, or {100 * eyes['class_2_worst']['0.6']:.0f}%",
        f"{1000 * max(eyes['class_1_from_m'].values()):.0f} mm of path the light is within the Class 1 limit",
        f"is at {1000 * eyes['nearest_eye_m']:.0f} mm",
        f"{100 * eyes['class_1_at_eye']['0.8']:.0f}% of the Class 1 limit for a child whose eyes are 80 cm",
        f"{100 * eyes['class_1_at_eye']['0.3']:.0f}% for a cat at 30 cm",
        f"meets a standing adult's eyes {100 * eyes['glare']['0.3']['at_m']:.0f} cm from the staff",
        f"about {100 * eyes['glare']['0.3']['class_1']:.0f}% of the Class 1 limit",
        f"30 cm from the staff they see nothing lower than {sensors['distance_sensors_see_m']['0.3']:.2f} m",
        f"do not see the floor within {100 * sensors['unseen_floor_m']:.0f} cm",
        f"nothing lower than {100 * sensors['cameras_see_m']['0.3']:.0f} cm",
        f"blurs a pixel to {r['others']['cone_mm']:.0f} mm",
        f"red and blue land {r['others']['prism_mm']:.0f} mm apart",
        f"{panes['grams']:.0f} g of glass, and the crown grows from 150 to {panes['across_mm']:.0f} mm",
    ):
        assert quote in text, quote


def test_page_and_readme_lead_to_each_other():
    assert "docs/NEAR_GROUND.md" in (ROOT / "README.md").read_text()
    assert "NEAR_GROUND.md" in (ROOT / "docs/OPEN_CROWN.md").read_text()
    assert "figures/near_ground.svg" in PAGE.read_text() and "near_ground_projection.png" in PAGE.read_text()


def test_the_crowns_own_numbers_do_not_change():
    """Nothing here touches today's crown: the second mirror is an option beside it."""
    assert (ng.DOWN, ng.UP) == (-55.0, 55.0) and oc.GEN1 == GEN1
    assert ng.CHAMFERED.lid != GEN1.lid and ng.CHAMFERED.throw == GEN1.throw
