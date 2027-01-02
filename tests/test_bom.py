"""The parts list, the CAD model, the simulator and the documents must tell one story."""

import json
import math
import re
from pathlib import Path

import pytest

from cad import fasteners, weights
from cad.assembly import dims, place
from cad.parts import BY_NAME
from sim import balance, trades

ROOT = Path(__file__).resolve().parent.parent
MANIFEST = json.loads((ROOT / "cad" / "manifest.json").read_text(encoding="utf-8"))
ROWS = {r["id"]: r for r in weights.bom()}
PAGES = {p.name: p.read_text(encoding="utf-8") for p in weights.PAGES}
GUIDE = PAGES["BOM_AND_WEIGHTS.md"]
PLAIN = GUIDE.replace("**", "")


# --- rows ---------------------------------------------------------------------------------

def test_rows_are_complete():
    assert len(ROWS) == len(weights.bom()), "an id is used twice"
    for r in weights.bom():
        assert r["subsystem"] and r["item"], r["id"]
        assert not r["url"] or re.match(r"https?://[\w.-]+/\S*$", r["url"]), r["url"]
        assert re.fullmatch(r"2026-\d\d-\d\d|", r["checked"]), r["id"]
        if any(r[v] for v in weights.VARIANTS):
            assert None not in (r["price_usd"], r["mass_g"], r["power_w"], r["height_mm"]), r["id"]
            assert r["price_basis"] in ("listed", "converted", "estimate"), r["id"]
            assert r["price_usd"] >= 0 and r["mass_g"] >= 0 and r["power_w"] >= 0
            assert 0 <= r["height_mm"] <= dims()["head_z"] + dims()["head_h"], r["id"]


def test_listed_prices_say_where_and_when():
    for r in weights.bom():
        if r["price_basis"] in ("listed", "converted"):
            assert r["url"] and r["vendor"] and r["checked"], r["id"]


def test_every_requested_subsystem_has_a_real_part():
    bought = [r for r in weights.used("balanced") if r["url"] and r["part_number"]]
    text = " ".join(f"{r['item']} {r['part_number']}" for r in bought)
    for need in ("HD309", "Absorptive filter", "First-surface mirror", "GM3506", "compute module", "CM5", "Hailo",
                 "21700", "6061", "protection board", "global-shutter", "encoder", "motion sensor", "bearing"):
        assert need.lower() in text.lower(), need


# --- parts list and CAD ----------------------------------------------------------------------

@pytest.mark.parametrize("name", MANIFEST)
def test_fabricated_parts_have_their_cad_weight_and_height(name):
    row, part, sheet = ROWS[name], MANIFEST[name], BY_NAME[name]
    assert row["mass_g"] == pytest.approx(part["mass_g"], rel=0.005, abs=0.06)
    assert row["height_mm"] == pytest.approx(part["height_mm"], abs=0.6)
    assert row["mass_basis"] == "CAD"
    assert part["quantity"] == sheet.qty
    assert row["balanced"] == (0 if sheet.option else sheet.qty)
    marks = [m for m in weights.MARKS.values() if row["item"].startswith(m)]
    assert marks == ([weights.MARKS[sheet.option]] if sheet.option else [])


@pytest.mark.parametrize("row, item", [
    ("window_glass", "window_glass"), ("mirror", "mirror"), ("nd_filter", "filter_glass"), ("cell", "cells"),
    ("pan_motor", "pan_motor"), ("tilt_motor", "tilt_motor"), ("shaft_tube", "shaft_tube"),
])
def test_bought_parts_are_drawn_at_their_listed_size(row, item):
    """Compared by volume: for the hollow and grouped ones, only the outside sizes that can be read off."""
    sizes = [float(x) for x in re.findall(r"\d+\.?\d*", ROWS[row]["dims_mm"])]
    body = place(item)
    box = sorted(body.hi[i] - body.lo[i] for i in range(3))
    if row in ("window_glass",):
        assert box == pytest.approx(sorted(sizes), abs=0.05)
    elif row in ("mirror", "nd_filter"):  # they lie at an angle
        a, b, t = sizes if len(sizes) == 3 else (sizes[0], sizes[0] * math.pi / 4, sizes[1])
        assert body.volume() == pytest.approx(a * b * t, rel=0.01)
    elif row == "cell":
        assert body.volume() == pytest.approx(8 * math.pi / 4 * sizes[0] ** 2 * sizes[1], rel=0.02)
    elif row in ("pan_motor", "tilt_motor"):  # the bare shaft stands out a little
        assert sizes[0] == dims()["motor_d"]
        assert sizes[1] == dims()["motor_h_enc" if row == "pan_motor" else "motor_h"]
    else:
        assert box[2] == pytest.approx(1318, abs=0.1) and box[0] == pytest.approx(50.8, abs=0.05)


