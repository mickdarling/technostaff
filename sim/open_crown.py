"""A crown that stands still. Only the mirror turns, inside a ring of thin upright fins.

The projector is bolted into the neck and fires upward. A mirror on two axes hangs from a
fixed deck, and the fins carry the deck. This module asks what that costs in light, picture
shape and stiffness, and what goes up inside the fins. See docs/OPEN_CROWN.md.

Lengths are millimetres. The origin is the mirror's tilt axis, z goes up, and an azimuth of
0 points at the front wall. Light seems to come from the scanner's mirror image, which stands
``throw`` behind the axis. That is why the fins do not point at the light: they point at the
staff's axis, and only a fin straight ahead is seen edge-on.
"""

from __future__ import annotations

import math
from collections.abc import Iterable
from dataclasses import dataclass, field, replace
from functools import lru_cache

from .staff import Optics, Projector, Staff, StaffParams, aim
from .trades import LOADS_W, depth_sigma, upright_window

MM = 1000.0
Point = tuple[float, float]


# --- the crown ------------------------------------------------------------------------------------------

@dataclass(frozen=True)
class Metal:
    """Handbook figures for the metal, not a maker's data for one sheet. Newtons, millimetres, kilograms."""

    name: str
    stretch: float  # Young's modulus, N/mm2
    yields: float  # N/mm2
    density: float  # kg/mm3
    conducts: float  # W/(mm K)

    @property
    def shear(self) -> float:
        return self.stretch / 2.6


STEEL = Metal("stainless steel 304", 193e3, 215.0, 8.0e-6, 0.0162)
ALUMINIUM = Metal("aluminium 6061-T6", 69e3, 276.0, 2.7e-6, 0.167)


@dataclass(frozen=True)
class Fin:
    """One upright fin: sheet metal, standing on edge, with something black on both faces.

    ``shape`` is plate, round (half-round edges) or knife (thickest in the middle, sharp at both edges).
    Its inner edge is hollow. A post held at both ends bends most at its ends and not at all near its middle, and there
    the light goes past. ``at`` gives the same fin as if it were as deep everywhere as at one height.
    """

    thick: float = 2.0  # the metal
    cover: float = 0.1  # on each face: matt black paint or powder. Assumed
    inner: float = 60.0
    outer: float = 75.0
    shape: str = "round"
    metal: Metal = STEEL
    waist: float = 6.0  # how deep it is at the mirror's height, where it is slimmest. 0: as deep all the way
    ends: tuple[float, float] = (-59.0, 92.0)  # from the neck's ears to the hub, as in ``Crown``

    def depth(self, height: float) -> float:
        """From the inner to the outer edge, at a height above the tilt axis. Two arcs, near enough parabolas."""
        full = self.outer - self.inner
        if not self.waist:
            return full
        up = height / self.ends[height > 0.0]
        return min(full, self.waist + (full - self.waist) * up * up)

    def at(self, height: float) -> Fin:
        return replace(self, inner=self.outer - self.depth(height), waist=0.0) if self.waist else self

    @property
    def slim(self) -> Fin:
        """As it is at the mirror's height."""
        return self.at(0.0)

    @property
    def deep(self) -> float:
        return self.outer - self.inner

    @property
    def flat(self) -> float:
        """Width of face that can carry a cable."""
        return self.deep - self.thick if self.shape == "round" else self.deep if self.shape == "plate" else 0.0

    def outline(self, cover: float | None = None) -> list[Point]:
        """Corners as (distance from the axis, distance from the fin's own plane) where it is deepest. Always convex."""
        a, b, h = self.inner, self.outer, 0.5 * self.thick
        g = self.cover if cover is None else cover
        if self.shape == "plate":
            return [(a, -h - g), (b, -h - g), (b, h + g), (a, h + g)]
        if self.shape == "knife":
            m = 0.5 * (a + b)
            return [(a, 0.0), (m, -h - g), (b, 0.0), (m, h + g)]
        turns = [math.radians(15.0 * k) for k in range(-6, 7)]
        right = [(b - h + h * math.cos(t), h * math.sin(t)) for t in turns]
        left = [(a + h - h * math.cos(t), -h * math.sin(t)) for t in turns]
        if not g:
            return right + left
        # The cable stops where the edge begins to round off.
        return [*right[1:-1], (b - h, h + g), (a + h, h + g), *left[1:-1], (a + h, -h - g), (b - h, -h - g)]

    def section(self) -> tuple[float, float, float]:
        """Metal only: area in mm2, and second moments in mm4 for bending sideways and in the fin's own plane."""
        corners = self.outline(0.0)
        area = 0.5 * sum(x0 * y1 - x1 * y0 for (x0, y0), (x1, y1) in zip(corners, corners[1:] + corners[:1]))
        return area, *moments(corners)


CABLE_FIN = Fin(cover=0.4, waist=0.0)  # cables 0.3 and film 0.1 on each face. Assumed: no maker says how thick one is


