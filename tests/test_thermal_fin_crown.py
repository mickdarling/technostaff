"""Heat of the staff with the open crown: the sums add up, the drawing has the same ribs, and the page quotes them."""

import json
import math
import re
from dataclasses import replace
from pathlib import Path

import pytest

from cad.parts import solid, values
from runtime.mock import MockStaff
from runtime.thermal_power import LIMITS, PowerManager
from sim import airflow, neck_air, thermal
from sim import thermal_fin_crown as heat
from sim.__main__ import main
from sim.thermal_fin_crown_figures import TABLES
from sim.trades import LOADS_W
from tests.near import difference

ROOT = Path(__file__).resolve().parent.parent
SAVED = json.loads((ROOT / "docs/figures/crown_heat.json").read_text(encoding="utf-8"))
PAGE = (ROOT / "docs/UNIFIED_FIN_CROWN_THERMAL.md").read_text(encoding="utf-8")
NECK_G = json.loads((ROOT / "cad/manifest.json").read_text(encoding="utf-8"))["crown_neck"]["mass_g"]
PLAIN = re.sub(r"[*`]", "", PAGE)
LIGHT, VENT = SAVED["light"], json.loads((ROOT / "cad/neck_vent.json").read_text(encoding="utf-8"))["vent"]


def test_command_rebuilds_the_committed_figure_and_numbers(tmp_path, capsys):
    """If this fails, run: python3 -m sim crownheat --out docs/figures

    The page is compared with the stored numbers, so those must be the program's own. For an hour they were not, when
    the distance sensors got a supply (#106), and nothing noticed."""
    assert main(["crownheat", "--out", str(tmp_path)]) == 0 and capsys.readouterr().out
    assert difference(json.loads((tmp_path / "crown_heat.json").read_text(encoding="utf-8")), SAVED) is None


# --- the model --------------------------------------------------------------------------------------------------

def test_every_load_stands_somewhere_and_once():
    names = [name for group in heat.PLACES.values() for name in group]
    assert sorted(names) == sorted(LOADS_W)
    assert sum(heat.ledger().values()) == pytest.approx((1 + heat.LOST) * sum(LOADS_W.values()))


def test_elimination_solves_a_small_set_of_equations():
    assert heat.solve([[4.0, 1.0], [1.0, 3.0]], [1.0, 2.0]) == pytest.approx([1 / 11, 7 / 11])


@pytest.mark.parametrize("key", ["nylon", "metal", "ribs"])
def test_what_goes_in_comes_out(key):
    """Without warm air from below: the wall's share of the heat, and a small rest through the lid."""
    got = heat.settled(heat.NECKS[key], draught=0.0)
    wall = got["sheds_W_per_K"] * 0.5 * (got["wall_K"] + got["lower_wall_K"])
    lid = heat.PROJECTOR + heat.LOWER_W - wall
    assert 0.1 < lid / got["cradle_K"] / heat.LID < 9.0, "W/K for each m2 of lid, less than bare metal would pass"


def test_better_necks_are_cooler():
    air = [heat.settled(heat.NECKS[k])["air_K"] for k in ("nylon", "nylon_fan", "metal", "ribs_8", "ribs", "ribs_24",
                                                          "ribs_36")]
    assert air == sorted(air, reverse=True)
    assert heat.settled(heat.NECKS["short"])["air_K"] > heat.settled(heat.CHOSEN)["air_K"] + 2.0
    # Plastic of the same shape as metal: what the tables blame is the plastic.
    assert heat.settled(replace(heat.CHOSEN, conducts=heat.NYLON_K))["air_K"] > 1.6 * heat.settled(heat.CHOSEN)["air_K"]


def test_more_heat_and_a_warmer_room_are_warmer():
    base = heat.settled(heat.CHOSEN)
    assert heat.settled(heat.CHOSEN, watts=heat.AT_ITS_PEAK)["air_K"] > base["air_K"] + 1.0
    assert heat.settled(heat.CHOSEN, room=28.0)["air_C"] > base["air_C"] + 5.0
    assert heat.settled(heat.CHOSEN, vent=heat.FAN)["air_K"] < base["air_K"] - 2.0
    warmest = heat.warmest_room(heat.CHOSEN)
    assert heat.settled(heat.CHOSEN, warmest)["air_C"] == pytest.approx(thermal.PROJECTOR_LIMIT, abs=0.02)


def test_the_study_dims_as_the_staff_does():
    for air in (20.0, 33.0, 34.0, 35.5, 36.0, 39.9, 40.0):
        orders = PowerManager().update(0.0, 0.1, {"computer": 50.0, "accelerator": 50.0, "spine": 35.0, "battery": 25.0,
                                                  "head": air}, 15.0, 2.0, 0.0, 0.0)
        assert orders.brightness == pytest.approx(heat.allowed(air)), air
        assert orders.laser is (air < heat.STOPS), air


