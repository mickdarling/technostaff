"""The files that a board maker asks for: Gerber (RS-274X), Excellon holes, and two tables for fitting the parts.

Coordinates count in millimetres from the lower left corner of the board, seen from the parts' side. The other side is
not mirrored: that is how Gerber files are.
"""
from __future__ import annotations

import csv
import io
import math
from collections.abc import Sequence

from .bits import Point
from .layout import BOTTOM, FINE, GND, SIDES, TOP, VIA, Layout, Pin, Via, pour
from .strokes import letters

INK = 0.15  # mm, printed lines
MASK = 0.05  # the solder mask stays this far from a pad
DATE = "2026-12-31T00:00:00+00:00"

FILES = {  # ending: what it is, in Gerber's own words
    "F_Cu.gbr": "Copper,L1,Top", "B_Cu.gbr": "Copper,L2,Bot", "F_Mask.gbr": "Soldermask,Top",
    "B_Mask.gbr": "Soldermask,Bot", "F_Paste.gbr": "Paste,Top", "F_Silk.gbr": "Legend,Top", "Edge.gbr": "Profile,NP",
}


class Gerber:
    """One layer. Shapes come out in the order they were added."""

    def __init__(self, function: str, negative: bool = False):
        self.function, self.negative = function, negative
        self.tools: dict[str, int] = {}
        self.body: list[str] = []
        self.dark = True

    def _tool(self, shape: str) -> None:
        self.body.append(f"D{self.tools.setdefault(shape, len(self.tools) + 10)}*")

    @staticmethod
    def _at(p: Point) -> str:
        return f"X{round(p[0] * 1e6)}Y{round(p[1] * 1e6)}"

    def rect(self, x: float, y: float, w: float, h: float) -> None:
        self._tool(f"R,{w:.4f}X{h:.4f}")
        self.body.append(f"{self._at((x, y))}D03*")

    def disc(self, x: float, y: float, across: float) -> None:
        self._tool(f"C,{across:.4f}")
        self.body.append(f"{self._at((x, y))}D03*")

    def line(self, way: Sequence[Point], width: float) -> None:
        self._tool(f"C,{width:.4f}")
        self.body.append(f"{self._at(way[0])}D02*")
        self.body += [f"{self._at(p)}D01*" for p in way[1:]]

    def area(self, ring: Sequence[Point], dark: bool = True) -> None:
        if dark != self.dark:
            self.body.append("%LPD*%" if dark else "%LPC*%")
            self.dark = dark
        self.body += ["G36*", f"{self._at(ring[0])}D02*", *(f"{self._at(p)}D01*" for p in ring[1:]),
                      f"{self._at(ring[0])}D01*", "G37*"]

    def positive(self) -> None:
        if not self.dark:
            self.body.append("%LPD*%")
            self.dark = True

    def text(self) -> str:
        sense = "Negative" if self.negative else "Positive"
        head = ["%TF.GenerationSoftware,technostaff,hardware.pcb,1*%", f"%TF.CreationDate,{DATE}*%",
                f"%TF.FileFunction,{self.function}*%", f"%TF.FilePolarity,{sense}*%",
                "%TF.SameCoordinates,Original*%", "%FSLAX46Y46*%", "%MOMM*%", "%LPD*%", "G01*"]
        tools = [f"%ADD{n}{shape}*%" for shape, n in self.tools.items()]
        return "\n".join([*head, *tools, *self.body, "M02*"]) + "\n"


def _copper(lay: Layout, side: str, function: str) -> str:
    g = Gerber(function)
    for dark, ring in pour(lay)[side].outlines(0.8 * FINE):
        g.area(ring, dark)
    g.positive()
    for t in lay.tracks:
        if t.side == side:
            g.line(t.way, t.width)
    for v in lay.vias:
        g.disc(v.x, v.y, VIA[0])
    if side == TOP:
        for p in lay.pins():
            g.rect(p.x, p.y, p.w, p.h)
    return g.text()


def _mask(lay: Layout, side: str, function: str) -> str:
    """Openings in the solder mask: pads and screw holes. Vias are covered."""
    g = Gerber(function, negative=True)
    for hole in lay.holes:
        g.disc(hole.x, hole.y, hole.across + 2 * MASK)
    if side == TOP:
        for p in lay.pins():
            g.rect(p.x, p.y, p.w + 2 * MASK, p.h + 2 * MASK)
    return g.text()


