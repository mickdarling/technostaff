"""The finned radiator option: safe to touch, possible to machine, and it fits the staff."""

import json
import math
from itertools import combinations
from pathlib import Path

import pytest

from cad import assembly as asm
from cad import fasteners
from cad.kernel import read_stl
from sim import thermal
from sim.thermal import COLLAR

CAD = Path(__file__).resolve().parent.parent / "cad"
MANIFEST = json.loads((CAD / "manifest.json").read_text(encoding="utf-8"))
D = asm.dims()
FINNED = asm.dims("radiator")
CUTTER = 8.0  # mm, a stock end mill
MOVING = (*asm.RADIATOR, *asm.MOVED)


@pytest.fixture(scope="module")
def points():
    return read_stl(CAD / "stl" / "radiator_collar.stl").points


# --- one set of sizes ----------------------------------------------------------------------------

def test_the_heat_study_uses_the_drawn_sizes():
    assert COLLAR.count == D["fin_n"]
    assert [1e3 * x for x in (COLLAR.thick, COLLAR.root, COLLAR.tip, COLLAR.bore, COLLAR.length)] == pytest.approx(
        [D["fin_t"], D["fin_root"], D["fin_od"], D["tube_id"], D["fin_len"]], abs=0.01)
    assert [1e3 * x for x in (thermal.BAND, thermal.NECK, thermal.SPIGOT, thermal.LAP)] == pytest.approx(
        [D["rad_band"], D["rad_neck"], D["socket_h"], D["rad_lap"]])
    assert 1e3 * thermal.SHOE == D["shoe_len"]
    shoe = FINNED["compute_z"] + 13 + D["shoe_len"] / 2  # its middle above the floor
    assert 1e3 * (thermal.FOOT + thermal.shafts()["along_carbon"].shoe) == pytest.approx(shoe, abs=0.5)
    today = D["compute_z"] + 13 + D["shoe_len"] / 2
    assert 1e3 * (thermal.FOOT + thermal.shafts()["bare_065"].shoe) == pytest.approx(today, abs=0.5)


def test_the_heat_study_weighs_the_drawn_part():
    pieces = thermal.collar(COLLAR)
    assert sum(p.grams for p in pieces) == pytest.approx(MANIFEST["radiator_collar"]["mass_g"], rel=0.02)
    lower = thermal.shafts()["along_carbon"].pieces[0]
    assert 1e3 * lower.length == pytest.approx(MANIFEST["lower_tube"]["size_mm"][2], abs=0.5)
    assert lower.grams == pytest.approx(MANIFEST["lower_tube"]["mass_g"], rel=0.01)


# --- safe to touch, possible to cut ----------------------------------------------------------------

def test_every_fin_edge_is_round(points):
    """Each point of a fin lies 1 mm from the flat sheet in its middle, so no edge is sharper than R1.0."""
    half, corner = D["fin_t"] / 2, D["fin_corner"]
    tip, low = D["fin_od"] / 2, D["rad_band"]
    high = low + D["fin_len"]
    pitch = 2 * math.pi / D["fin_n"]
    checked = 0
    for x, y, z in points:
        a = (math.floor(math.atan2(y, x) / pitch) + 0.5) * pitch  # the fin whose sector this is
        out, side = x * math.cos(a) + y * math.sin(a), y * math.cos(a) - x * math.sin(a)
        if out < D["fin_root"] / 2 + 1.0 or not low - 0.5 < z < high + 0.5:
            continue  # the wall, the band's cone and the spigot
        if abs(side) > half + 0.01:
            continue  # the cone below the fins
        # Nearest point of the sheet: a rectangle, `half` inside the fin all round, with rounded outer corners.
        r = corner - half
        middle = 0.5 * (low + high)
        along, up = out - (tip - corner), abs(z - middle) - (0.5 * D["fin_len"] - corner)
        beyond = math.hypot(max(along, 0), max(up, 0)) - r if along > 0 and up > 0 else max(along, up) - r
        checked += 1
        assert math.hypot(max(beyond, 0), side) == pytest.approx(half, abs=0.03), (x, y, z)
    assert half >= 1.0
    assert checked > 100 * D["fin_n"]


def test_a_stock_cutter_makes_the_slots():
    pitch = math.pi / D["fin_n"]
    root, tall = D["fin_root"] / 2, (D["fin_od"] - D["fin_root"]) / 2
    floor = 2 * root * math.sin(pitch) - D["fin_t"] * math.cos(pitch)  # the narrowest part, between two flat faces
    assert floor > CUTTER
    assert tall / floor < 2.0
    assert (D["fin_root"] - D["tube_id"]) / 2 > 2.0  # wall left under the slots


def test_it_is_flush_with_the_camera_ring(points):
    assert D["fin_od"] == D["body_od"]
    assert max(math.hypot(x, y) for x, y, _ in points) <= D["body_od"] / 2 + 1e-3
    assert max(z for _, _, z in points) + FINNED["rad_z"] == pytest.approx(D["tube_top_z"])


def test_it_can_be_turned_from_stock_tube(points):
    """3 in outside, 0.75 in wall, a foot long."""
    r = [math.hypot(x, y) for x, y, _ in points]
    assert max(r) < 76.2 / 2 + 1e-3 and min(r) > 76.2 / 2 - 19.05 - 1e-3
    assert max(z for _, _, z in points) < 304.8 - 5.0


# --- it fits ------------------------------------------------------------------------------------------

def _clash(pair):
    a, b = pair
    return pair, asm.overlap(asm.place(a, option="radiator"), asm.place(b, option="radiator"))


def test_nothing_collides_with_the_radiator_fitted(pool):
    """Everything the option adds or moves, against everything it could meet."""
    near = [*asm.fixed("radiator"), "pan_housing"]
    jobs = [(a, b) for a, b in combinations(near, 2) if a in MOVING or b in MOVING]
    assert len(jobs) > 100
    hits = {pair: round(v, 1) for pair, v in pool.map(_clash, jobs, chunksize=4) if v > asm.TOUCH_MM3}
    assert hits == {}


def _blocked(k):
    return fasteners.blocked(fasteners.RADIATOR_SCREWS[k])


def test_a_driver_reaches_the_radiator_screws(pool):
    jobs = {s.step: pool.submit(_blocked, k) for k, s in enumerate(fasteners.RADIATOR_SCREWS)}
    assert {step: job.result() for step, job in jobs.items() if job.result()} == {}


def test_the_hand_stays_below_the_warm_metal():
    """The emergency stop and the grip sit on carbon, clear of the band."""
    assert FINNED["stop_z"] + 12 < FINNED["rad_z"]
    assert FINNED["stop_z"] < D["stop_z"]
    assert FINNED["key_z"] == D["key_z"]
    # Without the switch the staff is the approved one.
    assert D["radiator"] == 0 and "radiator_collar" not in asm.ITEMS and "lower_tube" not in asm.ITEMS
