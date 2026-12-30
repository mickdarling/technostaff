"""A thermal spine: metal inside a carbon shaft, joined to blades that stand out through slots in it.

Every derived number in docs/THERMAL_SPINE.md is here:

1. blades    what rows of fins shed to still air, checked against ``airflow.c``
2. transport how far a solid bar, heat pipes and pumped water carry heat along the shaft
3. Gen 1     the spine as drawn: 13 to 25 W from the computer, two pipes, two rows of blades
4. Gen 2     195 W in the crown and 160 W in the small PC, and what a shaft can do about them
5. grip      what carbon does and does not keep from a hand
6. strength  slots in the carbon: bending, buckling, twist, stress at the ends, glue
7. corrosion carbon, aluminium and salt water

Lengths are metres, temperatures are kelvin above the room, conductances W/K.
``python3 -m sim spine --tables`` draws the figure and prints the tables.
"""

from __future__ import annotations

import math
from dataclasses import dataclass, replace

from .thermal import (
    AL_K,
    AL_RHO,
    CF_K,
    CF_THROUGH,
    COMPUTE_W,
    GEN2_ENGINES_W,
    GLUE_SHEAR,
    HIGH_COMPUTE_W,
    LIMIT_HELD,
    LIMIT_TEN_SECONDS,
    ROOM,
    STIFF,
    SWELL,
    YIELD,
    Fins,
    air,
    runs,
    smooth,
)
from .trades import LOADS_W, SIGMA_SB, G

PC_W = 160.0  # the small computer that draws Gen 2's parallax scene
PURE_K = 222.0  # W/mK, 1100 aluminium
CARBON_OD, CARBON_BORE = 50.8e-3, 47.625e-3

# --- 1. blades ------------------------------------------------------------------------------------

BLADES = Fins("along", 8, 2.0e-3, CARBON_OD, 76.0e-3, CARBON_BORE, 0.160)  # cad/scad/spine_blade.scad
ROWS = ((0.710, 0.870), (0.940, 1.100))  # m above the floor
WIDE = Fins("along", 16, 2.0e-3, 76.2e-3, 101.6e-3, 69.85e-3, 1.0)  # the same idea on Gen 2's 3 in shaft
WIDE_ROW = 1.0  # m of Gen 2's shaft that can carry blades: 1.3 m less a hand-hold and the base


def share_of_skin(rise: float) -> float:
    """How nearly the carbon between two blades is as warm as the ring behind it."""
    skin = (CARBON_OD - CARBON_BORE) / 2 / CF_THROUGH + 0.15e-3 / 0.3  # wall, then glue with glass beads
    return 1.0 / (1.0 + skin * (smooth(rise, 0.3, CARBON_OD) + 6.0))


def shed(fins: Fins, length: float, rise: float, chimney: float | None = None) -> float:
    """W/K from ``length`` metres of blades. ``chimney`` is the whole height the same air climbs."""
    whole = replace(fins, length=chimney or length)
    by_air, radiated = whole.conductance(rise)
    skin = whole.base_area / whole.area * (1.0 - share_of_skin(rise))
    return (by_air + radiated) * (1.0 - skin) * length / whole.length


def against_airflow() -> dict[str, dict[str, float]]:
    """W/m2K by air from the quick formula and from the solved flow, for rows up to a metre long."""
    out = {}
    for name, r in runs().items():
        if "blades" in name:
            fins = replace(WIDE if name.startswith("wide") else BLADES, length=1e-3 * r["case"]["len"],
                           tip=2e-3 * r["case"]["tip"])
            out[name] = {"formula": fins.convection(r["case"]["rise"]), "airflow": r["h"]}
    return out


# --- 2. transport ---------------------------------------------------------------------------------

@dataclass(frozen=True)
class Bar:
    """Solid metal in the space the battery leaves: a flat-faced segment along the front of the bore."""

    name: str
    k: float
    flat: float = 14.5e-3  # m from the axis to its flat face

    @property
    def area(self) -> float:
        r = CARBON_BORE / 2
        return r * r * math.acos(self.flat / r) - self.flat * math.sqrt(r * r - self.flat**2)

    @property
    def grams_per_m(self) -> float:
        return 1e3 * AL_RHO * self.area


BARS = (Bar("6061 bar", AL_K), Bar("1100 bar", PURE_K))


