"""Heat of the whole staff with the open crown: who makes it, where it leaves, and what ribs round the neck do for it.

    python3 -m sim crownheat --tables

``thermal`` cools the computer with fins on the shaft. In the open crown the projector stands in a neck that is closed
all round, because nothing but filtered light may get out. This module follows its heat from the projector through the
cradle, the ledge and the wall to the room, for a neck of plastic or of metal, with and without ribs, with a small fan
that sends room air through it, and with the computer's heat piped up to it. ``neck_air`` says how much air that is. The
air outside is the model that ``thermal`` checks against solved airflow.

Lengths are metres, temperatures kelvin above the room unless a name ends in ``_C``, conductances W/K.
"""

from __future__ import annotations

import math
from collections.abc import Sequence
from dataclasses import dataclass, replace
from functools import lru_cache

from . import neck_air, spine
from .thermal import (
    AL_K,
    AL_RHO,
    COLLAR,
    COMPUTE_W,
    EMISSIVITY,
    KELVIN,
    LIMIT_TEN_SECONDS,
    PROJECTOR_LIMIT,
    ROOM,
    Fins,
    carbon,
    crown,
    radiator,
    runs,
    smooth,
    temperatures,
)
from .trades import LOADS_W, SIGMA_SB

ROOMS = (22.0, 25.0, 28.0)  # C: as in the other studies, a warm evening, a hot one
GRIP = 43.0  # C: what metal that is held may reach, from issue #81. Two kelvin stricter than the radiator's goal
LOST = 0.10  # of what a supply passes on turns into heat where the supply is
DIMS, STOPS = (33.0, 36.0), 40.0  # C round the projector: the staff dims its picture, and puts it out
LEAST_LIGHT = 0.4  # share of the light that is left at the end of that range. All four as in runtime/thermal_power.py

# --- who makes the heat ----------------------------------------------------------------------------------------

PROJECTOR, RANGE = LOADS_W["projector (HD309 + HDMI board)"], LOADS_W["time-of-flight ring (8, continuous)"]
AT_ITS_PEAK = 6.5  # W: the projector with a white picture, as in hardware/electrical/power.py
LOWER_W = RANGE + LOST * PROJECTOR  # below the ledge: the distance sensors, and the supply that feeds the projector
PLACES = {  # where each load stands in the staff with the open crown
    "shaft": ("compute module (CM5)", "neural accelerator (Hailo-8)"),
    "collar": ("camera ring (4x OV9281 + hub)", "850 nm flood ring (pulsed)", "supply of the distance sensors"),
    "neck": ("projector (HD309 + HDMI board)", "time-of-flight ring (8, continuous)"),
    "hub": ("pan + tilt gimbal drives", "beam-side camera (USB)"),
    "foot": ("safety MCU, relay coil, fan",),
}


def ledger() -> dict[str, float]:
    """Watts turned into heat in each part of the staff. All but the projector's supply stand beside the computer."""
    out = {place: sum(LOADS_W[k] for k in names) for place, names in PLACES.items()}
    out["neck"] += LOST * PROJECTOR
    out["shaft"] += LOST * (sum(LOADS_W.values()) - PROJECTOR)
    return out


# --- the neck ------------------------------------------------------------------------------------------------------

NYLON_K = 0.3  # W/mK, sintered or printed PA12, as in cad/weights.py
HIGH, LEDGE, WIDE, BORE = 0.158, 0.101, 0.084, 0.076  # the neck: height, height of the ledge, outside, inside
LEDGE_IN, LEDGE_THICK, FLANGE_THICK = 0.031, 0.003, 0.005  # the cradle's flange lies on a shelf from here to the wall
LID = 0.0055  # m2 of lid over it
# m2 of projector and cradle: in the air, seen by the wall, and below the ledge.
PARTS_UP, PARTS_SEEN, PARTS_DOWN = 0.0170, 0.0108, 0.0026
BOARDS = 0.10  # W/K from the distance sensors and the head board to the lower wall. By estimate
INSIDE_AIR, STIRRED_AIR = 3.0, 12.0  # W/m2K in a closed space this small: still, and with a 30 mm fan
PRESSED = 2500.0  # W/m2K where two anodised faces are screwed together dry
PAD = PRESSED * 0.052 * 0.0384  # W/K from the projector's back into its cradle


