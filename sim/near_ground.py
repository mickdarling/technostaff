"""The floor round the staff's own foot: how near the open crown can light it, and what it takes to get nearer.

The projector stands under the mirror, so its own neck hides the floor. A second, fixed mirror on the yoke
gets past it: the beam goes up, meets that mirror from below, and comes down outside the neck. This module
says what today's crown reaches, what the second mirror adds, how the picture looks down there, and what it
means for eyes near the floor. See docs/NEAR_GROUND.md.

Lengths are millimetres and the origin is the mirror's tilt axis, as in ``open_crown``; places on the floor
are metres from the staff's axis. ``el`` is where the first mirror sends the beam. With the second mirror it
is above level even though the light ends on the floor.
"""

from __future__ import annotations

import math
from collections.abc import Iterable, Iterator
from concurrent.futures import ProcessPoolExecutor
from dataclasses import dataclass, replace
from functools import lru_cache

from . import eyesafety
from .interlock import SafetyConfig, Zone
from .open_crown import GEN1, MM, Crown, Fin
from .staff import Optics, aim
from .trades import spot_diameter, wall_lux
from .vec import Vec, sub

HEIGHT = 1650.0  # tilt axis above the floor
DOWN, UP = -55.0, 55.0  # today's stops, degrees of beam

# What stands under the crown, as (radius, top, bottom). Below the lid everything is round.
NECK_FOOT, COLLAR_FOOT = -210.0, -342.0
COLLAR, SHAFT = 38.0, 25.4
HAND = (60.0, -393.0, -493.0)  # a fist round the middle of the grip, 1.207 m up. Taken: 35 mm of fingers
DOCK, DOCK_TOP = 0.140, 15.9 - HEIGHT  # the dock's plate: its radius in m, and how high it stands

# A fin's foot and the two ears that hold it, seen from the staff: out from the axis, aside, up. The upright
# above the foot comes from the crown itself. tests/test_cad_near_ground.py holds them to the drawn parts.
FOOT = (((43.5, -1.0, -115.0), (61.0, 1.0, -55.0)), ((60.0, -1.0, -107.0), (75.0, 1.0, -62.0)))
EARS = (((42.0, 1.05, -121.0), (51.0, 7.05, -81.0)), ((42.0, -7.05, -121.0), (51.0, -1.05, -59.0)))
UPRIGHT = -62.0  # lower end of the part above the foot, which may be hollow

# The ribs that cool the projector stand all round the neck, flush with the fins. Four of them stand under fins.
RIBS, RIB_T, RIB_OUT = 16, 1.6, 75.0
RIB_TOP, RIB_KNEE, RIB_LOW = -52.0, -85.0, -178.0  # heights: at the rim, where a rib is deepest, and where it ends
RIB_SWELL = 1.5
UNDER_A_FIN = -116.0  # the top of a rib that has a fin above it


# --- the second mirror ---------------------------------------------------------------------------------------

@dataclass(frozen=True)
class Downcast:
    """A flat mirror that hangs from the yoke with its face down. It turns with the yoke and does not tilt.

    Its plane passes ``gap`` from the tilt axis, just outside the circle that the first mirror sweeps, and its outer
    edge is the lower one. The glass is a plain rectangle on a black plate that stands out a little all round.
    """

    tilt: float = 12.0  # degrees from level
    gap: float = 58.4
    inner: float = 14.0  # of the glass, out from the staff's axis
    outer: float = 49.0
    half: float = 28.0  # half its width, along the tilt axis
    plate: float = 1.0  # how far the plate stands out past the glass
    top: float = 70.0  # the new upper stop, degrees of beam. Today's is 55
    low: float = -65.0  # and the new lower one. Today's is -55
    shine: float = 0.90  # of visible light, protected aluminium: sim.turret

    @property
    def length(self) -> float:
        """Of the glass, along its slope."""
        return (self.outer - self.inner) / math.cos(math.radians(self.tilt))

    @property
    def facing(self) -> Vec:
        t = math.radians(self.tilt)
        return -math.sin(t), 0.0, -math.cos(t)

    def height(self, out: float) -> float:
        """Of its face, ``out`` from the axis."""
        t = math.radians(self.tilt)
        return (self.gap - out * math.sin(t)) / math.cos(t)

    def after(self, first: Optics, pan: float) -> Optics:
        """The same projector once more, seen in this mirror as well.

        To the second mirror the light seems to come from the projector's image in the first one. So this is an
        ordinary ``Optics`` whose projector is that image, and everything that works for one mirror works for two.
        """
        c, s = math.cos(pan), math.sin(pan)
        t, mid = math.radians(self.tilt), 0.5 * (self.inner + self.outer)

        def turn(v: Vec) -> Vec:
            return v[0] * c - v[1] * s, v[0] * s + v[1] * c, v[2]

        return Optics(
            proj=first.proj, origin=first.v_origin, axes=first.v_axes, normal=turn(self.facing),
            mirror_point=turn((mid / MM, 0.0, self.height(mid) / MM)),
            mirror_long=turn((math.cos(t), 0.0, -math.sin(t))), mirror_wide=(-s, c, 0.0),
            half_len=0.5 * self.length / MM, half_wid=self.half / MM, shift=0.0)


SECOND = Downcast()


@dataclass(frozen=True)
class Setting:
    """The mirror at rest: where it points, and the projector's image in one mirror or in two."""

    crown: Crown
    pan: float  # radians
    el: float
    first: Optics
    second: Optics | None

    @property
    def last(self) -> Optics:
        return self.second or self.first


