"""Numbers, table and figure for the floor watch at the staff's foot (#101). ``python3 -m sim foot``."""

from __future__ import annotations

import json
import math
import time
from pathlib import Path
from typing import Any

from . import foot_watch as fw
from .demo import finite, rounded
from .figures import BLUE, CRITICAL, GRID, INK, MUTED, ORANGE, Svg
from .holodeck_tables import _table

MAPS = (fw.child(0.30), fw.cat(0.20))  # the lowest of each: the hardest to see from above


def report(step: float = 0.05, headings: int = 8, cell: float = 0.06) -> dict[str, Any]:
    ways = {}
    for w in fw.WAYS:
        near, far = fw.floor_seen(w)
        ways[w.name] = {"words": w.words, "new_sensors": w.parts, "height_m": w.height, "tilt_deg": w.tilt,
                        "floor_from_m": near, "floor_to_m": far,
                        "bodies": {b.name: fw.judge(w, b, headings, step) for b in fw.BODIES}}
    chosen = fw.CHOSEN
    maps = {b.name: fw.grid(chosen, b, cell) for b in MAPS}
    return {"chosen": chosen.name, "ways": ways, "maps": {k: rows for k, (rows, _) in maps.items()},
            "map_missed_m": {k: missed for k, (_, missed) in maps.items()}, "cell_m": cell,
            "standing_dark_to_m": fw.darkens_to(chosen),
            "rules": {"near_m": fw.NEAR, "ahead_m": fw.AHEAD, "margin_m": fw.MARGIN, "enough": fw.ENOUGH,
                      "reach_m": fw.REACH, "band_m": fw.BAND, "lit_m": list(fw.LIT), "lift_m": fw.LIFT},
            "zones": fw.table(chosen)}


def share(v: float | None) -> str:
    return "—" if v is None else f"{100 * v:.0f}%" if v < 0.995 or v == 1.0 else "99%"


def compare(result: dict[str, Any]) -> list[str]:
    """The ways side by side."""
    rows = []
    for w in result["ways"].values():
        b = list(w["bodies"].values())
        missed = [x["nearest_missed_m"] for x in b if x["nearest_missed_m"] is not None]
        floor = "not at all" if w["floor_from_m"] is None else f"{w['floor_from_m']:.2f} to {w['floor_to_m']:.2f} m"
        rows.append([w["words"], str(w["new_sensors"]), floor, f"{share(b[0]['caught'])}, {share(b[1]['caught'])}",
                     f"{share(b[2]['caught'])}, {share(b[3]['caught'])}",
                     f"{100 * min(missed):.0f} cm" if missed else "none"])
    return _table(["Sensors", "New", "Floor seen from the axis", "Children, head at 30 and 50 cm",
                   "Cats, head at 20 and 30 cm", "Nearest missed"], rows)


TABLES = (compare,)


# --- the figure ------------------------------------------------------------------------------------------------------

def _side(svg: Svg, x0: float, y0: float, k: float) -> None:
    """The staff from the side, with the crown's level sensors and the new band."""
    def at(x: float, z: float) -> tuple[float, float]:
        return x0 + k * x, y0 - k * z

    fx, fy = at(-0.18, 0.0)
    svg.line(fx, fy, at(1.18, 0.0)[0], fy, INK, 1.2)
    svg.rect(*at(-0.14, fw.LIFT), k * 0.28, k * fw.LIFT, fill=GRID, stroke=MUTED, width=0.8)
    svg.rect(*at(-fw.SHAFT, 1.44), k * 2 * fw.SHAFT, k * (1.44 - fw.LIFT), fill="#f2f2f2", stroke=INK, width=1.0)
    svg.rect(*at(-0.037, fw.GRIP[0][2]), k * 0.074, k * (fw.GRIP[0][2] - fw.GRIP[0][1]), fill=GRID, stroke=MUTED,
             width=0.8)
    svg.text(*at(0.06, 1.19), "grip", 11, MUTED)
    for (z, r, tilt, colour, far, words, where) in (
            (fw.CROWN[0], fw.CROWN[1], 0.0, MUTED, 0.42, "crown's sensors, level", (0.47, fw.CROWN[0])),
            (fw.BAND, 0.030, 60.0, BLUE, None, "new band, 60° down", (0.50, 1.02))):
        top, low = math.radians(tilt - 22.5), math.radians(tilt + 22.5)
        ends = []
        for a in (top, low):
            length = far if far else min(1.35, z / math.sin(a))
            ends.append(at(r + length * math.cos(a), z - length * math.sin(a)))
        sx, sy = at(r, z)
        svg.path([(sx, sy), *ends], fill=colour, opacity=0.16, close=True)
        for ex, ey in ends:
            svg.line(sx, sy, ex, ey, colour, 1.0)
        svg.circle(sx, sy, 3.5, fill=colour)
        svg.text(*at(*where), words, 11.5, colour, weight="bold")
    # a crawling child and a cat beside the staff
    svg.rect(*at(0.30, 0.42), k * 0.40, k * 0.20, fill=ORANGE, opacity=0.85, rx=6)
    svg.circle(*at(0.26, 0.30), k * 0.075, fill=ORANGE, opacity=0.85)
    for x in (0.36, 0.62):
        svg.line(*at(x, 0.23), *at(x, 0.0), ORANGE, 3.0, opacity=0.85)
    svg.rect(*at(0.74, 0.25), k * 0.36, k * 0.12, fill=ORANGE, opacity=0.6, rx=5)
    svg.circle(*at(0.72, 0.21), k * 0.05, fill=ORANGE, opacity=0.6)
    for x in (0.78, 1.06):
        svg.line(*at(x, 0.13), *at(x, 0.0), ORANGE, 2.0, opacity=0.6)
    svg.text(*at(0.38, 0.47), "child", 11, INK)
    svg.text(*at(0.84, 0.30), "cat", 11, INK)
    svg.line(*at(0.6, -0.02), *at(0.6, 0.66), INK, 1.0, dash="4 3")
    svg.text(*at(0.61, 0.69), "60 cm", 11, INK)