def reach(k: float, area: float, per_metre: float) -> float:
    """Metres over which the rise falls to 37 % along a bar that loses ``per_metre`` W/K."""
    return math.sqrt(k * area / per_metre)


def finned_bar(k: float, area: float, per_metre: float, length: float, sides: int = 2) -> float:
    """W for each kelvin at the source, with ``length`` metres of blades on each side of it."""
    far = reach(k, area, per_metre)
    return sides * math.sqrt(k * area * per_metre) * math.tanh(length / far)


@dataclass(frozen=True)
class Pipe:
    """Copper and water with a sintered wick, described by what its maker measures.

    The wick can pull water up to ``lift`` metres and no further. Below that, the power it
    carries falls in a straight line with height: P = strength (lift + drop) / length.
    ``drop`` is how far the warm end sits below the cold end; negative works against gravity.
    """

    name: str
    od: float
    lift: float  # m of water the wick can hold up
    strength: float  # W: power x working length, for each metre of lift

    def limit(self, height: float, heated: float, cooled: float, length: float | None = None) -> float:
        """W before the wick dries out. ``height`` is positive when the warm end is below."""
        length = length or abs(height)
        working = length - 0.5 * (heated + cooled)
        return max(0.0, self.strength * (self.lift + height) / working)

    def grams(self, length: float) -> float:
        wall, wick = 0.3e-3, 0.7e-3
        shell = math.pi * (self.od - wall) * wall
        porous = math.pi * (self.od - 2 * wall - wick) * wick * 0.5
        return 1e3 * length * (8940.0 * (shell + porous) + 1000.0 * porous)


# Celsia's 8 mm pipe: 200 mm long, 25 heated, 100 cooled. W with the heat at the bottom, level, and at the top.
CELSIA = {"below": 127.0, "level": 68.0, "above": 8.3}
_LENGTH, _WORKING = 0.200, 0.200 - 0.5 * (0.025 + 0.100)


def fitted(below: float, level: float, above: float, name: str, od: float, share: float = 1.0) -> Pipe:
    """A straight line through three measurements gives the wick's lift and strength."""
    lift = _LENGTH * (below + above) / (below - above)
    return Pipe(name, od, lift, share * level * _WORKING / lift)


ORDINARY = fitted(**CELSIA, name="Ordinary 8 mm pipe", od=8e-3)
# The same maker's 6 mm pipe carries 38 W where the 8 mm one carries 63.
SMALL = replace(ORDINARY, name="Ordinary 6 mm pipe", od=6e-3, strength=ORDINARY.strength * 38 / 63)
# Read off the maker's chart: thicker, finer wick made for lifting. Its length is taken as 200 mm too.
LIFTING = fitted(54.0, 39.5, 25.0, "8 mm pipe made for lifting", 8e-3)
# Drop between the ends of a 6 mm pipe at 25 W, from the maker's measured conductivity: about 4 K.
PIPE_K_PER_W = _WORKING / (28700.0 * math.pi / 4 * 6e-3**2)


@dataclass(frozen=True)
class Pump:
    name: str
    head: float  # m of water, against a closed outlet
    flow: float  # m3/s, against nothing
    watts: float
    grams: float

    def gives(self, flow: float) -> float:
        """Pa at ``flow``; a small centrifugal pump's curve is close to a parabola."""
        return 1000.0 * G * self.head * max(0.0, 1.0 - (flow / self.flow) ** 2)


SMALL_PUMP = Pump("Alphacool DC-LT 2600", 0.6, 72e-3 / 3600, 3.2, 48.0)
WATER = {"cp": 4180.0, "k": 0.63, "nu": 0.66e-6, "pr": 4.3, "rho": 992.0}  # at 40 C


