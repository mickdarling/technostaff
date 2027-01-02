"""Do the parts fit on the boards? Where each of them goes, tried before anybody draws a track (#107).

The netlist says what is joined to what, and nothing about room. This says where a part lies and how high it is, and
looks whether two of them want the same place, whether every plug can be plugged in, and whether the staff leaves the
height. It is a plan for the person who lays the board out. Tracks are not in it.

Millimetres. (0, 0) is the middle of the board, x to the right and y up **as the board's front is seen, also for the
parts on its back**. Without a turn a plug's mouth looks down; each turn is a quarter, anticlockwise.
"""
from __future__ import annotations

from dataclasses import dataclass, field

from ..pcb import lands
from .boards import ALL, Board, Component

FRONT, BACK = "front", "back"
ROOM = 0.25  # round every part, for solder and for the tool that places it
PUSH = 10.0  # free space in front of a plug that does not look over the board's edge, for the other half and its wires
FLUSH = 3.0  # a mouth this close to the edge counts as looking over it
FULL = 0.65  # more than this part of a side covered, and hardly anybody finds room for the tracks. A rule of thumb

Box = tuple[float, float, float, float]  # left, bottom, right, top


@dataclass(frozen=True)
class Outline:
    """A part with the copper it is soldered to."""

    box: Box
    tall: float
    plug: bool = False
    through: tuple[Box, ...] = ()  # what comes out on the other side of the board
    sure: bool = True  # from the maker's drawing, or a case that is the same everywhere. If not, an estimate


@dataclass(frozen=True)
class Plan:
    """Where the parts of one board are, and how much room the staff leaves."""

    usable: Box  # the parts may lie in here: the rest is in a groove, or too near the edge
    tall: dict[str, float]  # the highest part that fits, on each side
    at: dict[str, dict[str, tuple[float, float, int]]] = field(default_factory=dict)  # side -> part -> x, y, quarter turns
    held: tuple[Box, ...] = ()  # here something holds the board: no part on either side
    why: str = ""


def _land(land: lands.Land, plug: bool = False) -> Outline:
    left, low, right, top = land.body
    for p in land.pads:
        left, right = min(left, p.x - p.w / 2), max(right, p.x + p.w / 2)
        low, top = min(low, p.y - p.h / 2), max(top, p.y + p.h / 2)
    return Outline((left, low, right, top), land.tall, plug)


def _flat(w: float, h: float, tall: float, sure: bool = True) -> Outline:
    return Outline((-w / 2, -h / 2, w / 2, h / 2), tall, sure=sure)


def _micro_fit(ways: int) -> Outline:
    """Molex 43650, lying. Its drawing could not be read from here, so all of this is an estimate."""
    half = 1.5 * ways + 1.85
    pins = 1.5 * (ways - 1) + 1.0
    return Outline((-half, -8.9, half, 1.0), 8.0, True, ((-pins, -1.0, pins, 1.0), (-1.5, -5.8, 1.5, -2.8)), sure=False)


_SOT = _land(lands.sot23_6())
OUTLINES: dict[str, Outline] = {
    "ffc20_zif": _land(lands.fh12(20), True),
    **{f"gh_hdr_{n}": _land(lands.gh(n), True) for n in (4, 6, 10)},
    **{f"mf_hdr_{n}": _micro_fit(n) for n in (2, 4)},
    # Seeed's XIAO, soldered flat by the half holes at its edges. Its USB socket looks to the right.
    "ring_node": _flat(22.5, 19.8, 4.0, sure=False),
    **dict.fromkeys(("esd_usb", "buck_ring", "ir_driver", "and_gate", "ideal_diode"), _SOT),
    "i2c_mux": _flat(7.8, 7.2, 1.2),  # TSSOP-24
    "inductor_33u": _flat(6.4, 6.4, 4.5), "inductor_3u9": _flat(4.3, 4.3, 3.0),
    **dict.fromkeys(("schottky_40", "tvs_5v"), _flat(6.5, 2.9, 2.4)),  # SMA
    "comparator": _flat(5.0, 7.3, 1.75),  # SO-8
    # Pololu D36V28F5, on its pins. The size is Pololu's; on which edge the five pins stand is a guess.
    "buck_laser": Outline((-8.9, -10.15, 8.9, 10.15), 11.5, through=((-6.6, -10.0, 6.6, -7.5),), sure=False),
}
# Capacitors by their value. Everything else among the small parts is 0603.
CAPACITORS = {"10u 10V": "0805", "22u 10V": "0805", "10u 35V": "1210", "47u 10V": "1210"}
CAN = _flat(10.3, 8.3, 10.5, sure=False)  # "100u 35V", a round can of 8 mm


