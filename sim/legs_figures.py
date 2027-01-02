"""Numbers, tables and figure for legs that a foot pushes out (#92). ``python3 -m sim legs``."""

from __future__ import annotations

import json
import math
import time
from pathlib import Path
from typing import Any

from . import legs as lg
from .demo import finite, rounded
from .figures import AQUA, BLUE, CRITICAL, GRID, INK, MUTED, ORANGE, Axes, Svg
from .holodeck_tables import _table

COUNTS = (3, 4, 5)
CHOSEN = 3  # three feet stand on any floor
COLOURS = {3: ORANGE, 4: BLUE, 5: AQUA}


def report() -> dict[str, Any]:
    need = {str(n): {t: lg.reach_needed(n, t) for t in ("tip", "push", "knock", "level_push")} for n in COUNTS}
    stances = {}
    for n in COUNTS:
        reach = max(need[str(n)][t] for t in ("tip", "push", "knock"))
        st, u = lg.Stance(n, reach), lg.Umbrella.for_reach(reach)
        body = lg.with_legs(st, u)
        stances[str(n)] = {
            "reach_m": reach, "leg_m": u.length, "open_deg": u.open_angle, "sleeve_m": list(u.travel),
            "folded_top_m": u.folded_top, "mass_kg": u.mass_kg(n), "level": lg.steadiness(st, body),
            "sloped": lg.steadiness(st, body, lg.SLOPE), "sway": lg.sway(st, u, body),
            "uneven_mm": 1000 * lg.uneven(st, u, body), "rug_rocks_deg": lg.rocks(st, u, lg.RUG, body),
            "strut_N": u.strut_force(body.mass * lg.G), "strut_buckles_N": u.strut_buckles_at(),
            "leg_MPa": u.leg_stress(body.mass * lg.G) / 1e6}
    curves = {str(n): [[r / 100, lg.steadiness(lg.Stance(n, r / 100), slope=lg.SLOPE)["push_N"]]
                       for r in range(15, 61, 5)] for n in COUNTS}
    reach = stances[str(CHOSEN)]["reach_m"]
    short = lg.Umbrella(lg.Umbrella.for_reach(reach).length, arm=0.06, strut=0.072)
    body = lg.with_legs(lg.Stance(CHOSEN, reach), short)
    thin = lg.Umbrella(lg.Umbrella.for_reach(reach).length, tube=lg.THIN)
    on_thin = lg.with_legs(lg.Stance(CHOSEN, reach), thin)
    return {"staff": {"mass_kg": lg.STAFF[0], "cg_m": lg.STAFF[1]}, "need_m": need,
            "dock": {"mass_kg": lg.DOCK[0], "level": lg.dock(), "sloped": lg.dock(lg.SLOPE)},
            "stances": stances, "curves": curves,
            "short_struts": {"sleeve_m": list(short.travel), "strut_N": short.strut_force(body.mass * lg.G),
                             "strut_buckles_N": short.strut_buckles_at()},
            "thin_legs": {"mm": [1000 * d for d in lg.THIN], "leg_MPa": thin.leg_stress(on_thin.mass * lg.G) / 1e6,
                          "sway": lg.sway(lg.Stance(CHOSEN, reach), thin, on_thin)},
            "rules": {"slope_deg": lg.SLOPE, "steady_N": lg.STEADY_N, "knock_Ns": lg.BUMP_NS, "lean_deg": lg.LEAN_CUT,
                      "socket_m": lg.SOCKET, "push_at_m": lg.PUSH_AT, "rug_m": lg.RUG, "wall_m": lg.WALL}}


def stances(result: dict[str, Any]) -> list[str]:
    rows = []
    for n, s in result["stances"].items():
        flat = "any" if s["uneven_mm"] is None else f"up to {s['uneven_mm']:.1f} mm"
        rows.append([f"{n} legs", f"{100 * s['reach_m']:.1f} cm", f"{100 * s['leg_m']:.0f} cm",
                     f"{100 * s['folded_top_m']:.0f} cm", f"{s['sloped']['push_N']:.1f} N",
                     f"{s['sloped']['knock_Ns']:.1f} N s", flat, f"{s['sway']['Hz']:.1f} times a second",
                     f"{1000 * s['mass_kg']:.0f} g"])
    d = result["dock"]
    rows.append(["The dock, for comparison", f"{100 * lg.DOCK_RIM:.1f} cm", "—", "—", f"{d['sloped']['push_N']:.1f} N",
                 f"{d['sloped']['knock_Ns']:.1f} N s", "—", "—", f"{d['mass_kg']:.1f} kg"])
    return _table(["", "Feet from the axis", "Each leg", "Folded, they end at", "Steady push that tips it",
                   "Knock that tips it", "Every foot touches on a floor uneven by", "Sways", "Adds"], rows)


TABLES = (stances,)


