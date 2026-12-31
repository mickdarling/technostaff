"""runtime/projection_engine.py: the room, the views, the masks and the frame clock."""
import json
import math
import random
from dataclasses import replace

import pytest

from runtime import hal
from runtime.projection_engine import (
    GEN1_DELAY,
    HOME,
    Engine,
    Mode,
    RoomMap,
    Scheduler,
    Surface,
    to_json,
)
from sim.interlock import Detection, blank_mask, exclusion_zone
from sim.parallax import LIMIT, drawn_at, fair_view, misplaced, shared_depth, through
from sim.staff import Staff, StaffParams, aim, tilted
from sim.vec import along, dist, segment_distance, sub, unit

ROOM = RoomMap.box((2.6, 2.2), (6.0, 5.0, 2.7))
STAFF = Staff(StaffParams())
NORTH = hal.Turned(math.pi / 2, 0.0, 0.0, True)
ALICE, BOB = (-0.8, -0.6, 1.62), (1.0, 0.4, 1.70)


def seen(*heads, at=0.0, looks=None):
    """A camera result with these heads, looked at from the ring."""
    origin = (0.0, 0.0, 1.6)
    looks = looks or [(0.0, 2.8, 1.5)] * len(heads)
    return hal.Look(at, tuple(hal.Head(k, origin, unit(sub(h, origin)), dist(h, origin), unit(sub(x, h)))
                              for k, (h, x) in enumerate(zip(heads, looks))), (0.0, 0.0))


def engine(**kw):
    return Engine(STAFF, kw.pop("room", ROOM), **{"cols": 32, "rows": 18} | kw)


def run(e, *heads, turned=NORTH, start=0.0, looks=None, **kw):
    """One second of pictures: enough for the vision layer to trust what it sees."""
    p = None
    for n in range(60):
        t = start + n / 60
        p = e.frame(t, turned, look=seen(*heads, at=t - 0.03, looks=looks),
                    motion=[hal.MotionSample(t, (0.0, 0.0), (0.0, 0.0))], **kw)
    return p


# --- the room -----------------------------------------------------------------------------------------------

def test_box_walls_close_the_room():
    rng = random.Random(4)
    for _ in range(300):
        a = rng.uniform(-math.pi, math.pi)
        d = unit((math.cos(a), math.sin(a), rng.uniform(-0.2, 0.2)))
        hit = ROOM.hit((0.0, 0.0, 1.4), d)
        assert hit is not None
        assert all(-1e-6 <= v + o <= s + 1e-6 for v, o, s in zip(hit[1], (2.6, 2.2, 0.0), (6.0, 5.0, 2.7)))


def test_forbidden_area_wins_over_its_wall():
    door = Surface("door", (0.0, 2.8, 0.0), (1.0, 0.0, 0.0), (0.0, 0.0, 1.0), 0.9, 2.0, "never")
    room = ROOM.with_surface(door)
    assert room.hit((0.0, 0.0, 1.4), unit((0.4, 2.8, 0.0)))[0].name == "door"
    assert room.hit((0.0, 0.0, 1.4), unit((-0.4, 2.8, 0.0)))[0].name == "north"
    assert room.without("door") == ROOM
    with pytest.raises(KeyError):
        ROOM.without("door")


def test_room_survives_json():
    assert RoomMap.from_dict(json.loads(json.dumps(ROOM.to_dict()))) == ROOM


@pytest.mark.parametrize("change", [
    {"use": "mirror"}, {"width": 0.0}, {"height": 99.0}, {"up": (1.0, 0.0, 0.1)}, {"corner": (0.0, math.nan, 0.0)},
    {"right": (1.0, 0.0)}])
def test_impossible_surfaces_are_refused(change):
    good = {"name": "x", "corner": (0.0, 0.0, 0.0), "right": (1.0, 0.0, 0.0), "up": (0.0, 0.0, 1.0), "width": 1.0,
            "height": 1.0}
    Surface(**good)
    with pytest.raises(ValueError):
        Surface(**good | change)


# --- the frame clock ----------------------------------------------------------------------------------------

def test_clock_keeps_sixty_pictures_a_second():
    s = Scheduler(60.0)
    assert sum(s.due(ms / 1000) for ms in range(5000)) == 300
    assert s.dropped == 0


