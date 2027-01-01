"""The open crown's wiring: nothing that lights the laser leaves the closed neck, every cable reaches, and the two
switches under its lid let go in time."""
import csv
import math
import re
from dataclasses import replace
from pathlib import Path

import pytest

from cad import assembly as asm
from cad.open_crown import place
from hardware.electrical import boards, harness, power
from hardware.electrical import cover_switch as cover
from hardware.electrical import interlock_logic as logic
from procurement import crown as shop
from procurement import master
from sim import open_crown as study

ROOT = Path(__file__).resolve().parent.parent
PAGE = re.sub(r"[*`]", "", (ROOT / "docs/OPEN_CROWN.md").read_text(encoding="utf-8"))
D = asm.dims("crown")
LIGHTS = {"LASER_V", "LAS_SW", "LAS_S", "LAS_M", "L5V", "LASER_ON_N", "3V3_SAFE", "PD_A", "PD_B", "COVER_A", "COVER_B",
          "FILTER_OK"}
ON_THE_FINS = [c for c in harness.CROWN_CABLES if "crown." in c.a.at + c.b.at or "_driver." in c.a.at]


# --- what goes where ------------------------------------------------------------------------------------------

def test_nothing_above_the_lid_can_light_the_laser():
    """Neither its supply nor a signal that the interlock trusts."""
    assert {c.id for c in ON_THE_FINS} == {"W48", "W41", "W42", "W25", "W26", "W27", "W24"}
    for c in ON_THE_FINS:
        assert not LIGHTS & ({n for n, _ in c.wires} | set(c.nets)), c.id
    assert not LIGHTS & {n for c in boards.CROWN.components.values() for n in c.pins.values()}
    assert LIGHTS & set(harness.CROWN_BY_ID["W20"].nets) and harness.CROWN_BY_ID["W20"].b.at == "head.J1"


def test_the_shafts_harness_is_the_same_for_both_heads():
    """So it stays right if the other head is ever wanted."""
    for c in harness.CABLES:
        if c.group in ("trunk", "battery", "ring", "dock") and c.id not in ("W17", "W41", "W42"):
            assert harness.CROWN_BY_ID[c.id] == c
            assert c.length("crown") == c.length("spine"), c.id
    text = (ROOT / "docs/OPEN_CROWN.md").read_text(encoding="utf-8")
    assert f"Of the {len(harness.CROWN_CABLES)} cables {len(harness.CROWN_CHANGED)} differ" in text


def test_only_the_named_sockets_stay_empty():
    used = {e.at for c in harness.CROWN_CABLES for e in (c.a, c.b)}
    made = {f"{b.name}.{c.ref}" for b in (*boards.MADE, boards.CROWN) for c in b.components.values() if c.ref[0] == "J"}
    assert made - used == set(harness.EMPTY)
    assert {k.split(".")[1] for k in harness.EMPTY if k.startswith("head.")} == {"J4", "J5", "J20"}
    assert "Three of its sockets stay empty: J4, J5 and J20" in PAGE


@pytest.mark.parametrize("c", harness.CROWN_CABLES, ids=lambda c: c.id)
def test_every_wire_has_a_pin_at_both_ends_and_a_plug_that_takes_it(c):
    rows = harness.conductors(c)
    assert all(r["from_pin"] and r["to_pin"] for r in rows)
    for end in (c.a, c.b):
        assert end.how != "gh" or all(26 <= g <= 30 for _, g in c.wires)


@pytest.mark.parametrize("socket", ["S", "W"])
@pytest.mark.parametrize("turned", [False, True])
def test_the_crown_boards_ribbon_is_safe_in_the_wrong_socket(socket, turned):
    nets = logic.socket("crown", "J20")
    assert nets == logic.socket("ring", "J20")[::-1] == boards.RIBBON_WORK
    other = {"S": boards.RIBBON_SAFE, "W": boards.RIBBON_WORK}[socket]
    assert logic.feeds_projector(logic.crossed(nets, other, turned)) in ("", "fuse")


# --- how long, how thick, how many amperes ----------------------------------------------------------------------

def test_ready_made_cables_reach():
    for c in harness.CROWN_CABLES:
        assert not c.stock_mm or c.length("crown") + 25 <= c.stock_mm, c.id
    old = harness.BY_ID["W17"]
    assert harness.CROWN_BY_ID["W17"].length("crown") > old.stock_mm  # the 3 ft cable of today's head is too short


def test_spare_video_cable_lies_in_the_neck():
    """As a flat coil on the camera core, under the head board and outside its outline, bent no tighter than 25 mm."""
    c = harness.CROWN_BY_ID["W17"]
    spare = c.stock_mm - c.length("crown")
    turns = spare / (math.pi * 60.0)
    assert 3.0 < turns < 4.5 and "0.7 m of video cable in the neck, as four turns 60 mm across" in PAGE
    layers = math.ceil(turns / 2)  # two turns beside each other
    core, board = place("camera_core").hi[2], place("crown_electronics").lo[2]
    assert layers * c.od <= board - core + 0.5
    bore = 0.5 * D["oc_neck_od"] - D["oc_neck_wall"]
    assert 30.0 + c.od < bore and 30.0 - c.od > 25.0


def test_tilt_wires_twist_in_the_motor():
    thick, short = harness.twisting(), harness.twist_takes()
    assert thick < 0.7 * harness.MOTOR_HOLE and short < 1.0
    assert f"{thick:.1f} mm thick in a hole of [{harness.MOTOR_HOLE} mm]" in PAGE
    assert f"That takes up {short:.1f} mm" in PAGE
    names = {n for k in ("W26", "W27") for n, _ in harness.CROWN_BY_ID[k].wires}
    assert len(names) == 8 and "Only the tilt motor's eight wires have to turn" in PAGE


