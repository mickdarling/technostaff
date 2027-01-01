"""Weight, balance, heat, runtime and cost of the staff, from its parts list.

    python3 -m cad.weights            # print every table
    python3 -m cad.weights --write    # and put them into the documents that quote them

``docs/bom.csv`` holds one row per part with its price, weight, height on the staff
and how many each variant uses. Everything here is worked out from that file.
"""

from __future__ import annotations

import argparse
import csv
import json
import math
import re
from dataclasses import dataclass
from functools import lru_cache
from pathlib import Path

from sim import balance, spine, thermal, trades

from . import fasteners
from .assembly import CROWN_OUT, dims
from .parts import BY_NAME, MATERIALS, PARTS

ROOT = Path(__file__).resolve().parent.parent
BOM = ROOT / "docs" / "bom.csv"
MANIFEST = ROOT / "cad" / "manifest.json"
PAGES = tuple(ROOT / "docs" / n for n in ("BOM_AND_WEIGHTS.md", "ARCHITECTURE.md", "DRAWINGS.md",
                                       "LEGLESS_STAFF.md", "THERMAL_SPINE.md", "OPEN_CROWN.md"))

VARIANTS = ("light", "balanced", "heavy")
NAMES = {"light": "Lightweight Handheld", "balanced": "Balanced Everyday", "heavy": "Heavy-Duty Long-Runtime"}
CELLS_PER_SLED = 4
FEET = 5
PUSH_HEIGHT = 1.5  # m, a shoulder or an outstretched hand
LEAN = 30.0  # degrees, a natural pointing tilt when carried


@dataclass(frozen=True)
class Tube:
    """A shaft material. Stiffness in GPa, conductivity in W/mK, sizes in mm."""

    name: str
    od: float
    bore: float
    g_per_m: float
    modulus: float
    along: float  # conductivity along the shaft
    through: float  # and through its wall
    price: float  # for the length needed
    verdict: str

    @property
    def wall(self) -> float:
        return 0.5 * (self.od - self.bore)

    @property
    def density(self) -> float:  # kg/m3
        return self.g_per_m * 1e-3 / (math.pi / 4 * (self.od**2 - self.bore**2) * 1e-6)


def pipe(od: float, bore: float, density: float) -> float:
    """Grams per metre of a tube, density in g/cm3."""
    return math.pi / 4 * (od**2 - bore**2) * density


# Properties are ordinary handbook figures for the material, not a maker's data for that tube.
TUBES = {
    "al065": Tube("6061-T6, 2 × 0.065 in", 50.8, 47.498, pipe(50.8, 47.498, 2.70), 69, 167, 167, 29.86,
                  "**Balanced and Heavy.** Cheapest, and the wall is the heat sink"),
    "al049": Tube("6061-T6, 2 × 0.049 in", 50.8, 48.311, pipe(50.8, 48.311, 2.70), 69, 167, 167, 105.60,
                  "**Light.** Saves 217 g; dents more easily"),
    "carbon": Tube("Carbon, roll-wrapped, 2 × 1/16 in", 50.8, 47.625, 385, 70, 5, 0.7, 263.26,
                   "Lightest and stiff, but it insulates the computer. Only below a finned radiator (section 9)"),
    "titanium": Tube("Titanium grade 2, 2 × 0.035 in", 50.8, 49.0, 625, 105, 16, 16, 385,
                     "Tough, handsome and warm to hold. Conducts too little to cool the computer"),
    "walnut": Tube("Walnut, bored or staved", 63.5, 48.0, pipe(63.5, 48.0, 0.61), 11.6, 0.15, 0.15, 90,
                   "Beautiful, fat, moves with humidity, and insulates. Use it for a grip sleeve instead"),
    "ash": Tube("Ash, bored or staved", 63.5, 48.0, pipe(63.5, 48.0, 0.67), 12.0, 0.17, 0.17, 80,
                "As walnut, a little stiffer and heavier"),
    "pa12cf": Tube("PA12-CF, seven printed sections", 54.0, 47.5, pipe(54.0, 47.5, 1.06), 4.0, 0.5, 0.3, 130,
                   "A wobbly mast with six joints. Good for the sleds and yoke, wrong for the shaft"),
    "asa": Tube("ASA, seven printed sections", 54.0, 47.5, pipe(54.0, 47.5, 1.07), 2.0, 0.17, 0.17, 20,
                "Mock-ups only"),
}
SHAFT = {"light": "al049", "balanced": "al065", "heavy": "al065"}
TUBE_LENGTH, LOWER_LENGTH = 1.318, 1.075  # m, whole and below the radiator


# --- the parts list -----------------------------------------------------------------

@lru_cache(maxsize=None)
def bom() -> tuple[dict, ...]:
    """Rows of ``docs/bom.csv`` with numbers as numbers; blanks become None."""
    out = []
    with BOM.open(newline="", encoding="utf-8") as f:
        for row in csv.DictReader(f):
            for key in ("price_usd", "mass_g", "power_w", "height_mm"):
                row[key] = float(row[key]) if row[key] else None
            for key in (*VARIANTS, "bench"):
                row[key] = int(row[key])
            out.append(row)
    return tuple(out)


