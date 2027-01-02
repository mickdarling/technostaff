"""The tripod of G1 v1.3-H as a mechanism (#92): a foot opens it, the catch holds it, and the springs fold it."""

import json
import math
import re
import xml.etree.ElementTree as ET
from dataclasses import replace
from pathlib import Path

import pytest

from cad import three_fin
from cad import tripod as parts
from sim import foot_watch, legs
from sim.tripod import BODY, CHOSEN, VERSION, G, body, least_reach, stands

ROOT = Path(__file__).resolve().parents[1]
PAGE = (ROOT / "docs/FREESTANDING_LEGS.md").read_text(encoding="utf-8").replace("**", "")
REPORT = json.loads(parts.RESULTS.read_text(encoding="utf-8"))
OPEN = CHOSEN.open_angle
WEIGHT = body().mass * G
ON_THE_WAY = [OPEN * k / 200 for k in range(201)]


# --- it is the same thing as the drawn parts ------------------------------------------------------------------------

def test_it_has_the_dimensions_of_the_cad():
    d = parts.D
    assert [1000 * v for v in (CHOSEN.hinge_r, CHOSEN.hinge_z)] == pytest.approx(d["tp_hinge"])
    for mine, theirs in (("reach", "tp_reach"), ("offset", "tp_off"), ("arm", "tp_arm"), ("strut", "tp_strut"),
                         ("ball", "tp_ball"), ("sleeve_r", "tp_sleeve_r"), ("lift", "tp_lift"), ("lip", "tp_lip"),
                         ("pin", "tp_pin"), ("toe", "tp_toe"), ("length", "tp_len")):
        assert 1000 * getattr(CHOSEN, mine) == pytest.approx(d[theirs]), mine
    for mine, theirs in (("post", "tp_post"), ("guide", "tp_guide"), ("latch", "tp_catch_pin"), ("pawl", "tp_pawl"),
                         ("tube", "tp_tube")):
        assert [1000 * v for v in getattr(CHOSEN, mine)] == pytest.approx(d[theirs]), mine
    assert OPEN == pytest.approx(d["tp_open"])
    s = CHOSEN.spring
    assert [1000 * v for v in (s.wire, s.coil, s.free, s.taut)] == pytest.approx(d["tp_spring"])
    assert 1000 * CHOSEN.guide_r == pytest.approx((d["tp_post_d"] + d["tp_cord_d"]) / 2)
    assert 2 * CHOSEN.lip < 2 * d["tp_over"] / 1000, "the sleeve can go past the catch's lip before it meets the collar"


def test_it_has_the_weights_of_the_drawn_parts():
    w = parts.weights()
    assert {k: pytest.approx(v, rel=2e-3) for k, v in w.items()} == REPORT["weights"]
    assert 1000 * CHOSEN.leg_kg == pytest.approx(w["leg_g"], abs=0.1)
    assert 1000 * CHOSEN.leg_at == pytest.approx(w["leg_at_mm"], abs=0.1)
    assert 1000 * CHOSEN.sleeve_kg == pytest.approx(w["sleeve_g"], abs=0.1)
    assert 1000 * CHOSEN.all_kg == pytest.approx(w["total_g"], abs=1.0)
    assert [1000 * v for v in CHOSEN.centre] == pytest.approx([w["centre_folded_mm"], w["centre_open_mm"]], abs=1.0)


def test_it_carries_the_staff_v13_h():
    assert VERSION == f"{three_fin.VERSION}-H"
    assert BODY == pytest.approx(three_fin.body("C"), rel=2e-4)
    heavy = three_fin.loads()["H"]
    assert body().mass == pytest.approx(heavy["kg"], abs=0.005)
    assert body().cg == pytest.approx(heavy["balance_open_m"], abs=0.002)
    assert body(opened=False).cg == pytest.approx(heavy["balance_m"], abs=0.002)


# --- it stands --------------------------------------------------------------------------------------------------------

def test_it_passes_the_tests_of_the_leg_study_with_its_own_weight():
    sloping = stands(slope=legs.SLOPE)
    assert sloping["tip_deg"] >= legs.LEAN_CUT
    assert sloping["push_N"] >= legs.STEADY_N and sloping["knock_Ns"] >= legs.BUMP_NS
    assert stands()["tip_deg"] == pytest.approx(sloping["tip_deg"] + legs.SLOPE)
    assert CHOSEN.feet == 3
    assert CHOSEN.reach - 0.03 < least_reach() < CHOSEN.reach  # no further out than it has to be, and 25 mm to spare


