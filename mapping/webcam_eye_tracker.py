"""Where a viewer's eyes are, in metres in the room, from an ordinary webcam. Or from something better.

Every tracker is an ``EyeTrackerBackend``: it says how good it is (``traits``) and hands over ``Sighting``s.
Changing from a webcam to a 120 Hz infrared camera is one word in the set-up file:

    "tracker": "webcam"   ->   "tracker": "infrared"

The picture and the mask need no change, because both read the delay and the errors from the traits. A
slower tracker gives a longer prediction and a wider dark patch by itself.

How a webcam gets three dimensions: a face finder marks the corners of the eyes, the nose and the mouth. A
head of known shape is then turned and moved until its marks land on those pixels. What it cannot know is
how big the head is, so the distance is as good as the pupil distance given: 63 mm fits most adults to 6 %.

A webcam serves a demo with an ordinary projector, or a laser of Class 1 or 2. It is too slow and too easily
lost to protect anybody's eyes from more light than that.
"""

from __future__ import annotations

import math
import random
import threading
import time
from collections.abc import Callable, Mapping, Sequence
from dataclasses import dataclass, field, replace
from typing import Any, Protocol

from sim.antimap import EYE_RADIUS, HALF_PUPIL_GAP, predicted_radius
from sim.parallax import ViewerFilter, Watcher
from sim.solve import levenberg_marquardt
from sim.vec import Mat, Vec, add, angle_between, cross, dist, dot, matvec, norm, rotation, scale, sub, unit

from .adapters.osc import Receiver
from .foveated_renderer import Look
from .homography import Point
from .lens import Lens, View
from .raster import Raster

# --- how good a tracker is ----------------------------------------------------------------------------------


@dataclass(frozen=True)
class Traits:
    """What the rest of the program needs to know about a tracker."""

    name: str
    rate: float  # sightings per second
    delay: float  # s from the middle of the exposure until the picture has reached the program
    sideways: float  # rad, one sigma of direction, each sighting
    deep: float  # one sigma of distance, as a share of it, each sighting
    guards: bool  # may its mask be relied on for more light than Class 2 or Risk Group 2? Only with the interlock
    finding: float = 0.0  # s more until the eyes are found in it

    @property
    def late(self) -> float:
        """How old a sighting is when it can first be used."""
        return self.delay + self.finding

    def watcher(self) -> Watcher:
        return Watcher(self.name, self.sideways, self.deep, self.rate, True)


# A webcam's delay is taken as 60 ms at 30 pictures per second and 35 ms at 60. People who measured whole chains,
# with a screen in them, found 75 to 112 ms. So these are starting values only: ``living_room_demo lag`` measures
# the real delay, and until then the demo adds a margin. The errors come from OpenCV's face finder on a portrait
# at known places (docs/OPEN_SOURCE_STACK.md, section 4). An infrared camera sends 120 pictures a second, but
# finding the face takes a good laptop 10 ms, for one picture or for a pair of them. So ``rate`` counts on 90.
WEBCAM = Traits("webcam, 30 Hz", 30.0, 0.060, 5e-4, 0.020, False, 0.015)
WEBCAM_60 = Traits("webcam, 60 Hz", 60.0, 0.035, 8e-4, 0.025, False, 0.015)
SHUTTER = Traits("global-shutter camera, 100 Hz", 100.0, 0.030, 8e-4, 0.025, False, 0.015)
INFRARED = Traits("infrared camera, 120 Hz", 90.0, 0.010, 5e-4, 0.020, True, 0.010)
STEREO = Traits("stereo camera, 90 Hz", 90.0, 0.015, 4e-4, 0.020, False, 0.010)  # it needs light in the room
WEBCAM_PAIR = Traits("two webcams, 30 Hz", 30.0, 0.060, 4e-4, 0.015, False, 0.015)
# Nobody here can vouch for a program outside, so its mask is never relied on for strong light.
OUTSIDE = Traits("tracker outside, by OSC", 120.0, 0.010, 4e-4, 0.005, False, 0.002)


