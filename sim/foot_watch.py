"""Who notices a crawling child or a cat beside the staff's foot (#101).

A floor mirror (#88, #97) lights the floor from 14 cm beside the staff. The rule that nobody may be within 60 cm of
the light rests on sensors that see them, and the crown's eight distance sensors look level: 30 cm out they see
nothing below 1.34 m. This compares ways to close that gap by following the rays of every zone of every sensor.

Each sensor is ST's VL53L5CX, as in the crown: 45 by 45 degrees, read as 4 by 4 zones. A zone gives the distance of
the nearest thing that fills enough of it. Pointed at the floor it always sees something, so it keeps the distances
of the empty floor and the dock, and counts what comes nearer than those by a margin. From the zone's direction and
that distance it knows where the thing is, and so how far it is from the staff. That distance then meets the 60 cm
rule as the crown's sensors' distances do.

Heights are above the floor, with the staff in its dock, which lifts it by 21 mm. Only the dock matters: in the hand
the staff is dark anyway, because whoever holds it is nearer than 60 cm. Everything here is geometry. How much of a
zone a cat has to fill, and how dark a coat may be, are for the bench.
"""

from __future__ import annotations

import math
import random
from collections.abc import Iterator, Sequence
from dataclasses import dataclass
from functools import cached_property

Vec = tuple[float, float, float]

LIFT = 0.021  # m: the dock's plate and its rubber mat lift the staff this much
SHAFT = 0.0254  # radius of the 2 in tube
DOCK = ((0.140, 0.0, LIFT), (0.052, LIFT, LIFT + 0.009), (0.032, LIFT, LIFT + 0.110))  # plate, flange, sleeve
GRIP = ((0.037, LIFT + 1.1015, LIFT + 1.266), (0.051, LIFT + 1.199, LIFT + 1.209))  # sleeves and their hooks (#98)
# The thermal spine's cooling blades: how many round the tube, their tips from the axis, their thickness, and from where
# to where each row stands. The staff to build has them, and they stop whatever looks down past them.
BLADES, BLADE_TIP, BLADE_T = 8, 0.038, 0.002
BLADE_ROWS = ((LIFT + 0.710, LIFT + 0.870), (LIFT + 0.940, LIFT + 1.100))
COLLAR = LIFT + 1.308  # underside of the camera collar
CROWN = (LIFT + 1.452, 0.038)  # the crown's eight distance sensors: height and distance from the axis
HALF = math.radians(22.5)  # half the field of a VL53L5CX, each way
CORNER = math.atan(math.sqrt(2.0) * math.tan(HALF))  # from its axis to a corner of the field
ZONES = 4  # zones across, each way, as the ring node reads them
ZONE_CORNER = math.radians(8.5)  # from a zone's middle to its farthest corner, rounded up
RAYS = 4  # rays across one zone, each way
ENOUGH = 0.25  # share of a zone that a thing has to fill to be reported. Assumed: the bench measures it
MARGIN = 0.10  # m: nearer than the empty room by this much counts as somebody
REACH = 2.0  # m: farther than this, a dark coat in a lit room gives no answer. Assumed
NEAR = 0.60  # m: the interlock's near_mm
AHEAD = 0.15  # m: a head reaches this far in front of the body that the zone sees. So the place is reported nearer
LIT = (0.135, 1.21)  # m from the axis: the floor that #97 and #88 can light, together


# --- rays ------------------------------------------------------------------------------------------------------------

def _upright(o: Vec, d: Vec, r: float, z0: float, z1: float) -> float:
    """Where a ray first meets an upright cylinder round the staff's axis, its ends included. Infinite if nowhere."""
    best = math.inf
    a = d[0] * d[0] + d[1] * d[1]
    if a > 1e-12:
        b = o[0] * d[0] + o[1] * d[1]
        c = o[0] * o[0] + o[1] * o[1] - r * r
        disc = b * b - a * c
        if disc >= 0.0:
            s = math.sqrt(disc)
            for t in ((-b - s) / a, (-b + s) / a):
                if t > 1e-9 and z0 <= o[2] + t * d[2] <= z1:
                    best = t
                    break
    if abs(d[2]) > 1e-12:
        for z in (z0, z1):
            t = (z - o[2]) / d[2]
            if 1e-9 < t < best:
                x, y = o[0] + t * d[0], o[1] + t * d[1]
                if x * x + y * y <= r * r:
                    best = t
    return best


