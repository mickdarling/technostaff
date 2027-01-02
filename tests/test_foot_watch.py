"""The floor watch at the staff's foot (#101): which sensors see a crawling child or a cat beside the staff."""

import json
import math
import random
import re
import xml.etree.ElementTree as ET
from pathlib import Path

import pytest

from cad import assembly as asm
from sim import foot_watch as fw
from sim import legs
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
    assert fw.empty((0.03, 0.0, 0.7), down) == pytest.approx(0.7 - fw.LIFT - 0.110)  # its sleeve
    assert fw.empty((0.5, 0.0, 0.6), (-1.0, 0.0, 0.0)) == pytest.approx(0.5 - fw.SHAFT)  # the tube, from the side
    assert fw.empty((0.5, 0.0, 0.8), (-1.0, 0.0, 0.0)) == pytest.approx(0.5 - fw.BLADE_TIP)  # higher up, a blade
    assert fw.empty((0.03, 0.0, fw.COLLAR - 0.004), down) == pytest.approx(fw.COLLAR - 0.004 - fw.GRIP[0][2])
    assert fw.empty((0.03, 0.0, 1.0), down) == 0.0  # among the cooling blades: a sensor there looks at metal
    assert fw.empty((0.3, 0.0, 1.0), (1.0, 0.0, 0.0)) == math.inf


def test_the_tube_s_parts_stand_where_the_cad_has_them():
    """The first version of this study left the cooling blades out, and chose a place right among them."""
    d = asm.dims("spine")
    mm = [1e-3 * (z + d["sp_over"]) + fw.LIFT for z in d["sp_z"]]
    assert fw.BLADE_ROWS == tuple(pytest.approx((z, z + 1e-3 * d["sp_len"])) for z in mm)
    assert (fw.BLADES, fw.BLADE_TIP, fw.BLADE_T) == pytest.approx((d["sp_n"], 5e-4 * d["sp_od"], 1e-3 * d["sp_t"]))
    assert fw.SHAFT == pytest.approx(5e-4 * d["tube_od"]) and fw.COLLAR == pytest.approx(1e-3 * d["collar_z"] + fw.LIFT)
    grip = [1e-3 * (d["gr_z"] + d[k]) + fw.LIFT for k in ("gr_low", "gr_top")]
    assert fw.GRIP[0] == pytest.approx((1e-3 * d["gr_ring"][0], *grip))
    assert fw.LIFT == pytest.approx(1e-3 * (d["dock_t"] + d["dock_mat"]), abs=2e-4)
    assert fw.DOCK[2][2] == pytest.approx(fw.LIFT + 1e-3 * d["dock_depth"])


def test_a_ray_stops_at_a_blade_and_passes_between_two():
    low, high = fw.BLADE_ROWS[0]
    z = 0.5 * (low + high)
    assert fw.empty((0.5, 0.0, z), (-1.0, 0.0, 0.0)) == pytest.approx(0.5 - fw.BLADE_TIP)  # one stands at 0 degrees
    a = math.pi / fw.BLADES
    o, d = (0.5 * math.cos(a), 0.5 * math.sin(a), z), (-math.cos(a), -math.sin(a), 0.0)
    assert fw.empty(o, d) == pytest.approx(0.5 - fw.SHAFT)  # halfway to the next
    assert fw.empty((0.5, 0.0, high + 0.01), (-1.0, 0.0, 0.0)) == pytest.approx(0.5 - fw.SHAFT)  # above the row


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


def test_no_zone_is_wider_than_it_is_taken_for():
    for tilt in (0.0, 55.0):
        s = fw.Sensor.on_staff(1.0, 0.03, 10.0, tilt)
        for i in range(fw.ZONES):
            for j in range(fw.ZONES):
                middle, corners, _ = s.zone_ways(i, j)
                assert all(math.acos(sum(a * b for a, b in zip(middle, c))) < fw.ZONE_CORNER for c in corners)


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


@pytest.mark.parametrize("body", (*fw.BODIES, *fw.RESTING), ids=lambda b: b.name)
def test_a_crawling_child_or_a_cat_beside_the_staff_turns_the_light_off(body):
    """The second box of #101, in the model: anywhere near the staff, facing any way."""
    for who in beside(body, 30, seed=101):
        assert fw.found(CHOSEN, who) < fw.NEAR, (who.x, who.y, who.heading)


def test_the_crown_alone_sees_none_of_them():
    for body in fw.BODIES:
        for who in beside(body, 10, seed=7):
            assert fw.found(fw.BY_NAME["today"], who) == math.inf


def test_six_leave_a_gap_that_seven_close():
    """A body that lies straight toward the staff, along the line halfway between two sensors."""
    def along(way: fw.Way, rho: float, body: fw.Body) -> fw.Placed:
        seam = math.pi / len(way.sensors)
        return fw.Placed(body, rho * math.cos(seam), rho * math.sin(seam), math.degrees(seam) + 180.0)

    six, missed = fw.BY_NAME["low_6"], []
    for body in (*fw.BODIES, *fw.RESTING):
        for k in range(16):
            rho = 0.20 + 0.03 * k
            if (who := along(six, rho, body)).nearest < fw.NEAR and fw.found(six, who) >= fw.NEAR:
                missed.append(who.nearest)
            if fw.fits(who := along(CHOSEN, rho, body)) and who.nearest < fw.NEAR:
                assert fw.found(CHOSEN, who) < fw.NEAR, (body.name, rho)
    assert missed and min(missed) > 0.45
    assert REPORT["ways"]["low_6"]["seams_missed_m"] < 0.55 and REPORT["ways"]["low_7"]["seams_missed_m"] is None
    assert REPORT["harder"]["0.25"] is None and 0.40 < REPORT["harder"]["0.5"] < fw.NEAR  # it fails slowly


