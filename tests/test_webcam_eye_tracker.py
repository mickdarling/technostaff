"""The webcam tracker on made-up faces: how well it places the eyes, and that swapping it changes nothing else."""

import inspect
import math
import random
import time
from pathlib import Path

import pytest

from mapping import webcam_eye_tracker as wt
from mapping.adapters.osc import Sender, bundle, decode, encode
from mapping.lens import Lens, View
from mapping.raster import Raster
from sim.antimap import EYE_RADIUS, HALF_PUPIL_GAP
from sim.vec import add, angle_between, cross, dist, matmul, matvec, rotation, scale, sub, unit

# A Logitech C920x: 78 degrees corner to corner, 1280 x 720 at 30 pictures per second.
LENS = Lens.from_diagonal(1280, 720, math.radians(78.0))
# On the coffee table under the picture, looking at the sofa. The wall is the plane y = 0; people have y < 0.
CAMERA = View.toward(LENS, (1.0, -0.2, 0.5), (1.0, -2.5, 1.2))


def head(at, yaw=0.0, pitch=0.0, size=1.0):
    """A head in the camera's axes: turned to the person's left by ``yaw``, up by ``pitch``."""
    turn = matmul(wt.FACING, matmul(rotation((0.0, yaw, 0.0)), rotation((-pitch, 0.0, 0.0))))
    return wt.HeadPose(turn, at, size, 0.0)


def face(lens, pose, noise=0.0, rng=None, look=None, names=tuple(wt.HEAD)):
    """What a perfect face finder would see, give or take ``noise`` pixels. ``look`` is a spot in camera axes."""
    rng = rng or random.Random(0)

    def seen(x):
        u, v = lens.to_pixel(x[0] / x[2], x[1] / x[2])
        return u + rng.gauss(0.0, noise), v + rng.gauss(0.0, noise)

    irises = None
    if look is not None:
        irises = []
        for eye in ("right eye", "left eye"):
            x, y, z = wt.HEAD[eye]
            ball = pose.place((x, y, z - wt.BALL / pose.size - 0.0036))
            irises.append(seen(add(ball, scale(unit(sub(look, ball)), wt.BALL * pose.size))))
    return wt.Face({n: seen(pose.place(wt.HEAD[n])) for n in names}, tuple(irises) if irises else None)


# --- one picture ------------------------------------------------------------------------------------

@pytest.mark.parametrize("away", [0.6, 1.5, 3.0])
@pytest.mark.parametrize("yaw,pitch", [(0.0, 0.0), (30.0, -10.0), (-45.0, 15.0)])
def test_a_clean_face_gives_the_head_back(away, yaw, pitch):
    pose = head((0.2, -0.1, away), math.radians(yaw), math.radians(pitch))
    got = wt.solve_head(LENS, face(LENS, pose))
    assert dist(got.at, pose.at) < 1e-3 * away
    for eye in ("right eye", "left eye"):
        assert dist(got.place(wt.HEAD[eye]), pose.place(wt.HEAD[eye])) < 1e-3 * away


def test_the_five_marks_of_a_small_face_finder_are_enough():
    """OpenCV's own face finder gives both eyes, the nose and the mouth's two corners."""
    pose = head((0.2, -0.1, 2.5), math.radians(20.0))
    names = ("right eye", "left eye", "nose tip", "mouth right", "mouth left")
    got = wt.solve_head(LENS, face(LENS, pose, names=names))
    assert dist(got.at, pose.at) < 0.01


