"""The second mirror among the real parts: it fits, its light gets out, and the study knows the right sizes."""

import math
import re
from collections import defaultdict
from pathlib import Path

import pytest

from cad import assembly as asm
from cad import near_ground as new
from cad import open_crown as crown
from sim import near_ground as study
from sim.near_ground import GEN1, SECOND

D = asm.dims("crown")
PAGE = re.sub(r"[*`]", "", (Path(__file__).resolve().parent.parent / "docs/NEAR_GROUND.md").read_text(encoding="utf-8"))


# --- it fits -----------------------------------------------------------------------------------------

def test_nothing_collides(pool):
    """Glass, plate and pads against everything near them, and the mirror at its two new stops."""
    jobs = new.jobs()
    worst = defaultdict(float)
    for a, b, _, _, shared in pool.map(new.clash, jobs, chunksize=12):
        worst[a, b] = max(worst[a, b], shared)
    assert {pair: round(v, 1) for pair, v in worst.items() if v > asm.TOUCH_MM3} == {}
    assert f"{len(jobs)} pairs" in PAGE


def test_a_collision_would_be_noticed():
    """6 mm lower, the tipping mirror runs into the glass."""
    low = new.part("glass").transform(((1, 0, 0, 0), (0, 1, 0, 0), (0, 0, 1, -6.0)))
    assert max(asm.overlap(low, crown.place("crown_tray", el)) + asm.overlap(low, crown.place("crown_mirror", el))
               for el in (0.0, 20.0, 40.0, 55.0)) > asm.TOUCH_MM3


def test_there_is_air_all_round():
    room = new.room()
    assert room["fins"] > 2.2 and room["tray"] > 2.2  # the yoke itself has 2.2 mm
    assert room["mirror"] > 1.0
    assert f"{room['fins']:.1f} mm from the fins and {room['mirror']:.1f} mm from the mirror as it tips" in PAGE


@pytest.mark.parametrize("name", new.PARTS)
def test_the_parts_are_whole(name):
    solid = new.part(name)
    assert solid.mesh().problems() == [] and solid.volume() > 100.0


def test_the_glass_is_where_the_study_has_it():
    glass = new.part("glass")
    assert glass.volume() == pytest.approx(SECOND.length * 2 * SECOND.half * new.GLASS_T, rel=1e-6)
    face = [(v[0], v[2] - D["tilt_z"]) for f in glass.facets for v in f.verts]
    for out in (SECOND.inner, SECOND.outer):
        assert min(math.dist(p, (out, SECOND.height(out))) for p in face) < 0.01


def test_new_stops_catch_the_mirror():
    for limit, sign in ((SECOND.top, 1.0), (SECOND.low, -1.0)):
        assert new.grip(limit) < 0.05 and new.grip(limit - sign) < 0.05
        assert new.grip(limit + sign) > 0.3


# --- the study's sizes ----------------------------------------------------------------------------------

def test_the_study_knows_what_stands_below():
    z = D["tilt_z"]
    assert z == study.HEIGHT and D["dock_od"] / 2000 == study.DOCK
    assert study.DOCK_TOP + study.HEIGHT == pytest.approx(D["dock_t"], abs=0.05)
    assert crown.place("crown_neck").lo[2] - z == pytest.approx(study.NECK_FOOT, abs=3.0)
    assert D["tube_od"] / 2 == study.SHAFT