def _slab(p: Vec, q: Vec, half: Vec) -> float:
    """Where a ray from ``p`` along ``q`` enters a box round the origin. Infinite if it misses, 0 from inside."""
    low, high = 0.0, math.inf
    for k in range(3):
        if abs(q[k]) < 1e-12:
            if abs(p[k]) > half[k]:
                return math.inf
            continue
        t1, t2 = (-half[k] - p[k]) / q[k], (half[k] - p[k]) / q[k]
        low, high = max(low, min(t1, t2)), min(high, max(t1, t2))
        if low > high:
            return math.inf
    return low


def _blade(o: Vec, d: Vec) -> float:
    """Where a ray first meets a blade of the thermal spine."""
    best = math.inf
    mid, half = 0.5 * (SHAFT + BLADE_TIP), 0.5 * (BLADE_TIP - SHAFT)
    for k in range(BLADES):
        c, s = math.cos(2.0 * math.pi * k / BLADES), math.sin(2.0 * math.pi * k / BLADES)
        q = (c * d[0] + s * d[1], -s * d[0] + c * d[1], d[2])
        for low, high in BLADE_ROWS:
            p = (c * o[0] + s * o[1] - mid, -s * o[0] + c * o[1], o[2] - 0.5 * (low + high))
            best = min(best, _slab(p, q, (half, 0.5 * BLADE_T, 0.5 * (high - low))))
    return best


def empty(o: Vec, d: Vec) -> float:
    """How far a ray goes in the room with nobody in it: floor, dock, tube, the spine's blades and the grip."""
    best = min(-o[2] / d[2] if d[2] < 0.0 else math.inf, _blade(o, d))
    for r, z0, z1 in (*DOCK, (SHAFT, LIFT, COLLAR), *GRIP):
        best = min(best, _upright(o, d, r, z0, z1))
    return best


# --- sensors -------------------------------------------------------------------------------------------------------

@dataclass(frozen=True)
class Sensor:
    at: Vec
    axis: Vec
    side: Vec
    up: Vec  # the field's other direction, square to the axis and the side

    @staticmethod
    def on_staff(height: float, r: float, azimuth: float, tilt: float) -> Sensor:
        """On the staff ``r`` out from its axis, facing outward at ``azimuth`` degrees and ``tilt`` below level."""
        a, e = math.radians(azimuth), math.radians(-tilt)
        return Sensor((r * math.cos(a), r * math.sin(a), height),
                      (math.cos(e) * math.cos(a), math.cos(e) * math.sin(a), math.sin(e)),
                      (-math.sin(a), math.cos(a), 0.0),
                      (-math.sin(e) * math.cos(a), -math.sin(e) * math.sin(a), math.cos(e)))

    def way(self, u: float, v: float) -> Vec:
        """The direction of angles ``u`` across and ``v`` up from the axis, as the field is laid out."""
        tu, tv = math.tan(u), math.tan(v)
        w = tuple(self.axis[k] + tu * self.side[k] + tv * self.up[k] for k in range(3))
        n = math.sqrt(w[0] * w[0] + w[1] * w[1] + w[2] * w[2])
        return w[0] / n, w[1] / n, w[2] / n

    def zone_ways(self, i: int, j: int) -> tuple[Vec, list[Vec], list[Vec]]:
        """A zone's middle, its corners, and the rays that sample it."""
        step = 2.0 * HALF / ZONES

        def angle(k: int, part: float) -> float:
            return -HALF + step * (k + part)

        rays = [self.way(angle(i, (a + 0.5) / RAYS), angle(j, (b + 0.5) / RAYS))
                for a in range(RAYS) for b in range(RAYS)]
        corners = [self.way(angle(i, a), angle(j, b)) for a in (0, 1) for b in (0, 1)]
        return self.way(angle(i, 0.5), angle(j, 0.5)), corners, rays


def reading(ranges: Sequence[float]) -> float:
    """What a zone reports: the nearest distance that at least ``ENOUGH`` of it shares."""
    ranked = sorted(ranges)
    got = ranked[max(0, math.ceil(ENOUGH * len(ranked)) - 1)]
    return got if got <= REACH else math.inf


