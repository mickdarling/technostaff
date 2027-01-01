"""Light straight out of the top: the optics, the clicks and the hollow crown, each checked a second way."""

import json
import math
import random
import re
import xml.etree.ElementTree as ET
from dataclasses import replace
from pathlib import Path

import pytest

from cad import assembly as asm
from cad import weights
from sim import axial_flashlight as ax
from sim import open_crown as oc
from sim.__main__ import main
from sim.axial_flashlight import FLASH, HIGH, SCANNER, WIDE
from sim.balance import G
from sim.staff import RingCamera, aim
from sim.vec import dot, scale, sub, unit
from tests.near import difference

ROOT = Path(__file__).resolve().parent.parent
REPORT = json.loads((ROOT / "docs/figures/axial_flashlight.json").read_text())
FIGURES = ("modes", "options", "grip", "clicks")


def test_command_rebuilds_the_committed_figures_and_numbers(tmp_path, capsys):
    """If this fails, run: python3 -m sim flashlight --out docs/figures"""
    assert main(["flashlight", "--out", str(tmp_path), "--tables"]) == 0
    assert capsys.readouterr().out.count("|---") >= 6
    assert difference(json.loads((tmp_path / "axial_flashlight.json").read_text()), REPORT) is None
    for name in FIGURES:
        text = (tmp_path / f"axial_flashlight_{name}.svg").read_text()
        assert ET.fromstring(text).tag.endswith("svg") and "nan" not in text
        old = (ROOT / f"docs/figures/axial_flashlight_{name}.svg").read_text()
        assert len(text) == pytest.approx(len(old), rel=0.02), name


# --- A: the mirror out of the way ---------------------------------------------------------------------------------

def test_the_whole_picture_goes_past_the_parked_tray():
    where = FLASH.drop, FLASH.mirror_shift, FLASH.mirror_long, (78, 46)
    assert ax.past_the_tray(FLASH.parked, FLASH.back, *where) == 1.0
    room = ax.beside()["clear"]
    assert room > 1.5
    assert ax.past_the_tray(FLASH.parked, FLASH.back - room - 1.0, *where) < 1.0


def test_the_ring_has_to_stand_at_the_front_or_the_back():
    """The picture does not turn with the mirror. The tray may stand beyond its top or bottom, not beside it."""
    play = REPORT["A"]["parked"]["ring_play_deg"]
    assert 3.0 <= play <= 10.0 and ax.parked_at(play) == ax.parked_at(-play) == ax.parked_at(180.0 + play) == 1.0
    assert ax.parked_at(play + 3.0, grid=(120, 68)) < 1.0
    assert ax.parked_at(90.0) == pytest.approx(REPORT["A"]["parked"]["ring_at_90"], abs=1e-3)
    assert REPORT["A"]["parked"]["ring_at_90"] < 0.9


def test_a_tray_across_the_beam_hides_its_own_outline():
    """Turned to face straight down, the tray is a rectangle and its shadow can be written down."""
    long, wide = 0.5 * oc.GEN1.mirror_long + FLASH.rim, 0.5 * oc.GEN1.mirror_wide + FLASH.rim
    near = -SCANNER  # the glass lies on the axis, 60 mm over the scanner, and the tray is above it
    hidden = min(1.0, long / near / HIGH) * min(1.0, wide / near / WIDE)
    assert ax.past_the_tray(-90.0, shift=0.0, grid=(200, 120)) == pytest.approx(1.0 - hidden, abs=0.01)


def test_todays_tray_cannot_get_out_of_the_way():
    assert 0.4 < REPORT["today"]["past_the_tray"] < 0.6
    assert ax.past_the_tray(REPORT["today"]["tray_at_deg"]) == pytest.approx(REPORT["today"]["past_the_tray"], abs=1e-3)


def test_round_holes_by_chance():
    rng = random.Random(7)
    spots = [(rng.uniform(-HIGH, HIGH), rng.uniform(-WIDE, WIDE)) for _ in range(40000)]
    for r, z in ((37.5, 72.0), (53.0, 113.0)):
        inside = sum(math.hypot(x, y) * (z - SCANNER) <= r for x, y in spots) / len(spots)
        assert ax.through([(r, z)]) == pytest.approx(inside, abs=0.01)


