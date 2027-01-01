"""The mirror on a cam, and the ring of mirrors above the crown: geometry, light, the motor's work, and eyes."""

import json
import math
import random
import re
import xml.etree.ElementTree as ET
from pathlib import Path

import pytest

from sim import cam_crown as cc
from sim import near_ground as ng
from sim import open_crown as oc
from sim.__main__ import main
from sim.axial_flashlight import FLASH
from sim.cam_crown import BARE, CAM, CROWN, RING
from sim.vec import dot, sub, unit
from tests.near import difference

ROOT = Path(__file__).resolve().parent.parent
REPORT = json.loads((ROOT / "docs/figures/cam_crown.json").read_text())
PAGE = re.sub(r"[*`]", "", (ROOT / "docs/CAM_CROWN.md").read_text(encoding="utf-8"))
FLOOR = -ng.HEIGHT / 1000.0
NORMALS = [cc.facing(cc.LOW) + 0.5 * k for k in range(197)]


def raster(at, n=16, m=10):
    return [((i + 0.5) * at.proj.width / n, (j + 0.5) * at.proj.height / m) for i in range(n) for j in range(m)]


def test_command_rebuilds_the_committed_figure_and_numbers(tmp_path, capsys):
    """If this fails, run: python3 -m sim cam --out docs/figures"""
    assert main(["cam", "--out", str(tmp_path), "--tables"]) == 0
    assert capsys.readouterr().out.count("|---") > 6
    assert difference(json.loads((tmp_path / "cam_crown.json").read_text()), REPORT) is None
    text = (tmp_path / "cam_crown.svg").read_text()
    assert ET.fromstring(text).tag.endswith("svg") and "nan" not in text
    assert len(text) == pytest.approx(len((ROOT / "docs/figures/cam_crown.svg").read_text()), rel=0.02)


# --- the cam ------------------------------------------------------------------------------------------------------

def test_the_curve_is_the_sum_of_its_slopes_and_has_no_corner():
    """From the lowest aim on. The last degree before the lower stop runs on level, and there it has one."""
    for n in NORMALS:
        assert CAM.slope(n) == pytest.approx((CAM.back(n + 2e-4) - CAM.back(n)) / 2e-4, abs=1e-3)
        assert abs(CAM.slope(n + 0.01) - CAM.slope(n)) < 0.01
    assert CAM.back(cc.PARKED) == CAM.back(cc.PARKED + 3.0) == CAM.parked


def test_near_the_axis_for_walls_and_ring_and_far_back_to_look_down():
    """3.5 mm is as near as tray and axle allow."""
    at = {el: CAM.back(cc.facing(el)) for el in (cc.LOW, -50.0, 0.0, 30.0, 40.0, 58.0, 114.0)}
    assert at[30.0] == at[40.0] == at[58.0] == min(at.values()) == pytest.approx(3.5, abs=0.1)
    assert at[cc.LOW] > at[-50.0] > at[0.0] > at[30.0] and at[cc.LOW] == pytest.approx(28.0, abs=0.2)


def test_the_roller_can_follow():
    """The path bends round the roller nowhere more sharply than twice the roller's radius, and never pushes too far
    sideways. By hand: the same radius from three points of the path."""
    assert CAM.tightest() > 2.0 * 2.5 and max(CAM.pressure(n) for n in NORMALS) < 55.0

    def at(n):
        r, a = CAM.back(n) + CAM.follower, math.radians(n)
        return r * math.cos(a), r * math.sin(a)

    least = math.inf
    for n in NORMALS[2:-2]:
        (ax, ay), (bx, by), (x, y) = at(n - 0.02), at(n), at(n + 0.02)
        area = (bx - ax) * (y - ay) - (by - ay) * (x - ax)
        if area < 0.0:  # bends toward the axis
            sides = math.dist((ax, ay), (bx, by)) * math.dist((bx, by), (x, y)) * math.dist((ax, ay), (x, y))
            least = min(least, sides / (2.0 * -area))
    assert least == pytest.approx(CAM.tightest(), rel=0.05)


def test_a_curve_with_a_corner_would_be_noticed():
    """The first curve that I drew: the slot had a corner that the roller would have jumped over."""
    assert cc.Cam(slopes=((-81.0, -0.72), (-36.0, -0.72), (-34.0, 0.0), (-2.0, 0.536), (0.0, 0.0))).tightest() < 2.5


