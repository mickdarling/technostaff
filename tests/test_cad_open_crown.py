"""The open crown as parts: it fits, it can be screwed together, its light gets out, and little of it turns."""

import math
import re
from collections import defaultdict
from pathlib import Path

import pytest

from cad import assembly as asm
from cad import checks, fasteners, weights
from cad import open_crown as crown
from cad.parts import BY_NAME, PARTS, solid
from hardware.electrical import harness
from procurement import master
from sim import open_crown as study
from sim import turret

D = asm.dims("crown")
PAGE = re.sub(r"[*`]", "", (Path(__file__).resolve().parent.parent / "docs/OPEN_CROWN.md").read_text(encoding="utf-8"))


# --- it fits -----------------------------------------------------------------------------------------

def test_nothing_collides(pool):
    """Every pair of items near the crown, with the mirror at five tilts and up to six turns."""
    jobs = crown.jobs()
    assert {n for j in jobs for n in j[:2]} == {*asm.CROWN_TILT, *asm.CROWN_PAN, *crown.NEAR}
    worst = defaultdict(float)
    for a, b, _, _, shared in pool.map(crown.clash, jobs, chunksize=30):
        worst[a, b] = max(worst[a, b], shared)
    assert {pair: round(v, 1) for pair, v in worst.items() if v > asm.TOUCH_MM3} == {}


def test_a_collision_would_be_noticed():
    """A yoke 12 mm off its place runs into a fin, hollow as that is."""
    off = 12.0 * math.sqrt(0.5)
    yoke = crown.place("crown_yoke", None, -45.0).transform(((1, 0, 0, off), (0, 1, 0, off), (0, 0, 1, 0)))
    assert asm.overlap(yoke, crown.place("crown_fins")) > asm.TOUCH_MM3


def test_what_was_left_out_is_far_below():
    """Only parts below the crown are not tried against it."""
    skipped = set(crown.STILL) - set(crown.NEAR)
    inside = {"ring_cameras", "camera_board", "ring_electronics", "ribbon_couplers"}  # in the collar, under the core
    assert inside < skipped and "crown_shell" not in crown.STILL
    top = max(asm.place(i).hi[2] for i in skipped - inside)
    assert top < D["collar_z"] + 120 < min(crown.place(i).lo[2] for i in asm.CROWN_FIXED)
    assert max(asm.place(i).hi[2] for i in inside) <= D["pan_z"]


def test_option_swaps_the_head_and_nothing_else():
    staff = asm.legless("crown")
    assert not set(staff) & set(asm.CROWN_OUT) and set(asm.CROWN) <= set(staff)
    assert set(asm.LEGLESS) - set(staff) == set(asm.CROWN_OUT)
    assert set(crown.STILL) | set(asm.CROWN_TILT) | set(asm.CROWN_PAN) == set(asm.fixed("crown")) | {
        *asm.CROWN_TILT, *asm.CROWN_PAN}
    assert not set(asm.CROWN_PAN) & set(crown.STILL)  # nothing is both


def test_everything_that_turns_clears_the_fins():
    room = crown.swept()
    assert 2.0 < room["yoke"] < 2.5 and 3.0 < room["mirror"]
    assert f"The yoke passes the fins with {room['yoke']:.1f} mm to spare" in PAGE


@pytest.mark.parametrize("step", range(len(fasteners.CROWN_SCREWS)), ids=lambda k: fasteners.CROWN_SCREWS[k].step)
def test_a_driver_reaches_every_screw(step):
    assert fasteners.blocked(fasteners.CROWN_SCREWS[step]) == {}


def test_the_study_uses_the_drawn_sizes():
    g = study.GEN1
    lid, hub = BY_NAME["crown_lid"], D["oc_floor"]
    assert (g.fin.inner, g.fin.outer, g.fin.thick) == (D["oc_fin_in"], D["oc_across"] / 2, D["oc_fin_t"])
    assert (g.mirror_long, g.mirror_wide) == tuple(D["oc_mirror"])
    assert (g.corner, g.mirror_shift, g.throw) == (D["oc_corner"], D["oc_shift"], D["pivot_drop"])
    assert (g.fin.waist, g.fin.cover, g.cable.cover) == (D["oc_waist"], D["oc_paint"], D["oc_film"])
    assert g.first == D["oc_fin_a"] and g.cable_fin == D["oc_cable_fin"]
    fin = defaultdict(lambda: 99.0)  # the innermost corner at each height
    for x, _, z in (v for f in solid("crown_fin").facets for v in f.verts):
        fin[round(z, 3)] = min(x, fin[round(z, 3)])
    for z, x in fin.items():  # the arcs of the drawing against the study's parabolas
        if 62.0 < z < 206.0:
            assert x == pytest.approx(g.fin.outer - g.fin.depth(z + D["oc_foot_z"] - D["tilt_z"]), abs=0.06)
    assert g.top[-1] == (D["oc_across"] / 2, hub) and g.lid[-1][0] == D["oc_neck_od"] / 2
    rims = crown.place("crown_lid")  # all three
    for r, z in g.lid:
        at = [v[2] - D["tilt_z"] for f in rims.facets for v in f.verts if abs(math.hypot(v[0], v[1]) - r) < 0.05]
        assert max(at) == pytest.approx(z, abs=0.05), (r, lid.title)
    yoke = crown.place("crown_yoke")
    assert min(v[2] for f in yoke.facets for v in f.verts
               if 8 < math.hypot(v[0], v[1]) < 20) - D["tilt_z"] == pytest.approx(g.top[0][1], abs=0.05)
    ear = max(v[2] for f in crown.place("crown_neck").facets for v in f.verts  # the ribs end a little higher
              if math.hypot(v[0], v[1]) > 48 and abs(math.degrees(math.atan2(v[1], v[0])) % 90 - 45) < 9)
    assert ear - D["tilt_z"] == pytest.approx(g.held, abs=0.05)


