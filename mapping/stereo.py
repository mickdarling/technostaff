"""Where eyes are, from two cameras at once.

One camera sees very well which way a face lies. How far off it is, that camera can only tell from how large the
face looks, and heads differ by 6 %. Two cameras a known step apart measure the distance: their lines of sight
to the same nose cross in one place.

Both ways are used for everybody. Over many pictures the crossing lines tell how large this head really is.
After that either camera alone can hold the person for as long as the other has lost them.

It works with any two cameras whose lenses and places are known:

    "tracker": "stereo camera"   one box with two cameras that knows how they stand to each other
    "tracker": "webcam pair"     two cameras of your own, half a metre apart or more

Two cameras can also contradict each other, which one cannot. If their pictures have been exchanged, or one of
them has been knocked, the tracker stops and says so. It does not go on with places that are wrong.
"""

from __future__ import annotations

import math
import time
from collections.abc import Callable, Sequence
from concurrent.futures import ThreadPoolExecutor
from dataclasses import dataclass
from typing import Protocol

from sim.vec import Vec, add, angle_between, dist, dot, norm, scale, sub, unit

from .lens import View
from .raster import Raster
from .webcam_eye_tracker import (
    HEAD,
    SPAN,
    STEREO,
    Face,
    FaceFinder,
    Gaze,
    HeadPose,
    Names,
    PictureSource,
    Sighting,
    Traits,
    gaze_of,
    solve_head,
)

Shot = tuple[float, Raster]

POINTING = 0.5  # pixels, one sigma: how well a finder places one mark
HEADS = 0.06  # one sigma of the pupil distance between adults, as a share
TILT = math.radians(0.02)  # one sigma between the two cameras' directions after a good calibration
PASS = math.radians(0.35)  # lines of sight to one mark that pass each other by more do not belong together
WALK = 0.5  # m/s, one sigma: how far somebody has moved if the two pictures were not taken at the same moment


class PairSource(Protocol):
    """Two cameras. ``newest`` never waits: both pictures, each with its moment, or None."""

    exposed: bool  # are the moments the middles of the exposures? If not, they are when the pictures arrived

    def newest(self) -> tuple[Shot, Shot] | None: ...

    def close(self) -> None: ...


class Together:
    """Two cameras of one's own. Pictures taken more than ``apart`` seconds from each other are not a pair."""

    exposed = False

    def __init__(self, first: PictureSource, second: PictureSource, apart: float = 0.020, dead: float = 1.0):
        self.first, self.second, self.apart, self.dead = first, second, apart, dead

    def newest(self) -> tuple[Shot, Shot] | None:
        one, other = self.first.newest(), self.second.newest()
        if one is None or other is None:
            return None
        gap = one[0] - other[0]
        if abs(gap) > self.dead:
            raise RuntimeError(f"the {'second' if gap > 0.0 else 'first'} camera of the pair has stopped")
        return (one, other) if abs(gap) <= self.apart else None

    def close(self) -> None:
        self.first.close()
        self.second.close()


class First:
    """The first camera of a pair by itself, for setting up."""

    def __init__(self, pair: PairSource, wait: Callable[[float], None] = time.sleep):
        self.pair, self.wait, self.exposed, self._last = pair, wait, pair.exposed, -math.inf

    def newest(self) -> Shot | None:
        got = self.pair.newest()
        return got[0] if got else None

    def read(self) -> Shot:
        for _ in range(1500):
            got = self.newest()
            if got and got[0] > self._last:
                self._last = got[0]
                return got
            self.wait(0.002)
        raise RuntimeError("no picture has come from the pair of cameras for three seconds")

    def hold_exposure(self, seconds: float | None = None) -> bool:
        return False

    def close(self) -> None:
        self.pair.close()


# --- lines of sight that cross -------------------------------------------------------------------------------

@dataclass(frozen=True)
class Crossing:
    """Where two cameras' lines of sight to the marks of one face meet. Means over the marks."""

    first: float  # m from the first camera
    second: float
    miss: float  # rad, by how much the lines pass each other
    slant: float  # the sine of the angle between them: the smaller, the less they say about distance


def crossing(a: View, b: View, one: Face, other: Face) -> Crossing | None:
    """None if the lines meet behind a camera, or run side by side: that is not one face."""
    names = [n for n in one.marks if n in other.marks and n in HEAD]
    if not names:
        return None
    step = sub(b.origin, a.origin)
    first = second = slant = miss = 0.0
    for n in names:
        p, q = a.ray(one.marks[n]), b.ray(other.marks[n])
        k = dot(p, q)
        across = 1.0 - k * k
        if across < 1e-10:
            return None
        s = (dot(step, p) - k * dot(step, q)) / across
        t = (k * dot(step, p) - dot(step, q)) / across
        if s <= 0.0 or t <= 0.0:
            return None
        first, second, slant = first + s, second + t, slant + math.sqrt(across)
        miss += (dist(add(a.origin, scale(p, s)), add(b.origin, scale(q, t))) / min(s, t)) ** 2
    m = len(names)
    return Crossing(first / m, second / m, math.sqrt(miss / m), slant / m)


