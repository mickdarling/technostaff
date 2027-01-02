"""G1 v1.5-H: the cable that lives inside the shaft, the joint above it, and the page and pictures that show them."""

import json
import math
import re
from pathlib import Path

import pytest

from cad import assembly as asm
from cad import center_spool as c
from cad import center_spool_film as film
from cad import center_spool_words as words
from cad.kernel import read_stl
from sim import tripod
from sim.versions import DESIGNS, OWN

PAGE = (c.ROOT / "docs/CENTER_SPOOL.md").read_text()
README = (c.ROOT / "README.md").read_text()
KEPT = json.loads(c.RESULTS.read_text())
PICTURES = c.ROOT / "cad/renders/g1-v1.5-h"


# --- the cable --------------------------------------------------------------------------------------------------------

def test_six_lengths_of_cable_give_six_times_the_travel():
    """The fixed end and the bell do not move, so all that the falls lose has to come out."""
    assert c.payout(0.0) == 0.0
    assert c.payout() == pytest.approx(6 * c.TRAVEL, rel=0.005)
    assert c.payout(c.TRAVEL / 2) == pytest.approx(c.payout() / 2, rel=0.01)


@pytest.mark.parametrize("go", [0.0, c.TRAVEL / 2, c.TRAVEL])
def test_the_cable_is_one_line_without_a_kink(go):
    way = c.inside(go)
    assert way[-1] == (0.0, 0.0, c.S["cs_bell_top"]), "it leaves in the middle of the staff"
    bore = c.S["tube_od"] / 2 - c.S["cs_cable"] / 2
    assert all(math.hypot(x, y) < bore for x, y, _ in way)
    for p, q, r in zip(way, way[1:], way[2:]):
        a, b = math.dist(p, q), math.dist(q, r)
        if min(a, b) < 1e-6:
            continue
        cos = sum((y - x) * (z - y) for x, y, z in zip(p, q, r)) / (a * b)
        bend = math.acos(max(-1.0, min(1.0, cos)))
        assert bend < 1e-6 or min(a, b) / (2 * math.sin(bend / 2)) > 0.60 * c.S["cs_r"], (p, q, r)


def test_the_springs_win_but_not_over_any_cable():
    both, one = c.pulls(), c.pulls(1)
    assert 0 < one["back_N"] < both["back_N"] < both["out_N"] < both["out_sideways_N"]
    assert c.pulls(stiff=c.stiffest())["back_N"] == pytest.approx(0.5, abs=0.01)
    assert c.pulls(stiff=2 * c.stiffest())["back_N"] < 0, "too stiff a cable stays out"


def test_the_cable_ends_before_the_base_tips_but_not_by_much():
    """The page warns of it: whoever walks on when the cable has ended pulls the base over."""
    assert c.pulls()["out_sideways_N"] * 1.5 < KEPT["tips_N"]["3.0"] < KEPT["tips_N"]["0.0"]
    assert c.tips(0.4, (3.4, 0.47), 0.0) > c.tips(1.1, (3.4, 0.47), 0.0)


# --- the parts --------------------------------------------------------------------------------------------------------

@pytest.mark.parametrize("item", ["spool_tenon", "spool_bell", "spool_lock", "spool_carriage"])
def test_the_mesh_files_are_the_drawing(item):
    drawn, kept = c.program().solid(f"at_{item}").mesh(), read_stl(c.FOLDER / f"{item}.stl")
    assert not kept.problems()
    assert kept.volume() == pytest.approx(drawn.volume(), rel=1e-4)
    assert [*kept.lo, *kept.hi] == pytest.approx([*drawn.lo, *drawn.hi], abs=0.01)


def test_the_ring_holds_when_locked_and_lets_go_when_turned():
    tenon = c.place("spool_tenon")
    assert asm.overlap(c.place("spool_lock"), tenon) < asm.TOUCH_MM3
    assert asm.overlap(c.place("spool_lock", 0.0, 1.0), tenon) > 50, "locked, it cannot rise by a millimetre"
    for lift in (1.0, 20.0, c.CLEAR):
        assert asm.overlap(c.place("spool_lock", 0.0, lift, c.OPEN), tenon) < asm.TOUCH_MM3, lift
    assert asm.overlap(asm.turned(c.place("spool_socket"), 120), tenon) > 50, "it seats in one position only"


@pytest.mark.parametrize("go", [0.0, c.TRAVEL])
def test_the_carriage_runs_free(go):
    for item in c.RISES:
        for other in ("spool_head", "spool_foot", "spool_rods", "spool_high_wheels"):
            pair = item, other, go, 0.0, 0.0
            if c.may_meet(pair):
                assert c.clash(pair)[-1] < asm.TOUCH_MM3, pair


def test_the_folded_legs_end_below_the_key():
    top = 1000 * tripod.CHOSEN.folded_top
    assert top + 5 < min(c.place(i).lo[2] for i in ("side_key", "side_saddle", "spool_blades", "spool_collars"))


def test_the_whole_check_found_nothing():
    fit = KEPT["fit"]
    assert KEPT["version"] == c.VERSION and fit["pairs"] == len(c.jobs())
    assert fit["worst_mm3"] < asm.TOUCH_MM3
    assert all(gap > (-0.25 if item in c.GUIDES else 0.4) for item, gap in fit["cable_gap_mm"].items())
    assert fit["cable_to_itself_mm"] > 1.0