@pytest.mark.parametrize("falls", [0.0, 0.5, 1.0])
def test_where_picture_and_heat_come_to_rest(falls):
    share = [heat.lit(heat.CHOSEN, room, falls) for room in (17.0, 20.0, 22.0, 25.0)]
    assert share == sorted(share, reverse=True) and share[0] == pytest.approx(1.0, abs=1e-3) and share[2] < 0.8
    watts = heat.PROJECTOR * (1 - falls * (1 - share[1]))
    assert heat.allowed(heat.settled(heat.CHOSEN, 20.0, watts=watts)["air_C"]) == pytest.approx(share[1], abs=2e-3)
    assert heat.lit(heat.CHOSEN, 22.0, falls, vent=heat.FAN) > 0.98
    assert heat.lit(heat.CHOSEN, 45.0, falls) == 0.0


def test_the_simulated_staff_warms_its_head_as_the_study_says():
    """It used to warm by the closed head's 9 K, and so no test could ever see the picture dimmed."""
    staff = MockStaff()
    staff.board.fan_stuck = True  # with the fan: tests/test_crown_fan.py
    for name, watts, live in (("light", heat.PROJECTOR, True), ("black", 0.5 * heat.PROJECTOR, False)):
        staff.board.head_c = staff.room_c
        staff.board.light, staff.board.laser_v = live, 12.0
        for _ in range(3600):
            staff._warm(1.0)
        rise = staff.board.head_c - staff.room_c
        assert rise == pytest.approx(heat.settled(heat.CHOSEN, watts=watts)["air_K"], abs=0.2), name


def test_a_post_that_conducts_perfectly_would_shed_all_it_could():
    """And one of no conductivity only what its lowest slice does."""
    high, thick, deep = 0.151, 2e-3, 0.015
    full = (thermal.smooth(10.0, high, 0.05) + thermal.EMISSIVITY * 5.9) * 2.0 * (deep + thick) * high
    assert heat.post_takes(1e9, thick) == pytest.approx(full, rel=1e-3)
    assert heat.post_takes(16.0, thick) < 0.4 * full
    assert heat.post_takes(16.0, thick, 0.006) < heat.post_takes(16.0, thick)


def test_ribs_against_solved_airflow():
    """The formula was fitted to ribs on a thinner shaft. It has to hold on the neck too, and err on the warm side."""
    got = heat.against_airflow()
    assert airflow.cases()["neck ribs"].items() >= heat.case().items()
    assert 0.85 < got["formula"] / got["airflow"] < 1.0


# --- the drawing --------------------------------------------------------------------------------------------------

def test_the_drawn_neck_is_the_one_in_the_sums():
    v, ribs = values("crown_neck"), heat.RIBS
    assert (v.ribs, v.rib_t, v.rib_out, v.rib_low) == pytest.approx(
        (ribs.count, 1e3 * ribs.thick, 1e3 * ribs.reach, 1e3 * ribs.low))
    assert (v.rib_knee, v.rib_swell, v.thin) == pytest.approx((1e3 * ribs.knee, ribs.swell, 1e3 * heat.CHOSEN.wall))
    assert (v.top, v.ledge, 2 * v.outer, 2 * v.bore) == pytest.approx(
        (1e3 * heat.HIGH, 1e3 * heat.LEDGE, 1e3 * heat.WIDE, 1e3 * heat.BORE))


def test_ribs_measured_on_the_solid():
    v = values("crown_neck")
    for turn in (22.5, 67.5, 202.5):  # a post stands every 90
        a = math.radians(v.oc_fin_a + turn)
        edge = {}
        for facet in solid("crown_neck").facets:
            for x, y, z in facet.verts:
                out, side = x * math.cos(a) + y * math.sin(a), y * math.cos(a) - x * math.sin(a)
                if abs(abs(side) - 0.5 * v.rib_t) < 1e-3 and out > v.outer + 0.5 and v.rib_low + 1 < z < v.top - 9:
                    edge[round(z, 2)] = max(out, edge.get(round(z, 2), 0.0))
        assert len(edge) > 8
        for z, out in edge.items():
            assert out < 1e3 * heat.RIBS.edge(1e-3 * z) + 0.1  # the drawn curve is twelve straight pieces
        assert max(edge.values()) == pytest.approx(v.rib_out, abs=0.01)


# --- the page -------------------------------------------------------------------------------------------------------

@pytest.mark.parametrize("make", TABLES, ids=lambda f: f.__name__)
def test_tables_match_the_model(make):
    assert "\n".join(make(SAVED)) in PAGE, f"paste the output of: python3 -m sim crownheat --tables ({make.__name__})"


def test_saved_numbers_are_today_s():
    fresh = heat.settled(heat.CHOSEN)
    for key in ("air_C", "projector_C", "wall_C", "boards_K"):
        assert SAVED["necks"]["ribs"][key] == pytest.approx(fresh[key], rel=1e-3)
    assert SAVED["airflow"]["airflow"] == pytest.approx(heat.against_airflow()["airflow"], rel=1e-3)


