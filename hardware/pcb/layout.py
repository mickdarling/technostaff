"""A circuit board: where the parts stand, the tracks between them, and the ground copper that fills the rest.

Connections come from ``hardware.electrical.boards`` and from nowhere else. A board says where its parts go and draws
the few tracks that matter. ``route`` finds the others, one net after another on a grid of 0.1 mm, and takes an earlier
one up again if it is in the way. ``pour`` fills both sides with ground and ties them together. Nothing here says that
the result is right: that is for ``hardware.pcb.verify``, which reads the finished files.
"""
from __future__ import annotations

import heapq
import json
import math
from collections.abc import Iterable, Sequence
from dataclasses import dataclass, field
from pathlib import Path

from ..electrical.boards import NC, Board
from .bits import Bits, Point, union
from .lands import TAB, Land

HERE = Path(__file__).resolve().parent
TOP, BOTTOM = "top", "bottom"
SIDES = (TOP, BOTTOM)
GND = "GND"

GAP = 0.20  # between any two nets. Every common board maker manages 0.13
THIN = 0.25  # a signal's track
VIA = (0.6, 0.3)  # pad and hole
EDGE = 0.30  # copper stays this far inside the board
POUR_GAP = 0.25
GRID = 0.1
FINE = 0.025  # dots of the ground copper


@dataclass(frozen=True)
class Place:
    land: Land
    x: float
    y: float
    turn: int = 0  # quarter turns, anticlockwise


@dataclass(frozen=True)
class Pin:
    """A pad on the board, with its net."""

    ref: str
    pin: str
    net: str
    x: float
    y: float
    w: float
    h: float
    paste: Point

    @property
    def tab(self) -> bool:
        return self.pin == TAB


@dataclass(frozen=True)
class Track:
    net: str
    side: str
    width: float
    way: tuple[Point, ...]


@dataclass(frozen=True)
class Via:
    net: str
    x: float
    y: float


@dataclass(frozen=True)
class Hole:
    """For a screw. ``head``: diameter to keep clear of copper and parts."""

    x: float
    y: float
    across: float
    head: float


@dataclass
class Layout:
    board: Board
    places: dict[str, Place]
    holes: tuple[Hole, ...] = ()
    drawn: tuple[Track, ...] = ()  # by hand: what carries current
    width: dict[str, float] = field(default_factory=dict)  # nets that need more than ``THIN``
    titles: dict[str, str] = field(default_factory=dict)  # printed beside a plug
    marks: tuple[tuple[str, float, float, float], ...] = ()  # text, x, y of its middle, height
    first: tuple[str, ...] = ()  # nets to route before the others
    names: dict[str, dict[str, str]] = field(default_factory=dict)  # part: pin in the netlist to pads, "1 6" for two
    through: dict[str, tuple[str, ...]] = field(default_factory=dict)  # nets that visit their pads in this order
    ties: tuple[Via, ...] = ()  # vias placed by hand
    buy: dict[str, str] = field(default_factory=dict)  # where the value alone is not enough to buy the part
    routed: list[Track] = field(default_factory=list)
    found: list[Via] = field(default_factory=list)

    @property
    def name(self) -> str:
        return self.board.name

    @property
    def size(self) -> tuple[float, float]:
        return self.board.size_mm

    @property
    def tracks(self) -> list[Track]:
        return [*self.drawn, *self.routed]

    @property
    def vias(self) -> list[Via]:
        return [*self.ties, *self.found]

    def pins(self) -> list[Pin]:
        out = []
        assert self.places.keys() == self.board.components.keys(), self.places.keys() ^ self.board.components.keys()
        for ref, at in self.places.items():
            nets = self.board.components[ref].pins
            net_of = {number: n if n != NC else f"open {ref}.{number}" for p, n in nets.items()
                      for number in self.names.get(ref, {}).get(p, p).split()}
            assert {p.pin for p in at.land.pads} - {TAB} == net_of.keys(), (ref, set(net_of))
            for p in at.land.pads:
                x, y = turned((p.x, p.y), at.turn)
                w, h = (p.h, p.w) if at.turn % 2 else (p.w, p.h)
                pw, ph = p.paste or (p.w, p.h)
                out.append(Pin(ref, p.pin, GND if p.pin == TAB else net_of[p.pin], round(at.x + x, 4),
                               round(at.y + y, 4), w, h, (ph, pw) if at.turn % 2 else (pw, ph)))
        return out

    def body(self, ref: str) -> tuple[float, float, float, float]:
        at = self.places[ref]
        left, low, right, high = at.land.body
        xs, ys = zip(*(turned(p, at.turn) for p in ((left, low), (right, high))))
        return at.x + min(xs), at.y + min(ys), at.x + max(xs), at.y + max(ys)

    # --- the found tracks are kept in a file, so that everybody gets the same board ---------------------------------

    @property
    def store(self) -> Path:
        return HERE / self.name / "tracks.json"

    def save(self) -> None:
        self.store.parent.mkdir(exist_ok=True)
        rows = [json.dumps([t.net, t.side, t.width, [list(p) for p in t.way]]) for t in self.routed]
        vias = [json.dumps([v.net, v.x, v.y]) for v in self.found]
        text = '{"tracks": [\n ' + ",\n ".join(rows) + '\n],\n"vias": [\n ' + ",\n ".join(vias) + "\n]}\n"
        self.store.write_text(text, encoding="utf-8")

    def load(self) -> Layout:
        d = json.loads(self.store.read_text(encoding="utf-8"))
        self.routed = [Track(n, s, w, tuple((x, y) for x, y in way)) for n, s, w, way in d["tracks"]]
        self.found = [Via(*v) for v in d["vias"]]
        return self


