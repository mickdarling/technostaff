"""Legs that a foot pushes out, so the staff stands anywhere (#92).

Three questions. How far out do the feet have to be, and how many, for the staff to stand as steadily as asked? What
do they do on a floor that is not flat, and how much does the staff sway on them? And can a foot open them: how far
does something have to be pushed, from what height, and what does that cost in forces?

The staff is the one to build (``cad.weights.to_build``), without its dock. The legs hinge low on the tube, fold upward
along it when walking, and open like an umbrella turned over when a sleeve above them is pushed down. Everything is
arithmetic about a hard floor; how carpet, rubber feet and hands behave is for a model and the bench.

This compares three, four and five legs, with the simplest umbrella. That one could not be opened: folded, its leg and
its strut lie in one line with the hinge, and a push on the sleeve only presses on it. ``sim/tripod.py`` has the three
legs of G1 v1.3-H as they are drawn, with their pivots apart, their springs and their catch.
"""

from __future__ import annotations

import math
from dataclasses import dataclass

from .balance import DOCK, DOCK_FLOOR, DOCK_RIM, PUSH_AT, Body, G, docked

STAFF = (4.602, 0.9935, 1.343)  # kg, balance point in m above the tip, kg m2 about it: the staff to build
SLOPE = 3.0  # degrees: an uneven floor, or one that slopes, is allowed to take this much of the margin
STEADY_N = 5.0  # a steady push at shoulder height that must not tip it: leaning on it by accident, a dog's shoulder
BUMP_NS = 1.0  # N s at shoulder height: 10 N for a tenth of a second, as in sim/balance.py
LEAN_CUT = 12.0  # degrees it must be able to lean further than it stands. The interlock cuts the light 12 from plumb
SOCKET = 0.120  # m above the staff's tip that must stay bare: the dock takes 110 mm of the tube, and 10 spare
HINGE_R = 0.034  # m from the axis: the hinges sit in a sleeve round the 2 in tube
LEG = (0.015875, 0.001473)  # m: each leg an aluminium tube, 5/8 in across with a wall of 0.058 in
THIN = (0.012, 0.001)  # m: a thinner tube, to show what that costs
LIFT = 0.005  # m: the open legs hold the staff's tip this far off the floor, so it stands on its feet alone
WALL = 3.0  # m from the staff to the wall it lights, to say what a rocking staff does to the picture
RUG = 0.008  # m: one foot on the edge of a rug this thick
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


def staff() -> Body:
    """The staff to build, as two weights that have its weight, its balance point and its inertia."""
    m, cg, inertia = STAFF
    apart = math.sqrt(inertia / m)
    return Body(((m / 2, cg - apart, 0.0), (m / 2, cg + apart, 0.0)))


def with_legs(stance: Stance, legs: Umbrella | None = None) -> Body:
    """The staff with its legs, as a rod on the floor."""
    legs = legs or Umbrella.for_reach(stance.reach)
    return staff().plus(legs.mass_kg(stance.feet), legs.centre)


def tipping(m: float, high: float, edge: float, inertia_cg: float, slope: float) -> dict[str, float]:
    """How much further it can lean before it tips downhill, the steady push at shoulder height that tips it, and the
    weakest knock there that does. ``high`` is the weight's height above the floor, ``edge`` how far it tips from it."""
    tilt = math.radians(slope)
    lever = edge * math.cos(tilt) - high * math.sin(tilt)  # level, from under the weight to the edge downhill
    above = high * math.cos(tilt) + edge * math.sin(tilt)  # the weight above that edge
    rise = math.hypot(high, edge) - above if lever > 0 else 0.0
    about_edge = inertia_cg + m * (high * high + edge * edge)
    return {"tip_deg": math.degrees(math.atan2(lever, above)), "push_N": m * G * lever / PUSH_AT,
            "knock_Ns": math.sqrt(2.0 * about_edge * m * G * rise) / PUSH_AT}


def steadiness(stance: Stance, body: Body | None = None, slope: float = 0.0) -> dict[str, float]:
    """The staff on its legs, pushed the weakest way: straight between two feet."""
    body = body or with_legs(stance)
    return tipping(body.mass, body.cg + LIFT, stance.edge, body.inertia_cg, slope)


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


# --- legs that bend ---------------------------------------------------------------------------------------------