def test_one_picture_places_the_eyes_as_well_as_the_traits_say():
    """With marks good to 0.7 pixels, from 1.0 to 2.5 metres. ``WEBCAM`` must not promise more than this."""
    rng = random.Random(3)
    aside, deep = [], []
    for _ in range(150):
        far = rng.uniform(1.0, 2.5)
        pose = head((rng.uniform(-0.4, 0.4) * far, rng.uniform(-0.2, 0.2) * far, far), rng.uniform(-0.5, 0.5), 0.1)
        got = wt.solve_head(LENS, face(LENS, pose, 0.7, rng))
        true = scale(add(pose.place(wt.HEAD["right eye"]), pose.place(wt.HEAD["left eye"])), 0.5)
        seen = scale(add(got.place(wt.HEAD["right eye"]), got.place(wt.HEAD["left eye"])), 0.5)
        aside.append(angle_between(true, seen))
        deep.append(math.hypot(*seen) / math.hypot(*true) - 1.0)
    side = math.sqrt(sum(a * a for a in aside) / len(aside) / 2.0)
    depth = math.sqrt(sum(d * d for d in deep) / len(deep))
    assert 0.5 * wt.WEBCAM.sideways < side < 1.3 * wt.WEBCAM.sideways
    assert depth < 2.0 * wt.WEBCAM.deep


def test_a_wrong_pupil_distance_makes_the_distance_wrong_by_the_same_share():
    pose = head((0.0, 0.0, 2.0), size=68.0 / 63.0)
    seen = face(LENS, pose)
    assert wt.solve_head(LENS, seen).at[2] == pytest.approx(2.0 * 63.0 / 68.0, rel=0.01)
    assert wt.solve_head(LENS, seen, pupils=0.068).at[2] == pytest.approx(2.0, rel=1e-3)


def test_nonsense_is_refused():
    pose = head((0.0, 0.0, 1.5))
    assert wt.solve_head(LENS, wt.Face({"nose tip": (600.0, 300.0)})) is None
    away = head((0.0, 0.0, 1.5), math.radians(170.0))  # the back of a head
    got = wt.solve_head(LENS, face(LENS, away))
    assert got is None or got.error > 3.0
    assert wt.solve_head(LENS, face(LENS, pose)).error < 0.01


# --- where the eyes point ------------------------------

def test_near_the_camera_the_irises_show_the_gaze():
    pose = head((0.0, 0.0, 0.6), math.radians(10.0))
    target = (0.35, -0.25, 0.0)
    seen = face(LENS, pose, look=target)
    got = wt.gaze_of(LENS, seen, wt.solve_head(LENS, seen))
    true = sub(target, scale(add(pose.place(wt.HEAD["right eye"]), pose.place(wt.HEAD["left eye"])), 0.5))
    assert angle_between(got.direction, true) < math.radians(1.0)
    assert got.noise < math.radians(2.0) and got.wander == 0.0


def test_across_a_room_only_the_head_shows_and_the_doubt_says_so():
    pose = head((0.0, 0.0, 3.0), math.radians(20.0))
    seen = face(LENS, pose, look=(0.35, -0.25, 0.0))
    got = wt.gaze_of(LENS, seen, wt.solve_head(LENS, seen))
    assert (got.noise, got.bias, got.wander) == wt.HEAD_ONLY
    assert angle_between(got.direction, matvec(pose.turn, (0.0, 0.0, 1.0))) < math.radians(0.5)


def test_a_smile_does_not_push_the_face_away():
    """The corners of the mouth go up and out by a centimetre. The distance must come from the eyes."""
    pose = head((0.1, 0.0, 2.0))
    names = ("right eye", "left eye", "nose tip", "mouth right", "mouth left")
    seen = face(LENS, pose, names=names)
    marks = dict(seen.marks)
    for name, side in (("mouth right", -1.0), ("mouth left", 1.0)):
        x, y, z = wt.HEAD[name]
        a, b, c = pose.place((x + 0.008 * side, y + 0.012, z))
        marks[name] = LENS.to_pixel(a / c, b / c)
    got = wt.solve_head(LENS, wt.Face(marks))
    assert got.at[2] == pytest.approx(2.0, rel=0.02)


# --- the tracker ------------------------------

class Photos:
    """A camera that shows made-up faces."""

    def __init__(self):
        self.shot, self.closed = None, False

    def newest(self):
        return self.shot

    def close(self):
        self.closed = True


