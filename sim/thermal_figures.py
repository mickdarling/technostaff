"""Figures for docs/THERMAL_RADIATOR.md, and ``radiator.json`` with every number it quotes."""

from __future__ import annotations

import json
import math
import time
from pathlib import Path

from . import thermal
from .demo import rounded
from .figures import BLUE, CRITICAL, GRID, INK, MUTED, ORANGE, SURFACE, Axes, Svg
from .holodeck_figures import OUTLINE, PALE
from .thermal import ALL_W, BAND, COLLAR, COMPUTE_W, FOOT, GOAL_HELD, LIMIT_HELD, NECK, ROOM, SHAFT, SPIGOT
from .thermal_tables import MINE, all_tables

METAL, PART_FILL = "#c9ced6", "#ececec"

# Order of the bars, and the name each option goes by here.
BARS = (("bare_065", "Bare aluminium, 0.065 in wall", "today's Balanced build"),
        ("bare_049", "Bare aluminium, 0.049 in wall", "today's Light build"),
        ("bare_carbon", "Bare carbon", "no radiator"),
        ("rings_carbon", "Ring fins", "carbon tube below"),
        ("smooth_carbon", "Same collar without fins", "carbon tube below"),
        (MINE, "Vertical fins", "carbon tube below"),
        ("along_065", "Vertical fins", "aluminium tube below"))


def draw_compare(options: dict, path: Path) -> None:
    """How warm each shaft gets, and what it weighs."""
    svg = Svg(960, 512, "Radiator options: temperature rise and weight",
              "Bars for seven shafts: hottest touchable metal above the room at 13 and 25 watts, and weight.")
    svg.heading("Vertical fins run coolest; ring fins do little more than bare tube",
                f"Hottest metal a hand can reach, with the heat going into the shaft in a {ROOM:.0f} °C room")
    top, pitch, bottom = 124, 46, 124 + 46 * len(BARS)
    left = Axes(svg, (236, top, 400, pitch * len(BARS)), (0, 60), (0, 1))
    right = Axes(svg, (700, top, 200, pitch * len(BARS)), (0, 1250), (0, 1))
    for ax, ticks, label in ((left, range(0, 61, 10), "K above the room"), (right, (0, 500, 1000), "grams")):
        for v in ticks:
            svg.line(ax.px(v), top - 6, ax.px(v), bottom, GRID if v else OUTLINE)
            svg.text(ax.px(v), bottom + 18, f"{v:,}", 11.5, MUTED, "middle")
        svg.text(ax.x + ax.w / 2, bottom + 38, label, 12, MUTED, "middle")
    svg.text(left.x, 90, "Hottest metal", 13, INK, weight="600")
    svg.text(right.x, 90, "Weight of the shaft", 13, INK, weight="600")
    for limit, colour, words, anchor in ((GOAL_HELD, MUTED, f"{GOAL_HELD:.0f} °C goal", "end"),
                                         (LIMIT_HELD, CRITICAL, f"{LIMIT_HELD:.0f} °C touch limit", "start")):
        x = left.px(limit - ROOM)
        svg.line(x, top - 14, x, bottom, colour, 1.5, "5 4")
        svg.text(x + (-3 if anchor == "end" else 3), top - 18, words, 11.5, INK, anchor)
    for n, (key, name, below) in enumerate(BARS):
        got, y = options[key], top + pitch * n
        chosen = "600" if key == MINE else "normal"
        svg.text(left.x - 12, y + 17, name, 12.5, INK, "end", weight=chosen)
        svg.text(left.x - 12, y + 32, below, 11.5, MUTED, "end")
        for dy, w, fill in ((5, COMPUTE_W, BLUE), (20, ALL_W, PALE)):
            rise = got[f"{w:g}"]["touch_K"]
            end = left.px(rise)
            svg.rect(left.x, y + dy, end - left.x, 13, fill, rx=2)
            if rise > 60:  # broken bar
                svg.path([(end - 22, y + dy + 15), (end - 16, y + dy - 2)], SURFACE, 4)
                if w == COMPUTE_W:
                    svg.text(end - 30, y + dy + 11, f"{rise:.0f} K, far off the scale", 11.5, SURFACE, "end")
                continue
            svg.text(end + 5, y + dy + 11, f"{rise:.0f}", 11.5, INK if fill == BLUE else MUTED, halo=True)
        svg.rect(right.x, y + 10, right.px(got["grams"]) - right.x, 18, BLUE, rx=2)
        svg.text(right.px(got["grams"]) + 5, y + 23, f"{got['grams']:,.0f} g", 11.5, INK, halo=True)
    x = left.x
    for fill, words in ((BLUE, f"{COMPUTE_W:.0f} W, what the computer makes"),
                        (PALE, f"{ALL_W:.0f} W, all of Gen 1")):
        svg.rect(x, bottom + 52, 12, 10, fill, rx=2)
        svg.text(x + 17, bottom + 61, words, 11.5, INK)
        x += 34 + 6.1 * len(words)
    svg.save(path)


