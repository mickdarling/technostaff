"""G1 v1.4-H detachable grip and crown. SI units except for CAD coordinates in mm."""
from __future__ import annotations

import json
import math
from dataclasses import dataclass
from pathlib import Path

from sim import legs
from sim import tripod as stand

from . import assembly, three_fin, weights
from .scad import Program

VERSION = "G1 v1.4-H"
ROOT = Path(__file__).resolve().parent.parent
D = three_fin.D
HOOK = D["gr_z"] / 1000
SPLIT = 1.071
HALF = 0.022
EXIT = 0.400
GRAVITY = 9.81
# The tripod as it is drawn, with its legs open.
TRIPOD_KG, OPEN_CG = stand.CHOSEN.all_kg, stand.CHOSEN.centre[1]


def joint() -> dict:
    """Collar clearance is axial only. Retention, cable passages and strength need separate checks."""
    shape = three_fin.layout(D)
    grip = shape["grip_start_mm"]
    top = grip - shape["collar_gap_mm"]
    return {"split_mm": SPLIT * 1000, "collar_mm": 2000 * HALF,
            "lower_gap_mm": round((SPLIT - HALF) * 1000 - top, 1),
            "upper_gap_mm": round(grip - (SPLIT + HALF) * 1000, 1)}


@dataclass(frozen=True)
class Payout:
    """Two fixed posts. Centreline radius and deployed length are design inputs, not a cable specification."""
    length: float = 2.0
    radius: float = 0.035
    pitch: float = 0.098
    turns: int = 2
    ends: float = 0.30  # both tails, strain relief and routing
    slack: float = 0.20  # reserve for hand motion in free use
    offset: float = 0.10  # radial separation between low outlet and stowed grip connector

    def __post_init__(self):
        if not (self.radius > 0 and self.pitch > 2 * self.radius and self.turns >= 1
                and self.ends >= 0 and self.slack >= 0 and self.length > self.ends + self.slack):
            raise ValueError("impossible cable layout")

    @property
    def loop(self):
        # Two internal tangents and two major arcs. Does not include the height of the crossing.
        r, d = self.radius, self.pitch
        return 2 * math.sqrt(d*d - 4*r*r) + 2*r * (math.pi + 2*math.asin(2*r/d))

    def reach(self, hook: float, exit_z: float = EXIT) -> float | None:
        """Horizontal distance from the outlet to a vertical handset. The connector is below the hook."""
        drop = hook - (HOOK - SPLIT) - exit_z
        square = (self.length - self.ends - self.slack)**2 - drop**2
        return math.sqrt(square) if square >= 0 else None

    def stowed_margin(self):
        return self.length - self.ends - self.turns * self.loop - math.hypot(SPLIT - EXIT, self.offset)


def upper_parts() -> dict[str, tuple[float, float]]:
    """Selected v1.3-H masses and their longitudinal positions before new release hardware."""
    parts = weights.to_build()
    # Use the same revision as the comparison card, including the same legacy harness allowances.
    card = json.loads((ROOT / "docs/figures/g1-v1.3.json").read_text())["loads"]
    changes = card["changes_g"]
    shared = {"spine_tube", "circuit_boards", "harness", "fasteners", "switch_saddle", "camera_link"}
    selected = {k: (m, z) for k, (m, z) in parts.items() if k not in shared and z >= SPLIT}
    start, end = D["tube_z"] / 1000, D["tube_top_z"] / 1000
    selected["upper tube"] = (parts["spine_tube"][0] * (end - SPLIT) / (end - start), (end + SPLIT) / 2)
    for name, share, z in [("harness", 0.35, 1.40), ("fasteners", 0.50, 1.48),
                           ("circuit_boards", 2/3, 1.46), ("switch_saddle", 0.5, D["stop_z"]/1000),
                           ("camera_link", 0.5, 1.4)]:
        selected[name] = parts[name][0] * share, z
    selected["crown_neck"] = changes["crown_neck fitted"] / 1000, parts["crown_neck"][1]
    selected["top change"] = changes["v1.2 top vs open"] / 1000, (D["tilt_z"] + D["oc_floor"]) / 1000
    selected["fin change"] = changes["one fewer steel fin"] / 1000, parts["crown_fin"][1]
    selected["grip C"] = (changes["grip B"] + changes["grip C vs B"]) / 1000, 1.18
    return selected


