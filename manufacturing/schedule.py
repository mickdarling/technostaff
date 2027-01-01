"""The machined and printed parts as a shop needs them: fits, threads, finish, masking and order.

Sizes, weights and quantities come from the CAD. This file adds what a mesh cannot say. ``python3 -m manufacturing
--write`` turns both into the schedules beside it: for the shaft and dock, for the crown, and for the closed head.
"""

from __future__ import annotations

import json
from collections.abc import Callable
from dataclasses import dataclass
from functools import lru_cache
from pathlib import Path

from cad.assembly import CROWN_OUT, dims
from cad.dxf import FLAT
from cad.parts import BY_NAME, PARTS, Part, values

HERE = Path(__file__).resolve().parent
MANIFEST = json.loads((HERE.parent / "cad" / "manifest.json").read_text(encoding="utf-8"))

# ISO 286 limits in micrometres: (class, over mm, up to and including mm) -> (lower, upper).
ISO286 = {("g6", 6, 10): (-14, -5), ("g6", 30, 50): (-25, -9), ("h7", 6, 10): (-15, 0), ("H7", 1, 3): (0, 10),
          ("K6", 50, 80): (-15, 4)}
HARDCOAT_UM = 50  # thickness ordered; half of it grows outward, so a diameter gains this much


def limits(fit: str, size: float) -> tuple[float, float]:
    """Lowest and highest diameter in mm that a fit allows."""
    low, high = next(v for (name, a, b), v in ISO286.items() if name == fit and a < size <= b)
    return size + low / 1000, size + high / 1000


@dataclass(frozen=True)
class Feature:
    """One thing the shop must hit, and how we will check it."""

    what: str
    nominal: float  # mm
    low: float
    high: float
    check: str

    def text(self) -> str:
        return f"{self.what} {self.low:.3f} to {self.high:.3f}"


@dataclass(frozen=True)
class Machined:
    part: str
    stock: str
    datums: str
    features: tuple[Feature, ...]
    geometry: tuple[str, ...]  # position, flatness and so on, in words a drawing can carry
    threads: str
    finish: str
    mask: str
    route: str
    unit_usd: float  # estimate, quantity as listed
    order: str  # first, or what has to be measured before
    spare: int = 0


def fit(what: str, size: float, name: str, check: str) -> Feature:
    return Feature(f"{what} {size:g} {name}", size, *limits(name, size), check)


def band(what: str, size: float, minus: float, plus: float, check: str) -> Feature:
    return Feature(what, size, size - minus, size + plus, check)


D = dims("spine")
CLEAR = "Type II clear or black, 8 to 12 µm"
HARD = f"Type III, {HARDCOAT_UM} µm, black, sealed"
TUBE = "after the carbon tube has been measured"

