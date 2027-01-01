"""The cam crown as parts: nothing touches in any state, its light gets out in all three, and the model knows them."""

import json
import math
import re
from collections import defaultdict
from concurrent.futures import ProcessPoolExecutor
from multiprocessing import get_context

import pytest

from cad import assembly as asm
from cad import axial_crown as axial
from cad import cam_crown as crown
from cad.kernel import read_stl
from cad.views import section_loops
from sim import cam_crown as study
from tests.near import difference

REPORT = json.loads(crown.RESULTS.read_text(encoding="utf-8"))
D = crown.D
PAGE = re.sub(r"[*`]", "", (crown.FOLDER.parents[1] / "docs/CAM_CROWN.md").read_text(encoding="utf-8"))


# --- it fits ----------------------------------------------------------------------------------------------------------

def test_nothing_collides(pool):
    """Every pair that could meet, from one end of the slot to the other, and with the yoke all the way round."""
    jobs = sorted(crown.jobs(), key=lambda j: j[:2])
    worst = defaultdict(float)
    for a, b, _, _, shared in pool.map(crown.clash, jobs, chunksize=8):
        worst[a, b] = max(worst[a, b], shared)
    assert {pair: round(v, 1) for pair, v in worst.items() if v > asm.TOUCH_MM3} == {}
    assert REPORT["pairs"] == len(jobs) and REPORT["collisions"] == 0


def test_every_new_item_is_tried():
    """Only the deck shares no height with what turns: things stand on it or hang under it. And the lid ends below
    everything new, which ``over_the_lid`` measures."""
    seen = {n for j in crown.jobs() for n in j[:2]}
    new = {i for i in (*crown.TILT, *crown.PAN, *crown.STILL) if i.startswith("cam_")}
    assert new - seen <= {"cam_deck"} and {"crown_fins", "crown_cable_fin", "crown_films"} <= seen
    assert {crown.PARK, *crown.STOPS} <= set(crown.TILTS)


def test_a_mirror_that_did_not_slide_would_hit_the_lid():
    """The cam is what makes room. At the parked tilt, but still as near to the axis as for walls, the glass stands in
    the light that should go straight up."""
    near = study.CAM.back(study.facing(30.0))
    assert study.CAM.back(study.facing(crown.PARK)) - near > 7.0
    stuck = axial._tilted(axial._moved(crown._own_axes("cam_mirror"), z=-near), crown.PARK)
    fits = crown.place("cam_mirror", crown.PARK)
    assert max(v[0] for f in stuck.facets for v in f.verts) - max(v[0] for f in fits.facets for v in f.verts) > 7.0


def test_what_turns_stays_inside_the_fins_and_over_the_lid():
    room = REPORT["swept_mm"]
    assert room["mirror"] < D["oc_fin_in"] - 2.0 and room["yoke"] < D["oc_fin_in"] - 2.0 and room["over_the_lid"] > 1.2
    some = crown.swept((-72, -40, 0, 50, 90, 114))
    assert some["mirror"] <= room["mirror"] + 0.05 and some["over_the_lid"] >= room["over_the_lid"] - 0.05


def test_the_ring_fits_the_printer_and_stands_outside_the_fins():
    ring = crown.place("cam_ring")
    assert max(ring.hi[0] - ring.lo[0], ring.hi[1] - ring.lo[1]) <= axial.BED
    fins = max(math.hypot(x, y) for f in crown.place("crown_fins").facets for x, y, _ in f.verts)
    assert fins < study.RING.inner - 2.0


def _ring_then_glass():
    crown.place("cam_ring")
    return crown.place("cam_panes").volume()


def test_all_four_mirrors_are_there_whatever_was_built_before():
    """In a new process that reads the ring's file first, one of them used to be missing: the ring's rounded planes had
    stood in for the exact ones. It was found because the ring was 10 g too light."""
    with ProcessPoolExecutor(1, mp_context=get_context("spawn")) as fresh:
        volume = fresh.submit(_ring_then_glass).result()
    assert volume == pytest.approx(200.0 * study.RING.glass_cm2, rel=2e-3)


# --- the cam ----------------------------------------------------------------------------------------------------------

def _slot():
    """Outlines of the plate in the plane of the sheet: the slot is the long one."""
    loops = [[(p[0], p[2]) for p in loop] for loop in section_loops(crown._made("cam_plate").mesh(), 1, 0.0)]
    return max((lo for lo in loops if min(math.hypot(*p) for p in lo) > 15.0), key=len), loops


def test_the_slot_is_the_models_curve():
    """Every point of the slot's edge is a roller's radius and its play away from the path that ``sim`` has, from one
    hard stop to the other."""
    slot, _ = _slot()
    low, high = D["cc_ends"]
    path = [(-(study.CAM.back(n) + study.CAM.follower) * math.cos(math.radians(n)),
             -(study.CAM.back(n) + study.CAM.follower) * math.sin(math.radians(n)))
            for n in (low + 0.1 * k for k in range(round(10 * (high - low)) + 1))]
    gaps = [min(math.dist(p, q) for q in path) for p in slot]
    half = 0.5 * D["cc_roller"][1]
    assert half < min(gaps) and max(gaps) < half + 0.12


