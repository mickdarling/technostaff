"""Legs that a foot pushes out (#92): how far the feet must reach, what an uneven floor does, and whether a foot can
open them."""

import json
import math
import xml.etree.ElementTree as ET
from pathlib import Path

import pytest

from cad import weights
from sim import balance, foot_watch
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


def test_it_is_the_staff_to_build():
    """The first version stood the staff with the closed head on these legs, 0.6 kg lighter."""
    parts = weights.to_build().values()
    m = sum(kg for kg, _ in parts)
    cg = sum(kg * z for kg, z in parts) / m
    assert lg.STAFF == pytest.approx((m, cg, sum(kg * (z - cg) ** 2 for kg, z in parts)), rel=3e-3)
    body = lg.staff()
    assert (body.mass, body.cg, body.inertia_cg) == pytest.approx(lg.STAFF)


# --- standing ------------------------------------------------------------------------------------------------------

@pytest.mark.parametrize("feet, share", [(3, 0.5), (4, math.sqrt(0.5)), (5, math.cos(math.pi / 5))])
def test_it_tips_over_the_line_between_two_feet(feet, share):
    assert lg.Stance(feet, 0.4).edge == pytest.approx(0.4 * share)


def test_on_level_ground_the_numbers_are_the_plain_ones():
    st = lg.Stance(4, 0.4)
    body = lg.with_legs(st)
    s = lg.steadiness(st, body)
    assert s["tip_deg"] == pytest.approx(math.degrees(math.atan2(st.edge, body.cg + lg.LIFT)))
    assert s["push_N"] == pytest.approx(body.mass * balance.G * st.edge / balance.PUSH_AT)
    sloping = lg.steadiness(st, body, 3.0)
    assert sloping["push_N"] < s["push_N"] and sloping["knock_Ns"] < s["knock_Ns"]
    assert sloping["tip_deg"] == pytest.approx(s["tip_deg"] - 3.0)  # it stands 3 degrees nearer to where it tips
    assert lg.steadiness(lg.Stance(3, 0.05), slope=5.0)["push_N"] < 0.0  # and here it falls by itself


def test_a_knock_tips_it_when_its_energy_lifts_the_weight_over_the_edge():
    """Let the staff fall after the knock that just tips it: it gets over the edge, and one a little weaker does not."""
    st = lg.Stance(4, 0.335)
    body = lg.with_legs(st)
    knock = lg.steadiness(st, body)["knock_Ns"]
    m, cg, e = body.mass, body.cg + lg.LIFT, st.edge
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
    three, dock = REPORT["stances"]["3"], REPORT["dock"]
    for floor in ("level", "sloped"):
        assert 1.3 * three[floor]["push_N"] < dock[floor]["push_N"] < 1.6 * three[floor]["push_N"]
    docked = balance.docked(lg.staff())
    assert dock["level"]["push_N"] == pytest.approx(docked["push_to_tip_N"], rel=1e-3)
    assert dock["level"]["tip_deg"] == pytest.approx(docked["tip_angle_deg"], rel=1e-3)
    assert weights.docked()["tip_angle_deg"] > docked["tip_angle_deg"]  # with the closed head, as on LEGLESS_STAFF.md


# --- an uneven floor, and legs that bend -----------------------------------------------------------------------------

def loads(st: lg.Stance, u: lg.Umbrella, weight: float, floor: list[float]) -> list[float]:
    """What each foot carries when its spot is ``floor[j]`` above the plane, if no foot may leave the floor."""
    n, r, k = st.feet, st.reach, u.foot_stiffness
    at = [(r * math.cos(2 * math.pi * j / n), r * math.sin(2 * math.pi * j / n)) for j in range(n)]
    down = sum(floor) / n - weight / (n * k)
    a, b = (sum(z * p[i] for z, p in zip(floor, at)) * 2 / (n * r * r) for i in (0, 1))
    f = [k * (z - down - a * x - b * y) for z, (x, y) in zip(floor, at)]
    assert sum(f) == pytest.approx(weight)
    assert all(abs(sum(q * p[i] for q, p in zip(f, at))) < 1e-9 for i in (0, 1))  # it balances on them
    return f


@pytest.mark.parametrize("feet", [3, 4, 5])
def test_three_feet_touch_any_floor_and_more_only_a_flat_one(feet):
    st = lg.Stance(feet, REPORT["stances"][str(feet)]["reach_m"])
    u = lg.Umbrella.for_reach(st.reach)
    weight = lg.with_legs(st, u).mass * balance.G
    if feet == 3:
        assert lg.uneven(st, u) == math.inf and REPORT["stances"]["3"]["uneven_mm"] is None
        assert loads(st, u, weight, [-0.05, 0.0, 0.0]) == pytest.approx([weight / 3] * 3)
        return
    most = lg.uneven(st, u)
    for off, hangs in ((0.98 * most, False), (1.02 * most, True)):
        assert (min(loads(st, u, weight, [-off] + [0.0] * (feet - 1))) < 0.0) == hangs
    assert 0.0005 < most < 0.003, "an ordinary floor: tiles, boards, the edge of a rug"


