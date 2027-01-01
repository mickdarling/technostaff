"""The figure and tables of docs/NEAR_GROUND.md, and ``near_ground.json`` with every number it quotes."""

from __future__ import annotations

import json
import os
import time
from pathlib import Path

from . import near_ground as ng
from .demo import finite, rounded
from .figures import AQUA, BLUE, GRID, INK, MUTED, ORANGE, Svg
from .holodeck_figures import OUTLINE, PALE, WALL_FILL
from .holodeck_tables import _table

WARM = "#fbd3bd"  # light step of the orange


# --- figure ---------------------------------------------------------------------------------

def _section(svg: Svg, cx: float, cy: float, k: float, second: ng.Downcast | None, el: float) -> None:
    """The crown cut down its middle, between two fins, to scale. ``cx, cy`` is the tilt axis on the page."""
    crown, low = ng.GEN1, -112.0

    def at(x: float, z: float) -> tuple[float, float]:
        return cx + k * x, cy - k * z

    lid = [*crown.lid, (crown.lid[-1][0], low)]
    svg.path([at(x, z) for x, z in lid] + [at(-x, z) for x, z in reversed(lid)], fill=WALL_FILL, close=True)
    setting = ng.setting(crown, second, 0.0, el)
    first, proj = setting.first, setting.first.proj
    colour = ORANGE if second else BLUE
    spot = at(0.0, -crown.throw)
    paths = []
    for v in range(6, proj.height, 12):
        fate, q, d = ng.follow(setting, 0.5 * proj.width, float(v), second)
        if fate == "floor":
            hit = first.trace(0.5 * proj.width, float(v))
            assert hit is not None
            bends = [(1000 * hit[0][0], 1000 * hit[0][2])] + ([(q[0], q[2])] if second else [])
            t = min((low - q[2]) / d[2], (112.0 - q[0]) / d[0])
            paths.append([spot, *(at(*b) for b in bends), at(q[0] + t * d[0], q[2] + t * d[2])])
    for line in [paths[round(i * (len(paths) - 1) / 6)] for i in range(7)]:
        svg.path(line, colour, 1.3, opacity=0.85)
    for side in (1, -1):  # the cut wall of the neck
        svg.path([at(side * x, z) for x, z in (*lid, (39.0, low), (39.0, -53.0), (16.5, -40.0))], fill=INK, close=True,
                 opacity=0.75)
    top = [(0.0, crown.top[0][1]), *crown.top, (75.0, 99.0), (0.0, 99.0)]
    svg.path([at(x, z) for x, z in top] + [at(-x, z) for x, z in reversed(top)], OUTLINE, 1.2, WALL_FILL, close=True)
    m, way = first.mirror_point, first.mirror_long
    ends = [(1000 * (m[0] + way[0] * (first.shift + s * first.half_len)),
             1000 * (m[2] + way[2] * (first.shift + s * first.half_len))) for s in (-1, 1)]
    svg.path([at(*e) for e in ends], AQUA, 4.0)
    if second:
        svg.path([at(x, second.height(x) + 1.6) for x in (second.inner - 1.0, second.outer + 1.0)], INK, 4.5)
        svg.path([at(x, second.height(x)) for x in (second.inner, second.outer)], AQUA, 3.0)
    svg.circle(*spot, 3.5, colour)


def _staff(svg: Svg, x0: float, ground: float, k: float) -> None:
    """The whole staff from the side, and where each mirror's light goes. ``k`` is pixels per metre."""
    def at(x: float, z: float) -> tuple[float, float]:
        return x0 + k * x, ground - k * z

    far = 1.72
    svg.rect(x0 - 24, ground, k * far + 24, 9, WALL_FILL)
    svg.line(x0 - 24, ground, x0 + k * far, ground, OUTLINE, 1.2)
    up = 1e-3 * ng.HEIGHT
    lights = ((None, ng.DOWN, PALE, BLUE), (ng.SECOND, 56.0, WARM, ORANGE))
    for second, el, pale, colour in lights:
        setting = ng.setting(ng.GEN1, second, 0.0, el)
        lit = []
        for v in range(4, 720, 4):
            fate, q, d = ng.follow(setting, 640.0, float(v), second)
            if fate == "floor":
                lit.append((ng.lands(q, d)[0], 1e-3 * q[0], up + 1e-3 * q[2]))
        near, edge = min(lit), max(lit)
        cut = min(1.0, (far - edge[1]) / (edge[0] - edge[1]))
        outer = (edge[1] + cut * (edge[0] - edge[1]), edge[2] * (1.0 - cut))
        corners = [at(*near[1:]), at(near[0], 0.0), at(min(edge[0], far), 0.0), at(*outer), at(*edge[1:])]
        svg.path(corners, fill=pale, close=True, opacity=0.75)
        svg.path(corners[:2], colour, 1.6)
        svg.line(corners[1][0], ground + 1.5, corners[2][0], ground + 1.5, colour, 5.0)
    svg.rect(x0 - 0.0254 * k, ground - 1.31 * k, 2 * 0.0254 * k, 1.31 * k, WALL_FILL, OUTLINE, 1.0)
    svg.rect(x0 - 0.042 * k, ground - 1.6 * k, 2 * 0.042 * k, 0.29 * k, WALL_FILL, OUTLINE, 1.0)
    svg.rect(x0 - 0.075 * k, ground - 1.76 * k, 2 * 0.075 * k, 0.03 * k, WALL_FILL, OUTLINE, 1.0)
    svg.rect(x0 - ng.DOCK * k, ground - 0.012 * k, 2 * ng.DOCK * k, 0.012 * k, INK)
    for x in (-0.066, 0.066):
        svg.line(*at(x, 1.58), *at(x, 1.735), OUTLINE, 1.6)