@dataclass
class Zone:
    middle: Vec
    corners: list[Vec]
    rays: list[Vec]
    bare: list[float]  # each ray's distance in the empty room
    calm: float  # what the zone reports in the empty room

    def nearest(self, at: Vec, distance: float) -> float:
        """The least distance from the staff's axis of anything that this zone could have seen so far away.

        A zone does not say where in it the thing is, and 1 m away it is 20 cm wide. So take its nearest corner."""
        return min(math.hypot(at[0] + distance * d[0], at[1] + distance * d[1]) for d in (self.middle, *self.corners))


@dataclass(frozen=True)
class Way:
    """One way to watch the floor: some sensors, placed and tilted."""

    name: str
    words: str
    sensors: tuple[Sensor, ...]
    height: float | None = None  # where the new ones sit, above the floor
    tilt: float | None = None  # degrees below level
    parts: int = 0  # new sensors to buy

    @cached_property
    def watching(self) -> list[list[Zone]]:
        out = []
        for s in self.sensors:
            row = []
            for i in range(ZONES):
                for j in range(ZONES):
                    middle, corners, rays = s.zone_ways(i, j)
                    bare = [empty(s.at, d) for d in rays]
                    row.append(Zone(middle, corners, rays, bare, reading(bare)))
            out.append(row)
        return out


def ring(name: str, words: str, count: int, height: float, r: float, tilt: float, turned: float = 0.0,
         parts: int | None = None) -> Way:
    """``count`` sensors evenly round the staff."""
    return Way(name, words, tuple(Sensor.on_staff(height, r, turned + k * 360.0 / count, tilt) for k in range(count)),
               height, tilt, count if parts is None else parts)


BAND = LIFT + 1.085  # just below the grip, round the tops of the spine's blades
WATCH = LIFT + 0.697  # just below those blades
OUT, DOWN = 0.035, 56.0  # m from the axis, where a board fits outside the tube (cad/foot_band.py); degrees below level
WAYS = (
    ring("today", "The crown's eight, level, as drawn", 8, CROWN[0], CROWN[1], 0.0, 22.5, parts=0),
    ring("crown_down", "The crown's eight, tipped 22.5° down", 8, CROWN[0], CROWN[1], 22.5, 22.5, parts=0),
    ring("collar", "Six under the collar, 65° down", 6, COLLAR - 0.004, 0.034, 65.0),
    ring("band", "Five below the grip, 60° down", 5, BAND, 0.030, 60.0),
    ring("wide", "The same in a ring 94 mm wide, outside the blades", 5, BAND, 0.047, 60.0),
    ring("low_5", f"Five below the blades, {DOWN:.0f}° down", 5, WATCH, OUT, DOWN),
    ring("low_6", f"Six below the blades, {DOWN:.0f}° down", 6, WATCH, OUT, DOWN),
    ring("low_7", f"Seven below the blades, {DOWN:.0f}° down", 7, WATCH, OUT, DOWN),
)
BY_NAME = {w.name: w for w in WAYS}
CHOSEN = BY_NAME["low_7"]


# --- who is there --------------------------------------------------------------------------------------------------

@dataclass(frozen=True)
class Box:
    middle: Vec  # along the body's heading, across it, and up; from the body's own origin
    half: Vec


@dataclass(frozen=True)
class Ball:
    middle: Vec
    r: float


@dataclass(frozen=True)
class Body:
    """A crawling child or a cat, standing with its head at ``head`` m. Its origin is under the head."""

    name: str
    head: float
    parts: tuple[Box | Ball, ...]


def child(head: float = 0.40) -> Body:
    """On all fours, about a year old. Torso 40 cm, head 15 cm across, hands and knees on the floor."""
    k = head / 0.40
    return Body(f"child, head at {100 * head:.0f} cm", head, (
        Ball((0.0, 0.0, head), 0.075),
        Box((-0.27, 0.0, 0.32 * k), (0.20, 0.11, 0.10 * k)),
        *(Box((-0.10, s * 0.08, 0.125 * k), (0.03, 0.03, 0.125 * k)) for s in (-1, 1)),
        *(Box((-0.42, s * 0.07, 0.05 * k), (0.12, 0.035, 0.05 * k)) for s in (-1, 1))))