def used(variant: str) -> list[dict]:
    return [r for r in bom() if r[variant]]


def sleds(variant: str) -> int:
    return sum(r[variant] for r in bom() if r["id"] == "cell") // CELLS_PER_SLED


def height(row: dict, variant: str) -> float:
    """Metres above the floor. The battery grows upward and lifts the safety bay."""
    d, n = dims(), sleds(variant)
    if row["stack"] == "cells":
        return 1e-3 * (d["battery_z"] + 0.5 * n * d["battery_len"])
    z = row["height_mm"]
    if row["stack"] == "above":
        z += (n - 2) * d["battery_len"]  # the file gives heights for two sleds
    return 1e-3 * z


def masses(variant: str) -> dict[str, tuple[float, float]]:
    """Part -> (kg for all pieces, metres above the floor)."""
    return {r["id"]: (1e-3 * r["mass_g"] * r[variant], height(r, variant)) for r in used(variant)}


def cost(variant: str) -> float:
    return sum(r["price_usd"] * r[variant] for r in used(variant))


def load(variant: str = "balanced") -> float:
    return sum(r["power_w"] * r[variant] for r in used(variant))


def sections(variant: str = "balanced") -> dict[str, tuple[float, float]]:
    """Weights gathered into the rows of ``sim.trades.MASSES``."""
    head, ring, compute, shaft, loose, battery, foot = trades.MASSES
    groups: dict[str, list] = {name: [] for name in trades.MASSES}
    for r in used(variant):
        kg, z = masses(variant)[r["id"]]
        if r["id"].startswith("shaft_tube"):
            key = shaft
        elif is_foot(r):
            key = foot
        elif r["stack"] or r["id"] == "safety_sled":
            key = battery
        elif r["subsystem"] in ("Shaft", "Laser safety") and z < 1.45 or r["id"] == "charger":
            key = loose
        else:
            key = head if z > 1.445 else ring if z > 1.3 else compute
        groups[key].append((kg, z))
    out = {}
    for name, got in groups.items():
        kg = sum(m for m, _ in got)
        out[name] = (kg, sum(m * z for m, z in got) / kg)
    return out


# --- balance and handling --------------------------------------------------------------

def grip_height(option: str = "") -> float:
    """Middle of the grip wrap, metres. It stays just below the emergency stop."""
    today = next(1e-3 * r["height_mm"] for r in bom() if r["id"] == "grip_wrap")
    return today + 1e-3 * (dims(option)["stop_z"] - dims()["stop_z"])


def handling(parts: dict[str, tuple[float, float]], option: str = "") -> dict[str, float]:
    """How it carries and stands. One hand holds the grip when it is carried."""
    return trades.tip_over(parts, 1e-3 * dims()["leg_reach"], FEET, PUSH_HEIGHT) | carrying(parts, option)


def carrying(parts: dict[str, tuple[float, float]], option: str = "") -> dict[str, float]:
    """The part of ``handling`` that needs no feet."""
    grip = grip_height(option)
    kg = sum(m for m, _ in parts.values())
    cg = sum(m * z for m, z in parts.values()) / kg
    return {
        "mass_kg": kg, "cg_m": cg,
        "grip_to_cg_m": grip - cg,
        "lean_torque_Nm": kg * trades.G * abs(grip - cg) * math.sin(math.radians(LEAN)),
        "swing_inertia_kgm2": sum(m * (z - grip) ** 2 for m, z in parts.values()),
        "above_grip_kg": sum(m for m, z in parts.values() if z > grip),
    }


def bending(parts: dict[str, tuple[float, float]], tube: Tube) -> float:
    """First sway mode in Hz, foot held rigid. Joints make the real one lower."""
    top = 1e-3 * dims()["collar_z"]
    head = [(m, z) for m, z in parts.values() if z > top]
    kg = sum(m for m, _ in head)
    return trades.bending_mode_hz(1e-3 * tube.od, 1e-3 * tube.wall, sum(m * z for m, z in head) / kg, kg,
                                  1e9 * tube.modulus, tube.density)


def with_tube(variant: str, tube: Tube) -> dict[str, tuple[float, float]]:
    """The variant's weights with another shaft."""
    parts = {k: v for k, v in masses(variant).items() if not k.startswith("shaft_tube")}
    d = dims()
    return parts | {"shaft_tube": (1e-3 * tube.g_per_m * TUBE_LENGTH, 1e-3 * (d["tube_z"] + d["tube_top_z"]) / 2)}


# How the parts list marks the rows that the three builds do not count.
OPTION, LEGLESS, DOCK, SPINE, CROWN = "Option: ", "Legless: ", "Dock: ", "Spine: ", "Crown: "
MARKS = {"radiator": OPTION, "legless": LEGLESS, "dock": DOCK, "spine": SPINE, "crown": CROWN}  # by ``Part.option``


