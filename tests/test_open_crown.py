"""A crown that stands still: shadows of the fins, the picture's shape, stiffness and cables."""

import json
import math
import random
import re
import xml.etree.ElementTree as ET
from dataclasses import replace
from pathlib import Path

import pytest

from sim import open_crown as oc
from sim.__main__ import main
from sim.demo import finite, rounded
from sim.staff import Projector, aim
from tests.near import difference

ROOT = Path(__file__).resolve().parent.parent
REPORT = json.loads((ROOT / "docs/figures/open_crown.json").read_text())
GEN1 = oc.GEN1


def test_command_rebuilds_the_committed_figure_and_numbers(tmp_path, capsys):
    """If this fails, run: python3 -m sim crown --out docs/figures"""
    assert main(["crown", "--out", str(tmp_path), "--tables"]) == 0
    assert capsys.readouterr().out.count("|---") > 5
    assert difference(json.loads((tmp_path / "open_crown.json").read_text()), REPORT) is None
    text = (tmp_path / "open_crown.svg").read_text()
    assert ET.fromstring(text).tag.endswith("svg") and "nan" not in text
    assert len(text) == pytest.approx(len((ROOT / "docs/figures/open_crown.svg").read_text()), rel=0.02)


# --- shadows ------------------------------------------------------------------------------------------------

@pytest.mark.parametrize("shape", ["plate", "round", "knife"])
@pytest.mark.parametrize("pan", [20.0, 38.0, 45.0, 57.0, 200.0])
def test_shadow_by_tracing_every_pixel(shape, pan):
    """The plan formula against rays that leave the scanner, meet the glass and run into a fin."""
    crown = replace(GEN1, fin=replace(GEN1.fin, shape=shape))
    optics = crown.staff().at(aim(math.radians(pan), 0.0))
    got = [oc.obstacle(crown, optics, 8.0 * i + 4.0, 8.0 * j + 4.0) for i in range(160) for j in range(90)]
    assert got.count("fins") / len(got) == pytest.approx(oc.in_shadow(crown, math.radians(pan)), abs=0.002)


@pytest.mark.parametrize("pan", [0.0, 30.0, 61.0, 90.0])
def test_eye_level_edges_by_walking_along_the_line(pan):
    optics = GEN1.staff().at(aim(math.radians(pan), 0.0))
    lo, hi = oc.level_edges(GEN1, math.radians(pan))
    for angle, inside in ((lo - 0.002, False), (lo + 0.002, True), (hi - 0.002, True), (hi + 0.002, False)):
        a = math.radians(pan) + angle
        far = tuple(optics.v_origin[k] + 3.0 * x for k, x in enumerate((math.cos(a), math.sin(a), 0.0)))
        u, v, _ = optics.project(far)
        assert (0 <= u <= 1280 and 0 <= v <= 720) is inside


def test_only_a_fin_straight_ahead_is_edge_on():
    """The light starts behind the axis, so a radial fin further round shows some of its side."""
    def widths(fin, throw):
        return [b - a for off in (0, 10, 20, 30) for a, b in [oc.shadow(fin, math.radians(off), throw)]]
    straight, hollow = (widths(fin, GEN1.throw) for fin in (GEN1.cable, GEN1.fin.slim))
    assert straight == sorted(straight) and straight[-1] > 2.0 * straight[0]
    assert hollow == sorted(hollow) and hollow[-1] < 1.5 * hollow[0]
    centred = widths(GEN1.cable, 0.0)
    assert max(centred) == pytest.approx(min(centred))  # if it started on the axis, none would