def cat(head: float = 0.25) -> Body:
    """A house cat: body 40 cm long and 13 across, on four thin legs."""
    k = head / 0.25
    return Body(f"cat, head at {100 * head:.0f} cm", head, (
        Ball((0.0, 0.0, head), 0.05),
        Box((-0.24, 0.0, 0.185 * k), (0.20, 0.065, 0.065 * k)),
        *(Box((x, s * 0.045, 0.06 * k), (0.02, 0.02, 0.06 * k)) for x in (-0.08, -0.40) for s in (-1, 1))))


def standing() -> Body:
    """The legs of somebody who stands: all that the band sees of them."""
    return Body("somebody standing", 1.60, tuple(Box((0.0, s * 0.10, 0.42), (0.07, 0.06, 0.42)) for s in (-1, 1)))


BODIES = (child(0.30), child(0.50), cat(0.20), cat(0.30))
# Nobody on their feet: a cat curled up, perhaps against the warm dock, and a child flat on its front.
RESTING = (Body("curled-up cat", 0.10, (Box((0.0, 0.0, 0.06), (0.16, 0.13, 0.06)),)),
           Body("lying child", 0.15, (Ball((0.0, 0.0, 0.08), 0.075), Box((-0.27, 0.0, 0.06), (0.20, 0.11, 0.06)))))


@dataclass(frozen=True)
class Placed:
    body: Body
    x: float  # m: where the head is, over the floor
    y: float
    heading: float  # degrees

    @cached_property
    def turn(self) -> tuple[float, float]:
        a = math.radians(self.heading)
        return math.cos(a), math.sin(a)

    def world(self, p: Vec) -> Vec:
        c, s = self.turn
        return self.x + c * p[0] - s * p[1], self.y + s * p[0] + c * p[1], p[2]

    @cached_property
    def bound(self) -> tuple[Vec, float]:
        """A ball round all of it."""
        points = []
        for part in self.body.parts:
            if isinstance(part, Ball):
                points.append((self.world(part.middle), part.r))
            else:
                m, h = part.middle, part.half
                points += [(self.world((m[0] + a * h[0], m[1] + b * h[1], m[2] + c * h[2])), 0.0)
                           for a in (-1, 1) for b in (-1, 1) for c in (-1, 1)]
        mid = tuple(sum(p[k] for p, _ in points) / len(points) for k in range(3))
        return mid, max(math.dist(mid, p) + r for p, r in points)  # type: ignore[arg-type]

    @cached_property
    def nearest(self) -> float:
        """Its least distance from the staff's axis, over the floor."""
        c, s = self.turn
        best = math.inf
        for part in self.body.parts:
            if isinstance(part, Ball):
                x, y, _ = self.world(part.middle)
                best = min(best, max(0.0, math.hypot(x, y) - part.r))
            else:
                # the axis, seen from the box's own middle, in the box's directions
                mx, my, _ = self.world(part.middle)
                u, v = -mx * c - my * s, mx * s - my * c
                du, dv = max(0.0, abs(u) - part.half[0]), max(0.0, abs(v) - part.half[1])
                best = min(best, math.hypot(du, dv))
        return best

    def hit(self, o: Vec, d: Vec) -> float:
        """Where a ray first meets the body. Infinite if it misses. The ray is moved into the body's own frame, once."""
        c, s = self.turn
        px, py, pz = o[0] - self.x, o[1] - self.y, o[2]
        px, py = c * px + s * py, c * py - s * px
        qx, qy, qz = c * d[0] + s * d[1], c * d[1] - s * d[0], d[2]
        best = math.inf
        for part in self.body.parts:
            m = part.middle
            x, y, z = m[0] - px, m[1] - py, m[2] - pz
            if isinstance(part, Ball):
                along = x * qx + y * qy + z * qz
                gap = part.r * part.r - (x * x + y * y + z * z - along * along)
                if gap >= 0.0 and along > 0.0:
                    best = min(best, along - math.sqrt(gap))
                continue
            low, high = 0.0, best
            for at, way, half in ((x, qx, part.half[0]), (y, qy, part.half[1]), (z, qz, part.half[2])):
                if -1e-12 < way < 1e-12:
                    if at > half or at < -half:
                        high = -1.0
                        break
                    continue
                t1, t2 = (at - half) / way, (at + half) / way
                if t1 > t2:
                    t1, t2 = t2, t1
                if t1 > low:
                    low = t1
                if t2 < high:
                    high = t2
                if low > high:
                    break
            if low <= high and high > 0.0:
                best = low
        return best