def _slot_arc(cx: float, cy: float, k: float, r: float, start: float, stop: float, steps: int = 6):
    return [(cx + k * r * math.cos(start + (stop - start) * i / steps),
             cy - k * r * math.sin(start + (stop - start) * i / steps)) for i in range(steps + 1)]


def _fin_outline(cx: float, cy: float, k: float) -> list[tuple[float, float]]:
    """The finned section seen from above, in millimetres scaled by ``k``; the front slot points right."""
    root, tip, half = 5e2 * COLLAR.root, 5e2 * COLLAR.tip, 5e2 * COLLAR.thick
    turn, points = 2 * math.pi / COLLAR.count, []
    for n in range(COLLAR.count):
        a = (n + 0.5) * turn
        foot = math.asin(half / root)
        points += _slot_arc(cx, cy, k, root, a - turn + foot, a - foot)
        for s in range(9):  # the tip is a full half-round
            b = -math.pi / 2 + math.pi * s / 8
            x, y = tip - half + half * math.cos(b), half * math.sin(b)
            points.append((cx + k * (x * math.cos(a) - y * math.sin(a)),
                           cy - k * (x * math.sin(a) + y * math.cos(a))))
    return points


def _arrow(svg: Svg, points, colour: str, width: float = 2.0) -> None:
    svg.path(points, colour, width)
    (x0, y0), (x1, y1) = points[-2:]
    a = math.atan2(y1 - y0, x1 - x0)
    head = [(x1 + size * math.cos(a + turn), y1 + size * math.sin(a + turn))
            for size, turn in ((7, 0), (4.2, 2), (4.2, -2))]
    svg.path(head, fill=colour, close=True)


def _note(svg: Svg, tip, label, lines: tuple[str, ...], anchor: str = "start") -> None:
    svg.line(*tip, *label, MUTED, 1)
    svg.circle(*tip, 2, MUTED)
    x = label[0] + (4 if anchor == "start" else -4)
    for i, words in enumerate(lines):
        svg.text(x, label[1] + 4 + 14 * i, words, 12, INK, anchor, halo=True)