def test_prose_matches_the_model():
    ribs, nylon, metal = (SAVED["necks"][k] for k in ("ribs", "nylon", "metal"))
    pipes, apart = SAVED["joined"]["pipes"], SAVED["joined"]["apart"]
    room, white = thermal.ROOM, heat.settled(heat.CHOSEN, watts=heat.AT_ITS_PEAK)
    fan, blown, both = SAVED["fan"], SAVED["necks"]["ribs_fan"], LIGHT["both"]
    grams = [1e3 * thermal.AL_RHO * (n - 4) * heat.RIBS.face * heat.RIBS.thick for n in (16, 24)]
    share = SAVED["posts"]["steel"] / SAVED["posts"]["ribs"]
    for text in (
            f"bake at about {nylon['air_C']:.0f} °C",
            f"to {ribs['air_C']:.0f} °C in a room at 22 °C",
            f"dims the picture from {LIMITS['head'].easy:.0f} °C on",
            f"the air is at {blown['air_C']:.0f} °C and the projector's own metal at {blown['projector_C']:.0f} °C",
            f"all its light in any room up to {both['full_to_C']:.0f} °C",
            "At 28 °C it has {:.0f} to {:.0f}% left".format(*(100 * x for x in both["by_room"]["28"])),
            f"the air {blown['air_K']:.0f} K above the room, the metal {blown['projector_K']:.0f} K",
            f"gives {fan['l_per_s']:.2f} L/s here, {fan['low']:.2f} to {fan['high']:.2f}",
            f"would move {1e3 * neck_air.CFM * neck_air.FAN.curve[-1][0]:.1f}",
            f"with the projector's metal at {SAVED['necks']['nylon_blown']['projector_C']:.0f} °C",
            f"with the fan: the air {fan['white_K']:.0f} K above the room, the metal {fan['white_metal_K']:.0f} K",
            f"full light ends at {LIGHT['bad']['full_to_C']:.0f} °C and not at {both['full_to_C']:.0f}",
            f"weighs {NECK_G:.0f} g",
            f"shed {100 * share:.0f}% of what the ribbed neck does",
            "{:.0f} to {:.0f}% of the light would be left".format(*(100 * x for x in LIGHT["ribs"]["by_room"]["22"])),
            f"all the light up to {LIMITS['head'].easy:.0f} °C, {100 * heat.allowed(LIMITS['head'].full):.0f}% at "
            f"{LIMITS['head'].full:.0f} °C, none at {LIMITS['head'].stop:.0f} °C",
            f"With the fan unplugged: {white['air_K']:.0f} K and {white['projector_K']:.0f} K",
            f"Metal alone gains {nylon['air_C'] - metal['air_C']:.0f} degrees",
            f"weigh {grams[1] - grams[0]:.0f} g",
            f"bring up {pipes['up_W']:.1f} of the computer's 13 W",
            f"from {room + apart['collar_K']:.0f} to {room + pipes['collar_K']:.0f} °C",
            f"to {room + pipes['air_K']:.0f} °C. The projector is the one",
            f"takes them: {SAVED['hub']['deck_C']:.0f} °C",
            f"about {SAVED['drift_K']:.1f} K above the room. It costs the projector "
            f"{ribs['air_C'] - SAVED['no_warm_air']:.1f} K",
            f"could take {SAVED['gen2_most_W']['43']:.0f} W of projector, and {SAVED['gen2_most_W']['60']:.0f} W at 60 "
            "°C",
            f"make {thermal.GEN2_ENGINES_W:.0f} W",
            f"gave {SAVED['airflow']['airflow']:.1f} W/m²K",
            f"gives {SAVED['airflow']['formula']:.1f}",
            f"stand near {room + blown['boards_K']:.0f} °C, and {room + ribs['boards_K']:.0f} °C without the fan",
            f"the air another {fan['white_K'] - blown['air_K']:.1f} K warmer, and "
            f"{SAVED['peak']['ribs'] - ribs['air_C']:.1f} K without the fan"):
        assert text in PLAIN, text
    for kind, row in zip(VENT.values(), ("Matt black, as they should be", "Black and glossy",
                                         "Grey with dust, and glossy")):
        assert (f"| {row} | {100 * kind['share']:.3f}% | {kind['stray_uW']:.2f} µW | "
                f"{100 * kind['of_limit']:.2f}% |") in PLAIN
    assert heat.AL_K / heat.NYLON_K == pytest.approx(600, rel=0.1)
    light = heat.CHOSEN.outside(13.0, room, heat.LEDGE, heat.HIGH)
    assert 0.35 < light[1] / sum(light) < 0.6  # "about half of its heat leaves as radiation"