# --- weight -----------------------------------------------------------------------------------------------------------

def test_no_gram_is_lost_between_the_halves():
    """Both halves are v1.3-H with its legs, and what this version adds."""
    m, new = c.masses(), c.added()
    more = sum(kg for half in new.values() for kg, _ in half.values())
    whole = json.loads((c.ROOT / "docs/figures/g1-v1.3.json").read_text())["loads"]["H"]["kg"]
    assert m["hand"][0] + m["base"][0] == pytest.approx(whole + more, abs=0.06), "but for the carbon at the joint"
    assert m["hand"][0] < 0.45 * (m["hand"][0] + m["base"][0])
    now = c.states()
    assert {k: now[k] for k in now if k != "parts_g"} == {k: v for k, v in KEPT["masses"].items() if k != "parts_g"}


def test_the_joint_is_loaded_with_twice_what_the_hanging_base_does():
    level = c.level_moment()
    assert level > 15.5, "more than at the hook, which is nearer to the balance point"
    assert 2.0 < c.joint_strength()["moment_Nm"] / level < 2.5
    assert KEPT["joint"] == c.joint_strength() and f"with {level:.0f} N·m" in PAGE
    assert f"to {KEPT['joint']['tenon_MPa']:.0f} MPa" in PAGE and c.joint_strength()["tenon_MPa"] < 276 / 10


# --- the film ---------------------------------------------------------------------------------------------------------

def test_in_the_film_the_legs_are_down_before_the_ring_turns():
    every = [film.path(k) for k in range(film.LAST + 1)]
    assert float(every[-1]["legs"]) == pytest.approx(tripod.CHOSEN.open_angle, abs=0.1)
    for at in every:
        assert at["turn"] == 0 or float(at["legs"]) == film.OPEN
        assert at["up"] == 0 or at["turn"] == film.TURN
        assert at["aside"] == 0 or 1000 * at["up"] > 40
    order = film.phases()["order"]
    assert order[0] == order[-1] == 0 and max(order) == film.LAST
    assert all(abs(a - b) <= 1 for a, b in zip(order, order[1:])), "nothing jumps"


# --- the page ---------------------------------------------------------------------------------------------------------

def test_the_page_says_what_was_worked_out():
    pull, m = KEPT["pull"], KEPT["masses"]
    for said in (f"{KEPT['cable']['payout_mm'] / 1000:.2f} m |", f"{KEPT['reach']['1.2']['level_m']:.2f} m |",
                 f"{pull['out_N']:.1f} N / {pull['out_sideways_N']:.1f} N", f"| {pull['back_N']:.1f} N |",
                 f"| {pull['one_spring']['back_N']:.1f} N |", f"{KEPT['lift_mm']:.0f} mm |",
                 f"{m['together_kg']:.2f} kg", f"{m['hand_kg']:.2f} kg", f"{m['base_kg']:.2f} kg",
                 f"{m['added_g']['base']} g / {m['added_g']['hand']} g",
                 f"{KEPT['tips_N']['0.0']} N / {KEPT['tips_N']['3.0']} N",
                 f"{m['hand_above_hook_mm']} mm above the hooks", f"{KEPT['fit']['pairs']} pairs",
                 f"Up to {pull['stiffest_Nmm']:.1f} N·mm"):
        assert said in PAGE, said
    weight = 1000 * 2 * pull["stiffest_Nmm"] / KEPT["cable"]["bend_mm"] / c.G
    assert f"more than {round(weight, -1):.0f} g" in PAGE


def test_every_picture_carries_its_version_and_is_on_the_page():
    made = {p.name for p in PICTURES.iterdir()}
    assert made == {f"{words.NAME}-{key}.jpg" for key in words.words()} | {f"{words.NAME}-film.gif"}
    assert words.NAME == c.VERSION.lower().replace(" ", "-") and c.VERSION in DESIGNS
    assert all(OWN[name] == c.VERSION for name in made)
    for name in made:
        data = (PICTURES / name).read_bytes()
        assert len(data) > 100_000 and data[:3] in (b"\xff\xd8\xff", b"GIF"), name
        assert f"../cad/renders/g1-v1.5-h/{name}" in PAGE, name
    assert (PICTURES / f"{words.NAME}-film.gif").stat().st_size < 10e6, "GitHub shows no larger picture"


def test_the_newest_design_comes_first():
    """Whoever opens the repository should not have to search for it."""
    heads = re.findall(r"^## (.+)$", README, re.M)
    latest = next(i for i, h in enumerate(heads) if h.startswith("Latest design"))
    assert c.VERSION in heads[latest]
    assert all(i >= latest for i, h in enumerate(heads) if "G1 v" in h)
    section = README.split(f"## {heads[latest]}")[1].split("\n## ")[0]
    assert "docs/CENTER_SPOOL.md" in section and "not built" in section
    assert "CENTER_SPOOL.md" in (Path(c.ROOT) / "docs/TETHERED_HEAD.md").read_text()[:400], "the old page sends you on"
