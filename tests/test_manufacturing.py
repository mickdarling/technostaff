"""The shop packages: schedules and pages follow the CAD, and every fit does what it is there for."""
import csv
import math
import re
import xml.etree.ElementTree as ET
from pathlib import Path

import pytest

from cad import fasteners, weights
from cad.assembly import CROWN_OUT, dims
from cad.parts import BY_NAME
from manufacturing import __main__ as build
from manufacturing import pages, schedule
from manufacturing.schedule import (
    BY_PART,
    CROWN_MACHINED,
    CROWN_PRINTED,
    MACHINED,
    MANIFEST,
    PRINTED,
    SHAFT_PRINTED,
    TO_MACHINE,
    TO_PRINT,
    in_build,
    in_crown,
)
from runtime import bench

ROOT = Path(__file__).resolve().parent.parent
HERE = ROOT / "manufacturing"
D = dims("spine")
CNC = (HERE / "cnc_rfq_package.md").read_text(encoding="utf-8")
TUBE = (HERE / "cfrp_tube_and_galvanic_spec.md").read_text(encoding="utf-8")
PRINTS = (HERE / "3d_print_sls_package.md").read_text(encoding="utf-8")
OPTICS = (HERE / "optics_and_filter_spec.md").read_text(encoding="utf-8")
MANUAL = (ROOT / "docs" / "BUILD_AND_COMMISSIONING_MANUAL.md").read_text(encoding="utf-8")
WORDS = {n: w for n, w in enumerate("none one two three four five six seven eight nine ten eleven twelve thirteen "
                                    "fourteen fifteen sixteen seventeen eighteen nineteen twenty".split())}


# --- schedules ----------------------------------------------------------------------------------------------

@pytest.mark.parametrize("name", schedule.FILES)
def test_schedules_are_current(name):
    """If this fails, run: python3 -m manufacturing --write"""
    assert (HERE / name).read_text(encoding="utf-8") == build.text(name)


def test_tables_in_the_pages_are_current():
    """If this fails, run: python3 -m manufacturing --write"""
    assert not pages.stale()
    used = {name for p in pages.PAGES for name in re.findall(r"<!-- table: (.+?) -->", p.read_text(encoding="utf-8"))}
    assert used == set(pages.tables())


def test_nobody_is_asked_to_make_the_closed_head():
    """Its parts stand in two schedules of their own, and each part of either head in one schedule only."""
    found = {}
    for name in schedule.FILES:
        with (HERE / name).open(newline="", encoding="utf-8") as f:
            for row in csv.DictReader(f):
                assert found.setdefault(row["part_id"], name) == name
    closed = {k for k, name in found.items() if name.startswith("closed_head")}
    assert closed == set(CROWN_OUT) & {m.part for m in (*MACHINED, *PRINTED)} - {"filter_holder"}
    assert {m.part for m in TO_MACHINE} | {q.part for q in TO_PRINT} == set(found) - closed


def test_every_fabricated_part_is_in_one_schedule():
    cnc, prints = {m.part for m in MACHINED}, {q.part for q in PRINTED}
    assert not cnc & prints
    assert cnc | prints | {"spine_tube"} == set(in_build())  # the tube has a page of its own
    crown_cnc, crown_prints = {m.part for m in CROWN_MACHINED}, {q.part for q in CROWN_PRINTED}
    assert crown_cnc | crown_prints == set(in_crown()) and not set(in_crown()) & set(in_build())
    for name in cnc | crown_cnc:
        assert BY_NAME[name].process != "print", name
    for name in prints | crown_prints:
        assert BY_NAME[name].process == ("melt" if name == "crown_neck" else "print"), name


def test_rows_point_at_files_that_exist():
    for name in schedule.FILES:
        with (HERE / name).open(newline="", encoding="utf-8") as f:
            for row in csv.DictReader(f):
                for column in ("drawing", "model", "stl"):
                    assert column not in row or (ROOT / row[column]).exists(), row[column]
                assert float(row["mass_g_each"]) == MANIFEST[row["part_id"]]["mass_g"]


def test_stock_is_larger_than_the_part():
    """Bars are given in inches, plates and blocks in millimetres."""
    for m in (*MACHINED, *CROWN_MACHINED):
        size = sorted(MANIFEST[m.part]["size_mm"])
        numbers = m.stock.split(",", 1)[1]
        if "Ø" in numbers:
            text = re.search(r"Ø([\d./]+) in", numbers)[1]
            whole = sum(float(a) / float(b or 1) for a, b in re.findall(r"([\d.]+)(?:/(\d+))?", text))
            x, y, _ = MANIFEST[m.part]["size_mm"]  # turned parts stand on their axis
            assert 25.4 * whole >= (x if abs(x - y) < 0.1 else math.hypot(x, y)) - 1e-6, m.part
        elif "×" in numbers:
            raw = sorted(float(v) for v in re.findall(r"[\d.]+", numbers))
            assert all(a >= b for a, b in zip(raw, size, strict=True)), (m.part, raw, size)