@lru_cache(maxsize=4096)
def setting(crown: Crown, second: Downcast | None, pan_deg: float, el_deg: float) -> Setting:
    pan, el = math.radians(pan_deg), math.radians(el_deg)
    # ``Crown.staff`` takes the collar away by giving it a radius below zero. To light that climbs steeply it is
    # still there, as a drum 2 m across. Everything that can be in the way is in ``below`` and ``_up`` here.
    first = replace(crown.staff().at(aim(pan, el)), occluders=())
    return Setting(crown, pan, el, first, second.after(first, pan) if second else None)


# --- the way down ------------------------------------------------------------------------------------------------

def rims(crown: Crown, hand: bool = False) -> tuple[tuple[float, float, float], ...]:
    """Everything round that stands below the mirror, as (radius, top, bottom)."""
    lid = [(r, z, z - 1.0) for r, z in crown.lid[:-1]]
    (r, z), *_ = crown.lid[::-1]
    out = [*lid, (r, z, NECK_FOOT), (COLLAR, NECK_FOOT, COLLAR_FOOT), (SHAFT, COLLAR_FOOT, -HEIGHT)]
    return (*out, HAND) if hand else tuple(out)


def _in_box(q: Vec, d: Vec, low: Vec, high: Vec) -> tuple[float, float] | None:
    """The stretch of a ray that lies in a box, as lengths along ``d``."""
    near, far = 0.0, math.inf
    for i in range(3):
        if abs(d[i]) < 1e-12:
            if not low[i] <= q[i] <= high[i]:
                return None
            continue
        a, b = (low[i] - q[i]) / d[i], (high[i] - q[i]) / d[i]
        near, far = max(near, min(a, b)), min(far, max(a, b))
        if near >= far:
            return None
    return near, far


def _meets(ring: tuple[float, float, float], q: Vec, d: Vec) -> bool:
    """Does light that falls from ``q`` along ``d`` meet something round, ``(radius, top, bottom)``?"""
    radius, top, bottom = ring
    start, end = max(0.0, (top - q[2]) / d[2]), (bottom - q[2]) / d[2]
    if end <= 0.0:
        return False
    flat = d[0] * d[0] + d[1] * d[1]
    closest = -(q[0] * d[0] + q[1] * d[1]) / flat if flat > 1e-15 else 0.0
    t = min(max(closest, start), end)
    return math.hypot(q[0] + t * d[0], q[1] + t * d[1]) < radius


def _meets_upright(fin: Fin, top: float, q: Vec, d: Vec) -> bool:
    """Does falling light meet a fin above its foot? The fin lies along x. Its inner edge may be hollow."""
    thick = 0.5 * fin.thick + fin.cover
    inside = _in_box(q, d, (fin.inner, -thick, UPRIGHT), (fin.outer, thick, top))
    if inside is None or not fin.waist:
        return inside is not None
    # The hollow edge bends one way only, so a straight ray is deepest in the metal at one end of its stretch, or where
    # the hollow ends.
    near, far = inside
    turns = [t for t in ((z - q[2]) / d[2] for z in fin.ends) if near < t < far]
    return any(q[0] + t * d[0] > fin.outer - fin.depth(q[2] + t * d[2]) for t in (near, far, *turns))


def rib_edge(z: float) -> float:
    """How far out a rib stands at a height."""
    root = GEN1.lid[-1][0]
    if z > RIB_KNEE:
        return root + RIB_TOP - z
    return root + (RIB_OUT - root) * max(0.0, (z - RIB_LOW) / (RIB_KNEE - RIB_LOW)) ** RIB_SWELL


def _meets_ribs(crown: Crown, q: Vec, d: Vec) -> bool:
    """Does falling light meet a rib? They are thin, so it is enough to look at a few places while it is inside one."""
    for k in range(RIBS):
        a = math.radians(crown.first + 360.0 * k / RIBS)
        c, s = math.cos(a), math.sin(a)
        p, w = (q[0] * c + q[1] * s, q[1] * c - q[0] * s, q[2]), (d[0] * c + d[1] * s, d[1] * c - d[0] * s, d[2])
        top = UNDER_A_FIN if k * crown.fins % RIBS == 0 else RIB_TOP
        inside = _in_box(p, w, (GEN1.lid[-1][0], -0.5 * RIB_T, RIB_LOW), (RIB_OUT, 0.5 * RIB_T, top))
        if inside and any(p[0] + t * w[0] < rib_edge(p[2] + t * w[2])
                          for t in (inside[0] + 0.125 * i * (inside[1] - inside[0]) for i in range(9))):
            return True
    return False


def _meets_fin(crown: Crown, q: Vec, d: Vec) -> bool:
    for a, fin in crown.standing:
        c, s = math.cos(a), math.sin(a)
        if d[0] * c + d[1] * s < 0.0 and q[0] * c + q[1] * s < 0.0:
            continue  # on the other side of the staff
        p, w = (q[0] * c + q[1] * s, q[1] * c - q[0] * s, q[2]), (d[0] * c + d[1] * s, d[1] * c - d[0] * s, d[2])
        if _meets_upright(fin, crown.top[-1][1], p, w) or any(_in_box(p, w, *box) for box in (*FOOT, *EARS)):
            return True
    return False


def below(crown: Crown, q: Vec, d: Vec, hand: bool = False) -> str | None:
    """What stops light that leaves a mirror at ``q`` (mm) along ``d`` on its way to the floor, or None."""
    if d[2] > -1e-9:
        return "level"
    for ring in rims(crown, hand):
        if _meets(ring, q, d):
            return "hand" if ring == HAND else "neck" if ring[1] > COLLAR_FOOT else "shaft"
    if not crown.fins:  # a bare crown has neither
        return None
    return "fins" if _meets_fin(crown, q, d) else "ribs" if _meets_ribs(crown, q, d) else None