@dataclass(frozen=True)
class Crown:
    """The parts that light can meet, and the parts that hold it together."""

    throw: float = 60.0  # scanner to tilt axis
    mirror_long: float = 80.0  # along the slope
    mirror_wide: float = 60.0
    mirror_shift: float = 15.0  # its middle, up the slope from the axis
    corner: float = 14.0  # cut off each corner of the glass
    lid: tuple[Point, ...] = ((15.5, -37.0), (33.0, -46.5), (42.0, -51.2))  # rims (radius, height) under the light
    top: tuple[Point, ...] = ((12.0, 58.2), (24.0, 62.0), (31.0, 64.5), (75.0, 92.0))  # over it: yoke, motor, hub
    held: float = -59.0  # height at which the neck lets go of a fin
    fins: int = 4
    first: float = 45.0  # azimuth of the first fin, degrees
    fin: Fin = field(default_factory=Fin)
    cable: Fin = CABLE_FIN  # the fin nearest to the stop, where the mirror never faces, carries every cable
    turning: bool = False  # the projector turns with the mirror, inside the still crown
    stop: float = 225.0  # behind a rear fin, two lugs meet: the mirror cannot face this way, nor go on past it
    stop_half: float = 7.0  # degrees to each side that it keeps clear of; the lugs touch at 5

    @property
    def swing(self) -> tuple[float, float]:
        """The two ends of the mirror's travel, in degrees. Its middle is where the tilt motor's wires hang straight."""
        return self.stop + self.stop_half - 360.0, self.stop - self.stop_half

    def reach(self, azimuth: float, now: float | None = None) -> float:
        """Where the mirror goes, in radians within its travel, to face ``azimuth``: there, or as near as it can.

        Behind the stop both ends are near. ``now`` is where it stands: it then stays on its side."""
        low, high = (math.radians(e) for e in self.swing)
        turned = (azimuth - low) % math.tau
        if turned <= high - low:
            return low + turned
        if now is not None:
            return high if now > 0.5 * (low + high) else low
        return high if turned - (high - low) < math.tau - turned else low

    @property
    def azimuths(self) -> tuple[float, ...]:
        return tuple(math.radians(self.first + 360.0 * k / self.fins) for k in range(self.fins))

    @property
    def cable_fin(self) -> int:
        """Which fin stands nearest to the stop."""
        off = [abs(math.remainder(a - math.radians(self.stop), math.tau)) for a in self.azimuths]
        return off.index(min(off)) if off else -1

    @property
    def standing(self) -> tuple[tuple[float, Fin], ...]:
        """Every fin and its azimuth."""
        return tuple((a, self.cable if k == self.cable_fin else self.fin) for k, a in enumerate(self.azimuths))

    @property
    def fin_length(self) -> float:
        """Free length of a fin, from the ear on the neck to the hub."""
        return self.top[-1][1] - self.held

    @property
    def params(self) -> StaffParams:
        """The whole staff with this crown on it, as the simulator and the staff's own program know it."""
        return StaffParams(
            proj_distance=self.throw / MM, co_rotating=self.turning, neck_radius=self.lid[-1][0] / MM,
            mirror_half_len=0.5 * self.mirror_long / MM, mirror_half_wid=0.5 * self.mirror_wide / MM,
            mirror_shift=self.mirror_shift / MM, mirror_corner=self.corner / MM, fins=self.fins,
            fin_inner=self.fin.inner / MM, fin_outer=self.fin.outer / MM,
            fin_thick=(self.fin.thick + 2.0 * self.fin.cover) / MM, fin_waist=self.fin.waist / MM,
            fin_low=self.fin.ends[0] / MM, fin_high=self.fin.ends[1] / MM, cable_fin=self.cable_fin,
            cable_fin_thick=(self.cable.thick + 2.0 * self.cable.cover) / MM)

    def staff(self, proj: Projector = Projector()) -> Staff:
        """Projector and mirror alone, heights from the tilt axis. ``obstacle`` knows what stands round them."""
        return Staff(replace(self.params, mirror_height=0.0, neck_radius=0.0, ring_radius=-1.0, fins=0), proj)


GEN1 = Crown()
STRAIGHT = replace(GEN1, fin=CABLE_FIN)  # as first drawn: four fins 15 mm deep all the way, each ready for a cable


def moments(corners: list[Point]) -> tuple[float, float]:
    """Second moments of a polygon about its own centre: across y, and across x."""
    area = cx = cy = xx = yy = 0.0
    for (x0, y0), (x1, y1) in zip(corners, corners[1:] + corners[:1]):
        k = x0 * y1 - x1 * y0
        area += 0.5 * k
        cx += k * (x0 + x1) / 6.0
        cy += k * (y0 + y1) / 6.0
        xx += k * (x0 * x0 + x0 * x1 + x1 * x1) / 12.0
        yy += k * (y0 * y0 + y0 * y1 + y1 * y1) / 12.0
    return yy - cy * cy / area, xx - cx * cx / area


# --- shadows, seen from above ----------------------------------------------------------------------------