def test_four_legs_rock_on_the_edge_of_a_rug_and_three_do_not():
    rocks = {n: s["rug_rocks_deg"] for n, s in REPORT["stances"].items()}
    assert rocks["3"] == 0.0 and rocks["4"] > 0.5
    st = lg.Stance(4, REPORT["stances"]["4"]["reach_m"])
    u, stiff = lg.Umbrella.for_reach(st.reach), lg.Umbrella(0.3475, tube=(0.05, 0.01))
    assert lg.rocks(st, stiff, lg.RUG) == pytest.approx(math.degrees(lg.RUG / st.reach), rel=0.02)  # like rigid feet
    assert lg.rocks(st, u, 0.9 * lg.uneven(st, u)) == 0.0


def test_a_leg_bends_as_its_bending_energy_says():
    u, load = lg.Umbrella.for_reach(0.5), 10.0
    ei, across = lg.E_AL * lg.second_moment(u.tube), load * math.sin(math.radians(u.open_angle))
    steps = 20000
    energy = 0.0
    for i in range(steps):
        x = u.length * (i + 0.5) / steps
        moment = across * ((u.length - x) if x > u.arm else (u.length - u.arm) * x / u.arm)
        energy += moment**2 / (2 * ei) * u.length / steps
    assert 2 * energy / load == pytest.approx(load / u.foot_stiffness, rel=1e-4)  # how far the load moves its foot


def test_thin_legs_would_sway_twice_as_slowly_and_bend_harder():
    three, thin = REPORT["stances"]["3"], REPORT["thin_legs"]
    assert thin["sway"]["Hz"] < 0.6 * three["sway"]["Hz"] and thin["sway"]["lean_deg"] > 3 * three["sway"]["lean_deg"]
    assert thin["leg_MPa"] > 2 * three["leg_MPa"]
    assert lg.sway(lg.Stance(3, 0.5), lg.Umbrella(0.4846, tube=(0.004, 0.0005)))["Hz"] == 0.0  # these would fold up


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
        assert u.folded_top + 0.012 < foot_watch.WATCH - foot_watch.LIFT - 0.04  # below the floor watch's band (#101)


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


def test_the_legs_are_strong_enough_with_a_margin():
    for s in REPORT["stances"].values():
        assert s["strut_N"] * 2.5 < s["strut_buckles_N"]
        assert s["leg_MPa"] * 3 < lg.YIELD_AL / 1e6


# --- the page ------------------------------------------------------------------------------------------------------

def test_the_page_quotes_the_numbers():
    assert "\n".join(stances(REPORT)) in PAGE, "run: python3 -m sim legs --tables, and paste the table"
    s3, s4, dock, thin = REPORT["stances"]["3"], REPORT["stances"]["4"], REPORT["dock"], REPORT["thin_legs"]
    wall = 100 * lg.WALL
    for quote in (
        f"The feet land {100 * s3['reach_m']:.0f} cm from the staff, and each leg is {100 * s3['leg_m']:.0f} cm long",
        f"Four legs could be {100 * s4['leg_m']:.0f} cm long",
        f"more than {s4['uneven_mm']:.1f} mm too high or too low",
        f"it rocks by {s4['rug_rocks_deg']:.1f}°",
        f"moves {wall * math.radians(s4['rug_rocks_deg']):.0f} cm up and down",
        f"{s3['sloped']['push_N']:.1f} N at shoulder height tips it on its legs, "
        f"{dock['sloped']['push_N']:.1f} N in the dock",
        f"about {s3['sway']['Hz']:.0f} times a second",
        f"{wall * math.radians(s3['sway']['lean_deg']):.0f} cm on a wall 3 m away",
        f"would sway only {thin['sway']['Hz']:.1f} times a second",
        f"push it down from {100 * s3['sleeve_m'][0]:.0f} to {100 * s3['sleeve_m'][1]:.0f} cm above the floor",
        f"carries {s3['strut_N']:.0f} N", f"sees {s3['leg_MPa']:.0f} MPa",
        "Corrected on 2 January 2027", "figures/legs.svg", "Selected for G1 v1.3-H",
        f"three spring-loaded legs with feet {100 * s3['reach_m']:.0f} cm from the axis",
    ):
        assert quote in PAGE, quote
    assert "docs/FREESTANDING_LEGS.md" in (ROOT / "README.md").read_text()
