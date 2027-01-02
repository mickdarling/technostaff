"""The grip for either hand as parts: nothing touches, every module goes in, and it is the grip of the hand model."""

import json
import math
import re
import xml.etree.ElementTree as ET
from collections import defaultdict

import pytest

from cad import assembly as asm
from cad import modular_grip as grip
from cad.grip_drawing import bones
from cad.kernel import box, read_stl
from sim import grip as hand
from sim.grip import GRIP, PEOPLE

REPORT = json.loads(grip.RESULTS.read_text(encoding="utf-8"))
D = grip.D
DOCS = grip.FOLDER.parents[1] / "docs"
TEXT = (DOCS / "MODULAR_GRIP.md").read_text(encoding="utf-8")
PAGE = TEXT.replace("**", "")


# --- it fits ----------------------------------------------------------------------------------------------------------

def test_nothing_collides(pool):
    """Every pair that could meet, with the lower sleeve at nine angles and the screen turned for both hands."""
    jobs = sorted(set(grip.jobs()), key=lambda j: (j[0][0], j[1][0]))
    worst = defaultdict(float)
    for a, b, shared in pool.map(grip.clash, jobs, chunksize=12):
        worst[a[0], b[0]] = max(worst[a[0], b[0]], shared)
    assert {pair: round(v, 1) for pair, v in worst.items() if v > asm.TOUCH_MM3} == {}
    assert REPORT["pairs"] == len(jobs) and REPORT["collisions"] == 0
    assert f"{len(jobs):,} pairs of parts were tried" in PAGE


def test_every_item_is_tried():
    seen = {i[0] for j in grip.jobs() for i in j}
    everything = {i for items in grip.MODULES.values() for i in items} | {*grip.UPPER, *grip.LOWER, *grip.STAFF}
    assert seen == everything
    assert {-90.0, 90.0} <= set(grip.TURNS) and all(hand.ring_at(p) < 90.0 for p in PEOPLE.values())


def test_modules_go_in_and_out(pool):
    """Tongue first, leaning out by ten degrees. In the fingers' bay right under a hook."""
    jobs = [(m, "thumb") for m in grip.THUMB] + [(m, "fingers") for m in grip.FINGERS]
    for way in pool.map(grip.goes_in, jobs):
        assert way["worst_mm3"] < grip.GRAZE_MM3, way
    assert len(grip.WAY_IN) == 8 and "eight steps" in PAGE


def test_a_module_cannot_fall_out():
    """Pulled straight out it is held by its tongue, and pulled along it is held by the walls."""
    cover = grip.own("grip_cover")
    sleeve = grip.own("grip_thumb_half").transform(grip.turning(180.0, -D["gr_bay_z"]))
    out = cover.transform(((1.0, 0.0, 0.0, 3.0), (0.0, 1.0, 0.0, 0.0), (0.0, 0.0, 1.0, 0.0)))
    assert asm.overlap(out, sleeve) > 10.0
    for z in (-1.0, 1.0):
        assert asm.overlap(grip.moved(cover, z=z), sleeve) > 10.0


def test_the_spine_ends_below_the_grip():
    fins = asm.place("spine_blades", None, "spine")
    gap = D["gr_z"] + D["gr_low"] - fins.hi[2]
    assert gap == pytest.approx(1.5) and "1.5 mm. The foot ring keeps the hand off them" in PAGE
    assert fins.hi[0] > GRIP.palm_r  # they stand out beyond the palm's sleeve. So the ring is needed
    assert D["gr_ring"][0] > GRIP.palm_r + 6.0
    cells = asm.place("cells", None, "spine").hi[2]
    assert f"ends {(D['gr_z'] + D['gr_low'] - cells) / 10:.0f} cm below" in PAGE


def test_the_cable_hole_misses_what_is_inside():
    """The looms, in the staff with the thermal spine: the one to build."""
    for item in ("safety_loom", "work_loom"):
        solid = asm.place(item, None, "spine") & box((-30.0, -30.0, D["gr_z"] + D["gr_low"]),
                                                     (30.0, 30.0, D["gr_z"] + D["gr_top"]))
        out = max(math.hypot(v[0], v[1]) for f in solid.facets for v in f.verts)
        assert D["tube_od"] / 2 - 1.7 - out > 6.0


# --- for either hand --------------------------------------------------------------------------------------------------

