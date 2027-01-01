"""What a staff feels while somebody holds it level and aims it, and what it feels when they lose it.

``sim/knocks.py`` has the staff that stands. In there a lean of 12 degrees is an accident. A staff that shines straight
ahead leans by 90, and stays there for minutes, so the lean alone says nothing any more. Four other things do:

- **The grip switch.** It sits under the front hand and has three positions: let go, held, clenched. Only the middle one
  is on. A hand that opens lets go, and a hand that grabs in fright clenches.
- **The weight.** Held, the staff feels 1 g. Falling freely it feels none, and swinging down out of one hand it feels
  much less than its due.
- **The turning.** People aim slowly. A staff that swings down out of a hand turns by 90 degrees a second after a
  quarter of a second.
- **The way up.** The gyroscope's and the weight's have to agree.

A motion here gives what ``knocks`` gives, the true lean and what the motion sensor feels, and in addition what the hand
and the mirror do. ``runtime/flashlight_watch.py`` plays them to the interlock's own program. No real staff has been
recorded: the falls are those of a stiff rod, and the hands are guesses with round numbers.
"""
from __future__ import annotations

import math
from collections.abc import Callable
from dataclasses import dataclass, replace

from . import knocks
from .axial_flashlight import FRONT_HAND, REAR_HAND
from .balance import Body
from .knocks import DEG, Felt, G

LEVEL = 90 * DEG
AHEAD = 4.0  # m to the wall it shines at
FROM_REAR, FROM_FRONT = knocks.AT - REAR_HAND, knocks.AT - FRONT_HAND  # m from a hand to the motion sensor, to the head
OPENS = 0.02  # s from a hand that opens to contacts that open


@dataclass(frozen=True)
class Hand:
    grip: tuple[bool, bool] = (False, False)  # the switch's two contacts
    stowed: tuple[bool, bool] = (True, True)  # the mirror beside the beam: by its magnet, and by its angle sensor
    ahead_m: float | None = AHEAD


HELD, OPEN = Hand((True, True)), Hand()


@dataclass(frozen=True)
class Play:
    name: str
    start: str  # "dock": upright, nobody holds the switch. "level": held level. "taped": upright, switch never open
    wanted: str  # "lit": stays on. "black": goes dark and comes back by itself. "off": the supply goes
    seconds: float
    at: Callable[[float], Felt]
    hand: Callable[[float], Hand]
    what: str = ""
    broken: bool = False  # two things fail at once here: the switch as well


def posed(lean: float, rate: float = 0.0, gain: float = 0.0, height: float = FROM_REAR,
          push: tuple[float, float, float] = (0.0, 0.0, 0.0), turn: float = 0.0, turn_gain: float = 0.0,
          reach: float = 0.0) -> Felt:
    """``knocks.felt`` for a staff that also turns about the person who holds it.

    ``height``: of the sensor above the hand it turns about, along the staff. ``push``: acceleration of that hand, m/s2,
    away from the person, to the side and up. ``turn``: of the person, rad/s, with the hand ``reach`` in front of them.
    """
    s, c = math.sin(lean), math.cos(lean)
    out, out_rate = reach + height * s, height * c * rate
    away = height * (c * gain - s * rate * rate) - out * turn * turn + push[0]
    side = out * turn_gain + 2.0 * out_rate * turn + push[1]
    up = -height * (s * gain + c * rate * rate) + push[2] + G
    return Felt(lean, ((c * away - s * up) / G, side / G, (s * away + c * up) / G), (-turn * s, rate, turn * c))


# --- in good hands --------------------------------------------------------------------------------------------------

def held(t: float) -> Felt:
    """A hand trembles by a third of a degree eight times a second, and wanders by three."""
    fast, slow = 2 * math.pi * 8.0, 2 * math.pi * 0.4
    lean = LEVEL + (0.3 * math.sin(fast * t) + 3.0 * math.sin(slow * t)) * DEG
    rate = (0.3 * fast * math.cos(fast * t) + 3.0 * slow * math.cos(slow * t)) * DEG
    gain = -(0.3 * fast**2 * math.sin(fast * t) + 3.0 * slow**2 * math.sin(slow * t)) * DEG
    return posed(lean, rate, gain, turn=3.0 * DEG * slow * math.sin(slow * t))


def moved(start: float, to: float, seconds: float) -> Callable[[float], Felt]:
    """From one lean to another, smoothly, about the rear hand."""
    def at(t: float) -> Felt:
        by, rate, gain = knocks._ramp(t, seconds, to - start)
        return posed(start + by, rate, gain)
    return at


def swept(rate: float, ramp: float = 0.5, hold: float = 1.5) -> Callable[[float], Felt]:
    """The person turns, with the staff level, and stops again."""
    def at(t: float) -> Felt:
        end = 2 * ramp + hold
        speed = rate * max(0.0, min(1.0, t / ramp, (end - t) / ramp))
        gain = rate / ramp if t < ramp else -rate / ramp if ramp + hold < t < end else 0.0
        return posed(LEVEL, turn=speed, turn_gain=gain, reach=0.35)
    return at


def walked(t: float) -> Felt:
    """0.9 double steps a second: up and down with every step, a jolt at every heel, and the staff nods by 3 degrees."""
    w = 2 * math.pi * 1.8
    jolt = 2.5 * math.exp(-(((t % 0.5556) - 0.05) / 0.012) ** 2)
    return posed(LEVEL + 3 * DEG * math.sin(w * t), 3 * DEG * w * math.cos(w * t), -3 * DEG * w * w * math.sin(w * t),
                 push=(0.8 * math.sin(w * t), 0.4 * math.sin(0.5 * w * t), 2.0 * math.sin(w * t + 1.0) + jolt))


