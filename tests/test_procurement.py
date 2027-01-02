"""The shopping list agrees with the design, adds up to the cent, and can be ordered from."""

import csv
import re
import subprocess
import sys
from collections import Counter
from dataclasses import replace
from decimal import Decimal
from pathlib import Path

import pytest

from cad import weights
from procurement import crown, master, orders, pages, reconcile
from procurement.master import WAVES

ROOT = Path(__file__).resolve().parent.parent
LINES = {x.part_id: x for x in master.listed()}  # with the closed head's own
ORDERED = {x.part_id: x for x in master.lines()}
PLAYBOOK = (ROOT / "procurement" / "ORDERING_PLAYBOOK.md").read_text(encoding="utf-8")
FLAT = PLAYBOOK.replace("**", "")
SHEETS = sorted((ROOT / "procurement" / "orders").glob("wave*/*.csv"))
CROWN = {x.part_id: x for x in master.crown()}


# --- the checks themselves ---------------------------------------------------------------------

@pytest.mark.parametrize("name", reconcile.CHECKS)
def test_the_list_agrees_with_the_design(name):
    """If this fails, run: python3 -m procurement --write"""
    assert reconcile.CHECKS[name]() == []


@pytest.fixture
def changed(monkeypatch):
    """Puts another list in place of the real one: the checks have to notice."""
    def put(**new):
        lines = tuple(replace(x, **new.get(x.part_id, {})) for x in LINES.values()
                      if new.get(x.part_id, {}) is not None)
        monkeypatch.setattr(master, "listed", lambda: lines)
    yield put


@pytest.mark.parametrize("check, new, word", [
    ("no orphan parts", {"mirror": None}, "mirror: in the staff"),
    ("no orphan parts", {"mirror": {"design_id": "disco_ball"}}, "disco_ball: on the shopping list"),
    ("dollars, to the cent", {"mirror": {"unit_usd": Decimal("55.01")}}, "mirror: $55.01"),
    ("grams, exactly", {"mirror": {"mass_g_each": Decimal("42.5")}}, "mirror: 42.5 g"),
    ("fabricated parts", {"battery_sled": {"quantity": Decimal(1)}}, "battery_sled: 1"),
    ("fabricated parts", {"ferrule": {"unit_usd": Decimal(71)}}, "ferrule: price"),
    ("screws and inserts", {"m3x10_csk": {"quantity": Decimal(7)}}, "m3x10_csk: 8 in the staff, 7"),
    ("wire and plugs", {"gh_hsg_4": {"quantity": Decimal(22)}}, "gh_hsg_4: 15"),
    ("wire and plugs", {"wire_26": {"quantity": Decimal(12)}}, "wire_26: 12.23"),
    ("board components", {"relay": {"quantity": Decimal(2)}}, "relay: 1 in the board tables, 2"),
    ("bench rig", {"goggles": {"wave": 3}}, "goggles: needed for test R1"),
    ("bench rig", {"projector": {"wave": 3}}, "projector: the bench rig needs 1"),
    ("Gen 2 cost", {"gen2_projector": {"quantity": Decimal(2)}}, "the study says"),
    ("order sheets and tables", {"trunnion_pin": {"spares": Decimal(3)}}, "do not add up"),
])
def test_a_mistake_in_the_list_is_found(changed, check, new, word):
    changed(**new)
    assert any(word in b for b in reconcile.CHECKS[check]()), word


@pytest.mark.parametrize("check, new, word", [
    ("no orphan parts", {"crown_neck": None}, "crown_neck: in the staff, but not"),
    ("dollars, to the cent", {"crown_deck": {"unit_usd": Decimal(71)}}, "crown_deck: $71"),
    ("grams, exactly", {"ribbon_20_short": {"mass_g_each": Decimal(9)}}, "crown_cables: 31 g"),
    ("fabricated parts", {"crown_fin": {"quantity": Decimal(4)}}, "crown_fin: 4"),
    ("fabricated parts", {"crown_cable_fin": {"spares": Decimal(0)}}, "crown_cable_fin: price or spares"),
    ("open crown", {"m3x16_pan": {"quantity": Decimal(4)}}, "m3x16_pan: 8 in the crown, 4"),
    ("open crown", {"m2p5x8_shcs": None}, "m2p5x8_shcs: on neither list"),
    ("order sheets and tables", {"crown_mirror": {"spares": Decimal(1)}}, "do not add up"),
])
def test_a_mistake_in_the_crowns_list_is_found(monkeypatch, check, new, word):
    lines = tuple(replace(x, **new.get(k, {})) for k, x in CROWN.items() if new.get(k, {}) is not None)
    monkeypatch.setattr(master, "crown", lambda: lines)
    assert any(word in b for b in reconcile.CHECKS[check]()), word


def test_the_open_crown_is_what_gets_ordered():
    """And nothing that only the closed head needs, on any sheet of the waves."""
    assert set(CROWN) <= set(ORDERED) and not set(master.CLOSED_HEAD) & set(ORDERED)
    assert set(ORDERED) | set(master.CLOSED_HEAD) == set(LINES) | set(CROWN)
    for sheet in SHEETS:
        assert not {x.part_id for x in orders.read(sheet)} & set(master.CLOSED_HEAD), sheet
    ribbon, both = ORDERED["ribbon_20"], LINES["ribbon_20"]  # one goes up a fin, the others are spares
    assert ribbon.quantity == 1 and ribbon.order_units == both.order_units == 3


