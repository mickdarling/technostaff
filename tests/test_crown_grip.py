"""How much plastic gives under the open crown's fins: the solver against theory, and what the page says about it."""

import json
import math
from dataclasses import replace
from pathlib import Path

import pytest

from cad import crown_grip as grip
from cad import weights
from sim.open_crown import DECK, GEN1, SENSORS, STRAIGHT, Frame, post

ROOT = Path(__file__).resolve().parent.parent
SAVED = json.loads(grip.RESULTS.read_text(encoding="utf-8"))
PAGE = (ROOT / "docs" / "OPEN_CROWN.md").read_text(encoding="utf-8")
STAFF_HZ = 7.6  # the staff's own note: docs/LEGLESS_STAFF.md


# --- the saved results ------------------------------------------------------------------------------------------

def test_saved_results_belong_to_today_s_crown():
    """If this fails, run: python3 -m cad.crown_grip"""
    sway, twist = Frame().hertz()
    rigid = SAVED["rigid ends"]
    # One straight fin among hollow ones: while the deck twists it also moves aside a little. The frame leaves that out.
    assert rigid["twist_hz"] < twist and rigid["twist_hz"] == pytest.approx(twist, rel=1e-3)
    assert rigid["sway_hz"] == pytest.approx(sway, rel=0.02)  # there the deck may tilt a little as well
    assert rigid["twist_Nmm"] == pytest.approx(Frame().twist(), rel=1e-6)


def test_neck_and_hub_are_the_ones_that_were_solved():
    """If this fails, run: python3 -m cad.crown_grip"""
    assert {k: v["part"] for k, v in SAVED["gives"].items()} == {
        f"{which}, {size:g} mm": grip.shape(which) for which, size in grip.SOLVED}
    assert all(len(v["ways"]) == 6 and all(len(w) == 24 for w in v["ways"]) for v in SAVED["gives"].values())


def test_saved_notes_follow_from_the_saved_solutions(np):
    found = grip.cases(*(grip.all_ends(v["ways"]) for v in SAVED["gives"].values()))
    for name, values in found.items():
        assert SAVED[name] == pytest.approx(values, rel=1e-6), name


def test_softer_ends_make_lower_notes():
    twist = {k: v["twist_hz"] for k, v in SAVED.items() if "twist_hz" in v}
    assert twist["nylon"] < twist["nylon neck, metal hub"] < twist["both metal"] < twist["rigid ends"]
    assert twist["nylon"] < twist["metal neck, nylon hub"] < twist["both metal"]
    assert twist["nylon, 1.88 mm fins"] < twist["nylon"]


def test_the_load_hangs_level_with_the_hub():
    kg = [*DECK.values(), SENSORS]
    middle = sum(m * h for m, h in zip(kg, grip.HEIGHTS, strict=True)) / sum(kg)
    assert middle == pytest.approx(GEN1.top[-1][1], abs=5.0)
    assert sum(kg) == pytest.approx(Frame().load)
    assert weights.pieces({"id": "crown_fin"}) + weights.pieces({"id": "crown_cable_fin"}) == GEN1.fins


def test_page_says_what_plastic_costs():
    soft, sold, metal = (SAVED[k] for k in ("nylon", "nylon, 1.88 mm fins", "both metal"))
    lowest = min(sold["twist_hz"], sold["sway_hz"])
    assert lowest > 2.9 * STAFF_HZ
    for text in (f"| Nylon, as ordered, fins of 1.88 mm | {sold['twist_hz']:.0f} | {sold['sway_hz']:.0f} |",
                 f"| Nylon, fins of 2 mm | {soft['twist_hz']:.0f} | {soft['sway_hz']:.0f} |",
                 f"| Neck and hub of aluminium | {metal['twist_hz']:.0f} | {metal['sway_hz']:.0f} |",
                 f"its slowest shake is at about {lowest:.0f} Hz", f"The slowest shake falls to {lowest:.0f} Hz",
                 f"tips the mirror by {sold['lean_mrad']:.1f} mrad"):
        assert text in PAGE, text
    alone = [min(SAVED[k]["twist_hz"], SAVED[k]["sway_hz"])
             for k in ("metal neck, nylon hub", "nylon neck, metal hub", "both metal")]
    assert "for the neck alone gives {:.0f} Hz, for the hub alone {:.0f}, for both {:.0f}".format(*alone) in PAGE
    # The picture moves by twice the tilt, and with the mirror itself.
    assert 3000 * 2e-3 * sold["lean_mrad"] + sold["lean_mm"] < 1.0
    assert sold["lean_mm"] < 0.1 and grip.LEAN == 12.0


# --- the solver, where numpy is there -----------------------------------------------------------------------------

@pytest.fixture(scope="module")
def np():
    return pytest.importorskip("numpy")