@dataclass(frozen=True)
class Ribs:
    """Upright ribs round the neck, in line with the sixteen fins of the collar below. Every fourth is a post of the
    crown, with the same outline."""

    count: int = 16
    thick: float = 1.6e-3  # about the least that the shop prints in aluminium
    reach: float = 0.075  # outer edge, from the axis: flush with the posts
    low: float = 0.032  # lower end, above the bottom of the neck
    swell: float = 1.5  # how late the sweep opens: 1 is a straight line

    @property
    def knee(self) -> float:
        """Height at which they are deepest. From there to the rim they slope at 45 degrees, under the light."""
        return HIGH - (self.reach - 0.5 * WIDE)

    def edge(self, z: float) -> float:
        """Outer edge at a height, from the axis."""
        root = 0.5 * WIDE
        if not self.low < z < HIGH:
            return root
        if z > self.knee:
            return root + HIGH - z
        return root + (self.reach - root) * ((z - self.low) / (self.knee - self.low)) ** self.swell

    @property
    def length(self) -> float:
        return HIGH - self.low

    @property
    def face(self) -> float:
        """m2, one side of one rib."""
        deep = self.reach - 0.5 * WIDE
        return deep * (self.knee - self.low) / (1.0 + self.swell) + 0.5 * deep * deep

    @lru_cache(maxsize=None)
    def face_above(self, z: float, steps: int = 200) -> float:
        """The share of it above a height."""
        h = (HIGH - self.low) / steps
        at = [self.low + (k + 0.5) * h for k in range(steps)]
        return sum(self.edge(x) - 0.5 * WIDE for x in at if x > z) / sum(self.edge(x) - 0.5 * WIDE for x in at)

    @lru_cache(maxsize=None)
    def wrap(self) -> float:
        """m2 of the smooth surface that wraps them."""
        n, out = 120, 0.0
        for k in range(n):
            a, b = (self.low + self.length * (k + i) / n for i in (0, 1))
            out += math.pi * (self.edge(a) + self.edge(b)) * math.hypot(b - a, self.edge(b) - self.edge(a))
        return out

    @property
    def fins(self) -> Fins:
        """The same ribs with one depth all the way up: what the airflow model and its formula know."""
        deep = self.face / self.length
        return Fins("along", self.count, self.thick, WIDE, WIDE + 2.0 * deep, BORE, self.length)

    @property
    def grams(self) -> float:
        """Of the ribs alone. Four of them are posts that stand there anyway."""
        return 1e3 * AL_RHO * (self.count - 4) * self.face * self.thick


@dataclass(frozen=True)
class Neck:
    name: str
    conducts: float  # W/mK, its wall
    wall: float = 4.0e-3
    ribs: Ribs | None = None
    fan: bool = False  # a small one that stirs the air round the projector

    def joint(self) -> float:
        """W/K from the cradle's flange through the ledge into the wall."""
        rest = 0.5 * BORE - 0.3e-3
        contact = PRESSED * math.pi * (rest**2 - LEDGE_IN**2)
        middle = 0.5 * (LEDGE_IN + rest)
        far = 0.5 * (BORE + self.wall)
        spread = math.tau * self.conducts * (LEDGE_THICK + FLANGE_THICK) / math.log(far / middle)
        return 1.0 / (1.0 / contact + 1.0 / spread)

    def outside(self, rise: float, room: float, low: float, high: float) -> tuple[float, float]:
        """(by air, by radiation) from the outer face between two heights, W/K."""
        plain = math.pi * WIDE * (high - low)
        by_air = smooth(max(rise, 0.05), HIGH, WIDE, room)
        by_light = EMISSIVITY * SIGMA_SB * 4.0 * (KELVIN + room + 0.5 * rise) ** 3
        if not self.ribs:
            return by_air * plain, by_light * plain
        r, f = self.ribs, self.ribs.fins
        bare = math.pi * WIDE * max(0.0, min(high, r.low) - low)
        covered = max(0.0, high - max(low, r.low)) / r.length
        faces = r.face_above(low) - r.face_above(high)
        metal = f.fin_area * faces + f.base_area * covered  # m2 in the air between these heights
        good = 1.0 - f.fin_area / f.area * (1.0 - f.efficiency(max(rise, 0.05), room))
        look = 1.0 / (1.0 + r.wrap() / f.area * (1.0 / EMISSIVITY - 1.0)) / EMISSIVITY
        return (by_air * bare + good * f.convection(max(rise, 0.05), room) * metal,
                by_light * bare + good * look * by_light * r.wrap() * faces)