def test_what_the_crown_leaves_out_is_what_it_replaces(monkeypatch):
    short = {k: v for k, v in master.CLOSED_HEAD.items() if k != "spindle"}
    monkeypatch.setattr(master, "CLOSED_HEAD", short | {"projector": "a mistake"})
    assert crown.replaced() == ["projector: left out, but still needed",
                                "spindle: the crown replaces it, but it is still ordered"]


def test_packs_that_are_too_small_for_both_are_found(changed):
    """The pack of 25 small screws would not have been enough: 16 in the collar and 12 for cameras."""
    pack = LINES["m2x6_selftap"]
    assert pack.quantity + CROWN["m2x6_more"].quantity > pack.order_units * pack.pack
    changed(insert_m3={"pack": Decimal(18)})
    assert any("insert_m3: the packs" in b for b in reconcile.still_crown())


def test_the_script_runs_by_itself():
    """As written in the playbook, and from another folder."""
    for command in (["-m", "procurement"], [str(ROOT / "procurement" / "reconcile.py")]):
        got = subprocess.run([sys.executable, *command], cwd=ROOT, capture_output=True, text=True, timeout=600)
        assert got.returncode == 0, got.stdout + got.stderr
        assert "FAIL" not in got.stdout and f"{len(ORDERED)} lines" in got.stdout


# --- sums, worked out again from the files alone -------------------------------------------------

def test_sheets_and_list_have_the_same_dollars_and_grams():
    """Read as plain CSV, without any of the package's own code."""
    whole = []
    for name in ("master_bom.csv", "crown_bom.csv"):
        with (ROOT / "procurement" / name).open(newline="", encoding="utf-8") as f:
            whole += [r for r in csv.DictReader(f) if r["part_id"] not in master.CLOSED_HEAD]
    next(r for r in whole if r["part_id"] == "ribbon_20")["quantity"] = "1"
    dollars, grams, seen = Decimal(), Decimal(), Counter()
    for sheet in SHEETS:
        with sheet.open(newline="", encoding="utf-8") as f:
            for r in csv.DictReader(f):
                dollars += Decimal(r["Extended USD"])
                grams += Decimal(r["Quantity"]) * Decimal(r["Mass g each"])
                seen[r["Part ID"]] += 1
    assert dollars == sum(Decimal(r["extended_usd"]) for r in whole)
    assert grams == sum(Decimal(r["quantity"]) * Decimal(r["mass_g_each"]) for r in whole)
    assert seen == Counter(r["part_id"] for r in whole) and max(seen.values()) == 1


def test_the_parts_list_costs_what_the_shopping_list_says_without_spares():
    with weights.BOM.open(newline="", encoding="utf-8") as f:
        docs = {r["id"]: r for r in csv.DictReader(f)}
    counts = weights.closed_order()
    listed = sum(Decimal(docs[k]["price_usd"]) * n for k, n in counts.items())
    assert listed == sum(x.build_usd for x in LINES.values() if x.need == "staff")
    ours, theirs = weights.crown_prices()
    ordered = sum(x.build_usd for x in ORDERED.values() if x.need == "staff" and x.part_id not in crown.STAYS)
    assert float(ordered) == pytest.approx(float(listed) + ours - theirs, abs=1e-6)
    legs = weights.legless_cost()
    assert float(listed) == pytest.approx(
        weights.spine_cost() + legs[0] + legs[1] - weights.cost("balanced"), abs=1e-6)


def test_the_staff_weighs_the_same_in_both_lists():
    dock = {r["id"] for r in weights.marked(weights.DOCK)}
    for lines, staff in ((ORDERED, weights.to_build()), (LINES, weights.closed_head())):
        bench_only = crown.STAYS if lines is ORDERED else ()
        grams = sum(x.build_g for k, x in lines.items()
                    if x.design_id and x.design_id not in dock and k not in bench_only)
        assert float(grams) == pytest.approx(1000 * sum(kg for kg, _ in staff.values()), abs=1e-6)
    assert float(reconcile.dock_grams()) == pytest.approx(1000 * weights.dock()[0], abs=1e-6)


# --- what makes a sheet fit to order from ---------------------------------------------------------

REQUIRED = {"Part ID", "Description", "Manufacturer", "MPN", "Vendor SKU", "Vendor", "Quantity", "Spares qty",
            "Unit USD", "Extended USD", "Order wave", "Estimated lead time", "Shipping and hazmat notes",
            "Substitute or second source"}