def shadow(fin: Fin, off: float, throw: float) -> tuple[float, float]:
    """Edges of a fin's shadow, in radians from the beam's own direction.

    ``off`` is the fin's azimuth less the beam's. The light is a point ``throw`` behind the axis.
    The fin counts as deep as its deepest place. Ask for ``fin.at(height)`` first.
    """
    low, high = _slopes(fin, off, throw)
    return math.atan(low), math.atan(high)


@lru_cache(maxsize=4096)
def _outline(fin: Fin) -> tuple[Point, ...]:
    return tuple(fin.outline())


def _slopes(fin: Fin, off: float, throw: float) -> tuple[float, float]:
    """The same edges on a wall one unit from the light that faces the beam."""
    c, s = math.cos(off), math.sin(off)
    at = [(x * s + y * c) / (throw + x * c - y * s) for x, y in _outline(fin)]
    return min(at), max(at)


def picture_edges(crown: Crown, pan: float, el: float = 0.0, proj: Projector = Projector()) -> tuple[float, float]:
    """Left and right ends of the picture in plan, in radians from the beam's own direction."""
    optics = crown.staff(proj).at(aim(pan, el))
    at = []
    for i in range(9):
        for j in (0, 8) if 0 < i < 8 else range(9):
            _, out = optics.virtual_ray(i * proj.width / 8, j * proj.height / 8)
            at.append(math.remainder(math.atan2(out[1], out[0]) - pan, math.tau))
    return min(at), max(at)


def shadows(crown: Crown, pan: float) -> list[tuple[float, float]]:
    """The shadows of the fins on the beam's side, at eye level."""
    return [shadow(fin.slim, off, crown.throw) for off, fin in _ahead(crown, pan)]


def _ahead(crown: Crown, pan: float) -> list[tuple[float, Fin]]:
    """The fins on the beam's side, and how far beside the beam each of them stands, in radians."""
    got = ((math.remainder(a - pan, math.tau), fin) for a, fin in crown.standing)
    return [(off, fin) for off, fin in got if abs(off) < 0.5 * math.pi]


def _frame(crown: Crown, pan: float, proj: Projector = Projector()) -> list[Point]:
    """Corners of the picture on a wall one unit away that faces the beam. It rolls as the mirror turns."""
    roll = 0.0 if crown.turning else pan
    x, y, c, s = math.tan(0.5 * proj.fov_h), math.tan(0.5 * proj.fov_v), math.cos(roll), math.sin(roll)
    return [(u * c - v * s, u * s + v * c) for u, v in ((-x, -y), (x, -y), (x, y), (-x, y))]


def _across(corners: list[Point], y: float) -> Point:
    """Where a level line enters and leaves a convex shape."""
    at = [x0 + (x1 - x0) * (y - y0) / (y1 - y0) for (x0, y0), (x1, y1) in zip(corners, corners[1:] + corners[:1])
          if (y0 <= y) != (y1 <= y)]
    return min(at), max(at)


@lru_cache(maxsize=4096)
def _slice(fin: Fin, height: int) -> Fin:
    return fin.at(float(height))


def in_shadow(crown: Crown, pan: float, bands: int = 16) -> float:
    """Share of the picture that the fins take when the beam is level. Added up in level bands, for a hollow fin is
    slimmer where the middle of the picture passes than where its upper and lower edge do."""
    frame = _frame(crown, pan)
    wide, high = (max(p[k] for p in frame) for k in (0, 1))
    near = [(off, fin, crown.throw + _hollow(fin) * math.cos(off)) for off, fin in _ahead(crown, pan)
            for a, b in [_slopes(fin, off, crown.throw)] if b > -wide and a < wide]
    step, lost, whole = 2.0 * high / bands, 0.0, 0.0
    for k in range(bands):
        y = -high + (k + 0.5) * step
        left, right = _across(frame, y)
        whole += right - left
        for off, fin, away in near:
            a, b = _slopes(_slice(fin, round(y * away)), off, crown.throw)
            lost += max(0.0, min(right, b) - max(left, a))
    return lost / whole


def _hollow(fin: Fin) -> float:
    """How far from the axis a fin's slimmest place is: the middle of what is left there."""
    return fin.outer - 0.5 * fin.depth(0.0)


def level_edges(crown: Crown, pan: float, proj: Projector = Projector()) -> tuple[float, float]:
    """Left and right ends of the picture on the line at eye level. A rolled frame reaches farther above and below."""
    roll = 0.0 if crown.turning else pan
    c, s = abs(math.cos(roll)), abs(math.sin(roll))
    x = min(math.tan(0.5 * proj.fov_h) / max(c, 1e-12), math.tan(0.5 * proj.fov_v) / max(s, 1e-12))
    return -math.atan(x), math.atan(x)