def outline(c: Component) -> Outline:
    if c.part in ("smd_passives", "ntc_smd"):
        return CAN if c.value == "100u 35V" else _land(lands.chip(CAPACITORS.get(c.value, "0603")))
    return OUTLINES[c.part]


PLANS = {
    "ring": Plan(
        usable=(-23.6, -19.9, 23.6, 19.9), tall={FRONT: 6.0, BACK: 10.0},
        why="Front: what a machine fits. Back: what is soldered by hand. Cables for the shaft leave at the lower edge, "
            "those for the crown at the upper one.",
        at={FRONT: {
            "J1": (-16.0, 13.4, 2), "J20": (-0.3, 13.4, 2), "J16": (13.4, 15.1, 2),
            "J4": (-12.7, -15.3, 0), "J5": (3.8, -15.3, 0), "J6": (16.5, -15.3, 0),
            "U2": (-3.0, 3.0, 0), "C3": (3.4, 5.6, 1), "R1": (5.4, 5.6, 1), "R2": (7.4, 5.6, 1), "R3": (9.4, 5.6, 1),
            "U4": (-20.0, 1.0, 0), "L2": (-15.4, 1.0, 0), "C4": (-20.0, 4.6, 0), "C7": (-16.0, 5.0, 0),
            "C5": (-11.0, 2.0, 1), "C6": (-8.8, 2.0, 1), "C1": (-15.4, -3.6, 0),
            "U3": (20.0, -2.0, 0), "L1": (19.6, 5.2, 0), "D1": (14.0, -4.6, 0), "C2": (13.6, 1.0, 0), "R4": (20.2, -6.0, 0),
            "R5": (20.2, 10.0, 0), "D2": (20.8, -12.0, 0)},
            BACK: {
            "J8": (-15.2, 15.1, 2), "J9": (1.6, 15.1, 2), "J18": (14.5, 15.1, 2),
            "J2": (-10.4, -8.1, 0), "J3": (0.0, -8.1, 0), "J7": (10.4, -8.1, 0),
            "U1": (12.0, 3.6, 0), "J17": (-18.0, 2.0, 1)}}),
    "head": Plan(
        usable=(-16.7, -19.7, 16.7, 19.7), tall={FRONT: 8.0, BACK: 12.0},
        held=((-17.0, 13.0, -10.0, 20.0), (10.0, 13.0, 17.0, 20.0)),
        why="Front: what a machine fits. Back: what is soldered by hand. In the crown the board hangs close under the cradle, so no "
            "plug looks up. The brackets hold the two upper corners.",
        at={FRONT: {
            "J1": (-8.1, -13.4, 0), "J20": (8.1, -13.4, 0),
            "J6": (-12.1, -7.4, 3), "J7": (-12.1, 1.8, 3), "J8": (12.1, -7.4, 1), "J9": (12.1, 1.8, 1),
            "U1": (-4.4, -3.0, 0), "R3": (-8.8, -6.0, 1), "R4": (-8.8, 0.0, 1), "C4": (-4.4, 2.8, 0), "R7": (0.0, -5.0, 1),
            "R8": (0.0, -1.0, 1), "R5": (2.0, -5.0, 1), "R6": (2.0, -1.0, 1), "C3": (3.8, -5.0, 1), "R9": (8.4, -0.4, 1),
            "D1": (6.4, -8.0, 0), "C5": (7.2, 4.8, 1), "R10": (4.0, -1.0, 1), "C1": (-7.0, 6.4, 0), "D2": (1.2, 7.1, 0),
            "D3": (8.4, 9.9, 0), "R1": (-14.8, 7.2, 0), "R2": (-11.4, 7.2, 0), "TH1": (0.0, 18.4, 0)},
            BACK: {"U2": (0.0, 4.4, 2), "C2": (0.0, -13.0, 0), "J2": (-12.1, 4.2, 3), "J3": (-12.1, -4.9, 3), "J10": (-12.1, -14.0, 3),
                   "J4": (12.1, 4.2, 1), "J5": (12.1, -4.9, 1)}}),
}