@pytest.mark.parametrize("el", [-72.0, -40.0, -10.0, 0.0, 25.0, 48.0, 64.0])
def test_glass_stands_where_the_cam_says_and_still_aims_right(el):
    at = cc.optics(CROWN, 20.0, el)
    q, d = at.trace(0.5 * at.proj.width, 0.5 * at.proj.height)
    assert math.degrees(math.asin(d[2])) == pytest.approx(el, abs=1e-6)
    off = dot((1000.0 * q[0], 1000.0 * q[1], 1000.0 * q[2] + CROWN.drop), at.normal)
    assert off == pytest.approx(-CAM.back(cc.facing(el)), abs=1e-6)


def test_it_slides_out_of_the_beam():
    assert cc.leaves_the_beam() < cc.PARKED - 2.0  # before the parked place, so a small miss does no harm
    room, straight = REPORT["cam"]["room"], REPORT["cam"]["straight"]
    assert room["beside_the_beam"] > 1.5 and room["over_the_lid"] > 1.5 and straight["out"] > 0.99
    assert room["radius"] < CROWN.fin.inner - 2.0


# --- what the cam does to the picture ---------------------------------------------------------------------------

def test_the_picture_jumps_without_the_correction_and_not_with_it():
    """The correction is the real setback in the same formulas. Left over are the play of slot and slides and the
    encoder's step, and together they stay below a pixel."""
    for el in (-60.0, -40.0, 0.0, 20.0):
        here = cc.unmoved(CROWN, el)
        rest = math.hypot(here["groove_mm"], here["slide_mm"], here["encoder_mm"])
        assert rest < here["pixel_mm"]
    assert cc.unmoved(CROWN, -40.0)["jump_mm"] > 6.0 * here["pixel_mm"]


def test_a_shift_does_not_grow_with_the_distance_but_a_tip_does():
    near, far = cc.unmoved(CROWN, -20.0, 2.0), cc.unmoved(CROWN, -20.0, 6.0)
    assert far["jump_mm"] == pytest.approx(near["jump_mm"], rel=1e-6)
    assert far["groove_mm"] == pytest.approx(near["groove_mm"], rel=1e-6)
    assert far["slide_mm"] > 2.5 * near["slide_mm"]


def test_the_cam_does_not_aim_any_finer():
    """#97 hoped for it. The same small turn moves the picture a hundred times as far by its angle as by the cam."""
    for el in (-60.0, -40.0, -20.0, 0.0, 20.0):
        fine = cc.finest(CROWN, el)
        assert fine["turn"] > 100.0 and abs(fine["cam"]) < 0.01 * fine["turn"]


# --- the motor ------------------------------------------------------------------------------------------------------

@pytest.mark.parametrize("normal", [-80.0, -65.0, -45.0, -25.0, -10.0, 0.0, 8.0])
def test_torque_is_the_change_of_the_weights_height(normal):
    """By hand: how high the masses are, and how fast that changes."""
    (m, deep, up), (n, far, along) = cc.LOAD.slides, cc.LOAD.turns

    def work(degrees):
        a = math.radians(degrees)
        high = m * (up * math.cos(a) - (CAM.back(degrees) + deep) * math.sin(a))
        return 9.81e-3 * (high + n * (along * math.cos(a) - far * math.sin(a)))

    slope = (work(normal + 0.01) - work(normal - 0.01)) / math.radians(0.02)
    assert cc.effort(CROWN, normal)["weight"] == pytest.approx(abs(slope), rel=1e-3)


def test_the_motor_can_do_it():
    most = cc.busiest()
    assert most["mNm"] < 0.75e3 * cc.MOTOR
    assert cc.time_to_turn(57.0, most["kg_m2"], cc.MOTOR - 1e-3 * most["mNm"]) < 0.25  # level to straight up


# --- the ring ---------------------------------------------------------------------------------------------------------

@pytest.mark.parametrize("pan, el", [(0.0, 56.0), (40.0, 60.0), (90.0, 50.0), (180.0, 54.0)])
def test_light_obeys_the_law_of_reflection_at_both_mirrors(pan, el):
    """By hand, from the scanner to the floor. And the picture's origin is as far away as the light's path is long."""
    at, seen = cc.optics(CROWN, pan, el), 0
    for u, v in raster(at):
        fate, k, xy = cc.follow(CROWN, at, u, v)
        if fate != "floor":
            continue
        seen += 1
        one, way = at.trace(u, v)
        _, hit, on = RING.meets(ng._mm(one), way)
        two, spot = tuple(c / 1000.0 for c in hit), (*xy, FLOOR)
        t, a = math.radians(RING.lean), math.tau * k / 4
        facing = -math.sin(t) * math.cos(a), -math.sin(t) * math.sin(a), -math.cos(t)
        assert unit(sub(two, one)) == pytest.approx(way, abs=1e-9)
        assert unit(sub(spot, two)) == pytest.approx(on, abs=1e-9)
        for before, after, normal in ((unit(sub(one, at.origin)), way, at.normal), (way, on, facing)):
            assert dot(after, normal) == pytest.approx(-dot(before, normal), abs=1e-9) and dot(after, normal) > 0.0
            assert sub(after, before) == pytest.approx(tuple(2.0 * dot(after, normal) * n for n in normal), abs=1e-9)
        path = math.dist(at.origin, one) + math.dist(one, two) + math.dist(two, spot)
        assert path == pytest.approx(math.dist(RING.after(at, k).v_origin, spot), abs=1e-9)
    assert seen > 8