def round_trip(crown: Crown, step: float = 1.0) -> dict:
    """A whole turn of the mirror at eye level: average loss, and how often no fin is in the picture.

    ``elsewhere`` leaves out the corner of the room behind the fin with the cables, 45 degrees to each side of it.
    """
    n = round(360.0 / step)
    lost = [in_shadow(crown, math.radians(k * step)) for k in range(n)]
    walls = sum(lost[round(w / step) % n] == 0.0 for w in (0.0, 90.0, 180.0, 270.0))
    back = crown.azimuths[crown.cable_fin]
    other = [x for k, x in enumerate(lost) if abs(math.remainder(math.radians(k * step) - back, math.tau)) >= 0.785]
    return {"lost": sum(lost) / n, "worst": max(lost), "free": sum(x == 0.0 for x in lost) / n, "clear_walls": walls,
            "elsewhere": sum(other) / len(other), "elsewhere_worst": max(other)}


def free_each_side(crown: Crown, wall: float, step: float = 0.25) -> float:
    """How far (degrees) the beam can turn from a wall's middle, either way, before a shadow comes in."""
    k = 0
    while k * step < 180.0 and all(in_shadow(crown, math.radians(wall + s * k * step)) == 0.0 for s in (-1, 1)):
        k += 1
    return (k - 1) * step


def look_round(crown: Crown, room: float, distance: float = 3000.0, step: float = 0.25, inside: float = 3.0) -> dict:
    """The widest clean view with a spot in the direction ``room`` at least ``inside`` degrees from its edges.

    The light's image moves when the mirror turns, so a fin hides a spot from one mirror angle and not
    from another. The spot is ``distance`` from the staff. Returns the mirror's turn away from the spot and
    the width of the clean view, in degrees.
    """
    spot = (distance * math.cos(room), distance * math.sin(room))
    best = {"pan": 0.0, "clean": 0.0}
    for k in range(-round(20.0 / step), round(20.0 / step) + 1):
        pan = room + math.radians(k * step)
        if not _faces(crown, pan):
            continue
        at, lo, hi = _view(crown, pan, spot)
        if math.degrees(min(at - lo, hi - at)) >= inside and math.degrees(hi - lo) > best["clean"]:
            best = {"pan": math.degrees(math.remainder(pan - room, math.tau)), "clean": math.degrees(hi - lo)}
    return best


def _faces(crown: Crown, pan: float) -> bool:
    return abs(math.remainder(pan - crown.reach(pan), math.tau)) < 1e-9


@lru_cache(maxsize=2048)
def step_aside(crown: Crown, room_deg: float, distance: float = 3000.0, want: float = 8.0, step: float = 0.5) -> float:
    """How far to turn the mirror away from the direction ``room_deg``, in degrees, so that no fin spoils the view.

    The smallest turn that leaves ``want`` degrees of clean picture on both sides of the spot, or, close to a fin,
    the turn that leaves most. Never a turn that the stop does not allow.
    """
    room = math.radians(room_deg)
    spot = (distance * math.cos(room), distance * math.sin(room))
    best, turn = -1.0, 0.0
    for k in sorted(range(-round(20.0 / step), round(20.0 / step) + 1), key=abs):
        if not _faces(crown, room + math.radians(k * step)):
            continue
        at, lo, hi = _view(crown, room + math.radians(k * step), spot)
        clear = min(want, math.degrees(min(at - lo, hi - at)))
        if clear > best + 1e-9:
            best, turn = clear, k * step
    return turn


def _view(crown: Crown, pan: float, spot: Point) -> tuple[float, float, float]:
    """Where a spot (mm, in plan) lies in the picture at eye level, and the ends of the clean stretch round it.

    All three are the same if the spot is dark or outside the picture.
    """
    image = (-crown.throw * math.cos(pan), -crown.throw * math.sin(pan))
    at = math.remainder(math.atan2(spot[1] - image[1], spot[0] - image[0]) - pan, math.tau)
    lo, hi = level_edges(crown, pan)
    if not lo <= at <= hi:
        return at, at, at
    for a, b in shadows(crown, pan):
        if a <= at <= b:
            return at, at, at
        if b < at:
            lo = max(lo, b)
        else:
            hi = min(hi, a)
    return at, lo, hi


# --- every way a ray can be lost -----------------------------------------------------------------------------

def _crosses(q: Point, d: Point, poly: list[Point]) -> bool:
    """Does the ray from ``q`` along ``d`` meet a convex polygon, in plan?"""
    side = [(x - q[0]) * d[1] - (y - q[1]) * d[0] for x, y in poly]
    return min(side) < 0.0 < max(side) and any((x - q[0]) * d[0] + (y - q[1]) * d[1] > 0.0 for x, y in poly)


@lru_cache(maxsize=4096)
def _plan(fin: Fin, azimuth: float) -> list[Point]:
    """A fin's outline, turned to where it stands."""
    c, s = math.cos(azimuth), math.sin(azimuth)
    return [(x * c - y * s, x * s + y * c) for x, y in fin.outline()]


