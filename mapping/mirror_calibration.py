"""Two projectors and a mirror become one picture: where is the second one, and how do the mirror's axes run?

A tape measure is far too coarse for this. 3 mm on the wall already show as a seam. So the second projector shows
dots, the mirror turns a dozen ways, and a camera says where on the wall the dots land each time.

1. ``Dots``         fifteen numbered dots in six pictures
2. ``read_dots``    finds and names them in the camera's pictures
3. ``fit``          one projector and one mirror that explain every dot at every setting
4. ``calibrate``    the whole routine, with settings that were kept back to check the answer
5. ``match_light``  how much of its light the second projector needs to look like the first, colour by colour

The camera need not be exact, and it does not have to stand anywhere special. ``Through`` reads its pixels by way of
the first projector's stripes. So the two pictures are laid on each other, and not on a drawing of the room.

If the answer cannot be trusted, ``remarks`` says why.
"""

from __future__ import annotations

import math
import statistics
import time
from collections.abc import Callable, Sequence
from dataclasses import dataclass, replace
from functools import lru_cache
from typing import Protocol

from sim.parallax import Tile, Wall
from sim.solve import levenberg_marquardt
from sim.vec import Vec, add, cross, dot, rotation, scale, unit
from sim.vec import matvec as turned

from .foveated_renderer import FoveatedRig, SteeringMirror, light_of, onto
from .homography import Matrix, Point, apply, invert, weight
from .lens import Beam, View
from .raster import Raster, number
from .structured_light_live import LIGHT, Eye, Grey, Match, Screen, capture, lit_at

# --- 1. what the second projector shows -------------------------------------------------------------------------

# Dots as shares of the picture's height and width. They stand on a corner like the steered glass, because light in the
# picture's own corners misses it.
LAYOUT = ((0.12, (0.35, 0.65)), (0.31, (0.2, 0.5, 0.8)), (0.5, (0.08, 0.29, 0.5, 0.71, 0.92)), (0.69, (0.2, 0.5, 0.8)),
          (0.88, (0.35, 0.65)))


@dataclass(frozen=True)
class Dots:
    """Fifteen dots. Picture ``bit k`` shows those whose number has that bit, so that each dot spells its number."""

    width: int
    height: int
    size: float = 0.018  # radius, as a share of the picture's width

    @property
    def bits(self) -> int:
        return sum(len(across) for _, across in LAYOUT).bit_length()

    @property
    def names(self) -> list[str]:
        return ["black", "all", *(f"bit {k}" for k in range(self.bits))]

    @property
    def radius(self) -> float:
        return self.size * self.width

    def places(self) -> dict[int, Point]:
        """Every dot's number, from 1, and its middle in projector pixels."""
        spots = [(x, y) for y, across in LAYOUT for x in across]
        return {n: (float(round(x * self.width)), float(round(y * self.height))) for n, (x, y) in enumerate(spots, 1)}

    def picture(self, name: str) -> Raster:
        out, r = Raster(self.width, self.height), self.radius
        for n, (x, y) in self.places().items():
            if name == "all" or (name[:3] == "bit" and n >> int(name[4:]) & 1):
                for row in range(math.floor(y - r), math.ceil(y + r)):
                    half = math.sqrt(max(0.0, r * r - (row + 0.5 - y) ** 2))
                    first = round(x - half)
                    out.fill(first, row, round(x + half) - first, 1, (255, 255, 255))
        return out


# --- 2. what the camera sees of it ---------------------------------------------------------------------------------

