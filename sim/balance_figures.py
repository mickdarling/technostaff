"""The figure and tables of docs/LEGLESS_STAFF.md, and ``balance.json`` with every number it quotes."""

from __future__ import annotations

import json
import math
import time
from pathlib import Path

from . import balance
from .balance import DOCK_FLOOR, DOCK_RIM, PARKED, RIM_AT, TOP, Beam
from .demo import finite, rounded
from .figures import BLUE, CRITICAL, GRID, INK, MUTED, ORANGE, Axes, Svg
from .holodeck_figures import OUTLINE, WALL_FILL
from .holodeck_tables import _table

METAL, DARK = "#c9ced6", "#5d6168"


# --- figure -------------------------------------------------------------------------------------

def _staff(svg: Svg, x: float, floor: float, k: float, kind: str, staff: dict) -> None:
    """One silhouette from the front, metres scaled by ``k``."""
    lift = DOCK_FLOOR if kind == "docked" else 0.0

    def box(low: float, high: float, wide: float, fill: str, rx: float = 0.0) -> None:
        svg.rect(x - 0.5 * k * wide, floor - k * (high + lift), k * wide, k * (high - low), fill, INK, 1, rx)

    if kind == "legs":
        for side in (-1, 1):
            svg.path([(x + side * k * 0.05, floor - k * 0.035), (x + side * k * 0.28, floor - k * 0.012)], DARK, 5)
        box(0.0, 0.08, 0.164, DARK, 2)
    if kind == "docked":
        box(-DOCK_FLOOR, 0.0, 2 * DOCK_RIM, DARK, 1)
        box(0.0, 0.11, 0.064, DARK)
    box(0.11 if kind == "docked" else 0.08 if kind == "legs" else 0.0, 1.336, 0.0508, METAL)
    box(1.15, 1.264, 0.058, "#b98a5e", 2)
    box(1.336, 1.538, 0.076, WALL_FILL)
    box(1.538, TOP, 0.14, WALL_FILL, 3)
    y = floor - k * (staff["cg_m"] + (0.0 if kind == "docked" else lift))
    svg.circle(x, y, 6, ORANGE, "#ffffff", 1.5)
    svg.text(x + 12, y + 4, f"{staff['cg_m']:.2f} m", 12, INK, halo=True)


def _bars(svg: Svg, x: float, y: float, width: float, r: dict) -> None:
    cases = [("2° lean", r["balancer"]["2 deg lean"]["kg"]), ("5° lean", r["balancer"]["5 deg lean"]["kg"]),
             ("5° and a 10 N knock", r["balancer"]["both"]["kg"])]
    k = width / 11.0
    for v in (0, 2, 4, 6, 8, 10):
        svg.line(x + k * v, y - 6, x + k * v, y + 132, GRID if v else OUTLINE)
        svg.text(x + k * v, y + 149, str(v), 11.5, MUTED, "middle")
    svg.text(x + 0.5 * width, y + 168, "kg added to the staff", 12, MUTED, "middle")
    for n, (name, kg) in enumerate(cases):
        svg.text(x + 6, y + 10 + 44 * n, name, 12, INK, halo=True)
        svg.rect(x, y + 16 + 44 * n, k * kg, 16, BLUE, rx=3)
        svg.text(x + k * kg + 6, y + 28 + 44 * n, f"{kg:.1f}", 12, INK, halo=True)
    staff = r["staff"]["legless"]["kg"]
    svg.line(x + k * staff, y - 12, x + k * staff, y + 132, CRITICAL, 1.5, "5 4")
    svg.text(x + k * staff + 4, y - 14, f"the staff itself, {staff:.1f}", 11.5, INK)


def _ringing(svg: Svg, box, r: dict) -> None:
    """Tilt of the head for each newton of shaking at the top of the parked staff."""
    best = r["tuned"]
    momentum = balance.rim_momentum(0.2, 0.045, 3600.0)
    flywheel = Beam(False, ((0.2, RIM_AT),))
    damped = Beam(False, (), (0.2, best["tuned_hz"], best["damping"]))
    f = [3.0 + 0.04 * n for n in range(276)]
    curves = ((PARKED, 0.0, OUTLINE, 5.0), (flywheel, momentum, ORANGE, 2.0), (damped, 0.0, BLUE, 2.4))
    got = [[1e3 * abs(beam.sway(x, 1.65, spin)) for x in f] for beam, spin, _, _ in curves]
    top = 5.0 * math.ceil(1.05 * max(map(max, got)) / 5.0)
    ax = Axes(svg, box, (3, 14), (0, top))
    ax.frame((4, 6, 8, 10, 12, 14), [top * n / 5 for n in range(6)], "shaking, Hz", "", lambda v: f"{v:g}")
    for (_, _, colour, width), values in zip(curves, got):
        ax.plot(f, values, colour, width)
    for n, (name, colour) in enumerate((("nothing added", OUTLINE), ("200 g flywheel, 3,600 rpm", ORANGE),
                                        ("200 g on a soft spring", BLUE))):
        y = ax.y + 14 + 19 * n
        svg.line(ax.x + 40, y - 4, ax.x + 58, y - 4, colour, 3)
        svg.text(ax.x + 64, y, name, 12, INK, halo=True)