NAMES = {"0": ", between two fins", "45": ", toward a fin", "225": ", toward the cables"}


def _directions(svg: Svg, r: dict, x0: float, y0: float, wide: float) -> None:
    """For each direction, the floor that each mirror lights."""
    top, pitch = 2.0, 23.0

    def px(v: float) -> float:
        return x0 + wide * v / top

    rows = list(r["reach"].items())
    foot = y0 + pitch * len(rows)
    for k in range(0, 9):
        v = 0.25 * k
        svg.line(px(v), y0 - 4, px(v), foot, GRID)
        svg.text(px(v), foot + 17, f"{v:g} m", 11.5, MUTED, "middle")
    for i, (room, row) in enumerate(rows):
        y = y0 + pitch * i
        svg.text(x0 - 12, y + 13, f"{room}°" + NAMES.get(room, ""), 11.5, INK, "end")
        svg.rect(px(row["from_m"]), y + 2, px(row["to_m"]) - px(row["from_m"]), 7, ORANGE)
        svg.rect(px(row["first_from_m"]), y + 10, px(top) - px(row["first_from_m"]), 7, BLUE)
        svg.line(px(row["today_m"]), y, px(row["today_m"]), y + 19, INK, 2.2)
    svg.line(px(0.0), y0 - 4, px(0.0), foot, OUTLINE)
    svg.text(x0 + wide / 2, foot + 36, "distance from the middle of the staff, along the floor. "
             "The thin bars that the fins draw are left out", 12, MUTED, "middle")


def draw(path: Path, r: dict) -> None:
    svg = Svg(1000, 743, "Light on the floor round the staff's foot",
              "Two sections of the crown, today's and one with a second mirror; the whole staff from the side with the "
              "light of both; and a chart of the floor that each mirror lights, by direction.")
    reach = r["reach"].values()
    was, now = max(x["today_m"] for x in reach), max(x["from_m"] for x in reach)
    svg.heading(f"A second mirror brings the picture from {was:.3g} m to {now:.3g} m from the staff",
                "The neck hides the floor from the first mirror. Sent up instead, the light meets a fixed mirror and "
                "comes down outside the neck.")
    for cx, name, line, second, el in (
            (134, "Today", "past the rim of the neck", None, ng.DOWN),
            (434, "With a second mirror", "over the top, past everything", ng.SECOND, 56.0)):
        svg.text(cx - 110, 88, name, 13, INK, weight="600")
        svg.text(cx - 110, 104, line, 12, MUTED)
        _section(svg, cx, 262, 1.42, second, el)
    svg.text(214, 212, "mirror, at its", 11.5, INK, halo=True)
    svg.text(214, 226, "lower stop", 11.5, INK, halo=True)
    svg.text(512, 196, "second mirror", 11.5, INK, halo=True)
    svg.text(400, 232, "first mirror", 11.5, INK, "end", halo=True)
    svg.text(400, 246, "tipped up", 11.5, INK, "end", halo=True)
    for cx in (134, 434):
        svg.text(cx, 440, "neck, with the projector", 11.5, MUTED, "middle")
    svg.text(642, 88, "The whole staff", 13, INK, weight="600")
    svg.text(642, 104, "blue: today. Orange: one position of both mirrors", 12, MUTED)
    _staff(svg, 666, 438, 180.0)
    svg.text(24, 482, "Where a strip of picture 20 cm wide can lie, by direction", 12.5, INK, weight="600")
    x = 410.0
    for colour, words, step in ((ORANGE, "second mirror", 122.0), (BLUE, "first mirror, new lower stop", 200.0)):
        svg.rect(x, 474, 18, 7, colour)
        svg.text(x + 24, 482, words, 12, INK)
        x += step
    svg.line(x + 6, 469, x + 6, 486, INK, 2.2)
    svg.text(x + 16, 482, "begins here today", 12, INK)
    _directions(svg, r, 168, 502, 800)
    svg.save(path)