# --- what it hands over -----------------------------------------------------------------------------------------

@dataclass(frozen=True)
class Gaze:
    """Which way someone looks, and three kinds of error, each one sigma each way in radians."""

    direction: Vec
    noise: float  # new with every picture
    bias: float  # stays the same all evening
    wander: float  # new with every look


@dataclass(frozen=True)
class Sighting:
    """One look at one person. Places are metres in the room."""

    time: float  # the middle of the exposure, not the moment the answer came
    right: Vec  # the person's own right eye
    left: Vec
    seen_from: Vec  # the camera. Distance from here is known less well than direction
    gaze: Gaze | None = None
    person: int = 0
    deep: float | None = None  # this distance's one sigma as a share of it, where it is worse than the traits say

    @property
    def middle(self) -> Vec:
        return scale(add(self.right, self.left), 0.5)


class EyeTrackerBackend(Protocol):
    """All that a tracker has to be."""

    traits: Traits

    def poll(self, now: float) -> list[Sighting]:
        """Whatever has been seen since the last call. Never waits."""

    def close(self) -> None: ...


def camera_from_spots(guess: View, spots: Sequence[tuple[Vec, Vec]], sigma: float = math.radians(20.0)
                      ) -> tuple[View, float, float]:
    """Which way the camera faces, from someone who stood on marks on the floor.

    ``spots`` are pairs: the middle between the eyes in the camera's axes, as the tracker saw it, and where it
    really was in the room. The camera's place is taken from ``guess``; a tape gives that well, and gives an
    angle badly. Returns the camera, the factor by which this person's distances have to be multiplied (it is
    their pupil distance against the one assumed), and the largest error left, in metres.
    """
    if len(spots) < 2:
        raise ValueError("two or more places to stand are needed")

    def turned(x: Sequence[float]) -> View:
        turn = rotation((x[0], x[1], x[2]))
        r, d, f = (matvec(turn, a) for a in guess.axes)
        return replace(guess, axes=(r, d, f))

    def miss(x: Sequence[float]) -> list[float]:
        view = turned(x)
        return [c for seen, true in spots
                for c in sub(unit(view.room(seen)), unit(sub(true, guess.origin)))]

    x, _ = levenberg_marquardt(miss, [0.0] * 3, [1e-6] * 3, prior_sigma=[sigma / 1e-3] * 3)
    view = turned(x)
    size = sum(dist(true, guess.origin) / norm(seen) for seen, true in spots) / len(spots)
    return view, size, max(dist(view.place(scale(seen, size)), true) for seen, true in spots)


# --- a head of known shape ----------------------------------------------------------------------------------------

# Metres; x to the person's left, y up, z out of the face. Taken from MediaPipe's canonical face model
# (Apache-2.0), scaled so that the pupils are 63 mm apart.
SPAN = 0.063
HEAD: dict[str, Vec] = {
    "right eye outer": (-0.0444, 0.0266, 0.0317), "right eye inner": (-0.0186, 0.0259, 0.0376),
    "left eye inner": (0.0186, 0.0259, 0.0376), "left eye outer": (0.0444, 0.0266, 0.0317),
    "right eye": (-0.0315, 0.0262, 0.0347), "left eye": (0.0315, 0.0262, 0.0347),
    "nose tip": (0.0, -0.0113, 0.0748), "mouth right": (-0.0246, -0.0434, 0.0428),
    "mouth left": (0.0246, -0.0434, 0.0428), "chin": (0.0, -0.0940, 0.0426),
}
# How far a real mark lies from where this head has it, one sigma in metres: people differ, and they smile.
STRAY = {"nose tip": 0.004, "mouth right": 0.010, "mouth left": 0.010, "chin": 0.012}
STRAY_EYE = 0.0012
BALL = 9.9e-3  # m from the middle an eye turns about to its iris: 13.5 mm less 3.6 mm
MOST = 0.45 * math.pi  # a face turned further away than this is not seen as a face