def draw(r: dict, path: Path) -> None:
    svg = Svg(1000, 520, "The staff without legs",
              "Three silhouettes with their centres of gravity, the weight of a balancing unit for three cases, "
              "and how the parked staff rings with 200 grams added as a flywheel or as a tuned damper.")
    light = r["staff"]["legless"]["kg"]
    svg.heading(f"Without legs the staff weighs {light:.1f} kg, not {r['staff']['legged']['kg']:.1f}. "
                "It cannot balance itself at a weight anyone would carry",
                "Calculated, not built. Orange dots mark the centre of gravity above the floor.")
    floor, k = 478.0, 208.0
    svg.line(24, floor, 392, floor, OUTLINE, 1.5)
    for x, kind, title, note, staff in (
            (90, "legs", "On legs, as before", f"{r['staff']['legged']['kg']:.2f} kg", r["staff"]["legged"]),
            (208, "hand", "In the hand", f"{light:.2f} kg", r["staff"]["legless"]),
            (316, "docked", "At home", f"{r['dock']['mass_kg']:.1f} kg", r["dock"])):
        svg.text(x, 88, title, 12.5, INK, "middle", "600")
        svg.text(x, 104, note, 12, MUTED, "middle")
        _staff(svg, x, floor, k, kind, staff)
    svg.text(208, floor + 20, "nothing holds it up but a hand", 11.5, MUTED, "middle")

    svg.text(436, 88, "Weight of a balancing gyroscope unit", 12.5, INK, weight="600")
    svg.text(436, 104, "two axes, scaled from a published robot", 12, MUTED)
    _bars(svg, 436, 150, 230, r)
    base = r["rolling_base"]
    for n, line in enumerate(("Driving a base under the staff instead", f"takes {base['force_N']:.0f} N and "
                              f"{base['metres']:.2f} m of floor for a 5° lean,", "and it never fills up.")):
        svg.text(436, 362 + 16 * n, line, 12, INK if not n else MUTED)

    svg.text(724, 88, "How the parked staff rings", 12.5, INK, weight="600")
    svg.text(724, 104, "head tilt, mrad for each newton at the top", 12, MUTED)
    _ringing(svg, (750, 126, 226, 326), r)
    svg.save(path)


# --- tables -----------------------------------------------------------------------------------------

def catch(r: dict) -> list[str]:
    rows = [[f"{d}°", f"{c['torque']:.1f}", f"{c['hand_N']:.1f}", f"{c['momentum']:.1f}", f"{c['with_knock']:.1f}"]
            for d, c in r["catch"].items()]
    return _table(["Lean", "Torque pulling it over, N·m", "Push at the grip that holds it, N",
                   "Spin a wheel must take up, N·m·s", "The same with a 10 N knock, N·m·s"], rows)


def tiny(percent: float) -> str:
    return "under 0.0001%" if percent < 1e-4 else f"{percent:.4f}%"


def rims(r: dict) -> list[str]:
    rows = []
    for name, got in r["rims"].items():
        slow, fast, cost = got["1800"], got["3600"], got["cost"]
        rows.append([name, f"{slow['momentum']:.3f} / {fast['momentum']:.3f}",
                     f"{slow['joules']:.1f} / {fast['joules']:.0f}", tiny(fast["less_sway_pct"]["2"]),
                     f"{cost['cg_mm']:.0f}", f"{100 * cost['topple_share']:.0f}%", f"{cost['dock_tip_deg']:.1f}°"])
    return _table(["Rim", "Spin at 1,800 / 3,600 rpm, N·m·s", "Energy, J", "Sway removed at 2 Hz, 3,600 rpm",
                   "Raises the CG, mm", "Adds to the falling torque", "Dock tips sooner by"], rows)


def eccentric(r: dict) -> list[str]:
    rows = [[f"{name[0].upper()}{name[1:]}", *(f"{v:.0f}" for v in got.values())]
            for name, got in r["unbalance_um"].items()]
    rows += [[f"Balance grade {g} allows", *(f"{v:.0f}" for v in got.values()), "—"]
             for g, got in r["grades_um"].items()]
    return _table(["200 g rim, weight off centre by at most", "1,800 rpm, µm", "3,600 rpm, µm",
                   "While spinning up to 3,600, µm"], rows)


def ways(r: dict) -> list[str]:
    both, wheel, base, tip = r["balancer"]["both"], r["reaction_wheel"], r["rolling_base"], r["diverter_gimbal"]
    rows = [
        ["Tip the diverter's own flywheel (200 g, 3,600 rpm)", f"{tip['most_momentum']:.2f} of "
         f"{r['need']['both']:.1f} N·m·s needed", f"each degree swings the shared view {tip['pixels']:.0f} pixels",
         "No"],
        ["Two-axis gyroscope pairs low on the shaft", f"{both['kg']:.1f} kg, {1e-3 * both['energy_J']:.1f} kJ "
         "spinning beside a hand", f"staff grows to {both['staff_kg']:.0f} kg; optics untouched", "No"],
        ["Reaction wheel low on the shaft", f"{wheel['rim_kg']:.1f} kg rim for each axis",
         f"{1e-3 * wheel['peak_w']:.1f} kW at the peak", "No"],
        ["Base that drives under the staff", f"{base['force_N']:.0f} N, {base['metres']:.2f} m of floor",
         "stays at home with the dock; optics untouched", "**If ever**"],
    ]
    return _table(["Way to balance a 5° lean and a 10 N knock", "What it takes", "Side effect", "Worth building"],
                  rows)


TABLES = (catch, ways, rims, eccentric)


def run(out: str, tables: bool = False) -> int:
    started = time.time()
    folder = Path(out)
    folder.mkdir(parents=True, exist_ok=True)
    result = rounded(finite(balance.report()))
    draw(result, folder / "legless_staff.svg")
    (folder / "balance.json").write_text(json.dumps(result, indent=2, allow_nan=False) + "\n")
    if tables:
        for make in TABLES:
            print(f"\n{make.__name__}\n", *make(result), sep="\n")
    print(f"Wrote a figure and balance.json to {folder}/ ({time.time() - started:.0f} s)")
    return 0
