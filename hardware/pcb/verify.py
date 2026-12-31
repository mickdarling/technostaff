"""Read a board's finished files back and compare them with the netlist and with what a board maker can make.

This module does not look at the tracks or at the router. It reads the Gerber and drill files as a maker would, paints
them, follows the copper through the plated holes, and asks at every pin: which other pins does this reach? The answer
has to be the netlist of ``hardware.electrical.boards``, no more and no less. Where the pins are comes from the part
positions and the land patterns.
"""
from __future__ import annotations

import math
import re
from collections.abc import Iterator
from dataclasses import dataclass

from ..electrical.boards import NC
from .bits import Bits, Point
from .layout import GND, Layout, turned

STEP = 0.025
LEAST = {  # what the check insists on, mm. Dots are 0.025 mm, so it sees a gap of 0.2 as 0.175 or more
    "gap": 0.15, "width": 0.15, "ring": 0.13, "edge": 0.25, "hole to copper": 0.20, "hole to hole": 0.25,
    "mask web": 0.08}


@dataclass(frozen=True)
class Shape:
    """One thing drawn on a layer: a flash (``way`` has one point), a stroke, or an area."""

    dark: bool
    kind: str  # "C" round, "R" square, "area"
    size: tuple[float, ...]
    way: tuple[Point, ...]


def read_gerber(text: str) -> list[Shape]:
    """The part of RS-274X that these files use. Anything else is an error, not something to skip."""
    if "%FSLAX46Y46*%" not in text or "%MOMM*%" not in text or not text.rstrip().endswith("M02*"):
        raise ValueError("not a Gerber file in millimetres with six decimals")
    tools: dict[int, tuple[str, tuple[float, ...]]] = {}
    out: list[Shape] = []
    dark, area, tool, at = True, None, None, (0.0, 0.0)
    pen: list[Point] = []

    def lift() -> None:
        if len(pen) > 1:
            assert tool is not None and tools[tool][0] == "C", "only a round tool draws lines"
            out.append(Shape(dark, *tools[tool], tuple(pen)))
        pen.clear()

    for word in re.findall(r"%[^%]*%|[^*%\s]+\*", text):
        if word.startswith("%"):
            body = word.strip("%").rstrip("*")
            if body.startswith("AD"):
                m = re.fullmatch(r"ADD(\d+)([CR]),([\d.X]+)", body)
                if not m:
                    raise ValueError(f"unknown tool {body}")
                tools[int(m[1])] = m[2], tuple(float(v) for v in m[3].split("X"))
            elif body in ("LPD", "LPC"):
                lift()
                dark = body == "LPD"
            elif not body.startswith(("TF", "FS", "MO")):
                raise ValueError(f"unknown command {body}")
            continue
        word = word.rstrip("*")
        if word in ("G01", "M02"):
            lift()
        elif word == "G36":
            lift()
            area = []
        elif word == "G37":
            assert area and math.dist(area[0], area[-1]) < 1e-6, "an area has to close"
            out.append(Shape(dark, "area", (), tuple(area[:-1])))
            area = None
        elif re.fullmatch(r"D\d+", word) and int(word[1:]) >= 10:
            lift()
            tool = int(word[1:])
        elif m := re.fullmatch(r"X(-?\d+)Y(-?\d+)D0([123])", word):
            to = int(m[1]) / 1e6, int(m[2]) / 1e6
            if area is not None:
                assert m[3] != "3" and (m[3] == "1") == bool(area), "an area is one line"
                area.append(to)
            elif m[3] == "1":
                pen.extend([to] if pen else [at, to])
            else:
                lift()
                if m[3] == "3":
                    assert tool is not None
                    out.append(Shape(dark, *tools[tool], (to,)))
            at = to
        else:
            raise ValueError(f"unknown word {word}")
    return out


def read_drill(text: str) -> list[tuple[float, float, float]]:
    """Holes: x, y, diameter."""
    if "METRIC" not in text or not text.rstrip().endswith("M30"):
        raise ValueError("not a drill file in millimetres")
    sizes = {int(n): float(d) for n, d in re.findall(r"^T(\d+)C([\d.]+)$", text, re.M)}
    out, size = [], 0.0
    for line in text.split("\n%\n")[1].splitlines():
        if m := re.fullmatch(r"T(\d+)", line):
            size = sizes[int(m[1])]
        elif m := re.fullmatch(r"X(-?[\d.]+)Y(-?[\d.]+)", line):
            out.append((float(m[1]), float(m[2]), size))
    return out


def paint(shapes: list[Shape], size: Point) -> Bits:
    b = Bits(*size, STEP)
    for s in shapes:
        if s.kind == "area":
            b.polygon(s.way, s.dark)
        elif len(s.way) == 1:
            (x, y), w, h = s.way[0], s.size[0], s.size[-1]
            if s.kind == "C":
                b.disc(x, y, w / 2, s.dark)
            else:
                b.rect(x, y, w, h, 0.0, s.dark)
        else:
            for p, q in zip(s.way, s.way[1:]):
                b.line(p, q, s.size[0] / 2, s.dark)
    return b


