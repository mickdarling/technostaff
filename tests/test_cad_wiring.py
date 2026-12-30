"""Boards, wiring, sensors and dock contacts have room to spare, not just room.

``test_cad_fit`` and ``test_cad_spine`` prove that nothing overlaps. These tests ask for clearance: the same parts made
fatter must still fit, plugs must have somewhere to go, and springs must never bottom out.
"""

import math

import pytest

from cad import assembly as asm
from cad.kernel import prism
from cad.parts import values
from cad.scad import Program
from hardware.electrical import harness

D = asm.dims()
S = asm.dims("spine")
BESIDE_LOOMS = ("compute_sled", "processor", "accelerator", "supply_and_fan", "safety_sled", "interlock_board", "relay",
                "protection_board", "main_fuse", "key_switch", "stop_button", "switch_saddles")


def rod(d, h):
    """A round probe along z, from 0 to h."""
    return prism([(d / 2 * math.cos(k * math.pi / 12), d / 2 * math.sin(k * math.pi / 12)) for k in range(24)], 0.0, h)


def reach(item, option=""):
    """How far from the shaft's axis an item gets."""
    return max(math.hypot(x, y) for f in asm.place(item, None, option).facets for x, y, _ in f.verts)


# --- the two bundles --------------------

def _fat(job):
    """One pair, with both bundles thicker than they are."""
    option, loom, other = job
    more = {"loom_safe": [9.0, 8.0], "loom_work": 9.5}
    staff = Program(asm.SCAD / "assembly.scad", {**more, **({option: 1.0} if option else {})})
    return job, asm.overlap(staff.solid(f"at_{loom}"), staff.solid(f"at_{other}"))


@pytest.mark.parametrize("option", ["", "spine"])
def test_each_bundle_could_be_a_millimetre_thicker(pool, option):
    shaft = ("spine_tube", "spine_collars", "heat_pipes", "spine_shoe") if option else ("shaft_tube", "heat_shoe")
    jobs = [(option, loom, other) for loom in ("safety_loom", "work_loom") for other in (*BESIDE_LOOMS, *shaft)]
    # The work bundle fits its strip beside the fan exactly, so there it gets no extra.
    allowed = {("work_loom", "compute_sled"), ("work_loom", "supply_and_fan")}
    tight = {j[1:]: round(v, 1) for j, v in pool.map(_fat, jobs, chunksize=2) if v > asm.TOUCH_MM3}
    assert set(tight) <= allowed, tight


@pytest.mark.parametrize("option", ["", "spine"])
def test_the_two_bundles_never_touch(option):
    assert asm.overlap(asm.place("safety_loom", None, option), asm.place("work_loom", None, option)) == 0.0


def test_the_bundles_are_drawn_as_thick_as_the_cut_list_makes_them():
    z = S["compute_z"]
    assert harness.bundle(z + 2, "spine", "safety") <= S["loom_safe"][0]
    assert harness.bundle(z + 120, "spine", "safety") <= S["loom_safe"][1]
    assert harness.bundle(z + 120, "spine", "work") <= S["loom_work"]


@pytest.mark.parametrize("option", ["", "spine"])
def test_the_interlocks_bundle_runs_straight_through_the_notch(option):
    d = asm.dims(option)
    loom, sled = asm.place("safety_loom", None, option), values("compute_sled")

    def centre(z):
        ring = [(x, y) for f in loom.facets for x, y, h in f.verts if abs(h - z) < 0.1]
        return [sum(p[i] for p in ring) / len(ring) for i in (0, 1)]

    below, above = centre(d["compute_z"] - 1.0), centre(d["compute_z"] + 72.0)
    assert below == pytest.approx(above, abs=0.2) and below == pytest.approx([d["notch_x"], 0.0], abs=0.2)
    assert sled.adapter_z + 62.0 <= 74.0  # past the tallest part of the accelerator


# --- the interlock's sled --------------------

def test_everything_on_the_sleds_stays_inside_the_shaft():
    sled = D["sled_r"]
    assert sled < D["tube_id"] / 2 < D["carbon_id"] / 2
    for item in ("interlock_board", "relay", "protection_board", "main_fuse", "battery_wires"):
        assert reach(item) < sled, (item, round(reach(item), 2))
    for item in ("supply_and_fan", "safety_loom", "work_loom"):
        for option in ("", "spine"):
            assert reach(item, option) < D["tube_id"] / 2 - 0.5, (item, option)


def test_the_interlock_board_sits_on_its_bosses():
    sled = values("safety_sled")
    board = asm.place("interlock_board")
    base = asm.place("safety_sled")
    z = D["safety_z"] + D["ilk_z"]
    assert board.lo[2] == pytest.approx(z) and board.lo[0] == pytest.approx(D["ilk_x"])
    for y in (-sled.boss_y, sled.boss_y):
        for h in sled.boss_z:
            # A 1 mm slice just behind the board is solid at the boss, and open 5 mm beside it.
            probe = rod(3.0, 1.0).transform(((0, 0, 1, D["ilk_x"] - 1.0), (1, 0, 0, y),
                                             (0, 1, 0, D["safety_z"] + h)))
            assert asm.overlap(probe, base) > 3.0  # 7 mm2 less the screw's hole
            beside = probe.transform(((1, 0, 0, 0), (0, 1, 0, 0), (0, 0, 1, 9.0)))
            assert asm.overlap(beside, base) < 0.1
    assert D["ilk_x"] - sled.web_x - sled.web_t == pytest.approx(2.0)  # trimmed leads fit behind it


