"""Two cameras at once: how well they place people, and that they own up when they contradict each other."""

import math
import random
import statistics

import pytest
from test_webcam_eye_tracker import face, head

from mapping import stereo
from mapping import webcam_eye_tracker as wt
from mapping.lens import Lens, View
from mapping.raster import Raster
from sim.vec import add, dist, dot, matvec, rotation, scale, sub

# A RealSense D455: 87 degrees across, 848 x 480, its two cameras 95 mm apart. It looks along -y.
LENS = Lens.from_field(848, 480, math.radians(87.0))
STEP = 0.095
FIVE = ("right eye", "left eye", "nose tip", "mouth right", "mouth left")  # what OpenCV's finder gives
BLANK = Raster(848, 480)


def cameras(step=STEP, turned=0.0):
    first = View.toward(LENS, (0.0, 0.0, 0.0), (0.0, -3.0, 0.0))
    turn = rotation((0.0, 0.0, turned))
    return first, View(LENS, first.place((step, 0.0, 0.0)), tuple(matvec(turn, a) for a in first.axes))


def seen_by(view, base, pose):
    """The same head in another camera's axes."""
    def move(d):
        return tuple(dot(base.room(d), a) for a in view.axes)

    columns = [move(tuple(row[k] for row in pose.turn)) for k in range(3)]
    at = sub(base.place(pose.at), view.origin)
    return wt.HeadPose(tuple(tuple(c[i] for c in columns) for i in range(3)), tuple(dot(at, a) for a in view.axes),
                       pose.size, 0.0)


class Rig:
    """Two made-up cameras. ``people(t)`` are heads in the first one's axes; ``blind`` cameras see nobody."""

    exposed = True

    def __init__(self, people, step=STEP, noise=0.0, seed=1, believed=None, blind=lambda t: (), swapped=False, **more):
        self.people, self.noise, self.blind, self.swapped = people, noise, blind, swapped
        self.real, self.rng, self.t = cameras(step), random.Random(seed), 0.0
        self.tracker = stereo.StereoTracker(self, (self.finder(0), self.finder(1)), believed or self.real, **more)

    def finder(self, side):
        def find(picture):
            k = 1 - side if self.swapped else side
            if side in self.blind(self.t):
                return []
            return [face(LENS, seen_by(self.real[k], self.real[0], p), self.noise, self.rng, names=FIVE)
                    for p in self.people(self.t)]
        return find

    def newest(self):
        return (self.t, BLANK), (self.t, BLANK)

    def close(self):
        self.closed = True

    def run(self, seconds, rate=50.0):
        out = []
        for _ in range(round(seconds * rate)):
            self.t += 1.0 / rate
            out.append(self.tracker.poll(self.t))
        return out

    def true(self, pose):
        """Where that head's eyes are in the room: right, left."""
        return [self.real[0].place(pose.place(wt.HEAD[e])) for e in ("right eye", "left eye")]


def middle(eyes):
    return scale(add(*eyes), 0.5)


LARGE = 68.0 / 63.0  # somebody whose pupils are 68 mm apart


# --- one person ------------------------------------------------------------------------------------------

@pytest.mark.parametrize("away", [0.8, 2.0, 4.0])
def test_clean_marks_give_the_place_whatever_the_size_of_the_head(away):
    pose = head((0.3, -0.1, away), 0.3, 0.1, LARGE)
    rig = Rig(lambda t: [pose])
    (got,) = rig.run(1.0)[-1]
    right, left = rig.true(pose)
    assert dist(got.right, right) < 0.004 * away and dist(got.left, left) < 0.004 * away
    assert got.time == pytest.approx(1.0) and got.person == 0
    assert (got.deep is None) == (away < 3.0)  # further off it says that it knows less


def test_one_camera_would_be_eight_per_cent_out():
    """The reason for the second one."""
    pose = head((0.0, 0.0, 3.0), 0.0, 0.0, LARGE)
    alone = wt.solve_head(LENS, face(LENS, pose, names=FIVE))
    assert alone.at[2] == pytest.approx(3.0 / LARGE, rel=0.01)  # 22 cm too near