@pytest.mark.parametrize("pan, el", [(0.0, 52.0), (35.0, 58.0), (90.0, 56.0), (150.0, 60.0)])
def test_the_pixel_for_a_spot_is_the_one_whose_light_lands_there(pan, el):
    """Both ways round: from pixel to floor, and from floor to pixel."""
    at, seen = cc.optics(CROWN, pan, el), 0
    for u, v in raster(at):
        fate, k, xy = cc.follow(CROWN, at, u, v)
        if fate == "floor":
            found = cc.over_the_ring(CROWN, pan, el, *xy)
            assert found is not None
            if int(found[2]) == k:
                seen += 1
                assert found[:2] == pytest.approx((u, v), abs=1e-6)
    assert seen > 8


def test_light_from_the_ring_comes_down_outside_the_crown():
    """So no rib and no fin can stand in it any more: what stops it, stops it on the way up."""
    fates = {cc.follow(CROWN, at, u, v)[0] for pan in (0.0, 45.0, 90.0) for el in (44.0, 52.0, 60.0)
             for at in (cc.optics(CROWN, pan, el),) for u, v in raster(at)}
    assert "floor" in fates and "crown" not in fates
    assert CROWN.ring.inner > GEN1_OUT and cc.BODY[0] == ng.RIB_OUT


GEN1_OUT = ng.GEN1.fin.outer


def test_mirrors_do_not_overlap_and_leave_room_for_the_motor():
    rng = random.Random(97)
    for _ in range(4000):
        p = rng.uniform(-110.0, 110.0), rng.uniform(-110.0, 110.0), 0.0
        on = [k for k in range(4) if RING.on_glass(k, p)]
        assert len(on) <= 1
        if on:
            a = math.radians(cc.BULGE[0])
            assert math.dist(p[:2], (cc.BULGE[1] * math.cos(a), cc.BULGE[1] * math.sin(a))) > cc.BULGE[2]
    assert RING.glass_cm2 == pytest.approx(95.9, abs=0.1) and RING.across == 215.0


def test_curved_mirrors_would_blur_so_they_are_flat():
    """A laser spot 1.5 mm wide, off a cone of that radius instead of a flat: after 1.7 m it is wider than 10 pixels."""
    spread = 2.0 * 1.5 / 88.0 * math.sin(math.radians(35.0))  # twice the change of the normal across the spot
    assert 1700.0 * spread > 10.0 * REPORT["floor"]["look"]["0.3"]["along"]


# --- light ------------------------------------------------------------------------------------------------------------

def test_on_the_walls_as_good_as_the_flashlight_crown_or_better():
    w = REPORT["walls"]
    for el, was in w["76"].items():
        assert w["97"][el] > was - 0.01, el
        assert w["cam"][el] >= w["97"][el] - 1e-9, el  # the ring only takes
    assert REPORT["highest"]["76"] < REPORT["highest"]["88"] < REPORT["highest"]["97"] < REPORT["highest"]["cam"]


def test_the_ring_takes_nothing_from_light_that_goes_level_or_down():
    for el in (-50.0, -10.0, 0.0):
        assert cc.wall_light(CROWN, el, (0.0, 45.0), (20, 12)) == cc.wall_light(BARE, el, (0.0, 45.0), (20, 12))


def test_with_a_fixed_mirror_the_model_is_the_flashlight_crowns():
    """A cam without a stroke, and the old glass: then nothing may have changed."""
    fixed = cc.Cam(slopes=((-81.0, 0.0), (12.0, 0.0)), parked=FLASH.back)
    still = cc.CamCrown(mirror_wide=FLASH.mirror_wide, cam=fixed, ring=None)
    for el in (-40.0, 0.0, 30.0):
        assert cc.wall_light(still, el) == pytest.approx(oc.without_fins(FLASH, el, cc.PANS)[0], abs=0.01)