def sway(stance: Stance, legs: Umbrella, body: Body | None = None) -> dict[str, float]:
    """The staff on legs that bend: how often a second it swings, and how far a steady push leans it.

    The feet are free to slide. While they grip, the legs are stiffer than this and it swings faster and less."""
    body = body or with_legs(stance, legs)
    high = body.cg + LIFT
    firm = 0.5 * stance.feet * legs.foot_stiffness * stance.reach**2 - body.mass * G * high  # N m per radian
    if firm <= 0.0:
        return {"Hz": 0.0, "lean_deg": math.inf}
    return {"Hz": math.sqrt(firm / (body.inertia_cg + body.mass * high * high)) / (2.0 * math.pi),
            "lean_deg": math.degrees(STEADY_N * PUSH_AT / firm)}


def uneven(stance: Stance, legs: Umbrella, body: Body | None = None) -> float:
    """How far one foot's spot on the floor may be off the plane of the others before a foot hangs in the air.

    Three feet touch any floor. With more, the legs have to bend for it, and the staff's weight does the bending."""
    if stance.feet <= 3:
        return math.inf
    body = body or with_legs(stance, legs)
    return body.mass * G / (legs.foot_stiffness * (stance.feet - 3))


def rocks(stance: Stance, legs: Umbrella, off: float, body: Body | None = None) -> float:
    """Degrees that a staff on four legs rocks to and fro, for nothing, when one foot's spot is ``off`` too low or high.

    Its weight is over the line through two opposite feet, so nothing holds it on either side. Three feet cannot do
    this. With five the weight is well inside the other four, and only a push makes it rock."""
    if stance.feet != 4:
        return 0.0
    return math.degrees(max(0.0, off - uneven(stance, legs, body)) / stance.reach)


# --- the umbrella ------------------------------------------------------------------------------------------------

def second_moment(tube: tuple[float, float]) -> float:
    """Of a leg's tube, m4."""
    d, t = tube
    return math.pi / 64.0 * (d**4 - (d - 2 * t) ** 4)


@dataclass(frozen=True)
class Umbrella:
    """Legs hinged low on the tube, folded upward along it. A sleeve above, joined to each leg by a strut, is pushed
    down to open them. ``angle`` is measured from straight up: 0 folded, past 90 pointing down to the floor."""

    length: float  # m, hinge to foot
    hinge: float = SOCKET + 0.008  # m above the staff's tip, with the staff standing on its feet
    arm: float = 0.10  # m from the hinge to where the strut meets the leg
    strut: float = 0.12  # m
    lift: float = LIFT
    tube: tuple[float, float] = LEG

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
        return moment * (self.tube[0] / 2) / second_moment(self.tube)

    @property
    def foot_stiffness(self) -> float:
        """N per m, straight up at a foot that is free to slide. The leg is held at the hinge and the strut, and bends
        in between and beyond; strut, pins and sleeves are taken as rigid."""
        beyond = self.length - self.arm
        across = 3.0 * E_AL * second_moment(self.tube) / (beyond**2 * self.length)
        return across / math.sin(math.radians(self.open_angle)) ** 2

    def strut_buckles_at(self) -> float:
        """N, pinned at both ends."""
        return math.pi**2 * E_STEEL * math.pi * STRUT_D**4 / 64.0 / self.strut**2

    def mass_kg(self, feet: int) -> float:
        d, t = self.tube
        tube = math.pi * (d * d - (d - 2 * t) ** 2) / 4.0 * self.length * RHO_AL
        strut = math.pi * STRUT_D**2 / 4.0 * self.strut * 7850.0
        return feet * (tube + strut + 0.012) + 0.090  # rubber feet and pins; two sleeves and the catch

    @property
    def centre(self) -> float:
        """Height of the legs' weight, open, above the staff's tip."""
        return self.hinge


def dock(slope: float = 0.0) -> dict[str, float]:
    """The same staff in its dock, for comparison: round, so the same every way."""
    body = staff()
    plate, low = DOCK
    cg = docked(body)["cg_m"]
    inertia = body.inertia_cg + body.mass * (body.cg + DOCK_FLOOR - cg) ** 2 + plate * (low + DOCK_FLOOR - cg) ** 2
    return tipping(body.mass + plate, cg, DOCK_RIM, inertia, slope)