@dataclass(frozen=True)
class Loop:
    """Water down one bore and up another, in a closed ring. Height costs nothing: the columns balance."""

    pump: Pump = SMALL_PUMP
    bore: float = 6.0e-3
    length: float = 3.2  # m of bore, there and back between the crown and the lowest blade
    fittings: float = 30.0  # bends, cold plates and hose ends, in velocity heads

    def loss(self, flow: float) -> float:
        speed = flow / (math.pi / 4 * self.bore**2)
        re = speed * self.bore / WATER["nu"]
        friction = 64 / re if re < 2300 else 0.316 * re**-0.25
        return (friction * self.length / self.bore + self.fittings) * 0.5 * WATER["rho"] * speed**2

    @property
    def flow(self) -> float:
        low, high = 1e-9, self.pump.flow
        for _ in range(60):
            mid = 0.5 * (low + high)
            low, high = (mid, high) if self.pump.gives(mid) > self.loss(mid) else (low, mid)
        return low

    @property
    def film(self) -> float:
        """W/K from the water to one metre of the two bores."""
        re = self.flow / (math.pi / 4 * self.bore**2) * self.bore / WATER["nu"]
        nusselt = 4.36 if re < 2300 else 0.023 * re**0.8 * WATER["pr"] ** 0.4
        return 2 * math.pi * WATER["k"] * nusselt

    def warms(self, watts: float) -> float:
        """K the water gains on its way through the source."""
        return watts / (WATER["rho"] * self.flow * WATER["cp"])


# --- 3. Gen 1 as drawn ------------------------------------------------------------------------------

SHOE = (0.495, 0.555)  # the heat shoe above the floor
PIPE = (0.496, 1.096)  # the two pipes: 600 mm is the longest a maker lists
RING_WALL, RING_LENGTH = 1.8e-3, 0.200
PIPES = 2


def round_the_ring(rise: float) -> dict[str, float]:
    """One collar at 1 W. The pipes sit 22.5 degrees either side of the front blade; the back blade is far.

    Half the ring, as a ladder: blades at 0, 45, 90, 135 and 180 degrees joined by the ring's wall.
    """
    each = shed(BLADES, BLADES.length, rise, ROWS[1][1] - ROWS[0][0]) / BLADES.count
    foot = 0.1e-3 / 1.0 / (2 * 2.0e-3 * BLADES.length)  # K/W, glue on both sides of one foot
    joined = 1.0 / (1.0 / each + foot)
    step = AL_K * RING_WALL * RING_LENGTH / (math.pi / 4 * 0.5 * (CARBON_BORE - RING_WALL))  # W/K for 45 degrees
    # From the back towards the pipe: what each rung and everything behind it takes, for the pipe at 1 K.
    behind = 0.5 * joined  # the back blade is shared with the other half
    behind = joined + 1.0 / (1.0 / step + 1.0 / behind)
    behind = joined + 1.0 / (1.0 / step + 1.0 / behind)
    behind = joined + 1.0 / (1.0 / step + 1.0 / behind)
    side = 1.0 / (0.5 / step + 1.0 / behind)
    front = 1.0 / (0.5 / step + 1.0 / (0.5 * joined))
    whole = 2.0 * (side + front)  # W/K, pipe walls to room
    return {"W_per_K": whole, "even_W_per_K": BLADES.count * each, "spread": whole / (BLADES.count * each)}


def gen1(watts: float, pipes: int = PIPES) -> dict[str, float]:
    """The spine as drawn. The hottest metal in reach is the ring's front, taken as warm as the pipes."""
    rise = 15.0
    for _ in range(40):
        rise = 0.5 * (rise + watts / (len(ROWS) * round_the_ring(max(rise, 0.5))["W_per_K"]))
    shoe = 8e-3 / (AL_K * 0.060 * 0.030) + PIPE_K_PER_W / pipes + 1e-3 / 50.0 / (pipes * math.pi * 6e-3 * 0.060)
    return {"touch_K": rise, "shoe_K": rise + watts * shoe, "watts": watts,
            "limit_W": pipes * pipe_limit(1.0), "level_W": pipes * pipe_limit(0.0),
            "upside_down_W": pipes * pipe_limit(-1.0)}


def pipe_limit(upright: float) -> float:
    """W for one of the drawn pipes; ``upright`` is the sine of the shaft's angle, -1 to 1."""
    length = PIPE[1] - PIPE[0]
    return SMALL.limit(upright * length, SHOE[1] - SHOE[0], len(ROWS) * RING_LENGTH, length)


def gen1_watts(touch: float) -> float:
    """W with the hottest blade at ``touch`` degrees C."""
    low, high = 1.0, 200.0
    for _ in range(40):
        mid = 0.5 * (low + high)
        low, high = (mid, high) if gen1(mid)["touch_K"] < touch - ROOM else (low, mid)
    return low