def test_clock_drops_late_pictures_and_never_queues_them():
    s = Scheduler(60.0)
    s.due(0.0)
    assert s.due(0.105)  # six pictures were due since: five of them are gone
    assert s.dropped == 5
    assert not s.due(0.106)


# --- the views ----------------------------------------------------------------------------------------------

def test_views_are_drawn_for_the_eyes_that_were_seen():
    p = run(engine(), ALICE)
    assert not p.black
    [layer] = [x for x in p.layers if x.surface == "north"]
    assert dist(layer.eye, ALICE) < 1e-6
    wall = next(s for s in ROOM.surfaces if s.name == "north").wall
    for x in ((0.4, 4.0, 1.0), (-1.0, 6.0, 2.0), (0.0, 3.0, 1.5)):  # virtual points behind the wall
        u, v = through(layer.matrix, wall, x)
        flat = wall.coordinates(drawn_at(wall, ALICE, x))
        assert math.dist((u, v), flat) < 1e-9


def test_beam_matrix_puts_a_place_on_the_wall_on_its_pixel():
    """The matrix that a graphics card gets agrees with rays traced through the mirror, in a leaning staff."""
    e = engine()
    for n in range(60):
        t = n / 60
        look = hal.Look(t, (), (0.01, -0.006))
        p = e.frame(t, NORTH, look=look, motion=[hal.MotionSample(t, (0.0, 0.0), (0.01, -0.006))])
    place, optics = e.place(GEN1_DELAY), STAFF.at(aim(NORTH.azimuth, NORTH.elevation))
    for px, py in ((100, 80), (640, 360), (1200, 700)):
        o, d = optics.trace(px, py)
        x = ROOM.hit(place.point(o), place.dir(d))[1]
        a, b, w = (sum(row[k] * (*x, 1.0)[k] for k in range(4)) for row in p.beam)
        assert math.dist((a / w, b / w), (px, py)) < 1e-6


def test_two_people_get_two_windows():
    e = engine()
    p = run(e, ALICE, BOB, looks=[(-1.0, 2.8, 1.5), (1.0, 2.8, 1.5)])
    assert {x.viewer for x in p.layers} == {"person 0", "person 1"}
    shares = e.shares()
    assert shares["person 0"] > 0.1 and shares["person 1"] > 0.1
    assert sum(shares.values()) == pytest.approx(1.0)


@pytest.mark.parametrize("size,xy,name", [((6.0, 5.0, 2.7), (2.6, 2.2), "north"),
                                          ((9.0, 12.0, 3.0), (4.5, 4.0), "north"),
                                          ((6.0, 5.0, 2.7), (2.6, 2.2), "over the sofa")])
def test_a_shared_picture_knows_the_wall_it_is_on(size, xy, name):
    """Two people share a wall: as much depth as this wall allows, whatever the room's size and the wall's name."""
    box = RoomMap.box(xy, size)
    far = next(s for s in box.surfaces if s.name == "north")
    room = box.without("north").with_surface(replace(far, name=name))
    e = engine(room=room)
    e.rule = "shared"
    p = run(e, ALICE, BOB, looks=[(-0.2, size[1] - xy[1], 1.5), (0.2, size[1] - xy[1], 1.5)])
    [index] = [k for k, x in enumerate(p.layers) if x.surface == name]
    assert p.layers[index].viewer == "person 0+person 1"
    middle = fair_view((ALICE, BOB))
    want = shared_depth((ALICE, BOB), middle, wall=far.wall)
    assert {round(d, 9) for d, k in zip(p.depth, p.layer) if k == index} == {round(want, 9)}
    assert abs(want - shared_depth((ALICE, BOB), middle)) > 0.04, "the study's own wall would give another answer"
    for who in (ALICE, BOB):
        assert misplaced(who, middle, want, far.wall) <= LIMIT + 1e-9


def test_one_chosen_viewer():
    e = engine()
    e.viewers = (1,)
    assert {x.viewer for x in run(e, ALICE, BOB).layers} == {"person 1"}


