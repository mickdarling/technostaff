"""The figure and tables of docs/OPEN_CROWN.md, and ``open_crown.json`` with every number it quotes."""

from __future__ import annotations

import json
import math
import time
from dataclasses import replace
from pathlib import Path

from . import open_crown as oc
from .demo import finite, rounded
from .figures import AQUA, BLUE, GRID, INK, MUTED, ORANGE, SURFACE, Axes, Svg
from .holodeck_figures import OUTLINE, PALE, WALL_FILL
from .holodeck_tables import _table

GLASS = "#dff3ef"


# --- figure ---------------------------------------------------------------------------------

def _plan(svg: Svg, cx: float, cy: float, k: float, pan: float) -> None:
    """The crown from above with the beam at ``pan`` degrees, to scale. The front wall is at the top."""
    crown, turn = oc.GEN1, math.radians(pan)

    def at(x: float, y: float) -> tuple[float, float]:
        return cx - k * y, cy - k * x

    def polar(r: float, a: float) -> tuple[float, float]:
        return at(r * math.cos(a), r * math.sin(a))

    svg.circle(cx, cy, k * crown.top[-1][0], WALL_FILL, OUTLINE, 1.2)
    image = (-crown.throw * math.cos(turn), -crown.throw * math.sin(turn))
    lo, hi = oc.picture_edges(crown, turn)

    def out(angle: float, length: float) -> tuple[float, float]:
        a = turn + angle
        return at(image[0] + length * math.cos(a), image[1] + length * math.sin(a))

    far = 180.0
    svg.path([at(*image), out(lo, far), out(hi, far)], fill=PALE, close=True, opacity=0.8)
    dark = [(a, b) for a, b in oc.shadows(crown, turn) if b > lo and a < hi]
    for a, b in dark:
        svg.path([out(a, 126.0), out(a, far), out(b, far), out(b, 126.0)], fill="#5b5b5b", close=True)
    svg.circle(cx, cy, k * crown.lid[-1][0], "none", OUTLINE, 1.2, dash="4 3")
    # Mirror at 45 degrees, seen from above: its slope is foreshortened, and its long side leans over the picture.
    slope = math.sqrt(0.5)
    half, wide, cut = 0.5 * crown.mirror_long, 0.5 * crown.mirror_wide, crown.corner
    shape = [(i * (half - (cut if n else 0.0)), j * (wide - (0.0 if n else cut)))
             for i, j, order in ((-1, 1, (1, 0)), (-1, -1, (0, 1)), (1, -1, (1, 0)), (1, 1, (0, 1))) for n in order]
    c, s = math.cos(turn), math.sin(turn)
    points = [(slope * (x + crown.mirror_shift), y) for x, y in shape]
    svg.path([at(x * c - y * s, x * s + y * c) for x, y in points], AQUA, 2.0, GLASS, close=True, opacity=0.92)
    for a, fin in crown.standing:  # pale: where it is deepest, above and below. Dark: what the light meets
        for shape, fill in ((fin, "#c9c9c9"), (fin.slim, INK)):
            svg.path([at(x * math.cos(a) - y * math.sin(a), x * math.sin(a) + y * math.cos(a))
                      for x, y in shape.outline()], fill, 1.0, fill, close=True)
    svg.circle(*at(*image), 5, SURFACE, BLUE, 2.2)
    if not dark:
        x, y = at(*image)
        svg.text(x, y + 36, "where the light seems to start", 11.5, INK, "middle", halo=True)
        svg.text(*at(8, 0), "mirror", 11.5, INK, "middle")
        x, y = polar(crown.fin.outer, crown.azimuths[3])
        svg.text(x + 8, y + 2, "fin", 11.5, INK, halo=True)
        x, y = polar(crown.cable.outer, crown.azimuths[crown.cable_fin])
        svg.text(x + 8, y + 10, "the cables' fin", 11.5, INK, halo=True)
        x, y = at(-46, -53)
        svg.text(x + 26, y + 4, "neck, below (dashed)", 11.5, MUTED, halo=True)
    for a, b in dark:
        x, y = out(0.5 * (a + b), far + 6)
        svg.text(x - 6, y - 2, "shadow", 11.5, INK, "end", halo=True)