def test_nearly_all_of_it_gets_out():
    out = REPORT["A"]["straight"]
    assert out["out"] > 0.99 and out["rim_mm"] > 3.0
    a, b = ax.half(ax.DECK_TOP)
    assert out["at_deck_mm"] == pytest.approx([2 * a, 2 * b], rel=1e-3)
    assert math.degrees(math.atan(a / (ax.DECK_TOP - SCANNER))) == pytest.approx(11.5)


def test_the_tray_turns_inside_the_crown_and_over_the_lid():
    room = REPORT["A"]["swept"]
    assert room["radius"] < oc.GEN1.fin.inner - 2.5
    assert room["high"] < FLASH.top[0][1] - 3.0
    assert room["over_the_lid"] > 0.9


def test_the_first_place_for_the_mirror_ran_into_the_lid():
    """A cut along the staff did not show it, for the tray is wider than the lid's flat top. The real parts did."""
    first = replace(FLASH, drop=18.0, mirror_shift=18.0, mirror_long=80.0)
    assert ax.beside(first)["clear"] > 3.0
    assert ax.over_the_lid(first) < -5.0


def test_height_of_the_lid():
    assert ax.lid_height(FLASH, 0.0) == ax.lid_height(FLASH, 15.5) == -37.0
    assert ax.lid_height(FLASH, 33.0) == pytest.approx(-46.5)
    assert -51.2 < ax.lid_height(FLASH, 38.0) < -46.5 and ax.lid_height(FLASH, 43.0) == -math.inf


@pytest.mark.parametrize("el", [-25.0, 0.0, 20.0])
def test_set_back_glass_still_aims_where_it_is_told(el):
    """The mirror's middle ray leaves at the elevation that was asked for, although the glass is off the axis."""
    staff = FLASH.staff()
    _, way = staff.at(aim(0.0, math.radians(el))).trace(0.5 * staff.proj.width, 0.5 * staff.proj.height)
    assert math.degrees(math.asin(way[2])) == pytest.approx(el, abs=1e-6)


def test_walls_lose_a_little():
    new, old = REPORT["A"]["out"], REPORT["A"]["out_open"]
    assert all(new[el] <= old[el] + 0.03 for el in new)
    assert min(new[el] for el in ("-20", "-10", "0", "10")) > 0.93
    low, high = REPORT["A"]["limits_deg"]
    assert low <= -20 and high >= 15


# --- B: the periscope -----------------------------------------------------------------------------------------------

def _mirrored(way, normal):
    return sub(way, scale(normal, 2.0 * dot(way, normal)))


def test_periscope_by_two_real_reflections():
    scope, off = ax.Periscope(), REPORT["B"]["offset_mm"]
    normal = unit((1.0, 0.0, -1.0))  # both glasses stand at 45 degrees: x = z, and x = z + off
    rng = random.Random(3)
    good = 0
    for _ in range(8000):
        way = unit((rng.uniform(-HIGH, HIGH), rng.uniform(-WIDE, WIDE), 1.0))
        t = SCANNER / (way[0] - way[2])  # from (0, 0, SCANNER) to x = z
        p = (t * way[0], t * way[1], SCANNER + t * way[2])
        way = _mirrored(way, normal)
        t = (off + p[2] - p[0]) / (way[0] - way[2])
        p = tuple(p[i] + t * way[i] for i in range(3))
        way = _mirrored(way, normal)
        t = (ax.DECK_TOP - p[2]) / way[2]
        x, y = p[0] + t * way[0], p[1] + t * way[1]
        good += scope.pod + scope.margin <= math.hypot(x, y) <= scope.outer and x > 0.0
    assert good / 8000 == pytest.approx(REPORT["B"]["share"], abs=0.02)


def test_periscope_wants_a_crown_nobody_can_carry():
    b = REPORT["B"]
    assert b["share"] < 0.65 and b["crown_across_mm"] > 2 * 150 and b["smallest_pod_across_mm"] > 250
    half_wide = 0.5 * b["crown_across_mm"] - 3.0
    scope = replace(ax.Periscope(), outer=half_wide + 0.1)
    assert max(scope.share(0.25 * k) for k in range(300, 420, 4)) == 1.0


# --- C: steering ----------------------------------------------------------------------------------------------------