def bumped(t: float) -> Felt:
    return posed(LEVEL, push=(0.0, 0.0, 60.0 * math.exp(-((t - 0.05) / 0.003) ** 2)))


# --- lost -----------------------------------------------------------------------------------------------------------

def drops(rate: float = 0.0) -> Callable[[float], Felt]:
    """Out of both hands. It falls and goes on turning about its middle as it did."""
    def at(t: float) -> Felt:
        fallen = min(t, math.sqrt(2.0 * 1.2 / G))  # from 1.2 m
        if t > fallen:
            return posed(LEVEL + rate * fallen)
        return posed(LEVEL + rate * t, rate, height=knocks.AT - Body().cg, push=(0.0, 0.0, -G))
    return at


def hangs(at_m: float, body: Body = Body(), seconds: float = 2.0) -> Callable[[float], Felt]:
    """One hand lets go, and the staff swings down about the other one, which holds it but does not stop it."""
    arm = body.cg - at_m
    pull = body.mass * G * arm / (body.inertia_cg + body.mass * arm * arm)
    dt, lean, rate, table = 2e-4, LEVEL, 0.0, []
    for k in range(int(seconds / dt) + 2):
        gain = pull * math.sin(lean)
        if k % 5 == 0:
            table.append(posed(lean, rate, gain, height=knocks.AT - at_m))
        rate += gain * dt
        lean += rate * dt
    return lambda t: table[min(max(int(1000 * t + 0.5), 0), len(table) - 1)]


def trips(trip: float = 1.0, seconds: float = 1.0) -> Callable[[float], Felt]:
    """The person falls over like a tree, 1.2 m from their feet to the rear hand, and the staff with them."""
    pull, far, back = G / 1.3, 1.2, 20 * DEG
    dt, lean, rate, table = 2e-4, 0.0, trip, []
    for k in range(int(seconds / dt) + 2):
        gain = pull * math.sin(lean)
        if k % 5 == 0:
            s, c = math.sin(lean + back), math.cos(lean + back)
            away, up = far * (gain * c - rate * rate * s), -far * (gain * s + rate * rate * c)
            table.append(posed(LEVEL + lean, rate, gain, push=(away, 0.0, up)))
        rate += gain * dt
        lean += rate * dt
    return lambda t: table[min(max(int(1000 * t + 0.5), 0), len(table) - 1)]


# --- hands ----------------------------------------------------------------------------------------------------------

def holds(t: float) -> Hand:
    return HELD


def absent(t: float) -> Hand:
    return OPEN


def lets_go(t: float) -> Hand:
    return HELD if t < OPENS else OPEN


def clenches(t: float) -> Hand:
    """Fright takes a fifth of a second to reach the hand."""
    return HELD if t < 0.2 else OPEN


def rests(t: float) -> Hand:
    """Opens the hand for two seconds, and holds on again."""
    return OPEN if 1.0 < t < 3.0 else HELD


def mirror_slips(t: float) -> Hand:
    return HELD if t < 0.5 else replace(HELD, stowed=(False, False))


PLAYS: tuple[Play, ...] = (
    Play("shines at the ceiling from its dock", "dock", "lit", 5.0, knocks._sways, absent, "nobody holds it"),
    Play("is held level", "level", "lit", 6.0, held, holds, "trembles, wanders by 3°"),
    Play("is raised to the ceiling", "level", "lit", 3.0, moved(LEVEL, 5 * DEG, 2.0), holds, "85° in 2 s"),
    Play("is aimed at something else", "level", "lit", 2.0, moved(LEVEL, 75 * DEG, 0.5), holds, "15° in 0.5 s"),
    Play("sweeps along a wall", "level", "lit", 3.5, swept(60 * DEG), holds, "60° a second"),
    Play("is carried level", "level", "lit", 6.0, walked, holds, "walking, nods by 3°"),
    Play("is knocked with a ring, level", "level", "lit", 1.0, bumped, holds, "6 g for 5 ms"),
    Play("is let go and held again", "level", "black", 5.0, held, rests, "hand open for 2 s, the staff lies on an arm"),
    Play("falls out of both hands", "level", "off", 1.0, drops(), lets_go, "from level"),
    Play("is knocked out of the hands", "level", "off", 1.0, drops(4.0), lets_go, "230° a second"),
    Play("slips from the front hand", "level", "off", 1.5, hangs(REAR_HAND), lets_go, "swings down about the rear one"),
    Play("slips from the rear hand", "level", "off", 1.5, hangs(FRONT_HAND), holds, "swings up about the front one"),
    Play("goes down with its holder", "level", "off", 1.0, trips(), clenches, "a stumble, the hand clenches"),
    Play("points at the floor", "level", "off", 3.0, moved(LEVEL, 135 * DEG, 2.0), holds, "45° below level, in 2 s"),
    Play("is swung about", "level", "off", 2.0, swept(150 * DEG), holds, "150° a second"),
    Play("loses its mirror", "level", "off", 1.0, held, mirror_slips, "it leaves its rest after 0.5 s"),
    Play("topples, and nobody holds it", "dock", "off", 2.5, knocks.topples(), absent, "let go at 0.5°"),
    Play("leans with its switch taped down", "taped", "off", 4.0,
         lambda t: knocks.felt(*knocks._ramp(t, 3.0, 20 * DEG)), holds, "20° in 3 s"),
    Play("falls out of both hands, switch stuck", "level", "off", 1.0, drops(), holds, "two things fail", True),
    Play("slips from the front hand, switch stuck", "level", "off", 1.5, hangs(REAR_HAND), holds, "two things fail",
         True),
    Play("goes down with its holder, switch held", "level", "off", 1.0, trips(), holds, "two things fail", True),
    Play("topples with its switch stuck", "dock", "off", 2.5, knocks.topples(), holds, "two things fail", True),
)