def pair(middle):
    return add(middle, (0.0315, 0.0, 0.0)), sub(middle, (0.0315, 0.0, 0.0))  # looking at the wall, right is +x


def in_camera(view, x):
    rel = sub(x, view.origin)
    return tuple(sum(rel[i] * axis[i] for i in range(3)) for axis in view.axes)


def facing(view, middle):
    """The pose of a head that stands in the room and looks straight at the wall."""
    columns = [in_camera(view, add(view.origin, d)) for d in ((-1.0, 0.0, 0.0), (0.0, 0.0, 1.0), (0.0, 1.0, 0.0))]
    turn = tuple(tuple(c[i] for c in columns) for i in range(3))
    eyes = scale(add(wt.HEAD["right eye"], wt.HEAD["left eye"]), 0.5)
    return wt.HeadPose(turn, sub(in_camera(view, middle), matvec(turn, eyes)), 1.0, 0.0)


def test_the_eyes_come_out_in_the_room_the_right_way_round():
    source, faces = Photos(), []
    tracker = wt.WebcamTracker(source, lambda picture: faces, CAMERA)
    middle = (1.2, -2.4, 1.15)
    faces.append(face(LENS, facing(CAMERA, middle)))
    source.shot = (5.0, Raster(1280, 720))
    (s,) = tracker.poll(5.0)
    right, left = pair(middle)
    assert dist(s.right, right) < 2e-3 and dist(s.left, left) < 2e-3
    assert s.time == pytest.approx(5.0 - wt.WEBCAM.delay)  # when the light came in, not when the answer did
    assert angle_between(s.gaze.direction, (0.0, 1.0, 0.0)) < math.radians(1.0)
    assert tracker.poll(5.01) == []  # the same picture is not used twice
    tracker.close()
    assert source.closed


def test_a_smaller_camera_picture_gives_the_same_place():
    source, small = Photos(), LENS.scaled(640, 360)
    middle = (1.2, -2.4, 1.15)
    tracker = wt.WebcamTracker(source, lambda picture: [face(small, facing(CAMERA, middle))], CAMERA)
    source.shot = (1.0, Raster(640, 360))
    assert dist(tracker.poll(1.0)[0].middle, middle) < 2e-3


def test_two_people_keep_their_numbers_whichever_is_found_first():
    source, order = Photos(), []
    tracker = wt.WebcamTracker(source, lambda picture: [face(LENS, facing(CAMERA, m)) for m in order], CAMERA)
    names = []
    for k in range(6):
        a, b = (0.4 + 0.01 * k, -2.4, 1.2), (1.6 - 0.01 * k, -2.0, 1.1)
        order[:] = [a, b] if k % 2 else [b, a]
        source.shot = (k / 30, Raster(1280, 720))
        names.append({s.person: s.middle[0] < 1.0 for s in tracker.poll(k / 30)})
    assert all(n == names[0] for n in names) and len(names[0]) == 2


def test_standing_on_two_marks_tells_which_way_the_camera_faces():
    """The camera was thought to look 7 degrees elsewhere, and this person's pupils are 66 mm apart, not 63."""
    spots = []
    for true in ((0.6, -2.0, 1.60), (1.7, -2.4, 1.60), (1.1, -3.0, 1.60)):
        spots.append((scale(in_camera(CAMERA, true), 63.0 / 66.0), true))
    r, d, f = CAMERA.axes
    turn = rotation((0.05, -0.04, 0.10))
    guess = View(LENS, CAMERA.origin, tuple(matvec(turn, a) for a in (r, d, f)))
    view, size, left = wt.camera_from_spots(guess, spots)
    assert size == pytest.approx(66.0 / 63.0, rel=1e-3) and left < 2e-3
    assert max(angle_between(a, b) for a, b in zip(view.axes, CAMERA.axes)) < 1e-3
    with pytest.raises(ValueError):
        wt.camera_from_spots(guess, spots[:1])


