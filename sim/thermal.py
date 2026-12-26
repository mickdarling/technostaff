"""Heat from the computer to the room: a finned radiator below the crown, against a bare shaft.

Air rises along the shaft, sheds or gathers heat, and gets no help from a fan. The
quick formulas here give each kind of surface its share of that; the metal then
spreads the heat along and around the shaft from a heat shoe that touches only part
of the bore. Three constants of the vertical-fin formula and two of the ring-fin
formula are fitted to the airflow runs of ``airflow.c`` in this folder.

Lengths are metres, temperatures are kelvin above the room, conductances W/K.
"""

from __future__ import annotations

import json
import math
from dataclasses import dataclass, replace
from functools import lru_cache
from operator import mul
from pathlib import Path

from .trades import LOADS_W, MASSES, SIGMA_SB, G

ROOM = 22.0  # C, the brief's ambient
KELVIN = 273.15
AL_K, CF_K, CF_THROUGH = 167.0, 5.0, 0.7  # W/mK: 6061-T6; roll-wrapped carbon, along and through the wall
AL_RHO = 2700.0
EMISSIVITY = 0.85  # black anodised 6061; LBNL measured 0.834 to 0.856

# Metal that can be touched, C. The goals are the brief's; the limits are IEC 62368-1, touch source class 1.
GOAL_HELD, GOAL_BRIEF = 45.0, 48.0
LIMIT_HELD, LIMIT_TEN_SECONDS, LIMIT_ONE_SECOND = 48.0, 60.0, 70.0

# Heat into the shaft, W: the boards, fan and regulators; the top of the brief's range; all of Gen 1.
COMPUTE_W, HIGH_COMPUTE_W, ALL_W = 13.0, 15.0, 25.0
PROCESSOR_W = LOADS_W["compute module (CM5)"]  # the part that really sits on the shoe
PROJECTOR_W = LOADS_W["projector (HD309 + HDMI board)"]
GEN2_W, GEN2_ENGINES_W, GEN2_COMPUTER_W = 268.0, 195.0, 60.0  # sim/holodeck.py
PROJECTOR_LIMIT = 35.0  # C, top of its operating environment
GRID, AROUND = 10e-3, 12  # m along the shaft near the shoe; cells in half a turn
GREASE = 2e-4  # m2K/W, between shoe and bore: 0.2 mm of ordinary thermal grease

AIRFLOW = Path(__file__).with_name("airflow_runs.json")


# --- air ------------------------------------------------------------------------------------

@dataclass(frozen=True)
class Air:
    """Dry air at one atmosphere and the mean of wall and room temperature."""

    k: float  # W/mK
    nu: float  # m2/s, how readily it flows
    alpha: float  # m2/s, how readily it warms
    lift: float  # m/s2, buoyancy of air as warm as the wall

    @property
    def prandtl(self) -> float:
        return self.nu / self.alpha

    def rayleigh(self, size: float, height: float | None = None) -> float:
        """Buoyancy against friction; with ``height``, for a slot ``size`` wide and that tall."""
        cubed = size**3 if height is None else size**4 / height
        return self.lift * cubed / (self.nu * self.alpha)


@lru_cache(maxsize=4096)
def air(rise: float, room: float = ROOM) -> Air:
    film = KELVIN + room + 0.5 * rise
    viscosity = 1.458e-6 * film**1.5 / (film + 110.4)
    density = 101325.0 / (287.05 * film)
    k = 2.64638e-3 * film**1.5 / (film + 245.4 * 10 ** (-12.0 / film))
    return Air(k, viscosity / density, k / (density * 1007.0), G * rise / film)


# --- convection ---------------------------------------------------------------------------------

SLOT = (54.0, 0.43, 1.5)  # fitted: slow flow in a narrow slot, free flow in a wide one, how they blend
MOUTH = (0.78, 1.05)  # fitted: how well the mouth of a ring gap works, against a smooth wall


