"""The thermal spine: how heat gets along a shaft, what gravity does to a heat pipe, slots, and rust."""

import math
from dataclasses import replace

import pytest

from sim import spine as s
from sim import thermal
from sim.trades import SIGMA_SB

REPORT = s.report()


# --- blades --------------------

@pytest.mark.parametrize("name", [n for n in thermal.runs() if "blades" in n])
def test_blades_shed_at_least_what_the_quick_formula_says(name):
    """Solved airflow gives 6 to 17 % more, never less. So every table is on the careful side."""
    h = REPORT["airflow"][name]
    assert 1.055 < h["airflow"] / h["formula"] < 1.175


def test_a_long_row_sheds_less_for_each_metre():
    """The same air climbs past all of it, and gets warm."""
    short, both, full = (s.shed(s.BLADES, 1.0, 20.0, chimney) for chimney in (0.16, 0.39, 1.0))
    assert short > both > full > 0.7 * short


def test_black_blades_cannot_radiate_more_than_a_black_body():
    blades = replace(s.WIDE, length=1.0)
    outline = math.pi * blades.tip * 1.0
    black = 4 * SIGMA_SB * (273.15 + 22 + 13) ** 3
    assert blades.radiation(26.0) * blades.envelope < black * outline * 1.02


# --- carrying it --------------------

def test_the_bar_formula_agrees_with_a_sum_along_the_bar():
    k, area, lost, long = 167.0, 2.5e-4, 1.9, 0.32
    n = 4000
    dx = long / n
    # March from the far end, where no heat flows on, back to the source.
    rise, flow = 1.0, 0.0
    for _ in range(n):
        flow += lost * dx * rise
        rise += flow * dx / (k * area)
    assert flow / rise == pytest.approx(s.finned_bar(k, area, lost, long, sides=1), rel=1e-3)


def test_a_solid_bar_cannot_do_it():
    bars = REPORT["bars"]
    for name in ("6061 bar", "1100 bar"):
        assert thermal.ROOM + bars[name]["as_drawn_K"] > 100.0
        assert bars[name]["reach_m"] < 0.16
        # Even with perfect metal the blades would be this much above the room.
        assert bars[name]["in_the_middle_K"] > 1.3 * bars[name]["same_blades_even_K"]
    # Twice the metal, 41 % more reach.
    assert s.reach(167.0, 2e-4, 1.0) / s.reach(167.0, 1e-4, 1.0) == pytest.approx(math.sqrt(2))


def test_the_pipe_model_gives_back_the_makers_three_measurements():
    for angle, watts in ((90, 127.0), (0, 68.0), (-90, 8.3)):
        got = s.ORDINARY.limit(0.2 * math.sin(math.radians(angle)), 0.025, 0.100, 0.2)
        assert got == pytest.approx(watts, rel=0.01)


def test_wicks_dry_out_at_their_lifting_height():
    """Below the height it can lift, a pipe works against gravity. Above it, not at all."""
    for pipe in (s.ORDINARY, s.LIFTING):
        assert s.climb_down(pipe, 0.98 * pipe.lift) > 0.0
        assert s.climb_down(pipe, 1.01 * pipe.lift) == 0.0
    assert 0.20 < s.ORDINARY.lift < 0.25 and 0.5 < s.LIFTING.lift < 0.6
    # A wick with pores twice as fine lifts twice as far: r = 2 gamma / (rho g h), and both are plausible sinters.
    for pipe in (s.ORDINARY, s.LIFTING):
        pore = 2 * 0.0696 / (992.0 * 9.81 * pipe.lift)
        assert 20e-6 < pore < 70e-6


def test_the_drawn_pipes_have_margin_upright_and_none_upside_down():
    now = s.gen1(13.0)
    assert now["limit_W"] > 8 * 13.0 and now["level_W"] > 2 * 13.0 and now["upside_down_W"] == 0.0
    assert s.gen1(13.0, pipes=1)["limit_W"] > 13.0  # one may fail


def test_gen_1_is_the_coolest_shaft_of_the_study():
    shafts = thermal.shafts()
    for watts in (13.0, 25.0):
        others = [thermal.temperatures(shafts[name], watts)["touch_K"] for name in ("along_carbon", "bare_065")]
        assert s.gen1(watts)["touch_K"] < min(others) - 2.0
    assert thermal.ROOM + s.gen1(13.0)["touch_K"] < 45.0
    assert s.gen1_watts(48.0) > s.gen1_watts(45.0) > 15.0
    # All of the heat is accounted for: both rings together shed what the computer makes.
    rise = s.gen1(13.0)["touch_K"]
    assert len(s.ROWS) * s.round_the_ring(rise)["W_per_K"] * rise == pytest.approx(13.0, rel=1e-3)


# --- Gen 2 --------------------

def test_heat_pipes_cannot_bring_gen_2s_heat_down():
    pipes = REPORT["gen2"]["pipes_W"]
    assert pipes["Ordinary 8 mm pipe"]["0.25"] == 0.0
    assert all(w < 0.1 * 195.0 for d, w in pipes["8 mm pipe made for lifting"].items() if float(d) >= 0.25)
    assert REPORT["gen2"]["pc_pipe_W"] > 60.0  # upward from the base is another matter


