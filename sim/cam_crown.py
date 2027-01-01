"""One crown for walls, ceiling and floor: a mirror on a cam, and a ring above the crown with mirrors on its underside.

The flashlight crown (``axial_flashlight``) sets its mirror back by 12 mm, so that it can stand beside the beam. That
costs light high on the walls. Here a cam moves the mirror while it tilts: to a good place for every aim, and out of
the beam at the end. Nothing else has to turn.

Outside the fins, above the light for the walls, lies a ring with four flat mirrors that look down. Light that the
first mirror sends up steeply comes down again outside the whole crown, at the staff's own foot. Each of the four is a
``near_ground.Downcast``, so what is known there about two mirrors in a row holds here as well. See docs/CAM_CROWN.md.

Lengths are millimetres from the staff's axis and the height of the open crown's tilt axis, as in ``open_crown``. Places
on the floor are metres. ``el`` is where the first mirror sends the beam, in degrees above level.
"""

from __future__ import annotations

import math
from collections.abc import Callable, Iterable, Iterator
from dataclasses import dataclass, field, replace
from functools import cached_property, lru_cache
from typing import Any

from . import near_ground as ng
from . import open_crown as oc
from .axial_flashlight import FLASH, SCANNER, FlashCrown, beside, half, lid_height, outline, straight
from .open_crown import GEN1, MM, Point
from .staff import Optics, aim
from .vec import Vec, sub

# --- the cam ----------------------------------------------------------------------------------------------------------


def facing(el: float) -> float:
    """Degrees above level that the glass faces when it sends the beam to ``el``. Below zero it faces down."""
    return 0.5 * (el - 90.0)


def aimed(normal: float) -> float:
    return 90.0 + 2.0 * normal


@dataclass(frozen=True)
class Cam:
    """How far the silvered face is behind the tilt axis, by the way that it faces.

    ``slopes`` are (degrees above level, mm per degree). Between two of them the slope changes evenly, so the curve is
    made of parabolas and nowhere bends more sharply than the roller can follow: see ``tightest``.
    """

    slopes: tuple[Point, ...] = (
        (-81.0, -0.35), (-73.0, -0.72), (-56.0, -0.72),  # steeply down: far back, to see past the neck
        (-34.0, 0.0), (-16.0, 0.0),  # level, up and at the ring: near the axis
        (-2.0, 0.536), (12.0, 0.0))  # out of the beam
    parked: float = 11.0  # mm, where the last of them stands. Beyond both ends the curve runs on level
    follower: float = 20.0  # the roller's middle behind the silvered face

    def slope(self, normal: float) -> float:
        """mm per degree that the mirror turns."""
        k = self.slopes
        if not k[0][0] <= normal < k[-1][0]:
            return 0.0
        (x0, m0), (x1, m1) = next((p, q) for p, q in zip(k, k[1:]) if p[0] <= normal < q[0])
        return m0 + (m1 - m0) * (normal - x0) / (x1 - x0)

    def back(self, normal: float) -> float:
        y = self.parked
        for (x0, m0), (x1, m1) in zip(self.slopes, self.slopes[1:]):
            start = min(max(normal, x0), x1)
            y -= 0.5 * (m0 + (m1 - m0) * (start - x0) / (x1 - x0) + m1) * (x1 - start)
        return y

    def pressure(self, normal: float) -> float:
        """Degrees between the way that the slot pushes the roller and the way that the mirror slides."""
        return math.degrees(math.atan(abs(math.degrees(self.slope(normal))) / (self.back(normal) + self.follower)))

    def tightest(self) -> float:
        """mm: the smallest radius of the roller's path where it bends round the roller. It has to be well above the
        roller's own, 2.5, or the slot's edge has a corner that the roller jumps over."""
        least = math.inf
        for (x0, m0), (x1, m1) in zip(self.slopes, self.slopes[1:]):
            bend = math.degrees(math.degrees((m1 - m0) / (x1 - x0)))  # mm per radian twice
            for k in range(41):
                n = x0 + (x1 - x0) * k / 40
                r, s = self.back(n) + self.follower, math.degrees(m0 + (m1 - m0) * k / 40)
                curve = (r * r + 2.0 * s * s - r * bend) / (r * r + s * s) ** 1.5
                if curve < 0.0:
                    least = min(least, -1.0 / curve)
        return least


CAM = Cam()


def stroke(cam: Cam) -> float:
    backs = [cam.back(0.5 * k) for k in range(-162, 31)]
    return max(backs) - min(backs)


LOW, HIGH_UP, PARKED = -72.0, 64.0, 12.0  # lowest aim, highest aim at the ring, and the parked glass: degrees


# --- the ring ---------------------------------------------------------------------------------------------------------