def smooth(rise: float, height: float, diameter: float, room: float = ROOM) -> float:
    """W/m2K from an upright cylinder: Churchill and Chu's plate, with Le Fevre and Ede's curvature term."""
    a = air(rise, room)
    pr = a.prandtl
    plate = 0.68 + 0.670 * a.rayleigh(height) ** 0.25 / (1 + (0.492 / pr) ** (9 / 16)) ** (4 / 9)
    curve = 4 * (272 + 315 * pr) / (35 * (64 + 63 * pr)) * height / diameter
    return (plate + curve) * a.k / height


@dataclass(frozen=True)
class Fins:
    """A finned length of shaft. ``kind`` is along (up the shaft), rings (around it) or none."""

    kind: str
    count: int
    thick: float
    root: float  # diameter
    tip: float  # diameter
    bore: float
    length: float

    @property
    def tall(self) -> float:
        return 0.5 * (self.tip - self.root) if self.kind != "none" else 0.0

    @property
    def envelope(self) -> float:
        """The smooth surface that wraps the fins, m2."""
        return math.pi * (self.tip if self.kind != "none" else self.root) * self.length

    @property
    def fin_area(self) -> float:
        if self.kind == "along":
            return self.count * self.length * (2 * self.tall + self.thick)
        if self.kind == "rings":
            faces = math.pi / 2 * (self.tip**2 - self.root**2)
            return self.count * (faces + math.pi * self.tip * self.thick)
        return 0.0

    @property
    def base_area(self) -> float:
        if self.kind == "along":
            return (math.pi * self.root - self.count * self.thick) * self.length
        covered = self.count * self.thick if self.kind == "rings" else 0.0
        return math.pi * self.root * (self.length - covered)

    @property
    def area(self) -> float:
        return self.fin_area + self.base_area

    @property
    def slot_root(self) -> float:
        """Width of the gap at its floor: what the cutter has to fit."""
        if self.kind == "none":
            return 0.0
        if self.kind == "rings":
            return (self.length - self.count * self.thick) / (self.count - 1)
        return math.pi * self.root / self.count - self.thick

    @property
    def slot(self) -> float:
        """Four areas over the wetted edge, for the slot between two upright fins."""
        area = math.pi / 4 * (self.tip**2 - self.root**2) / self.count - self.tall * self.thick
        return 4 * area / (2 * self.tall + self.slot_root)

    @property
    def grams(self) -> float:
        body = math.pi / 4 * (self.root**2 - self.bore**2) * self.length
        rounded = (1 - math.pi / 4) * self.thick**2 / 2  # what a half-round takes off a square edge
        fin = {"along": self.tall * self.thick * self.length - rounded * (self.length + 2 * self.tall),
               "rings": math.pi / 4 * (self.tip**2 - self.root**2) * self.thick - rounded * math.pi * self.tip,
               "none": 0.0}[self.kind]
        return 1e3 * AL_RHO * (body + self.count * fin)

    def convection(self, rise: float, room: float = ROOM) -> float:
        """W/m2K over all the metal, had it one temperature."""
        a = air(rise, room)
        if self.kind == "along":
            slow, free, blend = SLOT
            ra = a.rayleigh(self.slot, self.length)
            nusselt = ((slow / ra) ** blend + (free * ra**0.25) ** -blend) ** (-1 / blend)
            return nusselt * a.k / self.slot
        wall = smooth(rise, self.length, self.tip if self.kind == "rings" else self.root, room)
        if self.kind == "none":
            return wall
        # Air slides past the rims. Each gap's mouth then works almost as if it were closed.
        floor, reach = MOUTH
        rim = self.count * self.thick / self.length
        mouth = floor + (1 - floor) * math.exp(-self.slot_root / (reach * self.tall))
        return wall * (rim + (1 - rim) * mouth) * self.envelope / self.area

    def radiation(self, rise: float, room: float = ROOM) -> float:
        """W/m2K over the envelope: the slots make the surface a little blacker than its coating."""
        cold, hot = KELVIN + room, KELVIN + room + rise
        look = 1.0 / (1.0 + self.envelope / self.area * (1.0 / EMISSIVITY - 1.0))
        return look * SIGMA_SB * (hot**2 + cold**2) * (hot + cold)

    def efficiency(self, rise: float, room: float = ROOM) -> float:
        """How nearly the whole fin is as warm as its root."""
        if self.kind == "none":
            return 1.0
        h = self.convection(rise, room) + self.radiation(rise, room) * self.envelope / self.area
        reach = self.tall + 0.5 * self.thick
        if self.kind == "rings":  # Schmidt's correction for a ring
            reach *= 1.0 + 0.35 * math.log(self.tip / self.root)
        x = reach * math.sqrt(2 * h / (AL_K * self.thick))
        return math.tanh(x) / x

    def conductance(self, rise: float, room: float = ROOM) -> tuple[float, float]:
        """(by air, by radiation), W/K, with the root one temperature."""
        good = 1.0 - self.fin_area / self.area * (1.0 - self.efficiency(rise, room))
        return (good * self.convection(rise, room) * self.area,
                good * self.radiation(rise, room) * self.envelope)