def test_weightless_legs_would_leave_no_margin():
    """The legs' own weight, low down, is part of why it stands."""
    assert stands(replace(CHOSEN, all_kg=1e-6), legs.SLOPE)["tip_deg"] < stands(slope=legs.SLOPE)["tip_deg"] - 1.5


# --- a foot opens it --------------------------------------------------------------------------------------------------

def test_the_first_study_had_a_dead_point_and_this_has_none():
    """There hinge, strut and sleeve lay in one line when folded, and no push on the sleeve could begin."""
    in_line = replace(CHOSEN, offset=0.0, sleeve_r=CHOSEN.hinge_r)
    assert in_line.travel(0.0) == pytest.approx(0.0, abs=1e-12) and in_line.pedal(0.0) == math.inf
    assert legs.Umbrella.for_reach(0.5).sleeve_at(0.0) - legs.Umbrella.for_reach(0.5).sleeve_at(0.01) < 1e-7
    assert all(CHOSEN.travel(a) > 0.010 for a in ON_THE_WAY)


def test_travel_is_the_slope_of_the_sleeves_height():
    for a in (0.5, 20.0, 60.0, 100.0):
        slope = (CHOSEN.sleeve_at(a - 0.01) - CHOSEN.sleeve_at(a + 0.01)) / math.radians(0.02)
        assert CHOSEN.travel(a) == pytest.approx(slope, rel=1e-5)


def test_the_cord_pulls_as_hard_as_it_gets_longer():
    """Its lever about the hinge, by virtual work."""
    for a in (0.5, 30.0, 70.0, 105.0):
        longer = (CHOSEN.cord(a + 0.01)[0] - CHOSEN.cord(a - 0.01)[0]) / math.radians(0.02)
        assert CHOSEN.cord(a)[1] == pytest.approx(longer, rel=1e-4)
        assert CHOSEN.cord(a)[1] > CHOSEN.guide_r / 2 + 0.0015  # clear of the hinge pin


def test_a_foot_can_push_it():
    push = [CHOSEN.pedal(a) for a in ON_THE_WAY]
    assert max(push) == push[0] < 100.0  # the first bit is the hardest, and it is 7 kg
    assert min(push) > 5.0  # and it never runs away from the foot
    assert CHOSEN.sleeve_at(0.0) < 0.40


def test_the_springs_fold_it_all_the_way_with_friction():
    assert min(CHOSEN.returns(a) for a in ON_THE_WAY) > 3.0
    slack = replace(CHOSEN, spring=replace(CHOSEN.spring, taut=0.045))
    assert min(slack.returns(a) for a in ON_THE_WAY) < 0.0  # 2 cm less stretch, and the legs stop on the way


def test_the_spring_stays_within_its_makers_limits():
    s = CHOSEN.spring
    o = math.degrees(math.radians(OPEN) + 0.0015 / CHOSEN.travel(OPEN))  # pushed 1.5 mm past the catch
    more = CHOSEN.cord(o)[0] - CHOSEN.cord(0.0)[0]
    assert s.rate == pytest.approx(4.3 * 4.44822 / 0.0254, rel=2e-3)
    assert s.pull(more) < s.most_N and s.taut + more < 3.3 * 0.0254
    assert s.stress(s.most_N) < 0.45 * s.strength
    assert s.coil + s.wire < CHOSEN.tube[0] - 2 * CHOSEN.tube[1] - 0.0015


def test_folded_legs_stay_on_the_shaft():
    assert 0.7 < CHOSEN.holds() < 2.0


# --- and it stays open -----------------------------------------------------------------------------------------------

def test_the_catch_holds_what_the_weight_does_to_it():
    """Turn the legs a hair: the staff's weight does the work that the catch takes."""
    da = 1e-5
    rise = CHOSEN.at(OPEN, CHOSEN.length)[1] - CHOSEN.at(OPEN + math.degrees(da), CHOSEN.length)[1]
    down = CHOSEN.sleeve_at(OPEN) - CHOSEN.sleeve_at(OPEN + math.degrees(da))
    assert CHOSEN.foot_gain() == pytest.approx(rise / down, rel=1e-3)
    assert CHOSEN.catch_force(WEIGHT) - CHOSEN.pedal(OPEN) == pytest.approx(WEIGHT * rise / down, rel=1e-3)


def test_a_toe_cannot_let_go_while_the_staff_stands_on_it():
    """The load has to be lifted first, by a hand. Then a light step is enough."""
    assert CHOSEN.lets_go(WEIGHT) > 500.0
    assert CHOSEN.lets_go(0.0) < 30.0
    assert CHOSEN.latch[0] > CHOSEN.pawl[0], "the load pulls the hooks shut"


