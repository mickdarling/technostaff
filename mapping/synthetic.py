"""A made-up room behind the real interfaces: a projector that lights it and a camera that looks at it.

``FakeScreen`` and ``FakeCamera`` stand in for the hardware in the tests and in
``python -m demos.living_room_demo simulate``. The calibration code cannot tell the difference.

``WallCamera`` is for two projectors and a mirror. It sees one flat wall and nothing else, and it needs numpy: that
measurement takes some two hundred photographs.
"""

from __future__ import annotations

import math
import random
from collections.abc import Callable, Sequence
from dataclasses import dataclass, field
from typing import Any

from sim.parallax import Wall
from sim.vec import Vec, add, cross, dist, dot, scale, sub, unit

from .foveated_renderer import Pane, SteeringMirror, ahead_of
from .lens import Beam, View
from .raster import Raster, light, np, number

LIGHT = tuple(light(n) for n in range(256))


@dataclass(frozen=True)
class Surface:
    """A rectangle in the room. ``reflects`` is the share of light it sends back."""

    place: Wall
    reflects: float = 0.7

    def hit(self, origin: Vec, ray: Vec) -> float | None:
        """Distance along a unit ray, or None."""
        spot = self.place.meet(origin, ray)
        if spot is None:
            return None
        u, v = self.place.coordinates(spot)
        inside = 0.0 <= u <= self.place.width and 0.0 <= v <= self.place.height
        return dist(origin, spot) if inside else None


@dataclass
class FakeRoom:
    """Light from the projector and from a lamp, and nothing else. It bounces once."""

    surfaces: Sequence[Surface]
    beam: Beam
    lamp: float = 0.02  # the rest of the room's light, as a share of the projector's white at 2 m

    def first(self, origin: Vec, ray: Vec) -> tuple[float, Surface] | None:
        hits = [(d, k) for k, s in enumerate(self.surfaces) if (d := s.hit(origin, ray)) is not None]
        if not hits:
            return None
        d, k = min(hits)
        return d, self.surfaces[k]

    def lit_by(self, spot: Vec, on: Surface) -> tuple[float, float, float] | None:
        """(projector pixel across, down, strength) of the light that lands there. None in shadow or outside."""
        p = self.beam.pixel(spot)
        if p is None or not (0.0 <= p[0] < self.beam.width and 0.0 <= p[1] < self.beam.height):
            return None
        away = sub(spot, self.beam.origin)
        far = dist(spot, self.beam.origin)
        first = self.first(self.beam.origin, unit(away))
        if first is None or first[0] < far - 1e-4:
            return None
        slant = -dot(unit(away), on.place.normal)
        return p[0], p[1], max(0.0, slant) * 4.0 / (far * far)


@dataclass
class FakeScreen:
    """Remembers what it was told to show, and when. It appears ``lag`` seconds later."""

    width: int
    height: int
    clock: Callable[[], float]
    lag: float = 0.0
    shown: list[tuple[float, Raster]] = field(default_factory=list)

    def show(self, picture: Raster) -> None:
        self.shown.append((self.clock() + self.lag, picture))
        del self.shown[:-4]

    def at(self, t: float) -> Raster | None:
        return next((p for when, p in reversed(self.shown) if when <= t), None)