def gen1_bars() -> dict[str, dict[str, float]]:
    """The same blades on a solid bar: with the computer below them as drawn, and in their best place."""
    out = {}
    per_metre = shed(BLADES, 1.0, 20.0, 0.4)
    for bar in BARS:
        gap = ROWS[0][0] - 0.5 * (SHOE[0] + SHOE[1])
        climb = gap / (bar.k * bar.area)  # K/W before the first blade
        one_way = finned_bar(bar.k, bar.area, per_metre, 0.32, sides=1)
        best = finned_bar(bar.k, bar.area, per_metre, 0.16)
        out[bar.name] = {
            "area_mm2": 1e6 * bar.area, "g_per_m": bar.grams_per_m, "reach_m": reach(bar.k, bar.area, per_metre),
            "as_drawn_K": COMPUTE_W * (climb + 1.0 / one_way), "in_the_middle_K": COMPUTE_W / best,
            "same_blades_even_K": COMPUTE_W / (0.32 * per_metre)}
    return out


def gen1_loop(watts: float = COMPUTE_W) -> dict[str, float]:
    """Pumped water instead of the two pipes, on the same blades: what it adds, and what it costs."""
    loop = Loop(length=1.4)
    return {"over_the_blades_K": watts / (loop.film * len(ROWS) * RING_LENGTH) + loop.warms(watts),
            "pump_W": loop.pump.watts, "runtime_lost": loop.pump.watts / (sum(LOADS_W.values()) + loop.pump.watts)}


# --- 4. Gen 2 -----------------------------------------------------------------------------------------

CROWN, FIRST_BLADE = 1.60, 1.30  # m: the projectors' middle; the top of the shaft that can carry blades
SPEEDS = (1.0, 2.0, 3.0)
DROPS = (0.15, 0.20, 0.25, 0.30, 0.40, 0.50)


def climb_down(pipe: Pipe, drop: float) -> float:
    """W for one upright pipe ``drop`` metres long with the heat at its top."""
    return pipe.limit(-drop, 0.06, 0.10)


def blown(fins: Fins, length: float, rise: float, speed: float) -> float:
    """W/K of blades with a fan sending air up the slots, less what the warming air costs."""
    a = air(rise)
    h = 0.664 * math.sqrt(speed * length / a.nu) * a.prandtl ** (1 / 3) * a.k / length
    whole = replace(fins, length=length)
    room_for_air = math.pi / 4 * (fins.tip**2 - fins.root**2) - fins.count * fins.tall * fins.thick
    carried = 1.16 * 1007.0 * speed * room_for_air
    return carried * (1.0 - math.exp(-h * whole.area / carried)) + whole.radiation(rise) * whole.envelope


def gen2() -> dict:
    """The whole shaft against both of Gen 2's heat sources."""
    marks = {"held": LIMIT_HELD, "brushed": LIMIT_TEN_SECONDS}
    even = {k: (t - ROOM) * shed(WIDE, WIDE_ROW, t - ROOM) for k, t in marks.items()}
    fan = {f"{v:g}": {k: (t - ROOM) * blown(WIDE, WIDE_ROW, t - ROOM, v) for k, t in marks.items()}
           for v in SPEEDS}
    rise = LIMIT_HELD - ROOM
    per_metre = shed(WIDE, WIDE_ROW, rise)
    bars = {f"{cm2:g}": {"watts": rise * finned_bar(AL_K, 1e-4 * cm2, per_metre, WIDE_ROW, sides=1),
                         "kg": AL_RHO * 1e-4 * cm2 * WIDE_ROW} for cm2 in (3, 10, 20)}
    loop = Loop()
    need = GEN2_ENGINES_W + PC_W
    return {
        "even_W": even, "fan_W": fan, "bars": bars, "need_W": need,
        "metres_needed": {k: need / w for k, w in even.items()},
        "pipes_W": {p.name: {f"{d:g}": climb_down(p, d) for d in DROPS} for p in (ORDINARY, LIFTING)},
        "pc_pipe_W": ORDINARY.limit(0.9, 0.10, 0.60, 0.9),
        "loop": {"flow_L_min": 6e4 * loop.flow, "speed": loop.flow / (math.pi / 4 * loop.bore**2),
                 "loss_kPa": 1e-3 * loop.loss(loop.flow), "head_warms_K": loop.warms(GEN2_ENGINES_W),
                 "all_warms_K": loop.warms(need), "film_K": even["held"] / WIDE_ROW / loop.film,
                 "pump_W": loop.pump.watts,
                 "water_g": 1e3 * WATER["rho"] * loop.length * math.pi / 4 * loop.bore**2},
        "slot_air_L_s": {f"{v:g}": 1e3 * v * (math.pi / 4 * (WIDE.tip**2 - WIDE.root**2)
                                             - WIDE.count * WIDE.tall * WIDE.thick) for v in SPEEDS},
        "duct": duct(GEN2_ENGINES_W),
        "head_air_left": 1.0 - even["held"] / GEN2_ENGINES_W,
    }


