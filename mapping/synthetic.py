"""A made-up room behind the real interfaces: a projector that lights it and a camera that looks at it.

``FakeScreen`` and ``FakeCamera`` stand in for the hardware in the tests and in
``python -m demos.living_room_demo simulate``. The calibration code cannot tell the difference.
"""

from __future__ import annotations

import random
from collections.abc import Callable, Sequence
from dataclasses import dataclass, field

from sim.parallax import Wall
from sim.vec import Vec, add, dist, dot, scale, sub, unit

from .lens import Beam, View
from .raster import Raster, light, number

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
