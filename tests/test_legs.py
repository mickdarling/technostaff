"""Legs that a foot pushes out (#92): how far the feet must reach, and whether a foot can open them."""

import json
import math
import xml.etree.ElementTree as ET
from pathlib import Path

import pytest

from sim import balance
from sim import legs as lg
from sim.__main__ import main
from sim.legs_figures import stances
from tests.near import difference

ROOT = Path(__file__).resolve().parents[1]
REPORT = json.loads((ROOT / "docs/figures/legs.json").read_text())
PAGE = (ROOT / "docs/FREESTANDING_LEGS.md").read_text()


def test_command_rebuilds_the_committed_figure_and_numbers(tmp_path, capsys):
    """If this fails, run: python3 -m sim legs --out docs/figures, then the page's numbers"""
    assert main(["legs", "--out", str(tmp_path), "--tables"]) == 0
    assert capsys.readouterr().out.count("\n|---") == 1
    assert difference(json.loads((tmp_path / "legs.json").read_text()), REPORT) is None
    assert ET.fromstring((tmp_path / "legs.svg").read_text()).tag.endswith("svg")


# --- standing ------------------------------------------------------------------------------------------------------

@pytest.mark.parametrize("feet, share", [(3, 0.5), (4, math.sqrt(0.5)), (5, math.cos(math.pi / 5))])
def test_it_tips_over_the_line_between_two_feet(feet, share):
    assert lg.Stance(feet, 0.4).edge == pytest.approx(0.4 * share)


def test_on_level_ground_the_numbers_are_the_plain_ones():
    st = lg.Stance(4, 0.4)
    body = lg.with_legs(st)
    s = lg.steadiness(st, body)
    assert s["tip_deg"] == pytest.approx(math.degrees(math.atan2(st.edge, body.cg)))
    assert s["push_N"] == pytest.approx(body.mass * balance.G * st.edge / balance.PUSH_AT)
    assert lg.steadiness(st, body, 3.0)["push_N"] < s["push_N"]  # a sloping floor takes some of it


def test_a_knock_tips_it_when_its_energy_lifts_the_weight_over_the_edge():
    """Let the staff fall after the knock that just tips it: it gets over the edge, and one a little weaker does not."""
    st = lg.Stance(4, 0.335)
    body = lg.with_legs(st)
    knock = lg.steadiness(st, body)["knock_Ns"]
    m, cg, e = body.mass, body.cg, st.edge
    about = body.inertia_cg + m * (cg * cg + e * e)
    start = math.atan2(e, cg)  # the weight's angle beyond the edge, backward, at rest

    def over(impulse: float) -> bool:
        w, a, dt = impulse * balance.PUSH_AT / about, start, 1e-4
        for _ in range(200000):
            w -= m * balance.G * math.hypot(cg, e) * math.sin(a) / about * dt
            a -= w * dt
            if a <= 0.0:
                return True
            if w <= 0.0:
                return False
        return False

    assert over(1.02 * knock) and not over(0.98 * knock)


def test_more_legs_need_less_reach_and_the_chosen_reach_is_the_least():
    need = REPORT["need_m"]
    for test in ("tip", "push", "knock"):
        assert need["3"][test] > need["4"][test] > need["5"][test]
    for n in ("3", "4", "5"):
        reach = REPORT["stances"][n]["reach_m"]
        assert all(lg.passes(lg.Stance(int(n), reach))[t] for t in ("tip", "push", "knock"))
        assert not all(lg.passes(lg.Stance(int(n), reach - 0.006))[t] for t in ("tip", "push", "knock"))


def test_even_so_the_dock_is_steadier():
    four = REPORT["stances"]["4"]["sloped"]
    assert four["push_N"] < REPORT["dock"]["push_N"] / 1.8
    assert REPORT["dock"]["push_N"] == pytest.approx(balance.docked()["push_to_tip_N"], rel=1e-3)


# --- the umbrella --------------------------------------------------------------------------------------------------

@pytest.mark.parametrize("reach", [0.30, 0.335, 0.475])
def test_open_legs_land_on_the_floor_where_asked(reach):
    u = lg.Umbrella.for_reach(reach)
    a = math.radians(u.open_angle)
    assert u.reach == pytest.approx(reach, abs=1e-6)
    assert u.hinge + u.length * math.cos(a) == pytest.approx(-u.lift)  # the foot, with the tip lifted


def test_pushing_the_sleeve_down_opens_them_all_the_way():
    u = lg.Umbrella.for_reach(0.335)
    heights = [u.sleeve_at(u.open_angle * k / 20) for k in range(21)]
    assert all(b < a for a, b in zip(heights, heights[1:]))  # every bit further down opens them further
    assert heights[-1] > u.hinge + 0.02  # it stops above the hinges
    folded, opened = u.travel
    assert folded < 0.40 and folded - opened < 0.20, "within a foot's easy reach"


def test_nothing_stands_out_where_the_dock_holds_the_tube():
    for s in REPORT["stances"].values():
        u = lg.Umbrella(s["leg_m"])
        assert u.hinge - 0.006 >= lg.SOCKET >= 0.110 + 0.005
        assert u.folded_top == pytest.approx(s["folded_top_m"], abs=1e-3)
        assert u.folded_top < 1.10  # and below the grip


def test_strut_force_by_virtual_work():
    """Open the legs a hair further: the foot's load does the work that the struts take."""
    u = lg.Umbrella.for_reach(0.335)
    foot, da = 40.0, 1e-5
    a = math.radians(u.open_angle)
    # the foot is lifted by the load's work as the leg turns, the sleeve moves down: F_strut * (sleeve drop along the
    # strut) = foot * (foot's rise)
    rise = u.length * (math.cos(a) - math.cos(a + da))
    arm = (u.arm * math.sin(a), u.hinge + u.arm * math.cos(a))
    arm2 = (u.arm * math.sin(a + da), u.hinge + u.arm * math.cos(a + da))
    sleeve = (0.0, u.sleeve_at(u.open_angle))
    stretch = math.dist(arm2, sleeve) - math.dist(arm, sleeve)
    assert u.strut_force(foot) == pytest.approx(foot * abs(u.length * math.sin(a) * da) / abs(stretch), rel=1e-3)
    assert rise != 0.0


def test_the_four_legs_are_strong_enough_with_a_margin():
    four = REPORT["stances"]["4"]
    assert four["strut_N"] * 3 < four["strut_buckles_N"]
    assert four["leg_MPa"] * 2 < lg.YIELD_AL / 1e6


# --- the page ------------------------------------------------------------------------------------------------------

def test_the_page_quotes_the_numbers():
    assert "\n".join(stances(REPORT)) in PAGE, "run: python3 -m sim legs --tables, and paste the table"
    s3, s4 = REPORT["stances"]["3"], REPORT["stances"]["4"]
    for quote in (
        f"the feet land {100 * s4['reach_m']:.1f} cm from the staff and each leg is {100 * s4['leg_m']:.0f} cm long",
        f"Three need {100 * s3['reach_m']:.1f} cm",
        f"push it down from {100 * s4['sleeve_m'][0]:.0f} to {100 * s4['sleeve_m'][1]:.0f} cm above the floor",
        f"carries {s4['strut_N']:.0f} N with four legs",
        f"sees {s4['leg_MPa']:.0f} MPa",
        "figures/legs.svg", "I would take four",
    ):
        assert quote in PAGE, quote
    assert "docs/FREESTANDING_LEGS.md" in (ROOT / "README.md").read_text()
