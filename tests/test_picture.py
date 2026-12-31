"""runtime/picture: the shaders draw what the reference says, and no slip in them can light up a head.

The first half runs everywhere. The second needs moderngl and a graphics card, and is skipped without them.
"""
import math
import random
import re
import shutil
import subprocess
from dataclasses import replace
from functools import lru_cache
from unittest import mock

import pytest

from mapping.adapters import graphics_card
from mapping.raster import CARD, empty
from runtime import edge_strip, hal
from runtime.mock import standing, walking
from runtime.picture import card, es, exact, numbers, proof
from runtime.picture.screen import FAILED, LATE, MAKING, Screen
from runtime.projection_engine import Engine, Mode, Order, Surface
from sim.open_crown import GEN1 as CROWN
from sim.parallax import through
from sim.split_room import Viewer
from sim.staff import Projector, aim
from sim.vec import along, dist, scale, segment_distance, sub
from tests.test_runtime_engine import ALICE, BOB, NORTH, ROOM, STAFF, engine, run, seen
from tests.test_runtime_system import goes_dark, lit, staff

WHY = graphics_card.missing()
needs_card = pytest.mark.skipif(WHY is not None, reason=str(WHY))
CHECKER = shutil.which("glslangValidator")
CORNER = hal.Turned(math.radians(45), 0.0, 0.0, True)
HIGH = hal.Turned(math.pi / 2, math.radians(25), 0.0, True)
INWARD = hal.Turned(math.radians(75), 0.0, 0.0, True)
FIN = hal.Turned(math.radians(75), math.radians(10), 0.0, True)  # part of the light ends inside the crown
DOOR = Surface("door", (0.2, 2.8, 0.0), (1.0, 0.0, 0.0), (0.0, 0.0, 1.0), 0.7, 2.0, "never")
SCREEN = Surface("screen", (-1.0, 2.0, 0.6), (1.0, 0.0, 0.0), (0.0, 0.0, 1.0), 0.9, 1.0)  # stands before the wall
COLS, ROWS = 1280 // numbers.CELL, 720 // numbers.CELL


def leaning(e, turned, *heads, lean=(0.03, -0.02), **kw):
    """The same second as ``run``, with a staff that is held at an angle."""
    p = None
    for n in range(60):
        t = n / 60
        look = replace(seen(*heads, at=t - 0.03, **kw), lean=lean)
        p = e.frame(t, turned, look=look, motion=[hal.MotionSample(t, (0.0, 0.0), lean)])
    return p


def two(rule):
    e = engine()
    e.rule = rule
    return run(e, ALICE, BOB, looks=[(-0.6, 2.8, 1.5), (0.5, 2.8, 1.5)])


def film():
    e = engine()
    e.mode = Mode.CAMERA
    return run(e, ALICE, film=hal.CameraPose(0.0, (0.5, -1.0, 1.5), (0.0, 2.8, 1.4)))


def dimmed():
    e = engine()
    e.brightness = 0.4
    return run(e, ALICE)


CASES = {
    "one person": lambda: (run(engine(), ALICE), STAFF, NORTH),
    "leaning": lambda: (leaning(engine(), NORTH, ALICE), STAFF, NORTH),
    "a corner of the room": lambda: (run(engine(), ALICE, turned=CORNER, looks=[(3.0, 2.6, 1.5)]), STAFF, CORNER),
    "past the mirror's edge": lambda: (run(engine(), ALICE, turned=HIGH), STAFF, HIGH),
    "a head in the picture": lambda: (run(engine(), (0.5, 2.0, 1.6)), STAFF, NORTH),
    "two, split": lambda: (two("seam"), STAFF, NORTH),
    "two, the first keeps it": lambda: (two("lock"), STAFF, NORTH),
    "two, one shared": lambda: (two("shared"), STAFF, NORTH),
    "a film camera": lambda: (film(), STAFF, NORTH),
    "nobody": lambda: (run(engine()), STAFF, NORTH),
    "dimmed": lambda: (dimmed(), STAFF, NORTH),
    "a door": lambda: (run(engine(room=ROOM.with_surface(DOOR)), ALICE), STAFF, NORTH),
    "a screen before the wall": lambda: (run(engine(room=ROOM.with_surface(SCREEN)), ALICE), STAFF, NORTH),
    "the open crown": lambda: (run(Engine(CROWN.staff(), ROOM), ALICE, turned=INWARD), CROWN.staff(), INWARD),
    "part of it stays inside": lambda: (run(Engine(CROWN.staff(), ROOM), ALICE, turned=FIN), CROWN.staff(), FIN),
}