# --- light ---------------------------------------------------------------------------------------------

def _light(job):
    el, pan = job
    real = crown.beam(el, pan, spread=0.0)
    ideal = study.light(study.GEN1, math.radians(pan), math.radians(el), (26, 18))
    return el, pan, real, ideal["out"]


def test_walls_get_the_whole_picture(pool):
    jobs = [(el, pan) for pan in (0.0, 90.0) for el in (-20.0, 0.0, 20.0)]  # the crown repeats every 90 degrees
    for el, pan, real, _ in pool.map(_light, jobs):
        assert not {k for k in real["blocked"] if "fin" in k or "film" in k}, (el, pan)
        if pan == 0.0:
            assert real["clean"] == 1.0, (el, pan, real)


def test_real_parts_lose_what_the_study_says(pool):
    """Meshes against ideal mirror, rims and plates. The raster's outermost points lie on its very edge."""
    jobs = [(el, pan) for el in (-40.0, -20.0, 0.0, 20.0, 40.0) for pan in (20.0, 45.0, 70.0, 100.0)]
    gaps = [real["clean"] - ideal for _, _, real, ideal in pool.map(_light, jobs)]
    assert max(map(abs, gaps)) < 0.11 and abs(sum(gaps)) / len(gaps) < 0.05


def test_the_box_tree_finds_what_a_plain_search_finds():
    fins = crown._tree("crown_fins", None, 0.0)
    plain = [("fin", f.verts[0], f.verts[i], f.verts[i + 1]) for f in crown.place("crown_fins").facets
             for i in range(1, len(f.verts) - 1)]
    met = 0
    for k in range(72):
        a = math.radians(5 * k + 0.7)
        leg = ((3.0, 4.0, D["tilt_z"] + 10.0), (math.cos(a), math.sin(a), 0.02), 150.0)
        want = any(checks._hit(t, *leg) for t in plain)
        met += want
        assert crown._met(fins, leg) is want
    assert 0 < met < 20


def test_the_camera_under_the_mirror_sees_about_half():
    """The mirror turns above it, so its view swings round the picture's. Today it sees three quarters."""
    seen = {pan: crown.beam_camera(0.0, pan) for pan in (0.0, 90.0, 270.0)}
    today = checks.beam_camera(0.0)
    assert seen[90.0] < seen[0.0] < seen[270.0] < today
    assert (f"{100 * seen[0.0]:.0f}% of the picture in front, {100 * seen[90.0]:.0f}% on one side wall and "
            f"{100 * seen[270.0]:.0f}% on the other. In the closed head it sees {100 * today:.0f}%") in PAGE


@pytest.mark.parametrize("camera", range(4))
def test_collar_cameras_look_past_the_fins(camera):
    seen = crown.ring(camera, 6.0)
    assert set(seen) <= {"camera_ring"} and min(seen.values(), default=90.0) > 71.0


# --- weight and price -------------------------------------------------------------------------------------

def test_little_of_it_turns():
    t = crown.turning()
    names = {"module_clamps": "module_clamp"}
    rows = {r["id"]: r for r in weights.bom()}
    today = sum(rows[names.get(i, i)]["mass_g"] * rows[names.get(i, i)]["balanced"]
                for i in asm.TILT + asm.PAN if names.get(i, i) in rows)
    assert t["grams"] < 0.2 * today
    assert f"{t['grams']:.0f} g turn, not {today:.0f} g" in PAGE
    lean = 1e-3 * t["grams"] * 9.81 * t["off_mm"] * 0.5  # mN m when the staff leans 30 degrees
    assert lean < 0.25 * 60 and f"asks {lean:.0f} mN·m of the motor" in PAGE


