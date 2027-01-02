"""Legs that a foot pushes out, so the staff stands anywhere (#92).

Two questions. How far out do the feet have to be, and how many, for the staff to stand as steadily as asked? And can
a foot open them: how far does something have to be pushed, from what height, and what does that cost in forces?

The staff is the one of ``sim/balance.py``, without its dock. The legs hinge low on the tube, fold upward along it
when walking, and open like an umbrella turned over when a sleeve above them is pushed down. Everything is arithmetic
about rigid parts on a hard floor; how real floors, rubber feet and hands behave is for a model and the bench.
"""

from __future__ import annotations

import math
from dataclasses import dataclass

from .balance import DOCK, DOCK_FLOOR, DOCK_RIM, PUSH_AT, Body, G, docked

SLOPE = 3.0  # degrees: an uneven floor, or one that slopes, is allowed to take this much of the margin
STEADY_N = 5.0  # a steady push at shoulder height that must not tip it: leaning on it by accident, a dog's shoulder
BUMP_NS = 1.0  # N s at shoulder height: 10 N for a tenth of a second, as in sim/balance.py
LEAN_CUT = 12.0  # degrees: the interlock cuts the light at this lean, so standing must allow it and more
SOCKET = 0.120  # m above the staff's tip that must stay bare: the dock takes 110 mm of the tube, and 10 spare
HINGE_R = 0.034  # m from the axis: the hinges sit in a sleeve round the 2 in tube
LEG = (0.012, 0.001)  # m: each leg an aluminium tube, across and wall
E_AL, YIELD_AL, RHO_AL = 69e9, 276e6, 2700.0  # 6061-T6
STRUT_D = 0.004  # m: steel rod, one to each leg
E_STEEL = 200e9
FOOT_MU = 0.5  # rubber on waxed wood or tile, the lower end


@dataclass(frozen=True)
class Stance:
    feet: int
    reach: float  # m from the axis to each foot

    @property
    def edge(self) -> float:
        """From the axis to the line between two feet: the weakest way to tip."""
        return self.reach * math.cos(math.pi / self.feet)


def with_legs(stance: Stance, legs: Umbrella | None = None) -> Body:
    """The staff with its legs, as a rod on the floor."""
    legs = legs or Umbrella.for_reach(stance.reach)
    return Body().plus(legs.mass_kg(stance.feet), legs.centre)


def steadiness(stance: Stance, body: Body | None = None, slope: float = 0.0) -> dict[str, float]:
    """Tip angle, the steady push at shoulder height that tips it, and the shortest knock there that does."""
    body = body or with_legs(stance)
    m, cg = body.mass, body.cg
    tilt = math.radians(slope)
    edge = stance.edge * math.cos(tilt) - cg * math.sin(tilt)  # downhill, the edge comes nearer to under the weight
    rise = math.hypot(cg, edge) - cg if edge > 0 else 0.0
    about_edge = body.inertia_cg + m * (cg * cg + edge * edge)
    return {"tip_deg": math.degrees(math.atan2(edge, cg)) - 0.0, "push_N": m * G * edge / PUSH_AT,
            "knock_Ns": math.sqrt(2.0 * about_edge * m * G * rise) / PUSH_AT}


def passes(stance: Stance) -> dict[str, bool]:
    level, tilted = steadiness(stance), steadiness(stance, slope=SLOPE)
    return {"tip": tilted["tip_deg"] >= LEAN_CUT, "push": tilted["push_N"] >= STEADY_N,
            "knock": tilted["knock_Ns"] >= BUMP_NS, "level_push": level["push_N"] >= STEADY_N}


def reach_needed(feet: int, test: str, step: float = 0.005) -> float:
    """The least reach of the feet at which ``test`` passes, on the sloping floor."""
    reach = 0.10
    while not passes(Stance(feet, reach))[test]:
        reach += step
        if reach > 1.5:
            return math.inf
    return reach


# --- the umbrella ------------------------------------------------------------------------------------------------