# The pan motor stands in a bulge of the hub, 22 degrees from straight behind: beside the fin with the cables, where the
# mirror cannot look anyway. Direction in degrees, out from the axis, radius, and the height of its lower end.
BULGE = (202.0, 64.1, 22.8, 83.2)


@dataclass(frozen=True)
class TopRing:
    """Four flat mirrors, outside the fins: in front, behind and on both sides. They look down and a little inward, so
    their outer edge is the lower one. Where two of them meet stands a fin, which throws its shadow there anyway."""

    inner: float = 78.0  # of the glass, at the middle of a side
    outer: float = 98.0
    height: float = 94.0  # of its inner edge
    lean: float = 16.5  # degrees from level
    cut: float = 106.0  # the corners are cut round at this radius
    notch: float = 1.0  # mm of room round the motor's bulge. The rear mirror has a bite out of its inner edge there
    gap: float = 1.0  # between two mirrors
    rim: float = 1.5  # of the frame, round the glass
    sides: int = 4
    shine: float = 0.90

    @cached_property
    def side(self) -> ng.Downcast:
        """One of them, for the formulas of #88. Its corners still have to be cut: ``on_glass``."""
        t = math.radians(self.lean)
        return ng.Downcast(tilt=self.lean, gap=self.height * math.cos(t) + self.inner * math.sin(t), inner=self.inner,
                           outer=self.outer, half=self.outer * math.tan(math.pi / self.sides), plate=0.0)

    def after(self, first: Optics, k: int) -> Optics:
        return self.side.after(first, math.tau * k / self.sides)

    def height_at(self, out: float) -> float:
        return self.height - (out - self.inner) * math.tan(math.radians(self.lean))

    def _local(self, k: int, v: Vec) -> Vec:
        c, s = math.cos(math.tau * k / self.sides), math.sin(math.tau * k / self.sides)
        return v[0] * c + v[1] * s, v[1] * c - v[0] * s, v[2]

    def _inside(self, k: int, x: float, y: float) -> bool:
        a = math.radians(BULGE[0]) - math.tau * k / self.sides
        return (self.inner <= x <= self.outer and abs(y) <= x * math.tan(math.pi / self.sides) - 0.5 * self.gap
                and x * x + y * y <= self.cut**2
                and math.hypot(x - BULGE[1] * math.cos(a), y - BULGE[1] * math.sin(a)) >= BULGE[2] + self.notch)

    def on_glass(self, k: int, p: Vec) -> bool:
        return self._inside(k, *self._local(k, p)[:2])

    def frame(self) -> TopRing:
        """The same ring as an obstacle: with its frame, from the hub to the rim round the glass, and no gaps."""
        return replace(self, inner=75.0, outer=self.outer + self.rim, cut=self.cut + self.rim, gap=0.0,
                       height=self.height_at(75.0))

    def meets(self, q: Vec, d: Vec) -> tuple[int, Vec, Vec] | None:
        """The mirror that a ray from inside meets, where, and the way on."""
        t = math.radians(self.lean)
        nx, nz = -math.sin(t), -math.cos(t)
        for k in range(self.sides):
            (x, y, _), (u, v, w) = self._local(k, q), self._local(k, d)
            closing = u * nx + w * nz
            if u <= 0.0 or closing >= 0.0:
                continue
            far = ((self.inner - x) * nx + (self.height - q[2]) * nz) / closing
            if far > 0.0 and self._inside(k, x + far * u, y + far * v):
                a, b = u - 2.0 * closing * nx, w - 2.0 * closing * nz
                c, s = math.cos(math.tau * k / self.sides), math.sin(math.tau * k / self.sides)
                return k, (q[0] + far * d[0], q[1] + far * d[1], q[2] + far * d[2]), (a * c - v * s, a * s + v * c, b)
        return None

    @property
    def across(self) -> float:
        return 2.0 * (self.cut + self.rim)

    @property
    def glass_cm2(self) -> float:
        """Of all four together."""
        found = sum(self._inside(k, self.inner + 0.5 * i + 0.25, 0.5 * j + 0.25) for k in range(self.sides)
                    for i in range(round(2.0 * (self.outer - self.inner))) for j in range(-240, 240))
        return 0.25 * found / math.cos(math.radians(self.lean)) / 100.0


RING = TopRing()


# --- the crown --------------------------------------------------------------------------------------------------------

@dataclass(frozen=True)
class CamCrown(FlashCrown):
    """The flashlight crown with a mirror that slides, and a ring round its top."""

    mirror_wide: float = 52.0  # 8 mm less than the open crown's: room for a ball slide on either side
    cam: Cam = CAM
    ring: TopRing | None = field(default=RING)

    def posed(self, el: float) -> FlashCrown:
        """The flashlight crown that has its mirror just where this one has it at ``el``. That is all the correction
        that the picture needs: the projector's image moves with the mirror, and the formulas stay the same."""
        kept: dict[str, Any] = {f: getattr(self, f) for f in FlashCrown.__dataclass_fields__}
        return FlashCrown(**kept | {"back": self.cam.back(facing(el))})