@lru_cache(maxsize=None)
def case(name: str) -> tuple:
    picture, base, turned = CASES[name]()
    assert not picture.black, picture.reason
    return picture, base, turned


def order(name: str) -> Order:
    return case(name)[0].order


@lru_cache(maxsize=None)
def dark(name: str) -> list[bool]:
    """The engine's own mask, worked out for the shaders' small cells."""
    picture, base, turned = case(name)
    e = Engine(base, picture.order.room, cols=COLS, rows=ROWS)
    optics, rays = e.rays(turned)
    return e.mask(picture.order.place, optics, rays, picture.order.zones)


def small(name: str, stamp: int = 1) -> bytes:
    """What ``small.glsl`` should bring back, from the engine's mask."""
    hidden, out = dark(name), bytearray()
    for j in range(ROWS):
        left = not hidden[j * COLS]
        for i in range(COLS):
            on = i == 0 and left or i == COLS - 1 and not left and not hidden[(j + 1) * COLS - 1]
            out += bytes((255 if on else 0 if hidden[j * COLS + i] else 120, 255 if on else 0, 0, stamp))
    return bytes(out)


# --- the numbers ----------------------------------------------------------------------------------------------------

def test_the_block_fits_every_graphics_unit():
    """OpenGL ES 3.0 promises room for 224 rows of four in a fragment shader, and ES 3.1 for 256."""
    ends = [numbers.START[name] + many * each for name, (many, each) in numbers.PARTS.items()]
    assert ends[-1] == numbers.SIZE <= 224 and ends == sorted(ends)
    assert len(numbers.pack(order("one person"))) == 4 * numbers.SIZE


@pytest.mark.parametrize("name", ["leaning", "a corner of the room", "the open crown"])
def test_the_three_rows_put_a_pixel_on_the_same_spot_as_the_mirror_does(name):
    o, p = order(name), Projector()
    origin, axes = o.place.point(o.optics.v_origin), tuple(o.place.dir(a) for a in o.optics.v_axes)
    rng, checked = random.Random(3), 0
    for _ in range(200):
        x, y = rng.uniform(0, p.width), rng.uniform(0, p.height)
        ray = o.optics.trace(x, y)
        if ray is None:
            continue
        hit = o.room.hit(o.place.point(ray[0]), o.place.dir(ray[1]))
        if hit is None:  # the floor is not on the map
            continue
        surface, spot = hit
        u, v, w = numbers.rows(surface, origin, axes)
        slope = (x - 0.5 * p.width) / p.fx, (y - 0.5 * p.height) / p.fy, 1.0
        a, b, c = (sum(q * s for q, s in zip(row, slope)) for row in (u, v, w))
        assert math.dist((a / c, b / c), surface.wall.coordinates(spot)) < 1e-9
        assert math.hypot(*slope) / c == pytest.approx(dist(origin, spot)), "and at the same distance"
        checked += 1
    assert checked > 80


def test_a_picture_that_does_not_fit_is_refused():
    o = order("a head in the picture")
    with pytest.raises(numbers.DoesNotFit):
        numbers.pack(replace(o, zones=o.zones * (numbers.PEOPLE + 1)))
    with pytest.raises(numbers.DoesNotFit):
        numbers.pack(replace(o, spots=((1.0, 1.0),) * (numbers.SPOTS + 1)))
    with pytest.raises(numbers.DoesNotFit, match="shape"):
        numbers.pack(replace(o, optics=replace(o.optics, occluders=("a lamp",))))
    with pytest.raises(ValueError, match="not a number"):
        numbers.pack(replace(o, viewers=(Viewer("ghost", (math.nan, 0.0, 1.0), (0.0, 1.0, 1.0)),)))
    with pytest.raises(ValueError, match="do not fill"):
        numbers.pack(o, cell=7)


def test_walls_behind_the_staff_take_no_room():
    many = [Surface(f"poster {k}", (0.3 * k - 2.0, -2.19, 1.0), (-1.0, 0.0, 0.0), (0.0, 0.0, 1.0), 0.2, 0.3)
            for k in range(12)]
    room = ROOM
    for s in many:
        room = room.with_surface(s)
    numbers.pack(replace(order("one person"), room=room))
    with pytest.raises(numbers.DoesNotFit):
        numbers.pack(replace(order("one person"), room=replace(room, surfaces=tuple(
            replace(s, corner=(s.corner[0], 2.79, 1.0), right=(1.0, 0.0, 0.0)) for s in many))))