def _plan(svg: Svg, cx: float, cy: float, k: float) -> None:
    """Section through the heat shoe, looking down the shaft."""
    svg.path(_fin_outline(cx, cy, k), INK, 1.2, METAL, close=True)
    svg.circle(cx, cy, k * 5e2 * COLLAR.bore, SURFACE, INK, 1.2)
    bore, flat = 23.55, 11.0
    reach = math.acos(flat / bore)
    svg.path(_slot_arc(cx, cy, k, bore, -reach, reach, 24), INK, 1.2, "#e2b9a4", close=True)
    # Processor module on its carrier, on the sled's web; the accelerator board behind.
    for x, w, deep, fill in ((9.8, 17, 1.2, "#8a8f98"), (8.2, 40, 1.6, PART_FILL), (2.0, 41, 1.6, PART_FILL),
                             (-4, 44, 3, "#dfe6ee"), (-9.6, 35.5, 1.6, PART_FILL)):
        svg.rect(cx + k * x, cy - k * w / 2, k * deep, k * w, fill, OUTLINE, 0.8)
    for side in (-1, 1):  # heat runs round the wall, and out along every fin
        r = 24.9
        _arrow(svg, _slot_arc(cx, cy, k, r, side * math.radians(66), side * math.radians(150), 16), ORANGE, 2.6)
    for n in range(COLLAR.count):
        a = (n + 0.5) * 2 * math.pi / COLLAR.count
        _arrow(svg, [(cx + k * r * math.cos(a), cy - k * r * math.sin(a)) for r in (28, 34)], ORANGE, 1.6)

    _note(svg, (cx + k * 17, cy + k * 6), (cx + k * 44, cy + k * 16),
          ("Heat shoe, 6061,", "covers 62° each side"))
    _note(svg, (cx + k * 10.4, cy - k * 2), (cx + k * 44, cy - k * 8), ("Processor and", "thermal pad"))
    fin = 1.5 * 2 * math.pi / COLLAR.count
    _note(svg, (cx + k * 36 * math.cos(fin), cy - k * 36 * math.sin(fin)), (cx + k * 44, cy - k * 27),
          (f"{COLLAR.count} fins, {1e3 * COLLAR.thick:.0f} mm thick,", "every edge a full half-round"))
    a = -2 * 2 * math.pi / COLLAR.count
    _note(svg, (cx + k * 31 * math.cos(a), cy - k * 31 * math.sin(a)), (cx + k * 37, cy + k * 34),
          (f"Slot {1e3 * COLLAR.slot_root:.1f} mm wide, {1e3 * COLLAR.tall:.0f} mm deep:", "air rises through it"))
    svg.text(24, cy - k * 45, "Heat runs round the wall,", 12, INK)
    svg.text(24, cy - k * 45 + 14, "then out along each fin", 12, INK)
    svg.line(24 + 62, cy - k * 45 + 20, cx - k * 11.5, cy - k * 22.2, MUTED, 1)
    svg.circle(cx - k * 11.5, cy - k * 22.2, 2, MUTED)
    svg.text(cx, cy + k * 51, f"Ø{1e3 * COLLAR.tip:.0f} over the fins, flush with the camera ring", 12, MUTED,
             "middle")