CROWN = CamCrown()


@lru_cache(maxsize=256)
def _posed(crown: CamCrown, el: float, fins: bool) -> FlashCrown:
    return crown.posed(el) if fins else replace(crown.posed(el), fins=0)


@lru_cache(maxsize=8192)
def optics(crown: CamCrown, pan: float, el: float) -> Optics:
    """Degrees. The projector's image in the mirror as it stands."""
    return replace(_posed(crown, el, True).staff().at(aim(math.radians(pan), math.radians(el))), occluders=())


PANS = (0.0, 30.0, 60.0, 90.0)


def wall_light(crown: CamCrown, el: float, pans: Iterable[float] = PANS, grid: tuple[int, int] = (40, 23)) -> float:
    """Share of the picture that gets out at ``el``, without fins, averaged over the roll."""
    bare, pans, kept = _posed(crown, el, False), tuple(pans), 0
    frame = crown.ring.frame() if crown.ring else None
    for pan in pans:
        at = optics(crown, pan, el)
        for i in range(grid[0]):
            for j in range(grid[1]):
                u, v = (i + 0.5) * at.proj.width / grid[0], (j + 0.5) * at.proj.height / grid[1]
                if oc.obstacle(bare, at, u, v) is None:
                    got = at.trace(u, v)
                    assert got is not None
                    kept += frame is None or frame.meets(ng._mm(got[0]), got[1]) is None
    return kept / (len(pans) * grid[0] * grid[1])


def highest(light: Callable[[float], float], keep: float = 0.9) -> int:
    """The highest aim, in whole degrees, that lets ``keep`` of an ordinary picture out."""
    el = 8
    while el < 45 and light(el + 1) >= keep:
        el += 1
    return el


# --- the floor --------------------------------------------------------------------------------------------------------

def passes(crown: CamCrown, q: Vec, d: Vec, fins: bool = True) -> str | None:
    """What stops light between the first mirror and the ring, or None: yoke and hub, the motor's bulge, or a fin."""
    flat = math.hypot(d[0], d[1])
    m = (q[0] * d[0] + q[1] * d[1]) / flat
    for r, z in crown.top:
        out = -m + math.sqrt(max(0.0, m * m - q[0] ** 2 - q[1] ** 2 + r * r))
        if q[2] + max(0.0, out) * d[2] / flat > z:
            return "hub"
    a, r, wide, low = BULGE
    x, y = q[0] - r * math.cos(math.radians(a)), q[1] - r * math.sin(math.radians(a))
    m = (x * d[0] + y * d[1]) / flat
    inside = m * m - x * x - y * y + wide * wide
    if inside > 0.0 and -m + math.sqrt(inside) > 0.0 and q[2] + (-m + math.sqrt(inside)) * d[2] / flat > low:
        return "motor"
    if fins and any(oc._stops(fin, a, q[:2], d[:2], q[2], d[2]) for a, fin in crown.standing):
        return "fins"
    return None


def follow(crown: CamCrown, at: Optics, u: float, v: float, fins: bool = True) -> tuple[str, int, tuple[float, float]]:
    """One pixel's light, with the first mirror aimed up at the ring: what becomes of it, by which mirror of the ring,
    and where on the floor, in metres."""
    nowhere = (0.0, 0.0)
    got = at.trace(u, v)
    if got is None or crown.ring is None:
        return "mirror", -1, nowhere
    q, d = ng._mm(got[0]), got[1]
    if d[2] <= 0.0 or math.hypot(d[0], d[1]) < 1e-9:
        return "level", -1, nowhere
    stopped = passes(crown, q, d, fins)
    if stopped:
        return stopped, -1, nowhere
    hit = crown.ring.meets(q, d)
    if hit is None:
        return "frame" if crown.ring.frame().meets(q, d) else "up", -1, nowhere
    k, p, w = hit
    if w[2] >= -1e-6:
        return "level", k, nowhere
    if ng._meets(BODY, p, w):
        return "crown", k, nowhere
    return "floor", k, ng.lands(p, w)


BODY = (ng.RIB_OUT, GEN1.top[-1][1], ng.COLLAR_FOOT)  # crown and neck as one drum: light from outside keeps clear of it


