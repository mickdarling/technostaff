"""The floor watch at the staff's foot (#101): which sensors see a crawling child or a cat beside the staff."""

import json
import math
import random
import re
import xml.etree.ElementTree as ET
from pathlib import Path

import pytest

from sim import foot_watch as fw
from sim.__main__ import main
from sim.foot_watch_figures import compare
from tests.near import difference

ROOT = Path(__file__).resolve().parents[1]
REPORT = json.loads((ROOT / "docs/figures/foot_watch.json").read_text())
PAGE = (ROOT / "docs/NEAR_GROUND.md").read_text()
CHOSEN = fw.CHOSEN


def test_command_rebuilds_the_committed_figure_and_numbers(tmp_path, capsys):
    """If this fails, run: python3 -m sim foot --out docs/figures"""
    assert main(["foot", "--out", str(tmp_path), "--tables"]) == 0
    assert capsys.readouterr().out.count("\n|---") == 1
    assert difference(json.loads((tmp_path / "foot_watch.json").read_text()), REPORT) is None
    text = (tmp_path / "foot_watch.svg").read_text()
    assert ET.fromstring(text).tag.endswith("svg") and "nan" not in text


# --- the room ------------------------------------------------------------------------------------------------------

def test_rays_stop_at_the_floor_the_dock_the_tube_and_the_grip():
    down = (0.0, 0.0, -1.0)
    assert fw.empty((0.30, 0.0, 1.0), down) == pytest.approx(1.0)  # floor
    assert fw.empty((0.10, 0.0, 1.0), down) == pytest.approx(1.0 - fw.LIFT)  # the dock's plate
    assert fw.empty((0.045, 0.0, 1.0), down) == pytest.approx(1.0 - fw.LIFT - 0.009)  # its flange
    assert fw.empty((0.03, 0.0, 1.0), down) == pytest.approx(1.0 - fw.LIFT - 0.110)  # its sleeve
    assert fw.empty((0.5, 0.0, 0.8), (-1.0, 0.0, 0.0)) == pytest.approx(0.5 - fw.SHAFT)  # the tube, from the side
    assert fw.empty((0.03, 0.0, fw.COLLAR - 0.004), down) == pytest.approx(fw.COLLAR - 0.004 - fw.GRIP[0][2])
    assert fw.empty((0.3, 0.0, 1.0), (1.0, 0.0, 0.0)) == math.inf


def test_a_zone_reports_the_nearest_thing_that_fills_a_quarter_of_it():
    assert fw.reading([1.0] * 12 + [0.5] * 4) == 0.5
    assert fw.reading([1.0] * 13 + [0.5] * 3) == 1.0
    assert fw.reading([3.0] * 16) == math.inf  # out of reach


def test_the_field_is_45_degrees_each_way():
    s = fw.Sensor.on_staff(1.0, 0.03, 0.0, 60.0)
    assert s.axis == pytest.approx((0.5, 0.0, -math.sqrt(3) / 2))
    middle, corners, rays = s.zone_ways(0, 0)
    assert len(rays) == fw.RAYS**2 and len(corners) == 4
    edge = s.way(-fw.HALF, 0.0)
    assert math.degrees(math.acos(sum(a * b for a, b in zip(edge, s.axis)))) == pytest.approx(22.5)
    assert sum(a * b for a, b in zip(s.up, s.axis)) == pytest.approx(0.0, abs=1e-12)
    assert sum(a * b for a, b in zip(s.side, s.axis)) == pytest.approx(0.0, abs=1e-12)


def test_bodies_know_their_nearest_point():
    straight = fw.Placed(fw.cat(0.25), 0.60, 0.0, 0.0)  # head outward, body toward the staff
    assert straight.nearest == pytest.approx(0.60 - 0.24 - 0.20)
    toward = fw.Placed(fw.cat(0.25), 0.40, 0.0, 180.0)  # head toward the staff
    assert toward.nearest == pytest.approx(0.35)
    assert not fw.fits(fw.Placed(fw.cat(0.25), 0.03, 0.0, 0.0))
    o, d = (0.4, 0.0, 1.0), (0.0, 0.0, -1.0)
    assert toward.hit(o, d) == pytest.approx(1.0 - 0.25 - 0.05)  # onto the head
    assert toward.hit((0.9, 0.0, 1.0), d) == math.inf


# --- who sees what -------------------------------------------------------------------------------------------------

def beside(body: fw.Body, count: int, seed: int, far: float = 0.45) -> list[fw.Placed]:
    rng, out = random.Random(seed), []
    while len(out) < count:
        r, a = rng.uniform(0.08, far), rng.uniform(0.0, 2.0 * math.pi)
        who = fw.Placed(body, r * math.cos(a), r * math.sin(a), rng.uniform(0.0, 360.0))
        if fw.fits(who) and who.nearest < fw.NEAR - 0.05:
            out.append(who)
    return out