def _stops(fin: Fin, azimuth: float, q: Point, d: Point, height: float, climb: float) -> bool:
    """Does a fin stop the ray from ``q`` along ``d``? It starts at ``height`` and climbs ``climb`` along ``d``."""
    whole = _crosses(q, d, _plan(fin, azimuth))
    if not fin.waist:
        return whole
    if not whole and fin.shape != "knife":  # a slimmer knife is thickest in another place, outside the whole one
        return False
    c, s = math.cos(azimuth), math.sin(azimuth)
    t = (_hollow(fin) - q[0] * c - q[1] * s) / (d[0] * c + d[1] * s)
    return _crosses(q, d, _plan(_slice(fin, round(height + t * climb)), azimuth))


def obstacle(crown: Crown, optics: Optics, u: float, v: float) -> str | None:
    """What stops the light of one pixel on its way out, or None."""
    got = optics.trace(u, v)
    if got is None:
        return "mirror"
    q, d = tuple(MM * x for x in got[0]), got[1]
    flat = math.hypot(d[0], d[1])
    if flat < 1e-9:
        return "deck" if d[2] > 0 else "neck"

    def height(radius: float) -> float:
        """Where the ray crosses a cylinder round the axis."""
        m = (q[0] * d[0] + q[1] * d[1]) / flat
        out = -m + math.sqrt(max(0.0, m * m - q[0] ** 2 - q[1] ** 2 + radius * radius))
        return q[2] + max(0.0, out) * d[2] / flat

    if any(height(r) < z for r, z in crown.lid):
        return "neck"
    if any(height(r) > z for r, z in crown.top):
        return "deck"
    return "fins" if any(_stops(fin, a, q[:2], d[:2], q[2], d[2]) for a, fin in crown.standing) else None


def light(crown: Crown, pan: float, el: float, grid: tuple[int, int] = (24, 14)) -> dict[str, float]:
    """Shares of the picture by what becomes of them: ``out``, ``mirror``, ``neck``, ``deck`` and ``fins``."""
    staff = crown.staff()
    optics, w, h = staff.at(aim(pan, el)), staff.proj.width, staff.proj.height
    got = {"out": 0, "mirror": 0, "neck": 0, "deck": 0, "fins": 0}
    for i in range(grid[0]):
        for j in range(grid[1]):
            got[obstacle(crown, optics, (i + 0.5) * w / grid[0], (j + 0.5) * h / grid[1]) or "out"] += 1
    return {k: n / (grid[0] * grid[1]) for k, n in got.items()}


def without_fins(crown: Crown, el: float, pans: Iterable[float] = (0.0, 30.0, 60.0, 90.0)) -> tuple[float, float]:
    """Average and worst share of the picture that mirror, neck and deck let through, over the picture's roll."""
    shares = []
    for p in pans:
        lost = light(replace(crown, fins=0), math.radians(p), math.radians(el))
        shares.append(lost["out"])
    return sum(shares) / len(shares), min(shares)


def swept(crown: Crown, els: Iterable[float] = tuple(range(-55, 56, 5))) -> dict[str, float]:
    """The room the glass needs: farthest from the pan axis, lowest and highest, over all tilts."""
    far = low = high = 0.0
    hl, hw, cut, s = 0.5 * crown.mirror_long, 0.5 * crown.mirror_wide, crown.corner, crown.mirror_shift
    corners = [(s + i * (hl - a), j * (hw - b)) for i in (-1, 1) for j in (-1, 1) for a, b in ((0, cut), (cut, 0))]
    for el in els:
        slope = math.radians(45.0 + 0.5 * el)  # of the glass, from level
        for x, y in corners:
            far = max(far, math.hypot(x * math.cos(slope), y))
            low, high = min(low, x * math.sin(slope)), max(high, x * math.sin(slope))
    return {"radius": far, "low": low, "high": high}


def k_mirror_fits(proj: Projector = Projector()) -> tuple[float, float]:
    """Could three mirrors, turning at half speed, undo the picture's roll before it reaches the mirror?

    For three mirrors in a row, each ``slope`` from the axis, returns the most that the picture may widen
    per unit of path, and how fast it does widen. The first must be larger. Path p reaches along the axis for
    p cos(2 slope), and the first and last mirror need half their own lengths of that each.
    """
    room = max(2.0 * math.tan(math.radians(a)) * math.cos(math.radians(2 * a)) for a in range(5, 45))
    corner = math.hypot(math.tan(0.5 * proj.fov_h), math.tan(0.5 * proj.fov_v))
    return room, 2.0 * corner


# --- does it hold still? -----------------------------------------------------------------------------------------

DECK = {  # kg, everything the fins carry, from the CAD model and docs/bom.csv
    "hub and deck": 0.243, "pan motor and encoder": 0.072, "thin bearing": 0.038, "tilt motor": 0.064,
    "yoke, mirror tray and their small parts": 0.065, "mirror": 0.033, "motor drivers": 0.020,
    "cables, posts and screws": 0.020,
}
SENSORS = 0.300  # kg, the most the deck is meant to carry on top
DECK_CAMERAS, COLLAR_CAMERA = 0.359, 0.230  # m, lens of a deck camera, and the tilt axis, above the collar's cameras
HEAD_FALLS = 6.7  # m/s, when the staff tips over: docs/LEGLESS_STAFF.md

