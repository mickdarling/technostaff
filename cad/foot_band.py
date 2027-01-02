"""Does the floor watch's band fit on the staff's tube, and do its sensors see past it? (#101, #104)

Space claims, not drawings: seven sensor boards, a printed ring that holds them round the tube just below the cooling
blades, and the hole their wires go through, tried among the real parts. The boards' sizes are Pololu's own, from its
drawing irs18a of item 3417. They decide how far out the sensors sit: tipped down, a board 12.7 mm deep needs 35 mm
from the staff's axis, or its edge would be in the tube. ``sim/foot_watch.py`` looks from there.
"""

from __future__ import annotations

import math
from functools import lru_cache

from sim import foot_watch as study
from sim.vec import Vec

from . import assembly as asm
from .kernel import Solid, box, cone, revolve

DEEP, WIDE, THICK, TALL = 12.7, 17.8, 1.02, 1.6  # mm: the board, and the sensor on it
FROM_PINS, FROM_SIDE = 7.6, 8.8  # mm: the sensor's middle, from the edge with the pins and from the board's side
CHIP = 6.4, 3.0  # mm
WIRES = 1.2  # mm behind the pins, for solder; the wires then lie along the board's back
WALL, AIR = 1.2, 0.3  # mm: the ring's outer walls, and room round a board
CHANNEL = 27.0, 37.0  # mm from the axis: a round channel behind the boards, for the wires on their way to the hole
OPENS = 27.0  # degrees either side: the ring's windows are this wide, for a field of 22.5 and a board set askew
HOLE = 7.0  # mm across, in the tube and in the collar behind it, at the back
ASA = 1.07e-3  # g/mm3
ROUND = [(math.cos(2 * math.pi * k / 96), math.sin(2 * math.pi * k / 96)) for k in range(96)]
STAFF = ("spine_tube", "spine_collars", "spine_blades", "heat_pipes", "compute_sled", "key_switch", "switch_saddles",
         "safety_loom", "work_loom", "dock_socket", "dock_base")

TURNS = tuple(math.degrees(math.atan2(s.at[1], s.at[0])) for s in study.CHOSEN.sensors)
TILT = math.radians(study.CHOSEN.tilt or 0.0)
OUT, UP = 1000.0 * study.OUT, 1000.0 * (study.WATCH - study.LIFT)  # mm: a sensor's face, from the axis and the tip


def _laid(solid: Solid, out: float = OUT) -> Solid:
    """From a board's own directions to the first sensor's place: x from the pins outward and up along the slope, y
    across, z away from what it looks at. The sensor's face is the origin."""
    c, s = math.cos(TILT), math.sin(TILT)
    return solid.transform(((s, 0.0, -c, out), (0.0, 1.0, 0.0, 0.0), (c, 0.0, s, UP)))


def _block(more: float, out: float = OUT) -> Solid:
    """A board with its sensor and its wires, ``more`` larger all round. The parts beside the sensor are 1.1 mm high."""
    low, far = -FROM_PINS - more, DEEP - FROM_PINS + more
    side, other = -FROM_SIDE - more, WIDE - FROM_SIDE + more
    back = TALL + THICK
    solid = box((low, side, 0.4 - more), (far, other, back + more)) | box(
        (-CHIP[0] / 2 - more, -CHIP[1] / 2 - more, -more), (CHIP[0] / 2 + more, CHIP[1] / 2 + more, back))
    return _laid(solid | box((low + 0.3, side, back), (low + 5.3 + 2 * more, other, back + WIRES + more)), out)


@lru_cache(maxsize=None)
def board(k: int = 0, out: float = OUT) -> Solid:
    return asm.turned(_block(0.0, out), TURNS[k])


@lru_cache(maxsize=1)
def hole() -> Solid:
    """Where the wires go into the tube, at the back, between two sensors. It is inside the ring, so nobody sees it."""
    # a cylinder along z, laid along -x
    return cone(30.0, HOLE / 2, HOLE / 2, ROUND[::4]).transform(
        ((0.0, 0.0, -1.0, -20.0), (0.0, 1.0, 0.0, 0.0), (1.0, 0.0, 0.0, UP + 4.0)))


