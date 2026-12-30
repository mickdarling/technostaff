"""runtime/sharp_part.py: which part of the staff's picture gets full detail, and how the operator chooses it."""
import json
import math
import xml.etree.ElementTree as ET

import pytest

from mapping.scene import Detail
from mindscope import api, draw
from mindscope.server import simulated_console
from runtime import hal
from runtime.projection_engine import OUTER, Engine, Mode, RoomMap
from runtime.sharp_part import EDGE, FOVEA, INSET, MOST, STEERS, SharpPart, hall_behind
from sim.staff import Staff, StaffParams
from sim.vec import along, angle_between, dist, sub, unit

ROOM = RoomMap.box((2.6, 2.2), (6.0, 5.0, 2.7))
NORTH = next(s for s in ROOM.surfaces if s.name == "north")
TURNED = hal.Turned(math.pi / 2, 0.0, 0.0, True)
VIEWER = (-0.8, -0.6, 1.62)
HERE = {"host": "localhost:1", "x-mindscope": "1", "content-type": "application/json"}


def look(at, *heads):
    """Heads as the ring sees them: (place, looked at)."""
    ring = (0.0, 0.0, 1.6)
    return hal.Look(at, tuple(hal.Head(k, ring, unit(sub(h, ring)), dist(h, ring), unit(sub(x, h)) if x else None)
                              for k, (h, x) in enumerate(heads)), (0.0, 0.0))


def engine(mode, *heads, seconds=1.0):
    e = Engine(Staff(StaffParams()), ROOM, cols=32, rows=18)
    e.sharp_part.set(mode)
    for n in range(round(60 * seconds)):
        t = n / 60
        e.frame(t, TURNED, look=look(t - 0.045, *heads), motion=[hal.MotionSample(t, (0.0, 0.0), (0.0, 0.0))])
    return e


# --- the choice -------------------------------------------------------------------------------------------------

def test_without_steering_everything_has_full_detail():
    e = engine("off", (VIEWER, (0.0, 2.8, 1.5)))
    assert e.sharp is None and not e.last.black
    assert {d for d, k in zip(e.last.detail, e.last.layer) if k >= 0} == {1.0}


@pytest.mark.parametrize("mode", STEERS[1:])
def test_only_the_part_round_the_spot_has_full_detail(mode):
    e = engine(mode, (VIEWER, (0.0, 2.8, 1.5)))
    p, sharp = e.last, e.sharp
    assert sharp is not None and sharp.surface == "north" and sharp.person == 0
    inside = outside = 0
    for x, layer, detail in zip(e.lands(), p.layer, p.detail):
        if layer < 0:
            continue
        off = angle_between(sub(x[1], sharp.eye), sub(sharp.spot, sharp.eye))
        if off < sharp.radius - math.radians(0.6):  # the engine draws for a moment later, when the staff leans a little
            inside += 1
            assert detail == 1.0
        elif off > sharp.radius + math.radians(0.6):
            outside += 1
            assert detail == OUTER
    assert inside > 10 and outside > 100


def test_the_mask_and_the_light_do_not_depend_on_it():
    heads = ((VIEWER, (0.0, 2.8, 1.5)), ((0.2, 1.4, 1.5), (0.0, 2.8, 1.5)))
    plain, steered = engine("off", *heads).last, engine("hybrid", *heads).last
    assert steered.light == plain.light and steered.layer == plain.layer and steered.masked == plain.masked > 0
    assert steered.detail != plain.detail


def test_by_detail_it_goes_to_the_text_whoever_looks_where():
    details = hall_behind(NORTH.wall)
    best = max(details, key=lambda d: d.weight)
    e = engine("detail", (VIEWER, (-2.0, 2.8, 1.0)))
    assert best.name == "scroll" == e.sharp.aim.why
    line = sub(best.at, e.sharp.eye)
    assert angle_between(line, sub(e.sharp.spot, e.sharp.eye)) < 1e-6


def test_by_gaze_it_goes_where_the_head_points():
    where = (-1.0, 2.8, 1.2)
    e = engine("gaze", (VIEWER, where))
    assert e.sharp.aim.why.startswith("gaze")
    assert dist(e.sharp.spot, where) < 0.05
    assert e.sharp.wanted > 3 * MOST  # heads are a poor guide, and the program knows it


def test_nobody_to_steer_by():
    assert engine("gaze", (VIEWER, None)).sharp is None  # someone is there, but the face is turned away
    assert engine("detail", (VIEWER, None)).sharp is not None  # the scene still knows what is worth seeing
    e = engine("hybrid", (VIEWER, (0.0, 2.8, 1.5)))
    e.mode = Mode.CAMERA
    assert e.choose_sharp(1.0) is None
    e.mode, e.room = Mode.PERSONAL, RoomMap()
    assert e.choose_sharp(1.0) is None


def test_a_spot_beside_the_wall_is_no_spot():
    part = SharpPart(0.08, lambda wall: (Detail("far off", (40.0, 6.0, 1.5), 1.0, 0.2),))
    part.set("detail")
    assert part.choose(0.0, 0, VIEWER, "north", NORTH.wall, (0.0, 0.0, 1.8)) is None


def test_someone_who_leaves_takes_their_habits_along():
    part = SharpPart(0.08)
    part.set("hybrid")
    part.see(0.0, [(0, VIEWER, (0.0, 1.0, 0.0)), (1, VIEWER, (0.0, 1.0, 0.0))])
    part.see(0.1, [(1, VIEWER, (0.0, 1.0, 0.0))])
    assert set(part._steering) == {1}
    with pytest.raises(ValueError, match="one of off, gaze, detail, hybrid"):
        part.set("wishes")