def solve(matrix: list[list[float]], right: list[float]) -> list[float]:
    """Plain elimination. The heat balance of a few bodies never needs its rows swapped."""
    a = [[*row, b] for row, b in zip(matrix, right)]
    n = len(a)
    for i in range(n):
        for k in range(i + 1, n):
            f = a[k][i] / a[i][i]
            a[k] = [x - f * y for x, y in zip(a[k], a[i])]
    out = [0.0] * n
    for i in reversed(range(n)):
        out[i] = (a[i][n] - sum(a[i][k] * out[k] for k in range(i + 1, n))) / a[i][i]
    return out


CRADLE, UPPER, LOWER, BOARD, AIR, BELOW = range(6)
FAN, FAN_W = neck_air.settles(), neck_air.FAN.watts  # m3/s that it sends past the projector, and what it draws
BLOWN_AIR = 8.0  # W/m2K where that stream passes, 0.1 to 0.5 m/s. By estimate, 6 to 12
BOARD_FACES = 0.0070  # m2 of the distance sensors' boards and the head board
WINDOWS = 0.95  # share of the neck's skin that its two windows leave


def settled(neck: Neck, room: float = ROOM, watts: float = PROJECTOR, lower: float = LOWER_W, extra: float = 0.0,
            draught: float | None = None, vent: float = 0.0, blown: float = BLOWN_AIR) -> dict[str, float]:
    """Temperatures when nothing changes any more. Four bodies: cradle, wall above and below the ledge, lower boards.

    ``extra`` watts come up from the computer into the wall. ``draught`` is how much warmer than the room the air is
    that rises past the neck, from the fins on the shaft. ``vent`` is air in m3/s that a fan draws in over the ledge and
    blows out below it. Then the air in both rooms is a body of its own, because it comes from outside and not from the
    wall. It is taken as warm as the draught when it comes in, and as well mixed: both are on the warm side.
    """
    draught = drift() if draught is None else draught
    inside = blown if vent else STIRRED_AIR if neck.fan else INSIDE_AIR
    carried = 1007.0 * 1.19 * vent  # W/K of the stream
    bore_up, bore_low = math.pi * BORE * (HIGH - LEDGE), math.pi * BORE * LEDGE
    joint, along = neck.joint(), neck.conducts * math.pi * 0.5 * (WIDE + BORE) * neck.wall / (0.5 * HIGH)
    bodies = 6 if vent else 4
    temps = [20.0, 10.0, 10.0, 20.0, 10.0, 10.0][:bodies]
    for _ in range(60):
        glow = 0.77 * SIGMA_SB * 4.0 * (KELVIN + room + 0.5 * (temps[CRADLE] + temps[UPPER])) ** 3
        still = 1.0 / (1.0 / (inside * PARTS_UP) + 1.0 / (inside * bore_up))
        gap = glow * PARTS_SEEN + (0.0 if vent else still)
        under = 1.0 / (1.0 / ((INSIDE_AIR + glow) * PARTS_DOWN) + 1.0 / ((INSIDE_AIR + glow) * bore_low))
        over = LID / (1.0 / (INSIDE_AIR + glow) + 0.0035 / 0.17 + 1.0 / (4.5 + 5.0))
        links = [(CRADLE, UPPER, gap + 0.5 * joint), (CRADLE, LOWER, under + 0.5 * joint), (UPPER, LOWER, along),
                 (BOARD, LOWER, BOARDS)]
        heat = [watts, 0.5 * extra, 0.5 * extra, lower, carried * draught, FAN_W][:bodies]
        out = [over, 0.0, 0.0, 0.0, carried, carried][:bodies]
        if vent:
            links += [(CRADLE, AIR, inside * PARTS_UP), (UPPER, AIR, inside * bore_up),
                      (LOWER, BELOW, inside * bore_low), (BOARD, BELOW, inside * BOARD_FACES)]
        shed = []
        for body, (low, high) in ((UPPER, (LEDGE, HIGH)), (LOWER, (0.0, LEDGE))):
            air, light = neck.outside(temps[body] - 0.5 * draught, room, low, high)
            through = neck.conducts / neck.wall * math.pi * WIDE * (high - low)
            skin = through / (through + air + light)  # its outer face against its middle, as a share
            skin *= WINDOWS if vent else 1.0
            out[body] += skin * (air + light)
            heat[body] += skin * air * draught
            shed.append(skin * (air + light))
        matrix = [[0.0] * bodies for _ in range(bodies)]
        for i in range(bodies):
            matrix[i][i] = out[i] + 1e-9
        if vent:
            matrix[BELOW][AIR] -= carried  # the lower room gets its air from the upper one
        for i, j, g in links:
            matrix[i][i] += g
            matrix[j][j] += g
            matrix[i][j] -= g
            matrix[j][i] -= g
        new = solve(matrix, heat)
        done = max(abs(a - b) for a, b in zip(new, temps)) < 1e-5
        temps = [0.5 * (a + b) for a, b in zip(new, temps)]
        if done:
            break
    cradle, upper, low_wall, boards = temps[:4]
    air = temps[AIR] if vent else 0.5 * (cradle + upper)
    return {"projector_K": cradle + watts / PAD, "cradle_K": cradle, "air_K": air, "wall_K": upper,
            "lower_wall_K": low_wall, "boards_K": boards, "sheds_W_per_K": sum(shed), "joint_W_per_K": joint,
            "below_K": temps[BELOW] if vent else 0.5 * (boards + low_wall),
            "air_C": room + air, "projector_C": room + cradle + watts / PAD, "wall_C": room + upper}