MACHINED = (
    Machined("head_base", "6061-T6 plate, 160 × 140 × 12.7", "A: top face. B: Ø30 bore. C: the flat edge",
             (band("Bore", D["spindle_bore"], 0.0, 0.05, "calipers"),
              band("Boss Ø", 48.6, 0.05, 0.05, "micrometer")),
             ("Top face flat within 0.1", "Boss face parallel to A within 0.05",
              "Six spindle holes Ø0.2 position to A and B"),
             "7 × M3 × 0.5-6H through", "Type II black", "Projector pad and boss face bare", "3-axis mill, two sides",
             120.0, "first"),
    Machined("spindle", "6061-T6 bar, Ø2 in", "A: axis of the two bearing seats. B: lower face",
             (fit("Lower seat Ø", D["low_brg"][0], "g6", "0.001 mm micrometer"),
              fit("Upper seat Ø", D["top_brg"][0], "g6", "0.001 mm micrometer")),
             ("Seats coaxial within Ø0.02", "Lower face square to A within 0.02", "Shoulder runout 0.02"),
             "6 × M3 × 0.5-6H, 8 deep", CLEAR, "Both bearing seats bare", "Lathe with live tools", 110.0, "first"),
    Machined("projector_cradle", "6061-T6 block, 64 × 57 × 45", "A: underside. B: back wall. C: pin bore axis",
             (fit("Pin holes Ø", D["mod_pin_d"], "H7", "pin gauges, 2.000 in and 2.010 out"),
              band("Pin pitch", D["mod_pin_pitch"], 0.05, 0.05, "calipers over two pins")),
             ("Back wall flat within 0.05, square to A within 0.1",),
             "4 × M2.5 × 0.45-6H, 8 deep. 2 × M2.5 × 0.45-6H, 8 deep, top. 4 × M1.6 × 0.35-6H, 3.5 deep",
             "Type II black", "Back wall bare: it carries heat", "3-axis mill, three sides", 130.0,
             "after the projector has been measured"),
    Machined("trunnion_pin", "6061-T6 bar, Ø1/2 in", "A: axis of the journal",
             (fit("Journal Ø", 8.0, "g6", "0.001 mm micrometer"), fit("Spigot Ø", 8.0, "h7", "micrometer")),
             ("Journal and spigot coaxial within Ø0.02", "Collar face square to A within 0.02"),
             "1 × M3 × 0.5-6H, 6 deep", "none", "whole part bare", "Lathe", 35.0, "first", spare=1),
    Machined("switch_saddle", "6061-T6 bar, Ø1 in", "A: seat. B: thread axis",
             (band("Underside radius", D["tube_od"] / 2, 0.0, 0.1, "radius gauge, or the tube itself"),),
             ("Thread square to A within 0.2",),
             "1 × M16 × 1-6H through, by estimate: measure the switch first", HARD, "Thread: cut it after the coat",
             "Lathe, then a 2 in ball or boring head", 30.0, "after both switches have been measured"),
    Machined("spine_shoe", "6061-T6 bar, Ø2 in", "A: flat face. B: axis of the round face",
             (band("Round face radius", round(D["tube_id"] / 2 - 0.2, 2), 0.05, 0.05,
                   "against the tube, with a feeler gauge"),
              band("Pipe bores Ø", D["sp_pipe_d"] + D["sp_pipe_fit"], 0.0, 0.05, "a pipe slides in")),
             ("Flat face flat within 0.05", "Pipe bores parallel to B within 0.1 over 60"),
             "2 × M4 × 0.7-6H, through to the flat", HARD, "Flat face, both pipe bores and threads", "Lathe and mill",
             75.0, TUBE),
    Machined("thermal_spine_collar", "6061-T6 bar, Ø2 in × 205", "A: axis of the outside. B: lower end",
             (band("Outside Ø, finished", D["carbon_id"] - 2 * D["sp_fit"], 0.05, 0.0,
                   "micrometer, both ends, after the coat"),
              band("Grooves, width", D["sp_t"] + 2 * D["sp_glue"], 0.0, 0.05, "a coated blade slides in"),
              band("Pipe bores Ø", D["sp_pipe_d"] + D["sp_pipe_fit"], 0.0, 0.05, "a pipe slides through both collars")),
             ("Eight grooves at 45° ± 0.1°, straight within 0.1 over 200", "Straight within 0.05",
              "Countersink the lower end of both pipe bores 1 × 45°"),
             "none", HARD, "Both pipe bores bare", "Wire cut, 200 mm tall: ask for the machine's Z travel first", 225.0,
             TUBE),
    Machined("spine_blade", "6061-T6 sheet, 2.0 mm", "A: one flat side",
             (band("Foot thickness, before the coat", D["sp_t"], 0.05, 0.0, "micrometer"),
              band("Length", D["sp_len"], 0.2, 0.0, "calipers")),
             ("Flat within 0.2 over 160", "Every edge outside the shaft a full R1.0"),
             "none", HARD, "none: clip them by the foot", "Laser cut, then edges rounded by hand or bull-nose cutter",
             4.0, "with the collars, as one anodising lot", spare=2),
    Machined("ferrule", "6061-T6 bar, Ø2 in", "A: axis of the plug. B: shoulder",
             (band("Plug Ø", D["tube_id"] - 0.2, 0.1, 0.0, "slides into the tube"),
              band("Contact seat Ø", D["contact_d"] + 0.3, 0.0, 0.1, "the contact board drops in")),
             ("Plug coaxial with the outside within Ø0.1",),
             "3 × M3 × 0.5-6H at 60, 180 and 300°", CLEAR, "Threads", "Lathe with live tools", 70.0, TUBE),
    Machined("dock_socket", "6061-T6 bar, Ø4.25 in", "A: axis of the bore. B: underside",
             (band("Bore Ø", D["tube_od"] + 2 * D["dock_fit"], 0.0, 0.1, "0.7 more than the tube's largest diameter"),),
             ("Bore square to B within 0.1 over 110",),
             "4 × M5 × 0.8-6H, through the flange", CLEAR, "Threads", "Lathe", 110.0, TUBE),
    Machined("dock_base", "A36 mild steel plate, 5/8 in", "A: top face",
             (band("Middle hole Ø", D["dock_hole"], 0.0, 0.5, "calipers"),),
             ("Flat within 0.5", "Four holes Ø0.3 position to the middle hole"),
             "none; 4 × Ø5.5 countersunk Ø10.4 from below", "Powder coat, matt black", "none",
             "Laser or waterjet, then countersink and break both edges 1.5", 95.0, "first"),
)