def duct(watts: float, warmer: float = 10.0, bore: float = 69.85e-3, filled: float = 0.25,
         length: float = 1.3) -> dict[str, float]:
    """The shaft as an air pipe: the crown's warm air drawn down it to a slow fan in the dock."""
    flow = watts / (1.16 * 1007.0 * warmer)
    area = (1.0 - filled) * math.pi / 4 * bore**2  # cables and a plug take some of it
    speed = flow / area
    across = math.sqrt(4 * area / math.pi)
    friction = 0.316 * (speed * across / 1.6e-5) ** -0.25
    return {"L_s": 1e3 * flow, "speed": speed,
            "loss_Pa": (friction * length / across + 3.0) * 0.5 * 1.16 * speed**2}


# --- 5. grip --------------------------------------------------------------------------------------------

HAND = 34.0  # C, a palm


def under_a_hand(behind: float, gap: float) -> dict[str, float]:
    """Carbon over warm metal at ``behind`` K above the room: bonded, or with ``gap`` metres of air between.

    ``palm_W_m2`` is the heat that flows into a palm; bare skin gives up or takes about 100 without comment.
    """
    wall = (CARBON_OD - CARBON_BORE) / 2 / CF_THROUGH
    still = 0.0265 / gap + 0.1 * 4 * SIGMA_SB * 310.0**3 if gap else 1.0 / (0.15e-3 / 0.3)
    inner = wall + 1.0 / still
    outer = 1.0 / (smooth(max(1.0, 0.6 * behind), 0.25, CARBON_OD) + 5.4)
    return {"surface_C": ROOM + behind * outer / (outer + inner),
            "palm_W_m2": (ROOM + behind - HAND) / (inner + 0.004)}


def fades_along(distance: float) -> float:
    """Share of the rise that is left ``distance`` metres up bare carbon, past the last collar."""
    wall = (CARBON_OD - CARBON_BORE) / 2
    return math.exp(-distance / math.sqrt(CF_K * wall / (smooth(10.0, 0.25, CARBON_OD) + 5.4)))


# --- 6. strength ----------------------------------------------------------------------------------------