@lru_cache(maxsize=None)
def drift() -> float:
    """How much warmer than the room the air is where the collar's own warm air reaches the neck."""
    return crown()["air_at_crown_K"]


RIBS = Ribs()
DRAWN = Neck("Nylon, as first drawn", NYLON_K)
CHOSEN = Neck("Aluminium with 16 ribs", AL_K, 2.2e-3, RIBS)
NECKS = {
    "nylon": DRAWN,
    "nylon_fan": replace(DRAWN, name="Nylon, and a fan inside", fan=True),
    "metal": Neck("Aluminium, smooth", AL_K, 2.2e-3),
    "ribs_8": replace(CHOSEN, name="Aluminium with 8 ribs", ribs=replace(RIBS, count=8)),
    "ribs": CHOSEN,
    "ribs_24": replace(CHOSEN, name="Aluminium with 24 ribs", ribs=replace(RIBS, count=24)),
    "ribs_36": replace(CHOSEN, name="Aluminium with 36 ribs", ribs=replace(RIBS, count=36)),
    "short": replace(CHOSEN, name="16 ribs, half as deep", ribs=replace(RIBS, reach=0.0585)),
}


def hub() -> dict[str, float]:
    """The motors stand in the hub under the deck: a plastic drum with an aluminium lid, 150 mm across."""
    watts = ledger()["hub"]
    lid, rim, floor = math.pi * 0.075**2, math.pi * 0.150 * 0.018, 0.5 * math.pi * 0.075**2
    sheds = 9.5 * lid + (rim + floor) / (1.0 / 9.5 + 3.0e-3 / NYLON_K)
    return {"watts": watts, "deck_K": watts / sheds, "deck_C": ROOM + watts / sheds}