# --- the shaders' text ----------------------------------------------------------------------------------------------

@pytest.mark.parametrize("name", numbers.SHADERS)
def test_each_shader_knows_only_its_own_business(name):
    text = numbers.shader(name)
    reads = set(re.findall(r"uniform sampler2D (\w+);", text))
    assert reads == {"mask": set(), "scene": set(), "last": {"scene", "mask"}, "small": {"shown"}}[name]
    body = (numbers.HERE / f"{name}.glsl").read_text()
    assert ("ZONE" in body, "SPOT" in body) == (name == "mask", name == "mask"), "heads are the mask's business"
    assert ("VIEWER" in body) == (name == "scene")


@pytest.mark.skipif(CHECKER is None, reason="glslangValidator is not installed")
@pytest.mark.parametrize("kind", numbers.HEADS)
def test_khronos_own_checker_takes_every_shader(kind, tmp_path):
    """The staff's computer speaks OpenGL ES. A desktop card would let mistakes pass that it refuses."""
    paths = [tmp_path / "corners.vert", *(tmp_path / f"{name}.frag" for name in numbers.SHADERS)]
    for path, text in zip(paths, (numbers.corners(kind), *(numbers.shader(n, kind) for n in numbers.SHADERS))):
        path.write_text(text)
    for path in paths[1:]:
        done = subprocess.run([CHECKER, "-l", paths[0], path], capture_output=True, text=True, timeout=30)
        assert done.returncode == 0, done.stdout


# --- the second look ------------------------------------------------------------------------------------------------

def test_a_picture_that_keeps_to_the_mask_may_be_shown():
    for name in ("one person", "a head in the picture", "leaning", "past the mirror's edge"):
        assert proof.wrong(order(name), small(name), 1) == "", name