def turned(p: Point, quarters: int) -> Point:
    x, y = p
    for _ in range(quarters % 4):
        x, y = -y, x
    return x, y


# --- the router ------------------------------------------------------------------------------------------------------

def _paint(b: Bits, thing: Pin | Track | Via, grow: float) -> None:
    if isinstance(thing, Track):
        for p, q in zip(thing.way, thing.way[1:]):
            b.line(p, q, thing.width / 2 + grow)
    elif isinstance(thing, Via):
        b.disc(thing.x, thing.y, VIA[0] / 2 + grow)
    else:
        b.rect(thing.x, thing.y, thing.w, thing.h, grow)


def _on(thing: Pin | Track | Via, side: str) -> bool:
    return isinstance(thing, Via) or (side == TOP if isinstance(thing, Pin) else thing.side == side)


def _taken(lay: Layout, things: Iterable[Pin | Track | Via], side: str, grow: float) -> Bits:
    b = Bits(*lay.size, GRID)
    for t in things:
        if _on(t, side):
            _paint(b, t, grow)
    return b


def _outside(lay: Layout, half: float) -> Bits:
    """Where the middle of a track or via of this half width may not be, for the board's edge and its screws."""
    w, h = lay.size
    m = EDGE + half
    free = Bits(w, h, GRID).rect(w / 2, h / 2, w - 2 * m, h - 2 * m)
    for hole in lay.holes:
        free.disc(hole.x, hole.y, hole.head / 2 + half, on=False)
    return free.flipped()


def _cells(b: Bits) -> bytes:
    """One byte for each dot: quicker to look up than bits."""
    return b"".join(bytes(row >> i & 1 for i in range(b.nx)) for row in b.rows)