def test_the_study_counts_the_ways_of_the_real_ribbon():
    assert study.SUPPLY["motors"][0] == boards.RIBBON_WORK.count("VMOT")
    assert study.SUPPLY["deck camera and sensor"][0] == boards.RIBBON_WORK.count("5V_SYS")
    assert boards.RIBBON_WORK.count("GND") >= 5 and len(boards.RIBBON_WORK) == study.RIBBONS[0].ways
    for ways, _, _, most in study.SUPPLY.values():
        assert most / ways <= power.RIBBON_AMPS


# --- the board in the hub ----------------------------------------------------------------------------------------

def test_the_board_is_the_size_the_hub_leaves_for_it():
    assert list(boards.CROWN.size_mm) == list(D["oc_board"][:2])
    spec = (ROOT / "hardware/electrical/pcb_spec.md").read_text(encoding="utf-8")
    w, h = boards.CROWN.size_mm
    assert f"{w:g} × {h:g} | {boards.CROWN.layers} | 1.6" in spec
    room, tall = D["oc_deck_z"] - place("crown_board").hi[2], place("crown_board").hi[2] - place("crown_board").lo[2]
    assert f"no higher than {tall - 1.6:.1f} mm: the wires need the {room:.1f} mm between them and the metal" in spec
    screw = 6.0 - 1.6  # M2 x 6 through the board
    assert screw < D["oc_floor_t"] + D["oc_boss"] - 0.8  # the hole stops 0.8 mm above the hub's underside


@pytest.mark.parametrize("other", ["crown_hub", "crown_drives", "crown_fins", "crown_films", "crown_deck", "pan_motor",
                                   "top_bearing"])
def test_the_board_touches_nothing_in_the_hub(other):
    assert asm.overlap(place("crown_board"), place(other)) <= asm.TOUCH_MM3


def test_its_parts_and_plugs_can_be_bought():
    with (ROOT / "hardware/electrical/crown_pcb_bom.csv").open(newline="", encoding="utf-8") as f:
        rows = list(csv.DictReader(f))
    assert all(r["mpn"] for r in rows) and sum(int(r["quantity"]) for r in rows) == len(boards.CROWN.components)
    assert shop.wiring() == []


def test_the_shop_check_notices_a_missing_cable(monkeypatch):
    fewer = tuple(x for x in master.crown() if x.part_id != "hdmi_slim_6ft")
    monkeypatch.setattr(master, "crown", lambda: fewer)
    assert any(line.startswith("hdmi_slim_6ft") for line in shop.wiring())


# --- the switches under the lid ------------------------------------------------------------------------------------

@pytest.mark.parametrize("pair", [cover.turning(), cover.still()], ids=lambda p: p.name)
def test_switches_feel_the_cover_and_let_go_in_time(pair):
    for i in (0, 1):
        assert cover.closed(pair, i), pair.name
        assert 0 < cover.opens(pair, i) < pair.free + 0.5, pair.name


def test_a_magnet_over_the_middle_would_not_work_them():
    """As the crown's lid was first drawn: upright, 2.5 x 3 mm, over the middle of both switches."""
    first = replace(cover.still(), wide=2.5, tall=3.0, lying=False, below=(3.5, 3.5))
    assert not any(cover.closed(first, i) for i in (0, 1))
    assert cover.felt(replace(first, across=(0.0, 0.0)), 0) < 1e-6
    aside = replace(first, along=6.0, across=(0.0, 0.0))
    assert cover.felt(aside, 0) > 5 * max(cover.felt(first, i) for i in (0, 1))


def test_field_of_a_far_magnet_is_a_dipoles():
    pair = replace(cover.still(), wide=2.0, tall=2.0, lying=False)
    strength = 1000 * cover.REMANENCE * math.pi * 1.0**2 * 2.0 / (4 * math.pi)  # mT mm3
    x, z = 30.0, -40.0
    r = math.hypot(x, z)
    assert cover.field(pair, x, 0.0, z + 1.0) == pytest.approx(strength * 3 * x * z / r**5, rel=0.01)
    lying = replace(pair, lying=True)
    assert cover.field(lying, 0.0, 0.0, -40.0) == pytest.approx(-strength / 40.0**3, rel=0.01)


def test_page_says_where_the_switches_may_sit():
    low, high = zip(*(cover.window(doubt) for doubt in cover.DOUBT))
    assert (min(low), max(high)) == (3.0, 7.0) and "anywhere from 3 to 7 mm below the magnet" in PAGE
    at = cover.window(1.0)
    assert at[0] <= D["oc_reed_drop"] <= at[1]
    open_by = max(cover.opens(cover.still(), i) for i in (0, 1))
    assert f"The laser is off when the lid has risen {open_by:.1f} mm" in PAGE and open_by < D["oc_skirt"]
    assert f"The lid's skirt leaves the neck at {D['oc_skirt']:g} mm" in PAGE


def test_the_switches_and_the_magnet_are_where_the_sum_puts_them():
    reeds, d = place("reed_switches"), D
    middle = [0.5 * (a + b) for a, b in zip(reeds.lo, reeds.hi)]
    assert math.hypot(*middle[:2]) == pytest.approx(d["oc_reed_r"], abs=0.1)
    skirt = d["tilt_z"] + d["oc_rim"] - d["oc_skirt"]
    assert skirt + 0.5 * d["oc_magnet"][0] - middle[2] == pytest.approx(d["oc_reed_drop"], abs=0.05)
    assert asm.overlap(reeds, place("crown_neck")) <= asm.TOUCH_MM3