def test_everything_is_strong_enough_with_the_whole_staff_on_one_foot():
    assert CHOSEN.leg_stress(WEIGHT) * 2.5 < legs.YIELD_AL
    width, thick = parts.D["tp_strut_w"] / 1000, parts.D["tp_strut_t"] / 1000
    buckles = math.pi**2 * legs.E_AL * width * thick**3 / 12 / CHOSEN.strut**2
    assert CHOSEN.strut_force(WEIGHT) / 2 * 3 < buckles  # one of a pair
    # A hook is pulled straight, and bent because its back stands beside the pin. Either one alone is enough.
    section, lever = (6.0, 3.0), parts.D["tp_catch_pin"][0] - parts.D["tp_pawl"][0]
    beside = 6.0  # mm, from the pin to the middle of the back
    alone = CHOSEN.catch_force(WEIGHT) * (1 / (section[0] * section[1]) + beside * 6 / (section[1] * section[0]**2))
    assert lever == 1.0 and alone < 230.0  # MPa: half-hard 304 yields at 500 and more, annealed at 215


def test_nobody_else_is_in_the_way():
    assert REPORT["low_mm"] >= 1000 * legs.SOCKET > 110.0  # the dock takes 110 mm of the shaft
    assert CHOSEN.folded_top + 0.02 < foot_watch.WATCH - foot_watch.LIFT
    assert 1000 * CHOSEN.folded_top == pytest.approx(REPORT["folded_top_mm"], abs=0.1)
    assert three_fin.D["sp_z"][0] - 1000 * CHOSEN.folded_top > 25.0  # the cooling collar


# --- the page and the sheet -------------------------------------------------------------------------------------------

def test_the_page_quotes_the_numbers():
    sloping, c = stands(slope=legs.SLOPE), CHOSEN
    speed, energy = c.snap()
    for quote in (
        f"{1000 * c.all_kg:.0f} g", f"{body().mass:.2f} kg", f"{sloping['tip_deg']:.1f}°", f"{sloping['push_N']:.1f} N",
        f"from {100 * c.sleeve_at(0.0):.0f} to {100 * c.sleeve_at(OPEN):.0f} cm", f"{100 * c.folded_top:.0f} cm",
        f"starts at {c.pedal(0.0):.0f} N", f"falls to {min(c.pedal(a) for a in ON_THE_WAY):.0f} N",
        f"{c.catch_force(WEIGHT):.0f} N", f"{c.lets_go(WEIGHT):.0f} N", f"{c.lets_go(0.0):.0f} N",
        f"{c.foot_gain():.0f} mm for each", f"{c.leg_stress(WEIGHT) / 1e6:.0f} MPa",
        f"{c.strut_force(WEIGHT) / 2:.0f} N",
        f"{speed:.0f} m/s", f"{energy:.1f} J", f"{REPORT['pairs']:,} pairs", f"{OPEN:.0f}°",
        f"{c.holds():.2f} times", f"{1000 * body(opened=False).cg:.0f} mm", f"{1000 * body().cg:.0f} mm", "dead point",
        "figures/g1-v1.3-H_tripod.svg", f"{2 * REPORT['legs_out_mm'] / 10:.0f} cm across"):
        assert quote in PAGE, quote
    assert REPORT["collisions"] == 0


def test_the_sheet_says_what_it_is():
    from cad.tripod_drawing import OUT

    assert OUT.name == "g1-v1.3-H_tripod.svg"
    words = " ".join(ET.parse(OUT).getroot().itertext())
    assert VERSION in words and "DESIGN STUDY" in words and "Nothing built, ordered or tried" in words
    for number in (f"{1000 * CHOSEN.all_kg:.0f} g", f"{body().mass:.2f} kg", f"{CHOSEN.catch_force(WEIGHT):.0f} N"):
        assert number in words, number


def test_the_parts_list_has_it_as_a_study():
    every = (ROOT / "procurement/master_bom.csv").read_text(encoding="utf-8").splitlines()
    lines = [x for x in every if x.startswith("tripod_")]
    assert len(lines) >= 10
    for line in lines:
        assert ",option,2," in line and "G1 v1.3-H study. Do not order" in line, line
    made = {m for x in lines for m in re.findall(r"cad/tripod/(\w+)\.stl", x)}
    assert made | {"tripod_leg"} == set(parts.BY_NAME)