@dataclass(frozen=True)
class Seen:
    """One face in one picture, and the head it would be with pupils 63 mm apart."""

    face: Face
    pose: HeadPose
    away: float  # m to that head: the mean over its marks


@dataclass(frozen=True)
class Look:
    """One person at one moment: seen by the first camera, the second, or both."""

    parts: tuple[Seen | None, Seen | None]
    size: float | None = None  # how large the head must be for both cameras to agree. 1 is 63 mm
    noise: float = 0.0  # one sigma of that, new with every picture
    steady: float = 0.0  # one sigma of that, the same all evening: the cameras' directions are not known exactly


@dataclass
class Known:
    """What has been learnt about one person's head."""

    weight: float = 0.0
    size: float = 0.0
    steady: float = 0.0
    looks: int = 0

    def learn(self, size: float, noise: float, steady: float) -> None:
        w = noise ** -2
        self.weight += w
        self.size += (size - self.size) * w / self.weight
        self.steady += (steady - self.steady) * w / self.weight

    def best(self, usual: float) -> tuple[float, float]:
        """The size and its one sigma. Until something has been learnt: what is usual."""
        if not self.weight:
            return usual, HEADS
        mine, others = 1.0 / (1.0 / self.weight + self.steady ** 2), HEADS ** -2
        return (self.size * mine + usual * others) / (mine + others), (mine + others) ** -0.5


@dataclass
class _Quarrel:
    """How long the cameras have contradicted each other, in pictures one after the other."""

    exchanged: int = 0
    knocked: int = 0
    by: float = 0.0