class FakeCamera:
    """Photographs a ``FakeRoom``. Each pixel takes four looks at the picture on the wall.

    A picture of another size than the projector's is stretched over it, as a window does.
    """

    def __init__(self, room: FakeRoom, view: View, screen: FakeScreen, clock: Callable[[], float],
                 exposure: float = 0.55, noise: float = 0.004, lag: float = 0.0, seed: int = 0):
        self.view, self.screen, self.clock, self.lag = view, screen, clock, lag
        self.noise, self.rng = noise, random.Random(seed)
        self.size = room.beam.width, room.beam.height
        self.taps: list[tuple[list[tuple[int, int]], float, float]] = []  # projector pixels, gain, lamp light
        for y in range(view.lens.height):
            for x in range(view.lens.width):
                pixels, gain, ambient = [], 0.0, 0.0
                for a, b in ((0.25, 0.25), (0.75, 0.25), (0.25, 0.75), (0.75, 0.75)):
                    ray = view.ray((x + a, y + b))
                    hit = room.first(view.origin, ray)
                    if hit is None:
                        continue
                    ambient += 0.25 * exposure * room.lamp * hit[1].reflects / 0.7
                    lit = room.lit_by(add(view.origin, scale(ray, hit[0])), hit[1])
                    if lit is not None:
                        pixels.append((int(lit[0]), int(lit[1])))
                        gain += 0.25 * exposure * lit[2] * hit[1].reflects / 0.7
                self.taps.append((pixels, gain, ambient))

    def read(self) -> tuple[float, Raster]:
        now = self.clock()
        picture = self.screen.at(now - self.lag)
        out = Raster(self.view.lens.width, self.view.lens.height)
        a, b = (picture.width, picture.height) if picture is not None else (0, 0)
        wide, high = self.size
        for k, (pixels, gain, ambient) in enumerate(self.taps):
            for c in range(3):
                total = ambient
                if picture is not None and pixels:
                    d = picture.data
                    total += gain * sum(LIGHT[d[3 * (y * b // high * a + x * a // wide) + c]]
                                        for x, y in pixels) / len(pixels)
                total += self.rng.gauss(0.0, self.noise) if self.noise else 0.0
                out.data[3 * k + c] = round(number(total))
        return now, out


# --- two projectors on one wall ----------------------------------------------------------------------------------

@dataclass
class Shining:
    """A projector that lights the wall, as the wall sees it: behind the glass, if there is a mirror."""

    screen: FakeScreen
    beam: Callable[[], Beam]
    lumens: float
    colour: tuple[float, float, float] = (1.0, 1.0, 1.0)  # what is left of its red, green and blue
    falloff: float = 0.0  # share of the light missing in the picture's corners
    black: float = 0.0  # how much of white its black still is
    glass: Callable[[], tuple[Vec, Vec, Vec, Vec]] | None = None  # the mirror it comes from: SteeringMirror.glass
    pane: Pane = Pane(9.0, 9.0)  # and that mirror's edges


@dataclass
class FakeMirror:
    """Two servos. They go to the nearest step they can feel, and stand anywhere within half a step of it."""

    step: float = 0.0
    seed: int = 0
    flipped: tuple[int, int] = (1, 1)  # -1: this motor turns the other way round
    angles: tuple[float, float] = (0.0, 0.0)  # where the glass really is
    turns: int = 0

    def __post_init__(self) -> None:
        self.rng = random.Random(self.seed)

    def turn(self, yaw: float, pitch: float) -> tuple[float, float]:
        self.turns += 1
        felt = [round(a / self.step) * self.step if self.step else a for a in (yaw, pitch)]
        real = [s * (a + self.rng.uniform(-0.5, 0.5) * self.step) for s, a in zip(self.flipped, felt)]
        self.angles = real[0], real[1]
        return felt[0], felt[1]


class WallCamera:
    """Photographs a flat wall in the light of several projectors. Four looks for each pixel."""

    def __init__(self, view: View, wall: Wall, lights: Sequence[Shining], clock: Callable[[], float],
                 exposure: float = 0.004, noise: float = 0.004, lag: float = 0.0, curve: float = 2.2,
                 lamp: float = 5.0, seed: int = 0):
        if np is None:
            raise ValueError("this needs numpy: python -m pip install -r mapping/requirements-live.txt")
        self.view, self.wall, self.lights, self.clock = view, wall, lights, clock
        self.exposure, self.noise, self.lag, self.curve = exposure, noise, lag, curve  # exposure: numbers per lux
        self.lamp, self.rng = lamp, np.random.default_rng(seed)
        n = view.lens
        xs, ys = np.meshgrid((np.arange(2 * n.width) + 0.5) / 2.0, (np.arange(2 * n.height) + 0.5) / 2.0)
        a, b = (xs - n.cx) / n.fx, (ys - n.cy) / n.fy
        x, y = a, b
        for _ in range(12):
            r2 = x * x + y * y
            bow = 1.0 + r2 * (n.k1 + r2 * n.k2)
            x, y = a / bow, b / bow
        axes = np.array(view.axes)
        rays = x[..., None] * axes[0] + y[..., None] * axes[1] + axes[2]
        toward = rays @ np.array(wall.normal)
        far = dot(sub(wall.corner, view.origin), wall.normal) / toward
        spots = np.array(view.origin) + far[..., None] * rays - np.array(wall.corner)
        self.u, self.v = spots @ np.array(wall.right), spots @ np.array(wall.up)
        self._known: dict[int, tuple[Beam, Any, Any, Any, Any]] = {}  # for each light, where it last fell
        self.there = (far > 0.0) & (self.u >= 0.0) & (self.u <= wall.width) & (self.v >= 0.0) & (self.v <= wall.height)

    def read(self) -> tuple[float, Raster]:
        now = self.clock()
        total = np.full((self.u.size, 3), self.lamp, np.float32)
        for k, s in enumerate(self.lights):
            picture = s.screen.at(now - self.lag)
            if picture is not None:
                where, light = self._light(k, s, picture)
                total[where] += light
        h, w = self.u.shape
        total = total.reshape(h, w, 3) * (self.there[..., None] * np.float32(self.exposure))
        rows = total[::2] + total[1::2]
        seen = 0.25 * (rows[:, ::2] + rows[:, 1::2])
        seen += self.rng.normal(0.0, self.noise, seen.shape)
        out = 255.0 * np.clip(seen, 0.0, 1.0) ** (1.0 / self.curve)
        return now, Raster(w // 2, h // 2, bytearray(np.rint(out).astype(np.uint8).tobytes()))

    def _light(self, k: int, s: Shining, picture: Raster) -> tuple[Any, Any]:
        """Which looks it falls on, and how much light of each colour."""
        beam = s.beam()
        if k not in self._known or self._known[k][0] != beam:
            self._known[k] = (beam, *self._falls(s, beam))
        _, where, x, y, lux = self._known[k]
        shown = picture.view[(y * picture.height).astype(int), (x * picture.width).astype(int)]
        table = (s.black + (1.0 - s.black) * np.array(LIGHT)).astype(np.float32)
        return where, lux[:, None] * table[shown] * np.array(s.colour, np.float32)

    def _falls(self, s: Shining, beam: Beam) -> tuple[Any, Any, Any, Any]:
        """The looks it reaches, which part of the picture lights each, 0 to 1 across and down, and lux of white."""
        m = np.array(beam.wall_to_pixel(self.wall))
        w = m[2, 0] * self.u + m[2, 1] * self.v + m[2, 2]
        safe = np.where(w > 1e-9, w, math.inf)
        x = (m[0, 0] * self.u + m[0, 1] * self.v + m[0, 2]) / safe / beam.width
        y = (m[1, 0] * self.u + m[1, 1] * self.v + m[1, 2]) / safe / beam.height
        lit = (w > 1e-9) & (x >= 0.0) & (x < 1.0) & (y >= 0.0) & (y < 1.0)
        where = np.flatnonzero(lit & self._caught(s, beam) if s.glass else lit)
        x, y = x.ravel()[where], y.ravel()[where]
        lux = s.lumens / (beam.width * beam.height) * abs(np.linalg.det(m)) / w.ravel()[where] ** 3
        if s.falloff:
            lux = lux * (1.0 - s.falloff * 2.0 * ((x - 0.5) ** 2 + (y - 0.5) ** 2))
        return where, x, y, lux.astype(np.float32)

    def _caught(self, s: Shining, beam: Beam) -> Any:
        """Which looks the glass reaches. Light that misses it goes elsewhere."""
        assert s.glass is not None
        face, n, side, along = s.glass()
        ways = [(dot(sub(self.wall.corner, beam.origin), a) + dot(self.wall.right, a) * self.u
                 + dot(self.wall.up, a) * self.v) for a in (n, side, along)]  # from the lens to every look
        start = sub(beam.origin, face)
        share = -dot(start, n) / ways[0]
        across, up = (dot(start, a) + share * w for a, w in ((side, ways[1]), (along, ways[2])))
        return s.pane.holds(across, up)


def knocked(view: View, by: float, turn: float, rng: random.Random) -> View:
    """Moved by ``by`` metres and turned by ``turn``, each in some direction or other."""
    a = scale(_anywhere(rng), turn)
    size = math.sqrt(dot(a, a)) or 1.0
    axis = scale(a, 1.0 / size)

    def turned(x: Vec) -> Vec:
        along = scale(axis, dot(axis, x) * (1.0 - math.cos(size)))
        return add(add(scale(x, math.cos(size)), scale(cross(axis, x), math.sin(size))), along)

    r, d, f = (turned(x) for x in view.axes)
    return View(view.lens, add(view.origin, scale(_anywhere(rng), by)), (r, d, f))


def centred(view: View, mirror: SteeringMirror, rng: random.Random, within: float = 0.003) -> View:
    """Moved until its light falls on the middle of the steered glass, as well as somebody can see it there."""
    face, _, side, along = mirror.glass(0.0, 0.0)
    spot = add(face, add(scale(side, rng.uniform(-within, within)), scale(along, rng.uniform(-within, within))))
    ray, off = ahead_of(Beam.from_view(view)), sub(spot, view.origin)
    return View(view.lens, add(view.origin, sub(off, scale(ray, dot(off, ray)))), view.axes)


def _anywhere(rng: random.Random) -> Vec:
    return unit((rng.gauss(0.0, 1.0), rng.gauss(0.0, 1.0), rng.gauss(0.0, 1.0)))