def test_no_bearing_drags_more_than_the_motor_pushes():
    """Rubber seals would: 0.12 N m round the pan motor, and the motor has 0.05."""
    lines = {x.part_id: x for x in master.listed()}  # with the closed head's lower bearing
    for part, size in (("top_bearing", D["top_brg"]), ("low_bearing", D["low_brg"])):
        assert "ZZ" in lines[part].mpn and "shielded" in lines[part].description
        assert turret.rubber_drag(*size[:2]) > 1.5 * turret.MOTOR
    assert "ZZ" in lines["trunnion_bearing"].mpn
    rubber = turret.rubber_drag(*D["top_brg"][:2])
    assert f"at least {int(1e3 * rubber)} mN·m" in PAGE and f"about {1e3 * turret.MOTOR:.0f} to give" in PAGE
    t = crown.turning()
    lean = 1e-3 * t["grams"] * 9.81 * 1e-3 * t["off_mm"] * 0.5
    assert turret.MOTOR > 1.5 * (turret.DRAG + lean + t["kg_m2"] * math.radians(1500.0))


def test_the_study_carries_the_weights_of_the_parts():
    rows = {r["id"]: r["mass_g"] for r in weights.bom()}
    want = {"hub and deck": ("crown_hub", "crown_deck"), "pan motor and encoder": ("pan_motor",),
            "thin bearing": ("top_bearing",), "tilt motor": ("tilt_motor",), "mirror": ("crown_mirror",),
            "yoke, mirror tray and their small parts": ("crown_yoke", "crown_tray", "trunnion_pin", "trunnion_bearing",
                                                        "tilt_encoder"),
            "motor drivers": ("motor_driver", "motor_driver")}
    for name, ids in want.items():
        assert study.DECK[name] == pytest.approx(1e-3 * sum(rows[i] for i in ids), abs=0.001), name
    assert set(study.DECK) - set(want) == {"cables, posts and screws"}
    above = crown.place("deck_cameras").hi[2] - 12.5 - D["ring_z"]
    assert 1e-3 * above == pytest.approx(study.DECK_CAMERAS, abs=0.001)


def test_bearing_and_mirror_are_drawn_at_their_listed_size():
    rows = {r["id"]: r for r in weights.bom()}
    a, b, t = (float(x) for x in rows["crown_mirror"]["dims_mm"].split(" x "))
    assert crown.place("crown_mirror", 0.0).volume() == pytest.approx((a * b - 2 * D["oc_corner"] ** 2) * t, rel=0.001)
    bearing = crown.place("top_bearing")
    assert (bearing.hi[0] - bearing.lo[0], bearing.hi[2] - bearing.lo[2]) == pytest.approx((58.0, 7.0), abs=0.01)


def test_ready_made_cables_are_long_enough():
    """Ribbon W goes up the rear right fin, the only one that is not hollow, and a camera's own cable on top of it."""
    ribbon, camera = (r.long for r in study.RIBBONS)
    fin = study.GEN1.cable_fin
    up, back, front = (sum(crown.cable_run(fin, look)) for look in (None, 180.0, 0.0))
    assert up < harness.CROWN_BY_ID["W48"].length("crown") - 60 and ribbon == harness.CROWN_BY_ID["W48"].stock_mm
    assert up + 100 < ribbon and back + 50 < camera
    assert front < camera < front + 50  # it would reach, but nobody should count on it
    for quote in (f"The way is {up:.0f} mm in straight lines", f"A camera that looks back needs {back:.0f} mm of its",
                  f"One that looks forward needs {front:.0f} mm, which is too tight"):
        assert quote in PAGE, quote


def test_page_quotes_weight_and_price():
    grams = [1e3 * weights.above_the_collar(p) for p in (weights.closed_head(), weights.to_build())]
    ours, theirs = weights.crown_prices()
    assert 200 < grams[1] - grams[0] < 250 and 200 < ours - theirs < 250  # the metal neck, nearly all of it
    assert f"weighs {grams[1]:,.0f} g and the closed one {grams[0]:,.0f} g" in PAGE
    assert f"${ours:.0f} against ${theirs:.0f}" in PAGE
    made = [p for p in PARTS if p.option == "crown"]
    assert len(made) == 12 and {p.group for p in made} == {"j"}


def test_nobody_can_wind_the_wires_up():
    """One lug on the yoke and one under the hub: free as far as the program turns, caught 2 degrees after that."""
    def grip(pan):
        return asm.overlap(crown.place("crown_yoke", None, pan), crown.place("crown_hub"))
    low, high = study.GEN1.swing
    assert D["oc_stop"][0] == study.GEN1.stop and study.GEN1.stop_half == D["oc_stop"][1] + 2.0
    assert all(grip(pan) == 0.0 for pan in (low, -90.0, 0.0, 45.0, 135.0, 180.0, high))
    assert all(grip(pan) < 0.05 for pan in (low - 1.9, high + 1.9))
    assert all(grip(pan) > 5.0 for pan in (low - 2.5, high + 2.5))
    assert grip(study.GEN1.stop) > 150.0  # the whole of both faces


def test_hard_stops_catch_the_mirror():
    """Free at the working limits, touching a stop within a degree of beam after them, as in the turning head."""
    def grip(el):
        return asm.overlap(crown.place("crown_tray", el), crown.place("crown_yoke"))
    for sign, limit in ((1, D["tilt_stop_up"]), (-1, D["tilt_stop_down"])):
        assert grip(float(limit)) < 0.05
        assert grip(limit + sign * 1.0) > 0.3
