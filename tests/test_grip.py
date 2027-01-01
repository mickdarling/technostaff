"""The grip for either hand: where thumb and fingers land, what carries the staff, and modules pulled out too soon."""

import json
import math
import random
import re
import xml.etree.ElementTree as ET
from dataclasses import replace
from pathlib import Path

import pytest

from hardware.electrical import grip_bay as bay
from sim import grip
from sim.__main__ import main
from sim.grip import GRIP, PEOPLE
from tests.near import difference

ROOT = Path(__file__).resolve().parent.parent
REPORT = json.loads((ROOT / "docs/figures/grip.json").read_text())
TEXT = (ROOT / "docs/MODULAR_GRIP.md").read_text(encoding="utf-8")
PAGE = TEXT.replace("**", "").replace("`", "")


def test_command_rebuilds_the_committed_figure_and_numbers(tmp_path, capsys):
    """If this fails, run: python3 -m sim grip --out docs/figures"""
    assert main(["grip", "--out", str(tmp_path), "--tables"]) == 0
    assert capsys.readouterr().out.count("|---") > 3
    assert difference(json.loads((tmp_path / "grip.json").read_text()), REPORT) is None
    text = (tmp_path / "grip_reach.svg").read_text()
    assert ET.fromstring(text).tag.endswith("svg") and "nan" not in text
    assert len(text) == pytest.approx(len((ROOT / "docs/figures/grip_reach.svg").read_text()), rel=0.02)


# --- the hand ---------------------------------------------------------------------------------------------------------

def test_every_hand_finds_its_three_buttons_once_the_sleeve_is_set():
    at = [grip.ring_at(p) for p in PEOPLE.values()]
    assert at == sorted(at) and 0.0 < at[0] and at[-1] < GRIP.turns - 10.0
    assert at[-1] - at[0] > 50.0  # that is why it has to turn
    for p in PEOPLE.values():
        assert grip.fingers(p) == {"index": True, "middle": True, "ring": True}, p.name


def test_no_fixed_place_serves_all_four():
    """The page says so, and it is the reason for the turning sleeve."""
    def served(ring: float) -> int:
        spans = [grip.lands(p, p.middle) for p in PEOPLE.values()]
        return sum(near <= ring + 6.0 and far >= ring - 6.0 for near, far in spans)

    counts = [served(float(r)) for r in range(-90, 91)]
    assert max(counts) < len(PEOPLE) and counts.count(3) < 6  # three just fit, in a narrow spot


def test_a_hand_that_just_closes_round_a_rod_has_no_gap_there():
    """The string of the model, laid round the very rod it was measured on, ends where it began."""
    for p in PEOPLE.values():
        bones = math.pi * (p.closes + 2 * p.half)
        assert p.thumb + p.palm + p.middle == pytest.approx(bones)
        assert p.palm > 0.15 * p.hand  # something must be left for the palm


def test_thumbs_reach_the_stick_and_not_the_stop_button():
    for p in PEOPLE.values():
        share = {n: grip.thumb_share(p, at) for n, at in grip.thumb_targets().items()}
        assert share["Thumbstick"] < grip.EASY and share["Button beside it"] < 0.65
        assert share["Screen, near side"] < 1.0 < share["Red stop button"]
        assert share["Screen, near side"] < share["Screen, middle"] < share["Screen, far side"]
    assert [grip.verdict(v) for v in (0.5, 0.95, 1.1)] == ["yes", "tip", "no"]


def test_one_thumb_cannot_do_it_all():
    for p in PEOPLE.values():
        one = grip.one_side(p)
        assert one["needs"] > 1.6 * one["has"]


def test_a_hand_may_slip_a_little():
    for p in PEOPLE.values():
        back, on = grip.spare(p)
        assert back <= -15 and on >= 15