def test_floor_begins_at_the_foot():
    r = REPORT["reach"]
    assert max(v["from_m"] for v in r.values()) < 0.31 and r["0"]["from_m"] < 0.14
    assert all(v["first_from_m"] < 0.8 for v in r.values())
    assert all(REPORT["around"][k]["ring"] == 1.0 for k in ("0.3", "0.4", "0.5"))
    assert all(v["either"] > 0.9 for k, v in REPORT["around"].items() if float(k) >= 0.2)


def test_a_strip_that_is_lit_can_be_drawn():
    """At the ends of what the report calls lit, and not 2 cm beyond."""
    for a in (0.0, 90.0):
        r = REPORT["reach"][f"{a:g}"]
        for far in (r["from_m"], r["to_m"]):
            pan, el = cc.strip(CROWN, a, far, True)
            c, s = math.cos(math.radians(a)), math.sin(math.radians(a))
            for k in (-10, 0, 10):
                assert cc.over_the_ring(CROWN, pan, el, far * c - 0.01 * k * s, far * s + 0.01 * k * c, False)
        assert cc.strip(CROWN, a, r["from_m"] - 0.02, True) is None
        assert cc.strip(CROWN, a, r["to_m"] + 0.02, True) is None


def test_fins_draw_no_bars_on_the_floor():
    """Unlike with the mirror of #88. Their shadows fall where two mirrors meet, and no light is meant to go there."""
    assert REPORT["floor"]["fins_take"]["share"] < 0.065
    at = cc.optics(CROWN, 30.0, 50.0)
    to_a_fin = [(u, v) for u, v in raster(at, 60, 34) if cc.follow(CROWN, at, u, v)[0] == "fins"]
    assert to_a_fin and all(cc.follow(CROWN, at, u, v, False)[0] != "floor" for u, v in to_a_fin)


def test_largest_rectangle():
    cells = {(x, y) for x in range(5) for y in range(8)} - {(2, 3)}
    got = cc._rectangle(cells)
    assert got["m2"] == pytest.approx(5 * 4 * cc.CELL**2) and got["wide_m"] == pytest.approx(4 * cc.CELL)
    assert cc._rectangle(set())["m2"] == 0.0


def test_one_mirror_under_the_yoke_still_draws_the_larger_picture():
    """The ring does not beat #88 in everything, and the page says so."""
    p = REPORT["in_one_piece"]
    assert p["88 front"]["m2"] > 2.0 * p["front"]["m2"] > 2.0 * p["side"]["m2"] > 2.0 * p["corner"]["m2"]


# --- eyes -------------------------------------------------------------------------------------------------------------

def test_light_for_the_ring_is_no_stronger_at_an_eye_than_light_for_a_wall():
    eye = REPORT["floor"]["eye"]
    assert 1.0 < eye["ratio"] < eye["wall_ratio"] < 2.0
    assert eye["path_m"] < eye["class_1_from_m"] < eye["bent_over_m"] and eye["bent_over_ratio"] < 0.3


def test_page_quotes_the_report():
    r = REPORT
    cam, eye, ring = r["cam"], r["floor"]["eye"], r["ring"]
    most = cam["busiest"]
    for quote in (
        f"{100 * cam['straight']['out']:.0f}% of the picture goes straight up",
        f"{cam['room']['beside_the_beam']:.1f} mm beside the beam",
        f"{cam['room']['over_the_lid']:.1f} mm over the lid",
        f"The stroke is {cam['stroke_mm']:.0f} mm",
        f"{cam['pressure_deg']:.0f}° at the steepest place",
        f"{cam['tightest_mm']:.1f} mm where it bends most",
        f"up to {most['mNm']:.0f} mN·m of its {1000 * cc.MOTOR:.0f}",
        f"{ring['across_mm']:.0f} mm across",
        f"{ring['glass_cm2']:.0f} cm²",
        f"{100 * eye['path_m']:.0f} cm of path",
        f"{eye['ratio']:.1f} times the Class 1 limit",
        f"{eye['wall_ratio']:.1f} times on the way to a wall",
        f"{100 * eye['class_1_from_m']:.0f} cm of path",
        f"{100 * eye['bent_over_ratio']:.0f}% of that limit",
        f"take more than {100 * r['floor']['fins_take']['share']:.0f}% of the light for the floor",
        f"from +{r['highest']['today']}° to +{r['highest']['97']}°",
    ):
        assert quote in PAGE, quote