def _up(at: Setting, q: Vec, d: Vec) -> bool:
    """Does light that missed the second mirror leave the crown, under the hub?"""
    flat = math.hypot(d[0], d[1])
    if flat < 1e-9:
        return False
    m = (q[0] * d[0] + q[1] * d[1]) / flat
    for r, z in at.crown.top:
        out = max(0.0, -m + math.sqrt(max(0.0, m * m - q[0] ** 2 - q[1] ** 2 + r * r)))
        if q[2] + out * d[2] / flat > z:
            return False
    return True


def _on_plate(second: Downcast, pan: float, q: Vec, d: Vec) -> bool:
    """Does light from ``q`` along ``d`` meet the second mirror, or the plate that carries it?"""
    c, s = math.cos(pan), math.sin(pan)
    x0, z0, w0, w2 = q[0] * c + q[1] * s, q[2], d[0] * c + d[1] * s, d[2]
    n = second.facing
    closing = w0 * n[0] + w2 * n[2]
    if closing >= -1e-9:
        return False
    t = (-second.gap - x0 * n[0] - z0 * n[2]) / closing
    x, y = x0 + t * w0, q[1] * c - q[0] * s + t * (d[1] * c - d[0] * s)
    return (t > 0.0 and second.inner - second.plate <= x <= second.outer + second.plate
            and abs(y) <= second.half + second.plate)


def _mm(p: Vec) -> Vec:
    return MM * p[0], MM * p[1], MM * p[2]


def follow(at: Setting, u: float, v: float, second: Downcast | None = None, hand: bool = False,
           clear: bool = False) -> tuple[str, Vec, Vec]:
    """One pixel's light: what becomes of it, the last mirror it met (mm), and the way it leaves.

    "floor" is light on the floor. "up" is light that passed the second mirror by and goes up into the room.
    ``clear`` takes away everything under the crown.
    """
    def way(q: Vec, d: Vec) -> str:
        return ("floor" if d[2] < -1e-9 else "level") if clear else below(at.crown, q, d, hand) or "floor"

    nowhere = (0.0, 0.0, 0.0)
    got = at.first.trace(u, v)
    if got is None:
        return "mirror", nowhere, nowhere
    q, d = _mm(got[0]), got[1]
    if at.second is None:
        return way(q, d), q, d
    again = at.second.trace(u, v)
    if again is None:
        stopped = _on_plate(second or SECOND, at.pan, q, d) or not _up(at, q, d)
        return "black" if stopped else "up", q, d
    q, d = _mm(again[0]), again[1]
    return way(q, d), q, d


def lands(q: Vec, d: Vec) -> tuple[float, float]:
    """Where light from ``q`` (mm) along ``d`` meets the floor, in metres."""
    t = (-HEIGHT - q[2]) / d[2]
    return (q[0] + t * d[0]) / MM, (q[1] + t * d[1]) / MM


def pixel(at: Setting, x: float, y: float, hand: bool = False) -> tuple[float, float] | None:
    """The pixel that lights the floor at ``x``, ``y`` metres from the staff, or None if none can."""
    spot = (x, y, -HEIGHT / MM)
    seen = at.last.project(spot)
    if seen is None or not at.last.in_raster(seen[0], seen[1]):
        return None
    q = at.last.mirror_exit(spot)
    if q is None or (at.second is not None and at.first.mirror_exit(q) is None):
        return None
    return None if below(at.crown, _mm(q), sub(spot, q), hand) else (seen[0], seen[1])


IN_THE_WAY = {  # name -> (what it is, where the mirror points)
    "nothing but the mirror's own stop": ("none", 0.0),
    "neck and its lid": ("neck", 0.0), "camera collar": ("collar", 0.0), "bare shaft": ("shaft", 0.0),
    "hand on the grip": ("hand", 0.0), "dock's plate": ("dock", 0.0), "fin, straight ahead": ("fin", 45.0),
    "all of them, between two fins": ("all", 0.0), "all of them, over a fin": ("all", 45.0)}