def read_dots(dots: Dots, pictures: dict[str, Grey], faint: float = 0.02) -> list[tuple[Point, Point]]:
    """(projector pixel, camera pixel) of the middle of every dot that is seen whole and spells its number."""
    dark, bright = pictures["black"], pictures["all"]
    w, h = bright.width, bright.height
    gain = {k: LIGHT[a] - LIGHT[b] for k, (a, b) in enumerate(zip(bright.data, dark.data)) if a > b}
    top = max(gain.values(), default=0.0)
    if top < faint:
        return []
    core = {k for k, g in gain.items() if g > 0.3 * top}
    blobs = []
    while core:
        blob, border = [], [core.pop()]
        while border:
            k = border.pop()
            blob.append(k)
            x = k % w
            for n, there in ((k - 1, x > 0), (k + 1, x < w - 1), (k - w, True), (k + w, True)):
                if there and n in core:
                    core.remove(n)
                    border.append(n)
        blobs.append(blob)
    blobs = [b for b in blobs if len(b) >= 9]
    if not blobs:
        return []
    usual = statistics.median(len(b) for b in blobs)
    places, seen = dots.places(), set()
    out: dict[int, Point] = {}
    for blob in blobs:
        xs, ys = [k % w for k in blob], [k // w for k in blob]
        x0, x1, y0, y1 = min(xs) - 2, max(xs) + 2, min(ys) - 2, max(ys) + 2
        if not 0.4 * usual < len(blob) < 2.5 * usual or x0 < 0 or y0 < 0 or x1 >= w or y1 >= h:
            continue  # cut off, run together, or something else that lit up
        level = [sum(LIGHT[pictures[f"bit {b}"].data[k]] - LIGHT[dark.data[k]] for k in blob) for b in range(dots.bits)]
        full = sum(gain[k] for k in blob)
        if any(0.25 * full < v < 0.75 * full for v in level):
            continue  # neither on nor off
        name = sum(1 << b for b, v in enumerate(level) if v > 0.5 * full)
        parts = [(gain.get(y * w + x, 0.0), x, y) for y in range(y0, y1 + 1) for x in range(x0, x1 + 1)]
        total = sum(g for g, _, _ in parts)
        middle = sum(g * (x + 0.5) for g, x, _ in parts) / total, sum(g * (y + 0.5) for g, _, y in parts) / total
        if name in seen:
            out.pop(name, None)  # two dots of one name: neither is to be trusted
        elif name in places:
            out[name] = middle
        seen.add(name)
    return [(places[n], out[n]) for n in sorted(out)]


class Through:
    """Camera pixels to metres on the wall and back, by way of the first projector's stripes.

    ``matches`` come from ``decode``, with the camera where it stands now. ``to_pixel`` is the first projector's own
    matrix. A webcam bends straight lines by some millimetres. Both projectors' light is bent alike, so it cancels.
    """

    def __init__(self, matches: Sequence[Match], to_pixel: Matrix):
        self.to_pixel, self.to_wall = to_pixel, invert(to_pixel)
        self._seen = _Near(matches)
        self._shown = _Near([Match(m.lit, m.at, m.contrast) for m in matches])

    def wall(self, p: Point) -> Point | None:
        """Metres on the wall. None beside the first projector's picture."""
        lit = self._seen.at(p)
        return apply(self.to_wall, lit) if lit else None

    def pixel(self, spot: Point) -> Point | None:
        """The camera pixel that sees this spot."""
        lit = apply(self.to_pixel, spot) if weight(self.to_pixel, spot) > 0.0 else None
        return self._shown.at(lit) if lit else None


class _Near:
    """``lit_at`` for many places: sorted into boxes first, so that it need not look through all matches each time."""

    def __init__(self, matches: Sequence[Match]):
        xs, ys = [m.at[0] for m in matches] or [0.0], [m.at[1] for m in matches] or [0.0]
        area = max(1.0, (max(xs) - min(xs)) * (max(ys) - min(ys)))
        self.size = math.sqrt(150.0 * area / max(1, len(matches)))  # some 150 matches to a box
        self.boxes: dict[tuple[int, int], list[Match]] = {}
        for m in matches:
            self.boxes.setdefault(self._box(m.at), []).append(m)

    def _box(self, p: Point) -> tuple[int, int]:
        return math.floor(p[0] / self.size), math.floor(p[1] / self.size)

    def at(self, p: Point) -> Point | None:
        i, j = self._box(p)
        near = [m for a in (i - 1, i, i + 1) for b in (j - 1, j, j + 1) for m in self.boxes.get((a, b), ())]
        try:
            return lit_at(near, p)
        except ValueError:
            return None


# --- 3. one projector and one mirror for all of it ------------------------------------------------------------------

@dataclass(frozen=True)
class Reading:
    """The mirror at one setting: which projector pixel lit which spot on the wall, in metres."""

    yaw: float
    pitch: float
    spots: tuple[tuple[Point, Point], ...]


# How far each starting value may well be off, one sigma. Tape, level and data sheet.
DOUBTS = (("the second projector's place", "m", 3, 0.015), ("the second projector's direction", "rad", 3, 0.05),
          ("its zoom", "", 1, 0.03), ("its lens shift", "widths", 2, 0.02), ("the mirror's place", "m", 3, 0.010),
          ("the mirror's outer axis", "rad", 2, 0.04), ("the glass's direction at rest", "rad", 2, 0.05),
          ("the glass's distance from the axes", "m", 1, 0.003), ("the inner axis", "rad", 2, 0.015))
SIGMAS = tuple(s for _, _, n, s in DOUBTS for _ in range(n))
SPOT = 1e-3  # m, one sigma of a dot's place on the wall
STRAY = 5e-3  # m
GOOD, POOR = 2e-3, 4e-3  # m


def _across(axis: Vec) -> tuple[Vec, Vec]:
    """Two directions square to ``axis`` and to each other."""
    side = min(((1.0, 0.0, 0.0), (0.0, 1.0, 0.0), (0.0, 0.0, 1.0)), key=lambda e: abs(dot(e, axis)))
    a = unit(cross(axis, side))
    return a, cross(axis, a)


def changed(view: View, mirror: SteeringMirror, x: Sequence[float]) -> tuple[View, SteeringMirror]:
    """Both, moved by the nineteen numbers that ``DOUBTS`` lists."""
    turn = rotation((x[3], x[4], x[5]))
    n, k = view.lens, math.exp(x[6])
    lens = replace(n, fx=n.fx * k, fy=n.fy * k, cx=n.cx + x[7] * n.width, cy=n.cy + x[8] * n.width)
    a, b, c = (turned(turn, axis) for axis in view.axes)
    p, q = _across(unit(mirror.yaw_axis))
    r, s = _across(unit(mirror.rest))
    return (View(lens, add(view.origin, (x[0], x[1], x[2])), (a, b, c)),
            replace(mirror, pivot=add(mirror.pivot, (x[9], x[10], x[11])),
                    yaw_axis=unit(add(unit(mirror.yaw_axis), add(scale(p, x[12]), scale(q, x[13])))),
                    rest=unit(add(unit(mirror.rest), add(scale(r, x[14]), scale(s, x[15])))),
                    offset=mirror.offset + x[16], skew=(mirror.skew[0] + x[17], mirror.skew[1] + x[18])))


def lands(view: View, mirror: SteeringMirror, wall: Wall, yaw: float, pitch: float) -> Matrix:
    """Pixels of the second projector to metres on the wall, by way of the mirror."""
    return invert(mirror.mirrored(Beam.from_view(view), yaw, pitch).wall_to_pixel(wall))


@dataclass(frozen=True)
class MirrorFit:
    """What explains the dots best."""

    view: View  # the second projector as it stands
    mirror: SteeringMirror
    error: float  # m on the wall, root mean square of the dots that fit
    spots: int
    strays: float  # share of the dots that lie over ``STRAY`` off, such as one cut in half by a picture frame
    moved: dict[str, float]  # how far from its starting value, in sigmas of ``DOUBTS``

    @property
    def fits(self) -> bool:
        return self.error < GOOD and self.strays < 0.10

    def misses(self, wall: Wall, reading: Reading) -> list[float]:
        """Metres between where each dot was seen and where this says it should be."""
        to_wall = lands(self.view, self.mirror, wall, reading.yaw, reading.pitch)
        got = [(apply(to_wall, p), spot) for p, spot in reading.spots]
        return [math.dist(a, b) if a else math.inf for a, b in got]


def fit(view: View, mirror: SteeringMirror, wall: Wall, readings: Sequence[Reading], step: float = 0.0) -> MirrorFit:
    """Start from what was measured by hand, and move everything until the dots lie where they were seen.

    ``step`` is the smallest change of angle that the mirror's sensors notice. Within it every setting may differ
    from what they said, and those differences are found too, so that they do not bend everything else.
    """
    n = len(SIGMAS)
    if sum(len(r.spots) for r in readings) < 24 or len(readings) < 4:
        raise ValueError("too few dots were seen: at least four settings of the mirror and 24 dots are needed")
    slack = step / math.sqrt(12.0)  # one sigma of a rounding error

    @lru_cache(4)
    def stands(x: tuple[float, ...]) -> tuple[Beam, SteeringMirror]:
        v, m = changed(view, mirror, x)
        return Beam.from_view(v), m

    @lru_cache(8 * len(readings))  # most steps of the solver change one setting only
    def part(k: int, x: tuple[float, ...], dy: float, dp: float) -> list[float]:
        (beam, m), r, out = stands(x), readings[k], []
        to_wall = invert(m.mirrored(beam, r.yaw + dy, r.pitch + dp).wall_to_pixel(wall))
        for pixel, (u, w) in r.spots:
            got = apply(to_wall, pixel) or (u + 1.0, w + 1.0)
            out += [(got[0] - u) / SPOT, (got[1] - w) / SPOT]
        return out

    def miss(x: Sequence[float]) -> list[float]:
        shared, out = tuple(x[:n]), []
        for k in range(len(readings)):
            out += part(k, shared, *((x[n + 2 * k], x[n + 2 * k + 1]) if step else (0.0, 0.0)))
        return out

    sigmas = [*SIGMAS, *([slack] * (2 * len(readings)) if step else [])]
    x, _ = levenberg_marquardt(miss, [0.0] * len(sigmas), [1e-5] * len(sigmas), sigmas, cauchy=4.0, iterations=25,
                               tol=1e-6)
    off = miss(x)
    far = [SPOT * math.hypot(a, b) for a, b in zip(off[::2], off[1::2])]
    near = [d for d in far if d < STRAY]
    v, m = changed(view, mirror, x)
    moved, at = {}, 0
    for name, _, count, sigma in DOUBTS:
        moved[name] = max(abs(a) for a in x[at:at + count]) / sigma
        at += count
    error = math.sqrt(sum(d * d for d in near) / len(near)) if near else math.inf
    return MirrorFit(v, m, error, len(far), 1.0 - len(near) / len(far), moved)


# --- 4. the routine -------------------------------------------------------------------------------------------------

class Turner(Protocol):
    """The mirror's motors."""

    def turn(self, yaw: float, pitch: float) -> tuple[float, float]:
        """Go there, wait until the glass is still, and return where its sensors say it is."""
        ...


@dataclass(frozen=True)
class MirrorCalibration:
    fit: MirrorFit
    check: float  # m: 95 % of the dots at settings that the answer was not made from lie nearer
    settings: int
    remarks: list[str]  # why not to trust it. Empty: do

    @property
    def good(self) -> bool:
        return not self.remarks


def settings(view: View, mirror: SteeringMirror, wall: Wall, columns: int = 6, rows: int = 4, inset: float = 0.22
             ) -> tuple[list[tuple[float, float]], list[tuple[float, float]]]:
    """Mirror angles that spread the second picture over the wall, and three others to check the answer with."""
    beam = Beam.from_view(view)

    def toward(a: float, b: float) -> tuple[float, float]:
        u, v = (inset + (1.0 - 2.0 * inset) * k for k in (a, b))
        return mirror.within(*mirror.aim(beam, wall.point(u * wall.width, v * wall.height)))

    learn = []
    for j in range(rows):
        row = [toward(i / (columns - 1), j / (rows - 1)) for i in range(columns)]
        learn += row if j % 2 == 0 else row[::-1]  # there and back, so that the mirror never has far to go
    return learn, [toward(a, b) for a, b in ((0.17, 0.25), (0.5, 0.75), (0.83, 0.25))]


def calibrate(view: View, mirror: SteeringMirror, wall: Wall, screen: Screen, eye: Eye, turner: Turner,
              through: Through, step: float = 0.0, settle: float = 0.25, wait: Callable[[float], None] = time.sleep,
              progress: Callable[[str], None] | None = None) -> MirrorCalibration:
    """``view`` and ``mirror`` as measured with tape and level. The first projector must be black meanwhile."""
    dots = Dots(screen.width, screen.height)
    learn, test = settings(view, mirror, wall)
    readings = []
    for k, angles in enumerate([*learn, *test]):
        yaw, pitch = turner.turn(*angles)
        pictures = capture(dots, screen, eye, settle, 1, wait)
        found = [(p, spot) for p, q in read_dots(dots, pictures) if (spot := through.wall(q)) is not None]
        readings.append(Reading(yaw, pitch, tuple(found)))
        if progress:
            progress(f"setting {k + 1} of {len(learn) + len(test)}: {len(found)} dots")
    return judged(view, mirror, wall, readings, len(test), step)


def judged(view: View, mirror: SteeringMirror, wall: Wall, readings: Sequence[Reading], kept: int = 3,
           step: float = 0.0) -> MirrorCalibration:
    """The answer from all readings, and how far an answer without the last ``kept`` of them misses those."""
    seen = [r for r in readings if len(r.spots) >= 4]
    empty = len(readings) - len(seen)
    first = fit(view, mirror, wall, [r for r in readings[:-kept] if len(r.spots) >= 4], step)
    off = sorted(d for r in readings[-kept:] for d in first.misses(wall, r))
    worst = off[int(0.95 * (len(off) - 1))] if off else math.inf
    whole = fit(view, mirror, wall, seen, step)
    remarks = _remarks(whole, worst, empty, mirror, wall, step)
    if not whole.fits:
        for a, b, name in ((-1, 1, "outer"), (1, -1, "inner")):
            turned_back = [replace(r, yaw=a * r.yaw, pitch=b * r.pitch) for r in seen]
            if fit(view, mirror, wall, turned_back, step).fits:
                remarks.insert(0, f"the motor on the mirror's {name} axis turns the other way round: change its sign")
    return MirrorCalibration(whole, worst, len(seen), remarks)


def _remarks(got: MirrorFit, worst: float, empty: int, mirror: SteeringMirror, wall: Wall, step: float) -> list[str]:
    out = []
    # Half a step of the sensors, doubled by the glass, over the way from the mirror to the wall.
    away = dot(add(mirror.pivot, scale(wall.corner, -1.0)), wall.normal)
    allowed = POOR + step * away
    if empty > 3:
        out.append(f"{empty} settings of the mirror showed too few dots that could be read: is the wall lit by "
                   "something else, or does the camera not see all of it?")
    if not got.fits:
        out.append(f"the dots lie {1e3 * got.error:.1f} mm off on average, and {100 * got.strays:.0f} % of them far "
                   "off: something moved meanwhile, or the second projector straightens its picture by itself (switch "
                   "keystone off)")
    if worst > allowed:
        out.append("no dots were seen at the settings kept for checking" if worst == math.inf else
                   f"at settings kept for checking a dot lies {1e3 * worst:.1f} mm off, and {1e3 * allowed:.1f} was "
                   "allowed: did something move meanwhile?")
    out += [f"{name} is {far:.1f} times further from its measured value than expected: measure again, and look "
            "whether a motor turns the wrong way round" for name, far in got.moved.items() if far > 4.0]
    return out


# --- 5. brightness and colour -----------------------------------------------------------------------------------------

SHARES = (0.05, 0.12, 0.25, 0.4, 0.6, 0.8, 1.0)  # of its light, shown by the second projector one after another


@dataclass(frozen=True)
class LightMatch:
    """How to make the second projector's white look like the first one's, whatever the camera."""

    lumens: float  # of the second one, if the first one's data sheet is right
    tint: tuple[float, float, float]  # shares of its red, green and blue
    needed: float  # the share of its light that a spot asks for, half way down the list of all of them
    most: float  # and the spot that asks for most. Over 1: there the patch carries only part of the light
    uneven: float  # 95 % of the spots fit within this share

    def remarks(self) -> list[str]:
        out = []
        if self.needed > 1.0:
            out.append(f"the second projector is too dim: it would need {self.needed:.1f} times its light. A lighter "
                       "filter, or none, or turn the first one down")
        elif self.most < 0.4:
            out.append(f"the second projector needs only {100 * self.most:.0f} % of its light, so its black is "
                       "brighter than it need be: put a grey filter of density "
                       f"{math.log10(1.0 / self.most):.1f} before it")
        if self.uneven > 0.05:
            out.append(f"the light is uneven by {100 * self.uneven:.0f} %: the seam will show on a plain surface")
        return out


def match_light(wall: Wall, wide: Tile | Beam, lumens: float, got: MirrorFit, angles: Sequence[tuple[float, float]],
                screens: tuple[Screen, Screen], eye: Eye, turner: Turner, through: Through, settle: float = 0.25,
                wait: Callable[[float], None] = time.sleep) -> LightMatch:
    """Find for many spots which grey of the second projector looks as bright as the first one's white.

    ``screens`` are the first and the second projector. Only equal numbers of one camera pixel are compared, so the
    camera may turn light into numbers as it likes, and its lens may darken the corners. Its exposure must be held.
    """
    full, to_pixel = light_of(wide, lumens, wall), onto(wide, wall)
    ratios: tuple[list[float], ...] = ([], [], [])
    geometry: list[float] = []

    def shoot(first: float, second: float) -> Raster:
        for screen, share in zip(screens, (first, second)):
            screen.show(Raster(screen.width, screen.height, fill=[round(number(share))] * 3))
        wait(settle)
        return eye.read()[1]

    for a in angles:
        seen = got.mirror.mirrored(Beam.from_view(got.view), *turner.turn(*a))
        own, to_wall = light_of(seen, lumens, wall), invert(onto(seen, wall))
        white, greys = shoot(1.0, 0.0), [shoot(0.0, s) for s in SHARES]
        for p in _round_middle(seen):
            spot = apply(to_wall, p)
            lit = apply(to_pixel, spot) if spot and weight(to_pixel, spot) > 0.0 else None
            at = through.pixel(spot) if spot and lit and _inside(lit, wide, 0.02 * wide.width) else None
            if spot is None or at is None or not _inside(at, white, 3.0):
                continue
            want = full.lux(*spot) / own.lux(*spot)  # the share, were both equally strong
            levels = [_equal(_mean(white, at, c), [_mean(g, at, c) for g in greys]) for c in range(3)]
            if None not in levels:
                geometry.append(want)
                for c in range(3):
                    ratios[c].append((levels[c] or 0.0) / want)
    if len(geometry) < 10:
        raise ValueError("too few spots could be compared: is the camera's exposure held, and is white not burnt out?")
    each = [statistics.median(r) for r in ratios]  # the share of each colour that equals the first one's white
    off = sorted(abs(r / s - 1.0) for s, channel in zip(each, ratios) for r in channel)
    return LightMatch(lumens / max(each), (each[0] / max(each), each[1] / max(each), each[2] / max(each)),
                      max(each) * statistics.median(geometry), max(each) * max(geometry),
                      off[int(0.95 * (len(off) - 1))])


def _round_middle(of: Tile | Beam) -> list[Point]:
    """35 spots in the round part of the picture that the patch may use. Light beside it may miss the glass."""
    x, y, h = 0.5 * of.width, 0.5 * of.height, float(of.height)
    rings = ((0.0, 1), (0.14, 6), (0.28, 12), (0.42, 16))
    return [(x + r * h * math.cos(2.0 * math.pi * k / n), y + r * h * math.sin(2.0 * math.pi * k / n))
            for r, n in rings for k in range(n)]


def _inside(p: Point, of: Raster | Tile | Beam, rim: float) -> bool:
    return rim <= p[0] <= of.width - rim and rim <= p[1] <= of.height - rim


def _mean(picture: Raster, at: Point, c: int) -> float:
    x, y = int(at[0]), int(at[1])
    return sum(picture.pixel(x + i, y + j)[c] for i in (-2, -1, 0, 1, 2) for j in (-2, -1, 0, 1, 2)) / 25.0


BURNT = 250.0  # a camera's number from which on nobody knows how bright it was


def _equal(want: float, greys: Sequence[float]) -> float | None:
    """The share at which the second projector gives the number ``want``. A little beyond white it is carried on."""
    curve = [(number(s), g) for s, g in zip(SHARES, greys) if g < BURNT]  # nearly straight for most cameras
    if want >= BURNT or len(curve) < 2 or (want > curve[-1][1] and len(curve) < len(SHARES)):
        return None
    pairs = list(zip(curve, curve[1:]))
    (a, p), (b, q) = next((pair for pair in pairs if want <= pair[1][1]), pairs[-1])
    return max(0.0, (a + (want - p) * (b - a) / (q - p)) / 255.0) ** 2.2 if q - p > 1.0 else None


def paired(rig: FoveatedRig, got: MirrorFit, light: LightMatch | None = None) -> FoveatedRig:
    """``rig`` as measured, for ``FoveatedRenderer``."""
    new = replace(rig, narrow=Beam.from_view(got.view), mirror=got.mirror)
    return replace(new, narrow_lumens=light.lumens, tint=light.tint) if light else new