def test_plugs_and_wires_have_room_at_both_ends_of_the_board():
    sled = values("safety_sled")
    assert D["ilk_z"] - sled.disc_t >= 12.0  # a Micro-Fit plug and its bend, below
    top = D["safety_z"] + D["ilk_z"] + D["ilk_board"][1]
    assert S["compute_z"] - top >= 16.0  # and above, before the next sled


def test_the_protection_board_clears_the_tie_rods_nut():
    board = asm.place("protection_board")
    nut = rod(6.4, 5.0).transform(((1, 0, 0, -10.6), (0, 1, 0, 0), (0, 0, 1, D["safety_z"] + 5.0)))
    assert asm.overlap(nut, board) == 0.0 and asm.overlap(nut, asm.place("safety_sled")) < 0.1


# --- the head's sensors --------------------

def test_the_photodiodes_look_into_the_space_under_the_glass():
    """From the face of each diode to the middle of the beam's path, and nothing in between."""
    holder, glass = asm.place("filter_holder"), asm.place("filter_glass")
    diodes = asm.place("photodiodes")
    y0, z0 = diodes.lo[1], 0.5 * (diodes.lo[2] + diodes.hi[2])
    assert glass.lo[2] > diodes.hi[2] - 0.6  # they lie below it
    for x in (-3.0, 3.0):
        length = y0 - D["filter_y"]
        ray = rod(1.0, length).transform(((1, 0, 0, x), (0, 0, 1, D["filter_y"]), (0, -1, 0, z0)))
        assert asm.overlap(ray, holder) == 0.0
    # Black plastic lies behind them, apart from the groove for their leads.
    assert holder.hi[1] - diodes.hi[1] > 10.0


def test_the_photodiodes_do_not_reach_into_the_beam():
    bore = 10.5
    diodes = asm.place("photodiodes")
    corner = min(math.hypot(x, y - D["filter_y"]) for f in diodes.facets for x, y, _ in f.verts)
    assert corner > bore - 1.0  # flush with the wall of the bore, to within a millimetre


def test_the_filter_sensor_faces_the_edge_of_the_glass_closely():
    eye, glass = asm.place("filter_eye"), asm.place("filter_glass")
    gap = glass.lo[0] - eye.hi[0]
    assert 0.1 < gap < 1.0  # the sensor's best distance is about 1 mm
    assert eye.lo[2] < 0.5 * (glass.lo[2] + glass.hi[2]) < eye.hi[2]


def test_the_cover_switches_lie_under_the_magnet():
    reeds, base, shell = (asm.place(i) for i in ("reed_switches", "head_base", "crown_shell"))
    assert reeds.hi[2] < base.hi[2]  # below the surface, so the shroud's block cannot crush them
    assert reeds.lo[0] < -D["shell_bolt_r"] < reeds.hi[0]
    assert shell.lo[2] < reeds.hi[2] + 5.0  # the magnet's hole is right above


def test_the_interface_boards_clear_everything_that_turns_past_them():
    """The head's board turns with the head. The ring's stands still under the spindle."""
    head = asm.place("head_electronics")
    turning = max(math.hypot(x, y) for f in head.facets for x, y, _ in f.verts)
    assert turning < D["head_ir"] - 5.0
    ring = asm.place("ring_electronics")
    assert ring.hi[2] < asm.place("camera_core").lo[2]


def test_the_ring_board_slides_into_its_grooves():
    c = values("camera_ring")
    assert D["ring_board"][1] / 2 > 24.2 + 1.5  # at least 1.5 mm of board in each groove
    assert c.rail_top - c.bay >= D["ring_board"][2]


# --- the dock --------------------

def test_the_dock_pins_are_pressed_but_never_flat():
    """3 mm of travel is all that the pins on the market have, and makers advise 0.8 to 2.5."""
    contact, block = D["tip_t"], D["dock_block"]
    free = contact + D["pin_squeeze"]
    flat = free - D["pin_travel"]
    worn = contact - 0.5  # the rubber ring half a millimetre thinner
    assert free - contact >= 0.8 and free - worn <= 2.54
    assert worn > flat >= block + 2.0
    assert asm.place("dock_contacts").hi[2] == pytest.approx(contact)


def test_the_dock_block_goes_through_the_base_and_inside_the_rubber_ring():
    block = D["dock_hole"] - 1
    assert block < D["tip_id"] - 2
    assert D["dock_block"] < D["tip_t"] - 3  # a puddle on the base stays below the contacts


# --- the switches --------------------

def test_a_switch_screws_into_its_saddle():
    """Nobody can hold a nut inside the shaft, so the saddle has the thread, with enough turns for the stop button."""
    c = values("switch_saddle")
    assert D["saddle_min"] >= 3.0  # turns of a 1 mm thread at the thinnest place
    assert c.saddle_tap == 15.0 < D["switch_d"]
    for item in ("stop_button", "key_switch"):
        assert asm.overlap(asm.place(item), asm.place("switch_saddles")) < asm.TOUCH_MM3