def marked(mark: str) -> list[dict]:
    return [r for r in bom() if r["item"].startswith(mark)]


def pieces(row: dict) -> int:
    """How many of an option's part one staff needs. A bought row is the whole set."""
    return BY_NAME[row["id"]].qty if row["id"] in BY_NAME else 1


def weighed(mark: str) -> dict[str, tuple[float, float]]:
    return {r["id"]: (1e-3 * r["mass_g"] * pieces(r), 1e-3 * r["height_mm"]) for r in marked(mark)}


def with_moves(variant: str, option: str) -> dict[str, tuple[float, float]]:
    """The variant's weights without its shaft tube, and with everything where the option puts it."""
    old, new = dims(), dims(option)
    lift = 1e-3 * (new["compute_z"] - old["compute_z"])
    parts = {}
    for r in used(variant):
        kg, z = masses(variant)[r["id"]]
        if r["id"].startswith("shaft_tube"):
            continue
        if r["subsystem"] == "Compute":
            z += lift
        elif r["id"] in ("stop_button", "switch_saddle", "grip_wrap"):
            share = 0.5 if r["id"] == "switch_saddle" else 1.0  # the other saddle stays at the key
            z += share * 1e-3 * (new["stop_z"] - old["stop_z"])
        if r["id"] in ("key_switch", "switch_saddle"):
            z += (0.5 if r["id"] == "switch_saddle" else 1.0) * 1e-3 * (new["key_z"] - old["key_z"])
        parts[r["id"]] = (kg, z)
    return parts


def with_radiator(variant: str, lower: str = "carbon") -> dict[str, tuple[float, float]]:
    """The variant's weights with the finned top section and another tube below it."""
    parts = with_moves(variant, "radiator") | weighed(OPTION)
    parts["lower_tube"] = (1e-3 * TUBES[lower].g_per_m * LOWER_LENGTH, parts["lower_tube"][1])
    return parts


def radiator_cost(variant: str, lower: str = "carbon") -> float:
    """Dollars for the whole staff with the radiator."""
    extra = sum(r["price_usd"] for r in marked(OPTION) if r["id"] != "lower_tube")
    return cost(variant) - TUBES[SHAFT[variant]].price + extra + TUBES[lower].price


def with_spine(variant: str = "balanced") -> dict[str, tuple[float, float]]:
    """The variant's weights with the slotted shaft, its collars, blades and heat pipes."""
    return {k: v for k, v in with_moves(variant, "spine").items() if k != "heat_shoe"} | weighed(SPINE)


def spine_cost(variant: str = "balanced") -> float:
    """Dollars for the whole staff with the thermal spine."""
    shoe = next(r["price_usd"] for r in bom() if r["id"] == "heat_shoe")
    new = sum(r["price_usd"] * pieces(r) for r in marked(SPINE))
    return cost(variant) - TUBES[SHAFT[variant]].price - shoe + new


# --- the crown that stands still --------------------------------------------------------------

ONE_RIBBON, RIBBON_USD = (0.008, 1.62), 9.0  # kg and m, and dollars


def with_crown(parts: dict[str, tuple[float, float]]) -> dict[str, tuple[float, float]]:
    """A staff with the closed head gets the open crown in its place. Nothing is on its deck yet."""
    d = dims("crown")
    hub = d["tilt_z"] + d["oc_floor"]
    moved = {"pan_motor": hub - 0.5 * d["motor_h_enc"], "motor_driver": hub + 8.0,
             "top_bearing": d["tilt_z"] + d["oc_brg_z"] + 0.5 * d["top_brg"][2]}
    left = {k: (kg, 1e-3 * moved[k] if k in moved else z) for k, (kg, z) in parts.items() if k not in CROWN_OUT}
    left["cable_spiral"] = ONE_RIBBON  # up a fin; the other two of the spiral stay at home
    return left | weighed(CROWN)


def crown_prices() -> tuple[float, float]:
    """Dollars for the open crown's own parts with its ribbon, and for the parts and ribbons that they replace."""
    return (sum(r["price_usd"] * pieces(r) for r in marked(CROWN)) + RIBBON_USD,
            sum(r["price_usd"] * r["balanced"] for r in bom() if r["id"] in (*CROWN_OUT, "cable_spiral")))


def above_the_collar(parts: dict[str, tuple[float, float]]) -> float:
    """Kilograms above the camera ring."""
    return sum(kg for kg, z in parts.values() if z > 1e-3 * dims()["pan_z"])


# --- without legs -------------------------------------------------------------------------

def is_foot(row: dict) -> bool:
    """Everything the ferrule replaces."""
    return row["subsystem"] == "Foot" or row["id"] in ("service_endcap", "charge_socket")


def off_its_legs(parts: dict[str, tuple[float, float]]) -> dict[str, tuple[float, float]]:
    """The same staff with a ferrule for a foot."""
    feet = {r["id"] for r in bom() if is_foot(r)}
    return {k: v for k, v in parts.items() if k not in feet} | weighed(LEGLESS)