def _may_see(s: Sensor, middle: Vec, r: float) -> bool:
    w = (middle[0] - s.at[0], middle[1] - s.at[1], middle[2] - s.at[2])
    n = math.sqrt(w[0] * w[0] + w[1] * w[1] + w[2] * w[2])
    if n <= r:
        return True
    off = math.acos(max(-1.0, min(1.0, (w[0] * s.axis[0] + w[1] * s.axis[1] + w[2] * s.axis[2]) / n)))
    return off - math.asin(r / n) < CORNER


def found(way: Way, who: Placed) -> float:
    """The distance from the staff's axis that the ring node reports: that of the nearest thing any zone sees, less
    ``AHEAD``. Infinite if no zone sees anything."""
    middle, r = who.bound
    best = math.inf
    for s, zones in zip(way.sensors, way.watching):
        if not _may_see(s, middle, r):
            continue
        oc = (middle[0] - s.at[0], middle[1] - s.at[1], middle[2] - s.at[2])
        n = math.sqrt(oc[0] * oc[0] + oc[1] * oc[1] + oc[2] * oc[2])
        past = math.cos(min(math.pi, ZONE_CORNER + math.asin(min(1.0, r / n)))) if n > r else -1.0
        for z in zones:
            m = z.middle
            if oc[0] * m[0] + oc[1] * m[1] + oc[2] * m[2] < past * n:
                continue  # no ray of this zone comes near
            ranges, changed = [], False
            for d, bare in zip(z.rays, z.bare):
                along = oc[0] * d[0] + oc[1] * d[1] + oc[2] * d[2]
                if oc[0] * oc[0] + oc[1] * oc[1] + oc[2] * oc[2] - along * along > r * r:
                    ranges.append(bare)
                    continue
                t = who.hit(s.at, d)
                changed |= t < bare
                ranges.append(min(t, bare))
            if not changed:
                continue
            got = reading(ranges)
            if got < z.calm - MARGIN:
                best = min(best, max(0.0, z.nearest(s.at, got) - AHEAD))
    return best


def fits(who: Placed) -> bool:
    """Not inside the dock's sleeve or the tube."""
    return who.nearest >= 0.055


def placements(body: Body, way: Way, headings: int = 8, step: float = 0.05, far: float = 0.9,
               ) -> Iterator[Placed]:
    """Heads on a polar grid over one sector between two of the new sensors, facing every way."""
    count = len(way.sensors)
    sector = 360.0 / count
    turned = math.degrees(math.atan2(way.sensors[0].at[1], way.sensors[0].at[0]))
    for k in range(1, round(far / step) + 1):
        rho = k * step
        for a in range(4):
            angle = math.radians(turned + sector * a / 4)
            for h in range(headings):
                who = Placed(body, rho * math.cos(angle), rho * math.sin(angle), 360.0 * h / headings)
                if fits(who):
                    yield who


def judge(way: Way, body: Body, headings: int = 8, step: float = 0.05) -> dict[str, float | None]:
    """Of the bodies that come within 60 cm: the share that turns the light off, and the nearest one that does not."""
    inside = caught = 0
    missed, seen_far = math.inf, 0
    beyond = 0
    for who in placements(body, way, headings, step):
        got = found(way, who)
        if who.nearest < NEAR:
            inside += 1
            if got < NEAR:
                caught += 1
            else:
                missed = min(missed, who.nearest)
        elif who.nearest < LIT[1]:
            beyond += 1
            seen_far += got < math.inf
    return {"caught": caught / inside if inside else None, "nearest_missed_m": None if math.isinf(missed) else missed,
            "seen_beyond": seen_far / beyond if beyond else None, "tried": inside}


def seams(way: Way, body: Body) -> float:
    """The nearest body that is missed, looked for where that is likely: on and beside the line halfway between two
    sensors, and pointing at the staff or nearly so. Infinite if none is. Placing bodies at random hardly ever finds it.
    """
    first = math.degrees(math.atan2(way.sensors[0].at[1], way.sensors[0].at[0]))
    sector, worst = 360.0 / len(way.sensors), math.inf
    for off in (0.0, 1.5, 3.0, 5.0, 8.0, 12.0, 0.5 * sector):
        a = first + 0.5 * sector - off
        c, s = math.cos(math.radians(a)), math.sin(math.radians(a))
        for turn in (-20.0, -10.0, 0.0, 10.0, 20.0, 90.0, 180.0):
            for k in range(34):
                rho = 0.08 + 0.03 * k
                who = Placed(body, rho * c, rho * s, a + 180.0 + turn)
                if fits(who) and who.nearest < min(NEAR, worst) and found(way, who) >= NEAR:
                    worst = who.nearest
    return worst


