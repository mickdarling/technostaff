"""The finished frames: is the wall a window, are eyes dark, and does it stay calm when someone comes or goes?"""

import math
import struct

import pytest

from mapping import projector_output as po
from mapping import webcam_eye_tracker as wt
from mapping.adapters import osc
from mapping.foveated_renderer import Look, Steering
from mapping.lens import Beam, Lens, View
from mapping.raster import BACKENDS, Mask, Raster, Texture, blend, fade, light
from mapping.scene import Panel, VirtualScene, living_room
from sim.parallax import SIDE, Wall, drawn_at
from sim.vec import add, angle_between, dist, sub, unit

W, H = 240, 135
WALL = Wall((0.0, 0.0, 0.0), (1.0, 0.0, 0.0), (0.0, 0.0, 1.0), 2.2, 1.24)  # viewers have y < 0
HOME = (1.1, -2.6, 0.95)


def projector(width=W, height=H) -> Beam:
    """An Optoma HD146X on a low table behind the viewer's feet: throw 1.47, picture rising from the lens."""
    f = 1.47 * width
    lens = Lens(width, height, f, f, 0.5 * width, 1.1 * height)
    return Beam.from_view(View.toward(lens, (0.9, -3.1, 0.1), (1.1, 0.0, 0.1)))


BEAM, SMALL = projector(), projector(96, 54)


def dot_at(place, size=0.12, colour=(255, 255, 255)):
    """A scene with nothing but one small bright square, centred at a place behind the wall."""
    corner = sub(place, (0.5 * size, 0.0, 0.5 * size))
    return VirtualScene([Panel("dot", Wall(corner, (1.0, 0.0, 0.0), (0.0, 0.0, 1.0), size, size),
                               Texture(Raster(4, 4, fill=colour)))], background=(0, 0, 0))