def warmest_room(neck: Neck, limit: float = PROJECTOR_LIMIT, **how) -> float:
    """C: above this the air round the projector passes its limit."""
    low, high = -60.0, limit
    for _ in range(14):
        mid = 0.5 * (low + high)
        low, high = (mid, high) if settled(neck, mid, **how)["air_C"] < limit else (low, mid)
    return low


def allowed(air: float) -> float:
    """Share of the picture's light that the staff's own program allows with ``air`` C round the projector."""
    low, high = DIMS
    return 1.0 - (1.0 - LEAST_LIGHT) * min(1.0, max(0.0, (air - low) / (high - low)))


def lit(neck: Neck, room: float, falls: float, **how) -> float:
    """Share of the light at which picture and heat come to rest. 0: it goes out, cools down, and starts again.

    A darker picture makes less heat, but nobody has measured how much less. ``falls`` is 0 if none, 1 if in proportion.
    """
    def air(share: float) -> float:
        return settled(neck, room, watts=PROJECTOR * (1.0 - falls * (1.0 - share)), **how)["air_C"]

    if air(LEAST_LIGHT) >= STOPS:
        return 0.0
    low, high = LEAST_LIGHT, 1.0
    for _ in range(12):
        mid = 0.5 * (low + high)
        low, high = (mid, high) if allowed(air(mid)) > mid else (low, mid)
    return 0.5 * (low + high)


# --- what the crown's posts could do ---------------------------------------------------------------------------------

def post_takes(conducts: float, thick: float, waist: float = 0.0, deep: float = 0.015, high: float = 0.151,
               slices: int = 200) -> float:
    """W/K that one post carries off when its foot is warm: it sheds heat all the way up, but has to carry it there."""
    h, step = smooth(10.0, high, 0.05) + EMISSIVITY * 5.9, high / slices
    lower_part = 59.0 / 151.0 * high

    def depth(z: float) -> float:
        side = lower_part if z < lower_part else high - lower_part
        return waist + (deep - waist) * ((z - lower_part) / side) ** 2 if waist else deep

    beyond = 0.0  # conductance of everything above
    for k in reversed(range(slices)):
        wide = depth((k + 0.5) * step)
        here = beyond + h * 2.0 * (wide + thick) * step
        beyond = 1.0 / (1.0 / here + step / (conducts * wide * thick))
    return beyond


# --- the computer's heat as well -------------------------------------------------------------------------------

PIPE_LONG = 0.44  # m from the computer's heat shoe to the ledge, past the camera collar
PIPE_K_PER_W = 0.30  # two 6 mm pipes with both their joints. By estimate


def joined(share: float, neck: Neck = CHOSEN, watts: float = COMPUTE_W) -> dict[str, float]:
    """Two heat pipes take a share of the computer's heat up into the neck. Both ends, above the room."""
    up = share * watts
    got = settled(neck, extra=up)
    low = temperatures(radiator(COLLAR, carbon(1.0)), watts - up)["touch_K"] if share < 1.0 else 0.0
    return {"up_W": up, "collar_K": low, "pipe_foot_K": got["wall_K"] + up * PIPE_K_PER_W, "wall_K": got["wall_K"],
            "air_K": got["air_K"], "projector_K": got["projector_K"]}


def levelled(neck: Neck = CHOSEN, watts: float = COMPUTE_W) -> dict[str, float]:
    """The share that the pipes really take: as much as makes the collar as warm as their lower end."""
    low, high = 0.0, 0.99
    for _ in range(14):
        mid = 0.5 * (low + high)
        got = joined(mid, neck, watts)
        low, high = (mid, high) if got["collar_K"] > got["pipe_foot_K"] else (low, mid)
    return joined(0.5 * (low + high), neck, watts) | {"share": 0.5 * (low + high)}


