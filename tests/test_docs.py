"""The architecture document must agree with the code and with its own arithmetic."""

import json
import math
import re
from pathlib import Path

import pytest

from cad import weights
from sim import (
    axial_flashlight_figures,
    balance_figures,
    cam_crown_figures,
    eyetap_tables,
    grip_figures,
    holodeck_tables,
    open_crown_figures,
    parallax_figures,
    spine_figures,
    thermal_tables,
    trades,
    turret_figures,
    volume_figures,
)
from sim.__main__ import main
from sim.demo import rounded
from tests.near import difference

ROOT = Path(__file__).resolve().parent.parent
DOC = (ROOT / "docs" / "ARCHITECTURE.md").read_text()
REPORT = json.loads((ROOT / "docs" / "figures" / "report.json").read_text())


PAGES = ["README.md", "CONCEPT.md", "docs/ARCHITECTURE.md", "docs/BOM_AND_WEIGHTS.md", "docs/DRAWINGS.md",
         "docs/HOLODECK_HIRES.md", "docs/EYE_SAFE_ANTIMAP.md", "docs/EYETAP_COAXIAL.md",
         "docs/THERMAL_RADIATOR.md", "docs/MULTISENSOR_TURRET.md", "docs/LEGLESS_STAFF.md",
         "docs/HOLODECK_PARALLAX.md", "docs/FOVEATED_PROJECTION.md", "docs/WEEKEND_DEMO_QUICKSTART.md",
         "docs/OPEN_SOURCE_STACK.md", "docs/THIRD_PARTY_LICENSES.md",
         "docs/THERMAL_SPINE.md", "docs/OPEN_CROWN.md", "docs/UNIFIED_FIN_CROWN_THERMAL.md",
         "docs/AXIAL_FLASHLIGHT_MODE.md", "docs/NEAR_GROUND.md",
         "docs/FREESTANDING_LEGS.md", "docs/THREE_FIN.md", "docs/TETHERED_HEAD.md", "docs/CENTER_SPOOL.md",
         "docs/CAM_CROWN.md",
         "docs/MINDSCOPE.md", "runtime/README.md",
         "procurement/ORDERING_PLAYBOOK.md", "procurement/TIERS_SML.md", "docs/ELECTRICAL_AND_HARNESS.md",
         "docs/BUILD_AND_COMMISSIONING_MANUAL.md", "docs/ROADMAP_AND_ISSUES.md",
         *sorted(str(p.relative_to(ROOT)) for p in (ROOT / "manufacturing").glob("*.md")),
         "hardware/electrical/pcb_spec.md",
         "firmware/interlock_mcu/README.md", "firmware/motor_drive/README.md"]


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
    staff, today = optics["gen2_staff"]["gen2"], optics["gen2_staff"]["today"]
    best = optics["options"]["a_4k"]
    longest = antimap["longest_loop_for_separate_keyholes_ms"]
    for quote in (
        f"| Total | {today['mass_kg']:.1f} kg | {staff['mass_kg']:.1f} kg |",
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


@pytest.mark.parametrize("study, name", [("spine", "spine"), ("thermal", "radiator"), ("volume", "volume")])
def test_a_study_still_gives_the_numbers_that_are_stored(study, name, tmp_path, capsys):
    """If this fails, run: python3 -m sim STUDY --out docs/figures

    The pages are compared with the stored numbers. This compares those with the program, for the quick studies that no
    other test rebuilds. Three slow ones, eyetap, foveated and holodeck, are only checked in parts."""
    assert main([study, "--out", str(tmp_path)]) == 0 and capsys.readouterr().out
    stored = json.loads((ROOT / f"docs/figures/{name}.json").read_text())
    assert difference(json.loads((tmp_path / f"{name}.json").read_text()), stored) is None


def test_committed_report_matches_the_code():
    assert difference(REPORT["trades"], json.loads(json.dumps(rounded(trades.report())))) is None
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


# --- several sensors, no legs, and the wall as a window ---------------------------------------------

def page(name):
    return (ROOT / "docs" / name).read_text().replace("*", "")


def numbers(name):
    return json.loads((ROOT / "docs" / "figures" / name).read_text())


TURRET, BALANCE, WINDOW = numbers("turret.json"), numbers("balance.json"), numbers("parallax.json")
SPINE, VOLUME = numbers("spine.json"), numbers("volume.json")
STUDIES = (("MULTISENSOR_TURRET.md", "turret", turret_figures, TURRET),
           ("LEGLESS_STAFF.md", "balance", balance_figures, BALANCE),
           ("HOLODECK_PARALLAX.md", "parallax", parallax_figures, WINDOW),
           ("HOLODECK_PARALLAX.md", "volume", volume_figures, VOLUME),
           ("THERMAL_SPINE.md", "spine", spine_figures, SPINE),
           ("OPEN_CROWN.md", "crown", open_crown_figures, numbers("open_crown.json")),
           ("AXIAL_FLASHLIGHT_MODE.md", "flashlight", axial_flashlight_figures, numbers("axial_flashlight.json")),
           ("CAM_CROWN.md", "cam", cam_crown_figures, numbers("cam_crown.json")),
           ("MODULAR_GRIP.md", "grip", grip_figures, numbers("grip.json")))


@pytest.mark.parametrize("name, command, make, data", [
    pytest.param(name, command, make, data, id=f"{command}: {make.__name__}")
    for name, command, module, data in STUDIES for make in module.TABLES])
def test_tables_of_the_later_studies(name, command, make, data):
    text = (ROOT / "docs" / name).read_text()
    assert "\n".join(make(data)) in text, f"paste the output of: python3 -m sim {command} --tables"


def test_turret_prose_matches_the_model():
    text = page("MULTISENSOR_TURRET.md")
    lock, flash, index = TURRET["lock"], TURRET["flash"], TURRET["index"]
    pale, dark = TURRET["colour"]["pale"], TURRET["colour"]["dark"]
    eye, warm = TURRET["sensors"]["Eye camera, 850 nm, today's flash"], TURRET["thermal"]
    paths, power, swept = TURRET["thermal_paths"], TURRET["power"], TURRET["swept_mm"]
    limit = {rpm: f"{lock[rpm]['longest_flash_us']:g}" for rpm in ("1800", "3600")}
    dim = {rpm: next(v for k, v in flash.items() if abs(float(k) - lock[rpm]["longest_flash_us"]) < 0.01)
           for rpm in limit}
    wheel = TURRET["disc_wheel"]
    turning = [row for row in TURRET["bom"][2:]]
    slow, fast, still = (*(TURRET["strobe"]["spinning"][k] for k in ("300", "7200")), TURRET["strobe"]["still"])
    quotes = (
        f"In Gen 1 that is {TURRET['stations'][0]['camera_to_plate_mm']:.1f} mm",
        f"slides the viewpoint by {TURRET['misaim']['1']['viewpoint']:.3f} mm",
        f"{swept['slope']:.0f} mm square, against {TURRET['fixed_plate_mm']['slope']:.0f} × "
        f"{TURRET['fixed_plate_mm']['width']:.0f} mm",
        f"{power['trap_mw']:.1f} mW of {power['beam_mw']:.1f} mW",
        f"| {TURRET['waste_clearance_deg']['3']:.0f}° clear |",
        f"overlaps by {-TURRET['waste_clearance_deg']['5']:.0f}°",
        f"That gap is {TURRET['gap_ms']:.2f} ms",
        f"An eye-camera pixel is {TURRET['eye_pixel_mrad']:.2f} mrad wide",
        f"smears the view across {TURRET['sweep_deg']['1800']['2000']:.0f}°",
        f"the dark gap alone is {lock['3600']['gap_deg']:.0f}° of turn",
        f"may last {float(limit['1800']):.1f} µs at 1,800 rpm and {float(limit['3600']):.1f} µs at 3,600 rpm",
        f"signal-to-noise ratio of {flash['2000']['1']['snr']:.1f} with today's 2 ms flash. "
        f"At 10 µs it gives {flash['10']['1']['snr']:.2f}",
        f"would be {flash['10']['5']['snr']:.1f} at 10 µs and {dim['3600']['5']['snr']:.2f} at 3,600 rpm",
        f"{round(1 / dim['3600']['5']['light'], -1):.0f} times less light",
        f"only {100 * warm['in_gap']:.0f}% of the way",
        f"needs {warm['settled_99_ms']:.0f} ms to come within 1%",
        f"a quarter of a pixel is {lock['3600']['quarter_pixel_us']:.1f} µs",
        f"steps of {index['encoder_px']:.1f} pixel",
        f"cost {TURRET['spin_w']['1800']:.0f} W at 1,800 rpm and {TURRET['spin_w']['3600']:.0f} W at 3,600",
        f"a {1e3 * wheel['20']['diameter']:.0f} mm disc is clean for {100 * wheel['20']['clean_share']:.0f}% of "
        f"the time, and a {1e3 * wheel['40']['diameter']:.0f} mm disc for {100 * wheel['40']['clean_share']:.0f}%",
        f"1 mrad moves the view {wheel['20']['wobble_px_per_mrad']:.1f} pixels",
        f"left over for speed | {index['quarter_ms']:.0f} ms |",
        f"one check picture | {index['switch_ms']:.0f} ms |", f"moving only | {index['half_ms']:.0f} ms |",
        f"{index['detent_mrad']:.2f} mrad: {index['detent_px']:.1f} pixel, or {index['detent_mm_at_3m']:.2f} mm",
        f"blind for {eye['excursion_ms']:.0f} ms", f"moves {eye['drift_m']:.2f} m in that time",
        f"a ratio of 20 after {pale['pbs']['frames']:.0f} frames, or {pale['pbs']['frames'] / 60:.1f} seconds",
        f"needs {pale['both']['frames']:.0f} frames", f"It reaches 20 in {pale['side']['frames']:.0f} frames",
        f"closest too: {dark['side']['best']:.0f}, against {dark['pbs']['best']:.1f}",
        f"costs {100 * (1 - pale['both']['to_wall'] / pale['pbs']['to_wall']):.0f}% of the picture",
        f"see about {power['current_ua']:.0f} µA", f"jumps {power['filter_missing_times']:.1f} times",
        f"notice anything, {power['line_us']:.0f} µs", f"limit in {power['stalled_limit_us']:.1f} µs",
        f"{100 * paths['off a gold facet, zinc sulphide front window']:.0f}% with a window of",
        f"sees {warm['pixel_mm']:.0f} mm to a pixel at 3 m. A head is {warm['head_px']:.0f} pixels wide",
        f"Gen 1, full camera boards at opposite stations | {TURRET['ring_mm']['gen1']:.0f} mm",
        f"Gen 2, the same | {TURRET['ring_mm']['gen2']:.0f} mm, where the projectors stack every "
        f"{TURRET['ring_mm']['gen2_pitch']:.0f} mm",
        f"about ${sum(r[1] for r in turning)} and {sum(r[3] for r in turning)} g",
        f"some {math.ceil(slow['modules'])} small laser modules", f"costs some ${round(slow['usd'], -1):.0f}",
        f"one flash is {100 * slow['class1_flash']:.0f}% of the Class 1 limit",
        f"a walking head moves {slow['head_moves_m']:.2f} m between two looks",
        f"the flash may last {fast['flash_us']:.2f} µs and takes {math.ceil(fast['modules']):,} modules",
        f"smear by {TURRET['strobe']['colour_smear_300']:.0f} pixels",
        f"give {100 * still['light']:.0f}% of today's light in a flash of {still['flash_us']:.0f} µs",
        f"faster than {still['pan_lamp_deg_s']:.0f}° per second. The short one allows {still['pan_deg_s']:.0f}°",
        f"{still['room_light']:.0f} times less room light",
        f"ratio of {still['snr']:.1f} instead of {still['snr_lamp']:.1f}",
        f"{100 * still['class1_flash']:.0f}% of the limit for one flash, {100 * still['class1_average']:.0f}% for the "
        f"average, and a driver that sticks on needs {still['stuck_ms'] / 1e3:.1f} s",
    )
    assert [q for q in quotes if q not in text] == []


def test_balance_prose_matches_the_model():
    text = page("LEGLESS_STAFF.md")
    staff, old = BALANCE["staff"]["legless"], BALANCE["staff"]["legged"]
    both, wheel, base = BALANCE["balancer"]["both"], BALANCE["reaction_wheel"], BALANCE["rolling_base"]
    fall, loaded, rims = BALANCE["fall"]["legless"], BALANCE["fall"]["with_balancer"], BALANCE["rims"]
    tip, held, parked = BALANCE["diverter_gimbal"], BALANCE["shove_N"]["held"], BALANCE["shove_N"]["parked"]
    most = max(r["3600"]["less_sway_pct"]["2"] for r in rims.values())
    tuned, robot, gen2 = BALANCE["tuned"], BALANCE["gyrubot"], BALANCE["gen2_dock"]
    halve = BALANCE["to_halve"]
    big = rims["300 g at 50 mm"]
    small = rims["100 g at 35 mm"]
    quotes = (
        f"{staff['torque_5deg']:.1f} N·m at a 5° lean", f"about {both['kg']:.0f} kg of gyroscopes",
        f"the staff falls in {fall['seconds']:.1f} s", f"cuts the parked staff's ringing to "
        f"{100 * tuned['shake_left']:.0f}%", f"a factor of 2.7 every {staff['e_fold_s']:.2f} s",
        f"The old {old['kg']:.1f} kg staff needs {old['torque_5deg']:.1f} N·m at 5° too",
        f"{staff['hand_N_5deg']:.1f} N at the grip", f"turning at {BALANCE['knock_deg_s']:.0f}° per second",
        f"have to lean {BALANCE['steady_push_deg']:.0f}° into it",
        f"stores {robot['momentum']:.1f} N·m·s. That unit would catch this staff from a "
        f"{robot['lean_deg']:.0f}° lean",
        f"would take {math.ceil(BALANCE['wheels']['Inside the shaft']['pairs'])} pairs",
        f"gives a fair push, {tip['torque']:.2f} N·m",
        f"it needs {base['force_N']:.0f} N and {base['metres']:.2f} m",
        f"cut-off after {fall['cutoff_after']:.2f} s", f"lands at {fall['head_m_s']:.1f} m/s with "
        f"{fall['joules']:.0f} J",
        f"the fall takes {loaded['seconds']:.1f} s and carries {loaded['joules']:.0f} J",
        f"an inertia of {BALANCE['inertia_cg']:.1f} kg·m². At one sway a second that is "
        f"{BALANCE['momentum_to_match_1hz']:.0f} N·m·s",
        f"would take {round(halve['2'], -1):.0f} to {round(halve['1'], -1):.0f} N·m·s",
        f"a rhythmic push of {held['2']:.1f} N at 2 Hz", f"it takes {parked['8']:.2f} N at 8 Hz",
        f"gives {small['3600']['momentum']:.2f} to {big['3600']['momentum']:.2f} N·m",
        f"balance point by {big['cost']['cg_mm']:.0f} mm and adds {100 * big['cost']['topple_share']:.0f}%",
        f"The largest rim holds {big['3600']['joules']:.0f} J",
        f"takes about {BALANCE['spin_up_s']:.0f} s with a small motor",
        f"costs about {TURRET['spin_w']['3600']:.0f} W in bearings",
        f"Off-centre by {BALANCE['unbalance_um']['held']['while spinning up']:.0f} µm",
        f"tuned to {tuned['tuned_hz']:.1f} Hz. The staff rings at {tuned['mode_hz']:.1f} Hz",
        f"weighs {gen2['staff_kg']:.1f} kg and balances {gen2['staff_cg_m']:.2f} m up",
        f"let it tip at {gen2['tip_angle_deg']:.0f}°",
        f"Standing up to 30 N at shoulder height would take a {BALANCE['dock']['kg_for_30N']:.0f} kg base",
        f"{wheel['peak_w'] / 1000:.1f} kW at the peak",
    )
    assert [q for q in quotes if q not in text] == []
    assert most < 0.002 and "less than 0.002% of the sway" in text
    assert 0.05 * math.tau * 60 < 20 and "its edge moves at 19 m/s" in text
    assert 1 / BALANCE["wobble_hz"] == pytest.approx(50, rel=0.1)  # "one in 50 seconds"


def test_parallax_prose_matches_the_model():
    text = page("HOLODECK_PARALLAX.md")
    model, study = WINDOW["report"], WINDOW["study"]
    delay, walk = model["delay_ms"], "walking, glancing about"
    ring, eye, fast = (study["delay"][n][walk] for n in (
        "Gen 1 as designed, ring cameras", "Gen 1 with an eye camera, late warp",
        "Gen 2, 1080p at 240 Hz, late warp"))
    felt = {n: d["felt"] for n, d in delay.items()}
    slow = felt["Gen 1 as designed, ring cameras"]
    late = felt["Gen 1 with an eye camera, late warp"]
    worst = max(t["worst_mm"] for group in model["two_pass"].values() for t in group)
    groups, cm5 = model["groups"], model["boards"]["Raspberry Pi CM5 (in Gen 1)"]["Gen 1, 720p at 60 Hz"]
    seen, kinks, breaks = model["eyes_disagree_arcmin"], model["fold_kink_deg"], model["fold_break_mrad"]["6"]
    warp, need = model["late_warp_mm"], model["load"]["Gen 2, three 4K at 60 Hz"]
    room = model["room_to_move_m"]
    quotes = (
        f"with {late:.0f} ms of delay, an object 1 m behind the wall is up to {eye['as seen']:.1f} mm "
        f"out of place. Drawn for where the eye will be, it is {eye['predicted']:.1f} mm out",
        f"The worst error was {worst:.3f} mm", f"feels like {late * eye['predicted'] / eye['as seen']:.0f}.",
        f"Gen 1's {slow:.0f} ms feels like {slow * ring['predicted'] / ring['as seen']:.0f}",
        f"those 3 m deep are {warp['3']:.1f} mm out, and the horizon {warp['inf']:.1f} mm",
        f"bends a rail 1 m beyond the corner by {kinks['30']:.1f}°, and 100 mm by {kinks['100']:.1f}°",
        f"jumps by {breaks['staff ahead']:.1f} mrad",
        f"they expect {seen['1']:.0f} arcminutes of difference between them and get none; at the horizon, "
        f"{seen['inf']:.0f}",
        f"| {room['1']['gen1']:.1f} m / {room['1']['gen2']:.1f} m |",
        f"| {room['2']['gen1']:.1f} m / {room['2']['gen2']:.1f} m |",
        f"Two, 1 m apart | the point between them | "
        f"{round(100 * groups['two, 1 m apart']['depth_share'], -1):.0f}%",
        f"Two, 2.4 m apart | the point between them | "
        f"{round(100 * groups['two, 2.4 m apart']['depth_share'], -1):.0f}%",
        f"that is {round(need['gflops'], -3):,.0f} GFLOPS and {need['gb_per_s']:.0f} GB/s",
        f"about {round(cm5['full']['ops_per_pixel'], -1):.0f} operations for each pixel",
        f"Expect visible swim of about {ring['predicted']:.0f} mm",
    )
    assert [q for q in quotes if q not in text] == []
    assert worst < 0.02 and "within 0.02 mm of where it belongs" in text
    assert model["matrix_against_geometry_mm"] < 1e-9 and "a millionth of a micrometre" in text
    assert eye["predicted"] / eye["as seen"] < 0.12 and "removes nine tenths" in text
    assert ring["predicted"] / eye["predicted"] > 5.5 and "brings the error down six times" in text
    assert fast["predicted"] < 1.0


def test_split_room_prose_matches_the_model():
    text = page("HOLODECK_PARALLAX.md")
    split = VOLUME["split"]
    cases, meet, flip, wide = split["cases"], split["meeting"], split["flip"], split["one_projector_m"]
    apart = [c for name, c in cases.items() if "side by side" not in name]
    assert len(apart) == 4 and all(min(v["exact"] for v in c["viewers"].values()) == 1.0 for c in apart)
    each = min(c["served"]["Three, each aimed on its own"] for c in apart)
    near = [v["others"]["from_deg"] for v in cases["Adjacent walls"]["viewers"].values()]
    quotes = (
        f"within {split['core_deg'] + 10:.0f}° of where they look",
        f"begins {min(near):.0f}° from where you look",
        f"stop again inside the {flip['gap_ms']:.2f} ms between two frames. "
        f"That takes {flip['torque_Nm']:.0f} N·m, {flip['times_motor']:.0f} times what the motor has",
        f"every person has at least {100 * each:.0f}% of their view lit, by one projector "
        f"{wide[0]:.1f} × {wide[1]:.1f} m wide at 3 m",
        f"depth fades away, over {split['seam_deg']:.0f}° of gaze",
        f"sees things up to {max(m['lock']['B']['worst_deg'] for m in meet.values()):.1f}° out of place",
        f"lines that jump by {max(m['lock']['jump_deg'] for m in meet.values()):.1f}° at the border",
        f"never more than {split['limit_deg']:.0f}° wrong",
    )
    assert [q for q in quotes if q not in text] == []
    changes = {name: d["changes"] for name, d in split["director"].items()}
    assert changes == {"jitters about the limit": 0, "a one-second glance": 0, "comes over and stays": 1}


def test_film_stage_prose_matches_the_model():
    text = page("HOLODECK_PARALLAX.md")
    modes, ppd, moire = VOLUME["modes"], VOLUME["ppd"], VOLUME["moire"]
    gen2, gen1 = VOLUME["exposure"]["Gen 2, one projector"], VOLUME["exposure"]["Gen 1"]
    ms = {n: m["ms"] for n, m in VOLUME["margins"].items()}
    quick, large = ms["Gen 2, 4K at 60 Hz, late warp"], ms["A large LED stage, 8 film frames"]
    pan = VOLUME["margins"]["Gen 2, 4K at 60 Hz, late warp"]["margin_deg"]
    quotes = (
        f"ISO {gen2['iso']:.0f} to {gen2['iso_60']:.0f} at T2.8",
        f"ISO {gen1['iso']:,.0f} is a setting for filming by moonlight",
        f"They get {gen2['set']['gives_lux']:.0f} lux from it and need {gen2['set']['needs_lux']:.0f}",
        f"| White | Up to 1,500 cd/m² | {gen2['nits']:.0f} cd/m² from 3 m, with one Gen 2 projector |",
        f"covers {VOLUME['head_turn_margin_deg']:.1f}°, less than the 10° allowed",
        f"panning at 20° a second covers {pan:.1f}° of its 2°",
        f"Gen 1 shows {ppd['gen1']:.1f} pixels for each degree and Gen 2 {ppd['gen2']:.1f}",
        f"shows {ppd['led']:.1f}. To put more pixels",
        f"{ppd['gen2_zoomed']:.1f} pixels a degree at double zoom",
        f"once every {VOLUME['drift']['minutes_between_lines']:.1f} minutes",
    )
    plain = re.sub(r"\[([^]]+)\]\([^)]+\)", r"\1", text)
    assert [q for q in quotes if q not in plain] == []
    gain = {name: m["Gen 2, three 4K at 60 Hz"]["work"]["times_richer"] for name, m in modes.items()}
    assert gain["A person, whole view"] == pytest.approx(1.0, abs=0.01)  # "there is nothing to save"
    assert gain["A camera, 35 mm lens"] == pytest.approx(2, abs=0.15)  # "twice as rich"
    assert gain["A camera, 85 mm lens"] == pytest.approx(7, abs=0.3)  # "seven times"
    assert large / quick == pytest.approx(9, abs=0.3)  # "nine times quicker"
    assert VOLUME["brighter_led_stops"] == pytest.approx(5, abs=0.3)  # "five stops brighter"
    assert all(s["gen1"] == s["gen2_60"] == s["gen2_240"] == 0
               for name, s in VOLUME["shutters"].items() if "1/60 s" in name)  # "clean on everything here"
    assert moire["on the wall"]["led"]["share"] > 10 * moire["on the wall"]["projector"]["share"]


def spine_against_radiator():
    """How many grams heavier, and dollars dearer, the spine makes the legless Balanced staff."""
    spine, fins = (sum(m for m, _ in weights.off_its_legs(parts).values())
                   for parts in (weights.with_spine(), weights.with_radiator("balanced")))
    return 1000 * (spine - fins), weights.spine_cost() - weights.radiator_cost("balanced")


def test_spine_prose_matches_the_model():
    text = page("THERMAL_SPINE.md")
    one, bars, two, strong = SPINE["gen1"]["13"], SPINE["bars"], SPINE["gen2"], SPINE["strength"]
    rust, grip, lift = SPINE["corrosion"], SPINE["grip"]["left_after_mm"], SPINE["pipes"]
    heavier, dearer = spine_against_radiator()
    over = [a["airflow"] / a["formula"] - 1 for a in SPINE["airflow"].values()]
    drop = two["pipes_W"]["8 mm pipe made for lifting"]
    quotes = (
        f"reaches {22 + one['touch_K']:.0f} °C in a 22 °C room",
        f"within {1000 * bars['6061 bar']['reach_m']:.0f} mm of a 6061 bar",
        f"would sit at {22 + bars['6061 bar']['as_drawn_K']:.0f} °C",
        f"carry up to {one['limit_W']:.0f} W upright and {one['level_W']:.0f} W lying level",
        f"saves half a degree and costs {100 * SPINE['gen1_loop']['runtime_lost']:.0f}% of the runtime",
        f"the shaft is {strong['with_collar']:.1f} times as stiff",
        f"sheds {two['even_W']['held']:.0f} of {two['need_W']:.0f} W in silence",
        f"it is {SPINE['others']['radiator']['13'] - one['touch_K']:.0f} °C cooler, "
        f"{heavier:.0f} g heavier and ${dearer:.0f} dearer",
        f"the bare aluminium shaft reaches {22 + SPINE['others']['bare']['13']:.0f} °C",
        f"All {two['need_W']:.0f} W need {two['loop']['flow_L_min']:.2f} litres of water a minute, "
        f"warmed by {two['loop']['all_warms_K']:.0f} K. In a loop of 6 mm bore that takes "
        f"{two['loop']['loss_kPa']:.0f} kPa",
        f"it would need {two['metres_needed']['held']:.1f} m of blades",
        f"still {two['metres_needed']['brushed']:.1f} m",
        f"falls to {100 * two['head_air_left']:.0f}% of the",
        f"an 8 mm pipe carries about {two['pc_pipe_W']:.0f} W up 0.9 m",
        f"warm {two['duct']['L_s']:.0f} litres of air a second",
        f"that is {two['duct']['speed']:.1f} m/s and {two['duct']['loss_Pa']:.0f} Pa",
        "30 mm past the last collar a third of the warmth is left, "
        f"at 60 mm {100 * grip['60']:.0f}%, and at 90 mm {100 * grip['90']:.0f}%",
        f"Losing {100 * strong['lost']:.0f}% of the wall",
        f"a strip of carbon {strong['strip_mm']:.0f} mm wide",
        f"should stay under {strong['longest_unbacked_mm']:.0f} mm",
        f"{rust['slot_edges_cm2']:.0f} cm² of them here",
        f"Air took {100 * min(over):.0f} to {100 * max(over):.0f}% more heat than the quick formula",
        f"reaches the upper blades with {drop['0.3']:.0f} W",
    )
    plain = re.sub(r"\[([^]]+)\]\([^)]+\)", r"\1", text)
    assert [q for q in quotes if q not in plain] == []
    assert lift["Ordinary 8 mm pipe"]["lift_mm"] < 250 < lift["8 mm pipe made for lifting"]["lift_mm"]
    assert strong["buckles_MPa"] / strong["at_row_MPa"] == pytest.approx(2 / 3, abs=0.04)  # "two thirds"
    assert strong["buckles_MPa"] < strong["at_row_MPa"] < strong["buckles_backed_MPa"]


def test_other_pages_quote_the_volume_and_the_spine():
    readme, concept = ((ROOT / n).read_text() for n in ("README.md", "CONCEPT.md"))
    hot = f"{22 + SPINE['gen1']['13']['touch_K']:.0f} °C"
    bar = f"{22 + SPINE['bars']['6061 bar']['as_drawn_K']:.0f} °C"
    shed = f"sheds only {SPINE['gen2']['even_W']['held']:.0f} of {SPINE['gen2']['need_W']:.0f} W in silence"
    for text in (readme, concept):
        assert "Volume in a Stick" in text and hot in text and bar in text and shed in text
        assert "technostaff/#volume-in-a-stick" in text and "StageCraft" in text  # where the film plays
    iso = VOLUME["exposure"]["Gen 2, one projector"]["iso_60"]
    assert f"Gen 2 needs ISO {iso:.0f} at T2.8 with a 1/60 s shutter" in readme
    assert f"reaches {hot} and weighs {spine_against_radiator()[0]:.0f} g more than the radiator" in page(
        "ARCHITECTURE.md")
    air = f"{100 * SPINE['gen2']['head_air_left']:.0f}%"
    assert f"sheds [{SPINE['gen2']['even_W']['held']:.0f} W in silence]" in page("HOLODECK_HIRES.md")
    assert f"cuts the head's air to {air}" in page("HOLODECK_HIRES.md")


def test_other_pages_quote_the_last_three_studies():
    walk = WINDOW["study"]["delay"]
    eye, ring = (walk[n]["walking, glancing about"]["predicted"] for n in (
        "Gen 2, 4K at 60 Hz, late warp", "Gen 1 as designed, ring cameras"))
    kg = BALANCE["balancer"]["both"]["kg"]
    readme, concept = ((ROOT / n).read_text() for n in ("README.md", "CONCEPT.md"))
    assert f"stays within {eye:.1f} mm of its place" in readme and f"stays within {eye:.1f} mm" in concept
    assert f"cameras alone give {ring:.0f} mm" in readme
    for text in (readme, concept):
        assert f"about {kg:.0f} kg of gyroscopes" in text and "less than 0.002% of the sway" in text
    assert f"at the same {TURRET['stations'][0]['camera_to_plate_mm']:.1f} mm" in concept
    old, new = weights.handling(weights.masses("balanced")), weights.carrying(weights.legless())
    both = sum(weights.legless_cost())
    assert f"The staff weighs {new['mass_kg']:.1f} kg in the hand instead of {old['mass_kg']:.1f}" in readme
    for quote in (
        f"It weighs {new['mass_kg']:.1f} kg instead of {old['mass_kg']:.1f}, and balances "
        f"{new['grip_to_cg_m']:.2f} m below the hand instead of {old['grip_to_cg_m']:.2f}",
        f"1.74 m tall and {new['mass_kg']:.1f} kg, balances {new['cg_m']:.2f} m",
        f"about ${round(both, -2):,.0f} of parts",
        f"| Staff | {new['mass_kg']:.1f} kg, 25 W",
    ):
        assert quote in concept, quote
    hires = page("HOLODECK_HIRES.md")
    assert f"it would tip at {BALANCE['gen2_dock']['tip_angle_deg']:.0f}°" in hires
    assert f"shortens the 1.7 hours to {600 * 0.85 * 0.9 / (268 + 100):.1f}" in hires
    tall = page("ARCHITECTURE.md")
    assert f"down in {BALANCE['fall']['legless']['seconds']:.1f} s once it leans 5°" in tall
