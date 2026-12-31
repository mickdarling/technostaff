"""Do the two reed switches notice the cover, and do they notice it in time?

A reed switch feels only the field along its own length. A magnet that stands upright over the middle of a switch sends
its field down through it, and as much to the left as to the right: the two halves cancel and the switch stays open. It
has to stand to one side. Too near, and the switch lets go only after the cover is far off.

The magnet is cut into small dipoles and their field is averaged along the switch. How strong a field closes a switch is
sold in ampere-turns of a test coil. ``MT_PER_AT`` turns that into millitesla. It is an estimate for a coil about as
long as the switch, so ``DOUBT`` tries it a third lower and a half higher as well. Nothing is measured.

The switches are two for one reason: either of them alone turns the laser off. A goes to the controller, B to the gate
that no program can hold open.
"""
from __future__ import annotations

import math
from dataclasses import dataclass
from functools import lru_cache

from cad import assembly as asm

REMANENCE = 1.28  # tesla, N42
MT_PER_AT = 0.10
DOUBT = (0.67, 1.0, 1.5)  # times MT_PER_AT
CLOSES_AT = 15.0  # ampere-turns: the least sensitive switch of the 10 to 15 AT grade
OPENS_AT = 5.0  # ampere-turns: where the most sensitive one may still hold on
SENSES = 10.5  # mm: the glass, about the length over which the blades collect the field
REED_PITCH = 2.3  # mm between the crown's two switches, as in assembly.scad
FINGER = 14.0  # mm: today's cover stands over filtered light. It has to notice a finger, not a gap


@dataclass(frozen=True)
class Pair:
    """One upright magnet and the two switches under it, in millimetres."""

    name: str
    wide: float  # the magnet
    tall: float
    along: float  # from the middle of the switches to the magnet, along the switches
    across: tuple[float, float]  # to each switch, sideways
    below: tuple[float, float]  # from the magnet's lower face down to the axis of each switch
    free: float  # the cover can rise this far before it lets anything through
    lying: bool = False  # the magnet points along the switches, and ``below`` counts from its middle


@lru_cache(maxsize=16)
def _dipoles(wide: float, tall: float, rings: int = 2, layers: int = 3) -> tuple[tuple[float, float, float, float], ...]:
    """Small upright dipoles: x, y, height over the lower face, and strength in tesla mm3."""
    out = []
    for i in range(rings):
        r0, r1 = (0.5 * wide * k / rings for k in (i, i + 1))
        r, n = math.sqrt(0.5 * (r0**2 + r1**2)), 6 * (i + 1)
        part = REMANENCE * math.pi * (r1**2 - r0**2) * tall / (n * layers)
        out += [(r * math.cos(2 * math.pi * k / n), r * math.sin(2 * math.pi * k / n), (j + 0.5) * tall / layers, part)
                for k in range(n) for j in range(layers)]
    return tuple(out)


def field(pair: Pair, x: float, y: float, z: float) -> float:
    """Millitesla along x, at a point seen from the middle of the magnet's lower face, z upward."""
    total = 0.0
    for a, b, c, strength in _dipoles(pair.wide, pair.tall):
        if pair.lying:
            a, c = c - 0.5 * pair.tall, a
        dx, dy, dz = x - a, y - b, z - c
        r2 = dx * dx + dy * dy + dz * dz
        total += strength * (3.0 * dx * (dx if pair.lying else dz) / r2 - pair.lying) / r2**1.5
    return 1000.0 * total / (4.0 * math.pi)


def felt(pair: Pair, switch: int, lift: float = 0.0, steps: int = 15) -> float:
    """Millitesla along one switch with the cover raised by ``lift``. The middle, where the contacts are, counts most."""
    total = weight = 0.0
    for k in range(steps):
        s = (k + 0.5) / steps - 0.5
        w = 1.0 - 2.0 * abs(s)
        total += w * field(pair, s * SENSES - pair.along, pair.across[switch], -pair.below[switch] - lift)
        weight += w
    return abs(total / weight)


def closed(pair: Pair, switch: int, doubt: float = 1.0) -> bool:
    """With the cover on, even for the least sensitive switch."""
    return felt(pair, switch) > CLOSES_AT * MT_PER_AT * doubt


def opens(pair: Pair, switch: int, doubt: float = 1.0) -> float:
    """How far the cover has risen when even the most sensitive switch has let go for good, mm."""
    def holds(lift: float) -> bool:
        return felt(pair, switch, lift) >= OPENS_AT * MT_PER_AT * doubt

    low = next((float(k) for k in range(24, -1, -1) if holds(float(k))), None)
    if low is None:
        return 0.0
    high = low + 1.0
    for _ in range(5):
        middle = 0.5 * (low + high)
        low, high = (middle, high) if holds(middle) else (low, middle)
    return high


def turning() -> Pair:
    """Today's head: the magnet in the shroud, the switches in a pocket of the head base."""
    d = asm.dims()
    reeds, base = asm.place("reed_switches"), asm.place("head_base")
    middle = [0.5 * (a + b) for a, b in zip(reeds.lo, reeds.hi)]
    side = 0.5 * (reeds.hi[1] - reeds.lo[1] - d["reed_size"][1])
    return Pair("Head that turns", 5.0, 3.0, abs(-d["shell_bolt_r"] - middle[0]), (-side, side),
                (base.hi[2] - middle[2],) * 2, FINGER)


def still(drop: float | None = None) -> Pair:
    """The open crown: the magnet lies in the lid's skirt, the switches on the wall of the neck. Only here does the cover
    hold the filter, so the laser has to be off before the skirt has left the neck."""
    d = asm.dims("crown")
    side = 0.5 * REED_PITCH
    return Pair("Open crown", *d["oc_magnet"], 0.0, tuple(d["oc_reed_r"] + s * side - d["oc_magnet_r"] for s in (-1, 1)),
                (d["oc_reed_drop"] if drop is None else drop,) * 2, d["oc_skirt"], lying=True)


def window(doubt: float = 1.0, spare: float = 1.2, early: float = 1.0) -> tuple[float, float]:
    """How near and how far the crown's switches may be glued: closed with ``spare`` in hand, open ``early`` mm in time."""
    good = []
    for k in range(5, 21):
        pair = still(0.5 * k)
        sure = min(felt(pair, i) for i in (0, 1)) > spare * CLOSES_AT * MT_PER_AT * doubt
        if sure and max(opens(pair, i, doubt) for i in (0, 1)) <= pair.free - early:
            good.append(0.5 * k)
    return (min(good), max(good)) if good else (math.nan, math.nan)


def table() -> list[dict[str, float | str]]:
    out: list[dict[str, float | str]] = []
    for pair in (turning(), still()):
        out.append({"head": pair.name, "felt_mt": min(felt(pair, i) for i in (0, 1)), "needs_mt": CLOSES_AT * MT_PER_AT,
                    "open_by_mm": max(opens(pair, i) for i in (0, 1)), "must_mm": pair.free})
    return out
