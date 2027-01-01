"""The heat study: its formulas against solved airflow and published tests, and what it concludes."""

import json
import math
import shutil
from dataclasses import replace
from pathlib import Path

import pytest

from sim import airflow, thermal, trades
from sim.thermal import (
    ALL_W,
    COLLAR,
    COMPUTE_W,
    GOAL_HELD,
    HIGH_COMPUTE_W,
    LIMIT_HELD,
    RINGS,
    ROOM,
    SMOOTH,
    Fins,
    Piece,
    Shaft,
    air,
    shafts,
    smooth,
    temperatures,
)

ROOT = Path(__file__).resolve().parent.parent
RESULT = json.loads((ROOT / "docs" / "figures" / "radiator.json").read_text())


def touch(key, watts):
    """Hottest metal a hand can reach, C."""
    return ROOM + temperatures(shafts()[key], watts)["touch_K"]


# --- the air -----------------------------------------------------------------------------------------

def test_air_matches_the_textbook_at_300_kelvin():
    a = air(0.0, room=300.0 - thermal.KELVIN)
    assert a.k == pytest.approx(26.3e-3, rel=0.01)
    assert a.nu == pytest.approx(15.89e-6, rel=0.02)
    assert a.prandtl == pytest.approx(0.707, rel=0.02)


def test_committed_airflow_runs_are_the_ones_the_code_lists():
    """If this fails, run: python3 -m sim airflow"""
    assert {k: r["case"] for k, r in thermal.runs().items()} == airflow.cases()


@pytest.mark.parametrize("name", thermal.runs())
def test_airflow_runs_settled_and_balance(name):
    """No longer changing, and the heat the metal lost left with the air."""
    r = thermal.runs()[name]
    assert r["watts"] == pytest.approx(r["half_second_before"], rel=0.002)
    # Air only 10 K warmer, in wide gaps, takes longest to settle.
    assert r["carried_off"] == pytest.approx(r["watts"], rel=0.015 if name == "neck ribs" else 0.012)
    assert 0 < r["fastest"] < 1.0
    if not name.startswith("air at"):
        assert 1e4 * thermal.as_fins(r["case"]).area == pytest.approx(r["area_cm2"], rel=0.005)


@pytest.mark.parametrize("name", thermal.against_airflow())
def test_quick_formulas_match_the_airflow(name):
    got = thermal.against_airflow()[name]
    loose = name[:4] in ("fins", "tip ") or name == "neck ribs"
    assert got["formula"] == pytest.approx(got["airflow"], rel=0.10 if loose else 0.06)


@pytest.mark.parametrize("fins", thermal.published())
def test_airflow_matches_measured_fins(fins):
    """Lee, Kim and Kim give their own fit as good to 15%. At 36 fins the gaps are 7 times as deep as wide."""
    got = thermal.published()[fins]
    assert got["airflow"] == pytest.approx(got["measured"], rel=0.20 if fins == "36" else 0.10)


def test_a_finer_grid_changes_little():
    r = thermal.runs()
    assert r["fine grid"]["h"] == pytest.approx(r["as drawn"]["h"], rel=0.03)


@pytest.mark.skipif(not shutil.which("cc"), reason="needs a C compiler")
def test_the_solver_still_runs(tmp_path):
    program = airflow.build(str(tmp_path))
    small = {"kind": "bare", "root": 25, "tip": 25, "cap": 25, "low": 25, "len": 40, "gap": 4, "above": 30,
             "below": 20, "wide": 30, "dz": 2, "dr": 2, "seconds": 2.5, "rise": 20}
    got = airflow.solve(program, small)
    assert got["h"] == pytest.approx(smooth(20.0, 0.040, 0.050), rel=0.15)
    assert got["carried_off"] == pytest.approx(got["watts"], rel=0.05)
    with pytest.raises(RuntimeError, match="more cells"):  # a 1 mm fin lost between two grid angles
        airflow.solve(program, {"kind": "along"} | airflow.PUBLISHED | {"n": 9, "cells": 18})


# --- the metal -----------------------------------------------------------------------------------------------

def test_a_perfect_conductor_has_one_temperature():
    """Then the answer is one line: heat over area times loss per kelvin."""
    p = replace(thermal.tube(1.0), along=1e7, through=1e7)
    got = temperatures(Shaft("", (p,), 0.5), 20.0)
    rise = got["touch_K"]
    skin = Fins("none", 0, 0.0, p.od, p.od, p.bore, 0.5)
    assert 20.0 == pytest.approx(rise * sum(skin.conductance(rise)) * 2, rel=0.002)
    assert max(t for _, t, _ in got["profile"]) == pytest.approx(min(t for _, t, _ in got["profile"]), rel=0.002)