@dataclass(frozen=True)
class Post:
    """One fin as a post, cut into slices. Newtons and millimetres."""

    fin: Fin
    slices: tuple[tuple[float, float, float, float, float], ...]  # middle, area, weak and strong moment, depth
    thin: float  # of a slice

    def bends(self, way: int) -> tuple[float, float, float]:
        """Three sums of 1/EI along it: plain, times the height, times its square. ``way`` is 0 weak, 1 strong."""
        e = self.fin.metal.stretch
        soft = [(z, self.thin / (e * (weak, strong)[way])) for z, _, weak, strong, _ in self.slices]
        return sum(s for _, s in soft), sum(z * s for z, s in soft), sum(z * z * s for z, s in soft)

    def guided(self, way: int) -> tuple[float, float]:
        """N/mm when one end moves sideways and neither turns; and the height at which it does not bend."""
        a, b, c = self.bends(way)
        return 1.0 / (c - b * b / a), b / a

    def squash(self) -> float:
        """N/mm along its own length."""
        return self.fin.metal.stretch / sum(self.thin / area for _, area, *_ in self.slices)

    def spin(self) -> float:
        """N mm per radian when one end turns about the post's own length."""
        third, shear = self.fin.thick**2 / 3.0, self.fin.metal.shear
        return 1.0 / sum(self.thin / (area * third * shear) for _, area, *_ in self.slices)

    def strain(self, way: int) -> float:
        """Share of yield in its worst slice for each mm that one end moves."""
        stiff, still = self.guided(way)
        return max(stiff * abs(z - still) * 0.5 * (self.fin.thick, deep)[way] / (weak, strong)[way]
                   for z, _, weak, strong, deep in self.slices) / self.fin.metal.yields


@lru_cache(maxsize=512)
def post(fin: Fin, slices: int = 60) -> Post:
    low, high = fin.ends
    thin = (high - low) / slices
    cut = []
    for k in range(slices):
        z = low + (k + 0.5) * thin
        here = fin.at(z)
        cut.append((z, *here.section(), here.deep))
    return Post(fin, tuple(cut), thin)


@dataclass(frozen=True)
class Frame:
    """The fins as posts, held rigidly at both ends, with a stiff deck on top. Newtons, millimetres, kilograms.

    Plastic does not hold them rigidly: ``cad.crown_grip`` works out what that costs.
    """

    crown: Crown = GEN1
    load: float = sum(DECK.values()) + SENSORS

    @property
    def reach(self) -> float:
        """Where the ends of a fin are held."""
        return 0.5 * (self.crown.fin.inner + self.crown.fin.outer)

    def sideways(self) -> float:
        """N/mm at the deck, pushed in the direction in which it gives most."""
        xx = yy = xy = 0.0
        for a, fin in self.crown.standing:
            across, along = (post(fin).guided(way)[0] for way in (0, 1))
            c, s = math.cos(a), math.sin(a)
            xx += along * c * c + across * s * s
            yy += along * s * s + across * c * c
            xy += (along - across) * c * s
        return 0.5 * (xx + yy) - math.hypot(0.5 * (xx - yy), xy)

    def twist(self) -> float:
        """N mm per radian about the staff. Here every fin bends the weak way: the price of pointing at the axis."""
        return sum(post(f).guided(0)[0] * self.reach**2 + post(f).spin() for _, f in self.crown.standing)

    def hertz(self) -> tuple[float, float]:
        """Lowest notes: deck swaying, deck twisting. The load is taken as a disc as wide as the deck."""
        turning = 0.5 * self.load * self.crown.top[-1][0] ** 2  # kg mm2
        sway, twist = self.sideways() * 1e3 / self.load, self.twist() * 1e3 / turning
        return math.sqrt(sway) / math.tau, math.sqrt(twist) / math.tau

    def push(self, force: float) -> tuple[float, float]:
        """A push on the deck: mm it moves, and share of yield in the worst fin."""
        move = force / self.sideways()
        return move, move * max(post(f).strain(way) for _, f in self.crown.standing for way in (0, 1))

    def pinch(self, force: float, fin: Fin | None = None) -> tuple[float, float]:
        """A sideways push on the middle of one fin: mm it gives, and share of yield in its worst place."""
        p = post(fin or self.crown.fin)
        spot, e = 0.5 * sum(p.fin.ends), p.fin.metal.stretch
        a, b, c = p.bends(0)
        # The bending is m + r z - force (z - spot) above the spot. Neither end turns or moves: two sums are zero.
        over = [(z, max(0.0, z - spot), p.thin / (e * weak)) for z, _, weak, _, _ in p.slices]
        one, two = force * sum(u * s for _, u, s in over), force * sum(z * u * s for z, u, s in over)
        r = (a * two - b * one) / (a * c - b * b)
        m = (one - b * r) / a
        moment = [(z, m + r * z - force * u, weak) for (z, u, _), (_, _, weak, _, _) in zip(over, p.slices)]
        gives = sum(x * (spot - z) * p.thin / (e * weak) for z, x, weak in moment if z < spot)
        worst = max(abs(x) * 0.5 * p.fin.thick / weak for _, x, weak in moment)
        return abs(gives), worst / p.fin.metal.yields

    def knock(self, speed: float) -> float:
        """Energy of the deck arriving at ``speed`` m/s over what the fins can spring back from."""
        limit = 1.0 / self.push(1.0)[1]  # N at the deck that brings the worst fin to yield
        return 0.5 * self.load * speed**2 / (0.5 * limit**2 / self.sideways() * 1e-3)

    def grab(self, fin: Fin | None = None) -> float:
        """The sideways push (N) on the middle of one fin that starts to bend it for good."""
        return 1.0 / self.pinch(1.0, fin)[1]

    def heat(self) -> float:
        """Watts that the fins carry down for each degree that the hub is warmer than the neck."""
        return sum(f.metal.conducts / sum(post(f).thin / area for _, area, *_ in post(f).slices)
                   for _, f in self.crown.standing)

    def fins_grams(self) -> float:
        """Their free lengths alone, without foot and tab."""
        return sum(1e3 * area * post(f).thin * f.metal.density for _, f in self.crown.standing
                   for _, area, *_ in post(f).slices)


