"""The small, medium and large carts of the living-room demo: do they add up, and do they fit the program?"""

import csv
import re
from decimal import Decimal
from pathlib import Path

import pytest

from mapping.webcam_eye_tracker import TRACKERS
from procurement import master, orders, pages, tiers
from runtime.demo_rig import TIERS, DemoRig

ROOT = Path(__file__).resolve().parent.parent
PAGE = (ROOT / "procurement" / "TIERS_SML.md").read_text()
SIX = tiers.CATEGORIES[:6]
ITEMS = tiers.items()


def cart(size):
    with (ROOT / "procurement" / "orders" / f"demo_tier_{size}.csv").open(newline="", encoding="utf-8") as f:
        return list(csv.DictReader(f))


def needed(size):
    return {k for k, _, need in tiers.CARTS[size] if need == "cart"}


# --- the sheets, read as plain CSV -----------------------------------------------------------------------------

@pytest.mark.parametrize("size", tiers.SIZES)
def test_every_line_can_be_ordered(size):
    rows = cart(size)
    assert len(rows) == len(tiers.CARTS[size]) - sum(k == "own" for k, _, _ in tiers.CARTS[size])
    for r in rows:
        for head in ("Vendor", "Vendor SKU", "Description", "Manufacturer", "MPN", "Price seen", "Stock"):
            assert r[head].strip(), (r["Description"], head)
        assert r["URL"].startswith("https://") and " " not in r["URL"]
        assert Decimal(r["Extended USD"]) == int(r["Order units"]) * Decimal(r["Unit USD"]) > 0
        assert r["Need"] in tiers.NEEDS.values() and r["Checked"] == tiers.CHECKED


@pytest.mark.parametrize("size, total", [("small", "807"), ("medium", "1,627"), ("large", "8,384")])
def test_the_sums(size, total):
    rows = [r for r in cart(size) if r["Need"] == "needed"]
    assert f"{sum(Decimal(r['Extended USD']) for r in rows):,.0f}" == total
    assert f"${total}" in PAGE.split("<!-- table")[0]


@pytest.mark.parametrize("size", tiers.SIZES)
def test_each_sellers_lines_stand_together(size):
    for need in tiers.NEEDS.values():
        sellers = [r["Vendor"] for r in cart(size) if r["Need"] == need]
        assert sellers == sorted(sellers)
    needs = [r["Need"] for r in cart(size)]
    assert needs == sorted(needs)  # "needed" before "optional"


def test_the_staffs_own_sheets_are_untouched():
    """The demo's carts must not slip into the sums of the staff's three waves."""
    assert {p.name for p in orders.files() if p.parent == orders.OUT} == {
        "README.md", *(f"demo_tier_{s}.csv" for s in tiers.SIZES)}
    assert not orders.stale() and not pages.stale()


# --- the page ----------------------------------------------------------------------------------------------------

def test_every_dear_category_is_compared_in_three_sizes():
    blocks = dict(re.findall(r"<!-- table: (demo .+?) -->\n(.*?)<!-- end -->", PAGE, re.S))
    assert set(blocks) == set(tiers.tables()) and len(blocks) == len(SIX) + 1
    for name, block in blocks.items():
        rows = block.strip().splitlines()
        assert rows[0] == "| | **Small** | **Medium** | **Large** |"
        assert all(r.count("|") == 5 for r in rows), name
        if name != "demo totals":
            assert {"Price", "Against it"} <= {r.split("|")[1].strip() for r in rows}


def test_the_numbers_in_the_text():
    both = tiers.cost("small") + tiers.cost("medium")
    assert f"costs ${both:,.0f} at most" in PAGE
    assert f"${tiers.steered_cost():,.0f} mirror kit" in PAGE and f"plus ${tiers.steered_cost():,.0f} for the" in PAGE
    assert round(ITEMS["pan_tilt"].price / tiers.steered_cost()) == 12
    fan = next(x for x in master.lines() if x.part_id == "gen2_projector")
    assert f"Three LG CineBeam Q, ${fan.quantity * fan.unit_usd:,.0f}" in PAGE and fan.quantity == 3
    together = next(row for row in pages.tables()["waves"].splitlines() if "**Together**" in row)
    total = re.findall(r"\*\*([\d,]+)\*\*", together)[4]  # staff, test gear, shipping, reserve, and then the budget
    assert f"(ORDERING_PLAYBOOK.md): ${total}, and" in PAGE
    assert f"seen on {tiers.CHECKED}" in PAGE
    playbook = (ROOT / "procurement" / "ORDERING_PLAYBOOK.md").read_text()
    assert f"needs no staff: ${tiers.cost('small'):,.0f}, a webcam" in playbook