def test_a_leaning_screen_is_seen_straighter_and_stands_out_further():
    for p in PEOPLE.values():
        for hold in grip.HOLDS:
            slants = [grip.slant(p, w, hold) for w in grip.WEDGES]
            assert slants == sorted(slants, reverse=True)
            assert grip.sees_fingers(p, hold) > 75.0  # under the fingers there is nothing to see
        assert grip.text(p, GRIP.wedge)["lines"] > grip.text(p, 0.0)["lines"] * 1.5
        assert 0.5 < grip.seen(p, GRIP.wedge) < 0.8
    assert [grip.juts(w) for w in grip.WEDGES] == sorted(grip.juts(w) for w in grip.WEDGES)


def test_the_screen_leans_toward_the_eyes():
    """Turned the other way on its seat, a right hand's screen is seen worse: so a left hand has to turn it over."""
    p = PEOPLE["man"]
    good, n = grip.facing(GRIP.wedge), grip.unit(grip.sub(grip.eye(p), grip.screen_at(GRIP.wedge)))
    wrong = (good[0], -good[1], good[2])
    assert grip.dot(good, n) > grip.dot(wrong, n) + 0.1


# --- what carries the staff -------------------------------------------------------------------------------------------

def test_strap_and_hook_balance_the_weight():
    for p in PEOPLE.values():
        c = grip.carried(p)
        low = 0.9 * p.breadth
        assert c["strap_N"] * (low - (p.breadth - low)) == pytest.approx(c["N"] * c["out_mm"])
        assert c["fingers_N"] * (low + grip.heights(p)[0]) == pytest.approx(c["N"] * c["out_mm"])
        assert grip.carried(p, 2 * grip.LOAD_KG)["kPa"] == pytest.approx(2 * c["kPa"])
        assert c["kPa"] < grip.MILD and c["strap_kPa"] < grip.MILD / 2
        assert c["strap_N"] < grip.OPENS_N[0] / 1.5  # it does not open at every step
    assert 30.0 < grip.hook_centre()[1] < 51.0
    assert grip.clamped()["holds_N"] > 5 * grip.clamped()["needs_N"]


def test_page_quotes_the_model():
    people = [grip.report()["people"][k] for k in PEOPLE]
    c = [p["carried"] for p in people]
    clamp = grip.clamped()
    hidden = [100 * (1 - p["seen"]) for p in people]
    away = [v for p in people for v in p["fingers_slant_deg"].values()]
    needs = [p["one_side"]["needs"] for p in people]
    has = [p["one_side"]["has"] for p in people]

    def span(values, unit="", digits=0):
        return f"{min(values):.{digits}f} to {max(values):.{digits}f}{unit}"

    for quote in (
        f"by {people[0]['ring_deg']:.0f}° for a small hand and by {people[-1]['ring_deg']:.0f}° for a large one",
        f"need {people[0]['ring_deg']:.0f} to {people[-1]['ring_deg']:.0f}° of it",
        f"{2 * GRIP.half_bar:.0f}° wide", f"slip by {min(abs(v) for p in people for v in p['spare_deg']):.0f}°",
        f"{2 * GRIP.palm_r:.1f} mm", f"hides {span(hidden)}% of it", f"turned {span(away)}° away from the eye",
        f"need {max(needs) / 10:.0f} cm for it, and real ones have {span([h / 10 for h in has], digits=1)} cm",
        f"weighs {grip.LOAD_KG:.1f} kg", f"{c[0]['kPa']:.0f} kPa is below",
        f"with {span([v['fingers_N'] for v in c])} N", f"it pulls with {span([v['strap_N'] for v in c])} N",
        f"{span([v['wrist_Nm'] for v in c])} N·m", f"pushes up {c[0]['out_mm'] / 10:.0f} cm beside",
        f"between {grip.OPENS_N[0]:.0f} and {grip.OPENS_N[1]:.0f} N",
        f"times the staff's weight pulls with {clamp['needs_N']:.0f} N", f"{clamp['MPa']:.1f} MPa",
        f"stands out another {grip.juts(35.0) - grip.juts(25.0):.0f} mm",
    ):
        assert quote in PAGE, quote
    assert clamp["holds_N"] > 1100.0 and "more than 1,100 N" in PAGE
    lines = [int(p["text"]["25"]["lines"]) for p in people]
    assert (min(lines), max(lines)) == (4, 9) and "four to nine lines" in PAGE
    flat = [p["slant_deg"]["arm a little ahead"]["0"] for p in people]
    assert f"seen at {span(flat)}°" in PAGE