def over_the_ring(crown: CamCrown, pan: float, el: float, x: float, y: float, fins: bool = True) -> Vec | None:
    """The pixel, and which mirror of the ring brings it to the floor at ``x``, ``y`` metres, as (u, v, side)."""
    assert crown.ring is not None
    at, spot = optics(crown, pan, el), (x, y, -ng.HEIGHT / MM)
    for k in range(crown.ring.sides):
        last = crown.ring.after(at, k)
        seen = last.project(spot)
        if seen is None or not last.in_raster(seen[0], seen[1]):
            continue
        p = last.mirror_exit(spot)
        if p is None or not crown.ring.on_glass(k, ng._mm(p)):
            continue
        q = at.mirror_exit(p)
        if q is None or passes(crown, ng._mm(q), sub(p, q), fins) or ng._meets(BODY, ng._mm(p), sub(spot, p)):
            continue
        return seen[0], seen[1], float(k)
    return None


def straight_down(crown: CamCrown, pan: float, el: float, x: float, y: float, fins: bool = True) -> Vec | None:
    """The pixel that lights the floor there without the ring."""
    seen = ng.pixel(ng.setting(_posed(crown, el, fins), None, pan, el), x, y)
    return (*seen, -1.0) if seen else None


STEP = 2
RING_TILTS = tuple(float(e) for e in range(round(HIGH_UP), 31, -STEP))
DOWN_TILTS = tuple(LOW + STEP * k for k in range(20))


def strip(crown: CamCrown, room: float, far: float, ring: bool, wide: float = ng.STRIP) -> tuple[float, float] | None:
    """A position of the mirror, as (pan, el), that lights a strip on the floor from end to end, but for the fins: the
    same test as ``near_ground.strip``."""
    lit = over_the_ring if ring else straight_down
    c, s = math.cos(math.radians(room)), math.sin(math.radians(room))
    n = round(50.0 * wide)
    spots = [(far * c - 0.01 * k * s, far * s + 0.01 * k * c) for k in sorted(range(-n, n + 1), key=abs)[::-1]]
    for aside in ng.ASIDE:
        if not ng.faces(crown, room + aside):
            continue
        for el in RING_TILTS if ring else DOWN_TILTS:
            if all(lit(crown, room + aside, el, *spot, False) for spot in spots):
                return room + aside, el
    return None


def _first(lit: Callable[[float], bool], start: float, last: float) -> float:
    """The nearest place that is lit, to 5 mm."""
    far = start
    while not lit(far):
        far += 0.04
        if far > last:
            return math.inf
    far -= 0.035
    while not lit(far):
        far += 0.005
    return far


def reach(crown: CamCrown, room: float) -> dict[str, float]:
    """Metres of floor in the direction ``room``: where the ring's light begins and ends, where the direct light begins,
    and the dark hole between them. Below zero they overlap."""
    near = _first(lambda far: strip(crown, room, far, True) is not None, 0.05, 2.0)
    far = near
    for step in (0.02, 0.005):
        while strip(crown, room, far + step, True) is not None:
            far += step
    first = _first(lambda far: strip(crown, room, far, False) is not None, 0.5, 3.0)
    return {"from_m": near, "to_m": far, "first_from_m": first, "hole_m": first - far}


def around(crown: CamCrown, far: float, step: float = 5.0) -> dict[str, float]:
    """Share of a circle on the floor, ``far`` metres from the staff, that some position of the mirror can light, past
    the fins and everything else: by the ring, without it, and by either."""
    spots = [k * step for k in range(round(360.0 / step))]
    found = {"ring": 0, "direct": 0, "either": 0}
    for a in spots:
        x, y = far * math.cos(math.radians(a)), far * math.sin(math.radians(a))
        pans = [p for k in range(0, 56, 5) for p in ((a + k, a - k) if k else (a,)) if ng.faces(crown, p)]
        ring = any(over_the_ring(crown, p, el, x, y) for p in pans for el in RING_TILTS)
        direct = any(straight_down(crown, p, el, x, y) for p in pans for el in DOWN_TILTS)
        found["ring"] += ring
        found["direct"] += direct
        found["either"] += ring or direct
    return {k: v / len(spots) for k, v in found.items()}


def fins_take(crown: CamCrown, grid: tuple[int, int] = (40, 23)) -> dict[str, float]:
    """Of the light that would reach the floor over the ring: the share that the fins stop, in the worst position of
    the mirror that puts a twentieth of the picture there. Their shadows fall where two mirrors of the ring meet."""
    worst = {"share": 0.0, "pan": 0.0, "el": 0.0}
    for pan in (float(p) for p in range(0, 360, 15) if ng.faces(crown, p)):
        for el in RING_TILTS[::2]:
            at, lit, lost = optics(crown, pan, el), 0, 0
            for i in range(grid[0]):
                for j in range(grid[1]):
                    u, v = (i + 0.5) * at.proj.width / grid[0], (j + 0.5) * at.proj.height / grid[1]
                    if follow(crown, at, u, v, False)[0] == "floor":
                        lit += 1
                        lost += follow(crown, at, u, v)[0] != "floor"
            if lit >= 0.05 * grid[0] * grid[1] and lost / lit > worst["share"]:
                worst = {"share": lost / lit, "pan": pan, "el": el}
    return worst


