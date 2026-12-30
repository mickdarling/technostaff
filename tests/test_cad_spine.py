"""The thermal spine option: closed parts, one set of sizes with the heat study, and it fits the staff."""

import json
import math
import xml.etree.ElementTree as ET
from itertools import combinations
from pathlib import Path

import pytest

from cad import assembly as asm
from cad import fasteners
from cad.kernel import read_stl
from sim import spine

CAD = Path(__file__).resolve().parent.parent / "cad"
MANIFEST = json.loads((CAD / "manifest.json").read_text(encoding="utf-8"))
S = asm.dims("spine")
MOVING = (*asm.SPINE, *asm.SPINE_MOVED)


@pytest.fixture(scope="module")
def blade():
    """The printed file is centred. Moved back out to where the blade stands from the shaft's axis."""
    points = read_stl(CAD / "stl" / "spine_blade.stl").points
    out = asm.place("spine_blades", option="spine").hi[0] - max(x for x, _, _ in points)
    low = min(z for _, _, z in points)
    return [(x + out, y, z - low) for x, y, z in points]


@pytest.fixture(scope="module")
def collar():
    return read_stl(CAD / "stl" / "thermal_spine_collar.stl")


# --- closed, and the same in the model and in the CAD --------------------

@pytest.mark.parametrize("name", ["thermal_spine_collar", "spine_blade", "spine_shoe"])
def test_the_parts_are_closed(name):
    mesh = read_stl(CAD / "stl" / f"{name}.stl")
    assert mesh.problems() == {} or not mesh.problems()
    assert mesh.shells() == 1
    assert mesh.volume() * 2.70e-3 == pytest.approx(MANIFEST[name]["mass_g"], rel=0.01)


def test_the_heat_study_uses_the_drawn_sizes():
    b = spine.BLADES
    assert [1e3 * x for x in (b.thick, b.root, b.tip, b.bore, b.length)] == pytest.approx(
        [S["sp_t"], S["tube_od"], S["sp_od"], S["carbon_id"], S["sp_len"]], abs=0.01)
    assert b.count == S["sp_n"]
    rows = [(z + S["sp_over"], z + S["sp_over"] + S["sp_len"]) for z in S["sp_z"]]
    assert [1e3 * z for row in spine.ROWS for z in row] == pytest.approx([z for row in rows for z in row])
    assert 1e3 * spine.RING_WALL == S["sp_wall"] and 1e3 * spine.RING_LENGTH == S["sp_len"] + 2 * S["sp_over"]
    low = S["compute_z"] + 13
    assert [1e3 * z for z in spine.SHOE] == pytest.approx([low, low + S["shoe_len"]], abs=0.5)
    assert 1e3 * (spine.PIPE[1] - spine.PIPE[0]) == pytest.approx(S["sp_pipe_len"], abs=0.5)
    slots = spine.Slotted()
    assert 1e3 * slots.width == S["sp_slot"] and 1e3 * slots.length == pytest.approx(S["sp_len"] + 0.4, abs=0.05)
    assert 1e3 * spine.KEY == S["sp_key_z"]


def test_the_heat_pipes_run_upward_from_the_shoe_through_both_collars():
    pipes, shoe, collars = (asm.place(i, option="spine") for i in ("heat_pipes", "spine_shoe", "spine_collars"))
    assert pipes.lo[2] < shoe.hi[2] - 50.0
    assert pipes.hi[2] > S["sp_z"][1] + 0.85 * (S["sp_len"] + 2 * S["sp_over"])
    assert shoe.hi[2] < collars.lo[2]


# --- safe to touch, possible to make --------------------

def test_every_blade_edge_a_hand_can_reach_is_round(blade):
    """Outside the carbon, each point lies 1 mm from the flat sheet in the blade's middle."""
    half, corner, tip, tall = S["sp_t"] / 2, S["sp_corner"], S["sp_od"] / 2, S["sp_len"]
    checked = 0
    for x, y, z in blade:
        if x < S["tube_od"] / 2 + 0.5:
            continue
        r = corner - half
        along, up = x - (tip - corner), abs(z - tall / 2) - (tall / 2 - corner)
        beyond = math.hypot(max(along, 0), max(up, 0)) - r if along > 0 and up > 0 else max(along, up) - r
        checked += 1
        assert math.hypot(max(beyond, 0), y) == pytest.approx(half, abs=0.03), (x, y, z)
    assert half >= 1.0 and checked > 100