@pytest.mark.parametrize("el", [0.0, 30.0, 60.0])
def test_glass_length_by_hitting_a_tilted_line(el):
    slope = 0.5 * math.radians(90.0 - el)  # of the glass against the staff
    path, hits = 42.0, []
    for a in (-0.5 * ax.PROJ.fov_v, 0.5 * ax.PROJ.fov_v):
        # ray (sin a, cos a) t from the scanner; glass through (0, path) along (sin slope, cos slope)
        t = path * math.sin(slope) / math.sin(slope - a)
        hits.append((t * math.sin(a), t * math.cos(a)))
    assert ax.glass_for(el, path) == pytest.approx(math.dist(*hits), rel=1e-9)


def test_no_glass_steers_to_fifteen_degrees_off_the_axis():
    assert ax.glass_for(75.0) == math.inf and ax.glass_for(65.0) > 300.0


def _through_wedge(angle, wedge, n, flat_first):
    """Angle of a ray, from the staff, after one prism. Exact, by Snell, in the plane of the wedge."""
    first, second = (0.0, wedge) if flat_first else (-wedge, 0.0)
    inside = math.asin(math.sin(angle - first) / n) + first
    return math.asin(n * math.sin(inside - second)) + second


def test_prisms_by_snell():
    r, bend = REPORT["C"]["risley"], {}
    wedge = math.radians(r["wedge"])
    for colour, n in ax.BK7.items():
        bend[colour] = math.degrees(-_through_wedge(-_through_wedge(0.0, wedge, n, True), -wedge, n, True))
        assert abs(bend[colour]) == pytest.approx(15.0, abs=1.6)  # the thin-wedge formula is good enough here
    assert abs(bend[450] - bend[640]) == pytest.approx(r["colours"], rel=0.35)
    assert r["dots"] > 5 and 2 * r["grams"] > 1500


def test_steering_loses_light_and_a_smaller_picture_does_not():
    ring = ax.through(ax.RING_HOLES)
    assert ax.steered(0.0) == pytest.approx(ring, abs=1e-9)
    for way in ("wide", "high"):
        shares = [REPORT["C"]["steered"][way][s] for s in ("5", "10", "15")]
        assert shares == sorted(shares, reverse=True) and shares[-1] < 0.7
    half = ax.crop(0.5)
    assert half["dots"] == (640, 360)
    edge = math.tan(math.radians(half["move_deg"][0])) + math.tan(math.radians(0.5 * half["size_deg"][0]))
    assert edge == pytest.approx(WIDE)  # moved all the way, it ends at the big picture's edge


def test_the_gap_between_the_modes():
    low, high = REPORT["A"]["between_deg"]
    assert high == 78.5 and oc.without_fins(FLASH, low, (0.0, 90.0))[0] >= 0.5
    assert oc.without_fins(FLASH, low + 1.0, (0.0, 90.0))[0] < 0.5


# --- clicks ---------------------------------------------------------------------------------------------------------

def test_a_click_always_finds_a_clean_picture():
    c = REPORT["clicks"]
    assert c["fixed"]["worst"] == 0.0 and c["fixed"]["clear"] < 0.3
    assert c["clicks"]["clear"] == 1.0 and c["clicks"]["worst"] > 36.0
    assert ax.CLICK <= ax.coarsest_click()


@pytest.mark.parametrize("room", [0, 45, 100, 201, 330])
def test_the_chosen_click_really_is_free(room):
    wide, turn = ax.freest(room, True)
    pan = math.radians(room - turn)
    assert turn % ax.CLICK == 0.0 and abs(turn) <= ax.TRAVEL
    assert oc.in_shadow(oc.GEN1, pan) == 0.0 and wide == pytest.approx(oc.upright(math.degrees(pan)))
    assert oc.light(oc.GEN1, pan, 0.0)["fins"] == 0.0


def test_the_clicks_hold_a_level_crown_and_give_before_a_fin_bends():
    slip = REPORT["clicks"]["slip"]
    assert 5 * slip["roll"] < 1.0 < 1.5 < 0.5 * slip["fin"]


# --- sensors and eyes -----------------------------------------------------------------------------------------------