@pytest.mark.parametrize("away", [1.0, 2.0, 3.0, 4.0])
def test_with_an_ordinary_finder_the_distance_is_as_good_as_the_traits_say(away):
    pose = head((0.2, -0.1, away), 0.2, 0.1, LARGE)
    rig = Rig(lambda t: [pose], noise=0.5)
    far = math.hypot(*middle(rig.true(pose)))
    errors = [math.hypot(*sub(s.middle, rig.real[0].origin)) / far - 1.0 for (s,) in rig.run(4.0)[50:]]
    assert abs(statistics.mean(errors)) < 0.01
    assert statistics.pstdev(errors) < 1.3 * wt.STEREO.deep
    if away <= 3.0:
        assert statistics.pstdev(errors) < wt.STEREO.deep


def test_further_off_it_says_itself_that_it_knows_less():
    near, far = (Rig(lambda t, z=z: [head((0.0, 0.0, z))], noise=0.5).run(1.0)[-1][0].deep for z in (2.0, 7.0))
    assert near is None and far > 2.0 * wt.STEREO.deep


def test_cameras_half_a_metre_apart_are_five_times_as_sure():
    def spread(step):
        rig = Rig(lambda t: [head((0.0, 0.0, 3.0))], step, 0.5)
        return statistics.pstdev(s.middle[1] for (s,) in rig.run(3.0)[50:])
    assert spread(0.5) < 0.25 * spread(STEP)


def test_the_gaze_is_the_mean_of_what_both_see():
    pose = head((0.0, 0.0, 2.0), 0.3)
    (got,) = Rig(lambda t: [pose]).run(0.1)[-1]
    alone = wt.gaze_of(LENS, face(LENS, pose, names=FIVE), pose)
    assert got.gaze.noise == pytest.approx(alone.noise / math.sqrt(2.0)) and got.gaze.bias == alone.bias
    assert dist(got.gaze.direction, cameras()[0].room(alone.direction)) < 0.03


# --- when one of them sees nothing ------------------------------------------------------------------------

def test_either_camera_alone_holds_somebody_both_have_met():
    """A hand before one lens. The size of the head is known by then, so the place stays good."""
    pose = head((0.1, 0.0, 2.5), 0.1, 0.0, LARGE)
    for blind in (0, 1):
        rig = Rig(lambda t: [pose], blind=lambda t, k=blind: (k,) if t > 1.0 else ())
        rig.run(1.0)
        (got,) = rig.run(1.0)[-1]
        assert got.person == 0 and dist(got.middle, middle(rig.true(pose))) < 0.02 * 2.5


def test_a_stranger_seen_by_one_camera_is_reported_with_the_doubt_that_belongs_to_it():
    pose = head((0.0, 0.0, 2.5), 0.0, 0.0, LARGE)
    rig = Rig(lambda t: [pose], blind=lambda t: (1,))
    looks = rig.run(1.0)
    assert [len(x) for x in looks[:4]] == [0, 0, 1, 1]  # and not at first glance: it may be half a face
    (got,) = looks[-1]
    assert got.deep == pytest.approx(math.hypot(stereo.HEADS, 0.057), rel=0.1)  # heads differ, and so do looks
    assert 0.05 < 1.0 - dist(got.middle, (0.0, 0.0, 0.0)) / dist(middle(rig.true(pose)), (0.0, 0.0, 0.0)) < 0.10


def test_more_doubt_about_the_distance_widens_the_dark_patch():
    """The projector sees the viewer from the side, so an error of distance is an error sideways."""
    def patch(deep):
        audience = wt.Audience(wt.STEREO)
        for k in range(60):
            audience.see([wt.Sighting(k / 60, (-0.03, -2.5, 0.0), (0.03, -2.5, 0.0), (0.0, 0.0, 0.0), deep=deep)])
        return audience.dark(1.0, 0.04, (2.0, -1.0, 0.0))[0][1]
    assert patch(None) == patch(0.001) < patch(0.06) - 0.2


# --- several people ------------------------------------------------------------------------------------------

def test_two_people_at_the_same_height_are_not_mixed_up():
    """Side by side their marks lie on the same lines, so only the size of a mixed-up head gives it away."""
    a, b = head((-0.4, 0.0, 2.5)), head((0.4, 0.0, 2.5))
    rig = Rig(lambda t: [a, b] if round(50 * t) % 2 else [b, a], noise=0.3)
    seen = rig.run(2.0)
    assert all(len(s) == 2 for s in seen[1:])
    for number in {s.person for s in seen[-1]}:
        places = [s.middle for look in seen[5:] for s in look if s.person == number]
        true = min((middle(rig.true(p)) for p in (a, b)), key=lambda x: dist(x, places[0]))
        assert all(dist(x, true) < 0.25 for x in places)


