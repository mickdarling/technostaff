"""The figure and tables of docs/CAM_CROWN.md, and ``cam_crown.json`` with every number it quotes."""

from __future__ import annotations

import json
import os
import time
from pathlib import Path

from . import cam_crown as cam
from .demo import finite, rounded
from .figures import BLUE, GRID, INK, MUTED, ORANGE, Svg
from .holodeck_tables import _table

WAYS = {"today": "The crown to be built", "76": "Flashlight crown, #76", "88": "Mirror under the yoke, #88",
        "97": "Cam and ring, #97"}


# --- figure ----------------------------------------------------------------------------------------------------------

def _plot(svg: Svg, x: float, y: float, w: float, h: float, xs: tuple[float, float], top: float, ticks, unit: str):
    """Empty axes: aims from left to right. Returns the function from values to the page."""
    def at(a: float, v: float) -> tuple[float, float]:
        return x + w * (a - xs[0]) / (xs[1] - xs[0]), y + h * (1.0 - v / top)

    for v in ticks:
        svg.line(x, at(0, v)[1], x + w, at(0, v)[1], GRID, 1.0)
        svg.text(x - 7, at(0, v)[1] + 4, f"{v:g}{unit}", 11.5, MUTED, "end")
    return at


def _curve(svg: Svg, x: float, y: float) -> None:
    at = _plot(svg, x, y, 340.0, 190.0, (-75.0, 120.0), 30.0, (0, 10, 20, 30), "")
    bands = ((cam.LOW, 34.0, "walls and floor"), (36.0, cam.HIGH_UP, "ring"), (109.0, 114.0, "straight up"))
    for lo, hi, words in bands:
        svg.rect(at(lo, 0)[0], y, at(hi, 0)[0] - at(lo, 0)[0], 190.0, "#f3f5f8")
        svg.text(0.5 * (at(lo, 0)[0] + at(hi, 0)[0]), y - 6, words, 11.5, MUTED, "middle")
    svg.path([at(e, cam.CAM.back(cam.facing(e))) for e in range(round(cam.LOW), 115)], ORANGE, 2.4)
    for e in (-60, -30, 0, 30, 60, 90):
        svg.text(at(e, 0)[0], y + 208, f"{e}°" if e <= 0 else f"+{e}°", 11.5, MUTED, "middle")


def _walls(svg: Svg, r: dict, x: float, y: float) -> None:
    at = _plot(svg, x, y, 340.0, 190.0, (-50.0, 40.0), 100.0, (0, 25, 50, 75, 100), "%")
    lines = {k: [(float(e), 100.0 * v) for e, v in r["walls"][k].items()] for k in WAYS}
    svg.path([at(*p) for p in lines["today"]], INK, 1.8)
    svg.path([at(*p) for p in lines["76"]], MUTED, 1.6, dash="2 3")
    svg.path([at(*p) for p in lines["88"]], BLUE, 1.8, dash="6 3")
    svg.path([at(*p) for p in lines["97"]], ORANGE, 2.6)
    for e in (-40, -20, 0, 20, 40):
        svg.text(at(e, 0)[0], y + 208, f"{e}°" if e <= 0 else f"+{e}°", 11.5, MUTED, "middle")
    names = ((INK, "", "crown to be built"), (MUTED, "2 3", "flashlight, #76"), (BLUE, "6 3", "under the yoke, #88"),
             (ORANGE, "", "cam and ring, #97"))
    for k, (colour, dash, words) in enumerate(names):
        svg.line(x + 92, y + 112 + 17 * k, x + 118, y + 112 + 17 * k, colour, 2.2, dash)
        svg.text(x + 124, y + 116 + 17 * k, words, 12, INK)


def _directions(svg: Svg, r: dict, x0: float, y0: float, wide: float) -> None:
    """For each direction: where a strip 20 cm wide can lie."""
    far = 1.4

    def px(v: float) -> float:
        return x0 + wide * min(v, far) / far

    rows = [("ahead", "0"), ("15° aside", "15"), ("30°", "30"), ("45°, over a fin", "45"), ("60°", "60"), ("75°", "75"),
            ("to the side", "90")]
    for v in (0.0, 0.2, 0.4, 0.6, 0.8, 1.0, 1.2, 1.4):
        svg.line(px(v), y0 - 4, px(v), y0 + 20 * len(rows), GRID, 1.0)
        svg.text(px(v), y0 + 20 * len(rows) + 16, f"{v:g} m", 11.5, MUTED, "middle")
    for k, (words, key) in enumerate(rows):
        y, v = y0 + 20 * k, r["reach"][key]
        svg.text(x0 - 10, y + 11, words, 12, INK, "end")
        svg.rect(px(v["from_m"]), y + 1, px(v["to_m"]) - px(v["from_m"]), 6, ORANGE)
        svg.rect(px(v["first_from_m"]), y + 9, px(far) - px(v["first_from_m"]), 6, BLUE)


def draw(path: Path, r: dict) -> None:
    svg = Svg(1000, 600, "What the cam and the ring do",
              "Three charts: how far the cam holds the mirror behind its axis for every aim; the share of the picture "
              "that leaves four different crowns; and where on the floor a strip of picture can lie, by direction.")
    svg.heading("What the cam and the ring do", "One crown for walls, ceiling and the floor at its own foot. It has "
                "the two motors that the crown has today.")
    svg.text(24, 88, "The cam: millimetres from the tilt axis to the mirror, by aim", 12.5, INK, weight="600")
    _curve(svg, 60, 124)
    svg.text(516, 88, "Share of the picture that gets out of the crown, by aim", 12.5, INK, weight="600")
    _walls(svg, r, 560, 124)
    svg.text(24, 382, "Where a strip of picture 20 cm wide can lie on the floor, by direction", 12.5, INK, weight="600")
    for x, colour, words in ((500.0, ORANGE, "over the ring"),
                             (624.0, BLUE, "straight from the first mirror, and on outward")):
        svg.rect(x, 374, 18, 7, colour)
        svg.text(x + 24, 382, words, 12, INK)
    _directions(svg, r, 150, 402, 800)
    svg.save(path)