@pytest.mark.parametrize("body", fw.BODIES, ids=lambda b: b.name)
def test_a_crawling_child_or_a_cat_beside_the_staff_turns_the_light_off(body):
    """The second box of #101, in the model: anywhere near the staff, facing any way."""
    for who in beside(body, 30, seed=101):
        assert fw.found(CHOSEN, who) < fw.NEAR, (who.x, who.y, who.heading)


def test_the_crown_alone_sees_none_of_them():
    for body in fw.BODIES:
        for who in beside(body, 10, seed=7):
            assert fw.found(fw.BY_NAME["today"], who) == math.inf


def test_four_leave_a_gap_that_five_close():
    """A body that lies straight toward the staff, along the line halfway between two sensors."""
    def along(way: fw.Way, rho: float) -> fw.Placed:
        seam = math.pi / len(way.sensors)
        return fw.Placed(fw.child(0.30), rho * math.cos(seam), rho * math.sin(seam), math.degrees(seam) + 180.0)

    four = along(fw.BY_NAME["band_4"], 0.55)
    assert four.nearest < fw.NEAR and fw.found(fw.BY_NAME["band_4"], four) == math.inf
    five = along(CHOSEN, 0.55)
    assert five.nearest < fw.NEAR and fw.found(CHOSEN, five) < fw.NEAR


def test_a_head_that_reaches_in_ahead_of_its_body_needs_the_allowance(monkeypatch):
    """The cat's body fills the zones, its head is inside the circle: 15 cm more catch it."""
    who = fw.Placed(fw.cat(0.20), 0.45, 0.0, 180.0)
    assert who.nearest == pytest.approx(0.40)
    assert fw.found(CHOSEN, who) < fw.NEAR
    monkeypatch.setattr(fw, "AHEAD", 0.0)
    assert fw.found(CHOSEN, who) >= fw.NEAR


def test_somebody_standing_a_step_away_keeps_the_light():
    far = REPORT["standing_dark_to_m"]
    assert fw.NEAR < far < 0.9
    for a in range(0, 360, 30):
        r = far + 0.13  # the middle between the feet; the nearest point is about 7 cm closer
        who = fw.Placed(fw.standing(), r * math.cos(math.radians(a)), r * math.sin(math.radians(a)), float(a))
        assert fw.found(CHOSEN, who) >= fw.NEAR


def test_the_light_is_not_put_out_by_the_empty_floor_and_the_dock():
    for s, zones in zip(CHOSEN.sensors, CHOSEN.watching):
        for z in zones:
            assert fw.reading(z.bare) == z.calm
            assert z.calm < math.inf, "every zone sees the floor or the dock, so a silent one means trouble"


# --- the page ------------------------------------------------------------------------------------------------------

def test_the_table_and_the_words_agree_with_the_numbers():
    assert "\n".join(compare(REPORT)) in PAGE, "paste the output of: python3 -m sim foot --tables"
    chosen = REPORT["ways"][REPORT["chosen"]]
    assert all(b["caught"] == 1.0 for b in chosen["bodies"].values())
    assert REPORT["map_missed_m"]["child, head at 30 cm"] is None
    text = re.sub(r"\[([^]]+)\]\([^)]+\)", r"\1", PAGE.replace("*", ""))
    rules = REPORT["rules"]
    for quote in (
        f"nearest point is {100 * REPORT['map_missed_m']['cat, head at 20 cm']:.1f} cm from the staff",
        f"Whatever comes {100 * rules['margin_m']:.0f} cm nearer than that is somebody",
        f"{100 * rules['ahead_m']:.0f} cm are added for a head",
        f"see the floor only from {100 * REPORT['ways']['low']['floor_from_m']:.0f} cm out",
        "Five more distance sensors of the same kind, in a band just below the grip and tipped 60° down",
        f"stands up to {100 * REPORT['standing_dark_to_m']:.0f} cm from a staff with a floor mirror darkens it",
    ):
        assert quote in text, quote
    assert "figures/foot_watch.svg" in PAGE
    assert "a-floor-watch-for-the-staffs-foot" in (ROOT / "docs/CAM_CROWN.md").read_text()


def test_the_ring_node_s_table_comes_from_the_chosen_way():
    assert REPORT["chosen"] == CHOSEN.name and len(REPORT["zones"]) == len(CHOSEN.sensors)
    assert all(len(z) == fw.ZONES**2 for z in REPORT["zones"])
    assert difference(REPORT["zones"], json.loads(json.dumps(fw.table(CHOSEN)))) is None
