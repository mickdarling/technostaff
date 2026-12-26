"""The architecture document must agree with the code and with its own arithmetic."""

import json
import re
from pathlib import Path

import pytest

from sim import eyetap_tables, holodeck_tables, thermal_tables, trades
from sim.demo import rounded

ROOT = Path(__file__).resolve().parent.parent
DOC = (ROOT / "docs" / "ARCHITECTURE.md").read_text()
REPORT = json.loads((ROOT / "docs" / "figures" / "report.json").read_text())


PAGES = ["README.md", "CONCEPT.md", "docs/ARCHITECTURE.md", "docs/BOM_AND_WEIGHTS.md", "docs/DRAWINGS.md",
         "docs/HOLODECK_HIRES.md", "docs/EYE_SAFE_ANTIMAP.md", "docs/EYETAP_COAXIAL.md",
         "docs/THERMAL_RADIATOR.md"]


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


EYETAP = json.loads((ROOT / "docs" / "figures" / "eyetap.json").read_text())
EYETAP_PAGE = (ROOT / "docs" / "EYETAP_COAXIAL.md").read_text()


@pytest.mark.parametrize("table, lines", eyetap_tables.all_tables(EYETAP).items(),
                         ids=eyetap_tables.all_tables(EYETAP))
def test_eyetap_tables_match_the_model(table, lines):
    assert "\n".join(lines) in EYETAP_PAGE, f"paste the output of: python3 -m sim eyetap --tables ({table})"


def test_eyetap_prose_matches_the_model():
    optics, study = EYETAP["optics"], EYETAP["study"]
    geometry, parallax, light = optics["geometry"], optics["parallax"], optics["light"]
    stray, pupil, glint = optics["stray"], optics["pupil"], optics["window_glint"]
    slow, fast = study.values()
    eyetap, pair = optics["bom_usd"]["eyetap"], optics["bom_usd"]["pair"]
    heads = [h["diameter_mm"] for h in optics["gen2_head"].values()]
    x, _, z = geometry["camera_mm"]
    gap, plate = geometry["disagreement_mm"], geometry["camera_plate_mm"]
    edge = geometry["edge_nm"]["dichroic_800"]
    traps = light["gen1"]["npbs_50"]
    lamp, glow = pupil["lamp"], pupil["glow_by_separation"]["120"]
    closer = parallax["running_closer_m"]["Bought parts, 4K at 60 Hz"]
    grows = optics["gen2_head_growth_mm"]
    for quote in (
        f"4.5 becomes {light['gen1']['hot_nir']['lux_3m']:.1f} lux",
        f"158 becomes {light['gen2']['hot_nir']['lux_3m']:.0f} lux",
        f"between {min(heads):.0f} and {max(heads):.0f} mm",
        f"miss by up to {parallax['no_range_miss_mm']['5']['35'] + 0.01:.0f} mm",
        f"{-x:.1f} mm behind and {z:.1f} mm above the scanner",
        f"moves its apparent source by {geometry['glass_moves_pupil_mm']:.1f} mm",
        f"Within {gap['0.5']:.2f} mm at 0.5 m and {gap['5']:.2f} mm at 5 m",
        f"{100 * geometry['ghost']['dichroic']['strength']:.1f}% as bright and lands "
        f"{1e3 * geometry['ghost']['dichroic']['step_m']:.1f} mm to the side",
        f"the ghost {geometry['ghost']['wedged_30_arcmin_pixels']:.0f} pixels away",
        f"comes {closer:.2f} m closer",
        f"from {slow['1.8 to 3.5 m']['pair']:.0f} to {slow['1.8 to 3.5 m']['eyetap']['0']:.0f} mm",
        f"{fast['0.9 to 1.5 m']['eyetap']['0']:.0f} to {fast['0.9 to 1.5 m']['eyetap']['200']:.0f} mm at 240 Hz",
        f"from {fast['0.9 to 1.5 m']['side']['0']:.0f} to {fast['0.9 to 1.5 m']['side']['200']:.0f} mm",
        f"glows {traps['stray_velvet_only']:.0f} times brighter",
        f"Trap falls from {traps['stray_velvet_only']:.0f} to {traps['stray']['trap']:.1f} times the picture",
        f"**{stray['square_law']['41']:,.0f} to 1**",
        f"has {stray['square_law']['24']:,.0f} to 1",
        f"from {edge['33.5']:.0f} to {edge['56.5']:.0f} nm",
        f"clear of that by only {850 - edge['33.5']:.0f} nm",
        f"{light['gen1']['hot_visible']['electrons']:.0f} electrons per pixel under "
        f"{light['gen1']['hot_visible']['stray']['total']:.0f} times as much stray light",
        f"(signal to noise {light['gen1']['side']['snr']:.0f} in one frame",
        f"Neglected, it is {light['gen1']['side']['stray_dusty']:.0f} times brighter",
        f"takes {stray['flight_ns']:.0f} nanoseconds",
        f"paints a pixel in {stray['pixel_ns']:.0f}",
        f"in the {stray['laser_gap_ms']:.0f} ms when the laser is off",
        f"a spot {glint['spot_deg']:.1f}° across",
        f"a dot {pupil['lamp_dot']['dot_deg']:.1f}° wide, "
        f"{pupil['lamp_dot']['off_axis_deg']:.0f}° from straight ahead",
        f"keeps {100 * glow['3']:.0f}% of its glow at 3 m and {100 * glow['5']:.0f}% at 5 m",
        f"flashes average {lamp['average_w_m2']:.0f} W/m²",
        f"it would reach {lamp['stuck_on_w_m2']:.0f} W/m²",
        f"allowed for {lamp['stuck_on_minutes_allowed']:.0f} minutes",
        f"needs {plate['slope']:.0f} × {plate['width']:.0f} mm",
        f"**${eyetap}**", f"it replaces | ${pair} |", f"about ${round(3 * pair, -1)} for three Phase 3 pairs",
        f"needs a {slow['1.8 to 3.5 m']['eyetap']['0']:.0f} mm radius",
        f"grows by another {grows['camera on the side it turns toward'][0]:.0f} to "
        f"{grows['camera on the side it turns toward'][1]:.0f} mm",
    ):
        assert quote in EYETAP_PAGE, quote