# The head: the crown that stands still, docs/OPEN_CROWN.md. The sizes that only its parts have.
CRADLE, FIN = values("crown_cradle"), values("crown_fin")
SHEET = 1.88  # mm, .074 in: the nearest that the shop sells to the 2.0 of the drawing

CROWN_MACHINED = (
    Machined("crown_cradle", "6061-T6 bar, Ø3.25 in", "A: underside of the flange. B: back wall. C: pin bore axis",
             (fit("Pin holes Ø", D["mod_pin_d"], "H7", "pin gauges, 2.000 in and 2.010 out"),
              band("Pin pitch", D["mod_pin_pitch"], 0.05, 0.05, "calipers over two pins"),
              band("Between the side walls", round(CRADLE.far - CRADLE.near, 2), 0.0, 0.1, "calipers"),
              band("Flange Ø", 2 * CRADLE.flange_r, 0.1, 0.0, "calipers")),
             ("Back wall flat within 0.05, square to A within 0.1", "Pin holes to the flange's axis Ø0.1"),
             "4 × M2.5 × 0.45-6H, 8 deep. 4 × M1.6 × 0.35-6H, 3.5 deep. 4 × M3 × 0.5-6H through", "Type II black",
             "Back wall and underside of the flange bare: they carry heat", "Lathe, then 3-axis mill", 150.0,
             "after the projector has been measured"),
    Machined("crown_deck", "6061-T6 plate, Ø6 in × 3/8", "A: underside. B: axis of the rim",
             (band("Rim Ø", D["oc_across"], 0.2, 0.2, "calipers"),),
             ("Flat within 0.2", "Four screw holes Ø0.2 position to B"),
             "16 × M3 × 0.5-6H through. 1 × 1/4-20 UNC-2B through the boss", "Bead blast, then type II black",
             "Threads", "Lathe, then mill", 70.0, "with the cradle"),
    Machined("crown_fin", "304 stainless sheet, .074 in", "A: one flat side",
             (band("Thickness", SHEET, 0.13, 0.13, "micrometer"),
              band("Holes Ø", 3.2, 0.0, 0.2, "an M3 screw drops through"),
              band("Lowest corner to the shoulders", round(FIN.shoulder, 2), 0.13, 0.13,
                   "calipers. All four that are used within 0.1 of each other: they hold the deck level")),
             ("Flat within 0.3 over its length",), "none", "none from the shop: matt black paint at home", "none",
             "Laser cut. At home: every long edge a full round, then two holes countersunk Ø6.2, side +y",
             9.0, "first", spare=2),
    Machined("crown_cable_fin", "304 stainless sheet, .074 in", "A: one flat side",
             (band("Thickness", SHEET, 0.13, 0.13, "micrometer"),
              band("Holes Ø", 3.2, 0.0, 0.2, "an M3 screw drops through"),
              band("Lowest corner to the shoulders", round(FIN.shoulder, 2), 0.13, 0.13,
                   "within 0.1 of the other three")),
             ("Flat within 0.3 over its length",), "none", "none from the shop: black film at home", "none",
             "Laser cut. At home: both long edges a full round, then two holes countersunk Ø6.2, cable side",
             9.0, "with the other fins, from one sheet", spare=1),
)
BY_PART = {m.part: m for m in (*MACHINED, *CROWN_MACHINED)}


