"""Between which angles a steered mirror has to stay, so that the eyes in front of it stay dark.

A narrow projector looks into a mirror, and the mirror sends its picture round the room. A picture that leaves the eyes
dark at one angle of the glass may hit them at another. So every picture gets a ``Window``: the angles at which it is
good. A safety circuit with sensors of its own on the glass cuts the light when the glass leaves it
(firmware/interlock_mcu). It is cut a moment late, so a window ends some way before the first eye.

A program that only draws, like the demo on tripods, has no such circuit and needs none of this.
"""
from __future__ import annotations

import math
from collections import deque
from collections.abc import Callable, Iterable, Sequence
from dataclasses import dataclass, field

from sim.vec import Vec, add, angle_between, cross, dist, dot, norm, scale, sub, unit

Pair = tuple[float, float]


@dataclass(frozen=True)
class Window:
    """Angles of the glass, rad, outer axis first: a middle and how far to either side."""

    at: Pair
    half: Pair

    def holds(self, turn: Sequence[float]) -> bool:
        return self.outside(turn) <= 0.0

    def outside(self, turn: Sequence[float]) -> float:
        """How far beyond the edge the worse of the two axes is. Below zero: inside, by that much."""
        return max(abs(math.remainder(t - a, 2.0 * math.pi)) - h for t, a, h in zip(turn, self.at, self.half))

    def also(self, other: Window) -> Window | None:
        """The angles that are good for two pictures, or None if there are none."""
        at, half = [], []
        for a, h, b, k in zip(self.at, self.half, other.at, other.half):
            low, high = max(a - h, b - k), min(a + h, b + k)
            if low > high:
                return None
            at.append(0.5 * (low + high))
            half.append(0.5 * (high - low))
        return Window((at[0], at[1]), (half[0], half[1]))


@dataclass(frozen=True)
class Watch:
    """What the safety circuit can promise. runtime/mirror_watch.py works it out with the circuit's own program."""

    margin: float  # rad of glass: how far from its plan the glass may be before the circuit objects
    beyond: float  # rad of glass: how much further than the window it can get before the light is really off
    ahead: float  # s: for no longer than this is a message on its way to the circuit, and then counts until the next
    lead: float  # s: the circuit judges the glass by where it will be after this time
    most: float = math.radians(24.9)  # rad of glass: the widest window it accepts, to either side

    @property
    def wait(self) -> float:
        """s from the first light of a picture that knows a new goal until the glass may leave for it."""
        return self.ahead + self.lead


def window_for(path: Callable[[float], Pair], first: float, last: float, watch: Watch) -> Window:
    """For a picture that is in the light from ``first`` to ``last``, while the glass follows ``path``."""
    begin, span = first - watch.ahead, last - first + watch.ahead + watch.wait
    steps = max(2, math.ceil(span / 0.002))
    outer, inner = zip(*(path(begin + span * k / steps) for k in range(steps + 1)))
    return Window((0.5 * (min(outer) + max(outer)), 0.5 * (min(inner) + max(inner))),
                  (0.5 * (max(outer) - min(outer)) + watch.margin, 0.5 * (max(inner) - min(inner)) + watch.margin))


def _to_arc(e: Vec, a: Vec, b: Vec) -> float:
    """Angle from the direction ``e`` to the nearest one on the shorter way from ``a`` to ``b``."""
    n = cross(a, b)
    if dot(cross(n, a), e) > 0.0 and dot(cross(b, n), e) > 0.0:
        return abs(math.asin(max(-1.0, min(1.0, dot(e, n) / norm(n)))))
    return min(angle_between(e, a), angle_between(e, b))


def clearance(corners: Sequence[Vec], lens: Vec, eyes: Iterable[tuple[Vec, float]], pivot: Vec,
              offset: float = 0.0) -> float:
    """rad: the least turn of all the light together, about any axis, that could bring it to an eye. 0 if it is there.

    ``corners``: the directions of the picture's four corners, in order, and ``lens`` the point they come from, both as
    they appear in the glass.
    """
    # All the light passes the pivot within ``wide``. The line it turns about does so too: see ``turn_of_light``.
    off = 1.05 * abs(offset)
    wide = max(norm(cross(sub(pivot, lens), unit(c))) for c in corners) + off
    around = list(zip(corners, [*corners[1:], corners[0]]))
    middle = unit(add(add(corners[0], corners[1]), add(corners[2], corners[3])))
    least = math.pi
    for eye, radius in eyes:
        away = dist(eye, pivot)
        if radius + wide >= away - off:
            return 0.0
        e = scale(sub(eye, pivot), 1.0 / away)
        inside = all(dot(cross(a, b), e) * dot(cross(a, b), middle) > 0.0 for a, b in around)
        between = 0.0 if inside else min(_to_arc(e, a, b) for a, b in around)
        least = min(least, between - math.asin((radius + wide) / (away - off)) - math.asin(off / away))
    return max(0.0, least)


def turn_of_light(half: Pair, watch: Watch, skew: Pair = (0.0, 0.0)) -> float:
    """rad: the most the light can turn before it is off, counted from where the middle of the window sends it.

    Two reflections make a rotation. When the glass turns by an angle, all its light turns by twice as much, as one
    stiff thing, about a line hardly further from the pivot than the reflecting face. Turns about two axes that are
    square to each other add up like the sides of a right angle, and a little more if they are not quite (``skew``).
    """
    return 2.0 * math.hypot(*(h + watch.beyond for h in half)) * (1.0 + math.hypot(*skew))


def widest(window: Window, free: float, watch: Watch, skew: Pair = (0.0, 0.0)) -> Window | None:
    """``window`` made as wide as ``free``, the ``clearance`` in its middle, allows. None if it is too wide already."""
    def by(more: float) -> Pair:
        a, b = (max(h, min(watch.most, h + more)) for h in window.half)
        return a, b

    if turn_of_light(window.half, watch, skew) >= free:
        return None
    good, bad = 0.0, watch.most
    if turn_of_light(by(bad), watch, skew) < free:
        return Window(window.at, by(bad))
    for _ in range(12):
        middle = 0.5 * (good + bad)
        good, bad = (middle, bad) if turn_of_light(by(middle), watch, skew) < free else (good, middle)
    return Window(window.at, by(good))


@dataclass
class Promises:
    """What the circuit has to be told at any moment.

    While one picture takes over from another, either may be in the light. So the glass has to stay where both are good.
    """

    watch: Watch
    _pictures: deque[tuple[float, float, Window]] = field(default_factory=lambda: deque(maxlen=16))

    def show(self, first: float, last: float, window: Window) -> None:
        self._pictures.append((first, last, window))

    def at(self, now: float) -> Window | None:
        """None if nothing is on its way, or if no angle is good for all of it. Then no light may be asked for."""
        out: Window | None = None
        for first, last, window in self._pictures:
            if first - self.watch.ahead <= now <= last:  # after that the circuit forgets it with the next message
                out = window if out is None else out.also(window)
                if out is None:
                    return None
        return out