CELL = 0.02  # m


def _rectangle(cells: set[tuple[int, int]]) -> dict[str, float]:
    """The largest rectangle of lit squares: metres out from the staff, and its width."""
    found = {"m2": 0.0, "near_m": 0.0, "far_m": 0.0, "wide_m": 0.0}
    if not cells:
        return found
    rows: dict[int, set[int]] = {}
    for x, y in cells:
        rows.setdefault(x, set()).add(y)
    for first in rows:
        common, last = rows[first], first
        while common:
            run = 0
            for y in range(min(common), max(common) + 2):
                if y in common:
                    run += 1
                    continue
                area = (last - first + 1) * run * CELL**2
                if area > found["m2"]:
                    found = {"m2": area, "near_m": first * CELL, "far_m": (last + 1) * CELL, "wide_m": run * CELL}
                run = 0
            last += 1
            common = common & rows.get(last, set())
    return found


def in_one_piece(spot: Callable[[float, float], tuple[float, float] | None], proj, pan: float,
                 grid: tuple[int, int] = (200, 112)) -> dict[str, float]:
    """The largest upright rectangle on the floor that one position lights without a break, seen along ``pan``."""
    c, s = math.cos(math.radians(pan)), math.sin(math.radians(pan))
    cells, kept = set(), 0
    for i in range(grid[0]):
        for j in range(grid[1]):
            xy = spot((i + 0.5) * proj.width / grid[0], (j + 0.5) * proj.height / grid[1])
            if xy:
                kept += 1
                cells.add((math.floor((xy[0] * c + xy[1] * s) / CELL), math.floor((xy[1] * c - xy[0] * s) / CELL)))
    return _rectangle(cells) | {"share": kept / (grid[0] * grid[1])}


def piece(crown: CamCrown, pan: float, el: float, fins: bool = True) -> dict[str, float]:
    at = optics(crown, pan, el)

    def spot(u: float, v: float) -> tuple[float, float] | None:
        fate, _, xy = follow(crown, at, u, v, fins)
        return xy if fate == "floor" else None

    return in_one_piece(spot, at.proj, pan)


def piece_88(pan: float, el: float, fins: bool = True) -> dict[str, float]:
    """The same for the mirror of #88, in the open crown."""
    at = ng.setting(GEN1 if fins else ng.without_fins(GEN1), ng.SECOND, pan, el)

    def spot(u: float, v: float) -> tuple[float, float] | None:
        fate, q, d = ng.follow(at, u, v, ng.SECOND)
        return ng.lands(q, d) if fate == "floor" else None

    return in_one_piece(spot, at.last.proj, pan)


def tilts() -> Iterator[float]:
    """Every tilt worth a look, in the glass's own degrees: from the lowest aim, over the top, to the parked place."""
    yield from (facing(LOW) + 0.5 * k for k in range(round(2.0 * (PARKED + 2.0 - facing(LOW))) + 1))


# --- does it fit? -----------------------------------------------------------------------------------------------------

def room(crown: CamCrown = CROWN) -> dict[str, float]:
    """What the tray needs on its way from the lowest aim to its parked place, and what stays free of it. mm."""
    radius, high, low, least = 0.0, -math.inf, math.inf, math.inf
    half_long, half_wide = 0.5 * crown.mirror_long + crown.rim, 0.5 * crown.mirror_wide + crown.rim
    cut = crown.corner + 0.586 * crown.rim
    for normal in tilts():
        at = _posed(crown, aimed(normal), True)
        corners = outline(at, normal)
        radius = max(radius, *(math.hypot(x, y) for x, y, _ in corners))
        high, low = max(high, *(z for *_, z in corners)), min(low, *(z for *_, z in corners))
        c, s = math.cos(math.radians(normal)), math.sin(math.radians(normal))
        for up in range(0, 22):
            along, wide = crown.mirror_shift - half_long + up, half_wide - max(0.0, cut - up)
            for off in (-at.back, -at.back - crown.tray):
                x, z = off * c - along * s, off * s + along * c - crown.drop
                least = min(least, *(z - lid_height(crown, math.hypot(x, wide * j / 12)) for j in range(13)))
    parked = _posed(crown, aimed(PARKED), True)
    return {"radius": radius, "high": high, "low": low, "over_the_lid": least,
            "beside_the_beam": beside(parked, PARKED)["clear"]}


def leaves_the_beam(crown: CamCrown = CROWN) -> float:
    """The glass is out of the light that goes straight up once it faces this many degrees above level."""
    normal = PARKED
    while beside(_posed(crown, aimed(normal - 0.5), True), normal - 0.5)["clear"] > 0.0:
        normal -= 0.5
    return normal