def draw(path: Path) -> None:
    svg = Svg(1000, 640, "A crown that stands still while its mirror turns",
              "Two plans of the crown, with the beam between two fins and across one, a chart of the light the fins "
              "take against the mirror's turn, with the fins as first drawn for comparison, and a chart of the widest "
              "upright picture.")
    svg.heading("Four fins leave every wall clear. Between walls, one of them casts a thin dark bar",
                f"Above: the crown from above, to scale, {2 * oc.GEN1.top[-1][0]:.0f} mm across. Blue: the picture. "
                "Grey: a fin's shadow.")
    for cx, pan, title, line in ((250, 0.0, "At a wall", "nothing in the way"),
                                 (750, 38.0, "Toward a corner", "a bar 5 to 8 cm wide, 3 m away")):
        _plan(svg, cx, 268, 1.02, pan)
        svg.text(cx - 210, 92, title, 13, INK, weight="600")
        svg.text(cx - 210, 108, line, 12, MUTED)
    turns = list(range(0, 361, 2))
    left = Axes(svg, (66, 420, 400, 150), (0, 360), (0, 10))
    svg.text(24, 396, "Share of the picture that the fins take", 12.5, INK, weight="600")
    left.frame((), (0, 5, 10), fmt=lambda v: f"{v:g}%")
    right = Axes(svg, (566, 420, 400, 150), (0, 360), (0, 45))
    svg.text(524, 396, "Widest upright 16:9 picture", 12.5, INK, weight="600")
    right.frame((), (0, 15, 30, 45), fmt=lambda v: f"{v:g}°")
    for ax in (left, right):
        for v, name in ((0, "front"), (90, "left"), (180, "back"), (270, "right"), (360, "front")):
            svg.line(ax.px(v), ax.y, ax.px(v), ax.y + ax.h, GRID, dash="3 3")
            svg.text(ax.px(v), ax.y + ax.h + 18, name, 11.5, MUTED, "middle")
        svg.text(ax.x + ax.w / 2, ax.y + ax.h + 38, "where the mirror points", 12, MUTED, "middle")
    for crown, colour in ((oc.STRAIGHT, ORANGE), (oc.GEN1, BLUE)):
        left.plot(turns, [100 * oc.in_shadow(crown, math.radians(t)) for t in turns], colour, 2.0)
    left.legend((("now, hollow but for the cables' fin", BLUE), ("as first drawn", ORANGE)))
    turning = replace(oc.GEN1, turning=True)
    right.plot(turns, [oc.upright(t, turning) for t in turns], AQUA, 2.0)
    right.plot(turns, [oc.upright(t) for t in turns], BLUE, 2.0)
    svg.text(right.px(135), right.py(39) - 7, "projector turns with the mirror", 11.5, INK, "middle", halo=True)
    svg.text(right.px(90), right.py(23) + 38, "only the mirror turns", 11.5, INK, "middle", halo=True)
    svg.save(path)


# --- tables ----------------------------------------------------------------------------------------

def _pct(x: float, digits: int = 0) -> str:
    return f"{100 * x:.{digits}f}%"


def count(r: dict) -> list[str]:
    rows = [[f"**{n}**" if n == "4" else n, _pct(c["lost"], 1), _pct(c["worst"]), _pct(c["free"]),
             f"{c['clear_walls']} of 4"]
            for n, c in r["count"].items()]
    return _table(["Fins", "Light lost, average", "Worst direction", "Directions without any shadow",
                   "Walls clear at their middle"], rows)


