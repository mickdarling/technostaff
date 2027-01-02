"""The flashlight crown as parts: it fits, light gets out of it both ways, and its files are what the sources draw."""

import json
import re
from collections import defaultdict

import pytest

from cad import assembly as asm
from cad import axial_crown as crown
from cad.kernel import read_stl
from sim import axial_flashlight as study
from tests.near import difference

REPORT = json.loads(crown.RESULTS.read_text(encoding="utf-8"))
D = crown.D


# --- it fits ----------------------------------------------------------------------------------------------------------

def test_nothing_collides(pool):
    """Every pair that could meet, with the mirror from its lowest aim to its hard stop and the ring all the way."""
    jobs = sorted(crown.jobs(), key=lambda j: j[:2])
    worst = defaultdict(float)
    for a, b, _, _, shared in pool.map(crown.clash, jobs, chunksize=8):
        worst[a, b] = max(worst[a, b], shared)
    assert {pair: round(v, 1) for pair, v in worst.items() if v > asm.TOUCH_MM3} == {}


def test_every_new_item_is_tried():
    """Only the deck shares no height with anything: things stand on it or hang under it."""
    seen = {n for j in crown.jobs() for n in j[:2]}
    assert {*crown.TILT, *crown.PAN, *crown.STILL} - seen == {"axial_deck"}
    assert {"crown_fins", "crown_cable_fin"} <= seen
    assert crown.PARK in crown.TILTS and crown.STOP == max(crown.TILTS)
    deck = crown.place("axial_deck")
    for other in ("axial_hub", "axial_pan_motor", "axial_camera", "axial_tof", "axial_board", "crown_posts"):
        assert asm.overlap(deck, crown.place(other)) <= asm.TOUCH_MM3, other


def test_no_item_of_the_open_crown_is_forgotten():
    """The fin with the cables was, when it became a part of its own. Only what ends below the lid may be left out."""
    left = {i for i in (*asm.CROWN, *asm.CROWN_MOVED) if i not in crown.KEPT + crown.OUT + crown.PAN}
    left -= {"trunnion_pin", "trunnion_bearing"}  # on the open crown's own yoke, which is not used
    lid = crown.place("crown_lid").hi[2]
    assert all(crown.place(i).hi[2] < lid for i in left), left


def test_the_tray_passes_over_the_lid():
    """At every tilt, not only at the nine of ``TILTS``. The lid lies over the filter."""
    top = max(crown.place(i).hi[2] for i in ("crown_lid", "filter_glass"))
    low = {el: crown.place("axial_tray", float(el)).lo[2] - top for el in range(74, int(crown.STOP) + 1, 4)}
    assert min(low.values()) > 1.2
    real = min(v for el, v in low.items() if el <= crown.PARK)
    assert 0.0 <= real - study.over_the_lid() < 0.6  # the model goes 1.5° further, and its tray is a little larger


def test_what_is_left_out_cannot_meet():
    """``jobs`` skips a pair if the rings that both sweep have nothing in common. Try some that it skips."""
    assert not crown._may_meet("axial_deck", "crown_lid", None)
    assert not crown._may_meet("axial_tray", "axial_deck", crown.PARK)
    for a, b, el in (("axial_deck", "crown_lid", None), ("axial_yoke", "crown_fins", None)):
        if not crown._may_meet(a, b, el):
            assert crown.clash((a, b, el, 45.0))[-1] <= asm.TOUCH_MM3


def test_a_tray_at_the_first_place_hits_the_lid():
    """The place that looked free in a cut along the staff: 8 mm lower than the tray may come."""
    low = crown._moved(crown.place("axial_tray", crown.PARK), z=-8.0)
    assert asm.overlap(low, crown.place("crown_lid")) > 10 * asm.TOUCH_MM3


def test_the_puck_turns_and_clicks_without_touching(pool):
    assert [j for j in pool.map(crown.puck_clash, crown.puck_jobs()) if j[-1] > asm.TOUCH_MM3] == []


def test_the_grip_switch_misses_everything_in_the_shaft():
    """Only the shaft itself is in its way: that is the hole which has to be made."""
    switch = crown.place("aim_trigger")
    near = [i for i in asm.legless("built") if i != "spine_tube"
            and asm.place(i, option="built").lo[2] < switch.hi[2] and asm.place(i, option="built").hi[2] > switch.lo[2]]
    assert near, "something must run past it"
    assert {i: round(v, 1) for i, v in map(crown.trigger_clash, near) if v > asm.TOUCH_MM3} == {}
    assert crown.trigger_clash("spine_tube")[1] > asm.TOUCH_MM3