def _side(svg: Svg, x0: float, y0: float, k: float, s: dict[str, Any]) -> None:
    """The staff's foot with three legs, folded on the left and open on the right. One leg points left. The other two
    point half to the right, one toward the reader and one away, and so cover each other at half their length."""
    u = lg.Umbrella(s["leg_m"])
    svg.line(x0 - 25, y0, x0 + 365, y0, INK, 1.2)
    for cx, angle, words in ((x0 + 10, 0.0, "folded"), (x0 + 250, u.open_angle, "open")):
        def at(x: float, z: float) -> tuple[float, float]:
            return cx + k * x, y0 - k * (z + (u.lift if angle else 0.0))

        svg.rect(*at(-0.0254, 0.75), k * 0.0508, k * 0.75, fill="#f2f2f2", stroke=INK, width=1.0)
        a = math.radians(angle)
        sleeve = u.sleeve_at(angle)
        svg.rect(*at(-0.034, sleeve + 0.012), k * 0.068, k * 0.024, fill=GRID, stroke=INK, width=0.8)
        svg.rect(*at(-0.034, u.hinge + 0.006), k * 0.068, k * 0.012, fill=GRID, stroke=INK, width=0.8)
        for side in (-1.0, 0.5):
            hx = side * lg.HINGE_R
            foot = (hx + side * u.length * math.sin(a), u.hinge + u.length * math.cos(a))
            arm = (hx + side * u.arm * math.sin(a), u.hinge + u.arm * math.cos(a))
            svg.line(*at(hx, u.hinge), *at(*foot), COLOURS[CHOSEN], 5.0)
            svg.line(*at(*arm), *at(side * 0.03, sleeve), MUTED, 2.0)
            svg.circle(*at(*foot), 4, fill=INK)
        svg.text(cx, y0 + 20, words, 12, INK, "middle", "bold")
        if angle:
            lx, ly = at(0.05, sleeve + 0.13)
            svg.text(lx, ly, "the sleeve:", 11, MUTED)
            svg.text(lx, ly + 14, "a foot pushes it down", 11, MUTED)
    svg.text(x0 + 10 + 22, y0 - k * (u.hinge + u.length) + 4, f"legs {100 * u.length:.0f} cm", 11, MUTED)


def draw(path: Path, result: dict[str, Any]) -> None:
    svg = Svg(1000, 520, "Legs that a foot pushes out",
              "How hard a push at shoulder height tips the staff on three, four or five legs, and three legs folded "
              "and open.")
    svg.heading("Legs that a foot pushes out (#92)",
                "Steady push at shoulder height that tips the staff, on a floor that slopes 3°")
    plot = Axes(svg, (70, 100, 430, 330), (0.15, 0.60), (0.0, 16.0))
    plot.frame([0.2, 0.3, 0.4, 0.5, 0.6], [0, 4, 8, 12, 16], "Feet from the staff's axis, m", "N",
               fmt=lambda v: f"{v:g}")
    svg.line(plot.px(0.15), plot.py(lg.STEADY_N), plot.px(0.60), plot.py(lg.STEADY_N), CRITICAL, 1.2, dash="5 4")
    svg.text(plot.px(0.595), plot.py(lg.STEADY_N) + 16, f"{lg.STEADY_N:g} N: leaning on it by accident", 11, CRITICAL,
             "end")
    dock = result["dock"]["sloped"]["push_N"]
    svg.line(plot.px(0.15), plot.py(dock), plot.px(0.60), plot.py(dock), MUTED, 1.0, dash="4 3")
    svg.text(plot.px(0.16), plot.py(dock) - 6, f"the dock: {dock:.1f} N", 11, MUTED)
    for n, points in result["curves"].items():
        xs, ys = [p[0] for p in points], [p[1] for p in points]
        plot.plot(xs, ys, COLOURS[int(n)], 2.0)
        svg.text(plot.px(xs[-1]) + 6, plot.py(ys[-1]) + 4, f"{n} legs", 12, INK, weight="bold")
        s = result["stances"][n]
        svg.circle(plot.px(s["reach_m"]), plot.py(s["sloped"]["push_N"]), 5, fill=COLOURS[int(n)], stroke="#ffffff",
                   width=2)
    svg.text(70, 488, "Dots: the least reach that passes all three tests, 12° of lean, 5 N and a 1 N s knock, on a "
                      "3° floor.", 11.5, MUTED)
    _side(svg, 600, 440, 400, result["stances"][str(CHOSEN)])
    svg.text(24, 510, "A hard floor: rubber feet, carpet and real hands are for a model and the bench.",
             11.5, MUTED)
    svg.save(path)


def run(out: str, tables: bool = False) -> int:
    started = time.time()
    folder = Path(out)
    folder.mkdir(parents=True, exist_ok=True)
    result = rounded(finite(report()))
    draw(folder / "legs.svg", result)
    (folder / "legs.json").write_text(json.dumps(result, indent=1, allow_nan=False) + "\n")
    if tables:
        for make in TABLES:
            print(f"\n{make.__name__}\n", *make(result), sep="\n")
    print(f"Wrote a figure and legs.json to {folder}/ ({time.time() - started:.0f} s)")
    return 0