# The part drawn in cad/scad/radiator_collar.scad.
COLLAR = Fins("along", 16, 2.0e-3, 52.0e-3, 76.0e-3, 47.5e-3, 200e-3)
RINGS = replace(COLLAR, kind="rings", count=12)  # the same envelope and, within 2%, the same weight
SMOOTH = replace(COLLAR, kind="none", count=0)
BAND, NECK, SPIGOT = 0.040, 0.013, 0.028  # lengths of plain metal below the fins, above them, and in the ring
LAP = 0.038  # how far the lower tube goes into the band
TRIM = 0.25  # g, off the collar's plain sections by its holes and chamfers


# --- the shaft -----------------------------------------------------------------------------------

@dataclass(frozen=True)
class Piece:
    """A stretch of shaft with one section."""

    length: float
    od: float
    bore: float
    along: float = AL_K
    through: float = AL_K
    density: float = AL_RHO
    fins: Fins | None = None
    outside: bool = True  # False where another part covers it

    @property
    def wall(self) -> float:
        return 0.5 * (self.od - self.bore)

    @property
    def grams(self) -> float:
        if self.fins:
            return self.fins.grams
        return 1e3 * self.density * math.pi / 4 * (self.od**2 - self.bore**2) * self.length


def tube(length: float, wall: float = 1.651e-3, od: float = 50.8e-3) -> Piece:
    return Piece(length, od, od - 2 * wall)


def carbon(length: float) -> Piece:
    """The roll-wrapped tube of the parts list: 385 g/m."""
    od, bore = 50.8e-3, 47.625e-3
    return Piece(length, od, bore, CF_K, CF_THROUGH, 0.385 / (math.pi / 4 * (od**2 - bore**2)))


def collar(fins: Fins) -> tuple[Piece, ...]:
    """The one-piece radiator, from the lower tube's end to the camera ring's ledge."""
    return (Piece(LAP, 57.2e-3, 51.1e-3), Piece(BAND - LAP, 57.2e-3, fins.bore),
            Piece(fins.length, fins.root, fins.bore, fins=fins),
            Piece(NECK, fins.root, fins.bore), Piece(SPIGOT, 50.8e-3, 43.5e-3, outside=False))


FOOT, SHAFT = 0.018, 1.318  # m: the shaft's lower end above the floor; its length, into the camera ring
SHOE, SHOE_ARC = 0.060, math.radians(62.1)  # length; half the angle its round face covers
BAY = (-0.043, 0.157)  # m, the compute sled's ends below and above the middle of the shoe


@dataclass(frozen=True)
class Shaft:
    name: str
    pieces: tuple[Piece, ...]  # from the bottom up
    shoe: float  # height of the shoe's middle above the lower end, m
    trim: float = 0.0  # g, what holes and chamfers take off the plain sections

    @property
    def grams(self) -> float:
        return sum(p.grams for p in self.pieces) - self.trim

    @property
    def length(self) -> float:
        """Without the lap, where two pieces share the same height."""
        return sum(p.length for p in self.pieces) - (LAP if len(self.pieces) > 3 else 0.0)


def radiator(fins: Fins, lower: Piece, name: str = "") -> Shaft:
    upper = collar(fins)
    # The lower tube reaches up into the band; the band's own socket is what the air sees there.
    stock = replace(lower, length=SHAFT - sum(p.length for p in upper) + LAP)
    return Shaft(name, (stock, *upper), SHAFT - 0.193, TRIM)