def centre_of_light(picture):
    total = x = y = 0.0
    for k in range(picture.width * picture.height):
        s = light(picture.data[3 * k])
        total, x, y = total + s, x + s * (k % picture.width + 0.5), y + s * (k // picture.width + 0.5)
    return (x / total, y / total) if total else None


def still(place=HOME):
    right, left = add(place, (0.0315, 0.0, 0.0)), sub(place, (0.0315, 0.0, 0.0))
    return lambda t: (right, left, (1.1, 0.7, 0.7))


# --- the wall is a window ------------------------------------------------------------------------------

@pytest.mark.parametrize("backend", BACKENDS)
@pytest.mark.parametrize("eye", [HOME, (0.4, -2.0, 1.0), (1.9, -3.0, 0.7)])
def test_a_thing_behind_the_wall_is_lit_where_the_line_of_sight_crosses_it(eye, backend):
    place = (1.2, 1.0, 0.6)
    picture = po.OffAxisRenderer(BEAM, [WALL], dot_at(place), backend).picture(eye)
    spot = WALL.meet(BEAM.origin, BEAM.ray(*centre_of_light(picture)))
    assert dist(spot, drawn_at(WALL, eye, place)) < 0.005  # half a pixel of this coarse picture
    assert angle_between(sub(spot, eye), sub(place, eye)) < math.radians(0.15)


def test_near_and_far_things_slide_past_each_other():
    """A step of 40 cm to the right. What is far behind the wall goes along, what is close stays."""
    def shift(depth):
        renderer = po.OffAxisRenderer(BEAM, [WALL], dot_at((1.1, depth, 0.6)))
        a, b = (WALL.meet(BEAM.origin, BEAM.ray(*centre_of_light(renderer.picture(add(HOME, (x, 0.0, 0.0))))))
                for x in (0.0, 0.4))
        return b[0] - a[0]

    near, far = shift(0.1), shift(2.0)
    assert near == pytest.approx(0.4 * 0.1 / 2.7, abs=0.004)
    assert far == pytest.approx(0.4 * 2.0 / 4.6, abs=0.004)


def test_one_scene_runs_unbroken_round_a_corner():
    """Two walls, one projector. A thing behind both is drawn on whichever the line of sight crosses."""
    front = Wall((-1.0, 3.0, 0.0), (1.0, 0.0, 0.0), (0.0, 0.0, 1.0), 3.25, 2.5)
    f = 0.8 * W
    beam = Beam.from_view(View.toward(Lens(W, H, f, f, 0.5 * W, 0.5 * H), (0.8, 0.6, 1.0), (2.0, 3.0, 1.2)))
    eye = (0.0, 0.5, 1.4)
    for place in ((2.4, 4.0, 1.4), (3.2, 2.9, 1.2)):
        renderer = po.OffAxisRenderer(beam, [front, SIDE], dot_at(place, 0.12))
        spots = [w.meet(eye, sub(place, eye)) for w in (front, SIDE)]
        spots = [s for w, s in zip((front, SIDE), spots) if s and all(
            0.0 <= c <= m for c, m in zip(w.coordinates(s), (w.width, w.height)))]
        x, y = beam.pixel(min(spots, key=lambda s: dist(s, eye)))
        assert max(renderer.picture(eye).pixel(int(x), int(y))) > 200


def test_a_smaller_picture_goes_to_the_same_places():
    half = projector(W * 2, H * 2).scaled(W, H)
    for p in ((0.0, 0.0), (100.0, 60.0)):
        assert angle_between(half.ray(*p), BEAM.ray(*p)) < 1e-9


def test_the_living_room_scene_shows_everything_it_has():
    scene = living_room(WALL)
    assert [d.name for d in scene.details()][:1] == ["page"]
    assert {d.name for d in scene.details()} == {"page", "post", "pillar", "box"}
    picture = po.OffAxisRenderer(BEAM, [WALL], scene).picture(HOME)
    for d in scene.details():
        x, y = BEAM.pixel(drawn_at(WALL, HOME, d.at))
        assert 0 <= x < W and 0 <= y < H, d.name
        assert max(picture.pixel(int(x), int(y))) > 60


# --- only what is looked at is sharp -------------------------------------------------------------------------

@pytest.mark.parametrize("backend", BACKENDS)
def test_the_sharp_patch_lies_where_the_gaze_goes(backend):
    beam = projector(480, 270)
    renderer = po.OffAxisRenderer(beam, [WALL], living_room(WALL), backend)
    full = renderer.picture(HOME)
    page = next(d for d in renderer.scene.details() if d.name == "page")
    toward = unit(sub(page.at, HOME))
    mixed = renderer.picture(HOME, toward, math.radians(4.0), math.radians(3.0))

    def off(spread):
        miss = count = 0
        for y in range(4, 270, 3):
            for x in range(4, 480, 3):
                spot = WALL.meet(beam.origin, beam.ray(x + 0.5, y + 0.5))
                if spread(angle_between(sub(spot, HOME), toward)):
                    miss += max(abs(a - b) for a, b in zip(full.pixel(x, y), mixed.pixel(x, y)))
                    count += 1
        return miss / count

    inside, outside = off(lambda a: a < math.radians(3.9)), off(lambda a: a > math.radians(7.5))
    assert inside < 0.6 and outside > 4.0


def test_blending_and_fading_by_hand():
    a, b = Raster(2, 1, fill=(100, 0, 200)), Raster(2, 1, fill=(200, 100, 0))
    for backend in BACKENDS:
        got = a.copy()
        mask = Mask(2, 1)
        mask.data[0], mask.data[1] = 0.25, 1.0
        blend(got, b, mask, backend)
        assert all(abs(p - q) <= 1 for p, q in zip(got.data, (125, 25, 150, 200, 100, 0)))
    fade(a, 0.5)
    assert light(a.data[0]) == pytest.approx(0.5 * light(100), abs=0.005)
    fade(a, 0.0)
    assert not any(a.data)
    with pytest.raises(ValueError):
        blend(a, Raster(1, 1), Mask(2, 1))


# --- the show ----------------------------------------------------------------------------------------------------

def show(path=None, traits=wt.WEBCAM, scene=None, **options):
    white = VirtualScene([Panel("white", Wall((-9.0, 1.0, -9.0), (1.0, 0.0, 0.0), (0.0, 0.0, 1.0), 20.0, 20.0),
                                Texture(Raster(4, 4, fill=(255, 255, 255))))])
    tracker = wt.SyntheticTracker(path or still(), traits, seen_from=(1.1, -0.4, 0.3))
    return po.Show(po.OffAxisRenderer(SMALL, [WALL], scene or white), tracker, HOME, hold=1 / 30, **options)


def test_light_comes_up_gently_when_someone_is_found():
    s = show()
    levels = [s.frame(k / 30).level for k in range(40)]
    assert levels[0] == 0.0 and max(levels[:4]) <= 0.21  # nobody yet: at most the waiting level
    assert levels == sorted(levels) and levels[-1] == 1.0
    assert max(b - a for a, b in zip(levels, levels[1:])) < 0.07


TINY = po.OffAxisRenderer(projector(32, 18), [WALL], VirtualScene([]))  # when only the behaviour counts


class Gone(wt.SyntheticTracker):
    """The viewer is seen until ``until`` and then no more."""

    until = 1.0

    def poll(self, now):
        return [s for s in super().poll(now) if s.time < self.until]


def test_when_the_viewer_is_lost_the_picture_dims_and_never_brightens():
    s = show()
    s.renderer = TINY
    s.tracker = Gone(still(), wt.WEBCAM, seen_from=(1.1, -0.4, 0.3))
    levels = [s.frame(k / 30).level for k in range(90)]
    assert levels[29] == 1.0 and levels[-1] == pytest.approx(0.2)
    later = levels[30:]
    assert later == sorted(later, reverse=True)


def test_a_strong_projector_goes_black_when_nobody_is_seen():
    s = show(traits=wt.INFRARED, waiting=0.0)
    s.tracker = Gone(still(), wt.INFRARED, seen_from=(1.1, -0.4, 0.3))
    frames = [s.frame(k / 30) for k in range(90)]
    assert any(f.picture.data.count(255) for f in frames)
    assert frames[-1].level == 0.0 and not any(frames[-1].picture.data)
    empty = show(traits=wt.INFRARED, waiting=0.0, path=lambda t: still()(t))
    empty.tracker = Gone(still(), wt.INFRARED)
    empty.tracker.until = -1.0
    assert not any(any(empty.frame(k / 30).picture.data) for k in range(5))


@pytest.mark.parametrize("traits", [wt.WEBCAM, wt.INFRARED], ids=lambda t: t.name)
def test_someone_in_front_of_the_projector_keeps_both_eyes_dark(traits):
    """The viewer walks through the beam. Every pixel that would reach an eye is off, in every frame."""
    def path(t):
        x = 1.0 + 0.5 * math.sin(1.4 * t)
        return (x + 0.0315, -1.5, 0.55), (x - 0.0315, -1.5, 0.55), (1.1, 0.7, 0.7)

    s, hidden, worst = show(path, traits), 0, 0.0
    for k in range(120):
        now = k / 30
        f = s.frame(now)
        if now < 0.5:
            continue
        for t in (now + s.lead, now + s.lead + s.hold):
            for eye in path(t)[:2]:
                p = SMALL.pixel(eye)
                assert 0 <= p[0] < 96 and 0 <= p[1] < 54
                assert f.picture.pixel(int(p[0]), int(p[1])) == (0, 0, 0)
                hidden += 1
        worst = max(worst, f.dark)
        assert max(f.picture.data) == 255  # and the rest of the picture is still there
    assert hidden == 420
    # What it costs to stand in the beam, half way to the wall: with a webcam nearly the whole picture.
    assert 0.75 < worst < 0.90 if traits is wt.WEBCAM else 0.30 < worst < 0.45


def test_a_new_viewer_does_not_make_the_picture_jump():
    class Two(wt.SyntheticTracker):
        def poll(self, now):
            first = [s for s in super().poll(now) if s.time < 1.0]
            return first + [s for s in self.other.poll(now) if s.time > 0.4]

    s = show(traits=wt.INFRARED)
    s.renderer = TINY
    s.tracker = Two(still((0.7, -2.6, 0.95)), wt.INFRARED, seen_from=(1.1, -0.4, 0.3), seed=1)
    s.tracker.other = wt.SyntheticTracker(still((1.5, -2.6, 0.95)), wt.INFRARED, (1.1, -0.4, 0.3), 2, person=1)
    eyes = [s.frame(k / 60).eye for k in range(150)]
    assert dist(eyes[60], (0.7, -2.6, 0.95)) < 0.08 and dist(eyes[-1], (1.5, -2.6, 0.95)) < 0.08
    assert max(dist(e, (0.7, -2.6, 0.95)) for e in eyes[60:95]) < 0.08  # lost, but not running away
    assert max(dist(a, b) for a, b in zip(eyes[30:], eyes[31:])) < 0.16  # 80 cm in many small steps


def test_drawing_for_everybody_stands_between_them():
    s = show(for_all=True)

    class Pair(wt.SyntheticTracker):
        def poll(self, now):
            return [wt.Sighting(q.time, add(q.right, (dx, 0.0, 0.0)), add(q.left, (dx, 0.0, 0.0)), q.seen_from, None, n)
                    for q in super().poll(now) for n, dx in enumerate((-0.4, 0.4))]

    s.tracker = Pair(still(), wt.INFRARED, seen_from=(1.1, -0.4, 0.3))
    for k in range(60):
        f = s.frame(k / 30)
    assert abs(f.eye[0] - 1.1) < 0.05 and len(f.viewers) == 2


def test_with_steering_the_patch_rests_on_what_is_looked_at():
    s = show(scene=living_room(WALL), steering=Steering("hybrid"))
    for k in range(45):
        f = s.frame(k / 30)
    assert f.aim is not None and f.aim.why == "page"
    assert math.radians(5.0) < f.core < math.radians(25.0)


def test_asking_the_viewer_to_look_at_a_cross_removes_a_steady_error():
    cross = (1.1, 0.0, 0.7)
    true = unit(sub(cross, HOME))
    wrong = unit(add(true, (0.14, 0.0, -0.21)))  # eight degrees aside and twelve down
    steering = Steering("gaze")
    steering.trim([Look(k / 30, HOME, wrong, 0.02, 0.14) for k in range(30)], cross)
    for k in range(10):
        steering.see(Look(2.0 + k / 30, HOME, wrong, 0.02, 0.14))
    aim = steering.aim(2.31, [], HOME)
    assert angle_between(sub(aim.at, HOME), true) < math.radians(0.7)
    assert aim.doubt < 0.06
    with pytest.raises(ValueError):
        steering.trim([], cross)


# --- sinks and the loop ------------------------------

def test_frames_become_real_png_files(tmp_path):
    sink = po.PngFolder(tmp_path / "frames", every=2)
    s = show(scene=living_room(WALL))
    for k in range(5):
        sink.show(s.frame(k / 30).picture)
    sink.close()
    files = sorted((tmp_path / "frames").iterdir())
    assert [f.name for f in files] == ["frame_00000.png", "frame_00002.png", "frame_00004.png"]
    raw = files[-1].read_bytes()
    assert raw[:8] == b"\x89PNG\r\n\x1a\n" and struct.unpack(">II", raw[16:24]) == (96, 54)


def test_another_program_gets_all_it_needs_by_osc():
    s = show()
    for k in range(30):
        f = s.frame(k / 30)
    feed = po.OscFeed(s.renderer, port=9)
    got = dict(osc.decode(osc.bundle(feed.messages(f))))
    feed.close()
    assert got["/technostaff/eye"] == pytest.approx(f.eye)
    assert len(got["/technostaff/view/0"]) == 16 and len(got["/technostaff/warp/0"]) == 9
    h = got["/technostaff/warp/0"]
    w = h[6] * 1.0 + h[7] * 0.5 + h[8]
    assert ((h[0] + h[1] * 0.5 + h[2]) / w, (h[3] + h[4] * 0.5 + h[5]) / w) == pytest.approx(
        SMALL.pixel(WALL.point(1.0, 0.5)), rel=1e-4)
    assert got["/technostaff/dark"] == (len(f.balls),) and got["/technostaff/dark/0"][3] == pytest.approx(f.balls[0][1])


def test_the_loop_measures_itself_and_updates_its_lead():
    now, latest = [10.0], po.Latest()

    def clock():
        now[0] += 0.004  # every look at the clock takes 4 ms here, so a frame seems to take 4 ms to draw
        return now[0]

    def wait(seconds):
        now[0] += seconds

    s = show()
    stats = po.run(s, [latest], seconds=2.0, rate=30.0, projector_lag=0.030, clock=clock, wait=wait)
    assert latest.count == stats.frames and 45 <= stats.frames <= 62
    assert 25.0 < stats.rate < 31.0
    assert s.lead == pytest.approx(0.034, abs=1e-6) and s.hold == pytest.approx(1 / 30)
    stopped = po.run(show(), [latest], each=lambda t, f: True, clock=clock, wait=wait)
    assert stopped.frames == 1