# --- what goes up inside the crown ------------------------------------------------------------------------------------

@dataclass(frozen=True)
class Ribbon:
    """A flat cable on one face of a fin."""

    name: str
    carries: str
    ways: int = 22
    pitch: float = 0.5
    long: float = 500.0  # mm, as sold

    @property
    def wide(self) -> float:
        return (self.ways + 1) * self.pitch


WAY_AMPS = 0.5  # each conductor at 0.5 mm pitch
RIBBONS = (  # hardware/electrical/harness.py has every wire
    Ribbon("ribbon W", "battery voltage for both motors and their serial lines, a USB camera, "
           "a serial port for a sensor", 20, long=800.0),
    Ribbon("camera cable, if wanted", "one more camera, straight to the four-camera board in the collar"),
)
SUPPLY = {  # name -> (ways, volts, amps on average, most amps)
    "motors": (4, 11.6, LOADS_W["pan + tilt gimbal drives"] / 11.6, 2.0),
    "deck camera and sensor": (1, 5.0, (LOADS_W["beam-side camera (USB)"] + 0.3) / 5.0, 0.5),
}


def way_share(name: str) -> tuple[float, float]:
    """How much of what its ways may carry a supply on the fin takes: on average, and at most."""
    ways, _, usual, most = SUPPLY[name]
    return usual / (ways * WAY_AMPS), most / (ways * WAY_AMPS)


def as_stiff(crown: Crown = GEN1, **other) -> Crown:
    """The same crown with another kind of fin, thick enough to resist twisting as well. The cable's fin stays."""
    goal, low, high = Frame(crown).twist(), 0.5, 10.0
    for _ in range(30):
        thick = 0.5 * (low + high)
        new = replace(crown, fin=replace(crown.fin, **other, thick=thick))
        low, high = (thick, high) if Frame(new).twist() < goal else (low, thick)
    return new


def ribbons_fit(crown: Crown = GEN1) -> bool:
    return all(r.wide <= crown.cable.flat for r in RIBBONS) and len(RIBBONS) <= 2


BEAM = 0.8  # mm, how wide the scanner's beam is near the crown: docs/ARCHITECTURE.md, 2.2. By calculation


def bar(fin: Fin, off: float, wall: float = 3000.0, throw: float = GEN1.throw) -> dict[str, float]:
    """What makes the shadow of a fin ``off`` degrees beside the beam wide, in degrees and in cm on a wall.

    First its metal, if it had no depth. Then also what lies on its faces. Then all of it, seen a little from the side.
    """
    seen, middle = fin.slim, _hollow(fin)
    sheet = replace(seen, inner=middle - 0.5 * seen.thick, outer=middle + 0.5 * seen.thick)
    deg = [math.degrees(b - a) for f in (replace(sheet, cover=0.0), sheet, seen)
           for a, b in [shadow(f, math.radians(off), throw)]]
    return {"metal": deg[0], "covered": deg[1], "whole": deg[2], "cm": 0.1 * wall * math.radians(deg[2])}


# --- report ---------------------------------------------------------------------------------------------------

TILTS = (-50, -40, -30, -20, -10, 0, 10, 20, 30, 40)
CHOICES = ((3, 60.0), (4, 45.0), (5, 36.0), (6, 30.0))
SHEETS = ((1.5, STEEL), (1.88, STEEL), (2.0, STEEL), (2.5, STEEL), (2.0, ALUMINIUM), (3.0, ALUMINIUM))
WAISTS = (10.0, 8.0, 6.0, 4.0)