class StereoTracker:
    """An ``EyeTrackerBackend`` with two cameras."""

    def __init__(self, source: PairSource, finders: tuple[FaceFinder, FaceFinder], views: tuple[View, View],
                 traits: Traits = STEREO, pupils: float = SPAN):
        if finders[0] is finders[1]:
            raise ValueError("each camera needs a face finder of its own: a finder remembers where the faces were")
        self.source, self.finders, self.views, self.traits, self.usual = source, finders, views, traits, pupils / SPAN
        self.middle = scale(add(views[0].origin, views[1].origin), 0.5)
        self.names, self.known = Names(), dict[int, Known]()
        self.quarrel = _Quarrel()
        self._taken = -math.inf
        self._beside = ThreadPoolExecutor(1)  # one picture is searched here, the other beside it

    # -- one pair of pictures

    def poll(self, now: float) -> list[Sighting]:
        got = self.source.newest()
        if got is None or min(got[0][0], got[1][0]) <= self._taken:
            return []
        (first, one), (second, other) = got
        self._taken = min(first, second)
        beside = self._beside.submit(self._heads, 1, other)
        heads = self._heads(0, one), beside.result()
        t = 0.5 * (first + second) - (0.0 if self.source.exposed else self.traits.delay)
        looks = self._pairs(heads, abs(first - second))
        numbers = self.names.give(t, [self._middle(k, k.size or self.usual) for k in looks])
        self.known = {n: self.known.get(n, Known()) for n in self.names.last}
        out = []
        for look, n in zip(looks, numbers):
            sighting = self._sighting(t, look, n)
            # Half a face at the edge of a picture looks like a face somewhere else. The other camera would have
            # spoken against it. Without that, a stranger has to be there three times before anybody is told.
            if self.known[n].weight or self.known[n].looks >= 3:
                out.append(sighting)
        return out

    def _heads(self, side: int, picture: Raster) -> list[Seen]:
        lens = self.views[side].lens.scaled(picture.width, picture.height)
        out = []
        for face in self.finders[side](picture):
            pose = solve_head(lens, face)
            if pose is not None and pose.error <= 5.0:
                # The marks are kept in pixels of the whole picture, whatever size the camera sends.
                k, j = self.views[side].lens.width / picture.width, self.views[side].lens.height / picture.height
                marks = {n: (k * x, j * y) for n, (x, y) in face.marks.items()}
                irises = tuple((k * x, j * y) for x, y in face.irises) if face.irises else None
                away = [norm(pose.place(HEAD[n])) for n in marks if n in HEAD]
                out.append(Seen(Face(marks, irises), pose, sum(away) / len(away)))  # type: ignore[arg-type]
        return out

    def _both(self, a: View, b: View, one: Seen, other: Seen, late: float) -> tuple[float, Look] | None:
        """Can these be the same face? How badly it fits, and what it says about the head's size."""
        c = crossing(a, b, one.face, other.face)
        if c is None:
            return None
        size = 0.5 * (c.first / one.away + c.second / other.away)
        moved = WALK * late / min(c.first, c.second)
        # Each mark's two lines are out by one finder's error each; over the marks that evens out.
        aim = math.sqrt(2.0 / len(one.face.marks)) * POINTING / a.lens.fx
        noise, steady = size * math.hypot(aim, moved) / c.slant, size * TILT / c.slant
        odd = (size - self.usual) / math.hypot(HEADS, noise, steady)
        if c.miss > PASS + 2.0 * moved or abs(odd) > 4.0 or size < 0.6:
            return None
        return (3.0 * c.miss / PASS) ** 2 + odd * odd, Look((one, other), size, noise, steady)

    def _pairs(self, heads: tuple[list[Seen], list[Seen]], late: float) -> list[Look]:
        """Which face in one picture is which in the other. The best fit first; whoever is left was seen once."""
        a, b = self.views
        fits = []
        for i, one in enumerate(heads[0]):
            for j, other in enumerate(heads[1]):
                fit = self._both(a, b, one, other, late)
                if fit:
                    fits.append((fit[0], i, j, fit[1]))
        looks: list[Look] = []
        free = set(range(len(heads[0]))), set(range(len(heads[1])))
        for _, i, j, look in sorted(fits, key=lambda f: f[:3]):
            if i in free[0] and j in free[1]:
                free[0].remove(i)
                free[1].remove(j)
                looks.append(look)
        self._doubt(heads, bool(looks), late)
        return (looks + [Look((heads[0][i], None)) for i in sorted(free[0])]
                + [Look((None, heads[1][j])) for j in sorted(free[1])])

    def _doubt(self, heads: tuple[list[Seen], list[Seen]], agreed: bool, late: float) -> None:
        """Two cameras that see one face each, and never the same one, have not been set up as the file says."""
        q = self.quarrel
        if agreed:
            self.quarrel = _Quarrel()
        if agreed or len(heads[0]) != 1 or len(heads[1]) != 1:
            return
        (a, b), (one, other) = self.views, (heads[0][0], heads[1][0])
        q.exchanged = q.exchanged + 1 if self._both(a, b, other, one, late) else 0
        if q.exchanged >= 10:
            raise RuntimeError("the two cameras' pictures are exchanged: the left one is taken for the right one. "
                               "Swap them in the set-up file")
        here = [scale(sum_of([v.place(scale(s.pose.place(HEAD[e]), self.usual)) for e in EYES]), 0.5)
                for v, s in ((a, one), (b, other))]
        off = max(angle_between(sub(here[0], v.origin), sub(here[1], v.origin)) for v in (a, b))
        q.knocked = q.knocked + 1 if off < math.radians(10.0) else 0  # near each other, so most likely one face
        q.by = off
        if q.knocked >= 60:
            raise RuntimeError(f"the two cameras' lines of sight to one face miss each other by "
                               f"{math.degrees(q.by):.1f} degrees. One of them has moved: calibrate them again")

    # -- from faces to places

    def _eyes(self, look: Look, size: float) -> tuple[Vec, Vec]:
        """Right and left, if the head is that large. The mean of what both cameras say."""
        seen = [(v, s.pose) for v, s in zip(self.views, look.parts) if s]
        right, left = (scale(sum_of([v.place(scale(p.place(HEAD[e]), size)) for v, p in seen]), 1.0 / len(seen))
                       for e in EYES)
        return right, left

    def _middle(self, look: Look, size: float) -> Vec:
        right, left = self._eyes(look, size)
        return scale(add(right, left), 0.5)

    def _sighting(self, t: float, look: Look, person: int) -> Sighting:
        known = self.known[person]
        known.looks += 1
        seen = [(v, s) for v, s in zip(self.views, look.parts) if s]
        # How far off a head of known size is, by one camera: as well as its pupil distance can be read.
        read = max(math.sqrt(2.0) * POINTING / v.lens.fx * s.away / SPAN for v, s in seen) / math.sqrt(len(seen))
        if look.size is not None:
            known.learn(look.size, math.hypot(look.noise, read), look.steady)
        size, doubt = known.best(self.usual)
        by_size = math.hypot(read, doubt)
        deep = by_size
        if look.size is not None:
            by_lines = math.hypot(look.noise, look.steady)
            a, b = by_lines ** -2, by_size ** -2
            size, deep = (look.size * a + size * b) / (a + b), max((a + b) ** -0.5, min(doubt, look.steady))
        right, left = self._eyes(look, size)
        gazes = [(v, gaze_of(v.lens, s.face, s.pose)) for v, s in seen]
        way = unit(sum_of([v.room(g.direction) for v, g in gazes]))
        g = min((g for _, g in gazes), key=lambda g: g.noise)
        gaze = Gaze(way, g.noise / math.sqrt(len(gazes)), g.bias, g.wander)
        return Sighting(t, right, left, self.middle, gaze, person, deep if deep > self.traits.deep else None)

    def close(self) -> None:
        self._beside.shutdown()
        self.source.close()


EYES = ("right eye", "left eye")


def sum_of(points: Sequence[Vec]) -> Vec:
    x, y, z = (math.fsum(p[i] for p in points) for i in range(3))
    return x, y, z