def pads(lay: Layout) -> Iterator[tuple[str, str, Point]]:
    """Name, net and place of every pin, from the land patterns and the netlist."""
    for ref, at in lay.places.items():
        nets = {}
        for pin, net in lay.board.components[ref].pins.items():
            for number in lay.names.get(ref, {}).get(pin, pin).split():
                nets[number] = net
        for p in at.land.pads:
            dx, dy = turned((p.x, p.y), at.turn)
            yield f"{ref}.{p.pin}", nets.get(p.pin, GND), (at.x + dx, at.y + dy)


class Copper:
    """The copper of both sides as pieces, joined through the plated holes."""

    def __init__(self, sides: list[Bits], holes: list[tuple[float, float, float]]):
        self.pieces = [[p for p in side.pieces()] for side in sides]
        self.start = [0, len(self.pieces[0])]
        self.parent = list(range(sum(len(p) for p in self.pieces)))
        self.bare = []  # plated holes that do not touch copper on both sides
        for x, y, d in holes:
            on = [self.at(s, x + 0.5 * d + 0.05, y) for s in range(len(sides))]
            if None in on:
                self.bare.append((x, y))
                continue
            for n in on[1:]:
                self.parent[self.root(n)] = self.root(on[0])

    def at(self, side: int, x: float, y: float) -> int | None:
        return next((self.start[side] + n for n, p in enumerate(self.pieces[side]) if p.at(x, y)), None)

    def root(self, n: int) -> int:
        while self.parent[n] != n:
            n = self.parent[n]
        return n


def faults(lay: Layout, files: dict[str, str]) -> list[str]:
    """Everything that is wrong with the files. Empty for a board that can be ordered."""
    name, size = lay.name, lay.size
    layer = {k: read_gerber(files[f"{name}-{k}.gbr"])
             for k in ("F_Cu", "B_Cu", "F_Mask", "B_Mask", "F_Paste", "F_Silk", "Edge")}
    plated, bare = read_drill(files[f"{name}-PTH.drl"]), read_drill(files[f"{name}-NPTH.drl"])
    sides = [paint(layer["F_Cu"], size), paint(layer["B_Cu"], size)]
    copper = Copper(sides, plated)
    out = [f"the hole at {p} is not joined on both sides" for p in copper.bare]
    out += _nets(lay, copper)
    out += _shapes(sides, copper, size)
    out += _holes(sides, copper, plated, bare, size)
    out += _mask(lay, layer, bare, size)
    return out


def _nets(lay: Layout, copper: Copper) -> list[str]:
    out, net_at, home, seen = [], {}, {}, set()
    for pin, net, (x, y) in pads(lay):
        n = copper.at(0, x, y)
        if n is None:
            out.append(f"no copper at {pin}")
            continue
        n = copper.root(n)
        seen.add(n)
        if net == NC:
            net = f"nothing ({pin})"
        if net_at.setdefault(n, net) != net:
            out.append(f"{pin} joins {net} to {net_at[n]}")
        elif home.setdefault(net, n) != n:
            out.append(f"{pin} is cut off from the rest of {net}")
    loose = {copper.root(n) for n in range(len(copper.parent))} - seen
    if loose:
        out.append(f"{len(loose)} pieces of copper belong to no pin")
    return out


def _cut(b: Bits, piece: Bits, margin: float) -> tuple[Bits, Bits]:
    """Only the rows round a piece: most pieces are small."""
    rows = [j for j, r in enumerate(piece.rows) if r]
    m = int(margin / STEP) + 2
    a, z = max(0, rows[0] - m), min(b.ny, rows[-1] + 1 + m)
    return (Bits(b.width, (z - a) * STEP, STEP, b.rows[a:z]), Bits(b.width, (z - a) * STEP, STEP, piece.rows[a:z]))


def _place(b: Bits, below: int = 0) -> str:
    j, row = next((j, r) for j, r in enumerate(b.rows) if r)
    return f"({((row & -row).bit_length() - 1) * STEP:.2f}, {(j + below) * STEP:.2f})"


def _shapes(sides: list[Bits], copper: Copper, size: Point) -> list[str]:
    out = []
    for side, name in enumerate(("top", "bottom")):
        for n, piece in enumerate(copper.pieces[side][1:], 1):  # the largest is seen from all the others
            every, mine = _cut(sides[side], piece, LEAST["gap"])
            close = mine.grown(LEAST["gap"]) & (every - mine)
            if close:
                net = copper.root(copper.start[side] + n)
                strangers = [k for k, p in enumerate(copper.pieces[side]) if copper.root(copper.start[side] + k) != net
                             and _cut(p, piece, LEAST["gap"])[0] & close]
                if strangers:
                    out.append(f"{name}: less than {LEAST['gap']} mm between two nets near {_place(close)}")
        thin = sides[side] - sides[side].opened(LEAST["width"] / 2)
        for sliver in thin.pieces():
            if sliver.area() > 0.004:  # corners lose a dot or two
                out.append(f"{name}: copper thinner than {LEAST['width']} mm near {_place(sliver)}")
                break
        w, h = size
        m = LEAST["edge"]
        if sides[side] - Bits(w, h, STEP).rect(w / 2, h / 2, w - 2 * m, h - 2 * m):
            out.append(f"{name}: copper nearer than {m} mm to the board's edge")
    return out