def aims(crown: Crown, keep: float = 0.9) -> tuple[int, int]:
    """Lowest and highest aim that let ``keep`` of the picture out, averaged over the roll."""
    good = [el for el in range(-60, 61) if without_fins(crown, el)[0] >= keep]
    return min(good), max(good)


def upright(pan: float, crown: Crown = GEN1) -> float:
    """Width in degrees of the largest upright 16:9 picture when the mirror has turned ``pan`` degrees."""
    return upright_window(Projector(), 0.0 if crown.turning else math.radians(pan))


def report(step: float = 1.0) -> dict:
    both = {"mirror only": GEN1, "projector turns too": replace(GEN1, turning=True)}
    frame = Frame()
    room, widens = k_mirror_fits()
    rods = {"knife, straight": as_stiff(shape="knife", waist=0.0), "knife, hollow": as_stiff(shape="knife"),
            "round, 6 deep all the way": as_stiff(inner=69.0, waist=0.0)}

    def one(crown: Crown) -> dict[str, float]:
        f, trip = Frame(crown), round_trip(crown, step)
        return {"lost": trip["lost"], "elsewhere": trip["elsewhere"], "worst": trip["elsewhere_worst"],
                "ahead_deg": bar(crown.fin, 0.0)["whole"], "aside_deg": bar(crown.fin, 40.0)["whole"],
                "thick_mm": crown.fin.thick, "sway_hz": f.hertz()[0], "twist_hz": f.hertz()[1], "grab_n": f.grab(),
                "grams": f.fins_grams()}

    both_metals = {f"{t:g} mm {m.name}": one(replace(GEN1, fin=replace(GEN1.fin, thick=t, metal=m),
                                                     cable=replace(GEN1.cable, thick=t, metal=m))) for t, m in SHEETS}
    return {
        "crown": {"fins": GEN1.fins, "throw_mm": GEN1.throw, "across_mm": 2 * GEN1.top[-1][0],
                  "swept_mm": swept(GEN1), "fin_length_mm": GEN1.fin_length},
        "bar": {name: {str(off): bar(fin, off) for off in (0, 20, 40)}
                for name, fin in (("straight", CABLE_FIN), ("hollow", GEN1.fin))},
        "waist": {"straight": one(STRAIGHT)} | {
            f"{w:g}": one(replace(GEN1, fin=replace(GEN1.fin, waist=w))) for w in WAISTS},
        "count": {str(n): round_trip(replace(GEN1, fins=n, first=first), step) for n, first in CHOICES},
        "free_each_side_deg": {str(w): free_each_side(GEN1, w) for w in (0, 90)},
        "fins_at_walls": {str(w): {str(el): light(GEN1, math.radians(w), math.radians(el))["fins"]
                                   for el in (-30, -20, -10, 0, 10, 20, 30)} for w in (0, 90)},
        "wider_crown": {str(across): round_trip(replace(GEN1, **{name: replace(
            fin, inner=0.5 * across - fin.deep, outer=0.5 * across) for name, fin in (("fin", GEN1.fin),
                                                                                       ("cable", GEN1.cable))}), step)
            ["lost"] for across in (150, 160, 180)},
        "as_stiff": {name: one(crown) for name, crown in rods.items()},
        "round_a_fin": {str(off): look_round(GEN1, math.radians(GEN1.first - off)) for off in (0, 5, 10, 20)},
        "aim": {name: {"limits_deg": aims(crown), "out": {str(el): without_fins(crown, el) for el in TILTS}}
                for name, crown in both.items()},
        "upright_deg": {str(p): upright(p) for p in (0, 15, 30, 45, 60, 75, 90)},
        "k_mirror": {"may_widen": room, "widens": widens},
        "sheet": both_metals,
        "frame": {"grab_n": frame.grab(), "load_kg": frame.load, "sensors_kg": SENSORS, "sway_hz": frame.hertz()[0],
                  "twist_hz": frame.hertz()[1], "push_100N": frame.push(100.0), "pinch_20N": frame.pinch(20.0),
                  "grab_cable_fin_n": frame.grab(GEN1.cable),
                  "fall": frame.knock(HEAD_FALLS), "fins_g": frame.fins_grams(), "heat_w_per_k": frame.heat(),
                  "heat_straight_w_per_k": Frame(STRAIGHT).heat()},
        "edge": {"beam_mm": BEAM, "blur_deg": math.degrees(BEAM / (GEN1.throw + _hollow(GEN1.fin)))},
        "ribbons": {"fit": ribbons_fit(), "wide_mm": max(c.wide for c in RIBBONS), "flat_mm": GEN1.cable.flat,
                    "way_share": {name: way_share(name) for name in SUPPLY}},
        "deck_cameras": {"baseline_mm": MM * DECK_CAMERAS, "depth_sigma_mm": {
            b: {str(z): 1e3 * depth_sigma(z, m) for z in (2, 3, 4)}
            for b, m in (("collar", COLLAR_CAMERA), ("deck", DECK_CAMERAS))}},
    }