def shafts() -> dict[str, Shaft]:
    """Every way of building the shaft that the study compares."""
    today = 0.975  # the shoe's middle in the approved layout, above the tube's lower end
    top = 0.640
    return {
        "bare_065": Shaft("Bare aluminium, 2 × 0.065 in", (tube(SHAFT),), today),
        "bare_049": Shaft("Bare aluminium, 2 × 0.049 in", (tube(SHAFT, 1.2445e-3),), today),
        "bare_carbon": Shaft("Bare carbon, 2 × 1/16 in", (carbon(SHAFT),), today),
        "along_carbon": radiator(COLLAR, carbon(1.0), "Vertical fins, carbon below"),
        "rings_carbon": radiator(RINGS, carbon(1.0), "Ring fins, carbon below"),
        "smooth_carbon": radiator(SMOOTH, carbon(1.0), "Same collar without fins, carbon below"),
        "along_065": radiator(COLLAR, tube(1.0), "Vertical fins, aluminium below"),
        "along_049": radiator(COLLAR, tube(1.0, 1.2445e-3), "Vertical fins, thin aluminium below"),
        "plain_carbon": Shaft("Plain aluminium top half, carbon below", (carbon(SHAFT - top), tube(top)),
                              SHAFT - 0.193),
    }


def _rows(shaft: Shaft) -> list[tuple[float, float, Piece]]:
    """The shaft cut into short rings, finer near the shoe: (bottom, top, section)."""
    pieces = list(shaft.pieces)
    if len(pieces) > 3:  # the lap counts once, as the band
        pieces[0] = replace(pieces[0], length=pieces[0].length - LAP)
    low, high = shaft.shoe - 0.5 * SHOE, shaft.shoe + 0.5 * SHOE
    out, z = [], 0.0
    for p in pieces:
        top = z + p.length
        marks = [z, *(m for m in (low - 0.1, low, high, high + 0.1) if z + 1e-6 < m < top - 1e-6), top]
        for a, b in zip(marks, marks[1:]):
            near = low - 0.101 < 0.5 * (a + b) < high + 0.101
            n = max(1, math.ceil((b - a) / (GRID if near else 3 * GRID) - 1e-6))
            out += [(a + (b - a) * i / n, a + (b - a) * (i + 1) / n, p) for i in range(n)]
        z += p.length
    return out


def _banded(diagonal: list[float], beside: list[float], above: list[float],
            *rights: list[float]) -> list[list[float]]:
    """Solve a symmetric grid of ``AROUND`` columns: each point meets its neighbours and the one above it."""
    n, m = len(diagonal), AROUND
    band = [[0.0] * (m + 1) for _ in range(n)]  # band[i][k] is entry (i, i - k)
    for i in range(n):
        band[i][0] = diagonal[i]
        if i % m:
            band[i][1] = -beside[i - 1]
        if i >= m:
            band[i][m] = -above[i - m]
    for i in range(n):  # Cholesky
        row = band[i]
        for k in range(min(i, m), 0, -1):
            other = band[i - k]
            # Entries (i, j) and (i - k, j) for every j they share.
            row[k] = (row[k] - sum(map(mul, row[k + 1:], other[1:m + 1 - k]))) / other[0]
        row[0] = math.sqrt(row[0] - sum(x * x for x in row[1:]))
    out = []
    for right in rights:
        x = list(right)
        for i in range(n):
            row = band[i]
            x[i] = (x[i] - sum(row[k] * x[i - k] for k in range(1, min(i, m) + 1))) / row[0]
        for i in range(n - 1, -1, -1):
            row = band[i]
            x[i] /= row[0]
            for k in range(1, min(i, m) + 1):
                x[i - k] -= row[k] * x[i]
        out.append(x)
    return out