def test_collar_cameras_miss_the_axial_picture():
    """From each spot of the picture back to each lens: is it inside the lens's upper limit?"""
    ring, rng, seen = RingCamera(), random.Random(5), 0
    for _ in range(4000):
        x, y = (rng.uniform(-t, t) * (2.0 + 1e-3 * (ax.DECK_TOP - SCANNER)) for t in (HIGH, WIDE))
        z = 2.0 + 1e-3 * (ax.DECK_TOP + 230.0)
        seen += any(math.atan2(z, math.hypot(x - c[0], y - c[1])) <= ring.el_max for c in ring.centres)
    assert seen / 4000 == pytest.approx(REPORT["sensors"]["ring_sees"]["2"], abs=0.03)
    assert max(REPORT["sensors"]["ring_sees"].values()) < 0.2


def test_the_deck_camera_sees_it_all():
    s = REPORT["sensors"]
    assert s["camera_from_m"] < 0.2 and s["ranger_from_m"] < 2.0
    z = ax.DECK_TOP + 1000.0 * s["camera_from_m"] + 2.0
    a, b = ax.half(z)
    x, y, lens = ax.AXIAL_CAMERA
    assert all(math.atan2(math.hypot(i * a - x, j * b - y), z - lens) <= 0.5 * ax.AXIAL_VIEW
               for i in (-1, 1) for j in (-1, 1))
    assert max(s["mask_error_mm"].values()) < 2.0


def test_class_2_holds_straight_ahead():
    e = REPORT["eyes"]
    assert max(e["straight"], e["wall"], e["nearest_allowed"]) * e["sweeping"] < 1.0
    assert e["straight"] < e["wall"] < e["nearest_allowed"]  # the light has come farther


# --- hands and stiffness ----------------------------------------------------------------------------------------------

def test_two_hands_carry_the_weight():
    h, parts = ax.hold(), weights.to_build().values()
    assert h["mass_kg"] == pytest.approx(sum(kg for kg, _ in parts), abs=0.03)
    assert h["cg_m"] == pytest.approx(sum(kg * z for kg, z in parts) / sum(kg for kg, _ in parts), abs=0.01)
    weight = h["mass_kg"] * 9.80665
    assert h["front_N"] + h["rear_N"] == pytest.approx(weight, rel=1e-3)
    assert h["front_N"] * (ax.FRONT_HAND - ax.REAR_HAND) == pytest.approx(weight * (h["cg_m"] - ax.REAR_HAND), rel=1e-3)
    assert h["one_hand_Nm"] > 5.0  # too much for one wrist


@pytest.mark.parametrize("way", [(1.0, 0.0, 0.0), (0.6, 0.0, 0.8), (0.36, 0.48, 0.8)])
def test_frame_against_the_cantilever_formulas(way):
    long, e, g = 200.0, 70e3, 26e3
    up = (0.0, 0.0, 1.0) if way[2] == 0.0 else (0.0, 1.0, 0.0) if way[1] == 0.0 else (0.8, -0.6, 0.0)
    bar = ax.Bar(0, 1, e, g, 50.0, 400.0, 90.0, 120.0, up)
    nodes = [(0.0, 0.0, 0.0), tuple(long * w for w in way)]
    ex = unit(way)
    ey = unit(ax._cross(up, ex))
    ez = ax._cross(ex, ey)
    for axis, stiff in ((ex, e * 50.0 / long), (ey, 3 * e * 90.0 / long**3), (ez, 3 * e * 400.0 / long**3)):
        moved = ax.frame(nodes, [bar], [0], {1: (*axis, 0.0, 0.0, 0.0)})[1]
        assert dot(moved[:3], axis) == pytest.approx(1.0 / stiff, rel=1e-6)
        assert math.hypot(*sub(moved[:3], scale(axis, 1.0 / stiff))) < 1e-6 / stiff
    turned = ax.frame(nodes, [bar], [0], {1: (0.0, 0.0, 0.0, *ex)})[1]
    assert dot(turned[3:], ex) == pytest.approx(long / (g * 120.0), rel=1e-6)