def test_one_lit_cell_on_a_head_is_enough_to_stop_a_picture():
    name = "a head in the picture"
    o, good = order(name), small(name)
    discs = list(proof.discs(o))
    assert len(discs) == 3
    rng, stopped = random.Random(5), 0
    for _ in range(60):
        x, y, wide, high = rng.choice(discs)
        turn, share = rng.uniform(0, math.tau), math.sqrt(rng.random())
        i, j = int((x + share * wide * math.cos(turn)) // 8), int((y + share * high * math.sin(turn)) // 8)
        if 0 <= i < COLS and 0 <= j < ROWS:
            bad = bytearray(good)
            bad[4 * (j * COLS + i)] = 1
            assert proof.wrong(o, bytes(bad), 1) == proof.HEAD
            stopped += 1
    assert stopped > 30


def test_eyes_seen_through_the_mirror_count_as_well():
    o = replace(order("one person"), spots=((700.0, 300.0),))
    assert proof.wrong(o, small("one person"), 1) == proof.HEAD


def test_the_strip_may_stay_lit_where_its_light_never_leaves():
    """A head out there, where that light would point, is in no danger."""
    name = "part of it stays inside"
    o = order(name)
    inside = [j for j in range(ROWS) if proof._stays_inside(o, 0, j, 8)]
    assert inside and len(inside) < ROWS
    y = 8.0 * inside[len(inside) // 2] + 4.0
    assert not proof._stays_inside(o, 5, inside[0], 8), "only the strip"
    ghost = replace(o, spots=((0.0, y),), around=6.0)
    lit_there = bytearray(small(name))
    for j in inside:
        lit_there[4 * j * COLS] = lit_there[4 * j * COLS + 1] = 255
    assert proof.wrong(ghost, bytes(lit_there), 1) == ""


def test_a_lost_an_old_and_a_stripless_picture_are_stopped():
    o, good = order("one person"), small("one person")
    assert proof.wrong(o, b"", 1) == proof.LOST and proof.wrong(o, good[:-4], 1) == proof.LOST
    assert proof.wrong(o, good, 2) == proof.OTHER
    assert proof.wrong(o, bytes(b if k % 4 == 3 else 0 for k, b in enumerate(good)), 1) == proof.STRIP


# --- on the staff ---------------------------------------------------------------------------------------------------

class Pretend:
    """A painter without a card. Everything is black but the strip, until it is told to do something wrong."""

    cell = numbers.CELL

    def __init__(self):
        self.wrong, self.drawn = "", 0

    def draw(self, order: Order, stamp: int) -> bytes:
        self.drawn += 1
        if self.wrong == "breaks":
            raise RuntimeError("the graphics card hangs")
        return bytes((255 if self.wrong == "lights everything" else 0, 255, 0, stamp)) * (COLS * ROWS)


def with_screen(s, painter) -> Screen:
    s.devices.projector = Screen(painter, s.devices.projector.show, s.devices.clock.now)
    return s.devices.projector


def test_the_light_does_not_come_on_for_a_picture_that_would_light_a_head():
    s, r = staff([standing("A", 0.2, 2.0)])
    screen = with_screen(s, Pretend())
    painter = screen.painter
    painter.wrong = "lights everything"
    s.goal, s.board.key = (math.pi / 2, 0.0), "run"
    r.run_for(0.8)
    s.board.key = "arm"
    r.run_for(2.5)
    assert not r.lit and r.why_dark().endswith(f"not ready: {proof.HEAD}") and r.status.fault == "NONE"
    assert screen.refused > 100 and painter.drawn >= screen.refused, "tried again for every picture"
    painter.wrong = ""
    assert r.run_until(lambda: r.lit, 3.0), "and comes on by itself once the pictures are right"


def test_the_masks_allow_for_the_time_that_drawing_takes():
    """They used to end with the two frames until light comes, as if a picture were made in no time."""
    quick, slow = engine(), engine()
    slow.allow(MAKING)
    slow.allow(MAKING)  # told again before every picture
    a, b = run(quick, ALICE), run(slow, ALICE)
    speed = quick.vision.cfg.max_head_speed
    assert b.order.zones[0].radius - a.order.zones[0].radius == pytest.approx(speed * MAKING) == pytest.approx(0.03)
    s, r = lit([standing("A", -1.0, -0.5, looks_at=(0.0, 2.8, 1.5))])
    with_screen(s, Pretend())
    r.run_for(0.1)
    assert r.engine.making == MAKING


def test_the_engines_own_reason_comes_first():
    s, r = lit([standing("A", -1.0, -0.5, looks_at=(0.0, 2.8, 1.5))])
    with_screen(s, Pretend()).painter.wrong = "breaks"
    r.run_for(0.2)
    assert r.engine.why.startswith(FAILED)
    s.blind = True
    r.run_for(0.5)
    assert r.engine.why == "vision stale"


def test_a_picture_that_took_too_long_is_not_shown():
    s, r = lit([standing("A", -1.0, -0.5, looks_at=(0.0, 2.8, 1.5))])
    screen, now = with_screen(s, Pretend()), s.devices.clock.now
    r.run_for(0.3)
    screen.clock = lambda: now() + MAKING
    r.run_for(0.3)
    assert r.lit and screen.refused == 0
    screen.clock = lambda: now() + MAKING + 0.002
    assert goes_dark(s, r, 0.2) < 0.06 and r.why_dark() == LATE and r.status.fault == "NONE"
    screen.clock = now
    assert r.run_until(lambda: r.lit and s.board.light, 3.0)


def test_without_tiles_a_picture_is_the_same_and_little_work():
    e, slim = engine(), engine()
    slim.tiles = False
    p, q = run(e, ALICE, (0.5, 2.0, 1.6)), run(slim, ALICE, (0.5, 2.0, 1.6))
    assert not q.black and q.light == () and q.cols == 0 and q.beam == p.beam and q.strip == p.strip
    assert replace(q.order, optics=None, place=None) == replace(p.order, optics=None, place=None)
    assert (q.order.place.R, q.order.place.t) == (p.order.place.R, p.order.place.t)
    later = slim.tiled()
    assert replace(later, order=None) == replace(p, order=None) and slim.tiled() is later
    traced = 0
    trace = type(STAFF.at(aim(0.0, 0.0))).trace

    def counted(*args):
        nonlocal traced
        traced += 1
        return trace(*args)

    with mock.patch.object(type(p.order.optics), "trace", counted):
        for k in range(10):
            slim.frame(1.0 + k / 60, hal.Turned(1.5 + 0.004 * k, 0.0, 0.2, True), look=seen(ALICE, at=0.97 + k / 60))
    assert traced <= 10 * 2 * slim.rows, "only the two ends of each row, for the strip"


def test_the_screens_operator_still_sees_the_tiles():
    s, r = lit([standing("A", -1.0, -0.5, looks_at=(0.0, 2.8, 1.5))])
    with_tiles = r.telemetry()["picture"]
    with_screen(s, Pretend())
    r.run_for(0.3)
    assert not r.engine.tiles and r.engine.last.light == ()
    got = r.telemetry()["picture"]
    assert got["shares"].keys() == with_tiles["shares"].keys() and got["layers"][0]["surface"] == "north"


def test_a_card_that_breaks_puts_out_the_light_in_good_order():
    s, r = lit([standing("A", -1.0, -0.5, looks_at=(0.0, 2.8, 1.5))])
    painter = with_screen(s, Pretend()).painter
    r.run_for(0.5)
    assert r.lit and painter.drawn > 25
    painter.wrong = "breaks"
    assert goes_dark(s, r, 0.2) < 0.06
    r.run_for(1.0)
    assert r.why_dark() == f"{FAILED}: the graphics card hangs" and r.status.fault == "NONE"
    painter.wrong = ""
    assert r.run_until(lambda: r.lit and s.board.light, 3.0)


# --- the card draws what the reference says -------------------------------------------------------------------------

@lru_cache(maxsize=1)
def painter() -> card.CardPainter:
    return card.CardPainter()


@lru_cache(maxsize=2)  # each is 7 MB
def drawn(name: str) -> dict[str, bytes]:
    p = painter()
    p.draw(order(name), 9)
    return {part: p.read(part) for part in ("mask", "scene", "last", "small")}


def at(data: bytes, x: int, y: int) -> bytes:
    k = 4 * (y * 1280 + x)
    return data[k:k + 3]


def differs(o: Order, got: bytes, x: int, y: int) -> int:
    """0 if this pixel is right, 1 if only a place within half a pixel gives its colour, 2 if none does."""
    def far(want) -> bool:
        return any(abs(255.0 * a - b) > 1.0 for a, b in zip(want, got))

    want = exact.pixel(o, x + 0.5, y + 0.5)
    if want is None or not far(want):
        return 0
    near = [exact.pixel(o, x + 0.5 + a, y + 0.5 + b) for a in (-0.5, 0.0, 0.5) for b in (-0.5, 0.0, 0.5)]
    there = [n for n in near if n is not None]
    between = all(255.0 * min(c) - 1.0 <= g <= 255.0 * max(c) + 1.0
                  for g, c in zip(got, zip(*there)))
    return 1 if between else 2


@needs_card
@pytest.mark.parametrize("name", CASES)
def test_the_scene_is_the_references_pixel_for_pixel(name):
    o, scene = order(name), drawn(name)["scene"]
    if name == "a door":  # the scene leaves doors to the mask
        o = replace(o, room=o.room.without("door"))
    states = [differs(o, at(scene, x, y), x, y) for y in range(3, 720, 23) for x in range(5, 1280, 23)]
    assert len(states) > 1500 and 2 not in states
    assert states.count(1) < 0.005 * len(states), "and only at edges is the half pixel needed"


@needs_card
def test_the_scene_is_right_on_poses_recorded_from_a_swaying_staff():
    s, r = lit([walking("walker", (-1.5, -0.9), (1.5, -0.9), 1.0)], aim=(1.2, 0.05))
    kept = []
    r.between = lambda: kept.append(r.engine.last.order)
    r.run_for(1.2)
    poses = [o for o in kept[::len(kept) // 8] if o is not None]
    assert len(poses) >= 8 and len({o.place.R for o in poses}) >= 8, "it sways"
    p = painter()
    for o in poses:
        assert proof.wrong(o, p.draw(o, 4), 4) == ""
        scene = p.read("scene")
        states = [differs(o, at(scene, x, y), x, y) for y in range(7, 720, 61) for x in range(9, 1280, 61)]
        assert 2 not in states and states.count(1) <= 3


@needs_card
@pytest.mark.parametrize("name", ["one person", "leaning", "two, one shared"])
def test_a_post_stands_where_the_beams_matrix_puts_it(name):
    """By the other way round: from a place in the virtual hall, through the eye's matrix and the beam's, to a pixel."""
    picture, scene = case(name)[0], drawn(name)["scene"]
    wall = next(s for s in ROOM.surfaces if s.name == "north").wall
    if name == "two, one shared":  # flattened, so the matrix for a full depth does not apply
        eye, share = exact.seen(picture.order, wall.point(3.0, 1.4), wall, "north")
        assert 0.0 < share < 1.0
    else:
        [layer] = [one for one in picture.layers if one.surface == "north"]
        eye, share = layer.eye, 1.0
    place, away, half, _ = exact.POSTS[2]
    checked = 0
    for side in (-1.0, 1.0):
        for up in (0.9, 1.2, 1.5, 1.8):
            behind = wall.point(0.5 * wall.width * (1.0 + place) + side * half, up)
            x = sub(behind, scale(wall.normal, away - half))
            if share == 1.0:
                u, v = through(layer.matrix, wall, x)
            else:
                before = sum(a * b for a, b in zip(sub(eye, wall.corner), wall.normal))
                a, b = wall.coordinates(behind)
                e, f = wall.coordinates(eye)
                k = share * (away - half) / before
                u, v = (a + k * e) / (1 + k), (b + k * f) / (1 + k)
            a, b, c = (sum(q * w for q, w in zip(row, (*wall.point(u, v), 1.0))) for row in picture.beam)
            px, py = a / c, b / c
            if not (12 < px < 1268 and 2 < py < 718):
                continue
            row = 1280 * int(py)
            # Nothing else is as red as the front of a post, not even its own sides.
            front = {k: scene[4 * (row + k)] > 120 and scene[4 * (row + k) + 1] < 60
                     for k in range(int(px) - 3, int(px) + 4)}
            for k, on in front.items():
                if abs(k + 0.5 - px) > 0.5 + abs(picture.order.place.R[0][2]):  # which is how far a leaning edge moves
                    assert on == ((k + 0.5 - px) * side < 0), (px, py, front)
            checked += 1
    assert checked >= 6


@needs_card
@pytest.mark.parametrize("name", [n for n in CASES if n != "a door"])
def test_the_mask_is_the_engines_own(name):
    mask, hidden = drawn(name)["mask"], dark(name)
    wrong = [k for k in range(COLS * ROWS) if (mask[4 * k + 1] == 0) != hidden[k]]
    assert len(wrong) <= 2, "a cell or two may fall the other way, for want of digits"
    assert set(mask[2::4]) == {9} and set(mask[0::4]) | set(mask[1::4]) <= {0, 255}


@needs_card
def test_no_light_goes_near_a_head_or_a_door():
    """Followed over the real mirror, pixel by pixel."""
    rng = random.Random(8)
    for name in ("a head in the picture", "a door"):
        o, last = order(name), drawn(name)["last"]
        lit_ones = [k for k in rng.sample(range(1280 * 720), 6000) if any(last[4 * k:4 * k + 3])]
        assert 500 < len(lit_ones) < 5500
        for k in lit_ones[:2500]:
            ray = o.optics.trace(k % 1280 + 0.5, k // 1280 + 0.5)
            if ray is None:
                continue
            a, d = o.place.point(ray[0]), o.place.dir(ray[1])
            for zone in o.zones:
                assert segment_distance(a, along(a, d, 8.0), zone.near, zone.far) > zone.radius
            assert o.room.hit(a, d)[0].use != "never"


@needs_card
@pytest.mark.parametrize("name", CASES)
def test_the_last_step_is_scene_times_mask_and_a_strip(name):
    got = drawn(name)
    scene, mask, last = got["scene"], got["mask"], got["last"]
    wide = edge_strip.WIDE
    rng = random.Random(name)
    columns = [*range(wide + 2), *range(1280 - wide - 2, 1280), *rng.sample(range(1280), 30)]
    for y in rng.sample(range(720), 60):
        row = y // 8 * COLS
        for x in columns:
            strip, may = mask[4 * (row + x // 8)], mask[4 * (row + x // 8) + 1]
            on = strip and (x < wide or x >= 1280 - wide and not mask[4 * row])
            k = 4 * (y * 1280 + x)
            assert last[k:k + 4] == (b"\xff" * 3 if on else scene[k:k + 3] if may else bytes(3)) + b"\x09"
    assert proof.wrong(order(name), got["small"], 9) == ""


@needs_card
def test_the_small_picture_misses_no_lit_pixel():
    got = drawn("a head in the picture")
    last, few = got["last"], got["small"]
    rng = random.Random(2)
    for _ in range(300):
        i, j = rng.randrange(COLS), rng.randrange(ROWS)
        pixels = [at(last, 8 * i + x, 8 * j + y) for y in range(8) for x in range(8)]
        assert few[4 * (j * COLS + i)] == max(map(max, pixels))


# --- what goes wrong ------------------------------------------------------------------------------------------------

def replaced(name: str, text: str):
    """The painter, with one shader exchanged for another one."""
    p = painter()
    program = p.ctx.program(vertex_shader=numbers.corners(), fragment_shader=text)
    for sampler, unit in (("scene", 0), ("mask", 1), ("shown", 0)):
        if sampler in program:
            program[sampler].value = unit
    return (mock.patch.dict(p.programs, {name: program}),
            mock.patch.dict(p.shapes, {name: p.ctx.vertex_array(program, [])}))


FLOOD = "void main() { light = vec4(1.0 + order[RASTER].x); }"


@needs_card
def test_a_scene_gone_mad_cannot_reach_a_head():
    o, p = order("a head in the picture"), painter()
    honest = drawn("a head in the picture")["last"]
    nothing = "void main() { float z = order[RASTER].x - 1280.0; light = vec4(z / z); }"  # not a number
    for body in (FLOOD, nothing):
        one, other = replaced("scene", numbers.head() + "out vec4 light;\n" + body)
        with one, other:
            assert proof.wrong(o, p.draw(o, 3), 3) == ""
            last = p.read("last")
        hidden = dark("a head in the picture")
        for k in random.Random(6).sample(range(1280 * 720), 20000):
            if hidden[k // 1280 // 8 * COLS + k % 1280 // 8] and 8 <= k % 1280 < 1272:
                assert last[4 * k:4 * k + 3] == bytes(3) == honest[4 * k:4 * k + 3]


@needs_card
def test_the_second_look_finds_what_the_mask_missed():
    o, p = order("a head in the picture"), painter()
    pack = numbers.pack

    def slip(**change):
        return mock.patch.object(numbers, "pack", lambda given, *rest: pack(replace(given, **change), *rest))

    turned = STAFF.at(aim(NORTH.azimuth + math.radians(4), 0.0))
    with slip(zones=()):
        assert proof.wrong(o, p.draw(o, 3), 3) == proof.HEAD, "a head that was not packed"
    with slip(optics=turned):
        assert proof.wrong(o, p.draw(o, 3), 3) == proof.HEAD, "a mask for where the mirror was"
    one, other = replaced("last", numbers.shader("last").replace("vec4(colour * here.r", "vec4(colour").replace(
        "* here.g", ""))
    with one, other:
        assert proof.wrong(o, p.draw(o, 3), 3) == proof.HEAD, "a last step without the mask"
    assert proof.wrong(o, p.draw(o, 3), 3) == "", "and nothing is left over"


@needs_card
def test_a_step_that_did_not_run_is_noticed():
    o, p = order("one person"), painter()
    p.draw(o, 3)
    real = p._run

    def leave_out(what):
        return mock.patch.object(p, "_run", lambda name, *rest: None if name == what else real(name, *rest))

    with leave_out("mask"):  # the mask of the picture before
        assert proof.wrong(o, p.draw(o, 4), 4) == proof.STRIP
        assert not any(b for k, b in enumerate(p.read("last")) if k % 4 != 3), "all black"
    for what in ("last", "small"):
        p.draw(o, 5)
        with leave_out(what):
            assert proof.wrong(o, p.draw(o, 6), 6) == proof.OTHER, what


@needs_card
def test_half_the_detail_is_the_same_picture_a_little_softer():
    name = "a head in the picture"
    o, p, full = order(name), card.CardPainter(detail=2), drawn(name)
    assert proof.wrong(o, p.draw(o, 9), 9) == "" and p.read("mask") == full["mask"]
    soft, rng, odd = p.read("last"), random.Random(7), 0
    for _ in range(1500):
        x, y = rng.randrange(10, 1270), rng.randrange(2, 718)
        got = at(soft, x, y)
        if not full["mask"][4 * (y // 8 * COLS + x // 8) + 1]:
            assert got == bytes(3), "dark in the same places"
            continue
        near = [at(full["scene"], x + a, y + b) for a in range(-2, 3) for b in range(-2, 3)]
        odd += not all(min(c) - 2 <= g <= max(c) + 2 for g, c in zip(got, zip(*near)))
    assert odd <= 3, "no colour that is not within two pixels"


@needs_card
def test_the_older_dialect_compiles_on_a_real_driver():
    p = card.CardPainter(kind="old")
    assert p.draw(order("two, split"), 9) == drawn("two, split")["small"]


NO_ES = es.missing()
needs_es = pytest.mark.skipif(NO_ES is not None, reason=str(NO_ES))


@needs_es
@pytest.mark.parametrize("detail", [1, 2])
def test_opengl_es_draws_the_same(detail):
    p = es.EsPainter(detail=detail)
    for name in ("one person", "two, split", "a head in the picture", "a door", "the open crown"):
        o = order(name)
        assert proof.wrong(o, p.draw(o, 9), 9) == "", name
        mask, hidden = p.read("mask"), dark(name)
        if name != "a door":
            assert sum((mask[4 * k + 1] == 0) != hidden[k] for k in range(COLS * ROWS)) <= 2
        if detail == 1 and name != "a door":
            scene = p.read("scene")
            states = [differs(o, at(scene, x, y), x, y) for y in range(3, 720, 41) for x in range(5, 1280, 41)]
            assert 2 not in states and states.count(1) < 0.01 * len(states), name


@needs_es
def test_opengl_es_says_what_it_does_not_like():
    unit = es.Unit()
    with pytest.raises(es.NoGraphics, match="refuses a shader"):
        unit.program(numbers.corners("es"), numbers.shader("scene", "es").replace("share = one.w", "share = 1"))
    unit.close()


@needs_es
def test_whoever_drew_before_goes_on():
    """On Linux both ways of drawing share one EGL. Asking whether there is OpenGL ES took the desktop's card away."""
    first, one, other = es.EsPainter(), order("one person"), order("two, split")
    small = first.draw(one, 9)
    first.draw(other, 9)
    assert es.missing() is None
    current = first.unit.egl.eglGetCurrentContext
    assert current() == first.unit.context.value, "given back"
    second = es.EsPainter()
    assert current() == second.unit.context.value
    assert first.draw(one, 9) == small, "not the picture from before"
    second.read("small")
    assert current() == second.unit.context.value
    second.unit.use()
    second.unit.close()
    assert first.unit.program(numbers.corners("es"), numbers.shader("mask", "es")) > 0
    first.unit.close()


@needs_card
@needs_es
def test_both_ways_of_drawing_live_together():
    desktop, o = painter(), order("one person")
    small = desktop.draw(o, 9)
    staff_ = es.EsPainter()
    assert staff_.draw(o, 9)
    assert desktop.draw(o, 9) == small and desktop.read("small") == small
    staff_.read("small")
    assert empty(8, 8, CARD).fetch().data == bytearray(3 * 64)


def test_without_opengl_es_it_says_what_to_install(monkeypatch, tmp_path):
    monkeypatch.setenv("TECHNOSTAFF_GLES", str(tmp_path))
    assert "sudo apt install" in es.missing()


@needs_card
def test_a_whole_staff_runs_on_drawn_pictures():
    s, r = staff([walking("passer-by", (-1.5, 2.3), (1.5, 2.3), 1.2)])
    screen = with_screen(s, painter())
    s.goal, s.board.key = (math.pi / 2, 0.0), "run"
    r.run_for(0.8)
    s.board.key = "arm"
    assert r.run_until(lambda: r.lit, 4.0), r.why_dark()
    r.run_for(1.5)
    assert screen.refused == 0 and r.status.fault == "NONE"
    assert s.closest > 0.05 and s.checked_rays > 1e4, "measured on the light that was really drawn"


@needs_card
def test_the_judge_would_see_a_head_that_the_drawing_missed():
    """With the second look switched off as well, or it would never come to that."""
    s, r = lit([standing("A", 0.4, 2.0)])
    with_screen(s, painter())
    r.run_for(0.2)
    pack, nearest = numbers.pack, []
    for missing in ({"zones": ()}, {"zones": (), "spots": ()}):
        s.closest = math.inf
        with mock.patch.object(numbers, "pack", lambda o, *rest, m=missing: pack(replace(o, **m), *rest)):
            with mock.patch.object(proof, "wrong", lambda *a: ""):
                r.run_for(0.3)
        nearest.append(s.closest)
    assert nearest[0] > 0.05, "the camera in the beam still sees the eyes"
    assert nearest[1] < 0.0


@needs_card
def test_two_peoples_pictures_meet_without_a_step():
    """In a row of the sky, where neighbouring pixels should hardly differ. With the first one's rule they do."""
    def step(name):
        scene, y = drawn(name)["scene"], 200
        row = [scene[4 * (1280 * y + x) + 2] for x in range(100, 900)]
        return max(abs(a - b) for a, b in zip(row, row[1:]))

    assert step("two, split") <= 3 < 8 < step("two, the first keeps it")