@pytest.mark.parametrize("sheet", SHEETS, ids=lambda p: f"{p.parent.name}/{p.stem}")
def test_every_sheet_is_complete(sheet):
    with sheet.open(newline="", encoding="utf-8") as f:
        rows = list(csv.DictReader(f))
    assert rows and REQUIRED <= set(rows[0])
    page = sheet.with_suffix(".md").read_text(encoding="utf-8")
    assert "Nothing on this sheet has been ordered" in page
    for r in rows:
        assert r["Order wave"] == sheet.parent.name.removeprefix("wave"), r["Part ID"]
        assert f"`{r['Part ID']}`" in page and r["Substitute or second source"]
        units = Decimal(r["Order units"])
        assert units * Decimal(r["Pack"]) >= Decimal(r["Quantity"]) + Decimal(r["Spares qty"])
        assert units * Decimal(r["Unit USD"]) == Decimal(r["Extended USD"])


def test_links_in_the_sheets_lead_somewhere():
    for page in [orders.OUT / "README.md", crown.FOLDER / "README.md",
                 *(p.with_suffix(".md") for p in SHEETS)]:
        for target in re.findall(r"\]\(([^)\s]+)\)", page.read_text(encoding="utf-8")):
            if not target.startswith("http"):
                assert (page.parent / target.partition("#")[0]).exists(), f"{page.name}: {target}"


def test_dangerous_goods_say_so():
    assert "UN3480" in LINES["cells"].ship_notes and "ground" in LINES["cells"].ship_notes.lower()
    assert "2877" in LINES["projector"].ship_notes
    assert "ground" in LINES["isopropyl"].ship_notes
    table = pages.careful()
    for part in ("cells", "projector", "isopropyl", "gen2_battery"):
        assert LINES[part].description in table


def test_the_safety_gear_comes_first():
    """Nobody may be able to switch the laser on before the goggles, the filter and the meter are there."""
    for part in ("goggles", "nd_filter", "power_meter", "beam_stop", "laser_sign", "stop_button", "aperture_7mm"):
        assert LINES[part].wave == 1, part
    assert LINES["nd_filter"].spares >= 1 and LINES["relay"].spares >= 1


def test_gen_2_is_never_mixed_with_an_order():
    for x in LINES.values():
        assert (x.wave == 4) == x.part_id.startswith("gen2_")
    assert not orders.due(master.pick(4))
    assert "Do not release" in PLAYBOOK.split("## Wave 4")[1].split("\n## ")[0]


# --- the playbook --------------------------------------------------------------------------------

def test_quoted_numbers_in_the_playbook():
    budgets = {w: pages.allowance(w)[2] for w in (1, 2, 3)}
    two = LINES["dummy_staff"].extended_usd
    for quote in (
        f"spend about ${round(int(budgets[1]), -3):,} on wave 1",
        f"release waves 2 and 3, about ${round(int(budgets[2] + budgets[3]), -2):,} more",
        f"two tests for ${two:.0f}",
        f"Could save most of ${LINES['power_meter'].unit_usd:.0f}",
        f"It is ${LINES['ring_cameras'].unit_usd:.0f}",
        f"about ${pages.tens(master.total(master.pick(4))):,} for three 4K projectors",
        f"The first ${LINES['gen2_projector'].unit_usd:.0f} of it",
        f"is a guess of {100 * pages.SHIPPING:.0f}%",
        f"*Reserve* is {100 * pages.RESERVE[1]:.0f}% for wave 1 and {100 * pages.RESERVE[2]:.0f}% for the others",
        f"base is {LINES['dock_base'].mass_g_each / 1000:.1f} kg of steel",
    ):
        assert quote in FLAT, quote
    share = LINES["power_meter"].extended_usd / master.total(orders.due(master.pick(1)))
    assert "The meter is a third of this wave" in FLAT and Decimal("0.3") < share < Decimal("0.4")


def test_the_choice_of_head_is_priced():
    """From the two lists alone."""
    theirs = sum(LINES[k].extended_usd for k in master.CLOSED_HEAD)
    ours = sum(x.extended_usd for x in CROWN.values())
    closed = sum(x.extended_usd for x in LINES.values() if x.wave < 4 and x.need in ("staff", "test"))
    for text in (f"| {theirs:,.2f} |", f"| −{ours:,.2f} |", f"**{closed - theirs + ours:,.2f}**", f"| {closed:,.2f} |",
                 f"nobody has quoted for it: ${CROWN['crown_neck'].unit_usd:.0f} here"):
        assert text in PLAYBOOK, text
    page = (crown.FOLDER / "README.md").read_text(encoding="utf-8")
    assert "Order one head, not both" in page and all(LINES[k].description in page for k in master.CLOSED_HEAD)
    assert orders.read(crown.FOLDER / "closed_head.csv") == master.closed_head()
    assert set(orders.HOW) <= {x.vendor for x in ORDERED.values()}


def test_the_playbook_has_a_section_for_every_wave():
    for wave in WAVES:
        assert re.search(rf"^## Wave {wave}\b", PLAYBOOK, re.M)


@pytest.mark.parametrize("text, days", [("1-17 weeks", (7, 119)), ("2 days", (2, 2)), ("1 week", (7, 7))])
def test_lead_times_are_read(text, days):
    assert replace(LINES["mirror"], lead_time=text).lead_days == days


def test_cents_are_never_rounded_away():
    with pytest.raises(ValueError):
        master.usd(Decimal("1.005"))
    assert master.usd(Decimal("1.5")) == "1.50"