@pytest.mark.parametrize("fin", [oc.GEN1.fin, oc.CABLE_FIN])
def test_a_fin_is_as_stiff_as_the_open_crowns_own_posts(fin):
    """That one is an integral along the fin, this one a chain of slices. Only the top end moves, and never turns."""
    k, post = ax.fin_spring(0.0, fin, 30), oc.post(fin)
    assert k[1][1] == pytest.approx(post.guided(0)[0], rel=0.01)
    assert k[0][0] == pytest.approx(post.guided(1)[0], rel=0.02)
    assert k[5][5] == pytest.approx(post.spin(), rel=0.01)
    # A hollow fin is bent outward, and a bent post gives way along its own length.
    assert (k[2][2] == pytest.approx(post.squash(), rel=0.01)) == (not fin.waist)
    turned = ax.fin_spring(0.5 * math.pi, fin, 30)
    assert turned[0][0] == pytest.approx(k[1][1]) and turned[1][1] == pytest.approx(k[0][0])


def test_a_hole_makes_the_same_weight_sway_slower():
    now = json.loads((ROOT / "cad/crown_grip.json").read_text())["metal neck, nylon hub"]
    new = ax.shakes(ax.TODAY["kg"])
    for name, least in (("sway", 0.9), ("twist", 0.98)):
        assert ax.TODAY[f"{name}_hz"] == pytest.approx(now[f"{name}_hz"], abs=0.05)
        assert least * ax.TODAY[f"{name}_hz"] < new[name] < ax.TODAY[f"{name}_hz"]
        assert ax.shakes(4.0 * ax.TODAY["kg"])[name] == pytest.approx(0.5 * new[name])


def test_a_hole_takes_two_fifths_of_the_tops_own_stiffness():
    s = REPORT["stiffness"]
    for deck in ("loose", "glued"):
        closed, hollow = s[f"closed, deck {deck}"], s[f"hollow, deck {deck}"]
        assert closed["front"] == pytest.approx(closed["side"]) and closed["least"] < s["rigid"]
        assert 0.6 * closed["front"] < min(hollow["front"], hollow["side"]) < 0.75 * closed["front"]
        assert hollow["twist"] == pytest.approx(closed["twist"], rel=0.05)  # that is the fins' own


# --- the drawing ------------------------------------------------------------------------------------------------------

def test_the_drawn_crown_is_the_calculated_one():
    d = asm.dims("crown")
    for name, drawn, assumed in (
        ("drop", d["ax_drop"], FLASH.drop), ("back", d["ax_back"], FLASH.back),
        ("shift", d["ax_shift"], FLASH.mirror_shift), ("glass", d["ax_glass"], FLASH.mirror_long),
        ("parked", (d["ax_park"] - 90.0) / 2.0, FLASH.parked), ("ring", d["ax_ring_z"], FLASH.top[0][1]),
        ("cable shelf", d["ax_shelf_r"], FLASH.top[0][0]), ("skirt", d["ax_skirt"][1], FLASH.top[1][0]),
        ("deck", d["oc_floor"] + d["oc_hub_h"] + d["oc_deck_t"], ax.DECK_TOP),
        ("width of the picture", d["ax_wide"], REPORT["picture"]["wide_deg"]),
        ("height of the picture", d["ax_high"], REPORT["picture"]["high_deg"]),
        ("scanner", d["pivot_drop"], -SCANNER), ("click", 360.0 / d["ix_clicks"], ax.CLICK),
        ("grip switch", d["ax_trigger_z"] / 1000.0, ax.FRONT_HAND),
        ("camera", d["ax_cam"], list(ax.AXIAL_CAMERA[:2])), ("distance sensor", d["ax_tof"], list(ax.RANGER[:2])),
    ):
        assert drawn == pytest.approx(assumed), name
    assert d["ix_stop"] > ax.TRAVEL and [r for r, _ in ax.RING_HOLES] == pytest.approx(d["ax_ring_in"])


# --- the page ---------------------------------------------------------------------------------------------------------

def prose():
    page = (ROOT / "docs/AXIAL_FLASHLIGHT_MODE.md").read_text(encoding="utf-8")
    return re.sub(r"\[([^]]+)\]\([^)]+\)", r"\1", page.replace("*", ""))


