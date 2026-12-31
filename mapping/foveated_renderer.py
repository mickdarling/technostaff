"""A small sharp picture, steered by a mirror over a wide coarse one, to wherever someone looks.

For every frame:

1. ``Steering``        decides where the sharp patch belongs: the gaze, a detail of the scene, or both weighed
2. ``SteeringMirror``  turns that spot on the wall into two mirror angles, and back
3. ``mirrored``        the narrow projector as the wall sees it: a second projector, standing behind the mirror
4. ``Patch``           soft-edged share of light: the narrow picture gets it, the wide one gets the rest
5. ``grown``           while the eyes jump the patch grows, as far as the narrow picture reaches
6. ``dark_spans``      tracked eyes are dark in both pictures, last of all

The same share is used for both projectors, so when the mirror is late or lost the patch fades and
the wide picture fills the place by itself. Nothing on the wall depends on the mirror being right.
"""

from __future__ import annotations

import math
from array import array
from collections import deque
from collections.abc import Callable, Iterable, Sequence
from dataclasses import dataclass, field, replace
from functools import lru_cache
from typing import Any, TypeVar

from sim.antimap import keyhole_spans, mirror_image
from sim.parallax import Tile, Wall, drawn_at
from sim.staff import Projector
from sim.vec import Mat, Vec, add, angle_between, cross, dist, dot, matvec, norm, rotation, scale, sub, transpose, unit

from .blackout import cone_spans
from .homography import Matrix, Point, apply, corners_of, edge_distance, invert, wall_to_pixel, weight
from .lens import Beam, View
from .mirror_window import Watch, Window, clearance, widest, window_for
from .raster import BACKENDS, CARD, Mask, Raster, colour, cv2, darken, dim, empty, finished, light, np
from .scene import Detail, VirtualScene

# --- 1. how eyes jump -------------------------------------------------------------------------------

JUMP_BASE, JUMP_PER_DEGREE = 0.037, 0.0027  # s, and s per degree: how long a jump of the eyes lasts (Baloh 1975)
PEAK = 1.875  # peak speed over mean speed of a smooth start-and-stop movement
COVER = 2.45  # sigmas a side that hold 95 % of a cloud of points on a flat surface


def jump_seconds(angle: float) -> float:
    """How long the eyes take to jump ``angle`` radians."""
    return JUMP_BASE + JUMP_PER_DEGREE * math.degrees(abs(angle)) if angle else 0.0


def jump_speed(angle: float) -> float:
    """Fastest moment of that jump, rad/s."""
    return PEAK * abs(angle) / jump_seconds(angle) if angle else 0.0


def jump_from_speed(peak: float) -> float:
    """How far a jump will go, from its fastest moment. The eyes cannot change their aim on the way."""
    left = PEAK - JUMP_PER_DEGREE * math.degrees(peak)
    return min(math.radians(60.0), JUMP_BASE * peak / left) if left > 0 else math.radians(60.0)


def eased(share: float) -> float:
    """Position, 0 to 1, along a smooth movement after ``share`` of its time."""
    s = min(1.0, max(0.0, share))
    return s * s * s * (10.0 - 15.0 * s + 6.0 * s * s)


# --- 2. where the sharp patch belongs ---------------------------------------------------------------

@dataclass(frozen=True)
class Look:
    """One sample from an eye tracker: where the eyes are, and which way they point."""

    time: float
    eye: Vec
    direction: Vec
    noise: float  # rad, one sigma each way (across, and up) from sample to sample
    bias: float  # rad, one sigma each way of the error that stays the same however long one waits
    wander: float = 0.0  # rad, one sigma each way of an error that is new with every look, as when only the
    # head can be seen: the eyes turn in it


@dataclass(frozen=True)
class Aim:
    """Where to point the sharp patch, and how sure that is."""

    at: Vec  # a spot in the scene, before or behind the wall
    doubt: float  # rad, one sigma each way, as seen by the viewer
    speed: float  # rad/s, how fast the eyes are moving
    why: str  # "gaze", "gaze, landing foreseen", or the name of the detail


MODES = ("gaze", "detail", "hybrid")
GRID = 21  # possible steady errors each way, out to three sigma