def legless(variant: str = "balanced") -> dict[str, tuple[float, float]]:
    """The staff that is carried: no legs, hub, ballast or plug, but a ferrule."""
    return off_its_legs(masses(variant))


def legless_cost(variant: str = "balanced") -> tuple[float, float]:
    """Dollars for the staff, and for its dock."""
    feet = sum(r["price_usd"] * r[variant] for r in used(variant) if is_foot(r))
    return (cost(variant) - feet + sum(r["price_usd"] for r in marked(LEGLESS)),
            sum(r["price_usd"] for r in marked(DOCK)))


def dock() -> tuple[float, float]:
    """(kg, height above the docked staff's tip) of the whole dock."""
    parts = weighed(DOCK).values()
    kg = sum(m for m, _ in parts)
    return kg, sum(m * z for m, z in parts) / kg


def docked(variant: str = "balanced") -> dict[str, float]:
    d = dims()
    staff = balance.Body(tuple((m, z, 0.0) for m, z in legless(variant).values()))
    return balance.docked(staff, dock(), 5e-4 * (d["dock_od"] - 8), 1e-3 * (d["dock_t"] + d["dock_mat"]))


def to_build() -> dict[str, tuple[float, float]]:
    """The weights of the staff to build: Balanced, legless, thermal spine and open crown, without its dock."""
    return with_crown(closed_head())


def closed_head() -> dict[str, tuple[float, float]]:
    """The same staff with the head that turns as a whole. Everything in the shaft was worked out with it."""
    return off_its_legs(with_spine())


def closed_order() -> dict[str, int]:
    """Row of the parts list -> pieces, for the staff with the closed head, and its dock."""
    replaced = ("shaft_tube", "heat_shoe")
    return {r["id"]: r["balanced"] for r in used("balanced") if not is_foot(r) and r["id"] not in replaced} | {
        r["id"]: pieces(r) for mark in (SPINE, LEGLESS, DOCK) for r in marked(mark)}


# --- heat --------------------------------------------------------------------------------

STILL_AIR = 9.0  # W/m2K, natural convection plus radiation from a painted surface
STIRRED_AIR = 25.0  # the same with a small fan running


def compute_watts(variant: str = "balanced") -> float:
    """Heat made in the compute bay: the boards, the fan and 10% lost in regulators."""
    boards = sum(r["power_w"] * r[variant] for r in used(variant) if r["subsystem"] == "Compute")
    return boards + 0.1 * load(variant)


@lru_cache(maxsize=None)
def bay_rise(tube: Tube, watts: float) -> float:
    """Heat shoe temperature above the room, K, with all the heat going through the shaft wall there."""
    d = dims()
    wall = thermal.Piece(TUBE_LENGTH, 1e-3 * tube.od, 1e-3 * tube.bore, tube.along, tube.through)
    middle = 1e-3 * (d["compute_z"] + 13 + 0.5 * d["shoe_len"] - d["tube_z"])
    return thermal.temperatures(thermal.Shaft(tube.name, (wall,), middle), watts)["shoe_K"]


@dataclass(frozen=True)
class Shell:
    """What the crown shroud is made of."""

    name: str
    density: float
    conductivity: float
    price: float
    verdict: str
    bonded: bool = False  # metal to metal with the head base, so the shroud is a heat sink
    stirred: bool = False  # a second small fan moves the air inside the head


SHELLS = {
    "asa": Shell("ASA, printed", 0.0, 0.17, 7, "**Chosen.** Light, one print, no supports, easy to change"),
    "stirred": Shell("ASA, printed, with a 30 mm fan inside", 0.0, 0.17, 25,
                     "**First remedy** if the projector runs hot. The fan fits behind the mirror", stirred=True),
    "pa12cf": Shell("PA12-CF, printed", 0.0, 0.3, 48, "Tougher and matt black; dearer, no cooler"),
    "al": Shell("6061 tube, 5.5 × 0.125 in, with a bonded roof", 2.70, 167.0, 160,
                "Second remedy: coolest and silent, 420 g more at the top", bonded=True),
    "carbon": Shell("Carbon tube, 5.5 in class", 1.55, 0.7, 300,
                    "Heavier than the hollow-filled print, and forty times the price"),
}


def shell_grams(shell: Shell) -> float:
    from .parts import grams, solid
    part, mesh = BY_NAME["crown_shell"], solid("crown_shell").mesh()
    if shell.density:
        return mesh.volume() / 1000.0 * shell.density
    return grams(part,
                 mesh) * MATERIALS["pa12cf" if "PA12" in shell.name else "asa"].density / MATERIALS["asa"].density


