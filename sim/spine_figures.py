"""The figure and tables of docs/THERMAL_SPINE.md, and ``spine.json`` with every number it quotes."""

from __future__ import annotations

import json
import time
from pathlib import Path

from . import spine, thermal
from .demo import finite, rounded
from .figures import BLUE, CRITICAL, INK, MUTED, ORANGE, Axes, Svg
from .holodeck_figures import OUTLINE, PALE
from .holodeck_tables import _table
from .thermal import LIMIT_HELD, LIMIT_TEN_SECONDS, ROOM

# --- figure ----------------------------------------------------------------------------------

def draw(r: dict, path: Path) -> None:
    """Left: a wick's strength against the height it must lift. Right: what blades shed against what is made."""
    svg = Svg(980, 470, "Thermal spine: what heat pipes and blades can do",
              "Left, watts one 8 mm heat pipe carries downward against the drop. Right, watts shed by a metre of "
              "blades with and without a fan, against the 355 watts of the second build.")
    svg.heading("Heat pipes work upward only, and a metre of blades is a quarter of what Gen 2 needs",
                "Calculated from makers' heat-pipe measurements and from fin sums checked against airflow runs")
    g2 = r["gen2"]
    left = Axes(svg, (76, 128, 350, 250), (0.0, 0.6), (0, 50))
    svg.text(76, 88, "Heat brought down from the crown", 13, INK, weight="600")
    svg.text(76, 105, "watts for one upright 8 mm pipe, heated at the top", 12, MUTED)
    left.frame((0, 0.1, 0.2, 0.3, 0.4, 0.5, 0.6), (0, 10, 20, 30, 40, 50), "metres down from the hot end")
    x = left.px(spine.CROWN - spine.FIRST_BLADE)
    svg.line(x, left.y, x, left.y + left.h, MUTED, 1.2, "5 4")
    svg.text(x + 7, left.y + 14, "first blade below", 12, INK, halo=True)
    svg.text(x + 7, left.y + 29, "the projectors", 12, INK, halo=True)
    drops = [0.15 + 0.005 * k for k in range(91)]
    for pipe, colour, name, at in ((spine.ORDINARY, ORANGE, "ordinary wick", (0.02, 26)),
                                   (spine.LIFTING, BLUE, "wick made for lifting", (0.335, 13))):
        left.plot(drops, [spine.climb_down(pipe, d) for d in drops], colour, 2.5)
        svg.text(left.px(at[0]), left.py(at[1]), name, 12.5, INK, halo=True)

    right = Axes(svg, (640, 128, 290, 250), (0, 400), (0, 1))
    svg.text(478, 88, "Heat shed by 1 m of sixteen blades on a 3 in shaft", 13, INK, weight="600")
    words = f"watts, with the metal at {LIMIT_HELD:.0f} °C (dark) and at {LIMIT_TEN_SECONDS:.0f} °C (pale)"
    svg.text(478, 105, words, 12, MUTED)
    right.frame((0, 100, 200, 300, 400), (), "watts")
    rows = [("No fan, silent", g2["even_W"])]
    rows += [(f"Fan, {float(v):.0f} m/s in the slots", got) for v, got in g2["fan_W"].items()]
    for watts, name, colour in ((thermal.GEN2_ENGINES_W, "head", OUTLINE), (g2["need_W"], "head + PC", CRITICAL)):
        x = right.px(watts)
        svg.line(x, right.y - 2, x, right.y + right.h, colour, 1.5, "5 4")
        svg.text(x, right.y - 7, f"{watts:.0f} W, {name}", 11.5, INK, "middle", halo=True)
    for n, (name, got) in enumerate(rows):
        y = 150 + 54 * n
        svg.text(right.x - 12, y + 18, name, 12.5, INK, "end")
        for dy, key, fill in ((0, "held", BLUE), (14, "brushed", PALE)):
            svg.rect(right.x, y + dy, right.px(got[key]) - right.x, 12, fill, rx=2)
            svg.text(right.px(got[key]) + 5, y + dy + 10, f"{got[key]:.0f}", 11.5, INK, halo=True)
    svg.text(76, 446, f"Room {ROOM:.0f} °C. {LIMIT_HELD:.0f} °C is the limit for metal that is held, "
             f"{LIMIT_TEN_SECONDS:.0f} °C for a touch of ten seconds.", 12, MUTED)
    svg.save(path)


# --- tables -----------------------------------------------------------------------------------