def steepest(crown: Crown, second: Downcast | None, what: str, pan: float = 0.0, lowest: float = DOWN,
             step: int = 4) -> tuple[float, float]:
    """The steepest light straight ahead that gets past one obstacle, and where it meets the floor.

    Degrees below level, and metres from the axis. Only the picture's middle column counts, so this is the limit
    in the plane of a drawing. Light that leaves the mirror sideways comes down a little nearer.
    """
    rings = {"neck": rims(crown)[:-2], "collar": rims(crown)[-2:-1], "shaft": rims(crown)[-1:], "hand": (HAND,),
             "dock": ((MM * DOCK, DOCK_TOP, -HEIGHT - 1.0),), "fin": (), "none": (),
             "all": rims(crown, hand=True)}[what]
    found = (0.0, math.inf)
    for el in tilts(second, lowest):
        at = setting(crown, second, pan, el)
        proj = at.last.proj
        for v in range(step // 2, proj.height, step):
            fate, q, d = follow(at, 0.5 * proj.width, float(v), second, clear=True)
            if fate != "floor" or any(_meets(r, q, d) for r in rings):
                continue
            if what in ("fin", "all") and _meets_fin(crown, q, d):
                continue
            deg = math.degrees(math.atan2(-d[2], math.hypot(d[0], d[1])))
            out = math.hypot(*lands(q, d))
            if out < found[1]:
                found = deg, out
    return found


def at_height(limit: tuple[float, float], height: float) -> float:
    """Where the light of ``steepest`` lands, in metres, with the tilt axis ``height`` metres above the floor."""
    return limit[1] + (height - HEIGHT / MM) / math.tan(math.radians(limit[0]))


# --- how near, and how much ----------------------------------------------------------------------------------------

STRIP = 0.20  # m: the picture "begins" where a strip this wide is lit
STEP = 2  # degrees between the tilts tried
ASIDE = tuple(sorted(range(-40, 41, 5), key=abs))  # degrees the mirror may be turned away from a spot to light it


def tilts(second: Downcast | None, lowest: float = DOWN) -> Iterator[float]:
    """The tilts worth trying for the floor, steepest first."""
    if second:
        yield from (second.top - STEP * k for k in range(int((second.top - 16.0) / STEP) + 1))
    else:
        yield from (lowest + STEP * k for k in range(18))


@lru_cache(maxsize=8)
def without_fins(crown: Crown) -> Crown:
    return replace(crown, fins=0)


def faces(crown: Crown, pan: float) -> bool:
    """Can the mirror point there? Two lugs keep it from facing the fin that carries the cables."""
    low, high = crown.swing
    return (pan - low) % 360.0 <= high - low


def strip(crown: Crown, second: Downcast | None, room: float, far: float, wide: float = STRIP,
          lowest: float = DOWN) -> tuple[float, float] | None:
    """A position of the mirror, as (pan, el), that lights a strip on the floor from end to end, but for the fins.

    The strip lies ``far`` metres from the staff in the direction ``room`` (degrees) and is ``wide`` metres across.
    It is tried every centimetre. The mirror need not point straight at it: turned aside it reaches nearer, because
    the neck is round. A fin in front of it still draws a dark bar across it: see ``bar``.
    """
    bare = without_fins(crown)
    c, s = math.cos(math.radians(room)), math.sin(math.radians(room))
    half = round(50.0 * wide)
    spots = [(far * c - 0.01 * k * s, far * s + 0.01 * k * c) for k in sorted(range(-half, half + 1), key=abs)[::-1]]
    for aside in ASIDE:
        if not faces(crown, room + aside):
            continue
        for el in tilts(second, lowest):
            at = setting(bare, second, room + aside, el)
            if all(pixel(at, *spot) for spot in spots):
                return room + aside, el
    return None


def bar(crown: Crown, second: Downcast | None, far: float, room: float | None = None, wide: float = STRIP,
        lowest: float = DOWN) -> float:
    """Metres that stay dark, at best, of a strip right behind a fin, in one position of the mirror. To 2 mm.

    ``room`` is where the fin stands, in degrees. It is the first one, which is hollow, if nobody says so."""
    bare, room = without_fins(crown), crown.first if room is None else room
    c, s = math.cos(math.radians(room)), math.sin(math.radians(room))
    half = round(250.0 * wide)
    spots = [(far * c - 0.002 * k * s, far * s + 0.002 * k * c) for k in range(-half, half + 1)]
    least = math.inf
    for aside in ASIDE:
        if not faces(crown, room + aside):
            continue
        for el in tilts(second, lowest):
            open_, real = (setting(x, second, room + aside, el) for x in (bare, crown))
            if all(pixel(open_, *spot) for spot in spots[::5]):
                least = min(least, 0.002 * sum(pixel(real, *spot) is None for spot in spots))
    return least


def bar_beside(crown: Crown, second: Downcast, far: float, el: float) -> float:
    """Metres that a fin keeps dark, ``far`` metres out, while the mirror points midway between two fins. To 2 mm."""
    room = math.radians(crown.first)
    c, s = math.cos(room), math.sin(room)
    pan = crown.first - 180.0 / crown.fins
    open_, real = (setting(x, second, pan, el) for x in (without_fins(crown), crown))
    spots = [(far * c - 0.002 * k * s, far * s + 0.002 * k * c) for k in range(-60, 61)]
    return 0.002 * sum(pixel(real, *spot) is None for spot in spots if pixel(open_, *spot))


def striped(crown: Crown, second: Downcast | None, far: float, pan: float = 11.25) -> dict[str, float]:
    """What the neck's ribs do to a piece of picture ``far`` metres out, in one position of the mirror. To 1 mm.

    The share of its light that they stop, the widest dark stripe that one of them leaves and how far apart they are."""
    at = best(crown, second, far, pan)
    open_ = setting(without_fins(crown), second, pan, math.degrees(at.el))
    dark, lit, run, widest = 0, 0, 0, 0
    for k in range(round(-600.0 * far), round(600.0 * far) + 1):  # along an arc of 34 degrees to each side
        a = at.pan + 0.001 * k / far
        x, y = far * math.cos(a), far * math.sin(a)
        if pixel(open_, x, y) is None:
            continue
        q = at.last.mirror_exit((x, y, -HEIGHT / MM))
        assert q is not None
        lit += 1
        hit = _meets_ribs(crown, _mm(q), sub((x, y, -HEIGHT / MM), q))
        run = run + 1 if hit else 0
        dark, widest = dark + hit, max(widest, run)
    return {"share": dark / lit, "stripe_m": 0.001 * widest, "every_m": math.tau * far / RIBS}


def begins(crown: Crown, second: Downcast | None, room: float, lowest: float = DOWN, wide: float = STRIP) -> float:
    """The nearest floor with a strip of picture in the direction ``room``, in metres from the axis, to 5 mm."""
    far = 0.05
    while strip(crown, second, room, far, wide, lowest) is None:
        far += 0.04
        if far > 4.0:
            return math.inf
    far -= 0.035
    while strip(crown, second, room, far, wide, lowest) is None:
        far += 0.005
    return far


def first_light(crown: Crown, second: Downcast | None, pan: float, lowest: float = DOWN, hand: bool = False) -> float:
    """The nearest floor that a single ray reaches, in metres: a raster of rays, then finer ones round the best."""
    least = math.inf
    for el in tilts(second, lowest):
        at = setting(crown, second, pan, el)
        w, h = at.last.proj.width, at.last.proj.height

        def lit(u: float, v: float) -> float:
            if not (0.0 <= u < w and 0.0 <= v < h):
                return math.inf
            fate, q, d = follow(at, u, v, second, hand)
            return math.hypot(*lands(q, d)) if fate == "floor" else math.inf

        found, u, v = min((lit((i + 0.5) * w / 32, (j + 0.5) * h / 18), (i + 0.5) * w / 32, (j + 0.5) * h / 18)
                          for i in range(32) for j in range(18))
        if found > least + 0.08:
            continue
        cell = w / 32.0
        for _ in range(4):
            found, u, v = min((lit(u + cell * i / 4, v + cell * j / 4), u + cell * i / 4, v + cell * j / 4)
                              for i in range(-4, 5) for j in range(-4, 5))
            cell /= 3.0
        least = min(least, found)
    return least


def ends(crown: Crown, second: Downcast, room: float, start: float) -> float:
    """How far out the second mirror carries on from ``start`` without a break, in metres."""
    far = start
    for step in (0.02, 0.005):
        while strip(crown, second, room, far + step) is not None:
            far += step
    return far


def reach(crown: Crown, second: Downcast, room: float) -> dict[str, float]:
    """Metres of floor in one direction: where the second mirror begins and ends, and where the first takes over.

    ``hole_m`` is the dark ring between them if the lower stop stays where it is today. Below zero they overlap."""
    near = begins(crown, second, room)
    far = ends(crown, second, room, near)
    return {"from_m": near, "to_m": far, "first_from_m": begins(crown, None, room, second.low),
            "today_m": begins(crown, None, room), "hole_m": begins(crown, None, room) - far}


def spread(at: Setting, second: Downcast | None, grid: tuple[int, int] = (32, 18)) -> dict[str, float]:
    """Shares of the picture by what becomes of them, and the piece of floor that it covers, in metres."""
    w, h = at.last.proj.width, at.last.proj.height
    share: dict[str, float] = {}
    near, far, wide, low = math.inf, 0.0, 0.0, 90.0
    for i in range(grid[0]):
        for j in range(grid[1]):
            fate, q, d = follow(at, (i + 0.5) * w / grid[0], (j + 0.5) * h / grid[1], second)
            share[fate] = share.get(fate, 0.0) + 1.0 / (grid[0] * grid[1])
            if fate == "floor":
                x, y = lands(q, d)
                near, far = min(near, math.hypot(x, y)), max(far, math.hypot(x, y))
                wide = max(wide, abs(y * math.cos(at.pan) - x * math.sin(at.pan)))
                low = min(low, math.degrees(math.atan2(-d[2], math.hypot(d[0], d[1]))))
    return {"floor": share.get("floor", 0.0), "up": share.get("up", 0.0), "near_m": near, "far_m": far,
            "wide_m": 2.0 * wide, "least_steep_deg": low}


def around(crown: Crown, second: Downcast, far: float, step: float = 3.0) -> float:
    """Share of a ring on the floor, ``far`` metres from the staff, that some position of the mirror can light.

    Fins included: a spot behind one is lit from the side or not at all."""
    spots = [k * step for k in range(round(360.0 / step))]
    lit = 0
    for a in spots:
        x, y = far * math.cos(math.radians(a)), far * math.sin(math.radians(a))
        turns = (a + s * k for k in range(0, 56, 5) for s in (1, -1))
        lit += any(pixel(setting(crown, second, p, el), x, y) for p in turns if faces(crown, p)
                   for el in tilts(second))
    return lit / len(spots)


def whole_from(crown: Crown, second: Downcast) -> float:
    """From here out, in metres, no spot stays dark for good: another position fills the bar behind a fin."""
    far, good = 0.14, 0
    while good < 3:
        far += 0.01
        good = good + 1 if around(crown, second, far, 1.0) == 1.0 else 0
    return far - 0.02


def at_once(crown: Crown, second: Downcast, far: float, pan: float = 0.0) -> float:
    """Degrees of a ring on the floor that one position of the mirror lights, but for the fins' bars."""
    crown = without_fins(crown)
    best = 0
    for el in tilts(second):
        at = setting(crown, second, pan, el)
        k = 0
        while k < 90 and all(pixel(at, far * math.cos(a), far * math.sin(a))
                             for a in (math.radians(pan + k), math.radians(pan - k))):
            k += 1
        best = max(best, 2 * (k - 1))
    return float(best)


def ceiling(crown: Crown, second: Downcast | None, el: float, pans: Iterable[float] = (0.0, 30.0, 60.0, 90.0),
            grid: tuple[int, int] = (24, 14)) -> float:
    """Share of an ordinary picture that gets out of the crown at ``el``, without fins, averaged over the roll."""
    from .open_crown import obstacle

    bare, kept = replace(crown, fins=0), 0
    pans = tuple(pans)
    for pan in pans:
        first = setting(bare, None, pan, el).first
        for i in range(grid[0]):
            for j in range(grid[1]):
                u, v = (i + 0.5) * first.proj.width / grid[0], (j + 0.5) * first.proj.height / grid[1]
                if obstacle(bare, first, u, v) is None:
                    got = first.trace(u, v)
                    assert got is not None
                    kept += not (second and _on_plate(second, math.radians(pan), _mm(got[0]), got[1]))
    return kept / (len(pans) * grid[0] * grid[1])


def highest(crown: Crown, second: Downcast | None, keep: float = 0.9) -> int:
    """The highest aim, in whole degrees, that lets ``keep`` of an ordinary picture out."""
    low, high = 8, 40
    while high - low > 1:
        mid = (low + high) // 2
        low, high = (mid, high) if ceiling(crown, second, mid) >= keep else (low, mid)
    return low


# --- the picture on the floor ----------------------------------------------------------------------------------------

LOSS = SECOND.shine
SURFACES = {"wall, matt white": 0.75, "pale tile": 0.60, "oak": 0.30, "dark carpet": 0.08}  # reflected; taken


@dataclass(frozen=True)
class Look:
    """One spot of the picture, on the floor or on a wall."""

    path: float  # m the light has travelled since the scanner
    steep: float  # degrees between light and surface
    along: float  # mm from one pixel to the next, away from the staff
    across: float  # mm, sideways
    beam: float  # mm: the width of the light that draws it
    lux: float  # full white


def look(at: Setting, x: float, y: float, shine: float = 1.0) -> Look:
    """A spot on the floor. The size of a pixel comes from the exact projection, by a tenth of a millimetre."""
    o, spot = at.last, (x, y, -HEIGHT / MM)
    far = math.hypot(x, y)
    here = o.project(spot)
    assert here is not None
    size = []
    for way in ((x / far, y / far), (-y / far, x / far)):
        there = o.project((x + 1e-4 * way[0], y + 1e-4 * way[1], spot[2]))
        assert there is not None
        size.append(0.1 / math.hypot(there[0] - here[0], there[1] - here[1]))
    path = math.dist(o.v_origin, spot)
    steep = math.asin((o.v_origin[2] - spot[2]) / path)
    return Look(path, math.degrees(steep), size[0], size[1], MM * spot_diameter(path),
                shine * wall_lux(path) * math.sin(steep))


def best(crown: Crown, second: Downcast | None, far: float, pan: float = 0.0) -> Setting:
    """The position that puts ``far`` nearest to the middle of the lit part of the picture. Fins and ribs do not count:
    they only draw bars across it."""
    c, s = math.cos(math.radians(pan)), math.sin(math.radians(pan))
    found, most = None, -1.0
    for el in tilts(second):
        at = setting(without_fins(crown), second, pan, el)
        room = 0.0
        while room < 0.6 and pixel(at, (far + room) * c, (far + room) * s) and (
                far - room < 0.05 or pixel(at, (far - room) * c, (far - room) * s)):
            room += 0.02
        if room > most:
            found, most = setting(crown, second, pan, el), room
    assert found is not None
    return found


def wall(distance: float) -> Look:
    """The middle of a level picture on a wall, for comparison."""
    path = distance + GEN1.throw / MM
    pitch = MM * path / GEN1.staff().proj.fx
    return Look(path, 90.0, pitch, pitch, MM * spot_diameter(path), wall_lux(path))


def keystone(at: Setting, near: float, far: float) -> float:
    """How much wider the picture is at its far edge than at its near one, if it is not straightened."""
    c, s = math.cos(at.pan), math.sin(at.pan)
    return look(at, far * c, far * s).across / look(at, near * c, near * s).across


def floor_matrix(at: Setting) -> tuple[Vec, Vec, Vec]:
    """Floor to pixels: metres ``(x, y, 1)`` to homogeneous ``(u, v, 1)``. This is all that a shader needs.

    Two mirrors and a flat floor are still one plane seen from one point, so the picture is straightened as on a wall.
    """
    from .vec import Rigid

    rows = at.last.matrix(Rigid())
    z = -HEIGHT / MM
    a, b, c = ((r[0], r[1], r[2] * z + r[3]) for r in rows)
    return a, b, c


# --- eyes near the floor --------------------------------------------------------------------------------------------

FILTERED = eyesafety.RasterBeam(lumens=GEN1.staff().proj.output_lumens)
TOF = (1452.0 - HEIGHT, 38.0, 22.5)  # the distance sensors: height, distance from the axis, and how far down they see
RING = (1420.0 - HEIGHT, 35.0, 72.0)  # the collar's cameras
CLASS_1_LONG = 3.9e-4  # W through the pupil for any time over 10 s, visible, point source


def class_1_ratio(path: float, beam: eyesafety.RasterBeam = FILTERED) -> float:
    """Exposure over the Class 1 limit ``path`` metres from the scanner, for someone who keeps looking into it.

    One line and one frame have the same limits as in Class 2. In place of the blink, 100 s of staring: heat, and
    blue light. An estimate like ``eyesafety``, not a classification, which is made at 100 mm.
    """
    short = beam.ratios(path)
    return max(short["line"], short["frame"], beam.pupil_power(path) / CLASS_1_LONG, beam.blue_ratio(path))


def class_1_from(beam: eyesafety.RasterBeam = FILTERED) -> float:
    """The path, in metres, from which on the light stays within the Class 1 limit."""
    low, high = 0.1, 3.0
    for _ in range(40):
        mid = 0.5 * (low + high)
        low, high = (low, mid) if all(class_1_ratio(mid * 1.05**k, beam) <= 1.0 for k in range(40)) else (mid, high)
    return high


def nearest_eye(crown: Crown = GEN1, second: Downcast = SECOND) -> float:
    """Metres of path to the first place under the crown where light from the second mirror can meet an eye.

    Nobody gets an eye in between the fins. So it is where the light has passed their feet."""
    least = math.inf
    for el in range(40, int(second.top) + 1, 5):
        at = setting(crown, second, 0.0, el)
        proj = at.last.proj
        for i in range(0, 17):
            for j in range(0, 10):
                fate, q, d = follow(at, (i + 0.5) * proj.width / 17, (j + 0.5) * proj.height / 10, second)
                if fate == "floor":
                    down = (FOOT[0][0][2] - q[2]) / d[2]
                    m = q[0] * d[0] + q[1] * d[1]
                    flat = d[0] ** 2 + d[1] ** 2
                    aside = (-m + math.sqrt(m * m - flat * (q[0] ** 2 + q[1] ** 2 - crown.fin.outer**2))) / flat
                    out = min(down, aside)
                    here = tuple((q[k] + out * d[k]) / MM for k in range(3))
                    least = min(least, math.dist(at.last.v_origin, here))  # type: ignore[arg-type]
    return least


def sees_down_to(sensor: tuple[float, float, float], far: float) -> float:
    """Height above the floor, in metres, of the lowest thing that a sensor in the collar sees ``far`` metres out."""
    z, r, down = sensor
    return max(0.0, (HEIGHT + z - (MM * far - r) * math.tan(math.radians(down))) / MM)


def unseen_floor() -> float:
    """Nearer than this, in metres, the collar's cameras do not see the floor itself."""
    z, r, down = RING
    return (r + (HEIGHT + z) / math.tan(math.radians(down))) / MM


def lit_out_to(eye: float, steep: float) -> float:
    """The farthest from the staff, in metres, that light at least ``steep`` degrees down is found ``eye`` m up."""
    return (SECOND.outer + (HEIGHT + SECOND.height(SECOND.outer) - MM * eye) / math.tan(math.radians(steep))) / MM


def in_floor(zone: Zone, floor: float = 0.0) -> Zone:
    """The image of a dark zone in a shiny floor.

    Light that a floor throws up at a face would, without the floor, have gone on to this image. So a mask that also
    keeps clear of the images keeps mirrored light off the faces.
    """
    def under(p: Vec) -> Vec:
        return p[0], p[1], 2.0 * floor - p[2]

    return Zone(under(zone.near), under(zone.far), zone.radius)


def glare(far: float, eye: float = 1.60) -> dict[str, float]:
    """A perfect mirror on the floor ``far`` metres out: where its light is at eye level, and how strong."""
    at = best(GEN1, SECOND, far)
    spot = (far, 0.0, -HEIGHT / MM)
    o = at.last.v_origin
    share = (eye + 0.0) / (o[2] - spot[2])
    path = math.dist(o, spot) * (1.0 + share)
    return {"at_m": far + (far - o[0]) * share, "path_m": path, "class_1": class_1_ratio(path)}


# --- other ways to get there -----------------------------------------------------------------------------------------

def thicker(crown: Crown, more: float) -> Crown:
    """A neck that stands out ``more`` mm further all round and all the way down, as with cooling ribs."""
    r, z = crown.lid[-1]
    return replace(crown, lid=(*crown.lid[:-1], (r + more, z)))


CHAMFERED = replace(GEN1, lid=((15.5, -37.0), (33.0, -46.5), (38.0, -56.0), (42.0, -63.0)))


def cone_blur(out: float = 40.0, second: Downcast = SECOND, path: float = 1.75, beam: float = 0.9) -> float:
    """Width in mm of one pixel on the floor if the second mirror were a cone all round the staff.

    A cone is curved round the staff. Its radius of curvature there is out / sin(tilt), and a mirror so curved
    gathers the beam at half that radius over the cosine of the angle of incidence, here about 20 degrees.
    """
    gathers = out / math.sin(math.radians(second.tilt)) / (2.0 * math.cos(math.radians(20.0)))
    return beam * abs(MM * path - gathers) / gathers


def glass_index(nm: float) -> float:
    """Of N-BK7, by Schott's formula."""
    x = (1e-3 * nm) ** 2
    terms = ((1.03961212, 0.00600069867), (0.231792344, 0.0200179144), (1.01046945, 103.560653))
    return math.sqrt(1.0 + sum(b * x / (x - c) for b, c in terms))


def prism_split(bend: float = 33.0, path: float = 1.75) -> float:
    """Millimetres between red and blue on the floor if a wedge of glass did the bending, by the rule for thin ones."""
    red, green, blue = (glass_index(nm) for nm in (640.0, 520.0, 450.0))
    return MM * path * math.radians(bend) * (blue - red) / (green - 1.0)


def panes_outside(second: Downcast = SECOND) -> dict[str, float]:
    """Four fixed panes outside the fins in place of one that turns: how large, how heavy, how wide the crown gets."""
    start = GEN1.fin.outer + 3.0
    grows = (GEN1.throw + math.hypot(start, second.height(start))) / (
        GEN1.throw + math.hypot(second.inner, second.height(second.inner)))
    long = second.length * grows
    end = start + long * math.cos(math.radians(second.tilt))
    wide = 2.0 * (start + 0.5 * (end - start))  # a quarter of the way round, at the pane's middle
    return {"long_mm": long, "wide_mm": wide, "across_mm": 2.0 * end, "grams": 4 * long * wide * 2.0 * 2.51e-3}


WAYS = {  # name -> (crown, second mirror, lowest tilt)
    "Today's crown": (GEN1, None, DOWN),
    "Rim of the neck cut back": (CHAMFERED, None, DOWN),
    "Mirror tips to −65°": (GEN1, None, SECOND.low),
    "Both": (CHAMFERED, None, SECOND.low),
    "Second mirror on the yoke": (GEN1, SECOND, SECOND.low),
}
WALL_PANS = (0.0, 90.0)
# The picture rolls as the mirror turns, and repeats at 180. The last one is where the mirror cannot face.
ROOMS = (0.0, 15.0, 30.0, 45.0, 60.0, 75.0, 90.0, GEN1.stop)
BARS = (0.2, 0.3, 0.5, 0.8)
TILTED = (10.0, 11.0, 12.0, 13.0)
POSITIONS = (68.0, 64.0, 60.0, 56.0, 52.0, 48.0, 44.0)
SPOTS = (0.2, 0.3, 0.5, 0.8, 1.0)
HEIGHTS = (1.6, 1.65, 1.7, 1.8)  # m, tilt axis above the floor: on a box, in the hand, on a short shaft
BEAMS = (0.6, 0.8)  # mm, as the laser may turn out


def _ways() -> dict:
    return {name: {"first_light_m": min(first_light(c, s, p, low) for p in WALL_PANS),
                   "strip_m": {f"{p:g}": begins(c, s, p, low) for p in (0.0, 45.0, 90.0)}}
            for name, (c, s, low) in WAYS.items()}


def _floor() -> dict:
    spots = {}
    for far in SPOTS:
        at = best(GEN1, SECOND, far)
        spots[f"{far:g}"] = {**vars(look(at, far, 0.0, SECOND.shine)), "el": math.degrees(at.el)}
    today = best(GEN1, None, 2.0)
    return {
        "floor": spots, "floor_2m": {**vars(look(today, 2.0, 0.0)), "el": math.degrees(today.el)},
        "wall": {f"{z:g}": vars(wall(z)) for z in (3.0, 4.0)},
        "glow": {name: share * (wall(3.0).lux if name.startswith("wall") else spots["0.3"]["lux"]) / math.pi
                 for name, share in SURFACES.items()},
        "keystone": {"second mirror, 0.2 to 0.6 m": keystone(best(GEN1, SECOND, 0.3), 0.2, 0.6),
                     "today, 1.5 to 3 m": keystone(best(GEN1, None, 2.0), 1.5, 3.0)}}


def _by_height() -> dict:
    limits = {name: [steepest(GEN1, second, "all", pan) for pan in (0.0, 45.0)]
              for name, second in (("today", None), ("second", SECOND))}
    return {f"{h:g}": {name: max(at_height(x, h) for x in two) for name, two in limits.items()} for h in HEIGHTS}


def _eyes() -> dict:
    near = nearest_eye()
    # How high above the floor the light seems to start. The lowest such place is the nearest to an eye.
    start = HEIGHT / MM + min(setting(GEN1, SECOND, 0.0, el).last.v_origin[2] for el in tilts(SECOND))
    beams = {f"{d:g}": replace(FILTERED, beam_diameter=d * 1e-3) for d in BEAMS}
    return {
        "nearest_eye_m": near, "class_2_worst": {k: b.worst_ratio()[0] for k, b in beams.items()},
        "class_1_from_m": {k: class_1_from(b) for k, b in beams.items()},
        "class_1_at_nearest": {k: class_1_ratio(near, b) for k, b in beams.items()},
        # Straight under the second mirror, which is the nearest that an eye at this height can be.
        "class_1_at_eye": {f"{h:g}": max(class_1_ratio(start - h, b) for b in beams.values())
                           for h in (1.2, 0.8, 0.3)},
        "glare": {f"{far:g}": glare(far) for far in (0.2, 0.3, 0.5)}}


def _sensors() -> dict:
    return {"unseen_floor_m": unseen_floor(), "near_rule_m": SafetyConfig().near_field,
            "distance_sensors_see_m": {f"{r:g}": sees_down_to(TOF, r) for r in (0.3, 0.6)},
            "cameras_see_m": {f"{r:g}": sees_down_to(RING, r) for r in (0.2, 0.3, 0.4)}}


def _ceiling() -> dict:
    return {name: {"limit_deg": highest(GEN1, s), "out": {str(el): ceiling(GEN1, s, el) for el in (20, 30, 40)}}
            for name, s in (("today", None), ("second", SECOND))}


PIECES = {
    "second": lambda: {**vars(SECOND), "length": SECOND.length,
                       "glass_g": SECOND.length * 2 * SECOND.half * 2.0 * 2.51e-3},
    "limits": lambda: {name: {"today": steepest(GEN1, None, what, pan),
                              "second": steepest(GEN1, SECOND, what, pan)} for name, (what, pan) in IN_THE_WAY.items()},
    "reach": lambda: {f"{room:g}": reach(GEN1, SECOND, room) for room in ROOMS},
    "by_height": _by_height, "ways": _ways,
    "with_hand_m": lambda: max(first_light(GEN1, SECOND, p, hand=True) for p in WALL_PANS),
    "thick_neck_m": lambda: {f"{more:g}": max(begins(thicker(GEN1, more), SECOND, p) for p in (0.0, 45.0, 90.0))
                             for more in (5.0, 10.0)},
    "fins": lambda: {"bar_m": {f"{far:g}": bar(GEN1, SECOND, far) for far in BARS},
                     "bar_cables_m": {f"{far:g}": bar(GEN1, SECOND, far, GEN1.stop) for far in BARS},
                     "bar_beside_m": [bar_beside(GEN1, SECOND, 0.35, el) for el in (56.0, 60.0, 64.0)],
                     "whole_from_m": whole_from(GEN1, SECOND), "bar_today_m": bar(GEN1, None, 1.4)},
    "ribs": lambda: {"second": {f"{far:g}": striped(GEN1, SECOND, far) for far in BARS},
                     "today": {f"{far:g}": striped(GEN1, None, far) for far in (1.2, 1.5, 2.0)}},
    "by_tilt": lambda: {f"{t:g}": {"from_m": [begins(GEN1, x, p) for p in (0.0, 45.0, 90.0)],
                                   "to_m": min(ends(GEN1, x, p, 0.3) for p in (0.0, 45.0, 90.0))}
                        for t in TILTED for x in [replace(SECOND, tilt=t)]},
    "positions": lambda: {f"{el:g}": spread(setting(GEN1, SECOND, 0.0, el), SECOND) for el in POSITIONS},
    "ring_lit": lambda: {f"{far:g}": around(GEN1, SECOND, far, 5.0) for far in (0.2, 0.3, 0.5)},
    "ring_at_once_deg": lambda: {f"{far:g}": at_once(GEN1, SECOND, far) for far in (0.2, 0.3, 0.5, 1.0)},
    "ceiling": _ceiling, "picture": _floor, "eyes": _eyes, "sensors": _sensors,
    "others": lambda: {"cone_mm": cone_blur(), "prism_mm": prism_split(), "panes": panes_outside()},
}


def piece(name: str):
    return PIECES[name]()


def report(workers: int = 1) -> dict:
    """Every number in docs/NEAR_GROUND.md. The pieces do not depend on each other, so they can share the work."""
    if workers < 2:
        return {name: piece(name) for name in PIECES}
    with ProcessPoolExecutor(workers) as pool:
        return dict(zip(PIECES, pool.map(piece, PIECES)))