def test_a_child_and_an_adult_keep_heads_of_their_own():
    adult, child = head((-0.5, 0.0, 2.0), size=66 / 63), head((0.5, 0.2, 2.0), size=54 / 63)
    rig = Rig(lambda t: [adult, child], step=0.3, noise=0.3)
    rig.run(3.0)
    learnt = sorted(63.0 * k.best(1.0)[0] for k in rig.tracker.known.values())
    assert learnt == [pytest.approx(54.0, abs=1.0), pytest.approx(66.0, abs=1.0)]


def test_somebody_only_one_camera_can_see_does_not_disturb_the_others():
    both, edge = head((0.0, 0.0, 2.0)), head((-1.4, 0.0, 2.0))
    rig = Rig(lambda t: [both], noise=0.2)
    usual = rig.tracker.finders[0]
    rig.tracker.finders = (lambda p: usual(p) + [face(LENS, edge, names=FIVE)], rig.tracker.finders[1])
    got = rig.run(1.0)[-1]
    assert len(got) == 2 and dist(got[0].middle, middle(rig.true(both))) < 0.1
    assert dist(got[1].middle, middle(rig.true(edge))) < 0.1


# --- when they contradict each other ------------------------------------------------------------------------------

def test_exchanged_pictures_are_noticed():
    rig = Rig(lambda t: [head((0.0, 0.0, 2.0))], noise=0.3, swapped=True)
    with pytest.raises(RuntimeError, match="exchanged"):
        rig.run(1.0)


def test_a_camera_that_has_been_knocked_is_noticed():
    """Two degrees up: the lines of sight no longer meet. No place is given out in the meantime as if they did."""
    first, second = cameras()
    turn = rotation((math.radians(2.0), 0.0, 0.0))
    moved = View(LENS, second.origin, tuple(matvec(turn, a) for a in second.axes))
    rig = Rig(lambda t: [head((0.0, 0.0, 2.0))], noise=0.3, believed=(first, moved))
    got = rig.run(1.0)
    assert all(s.deep and s.deep > stereo.HEADS for look in got for s in look)
    with pytest.raises(RuntimeError, match=r"miss each other by \d\.\d degrees"):
        rig.run(1.0)


def test_two_different_people_are_no_quarrel():
    """Each camera sees one person at its own edge. That can go on for ever."""
    left, right = head((-1.5, 0.0, 2.0)), head((1.5, 0.1, 2.0))
    rig = Rig(lambda t: [])
    rig.tracker.finders = lambda p: [face(LENS, left, names=FIVE)], lambda p: [face(LENS, right, names=FIVE)]
    assert len(rig.run(3.0)[-1]) == 2


def test_a_small_error_of_direction_spoils_the_distance_and_nothing_else():
    """A twentieth of a degree between the cameras: 3 % at 3 m. A tape at one place shows it (``stand``)."""
    pose = head((0.0, 0.0, 3.0))
    rig = Rig(lambda t: [pose], believed=cameras(turned=math.radians(0.05)))
    (got,) = rig.run(1.0)[-1]
    true = middle(rig.true(pose))
    assert 0.02 < abs(dist(got.middle, (0.0, 0.0, 0.0)) / dist(true, (0.0, 0.0, 0.0)) - 1.0) < 0.05
    assert abs(got.middle[0] - true[0]) < 0.01 and abs(got.middle[2] - true[2]) < 0.01


# --- lines of sight -----------------------------------------------------------------------------------------

def test_lines_that_do_not_meet_in_front_of_both_cameras_are_no_face():
    a, b = cameras()
    near, far = (face(LENS, head((x, 0.0, 2.0)), names=FIVE) for x in (0.0, 0.3))
    assert stereo.crossing(a, b, near, far) is None  # they would meet behind the cameras
    assert stereo.crossing(a, a, near, near) is None  # one camera twice says nothing
    assert stereo.crossing(a, b, near, wt.Face({"chin of a cat": (1.0, 1.0)})) is None