def mass_case(head_kit=0.180, base_kit=0.300, cord=0.100, cord_share=0.50) -> dict:
    """Assumed additions. Cord share models static supported weight, not drag or a snag."""
    if min(head_kit, base_kit, cord) < 0 or not 0 <= cord_share <= 1:
        raise ValueError("invalid mass or cable share")
    card = json.loads((ROOT / "docs/figures/g1-v1.3.json").read_text())["loads"]
    light = card["L"]
    grip_delta = card["changes_g"]["grip C vs B"] / 1000
    reference = light["kg"] + grip_delta + TRIPOD_KG
    first_moment = light["kg"] * light["balance_m"] + grip_delta * 1.18 + TRIPOD_KG * OPEN_CG
    parts = upper_parts()
    upper = sum(m for m, z in parts.values())
    moment = sum(m*z for m, z in parts.values())
    base_dry = reference - upper + base_kit
    # Split the base kit equally between socket/bridge electronics and the payout unit.
    base_moment = first_moment - moment + base_kit * (SPLIT + EXIT) / 2
    hand = upper + head_kit + cord * cord_share
    hand_moment = moment + head_kit * 1.15 + cord * cord_share * SPLIT
    total = reference + head_kit + base_kit + cord
    return {"reference_kg": round(reference, 4), "upper_kg": round(upper, 4), "hand_kg": round(hand, 4),
            "base_kg": round(total - hand, 4),
            "assembled_kg": round(total, 4), "hand_N": round(GRAVITY * hand, 2),
            "above_hook_mm": round(1000 * (hand_moment / hand - HOOK)),
            "horizontal_Nm": round(GRAVITY * abs(hand_moment - hand * HOOK), 2),
            "dry_base_kg": round(base_dry, 4), "dry_base_cg_m": round(base_moment / base_dry, 4)}


def pull(base: dict, outlet: float, upward=0.0, slope=legs.SLOPE) -> float:
    """Static pull to tip over the weakest edge. Ignore cable ballast. No sliding or foot compliance."""
    r = legs.Stance(3, 0.50).edge
    angle = math.radians(slope)
    # Include the off-axis cassette and use the far-side outlet for the upward component.
    lateral = 0.15 * 0.10 / base["dry_base_kg"]
    lever = (r - lateral) * math.cos(angle) - (base["dry_base_cg_m"] + legs.LIFT) * math.sin(angle)
    a = math.radians(upward)
    arm = (outlet + legs.LIFT) * math.cos(a) + (r + 0.10) * math.sin(a)
    if not 0 <= upward <= 90 or outlet <= 0 or lever <= 0:
        raise ValueError("invalid pull geometry")
    return round(GRAVITY * base["dry_base_kg"] * lever / arm, 2)


def coupling() -> dict:
    """Check both the locked interference and the release path on the nominal CAD solids."""
    p = Program(ROOT / "cad/scad/tether_joint.scad")
    if p.value("half_span") != 1000 * HALF:
        raise ValueError("CAD and joint envelope disagree")
    bottom, top, keeper, pilot = (p.solid(n) for n in ("base_band", "grip_band", "keeper", "pilot"))
    tube = p.solid("shaft", z=0)

    def shift(part, x=0, z=0):
        return part.transform(((1, 0, 0, x), (0, 1, 0, 0), (0, 0, 1, z)))

    hits = []
    for dx in range(0, 41, 4):
        clip = shift(keeper, x=-dx)
        hits.extend(assembly.overlap(clip, part) for part in (bottom, top, tube, pilot))
    for dz in range(0, 23, 2):
        for piece in (top, tube):
            part = shift(piece, z=dz)
            hits.extend(assembly.overlap(part, obj) for obj in (bottom, pilot, shift(keeper, x=-40)))
    return {"worst_overlap_mm3": round(max(hits), 4), "samples": len(hits),
            "locked_2mm_mm3": round(assembly.overlap(keeper, shift(top, z=2)), 2),
            "misaligned_mm3": round(assembly.overlap(bottom, assembly.turned(top, 90)), 2),
            "pilot_clearance_mm": round((D["carbon_id"] - p.value("pilot_d")) / 2, 2),
            "lift_clearance_mm": 22 - p.value("pilot_h"),
            "solid_aluminium_g": {n: round(part.volume() * 0.0027, 1)
                                  for n, part in (("base", bottom), ("grip", top), ("keeper", keeper),
                                                  ("pilot", pilot))}}


def report():
    line = Payout()
    mid = mass_case()
    return {"version": VERSION, "joint": joint(), "coupling": coupling(), "nominal": mid,
            "low": mass_case(0.100, 0.200, 0.080, 0.25), "high": mass_case(0.300, 0.450, 0.160, 0.75),
            "payout": {"one_loop_mm": round(line.loop * 1000),
                       "stowed_margin_mm": round(line.stowed_margin() * 1000),
                       "reach_m": {str(h): round(line.reach(h), 2) for h in (1.2, 1.5, 1.8)}},
            "tip_N": {str(z): {str(a): pull(mid, z, a) for a in (0, 45, 90)} for z in (EXIT, SPLIT)},
            "upper_g": {k: round(m*1000, 2) for k, (m, z) in upper_parts().items()}}


if __name__ == "__main__":
    print(json.dumps(report(), indent=2))