def head_rise(shell: Shell, watts: float = 7.0) -> tuple[float, float]:
    """(air inside the head, projector cradle) above the room, K.

    Two bodies: the metal around the projector and the air in the head. Areas come
    from the parts: 300 cm2 of cradle, base and module face the air inside, 90 cm2 of
    the base is exposed below, and 1000 cm2 of shroud, roof and window face the room.
    """
    inside = 0.030 * (STIRRED_AIR if shell.stirred else STILL_AIR)
    below, outside = 0.009 * STILL_AIR, 0.100 * STILL_AIR
    wall = 0.100 * shell.conductivity / 3.2e-3
    out = 1.0 / (1.0 / outside + 1.0 / wall)
    joint = 1.5 if shell.bonded else 0.0  # W/K, base bolted to a metal shroud over a 5 mm land
    # Shroud and inside air are close to one temperature: solve metal (a) and air (b).
    link = inside + joint
    b = watts * link / (link * out + below * (link + out))
    a = b * (link + out) / link
    return b, a


# --- tables -----------------------------------------------------------------------------------

WORDS = {"Item", "Part number", "Source", "Size, mm", "Verdict", "Why not", "Subsystem", "Considered",
         "Crown shroud",
         "Shaft", "Shaft, 1318 mm", "", "Build", "Notes", "Part", "Files", "Material", "How",
         "Fit that matters", "Or"}


def table(head: list[str], rows: list[list[str]]) -> str:
    marks = ["---" if h in WORDS else "---:" for h in head]
    return "\n".join("| " + " | ".join(r) + " |" for r in [head, marks, *rows])


def money(x: float) -> str:
    return f"{x:,.0f}"


def variants_table() -> str:
    cells = {v: summary(v) for v in VARIANTS}
    rows = [
        ("Shaft", lambda s: s["tube"].name),
        ("Cells", lambda s: f"{s['cells']} ({4}S{s['cells'] // 4}P, {18 * s['cells']} Wh)"),
        ("Legs and ballast", lambda s: s["foot"]),
        ("**Total weight**", lambda s: f"**{s['mass_kg']:.1f} kg**"),
        ("**Centre of gravity above the floor**", lambda s: f"**{s['cg_m']:.2f} m**"),
        ("Tips when leaned past", lambda s: f"{s['tip_angle_deg']:.0f}°"),
        ("Push at 1.5 m that topples it", lambda s: f"{s['push_to_tip_N']:.1f} N"),
        ("Weight above the grip", lambda s: f"{s['above_grip_kg']:.1f} kg"),
        ("Centre of gravity below the grip", lambda s: f"{s['grip_to_cg_m']:.2f} m"),
        (f"Wrist torque to hold a {LEAN:.0f}° lean", lambda s: f"{s['lean_torque_Nm']:.0f} N·m"),
        ("Swing inertia about the grip", lambda s: f"{s['swing_inertia_kgm2']:.1f} kg·m²"),
        ("First sway mode, rigid foot", lambda s: f"{s['bending_hz']:.1f} Hz"),
        ("**Runtime**", lambda s: f"**{s['runtime_h']:.1f} h**"),
        ("Heat shoe above room temperature", lambda s: f"{s['bay_K']:.0f} K"),
        ("**Parts cost, USD**", lambda s: f"**{money(s['cost'])}**"),
    ]
    return table(["", *(NAMES[v] for v in VARIANTS)], [[n, *(f(cells[v]) for v in VARIANTS)] for n, f in rows])


def summary(variant: str) -> dict:
    parts, tube = masses(variant), TUBES[SHAFT[variant]]
    n = sum(r[variant] for r in bom() if r["id"] == "cell")
    rings = sum(r[variant] for r in bom() if r["id"] == "ballast_ring")
    legs = "aluminium" if variant == "light" else "steel"
    return handling(parts) | {
        "tube": tube, "cells": n, "cost": cost(variant),
        "foot": f"{legs} legs, " + (f"{rings} rings" if rings else "no ballast"),
        "bending_hz": bending(parts, tube), "runtime_h": trades.runtime_hours(n, load=load(variant)),
        "bay_K": bay_rise(tube, compute_watts(variant)),
    }


def shaft_table() -> str:
    """What each shaft material is like, whatever it carries."""
    rows, watts = [], compute_watts()
    for tube in TUBES.values():
        hot = bay_rise(tube, watts)
        rows.append([
            tube.name, money(tube.g_per_m * TUBE_LENGTH), f"{bending(with_tube('balanced', tube), tube):.1f} Hz",
            f"{hot:.0f} K" if hot < 60 else "over 60 K", money(tube.price), tube.verdict])
    return table(["Shaft, 1318 mm", "g", "Sway, Balanced load", "Heat shoe above room", "$", "Verdict"], rows)


def matrix_table() -> str:
    """Every shaft material in every variant: weight, balance, feel, stability and cost."""
    rows = []
    for key, tube in TUBES.items():
        row = [tube.name]
        for v in VARIANTS:
            h = handling(with_tube(v, tube))
            price = cost(v) - TUBES[SHAFT[v]].price + tube.price
            text = (f"{h['mass_kg']:.1f} kg · {h['cg_m']:.2f} m · {h['lean_torque_Nm']:.0f} N·m · "
                    f"{h['push_to_tip_N']:.1f} N · ${money(price)}")
            row.append(f"**{text}**" if SHAFT[v] == key else text)
        rows.append(row)
    return table(["Shaft", *(NAMES[v] for v in VARIANTS)], rows)


