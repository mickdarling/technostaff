"""The camera ring's infrared lamps against the limits for the eye, with the driver stuck on."""

import math
from pathlib import Path

import pytest

from cad.assembly import dims
from hardware.electrical import boards
from runtime import ring_node
from sim import ringlamp

ROOT = Path(__file__).resolve().parents[1]
RING = dims()["body_r"] / 1000
DOC = (ROOT / "docs" / "ELECTRICAL_AND_HARNESS.md").read_text(encoding="utf-8")


def test_stuck_on_is_inside_the_limit_at_the_nearest_distance_an_eye_can_look():
    assert ringlamp.irradiance(ringlamp.NEAREST, RING) < 0.5 * ringlamp.LONG
    assert ringlamp.retina_share() < 0.25


def test_an_eye_against_the_ring_has_most_of_a_minute():
    assert 45 < ringlamp.allowed_s(ringlamp.irradiance(0.02, RING)) < 90
    assert ringlamp.allowed_s(ringlamp.LONG) == math.inf
    assert ringlamp.allowed_s(1.0001 * ringlamp.LONG) == pytest.approx(1000, rel=0.02)  # the two limits meet


def test_one_lamp_alone_sets_the_worst_place():
    """The neighbours point elsewhere. Far away the four add up to little more than one."""
    near = ringlamp.strength() / ringlamp.NEAREST**2
    assert ringlamp.irradiance(ringlamp.NEAREST, RING) == pytest.approx(near, rel=0.02)
    assert ringlamp.irradiance(3.0, RING) < 1.6 * ringlamp.strength() / 9.0


def test_the_sum_uses_the_driver_and_the_program_as_they_are():
    ring = boards.BOARDS["ring"].components
    assert ring["R4"].value == "0R33" and ring["U3"].value == "AL8860"
    assert ring["R5"].pins == {"1": "IR_PWM", "2": "GND"}  # no program, no light
    assert ringlamp.MOST == ring_node.settings()["LAMP_MOST"][0] / 100
    assert ringlamp.LAMPS == 4 and "Four" in boards.BOARDS["lamps"].components["X1"].value


def test_the_document_quotes_the_sum():
    for row in ringlamp.table(RING):
        time = "any" if math.isinf(row["allowed_s"]) else (
            f"{row['allowed_s']:.0f} s" if row["allowed_s"] < 120 else f"{row['allowed_s'] / 60:.0f} min")
        line = f"| {100 * row['m']:.0f} cm | {row['stuck_w_m2']:.{0 if row['stuck_w_m2'] > 10 else 1}f} | " \
               f"{100 * row['stuck_share']:.0f}% | {time} |"
        assert line in DOC, line
    assert f"{100 * ringlamp.retina_share():.0f}%" in DOC
