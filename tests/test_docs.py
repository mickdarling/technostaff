"""The architecture document must agree with the code and with its own arithmetic."""

import json
import re
from pathlib import Path

import pytest

from sim import holodeck_tables, trades
from sim.demo import rounded

ROOT = Path(__file__).resolve().parent.parent
DOC = (ROOT / "docs" / "ARCHITECTURE.md").read_text()
REPORT = json.loads((ROOT / "docs" / "figures" / "report.json").read_text())


PAGES = ["README.md", "CONCEPT.md", "docs/ARCHITECTURE.md", "docs/BOM_AND_WEIGHTS.md", "docs/DRAWINGS.md",
         "docs/HOLODECK_HIRES.md", "docs/EYE_SAFE_ANTIMAP.md"]


def anchors(text):
    return {re.sub(r"[^\w\- ]", "", h.lower()).strip().replace(" ", "-")
            for h in re.findall(r"^#+ (.+)$", text, re.M)}


@pytest.mark.parametrize("name", PAGES)
def test_relative_links_resolve(name):
    page = ROOT / name
    text = page.read_text()
    for target in re.findall(r"\]\(([^)\s]+)\)", text):
        if target.startswith("#"):
            assert target[1:] in anchors(text), target
        elif not target.startswith("http"):
            path, _, part = target.partition("#")
            assert (page.parent / path).exists(), target
            assert not part or part in anchors((page.parent / path).read_text()), target


@pytest.mark.parametrize("phase, contingency", [("Phase 0", 1.15), ("Phase 1", 1.20)])
def test_bill_of_materials_adds_up(phase, contingency):
    section = DOC.split(f"### {phase}")[1].split("\n### ")[0]
    rows = [[c.strip(" *") for c in line.strip("|").split("|")]
            for line in section.splitlines() if line.startswith("|")]
    costs = [int(r[2].replace(",", "")) for r in rows[2:] if r[1] and r[2].replace(",", "").isdigit()]
    total = next(int(r[2].replace(",", "")) for r in rows if r[0] == "Total")
    padded = next(int(r[2].replace(",", "")) for r in rows if "contingency" in r[0])
    assert sum(costs) == total
    assert padded == pytest.approx(total * contingency, abs=5)


HOLODECK = json.loads((ROOT / "docs" / "figures" / "holodeck.json").read_text())


@pytest.mark.parametrize("name, table, lines", [
    pytest.param(name, table, lines, id=f"{name}: {table}")
    for name, tables in holodeck_tables.all_tables(HOLODECK).items() for table, lines in tables.items()])
def test_holodeck_tables_match_the_model(name, table, lines):
    page = (ROOT / "docs" / name).read_text()
    assert "\n".join(lines) in page, f"paste the output of: python3 -m sim holodeck --tables ({table})"


def test_holodeck_prose_matches_the_model():
    optics, antimap, study = HOLODECK["optics"], HOLODECK["antimap"], HOLODECK["study"]
    hires = (ROOT / "docs" / "HOLODECK_HIRES.md").read_text()
    antimap_page = (ROOT / "docs" / "EYE_SAFE_ANTIMAP.md").read_text()
    staff = optics["gen2_staff"]["gen2"]
    best = optics["options"]["a_4k"]
    longest = antimap["longest_loop_for_separate_keyholes_ms"]
    for quote in (
        f"| Total | 6.7 kg | {staff['mass_kg']:.1f} kg |",
        f"**{best['effective_ppd_3m']:.0f} pixels per degree**",
        f"**{best['effective_megapixels']:.1f} megapixels**",
        f"{best['crown_mm']:.0f} mm across",
    ):
        assert quote in hires, quote
    for quote in (
        f"**{antimap['years_of_testing_for_level_d']:.0f} years**",
        f"needs a {study['radius_for_99.9_percent_mm']['Bought parts, 4K at 60 Hz']:.0f} mm mask",
        f"under {longest['1 m/s']:.0f} ms** for someone moving at 1 m/s, {longest['1.4 m/s']:.0f} ms at a walk, "
        f"{longest['2.5 m/s']:.0f} ms at 2.5 m/s and {longest['6 m/s']:.0f} ms at a run",
    ):
        assert quote in antimap_page, quote


def test_committed_report_matches_the_code():
    assert REPORT["trades"] == json.loads(json.dumps(rounded(trades.report())))
    assert REPORT["all_checks_pass"] is True


def test_quoted_results_match_the_report():
    vision, sway = REPORT["vision"], REPORT["sway_rms_mm"]
    pointing, surface = vision["pointing_error_mrad"], vision["surface_error_mm"]
    landing = vision["landing_error_mm"]
    quotes = (
        f"{pointing['as_built_median']:.1f} → {pointing['calibrated_median']:.2f} mrad",
        f"{surface['median']:.1f} mm median, {surface['p99']:.1f} mm at the 99th",
        f"{landing['median']:.1f} mm median, {landing['p90']:.0f} mm at the 90th, "
        f"{landing['p99']:.0f} mm at the 99th",
        f"{landing['uncorrected_median']:.0f} mm median",
        f"{REPORT['safety_walkthrough']['rays_on_heads_without_interlock']:,} without the interlock",
        f"{sway['uncorrected']:.1f} → {sway['corrected']:.1f} mm",
    )
    for quote in quotes:
        assert quote in DOC, quote