@dataclass(frozen=True)
class Face:
    """What a face finder saw: named spots in camera pixels, and the irises if it finds them."""

    marks: Mapping[str, Point]
    irises: tuple[Point, Point] | None = None  # the person's right, left


@dataclass(frozen=True)
class HeadPose:
    """In the camera's own axes: right, down, forward."""

    turn: Mat
    at: Vec
    size: float  # 1 for a pupil distance of 63 mm
    error: float  # how badly the marks fit; 1 is usual

    def place(self, x: Vec) -> Vec:
        return add(matvec(self.turn, scale(x, self.size)), self.at)


FACING: Mat = ((1.0, 0.0, 0.0), (0.0, -1.0, 0.0), (0.0, 0.0, -1.0))  # a face that looks straight at the camera


def solve_head(lens: Lens, face: Face, pupils: float = SPAN, guess: HeadPose | None = None,
               noise: float = 0.7) -> HeadPose | None:
    """Turn and move the head until its marks land where they are seen. None if nothing sensible fits.

    Every mark counts as much as it deserves: ``noise`` is how well a finder places it, in pixels, and
    ``STRAY`` how much it varies from head to head. The eyes decide the distance, not the smile.
    """
    known = [(HEAD[n], p, STRAY.get(n, STRAY_EYE)) for n, p in face.marks.items() if n in HEAD]
    if len(known) < 4:
        return None
    size = pupils / SPAN
    slopes = [lens.slopes(p) for _, p, _ in known]
    if guess is None:
        # Facing the camera, as far off as its outermost marks say.
        pairs = [(i, j) for i in range(len(known)) for j in range(i)]
        i, j = max(pairs, key=lambda q: math.dist(known[q[0]][0][:2], known[q[1]][0][:2]))
        away = size * math.dist(known[i][0][:2], known[j][0][:2]) / max(1e-9, math.dist(slopes[i], slopes[j]))
        n = len(known)
        mx, my = sum(s[0] for s in slopes) / n, sum(s[1] for s in slopes) / n
        middle = scale(_sum([x for x, _, _ in known]), size / n)
        guess = HeadPose(FACING, sub((mx * away, my * away, away), matvec(FACING, middle)), size, 0.0)
    start = guess
    f = 0.5 * (lens.fx + lens.fy)
    trust = [f / math.hypot(noise, f * stray * size / max(0.2, start.at[2])) for _, _, stray in known]

    def posed(x: Sequence[float]) -> HeadPose:
        turn = rotation((x[0], x[1], x[2]))
        columns = [matvec(turn, tuple(row[k] for row in start.turn)) for k in range(3)]  # type: ignore[arg-type]
        turned: Mat = tuple(tuple(c[i] for c in columns) for i in range(3))  # type: ignore[assignment]
        return HeadPose(turned, add(start.at, (x[3], x[4], x[5])), size, 0.0)

    def miss(x: Sequence[float]) -> list[float]:
        pose, out = posed(x), []
        for (spot, _, _), (sx, sy), weight in zip(known, slopes, trust):
            a, b, c = pose.place(spot)
            c = max(c, 0.05)
            out += [weight * (a / c - sx), weight * (b / c - sy)]
        return out

    x, cost = levenberg_marquardt(miss, [0.0] * 6, [1e-6] * 6, cauchy=3.0, iterations=25, tol=1e-7)
    got = posed(x)
    outward = matvec(got.turn, (0.0, 0.0, 1.0))
    if not 0.2 < got.at[2] < 12.0 or angle_between(scale(outward, -1.0), got.at) > MOST:
        return None
    return replace(got, error=math.sqrt(0.5 * cost / len(known)))


def _sum(points: Sequence[Vec]) -> Vec:
    x, y, z = (math.fsum(p[i] for p in points) for i in range(3))
    return x, y, z


# Steady errors before the viewer has been asked to look at a cross (``Steering.trim``). Faces differ: on one
# portrait the head seemed to nod by 17 degrees more than it did.
GAZE_BIAS = math.radians(6.0)
IRIS_LIMIT = math.radians(3.0)  # irises noisier than this say less than the turn of the head
HEAD_ONLY = (math.radians(1.5), math.radians(8.0), math.radians(8.0))  # noise, bias, wander of the head alone