# --- six contacts -----------------------------------------------------------------------------------------------------

def test_each_module_is_taken_for_itself_wet_or_dry():
    edges = [v for low_high in bay.LIMITS.values() for v in low_high]
    assert edges == sorted(edges)
    for name, ohms in bay.MODULES.items():
        low, high = bay.span(ohms)
        assert bay.LIMITS[name][0] < low and high < bay.LIMITS[name][1]
        assert {bay.named(v) for v in (low, high, bay.level(ohms))} == {name}
    assert bay.named(bay.span(math.inf)[0]) is None and bay.named(0.0) is None  # empty, and a short


def test_contacts_and_pins_make_sense():
    assert [c.number for c in bay.CONTACTS] == [1, 2, 3, 4, 5, 6]
    pin = {(c.name, k): int(re.match(r"GP(\d+)", p)[1]) for c in bay.CONTACTS[1:]
           for k, p in enumerate((c.thumb_pin, c.finger_pin))}
    assert len(set(pin.values())) == len(pin) == 10
    # On an RP2350, data of bus 0 or 1 lies on GP0 and GP2 and every fourth one after, and the clock one further.
    for k, bus in enumerate((0, 1)):
        assert pin["SDA", k] % 4 == 2 * bus and pin["SCL", k] == pin["SDA", k] + 1
        assert pin["DET", k] in (26, 27, 28, 29)  # the ones that can measure a voltage
    assert all(v < 16 or v > 25 for v in pin.values())  # the board has these at its edge
    assert len({a for v in bay.ADDRESS.values() for a in v}) == sum(map(len, bay.ADDRESS.values()))


def test_wires_are_thick_and_fast_enough():
    w = bay.wiring()
    assert w["drop_mV"] < 150.0 and w["rise_ns"] < 300.0 and w["inrush_A"] < 0.1 and w["usb_A"] < 0.5
    for quote in (f"{w['drop_mV'] / 1000:.2f} V are lost", f"takes {w['rise_ns'] / 1000:.2f} µs",
                  f"{1000 * w['inrush_A']:.0f} mA into", f"steady for {1000 * bay.STEADY:.0f} ms",
                  f"over {1000 * bay.RAMP:.0f} ms", f"with {bay.SWEAT / 1000:.0f} kΩ between"):
        assert quote in PAGE, quote
    assert bay.ANSWER == 0.5 and "half a second" in PAGE and bay.TRIES == 3 and "three tries" in PAGE


def play(name, seconds, start=0.0, one=None, answers=None, pressed=frozenset()):
    """A bay with one module in it for a while, looked at every millisecond."""
    one = one or bay.Bay()
    volts = bay.level(bay.MODULES[name]) if name else bay.LOGIC
    answers = frozenset(bay.ADDRESS[name] if name else ()) if answers is None else answers
    for k in range(round(1000 * seconds)):
        one.step(start + 0.001 * k, volts, answers if one.power else frozenset(), pressed if one.power else frozenset())
    return one


@pytest.mark.parametrize("name", bay.MODULES)
def test_a_module_gets_power_after_it_has_settled(name):
    assert not play(name, bay.STEADY - 0.005).power
    one = play(name, 0.2, pressed=frozenset({"left"}))
    assert one.state == "ready" and one.power and one.held == {"left"} and one.module == name


def test_a_button_that_leaves_with_its_module_is_let_go():
    one = play("mouse", 0.3, pressed=frozenset({"left"}))
    assert one.held == {"left"}
    one.step(0.3, bay.LOGIC, frozenset(bay.ADDRESS["mouse"]), frozenset({"left"}))  # the very next look
    assert one.held == frozenset() and not one.power and one.state == "empty"


