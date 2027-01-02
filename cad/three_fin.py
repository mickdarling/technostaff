"""G1 v1.3 engineering study. Run python3 -m cad.three_fin from the repository root."""
from __future__ import annotations

import json
import math
from dataclasses import replace
from functools import lru_cache
from pathlib import Path

from sim import cam_crown as optics
from sim import legs, open_crown
from sim import tripod as stand

from . import assembly, cam_crown, weights
from . import open_crown as rays
from .scad import Program

VERSION = "G1 v1.3"
ROOT = Path(__file__).parent
OPTIONS = {"v13": 1, "crown": 1, "spine": 1}
CHANGED = {
    "assembly": ("crown_neck", "crown_fins", "crown_cable_fin", "crown_films",
                 "spine_blades", "spine_collars", "heat_pipes", "spine_tube"),
    "cam_assembly": ("cam_deck", "cam_hub"),
    "axial_assembly": ("axial_rollers",),
}


@lru_cache(None)
def program(name: str) -> Program:
    return Program(ROOT / "scad" / f"{name}.scad", OPTIONS)


D = program("params").values()
HEAD = replace(optics.CROWN, fins=int(D["oc_count"]), first=D["oc_fin_a"], stop=D["oc_stop"][0])


@lru_cache(None)
def fixed(item: str):
    for name, items in CHANGED.items():
        if item in items:
            return program(name).solid("at_" + item)
    raise KeyError(item)


@lru_cache(None)
def tree(item: str, el: float | None, pan: float) -> tuple:
    # The moving optics are identical. Only rebuild the changed stationary obstructions.
    if not any(item in items for items in CHANGED.values()):
        return cam_crown._tree(item, el, pan)
    return rays._boxed([(item, f.verts[0], f.verts[i], f.verts[i + 1])
                        for f in fixed(item).facets for i in range(1, len(f.verts) - 1)])


def axial_field(scale: float = 0.9, pan: float = 0, steps: int = 20) -> dict:
    """Test centre rays and four offsets on a grid including both edges."""
    if not 0 < scale <= 1 or steps < 1:
        raise ValueError("invalid field")
    z = D["tilt_z"] - D["pivot_drop"]
    offsets = ((0, 0), (-0.75, 0), (0.75, 0), (0, -0.75), (0, 0.75))
    coords = [scale * i / steps for i in range(-steps, steps + 1)]
    legs = [((x, y, z), cam_crown.unit((cam_crown.HIGH * h, cam_crown.WIDE * w, 1)), 320)
            for h in coords for w in coords for x, y in offsets]
    hits = cam_crown._hits(legs, cam_crown.PARK, pan, (*cam_crown.LIT, "cam_mirror"), tree)
    return cam_crown.axial._tally(hits, len(offsets), len(coords)**2)


def optics_check() -> dict:
    result = {}
    for name, find in [("v1.2", cam_crown._tree), ("v1.3", tree)]:
        for sign in (-1, 1):
            for pan in range(46):
                wall = cam_crown.wall(0, sign * pan, grid=(24, 14), tree_for=find)
                if wall["clean"] < 1:
                    result[f"{name} first shadow {sign:+}"] = wall
                    break
    result["axial"] = {str(scale): axial_field(scale) for scale in (1.0, 0.95, 0.90)}
    result["side_park"] = axial_field(1.0, 90)
    return result


def clearances() -> dict:
    checks = [("crown_fins", "axial_rollers"), ("crown_cable_fin", "cam_pan_motor"),
              ("crown_films", "cam_pan_motor"), ("crown_cable_fin", "cam_wheel"),
              ("crown_fins", "cam_hub"), ("crown_cable_fin", "cam_hub"),
              ("crown_fins", "crown_neck"), ("crown_cable_fin", "crown_neck"),
              ("cam_hub", "cam_pan_motor"), ("cam_hub", "axial_rollers")]
    return {a + " / " + b: round(assembly.overlap(fixed(a), cam_crown.place(b) if b in cam_crown.MOVED
                                                else fixed(b)), 3) for a, b in checks}


def layout(d: dict) -> dict:
    bottom = d["gr_z"] + d["gr_low"]
    top = d["sp_z"][-1] + d["sp_len"] + 2 * d["sp_over"]
    # Two broad faces per blade, ignoring foot and corner fillets.
    area = len(d["sp_z"]) * d["sp_n"] * d["sp_len"] * (d["sp_od"] - d["tube_od"])
    return {"grip_start_mm": bottom, "collar_gap_mm": bottom - top,
            "blade_gap_mm": bottom - top + d["sp_over"], "face_cm2": round(area / 100, 2)}