def test_a_band_fitted_a_little_wrong_still_sees_everybody():
    askew = REPORT["askew"]
    assert askew["-1"] is None and askew["+1"] is None
    assert all(askew[k] is None or askew[k] > 0.55 for k in ("-2", "+2"))  # and then misses only at the edge


def open_leg_fills():
    """Of a zone, at most: an open leg of #92, at any angle to a sensor. On its legs the staff stands lower than in
    the dock, so here the floor comes up to it, and the leg with it."""
    u = legs.Umbrella.for_reach(0.50)
    up, one = fw.LIFT - u.lift, fw.Way("one", "", CHOSEN.sensors[:1])
    worst = 0.0
    for a in range(0, 27, 2):  # half the angle between two sensors
        c, s = math.cos(math.radians(a)), math.sin(math.radians(a))
        top, foot = (legs.HINGE_R, up + u.hinge + u.lift), (u.reach, up + 0.01)
        worst = max(worst, fw.filled_by_rod(one, *((r * c, r * s, z) for r, z in (top, foot)), legs.LEG[0] / 2))
    return worst


def test_the_staff_s_own_open_legs_are_not_somebody():
    assert 0.10 < open_leg_fills() < 0.7 * fw.ENOUGH
    # and the count is right where the answer is easy: a rod as wide as the view, straight ahead
    s = CHOSEN.sensors[0]
    ahead = tuple(s.at[k] + 0.5 * s.axis[k] for k in range(3))
    ends = [tuple(ahead[k] + e * s.side[k] for k in range(3)) for e in (-1, 1)]
    one = fw.Way("one", "", (s,))
    assert fw.filled_by_rod(one, *ends, 0.3) == 1.0
    thin = fw.filled_by_rod(one, *ends, 0.02)  # 2 cm either side of the line between two rows of zones
    assert thin == pytest.approx(0.02 / (0.5 * math.tan(0.5 * fw.HALF)), abs=0.07)


def test_among_the_blades_a_cat_by_the_dock_is_not_seen():
    """Where the first version of this study put the sensors. A quarter of their zones look at a blade."""
    way = fw.BY_NAME["band"]
    zones = [z for zones in way.watching for z in zones]
    assert sum(z.calm < 0.4 for z in zones) > len(zones) / 5
    assert min(b["nearest_missed_m"] for b in REPORT["ways"]["band"]["bodies"].values()) < 0.10
    assert all(z.calm > 0.5 for zones in CHOSEN.watching for z in zones)


def test_a_head_that_reaches_in_ahead_of_its_body_needs_the_allowance(monkeypatch):
    """The cat's body fills the zones, its head is inside the circle: 15 cm more catch it."""
    reaching = [who for body in fw.BODIES for who in fw.placements(body, CHOSEN, 8, 0.05)
                if 0.45 < who.nearest < fw.NEAR]
    assert all(fw.found(CHOSEN, who) < fw.NEAR for who in reaching)
    monkeypatch.setattr(fw, "AHEAD", 0.0)
    assert sum(fw.found(CHOSEN, who) >= fw.NEAR for who in reaching) > 5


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
    some = REPORT["scattered"]
    assert len(some) == 6 and all(b["tried"] == b["caught"] == 500 for b in some.values())
    assert all(v is None for v in REPORT["map_missed_m"].values())
    text = re.sub(r"\[([^]]+)\]\([^)]+\)", r"\1", PAGE.replace("*", ""))
    rules = REPORT["rules"]
    for quote in (
        "All of 3,000 placed at random within 60 cm put the light out",
        f"nobody nearer than {int(100 * REPORT['harder']['0.5'])} cm is missed",
        f"Whatever comes {100 * rules['margin_m']:.0f} cm nearer than that is somebody",
        f"{100 * rules['ahead_m']:.0f} cm are added for a head",
        f"catch only {100 * min(b['caught'] for b in REPORT['ways']['band']['bodies'].values()):.0f}%",
        f"{REPORT['ways']['band']['blocked_zones']} of their 80 zones",
        "Seven more distance sensors of the same kind, in a band round the tube 70 cm up and tipped "
        f"{fw.DOWN:.0f}° down",
        "A band put on a degree too steep or too flat still misses nobody",
        f"at two degrees it misses somebody {100 * min(v for v in REPORT['askew'].values() if v):.0f} cm away",
        f"An open leg fills at most {100 * open_leg_fills():.0f}% of a zone",
        f"stands up to {100 * REPORT['standing_dark_to_m']:.0f} cm from a staff with a floor mirror darkens it",
    ):
        assert quote in text, quote
    assert "figures/foot_watch.svg" in PAGE
    assert "a-floor-watch-for-the-staffs-foot" in (ROOT / "docs/CAM_CROWN.md").read_text()


def test_the_ring_node_s_table_comes_from_the_chosen_way():
    assert REPORT["chosen"] == CHOSEN.name and len(REPORT["zones"]) == len(CHOSEN.sensors)
    assert all(len(z) == fw.ZONES**2 for z in REPORT["zones"])
    assert difference(REPORT["zones"], json.loads(json.dumps(fw.table(CHOSEN)))) is None