def _paste(lay: Layout, function: str) -> str:
    g = Gerber(function)
    for p in lay.pins():
        g.rect(p.x, p.y, *p.paste)
    return g.text()


# --- print ------------------------------------------------------------------------------------------------------------

Box = tuple[float, float, float, float]


def _hit(a: Box, b: Box) -> bool:
    return a[0] < b[2] and b[0] < a[2] and a[1] < b[3] and b[1] < a[3]


def _about(x: float, y: float, text: str, tall: float, upright: bool) -> Box:
    w, h = (tall, 0.8 * tall * len(text)) if upright else (0.8 * tall * len(text), tall)
    return x - w / 2 - 0.1, y - h / 2 - 0.1, x + w / 2 + 0.1, y + h / 2 + 0.1


def legend(lay: Layout) -> tuple[list[tuple[str, float, float, float, bool]], list[list[Point]], list[str]]:
    """Texts (words, x, y, height, upright), lines, and the texts that found no room."""
    w, h = lay.size
    full: list[Box] = [(p.x - p.w / 2 - 0.15, p.y - p.h / 2 - 0.15, p.x + p.w / 2 + 0.15, p.y + p.h / 2 + 0.15)
                       for p in lay.pins()]
    full += [(k.x - k.head / 2, k.y - k.head / 2, k.x + k.head / 2, k.y + k.head / 2) for k in lay.holes]
    texts = [(t, x, y, tall, False) for t, x, y, tall in lay.marks]
    full += [_about(x, y, t, tall, False) for t, x, y, tall in lay.marks]
    lines, lost = [], []
    for ref in lay.places:  # a dot beside pin 1, and the outline where no pad is
        one = next(p for p in lay.pins() if p.ref == ref and p.pin == "1")
        cx, cy = lay.places[ref].x, lay.places[ref].y
        spots = [(one.x + dx * (one.w / 2 + 0.45), one.y + dy * (one.h / 2 + 0.45))
                 for dx, dy in ((-1, 0), (0, 1), (0, -1), (1, 0))]
        spots.sort(key=lambda s: -math.dist(s, (cx, cy)))
        for x, y in spots:
            box = (x - 0.25, y - 0.25, x + 0.25, y + 0.25)
            if not any(_hit(box, f) for f in full) and 0.4 < x < w - 0.4 and 0.4 < y < h - 0.4:
                lines.append([(x - 0.1, y), (x + 0.1, y)])
                full.append(box)
                break
        else:
            lost.append(f"pin 1 of {ref}")
    for ref in lay.places:
        words = f"{ref} {lay.titles[ref]}" if ref in lay.titles else ref
        left, low, right, high = lay.body(ref)
        found = None
        for off in (0.8, 1.2, 1.8, 2.5, 3.3, 4.2, 5.2, 6.4):
            for slide in (0.0, -1.0, 1.0, -2.0, 2.0, -3.0, 3.0):
                mx, my = 0.5 * (left + right), 0.5 * (low + high)
                for x, y, up in ((mx + slide, high + off, False), (mx + slide, low - off, False),
                                 (right + off, my + slide, True), (left - off, my + slide, True)):
                    box = _about(x, y, words, 1.0, up)
                    bodies = [lay.body(r) for r in lay.places]
                    if (box[0] > 0.3 and box[1] > 0.3 and box[2] < w - 0.3 and box[3] < h - 0.3
                            and not any(_hit(box, f) for f in (*full, *bodies))):
                        found = found or (words, x, y, 1.0, up)
            if found:
                break
        if found:
            texts.append(found)
            full.append(_about(*found[1:3], words, 1.0, found[4]))
        else:
            lost.append(words)
    return texts, lines, lost


def _silk(lay: Layout, function: str) -> str:
    g = Gerber(function)
    texts, lines, lost = legend(lay)
    assert not lost, f"no room to print {lost}"
    for words, x, y, tall, up in texts:
        for way in letters(words, x, y, tall, up):
            g.line(way, INK)
    for way in lines:
        g.line(way, 0.3)
    return g.text()