@pytest.mark.parametrize("item, k", [("crown_fins", 0), ("crown_fins", 1), ("crown_cable_fin", 2), ("crown_fins", 3)])
def test_boxes_of_the_fin_hold_the_drawn_foot_and_ears(item, k):
    """Turned so that one fin lies along x: every corner of it, and of the ears that hold it, is in one of the boxes."""
    z = D["tilt_z"]

    def along(item):
        return [(v[0], v[1], v[2] - z) for f in crown.place(item, None).facets for v in f.verts]

    turn = -GEN1.azimuths[k]
    c, s = math.cos(turn), math.sin(turn)
    upright = ((GEN1.fin.inner, -1.4, study.UPRIGHT), (GEN1.fin.outer, 1.4, GEN1.top[-1][1] + 60.0))
    fin = [(x * c - y * s, x * s + y * c, h) for x, y, h in along(item)]
    ears = [(x * c - y * s, x * s + y * c, h) for x, y, h in along("crown_neck")]
    mine = [p for p in fin if abs(p[1]) < 12.0 and p[0] > 0.0]
    stray = [p for p in mine if not any(all(lo - 0.6 <= v <= hi + 0.6 for lo, v, hi in zip(low, p, high))
                                        for low, high in (upright, *study.FOOT))]
    assert len(mine) > 20 and not stray, stray[:4]
    edge = [(p[0], GEN1.fin.outer - GEN1.standing[k][1].depth(p[2])) for p in mine if -54.0 < p[2] < 91.0]
    assert all(x > inner - 0.1 for x, inner in edge)  # above the foot nothing stands inside the hollow
    rib = [p for p in ears if abs(p[1]) < 0.9 and 43.5 < p[0] and p[2] < study.UNDER_A_FIN + 0.1]
    assert rib and all(p[0] < study.rib_edge(p[2]) + 0.3 for p in rib)  # the short rib below the fin
    out = [p for p in ears if abs(p[1]) < 12.0 and p[0] > 43.5 and p[2] > -125.0 and p not in rib]
    stray = [p for p in out if not any(all(lo - 0.6 <= v <= hi + 0.6 for lo, v, hi in zip(low, p, high))
                                       for low, high in study.EARS)]
    assert len(out) > 8 and not stray, stray[:4]


def test_nothing_lower_on_the_staff_stands_in_the_light():
    """Buttons, switches and collars, against the light that comes down nearest to the shaft."""
    rays = []
    for el in (70.0, 66.0, 62.0):
        for pan in (0.0, 45.0, 90.0):
            at = study.setting(GEN1, SECOND, pan, el)
            for i in range(24):
                for j in range(14):
                    fate, q, d = study.follow(at, (i + 0.5) * 1280 / 24, (j + 0.5) * 720 / 14, SECOND)
                    if fate == "floor":
                        rays.append((q, d))

    def nearest(height):
        t = [(height - D["tilt_z"] - q[2]) / d[2] for q, d in rays]
        return min(math.hypot(q[0] + s * d[0], q[1] + s * d[1]) for s, (q, d) in zip(t, rays))

    lowest = {}
    for item, height, radius in new.below_the_crown():
        key = item, round(height / 10.0)
        lowest[key] = max(radius, lowest.get(key, 0.0))
    assert {"stop_button", "key_switch"} <= {item for item, _ in lowest}
    for (item, ten), radius in lowest.items():
        assert radius + 5.0 < nearest(10.0 * ten), (item, 10 * ten, radius)


# --- light -----------------------------------------------------------------------------------------------

def _light(job):
    el, pan = job
    at = study.setting(GEN1, SECOND, pan, el)
    return el, pan, new.beam(el, pan), study.spread(at, SECOND, (16, 10))["floor"]


def test_real_parts_let_through_what_the_study_says(pool):
    """Meshes against ideal mirrors, rims and plates, ray by ray over the same raster."""
    jobs = [(el, pan) for el in (44.0, 52.0, 60.0, 68.0) for pan in (0.0, 30.0, 45.0, 90.0)]
    jobs += [(el, 210.0) for el in (44.0, 60.0)]  # beside the fin that carries the cables
    gaps = {}
    for el, pan, real, ideal in pool.map(_light, jobs):
        gaps[el, pan] = real["clean"] - ideal
        assert real["clean"] > 0.05 and set(real["blocked"]) <= {
            "crown_neck", "crown_lid", "crown_fins", "crown_cable_fin", "crown_films", "crown_tray", "tilt_motor",
            "camera_ring"}
    assert max(map(abs, gaps.values())) < 0.025 and abs(sum(gaps.values())) / len(gaps) < 0.01


# --- weight ---------------------------------------------------------------------------------------------

def test_it_weighs_little_and_the_motor_can_hold_it():
    a = new.added()
    assert a["glass_g"] == pytest.approx(SECOND.length * 2 * SECOND.half * 2.0 * 2.51e-3, rel=1e-3)
    assert a["lean_mNm"] < 0.25 * 60  # the same rule as for the crown's own yoke
    assert a["kg_m2"] < 0.25 * crown.turning()["kg_m2"]
    assert f"{a['grams']:.0f} g" in PAGE and f"from {a['lean_mNm_was']:.0f} to {a['lean_mNm']:.0f} mN·m" in PAGE