# --- the fins on the shaft --------------------------------------------------------------------------------------------

BUSY_W = 19.0  # W at the computer in its worst minute, every load at its peak: hardware/electrical/power.py


def on_the_shaft() -> dict[str, dict[str, float]]:
    """Hottest metal in C for the finned collar and for the spine's blades, by room and by what the computer does."""
    collar = radiator(COLLAR, carbon(1.0))
    out: dict[str, dict[str, float]] = {"collar": {}, "blades": {}}
    for watts in (COMPUTE_W, BUSY_W):
        rise = {"collar": temperatures(collar, watts)["touch_K"], "blades": spine.gen1(watts)["touch_K"]}
        for room in ROOMS:
            for key, value in rise.items():
                out[key][f"{watts:g} W, {room:g} C"] = room + value
    return out


def longer_fins(goal: float = GRIP, room: float = ROOMS[-1]) -> dict[str, dict[str, float]]:
    """Collars that are longer or deeper, in the hottest room: C at the hottest metal, and grams of fins and root."""
    out = {}
    for name, fins in (("as drawn", COLLAR), ("300 mm long", replace(COLLAR, length=0.300)),
                       ("18 mm tall", replace(COLLAR, tip=COLLAR.root + 0.036)),
                       ("300 mm long, 18 mm tall", replace(COLLAR, length=0.300, tip=COLLAR.root + 0.036))):
        got = room + temperatures(radiator(fins, carbon(1.0)), COMPUTE_W, room)["touch_K"]
        out[name] = {"C": got, "grams": fins.grams, "holds": float(got <= goal)}
    return out


# --- everything ------------------------------------------------------------------------------------------------

def against_airflow() -> dict[str, float]:
    """W/m2K for ribs of one depth, by the formula and by solved airflow."""
    case = runs()["neck ribs"]
    return {"formula": RIBS.fins.convection(case["case"]["rise"]), "airflow": case["h"], "rise": case["case"]["rise"]}


def case() -> dict[str, float]:
    """The ribs as ``airflow.c`` takes them, in mm."""
    f = RIBS.fins
    return {"n": RIBS.count, "t": 1e3 * f.thick, "root": 1e3 * 0.5 * f.root, "tip": round(1e3 * 0.5 * f.tip, 1),
            "len": round(1e3 * f.length), "rise": 10}