def scattered(way: Way, body: Body, count: int, seed: int) -> dict[str, float | int | None]:
    """The same away from any grid: ``count`` bodies within 60 cm, anywhere and facing any way."""
    rng, tried, caught, missed = random.Random(seed), 0, 0, math.inf
    while tried < count:
        r, a = rng.uniform(0.05, 1.05), rng.uniform(0.0, 2.0 * math.pi)
        who = Placed(body, r * math.cos(a), r * math.sin(a), rng.uniform(0.0, 360.0))
        if not fits(who) or who.nearest >= NEAR:
            continue
        tried += 1
        if found(way, who) < NEAR:
            caught += 1
        else:
            missed = min(missed, who.nearest)
    return {"tried": tried, "caught": caught, "nearest_missed_m": None if math.isinf(missed) else missed}


def darkens_to(way: Way, step: float = 0.02) -> float:
    """The farthest from the staff that somebody who stands there still turns the light off."""
    worst = 0.0
    for k in range(round(0.6 / step)):
        r = NEAR + step * (k + 1)
        for a in range(0, 360, 15):
            for turn in (0.0, 90.0):
                who = Placed(standing(), r * math.cos(math.radians(a)), r * math.sin(math.radians(a)), a + turn)
                if found(way, who) < NEAR:
                    worst = max(worst, who.nearest)
    return worst


def grid(way: Way, body: Body, step: float = 0.06, far: float = 0.9, headings: int = 8,
         ) -> tuple[list[list[float | None]], float]:
    """For a map: for each head's place on the floor, the share of headings that turn the light off.

    ``None`` where the head cannot be, or where the body stays farther than 60 cm. Also the least distance from the
    staff of a body that is missed."""
    n = round(far / step)
    missed = math.inf
    rows: list[list[float | None]] = []
    for j in range(-n, n + 1):
        row: list[float | None] = []
        for i in range(-n, n + 1):
            x, y = i * step, j * step
            hits = tries = 0
            for h in range(headings):
                who = Placed(body, x, y, 360.0 * h / headings)
                if math.hypot(x, y) > far or not fits(who) or who.nearest >= NEAR:
                    continue
                tries += 1
                if found(way, who) < NEAR:
                    hits += 1
                else:
                    missed = min(missed, who.nearest)
            row.append(hits / tries if tries else None)
        rows.append(row)
    return rows, missed


def filled_by_rod(way: Way, a: Vec, b: Vec, r: float, fine: int = 16) -> float:
    """The largest share of any zone that a thin straight rod from ``a`` to ``b`` fills: a leg of #92, say.

    Below ``ENOUGH`` no zone reports it. Counted on a finer grid than the study's own, which is too coarse for a
    rod 16 mm thick."""
    along = tuple(b[k] - a[k] for k in range(3))
    length2, worst, step = sum(x * x for x in along), 0.0, 2.0 * HALF / ZONES / fine

    def meets(o: Vec, d: Vec) -> bool:
        w = tuple(a[k] - o[k] for k in range(3))
        ud, wu, wd = (sum(p[k] * q[k] for k in range(3)) for p, q in ((along, d), (w, along), (w, d)))
        s = min(1.0, max(0.0, (wd * ud - wu) / max(1e-12, length2 - ud * ud)))  # the rod's nearest point
        t = max(0.0, wd + s * ud)
        return sum((w[k] + s * along[k] - t * d[k]) ** 2 for k in range(3)) < r * r

    for s in way.sensors:
        for i in range(ZONES):
            for j in range(ZONES):
                hits = sum(meets(s.at, s.way(-HALF + step * (i * fine + p + 0.5), -HALF + step * (j * fine + q + 0.5)))
                           for p in range(fine) for q in range(fine))
                worst = max(worst, hits / fine**2)
    return worst


# --- what the ring node keeps --------------------------------------------------------------------------------------