def test_the_crossing_says_how_far_and_how_surely():
    pose = head((0.0, 0.0, 2.0))
    a, b = cameras()
    c = stereo.crossing(a, b, face(LENS, pose, names=FIVE), face(LENS, seen_by(b, a, pose), names=FIVE))
    marks = [math.hypot(*pose.place(wt.HEAD[n])) for n in FIVE]
    assert c.first == pytest.approx(statistics.mean(marks), rel=1e-6)
    assert c.miss < 1e-9 and c.slant == pytest.approx(STEP / 2.0, rel=0.05)


# --- two cameras of one's own ----------------------------------------------------------------------------------

class Side:
    def __init__(self, *shots):
        self.shots, self.closed = list(shots), False

    def newest(self):
        return self.shots.pop(0) if self.shots else None

    def close(self):
        self.closed = True


def test_two_webcams_make_a_pair_only_at_the_same_moment():
    a, b = Side((1.0, BLANK), (1.03, BLANK), (3.0, BLANK)), Side((1.01, BLANK), (0.98, BLANK), (1.5, BLANK))
    both = stereo.Together(a, b)
    assert both.newest() == ((1.0, BLANK), (1.01, BLANK))
    assert both.newest() is None  # 50 ms apart
    with pytest.raises(RuntimeError, match="second camera of the pair has stopped"):
        both.newest()
    assert both.newest() is None and not both.exposed
    both.close()
    assert a.closed and b.closed


def test_pictures_taken_a_little_apart_say_less_about_somebody_who_may_be_walking():
    pose = head((0.0, 0.0, 2.5))
    rig = Rig(lambda t: [pose], step=0.5)
    alike = rig.tracker._pairs((rig.tracker._heads(0, BLANK), rig.tracker._heads(1, BLANK)), 0.0)[0]
    apart = rig.tracker._pairs((rig.tracker._heads(0, BLANK), rig.tracker._heads(1, BLANK)), 0.015)[0]
    assert apart.noise > 4.0 * alike.noise and apart.size == pytest.approx(alike.size)


def test_the_moment_is_the_cameras_own_or_the_arrival_less_the_delay():
    rig = Rig(lambda t: [head((0.0, 0.0, 2.0))], traits=wt.WEBCAM_PAIR)
    assert rig.run(0.02)[-1][0].time == pytest.approx(0.02)
    rig = Rig(lambda t: [head((0.0, 0.0, 2.0))], traits=wt.WEBCAM_PAIR)
    rig.exposed = False
    assert rig.run(0.02)[-1][0].time == pytest.approx(0.02 - wt.WEBCAM_PAIR.delay)


def test_the_same_pictures_are_looked_at_once():
    rig = Rig(lambda t: [head((0.0, 0.0, 2.0))])
    assert len(rig.run(0.02)[-1]) == 1 and rig.tracker.poll(5.0) == []
    rig.tracker.close()
    assert rig.closed


def test_each_camera_needs_a_finder_of_its_own():
    one = Rig(lambda t: []).finder(0)
    with pytest.raises(ValueError, match="finder of its own"):
        stereo.StereoTracker(None, (one, one), cameras())


def test_smaller_pictures_from_the_camera_change_nothing():
    """Half the size, as a slower camera might send them. The file's lens stays as it is."""
    pose = head((0.1, 0.0, 2.0))
    rig = Rig(lambda t: [pose])
    half = LENS.scaled(424, 240)
    rig.newest = lambda: ((rig.t, Raster(424, 240)), (rig.t, Raster(424, 240)))
    rig.tracker.finders = tuple(
        (lambda p, v=v: [face(half, seen_by(v, rig.real[0], pose), names=FIVE)]) for v in rig.real)
    (got,) = rig.run(0.2)[-1]
    assert dist(got.middle, middle(rig.true(pose))) < 0.01


def test_the_first_camera_alone_for_setting_up():
    class Slow:
        exposed, k = True, 0

        def newest(self):
            self.k += 1
            return ((self.k // 3, BLANK), (self.k // 3, BLANK)) if self.k > 2 else None

        def close(self):
            self.closed = True

    pair = Slow()
    first = stereo.First(pair, lambda s: None)
    assert [first.read()[0] for _ in range(3)] == [1, 2, 3] and first.exposed
    assert first.newest() and not first.hold_exposure(0.01)
    first.close()
    assert pair.closed
    pair.newest = lambda: None
    with pytest.raises(RuntimeError, match="no picture"):
        first.read()