def test_page_quotes_the_model():
    r, text = REPORT, prose()
    a, b, c, k, s, e, h = (r[x] for x in ("A", "B", "C", "clicks", "sensors", "eyes", "hold"))
    wide, high, lux = r["picture"]["far"]["2"]
    for quote in (
        f"{100 * a['straight']['out']:.1f}% of the picture gets out, all of its 39° × 23°. Two metres from the deck it "
        f"is {wide:.1f} × {high:.1f} m, at {lux:.0f} lux of white",
        f"it lets {100 * b['share']:.0f}% out. For the whole picture the crown would have to be "
        f"{b['crown_across_mm']:.0f} mm across",
        f"steer by 15° weigh {2 * c['risley']['grams'] / 1000:.1f} kg",
        f"half the width can move by ±{c['crop']['0.5']['move_deg'][0]:.0f}°",
        f"{100 * a['out']['0']:.0f}% at level and {100 * a['out']['20']:.0f}% at 20° up, against "
        f"{100 * a['out_open']['0']:.0f}% and {100 * a['out_open']['20']:.0f}% today",
        f"a clean picture at least {math.floor(k['clicks']['worst'])}° wide",
        f"lets {100 * r['today']['past_the_tray']:.0f}% past at best",
        f"They could be as coarse as {k['coarsest_deg']:.1f}°",
        f"A middle of only 24 mm still needs a crown {b['smallest_pod_across_mm']:.0f} mm across",
        f"The glass sits {FLASH.back:.0f} mm behind the axis it tilts about, and that axis lies "
        f"{FLASH.drop:.0f} mm lower",
        f"it stands {FLASH.parked:.0f}° off upright beside the beam, with {a['parked']['clear']:.1f} mm to spare",
        f"The tray passes {a['swept']['over_the_lid']:.1f} mm over the lid",
        f"at the front or at the back, within {a['parked']['ring_play_deg']:.0f}°",
        f"the parked mirror would catch {100 * (1 - a['parked']['ring_at_90']):.0f}% of the light",
        f"the glass must be {c['glass_mm']['60']:.0f} mm long, and for 25° {c['glass_mm']['65']:.0f} mm",
        f"Between {a['between_deg'][0]:.0f}° and {a['between_deg'][1]:.1f}° neither mode reaches",
        f"with {k['slip']['roll']:.1f} N·m, and a hand on one fin starts to bend it at {k['slip']['fin']:.0f} N·m",
        f"it has {100 * e['straight']:.0f}% of the limit. On the wall side it has {100 * e['wall']:.0f}%",
        f"100 mm, {100 * e['nearest_allowed']:.0f}%. Sweeping the staff at 120° a second adds "
        f"{100 * (e['sweeping'] - 1):.0f}% to that",
        f"They see {100 * min(s['ring_sees'].values()):.0f}% to {100 * max(s['ring_sees'].values()):.0f}% of the "
        "picture",
        f"From {100 * s['camera_from_m']:.0f} cm on it sees all of it",
        f"only from {s['ranger_from_m']:.1f} m",
        f"weighs {h['mass_kg']:.1f} kg and balances {h['cg_m']:.2f} m above its foot",
        f"the front one carries {h['front_N'] / G:.1f} kg and the rear one {h['rear_N'] / G:.1f} kg",
        f"from {ax.TODAY['sway_hz']:.0f} to {ax.shakes(ax.TODAY['kg'])['sway']:.0f} Hz with the same weight on it",
        f"One hand alone would have to hold {h['one_hand_Nm']:.0f} N·m",
    ):
        assert quote in text, quote


def test_page_quotes_the_motions():
    """The two times at its top, from the table that the safety program itself makes: test_flashlight_watch.py."""
    table = (ROOT / "firmware/interlock_mcu/README.md").read_text(encoding="utf-8")
    gone = {m[1]: float(m[2]) for m in re.finditer(r"^\| ([^|]+) \| [^|]* \| gone after ([\d.]+) s", table, re.M)}
    free = max(gone[n] for n in ("falls out of both hands", "is knocked out of the hands", "slips from the front hand",
                                 "slips from the rear hand"))
    stuck = max(gone[n] for n in ("falls out of both hands, switch stuck", "slips from the front hand, switch stuck",
                                  "goes down with its holder, switch held"))
    assert (f"gone within {free:.2f} s. With the switch stuck closed as well, a staff lost while aiming goes dark "
            f"within {stuck:.2f} s") in prose()