def test_the_loop_moves_it_easily_and_the_blades_are_what_is_missing():
    g = REPORT["gen2"]
    loop = s.Loop()
    assert loop.pump.gives(loop.flow) == pytest.approx(loop.loss(loop.flow), rel=1e-6)
    assert g["loop"]["all_warms_K"] < 10.0 and g["loop"]["film_K"] < 1.0
    carried = s.WATER["rho"] * loop.flow * s.WATER["cp"] * g["loop"]["all_warms_K"]
    assert carried == pytest.approx(g["need_W"], rel=1e-6)
    assert g["even_W"]["held"] < 0.5 * thermal.GEN2_ENGINES_W < g["need_W"]
    assert g["metres_needed"]["held"] > 3 * s.WIDE_ROW and g["metres_needed"]["brushed"] > 2 * s.WIDE_ROW


def test_a_fan_helps_and_never_carries_more_than_its_air_can():
    fan = REPORT["gen2"]["fan_W"]
    assert fan["1"]["held"] < fan["2"]["held"] < fan["3"]["held"] < 195.0
    for speed, litres in REPORT["gen2"]["slot_air_L_s"].items():
        most = 1.16 * 1007.0 * 1e-3 * litres * 26.0 + s.replace(s.WIDE, length=1.0).conductance(26.0)[1] * 26.0
        assert fan[speed]["held"] < 1.05 * most


# --- grip --------------------

def test_carbon_alone_does_not_insulate_a_hand():
    bonded, gap = REPORT["grip"]["bonded"], REPORT["grip"]["gap"]
    metal = thermal.ROOM + s.gen1(13.0)["touch_K"]
    assert metal - bonded["surface_C"] < 1.0
    assert gap["surface_C"] < bonded["surface_C"] - 5.0 and gap["palm_W_m2"] < 0.1 * bonded["palm_W_m2"]


def test_the_grip_is_past_the_warmth():
    from cad import weights

    past = weights.grip_height("spine") - 0.06 - (s.ROWS[1][1] + 0.02)  # its lower end, from the last collar
    assert past > 0.0 and s.fades_along(past) < 0.6
    assert s.fades_along(0.09) < 0.06


# --- strength --------------------

def test_slots_need_the_collar():
    x = REPORT["strength"]
    assert x["buckles_MPa"] < x["at_row_MPa"] < x["buckles_backed_MPa"] / 1.9
    assert x["with_collar"] > 1.5 and x["twist"]["slotted"] < 0.2 * x["twist"]["whole"] < x["twist"]["collar"]


def test_buckling_follows_eulers_square():
    tube = s.Slotted()
    assert tube.buckles(0.08) == pytest.approx(4 * tube.buckles(0.16), rel=1e-9)
    # With no curve to it, one strip is an ordinary clamped strut: 4 pi2 E I / (A L2).
    flat = replace(tube, od=1000 * tube.od, bore=1000 * tube.od - 2 * tube.wall, count=8000)
    euler = 4 * math.pi**2 * flat.along * flat.wall**2 / 12 / flat.length**2
    assert flat.buckles() == pytest.approx(euler, rel=1e-2)


def test_stress_peaks_match_the_textbook_limits():
    even = s.Slotted(along=70e9, round=70e9, shear=70e9 / 2.2)  # isotropic with nu = 0.1
    assert even.round_hole() == pytest.approx(3.0, abs=0.01)
    assert s.Slotted().round_hole() > 4.0 > 1.1 > s.Slotted().beside_slot()


def test_silicone_not_epoxy_in_the_slots():
    glue = REPORT["strength"]["glue_MPa"]
    holds = REPORT["strength"]["glue_holds_MPa"]
    assert glue["collar"]["cold"] < 0.5 * holds
    assert glue["slot, epoxy"]["cold"] > 0.75 * holds and glue["slot, silicone"]["cold"] < 0.5


# --- carbon eats aluminium --------------------

def test_the_corrosion_rate_is_faradays_law():
    """1 uA/cm2 on aluminium: M / (n F rho) = 26.98 / (3 x 96485 x 2.70) cm for each A s/cm2."""
    year = 365.25 * 24 * 3600
    um = 1e-6 * year * 26.98 / (3 * 96485 * 2.70) * 1e4
    assert s.EATS == pytest.approx(um, rel=0.01)


def test_a_scratch_in_anodising_is_worse_than_no_anodising():
    c = REPORT["corrosion"]
    assert c["scratch_mm_a_year"] > 100 * c["bare_mm_a_year"]
    assert c["scratch_days_through"] < 30


def test_only_breaking_the_metal_path_stops_it():
    c = REPORT["corrosion"]
    assert c["sealed_scratch_indoors_mm_a_year"] > 0.0
    assert c["isolated_mm_a_year"] == 0.0
    assert s.eaten(100.0, 1.0, wet=0.0) == 0.0