def test_a_long_thin_rod_fades_as_the_textbook_says():
    """Far from the shoe a tube is a fin: the rise falls by e every sqrt(k A / h P)."""
    got = temperatures(shafts()["bare_065"], COMPUTE_W)["profile"]
    pairs = [(z, 0.5 * (a + b)) for z, a, b in got if 0.45 < z < 0.75]
    (z0, t0), (z1, t1) = pairs[0], pairs[-1]
    h = sum(thermal._plain(thermal.tube(1.0)).conductance(math.sqrt(t0 * t1))) / (math.pi * 0.0508 * 0.5)
    fade = math.sqrt(h / (thermal.AL_K * 1.651e-3))
    # The lower end is 0.45 m further on, so a little of the sinh shape shows.
    want = math.cosh(fade * z1) / math.cosh(fade * z0)
    assert t1 / t0 == pytest.approx(want, rel=0.05)


def test_heat_in_is_heat_out():
    for key, shaft in shafts().items():
        got = temperatures(shaft, COMPUTE_W)
        assert 0 < got["air_W"] < COMPUTE_W and got["air_W"] + got["radiated_W"] == pytest.approx(COMPUTE_W), key
        assert got["touch_K"] <= got["shoe_K"], key


def test_a_finer_wall_grid_changes_nothing(monkeypatch):
    want = [temperatures(shafts()[k], COMPUTE_W)["touch_K"] for k in ("bare_065", "along_carbon")]
    monkeypatch.setattr(thermal, "GRID", 6e-3)
    monkeypatch.setattr(thermal, "AROUND", 18)
    got = [temperatures(shafts()[k], COMPUTE_W)["touch_K"] for k in ("bare_065", "along_carbon")]
    assert got == pytest.approx(want, rel=0.01)


def test_the_round_the_tube_average_is_milder():
    """``trades.shaft_rise`` spreads the heat evenly round the tube. A shoe on one side does worse."""
    quick, solved = trades.shaft_rise(COMPUTE_W), temperatures(shafts()["bare_065"], COMPUTE_W)["shoe_K"]
    assert 1.2 * quick < solved < 1.7 * quick


def test_the_fan_makes_it_milder():
    shaft = shafts()["along_carbon"]
    through_shoe = temperatures(shaft, COMPUTE_W)["touch_K"]
    assert temperatures(shaft, COMPUTE_W, stirred=6.0)["touch_K"] < through_shoe - 1.0


# --- the answers -------------------------------------------------------------------------------------------------

def test_vertical_fins_beat_rings_of_the_same_size():
    up, round_, plain = (f.conductance(20.0) for f in (COLLAR, RINGS, SMOOTH))
    assert COLLAR.tip == RINGS.tip and COLLAR.root == RINGS.root
    assert up[0] > 1.8 * round_[0]  # by air
    assert sum(up) > 1.35 * sum(round_) > 1.35 * sum(plain)
    # The rings lose even to a plain tube as wide as their rims, by air. The solver says so, not only the formula.
    r = thermal.runs()
    assert r["rings 34"]["watts"] < r["smooth at the tip"]["watts"] < r["as drawn"]["watts"]


def test_the_chosen_fins_are_near_the_best_count():
    rows = {r["count"]: r["W_per_K"] for r in thermal.sweep()["count"]}
    best = max(rows, key=rows.get)
    assert best in (20, 24)
    assert rows[COLLAR.count] > 0.94 * rows[best]
    r = thermal.runs()
    assert r["fins 20"]["watts"] > r["as drawn"]["watts"] > r["fins 12"]["watts"]
    assert r["fins 30"]["watts"] < r["as drawn"]["watts"]


def test_fins_are_as_warm_as_the_wall():
    assert COLLAR.efficiency(20.0) > 0.99 and RINGS.efficiency(20.0) > 0.99


def test_gen_1_is_silent_and_safe_only_with_vertical_fins():
    assert touch("along_carbon", COMPUTE_W) < GOAL_HELD
    assert GOAL_HELD < touch("along_carbon", HIGH_COMPUTE_W) < LIMIT_HELD
    for key in ("bare_065", "bare_049", "rings_carbon", "smooth_carbon", "bare_carbon", "plain_carbon"):
        assert touch(key, COMPUTE_W) > LIMIT_HELD, key