class Router:
    """One net after another. A net that is in the way of a later one is taken up and laid again."""

    VIA_COST = 20.0  # cells of detour that one via is worth
    CROSS_COST = 8.0  # for each cell of another net's track that has to go

    def __init__(self, lay: Layout):
        self.lay, self.pins = lay, lay.pins()
        self.nx, self.ny = (round(s / GRID) for s in lay.size)
        self.laid: dict[str, list[Track | Via]] = {}
        self.sore = [bytearray(self.nx * self.ny) for _ in SIDES]  # places that several nets wanted

    def nets(self) -> list[str]:
        """Those with something left to join, short ones first."""
        reach = {}
        for net in {p.net for p in self.pins} - {GND}:
            mine = [p for p in self.pins if p.net == net]
            if len(self._groups(net)) > 1:
                reach[net] = max(math.dist((p.x, p.y), (q.x, q.y)) for p in mine for q in mine)
        order = sorted(reach, key=lambda n: (n not in self.lay.first, reach[n], n))
        return order

    def _groups(self, net: str) -> list[list[Pin | Track]]:
        """Pads and hand-drawn tracks of a net, those that touch together."""
        things: list[Pin | Track] = [p for p in self.pins if p.net == net]
        things += [t for t in self.lay.drawn if t.net == net]
        spots = []
        for t in things:
            b = Bits(*self.lay.size, GRID)
            _paint(b, t, 0.0)
            spots.append(b)
        groups: list[list[int]] = []
        for n, t in enumerate(things):
            side = TOP if isinstance(t, Pin) else t.side
            hit = [g for g in groups if any(_on(things[m], side) and spots[m] & spots[n] for m in g)]
            groups = [g for g in groups if g not in hit] + [[n, *(m for g in hit for m in g)]]
        return [[things[n] for n in g] for g in groups]

    def run(self, tries: int = 400) -> None:
        todo = self.nets()
        while todo:
            tries -= 1
            if tries < 0:
                raise RuntimeError(f"no way found for {todo}")
            net = todo.pop(0)
            for hurt in self._lay(net):
                del self.laid[hurt]
                todo.append(hurt)
        done = [t for _, things in sorted(self.laid.items()) for t in things]
        self.lay.routed = [t for t in done if isinstance(t, Track)]
        self.lay.found = [t for t in done if isinstance(t, Via)]

    def _lay(self, net: str) -> set[str]:
        """Join the net's pads. Names the nets whose tracks were crossed."""
        lay, wide = self.lay, self.lay.width.get(net, THIN)
        firm: list[Pin | Track | Via] = [t for t in (*self.pins, *lay.drawn, *lay.ties) if t.net != net]
        soft = [t for n, things in self.laid.items() if n != net for t in things]
        own = [p for p in self.pins if p.net == net]

        def walls(half: float) -> list[bytes]:
            return [_cells(_taken(lay, firm, s, GAP + half) | _outside(lay, half)) for s in SIDES]

        slim, broad = walls(THIN / 2), walls(wide / 2)
        near = Bits(*lay.size, GRID)  # close to its own pads a broad track may be slim
        for p in own:
            near.rect(p.x, p.y, p.w, p.h, 1.0)
        close = _cells(near)
        blocked = [bytes(s if c else b for s, b, c in zip(slim[k], broad[k], close)) for k in (0, 1)]
        others = [_cells(_taken(lay, soft, s, GAP + wide / 2)) for s in SIDES]
        pads = union(*lay.size, GRID, (_taken(lay, self.pins, TOP, 0.1 + VIA[0] / 2), _outside(lay, VIA[0] / 2)))
        no_via = _cells(pads | union(*lay.size, GRID, (_taken(lay, firm, s, GAP + VIA[0] / 2) for s in SIDES)))
        soft_via = _cells(union(*lay.size, GRID, (_taken(lay, soft, s, GAP + VIA[0] / 2) for s in SIDES)))

        things: list[Track | Via] = []
        groups = self._groups(net)
        legs = [next(g for g in groups if any(isinstance(p, Pin) and f"{p.ref}.{p.pin}" == name for p in g))
                for name in lay.through.get(net, ())]
        for a, b in zip(legs, legs[1:]):
            path = self._search(self._spots(a), self._spots(b), blocked, others, no_via, soft_via)
            if path is None:
                raise RuntimeError(f"{lay.name}: no way for {net}")
            things += self._drawn(net, path, broad, wide)
        if legs:
            assert len(legs) == len(own), net
            groups = legs[:1]
        tree = self._spots(groups.pop(0))
        while groups:
            goals = [self._spots(g) for g in groups]
            path = self._search(tree, set().union(*goals), blocked, others, no_via, soft_via)
            if path is None:
                raise RuntimeError(f"{lay.name}: no way for {net}")
            hit = next(k for k, g in enumerate(goals) if path[-1] in g)
            groups.pop(hit)
            tree |= goals[hit] | set(path)
            things += self._drawn(net, path, broad, wide)
        self.laid[net] = things
        return self._crossed(net, things)

    def _crossed(self, net: str, things: list[Track | Via]) -> set[str]:
        hurt = set()
        for other, theirs in self.laid.items():
            if other != net:
                for s in range(2):
                    clash = _taken(self.lay, things, SIDES[s], GAP - 0.01) & _taken(self.lay, theirs, SIDES[s], 0.0)
                    if clash:
                        hurt.add(other)
                        for j, row in enumerate(clash.rows):
                            for i in range(self.nx):
                                if row >> i & 1:
                                    self.sore[s][j * self.nx + i] = min(250, self.sore[s][j * self.nx + i] + 2)
        return hurt

    def _spots(self, group: Sequence[Pin | Track]) -> set[tuple[int, int]]:
        """Grid places on the copper of pads and drawn tracks: (side, cell)."""
        out = set()
        for t in group:
            b = Bits(*self.lay.size, GRID)
            if isinstance(t, Track):
                for p, q in zip(t.way, t.way[1:]):
                    b.line(p, q, max(GRID / 2, t.width / 2 - THIN / 2))
            else:  # near the middle line of the pad, so that a track leaves it straight
                b.rect(t.x, t.y, max(1.01 * GRID, t.w - THIN), max(1.01 * GRID, t.h - THIN))
            side = 0 if isinstance(t, Pin) else SIDES.index(t.side)
            out |= {(side, j * self.nx + i) for j, row in enumerate(b.rows) if row
                    for i in range(self.nx) if row >> i & 1}
        return out

    def _search(self, start, goals, blocked, others, no_via, soft_via) -> list[tuple[int, int]] | None:
        nx, r2 = self.nx, math.sqrt(2.0)
        steps = [(1, 0, 1.0), (1, 1, r2), (0, 1, 1.0), (-1, 1, r2),
                 (-1, 0, 1.0), (-1, -1, r2), (0, -1, 1.0), (1, -1, r2)]
        gx, gy = [c % nx for _, c in goals], [c // nx for _, c in goals]
        box = min(gx), max(gx), min(gy), max(gy)

        def left(i: int, j: int) -> float:
            dx, dy = max(box[0] - i, 0, i - box[1]), max(box[2] - j, 0, j - box[3])
            return max(dx, dy) + (r2 - 1.0) * min(dx, dy)

        best = {s: 0.0 for s in start}
        came: dict[tuple[int, int], tuple[tuple[int, int], int]] = {}
        heap = [(left(c % nx, c // nx), 0.0, (s, c), -1) for s, c in sorted(start)]
        heapq.heapify(heap)
        while heap:
            _, cost, here, facing = heapq.heappop(heap)
            if cost > best[here] + 1e-9:
                continue
            if here in goals:
                path = [here]
                while path[-1] in came:
                    path.append(came[path[-1]][0])
                return path[::-1]
            side, cell = here
            i, j = cell % nx, cell // nx
            wall, soft, sore = blocked[side], others[side], self.sore[side]
            for d, (di, dj, length) in enumerate(steps):
                a, b = i + di, j + dj
                if not (0 <= a < nx and 0 <= b < self.ny):
                    continue
                n = b * nx + a
                if wall[n]:
                    continue
                turn = 0 if facing < 0 else min((d - facing) % 8, (facing - d) % 8)
                if turn > 2:  # no sharp corners
                    continue
                c = cost + length * (1.0 + (self.CROSS_COST if soft[n] else 0.0) + 0.2 * sore[n]) + 0.6 * turn
                there = (side, n)
                if c < best.get(there, math.inf) - 1e-9:
                    best[there], came[there] = c, (here, d)
                    heapq.heappush(heap, (c + left(a, b), c, there, d))
            there = (1 - side, cell)
            if not no_via[cell] and not blocked[1 - side][cell]:
                c = cost + self.VIA_COST * (1.0 + (self.CROSS_COST if soft_via[cell] else 0.0)) + sore[cell]
                if c < best.get(there, math.inf) - 1e-9:
                    best[there], came[there] = c, (here, -1)
                    heapq.heappush(heap, (c + left(i, j), c, there, -1))
        return None

    def _drawn(self, net: str, path: list[tuple[int, int]], broad: list[bytes], wide: float) -> list[Track | Via]:
        """Grid places to tracks and vias, straight stretches in one piece."""
        out: list[Track | Via] = []
        way: list[Point] = []
        now: tuple[int, float] | None = None

        def end() -> None:
            if now and len(way) > 1:
                out.append(Track(net, SIDES[now[0]], now[1], tuple(_straight(way))))

        for (s, c), (t, d) in zip(path, path[1:]):
            p, q = self._spot(c), self._spot(d)
            if s != t:
                end()
                out.append(Via(net, *p))
                way, now = [], None
                continue
            kind = (s, THIN if broad[s][c] or broad[s][d] else wide)
            if kind != now:
                end()
                way, now = [p], kind
            way.append(q)
        end()
        return out

    def _spot(self, cell: int) -> Point:
        return round((cell % self.nx + 0.5) * GRID, 4), round((cell // self.nx + 0.5) * GRID, 4)


def _straight(way: list[Point]) -> list[Point]:
    out = way[:1]
    for p, q in zip(way[1:], way[2:]):
        a = out[-1]
        if abs((p[0] - a[0]) * (q[1] - p[1]) - (p[1] - a[1]) * (q[0] - p[0])) > 1e-9:
            out.append(p)
    return [*out, way[-1]]


# --- ground copper ----------------------------------------------------------------------------------------------------

def pour(lay: Layout) -> dict[str, Bits]:
    """Ground on both sides: everywhere else, no narrower than 0.2 mm, and no piece that hangs on nothing."""
    pins = lay.pins()
    foreign: list[Pin | Track | Via] = [t for t in (*pins, *lay.tracks, *lay.vias) if t.net != GND]
    out = {}
    for side in SIDES:
        w, h = lay.size
        free = Bits(w, h, FINE).rect(w / 2, h / 2, w - 2 * EDGE, h - 2 * EDGE)
        for hole in lay.holes:
            free.disc(hole.x, hole.y, hole.head / 2, on=False)
        away = Bits(w, h, FINE)
        for t in foreign:
            if _on(t, side):
                _paint(away, t, POUR_GAP)
        free -= away
        spokes = Bits(w, h, FINE)
        if side == TOP:
            for p in (p for p in pins if p.net == GND and not p.tab):
                # A gap round the pad with four bridges: a pad in solid copper drinks the heat of the iron.
                free.rect(p.x, p.y, p.w, p.h, 0.2, on=False)
                bar = min(0.4, p.w, p.h)
                spokes.rect(p.x, p.y, p.w + 0.8, bar).rect(p.x, p.y, bar, p.h + 0.8)
        out[side] = ((free | (spokes - away)) & _inside(lay)).opened(0.1)
    touch = [t for t in (*pins, *lay.tracks) if t.net == GND]
    for side in SIDES:
        keep = Bits(*lay.size, FINE)
        for piece in out[side].pieces():
            if any(t.net == GND and _on(t, side) and _meets(piece, t) for t in (*touch, *lay.vias)):
                keep |= piece
        out[side] = keep
    return out


def _inside(lay: Layout) -> Bits:
    w, h = lay.size
    b = Bits(w, h, FINE).rect(w / 2, h / 2, w - 2 * EDGE, h - 2 * EDGE)
    for hole in lay.holes:
        b.disc(hole.x, hole.y, hole.head / 2, on=False)
    return b


def _meets(piece: Bits, thing: Pin | Track | Via) -> bool:
    b = Bits(piece.width, piece.height, piece.step)
    _paint(b, thing, 0.0)
    return bool(piece & b)


def stitch(lay: Layout, pitch: float = 5.0) -> None:
    """Vias between the two grounds: one near every ground pad's own island, and a loose net of them elsewhere."""
    lay.found = [v for v in lay.found if v.net != GND]
    pins, reach = lay.pins(), VIA[0] / 2
    taken = Bits(*lay.size, FINE)
    for t in (*pins, *lay.tracks, *lay.vias):
        _paint(taken, t, reach + (GAP if t.net != GND else 0.1))
    m = EDGE + reach
    w, h = lay.size
    free = Bits(w, h, FINE).rect(w / 2, h / 2, w - 2 * m, h - 2 * m) - taken
    for hole in lay.holes:
        free.disc(hole.x, hole.y, hole.head / 2 + reach, on=False)

    def put(spots: Bits, x: float, y: float) -> bool:
        """The free place nearest to (x, y)."""
        near = None
        for j, row in enumerate(spots.rows):
            v = (j + 0.5) * FINE
            if row and (near is None or abs(v - y) < near[0]):
                for i in _around(row, int(x / FINE)):
                    u = (i + 0.5) * FINE
                    if near is None or math.hypot(u - x, v - y) < near[0]:
                        near = math.hypot(u - x, v - y), u, v
        if near is None:
            return False
        lay.found.append(Via(GND, round(near[1], 3), round(near[2], 3)))
        free.disc(near[1], near[2], 2 * reach + 0.3, on=False)
        return True

    for p in (p for p in pins if p.net == GND):  # beside every ground pad first
        put(free & Bits(w, h, FINE).rect(p.x, p.y, p.w, p.h, 1.2), p.x, p.y)
    for _ in range(20):  # then whatever still hangs alone
        alone = _alone(lay)
        if not alone:
            break
        side, piece = alone
        both = piece.shrunk(reach) & free if isinstance(piece, Bits) else Bits(w, h, FINE)
        if not both:
            raise RuntimeError(f"{lay.name}: ground on the {side} hangs alone: {piece}")
        middle = next(((j + 0.5) * FINE, row) for j, row in enumerate(piece.rows) if row)
        put(both, (middle[1].bit_length() - 1) * FINE, middle[0])
    x = pitch / 2
    while x < w:
        y = pitch / 2
        while y < h:
            put(free & Bits(w, h, FINE).disc(x, y, 0.3 * pitch), x, y)
            y += pitch
        x += pitch


def _around(row: int, i: int) -> list[int]:
    """The black dots next to place i, to the left and to the right."""
    low, high = row & ((1 << (i + 1)) - 1), row >> max(i, 0)
    return [low.bit_length() - 1] * bool(low) + [max(i, 0) + (high & -high).bit_length() - 1] * bool(high)


def _alone(lay: Layout) -> tuple[str, Bits | Pin | Track] | None:
    """A piece of ground copper, or a ground pad, that nothing joins to the largest piece."""
    ground = pour(lay)
    things = [t for t in (*lay.pins(), *lay.tracks, *lay.vias) if t.net == GND]
    nodes: list[tuple[str, Bits | Pin | Track | Via]] = [(s, p) for s in SIDES for p in ground[s].pieces()]
    count = len(nodes)
    nodes += [(TOP if isinstance(t, Pin) else getattr(t, "side", ""), t) for t in things]
    parent = list(range(len(nodes)))

    def root(n: int) -> int:
        while parent[n] != n:
            n = parent[n]
        return n

    for k, t in enumerate(things, count):
        spot = Bits(*lay.size, FINE)
        _paint(spot, t, 0.0)
        for n, (side, other) in enumerate(nodes[:k]):
            if isinstance(other, Bits):
                touching = _on(t, side) and bool(other & spot)
            else:
                touching = any(_on(t, s) and _on(other, s) for s in SIDES) and _meets(spot, other)
            if touching:
                parent[root(n)] = root(k)
    main = root(max(range(count), key=lambda n: nodes[n][1].area()))
    return next(((s, p) for n, (s, p) in enumerate(nodes) if root(n) != main and not isinstance(p, Via)), None)


def make(lay: Layout) -> Layout:
    """Find the tracks, tie the grounds, keep the result."""
    Router(lay).run()
    stitch(lay)
    lay.save()
    return lay