# --- fits ------------------------------------------------------------------------------------------------------

def test_limits_are_the_standard_ones():
    assert schedule.limits("g6", 40) == pytest.approx((39.975, 39.991))
    assert schedule.limits("g6", 8) == pytest.approx((7.986, 7.995))
    assert schedule.limits("H7", 2) == pytest.approx((2.0, 2.010))


def test_bearings_slide_on_and_pins_locate():
    low, top = BY_PART["spindle"].features[:2]
    for seat, bearing in ((low, 40), (top, 45)):
        assert bearing - seat.high > 0  # it goes on by hand; an ordinary bore is up to 0.012 small
        assert bearing - seat.low <= 0.025 + 1e-9
    journal = BY_PART["trunnion_pin"].features[0]
    assert 8 - journal.high == pytest.approx(0.005) and 8 - journal.low == pytest.approx(0.014)


def test_the_collar_passes_the_tube_and_leaves_glue():
    collar, blade_slot = BY_PART["thermal_spine_collar"].features[:2]
    gap = (D["carbon_id"] - collar.high) / 2, (D["carbon_id"] - collar.low) / 2
    assert 0.1 < gap[0] < gap[1] < 0.2  # beads of 0.1 mm have to fit
    grown = BY_PART["spine_blade"].features[0].high + schedule.HARDCOAT_UM / 1000
    assert grown < blade_slot.low + schedule.HARDCOAT_UM / 1000
    assert blade_slot.low - schedule.HARDCOAT_UM / 1000 >= grown  # both coated, the foot still goes in
    # The hard coat would spoil a bearing seat.
    spindle = BY_PART["spindle"].features[0]
    assert schedule.HARDCOAT_UM / 1000 > 2 * (spindle.high - spindle.low)


def test_the_staff_goes_into_its_dock_for_any_tube_the_seller_may_send():
    bore = BY_PART["dock_socket"].features[0]
    assert bore.low == pytest.approx(D["tube_od"] + 0.7)
    assert "largest outside plus 0.7" in CNC
    assert "Measure" in CNC and "after the carbon tube has been measured" == BY_PART["dock_socket"].order


# --- the pages -------------------------------------------------------------------------------------------------

def test_counts_in_the_prose():
    pieces = sum(pages.pieces(m.part) for m in TO_MACHINE)
    assert f"{WORDS[len(TO_MACHINE)].capitalize()} different parts, {pieces} pieces with spares" in CNC
    prints = sum(BY_NAME[q.part].qty for q in TO_PRINT)
    assert f"**{WORDS[len(TO_PRINT)].capitalize()} different parts, {WORDS[prints]} pieces.**" in PRINTS
    service = [q for q in TO_PRINT if q.process.startswith("MJF")]
    assert f"{WORDS[len(service)].capitalize()} of them go to a service" in PRINTS
    lighter = sum((MANIFEST[q.part]["mass_g"] - MANIFEST[q.part]["volume_cm3"] * 1.01) * BY_NAME[q.part].qty
                  for q in service)
    assert f"{lighter:.0f} g less for the {WORDS[len(service)]} parts" in PRINTS
    ring = MANIFEST["camera_ring"]
    assert ring["volume_cm3"] * 1.01 - ring["mass_g"] == pytest.approx(30, abs=5)


def test_lots_hold_every_part_once():
    parts = [p for _, _, group, _ in pages.LOTS for p in group]
    assert sorted(parts) == sorted(m.part for m in TO_MACHINE)
    beside = {"with the collars, as one anodising lot", "with the other fins, from one sheet", "with the cradle"}
    for _, _, group, when in pages.LOTS:
        assert len({BY_PART[p].order for p in group} - beside) == 1, when


def test_inserts_match_the_screws():
    wanted = sum(int(re.match(r"(\d+) ×", q.insert)[1]) for q in TO_PRINT if q.insert != "none")
    table = PRINTS.split("<!-- inserts -->")[1].split("<!-- end -->")[0]
    assert sum(int(row.split("|")[3]) for row in table.strip().splitlines()[2:]) == wanted
    used = sum(fasteners.count(s, dims("crown")) for s in fasteners.CROWN_SCREWS if s.into == "heat-set insert")
    assert used == wanted


