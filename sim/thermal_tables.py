"""The number tables of docs/THERMAL_RADIATOR.md, built from ``radiator.json``.

``python3 -m sim thermal --tables`` prints them; a test checks them against the page.
"""

from __future__ import annotations

from .holodeck_tables import _table
from .thermal import ALL_W, COLLAR, COMPUTE_W, GEN2_W, HIGH_COMPUTE_W, ROOM

LOADS = [f"{w:g}" for w in (COMPUTE_W, HIGH_COMPUTE_W, ALL_W)]
MINE = "along_carbon"  # the recommended way to build the option


def kelvin(x: float) -> str:
    return "over 100" if x > 100 else f"{x:.0f}"


def celsius(x: float) -> str:
    return "over 100" if ROOM + x > 100 else f"{ROOM + x:.0f}"


def off(ratio: float) -> str:
    """How far from one, as a signed percentage."""
    percent = round(100 * (ratio - 1))
    return f"{'+' if percent > 0 else '−' if percent < 0 else ''}{abs(percent)}%"


def options(result: dict) -> list[str]:
    rows = []
    for key, got in result["options"].items():
        name = f"**{got['name']}**" if key == MINE else got["name"]
        rows.append([
            name, f"{got['grams']:,.0f}", f"{got[LOADS[0]]['k_per_w']:.1f}",
            " / ".join(kelvin(got[w]["shoe_K"]) for w in LOADS),
            " / ".join(celsius(got[w]["touch_K"]) for w in LOADS),
            f"{got['watts_at_goal']:.0f}", f"{got['watts_at_limit']:.0f}"])
    loads = " / ".join(LOADS)
    return _table(["Shaft, 1.32 m", "Weight, g", "Shoe to room, K/W", f"Heat shoe above the room, K, at {loads} W",
                   f"Hottest metal, °C, at {loads} W", "Watts at 45 °C", "Watts at 48 °C"], rows)


def kinds(result: dict) -> list[str]:
    names = {"along": "**Vertical fins, 16**", "rings": "Ring fins, 12", "many_rings": "Ring fins, 26",
             "none": "Plain tube at the slots' floor, Ø52", "wide_none": "Plain tube at the fin tips, Ø76"}
    rows = []
    for key, name in names.items():
        got = result["sweep"]["kinds"][key]
        fins = key not in ("none", "wide_none")
        rows.append([
            name, f"{got['slot_mm']:.1f}" if fins else "—", f"{got['area_cm2']:,.0f}", f"{got['h']:.1f}",
            f"{100 * got['efficiency']:.1f}%" if fins else "—", f"{got['air_W_per_K']:.2f}",
            f"{got['radiated_W_per_K']:.2f}", f"{1 / got['W_per_K']:.2f}",
            f"{got['grams']:.0f}" if key != "wide_none" else "—"])
    return _table(["200 mm of shaft, 20 K above the room", "Gap, mm", "Metal in air, cm²",
                   "h by air, W/m²K", "Fin efficiency", "By air, W/K", "Radiated, W/K", "Resistance, K/W",
                   "Weight, g"], rows)


def counts(result: dict) -> list[str]:
    rows = []
    for got in result["sweep"]["count"]:
        n = got["count"]
        name = "as drawn" if n == COLLAR.count else f"fins {n}"
        solved = result["airflow"].get(name)
        air = f"{1e-4 * solved['airflow'] * got['area_cm2']:.2f}" if solved else "—"
        rows.append([f"**{n}**" if n == COLLAR.count else str(n), f"{got['slot_mm']:.1f}",
                     f"{got['deep_to_wide']:.1f}", air, f"{got['air_W_per_K']:.2f}", f"{got['W_per_K']:.2f}",
                     f"{got['grams']:.0f}"])
    return _table(["Vertical fins", "Slot at its floor, mm", "Depth to width", "By air, airflow model, W/K",
                   "By air, formula, W/K", "With radiation, W/K", "Weight, g"], rows)


def sizes(result: dict) -> list[str]:
    rows = []
    for key, what in (("length", "Length"), ("height", "Fin height")):
        for got in result["sweep"][key]:
            mm = got["length_mm"] if key == "length" else got["tall_mm"]
            drawn = abs(mm - 1e3 * (COLLAR.length if key == "length" else COLLAR.tall)) < 0.1
            size = f"{what} {mm:.0f} mm"
            rows.append([f"**{size}**" if drawn else size, f"{got['W_per_K']:.2f}", f"{got['grams']:.0f}",
                         f"{1e3 * got['W_per_K'] / got['grams']:.2f}"])
    return _table(["16 fins, one size changed", "Heat shed, W/K", "Weight of the finned length, g",
                   "W/K per kg"], rows)


def checks(result: dict) -> list[str]:
    rows = []
    for n, got in result["published"].items():
        rows.append([f"Lee, Kim and Kim's test piece, {n} fins, 50 K", f"{got['measured']:.2f}",
                     "their fit to measurements", f"{got['airflow']:.2f}",
                     off(got["airflow"] / got["measured"])])
    names = {"smooth at the tip": "Plain Ø76 tube", "as drawn": "The collar as drawn",
             "fins 24": "The same with 24 fins", "rise 35": "The collar at 35 K", "length 260": "260 mm long",
             "rings 12": "Twelve rings", "rings 26": "Twenty-six rings"}
    for key, name in names.items():
        got = result["airflow"][key]
        rows.append([name, f"{got['formula']:.2f}", "this study's formula", f"{got['airflow']:.2f}",
                     off(got["airflow"] / got["formula"])])
    return _table(["Shape", "h, W/m²K", "From", "Airflow model, W/m²K", "Difference"], rows)


def reach(result: dict) -> list[str]:
    """What the collar sheds against how hot the metal may be."""
    meaning = {"35": "Top of the projector's operating range", "45": "The goal for metal held for a long time",
               "48": "IEC 62368-1 limit for metal held over a minute",
               "60": "The limit for a touch under ten seconds",
               "70": "The limit for a touch under one second"}
    return _table(["Hottest metal", "What that temperature is", "Heat the collar sheds",
                   f"Share of {GEN2_W:.0f} W"],
                  [[f"{t} °C", meaning[t], f"{w:.0f} W", f"{100 * w / GEN2_W:.0f}%"]
                   for t, w in result["gen2"]["watts_at_C"].items()])


def all_tables(result: dict) -> dict[str, list[str]]:
    """Table name -> Markdown lines."""
    return {"options": options(result), "kinds": kinds(result), "counts": counts(result), "sizes": sizes(result),
            "checks": checks(result), "reach": reach(result)}