def _edge(lay: Layout, function: str) -> str:
    w, h = lay.size
    g = Gerber(function)
    g.line([(0, 0), (w, 0), (w, h), (0, h), (0, 0)], 0.1)
    return g.text()


# --- holes and tables -------------------------------------------------------------------------------------------------

def _drill(lay: Layout, plated: bool) -> str:
    holes: dict[float, list[Point]] = {}
    if plated:
        holes[VIA[1]] = [(v.x, v.y) for v in lay.vias]
    else:
        for k in lay.holes:
            holes.setdefault(k.across, []).append((k.x, k.y))
    tools = [d for d in sorted(holes) if holes[d]]
    kind = "Plated,1,2,PTH" if plated else "NonPlated,1,2,NPTH"
    out = ["M48", f"; #@! TF.CreationDate,{DATE}", f"; #@! TF.FileFunction,{kind}",
           "FMAT,2", "METRIC", *(f"T{n}C{d:.3f}" for n, d in enumerate(tools, 1)), "%", "G90", "G05"]
    for n, d in enumerate(tools, 1):
        out += [f"T{n}", *(f"X{x:.3f}Y{y:.3f}" for x, y in sorted(holes[d]))]
    return "\n".join([*out, "M30"]) + "\n"


def _table(rows: list[dict[str, str]]) -> str:
    out = io.StringIO()
    w = csv.DictWriter(out, list(rows[0]), lineterminator="\n")
    w.writeheader()
    w.writerows(rows)
    return out.getvalue()


def _middle(pins: list[Pin]) -> Point:
    """Of the box round a part's pads: where the machine that places it counts from."""
    return (0.5 * (min(p.x - p.w / 2 for p in pins) + max(p.x + p.w / 2 for p in pins)),
            0.5 * (min(p.y - p.h / 2 for p in pins) + max(p.y + p.h / 2 for p in pins)))


def positions(lay: Layout) -> str:
    rows = []
    for ref, at in lay.places.items():
        x, y = _middle([p for p in lay.pins() if p.ref == ref])
        rows.append({"Designator": ref, "Mid X": f"{x:.3f}mm", "Mid Y": f"{y:.3f}mm", "Layer": "Top",
                     "Rotation": str(90 * at.turn)})
    return _table(rows)


def parts(lay: Layout, orders: dict[str, dict[str, str]]) -> str:
    """``orders``: the lines of the master parts list, by id."""
    groups: dict[tuple[str, str, str], list[str]] = {}
    for ref, c in lay.board.components.items():
        value = ", ".join(filter(None, (c.value, lay.buy.get(ref))))
        groups.setdefault((c.part, value, lay.places[ref].land.name), []).append(ref)
    rows = []
    for (part, value, land), refs in groups.items():
        line = orders.get(part, {})
        exact = "see" not in line.get("mpn", "see")
        rows.append({"Comment": line["mpn"] if exact else value, "Designator": ",".join(refs), "Footprint": land,
                     "LCSC Part #": line.get("vendor_sku", "") if exact else ""})
    return _table(rows)


def files(lay: Layout, orders: dict[str, dict[str, str]]) -> dict[str, str]:
    """Every file of one board, by name."""
    n = lay.name
    return {
        f"{n}-F_Cu.gbr": _copper(lay, TOP, FILES["F_Cu.gbr"]),
        f"{n}-B_Cu.gbr": _copper(lay, BOTTOM, FILES["B_Cu.gbr"]),
        f"{n}-F_Mask.gbr": _mask(lay, TOP, FILES["F_Mask.gbr"]),
        f"{n}-B_Mask.gbr": _mask(lay, BOTTOM, FILES["B_Mask.gbr"]),
        f"{n}-F_Paste.gbr": _paste(lay, FILES["F_Paste.gbr"]),
        f"{n}-F_Silk.gbr": _silk(lay, FILES["F_Silk.gbr"]),
        f"{n}-Edge.gbr": _edge(lay, FILES["Edge.gbr"]),
        f"{n}-PTH.drl": _drill(lay, True),
        f"{n}-NPTH.drl": _drill(lay, False),
        f"{n}-positions.csv": positions(lay),
        f"{n}-parts.csv": parts(lay, orders),
    }


__all__ = ["FILES", "GND", "Gerber", "SIDES", "Via", "files", "legend", "parts", "positions"]