# --- the one-word swap ------------------------------

def still(t):
    return (*pair((1.0, -2.5, 1.2)), (1.0, 0.0, 1.0))


class Nothing:
    exposed = True

    def newest(self):
        return None

    def close(self):
        pass


def test_every_name_opens_the_same_kind_of_thing():
    parts = {"source": Photos(), "finder": lambda p: [], "view": CAMERA, "path": still, "port": 0,
             "finders": (lambda p: [], lambda p: []), "views": (CAMERA, CAMERA)}
    for name, traits in wt.TRACKERS.items():
        blind = {"source": Nothing()} if name in wt.PAIRS else {}
        tracker = wt.open_tracker(name, **{**parts, **blind})
        assert tracker.traits == traits and tracker.poll(0.0) == []
        for method in ("poll", "close"):
            assert list(inspect.signature(getattr(tracker, method)).parameters) == list(
                inspect.signature(getattr(wt.EyeTrackerBackend, method)).parameters)[1:]
        tracker.close()
    with pytest.raises(ValueError, match="webcam, webcam 60"):
        wt.open_tracker("telepathy")


def test_a_tracker_in_the_background_hands_everything_over_once():
    now = [0.0]
    inner = wt.SyntheticTracker(still, wt.INFRARED)
    tracker = wt.InBackground(inner, clock=lambda: now[0], pause=0.0005)
    got, tries = [], 0
    now[0] = 1.0
    while len(got) < 88 and tries < 2000:
        got += tracker.poll(now[0])
        time.sleep(0.001)
        tries += 1
    tracker.close()
    assert len(got) == 89 and [s.time for s in got] == sorted(s.time for s in got)


def test_a_tracker_that_breaks_down_says_so_instead_of_showing_an_empty_room():
    class Broken(wt.SyntheticTracker):
        def poll(self, now):
            raise OSError("cable pulled")

    tracker = wt.InBackground(Broken(still))
    with pytest.raises(RuntimeError, match="cable pulled"):
        for _ in range(2000):
            tracker.poll(0.0)
            time.sleep(0.001)
    tracker.close()


def test_only_fast_trackers_may_guard_eyes_from_strong_light():
    assert not wt.WEBCAM.guards and not wt.WEBCAM_60.guards
    assert not wt.SHUTTER.guards and not wt.OUTSIDE.guards
    assert not wt.WEBCAM_PAIR.guards and not wt.STEREO.guards  # that one is quick enough, but needs light in the room
    assert wt.INFRARED.guards and wt.INFRARED.late <= 0.020


def test_a_measured_delay_replaces_the_assumed_one():
    parts = {"source": Photos(), "finder": lambda p: [], "view": CAMERA, "delay": 0.083}
    assert wt.open_tracker("webcam", **parts).traits.late == pytest.approx(0.098)
    assert wt.TRACKERS["webcam"].delay == 0.060


def walking(speed):
    """Up and down in front of the wall, turning smoothly at each end."""
    def path(t):
        return (*pair((1.0 + 0.6 * math.sin(speed / 0.6 * t), -2.5, 1.2)), (1.0, 0.0, 1.0))
    return path


def run(traits, path, seconds=8.0, ahead=0.035, hold=1 / 30, lens=(1.0, -1.0, 0.3), seed=1):
    """(largest distance of an eye outside its dark ball, mean radius, usual error of the place) after a second."""
    tracker, audience = wt.SyntheticTracker(path, traits, seed=seed), wt.Audience(traits)
    outside, radii, errors = [], [], []
    for k in range(round(60 * seconds)):
        now = k / 60
        audience.see(tracker.poll(now))
        if now < 1.0:
            continue
        balls = audience.dark(now, ahead, lens, hold)
        for t in (now + ahead, now + ahead + 0.5 * hold, now + ahead + hold):
            right, left, _ = path(t)
            for eye in (right, left):
                # The light runs along lines from the lens, so what counts is the distance beside them.
                rel = sub(eye, lens)
                reach = max((r - dist(m, lens) * math.sin(angle_between(sub(m, lens), rel)) for m, r in balls),
                            default=-1.0)
                outside.append(EYE_RADIUS - reach)
        radii += [r for _, r in balls]
        shown = ahead + 0.5 * hold
        v = audience.at(now, shown)[0]
        errors.append(dist(v.middle, scale(add(*path(now + shown)[:2]), 0.5)))
    errors.sort()
    return max(outside), sum(radii) / len(radii), errors[int(0.95 * len(errors))]