def test_screws_keep_clear_of_the_slot():
    """Found in the drawing: one hole had cut into it, and no other check had noticed."""
    slot, loops = _slot()
    holes = [lo for lo in loops if lo is not slot and max(math.dist(p, lo[0]) for p in lo) < 6.0]
    assert len(holes) == len(D["cc_screws"])
    for hole in holes:
        assert min(math.dist(p, q) for p in hole for q in slot) > 1.5


def test_the_slots_ends_are_the_stops():
    """Beyond the lowest aim and beyond the parked place, and before anything touches."""
    low, high = D["cc_ends"]
    assert low < study.facing(study.LOW) and high > study.PARKED
    for el in crown.STOPS:
        for a in crown.TILT:
            for b in ("crown_lid", "crown_neck", "cam_hub", "crown_fins", "filter_glass"):
                assert asm.overlap(crown.place(a, el), crown.place(b)) <= asm.TOUCH_MM3, (a, b, el)


# --- light ------------------------------------------------------------------------------------------------------------

def test_light_goes_straight_out_of_the_real_parts():
    """With the mirror behind the light or in front of it."""
    for pan in ("0", "180"):
        assert REPORT["straight"][pan]["clean"] > 0.985
    assert crown.straight(0.0, grid=(9, 7))["clean"] == pytest.approx(REPORT["straight"]["0"]["clean"], abs=0.03)
    assert crown.straight(0.0, el=60.0, grid=(9, 7))["clean"] < 0.6  # a mirror that is not parked blocks it


@pytest.mark.parametrize("el", [-30.0, -15.0, 0.0, 15.0, 25.0])
def test_real_parts_and_ideal_rims_agree_on_the_walls(el):
    for pan in ("0", "90"):
        ideal = study.wall_light(study.CROWN, el, (float(pan),))
        assert -0.08 < REPORT["wall"][pan][f"{el:g}"]["clean"] - ideal < 0.05, pan


@pytest.mark.parametrize("el", [44.0, 52.0, 60.0])
def test_real_parts_and_the_model_agree_at_the_foot(el):
    """The same raster over both mirrors."""
    for pan in (0.0, 90.0):
        at = study.optics(study.CROWN, pan, el)
        fates = [study.follow(study.CROWN, at, u, v)[0] for u, v in crown._raster(at, (20, 12))]
        ideal = fates.count("floor") / len(fates)
        assert REPORT["foot"][f"{pan:g}"][f"{el:g}"]["clean"] == pytest.approx(ideal, abs=0.03), pan


def test_light_to_the_foot_live():
    live = crown.foot(52.0, 0.0, (10, 6))
    assert live["clean"] > 0.08 and "crown_neck" not in live["blocked"]


# --- files and weights ------------------------------------------------------------------------------------------------

@pytest.mark.parametrize("name", sorted(crown.BY_NAME))
def test_files_are_what_the_sources_draw(name):
    """If this fails, run: python3 -m cad.cam_crown"""
    kept, new, row = read_stl(crown.FOLDER / f"{name}.stl"), crown.drawn(name), REPORT["parts"][name]
    assert kept.volume() == pytest.approx(new.volume(), rel=1e-3)
    assert list(kept.size) == pytest.approx(list(new.size), abs=0.02)
    assert kept.problems() == [] and kept.shells() == 1
    assert row["volume_cm3"] == pytest.approx(kept.volume() / 1000.0, abs=0.02)
    assert row["mass_g"] == pytest.approx(crown.grams(crown.BY_NAME[name], kept), abs=0.1)


def test_weights_are_the_committed_ones():
    """If this fails, run: python3 -m cad.cam_crown"""
    from sim.demo import rounded

    new = rounded({"moving": crown.moving(), "hanging": crown.hanging()})
    assert difference(new, {k: REPORT[k] for k in new}, rel=0.01) is None


def test_the_motor_was_reckoned_with_these_parts():
    """``sim.cam_crown.LOAD`` is typed in by hand."""
    for name, load, spin in (("slides", study.LOAD.slides, study.LOAD.slides_kg_m2),
                             ("turns", study.LOAD.turns, study.LOAD.turns_kg_m2)):
        part = REPORT["moving"][name]
        assert (part["grams"], part["deep"], part["up"]) == pytest.approx(load, abs=0.15)
        assert part["kg_m2"] == pytest.approx(spin, rel=0.02)


def test_the_top_still_stands_firm():
    """Far above the note of the staff itself, about 8 Hz: docs/LEGLESS_STAFF.md."""
    assert min(REPORT["hanging"]["sway"], REPORT["hanging"]["twist"]) > 20.0


def test_page_quotes_the_parts():
    hung, room = REPORT["hanging"], REPORT["swept_mm"]
    for quote in (
        f"{REPORT['pairs']} pairs of parts and positions",
        f"The ring with its glass is {hung['ring_g']:.0f} g",
        f"{hung['more_than_flashlight_g']:.0f} g more than the flashlight crown",
        f"{hung['sway']:.0f} Hz",
        f"{D['oc_fin_in'] - max(room['mirror'], room['yoke']):.1f} mm inside the fins",
        f"{100 * REPORT['straight']['0']['clean']:.0f}% of a raster",
        *(f"| {v['title']} |" for v in REPORT["parts"].values()),
        *(f"| {v['mass_g']:.0f} g |" for v in REPORT["parts"].values()),
    ):
        assert quote in PAGE, quote