def test_both_sides_of_the_grip_are_alike():
    """Seen in a mirror, every part that a hand touches is the same part. Only hidden grooves for the cable differ."""
    over = (1.0, 0.0, 0.0, 0.0), (0.0, -1.0, 0.0, 0.0), (0.0, 0.0, 1.0, 0.0)
    for name in ("grip_thumb_half", "grip_bay_half", "grip_palm_half", "grip_stick", "grip_mouse", "grip_pad"):
        mesh = read_stl(grip.FOLDER / f"{name}.stl")
        turned = [tuple(sum(r[i] * p[i] for i in range(3)) for r in over) for p in mesh.points]
        for axis in range(3):
            assert min(p[axis] for p in turned) == pytest.approx(mesh.lo[axis], abs=0.05), name
            assert max(p[axis] for p in turned) == pytest.approx(mesh.hi[axis], abs=0.05), name
        assert abs(mesh.centroid()[1]) < 0.5, name
    right, left = grip.place("grip_hook_right"), grip.place("grip_hook_left")
    assert right.mesh().volume() == pytest.approx(left.mesh().volume())
    assert right.lo[1] == pytest.approx(-left.hi[1]) and right.hi[2] == pytest.approx(left.hi[2])


def test_the_screen_leans_as_the_model_says():
    """The drawn glass lies where the model's does, looks the same way, and a left hand's is the mirror image."""
    at = {}
    for side in ("right", "left"):
        glass = grip.place("grip_glass", "thumb", 0.0, side).mesh()
        at[side] = glass.centroid()
        flat = max(glass.triangles, key=lambda t: _area(*(glass.points[i] for i in t)))
        a, b, c = (glass.points[i] for i in flat)
        n = hand.unit(_cross(hand.sub(b, a), hand.sub(c, a)))
        want = hand.facing(GRIP.wedge)
        want = want if side == "right" else (want[0], -want[1], want[2])
        assert abs(hand.dot(n, want)) == pytest.approx(1.0, abs=1e-3), side
    assert at["right"] == pytest.approx(hand.screen_at(GRIP.wedge), abs=0.2)
    assert at["left"] == pytest.approx((at["right"][0], -at["right"][1], at["right"][2]), abs=0.01)


def _cross(a, b):
    return a[1] * b[2] - a[2] * b[1], a[2] * b[0] - a[0] * b[2], a[0] * b[1] - a[1] * b[0]


def _area(a, b, c):
    return math.hypot(*_cross(hand.sub(b, a), hand.sub(c, a)))


def test_model_and_drawing_have_the_same_sizes():
    z = D["gr_bay_z"]
    bars = [(-z - low - D["gr_bar"][0], -z - low) for low in D["gr_bar_z"]]
    wheel = -z - D["gr_wheel_z"]
    half = D["gr_wheel"][1] / 2
    assert GRIP.palm_r == pytest.approx(D["tube_od"] / 2 + 3.5) and GRIP.skin_r == D["gr_skin"]
    for drawn, model in zip((bars[0], (wheel - half, wheel + half), bars[1]), GRIP.bars):
        assert drawn == pytest.approx(model, abs=0.05)
    assert GRIP.wheel_r == pytest.approx(D["gr_wheel"][2] + D["gr_wheel"][0] / 2)
    assert GRIP.half_bar == D["gr_bar"][1] and GRIP.wedge == D["gr_wedge"] and GRIP.glass == D["gr_glass"]
    assert GRIP.stick == pytest.approx((D["gr_stick"][3], z + D["gr_stick_z"]))
    assert GRIP.keys == pytest.approx((D["gr_thumb_skin"] + D["gr_proud"], D["gr_key"][0]))
    assert GRIP.screen == pytest.approx((*D["gr_seat"], D["gr_dial"])) and GRIP.screen_z == z + D["gr_seat_z"]
    assert GRIP.hook == pytest.approx((D["tube_od"] / 2 + 4.7, D["gr_hook"][1], D["gr_hook"][2]), abs=0.05)
    assert hand.HOOK_AT == pytest.approx(D["gr_z"] / 1000.0) and hand.ROLL == D["gr_roll"]
    assert GRIP.stop[1] == pytest.approx(D["stop_z"] - D["gr_z"])