@dataclass(frozen=True)
class Slotted:
    """A carbon tube with slots along it. Stiffness along, round and in shear are typical of roll-wrapped twill."""

    od: float = CARBON_OD
    bore: float = CARBON_BORE
    count: int = 8
    width: float = 2.4e-3
    length: float = 0.1604
    along: float = 70e9
    round: float = 25e9
    shear: float = 5e9

    @property
    def wall(self) -> float:
        return 0.5 * (self.od - self.bore)

    @property
    def middle(self) -> float:
        return 0.25 * (self.od + self.bore)

    @property
    def lost(self) -> float:
        """Share of the wall, and of the bending stiffness, that the slots take."""
        return self.count * self.width / (2 * math.pi * self.middle)

    @property
    def second_moment(self) -> float:
        return math.pi / 64 * (self.od**4 - self.bore**4)

    @property
    def strip(self) -> float:
        """Width of the carbon left between two slots."""
        return 2 * math.pi * self.middle / self.count - self.width

    def stress(self, moment: float) -> float:
        """Pa at the outside, with the slots taking no load."""
        return moment * 0.5 * self.od / (self.second_moment * (1.0 - self.lost))

    def buckles(self, length: float | None = None, backing: float = 0.0) -> float:
        """Pa at which one strip between two slots bows out, held at both ends.

        ``backing`` metres of aluminium glued behind it bend with it.
        """
        length = length or self.length
        b, t = self.strip, self.wall
        curve = b**4 / (720.0 * self.middle**2)  # m2: the strip is part of a circle, which stiffens it
        layers = ((self.along, t, 0.5 * t), (STIFF, backing, t + 0.5 * backing))
        pull = sum(e * h for e, h, _ in layers)
        axis = sum(e * h * y for e, h, y in layers) / pull
        bend = sum(e * h * (h**2 / 12 + (y - axis) ** 2 + curve) for e, h, y in layers)
        return self.along * 4 * math.pi**2 * bend / (pull * length**2)

    def longest_unbacked(self, stress: float) -> float:
        """Metres of slot that would hold ``stress`` with nothing behind the strips."""
        return self.length * math.sqrt(self.buckles() / stress)

    def twist(self) -> dict[str, float]:
        """N m per radian over one row of slots: whole tube, slotted tube alone, and the collar behind it."""
        whole = self.shear * 2 * math.pi * self.middle**3 * self.wall / self.length
        strips = 12 * self.count * self.along * self.wall * self.strip**3 / 12 * self.middle**2 / self.length**3
        ring = 26e9 * 2 * math.pi * (0.5 * (self.bore - RING_WALL)) ** 3 * RING_WALL / self.length
        return {"whole": whole, "slotted": 1.0 / (1.0 / strips + 1.0 / whole), "collar": ring}

    def round_hole(self) -> float:
        """Peak stress beside a small round hole, over the stress far away (Lekhnitskii)."""
        return 1.0 + math.sqrt(2 * (math.sqrt(self.along / self.round) - 0.1) + self.along / self.shear)

    def beside_slot(self) -> float:
        """The same beside a slot that lies along the load: thin and harmless."""
        return 1.0 + self.width / self.length * (self.round_hole() - 1.0)

    def splits(self) -> float:
        """Stress across the fibres at a slot's end, as a share of the stress along them."""
        return math.sqrt(self.round / self.along)


PUSH, PUSH_AT = 200.0, 1.5  # someone leans on the crown while the dock holds the foot
DOCK_MOUTH, KEY = 0.110, 0.905
COLD = ROOM + 10.0  # K below the temperature at which the glue set: a car at -10 C


def lag(width: float, glue: float, first: float, second: float, length: float, shear: float = GLUE_SHEAR) -> float:
    """Pa for each kelvin, at the end of a glued joint between aluminium and carbon.

    ``width`` is the glued width, ``first`` and ``second`` the two members' stiffness x section in N.
    """
    spring = shear / glue * width
    decay = math.sqrt(spring * (1.0 / first + 1.0 / second))
    return SWELL * spring / decay * math.tanh(0.5 * decay * length) / width


def strength() -> dict:
    tube = Slotted()
    row = tube.stress(PUSH * (PUSH_AT - ROWS[0][0]))
    mouth = PUSH * (PUSH_AT - DOCK_MOUTH) * 0.5 * tube.od / tube.second_moment
    key = PUSH * (PUSH_AT - KEY) * 0.5 * tube.od / tube.second_moment
    around = 2 * math.pi * tube.middle
    ring = STIFF * around * RING_WALL
    skin = tube.along * around * tube.wall * (1.0 - tube.lost)
    blade, strip = STIFF * 2e-3 * 14.3e-3, tube.along * tube.strip * tube.wall
    collar = lag(around, 0.15e-3, ring, skin, RING_LENGTH)
    filled = lag(2 * tube.wall, 0.2e-3, blade, strip, tube.length)
    soft = lag(2 * tube.wall, 0.2e-3, blade, strip, tube.length, shear=0.5e6)
    warm = gen1(COMPUTE_W)["touch_K"]
    metal = STIFF * math.pi * (0.5 * (CARBON_BORE - RING_WALL)) ** 3 * RING_WALL
    stiffer = 1 - tube.lost + metal / (tube.along * tube.second_moment)
    return {
        "lost": tube.lost, "strip_mm": 1e3 * tube.strip, "with_collar": stiffer,
        "at_row_MPa": 1e-6 * row, "at_dock_MPa": 1e-6 * mouth,
        "buckles_MPa": 1e-6 * tube.buckles(), "buckles_backed_MPa": 1e-6 * tube.buckles(backing=RING_WALL),
        "longest_unbacked_mm": 1e3 * tube.longest_unbacked(2.0 * row),
        "twist": tube.twist(), "beside_slot": tube.beside_slot(), "round_hole": tube.round_hole(),
        "key_peak_MPa": 1e-6 * key * tube.round_hole(), "slot_peak_MPa": 1e-6 * row * tube.beside_slot(),
        "splitting_MPa": 1e-6 * row * tube.splits(),
        "glue_MPa": {name: {"warm": 1e-6 * per * warm, "cold": 1e-6 * per * COLD}
                     for name, per in (("collar", collar), ("slot, epoxy", filled), ("slot, silicone", soft))},
        "glue_holds_MPa": 1e-6 * YIELD["glue"],
        # A knock of 200 N sideways on a blade's tip, spread over twice its height.
        "knock_blade_MPa": 1e-6 * 200.0 * BLADES.tall / (2 * BLADES.tall * BLADES.thick**2 / 6),
    }