def test_eyetap_parts_add_up():
    page = EYETAP_PAGE.split("**Parts for Gen 1:**")[1]
    rows = [[c.strip(" *") for c in line.strip("|").split("|")] for line in page.splitlines()
            if line.startswith("| ")][1:]
    dollars = [int(re.search(r"\$(\d+)", r[1])[1]) for r in rows[:8]]
    assert rows[6][0] == "Total" and sum(dollars[:6]) == dollars[6] == EYETAP["optics"]["bom_usd"]["eyetap"]
    assert dollars[7] == EYETAP["optics"]["bom_usd"]["pair"]
    assert "About $160" in EYETAP_PAGE and 150 <= dollars[6] - dollars[7] <= 170


def test_other_pages_quote_the_eyetap_study():
    antimap_page = (ROOT / "docs" / "EYE_SAFE_ANTIMAP.md").read_text()
    far = EYETAP["study"]["Bought parts, 4K at 60 Hz"]["1.8 to 3.5 m"]
    assert f"brings {far['pair']:.0f} mm down to {far['eyetap']['0']:.0f} mm" in antimap_page
    readme, concept = (ROOT / "README.md").read_text(), (ROOT / "CONCEPT.md").read_text()
    clean = EYETAP["optics"]["light"]["gen1"]["npbs_50"]["stray"]["total"]
    assert f"outshines the picture {clean:.0f} to 1" in readme
    assert "outshine the wall 20 times or more" in concept and clean > 20
    gaps = EYETAP["optics"]["geometry"]["disagreement_mm"]
    assert "agree to 0.1 mm from 0.5 to 5 m" in concept and max(gaps["0.5"], gaps["5"]) <= 0.1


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


HEAT = json.loads((ROOT / "docs" / "figures" / "radiator.json").read_text())
HEAT_PAGE = (ROOT / "docs" / "THERMAL_RADIATOR.md").read_text()


@pytest.mark.parametrize("table, lines", thermal_tables.all_tables(HEAT).items(),
                         ids=thermal_tables.all_tables(HEAT))
def test_radiator_tables_match_the_model(table, lines):
    assert "\n".join(lines) in HEAT_PAGE, f"paste the output of: python3 -m sim thermal --tables ({table})"


