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
CHOSEN = (4, None)  # four legs, at the reach they need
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
            "sloped": lg.steadiness(st, body, lg.SLOPE), "strut_N": u.strut_force(body.mass * lg.G),
            "strut_buckles_N": u.strut_buckles_at(), "leg_MPa": u.leg_stress(body.mass * lg.G) / 1e6}
    curves = {str(n): [[r / 100, lg.steadiness(lg.Stance(n, r / 100), slope=lg.SLOPE)["push_N"]]
                       for r in range(15, 71, 5)] for n in COUNTS}
    short = lg.Umbrella.for_reach(stances["4"]["reach_m"])
    short = lg.Umbrella(short.length, arm=0.06, strut=0.072)
    body = lg.with_legs(lg.Stance(4, stances["4"]["reach_m"]), short)
    return {"staff": {"mass_kg": lg.Body().mass, "cg_m": lg.Body().cg}, "dock": lg.dock(), "need_m": need,
            "stances": stances, "curves": curves,
            "short_struts": {"sleeve_m": list(short.travel), "strut_N": short.strut_force(body.mass * lg.G),
                             "strut_buckles_N": short.strut_buckles_at()},
            "rules": {"slope_deg": lg.SLOPE, "steady_N": lg.STEADY_N, "knock_Ns": lg.BUMP_NS, "lean_deg": lg.LEAN_CUT,
                      "socket_m": lg.SOCKET, "push_at_m": lg.PUSH_AT}}


def stances(result: dict[str, Any]) -> list[str]:
    rows = []
    for n, s in result["stances"].items():
        lo, hi = s["sleeve_m"]
        rows.append([f"{n} legs", f"{100 * s['reach_m']:.1f} cm", f"{100 * s['leg_m']:.0f} cm",
                     f"{s['sloped']['tip_deg']:.1f}°", f"{s['sloped']['push_N']:.1f} N",
                     f"{s['sloped']['knock_Ns']:.1f} N s",
                     f"{100 * lo:.0f} → {100 * hi:.0f} cm", f"{1000 * s['mass_kg']:.0f} g"])
    d = result["dock"]
    rows.append(["The dock, for comparison", "13.6 cm", "—", f"{d['tip_deg']:.1f}°", f"{d['push_N']:.1f} N",
                 f"{d['knock_Ns']:.1f} N s", "—", "7.6 kg"])
    return _table(["", "Feet from the axis", "Each leg", "Tips at, on a 3° floor", "Steady push that tips it",
                   "Knock that tips it", "The sleeve, folded → open", "Adds"], rows)


TABLES = (stances,)


def _side(svg: Svg, x0: float, y0: float, k: float, s: dict[str, Any]) -> None:
    """The staff's foot with four legs, folded on the left and open on the right."""
    u = lg.Umbrella(s["leg_m"])
    svg.line(x0 - 20, y0, x0 + 390, y0, INK, 1.2)
    for cx, angle, words in ((x0 + 60, 0.0, "folded, for walking"), (x0 + 250, u.open_angle, "open")):
        def at(x: float, z: float) -> tuple[float, float]:
            return cx + k * x, y0 - k * (z + (u.lift if angle else 0.0))

        svg.rect(*at(-0.0254, 0.75), k * 0.0508, k * 0.75, fill="#f2f2f2", stroke=INK, width=1.0)
        a = math.radians(angle)
        sleeve = u.sleeve_at(angle)
        svg.rect(*at(-0.034, sleeve + 0.012), k * 0.068, k * 0.024, fill=GRID, stroke=INK, width=0.8)
        svg.rect(*at(-0.034, u.hinge + 0.006), k * 0.068, k * 0.012, fill=GRID, stroke=INK, width=0.8)
        for side in (-1, 1):
            hx = side * lg.HINGE_R
            foot = (hx + side * u.length * math.sin(a), u.hinge + u.length * math.cos(a))
            arm = (hx + side * u.arm * math.sin(a), u.hinge + u.arm * math.cos(a))
            svg.line(*at(hx, u.hinge), *at(*foot), BLUE, 4.0)
            svg.line(*at(*arm), *at(side * 0.03, sleeve), MUTED, 2.0)
            svg.circle(*at(*foot), 4, fill=INK)
        svg.text(cx, y0 + 20, words, 12, INK, "middle", "bold")
        if angle:
            lx, ly = at(0.04, sleeve + 0.11)
            svg.text(lx, ly, "the sleeve:", 11, MUTED)
            svg.text(lx, ly + 14, "a foot pushes it down", 11, MUTED)
    svg.text(x0 + 60 + 40, y0 - k * (u.hinge + u.length) + 4, f"legs {100 * u.length:.0f} cm", 11, MUTED)


def draw(path: Path, result: dict[str, Any]) -> None:
    svg = Svg(1000, 520, "Legs that a foot pushes out",
              "How hard a push at shoulder height tips the staff on three, four or five legs, and four legs folded and "
              "open.")
    svg.heading("Legs that a foot pushes out (#92)",
                "Steady push at shoulder height that tips the staff, on a floor that slopes 3°")
    plot = Axes(svg, (70, 100, 430, 330), (0.15, 0.70), (0.0, 16.0))
    plot.frame([0.2, 0.3, 0.4, 0.5, 0.6, 0.7], [0, 4, 8, 12, 16], "Feet from the staff's axis, m", "N",
               fmt=lambda v: f"{v:g}")
    svg.line(plot.px(0.15), plot.py(lg.STEADY_N), plot.px(0.70), plot.py(lg.STEADY_N), CRITICAL, 1.2, dash="5 4")
    svg.text(plot.px(0.69), plot.py(lg.STEADY_N) + 16, f"{lg.STEADY_N:g} N: leaning on it by accident", 11, CRITICAL,
             "end")
    dock = result["dock"]["push_N"]
    svg.line(plot.px(0.15), plot.py(dock), plot.px(0.70), plot.py(dock), MUTED, 1.0, dash="4 3")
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
    _side(svg, 560, 440, 480, result["stances"]["4"])
    svg.text(24, 510, "Rigid parts on a hard floor: rubber feet, carpet and real hands are for a model and the bench.",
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
