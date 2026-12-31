"""What a motion sensor inside the shaft feels when the staff is nudged, carried, set down, dropped or falls over.

An accelerometer cannot tell a lean from a push. Two effects make that worse in a staff, and both are in here:

- **It shakes:** the sensor sits 0.46 m above the point it rocks about, and moves to and fro. That adds to the lean. At
  2.2 Hz, the staff's own rhythm in its dock, a lean of 1 degree feels like 10.
- **It falls:** a staff that topples about its foot hurries after its own weight, and that takes away from the lean. At
  two thirds of the height, for a plain rod, the sensor would feel none at all. Ours falls like a pendulum of 1.3 m, so
  at 0.46 m the sensor feels 65% of the lean that there is.

A motion gives the true lean and what is felt: acceleration in g and turning in radians a second, both along the staff's
own axes. x is the way it leans, z points to the head.
"""
from __future__ import annotations

import math
from collections.abc import Callable
from dataclasses import dataclass

from .balance import DOCK, DOCK_FLOOR, DOCK_RIM, Body
from .stabilize import Sway

G = 9.81
AT = 0.455  # m above the staff's tip: the interlock board in its sled, docs/bom.csv
ROCKS = 2.2  # Hz, in the dock: sim/stabilize.py
DEG = math.pi / 180.0


@dataclass(frozen=True)
class Felt:
    lean: float  # rad, true
    force: tuple[float, float, float]  # g
    turning: tuple[float, float, float]  # rad/s


@dataclass(frozen=True)
class Motion:
    name: str
    dark: bool  # should the light go off?
    seconds: float
    at: Callable[[float], Felt]
    what: str = ""


def felt(lean: float, rate: float = 0.0, gain: float = 0.0, side: float = 0.0, up: float = 0.0, spin: float = 0.0,
         height: float = AT) -> Felt:
    """``side`` and ``up``: acceleration of the staff's tip, m/s2. ``gain``: of its leaning, rad/s2."""
    s, c = math.sin(lean), math.cos(lean)
    x = side * c - (up + G) * s + height * gain
    z = side * s + (up + G) * c - height * rate * rate
    return Felt(lean, (x / G, 0.0, z / G), (-spin * s, rate, spin * c))


def _path(step: Callable[[float, float, float], tuple[float, float, float]], lean: float, rate: float,
          seconds: float) -> Callable[[float], Felt]:
    """Follows ``step(t, lean, rate)``, which gives the gain and the tip's two accelerations, in steps of 0.2 ms."""
    dt, table = 2e-4, []
    for k in range(int(seconds / dt) + 2):
        gain, side, up = step(k * dt, lean, rate)
        if k % 5 == 0:  # one line for each millisecond
            table.append(felt(lean, rate, gain, side, up))
        rate += gain * dt
        lean += rate * dt
        if lean > math.pi / 2:  # on the floor
            lean, rate = math.pi / 2, 0.0
    return lambda t: table[min(max(int(1000 * t + 0.5), 0), len(table) - 1)]


def topples(body: Body = Body(), lean: float = 0.5 * DEG, rate: float = 0.0,
            seconds: float = 2.5) -> Callable[[float], Felt]:
    """About its foot, which stays where it is."""
    pull = body.topple / body.inertia
    return _path(lambda t, a, w: (pull * math.sin(a), 0.0, 0.0), lean, rate, seconds)


def slides(body: Body = Body(), lean: float = 3.0 * DEG, seconds: float = 2.5) -> Callable[[float], Felt]:
    """Its foot slips away on a floor without friction: the middle of its weight goes straight down."""
    m, c, i = body.mass, body.cg, body.inertia_cg

    def step(t: float, a: float, w: float) -> tuple[float, float, float]:
        s, k = math.sin(a), math.cos(a)
        gain = (m * G * c * s - m * c * c * w * w * s * k) / (i + m * c * c * s * s)
        return gain, -c * (gain * k - w * w * s), 0.0

    return _path(step, lean, 0.0, seconds)


def with_dock(body: Body = Body(), rate: float = 1.2, seconds: float = 2.5) -> Callable[[float], Felt]:
    """Pushed so hard that the dock comes along, over its rim."""
    kg, up = DOCK
    parts = [(m, z + DOCK_FLOOR) for m, z, _ in body.parts] + [(kg, up + DOCK_FLOOR)]
    about = sum(m * (z * z + DOCK_RIM**2) for m, z in parts)

    def step(t: float, a: float, w: float) -> tuple[float, float, float]:
        s, k = math.sin(a), math.cos(a)
        gain = sum(m * G * (z * s - DOCK_RIM * k) for m, z in parts) / about
        if a <= 0.0 and w <= 0.0:
            return 0.0, 0.0, 0.0
        # the tip sits DOCK_RIM behind the edge and DOCK_FLOOR above it
        x, z = -DOCK_RIM * k + DOCK_FLOOR * s, DOCK_RIM * s + DOCK_FLOOR * k
        return gain, gain * z - w * w * x, -gain * x - w * w * z

    return _path(step, 1e-4, rate, seconds)