def gaze_of(lens: Lens, face: Face, pose: HeadPose, iris_noise: float = 0.35) -> Gaze:
    """Where the eyes point, in the camera's axes: from the irises if they are big enough, else from the head.

    ``iris_noise`` is how well a finder places an iris, in pixels. From across a room one degree of gaze moves
    it by less than a tenth of that, and only the turn of the head is left to go by.
    """
    forward = matvec(pose.turn, (0.0, 0.0, 1.0))
    if face.irises:
        for_a_radian = lens.fx * BALL * pose.size / pose.at[2]  # pixels
        noise = iris_noise / for_a_radian / math.sqrt(2.0)
        if noise < IRIS_LIMIT:
            total = (0.0, 0.0, 0.0)
            for name, iris in zip(("right eye", "left eye"), face.irises):
                x, y, z = HEAD[name]
                ball = pose.place((x, y, z - BALL / pose.size - 0.0036))
                # One millimetre is six degrees. So the eyeball is set by its own two corners, not by the whole head.
                corners = [n for n in (f"{name} inner", f"{name} outer") if n in face.marks]
                for n in corners:
                    (ax, ay), (px, py, pz) = lens.slopes(face.marks[n]), pose.place(HEAD[n])
                    ball = add(ball, scale((ax * pz - px, ay * pz - py, 0.0), 1.0 / len(corners)))
                sx, sy = lens.slopes(iris)
                ray = unit((sx, sy, 1.0))
                near = dot(ball, ray)
                off2 = dot(ball, ball) - near * near
                reach = (BALL * pose.size) ** 2 - off2
                spot = scale(ray, near - math.sqrt(max(0.0, reach)))
                total = add(total, unit(sub(spot, ball)))
            return Gaze(unit(total), noise, GAZE_BIAS, 0.0)
    return Gaze(forward, *HEAD_ONLY)


# --- trackers --------------------------------------------------------------------------------------------------------

class PictureSource(Protocol):
    """A camera that never makes one wait: the newest picture and the moment it came in, or None."""

    def newest(self) -> tuple[float, Raster] | None: ...

    def close(self) -> None: ...


FaceFinder = Callable[[Raster], list[Face]]


class Names:
    """Gives everybody a number, which they keep for as long as they do not jump by half a metre."""

    def __init__(self) -> None:
        self.last: dict[int, tuple[float, Vec]] = {}
        self._next = 0

    def give(self, t: float, places: Sequence[Vec]) -> list[int]:
        """One number for every place, in the same order."""
        self.last = {k: v for k, v in self.last.items() if t - v[0] < 1.0}
        free, out = dict(self.last), [0] * len(places)
        for i in sorted(range(len(places)),
                        key=lambda i: min((dist(places[i], p) for _, p in self.last.values()), default=0.0)):
            near = min(free, key=lambda k: dist(places[i], free[k][1]), default=None)
            if near is None or dist(places[i], free[near][1]) > 0.5:
                near, self._next = self._next, self._next + 1
            free.pop(near, None)
            self.last[near] = (t, places[i])
            out[i] = near
        return out


class WebcamTracker:
    """One camera, ordinary or infrared: the same steps, other traits."""

    def __init__(self, source: PictureSource, finder: FaceFinder, view: View, traits: Traits = WEBCAM,
                 pupils: float = SPAN):
        self.source, self.finder, self.view, self.traits, self.pupils = source, finder, view, traits, pupils
        self.names = Names()
        self._taken = -math.inf

    def poll(self, now: float) -> list[Sighting]:
        got = self.source.newest()
        if got is None or got[0] <= self._taken:
            return []
        came, picture = got
        self._taken = came
        lens = self.view.lens.scaled(picture.width, picture.height)
        t, out = came - self.traits.delay, []
        for face in self.finder(picture):
            pose = solve_head(lens, face, self.pupils)
            if pose is None or pose.error > 5.0:
                continue
            gaze = gaze_of(lens, face, pose)
            right, left = (self.view.place(pose.place(HEAD[n])) for n in ("right eye", "left eye"))
            gaze = replace(gaze, direction=self.view.room(gaze.direction))
            out.append(Sighting(t, right, left, self.view.origin, gaze))
        return [replace(s, person=n) for s, n in zip(out, self.names.give(t, [s.middle for s in out]))]

    def close(self) -> None:
        self.source.close()