def test_battery_matches_the_drawn_staff():
    assert weights.sleds("balanced") == 2  # what params.scad and the drawings assume
    d = dims()
    assert d["safety_z"] == pytest.approx(d["battery_z"] + 2 * d["battery_len"])
    assert [ROWS["cell"][v] for v in weights.VARIANTS] == [4, 8, 16]
    # The tallest stack still ends below the arming key and the computer.
    top = d["safety_z"] + 2 * d["battery_len"] + d["safety_len"]
    assert top < d["key_z"] < d["compute_z"]


# --- parts list and simulator --------------------------------------------------------------------

def test_simulator_uses_the_weighed_masses():
    rows = weights.sections()
    assert rows.keys() == trades.MASSES.keys()
    for name, (kg, z) in rows.items():
        assert trades.MASSES[name] == (pytest.approx(kg, abs=0.0006), pytest.approx(z, abs=0.0006)), name


@pytest.mark.parametrize("variant", weights.VARIANTS)
def test_load_is_the_same_everywhere(variant):
    assert weights.load(variant) == pytest.approx(sum(trades.LOADS_W.values()), abs=0.05)


def test_stability_by_hand():
    parts = weights.masses("balanced")
    kg = sum(m for m, _ in parts.values())
    cg = sum(m * z for m, z in parts.values()) / kg
    inner = 0.280 * math.cos(math.radians(36))  # five feet: halfway between two of them
    got = weights.handling(parts)
    assert got["mass_kg"] == pytest.approx(kg)
    assert got["tip_angle_deg"] == pytest.approx(math.degrees(math.atan(inner / cg)))
    assert got["push_to_tip_N"] == pytest.approx(kg * 9.81 * inner / 1.5)
    assert got["lean_torque_Nm"] == pytest.approx(kg * 9.81 * (weights.grip_height() - cg) * 0.5)


def test_variants_trade_the_way_the_guide_says():
    light, balanced, heavy = (weights.handling(weights.masses(v)) for v in weights.VARIANTS)
    assert light["mass_kg"] < balanced["mass_kg"] < heavy["mass_kg"]
    assert light["cg_m"] > balanced["cg_m"] > heavy["cg_m"]
    assert light["push_to_tip_N"] < balanced["push_to_tip_N"] < heavy["push_to_tip_N"]
    assert light["lean_torque_Nm"] < 0.5 * balanced["lean_torque_Nm"]


def test_only_metal_shafts_cool_the_computer():
    watts = weights.compute_watts()
    rise = {k: weights.bay_rise(t, watts) for k, t in weights.TUBES.items()}
    assert rise["al065"] < rise["al049"] < 32
    assert min(v for k, v in rise.items() if not k.startswith("al")) > 60


def test_cells_fit_the_bore_except_in_the_thick_tube():
    d = dims()
    assert 50.8 - 2 * 3.175 < 2 * d["sled_r"] < d["tube_id"]


# --- documents ---------------------------------------------------------------------------------------

@pytest.mark.parametrize("page", PAGES)
def test_generated_tables_are_current(page):
    """If this fails, run: python3 -m cad.weights --write"""
    assert "<!-- table:" in PAGES[page]
    assert weights.filled(PAGES[page]) == PAGES[page]


def test_every_table_is_used_and_every_part_is_shown():
    used = {name for text in PAGES.values() for name in re.findall(r"<!-- table: (.+?) -->", text)}
    assert used == set(weights.tables()) | {"phase 0", "phase 1"}  # these two come from procurement/
    for name in MANIFEST:
        assert f"cad/drawings/{name}.svg" in PAGES["DRAWINGS.md"], name