def test_most_of_a_wide_shadow_was_never_the_metal():
    """Issue #84: 2 mm of steel, and a bar 17 cm wide on a wall 3 m away."""
    old, new = REPORT["bar"]["straight"]["40"], REPORT["bar"]["hollow"]["40"]
    assert old["metal"] < 0.3 * old["whole"] and old["whole"] - old["covered"] > 2.0 * old["metal"]
    assert old["cm"] > 17.0 and new["cm"] < 0.5 * old["cm"]
    assert REPORT["bar"]["hollow"]["0"]["cm"] < 0.75 * REPORT["bar"]["straight"]["0"]["cm"]
    # Followed by single rays: how much of a level line on the wall is dark, 40 degrees beside the fin.
    for crown, want in ((GEN1, new), (oc.STRAIGHT, old)):
        q = (-crown.throw, 0.0)
        rays = [math.radians(0.01 * k) for k in range(4000)]
        azimuth = math.radians(40.0)
        dark = sum(oc._stops(crown.fin, azimuth, q, (math.cos(a), math.sin(a)), 0.0, 0.0) for a in rays)
        assert 0.01 * dark == pytest.approx(want["whole"], abs=0.02)


def test_a_hollow_fin_is_deepest_at_its_ends():
    fin = GEN1.fin
    assert fin.ends == (GEN1.held, GEN1.top[-1][1]) and GEN1.cable.ends == fin.ends
    assert [fin.depth(z) for z in (*fin.ends, 0.0)] == [15.0, 15.0, 6.0]
    assert fin.at(0.0).deep == 6.0 and fin.at(40.0).deep == pytest.approx(7.70, abs=0.01)
    assert GEN1.cable.at(0.0) is GEN1.cable and GEN1.cable_fin == 2 and GEN1.azimuths[2] == math.radians(GEN1.stop)


def test_four_fins_suit_four_walls():
    count = REPORT["count"]
    assert [count[n]["clear_walls"] for n in "3456"] == [3, 4, 0, 0]
    assert count["3"]["lost"] < count["4"]["lost"] < 0.03
    assert count["4"]["elsewhere"] < 0.6 * REPORT["waist"]["straight"]["elsewhere"]
    askew = replace(GEN1, first=0.0)
    assert oc.round_trip(askew, 5.0)["clear_walls"] == 0  # the same fins, an eighth of a turn round
    for wall in (0, 90, 180, 270):
        for el in (-20, -10, 0, 10, 20):
            assert oc.light(GEN1, math.radians(wall), math.radians(el))["fins"] == 0.0


def test_no_spot_in_the_room_is_always_dark():
    for off in range(0, 91, 3):
        room = math.radians(off)
        best = oc.look_round(GEN1, room)
        assert best["clean"] > 13.0
        optics = GEN1.staff().at(aim(room + math.radians(best["pan"]), 0.0))
        for beside in (-2.5, 0.0, 2.5):
            a = room + math.radians(beside)
            u, v, _ = optics.project((3.0 * math.cos(a), 3.0 * math.sin(a), 0.0))
            assert 0 <= u <= 1280 and 0 <= v <= 720 and oc.obstacle(GEN1, optics, u, v) is None


def test_straight_at_a_fin_is_dark():
    a = GEN1.azimuths[0]
    optics = GEN1.staff().at(aim(a, 0.0))
    u, v, _ = optics.project((3.0 * math.cos(a), 3.0 * math.sin(a), 0.0))
    assert oc.obstacle(GEN1, optics, u, v) == "fins"


# --- the picture --------------------------------------------------------------------------------------------------

@pytest.mark.parametrize("pan", [0.0, 25.0, 90.0, 140.0])
def test_a_fixed_projector_rolls_the_picture_by_the_turn(pan):
    def roll(turning):
        optics = replace(GEN1, turning=turning).staff().at(aim(math.radians(pan), 0.0))
        right = optics.v_axes[0]
        level = right[1] * math.cos(math.radians(pan)) - right[0] * math.sin(math.radians(pan))
        return abs(math.degrees(math.atan2(right[2], level))) % 180.0
    assert min(roll(False), 180.0 - roll(False)) == pytest.approx(min(pan, 180.0 - pan), abs=1e-6)
    assert min(roll(True), 180.0 - roll(True)) == pytest.approx(0.0, abs=1e-6)