@pytest.mark.parametrize("who", PEOPLE)
def test_the_wooden_hand_touches_what_the_model_says(who):
    """The pictures show the model's hand: its middle finger ends over the wheel and its thumb on the stick."""
    p = PEOPLE[who]
    rods = bones(p, "stick")
    over = [math.degrees(math.atan2(q[1], q[0])) for _, q, _, _ in rods
            if math.hypot(q[0], q[1]) == pytest.approx(GRIP.wheel_r + p.half)]
    assert max(over) == pytest.approx(hand.ring_at(p), abs=0.1)
    assert any(q == pytest.approx((-GRIP.stick[0] - p.half, 0.0, GRIP.stick[1])) for _, q, _, _ in rods)
    base = hand.thumb_root(p)
    joint = next(q for a, q, _, _ in rods if a == pytest.approx(base))
    end = (-GRIP.stick[0] - p.half, 0.0, GRIP.stick[1])
    assert math.dist(base, joint) + math.dist(joint, end) == pytest.approx(p.thumb)


# --- files, weights and words -----------------------------------------------------------------------------------------

def test_files_are_what_the_sources_draw(pool):
    """If this fails, run: python3 -m cad.modular_grip"""
    for name, new in zip(grip.BY_NAME, pool.map(grip.drawn, grip.BY_NAME)):
        kept, row = read_stl(grip.FOLDER / f"{name}.stl"), REPORT["parts"][name]
        assert kept.volume() == pytest.approx(new.volume(), rel=1e-3), name
        assert list(kept.size) == pytest.approx(list(new.size), abs=0.02), name
        assert kept.problems() == [] and kept.shells() == 1, name
        assert row["mass_g"] == pytest.approx(grip.grams(grip.BY_NAME[name], kept), abs=0.1), name


def test_a_mouse_button_has_no_hole_in_it():
    """Its groove once broke through to the switches. Points less edges plus faces is 2 if there is no hole."""
    mesh = read_stl(grip.FOLDER / "grip_bar.stl")
    edges = {tuple(sorted((t[i], t[(i + 1) % 3]))) for t in mesh.triangles for i in range(3)}
    assert len({i for t in mesh.triangles for i in t}) - len(edges) + len(mesh.triangles) == 2


def test_weights_and_sizes_are_the_committed_ones():
    w = grip.weights()
    assert w["configs_g"] == pytest.approx(REPORT["weights"]["configs_g"], abs=0.3)
    assert 1000 * hand.GRIP_KG == pytest.approx(max(w["configs_g"].values()), abs=5.0)
    for k, grams in w["configs_g"].items():
        assert int(re.search(rf"^\| {k} \|.*\| (\d+) g \|", TEXT, re.M)[1]) == pytest.approx(grams, abs=0.6), k
    out = grip.reach_out()
    assert out == pytest.approx(REPORT["out_mm"], abs=0.1)
    for quote in (f"thumbstick {out['stick']:.0f} mm, screen {out['screen']:.0f} mm, hooks {out['hook']:.0f} mm, "
                  f"foot ring {out['foot_ring']:.0f} mm", f"the grip is {2 * out['hook'] / 10:.1f} cm wide",
                  f"{(D['gr_top'] - D['gr_low']) / 10 + 0.001:.1f} cm, from {(D['gr_z'] + D['gr_low']) / 10:.0f} to "
                  f"{(D['gr_z'] + D['gr_top']) / 10:.0f} cm above the floor"):
        assert quote in PAGE, quote


@pytest.mark.parametrize("name, pictures", [("configs", 6), ("hands", 6), ("sight", 3), ("parts", 6)])
def test_pictures_are_there(name, pictures):
    """If this fails, run: python3 -m cad.modular_grip --draw"""
    path = DOCS / "figures" / f"grip_{name}.svg"
    root = ET.fromstring(path.read_text())
    wide, tall = float(root.get("width")), float(root.get("height"))
    assert len(root.findall("{*}image")) == pictures and f"figures/{path.name}" in TEXT
    for t in root.findall("{*}text"):
        x, size = float(t.get("x")), float(t.get("font-size"))
        words = 0.56 * size * len(t.text)
        left = {"start": x, "middle": x - words / 2, "end": x - words}[t.get("text-anchor", "start")]
        assert -4 < left and left + words < wide + 12 and size < float(t.get("y")) < tall, t.text