# --- 7. corrosion ---------------------------------------------------------------------------------------

# Liu et al. 2022: 58.2 uA for each cm2 of 7075, against 0.8 cm2 of carbon laminate, in 3.5 % salt water.
CURRENT = 58.2 / 0.8  # uA for each cm2 of bare carbon
ANODISED = {"none": 1.0, "thin sulphuric anodise": 51.5 / 58.2, "plasma oxide": 6.2 / 58.2}
EATS = 10.9  # um of aluminium a year for each uA/cm2


def eaten(carbon_cm2: float, metal_cm2: float, wet: float = 1.0, touching: bool = True) -> float:
    """Millimetres of aluminium a year. The bare carbon sets the current; the bare metal shares it out.

    It needs both a wet bridge and a metal path between the two. Cut either and it stops.
    """
    return 1e-3 * EATS * CURRENT * carbon_cm2 / metal_cm2 * wet if touching else 0.0


def corrosion() -> dict:
    tube = Slotted()
    edges = 1e4 * len(ROWS) * tube.count * 2 * (tube.length + tube.width) * tube.wall
    blades = 1e4 * len(ROWS) * BLADES.count * 2 * BLADES.length * BLADES.tall
    missed = 0.02 * edges
    return {
        "slot_edges_cm2": edges, "blades_cm2": blades, "current_mA": 1e-3 * CURRENT * edges,
        "bare_mm_a_year": eaten(edges, blades),
        "scratch_mm_a_year": eaten(edges, 1.0),
        "scratch_days_through": 365.0 * 2.0 / eaten(edges, 1.0),
        "sealed_scratch_mm_a_year": eaten(missed, 1.0),
        "sealed_scratch_indoors_mm_a_year": eaten(missed, 1.0, wet=0.01),
        "isolated_mm_a_year": eaten(edges, 1.0, touching=False),
        "left_by_finish": ANODISED,
    }


# --- report ---------------------------------------------------------------------------------------------

def report() -> dict:
    """Every number docs/THERMAL_SPINE.md quotes."""
    loads = (COMPUTE_W, HIGH_COMPUTE_W, 25.0)
    warm = gen1(COMPUTE_W)["touch_K"]
    angles = (90, 45, 10, 0, -10, -30, -45, -90)
    return {
        "airflow": against_airflow(),
        "gen1": {f"{w:g}": gen1(w) for w in loads} | {
            "watts_at": {f"{t:g}": gen1_watts(t) for t in (45.0, 48.0)},
            "one_pipe": gen1(COMPUTE_W, pipes=1), "ring": round_the_ring(warm),
            "per_metre": {f"{m:g}": shed(BLADES, 1.0, 20.0, m) for m in (0.16, 0.39, 1.0)}},
        "bars": gen1_bars(), "gen1_loop": gen1_loop(),
        "pipes": {p.name: {"lift_mm": 1e3 * p.lift, "strength": p.strength,
                           "by_angle": {f"{a}": p.limit(_LENGTH * math.sin(math.radians(a)), 0.025, 0.100, _LENGTH)
                                        for a in angles}} for p in (ORDINARY, SMALL, LIFTING)},
        "pipe_K_at_25W": 25.0 * PIPE_K_PER_W,
        "gen2": gen2(),
        "grip": {"bonded": under_a_hand(warm, 0.0), "gap": under_a_hand(warm, 3e-3),
                 "left_after_mm": {f"{mm}": fades_along(1e-3 * mm) for mm in (30, 60, 90)}},
        "strength": strength(), "corrosion": corrosion(),
    }