@dataclass(frozen=True)
class Printed:
    part: str
    process: str  # what to order, and what the home printer does instead
    insert: str  # M3 or M2.5 heat-set inserts, with how many
    ream: str
    note: str


SLS = "MJF or SLS PA12, dyed black"
METAL = "aluminium 6061, printed in metal (SLM), as built"
PRINTED = (
    Printed("crown_shell", "ASA at home, or MJF PA12 dyed", "4 × M3", "none",
            "Black inside. One 5 × 4 mm magnet, glued. The bond to the glass is the seal"),
    Printed("bearing_cap", SLS, "none", "none", "Holes Ø3.4 clear"),
    Printed("pan_housing", SLS, "none", "both bearing seats, Ø52 and Ø58, +0.05/0",
            "A printed seat comes out ±0.3: leave 0.3 for the reamer or a lathe"),
    Printed("module_clamp", SLS, "none", "none", "Must stay springy"),
    Printed("filter_holder", "ASA at home, 100% infill, matt black", "none", "glass seat Ø25.4 +0.2/0",
            "Dyed nylon is black on the skin only: do not use it here, light may leak through a cut"),
    Printed("mirror_carrier", SLS, "none", "spigot hole Ø8 H7", "Cheeks parallel within 0.2 after cooling"),
    Printed("yoke_motor_arm", SLS, "2 × M3", "none", "Tilt axis height ±0.1 from the base"),
    Printed("yoke_bearing_arm", SLS, "2 × M3", "bearing seat Ø16 +0.03/0", "Carries the hard stops"),
    Printed("camera_bracket", SLS, "none", "none", "M2 self-tapping into Ø1.7"),
    Printed("camera_ring", "ASA at home, or MJF PA12 dyed", "4 × M3", "tube socket Ø51.1, to suit the tube",
            "Measure the shaft first: its outside may differ by half a millimetre"),
    Printed("camera_core", SLS, "none", "none", "Board posts in one plane within 0.1 per side"),
    Printed("battery_sled", SLS, "none", "none", "No sharp edge may touch a cell"),
    Printed("safety_sled", SLS, "none", "none", "M2.5 self-tapping into Ø2.1"),
    Printed("compute_sled", SLS, "none", "none", "Softens at 90 °C or above in nylon; do not print it in PLA"),
)
CROWN_PRINTED = (
    Printed("crown_neck", METAL, "none", "bore Ø76 +0.1/0, then tap 16 × M3",
            "Four pairs of ears: file until a 2.0 mm sheet slides in between each. Ask for all powder out of the four "
            "slits, and for no supports between the ribs. Matt black paint inside and out"),
    Printed("crown_lid", "ASA at home, 100% infill, matt black", "none", "glass seat Ø25.4 +0.2/0",
            "A safety part: only the glass may let light out. Not in dyed nylon"),
    Printed("crown_shelf", SLS, "none", "none", "M2 self-tapping into Ø1.6"),
    Printed("crown_vent", SLS, "none", "none",
            "All powder out of the ten channels. Held against a lamp it must stay dark. M2.5 self-tapping into Ø2.05"),
    Printed("crown_hub", SLS, "8 × M3", "bearing seat Ø58 +0.05/0",
            "A printed seat comes out ±0.3: leave 0.3 for the reamer or a lathe"),
    Printed("crown_post", SLS, "none", "none", "M2 self-tapping into Ø1.6"),
    Printed("crown_yoke", SLS, "none", "rim down to Ø45 g6, small seat Ø16 +0.03/0",
            "Carries the hard stops. Tilt axis ±0.1 from the motor's face"),
    Printed("crown_tray", SLS, "none", "spigot hole Ø8 H7", "Cheeks parallel within 0.2 after cooling"),
)


# ``MACHINED`` and ``PRINTED`` still hold the closed head, which the open crown replaces. Nobody is asked to make it.
# The filter holder is made with either head: the bench rig needs it.
CLOSED_HEAD = set(CROWN_OUT) - {"filter_holder"}
SHAFT_MACHINED = tuple(m for m in MACHINED if m.part not in CLOSED_HEAD)
SHAFT_PRINTED = tuple(q for q in PRINTED if q.part not in CLOSED_HEAD)
TO_MACHINE, TO_PRINT = (*SHAFT_MACHINED, *CROWN_MACHINED), (*SHAFT_PRINTED, *CROWN_PRINTED)