def test_what_turns_stays_inside_the_fins():
    room = REPORT["swept_mm"]
    assert room["mirror"] < D["oc_fin_in"] - 2.0 and room["yoke"] < D["oc_fin_in"] - 2.0
    assert crown.swept((-55, 0, 90, 114))["mirror"] <= room["mirror"] + 0.05


# --- light ------------------------------------------------------------------------------------------------------------

def test_light_goes_straight_out_of_the_real_parts():
    """With the mirror behind the light or in front of it. Only the ring's round bore takes a little of the corners."""
    assert crown.axial(0.0, grid=(9, 7))["clean"] == 1.0
    for pan in ("0", "180"):
        assert REPORT["axial"][pan]["clean"] == pytest.approx(study.straight()["out"], abs=0.01)
        assert set(REPORT["axial"][pan]["blocked"]) <= {"axial_yoke"}
    assert set(REPORT["axial_edge"]["blocked"]) == {"axial_yoke"}


def test_left_or_right_of_the_picture_the_parked_mirror_is_in_the_light():
    assert REPORT["axial"]["90"]["clean"] == pytest.approx(study.parked_at(90.0), abs=0.06)
    assert REPORT["axial"]["90"]["clean"] < 0.9


def test_a_mirror_that_is_not_parked_blocks_it():
    assert REPORT["mirror_in_the_way"]["clean"] < 0.85
    assert crown.axial(el=30.0, grid=(9, 7))["clean"] < 0.6


@pytest.mark.parametrize("el", [-20.0, 0.0, 20.0])
def test_real_parts_and_ideal_rims_agree_on_the_walls(el):
    """The model has no thickness, no screws and no arms, so it may promise a little more."""
    for pan in ("0", "90"):
        ideal = study.oc.without_fins(study.FLASH, el, (float(pan),))[0]
        assert -0.08 < REPORT["wall"][pan][f"{el:g}"] - ideal < 0.05, pan


# --- files and weights ------------------------------------------------------------------------------------------------

@pytest.mark.parametrize("name", sorted(crown.BY_NAME))
def test_files_are_what_the_sources_draw(name):
    """If this fails, run: python3 -m cad.axial_crown"""
    kept, new, row = read_stl(crown.FOLDER / f"{name}.stl"), crown.drawn(name), REPORT["parts"][name]
    assert kept.volume() == pytest.approx(new.volume(), rel=1e-3)
    assert list(kept.size) == pytest.approx(list(new.size), abs=0.02)
    assert kept.problems() == [] and kept.shells() == 1
    assert row["volume_cm3"] == pytest.approx(kept.volume() / 1000.0, abs=0.02)
    assert row["mass_g"] == pytest.approx(crown.grams(crown.BY_NAME[name], kept), abs=0.1)


def test_weights_are_the_committed_ones():
    """If this fails, run: python3 -m cad.axial_crown"""
    from sim.demo import rounded

    new = rounded({"turning": crown.turning(), "tilting": crown.tilting(), "on_the_fins": crown.on_the_fins(),
                   "difference": crown.difference()})
    assert difference(new, {k: REPORT[k] for k in new}, rel=0.01) is None


def test_the_top_still_stands_firm():
    """Far above the note of the staff itself, about 8 Hz: docs/LEGLESS_STAFF.md. And it is the lighter of the two."""
    assert 20.0 < min(REPORT["shakes_hz"].values()) < 35.0 and REPORT["difference"]["crown_g"] < 0.0


def test_the_tilt_motor_can_hold_the_glass():
    """The hanging glass is off its axis. The motors are counted on for 50 mN m: docs/ARCHITECTURE.md, 5.3."""
    assert REPORT["tilting"]["torque"] < 0.012


def test_page_quotes_the_parts():
    page = re.sub(r"[*`]", "", (crown.FOLDER.parents[1] / "docs/AXIAL_FLASHLIGHT_MODE.md").read_text(encoding="utf-8"))
    for quote in (
        f"The real parts let {100 * REPORT['axial']['0']['clean']:.0f}% of a raster of 240 points out",
        f"on the picture's very edge as well it is {100 * REPORT['axial_edge']['clean']:.0f}%: the ring's bore",
        f"It weighs {-REPORT['difference']['crown_g']:.0f} g less than the open crown's top",
        f"add {REPORT['difference']['puck_g']:.0f} g",
        f"{REPORT['turning']['grams']:.0f} g, against 161 g in the open crown",
        f"up to {1000 * REPORT['tilting']['torque']:.0f} mN·m",
        f"sways at about {REPORT['shakes_hz']['sway']:.0f} Hz",
        f"at nine tilts and up to {len(crown.TURNS)} turns",
        *(f"| {v['title']} |" for v in REPORT["parts"].values()),
        *(f"| {v['mass_g']:.0f} g |" for v in REPORT["parts"].values()),
    ):
        assert quote in page, quote
    assert len(crown.TILTS) == 9