def radiator_table() -> str:
    """Each build as it is, and with the finned top section over a carbon or an aluminium tube."""
    heat = thermal.shafts()
    rows = []
    for v in VARIANTS:
        key = SHAFT[v]
        tube = TUBES[key]
        choices = [("as it is", masses(v), "", 1e-3 * tube.g_per_m * TUBE_LENGTH, cost(v), f"bare_{key[2:]}")]
        for name, lower in (("collar, carbon below", "carbon"), ("collar, aluminium below", key)):
            parts = with_radiator(v, lower)
            shaft = parts["radiator_collar"][0] + parts["lower_tube"][0]
            model = f"along_{lower.removeprefix('al')}"
            choices.append((name, parts, "radiator", shaft, radiator_cost(v, lower), model))
        for n, (name, parts, finned, shaft, dollars, model) in enumerate(choices):
            h = handling(parts, finned)
            touch = thermal.temperatures(heat[model], thermal.COMPUTE_W)["touch_K"]
            rows.append([f"**{NAMES[v]}**" if not n else "", name, money(1000 * shaft), f"{h['mass_kg']:.2f}",
                         f"{h['cg_m']:.2f}", f"{h['push_to_tip_N']:.1f}", f"{h['grip_to_cg_m']:.2f}",
                         f"{h['lean_torque_Nm']:.0f}", f"{touch:.0f}", money(dollars)])
    return table(["Build", "Shaft", "Shaft, g", "Staff, kg", "CG, m", "Push to topple, N", "Grip above CG, m",
                  "Wrist torque, N·m", "Hottest metal, K above room", "Parts, $"], rows)


def shell_table() -> str:
    rows = []
    base = next(r["mass_g"] for r in bom() if r["id"] == "crown_shell")
    for shell in SHELLS.values():
        g = shell_grams(shell)
        parts = dict(masses("balanced"))
        parts["crown_shell"] = (1e-3 * g, parts["crown_shell"][1])
        h, (air, metal) = handling(parts), head_rise(shell)
        rows.append([shell.name, money(g), f"{h['mass_kg']:.2f}", f"{h['cg_m']:.2f}",
                     f"{h['push_to_tip_N']:.1f} N", f"{air:.0f} K", f"{metal:.0f} K", money(shell.price),
                     shell.verdict])
    assert abs(shell_grams(SHELLS["asa"]) - base) < 1.0
    return table(["Crown shroud", "Shroud, g", "Staff, kg", "CG, m", "Push to topple", "Air in the head",
                  "Projector cradle", "$", "Verdict"], rows)


def cost_table() -> str:
    names = list(dict.fromkeys(r["subsystem"] for r in bom()))
    rows = []
    for name in names:
        got = [r for r in bom() if r["subsystem"] == name]
        row = [name]
        for v in VARIANTS:
            row += [money(sum(r["price_usd"] * r[v] for r in got if r[v])),
                    money(sum(r["mass_g"] * r[v] for r in got if r[v]))]
        rows.append(row)
    total = ["**Total**"]
    for v in VARIANTS:
        total += [f"**{money(cost(v))}**", f"**{money(1000 * sum(m for m, _ in masses(v).values()))}**"]
    return table(["Subsystem", "Light, $", "g", "Balanced, $", "g", "Heavy, $", "g"], [*rows, total])


def parts_table(subsystem: str) -> str:
    """The rows of one subsystem that go into a staff."""
    rows = []
    for r in bom():
        if r["subsystem"] != subsystem or not any(r[v] for v in VARIANTS):
            continue
        source = f"[{r['vendor']}]({r['url']})" if r["url"] else r["vendor"]
        counts = [str(r[v]) for v in VARIANTS]
        qty = counts[0] if len(set(counts)) == 1 else " / ".join(counts)
        price = f"{r['price_usd']:.2f}" + {"listed": "", "converted": " ᶜ", "estimate": " ᵉ"}[r["price_basis"]]
        mass = f"{r['mass_g']:g}" + (" ᵉ" if r["mass_basis"] == "estimate" else "")
        rows.append([r["item"], r["part_number"] or "—", source, qty, price, mass, r["dims_mm"] or "—",
                     f"{r['power_w']:.2g}" if r["power_w"] else "—"])
    return table(["Item", "Part number", "Source", "Qty", "$ each", "g each", "Size, mm", "W"], rows)


def alternatives_table() -> str:
    rows = []
    for r in bom():
        if any(r[v] for v in VARIANTS) or r["item"].startswith(tuple(MARKS.values())):
            continue
        name = r["item"].replace("Alternative: ", "")
        name = name[0].upper() + name[1:]
        name = f"[{name}]({r['url']})" if r["url"] else name
        price = "—" if r["price_usd"] is None else money(r["price_usd"])
        rows.append([r["subsystem"], name, price, "—" if r["mass_g"] is None else f"{r['mass_g']:g}", r["notes"]])
    return table(["Subsystem", "Considered", "$", "g", "Why not"], rows)