@pytest.mark.parametrize("traits", [wt.WEBCAM, wt.WEBCAM_60, wt.WEBCAM_PAIR, wt.INFRARED, wt.STEREO],
                         ids=lambda t: t.name)
@pytest.mark.parametrize("speed", [0.0, 0.6, 1.2])
def test_both_eyes_stay_wholly_dark(traits, speed):
    outside, _, _ = run(traits, walking(speed))
    assert outside < 0.0


def test_a_slower_tracker_gives_a_wider_patch_by_itself():
    slow, medium, fast = (run(t, still, 3.0)[1] for t in (wt.WEBCAM, wt.WEBCAM_60, wt.STEREO))
    assert slow > 1.05 * medium and medium > 1.10 * fast


def test_the_guess_ahead_pays_for_the_delay(monkeypatch):
    foreseen = run(wt.WEBCAM, walking(1.0))[2]
    guess = wt._Track.at
    monkeypatch.setattr(wt._Track, "at", lambda track, t: guess(track, track.last.time))
    late = run(wt.WEBCAM, walking(1.0))[2]
    assert foreseen < 0.10 and late > 0.13  # metres, 95 % of the time
    monkeypatch.undo()
    page = (Path(__file__).resolve().parent.parent / "docs" / "OPEN_SOURCE_STACK.md").read_text()
    faster, best = (run(t, walking(1.0))[2] for t in (wt.WEBCAM_60, wt.STEREO))
    assert f"within {1e2 * foreseen:.0f} cm by a 30 Hz webcam" in page
    assert f"within {1e2 * faster:.0f} cm by a 60 Hz one" in page
    assert f"would be {1e2 * late:.0f} cm" in page and f"would do it within {1e2 * best:.0f} cm" in page


def test_a_fast_tracker_close_to_the_projectors_line_gives_two_small_patches():
    quick = wt.Traits("a very good one", 240.0, 0.004, 1e-4, 0.001, True)
    audience = wt.Audience(quick, slack=0.0)
    tracker = wt.SyntheticTracker(still, quick)
    for k in range(60):
        audience.see(tracker.poll(k / 60))
    balls = audience.dark(59 / 60, 0.004, (1.0, -0.2, 0.6))
    assert len(balls) == 2 and all(EYE_RADIUS < r < 0.8 * HALF_PUPIL_GAP for _, r in balls)


def test_someone_who_vanishes_gets_a_growing_patch_and_is_then_forgotten():
    audience = wt.Audience(wt.WEBCAM)
    tracker = wt.SyntheticTracker(still, wt.WEBCAM)
    for k in range(60):
        audience.see(tracker.poll(k / 60))
    sizes = [audience.dark(1.0 + late, 0.05, (1.0, -1.0, 0.3))[0][1] for late in (0.1, 0.3, 0.5)]
    assert sizes == sorted(sizes) and sizes[-1] > 1.0  # after half a second nearly the whole room
    assert audience.dark(2.0, 0.05, (1.0, -1.0, 0.3)) == [] and audience.at(2.0) == []