def test_what_the_page_says_was_only_searched_was_only_searched():
    assert all(ITEMS[k].basis == "search" for k in ("hd146x", "c920x", "gpu_pc"))
    assert all("January 4" in x.stock for x in ITEMS.values() if x.vendor == "ROBOTIS US")
    assert "backorder" in ITEMS["b0332_eyes"].stock


# --- the carts and the program ---------------------------------------------------------------------------------

@pytest.mark.parametrize("size, projector, room, eyes", [
    ("small", "hd146x", "c920x", "c922"), ("medium", "gt2400hdr", "b0332_room", "b0332_eyes"),
    ("large", "titan", "d455_room", "d455_eyes")])
def test_the_program_knows_what_is_on_the_cart(size, projector, room, eyes):
    tier, on = TIERS[size], {k for k, _, _ in tiers.CARTS[size]}
    assert {projector, room, eyes} <= on and {projector, eyes} <= needed(size)
    x = ITEMS[projector]
    assert tier.projector.name == f"{x.maker} {x.mpn}"
    assert f"{tier.projector.throw:g}" in x.name and f"{tier.projector.lumens:,.0f} lm" in x.name
    assert f"{tier.projector.width} × {tier.projector.height}" in tiers.tables()["demo projector"]
    assert ITEMS[room].maker in tier.room_camera.name
    assert f"{1e3 * TRACKERS[tier.tracker].late:.0f} ms" in tiers.tables()["demo eye camera"]


def test_the_small_cart_needs_no_eye_tracker_and_no_new_computer():
    on = needed("small")
    assert "own" in on and not on & {"d455_eyes", "vive", "gpu_pc", "mac_mini"}
    assert not TRACKERS[TIERS["small"].tracker].guards
    assert not any(ITEMS[k].category == "Pan-tilt mount" for k in on)


@pytest.mark.parametrize("size", ["small", "medium"])
def test_the_stand_puts_the_lens_where_the_starting_values_want_it(size):
    low, high = map(float, re.search(r"([\d.]+) to ([\d.]+) m high", ITEMS["stand"].name).groups())
    lens = TIERS[size].mark + DemoRig.for_tier(size).lens[2]
    assert low < lens - 0.05 < high  # the lens sits a few centimetres above the tray
    assert "stand" in needed(size) and "stand" not in needed("large")


@pytest.mark.parametrize("size", tiers.SIZES)
def test_the_usb_cable_reaches_from_the_projector_to_the_eye_camera(size):
    """The computer stands by the projector. The cable runs along the floor, down one side and up the other."""
    rig = DemoRig.for_tier(size)
    lens, eyes = rig.lens, rig.eye_camera["at"]
    assert abs(lens[0] - eyes[0]) + abs(lens[1] - eyes[1]) + 2 * (TIERS[size].mark + eyes[2]) < 5.0
    assert {"hdmi", "usb_long"} <= needed(size)


def test_borrowed_lines_cost_what_the_staffs_list_says():
    lines = {x.part_id: x for x in master.lines()}
    for k in ("stop_button", "relay", "power_meter"):
        assert (ITEMS[k].price, ITEMS[k].sku) == (lines[k].unit_usd, lines[k].vendor_sku or lines[k].mpn)
        assert "buy it once" in ITEMS[k].note


@pytest.mark.parametrize("size", tiers.SIZES)
def test_something_stops_the_light_in_every_size(size):
    assert "foam" in needed(size) and (size == "small" or "paddle" in needed(size))
    assert (size == "large") == ({"stop_button", "relay"} <= needed(size)) == TIERS[size].interlock


def test_nothing_is_priced_twice_or_forgotten():
    assert {k for rows in tiers.CARTS.values() for k, _, _ in rows} == set(ITEMS)
    for rows in tiers.CARTS.values():
        keys = [k for k, _, _ in rows]
        assert len(keys) == len(set(keys))
    assert {x.category for x in ITEMS.values()} == set(tiers.CATEGORIES)