def marked_rows(mark: str) -> list[list[str]]:
    rows = []
    for r in marked(mark):
        name = r["item"].removeprefix(mark)
        source = f"[{r['vendor']}]({r['url']})" if r["url"] else r["vendor"]
        guess = " ᵉ" if r["price_basis"] == "estimate" else ""
        rows.append([name[0].upper() + name[1:], source, f"{r['price_usd']:.2f}{guess}", f"{r['mass_g']:g}",
                     r["dims_mm"] or "—", r["notes"]])
    return rows


def ferrule_table(mark: str) -> str:
    """The ferrule's rows of the parts list, or the dock's, with their sum."""
    got = marked(mark)
    total = ["**Total**", "", f"**{sum(r['price_usd'] for r in got):.2f}**",
             f"**{sum(r['mass_g'] for r in got):,.0f}**", "", ""]
    return table(["Item", "Source", "$", "g", "Size, mm", "Notes"], [*marked_rows(mark), total])


def legless_table() -> str:
    """Each build on its legs, and with the ferrule: in the hand, and standing at home."""
    rows = []
    for v in VARIANTS:
        old, new, home = handling(masses(v)), carrying(legless(v)), docked(v)
        staff, base = legless_cost(v)
        for name, h, kg, angle, push, dollars in (
                (f"**{NAMES[v]}**, on legs", old, "—", old["tip_angle_deg"], old["push_to_tip_N"], money(cost(v))),
                ("legless, with the dock", new, f"{home['mass_kg']:.1f}", home["tip_angle_deg"],
                 home["push_to_tip_N"], f"{money(staff)} + {money(base)}")):
            rows.append([name, f"{h['mass_kg']:.2f}", f"{h['cg_m']:.2f}", f"{h['grip_to_cg_m']:.2f}",
                         f"{h['lean_torque_Nm']:.0f}", f"{h['swing_inertia_kgm2']:.1f}", kg, f"{angle:.0f}°",
                         f"{push:.1f}", dollars])
    return table(["Build", "Staff, kg", "CG, m", "CG below the grip, m", f"Wrist torque at {LEAN:.0f}°, N·m",
                  "Swing inertia, kg·m²", "With dock, kg", "Tips past", "Push at 1.5 m, N", "Parts, $"], rows)


def spine_table() -> str:
    """The legless Balanced staff on three shafts: today's, the radiator's, and the slotted one."""
    v, heat, rows = "balanced", thermal.shafts(), []
    feet = cost(v) - legless_cost(v)[0]
    for name, parts, option, items, dollars, touch in (
            ("Bare aluminium, as it is", masses(v), "", ("shaft_tube", "heat_shoe"), cost(v),
             thermal.temperatures(heat["bare_065"], thermal.COMPUTE_W)["touch_K"]),
            ("[Finned radiator](THERMAL_RADIATOR.md), carbon below", with_radiator(v), "radiator",
             ("lower_tube", "radiator_collar", "bond", "heat_shoe"), radiator_cost(v),
             thermal.temperatures(heat["along_carbon"], thermal.COMPUTE_W)["touch_K"]),
            ("**Thermal spine**", with_spine(v), "spine", tuple(weighed(SPINE)), spine_cost(v),
             spine.gen1(thermal.COMPUTE_W)["touch_K"])):
        h = carrying(off_its_legs(parts), option)
        shaft = 1000 * sum(parts[i][0] for i in items)
        rows.append([name, money(shaft), f"{h['mass_kg']:.2f}", f"{h['cg_m']:.2f}",
                     f"{h['grip_to_cg_m']:.2f}", f"{h['lean_torque_Nm']:.0f}", f"{h['swing_inertia_kgm2']:.2f}",
                     f"{thermal.ROOM + touch:.0f}", money(dollars - feet)])
    return table(["Shaft", "Shaft and cooling, g", "Staff, kg", "CG, m", "CG below the grip, m",
                  f"Wrist torque at {LEAN:.0f}°, N·m", "Swing inertia, kg·m²", "Hottest metal at 13 W, °C",
                  "Parts, $"], rows)


def spine_parts_table(mark: str = SPINE) -> str:
    """The spine's rows of the parts list, or the open crown's, for one staff."""
    rows, dollars, grams = [], 0.0, 0.0
    for r, cells in zip(marked(mark), marked_rows(mark)):
        n = pieces(r)
        dollars, grams = dollars + n * r["price_usd"], grams + n * r["mass_g"]
        rows.append([cells[0], str(n), *cells[1:]])
    return table(["Item", "Qty", "Source", "$ each", "g each", "Size, mm", "Notes"],
                 [*rows, ["**Total**", "", "", f"**{dollars:,.0f}**", f"**{grams:,.0f}**", "", ""]])