@lru_cache(maxsize=1)
def in_build() -> dict[str, Part]:
    """The fabricated parts of the staff with the closed head: Balanced, legless, thermal spine, with its dock."""
    legs = {"foot_hub", "foot_lid", "foot_leg", "ballast_ring", "service_endcap"}
    swapped = {"shaft_tube", "heat_shoe"}  # the carbon shaft and the spine shoe replace them
    return {p.name: p for p in PARTS if p.option in ("", "spine", "legless", "dock") and p.name not in legs | swapped}


def in_crown() -> dict[str, Part]:
    """The fabricated parts of the open crown. They take the place of some of the others."""
    return {p.name: p for p in PARTS if p.option == "crown"}


CNC_COLUMNS = ("part_id", "title", "quantity", "spares", "material", "stock", "finished_size_mm", "mass_g_each",
               "critical_features", "datums", "geometry", "threads", "finish", "mask", "route", "unit_usd_estimate",
               "lot_usd_estimate", "order", "inspect_with", "drawing", "model")
PRINT_COLUMNS = ("part_id", "title", "quantity", "process", "orientation", "infill_at_home", "size_mm", "mass_g_each",
                 "inserts", "ream_after", "fit", "note", "stl")


def cnc_rows(some: tuple[Machined, ...]) -> list[dict]:
    out = []
    for m in some:
        p, entry = BY_NAME[m.part], MANIFEST[m.part]
        count = p.qty + m.spare
        out.append({
            "part_id": m.part, "title": p.title, "quantity": p.qty, "spares": m.spare,
            "material": entry["material"], "stock": m.stock,
            "finished_size_mm": " x ".join(f"{v:g}" for v in entry["size_mm"]), "mass_g_each": entry["mass_g"],
            "critical_features": "; ".join(f.text() for f in m.features), "datums": m.datums,
            "geometry": "; ".join(m.geometry), "threads": m.threads, "finish": m.finish, "mask": m.mask,
            "route": m.route, "unit_usd_estimate": f"{m.unit_usd:.2f}",
            "lot_usd_estimate": f"{m.unit_usd * count:.2f}", "order": m.order,
            "inspect_with": "; ".join(dict.fromkeys(f.check for f in m.features)),
            "drawing": f"cad/drawings/{m.part}.svg",
            "model": f"cad/dxf/{m.part}.dxf" if m.part in FLAT else f"cad/step/{m.part}.step"})
    return out


def print_rows(some: tuple[Printed, ...]) -> list[dict]:
    out = []
    for q in some:
        p, entry = BY_NAME[q.part], MANIFEST[q.part]
        out.append({
            "part_id": q.part, "title": p.title, "quantity": p.qty, "process": q.process, "orientation": p.bed,
            "infill_at_home": f"{100 * p.infill:.0f}%" if p.process == "print" else "not at home",
            "size_mm": " x ".join(f"{v:g}" for v in entry["size_mm"]),
            "mass_g_each": entry["mass_g"], "inserts": q.insert, "ream_after": q.ream, "fit": p.fit, "note": q.note,
            "stl": f"cad/{entry['stl']}"})
    return out


FILES: dict[str, tuple[tuple[str, ...], Callable[[], list[dict]]]] = {
    "cnc_parts_schedule.csv": (CNC_COLUMNS, lambda: cnc_rows(SHAFT_MACHINED)),
    "print_parts_schedule.csv": (PRINT_COLUMNS, lambda: print_rows(SHAFT_PRINTED)),
    "crown_cnc_schedule.csv": (CNC_COLUMNS, lambda: cnc_rows(CROWN_MACHINED)),
    "crown_print_schedule.csv": (PRINT_COLUMNS, lambda: print_rows(CROWN_PRINTED)),
    "closed_head_cnc_schedule.csv": (CNC_COLUMNS, lambda: cnc_rows(
        tuple(m for m in MACHINED if m.part in CLOSED_HEAD))),
    "closed_head_print_schedule.csv": (PRINT_COLUMNS, lambda: print_rows(
        tuple(q for q in PRINTED if q.part in CLOSED_HEAD)))}