# --- what the cam does to the picture ---------------------------------------------------------------------------------

def spot_on_wall(crown: FlashCrown, el: float, wall: float, turned: float = 0.0) -> float:
    """Height in mm, over the tilt axis of the open crown, at which the middle of the picture meets a wall ``wall``
    metres off. ``turned``: milliradians that the glass is off its angle."""
    at = crown.staff().at(aim(0.0, math.radians(el) + 2e-3 * turned))
    got = at.trace(0.5 * at.proj.width, 0.5 * at.proj.height)
    assert got is not None
    q, d = got
    return MM * (q[2] + (wall - q[0]) * d[2] / d[0])


@dataclass(frozen=True)
class Play:
    """What is left over when everything is built with care. Taken from data sheets and shop practice, not measured."""

    groove: float = 0.03  # mm: the milled groove's form, and the roller's play in it
    slide: float = 0.15  # mrad: how far two preloaded ball slides, 15 mm long and 60 mm apart, let the glass tip
    encoder: float = 0.10  # mrad: one step of the 14-bit encoder on the tilt axis, read four times finer by averaging


PLAY = Play()


def unmoved(crown: CamCrown, el: float, wall: float = 3.0, play: Play = PLAY) -> dict[str, float]:
    """How far the picture would jump on the wall without the correction, and what stays with it. mm.

    ``jump_mm``: against a mirror that stays 5 mm behind its axis. A shift does not grow with the distance, an angle
    does.
    """
    at = _posed(crown, el, True)
    here = spot_on_wall(at, el, wall)
    lift = math.cos(math.radians(el)) ** 2  # across the beam, not up the wall
    return {"jump_mm": abs(here - spot_on_wall(replace(at, back=5.0), el, wall)) * math.cos(math.radians(el)),
            "groove_mm": abs(here - spot_on_wall(replace(at, back=at.back + play.groove), el, wall)),
            "slide_mm": abs(here - spot_on_wall(at, el, wall, play.slide)) * lift,
            "encoder_mm": abs(here - spot_on_wall(at, el, wall, play.encoder)) * lift,
            "pixel_mm": ng.wall(wall).along}


def finest(crown: CamCrown, el: float, wall: float = 3.0) -> dict[str, float]:
    """What a small turn of the motor does, in mm on the wall per degree of the glass: by its angle, and by the cam."""
    at, n = _posed(crown, el, True), facing(el)
    slide = spot_on_wall(replace(at, back=at.back + 0.01), el, wall) - spot_on_wall(at, el, wall)
    return {"turn": MM * wall / math.cos(math.radians(el)) ** 2 * math.radians(2.0),
            "cam": 100.0 * slide * crown.cam.slope(n)}


# --- the motor --------------------------------------------------------------------------------------------------------

@dataclass(frozen=True)
class Load:
    """What the tilt motor carries. Grams and mm in the glass's own axes: ``deep`` behind the silvered face or, for what
    does not slide, behind the tilt axis; ``up`` along its slope. tests/test_cad_cam_crown.py holds it to the parts."""

    slides: tuple[float, float, float] = (36.7, 3.4, 19.5)
    turns: tuple[float, float, float] = (24.8, 17.1, 8.3)
    slides_kg_m2: float = 1.35e-5  # about their own middle
    turns_kg_m2: float = 1.01e-5
    push: float = 0.6  # N: to move the two ball slides with their preload. Assumed


LOAD = Load()
MOTOR = 0.050  # N m that the tilt motor can hold: sim.steering's budget


def effort(crown: CamCrown, normal: float, load: Load = LOAD) -> dict[str, float]:
    """mN m to hold the mirror there with the staff upright, and to push the slides; and the inertia, kg m2."""
    g = 9.81e-3
    a, slope = math.radians(normal), math.degrees(crown.cam.slope(normal))  # mm per radian
    back = crown.cam.back(normal)
    (m, deep, up), (n, far, along) = load.slides, load.turns
    r = back + deep
    # Height of a mass ``r`` behind the axis and ``up`` the slope: -r sin a + up cos a. Turning by da lifts it so much:
    lifts = (m * (-r * math.cos(a) - (slope + up) * math.sin(a))
             + n * (-far * math.cos(a) - along * math.sin(a)))
    inertia = 1e-9 * (m * (r**2 + (up + slope) ** 2) + n * (far**2 + along**2)) + load.slides_kg_m2 + load.turns_kg_m2
    return {"weight": abs(g * lifts), "slides": load.push * abs(slope), "kg_m2": inertia}