# --- the mirror -----------------------------------------------------------------------------------------------------

@pytest.mark.parametrize("mode", ["gaze", "detail"])
def test_the_mirror_would_send_the_light_to_the_spot(mode):
    """Light goes straight up to the glass and leaves it as the glass stands. Worked out here from the two angles."""
    e = engine(mode, (VIEWER, (1.2, 2.8, 0.9)))
    turn, tilt = e.sharp.glass
    crown = (0.0, 0.0, e.staff.params.mirror_height)
    middle = NORTH.wall.point(0.5 * NORTH.width, 0.5 * NORTH.height)
    azimuth = math.atan2(middle[1], middle[0]) + turn
    # The glass faces 45 degrees down at rest. Tilting it by an angle moves the light by twice that.
    steep = math.radians(-45.0) - tilt
    n = (math.cos(steep) * math.cos(azimuth), math.cos(steep) * math.sin(azimuth), math.sin(steep))
    out = sub((0.0, 0.0, 1.0), tuple(2.0 * n[2] * c for c in n))
    hit = NORTH.wall.meet(crown, unit(out))
    assert dist(hit, e.sharp.spot) < 1e-6


def test_the_largest_part_is_the_narrow_picture_less_its_edge():
    assert math.degrees(INSET) == pytest.approx(34.0) and math.degrees(EDGE) == pytest.approx(3.0)
    assert math.degrees(MOST) == pytest.approx(6.76, abs=0.01) and FOVEA < MOST


# --- on the operator's screen --------------------------------------------------------------------------------------

@pytest.fixture(scope="module")
def console(tmp_path_factory):
    c = simulated_console(store=tmp_path_factory.mktemp("sharp"), pace=0)
    c.simulate(key="run")
    c.turn(0.8)
    c.simulate(key="arm")
    c.turn(2.0)
    return c


def ask(c, method, path, body=None):
    a = api.handle(c, method, "/api/v1" + path, HERE, b"" if body is None else json.dumps(body).encode())
    return a.status, json.loads(a.body) if a.kind == "application/json" else a.body.decode()


def test_the_operator_chooses(console):
    assert console.shot["picture"]["steer"] == "off" and console.shot["picture"]["sharp"] is None
    assert ask(console, "POST", "/steer", {"steer": "detail"}) == (200, {"steer": "detail"})
    console.turn(0.5)
    sharp, tiles = console.shot["picture"]["sharp"], console.shot["tiles"]
    assert sharp["why"] == "scroll" and sharp["person"].startswith("person ") and len(sharp["mirror_deg"]) == 2
    assert 0 < tiles["fine"].count("1") < 0.6 * len(tiles["fine"]) and len(tiles["fine"]) == len(tiles["cells"])
    assert any("steered by detail" in e.text for e in console.run.events)
    raster = ask(console, "GET", "/pictures/raster")[1]
    assert raster.count("coarse") > 50 and "full detail" in raster
    plan = ET.fromstring(ask(console, "GET", "/pictures/room")[1])
    assert any(e.text == "sharp" for e in plan.iter())
    assert ask(console, "POST", "/steer", {"steer": "off"})[0] == 200
    console.turn(0.5)
    assert "coarse" not in ask(console, "GET", "/pictures/raster")[1]


@pytest.mark.parametrize("body", [{"steer": "eyes"}, {"steer": 1}, {}, {"steer": "gaze", "more": 1}])
def test_other_orders_are_refused(console, body):
    assert ask(console, "POST", "/steer", body)[0] == 400


def test_a_scene_keeps_the_steering_and_old_scenes_still_open(console):
    console.run.set_steer("hybrid")
    assert ask(console, "PUT", "/scenes/evening")[0] == 200
    console.run.set_steer("off")
    assert ask(console, "POST", "/scenes/evening/use")[0] == 200
    assert console.run.engine.sharp_part.mode == "hybrid"
    file = console.store / "scenes" / "evening.json"
    old = json.loads(file.read_text())
    del old["steer"]
    file.write_text(json.dumps(old))
    assert ask(console, "POST", "/scenes/evening/use")[0] == 200
    assert console.run.engine.sharp_part.mode == "off"
    file.write_text(json.dumps(old | {"steer": "sideways"}))
    assert ask(console, "POST", "/scenes/evening/use")[0] == 409


def test_the_drawing_puts_the_name_inside_the_walls(console):
    shot = json.loads(json.dumps(console.shot))
    for x in (-2.6, 0.0, 3.4):
        shot["picture"]["sharp"] = {"spot": [x, 2.8, 1.5], "why": "a <b> thing"}
        root = ET.fromstring(draw.room_map(shot))
        left, top, wide, high = map(float, root.get("viewBox").split())
        name = next(e for e in root.iter() if e.text == "sharp")
        assert left + 0.3 < float(name.get("x")) < left + wide - 0.3


def test_a_viewer_who_strolls_is_followed_without_a_pause():
    """The steering must keep up with pictures at 60 a second beside everything else the engine does."""
    e = Engine(Staff(StaffParams()), ROOM, cols=32, rows=18)
    e.sharp_part.set("hybrid")
    spots = []
    for n in range(120):
        t = n / 60
        head = along(VIEWER, (1.0, 0.0, 0.0), 0.6 * t)
        e.frame(t, TURNED, look=look(t - 0.045, (head, (0.5, 2.8, 1.5))),
                motion=[hal.MotionSample(t, (0.0, 0.0), (0.0, 0.0))])
        if t > 1.0:
            spots.append(e.sharp.spot)
    assert max(dist(a, b) for a, b in zip(spots, spots[1:])) < 0.5