def turned(box: Box, x: float, y: float, turn: int) -> Box:
    left, low, right, top = box
    for _ in range(turn % 4):
        left, low, right, top = -top, left, -low, right
    return left + x, low + y, right + x, top + y


@dataclass(frozen=True)
class Spot:
    """Something that takes room on one side."""

    ref: str
    side: str
    box: Box
    tall: float
    pins: bool = False  # only the pins of a part on the other side


def spots(name: str) -> list[Spot]:
    board, out = ALL[name], []
    for side, parts in PLANS[name].at.items():
        other = BACK if side == FRONT else FRONT
        for ref, (x, y, turn) in parts.items():
            o = outline(board.components[ref])
            out.append(Spot(ref, side, turned(o.box, x, y, turn), o.tall))
            out += [Spot(ref, other, turned(b, x, y, turn), 1.5, True) for b in o.through]
    return out


def _meet(a: Box, b: Box, room: float) -> bool:
    return a[0] < b[2] + room and b[0] < a[2] + room and a[1] < b[3] + room and b[1] < a[3] + room


def mouths(name: str) -> dict[str, tuple[Box, float]]:
    """Of each plug: the space that its other half needs in front of it, and how far its mouth is from the edge."""
    board, plan, out = ALL[name], PLANS[name], {}
    w, h = board.size_mm
    for parts in plan.at.values():
        for ref, (x, y, turn) in parts.items():
            o = outline(board.components[ref])
            if o.plug:
                left, low, right, _ = o.box
                lane = turned((left, low - PUSH, right, low), x, y, turn)
                edge = {0: lane[3] + h / 2, 1: w / 2 - lane[0], 2: h / 2 - lane[1], 3: lane[2] + w / 2}[turn % 4]
                out[ref] = lane, edge
    return out


def problems(name: str) -> list[str]:
    """Empty if every part has a place of its own, can be reached, and is not too high."""
    board, plan, all_of = ALL[name], PLANS[name], spots(name)
    placed = [r for parts in plan.at.values() for r in parts]
    out = [f"{r} has no place" for r in board.components if r not in placed]
    out += [f"{r} has two places" for r in set(placed) if placed.count(r) > 1]
    left, low, right, top = plan.usable
    out += [f"{s.ref} lies where the board is held" for s in all_of for b in plan.held if _meet(s.box, b, 0.0)]
    for s in all_of:
        if s.box[0] < left or s.box[1] < low or s.box[2] > right or s.box[3] > top:
            out.append(f"{s.ref} reaches over the usable part of the board")
        if s.tall > plan.tall[s.side]:
            out.append(f"{s.ref} is {s.tall:g} mm high, and the {s.side} has {plan.tall[s.side]:g}")
    for i, a in enumerate(all_of):
        for b in all_of[i + 1:]:
            if a.side == b.side and a.ref != b.ref and _meet(a.box, b.box, 2 * ROOM):
                out.append(f"{a.ref} and {b.ref} want the same place on the {a.side}")
    side_of = {r: s for s, parts in plan.at.items() for r in parts}
    for ref, (lane, edge) in mouths(name).items():
        if edge > FLUSH:
            out += [f"{s.ref} is in the way of what goes into {ref}" for s in all_of
                    if s.side == side_of[ref] and s.ref != ref and not s.pins and _meet(s.box, lane, 0.0)]
    return out


def covered(name: str) -> dict[str, float]:
    """The part of each side that is taken, of what is usable."""
    left, low, right, top = PLANS[name].usable
    whole = (right - left) * (top - low)
    out = {FRONT: 0.0, BACK: 0.0}
    for s in spots(name):
        out[s.side] += (s.box[2] - s.box[0] + 2 * ROOM) * (s.box[3] - s.box[1] + 2 * ROOM) / whole
    return out


def edge_needed(board: Board) -> float:
    """Millimetres of edge that the board's plugs take, side by side."""
    boxes = [outline(c).box for c in board.components.values() if c.ref[0] == "J"]
    return sum(b[2] - b[0] + 2 * ROOM for b in boxes)


def estimated(name: str) -> list[str]:
    """Parts whose size is an estimate: to be looked up before the layout."""
    return sorted({c.part for c in ALL[name].components.values() if not outline(c).sure})