def test_blades_stop_flush_with_the_camera_ring(blade):
    assert max(x for x, _, _ in blade) == pytest.approx(S["body_od"] / 2, abs=1e-3)


def test_a_blade_passes_its_slot_without_touching_carbon():
    tube, blades = (asm.place(i, option="spine") for i in ("spine_tube", "spine_blades"))
    assert asm.overlap(tube, blades) == pytest.approx(0.0, abs=0.5)
    assert S["sp_slot"] - S["sp_t"] == pytest.approx(0.4)  # 0.2 on each side for the silicone
    assert S["sp_slot"] * S["sp_n"] / (math.pi * S["tube_od"]) < 0.15


def test_the_collar_slides_into_the_carbon_with_room_for_glue_and_beads(collar):
    r = max(math.hypot(x, y) for x, y, _ in collar.points)
    assert S["carbon_id"] / 2 - r == pytest.approx(S["sp_fit"], abs=0.01)
    assert S["sp_fit"] > 0.1  # the glass beads


def test_a_blade_goes_in_after_the_collar(blade):
    """It is pushed straight in through its slot: no part of it is wider than the slot."""
    assert max(y for _, y, _ in blade) - min(y for _, y, _ in blade) < S["sp_slot"]
    assert max(z for _, _, z in blade) - min(z for _, _, z in blade) < S["sp_len"] + S["sp_slot"] - 1.9


# --- it fits --------------------

def _clash(pair):
    a, b = pair
    return pair, asm.overlap(asm.place(a, option="spine"), asm.place(b, option="spine"))


def test_nothing_collides_with_the_spine_fitted(pool):
    near = dict.fromkeys([*asm.fixed("spine"), *asm.FERRULE, "pan_housing"])
    jobs = [(a, b) for a, b in combinations(near, 2) if a in MOVING or b in MOVING]
    assert len(jobs) > 100
    hits = {pair: round(v, 1) for pair, v in pool.map(_clash, jobs, chunksize=4) if v > asm.TOUCH_MM3}
    assert hits == {}


def _blocked(k):
    return fasteners.blocked(fasteners.SPINE_SCREWS[k])


def test_a_driver_reaches_the_spine_screws(pool):
    jobs = {s.step: pool.submit(_blocked, k) for k, s in enumerate(fasteners.SPINE_SCREWS)}
    assert {step: job.result() for step, job in jobs.items() if job.result()} == {}


def test_the_grip_is_on_plain_carbon_above_the_blades():
    top = S["sp_z"][1] + S["sp_len"] + 2 * S["sp_over"]
    assert S["stop_z"] - 120 > top
    # Without the switch the staff is the approved one.
    plain = asm.dims()
    assert plain["spine"] == 0 and not set(asm.SPINE) & set(asm.ITEMS)


# --- pictures --------------------

def test_the_assembly_sheet_is_drawn_and_dimensioned():
    root = ET.parse(CAD / "drawings" / "thermal_spine.svg").getroot()
    words = " ".join(t.text or "" for t in root.iter("{http://www.w3.org/2000/svg}text"))
    for size in ("690", "710", "870", "890", "905", "940", "1100"):
        assert size in words.replace(",", ""), size
    assert "Ø" in words and "heat pipe" in words.lower() and "carbon" in words.lower()


def test_the_render_is_a_full_size_picture():
    data = (CAD / "renders" / "thermal_spine.png").read_bytes()
    assert data[:8] == b"\x89PNG\r\n\x1a\n"
    assert (int.from_bytes(data[16:20], "big"), int.from_bytes(data[20:24], "big")) == (1500, 1300)
    assert len(data) > 200_000  # not an empty frame