def table(way: Way) -> list[list[dict[str, float]]]:
    """For each new sensor and zone: the zone's middle, as two angles, and the distance of the empty room.

    The ring node keeps these. A reading nearer by ``MARGIN`` is somebody, and the middle turns it into a place."""
    out = []
    for s, zones in zip(way.sensors, way.watching):
        out.append([{"down": math.degrees(-math.asin(z.middle[2])),
                     "aside": math.degrees(math.atan2(s.axis[0] * z.middle[1] - s.axis[1] * z.middle[0],
                                                      s.axis[0] * z.middle[0] + s.axis[1] * z.middle[1])),
                     "empty_m": z.calm} for z in zones])
    return out


def st_order(way: Way, sensor: int) -> list[Zone]:
    """One sensor's zones in the order ST's driver gives them: row by row from the top, each from the sensor's left.

    If the real order turns out mirrored left to right, nothing changes, because the floor and the dock are the same on
    both sides. If it is upside down, the top row sees the near floor where it expects the far one, and the light goes
    out. The bench step checks it either way."""
    zones = way.watching[sensor]
    return [zones[(ZONES - 1 - col) * ZONES + (ZONES - 1 - row)] for row in range(ZONES) for col in range(ZONES)]


def readings(way: Way, who: Placed) -> list[list[tuple[int, int, int]]]:
    """What each sensor gives the ring node with ``who`` there: targets, status and mm for each zone, in ST's order."""
    out = []
    for k, s in enumerate(way.sensors):
        row = []
        for z in st_order(way, k):
            got = reading([min(who.hit(s.at, d), bare) for d, bare in zip(z.rays, z.bare)])
            row.append((0, 255, 0) if math.isinf(got) else (1, 5, round(1000.0 * got)))
        out.append(row)
    return out


Q = 16384  # the ring node's directions are whole numbers, in parts of this


def c_table(way: Way = CHOSEN) -> str:
    """The ring node's table: for each zone, the distance of the empty floor or dock, and five directions, those of
    the zone's middle and corners, outward and across. In the sensor's own frame, so one table serves them all."""
    s = way.sensors[0]
    if any(abs(a) > 1e-12 for a in (s.at[1], s.axis[1])):
        raise ValueError("the table is made with the first sensor facing along x")
    lines = []
    for z in st_order(way, 0):
        ways = (z.middle, *z.corners)
        out = ", ".join(str(round(Q * d[0])) for d in ways)
        across = ", ".join(str(round(Q * d[1])) for d in ways)
        lines.append(f"    {{{round(1000.0 * z.calm)}, {{{out}}}, {{{across}}}}},")
    return "\n".join([
        "/* The floor round the staff's foot as the floor watch sees it (#101). Do not edit: it is made by",
        " *     python3 -m sim.foot_watch > firmware/ring_node/feet.h",
        f" * {len(way.sensors)} sensors, {1000 * s.at[2]:.0f} mm above the floor with the staff in its dock, "
        f"{1000 * math.hypot(s.at[0], s.at[1]):.0f} mm from its axis,",
        f" * tipped {way.tilt:g} degrees down. For each zone, in ST's order: the distance of the empty floor or dock "
        "in mm,",
        f" * then the directions of the zone's middle and four corners, outward and across, in parts of {Q}. */",
        "#ifndef RING_FEET_H", "#define RING_FEET_H", "", "#include <stdint.h>", "",
        f"#define RING_FOOT_AT_MM {1000 * math.hypot(s.at[0], s.at[1]):.0f}u",
        f"#define RING_FOOT_Q {Q}",
        "", "typedef struct {", "    uint16_t empty_mm;", "    int16_t out[5], across[5];", "} ring_foot_zone_t;", "",
        "static const ring_foot_zone_t RING_FOOT_TABLE[16] = {", *lines, "};", "", "#endif", ""])


def floor_seen(way: Way) -> tuple[float, float]:
    """From and to, in m from the axis, the ring of floor that every direction's zones reach."""
    near, far = [], []
    for s, zones in zip(way.sensors, way.watching):
        for z in zones:
            for d, bare in zip(z.rays, z.bare):
                p = tuple(s.at[k] + bare * d[k] for k in range(3))
                if abs(p[2]) < 1e-6 and bare <= REACH:
                    rho = math.hypot(p[0], p[1])
                    near.append(rho)
                    far.append(rho)
    return (min(near), max(far)) if near else (math.inf, math.inf)


if __name__ == "__main__":
    print(c_table(), end="")