def test_a_quarter_turn_of_the_staff_swaps_the_wide_walls():
    assert REPORT["upright_deg"]["0"] == 39.0 and REPORT["upright_deg"]["90"] == 23.0
    assert min(REPORT["upright_deg"].values()) == pytest.approx(20.05)
    quarter = replace(GEN1, first=GEN1.first + 90.0)
    assert sorted(a % math.tau for a in quarter.azimuths) == pytest.approx(sorted(GEN1.azimuths))


def test_what_is_lost_adds_up():
    rng = random.Random(3)
    for _ in range(12):
        got = oc.light(GEN1, rng.uniform(0, math.tau), math.radians(rng.uniform(-55, 55)), (12, 7))
        assert sum(got.values()) == pytest.approx(1.0)


def test_three_mirrors_cannot_straighten_the_picture():
    room, widens = oc.k_mirror_fits()
    assert room == pytest.approx(0.60, abs=0.01) and widens == pytest.approx(0.82, abs=0.01) and widens > room
    narrow = Projector(fov_h=math.radians(20.0), fov_v=math.radians(11.0))
    assert oc.k_mirror_fits(narrow)[1] < room  # it is the wide picture that rules them out


def test_glass_clears_the_fins_and_the_lid():
    s = oc.swept(GEN1)
    assert s["radius"] < GEN1.fin.inner - 2.0
    assert s["low"] > GEN1.lid[0][1] + 10.0 and s["high"] < GEN1.top[0][1] - 5.0


# --- stiffness ------------------------------------------------------------------------------------------------------

def test_moments_of_a_plain_bar():
    b, h = 7.0, 3.0
    weak, strong = oc.moments([(1.0, 2.0), (1.0 + b, 2.0), (1.0 + b, 2.0 + h), (1.0, 2.0 + h)])
    assert (weak, strong) == pytest.approx((b * h**3 / 12, h * b**3 / 12))


@pytest.mark.parametrize("shape", ["round", "knife"])
def test_section_by_counting_little_squares(shape):
    fin = replace(GEN1.fin, shape=shape)
    n, h = 0.02, 0.5 * fin.thick
    area = weak = strong = 0.0
    middle = 0.5 * (fin.inner + fin.outer)
    for i in range(round(fin.deep / n)):
        x = fin.inner + (i + 0.5) * n
        edge = min(x - fin.inner, fin.outer - x)
        if shape == "knife":
            y = h * edge / (0.5 * fin.deep)
        else:
            y = h if edge >= h else math.sqrt(h * h - (h - edge) ** 2)
        area += 2 * y * n
        weak += 2 * y**3 / 3 * n
        strong += 2 * y * n * (x - middle) ** 2
    assert fin.section() == pytest.approx((area, weak, strong), rel=0.01)


def test_a_post_by_adding_up_its_bends():
    """The guided-post formula against integrating the curvature of one fin twice."""
    frame, fin = oc.Frame(oc.STRAIGHT), GEN1.cable
    h, steps = GEN1.fin_length, 4000
    stiff = fin.metal.stretch * sum(0.5 * i for i in fin.section()[1:]) * GEN1.fins
    force, slope, moved = 100.0, 0.0, 0.0
    for k in range(steps):
        z = h * (k + 0.5) / steps
        slope += force * (0.5 * h - z) / stiff * h / steps
        moved += slope * h / steps
    assert slope == pytest.approx(0.0, abs=1e-6)  # the deck stays level
    assert moved == pytest.approx(frame.push(force)[0], rel=1e-3)