def test_rigid_ends_give_the_simple_model(np):
    none = np.zeros((24, 24))
    for crown in (GEN1, STRAIGHT, replace(GEN1, fin=replace(GEN1.fin, thick=3.0))):
        stiff, frame = grip.deck(none, none, crown), Frame(crown)
        # One straight fin among hollow ones makes one way stiffer than the other. The frame counts the weaker.
        assert np.linalg.eigvalsh(stiff[:2, :2])[0] == pytest.approx(frame.sideways())
        assert stiff[5, 5] == pytest.approx(frame.twist())
        assert np.allclose(stiff, stiff.T)
    straight = grip.deck(none, none, STRAIGHT)
    assert straight[0, 0] == pytest.approx(straight[1, 1]) and straight[0, 0] > 1.2 * Frame().sideways()


def test_ends_like_hinges_leave_a_quarter(np):
    """Foot free to turn about the radius, top held: 3 EI / h3 and not 12."""
    loose = np.zeros((24, 24))
    for f in range(4):
        loose[6 * f + 3, 6 * f + 3] = 1.0
    own = 4 * post(STRAIGHT.fin).spin()  # each fin's own twist stays
    got = grip.deck(loose, np.zeros((24, 24)), STRAIGHT)[5, 5]
    assert got == pytest.approx(0.25 * (Frame(STRAIGHT).twist() - own) + own, rel=1e-3)


@pytest.mark.parametrize("move, turn, way, sign", [(1, 3, 0, -1.0), (0, 4, 1, 1.0)], ids=["weak way", "strong way"])
def test_a_hollow_fin_bends_like_short_straight_pieces_in_a_row(np, move, turn, way, sign):
    """The textbook's stiffness of 150 short beams, each of one depth, joined and then held by their two ends."""
    fin, count = GEN1.fin, 150
    low, high = fin.ends
    h = (high - low) / count
    row = np.zeros((2 * count + 2, 2 * count + 2))
    for n in range(count):
        bends = fin.metal.stretch * fin.at(low + (n + 0.5) * h).section()[1 + way]
        row[2 * n:2 * n + 4, 2 * n:2 * n + 4] += bends / h**3 * np.array(
            [[12, 6 * h, -12, 6 * h], [6 * h, 4 * h * h, -6 * h, 2 * h * h],
             [-12, -6 * h, 12, -6 * h], [6 * h, 2 * h * h, -6 * h, 4 * h * h]])
    ends, inner = [0, 1, 2 * count, 2 * count + 1], slice(2, 2 * count)
    want = row[np.ix_(ends, ends)] - row[ends, inner] @ np.linalg.solve(row[inner, inner], row[inner, ends])
    at = [move, turn, move + 6, turn + 6]
    got = grip.beam(fin)[np.ix_(at, at)] * np.outer([1, sign, 1, sign], [1, sign, 1, sign])
    assert np.allclose(got, want, rtol=2e-3, atol=2e-3 * abs(want).max())


def test_one_cube_moves_and_stretches_as_it_should(np):
    one = grip.brick()
    corner = np.array([(i, j, k) for i in (0, 1) for j in (0, 1) for k in (0, 1)], float)
    assert np.allclose(one, one.T) and np.allclose(one @ grip.rigid(corner, (0.3, 0.1, 0.7)), 0, atol=1e-12)
    pulled = corner * (1e-3, -grip.POISSON * 1e-3, -grip.POISSON * 1e-3)  # one part in a thousand longer
    force = (one @ pulled.ravel()).reshape(8, 3)
    assert force[corner[:, 0] == 1].sum(0) == pytest.approx([1e-3, 0, 0], abs=1e-12)
    assert np.linalg.eigvalsh(one)[6] > 0.01  # only the six rigid movements are free


def test_a_thin_shelf_bends_as_the_textbook_says(np):
    """Two cubes thick: where plain cubes would be far too stiff."""
    long, wide, thick = 60, 6, 4
    shelf = grip.Block(np.ones((long // 2, wide // 2, thick // 2), bool), (0, 0, 0), 2.0, lambda s: s[:, 0] < 0.1)
    tip = np.flatnonzero(shelf.spots[:, 0] > long - 0.1)
    force = np.zeros(shelf.count)
    force[3 * tip + 2] = 1.0 / len(tip)
    second = wide * thick**3 / 12
    assert shelf.solve(force)[3 * tip + 2].mean() == pytest.approx(long**3 / (3 * second), rel=0.02)


def test_cubes_fill_the_part(np):
    full, low = grip.cubes("crown_neck", 2.0)
    assert full.sum() * 8.0 == pytest.approx(grip.solid("crown_neck").mesh().volume(), rel=0.03)
    # The gap for the sheet is open, the ears beside it are not.
    v = grip.values("crown_neck")
    for side, want in ((0.0, False), (-3.0, True), (3.0, True)):
        i, j, k = (int((p - o) / 2.0) for p, o in zip((v.outer + 3.0, side, v.foot + 20.0), low))
        assert bool(full[i, j, k]) is want
    assert math.isclose((low[1] + 1.0) % 2.0, 0.0, abs_tol=1e-9)