class InBackground:
    """Any tracker, run in a thread of its own, so that finding a face never holds up the picture."""

    def __init__(self, tracker: EyeTrackerBackend, clock: Callable[[], float] = time.monotonic, pause: float = 0.002):
        self.tracker, self.traits, self.clock, self.pause = tracker, tracker.traits, clock, pause
        self._found: list[Sighting] = []
        self._lock, self._stop = threading.Lock(), threading.Event()
        self._error: Exception | None = None
        self._thread = threading.Thread(target=self._run, daemon=True)
        self._thread.start()

    def _run(self) -> None:
        while not self._stop.is_set():
            try:
                got = self.tracker.poll(self.clock())
            except Exception as e:  # handed on to whoever polls: a dead tracker must not look like an empty room
                self._error = e
                return
            with self._lock:
                self._found += got
            self._stop.wait(self.pause)

    def poll(self, now: float) -> list[Sighting]:
        if self._error is not None:
            raise RuntimeError(f"the eye tracker has stopped: {self._error}") from self._error
        with self._lock:
            got, self._found = self._found, []
        return got

    def close(self) -> None:
        self._stop.set()
        self._thread.join(timeout=5.0)
        self.tracker.close()


class OscTracker:
    """Any tracker that can send ``/technostaff/eyes person age rx ry rz lx ly lz [gx gy gz]``.

    ``age`` is the time in seconds since the exposure. Places are metres in the room; ``g`` is the way the
    person looks. A headset puck, an infrared tracking bar or a phone needs a small bridge that sends this.
    """

    def __init__(self, port: int = 9001, traits: Traits = OUTSIDE, seen_from: Vec = (0.0, 0.0, 0.0),
                 host: str = "127.0.0.1"):
        self.receiver, self.traits, self.seen_from = Receiver(port, host), traits, seen_from

    def poll(self, now: float) -> list[Sighting]:
        out = []
        for address, v in self.receiver.poll():
            numbers = [float(x) for x in v if not isinstance(x, str)]
            if (address != "/technostaff/eyes" or len(numbers) not in (8, 11) or len(numbers) != len(v)
                    or not all(map(math.isfinite, numbers)) or not 0.0 <= numbers[1] < 1.0):
                self.receiver.dropped += 1
                continue
            right: Vec = (numbers[2], numbers[3], numbers[4])
            left: Vec = (numbers[5], numbers[6], numbers[7])
            if not 0.04 < dist(right, left) < 0.09:  # those are not two eyes
                self.receiver.dropped += 1
                continue
            gaze = None
            if len(numbers) == 11 and norm((numbers[8], numbers[9], numbers[10])) > 1e-6:
                gaze = Gaze(unit((numbers[8], numbers[9], numbers[10])), math.radians(0.3), math.radians(1.0), 0.0)
            out.append(Sighting(now - numbers[1], right, left, self.seen_from, gaze, int(numbers[0])))
        return out

    def close(self) -> None:
        self.receiver.close()