def _solve(a: list[list[float]], b: list[float]) -> list[float]:
    """Gauss, with the largest pivot."""
    n, rows = len(b), [[*r, x] for r, x in zip(a, b, strict=True)]
    for k in range(n):
        p = max(range(k, n), key=lambda i: abs(rows[i][k]))
        rows[k], rows[p] = rows[p], rows[k]
        for i in range(k + 1, min(n, k + 5)):  # nothing is farther than four places from the diagonal
            f = rows[i][k] / rows[k][k]
            if f:
                rows[i] = [x - f * y for x, y in zip(rows[i], rows[k])]
    x = [0.0] * n
    for k in reversed(range(n)):
        x[k] = (rows[k][n] - sum(rows[k][j] * x[j] for j in range(k + 1, n))) / rows[k][k]
    return x


@pytest.mark.parametrize("fin", [GEN1.fin, GEN1.cable], ids=["hollow", "straight"])
@pytest.mark.parametrize("way", [0, 1], ids=["weak", "strong"])
def test_a_fin_as_a_chain_of_little_beams(fin, way):
    """What one fin gives when its top is moved, or its middle pushed, by another method: forty short beams in a row."""
    n, (low, high) = 40, fin.ends
    h = (high - low) / n
    k = [[0.0] * (2 * n + 2) for _ in range(2 * n + 2)]  # for each joint: how far it moved, how far it turned
    stiff = []
    for i in range(n):
        ei = fin.metal.stretch * fin.at(low + (i + 0.5) * h).section()[1 + way]
        stiff.append(ei)
        one = [[12, 6 * h, -12, 6 * h], [6 * h, 4 * h * h, -6 * h, 2 * h * h],
               [-12, -6 * h, 12, -6 * h], [6 * h, 2 * h * h, -6 * h, 4 * h * h]]
        for a in range(4):
            for b in range(4):
                k[2 * i + a][2 * i + b] += ei / h**3 * one[a][b]
    free = range(2, 2 * n)
    inside = [[k[a][b] for b in free] for a in free]
    moved = _solve(inside, [-k[a][2 * n] for a in free])  # the top goes 1 mm to the side
    force = k[2 * n][2 * n] + sum(k[2 * n][b] * x for b, x in zip(free, moved))
    assert force == pytest.approx(oc.post(fin).guided(way)[0], rel=0.01)
    if way == 0:
        push = [0.0] * len(free)
        push[2 * (n // 2) - 2] = 10.0
        gives = _solve(inside, push)
        assert gives[2 * (n // 2) - 2] == pytest.approx(oc.Frame().pinch(10.0, fin)[0], rel=0.01)
        # The bending in each short beam, from how its two ends turned.
        turn = [0.0, 0.0, *gives, 0.0, 0.0]
        bends = [abs(turn[2 * i + 3] - turn[2 * i + 1]) / h * 0.5 * fin.thick * fin.metal.stretch for i in range(n)]
        assert max(bends) / fin.metal.yields == pytest.approx(oc.Frame().pinch(10.0, fin)[1], rel=0.04)


def test_deck_holds_still_and_does_not_survive_a_fall():
    frame, old = REPORT["frame"], REPORT["waist"]["straight"]
    assert frame["twist_hz"] < frame["sway_hz"]  # radial fins are weakest in twist
    assert frame["twist_hz"] > 5 * 7.6  # well above the note of the staff itself: docs/LEGLESS_STAFF.md
    assert frame["twist_hz"] > 0.85 * old["twist_hz"]  # a hollow middle costs little: a post bends at its ends
    assert frame["push_100N"][1] < 1.0 and frame["pinch_20N"][1] < 0.5
    assert frame["grab_n"] == pytest.approx(20.0 / frame["pinch_20N"][1], rel=1e-3)
    assert frame["fall"] > 100


def test_the_fins_never_carried_heat():
    """About a tenth of a watt for ten degrees, hollow or not: steel conducts poorly, and there is little of it."""
    frame = REPORT["frame"]
    assert frame["heat_w_per_k"] < frame["heat_straight_w_per_k"] < 0.013
    plain = 4 * GEN1.cable.section()[0] * oc.STEEL.conducts / GEN1.fin_length
    assert frame["heat_straight_w_per_k"] == pytest.approx(plain, rel=1e-3)


def test_the_sheet_that_shops_sell_will_do():
    """SendCutSend's nearest to 2.0 mm is .074 in."""
    sold, drawn = (REPORT["sheet"][f"{t} mm stainless steel 304"] for t in ("1.88", "2"))
    assert sold["twist_hz"] > 4.5 * 7.6 and sold["lost"] < drawn["lost"]
    assert (f"loses {100 * sold['elsewhere']:.1f}%, twists at {sold['twist_hz']:.0f} Hz and bends for good at about "
            f"{sold['grab_n']:.0f} N") in (ROOT / "docs/OPEN_CROWN.md").read_text()


def test_a_knife_edge_would_not_be_better():
    """A knife must be thicker to be as stiff, and head-on that is what counts."""
    for name, other in REPORT["as_stiff"].items():
        assert other["twist_hz"] == pytest.approx(REPORT["frame"]["twist_hz"], rel=1e-3), name
        assert other["elsewhere"] > REPORT["waist"]["6"]["elsewhere"] and other["thick_mm"] > GEN1.fin.thick, name


# --- cables -----------------------------------------------------------------------------------------------------------

def test_flat_cables_fit_on_the_fins():
    assert oc.ribbons_fit() and GEN1.cable.flat == 13.0
    assert {r.name: r.wide for r in oc.RIBBONS} == {"ribbon W": 10.5, "camera cable, if wanted": 11.5}
    assert not oc.ribbons_fit(replace(GEN1, cable=replace(GEN1.cable, inner=63.0)))


def test_the_ways_of_the_ribbon_carry_what_they_must():
    """Both motors at once may take all that their four ways carry, for a moment. On average they take a tenth."""
    motors, deck = (oc.way_share(name) for name in ("motors", "deck camera and sensor"))
    assert motors[0] < 0.1 and motors[1] <= 1.0
    assert deck[0] < 0.6 and deck[1] <= 1.0


def test_grooves_would_cost_more_than_half_the_stiffness():
    fin = replace(GEN1.fin, thick=3.0)
    whole = fin.section()[1]
    wide, deep = max(r.wide for r in oc.RIBBONS), 0.5
    grooves = 2 * (wide * deep**3 / 12 + wide * deep * (0.5 * fin.thick - 0.5 * deep) ** 2)
    assert whole - grooves < 0.5 * whole


# --- the page ------------------------------------------------------------------------------------------------

def test_page_quotes_the_model():
    text = re.sub(r"\[([^]]+)\]\([^)]+\)", r"\1", (ROOT / "docs/OPEN_CROWN.md").read_text().replace("*", ""))
    r, frame, up = REPORT, REPORT["frame"], REPORT["upright_deg"]
    bars = [r["bar"][kind][off]["cm"] for kind in ("hollow", "straight") for off in ("0", "40")]
    now, was = r["bar"]["hollow"]["40"], r["bar"]["straight"]["40"]
    metres = {pan: 6.0 * math.tan(math.radians(0.5 * up[pan])) for pan in ("0", "90")}
    three = oc.free_each_side(replace(GEN1, fins=3, first=60.0), 0.0)
    free, four, k = r["free_each_side_deg"], r["count"]["4"], r["k_mirror"]
    knife, wide, sigma = r["as_stiff"]["knife, hollow"], r["wider_crown"], r["deck_cameras"]["depth_sigma_mm"]
    old = r["waist"]["straight"]
    for quote in (
        f"take {100 * four['elsewhere']:.1f}% of it, and {100 * four['lost']:.1f}% counting the cable's corner",
        f"a dark bar {bars[0]:.0f} to {bars[1]:.0f} cm wide on a wall 3 m off. As first drawn it was "
        f"{bars[2]:.0f} to {bars[3]:.0f} cm",
        f"| 2 mm of steel | {was['metal']:.1f}° | {now['metal']:.1f}° |",
        f"| What covers it | {was['covered'] - was['metal']:.1f}° | {now['covered'] - now['metal']:.1f}° |",
        f"| Its depth, seen a little from the side | {was['whole'] - was['covered']:.1f}° | "
        f"{now['whole'] - now['covered']:.1f}° |",
        f"| The bar | {was['whole']:.1f}°, {was['cm']:.0f} cm | {now['whole']:.1f}°, {now['cm']:.0f} cm |",
        f"The beam itself is {r['edge']['beam_mm']:g} mm wide there, so the bar's edges fade over "
        f"{r['edge']['blur_deg']:.2f}°, {300 * math.radians(r['edge']['blur_deg']):.0f} cm on that wall",
        f"The deck twists at {frame['twist_hz']:.0f} Hz instead of {old['twist_hz']:.0f}",
        f"For each degree of difference they take {1e3 * frame['heat_w_per_k']:.0f} mW down, and "
        f"{1e3 * frame['heat_straight_w_per_k']:.0f} as first drawn",
        f"picture is {up['0']:.0f}°, as with the closed head. On the side walls it is {up['90']:.0f}°: "
        f"{metres['90']:.1f} m wide at 3 m and not {metres['0']:.1f} m",
        f"With {1e3 * frame['sensors_kg']:.0f} g of sensors on it, its slowest shake",  # tests/test_crown_grip.py
        f"{free['0']:g}° each way in front and behind, {free['90']:.0f}° on the side walls",
        f"{2 * GEN1.cable.cover + GEN1.cable.thick:g} mm over all",
        f"it has to be {knife['thick_mm']:.1f} mm thick in the middle, and loses {100 * knife['elsewhere']:.1f}% where "
        f"ours loses {100 * four['elsewhere']:.1f}%",
        f"At 160 mm across the loss is {100 * wide['160']:.1f}%, at 180 mm {100 * wide['180']:.1f}%",
        f"at about {frame['grab_n']:.0f} N on its middle. A straight one took {old['grab_n']:.0f} N",
        f"widens by {k['may_widen']:.2f} mm for each mm of path. This one widens by {k['widens']:.2f}",
        f"{GEN1.mirror_long:.0f} × {GEN1.mirror_wide:.0f} × 3 mm, corners cut by {GEN1.corner:.0f} mm",
        f"at most {r['ribbons']['wide_mm']} mm on a flat face of {r['ribbons']['flat_mm']:.0f} mm",
        f"Both motors starting at once draw {oc.SUPPLY['motors'][3]:g} A, all that their four ways may carry",
        f"Camera and sensor together may take {oc.SUPPLY['deck camera and sensor'][3]:g} A",
        f"depth error at 3 m from {sigma['collar']['3']:.0f} mm to {sigma['deck']['3']:.0f} mm",
        f"light has travelled {GEN1.throw + GEN1.fin.outer:.0f} mm from the scanner",
        "| " + " | ".join(f"{up[p]:.0f}°" for p in ("0", "15", "30", "45", "60", "90")) + " |",
    ):
        assert quote in text, quote
    assert 18.0 <= three < 20.0 and frame["fall"] == pytest.approx(540, rel=0.02)
    assert r["ribbons"]["way_share"] == {k: pytest.approx(oc.way_share(k), abs=0.001) for k in oc.SUPPLY}
    for wall in ("0", "90"):
        assert all(r["fins_at_walls"][wall][el] == 0 for el in ("-20", "-10", "0", "10", "20"))


def test_committed_report_is_the_model():
    frame = json.loads(json.dumps(rounded(finite({"x": oc.Frame().hertz()}))))["x"]
    assert frame == pytest.approx([REPORT["frame"]["sway_hz"], REPORT["frame"]["twist_hz"]])