# --- tables ----------------------------------------------------------------------------------------

def _cm(x: float | None) -> str:
    """To half a centimetre, as far as the search goes."""
    return "none" if x is None else f"{round(200 * x) / 2:g} cm" if x < 0.9975 else f"{x:.2f} m"


def _pct(x: float) -> str:
    return "under 1%" if 0.0 < x < 0.01 else f"{100 * x:.0f}%"


def limits(r: dict) -> list[str]:
    rows = [[name[0].upper() + name[1:], *(f"{v['today'][0]:.1f}°, {_cm(v['today'][1])}",
                                           f"{v['second'][0]:.1f}°, {_cm(v['second'][1])}")]
            for name, v in r["limits"].items()]
    return _table(["If only this were in the way", "Today: steepest light, and where it lands",
                   "With the second mirror"], rows)


def reach(r: dict) -> list[str]:
    rows = [[f"{room}°" + NAMES.get(room, ""), _cm(v["today_m"]),
             f"**{_cm(v['from_m'])}**", _cm(v["to_m"]), _cm(v["first_from_m"])] for room, v in r["reach"].items()]
    return _table(["Direction", "Begins today", "Begins with the second mirror", "Second mirror ends",
                   "First mirror takes over from"], rows)


def ways(r: dict) -> list[str]:
    rows = [[f"**{name}**" if "Second" in name else name, *(_cm(v) for v in w["strip_m"].values()),
             _cm(w["first_light_m"])] for name, w in r["ways"].items()]
    return _table(["", "Between two fins", "Toward a fin", "To the side", "Nearest single ray"], rows)


def by_tilt(r: dict) -> list[str]:
    rows = [[f"**{t}°**" if float(t) == ng.SECOND.tilt else f"{t}°", _cm(max(v["from_m"])), _cm(v["to_m"])]
            for t, v in r["by_tilt"].items()]
    return _table(["Second mirror leans by", "Begins", "Ends, at the earliest"], rows)


def fins(r: dict) -> list[str]:
    hollow, cables = r["fins"]["bar_m"], r["fins"]["bar_cables_m"]
    rows = [[f"{float(far):g} m from the staff", f"{100 * hollow[far]:.1f} cm", f"{100 * cables[far]:.1f} cm"]
            for far in hollow]
    return _table(["Stays dark", "Behind a hollow fin", "Behind the fin with the cables"], rows)


def positions(r: dict) -> list[str]:
    rows = [[f"{el}°", _pct(p["floor"]), _pct(p["up"]), f"{_cm(p['near_m'])} to {_cm(p['far_m'])}", _cm(p["wide_m"])]
            for el, p in r["positions"].items()]
    return _table(["First mirror sends the light up at", "Of the picture, on the floor", "Misses, and goes up",
                   "On the floor from and to", "Width"], rows)


def picture(r: dict) -> list[str]:
    def row(name: str, v: dict) -> list[str]:
        return [name, f"{v['path']:.2f} m", f"{v['steep']:.0f}°", f"{v['along']:.1f} × {v['across']:.1f} mm",
                f"{v['beam']:.1f} mm", f"{v['lux']:.1f} lux"]

    p = r["picture"]
    rows = [row(f"Floor, {float(far):g} m out, second mirror", v) for far, v in p["floor"].items()]
    rows += [row("Floor, 2 m out, today", p["floor_2m"])]
    rows += [row(f"Wall, {z} m off, today", v) for z, v in p["wall"].items()]
    return _table(["Where", "Path of the light", "Meets it at", "One pixel", "One laser spot", "Full white"], rows)


def upward(r: dict) -> list[str]:
    names = {"today": "Today", "second": "With the second mirror"}
    rows = [[names[k], *(_pct(v) for v in c["out"].values()), f"+{c['limit_deg']}°"] for k, c in r["ceiling"].items()]
    return _table(["Of an ordinary picture, aimed up", "20°", "30°", "40°", "At least 90% up to"], rows)


TABLES = (limits, reach, fins, ways, by_tilt, positions, picture, upward)


def report() -> dict:
    return ng.report(min(4, os.cpu_count() or 1))


def run(out: str, tables: bool = False) -> int:
    started = time.time()
    folder = Path(out)
    folder.mkdir(parents=True, exist_ok=True)
    result = rounded(finite(report()))
    draw(folder / "near_ground.svg", result)
    (folder / "near_ground.json").write_text(json.dumps(result, indent=2, allow_nan=False) + "\n")
    if tables:
        for make in TABLES:
            print(f"\n{make.__name__}\n", *make(result), sep="\n")
    print(f"Wrote a figure and near_ground.json to {folder}/ ({time.time() - started:.0f} s)")
    return 0