def busiest(crown: CamCrown = CROWN, load: Load = LOAD) -> dict[str, float]:
    found = [(effort(crown, n, load), n) for n in tilts()]
    most = max(found, key=lambda f: f[0]["weight"] + f[0]["slides"])
    return {"mNm": most[0]["weight"] + most[0]["slides"], "at": most[1], "kg_m2": max(f[0]["kg_m2"] for f in found)}


def time_to_turn(degrees: float, inertia: float, free: float) -> float:
    """Seconds for the glass to turn so far and stand still, speeding up half the way with ``free`` N m to spare."""
    return 2.0 * math.sqrt(math.radians(degrees) * inertia / free)


# --- the picture at the foot, and eyes --------------------------------------------------------------------------------

def best(crown: CamCrown, far: float, pan: float = 0.0) -> tuple[float, int] | None:
    """The tilt that puts a spot on the floor nearest to the middle of the lit piece, and the mirror of the ring."""
    c, s = math.cos(math.radians(pan)), math.sin(math.radians(pan))
    found, most = None, -1.0
    for el in RING_TILTS:
        here = over_the_ring(crown, pan, el, far * c, far * s, False)
        if here is None:
            continue
        slack = 0.0
        while slack < 0.3 and all(over_the_ring(crown, pan, el, r * c, r * s, False)
                                  for r in (far - slack, far + slack) if r > 0.05):
            slack += 0.01
        if slack > most:
            found, most = (el, int(here[2])), slack
    return found


def look(crown: CamCrown, far: float, pan: float = 0.0) -> ng.Look | None:
    """Size of a pixel, and light, where the ring draws best. Two mirrors: 90% of 90%."""
    got = best(crown, far, pan)
    if got is None or crown.ring is None:
        return None
    first = ng.setting(_posed(crown, got[0], True), None, pan, got[0])
    last = replace(first, second=crown.ring.after(optics(crown, pan, got[0]), got[1]))
    a = math.radians(pan)
    return ng.look(last, far * math.cos(a), far * math.sin(a), crown.ring.shine)


def nearest_eye(crown: CamCrown = CROWN) -> float:
    """Metres of path to the first place outside the fins where the light on its way to the ring can meet an eye."""
    least = math.inf
    for el in RING_TILTS[::4]:
        at = optics(crown, 0.0, el)
        for i in range(17):
            for j in range(10):
                u, v = (i + 0.5) * at.proj.width / 17, (j + 0.5) * at.proj.height / 10
                if follow(crown, at, u, v)[0] != "floor":
                    continue
                got = at.trace(u, v)
                assert got is not None
                q, d = ng._mm(got[0]), got[1]
                flat, m = math.hypot(d[0], d[1]), q[0] * d[0] + q[1] * d[1]
                out = (-m + math.sqrt(m * m - flat**2 * (q[0] ** 2 + q[1] ** 2 - crown.fin.outer**2))) / flat**2
                here = tuple((q[n] + out * d[n]) / MM for n in range(3))
                least = min(least, math.dist(at.v_origin, here))  # type: ignore[arg-type]
    return least


def below_the_ring(crown: CamCrown = CROWN) -> float:
    """Metres of path to the lowest place that an eye can find under the ring and over the dock, 1.5 m up: a face that
    bends over the crown from the side."""
    assert crown.ring is not None
    turn = math.dist((0.0, SCANNER), (0.5 * (crown.ring.inner + crown.ring.outer), crown.ring.height)) / MM
    return turn + (crown.ring.height + ng.HEIGHT) / MM - 1.5


# --- the numbers for the page -----------------------------------------------------------------------------------------

ELS = (-50, -40, -30, -20, -10, 0, 10, 20, 25, 30, 40)
ROOMS = (0.0, 15.0, 30.0, 45.0, 60.0, 75.0, 90.0, 180.0)
FARS = (0.15, 0.2, 0.3, 0.4, 0.5, 0.6)
LEANS = (14.5, 15.5, 16.5, 17.5, 18.5)
CIRCLES = (0.15, 0.2, 0.3, 0.4, 0.5, 0.6, 0.7, 0.8, 1.0)
BARE = replace(CROWN, ring=None)


def _walls() -> dict[str, dict[str, float]]:
    return {"today": {f"{el}": oc.without_fins(GEN1, el, PANS)[0] for el in ELS},
            "76": {f"{el}": oc.without_fins(FLASH, el, PANS)[0] for el in ELS},
            "88": {f"{el}": ng.ceiling(GEN1, ng.SECOND, el) for el in ELS},
            "cam": {f"{el}": wall_light(BARE, el) for el in ELS},
            "97": {f"{el}": wall_light(CROWN, el) for el in ELS}}


def _highest() -> dict[str, float]:
    return {"today": highest(lambda el: oc.without_fins(GEN1, el, PANS)[0]),
            "76": highest(lambda el: oc.without_fins(FLASH, el, PANS)[0]),
            "88": ng.highest(GEN1, ng.SECOND), "cam": highest(lambda el: wall_light(BARE, el)),
            "97": highest(lambda el: wall_light(CROWN, el))}