def _elevation(svg: Svg, ax: Axes, x: float) -> None:
    """The collar and its neighbours from the front, to the same height scale as the curves."""
    def box(low: float, high: float, wide: float, fill: str, rx: float = 0.0) -> None:
        k = ax.h / (ax.yr[1] - ax.yr[0])
        svg.rect(x - 0.5 * k * wide, ax.py(high), k * wide, ax.py(low) - ax.py(high), fill, INK, 1, rx)

    base = SHAFT + FOOT - SPIGOT - NECK - COLLAR.length - BAND
    fins = base + BAND
    box(ax.yr[0], base, 0.0508, "#6b6f76")  # carbon
    box(0.90, 1.008, 0.058, "#b98a5e", 3)  # wooden grip sleeve
    box(fins - 0.002, fins + COLLAR.length + NECK, COLLAR.root, METAL)
    box(base, base + BAND, 0.0572, METAL)
    k = ax.h / (ax.yr[1] - ax.yr[0])
    for n in range(COLLAR.count // 2):  # fins on the near side
        a = (n + 0.5) * math.pi / (COLLAR.count // 2)
        across = COLLAR.tip * k * 0.5 * math.cos(a)
        svg.rect(x + across - 1, ax.py(fins + COLLAR.length), 2, k * COLLAR.length, "#8d949e")
    box(SHAFT + FOOT - SPIGOT, 1.40, 0.076, PART_FILL, 2)


def draw_section(options: dict, path: Path) -> None:
    """The collar cut across, and how warm the shaft is at each height."""
    svg = Svg(960, 560, "Finned radiator: section and temperatures",
              "Left, a section through the collar at the heat shoe. Right, the collar beside temperature curves.")
    drop = options["bare_065"][f"{COMPUTE_W:g}"], options[MINE][f"{COMPUTE_W:g}"]
    svg.heading("The heat stays at the top of the shaft, and the grip stays cool",
                f"{COMPUTE_W:.0f} W from the computer through the heat shoe. "
                "The staff is drawn with the radiator fitted")
    svg.text(24, 88, "Section at the heat shoe, from above", 13, INK, weight="600")
    _plan(svg, 208, 316, 4.1)

    svg.text(604, 88, "Warmest side of the shaft at each height", 13, INK, weight="600")
    ax = Axes(svg, (680, 112, 250, 390), (0, 30), (0.60, 1.42))
    for v in (0, 10, 20, 30):
        svg.line(ax.px(v), ax.y, ax.px(v), ax.y + ax.h, GRID if v else OUTLINE)
        svg.text(ax.px(v), ax.y + ax.h + 18, str(v), 11.5, MUTED, "middle")
    svg.text(ax.x + ax.w / 2, ax.y + ax.h + 38, "K above the room", 12, MUTED, "middle")
    for v in (0.6, 0.8, 1.0, 1.2, 1.4):
        svg.text(604, ax.py(v) + 4, f"{v:.1f} m", 11.5, MUTED, "end")
    _elevation(svg, ax, 642)
    svg.text(642, ax.py(0.954) + 4, "grip", 11.5, SURFACE, "middle")
    x = ax.px(LIMIT_HELD - ROOM)
    svg.line(x, ax.y, x, ax.y + ax.h, CRITICAL, 1.5, "5 4")
    svg.text(x + 14, ax.y - 6, f"{LIMIT_HELD:.0f} °C limit", 11.5, INK, "middle")
    for key, colour in (("bare_065", ORANGE), (MINE, BLUE)):
        curve = [(t, z + FOOT) for z, t, _ in thermal.temperatures(thermal.shafts()[key], COMPUTE_W)["profile"]
                 if ax.yr[0] <= z + FOOT <= SHAFT + FOOT]
        ax.plot([t for t, _ in curve], [z for _, z in curve], colour, 2.4)
    svg.text(ax.px(3.4), ax.py(0.955), "Finned collar,", 12, INK, halo=True)
    svg.text(ax.px(3.4), ax.py(0.955) + 14, "carbon below", 12, INK, halo=True)
    svg.text(ax.px(14.6), ax.py(0.70), "Bare aluminium", 12, INK, halo=True)
    svg.text(ax.px(14.6), ax.py(0.70) + 14, "shaft today", 12, INK, halo=True)
    bare, finned = (d["touch_K"] for d in drop)
    svg.text(ax.px(1), ax.py(1.375), f"Peaks: {bare:.0f} K bare, {finned:.0f} K with fins", 12, MUTED, halo=True)
    svg.save(path)


def run(out: str, tables: bool = False) -> int:
    started = time.time()
    folder = Path(out)
    folder.mkdir(parents=True, exist_ok=True)
    result = rounded(thermal.report())
    draw_compare(result["options"], folder / "radiator_thermal_compare.svg")
    draw_section(result["options"], folder / "radiator_section.svg")
    (folder / "radiator.json").write_text(json.dumps(result, indent=2, allow_nan=False) + "\n")
    if tables:
        for name, lines in all_tables(result).items():
            print(f"\n{name}\n", *lines, sep="\n")
    print(f"Wrote two figures and radiator.json to {folder}/ ({time.time() - started:.0f} s)")
    return 0