def outline() -> list[tuple[float, float]]:
    """The ring's section, as (radius, height). Its lower face follows the boards, a little in front of the sensors."""
    c, s = math.cos(TILT), math.sin(TILT)
    inner = 0.5 * asm.dims("spine")["tube_od"] + 0.15
    far, back = DEEP - FROM_PINS + AIR, TALL + THICK
    outer = OUT + far * s + WALL  # past the boards' outer corners, which stand square to the slope
    top = UP + far * c + back * s + AIR + WALL
    front = WALL  # before the sensors' faces

    def at(r: float) -> float:
        """Height of the lower face at radius ``r``."""
        return UP - front * s + (r - OUT - front * c) / s * c

    flat = UP - 6.0
    meets = OUT + front * c + (flat - UP + front * s) * s / c
    return [(inner, flat), (meets, flat), (outer, at(outer)), (outer, top), (inner, top)]


@lru_cache(maxsize=1)
def ring() -> Solid:
    """The printed ring with its lid. Both go on from the staff's lower end, before the ferrule."""
    section = outline()
    top = max(z for _, z in section)
    low, high = CHANNEL
    solid = revolve(section, ROUND) - revolve(
        [(low, UP + 2.0), (high, UP + 2.0), (high, top - WALL), (low, top - WALL)], ROUND)
    half, deep = CHIP[0] / 2 + AIR, 12.0
    square = [(-1.0, -1.0), (1.0, -1.0), (1.0, 1.0), (-1.0, 1.0)]
    # a window that widens as the field of view does, from a little more than the sensor's face
    view = _laid(cone(deep, half, half + deep * math.tan(math.radians(OPENS)), square).transform(
        ((1.0, 0.0, 0.0, 0.0), (0.0, -1.0, 0.0, 0.0), (0.0, 0.0, -1.0, 0.1))))
    for turn in TURNS:
        solid = solid - asm.turned(_block(AIR), turn) - asm.turned(view, turn)
    return solid - hole()


def neighbours() -> dict[str, Solid]:
    """The parts of the staff at the band's height."""
    low, high = ring().lo[2] - 1.0, ring().hi[2] + 1.0
    parts = {item: asm.place(item, None, "built") for item in STAFF}
    return {item: part for item, part in parts.items() if part.hi[2] > low and part.lo[2] < high}


def clash() -> dict[str, float]:
    """mm3 that the band shares with each part of the staff. The hole for the wires is taken out of those first."""
    return {item: asm.overlap(ring(), part - hole()) + sum(asm.overlap(board(k), part) for k in range(len(TURNS)))
            for item, part in neighbours().items()}


def drilled() -> dict[str, float]:
    """mm3 that the hole for the wires takes out of each part of the staff."""
    return {item: asm.overlap(hole(), part) for item, part in neighbours().items()}


def sees_out(d: Vec, slack: float = 1.0) -> bool:
    """Whether a ray along ``d`` leaves the ring without touching it, from ``slack`` mm either side of the middle of
    the first sensor's face. 15 mm on it is outside."""
    s, c = math.sin(TILT), math.cos(TILT)
    return not any(
        ring().contains((OUT + a * s + 0.5 * k * d[0], b + 0.5 * k * d[1], UP + a * c + 0.5 * k * d[2]))
        for a, b in ((slack, 0.0), (-slack, 0.0), (0.0, slack), (0.0, -slack)) for k in range(1, 31))


def sizes() -> dict[str, float]:
    """What the page quotes, in mm and grams."""
    section = outline()
    radius = max(r for r, _ in section)
    low, high = min(z for _, z in section), max(z for _, z in section)
    return {"across": 2 * radius, "high": high - low, "low": low, "top": high, "grams": ring().volume() * ASA,
            "below_blades": asm.place("spine_blades").lo[2] - high}