def _map(svg: Svg, cx: float, cy: float, k: float, rows: list[list[float | None]], cell: float, title: str,
         sensors: int) -> None:
    inner, outer = fw.LIT
    svg.circle(cx, cy, k * outer, fill="#f4f1e8", stroke="none")
    svg.circle(cx, cy, k * inner, fill="#ffffff", stroke="none")
    svg.text(cx, cy - k * outer - 12, title, 13, INK, "middle", "bold")
    n = len(rows) // 2
    for j, row in enumerate(rows):
        for i, v in enumerate(row):
            if v is None:
                continue
            colour = BLUE if v >= 1.0 else ORANGE if v > 0.0 else CRITICAL
            x, y = cx + k * ((i - n) * cell - 0.5 * cell), cy - k * ((j - n) * cell + 0.5 * cell)
            svg.rect(x + 0.6, y + 0.6, k * cell - 1.2, k * cell - 1.2, fill=colour, opacity=0.85)
    svg.circle(cx, cy, k * fw.NEAR, stroke=INK, width=1.2, dash="5 4")
    svg.circle(cx, cy, k * 0.14, fill=GRID, stroke=MUTED, width=0.8)
    svg.circle(cx, cy, k * fw.SHAFT, fill="#ffffff", stroke=INK, width=1.0)
    for s in range(sensors):
        a = math.radians(360.0 * s / sensors)
        svg.line(cx + k * 0.03 * math.cos(a), cy - k * 0.03 * math.sin(a), cx + k * 0.09 * math.cos(a),
                 cy - k * 0.09 * math.sin(a), BLUE, 2.2)


def draw(path: Path, result: dict[str, Any]) -> None:
    chosen = fw.CHOSEN
    svg = Svg(1000, 600, "Who the floor watch sees beside the staff's foot",
              "Five distance sensors below the grip, tipped 60 degrees down, and the places where a crawling child's "
              "or a cat's head can be within 60 cm of the staff.")
    svg.heading("A floor watch at the staff's foot (#101)",
                "Five more distance sensors below the grip, tipped 60° down. A square: a head there, facing eight ways")
    _side(svg, 66, 545, 262)
    cell = result["cell_m"]
    for (name, rows), cx in zip(result["maps"].items(), (566, 846)):
        _map(svg, cx, 272, 106, rows, cell, name[0].upper() + name[1:], len(chosen.sensors))
    y = 440
    for colour, words in ((BLUE, "seen, whichever way it faces: the light goes out"),
                          (ORANGE, "seen facing some ways only"), (CRITICAL, "not seen")):
        svg.rect(470, y - 10, 12, 12, fill=colour, opacity=0.85)
        svg.text(490, y, words, 12, INK)
        y += 21
    svg.circle(476, y - 4, 7, fill="#f4f1e8")
    svg.text(490, y, "floor that a floor mirror (#88, #97) can light", 12, INK)
    svg.text(24, 588, "Dashed: the 60 cm rule. Geometry only: how much of a zone a cat must fill, and dark coats, "
                      "are for the bench.", 11.5, MUTED)
    svg.save(path)


def run(out: str, tables: bool = False) -> int:
    started = time.time()
    folder = Path(out)
    folder.mkdir(parents=True, exist_ok=True)
    result = rounded(finite(report()))
    draw(folder / "foot_watch.svg", result)
    (folder / "foot_watch.json").write_text(json.dumps(result, indent=1, allow_nan=False) + "\n")
    if tables:
        for make in TABLES:
            print(f"\n{make.__name__}\n", *make(result), sep="\n")
    print(f"Wrote a figure and foot_watch.json to {folder}/ ({time.time() - started:.0f} s)")
    return 0