class SyntheticTracker:
    """A made-up viewer, seen as badly and as late as ``traits`` say. The same seed gives the same errors."""

    def __init__(self, path: Callable[[float], tuple[Vec, Vec, Vec]], traits: Traits = WEBCAM,
                 seen_from: Vec = (0.0, -0.1, 0.6), seed: int = 0, gaze: tuple[float, float, float] | None = None,
                 person: int = 0):
        self.path, self.traits, self.seen_from, self.person = path, traits, seen_from, person
        self.rng = random.Random(seed)
        self.errors = gaze or (math.radians(1.5), math.radians(4.0), 0.0)
        s = self.errors[1] / math.sqrt(0.5 * math.pi)
        self.bias = (self.rng.gauss(0.0, s), self.rng.gauss(0.0, s))
        self.shots = 0

    def poll(self, now: float) -> list[Sighting]:
        """``path`` gives the right eye, the left eye and a spot looked at."""
        out = []
        while self.shots / self.traits.rate + self.traits.late <= now:
            t = self.shots / self.traits.rate
            self.shots += 1
            right, left, target = self.path(t)
            middle = scale(add(right, left), 0.5)
            line = sub(middle, self.seen_from)
            far, way = norm(line), unit(line)
            side = unit(cross(way, (0.0, 0.0, 1.0)))
            lift = cross(side, way)
            g = self.rng.gauss
            sigmas = (self.traits.deep, self.traits.sideways, self.traits.sideways)
            deep, aside, above = (far * g(0.0, s) for s in sigmas)
            shift = add(scale(way, deep), add(scale(side, aside), scale(lift, above)))
            true = unit(sub(target, middle))
            across = unit(cross(true, (0.0, 0.0, 1.0)))
            up = cross(across, true)
            a, b = (self.bias[k] + g(0.0, self.errors[0]) for k in range(2))
            seen = unit(add(true, add(scale(across, a), scale(up, b))))
            out.append(Sighting(t, add(right, shift), add(left, shift), self.seen_from, Gaze(seen, *self.errors),
                                self.person))
        return out

    def close(self) -> None:
        pass


TRACKERS: dict[str, Traits] = {"webcam": WEBCAM, "webcam 60": WEBCAM_60, "global shutter": SHUTTER,
                               "infrared": INFRARED, "webcam pair": WEBCAM_PAIR, "stereo camera": STEREO,
                               "osc": OUTSIDE, "synthetic": WEBCAM}
PAIRS = ("webcam pair", "stereo camera")
TELLS_WHEN = ("stereo camera",)  # it sends the moment of its exposure along with the picture


def open_tracker(name: str, **parts: Any) -> EyeTrackerBackend:
    """The tracker of that name. ``parts`` are what it is made of; whatever it does not need is ignored.

    webcam, webcam 60, global shutter, infrared:  ``source``, ``finder``, ``view``, ``pupils``
    webcam pair, stereo camera:                   ``source``, ``finders``, ``views``, ``pupils``
    osc:                                          ``port``, ``seen_from``
    synthetic:                                    ``path``, ``traits``, ``seen_from``, ``seed``

    ``delay`` may be given for a camera whose delay has been measured.
    """
    if name not in TRACKERS:
        raise ValueError(f"no tracker is called {name!r}. There are: {', '.join(TRACKERS)}")

    def pick(*names: str) -> dict[str, Any]:
        return {k: parts[k] for k in names if k in parts}

    if name == "synthetic":
        return SyntheticTracker(**pick("path", "traits", "seen_from", "seed", "gaze"))
    traits = TRACKERS[name]
    if parts.get("delay") is not None:
        traits = replace(traits, delay=parts["delay"])
    if name == "osc":
        return OscTracker(traits=traits, **pick("port", "seen_from", "host"))
    if name in PAIRS:
        from .stereo import StereoTracker

        return StereoTracker(traits=traits, **pick("source", "finders", "views", "pupils"))
    return WebcamTracker(traits=traits, **pick("source", "finder", "view", "pupils"))


# --- between the sightings ---------------------------------------------------------------------------------

HEAD_RADIUS = 0.17  # m
FORESIGHT = 0.25  # s


@dataclass(frozen=True)
class Viewer:
    """Someone at one moment, as far as is known."""

    person: int
    right: Vec
    left: Vec
    age: float  # s since they were last seen
    look: Look | None

    @property
    def middle(self) -> Vec:
        return scale(add(self.right, self.left), 0.5)