def test_camera_mode_draws_for_the_lens_only():
    e = engine()
    e.mode = Mode.CAMERA
    p = run(e, ALICE, film=hal.CameraPose(0.0, (-1.0, -1.0, 1.5), (0.0, 2.8, 1.4)))
    assert {x.viewer for x in p.layers} == {"camera"}
    assert max(p.detail) == 1.0


def test_camera_mode_without_a_tracker_shows_plain_light():
    e = engine()
    e.mode = Mode.CAMERA
    p = run(e, ALICE)
    assert p.layers == () and max(p.light) == 0.25


def test_nothing_is_drawn_on_forbidden_or_unknown_places():
    door = Surface("door", (-2.6, 2.8, 0.0), (1.0, 0.0, 0.0), (0.0, 0.0, 1.0), 6.0, 2.7, "never")
    p = run(engine(room=RoomMap((door,))))
    assert p.black and "both edges" in p.reason, "not even the strip for the photodiodes"
    assert max(run(engine(room=RoomMap())).light) == 0.0
    plain = Surface("wall", (-2.6, 2.8, 0.0), (1.0, 0.0, 0.0), (0.0, 0.0, 1.0), 6.0, 2.7, "plain")
    p = run(engine(room=RoomMap((plain,))), ALICE)
    assert p.layers == () and max(p.light) == 0.25


# --- the masks ----------------------------------------------------------------------------------------------

@pytest.mark.parametrize("seed", range(6))
def test_mask_is_the_proven_one(seed):
    """Tile for tile the mask that sim/interlock.py was tested with, for any lean, aim and heads."""
    rng = random.Random(seed)
    e = engine()
    place = tilted(HOME, (rng.gauss(0, 0.01), rng.gauss(0, 0.01), 0.0))
    turned = hal.Turned(rng.uniform(-3, 3), rng.uniform(-0.5, 0.8), 0.0, True)
    optics, rays = e.rays(turned)
    zones = []
    for person in range(2):
        o, d = optics.virtual_ray(rng.uniform(0, 1280), rng.uniform(0, 720))
        head = along(o, d, rng.uniform(2.0, 4.0))
        origin = (0.0, 0.0, 1.6)
        found = Detection(person, origin, unit(sub(head, origin)), dist(head, origin), 0.0)
        zones.append(exclusion_zone(found, 0.0, 0.09, e.vision.cfg))
    mine = e.mask(place, optics, rays, tuple(zones))
    assert mine == blank_mask(optics, place, tuple(zones), cols=e.cols, rows=e.rows)
    assert any(mine) and not all(mine)


def test_no_lit_ray_comes_near_a_head_in_the_beam():
    e = engine()
    head = (0.1, 1.6, 1.45)
    p = run(e, head)
    assert p.masked > 0.05
    optics, rays = e.rays(NORTH)
    for light, ray in zip(p.light, rays):
        if light > 0.0:
            assert segment_distance(ray[0], along(*ray, 8.0), head, head) > 0.15


def test_eyes_seen_by_the_beam_camera_are_dark_even_if_the_ring_misses_them():
    e = engine()
    p = run(e, eyes=hal.EyesInBeam(1.0, ((640.0, 360.0),)))
    middle = (e.rows // 2) * e.cols + e.cols // 2
    assert p.light[middle] == 0.0 and p.masked > 0.02
    assert e.heads == ()


def test_dark_when_the_cameras_stop():
    e = engine()
    run(e, ALICE)
    still = [e.frame(1.0 + n / 60, NORTH) for n in range(30)]
    first = next(n for n, p in enumerate(still) if p.black)
    assert (first / 60) < 0.25 and all(p.black for p in still[first:])
    assert not run(e, ALICE, start=2.0).black  # and comes back without a restart


def test_dark_picture_has_no_light_at_all():
    e = engine()
    e.asked_dark = "asked to be dark"
    p = run(e, ALICE)
    assert p.black and p.light == () and not p.pilot and p.reason == "asked to be dark"
    assert p.mask_number > 0  # the masks go on, so that the light may come back at once


def test_list_for_the_graphics_program_is_plain_json():
    d = json.loads(to_json(run(engine(), ALICE, BOB)))
    assert len(d["light"]) == d["cols"] * d["rows"] == 576
    assert len(d["layers"][0]["matrix"]) == 4 and len(d["beam"]) == 3