def temperatures(shaft: Shaft, watts: float, room: float = ROOM, stirred: float = 0.0) -> dict:
    """Where the heat goes. The shoe warms part of the bore; the metal carries it on from there.

    The wall is a grid of cells, half the way round by symmetry. The shoe is one solid
    block pressed on through a film of grease. ``stirred`` watts of the total go into the
    bore evenly along the compute bay, carried by its fan. The default sends everything
    through the shoe, which is the severe case.
    """
    rows, m = _rows(shaft), AROUND
    turn = math.pi / m
    beside, half_up, cover = [], [], []
    for a, b, p in rows:
        r, dz = 0.25 * (p.od + p.bore), b - a
        beside += [p.along * p.wall * dz / (r * turn)] * (m - 1) + [0.0]
        section = math.pi * r * p.wall / m
        if p.fins and p.fins.kind == "along":  # upright fins also carry heat up the shaft
            section += p.fins.count * p.fins.thick * p.fins.tall / (2 * m)
        half_up.append(0.5 * dz / (p.along * section))
        on_shoe = a > shaft.shoe - 0.5 * SHOE - 1e-6 and b < shaft.shoe + 0.5 * SHOE + 1e-6
        for j in range(m):
            part = min(1.0, max(0.0, SHOE_ARC / turn - j)) if on_shoe else 0.0
            cover.append(part * 0.5 * p.bore * turn * dz / (GREASE + 0.5 * p.wall / p.through))
    above = [1 / (x + y) for x, y in zip(half_up, half_up[1:]) for _ in range(m)] + [0.0] * m
    skin = [math.pi * p.od / (2 * m) * (b - a) for a, b, p in rows]
    bay = [max(0.0, min(b, shaft.shoe + BAY[1]) - max(a, shaft.shoe + BAY[0])) for a, b, _ in rows]
    breeze = [stirred * x / sum(bay) / (2 * m) for x in bay for _ in range(m)]

    n = len(rows) * m
    film, wall, shoe = [10.0] * len(rows), [10.0] * n, 10.0
    for _ in range(40):
        loss = []
        for (a, b, p), t in zip(rows, film):
            f, t = p.fins or _plain(p), max(t, 0.02)
            loss += [sum(f.conductance(t, room)) / f.length * (b - a) / (2 * m) if p.outside else 0.0] * m
        diagonal = [g + c + beside[i] + above[i] + (beside[i - 1] if i % m else 0.0)
                    + (above[i - m] if i >= m else 0.0) for i, (g, c) in enumerate(zip(loss, cover))]
        # The wall for a shoe at 1 K, and for the stirred air alone. The shoe's own balance then sets its real one.
        unit, blown = _banded(diagonal, beside, above, cover, breeze)
        shoe_now = ((0.5 * (watts - stirred) + sum(c * w for c, w in zip(cover, blown)))
                    / sum(c * (1.0 - u) for c, u in zip(cover, unit)))
        wall = [shoe_now * u + w for u, w in zip(unit, blown)]
        film = [0.5 * (t + sum(wall[m * k:m * k + m]) / m) for k, t in enumerate(film)]
        done = abs(shoe_now - shoe) < 1e-4 * shoe_now
        shoe = shoe_now
        if done:
            break

    # The outside of the wall is cooler than its middle by half the wall, which only matters in carbon.
    outer = [t - loss[i] * t * 0.5 * rows[i // m][2].wall / (rows[i // m][2].through * skin[i // m])
             for i, t in enumerate(wall)]
    lost = [2 * sum(g * t for g, t in zip(loss[m * k:m * k + m], wall[m * k:m * k + m])) for k in range(len(rows))]
    by_air = finned = below = 0.0
    for (_, _, p), q, mean in zip(rows, lost, film):
        conv, rad = (p.fins or _plain(p)).conductance(max(mean, 0.02), room)
        by_air += q * conv / (conv + rad)
        finned += q if p.fins else 0.0
        below += q if p is rows[0][2] and p is not rows[-1][2] else 0.0  # by the tube under a radiator
    return {"watts": watts, "shoe_K": shoe, "k_per_w": shoe / watts,
            "touch_K": max(t for i, t in enumerate(outer) if rows[i // m][2].outside),
            "air_W": by_air, "radiated_W": watts - by_air, "fin_W": finned, "below_W": below,
            "profile": [(0.5 * (a + b), outer[m * k], outer[m * k + m - 1]) for k, (a, b, _) in enumerate(rows)]}


def _plain(p: Piece) -> Fins:
    """Bare shaft: air has been climbing it for half a metre or so."""
    return Fins("none", 0, 0.0, p.od, p.od, p.bore, 0.5)


def most_watts(shaft: Shaft, touch: float, room: float = ROOM) -> float:
    """Heat the shaft sheds with its hottest metal at ``touch`` degrees C."""
    goal, watts = touch - room, 12.0
    for _ in range(12):  # rise grows a little slower than the heat
        got = temperatures(shaft, watts, room)["touch_K"]
        watts *= (goal / got) ** 1.15
        if abs(got / goal - 1) < 1e-4:
            break
    return watts


# --- choosing the fins ------------------------------------------------------------------------------

def sweep(rise: float = 20.0) -> dict:
    """W/K of the finned length alone, and grams, as each size changes, inside the range the runs cover."""
    def row(f: Fins) -> dict:
        conv, rad = f.conductance(rise)
        return {"count": f.count, "tall_mm": 1e3 * f.tall, "length_mm": 1e3 * f.length,
                "slot_mm": 1e3 * f.slot_root, "deep_to_wide": f.tall / f.slot_root if f.count else 0.0,
                "area_cm2": 1e4 * f.area, "h": f.convection(rise), "efficiency": f.efficiency(rise),
                "air_W_per_K": conv, "radiated_W_per_K": rad,
                "W_per_K": conv + rad, "grams": f.grams}
    return {
        "count": [row(replace(COLLAR, count=n)) for n in (8, 12, 16, 20, 24, 30)],
        "length": [row(replace(COLLAR, length=1e-3 * mm)) for mm in (120, 150, 200, 250)],
        "height": [row(replace(COLLAR, tip=COLLAR.root + 2e-3 * mm)) for mm in (8, 12, 16)],
        "kinds": {k: row(f) for k, f in (("along", COLLAR), ("rings", RINGS),
                                         ("many_rings", replace(RINGS, count=26)), ("none", SMOOTH),
                                         ("wide_none", replace(SMOOTH, root=COLLAR.tip)))},
    }


# --- checks against the airflow runs ----------------------------------------------------------------------

@lru_cache(maxsize=None)
def runs() -> dict[str, dict]:
    """Results of ``airflow.c``, by name."""
    return json.loads(AIRFLOW.read_text(encoding="utf-8"))


def as_fins(case: dict) -> Fins:
    """The same shape in this module's terms. A run says ``bare`` where this says ``none``."""
    kind = {"bare": "none"}.get(case["kind"], case["kind"])
    count = int(case["n"]) if kind != "none" else 0
    return Fins(kind, count, 1e-3 * case["t"], 2e-3 * case["root"], 2e-3 * case["tip"], COLLAR.bore,
                1e-3 * case["len"])


def against_airflow() -> dict[str, dict[str, float]]:
    """W/m2K from the quick formulas and from the runs, for every collar-like case.

    The long blades are ``spine.against_airflow``'s.
    """
    return {name: {"formula": as_fins(r["case"]).convection(r["case"]["rise"]), "airflow": r["h"]}
            for name, r in runs().items() if not (name.startswith(("published", "air at")) or "blades" in name)}


def published(rise: float = 50.0) -> dict[str, dict[str, float]]:
    """Lee, Kim and Kim's measured fit for upright radial fins, their equation B1, against the same solver."""
    out = {}
    for name, r in runs().items():
        if name.startswith("published"):
            f, a = as_fins(r["case"]), air(r["case"]["rise"])
            x = math.log(a.rayleigh(f.slot, f.length))
            out[name.split()[1]] = {"measured": (6.21 - 1.90 * x + 0.19 * x * x) * a.k / f.slot, "airflow": r["h"]}
    return out


# --- the projector ---------------------------------------------------------------------------------------------

def crown() -> dict[str, float]:
    """What the collar means for the head above it."""
    ring = 0.17 * math.pi / 4 * (0.076**2 - 0.068**2) / 0.232  # W/K up the printed camera ring and pan housing
    finned, bare = (runs()[k] for k in ("air at the crown", "air at the crown, bare shaft"))
    shafts_ = shafts()
    warm = {}
    for name, run_, key in (("collar", finned, "along_carbon"), ("bare", bare, "bare_065")):
        moved = temperatures(shafts_[key], COMPUTE_W)["air_W"]
        # A rising layer that carries more heat is warmer by the four-fifths power of the heat.
        warm[name] = run_["ledge_K"] * (moved / run_["watts"]) ** 0.8
    # Only the half of the shroud's heat that goes by air notices warmer air.
    half = smooth(6.0, 0.196, 0.140) / (smooth(6.0, 0.196, 0.140) + 0.9 * SIGMA_SB * 4 * (KELVIN + ROOM + 3) ** 3)
    couple = most_watts(shafts_["along_carbon"], PROJECTOR_LIMIT)
    return {"up_the_ring_W": ring * temperatures(shafts_["along_carbon"], COMPUTE_W)["touch_K"],
            "air_at_crown_K": warm["collar"], "air_at_crown_bare_K": warm["bare"], "by_air_share": half,
            "head_warmer_K": half * warm["collar"], "head_warmer_bare_K": half * warm["bare"],
            "watts_below_projector_limit": couple}


# --- strength ---------------------------------------------------------------------------------------------

STIFF = 69e9  # Pa, 6061 along the shaft; the carbon tube's 70 GPa is the same within the error
YIELD = {"collar": 276e6, "glue": 31e6, "glue_hot": 8.7e6}  # Pa: 6061-T6; DP420 on aluminium at 23 and 82 C
GLUE, GLUE_SHEAR = 0.15e-3, 0.9e9  # m, Pa: the gap, and a toughened epoxy's shear stiffness
SWELL = 21e-6  # 1/K, 6061 less a wrapped carbon tube along its length
PUSH, PUSH_AT = 200.0, 1.5  # N, m: someone leans on the crown while the foot is held


def second_moment(p: Piece) -> float:
    """m4, about any axis across the shaft."""
    wall = math.pi / 64 * (p.od**4 - p.bore**4)
    if p.fins and p.fins.kind == "along":
        f = p.fins
        wall += f.count * f.thick * f.tall * (0.25 * (f.root + f.tip))**2 / 2
    return wall


def sway(shaft: Shaft) -> float:
    """First sideways mode in Hz with the head and camera ring on top and the foot held rigid (Rayleigh)."""
    (head, z_head), (ring, z_ring) = MASSES["head and pan stage"], MASSES["camera collar"]
    tip = head + ring
    top = (head * z_head + ring * z_ring) / tip
    rows = _rows(shaft)
    rows.append((rows[-1][1], top, tube(1.0)))  # up to the head's middle, as trades.bending_mode_hz has it
    slope = bend = strain = 0.0
    shape = []
    for a, b, p in rows:  # the shape a unit push at the top gives
        curve = (top - 0.5 * (a + b)) / (STIFF * second_moment(p))
        middle = bend + 0.5 * (b - a) * slope + 0.125 * (b - a) ** 2 * curve
        shape.append((1e-3 * p.grams / p.length * (b - a), middle))
        strain += STIFF * second_moment(p) * curve**2 * (b - a)
        bend += slope * (b - a) + 0.5 * curve * (b - a) ** 2
        slope += curve * (b - a)
    kinetic = tip * bend**2 + sum(m * y**2 for m, y in shape)
    return math.sqrt(strain / kinetic) / (2 * math.pi)


def strength() -> dict:
    """The collar, its joint and the carbon tube under a hard push, and the joint as it warms and cools."""
    upper, lower = collar(COLLAR), carbon(1.0)
    base = FOOT + SHAFT - sum(p.length for p in upper)  # the collar's rim above the floor
    moment = PUSH * (PUSH_AT - base)
    neck, finned = upper[3], upper[2]
    r = 0.5 * lower.od
    # Bending comes across the lap as shear along the shaft, most at the two sides that stretch and shrink.
    bent = moment / (math.pi * r**2 * LAP)
    # Aluminium grows more than carbon when warm, which shears the glue at both ends of the lap.
    softness = 1 / (STIFF * upper[0].wall) + 1 / (STIFF * lower.wall)
    decay = math.sqrt(GLUE_SHEAR / GLUE * softness)
    per_kelvin = SWELL * GLUE_SHEAR / (GLUE * decay) * math.tanh(0.5 * decay * LAP)
    rim = temperatures(shafts()["along_carbon"], COMPUTE_W)["profile"]
    joint = max(t for z, t, _ in rim if FOOT + z < base + LAP)
    return {"moment_Nm": moment, "collar_MPa": 1e-6 * moment * 0.5 * neck.od / second_moment(neck),
            "stiffer_than_tube": second_moment(finned) / second_moment(tube(1.0)),
            "neck_stiffer_than_tube": second_moment(neck) / second_moment(tube(1.0)),
            "carbon_MPa": 1e-6 * moment * r / second_moment(lower), "glue_bent_MPa": 1e-6 * bent,
            "joint_K": joint, "glue_warm_MPa": 1e-6 * per_kelvin * joint,
            "glue_cold_MPa": 1e-6 * per_kelvin * (ROOM + 10.0),
            "glue_pull_kN": 1e-3 * YIELD["glue"] * math.pi * lower.od * LAP,
            "sway_Hz": {k: sway(s) for k, s in shafts().items()}}


# --- Gen 2 -------------------------------------------------------------------------------------------------------

def blown(fins: Fins, rise: float, speed: float = 2.0) -> float:
    """W/K with a fan pushing air up the slots: a laminar plate, plus the same radiation."""
    a = air(rise)
    h = 0.664 * math.sqrt(speed * fins.length / a.nu) * a.prandtl ** (1 / 3) * a.k / fins.length
    return h * fins.area + fins.radiation(rise) * fins.envelope


def gen2() -> dict:
    """What the collar can do for the 268 W staff, by the temperature its metal may reach."""
    shaft, rise = shafts()["along_carbon"], LIMIT_HELD - ROOM
    whole = replace(COLLAR, length=1.3)
    marks = (PROJECTOR_LIMIT, GOAL_HELD, LIMIT_HELD, LIMIT_TEN_SECONDS, LIMIT_ONE_SECOND)
    return {"watts_at_C": {f"{t:g}": most_watts(shaft, t) for t in marks},
            "touch_C": {f"{w}": ROOM + temperatures(shaft, float(w))["touch_K"] for w in (45, 60)},
            "whole_shaft_W": rise * sum(whole.conductance(rise)), "whole_shaft_g": whole.grams,
            "blown_W": rise * blown(COLLAR, rise)}


def report() -> dict:
    """Every number docs/THERMAL_RADIATOR.md quotes."""
    out: dict = {"options": {}, "sweep": sweep()}
    for key, shaft in shafts().items():
        cases = {f"{w:g}": temperatures(shaft, w) for w in (COMPUTE_W, HIGH_COMPUTE_W, ALL_W)}
        out["options"][key] = {
            "name": shaft.name, "grams": round(shaft.grams),
            **{w: {k: v for k, v in c.items() if k != "profile"} for w, c in cases.items()},
            "stirred_K": temperatures(shaft, COMPUTE_W, stirred=COMPUTE_W - PROCESSOR_W)["touch_K"],
            "watts_at_goal": most_watts(shaft, GOAL_HELD), "watts_at_limit": most_watts(shaft, LIMIT_HELD),
        }
    ours, bare = shafts()["along_carbon"], shafts()["bare_065"]
    grip = [t for z, t, _ in temperatures(ours, COMPUTE_W)["profile"] if FOOT + z < 0.954]  # its middle and below
    out["cases"] = {
        "grip_K": max(grip),
        "touch_C_by_room": {f"{r}": r + temperatures(ours, COMPUTE_W, room=float(r))["touch_K"] for r in (25, 30)},
        "with_projector_C": ROOM + temperatures(ours, COMPUTE_W + PROJECTOR_W)["touch_K"],
        "bare_behind_shoe_K": max((t, back) for _, t, back in temperatures(bare, COMPUTE_W)["profile"])[1]}
    out["bare_front_K"] = {f"{w}": temperatures(bare, float(w))["touch_K"] for w in (8, 11, 15, 25)}
    out["airflow"], out["published"] = against_airflow(), published()
    out["crown"], out["strength"], out["gen2"] = crown(), strength(), gen2()
    return out