def planted(mass_kg: float, balance_m: float, lean_deg: float) -> float:
    """Horizontal hand force in N. Static point contact, no vertical hand load or user body weight."""
    if abs(lean_deg) >= 90:
        raise ValueError("the planted model needs a hand above the tip")
    return mass_kg * 9.81 * balance_m * math.tan(math.radians(lean_deg)) / (D["gr_z"] / 1000)


GRIPS = {"B": (186.0, 1180.0), "C": (208.0, 1180.0)}  # g, and height in mm


@lru_cache(None)
def changes() -> tuple[tuple[str, float, float], ...]:
    """From the open build to the head, neck and blades of v1.3: what, g, and its height in mm."""
    manifest = json.loads((ROOT / "manifest.json").read_text())
    axial = json.loads((ROOT / "axial/report.json").read_text())["difference"]["crown_g"]
    cam = json.loads(cam_crown.RESULTS.read_text())["hanging"]["more_than_flashlight_g"]
    out = [("v1.2 top vs open", axial + cam, D["tilt_z"] + D["oc_floor"]),
           ("one fewer steel fin", -manifest["crown_fin"]["mass_g"], manifest["crown_fin"]["height_mm"])]
    for part, group, density in [("spine_blade", "spine_blades", 2.7),
                                 ("thermal_spine_collar", "spine_collars", 2.7),
                                 ("crown_neck", "crown_neck", 2.7)]:
        ref = manifest[part]
        new = fixed(group)
        out += [(part + " removed", -ref["quantity"] * ref["mass_g"], ref["height_mm"]),
                (part + " fitted", new.volume() * density / 1000, (new.lo[2] + new.hi[2]) / 2)]
    return tuple(out)


def body(grip: str) -> tuple[float, float, float]:
    """v1.3 with one of the grips and without legs: kg, balance point in m above the tip, kg m2 about it."""
    parts = [*weights.to_build().values(), *((g / 1000, z / 1000) for _, g, z in changes())]
    parts.append((GRIPS[grip][0] / 1000, GRIPS[grip][1] / 1000))
    mass = sum(kg for kg, _ in parts)
    at = sum(kg * z for kg, z in parts) / mass
    return mass, at, sum(kg * (z - at) ** 2 for kg, z in parts)


def loads() -> dict:
    """Signed changes from the open build. Retain allowances for unchanged fittings and pipes."""
    mass, cg, _ = legs.STAFF
    moment = mass * cg
    listed = {}

    def add(label, grams, height_mm):
        nonlocal mass, moment
        listed[label] = round(grams, 1)
        mass += grams / 1000
        moment += grams * height_mm / 1e6

    for change in changes():
        add(*change)

    def mode():
        balance = moment / mass
        return {"kg": round(mass, 3), "balance_m": round(balance, 3), "weight_N": round(mass * 9.81, 1),
                "planted_N": {str(a): round(planted(mass, balance, a), 2) for a in (0, 5, 10, 15)},
                "horizontal_Nm": round(abs(moment - mass * D["gr_z"] / 1000) * 9.81, 2)}

    add("grip B", *GRIPS["B"])
    light = mode()
    add("grip C vs B", GRIPS["C"][0] - GRIPS["B"][0], GRIPS["C"][1])
    grams, (folded, opened) = 1000 * stand.CHOSEN.all_kg, stand.CHOSEN.centre
    add("three legs", grams, 1000 * folded)  # as it is carried
    heavy = mode()
    down = grams * (folded - opened) / 1000  # the same legs, open: their weight sinks
    return {"changes_g": listed, "L": light, "H": heavy | {"balance_open_m": round((moment - down) / mass, 3)}}


def report():
    return {"version": VERSION, "angles_deg": [round(math.degrees(a)) for a in HEAD.azimuths],
            "fin_only_half_pan_deg": [open_crown.free_each_side(c.posed(0), 0) for c in (optics.CROWN, HEAD)],
            "park_clear_mm": optics.beside(HEAD.posed(cam_crown.PARK), optics.PARKED)["clear"],
            "old": layout(cam_crown.D), "new": layout(D), "loads": loads(),
            "overlap_mm3": clearances(), "light": optics_check()}


if __name__ == "__main__":
    print(json.dumps(report(), indent=2))