def carriers(r: dict) -> list[str]:
    """Gen 1: what joins the computer to the blades."""
    g1, bars, loop, weigh = r["gen1"], r["bars"], r["gen1_loop"], r["weights"]
    as_drawn = f"{ROOM + g1['13']['touch_K']:.0f} °C"
    rows = [["**Two 6 mm heat pipes, as drawn**", f"**{as_drawn}**", f"{weigh['pipes_g']:.0f}", "0",
             "Yes: upright, leaning or level. Not upside down"]]
    for name, b in bars.items():
        rows.append([f"Solid {name}, computer below the blades", f"{ROOM + b['as_drawn_K']:.0f} °C",
                     f"{weigh['bar_g'][name]:.0f}", "0", "No. The heat fades to 37% in "
                     f"{1e3 * b['reach_m']:.0f} mm"])
        rows.append([f"Solid {name}, computer in the middle of the blades",
                     f"{ROOM + b['in_the_middle_K']:.0f} °C", f"{weigh['bar_middle_g'][name]:.0f}", "0",
                     "Nearly. But the fins then sit where the computer has to go in"])
    rows.append(["Pumped water, same blades", as_drawn, f"{weigh['loop_g']:.0f}", f"{loop['pump_W']:.1f}",
                 f"Yes, any way up. Costs {100 * loop['runtime_lost']:.0f}% of the runtime"])
    return _table(["Carrier, at 13 W", "Hottest metal", "Its weight, g", "Its power, W", "Does it work?"], rows)


def loads(r: dict) -> list[str]:
    """Gen 1: the drawn spine against the radiator collar and the bare shaft."""
    rows = []
    for name, got in (("**Thermal spine**", {k: r["gen1"][k]["touch_K"] for k in ("13", "15", "25")}),
                      ("Finned radiator, carbon below", r["others"]["radiator"]),
                      ("Bare aluminium shaft", r["others"]["bare"])):
        rows.append([name, *(f"{ROOM + got[k]:.0f} °C" for k in ("13", "15", "25"))])
    return _table(["Hottest metal", "13 W", "15 W", "25 W"], rows)


def angles(r: dict) -> list[str]:
    """One heat pipe by the maker's test length, at every angle."""
    pipes = r["pipes"]
    names = {"90": "Upright, hot end below", "45": "45°, hot end below", "10": "10°, hot end below", "0": "Level",
             "-10": "10°, hot end above", "-30": "30°, hot end above", "-45": "45°, hot end above",
             "-90": "Upright, hot end above"}
    rows = [[words, *(f"{p['by_angle'][a]:.0f}" for p in pipes.values())] for a, words in names.items()]
    rows.append(["**Height the wick can lift water**", *(f"**{p['lift_mm']:.0f} mm**" for p in pipes.values())])
    return _table(["Watts for one pipe, 200 mm long", *pipes], rows)


def drops(r: dict) -> list[str]:
    by = r["gen2"]["pipes_W"]
    rows = [[f"{float(d):.2f} m", *(f"{got[d]:.0f}" if got[d] >= 1 else "**dry**" for got in by.values())]
            for d in next(iter(by.values()))]
    return _table(["Heat brought down by", *(f"{name}, W" for name in by)], rows)


def shares(r: dict) -> list[str]:
    """Gen 2: how much a metre of blades can shed, by every way of feeding it."""
    g2 = r["gen2"]
    need, head = g2["need_W"], thermal.GEN2_ENGINES_W
    rows = [["**Silent, all blades one temperature**", f"**{g2['even_W']['held']:.0f}**",
             f"{g2['even_W']['brushed']:.0f}", f"{100 * g2['even_W']['held'] / head:.0f}%",
             f"{100 * g2['even_W']['held'] / need:.0f}%"]]
    for v, got in g2["fan_W"].items():
        rows.append([f"Fan sending {g2['slot_air_L_s'][v]:.0f} L/s up the slots, {float(v):.0f} m/s",
                     f"{got['held']:.0f}", f"{got['brushed']:.0f}", f"{100 * got['held'] / head:.0f}%",
                     f"{100 * got['held'] / need:.0f}%"])
    for cm2, got in g2["bars"].items():
        rows.append([f"Silent, fed from the top by a solid 6061 bar of {cm2} cm², {got['kg']:.1f} kg",
                     f"{got['watts']:.0f}", "—", f"{100 * got['watts'] / head:.0f}%",
                     f"{100 * got['watts'] / need:.0f}%"])
    return _table(["1 m of sixteen blades, Ø102 over the tips", f"W at {LIMIT_HELD:.0f} °C",
                   f"W at {LIMIT_TEN_SECONDS:.0f} °C", f"Share of the head's {head:.0f} W",
                   f"Share of all {need:.0f} W"], rows)