def test_quoted_numbers_in_the_guide():
    b = weights.handling(weights.masses("balanced"))
    lean = {v: weights.handling(weights.masses(v)) for v in weights.VARIANTS}
    watts = weights.compute_watts()
    carbon, thin, thick = (weights.TUBES[k] for k in ("carbon", "al049", "al065"))
    spread = weights.cost("heavy") - weights.cost("light")
    for quote in (
        f"It weighs {b['mass_kg']:.1f} kg, runs {trades.runtime_hours(8):.1f} hours",
        f"about ${round(weights.cost('balanced'), -2):,.0f} in parts",
        f"against {weights.bay_rise(thick, watts):.0f} K in aluminium",
        f"Carbon saves {round((thick.g_per_m - carbon.g_per_m) * 1.318, -2):.0f} g of {b['mass_kg']:.1f} kg",
        f"differ by only ${round(spread, -1):.0f}",
        f"takes about {lean['light']['lean_torque_Nm']:.0f} N·m",
        f"starts to fall at {lean['light']['tip_angle_deg']:.0f}°",
        f"a 30° lean needs {b['lean_torque_Nm']:.0f} N·m",
        f"The best takes {lean['heavy']['push_to_tip_N']:.0f} N",
        f"${round(carbon.price - thin.price, -1):.0f} more than the thin aluminium tube",
        f"to save {round((thin.g_per_m - carbon.g_per_m) * 1.318, -1):.0f} g",
    ):
        assert quote in PLAIN, quote


def test_quoted_numbers_about_the_radiator():
    """In the guide's last section and in the heat study."""
    study = (ROOT / "docs" / "THERMAL_RADIATOR.md").read_text(encoding="utf-8").replace("**", "")
    before = {v: weights.handling(weights.masses(v)) for v in weights.VARIANTS}
    after = {v: weights.handling(weights.with_radiator(v), "radiator") for v in weights.VARIANTS}
    gain = {v: after[v]["mass_kg"] - before[v]["mass_kg"] for v in weights.VARIANTS}
    old, new = weights.grip_height(), weights.grip_height(option="radiator")
    extra = weights.radiator_cost("balanced") - weights.cost("balanced")
    collar = ROWS["radiator_collar"]
    cheaper = weights.radiator_cost("balanced") - weights.radiator_cost("balanced", "al065")
    assert max(gain["balanced"], gain["heavy"]) < 0.04
    for page, quote in (
        (PLAIN, f"The Light build gains {round(1000 * gain['light'], -1):.0f} g"),
        (PLAIN, f"The grip drops from {old:.2f} to {new:.2f} m"),
        (PLAIN, f"aluminium below is ${cheaper:.0f} cheaper than carbon"),
        (study, f"gains {gain['light']:.2f} kg in the Light build"),
        (study, f"at {old:.2f} m, because the shaft beside it is warm"),
        (study, f"the grip moves to {new:.2f} m"),
        (study, f"the grip can go {round(1000 * (old - new), -1):.0f} mm lower"),
        (study, f"takes {after['balanced']['lean_torque_Nm']:.0f} N·m instead of "
                f"{before['balanced']['lean_torque_Nm']:.0f}"),
        (study, f"adds about ${round(extra, -1):.0f} to the Balanced build"),
        (study, f"{collar['mass_g']:.0f} g; estimated at ${collar['price_usd']:.0f}"),
    ):
        assert quote in page, quote


def test_legless_builds():
    for v in weights.VARIANTS:
        old, new = weights.handling(weights.masses(v)), weights.carrying(weights.legless(v))
        feet = sum(weights.masses(v)[r["id"]][0] for r in weights.used(v) if weights.is_foot(r))
        ferrule = sum(kg for kg, _ in weights.weighed(weights.LEGLESS).values())
        assert new["mass_kg"] == pytest.approx(old["mass_kg"] - feet + ferrule)
        assert new["grip_to_cg_m"] < 0.5 * old["grip_to_cg_m"]
        assert new["lean_torque_Nm"] < 0.5 * old["lean_torque_Nm"]
        home = weights.docked(v)
        assert home["mass_kg"] == pytest.approx(new["mass_kg"] + weights.dock()[0])
        assert home["push_to_tip_N"] > old["push_to_tip_N"] - 1.0
    # Nothing of the foot is left, and everything else is.
    gone = {r["id"] for r in weights.used("balanced") if weights.is_foot(r)}
    assert {"foot_hub", "foot_lid", "ballast_ring", "service_endcap", "charge_socket"} <= gone
    kept = set(weights.legless())
    assert not gone & kept and {"ferrule", "tip_ring", "contact_board"} <= kept