def test_bouncing_contacts_get_no_power():
    one = bay.Bay()
    for k in range(400):
        volts = bay.level(bay.MODULES["stick"]) if k // 20 % 2 else bay.LOGIC  # in and out every 20 ms
        one.step(0.001 * k, volts, frozenset(bay.ADDRESS["stick"]))
        assert not one.power
    assert play("stick", 0.2, 0.4, one).state == "ready"


def test_one_module_for_another_in_a_single_step():
    """Pulled and pushed between two looks: the new one starts from the beginning."""
    one = play("mouse", 0.3, pressed=frozenset({"left"}))
    one.step(0.3, bay.level(bay.MODULES["stick"]), frozenset(bay.ADDRESS["stick"]))
    assert not one.power and one.held == frozenset() and one.state == "settling" and one.module == "stick"


def test_a_liar_is_refused_until_it_is_taken_out():
    """Its resistor says screen, and nothing answers."""
    one = play("screen", 8.0, answers=frozenset())
    assert one.state == "refused" and not one.power and one.log.count("starting") == bay.TRIES
    one = play("screen", 30.0, 8.0, one)
    assert one.state == "refused"
    one = play(None, 0.1, 38.0, one)
    assert play("screen", 0.3, 38.1, one).state == "ready"


def test_a_module_that_falls_silent_is_switched_off_and_tried_again():
    one = play("pad", 0.3, pressed=frozenset({"touch"}))
    one.step(0.3, bay.level(bay.MODULES["pad"]), frozenset())
    assert one.state == "waiting" and not one.power and one.held == frozenset()
    assert play("pad", bay.AGAIN + 0.2, 0.301, one).state == "ready"


def test_whatever_happens_an_empty_bay_has_no_power():
    dice, one, now, settled = random.Random(98), bay.Bay(), 0.0, 0.0
    for _ in range(40_000):
        now += dice.choice((0.001, 0.001, 0.002, 0.03))
        volts = dice.choice([bay.LOGIC, 0.0, dice.uniform(0.0, 3.3)]) if dice.random() < 0.02 else \
            bay.level(bay.MODULES["mouse"], wet=dice.random() < 0.5)
        before = one.module
        one.step(now, volts, frozenset(bay.ADDRESS["mouse"]) if dice.random() < 0.999 else frozenset(),
                 frozenset({"left"}))
        there = bay.named(volts)
        settled = now if there != before else settled
        if one.power:
            assert there is not None and now - settled >= bay.STEADY
        if one.held:
            assert one.state == "ready"
    assert one.log.count("ready") > 20


# --- money and words --------------------------------------------------------------------------------------------------

def test_page_shows_contacts_and_prices():
    for make in bay.TABLES:
        assert "\n".join(make()) in TEXT, "paste the output of: python3 -m hardware.electrical.grip_bay"
    for k, modules in (("A", ("stick", "mouse")), ("B", ("stick", "pad")), ("C", ("screen", "mouse"))):
        assert re.search(rf"^\| {k} \|.*\| \${bay.cost(*modules):,.0f} \|$", TEXT, re.M), k
    assert f"about ${bay.cost(*bay.MODULES):,.0f}" in PAGE
    assert sum(bool(i.link) for i in bay.ITEMS) == 3 and "Three prices come from their makers' pages" in PAGE


def test_a_different_shaft_would_change_the_answer():
    """The sizes are not decoration: on a shaft of 40 mm the same fingertip would come 25 degrees further round."""
    thin = replace(GRIP, palm_r=23.5, skin_r=27.2)
    p = PEOPLE["large"]
    half = math.degrees(0.5 * p.palm / (thin.palm_r + p.half))
    tip = -90.0 + half + math.degrees((p.middle - grip.PAD) / (thin.skin_r + p.half))
    assert tip > grip.lands(p, p.middle)[1] + 20.0