def test_all_of_gen_1_through_the_collar_is_too_hot():
    assert touch("along_carbon", ALL_W) > LIMIT_HELD + 8
    assert touch("along_065", ALL_W) > LIMIT_HELD + 4


def test_carbon_below_is_cool_but_saves_no_weight():
    every = shafts()
    assert temperatures(every["bare_carbon"], COMPUTE_W)["touch_K"] > 100
    assert every["along_carbon"].grams == pytest.approx(every["bare_065"].grams, rel=0.03)
    assert every["along_carbon"].grams > every["bare_049"].grams + 200
    profile = temperatures(every["along_carbon"], COMPUTE_W)["profile"]
    assert max(t for z, t, _ in profile if thermal.FOOT + z < 0.96) < 2.0  # from the middle of the grip down


def test_the_projector_must_not_share_the_collar():
    got = thermal.crown()
    assert got["watts_below_projector_limit"] < COMPUTE_W
    assert got["up_the_ring_W"] < 0.05
    assert 0 < got["head_warmer_K"] - got["head_warmer_bare_K"] < 0.5


def test_gen_2_is_far_beyond_it():
    got = thermal.gen2()
    marks = {float(k): w for k, w in got["watts_at_C"].items()}
    assert list(marks.values()) == sorted(marks.values())
    assert marks[LIMIT_HELD] < 0.07 * thermal.GEN2_W
    assert got["whole_shaft_W"] < 0.33 * thermal.GEN2_W
    assert thermal.GEN2_ENGINES_W + thermal.GEN2_COMPUTER_W < thermal.GEN2_W
    # The brief's 25 to 45 W needs metal nobody may hold.
    assert touch("along_carbon", 25.0) > 55 and got["touch_C"]["45"] > 80


def test_sway_matches_the_one_tube_formula():
    assert thermal.sway(shafts()["bare_065"]) == pytest.approx(trades.shaft_mode_hz(), rel=0.01)
    assert thermal.sway(shafts()["along_carbon"]) > 7.0


def test_the_joint_is_strong_enough():
    got = thermal.strength()
    assert got["collar_MPa"] < 0.1 * 1e-6 * thermal.YIELD["collar"]
    assert got["neck_stiffer_than_tube"] > 1.3
    # Peak stress in the glue, warm and bent at once, against its strength at a much hotter 82 C and at 23 C.
    assert got["glue_warm_MPa"] + got["glue_bent_MPa"] < 0.5 * 1e-6 * thermal.YIELD["glue"]
    assert got["glue_cold_MPa"] < 0.5 * 1e-6 * thermal.YIELD["glue"]


def test_hand_check_of_the_second_moment():
    ring = Piece(1.0, 0.052, 0.0475)
    assert thermal.second_moment(ring) == pytest.approx(math.pi / 64 * (0.052**4 - 0.0475**4))
    finned = Piece(0.2, 0.052, 0.0475, fins=COLLAR)
    each = [2e-3 * 12e-3 * (32e-3 * math.sin((n + 0.5) * math.pi / 8)) ** 2 for n in range(16)]
    assert thermal.second_moment(finned) == pytest.approx(thermal.second_moment(ring) + sum(each))


# --- the files ----------------------------------------------------------------------------------------------

def test_figures_and_numbers_are_current(tmp_path):
    """If this fails, run: python3 -m sim thermal --out docs/figures"""
    from sim.thermal_figures import run

    assert run(str(tmp_path)) == 0
    fresh = json.loads((tmp_path / "radiator.json").read_text())

    def same(a, b, path=""):
        if isinstance(a, dict):
            assert a.keys() == b.keys(), path
            for k in a:
                same(a[k], b[k], f"{path}/{k}")
        elif isinstance(a, list):
            assert len(a) == len(b), path
            for i, (x, y) in enumerate(zip(a, b)):
                same(x, y, f"{path}[{i}]")
        else:
            assert a == (pytest.approx(b, rel=2e-3) if isinstance(b, float) else b), path

    same(fresh, RESULT)
    for name in ("radiator_thermal_compare.svg", "radiator_section.svg"):
        text = (tmp_path / name).read_text()
        assert text.startswith("<svg") and "<title>" in text and "nan" not in text
        assert len(text) == pytest.approx(len((ROOT / "docs" / "figures" / name).read_text()), rel=0.02)