def _holes(sides: list[Bits], copper: Copper, plated, bare, size: Point) -> list[str]:
    out = []
    for x, y, d in plated:
        need = Bits(*size, STEP).disc(x, y, d / 2 + LEAST["ring"])
        for side in range(2):
            if need - sides[side]:
                out.append(f"the hole at ({x}, {y}) has too thin a ring of copper")
    for x, y, d in bare:
        round_it = Bits(*size, STEP).disc(x, y, d / 2 + LEAST["hole to copper"])
        if any(round_it & s for s in sides):
            out.append(f"copper too near the screw hole at ({x}, {y})")
    every = [*plated, *bare]
    for n, (x, y, d) in enumerate(every):
        if min(x, y, size[0] - x, size[1] - y) < d / 2 + 0.3:
            out.append(f"the hole at ({x}, {y}) is too near the edge")
        for u, v, e in every[n + 1:]:
            if math.hypot(u - x, v - y) < 0.5 * (d + e) + LEAST["hole to hole"]:
                out.append(f"two holes touch near ({x}, {y})")
    return out


def _mask(lay: Layout, layer: dict[str, list[Shape]], bare, size: Point) -> list[str]:
    out = []
    openings, copper = paint(layer["F_Mask"], size), paint(layer["F_Cu"], size)
    paste, silk = paint(layer["F_Paste"], size), paint(layer["F_Silk"], size)
    wanted = [(x, y) for _, _, (x, y) in pads(lay)] + [(x, y) for x, y, _ in bare]
    if len(openings.pieces()) != len(wanted) or not all(openings.at(*p) for p in wanted):
        out.append("the openings in the solder mask are not one for each pad")
    if len(paint(layer["B_Mask"], size).pieces()) != len(bare):
        out.append("the back's solder mask is open somewhere else than at the screws")
    if paste - openings or paste - copper:
        out.append("solder paste beside a pad")
    if silk & openings.grown(0.05):
        out.append("printing on a pad")
    whole = Bits(*size, STEP).flipped()
    if silk.grown(0.2) - whole or not silk:
        out.append("printing over the edge")
    small = (openings.flipped() - openings.flipped().opened(LEAST["mask web"] / 2)).pieces()
    if any(p.area() > 0.004 for p in small):
        out.append("a web of solder mask too thin to hold")
    ring = layer["Edge"][0].way
    xs, ys = [p[0] for p in ring], [p[1] for p in ring]
    if ring[0] != ring[-1] or (min(xs), min(ys), max(xs), max(ys)) != (0.0, 0.0, *map(float, size)):
        out.append("the outline is not the board's")
    return out


# --- what a drawing cannot show ---------------------------------------------------------------------------------------

def carries(width: float, warmer: float = 10.0, thick: float = 0.035) -> float:
    """Amperes that a track on the outside may carry for this many kelvin more (IPC-2221)."""
    area = width * thick / 0.0254 ** 2  # square mils
    return 0.048 * warmer ** 0.44 * area ** 0.725


def _whole(k: float) -> float:
    """The complete elliptic integral of the first kind, K(k)."""
    a, b = 1.0, math.sqrt(1.0 - k * k)
    while abs(a - b) > 1e-12:
        a, b = 0.5 * (a + b), math.sqrt(a * b)
    return math.pi / (2.0 * a)


def pair_ohm(width: float, apart: float, ground: float, board: float = 4.4, thick: float = 0.035) -> float:
    """Differential impedance of two tracks beside each other, with ground copper at both sides on the same layer.

    Squaring the plane turns the wall between the tracks into a flat one, and what is left is one strip between two
    grounds, which has an exact answer. The copper's thickness is a usual correction (Gupta), good to some percent. The
    ground on the back, 1.6 mm away, and the solder mask are left out: both make it a little less.
    """
    more = 1.25 * thick / math.pi * (1.0 + math.log(4.0 * math.pi * width / thick)) if thick else 0.0
    a = 0.5 * (apart - more)
    b = a + width + more
    c = b + ground - more
    a, b, c = a * a, b * b, c * c
    k = math.sqrt((b - a) * c / (b * (c - a)))
    return 376.73 / math.sqrt(0.5 * (1.0 + board)) * _whole(math.sqrt(1.0 - k * k)) / _whole(k)


def ways(lay: Layout, net: str) -> dict[str, float]:
    """Millimetres of track on each side, for one net."""
    out = {"top": 0.0, "bottom": 0.0}
    for t in lay.tracks:
        if t.net == net:
            out[t.side] += sum(math.dist(p, q) for p, q in zip(t.way, t.way[1:]))
    return out