def test_quoted_numbers_about_the_legless_staff():
    page = PAGES["LEGLESS_STAFF.md"].replace("**", "")
    old, new = weights.handling(weights.masses("balanced")), weights.carrying(weights.legless())
    heavy, real = weights.carrying(weights.legless("heavy")), weights.carrying(weights.to_build())
    home, (staff, base) = weights.docked(), weights.legless_cost()
    for text, quote in (
        (page, f"{new['mass_kg']:.1f} kg instead of {old['mass_kg']:.1f} kg, balanced "
               f"{new['grip_to_cg_m']:.2f} m below the hand instead of {old['grip_to_cg_m']:.2f} m"),
        (page, f"at a 30° lean takes {new['lean_torque_Nm']:.0f} N·m instead of {old['lean_torque_Nm']:.0f}"),
        (page, f"it tips at {home['tip_angle_deg']:.0f}° and takes a push of {home['push_to_tip_N']:.0f} N"),
        (page, f"The base weighs {ROWS['dock_base']['mass_g'] / 1000:.1f} kg"),
        (page, f"the Heavy build weighs {heavy['mass_kg']:.1f} kg"),
        (page, f"The staff costs ${staff - weights.cost('balanced'):.0f} more"),
        (page, f"and the dock ${base:.0f}"),
        (page, f"The staff's own {new['mass_kg'] * 9.81:.0f} N of weight"),
        (page, f"Tape {real['mass_kg']:.1f} kg to a tube"), (page, f"with the balance point at {real['cg_m']:.2f} m"),
        (PLAIN, f"from {old['mass_kg']:.1f} to {new['mass_kg']:.1f} kg, for "
                f"${staff - weights.cost('balanced') + base:.0f} more with the dock"),
    ):
        assert quote in text, quote


def test_the_staff_to_order_falls_as_the_studied_one_does_and_stands_a_little_less_firmly():
    """Falls, knocks and the dock were worked out with the closed head. The open crown added weight at the top."""
    parts = weights.to_build().values()
    studied, built = balance.Body(), balance.Body(tuple((kg, z, 0.0) for kg, z in parts))
    assert built.rate == pytest.approx(studied.rate, rel=0.015)  # how fast a lean grows
    assert built.topple / studied.topple == pytest.approx(1.19, abs=0.02)  # but it pulls harder on a hand
    old, new = weights.docked(), balance.docked(built)
    page = PAGES["LEGLESS_STAFF.md"].replace("**", "")
    assert f"it weighs {built.mass:.1f} kg" in page
    assert f"it tips at {new['tip_angle_deg']:.0f}° instead of {old['tip_angle_deg']:.0f}°" in page
    assert f"takes the same push of {new['push_to_tip_N']:.0f} N" in page
    assert round(old["push_to_tip_N"]) == round(new["push_to_tip_N"])


def test_quoted_stability_in_the_architecture():
    page = PAGES["ARCHITECTURE.md"].replace("**", "")
    three, five = trades.tip_over(trades.MASSES, 0.20, feet=3), trades.tip_over(trades.MASSES, 0.28, feet=5)
    for got in (three, five):
        assert f"| {got['tip_angle_deg']:.0f}° | {got['push_to_tip_N']:.1f} N |" in page
    assert f"about {trades.shaft_mode_hz():.0f} Hz" in page
    assert f"total mass is {five['mass_kg']:.1f} kg with the centre of gravity at {five['cg_m']:.2f} m" in page
    home = weights.docked()
    assert f"home dock | {home['tip_angle_deg']:.0f}° | {home['push_to_tip_N']:.1f} N |" in page
    assert f"It weighs {weights.carrying(weights.legless())['mass_kg']:.1f} kg, ends in" in page
    staff, base = weights.legless_cost()
    assert f"in place of the foot add ${staff - weights.cost('balanced') + base:.0f}" in page


def test_fastener_list_covers_the_load_path():
    legless = " ".join(s.step for s in fasteners.LEGLESS_SCREWS).lower()
    assert "ferrule" in legless and "dock" in legless
    steps = " ".join(s.step for s in fasteners.SCREWS).lower()
    for joint in ("motor", "housing", "cradle", "lid", "cap", "shroud", "heat shoe"):
        assert joint in steps, joint