# --- tables -----------------------------------------------------------------------------------------------------------

def _pct(x: float) -> str:
    return f"{100 * x:.0f}%"


def _cm(x: float) -> str:
    return f"{round(200 * x) / 2:g} cm" if x < 0.9975 else f"{x:.2f} m"


def _up(el: str) -> str:
    return f"+{el}°" if float(el) > 0 else f"{el}°"


def walls(r: dict) -> list[str]:
    els = list(r["walls"]["today"])
    rows = [[f"{_up(e)}", *(_pct(r["walls"][k][e]) for k in WAYS)] for e in els]
    rows.append(["highest aim with 90%", *(_up(str(r["highest"][k])) for k in WAYS)])
    return _table(["Aim", *WAYS.values()], rows)


def reach(r: dict) -> list[str]:
    names = {"0": "ahead", "45": "45°, over a fin", "90": "to the side", "180": "behind"}
    return _table(["Direction", "The ring's light begins", "and ends", "Direct light begins", "Dark between them"],
                  [[names.get(k, f"{k}°"), _cm(v["from_m"]), _cm(v["to_m"]), _cm(v["first_from_m"]),
                    _cm(v["hole_m"]) if v["hole_m"] > 0.0 else "nothing"] for k, v in r["reach"].items()])


def circles(r: dict) -> list[str]:
    return _table(["Circle on the floor", "By the ring", "Directly", "By one or the other"],
                  [[_cm(float(k)), *(_pct(v[n]) for n in ("ring", "direct", "either"))]
                   for k, v in r["around"].items()])


def leans(r: dict) -> list[str]:
    return _table(["Lean of the mirrors", "The ring's light begins", "and ends", "Dark after it",
                   "Highest aim at a wall with 90%"],
                  [[f"{k}°", _cm(v["from_m"]), _cm(v["to_m"]), _cm(v["hole_m"]), f"+{v['highest']}°"]
                   for k, v in r["lean"].items()])


def pieces(r: dict) -> list[str]:
    names = {"88 front": "Mirror under the yoke, #88", "front": "Ring, ahead", "side": "Ring, to the side",
             "corner": "Ring, over a fin"}
    return _table(["One position", "Largest piece without a break", "From the staff", "Share of the picture used"],
                  [[words, f"{100 * (p['far_m'] - p['near_m']):.0f} × {100 * p['wide_m']:.0f} cm",
                    f"{100 * p['near_m']:.0f} to {100 * p['far_m']:.0f} cm", _pct(p["share"])]
                   for key, words in names.items() for p in (r["in_one_piece"][key],)])


def still(r: dict) -> list[str]:
    return _table(["Aim", "Shift by the cam, if nobody corrected it", "Left: the slot, 0.03 mm",
                   "Left: the slides, 0.15 mrad", "Left: the encoder", "One pixel"],
                  [[_up(k), *(f"{v[n]:.{d}f} mm" for n, d in (("jump_mm", 1), ("groove_mm", 2), ("slide_mm", 1),
                                                              ("encoder_mm", 1), ("pixel_mm", 1)))]
                   for k, v in r["cam"]["picture"].items()])


def spots(r: dict) -> list[str]:
    from . import near_ground as ng

    wall = ng.wall(3.0)
    rows = [[f"Floor, {_cm(float(k))}", f"{v['along']:.1f} × {v['across']:.1f} mm", f"{v['beam']:.1f} mm",
             f"{v['lux']:.1f} lx"] for k, v in r["floor"]["look"].items()]
    return _table(["Where", "Pixel, outward × across", "Width of the light", "Full white"],
                  [*rows, ["Wall, 3 m", f"{wall.along:.1f} × {wall.across:.1f} mm", f"{wall.beam:.1f} mm",
                           f"{wall.lux:.1f} lx"]])


def fates(r: dict) -> list[str]:
    names = {"0": "ahead", "45": "over a fin", "90": "to the side"}
    return _table(["Mirror turned", "Aimed up at", "On the floor", "Past the ring, up", "Stays in the crown"],
                  [[names[k.split()[0]], f"{k.split()[1]}°", *(_pct(v[n]) for n in ("floor", "up", "crown"))]
                   for k, v in r["floor"]["fates"].items()])


TABLES = (walls, reach, circles, leans, pieces, still, spots, fates)


def report() -> dict:
    return cam.report(min(8, os.cpu_count() or 1))


def run(out: str, tables: bool = False) -> int:
    started = time.time()
    folder = Path(out)
    folder.mkdir(parents=True, exist_ok=True)
    result = rounded(finite(report()))
    draw(folder / "cam_crown.svg", result)
    (folder / "cam_crown.json").write_text(json.dumps(result, indent=2, allow_nan=False) + "\n")
    if tables:
        for make in TABLES:
            print(f"\n{make.__name__}\n", *make(result), sep="\n")
    print(f"Wrote a figure and cam_crown.json to {folder}/ ({time.time() - started:.0f} s)")
    return 0