@dataclass
class Steering:
    """Gaze, detail, or both. One rule covers all three.

    Before looking, 70 % of the time people look at one of the listed details, in proportion to
    its weight, and otherwise anywhere. The tracker then says where they seem to look, and how
    sure it is. The likeliest explanation wins. A perfect tracker makes this pure gaze; no tracker
    makes it pure detail; an ordinary webcam lies between, and profits most.

    In hybrid mode it also calibrates itself. If the same small shift would bring many looks onto
    details, the tracker is probably off by that shift, and the next looks are corrected by it.
    """

    mode: str = "hybrid"
    on_details: float = 0.70  # share of looks that go to a listed detail, assumed
    span: float = math.radians(60.0) * math.radians(40.0)  # sr, where the other looks may go
    loyalty: float = 1.5  # a new detail must be this much likelier to win over the present one
    dwell: float = 1.0  # s: without a gaze, stay at least this long
    lost: float = 0.25  # s without a sample before the gaze counts as unknown; longer than a blink
    window: float = 0.25  # s: samples of one steady look are averaged over at most this long
    foresee: bool = True  # aim at the end of a jump before the eyes get there
    learn: bool = True  # hybrid mode: find the tracker's steady error from what people look at
    trimmed: float = math.radians(1.5)  # steady error left once the viewer has been asked to look at a cross
    choice: str = ""
    _trim: tuple[float, float] | None = None  # rad across and up, from that cross
    _mean: Vec | None = None
    _count: int = 0
    _last: Look | None = None
    _since: float = -math.inf
    _speed: float = 0.0
    _from: Vec | None = None
    _landing: Vec | None = None
    _shift: tuple[float, float] = (0.0, 0.0)  # rad across and up, to add to what the tracker says
    _shift_sigma: float | None = None  # rad each way; None until the first look
    _chances: list[float] = field(default_factory=list)  # of each possible shift, on a square grid
    _reach_of_grid: float = 0.0
    _targets: list[tuple[Vec, float, float]] = field(default_factory=list)  # direction, share of looks, spread

    def __post_init__(self) -> None:
        if self.mode not in MODES:
            raise ValueError(f"steering mode {self.mode!r} is not one of {', '.join(MODES)}")

    @staticmethod
    def _sideways(toward: Vec) -> tuple[Vec, Vec]:
        across = unit(cross(toward, (0.0, 0.0, 1.0)))
        return across, cross(across, toward)

    def corrected(self, toward: Vec) -> Vec:
        """The tracker's answer with its known steady error taken out."""
        across, up = self._sideways(toward)
        return unit(add(toward, add(scale(across, self._shift[0]), scale(up, self._shift[1]))))

    @property
    def steady_error(self) -> float:
        """What is left of the tracker's steady error, rad, one sigma each way."""
        return self._shift_sigma or 0.0

    def _learn(self) -> None:
        """A look has ended. How likely was it under each possible steady error of the tracker?

        Every error stays in the running, so one look that is taken for the wrong detail does no lasting harm.
        """
        if not self.learn or self.mode != "hybrid" or not self._targets or self._mean is None or self._last is None:
            return
        n, reach = GRID, self._reach_of_grid
        steps = [reach * (2.0 * k / (n - 1) - 1.0) for k in range(n)]
        across, up = self._sideways(self._mean)
        likely = [(1.0 - self.on_details) / self.span] * (n * n)
        for at, share, spread in self._targets:
            gap = sub(at, self._mean)
            var = spread**2 + self._last.wander**2 + self._last.noise**2 / self._count
            top = self.on_details * share / (2.0 * math.pi * var)
            x, y = ([math.exp(-0.5 * (dot(gap, axis) - s) ** 2 / var) for s in steps] for axis in (across, up))
            for j in range(n):
                row = top * y[j]
                for i in range(n):
                    likely[j * n + i] += row * x[i]
        # Old looks count a little less with every new one, because the tracker may drift.
        chances = [p**0.99 * q for p, q in zip(self._chances, likely)]
        total = sum(chances)
        self._chances = [p / total for p in chances]
        mx = sum(p * steps[k % n] for k, p in enumerate(self._chances))
        my = sum(p * steps[k // n] for k, p in enumerate(self._chances))
        var = 0.5 * sum(p * ((steps[k % n] - mx) ** 2 + (steps[k // n] - my) ** 2)
                        for k, p in enumerate(self._chances))
        self._shift, self._shift_sigma = (mx, my), max(math.sqrt(var), 0.5 * (steps[1] - steps[0]))

    def _begin(self, look: Look) -> None:
        self._shift_sigma, self._reach_of_grid = look.bias, 3.0 * look.bias
        cells = [2.0 * 3.0 * k / (GRID - 1) - 3.0 for k in range(GRID)]
        self._chances = [math.exp(-0.5 * (x * x + y * y)) for y in cells for x in cells]

    def trim(self, looks: Sequence[Look], cross_at: Vec) -> None:
        """The viewer was asked to look at ``cross_at``. From now on the difference is taken off every sample."""
        if not looks:
            raise ValueError("nobody was seen looking at the cross")
        offs = []
        for k in looks:
            true = unit(sub(cross_at, k.eye))
            across, up = self._sideways(k.direction)
            offs.append((dot(true, across), dot(true, up)))
        middle = len(offs) // 2
        self._trim = (sorted(x for x, _ in offs)[middle], sorted(y for _, y in offs)[middle])
        self._shift, self._shift_sigma, self._mean, self._last = (0.0, 0.0), None, None, None

    def see(self, look: Look) -> None:
        """Take in one sample: is this the same look as before, or a jump?"""
        if self._trim:
            across, up = self._sideways(look.direction)
            straight = unit(add(look.direction, add(scale(across, self._trim[0]), scale(up, self._trim[1]))))
            look = replace(look, direction=straight, bias=min(look.bias, self.trimmed))
        last, self._last = self._last, look
        if self._shift_sigma is None:
            self._begin(look)
        if last is None or self._mean is None or look.time - last.time > self.lost:
            self._mean, self._count, self._speed, self._landing = look.direction, 1, 0.0, None
            return
        moved = angle_between(self._mean, look.direction)
        step = angle_between(last.direction, look.direction)
        dt = max(1e-4, look.time - last.time)
        if moved > 4.0 * look.noise * math.sqrt(1.0 + 1.0 / self._count) + math.radians(0.5):
            before = self._speed
            if before == 0.0:
                self._learn()
                self._from = self._mean
            self._mean, self._count, self._speed = look.direction, 1, step / dt
            if self._speed < before:  # past the fastest moment: its size gives the length of the jump
                self._landing = self._foreseen(before, look)
            return
        self._speed, self._landing = 0.0, None
        self._count = min(self._count + 1, max(1, round(self.window / dt)))
        self._mean = unit(add(self._mean, scale(sub(look.direction, self._mean), 1.0 / self._count)))

    def _foreseen(self, peak: float, look: Look) -> Vec | None:
        """The end of the jump, on the line from where it began through where the eyes are now."""
        start = self._from
        if not self.foresee or start is None or look.noise * 6.0 > jump_from_speed(peak):
            return None
        done = angle_between(start, look.direction)
        whole = max(done, jump_from_speed(peak))
        axis = cross(start, look.direction)
        if norm(axis) < 1e-9:
            return None
        return matvec(rotation(scale(unit(axis), whole)), start)

    def aim(self, now: float, details: Sequence[Detail], eye: Vec) -> Aim | None:
        """Where the patch belongs at time ``now``. ``eye`` is used when nobody is tracked."""
        look = self._last if self._last and now - self._last.time <= self.lost else None
        if self.mode != "detail" and look is not None and self._mean is not None:
            toward, why = (self._landing, "gaze, landing foreseen") if self._landing else (self._mean, "gaze")
            toward = self.corrected(toward)
            doubt = math.hypot(self.steady_error, look.wander, look.noise / math.sqrt(self._count))
            if self.mode == "gaze" or not details:
                self.choice = ""
                return Aim(add(look.eye, scale(toward, self._reach(details, look.eye))), doubt, self._speed, why)
            return self._weigh(look.eye, toward, doubt, details, why)
        if self.mode == "gaze" or not details:
            return None
        return self._best_detail(now, details, eye)

    @staticmethod
    def _reach(details: Sequence[Detail], eye: Vec) -> float:
        """How far along the gaze to put the spot. Any depth gives the same place on the wall for this eye."""
        return min((dist(d.at, eye) for d in details), default=3.0)

    def _weigh(self, eye: Vec, toward: Vec, doubt: float, details: Sequence[Detail], why: str) -> Aim:
        total = sum(d.weight for d in details)
        elsewhere = (1.0 - self.on_details) / self.span
        best, best_score, best_size, every = None, elsewhere, 0.0, elsewhere
        for d in details:
            size = d.radius / dist(d.at, eye)
            spread = doubt * doubt + 0.25 * size * size  # people look near the middle of a thing
            off = angle_between(toward, sub(d.at, eye))
            score = (self.on_details * d.weight / total * math.exp(-0.5 * off * off / spread)
                     / (2.0 * math.pi * spread))
            if d.name == self.choice and self._speed == 0.0:
                score *= self.loyalty
            every += score
            if score > best_score:
                best, best_score, best_size = d, score, 0.5 * size
        self._targets = [(unit(sub(d.at, eye)), d.weight / total, 0.5 * d.radius / dist(d.at, eye)) for d in details]
        if best is None:
            self.choice = ""
            return Aim(add(eye, scale(toward, self._reach(details, eye))), doubt, self._speed, why)
        self.choice = best.name
        # Between the thing's middle and the measured gaze, nearer to whichever is known better.
        trust = best_size**2 / (best_size**2 + doubt**2)
        far = dist(best.at, eye)
        spot = add(best.at, scale(sub(add(eye, scale(toward, far)), best.at), trust))
        sure = best_score / every
        known = best_size * doubt / math.hypot(best_size, doubt)
        return Aim(spot, math.sqrt(sure * known**2 + (1.0 - sure) * doubt**2), self._speed, best.name)

    def _best_detail(self, now: float, details: Sequence[Detail], eye: Vec) -> Aim:
        best = max(details, key=lambda d: d.weight * (self.loyalty if d.name == self.choice else 1.0))
        kept = next((d for d in details if d.name == self.choice), None)
        if kept is not None and kept is not best and now - self._since < self.dwell:
            best = kept
        if best.name != self.choice:
            self.choice, self._since = best.name, now
        return Aim(best.at, 0.5 * best.radius / dist(best.at, eye), 0.0, best.name)


# --- 3. the mirror ----------------------------------------------------------------------------------

AnyTile = TypeVar("AnyTile", bound="Tile | Beam | View")  # from a data sheet, or measured
RIM = 0.95  # of the patch's radius: beyond it lies less than a twenty-fifth of the light, and that may miss the glass
OPENING = 0.007  # m across: where the light leaves an ordinary projector. Typical of the kind, not published


def ahead_of(source: Tile | Beam) -> Vec:
    """The way the light in the middle of the picture leaves."""
    return source.axes[2] if isinstance(source, Tile) else source.ray(0.5 * source.width, 0.5 * source.height)


def reflected(source: AnyTile, face: Vec, n: Vec) -> AnyTile:
    """``source`` as it appears in a flat mirror through ``face`` that faces along ``n``.

    The wall cannot tell it from a real projector there. Its picture is the wrong way round, as in any mirror; a second
    mirror puts it right again.
    """
    def turned(columns: Sequence[Vec]) -> Any:
        return tuple(sub(a, scale(n, 2.0 * dot(a, n))) for a in columns)

    new: Any = {"rays": transpose(turned(transpose(source.rays)))} if isinstance(source, Beam) else {
        "axes": turned(source.axes)}
    return replace(source, origin=mirror_image(source.origin, face, n), **new)


def folding(lens: Vec, spot: Vec, target: Vec) -> Vec:
    """How a fixed mirror at ``spot`` has to face to send light from ``lens`` on to ``target``."""
    return unit(sub(unit(sub(target, spot)), unit(sub(spot, lens))))


@lru_cache(8)
def patch_light(source: Tile | Beam, opening: float = OPENING) -> list[tuple[Vec, Vec]]:
    """(from, along) of the outermost light of the patch that counts. The patch is at most as high as the picture."""
    middle, h = ahead_of(source), 0.5 * source.height
    side = unit(sub(source.ray(float(source.width), h), middle))
    side = unit(sub(side, scale(middle, dot(side, middle))))
    up, out = cross(middle, side), []
    for a in (math.pi * k / 12 for k in range(24)):
        ray = source.ray(0.5 * source.width + RIM * h * math.cos(a), h + RIM * h * math.sin(a))
        for b in (math.pi * k / 4 for k in range(8)):
            rim = add(scale(side, 0.5 * opening * math.cos(b)), scale(up, 0.5 * opening * math.sin(b)))
            out.append((add(source.origin, rim), ray))
    return out


def onto(source: Tile | Beam, wall: Wall) -> Matrix:
    """Metres on the wall to the projector's pixels."""
    return wall_to_pixel(source, wall) if isinstance(source, Tile) else source.wall_to_pixel(wall)


@dataclass(frozen=True)
class Pane:
    """The steered glass itself, in metres.

    The patch's light falls on it as an oval, half as high again as it is wide. A square holds that best on a corner.
    """

    wide: float
    high: float
    above: float = 0.0  # how far up the slope its middle lies from the spot in front of the pivot
    on_corner: bool = False  # turned by 45 degrees in its own plane

    def holds(self, across: Any, up: Any) -> Any:
        """Is this spot on the glass? Metres along the inner axis and up the slope. Also for numpy's arrays."""
        up = up - self.above
        if self.on_corner:
            across, up = math.sqrt(0.5) * (across + up), math.sqrt(0.5) * (across - up)
        return (abs(across) < 0.5 * self.wide) & (abs(up) < 0.5 * self.high)


@dataclass(frozen=True)
class SteeringMirror:
    """A flat mirror on two axes. The outer axis (yaw) is fixed; the inner one (pitch) turns with it."""

    pivot: Vec  # where the two axes cross
    rest: Vec  # the way the glass faces with both angles at zero
    yaw_axis: Vec = (0.0, 0.0, 1.0)
    offset: float = 0.0  # m from the pivot forward to the reflecting face
    skew: tuple[float, float] = (0.0, 0.0)  # rad: how far the inner axis leans to the outer one, and out of the glass
    yaw_limit: float = math.radians(25.0)
    pitch_limit: float = math.radians(25.0)
    speed: float = math.radians(2000.0)  # rad/s of the glass
    settle: float = 0.005  # s to come to rest

    @property
    def pitch_axis(self) -> Vec:
        square, n0 = unit(cross(self.yaw_axis, self.rest)), unit(self.rest)
        return unit(add(square, add(scale(unit(self.yaw_axis), self.skew[0]), scale(n0, self.skew[1]))))

    def _turn(self, yaw: float) -> Mat:
        return rotation(scale(unit(self.yaw_axis), yaw))

    def normal(self, yaw: float, pitch: float) -> Vec:
        return matvec(self._turn(yaw), matvec(rotation(scale(self.pitch_axis, pitch)), unit(self.rest)))

    def angles(self, normal: Vec) -> tuple[float, float]:
        """The yaw and pitch at which the glass faces along ``normal``."""
        y, n0, side = unit(self.yaw_axis), unit(self.rest), self.pitch_axis
        ahead = cross(side, n0)  # the way the face moves as pitch grows
        stays = dot(side, y) * dot(side, n0)  # nothing if the axes are square to each other and to the glass
        a, b, want = dot(n0, y) - stays, dot(ahead, y), dot(normal, y) - stays
        size = math.hypot(a, b)
        if abs(want) > size + 1e-12:
            raise ValueError("no setting of this mirror faces that way")
        lean, swing = math.atan2(b, a), math.acos(max(-1.0, min(1.0, want / size)))
        pitch = min((math.remainder(lean + s, 2.0 * math.pi) for s in (swing, -swing)), key=abs)
        tilted = matvec(rotation(scale(side, pitch)), n0)
        yaw = math.atan2(dot(cross(tilted, normal), y), dot(tilted, normal) - dot(tilted, y) * dot(normal, y))
        return yaw, pitch

    def mirrored(self, source: AnyTile, yaw: float, pitch: float) -> AnyTile:
        """``source`` as it appears in the glass."""
        n = self.normal(yaw, pitch)
        return reflected(source, add(self.pivot, scale(n, self.offset)), n)

    def glass(self, yaw: float, pitch: float) -> tuple[Vec, Vec, Vec, Vec]:
        """The spot on the glass in front of the pivot, the way it faces, and the two ways its edges run: along the
        inner axis, and up the slope."""
        n = self.normal(yaw, pitch)
        side = matvec(self._turn(yaw), self.pitch_axis)
        return add(self.pivot, scale(n, self.offset)), n, side, cross(n, side)

    def patch_on(self, source: Tile | Beam, yaw: float, pitch: float, opening: float = OPENING
                 ) -> list[Point]:
        """Where the outermost light of the patch hits the glass: metres along the inner axis and up the slope."""
        face, n, side, along = self.glass(yaw, pitch)
        hits = [sub(add(start, scale(ray, dot(sub(face, start), n) / dot(ray, n))), face)
                for start, ray in patch_light(source, opening)]
        return [(dot(h, side), dot(h, along)) for h in hits]

    def tilt_within(self, source: Tile | Beam, pane: Pane, opening: float = OPENING) -> float:
        """How far the inner axis may turn, up or down, with all of the patch's light still on the ``pane``, wherever
        the outer one stands."""
        ways = [k / 3.0 * self.yaw_limit for k in range(-3, 4)]  # the oval turns with it, and is not quite the same

        def fits(pitch: float) -> bool:
            return all(pane.holds(*h) for p in (-pitch, pitch) for y in ways
                       for h in self.patch_on(source, y, p, opening))

        good, bad = 0.0, self.pitch_limit
        if fits(bad):
            return bad
        if not fits(good):
            return 0.0
        while bad - good > 5e-4:
            middle = 0.5 * (good + bad)
            good, bad = (middle, bad) if fits(middle) else (good, middle)
        return good

    def aim(self, source: Tile | Beam, target: Vec) -> tuple[float, float]:
        """The angles that send the middle of ``source``'s picture to ``target``."""
        forward = ahead_of(source)
        spot = self.pivot
        n = unit(self.rest)
        for _ in range(8):
            n = unit(sub(unit(sub(target, spot)), forward))
            face = add(self.pivot, scale(n, self.offset))
            t = dot(sub(face, source.origin), n) / dot(forward, n)
            moved = add(source.origin, scale(forward, t))
            if dist(moved, spot) < 1e-9:
                break
            spot = moved
        return self.angles(n)

    def within(self, yaw: float, pitch: float) -> tuple[float, float]:
        """The nearest angles the mirror can really reach."""
        return (min(self.yaw_limit, max(-self.yaw_limit, yaw)), min(self.pitch_limit, max(-self.pitch_limit, pitch)))


@dataclass
class MirrorDrive:
    """Where the glass is while it moves: each new order starts a smooth move from wherever it has got to."""

    mirror: SteeringMirror
    start: tuple[float, float] = (0.0, 0.0)
    goal: tuple[float, float] = (0.0, 0.0)
    began: float = -math.inf
    lasts: float = 0.0
    before: MirrorDrive | None = None  # the move under way until this one begins

    def send(self, now: float, yaw: float, pitch: float, wait: float = 0.0) -> None:
        """``wait``: s until the glass may leave."""
        goal = self.mirror.within(yaw, pitch)
        if math.dist(goal, self.goal) < 1e-6:
            return
        here = self.at(now + wait)
        if wait > 0.0:
            older = self.before if now < self.began else None
            self.before = MirrorDrive(self.mirror, self.start, self.goal, self.began, self.lasts, older)
        else:
            self.before = None
        self.start, self.goal, self.began = here, goal, now + wait
        self.lasts = self.mirror.settle + PEAK * math.dist(here, goal) / self.mirror.speed

    def at(self, now: float) -> tuple[float, float]:
        """The measured angles."""
        if self.before is not None and now < self.began:
            return self.before.at(now)
        s = eased((now - self.began) / self.lasts) if self.lasts > 0 else 1.0
        return (self.start[0] + s * (self.goal[0] - self.start[0]), self.start[1] + s * (self.goal[1] - self.start[1]))

    def left(self, now: float) -> float:
        """How far the glass still is from where it should be, rad."""
        return math.dist(self.at(now), self.goal)


# --- 4. the share of light --------------------------------------------------------------------------

def smooth(x: float) -> float:
    s = min(1.0, max(0.0, x))
    return s * s * (3.0 - 2.0 * s)


@dataclass(frozen=True)
class Patch:
    """What share of the light at each spot comes from the narrow projector.

    Round as the viewer sees it, not on the wall: all of it within ``core`` of the line of sight,
    none beyond ``core + feather``. Between the two it falls smoothly.
    """

    wall: Wall
    eye: Vec
    toward: Vec  # unit, from the eye
    core: float  # rad
    feather: float  # rad
    strength: float = 1.0

    def chords(self) -> tuple[float, float]:
        """Both radii as straight distances between unit directions, which are cheaper than angles."""
        return 2.0 * math.sin(0.5 * self.core), 2.0 * math.sin(0.5 * (self.core + self.feather))

    def share(self, u: float, v: float) -> float:
        """At ``u, v`` metres on the wall."""
        c0, c1 = self.chords()
        off = dist(unit(sub(self.wall.point(u, v), self.eye)), self.toward)
        return self.strength * (1.0 - smooth((off - c0) / max(1e-9, c1 - c0)))

    def outline(self, sides: int = 16) -> list[Point] | None:
        """A shape on the wall that just holds the whole patch. None if part of it misses the wall's plane."""
        out = []
        across = unit(cross(self.toward, self.wall.up))
        above = cross(across, self.toward)
        span = math.tan(min(1.4, self.core + self.feather)) / math.cos(math.pi / sides)
        for k in range(sides):
            a = 2.0 * math.pi * k / sides
            d = add(self.toward, add(scale(across, span * math.cos(a)), scale(above, span * math.sin(a))))
            spot = self.wall.meet(self.eye, d)
            if spot is None:
                return None
            out.append(self.wall.coordinates(spot))
        return out

    def reach(self, shape: Sequence[Point]) -> float:
        """Radians from the middle of the patch to the nearest edge of ``shape`` on the wall. 0 if outside."""
        spot = self.wall.meet(self.eye, self.toward)
        if spot is None or edge_distance(shape, self.wall.coordinates(spot)) <= 0.0:
            return 0.0
        best = math.inf
        for a, b in zip(shape, [*shape[1:], shape[0]]):
            for k in range(17):
                p = self.wall.point(a[0] + (b[0] - a[0]) * k / 16, a[1] + (b[1] - a[1]) * k / 16)
                best = min(best, angle_between(self.toward, sub(p, self.eye)))
        return best

    def fitted(self, shape: Sequence[Point]) -> Patch:
        """Small enough for its soft edge to end inside ``shape``. It gives up its core first, then its edge."""
        room = self.reach(shape)
        if room >= self.core + self.feather:
            return self
        if room <= 0.0:
            return replace(self, core=0.0, strength=0.0)
        if room >= self.feather:
            return replace(self, core=room - self.feather)
        return replace(self, core=0.0, feather=room, strength=self.strength * smooth(room / self.feather))


def grown(core: float, aim: Aim, late: float) -> float:
    """The core that still covers the gaze 95 % of the time, and as far as the eyes get before the light does."""
    return core + COVER * aim.doubt + aim.speed * late


def steadiness(slip: float, feather: float) -> float:
    """How much of the narrow picture to show while the mirror carries it along.

    ``slip`` is how far it slides during one frame, in radians as seen. A sliding picture smears,
    pulls its colours apart and no longer fits its hole, so it is gone once it slides half a soft edge.
    """
    return 1.0 - smooth(slip / max(1e-6, 0.5 * feather))


# --- brightness -------------------------------------------------------------------------------------

@dataclass(frozen=True)
class Light:
    """How brightly one evenly lit projector lights the wall's plane, picture edges ignored.

    Every pixel sends out the same light. How much wall it covers is in the wall-to-pixel matrix: the third
    power of its bottom row over its determinant. Slant and distance are both in it already.
    """

    strength: float
    row: tuple[float, float, float]

    def lux(self, u: Any, v: Any) -> Any:
        """For one spot, or for whole arrays of them."""
        return self.strength / (self.row[0] * u + self.row[1] * v + self.row[2]) ** 3


def light_of(tile: Tile | Beam, lumens: float, wall: Wall) -> Light:
    a, b, c = onto(tile, wall)
    return Light(lumens / (tile.width * tile.height) * abs(dot(a, cross(b, c))), c)


def illuminance(tile: Tile | Beam, lumens: float, wall: Wall, u: float, v: float) -> float:
    """Lux at a spot on the wall. 0 outside the picture."""
    p = tile.pixel(wall.point(u, v))
    if p is None or not (0.0 <= p[0] <= tile.width and 0.0 <= p[1] <= tile.height):
        return 0.0
    return max(0.0, light_of(tile, lumens, wall).lux(u, v))


@dataclass(frozen=True)
class Need:
    """The share of its light that the ``narrow`` projector needs at a spot, to look like the ``wide`` one there."""

    wide: Light
    narrow: Light
    boost: float = 1.0  # how much brighter than that it should be

    def __call__(self, u: Any, v: Any) -> Any:
        return self.boost * self.wide.lux(u, v) / self.narrow.lux(u, v)


# --- 5. the masks, plain and fast -------------------------------------------------------------------

CELL = 8  # pixels: the soft masks are worked out on a grid this coarse and stretched


@dataclass(frozen=True)
class Rule:
    """A mask that has not been worked out: a graphics card does that for each pixel while it draws."""

    width: int
    height: int
    patch: Patch
    back: Matrix  # from pixels to metres on the wall
    rest: bool = False  # what the patch leaves over, instead of its share
    gain: Need | None = None


def soft_mask(patch: Patch, tile: Tile | Beam, gain: Callable[[Any, Any], Any] | None = None,
              backend: str | None = None) -> Any:
    """The patch in a projector's own pixels.

    With ``gain``, for the narrow projector: the share times ``gain(u, v)``. Without it, for the wide
    projector: what the patch leaves over.
    """
    return mask_of(patch, tile.width, tile.height, onto(tile, patch.wall), gain, gain is None, backend)


def mask_of(patch: Patch, w: int, h: int, to_pixel: Matrix, gain: Callable[[Any, Any], Any] | None = None,
            rest: bool = False, backend: str | None = None) -> Any:
    """The patch's share for every pixel of a picture of ``w`` x ``h``, times ``gain``, or the ``rest`` of it: a
    ``Mask``, or for a graphics card the ``Rule`` it follows."""
    back = invert(to_pixel)
    how = backend or BACKENDS[0]
    if how == CARD:
        if gain is not None and not isinstance(gain, Need):
            raise TypeError("the graphics card knows only the gain that makes two projectors alike")
        return Rule(w, h, patch, back, rest, gain)

    def level(share: Any, u: Any, v: Any) -> Any:
        return 1.0 - share if rest else share if gain is None else share * gain(u, v)

    if how == "cv2" and min(w, h) >= 4 * CELL:
        cols, rows = max(2, w // CELL), max(2, h // CELL)
        grid = _shares(patch, back, (np.arange(cols) + 0.5) * w / cols, (np.arange(rows) + 0.5) * h / rows, level)
        out = Mask(w, h)
        cv2.resize(grid.astype(np.float32), (w, h), dst=out.view, interpolation=cv2.INTER_LINEAR)
        return out
    if how != "python":
        out = Mask(w, h)
        out.view[:] = _shares(patch, back, np.arange(w) + 0.5, np.arange(h) + 0.5, level)
        return out
    cols, rows = (w // CELL, h // CELL) if min(w, h) >= 4 * CELL else (w, h)
    grid = []
    for j in range(rows):
        y = (j + 0.5) * h / rows
        for i in range(cols):
            x = (i + 0.5) * w / cols
            a, b, c = (back[k][0] * x + back[k][1] * y + back[k][2] for k in range(3))
            u, v = (a / c, b / c) if c else (0.0, 0.0)
            grid.append(level(patch.share(u, v), u, v))
    return Mask(w, h, array("f", grid) if cols == w else _stretched(grid, cols, rows, w, h))


def _stretched(grid: Sequence[float], cols: int, rows: int, w: int, h: int) -> array:
    """A coarse grid drawn out to ``w`` x ``h``, straight lines between its values, as OpenCV does it."""
    def places(size: int, cells: int) -> list[tuple[int, float]]:
        out = []
        for k in range(size):
            at = min(max((k + 0.5) * cells / size - 0.5, 0.0), cells - 1.0)
            low = min(int(at), cells - 2)
            out.append((low, at - low))
        return out

    across, values = places(w, cols), array("f")
    for j, q in places(h, rows):
        above, below = grid[j * cols:(j + 1) * cols], grid[(j + 1) * cols:(j + 2) * cols]
        row = [a + q * (b - a) for a, b in zip(above, below)]
        values.extend([row[i] + p * (row[i + 1] - row[i]) for i, p in across])
    return values


def _shares(patch: Patch, back: Matrix, xs: Any, ys: Any, level: Callable[[Any, Any, Any], Any]) -> Any:
    """``level`` of ``Patch.share`` for every crossing of a grid of pixel positions."""
    x, y = np.meshgrid(xs, ys)
    a, b, c = (back[i][0] * x + back[i][1] * y + back[i][2] for i in range(3))
    with np.errstate(divide="ignore", invalid="ignore"):
        u, v = a / c, b / c
    wall, e = patch.wall, patch.eye
    rel = [wall.corner[i] - e[i] + wall.right[i] * u + wall.up[i] * v for i in range(3)]
    far = np.sqrt(rel[0] ** 2 + rel[1] ** 2 + rel[2] ** 2)
    off = np.sqrt(sum((rel[i] / far - patch.toward[i]) ** 2 for i in range(3)))
    c0, c1 = patch.chords()
    s = np.clip((off - c0) / max(1e-9, c1 - c0), 0.0, 1.0)
    return np.nan_to_num(level(patch.strength * (1.0 - s * s * (3.0 - 2.0 * s)), u, v))


# --- 6. eyes stay dark ------------------------------------------------------------------------------

@dataclass(frozen=True)
class _Lens:
    """What ``keyhole_spans`` needs to know about a projector."""

    proj: Projector
    v_origin: Vec
    v_axes: tuple[Vec, Vec, Vec]


def dark_spans(tile: Tile | Beam, eyes: Iterable[tuple[Vec, float]]) -> list[tuple[int, float, float]]:
    """``(row, from, to)``: every pixel whose light would pass within a radius of an eye.

    For the narrow projector give the mirrored tile. A flat mirror changes nothing in the sum.
    """
    if isinstance(tile, Beam):
        return cone_spans(tile, eyes)
    lens = _Lens(Projector(width=tile.width, height=tile.height, fov_h=tile.fov_h, fov_v=tile.fov_v),
                 tile.origin, tile.axes)
    return list(keyhole_spans(lens, list(eyes)))  # type: ignore[arg-type]


# --- all of it, once a frame ------------------------------------------------------------------------

@dataclass(frozen=True)
class FoveatedRig:
    """Two projectors, one of them looking into a mirror, and a wall."""

    wall: Wall
    wide: Tile | Beam
    narrow: Tile | Beam  # as it stands, before the mirror
    mirror: SteeringMirror
    wide_lumens: float
    narrow_lumens: float
    tint: tuple[float, float, float] = (1.0, 1.0, 1.0)  # share of its red, green and blue that makes both whites alike


@dataclass
class FoveatedFrame:
    """Everything one frame sends out, and why."""

    wide: Raster
    narrow: Raster
    order: tuple[float, float]  # mirror angles asked for
    glass: tuple[float, float]  # mirror angles the pictures were drawn for
    patch: Patch
    seen: Tile | Beam  # the narrow projector as it appears in the glass
    aim: Aim | None
    gain: float  # the largest share of its light the narrow projector needs to match the wide one; over 1: too dim
    window: Window | None = None  # where the glass has to stay while this picture is up; only with a ``watch``


@dataclass
class FoveatedRenderer:
    """Draws both pictures so that on the wall they look like one."""

    rig: FoveatedRig
    scene: VirtualScene
    core: float = math.radians(4.0)  # sharp radius with a perfect tracker and still eyes
    feather: float = math.radians(3.0)
    late: float = 0.045  # s from the eyes to the light
    lag: float = 0.020  # s from drawing a picture to its light; the glass moves on meanwhile
    hold: float = 1 / 60  # s one picture stays up
    highlight: float = 1.0  # how much brighter than its surroundings the middle may be
    rest: float = 0.0  # rad, as seen: the glass stays where it is until the aim has gone further than this from what
    # the glass was turned to. The patch still goes with the aim, inside the narrow picture
    backend: str | None = None
    wide_size: tuple[int, int] | None = None  # draw smaller than the projectors, for tests
    narrow_size: tuple[int, int] | None = None
    watch: Watch | None = None  # what the safety circuit that looks after the mirror can do, if there is one
    drive: MirrorDrive = field(init=False)
    _shown: tuple[float, tuple[float, float]] | None = None
    _turned_to: Vec | None = None  # a place on the wall
    _windows: deque[tuple[float, Window]] = field(default_factory=lambda: deque(maxlen=16))  # until when each counts

    def __post_init__(self) -> None:
        self.drive = MirrorDrive(self.rig.mirror)

    def _sized(self, tile: Tile | Beam, size: tuple[int, int] | None) -> Tile | Beam:
        if size is None:
            return tile
        return tile.scaled(*size) if isinstance(tile, Beam) else replace(tile, width=size[0], height=size[1])

    def match(self, seen: Tile | Beam) -> Need:
        """Share of its light the narrow projector needs, spot by spot, to equal the wide one."""
        return Need(light_of(self.rig.wide, self.rig.wide_lumens, self.rig.wall),
                    light_of(seen, self.rig.narrow_lumens, self.rig.wall))

    def frame(self, now: float, eye: Vec, aim: Aim | None, eyes: Sequence[tuple[Vec, float]] = (),
              glass: tuple[float, float] | None = None, blank: bool = False,
              then: tuple[float, float] | None = None) -> FoveatedFrame:
        """Both pictures for time ``now``.

        ``glass`` is where the mirror will be when the light leaves, by its own sensors, and ``then`` where it will be
        when the next picture replaces this one. Without them the drive's model says so. ``blank`` leaves the wide
        picture black.
        """
        rig, wall = self.rig, self.rig.wall
        narrow, wide = self._sized(rig.narrow, self.narrow_size), self._sized(rig.wide, self.wide_size)
        order = self.drive.goal
        toward = unit(sub(wall.point(0.5 * wall.width, 0.5 * wall.height), eye))
        if aim is not None:
            toward = unit(sub(aim.at, eye))
            if self._turned_to is None or angle_between(toward, sub(self._turned_to, eye)) > self.rest:
                self._turned_to = drawn_at(wall, eye, aim.at)
            order = rig.mirror.within(*rig.mirror.aim(narrow, self._turned_to))
            self.drive.send(now, *order, self._wait(now, order))
        if glass is None:
            glass, next_glass = self.drive.at(now + self.lag), self.drive.at(now + self.lag + self.hold)
        else:
            before = self._shown or (now - self.hold, glass)
            k = self.hold / max(1e-4, now - before[0])
            next_glass = (glass[0] + k * (glass[0] - before[1][0]), glass[1] + k * (glass[1] - before[1][1]))
        next_glass = then or next_glass
        self._shown = (now, glass)
        seen = rig.mirror.mirrored(narrow, *glass)
        patch = Patch(wall, eye, toward, 0.0, self.feather, 0.0)
        gain, needed, shape = 0.0, self.match(seen), corners_of(seen, wall)
        if aim is not None and shape is not None:
            slip = self._slip(eye, seen, rig.mirror.mirrored(narrow, *next_glass))
            patch = replace(patch, core=grown(self.core, aim, self.late),
                            strength=steadiness(slip, self.feather)).fitted(shape)
        window = None
        if self.watch is not None:
            window = window_for(self.drive.at, now + self.lag, now + self.lag + self.hold, self.watch)
            free = self._free(narrow, window, eyes)
            if free is None:  # somebody is in its light, or could be. The wide picture is whole again without it
                patch = replace(patch, strength=0.0)
            window = free or window
            self._windows.append((now + self.lag + self.hold, window))
        if patch.strength > 0.0:
            # The most the narrow one is asked for, over the wall the patch covers.
            gain = max(needed(u, v) for u, v in self._rim(patch, shape or []))
            if gain * patch.strength > 1.0:  # it is the dimmer one, so it carries only part of the light
                patch = replace(patch, strength=1.0 / gain)
        far, near = (empty(p.width, p.height, self.backend) for p in (wide, narrow))
        if not blank:
            self.scene.draw(far, wall, eye, onto(wide, wall), self.backend)
        if patch.strength > 0.0:
            self.scene.draw(near, wall, eye, onto(seen, wall), self.backend, patch.outline())
            boost = max(1.0, min(self.highlight, 1.0 / (gain * patch.strength)))
            dim(near, soft_mask(patch, seen, replace(needed, boost=boost), self.backend), self.backend)
            colour(near, rig.tint)
            dim(far, soft_mask(patch, wide, backend=self.backend), self.backend)
        big, small = finished(far), finished(near)  # and nothing but the switching off comes after this
        darken(big, dark_spans(wide, eyes))
        # An eye must stay dark wherever the glass sends the light while this picture is up. A window sees to that.
        if patch.strength > 0.0 and self.watch is None:
            half = 0.5 * (glass[0] + next_glass[0]), 0.5 * (glass[1] + next_glass[1])
            for angles in dict.fromkeys((glass, half, next_glass)):
                darken(small, dark_spans(rig.mirror.mirrored(narrow, *angles), eyes))
        return FoveatedFrame(big, small, order, glass, patch, seen, aim, gain, window)

    def _wait(self, now: float, order: tuple[float, float]) -> float:
        """s until a watched glass may leave for ``order``. At once, if every picture on its way is good for that place
        too. Otherwise when this one, which is, has arrived and the safety circuit has heard of it."""
        if self.watch is None:
            return 0.0
        margin = self.watch.margin
        room = [Window(w.at, (w.half[0] - margin, w.half[1] - margin)) for until, w in self._windows if until >= now]
        if room and all(w.holds(place) for w in room for place in (order, self.drive.at(now), self.drive.goal)):
            return 0.0
        return self.lag + self.watch.wait

    def _free(self, narrow: Tile | Beam, window: Window, eyes: Sequence[tuple[Vec, float]]) -> Window | None:
        """``window``, made as wide as the eyes in the room allow. None if even as it is somebody is too near."""
        assert self.watch is not None
        mirror = self.rig.mirror
        seen = mirror.mirrored(narrow, *window.at)
        beam = seen if isinstance(seen, Beam) else Beam.from_tile(seen)
        w, h = float(beam.width), float(beam.height)
        corners = [beam.ray(x, y) for x, y in ((0.0, 0.0), (w, 0.0), (w, h), (0.0, h))]
        free = clearance(corners, beam.origin, eyes, mirror.pivot, mirror.offset)
        return widest(window, free, self.watch, mirror.skew)

    def _slip(self, eye: Vec, now: Tile | Beam, then: Tile | Beam) -> float:
        """How far the middle of the narrow picture slides between two settings, as seen."""
        a, b = (self.rig.wall.meet(t.origin, ahead_of(t)) for t in (now, then))
        return angle_between(sub(a, eye), sub(b, eye)) if a and b else math.pi

    def _rim(self, patch: Patch, shape: Sequence[Point]) -> list[Point]:
        """The middle of the patch and the narrow picture's corners pulled in to the patch's edge."""
        spot = self.rig.wall.meet(patch.eye, patch.toward)
        if spot is None:
            return list(shape)
        middle = self.rig.wall.coordinates(spot)
        span = dist(spot, patch.eye) * math.tan(patch.core + patch.feather)
        out = [middle]
        for c in shape:
            far = math.dist(c, middle)
            k = min(1.0, span / far) if far else 0.0
            out.append((middle[0] + k * (c[0] - middle[0]), middle[1] + k * (c[1] - middle[1])))
        return out

    def wall_light(self, frame: FoveatedFrame, spots: Iterable[Point]) -> list[tuple[float, float, float]]:
        """Light at spots on the wall, both pictures added, as a share of the wide projector's white there."""
        wall = self.rig.wall
        wide = self._sized(self.rig.wide, self.wide_size)
        full = light_of(wide, self.rig.wide_lumens, wall)
        # ``tint`` holds back the colours of which the narrow projector has more.
        pairs = ((frame.wide, onto(wide, wall), full, (1.0, 1.0, 1.0)),
                 (frame.narrow, onto(frame.seen, wall), light_of(frame.seen, self.rig.narrow_lumens, wall),
                  self.rig.tint))
        out = []
        for u, v in spots:
            total = [0.0, 0.0, 0.0]
            for picture, h, lit, own in pairs:
                p = apply(h, (u, v)) if weight(h, (u, v)) > 0.0 else None
                if p is not None and 0.0 <= p[0] < picture.width and 0.0 <= p[1] < picture.height:
                    share = lit.lux(u, v) / full.lux(u, v)
                    for c, n in enumerate(picture.pixel(int(p[0]), int(p[1]))):
                        total[c] += share * light(n) / own[c]
            out.append((total[0], total[1], total[2]))
        return out