def stresses(r: dict) -> list[str]:
    s = r["strength"]
    t = s["twist"]
    return _table(["Check", "Result", "Limit or comparison"], [
        ["Wall lost to eight slots", f"{100 * s['lost']:.0f}%", "Stiffness falls by the same share"],
        ["Bending stiffness with the collar bonded in", f"{s['with_collar']:.2f}×", "The whole carbon tube is 1"],
        ["Bending stress at the lower row, 200 N on the crown", f"{s['at_row_MPa']:.0f} MPa",
         f"{s['at_dock_MPa']:.0f} MPa at the dock's mouth, where the tube is whole"],
        ["Strip between slots, nothing behind it, bows at", f"**{s['buckles_MPa']:.0f} MPa**",
         f"**Fails** below the {s['at_row_MPa']:.0f} MPa it has to carry"],
        ["The same strip glued to the collar", f"{s['buckles_backed_MPa']:.0f} MPa or more",
         f"{s['buckles_backed_MPa'] / s['at_row_MPa']:.1f} times what it carries"],
        ["Twist stiffness of one row: whole, slotted, collar",
         f"{t['whole']:,.0f} · {t['slotted']:,.0f} · {t['collar']:,.0f} N·m/rad",
         f"Slots alone leave {100 * t['slotted'] / t['whole']:.0f}%. The collar gives it back"],
        ["Stress peak beside a slot, and beside the key's round hole",
         f"{s['beside_slot']:.2f}× and {s['round_hole']:.1f}×",
         f"{s['slot_peak_MPa']:.0f} and {s['key_peak_MPa']:.0f} MPa. The key's hole is the worse one"],
        ["Pull across the fibres at a slot's end", f"{s['splitting_MPa']:.0f} MPa",
         "Too much for the resin alone: hence the hoops of fibre"],
        ["Glue round the collar, warm and at −10 °C",
         f"{s['glue_MPa']['collar']['warm']:.0f} and {s['glue_MPa']['collar']['cold']:.0f} MPa",
         f"{s['glue_holds_MPa']:.0f} MPa"],
        ["Epoxy in a slot, warm and at −10 °C",
         f"{s['glue_MPa']['slot, epoxy']['warm']:.0f} and {s['glue_MPa']['slot, epoxy']['cold']:.0f} MPa",
         f"Too near {s['glue_holds_MPa']:.0f} MPa: use silicone there"],
        ["A 200 N knock on a blade's tip", f"{s['knock_blade_MPa']:.0f} MPa", "276 MPa, yield of 6061-T6"]])


def rust(r: dict) -> list[str]:
    c = r["corrosion"]
    return _table(["Slotted shaft, always wet with salt water", "Aluminium lost where it is bare"], [
        ["Bare carbon edges, bare blades", f"{c['bare_mm_a_year']:.2f} mm a year, spread over every blade"],
        ["Bare carbon edges, anodised blades with one 1 cm² scratch",
         f"**{c['scratch_mm_a_year']:.0f} mm a year, all of it at the scratch**: through a blade in "
         f"{c['scratch_days_through']:.0f} days"],
        ["Edges sealed but for 2%, the same scratch", f"{c['sealed_scratch_mm_a_year']:.1f} mm a year"],
        ["The same, kept indoors and damp 1% of the time",
         f"{c['sealed_scratch_indoors_mm_a_year']:.3f} mm a year"],
        ["**No metal path between carbon and aluminium**", "**None, wet or not**"]])


TABLES = (loads, carriers, angles, drops, shares, stresses, rust)


def results() -> dict:
    """The report, and what the tables set beside it."""
    data = spine.report()
    shafts = thermal.shafts()
    data["others"] = {name: {f"{w:g}": thermal.temperatures(shafts[key], w)["touch_K"]
                             for w in (thermal.COMPUTE_W, thermal.HIGH_COMPUTE_W, thermal.ALL_W)}
                      for name, key in (("radiator", "along_carbon"), ("bare", "bare_065"))}
    tall = spine.PIPE[1] - spine.PIPE[0]
    loop = spine.Loop(length=1.4)
    tubes = 1e3 * 2.70e3 * 1.4 * 3.14159 * 7e-3 * 1e-3  # two 6 mm bores in 1 mm of aluminium
    data["weights"] = {
        "pipes_g": spine.PIPES * spine.SMALL.grams(tall),
        "bar_g": {b.name: b.grams_per_m * tall for b in spine.BARS},
        "bar_middle_g": {b.name: b.grams_per_m * 0.39 for b in spine.BARS},
        "loop_g": loop.pump.grams + 1e3 * 992 * 1.4 * 3.14159 / 4 * 6e-3**2 + tubes + 40.0,  # and a small tank
    }
    return data


def run(out: str, tables: bool = False) -> int:
    started = time.time()
    folder = Path(out)
    folder.mkdir(parents=True, exist_ok=True)
    result = rounded(finite(results()))
    draw(result, folder / "thermal_spine_heat.svg")
    (folder / "spine.json").write_text(json.dumps(result, indent=2, allow_nan=False) + "\n")
    if tables:
        for make in TABLES:
            print(f"\n{make.__name__}\n", *make(result), sep="\n")
    print(f"Wrote a figure and spine.json to {folder}/ ({time.time() - started:.0f} s)")
    return 0