def test_the_picture_belongs_to_whoever_has_been_there_longest():
    audience = wt.Audience(wt.WEBCAM)

    def sighting(t, person, x):
        right, left = pair((x, -2.5, 1.2))
        return wt.Sighting(t, right, left, (1.0, -0.2, 0.5), None, person)

    for k in range(30):
        audience.see([sighting(k / 30, 0, 0.5)] + ([sighting(k / 30, 1, 1.5)] if k > 10 else []))
    assert [v.person for v in audience.at(1.0)] == [0, 1]
    for k in range(30, 60):
        audience.see([sighting(k / 30, 1, 1.5)])
    assert [v.person for v in audience.at(2.0)] == [1]


# --- trackers outside ------------------------------

def test_osc_messages_come_back_as_they_were_sent():
    one, two = encode("/a", 1, 2.5, "drei"), encode("/b/c")
    assert len(one) % 4 == len(two) % 4 == 0
    assert decode(one) == [("/a", (1, 2.5, "drei"))]
    assert decode(bundle([one, two])) == [("/a", (1, 2.5, "drei")), ("/b/c", ())]
    # The example from the OSC 1.0 specification.
    assert encode("/oscillator/4/frequency", 440.0) == b"/oscillator/4/frequency\0,f\0\0\x43\xdc\0\0"


@pytest.mark.parametrize("raw", [b"", b"abc", b"/a\0\0,f\0\0\0\0", b"/a\0\0,q\0\0",
                                 b"#bundle\0" + bytes(8) + b"\0\0\0\x99/a",
                                 b"#bundle\0" + bytes(8) + b"\0\0", b"\xff\xfe\0\0"])
def test_broken_packets_raise_one_kind_of_error(raw):
    with pytest.raises(ValueError):
        decode(raw)


def test_a_tracker_from_outside():
    tracker = wt.OscTracker(port=0, seen_from=(1.0, -0.2, 0.5))
    sender = Sender(port=tracker.receiver.port)
    try:
        right, left = pair((1.0, -2.5, 1.2))
        sender.send(encode("/technostaff/eyes", 7, 0.010, *right, *left, 0.0, 2.0, 0.0))
        sender.send(encode("/technostaff/eyes", 7, 0.010, *right, *left))
        for bad in (encode("/technostaff/eyes", 7, 0.010), encode("/other", 1.0),
                    encode("/technostaff/eyes", 7, 5.0, *right, *left),  # five seconds old
                    encode("/technostaff/eyes", 7, 0.01, *right, *right),  # both eyes in one place
                    encode("/technostaff/eyes", 7, 0.01, float("nan"), *right[1:], *left), b"rubbish"):
            sender.send(bad)
        got = []
        for _ in range(200):
            got += tracker.poll(10.0)
            if len(got) == 2 and tracker.receiver.dropped == 6:
                break
        assert [s.person for s in got] == [7, 7] and tracker.receiver.dropped == 6
        assert got[0].time == pytest.approx(9.99) and dist(got[0].right, right) < 1e-6
        assert got[0].gaze.direction == (0.0, 1.0, 0.0) and got[1].gaze is None
    finally:
        sender.close()
        tracker.close()


def test_the_made_up_viewer_repeats_exactly_and_errs_as_promised():
    a, b = (wt.SyntheticTracker(still, wt.WEBCAM, seed=5).poll(20.0) for _ in range(2))
    assert a == b and len(a) == 598  # the last two are still on their way
    line = sub((1.0, -2.5, 1.2), (0.0, -0.1, 0.6))
    deep = [math.hypot(*sub(s.middle, s.seen_from)) / math.hypot(*line) - 1.0 for s in a]
    assert math.sqrt(sum(d * d for d in deep) / len(deep)) == pytest.approx(wt.WEBCAM.deep, rel=0.1)
    side = unit(cross(line, (0.0, 0.0, 1.0)))
    aside = [sum(p * q for p, q in zip(sub(s.middle, s.seen_from), side)) / math.hypot(*line) for s in a]
    assert math.sqrt(sum(d * d for d in aside) / len(aside)) == pytest.approx(wt.WEBCAM.sideways, rel=0.1)