@dataclass
class _Track:
    filter: ViewerFilter
    half: Vec  # from between the eyes to the left one
    last: Sighting
    count: int = 1

    def at(self, t: float) -> Vec:
        """A guess ahead is good for a quarter of a second. After that it would only run away."""
        return add(self.last.seen_from, self.filter.at(min(t, self.last.time + FORESIGHT)))


@dataclass
class Audience:
    """Everyone in sight. Sightings go in; people at any moment come out, a little ahead of time if asked."""

    traits: Traits
    lost: float = 0.6  # s without a sighting until someone is forgotten; longer than a blink or a turned head
    slack: float = 0.02  # m: camera, projector and wall were measured by hand, so their places are a little off
    tracks: dict[int, _Track] = field(default_factory=dict)
    first: int | None = None  # the picture is drawn for this person

    def see(self, sightings: Sequence[Sighting]) -> None:
        for s in sightings:
            rel = sub(s.middle, s.seen_from)
            track = self.tracks.get(s.person)
            if track is None or s.time - track.last.time > self.lost:
                track = _Track(ViewerFilter(self.traits.watcher(), norm(rel)), scale(sub(s.left, s.right), 0.5), s, 0)
                self.tracks[s.person] = track
            elif s.time <= track.last.time:
                continue
            track.filter.update(s.time, rel)
            half = scale(sub(s.left, s.right), 0.5)
            track.half = add(scale(track.half, 0.75), scale(half, 0.25))
            track.last, track.count = s, track.count + 1

    def at(self, now: float, ahead: float = 0.0) -> list[Viewer]:
        """Everyone seen lately, where they will be ``ahead`` seconds from ``now``. The picture's owner is first."""
        self.tracks = {k: t for k, t in self.tracks.items() if now - t.last.time <= self.lost + self.traits.late}
        out = []
        for person, t in self.tracks.items():
            middle, s = t.at(now + ahead), t.last
            g = s.gaze
            look = Look(s.time, s.middle, g.direction, g.noise, g.bias, g.wander) if g else None
            out.append(Viewer(person, sub(middle, t.half), add(middle, t.half), now - s.time, look))
        if self.first not in self.tracks:  # whoever has been seen most
            self.first = max(self.tracks, key=lambda k: self.tracks[k].count, default=None)
        return sorted(out, key=lambda v: (v.person != self.first, v.person))

    def dark(self, now: float, ahead: float, lens: Vec, hold: float = 0.0) -> list[tuple[Vec, float]]:
        """``(middle, radius)`` of every ball that must stay dark, as seen from the projector's ``lens``.

        The picture made now comes up ``ahead`` seconds later and stays for ``hold``. One dark ball covers all
        the places an eye may be in during that time. Its radius also grows with the age of the sighting, so a
        slow webcam gives a wide patch and a fast tracker a small one. Two small patches are used only if they
        stay apart; otherwise it is one patch over the whole head.
        """
        out: list[tuple[Vec, float]] = []
        for v in self.at(now, ahead + 0.5 * hold):
            t = self.tracks[v.person]
            path = 0.5 * dist(t.at(now + ahead), t.at(now + ahead + hold))
            line, beam = sub(v.middle, t.last.seen_from), sub(v.middle, lens)
            far = norm(line)
            # Distance from the camera is the weak direction. From the projector it may look sideways.
            slant = math.sin(angle_between(line, beam))
            sigma = far * math.hypot(self.traits.sideways, max(self.traits.deep, t.last.deep or 0.0) * slant)
            loop = v.age + ahead + hold
            if t.count >= 0.1 * self.traits.rate and v.age < self.traits.late + 2.5 / self.traits.rate:
                r = predicted_radius(loop, sigma=sigma) + self.slack + path
                middle = v.middle
            else:  # just found, or just lost: nothing is known about their speed but that people do not run indoors
                r = EYE_RADIUS + 2.0 * loop + 3.0 * sigma + self.slack
                middle = t.at(t.last.time)
            if r < 0.8 * HALF_PUPIL_GAP:
                out += [(v.right, r), (v.left, r)]
            else:
                out.append((middle, HEAD_RADIUS + r - EYE_RADIUS))
        return out