def _rocks(peak: float, hz: float, loss: float) -> Callable[[float], Felt]:
    """A push that lasts no time, then a rocking that dies away."""
    w = 2 * math.pi * hz

    def at(t: float) -> Felt:
        fade, s, c = peak * math.exp(-loss * w * t), math.sin(w * t), math.cos(w * t)
        return felt(fade * s, fade * w * (c - loss * s), fade * w * w * ((loss * loss - 1.0) * s - 2.0 * loss * c))

    return at


def nudged(peak: float) -> Callable[[float], Felt]:
    return _rocks(peak, ROCKS, 0.06)


def _sways(t: float) -> Felt:
    d, one = 1e-4, Sway().lean
    a, b, c = (one(t + k * d)[0] for k in (-1, 0, 1))
    return felt(b, (c - a) / (2 * d), (c - 2 * b + a) / d**2)


def _ramp(t: float, seconds: float, to: float) -> tuple[float, float, float]:
    """A smooth way from 0 to ``to``: place, speed, gain."""
    if t >= seconds:
        return to, 0.0, 0.0
    w = math.pi / seconds
    return 0.5 * to * (1 - math.cos(w * t)), 0.5 * to * w * math.sin(w * t), 0.5 * to * w * w * math.cos(w * t)


def carried(lean: float) -> Callable[[float], Felt]:
    """Held upright by a hand that walks: it swings once for two steps, and each step jolts it."""
    def at(t: float) -> Felt:
        w = 2 * math.pi * 0.9
        jolt = 2.5 * math.exp(-(((t % 0.5556) - 0.05) / 0.012) ** 2)
        return felt(lean * math.sin(w * t), lean * w * math.cos(w * t), -lean * w * w * math.sin(w * t),
                    side=0.8 * math.sin(2 * w * t), up=1.5 * math.sin(2 * w * t + 1.0) + jolt)
    return at


def _knock(t: float) -> Felt:
    return felt(0.0, side=60.0 * math.exp(-((t - 0.05) / 0.003) ** 2))


def _set_down(t: float) -> Felt:
    """From 10 cm at half a metre a second, on rubber: 5 g for a hundredth of a second, then it rocks by 1 degree."""
    hit = 50.0 * math.exp(-((t - 0.10) / 0.006) ** 2)
    rest = _rocks(1.0 * DEG, ROCKS, 0.06)(t - 0.1) if t > 0.1 else felt(0.0)
    return Felt(rest.lean, (rest.force[0], 0.0, rest.force[2] + hit / G), rest.turning)


def _dropped(t: float) -> Felt:
    """Out of the hand, 0.4 m down onto a cushion."""
    if t < 0.286:
        return felt(0.0, up=-G)
    return felt(0.0, up=60.0 * math.exp(-((t - 0.32) / 0.02) ** 2))


MOTIONS: tuple[Motion, ...] = (
    Motion("topples from upright", True, 2.5, topples(), "let go at 0.5°, foot stays"),
    Motion("is knocked over", True, 1.5, topples(rate=1.0), "57° a second to begin with"),
    Motion("slides away", True, 2.0, slides(), "smooth floor, let go at 3°"),
    Motion("goes over with its dock", True, 1.5, with_dock(rate=1.6), "a hard push at shoulder height"),
    Motion("is dropped", True, 1.0, _dropped, "0.4 m, onto a cushion"),
    Motion("is leaned over slowly", True, 4.0, lambda t: felt(*_ramp(t, 3.0, 20 * DEG)), "20° in 3 s, by hand"),
    Motion("stands in its dock", False, 5.0, _sways, "sways by 0.35°"),
    Motion("is nudged a little", False, 3.0, nudged(1.0 * DEG), "rocks by 1°"),
    Motion("is nudged hard", False, 3.0, nudged(3.0 * DEG), "rocks by 3°"),
    Motion("is knocked with a ring", False, 1.0, _knock, "6 g for 5 ms"),
    Motion("is set down", False, 2.0, _set_down, "5 g, then rocks by 1°"),
    Motion("is leaned a little", False, 4.0, lambda t: felt(*_ramp(t, 1.0, 8 * DEG)), "8° in 1 s, by hand"),
    Motion("is turned by hand", False, 3.0, lambda t: felt(1.0 * DEG, spin=2 * math.pi), "once round in a second"),
    Motion("is carried upright", False, 6.0, carried(5.0 * DEG), "walking, swings by 5°"),
)