def test_the_crown_is_made_as_it_is_drawn():
    """Threads, inserts and sizes of the schedule, counted again in the screws and measured in the solids."""
    d, (cradle, deck, *fins) = dims("crown"), CROWN_MACHINED
    into = {}
    for s in fasteners.CROWN_SCREWS[1:]:  # the first step goes into the camera ring's own inserts
        into[s.into, s.size.split()[0]] = into.get((s.into, s.size.split()[0]), 0) + fasteners.count(s, d)
    inserts = {q.part: int(q.insert.split()[0]) for q in CROWN_PRINTED if q.insert != "none"}
    assert inserts == {"crown_hub": 8} and into["heat-set insert", "M3"] == 8
    neck = CROWN_PRINTED[0]
    assert neck.part == "crown_neck" and "printed in metal" in neck.process and "tap 16 × M3" in neck.ream
    assert "4 × M2.5" in cradle.threads and into["tapped 6061", "M2.5"] == 4
    assert "4 × M3" in cradle.threads and "16 × M3" in deck.threads and into["tapped 6061", "M3"] == 4 + 4 + 16
    flange, wall = cradle.features[3], cradle.features[2]
    assert flange.high == pytest.approx(MANIFEST["crown_cradle"]["size_mm"][0])
    assert wall.low == pytest.approx(D["mod_wid"] + 0.2)  # the projector slides in between
    assert flange.high < d["oc_neck_od"] - 2 * d["oc_neck_wall"]  # and the flange into the neck
    assert deck.features[0].nominal == MANIFEST["crown_deck"]["size_mm"][0]
    assert [f.part for f in fins] == ["crown_fin", "crown_cable_fin"]
    for fin in fins:
        sheet, _, height = fin.features
        assert sheet.high < MANIFEST[fin.part]["size_mm"][2] + 0.1  # what the ears of the neck leave room for
        assert height.nominal == pytest.approx(d["tilt_z"] + d["oc_floor"] - d["oc_foot_z"])
    assert "Eight different prints, seven of plastic" in PRINTS
    assert len(CROWN_PRINTED) == 8 and len(SHAFT_PRINTED) == 7


def test_holes_in_the_tube_are_where_the_parts_are():
    assert f"Cut length {D['tube_top_z'] - D['tube_z']:,.0f} mm" in TUBE
    for text, z in (("887", D["key_z"]), ("1265", D["stop_z"]), ("12 |", D["ferrule_screw_z"])):
        assert z - D["tube_z"] == float(text.strip(" |")), text
    assert "sixteen slots, ten holes" in TUBE and 2 * D["sp_n"] == 16


def test_optics_follow_the_eye_safety_model():
    assert pages.ratio(0.5, 0.6) < 0.8 and pages.ratio(0.4, 0.6) > 0.9 > pages.ratio(0.4, 0.8)
    assert "| **OD 0.5** |" in OPTICS and "Passes, with nothing to spare" in OPTICS
    # The opening's error: twice the error in its diameter.
    assert "0.05 mm changes the reading by 1.4%" in OPTICS and 2 * 0.05 / 7 == pytest.approx(0.014, abs=0.0005)
    watts = 0.153 * (1 - 10 ** -0.5)
    assert f"absorbs about {watts:.1f} W" in OPTICS
    assert f"{D['mod_pivot_end']:.1f} mm below the module's exit edge" in OPTICS
    assert f"{D['filter_t']:.1f} mm thick" in OPTICS and D["filter_t"] == 2.0


def test_the_manual_has_a_class_2_gate_before_anyone_steps_in():
    gate, people = MANUAL.index("Class 2 gate. Measure"), MANUAL.index("Then one person, who knows")
    assert gate < people and "nobody uses the staff" in MANUAL
    assert "32 faults" in MANUAL
    assert f"{8 * 71} g" in MANUAL and next(r["mass_g"] for r in weights.bom() if r["id"] == "cell") == 71
    for stage in range(5):
        assert f"## Stage {stage}:" in MANUAL


def test_the_bench_marks_follow_the_parts_list():
    """The runtime does not read the CAD, so its marks for weight and balance are checked here."""
    parts = weights.to_build().values()
    kg = sum(m for m, _ in parts)
    height = sum(m * z for m, z in parts) / kg
    scale, balance, dummy = (bench.BY_ID[k] for k in ("M5", "M6", "R18"))
    assert 1.02 * kg < scale.most < 1.05 * kg and f"calculated: {kg:.2f} kg" == scale.why
    assert balance.least + 0.03 < height < balance.most - 0.03 and f"calculated: {height:.2f} m" == balance.why
    assert f"A {kg:.1f} kg dummy that balances {height:.2f} m" in dummy.do


@pytest.mark.parametrize("name", sorted(in_build()))
def test_drawings_are_readable(name):
    ET.parse(ROOT / "cad" / "drawings" / f"{name}.svg")
