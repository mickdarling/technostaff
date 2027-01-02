"""Numbers, table and figure for the floor watch at the staff's foot (#101). ``python3 -m sim foot``."""

from __future__ import annotations

import json
import math
import os
import time
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path
from typing import Any

from . import foot_watch as fw
from .demo import finite, rounded
from .figures import BLUE, CRITICAL, GRID, INK, MUTED, ORANGE, Svg
from .holodeck_tables import _table

MAPS = (fw.child(0.30), fw.cat(0.20))  # the lowest of each: the hardest to see from above
CELL = 0.06  # m: one square of a map
SCATTERED = 500  # bodies of each kind, anywhere within 60 cm
EVERYBODY = (*fw.BODIES, *fw.RESTING)


HARDER = (fw.ENOUGH, 0.35, 0.50)  # shares of a zone that a thing may have to fill
ASKEW = (-2.0, -1.0, 1.0, 2.0)  # degrees: a band that was printed or fitted a little wrong


def _out(w: fw.Way) -> float:
    return math.hypot(*w.sensors[0].at[:2])


def _turned(w: fw.Way) -> float:
    return math.degrees(math.atan2(w.sensors[0].at[1], w.sensors[0].at[0]))


def _part(job: tuple[str, str, int]) -> Any:
    """One piece of the report, for a worker of its own."""
    what, way, k = job
    w = fw.BY_NAME[way]
    if what == "judge":
        return fw.judge(w, fw.BODIES[k])
    if what == "map":
        return fw.grid(w, MAPS[k], CELL)
    if what == "seams":  # k counts the bodies, and then starts again with a harder assumption
        kept = fw.ENOUGH
        try:
            fw.ENOUGH = HARDER[k // len(EVERYBODY)]
            return fw.seams(fw.ring("fresh", "", len(w.sensors), w.height or 0.0, _out(w), w.tilt or 0.0, _turned(w)),
                            EVERYBODY[k % len(EVERYBODY)])
        finally:
            fw.ENOUGH = kept
    if what == "askew":
        tilt = (w.tilt or 0.0) + ASKEW[k // len(EVERYBODY)]
        return fw.seams(fw.ring("askew", "", len(w.sensors), w.height or 0.0, _out(w), tilt, _turned(w)),
                        EVERYBODY[k % len(EVERYBODY)])
    if what == "scattered":
        return fw.scattered(w, EVERYBODY[k], SCATTERED, seed=101 + k)
    return fw.darkens_to(w)


def report() -> dict[str, Any]:
    chosen = fw.CHOSEN
    jobs = [("judge", w.name, k) for w in fw.WAYS for k in range(len(fw.BODIES))]
    jobs += [("seams", w.name, k) for w in fw.WAYS if w.parts for k in range(len(EVERYBODY))]
    jobs += [("seams", chosen.name, k) for k in range(len(EVERYBODY), len(HARDER) * len(EVERYBODY))]
    jobs += [("askew", chosen.name, k) for k in range(len(ASKEW) * len(EVERYBODY))]
    jobs += [("map", chosen.name, k) for k in range(len(MAPS))]
    jobs += [("scattered", chosen.name, k) for k in range(len(EVERYBODY))] + [("standing", chosen.name, 0)]
    with ProcessPoolExecutor(min(4, os.cpu_count() or 1)) as pool:
        done = dict(zip(jobs, pool.map(_part, jobs)))
    ways = {}
    for w in fw.WAYS:
        near, far = fw.floor_seen(w)
        ways[w.name] = {"words": w.words, "new_sensors": w.parts, "height_m": w.height, "tilt_deg": w.tilt,
                        "floor_from_m": near, "floor_to_m": far,
                        "blocked_zones": sum(z.calm < 0.4 for zones in w.watching for z in zones),
                        "seams_missed_m": min(done["seams", w.name, k]
                                              for k in range(len(EVERYBODY))) if w.parts else None,
                        "bodies": {b.name: done["judge", w.name, k] for k, b in enumerate(fw.BODIES)}}
    maps = {b.name: done["map", chosen.name, k] for k, b in enumerate(MAPS)}
    return {"chosen": chosen.name, "ways": ways, "maps": {k: rows for k, (rows, _) in maps.items()},
            "map_missed_m": {k: missed for k, (_, missed) in maps.items()}, "cell_m": CELL,
            "scattered": {b.name: done["scattered", chosen.name, k] for k, b in enumerate(EVERYBODY)},
            "harder": {f"{e:g}": min(done["seams", chosen.name, j * len(EVERYBODY) + k] for k in range(len(EVERYBODY)))
                       for j, e in enumerate(HARDER)},
            "askew": {f"{a:+g}": min(done["askew", chosen.name, j * len(EVERYBODY) + k] for k in range(len(EVERYBODY)))
                      for j, a in enumerate(ASKEW)},
            "standing_dark_to_m": done["standing", chosen.name, 0],
            "rules": {"near_m": fw.NEAR, "ahead_m": fw.AHEAD, "margin_m": fw.MARGIN, "enough": fw.ENOUGH,
                      "reach_m": fw.REACH, "band_m": chosen.height, "lit_m": list(fw.LIT), "lift_m": fw.LIFT},
            "zones": fw.table(chosen)}


def share(v: float | None) -> str:
    return "—" if v is None else f"{100 * v:.0f}%" if v < 0.995 or v == 1.0 else "99%"


def compare(result: dict[str, Any]) -> list[str]:
    """The ways side by side."""
    rows = []
    for w in result["ways"].values():
        b = list(w["bodies"].values())
        missed = [m for m in (w["seams_missed_m"], *(x["nearest_missed_m"] for x in b)) if m is not None]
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
    for low, high in fw.BLADE_ROWS:
        for side in (-1, 1):
            svg.rect(*at(fw.SHAFT if side > 0 else -fw.BLADE_TIP, high), k * (fw.BLADE_TIP - fw.SHAFT),
                     k * (high - low), fill=MUTED, opacity=0.6)
    svg.text(*at(0.06, 0.90), "cooling blades", 11, MUTED)
    for (z, r, tilt, colour, far, words, where) in (
            (fw.CROWN[0], fw.CROWN[1], 0.0, MUTED, 0.42, "crown's sensors, level", (0.47, fw.CROWN[0])),
            (fw.WATCH, fw.OUT, fw.CHOSEN.tilt or 0.0, BLUE, None, f"new band, {fw.CHOSEN.tilt:g}° down",
             (0.42, 0.80))):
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
    svg.text(*at(0.37, 0.305), "child", 11, INK)
    svg.text(*at(0.85, 0.17), "cat", 11, INK)
    svg.line(*at(0.6, -0.02), *at(0.6, 0.58), INK, 1.0, dash="4 3")
    svg.text(*at(0.61, 0.56), "60 cm", 11, INK)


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
              f"Seven distance sensors on the tube below the blades, tipped {fw.DOWN:.0f} degrees down, and the places "
              "where a crawling child's or a cat's head can be within 60 cm of the staff.")
    svg.heading("A floor watch at the staff's foot (#101)",
                f"Seven more distance sensors on the tube, tipped {fw.DOWN:.0f}° down. A square: a head there, facing "
                "eight ways")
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