def crown_table() -> str:
    """The staff to build, and the same with the closed head."""
    spent = legless_cost()[0] + spine_cost() - cost("balanced")
    new, old = crown_prices()
    rows = []
    for name, parts, dollars in (("**Open crown**, nothing on its deck", to_build(), spent + new - old),
                                 ("Closed head that turns", closed_head(), spent)):
        h = carrying(parts, "spine")
        rows.append([name, f"{1e3 * above_the_collar(parts):,.0f}", f"{h['mass_kg']:.2f}", f"{h['cg_m']:.2f}",
                     f"{h['lean_torque_Nm']:.0f}", f"{h['swing_inertia_kgm2']:.2f}", money(dollars)])
    return table(["Head", "Above the camera ring, g", "Staff, kg", "CG, m", f"Wrist torque at {LEAN:.0f}°, N·m",
                  "Swing inertia, kg·m²", "Parts, $"], rows)


def option_table() -> str:
    """What the finned radiator adds to the parts list, and what it replaces."""
    rows = marked_rows(OPTION)
    for v in ("balanced", "light"):
        tube = TUBES[SHAFT[v]]
        rows.append([f"Instead of the {NAMES[v]} shaft, {tube.name}", "", f"−{tube.price:.2f}",
                     f"−{tube.g_per_m * TUBE_LENGTH:.0f}", "", ""])
    return table(["Item", "Source", "$", "g", "Size, mm", "Notes"], rows)


MADE = {"print": "3D print", "melt": "3D print in metal", "cnc": "CNC", "cut": "laser or waterjet",
        "stock": "cut and drill"}


def drawn_table(group: str) -> str:
    """The parts of one group with their files and how to make them."""
    manifest = json.loads(MANIFEST.read_text(encoding="utf-8"))
    rows = []
    for p in PARTS:
        if p.group != group:
            continue
        m = manifest[p.name]
        files = [f"[drawing](../cad/drawings/{p.name}.svg)", f"[scad](../cad/scad/{p.name}.scad)"]
        if "stl" in m:
            files.insert(1, f"[stl](../cad/{m['stl']})")
        if (ROOT / "cad" / "step" / f"{p.name}.step").exists():
            files.insert(2, f"[step](../cad/step/{p.name}.step)")
        how = MADE[p.process]
        if p.process == "print":
            how += f", {p.bed}, {100 * p.infill:.0f}% infill"
            extra = {"none": "", "brim only": ", with a brim"}
            how += extra.get(p.supports, f", support {p.supports}")
        grams = f"{m['mass_g']:,.0f}" if m["mass_g"] >= 1000 else f"{m['mass_g']:.3g}"
        rows.append([p.title, " · ".join(files), str(p.qty), MATERIALS[p.material].title, how,
                     " × ".join(f"{v:.4g}" for v in m["size_mm"]), grams, p.fit, p.instead or "—"])
    return table(["Part", "Files", "Qty", "Material", "How", "Size, mm", "g each", "Fit that matters", "Or"], rows)


def tables() -> dict[str, str]:
    """Every generated block of the documents, by the name in its marker."""
    names = list(dict.fromkeys(r["subsystem"] for r in bom()))
    return {"variants": variants_table(), "shafts": shaft_table(), "matrix": matrix_table(),
            "shells": shell_table(),
            "costs": cost_table(), "alternatives": alternatives_table(), "fasteners": fasteners.table(),
            "radiator": radiator_table(),
            "option": option_table(), "radiator fasteners": fasteners.table(fasteners.RADIATOR_SCREWS),
            "legless": legless_table(), "ferrule": ferrule_table(LEGLESS), "dock": ferrule_table(DOCK),
            "legless fasteners": fasteners.table(fasteners.LEGLESS_SCREWS),
            "spine": spine_table(), "spine parts": spine_parts_table(),
            "spine fasteners": fasteners.table(fasteners.SPINE_SCREWS),
            "crown": crown_table(), "crown parts": spine_parts_table(CROWN),
            "crown fasteners": fasteners.table(fasteners.CROWN_SCREWS)} | {
                f"parts: {n}": parts_table(n) for n in names} | {
                f"drawn: {g}": drawn_table(g) for g in "abcdefghij"}


BLOCK = re.compile(r"(<!-- table: (.+?) -->\n)(.*?)(<!-- end -->)", re.S)


def filled(text: str) -> str:
    """The document with each marked table replaced by a fresh one. The cost of the build plan is not ours: see
    ``procurement/pages.py``."""
    fresh = tables()
    return BLOCK.sub(lambda m: f"{m[1]}{fresh[m[2]]}\n{m[4]}" if m[2] in fresh else m[0], text)


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    parser.add_argument("--write", action="store_true", help="update the tables in docs/")
    args = parser.parse_args(argv)
    for name, text in tables().items():
        print(f"\n## {name}\n\n{text}")
    print("\nsim.trades.MASSES, from the Balanced staff:")
    for name, (kg, z) in sections().items():
        print(f'    "{name}": ({kg:.3f}, {z:.3f}),')
    if args.write:
        for page in PAGES:
            page.write_text(filled(page.read_text(encoding="utf-8")), encoding="utf-8")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