def test_radiator_prose_matches_the_model():
    options, cases, crown, gen2, joint = (HEAT[k] for k in ("options", "cases", "crown", "gen2", "strength"))
    ours, bare, thin, solid = (options[k] for k in ("along_carbon", "bare_065", "bare_049", "along_065"))
    fins, rings, plain = (HEAT["sweep"]["kinds"][k]["W_per_K"] for k in ("along", "rings", "none"))
    room = 22.0
    warm, warmer, hot = (room + ours[w]["touch_K"] for w in ("13", "15", "25"))
    marks = gen2["watts_at_C"]
    sway = joint["sway_Hz"]
    plain_top = options["plain_carbon"]
    page = HEAT_PAGE.replace("**", "")
    for quote in (
        f"The hottest metal reaches {warm:.0f} °C in a 22 °C room",
        f"They shed {fins:.2f} W for each degree. Rings of the same size shed {rings:.2f}, "
        f"and plain tube {plain:.2f}",
        f"The computer is: {warm:.0f} °C at 13 W and {warmer:.0f} °C at 15 W. All 25 W is not: it would reach "
        f"{hot:.0f} °C",
        f"Radiator and carbon tube weigh {ours['grams']:.0f} g together. Today's aluminium tube weighs "
        f"{bare['grams']:.0f} g",
        f"It sheds {marks['48']:.0f} W of 268 W",
        f"It is about {bare['13']['shoe_K']:.0f} K, or {room + bare['13']['touch_K']:.0f} °C",
        f"the collar is {ours['13']['touch_K'] - ours['stirred_K']:.0f} K cooler",
        f"reaches {cases['touch_C_by_room']['25']:.0f} °C in a 25 °C room and "
        f"{cases['touch_C_by_room']['30']:.0f} °C in a 30 °C room",
        f"Aluminium below helps by {ours['13']['touch_K'] - solid['13']['touch_K']:.0f} °C, because the lower "
        f"tube then sheds {solid['13']['below_W']:.0f} W too",
        f"adds {solid['grams'] - ours['grams']:.0f} g",
        f"Below a radiator it carries only {ours['13']['below_W']:.1f} W",
        f"| Light, today: 0.049 in aluminium | {thin['grams']:.0f} g |",
        f"| Radiator and carbon | {ours['grams']:.0f} g | {ours['grams'] - bare['grams']:.0f} g more than "
        f"Balanced, {ours['grams'] - thin['grams']:.0f} g more than Light |",
        f"| Radiator and 0.065 in aluminium | {solid['grams']:,.0f} g | "
        f"{solid['grams'] - bare['grams']:.0f} g more",
        f"would weigh {plain_top['grams']:.0f} g and reach {room + plain_top['13']['touch_K']:.0f} °C",
        f"it could carry only {marks['35']:.0f} W",
        f"Together they would bring it to {cases['with_projector_C']:.0f} °C",
        f"passes about {crown['up_the_ring_W']:.2f} W",
        f"about {crown['air_at_crown_K']:.0f} K warmer than the room",
        f"by {crown['head_warmer_K']:.1f} K, against {crown['head_warmer_bare_K']:.1f} K above today's bare shaft",
        f"only at {hot:.0f} to {gen2['touch_C']['45']:.0f} °C",
        f"would shed {gen2['whole_shaft_W']:.0f} W at 48 °C and weigh {gen2['whole_shaft_g'] / 1000:.1f} kg",
        f"sheds about {gen2['blown_W']:.0f} W at 48 °C",
        f"| Collar, at the neck | {joint['collar_MPa']:.0f} MPa | 276 MPa |",
        f"| Carbon tube, at the collar's rim | {joint['carbon_MPa']:.0f} MPa |",
        f"| Glue, from bending | {joint['glue_bent_MPa']:.1f} MPa |",
        f"| Glue, from the joint warming {joint['joint_K']:.0f} °C | {joint['glue_warm_MPa']:.0f} MPa |",
        f"| Glue, carried in the car at −10 °C | {joint['glue_cold_MPa']:.0f} MPa |",
        f"by {joint['neck_stiffer_than_tube']:.1f} times at the neck and "
        f"{joint['stiffer_than_tube']:.0f} times along",
        f"drops by {sway['bare_065'] - sway['along_carbon']:.1f} Hz, to {sway['along_carbon']:.1f} Hz",
        f"The model says {bare['13']['touch_K']:.0f} and {cases['bare_behind_shoe_K']:.0f} K above the room",
    ):
        assert quote in page, quote
    assert cases["grip_K"] < 1.0  # "At the middle of the grip the tube is within 1 °C of the room"
    airflow = json.loads((ROOT / "sim" / "airflow_runs.json").read_text())
    assert f"for {len(airflow)} cases" in page
    # The other pages repeat the headline numbers.
    for name in ("README.md", "CONCEPT.md", "docs/ARCHITECTURE.md"):
        text = (ROOT / name).read_text().replace("**", "")
        assert f"{warm:.0f} °C" in text, name
        assert name == "docs/ARCHITECTURE.md" or f"{marks['48']:.0f} W of 268" in text, name
    front = " | ".join(f"{HEAT['bare_front_K'][w]:.0f} K" for w in ("8", "11", "15", "25"))
    assert f"touches one side | {front} |" in DOC.replace("**", "")