def _pieces() -> dict[str, dict[str, float]]:
    def top(make: Callable[[float], dict[str, float]], els: Iterable[float]) -> dict[str, float]:
        return max((make(el) | {"el": el} for el in els), key=lambda p: p["m2"])

    els = (40.0, 44.0, 48.0, 52.0, 56.0, 60.0, 64.0)
    return {"front": top(lambda el: piece(CROWN, 0.0, el), els), "side": top(lambda el: piece(CROWN, 90.0, el), els),
            "corner": top(lambda el: piece(CROWN, 45.0, el), els),
            "88 front": top(lambda el: piece_88(0.0, el), els)}


def _cam() -> dict[str, object]:
    return {"room": room(), "leaves_the_beam": leaves_the_beam(), "stroke_mm": stroke(CAM),
            "pressure_deg": max(CAM.pressure(n) for n in tilts()), "tightest_mm": CAM.tightest(), "busiest": busiest(),
            "picture": {f"{el:g}": unmoved(CROWN, el) | finest(CROWN, el) for el in (-60.0, -40.0, -20.0, 0.0, 20.0)},
            "straight": straight(_posed(CROWN, aimed(PARKED), True))}


FATES = (0.0, 45.0, 90.0), (44.0, 52.0, 60.0)


def _fates(grid: tuple[int, int] = (40, 23)) -> dict[str, dict[str, float]]:
    """Where a whole picture ends that is sent up to the ring: on the floor, out past the ring, or in the crown."""
    out = {}
    for pan in FATES[0]:
        for el in FATES[1]:
            at = optics(CROWN, pan, el)
            fate = [follow(CROWN, at, (i + 0.5) * at.proj.width / grid[0], (j + 0.5) * at.proj.height / grid[1])[0]
                    for i in range(grid[0]) for j in range(grid[1])]
            floor, up = fate.count("floor") / len(fate), fate.count("up") / len(fate)
            out[f"{pan:g} {el:g}"] = {"floor": floor, "up": up, "crown": 1.0 - floor - up}
    return out


def _floor() -> dict[str, object]:
    looks = {f"{far:g}": look(CROWN, far) for far in FARS}
    near, over, wall = nearest_eye(), below_the_ring(), (GEN1.throw + GEN1.fin.outer) / MM
    return {"look": {k: vars(v) for k, v in looks.items() if v}, "fins_take": fins_take(CROWN), "fates": _fates(),
            "eye": {"path_m": near, "ratio": ng.class_1_ratio(near), "class_1_from_m": ng.class_1_from(),
                    "wall_path_m": wall, "wall_ratio": ng.class_1_ratio(wall),
                    "bent_over_m": over, "bent_over_ratio": ng.class_1_ratio(over)}}


def _room(a: float) -> dict[str, float]:
    return reach(CROWN, a)


def _lean(lean: float) -> dict[str, float]:
    other = replace(CROWN, ring=replace(RING, lean=lean))
    return reach(other, 0.0) | {"highest": highest(lambda el: wall_light(other, el))}


PIECES: dict[str, Callable[[], object]] = {"walls": _walls, "highest": _highest, "in_one_piece": _pieces, "cam": _cam,
                                           "floor": _floor}


def part(name: str):
    kind, _, value = name.partition(" ")
    if kind == "around":
        return around(CROWN, float(value))
    return _room(float(value)) if kind == "reach" else _lean(float(value)) if kind == "lean" else PIECES[name]()


def report(workers: int = 1) -> dict:
    """Everything that the page quotes. Slow parts go to other processes if there are any."""
    from concurrent.futures import ProcessPoolExecutor

    names = [*(f"reach {a:g}" for a in ROOMS), *(f"lean {x:g}" for x in LEANS), *(f"around {r:g}" for r in CIRCLES),
             *PIECES]
    if workers > 1:
        with ProcessPoolExecutor(workers) as pool:
            made = dict(zip(names, pool.map(part, names)))
    else:
        made = {n: part(n) for n in names}
    out: dict = {"ring": {"across_mm": RING.across, "glass_cm2": RING.glass_cm2, "outer_z": RING.height_at(RING.outer)}}
    for n, value in made.items():
        kind, _, key = n.partition(" ")
        if kind in ("reach", "lean", "around"):
            out.setdefault(kind, {})[key] = value
        else:
            out[n] = value
    return out


def half_at_ring() -> float:
    """Half the picture's width, in mm, where it meets the ring: what a mirror there has to be wide for."""
    return half(SCANNER + math.dist((0.0, SCANNER), (88.0, 90.0)))[1]