def report(rooms: Sequence[float] = ROOMS) -> dict:
    necks, half = {}, LOWER_W - 0.5 * RANGE  # the distance sensors on half the time
    slow, fast = neck_air.spread()
    ways = {"ribs": {}, "rest": {"lower": half}, "both": {"vent": FAN}, "everything": {"lower": half, "vent": FAN},
            "bad": {"vent": slow, "blown": 6.0}}
    fanned = {"ribs_fan": ("16 ribs and the fan", CHOSEN), "nylon_blown": ("Nylon, and the fan", DRAWN),
              "metal_fan": ("Aluminium, smooth, and the fan", NECKS["metal"])}
    blown, white = settled(CHOSEN, vent=FAN), settled(CHOSEN, vent=FAN, watts=AT_ITS_PEAK)
    for key, name, neck, how in (*((k, n.name, n, {}) for k, n in NECKS.items()),
                                 *((k, name, n, {"vent": FAN}) for k, (name, n) in fanned.items())):
        necks[key] = {"name": name, **settled(neck, **how), "warmest_room_C": warmest_room(neck, **how),
                      "full_to_C": warmest_room(neck, DIMS[0], **how),
                      "by_room": {f"{r:g}": settled(neck, r, **how)["air_C"] for r in rooms}}
    steel, aluminium = post_takes(16.0, 2.0e-3, 6.0e-3), post_takes(AL_K, 2.0e-3, 6.0e-3)
    return {
        "ledger": ledger(), "lower_W": LOWER_W, "projector_W": PROJECTOR, "drift_K": drift(),
        "necks": necks, "peak": {k: settled(NECKS[k], watts=AT_ITS_PEAK)["air_C"] for k in ("nylon", "ribs")},
        "peak_room_C": warmest_room(CHOSEN, watts=AT_ITS_PEAK),
        "hub": hub(),
        "fan": {"l_per_s": 1e3 * FAN, "low": 1e3 * slow, "high": 1e3 * fast, "Pa": neck_air.resists(FAN),
                "out_K": blown["below_K"], "white_K": white["air_K"], "white_metal_K": white["projector_K"]},
        "fans": {k: {"name": f.name, "l_per_s": 1e3 * (flow := neck_air.settles(f)), "dBA": f.decibels, "W": f.watts,
                     "air_K": settled(CHOSEN, vent=flow)["air_K"],
                     "full_to_C": warmest_room(CHOSEN, DIMS[0], vent=flow)}
                 for k, f in neck_air.FANS.items()},
        "rest": {"by_room": {f"{r:g}": settled(CHOSEN, r, lower=half)["air_C"] for r in rooms},
                 "warmest_room_C": warmest_room(CHOSEN, lower=half)},
        "both": {"by_room": {f"{r:g}": settled(CHOSEN, r, vent=FAN)["air_C"] for r in rooms},
                 "warmest_room_C": warmest_room(CHOSEN, vent=FAN)},
        "everything": {"by_room": {f"{r:g}": settled(CHOSEN, r, lower=half, vent=FAN)["air_C"] for r in rooms},
                       "warmest_room_C": warmest_room(CHOSEN, lower=half, vent=FAN)},
        "light": {k: {"by_room": {f"{r:g}": [lit(CHOSEN, r, falls, **how) for falls in (0.0, 1.0)] for r in rooms},
                      "full_to_C": warmest_room(CHOSEN, DIMS[0], **how)} for k, how in ways.items()},
        "no_warm_air": settled(CHOSEN, draught=0.0)["air_C"],
        "ribs": {"count": RIBS.count, "thick_mm": 1e3 * RIBS.thick, "deep_mm": 1e3 * (RIBS.reach - 0.5 * WIDE),
                 "slot_mm": 1e3 * RIBS.fins.slot_root, "grams": RIBS.grams, "length_mm": 1e3 * RIBS.length,
                 "area_cm2": 1e4 * RIBS.fins.area, "smooth_cm2": 1e4 * math.pi * WIDE * HIGH,
                 "efficiency": RIBS.fins.efficiency(10.0)},
        "posts": {"steel": 4 * steel, "aluminium": 4 * aluminium,
                  "aluminium_straight": 4 * post_takes(AL_K, 2.0e-3), "ribs": settled(CHOSEN)["sheds_W_per_K"]},
        "joined": {"apart": {"collar_K": temperatures(radiator(COLLAR, carbon(1.0)), COMPUTE_W)["touch_K"],
                             "air_K": settled(CHOSEN)["air_K"]}, "pipes": levelled()},
        "gen2": {f"{w:g}": ROOM + settled(CHOSEN, watts=w, lower=LOWER_W)["wall_K"] for w in (20.0, 50.0)},
        "gen2_most_W": {f"{t:g}": _most(t) for t in (GRIP, LIMIT_TEN_SECONDS)},
        "shaft": on_the_shaft(), "longer": longer_fins(), "airflow": against_airflow(),
    }


def _most(touch: float) -> float:
    """W of projector that the chosen neck sheds with its wall at ``touch`` C."""
    low, high = 0.0, 200.0
    for _ in range(14):
        mid = 0.5 * (low + high)
        low, high = (mid, high) if ROOM + settled(CHOSEN, watts=mid)["wall_K"] < touch else (low, mid)
    return low