def bar(r: dict) -> list[str]:
    """Of a fin 40 degrees beside the beam: at the picture's edge, where it is widest."""
    old, new = (r["bar"][k]["40"] for k in ("straight", "hollow"))
    rows = [[name, *(f"{b[a] - (b[less] if less else 0.0):.1f}°" for b in (old, new))]
            for name, a, less in (("2 mm of steel", "metal", ""), ("What covers it", "covered", "metal"),
                                  ("Its depth, seen a little from the side", "whole", "covered"))]
    return _table(["What makes it wide", "As first drawn", "Now"],
                  [*rows, ["**The bar**", *(f"**{b['whole']:.1f}°, {b['cm']:.0f} cm**" for b in (old, new))]])


NAMES = {"straight": "15 mm deep all the way, as first drawn", "knife, straight": "knife edges, 15 mm deep",
         "knife, hollow": "knife edges, 6 mm left", "round, 6 deep all the way": "6 mm deep all the way"}


def waist(r: dict) -> list[str]:
    rows = []
    for name, w in (r["waist"] | r["as_stiff"]).items():
        text = NAMES.get(name, f"hollow, {name} mm left")
        rows.append([f"**{text}**" if name == "6" else text, f"{w['thick_mm']:.1f}", f"{w['ahead_deg']:.1f}°",
                     f"{w['aside_deg']:.1f}°", _pct(w["elsewhere"], 1), f"{w['twist_hz']:.0f}", f"{w['sway_hz']:.0f}",
                     f"{w['grab_n']:.0f}"])
    return _table(["Three fins that are", "Thick, mm", "Bar, fin straight ahead", "Bar, fin 40° beside", "Light lost",
                   "Deck twists at, Hz", "Deck sways at, Hz", "Bends for good at, N"], rows)


def aim(r: dict) -> list[str]:
    tilts = [str(t) for t in oc.TILTS]
    rows = [[name[0].upper() + name[1:], *(_pct(a["out"][t][0]) for t in tilts), "{}° to +{}°".format(*a["limits_deg"])]
            for name, a in r["aim"].items()]
    return _table(["", *(f"{t}°".replace("-", "−") for t in tilts), "At least 90%"],
                  [[c.replace("-", "−") if i == len(row) - 1 else c for i, c in enumerate(row)] for row in rows])


def sheet(r: dict) -> list[str]:
    rows = [[f"**{name}**" if name.startswith("2 mm s") else name, f"{s['ahead_deg']:.1f}°", _pct(s["elsewhere"], 1),
             f"{s['twist_hz']:.0f}", f"{s['sway_hz']:.0f}", f"{s['grab_n']:.0f}", f"{s['grams']:.0f}"]
            for name, s in r["sheet"].items()]
    return _table(["All four of", "Bar, fin straight ahead", "Light lost", "Deck twists at, Hz", "Deck sways at, Hz",
                   "A hollow fin bends for good at, N", "All fins, g"], rows)


def round_a_fin(r: dict) -> list[str]:
    rows = [["straight behind a fin" if off == "0" else f"{off}° beside it", f"{abs(v['pan']):.1f}°",
             f"{v['clean']:.0f}°"]
            for off, v in r["round_a_fin"].items()]
    return _table(["The spot you want to light is", "Turn the mirror aside by",
                   "Clean picture round it, at least 3° to each side"], rows)


def ribbons(r: dict) -> list[str]:
    return _table(["Flat cable", "Carries", "Ways", "Wide, mm", "Length sold, mm"],
                  [[c.name[0].upper() + c.name[1:], c.carries, str(c.ways), f"{c.wide:.1f}", f"{c.long:.0f}"]
                   for c in oc.RIBBONS])


TABLES = (count, round_a_fin, bar, waist, sheet, aim, ribbons)


def report() -> dict:
    return oc.report()


def run(out: str, tables: bool = False) -> int:
    started = time.time()
    folder = Path(out)
    folder.mkdir(parents=True, exist_ok=True)
    result = rounded(finite(report()))
    draw(folder / "open_crown.svg")
    (folder / "open_crown.json").write_text(json.dumps(result, indent=2, allow_nan=False) + "\n")
    if tables:
        for make in TABLES:
            print(f"\n{make.__name__}\n", *make(result), sep="\n")
    print(f"Wrote a figure and open_crown.json to {folder}/ ({time.time() - started:.0f} s)")
    return 0