@dataclass(frozen=True)
class Umbrella:
    """Legs hinged low on the tube, folded upward along it. A sleeve above, joined to each leg by a strut, is pushed
    down to open them. ``angle`` is measured from straight up: 0 folded, past 90 pointing down to the floor."""

    length: float  # m, hinge to foot
    hinge: float = SOCKET + 0.008  # m above the staff's tip, with the staff standing on its feet
    arm: float = 0.10  # m from the hinge to where the strut meets the leg
    strut: float = 0.12  # m
    lift: float = 0.005  # m: the feet hold the tip this far off the floor, so three points always touch

    @staticmethod
    def for_reach(reach: float) -> Umbrella:
        """The legs whose feet land ``reach`` from the axis."""
        low, high = 0.15, 1.2
        for _ in range(60):
            mid = 0.5 * (low + high)
            low, high = (mid, high) if Umbrella(mid).reach < reach else (low, mid)
        return Umbrella(high)

    @property
    def open_angle(self) -> float:
        """Degrees from straight up, with the foot on the floor."""
        return math.degrees(math.pi - math.acos((self.hinge + self.lift) / self.length))

    @property
    def reach(self) -> float:
        return HINGE_R + self.length * math.sin(math.radians(self.open_angle))

    def sleeve_at(self, angle: float) -> float:
        """Height of the sleeve above the staff's tip, with the legs at ``angle``."""
        a = math.radians(angle)
        out, up = self.arm * math.sin(a), self.hinge + self.arm * math.cos(a)
        if out > self.strut:
            raise ValueError("the strut is too short for this angle")
        return up + math.sqrt(self.strut**2 - out**2)

    @property
    def travel(self) -> tuple[float, float]:
        """The sleeve's height folded, and open."""
        return self.sleeve_at(0.0), self.sleeve_at(self.open_angle)

    @property
    def folded_top(self) -> float:
        """How high the folded legs reach, above the staff's tip."""
        return self.hinge + self.length

    def strut_force(self, foot_N: float) -> float:
        """Compression in one strut when its foot carries ``foot_N`` straight up."""
        a = math.radians(self.open_angle)
        moment = foot_N * self.length * math.sin(a)  # about the hinge
        at = (self.arm * math.sin(a), self.hinge + self.arm * math.cos(a))
        sleeve = (0.0, self.sleeve_at(self.open_angle))
        d = (sleeve[0] - at[0], sleeve[1] - at[1])
        n = math.hypot(*d)
        # lever of the strut's line about the hinge, in the leg's own plane
        lever = abs(at[0] * d[1] - (at[1] - self.hinge) * d[0]) / n
        return moment / lever

    def leg_stress(self, foot_N: float) -> float:
        """Bending stress in the leg at the strut, Pa."""
        a = math.radians(self.open_angle)
        moment = foot_N * (self.length - self.arm) * math.sin(a)
        d, t = LEG
        second = math.pi / 64.0 * (d**4 - (d - 2 * t) ** 4)
        return moment * (d / 2) / second

    def strut_buckles_at(self) -> float:
        """N, pinned at both ends."""
        return math.pi**2 * E_STEEL * math.pi * STRUT_D**4 / 64.0 / self.strut**2

    def mass_kg(self, feet: int) -> float:
        d, t = LEG
        tube = math.pi * (d * d - (d - 2 * t) ** 2) / 4.0 * self.length * RHO_AL
        strut = math.pi * STRUT_D**2 / 4.0 * self.strut * 7850.0
        return feet * (tube + strut + 0.012) + 0.090  # rubber feet and pins; two sleeves and the catch

    @property
    def centre(self) -> float:
        """Height of the legs' weight, open, above the staff's tip."""
        return self.hinge


def dock() -> dict[str, float]:
    """The dock, for comparison: round, so the same every way."""
    d = docked()
    body = Body()
    m = body.mass + DOCK[0]
    cg = d["cg_m"]
    rise = math.hypot(cg, DOCK_RIM) - cg
    about = body.inertia_cg + body.mass * (body.cg + DOCK_FLOOR - cg) ** 2 + m * (cg * cg + DOCK_RIM**2)
    return {"tip_deg": d["tip_angle_deg"], "push_N": d["push_to_tip_N"],
            "knock_Ns": math.sqrt(2.0 * about * m * G * rise) / PUSH_AT}
