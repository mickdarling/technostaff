"""Light straight out of the top: can the still crown be a flashlight as well as a lighthouse?

The projector already shines straight up. All that stands in its way is what hangs over it: mirror, motor, hub, deck.
This module compares three ways to let the light out along the staff:

A  a crown with a hole through its top, and a mirror that swings out of the beam and stands beside it
B  a periscope: two more mirrors that carry the light round a solid middle
C  fine aim about the axis: a mirror, a pair of prisms, or a smaller picture that moves inside the big one

and then what the chosen one, A, needs: how it still serves the walls, what its sensors see, how stiff its hollow top
is, what a hand feels, and what turning the crown in clicks is good for. See docs/AXIAL_FLASHLIGHT_MODE.md.

Lengths are millimetres. As in ``sim.open_crown`` the origin is on the staff's axis at the height of that crown's own
tilt axis, z goes up and x points at the front wall. The scanner is at z = -60.
"""

from __future__ import annotations

import math
from collections.abc import Callable, Iterable
from dataclasses import dataclass, replace
from functools import lru_cache

from . import open_crown as oc
from .balance import Body, G
from .eyesafety import RasterBeam, slew_concentration
from .open_crown import GEN1, MM, Crown, Point
from .solve import solve_linear
from .staff import Projector, RingCamera, Staff, StaffParams, aim

PROJ = Projector()
WIDE, HIGH = math.tan(0.5 * PROJ.fov_h), math.tan(0.5 * PROJ.fov_v)  # half the picture, per mm of path: along y, x
CORNER = math.hypot(WIDE, HIGH)
SCANNER = -GEN1.throw
DECK_TOP = 113.0  # mm: the hub's floor at 92, a drum of 18, a deck of 3


def half(z: float) -> tuple[float, float]:
    """Half the picture at height ``z``, straight up from the scanner: along x and along y."""
    return HIGH * (z - SCANNER), WIDE * (z - SCANNER)


# --- A. the flip mirror ---------------------------------------------------------------------------------------------

@dataclass(frozen=True)
class FlashCrown(Crown):
    """The open crown with a ring in place of the yoke's disc, and the mirror set back from a lowered axis.

    ``lid`` and the fins are the open crown's. Heights stay in that crown's frame, so ``sim.open_crown`` can trace
    this one as well.
    """

    mirror_long: float = 70.0  # the open crown's near 10 mm would hit the lid, and catch no light here
    mirror_shift: float = 21.0
    top: tuple[Point, ...] = ((57.4, 62.0), (59.5, 62.5), (75.0, 92.0))  # over the light: ring, skirt, hub
    drop: float = 16.0  # tilt axis below the open crown's
    back: float = 12.0  # silvered face behind it
    rim: float = 1.55  # of the tray, round the glass
    tray: float = 6.6  # from the silvered face to the tray's back
    parked: float = 12.0  # degrees: the normal of the glass above level, when it stands beside the beam

    @property
    def params(self) -> StaffParams:
        return replace(super().params, proj_distance=(self.throw - self.drop) / MM, surface_offset=-self.back / MM)

    def staff(self, proj: Projector = PROJ) -> Staff:
        return Staff(replace(self.params, mirror_height=-self.drop / MM, neck_radius=0.0, ring_radius=-1.0, fins=0),
                     proj)


FLASH = FlashCrown()


def outline(crown: FlashCrown, normal: float) -> list[tuple[float, float, float]]:
    """Corners of the tray with its glass, for a mirror whose normal stands ``normal`` degrees above level, at pan 0."""
    c, s = math.cos(math.radians(normal)), math.sin(math.radians(normal))
    hl, hw = 0.5 * crown.mirror_long + crown.rim, 0.5 * crown.mirror_wide + crown.rim
    cut = crown.corner + 0.586 * crown.rim
    out = []
    for end in (-1, 1):
        for a, b in ((0.0, cut), (cut, 0.0)):
            along = crown.mirror_shift + end * (hl - a)
            for deep in (0.0, crown.tray):
                off = -crown.back - deep
                out.append((off * c - along * s, hw - b, off * s + along * c - crown.drop))
    return out


def beside(crown: FlashCrown = FLASH, normal: float | None = None) -> dict[str, float]:
    """The parked tray: how far it stays from the picture's edge, and how far out and up it reaches. mm."""
    corners = outline(crown, crown.parked if normal is None else normal)
    lean = math.cos(math.atan(HIGH))
    return {"clear": min(-x - half(z)[0] for x, _, z in corners) * lean,
            "radius": max(math.hypot(x, y) for x, y, _ in corners), "top": max(z for *_, z in corners)}


def swept(crown: FlashCrown = FLASH, step: float = 1.0) -> dict[str, float]:
    """The room the tray needs from the lowest aim, over the top, to its parked place."""
    normals = [-72.5 + step * k for k in range(round((crown.parked + 74.5) / step) + 1)]
    corners = [p for n in normals for p in outline(crown, n)]
    return {"radius": max(math.hypot(x, y) for x, y, _ in corners), "low": min(z for *_, z in corners),
            "high": max(z for *_, z in corners), "over_the_lid": over_the_lid(crown)}


def lid_height(crown: Crown, radius: float) -> float:
    """Top of the cone that closes the projector in. The mirror tray must never come down to it."""
    (r0, z0), *rest = crown.lid
    for r1, z1 in rest:
        if radius <= r1:
            return z0 + (z1 - z0) * max(0.0, radius - r0) / (r1 - r0)
        r0, z0 = r1, z1
    return -math.inf


def over_the_lid(crown: FlashCrown = FLASH, step: float = 2.0) -> float:
    """The least room, in mm of height, between the lid and the tray's near end, from the lowest aim to its parked
    place. The tray is much wider than the lid's flat middle, so a cut along the staff alone does not show this."""
    half_long, half_wide = 0.5 * crown.mirror_long + crown.rim, 0.5 * crown.mirror_wide + crown.rim
    cut, least = crown.corner + 0.586 * crown.rim, math.inf
    for k in range(round((crown.parked + 74.5) / step) + 1):
        turn = math.radians(-72.5 + step * k)
        c, s = math.cos(turn), math.sin(turn)
        for up in range(0, 22):
            along, wide = crown.mirror_shift - half_long + up, half_wide - max(0.0, cut - up)
            for off in (-crown.back, -crown.back - crown.tray):
                x, z = off * c - along * s, off * s + along * c - crown.drop
                least = min(least, *(z - lid_height(crown, math.hypot(x, wide * j / 12)) for j in range(13)))
    return least


def _through_box(way: tuple[float, float, float], lo: tuple, hi: tuple, start: tuple) -> bool:
    near, far = 0.0, math.inf
    for i in range(3):
        if abs(way[i]) < 1e-12:
            if not lo[i] <= start[i] <= hi[i]:
                return False
            continue
        a, b = (lo[i] - start[i]) / way[i], (hi[i] - start[i]) / way[i]
        near, far = max(near, min(a, b)), min(far, max(a, b))
    return near < far


def rays(grid: tuple[int, int]) -> list[tuple[float, float]]:
    """Slopes (along x, along y) of evenly spread points of the picture, going straight up."""
    return [(HIGH * (2 * j + 1 - grid[1]) / grid[1], WIDE * (2 * i + 1 - grid[0]) / grid[0])
            for i in range(grid[0]) for j in range(grid[1])]


def past_the_tray(normal: float, back: float = 0.0, drop: float = 0.0, shift: float = GEN1.mirror_shift,
                  long: float = GEN1.mirror_long, grid: tuple[int, int] = (39, 23), pan: float = 0.0) -> float:
    """Share of the picture that goes up past a tray whose glass is ``back`` behind its axis, turned to ``normal``.

    ``pan``: degrees that the ring stands away from the front, where the tray is beyond the picture's lower edge."""
    c, s = math.cos(math.radians(normal)), math.sin(math.radians(normal))
    hl, hw = 0.5 * long + FLASH.rim, 0.5 * GEN1.mirror_wide + FLASH.rim
    lo, hi = (-back - FLASH.tray, -hw, shift - hl), (-back, hw, shift + hl)  # along the normal, y, up the slope
    rise = SCANNER + drop  # the scanner, from the tilt axis
    start = (rise * s, 0.0, rise * c)
    u, v = math.cos(math.radians(pan)), math.sin(math.radians(pan))
    seen = [(x * u + y * v, y * u - x * v) for x, y in rays(grid)]  # the projector stands still, the tray turns
    free = [not _through_box((x * c + s, y, c - x * s), lo, hi, start) for x, y in seen]
    return sum(free) / len(free)


def parked_at(pan: float, crown: FlashCrown = FLASH, grid: tuple[int, int] = (39, 23)) -> float:
    """Share of the picture that passes the parked tray with the ring ``pan`` degrees away from the front."""
    return past_the_tray(crown.parked, crown.back, crown.drop, crown.mirror_shift, crown.mirror_long, grid, pan)


def ring_play(crown: FlashCrown = FLASH, step: float = 0.5) -> float:
    """How many degrees the ring may stand off front or back before the parked tray touches the light."""
    pan = 0.0
    while pan < 90.0 and parked_at(pan + step, crown, (120, 68)) == 1.0:
        pan += step
    return pan


def todays_best(step: float = 1.0) -> tuple[float, float]:
    """The open crown's own tray, whose glass is on the axis: the most light it lets past, and at which turn."""
    return max((past_the_tray(n), n) for n in (-90.0 + step * k for k in range(round(180.0 / step))))


def through(holes: Iterable[tuple[float, float]], grid: tuple[int, int] = (80, 45)) -> float:
    """Share of the picture that passes a stack of round holes, each ``(radius, height)``."""
    limits = [(r / (z - SCANNER)) ** 2 for r, z in holes]
    spots = rays(grid)
    return sum(all(x * x + y * y <= m for m in limits) for x, y in spots) / len(spots)


RING_HOLES = ((50.6, 62.0), (51.8, 70.0), (53.0, 76.0))  # bore of the yoke's ring
WINDOW = 72.0  # mm: the deck's window is the picture's own shape, its corners cut at this radius


def straight(crown: FlashCrown = FLASH) -> dict[str, float]:
    """Flashlight mode: what gets out, and where."""
    a, b = half(DECK_TOP)
    room = beside(crown)
    ring, window = through(RING_HOLES), through([(WINDOW, DECK_TOP)])
    return {"out": 0.0 if room["clear"] < 0.75 else min(ring, window), "ring": ring, "window": window,
            "parked_clear_mm": room["clear"], "at_deck_mm": (2 * a, 2 * b), "corner_mm": math.hypot(a, b),
            "rim_mm": GEN1.top[-1][0] - math.hypot(a, b), "path_mm": DECK_TOP - SCANNER}


def picture(distance: float) -> tuple[float, float, float]:
    """Width and height in metres of the axial picture ``distance`` metres from the deck, and lux of full white."""
    path = distance + (DECK_TOP - SCANNER) / MM
    w, h = 2 * WIDE * path, 2 * HIGH * path
    return w, h, PROJ.output_lumens / (w * h)


def leaves_from(crown: Crown, el: float = 0.0) -> tuple[float, float]:
    """Where the light of a beam aimed at ``el`` seems to start: mm behind the axis, and above it."""
    x, _, z = crown.staff().at(aim(0.0, math.radians(el))).v_origin
    return -MM * x, MM * z


def wall_light(crown: Crown, els: Iterable[int], pans: Iterable[float] = (0.0, 30.0, 60.0, 90.0)) -> dict[int, float]:
    return {el: oc.without_fins(crown, el, pans)[0] for el in els}


def between(crown: FlashCrown = FLASH, keep: float = 0.5) -> tuple[float, float]:
    """The aims that neither mode serves, degrees above level: from the last one at which the mirror still sends out
    ``keep`` of the picture, to the lower edge of the picture that goes straight up."""
    top = max(el for el in range(0, 91) if oc.without_fins(crown, el, (0.0, 90.0))[0] >= keep)
    return float(top), 90.0 - 0.5 * math.degrees(PROJ.fov_v)


# --- B. a periscope round a solid middle ----------------------------------------------------------------------------

@dataclass(frozen=True)
class Periscope:
    """The mirror sends the light forward, a second one at 45 degrees sends it up, past a solid pod in the middle.

    The picture's narrow side points outward. Its length of path at the deck does not depend on how high it crosses.
    """

    pod: float = 24.0  # radius of what stays in the middle: a pan motor or a camera with its cable
    outer: float = WINDOW  # the port may reach this far
    glass: float = 3.0
    margin: float = 1.5

    def path(self, off: float) -> float:
        return DECK_TOP - SCANNER + off

    def share(self, off: float, grid: tuple[int, int] = (80, 45)) -> float:
        """Of the picture, through a port between pod and rim, with its middle ``off`` from the axis."""
        length, good = self.path(off), 0
        spots = rays(grid)
        for x, y in spots:
            px, py = off + x * length, y * length
            good += self.pod + self.margin <= math.hypot(px, py) <= self.outer and px > 0.0
        return good / len(spots)

    def best(self) -> tuple[float, float]:
        """The most of the picture that comes out, and the offset that does it."""
        return max((self.share(0.5 * k), 0.5 * k) for k in range(round(2 * self.pod), round(2 * self.outer)))

    def crop(self) -> tuple[float, float]:
        """The largest 16:9 picture, as a share of the full width, that comes out whole, and its offset."""
        best = (0.0, 0.0)
        for k in range(round(2 * self.pod), round(2 * self.outer)):
            off = 0.5 * k
            length = self.path(off)
            inner = (off - self.pod - self.margin) / (HIGH * length)
            low, high = 0.0, max(0.0, min(1.0, inner))
            for _ in range(30):
                f = 0.5 * (low + high)
                fits = math.hypot(off + f * HIGH * length, f * WIDE * length) <= self.outer
                low, high = (f, high) if fits else (low, f)
            best = max(best, (low, off))
        return best

    def crown_across(self) -> float:
        """Diameter of the crown that lets the whole picture out."""
        off = self.pod
        while off - HIGH * self.path(off) < self.pod + self.margin:
            off += 0.25
        return 2 * (math.hypot(off + HIGH * self.path(off), WIDE * self.path(off)) + 3.0)

    def mirrors(self, off: float, cross_at: float = 0.0) -> list[tuple[float, float]]:
        """Length along the slope and width of each 45-degree glass for the whole picture: on the axis, and ``off``."""
        out = []
        for p in (cross_at - SCANNER, cross_at - SCANNER + off):
            out.append((math.sqrt(2) * p * 2 * HIGH / (1 - HIGH**2), 2 * WIDE * p / (1 - HIGH)))
        return out

    def grams(self, off: float) -> float:
        """The second glass alone, 2.5 g/cm3. Its holder and the motor that clears it off the wall come on top."""
        length, wide = self.mirrors(off)[1]
        return length * wide * self.glass * 2.5e-3


# --- C. fine aim about the axis -------------------------------------------------------------------------------------

def glass_for(el: float, path: float = FLASH.throw - FLASH.drop) -> float:
    """Length in mm of the glass, ``path`` above the scanner, that sends the whole picture to elevation ``el``.

    Near the axis the light only grazes the mirror. The picture's far edge then runs away from it and never lands.
    """
    a, slope = 0.5 * PROJ.fov_v, 0.5 * math.radians(90.0 - el)
    if slope <= a:
        return math.inf
    return path * math.sin(a) * (1.0 / math.sin(slope - a) + 1.0 / math.sin(slope + a))


BK7 = {450: 1.52532, 520: 1.52024, 640: 1.51502}  # index of N-BK7 at the laser's three colours


def risley(steer: float) -> dict[str, float]:
    """Two equal wedges that turn against each other and bend the light by up to ``steer`` degrees.

    ``wedge``: angle of each. ``colours``: degrees between red and blue at full steer, and the same in picture dots.
    ``across``, ``thick``, ``grams``: each wedge of the pair on top of the deck, large enough for the whole picture.
    """
    n = BK7[520]
    wedge = 0.5 * steer / (n - 1.0)  # thin wedge
    colours = steer * (BK7[450] - BK7[640]) / (n - 1.0)
    across = 2 * CORNER * (DECK_TOP + 2.0 - SCANNER)
    thick = 2.0 + across * math.tan(math.radians(wedge))
    return {"wedge": wedge, "colours": colours, "dots": colours / (math.degrees(PROJ.fov_h) / PROJ.width),
            "across": across, "thick": thick, "grams": 0.25 * math.pi * across**2 * 0.5 * (2.0 + thick) * 2.51e-3}


def steered(degrees: float, along: str = "wide", grid: tuple[int, int] = (80, 45)) -> float:
    """Share of the picture that still comes out of the deck when something at the scanner bends it by ``degrees``."""
    t, limit, good = math.radians(degrees), WINDOW / (DECK_TOP - SCANNER), 0
    ring = min(r / (z - SCANNER) for r, z in RING_HOLES)
    spots = rays(grid)
    for x, y in spots:
        a, b = (x, y) if along == "wide" else (y, x)
        b = math.tan(math.atan(b) + t)
        good += math.hypot(a, b) <= min(limit, ring)
    return good / len(spots)


def crop(share: float) -> dict[str, tuple[float, float]]:
    """A smaller picture that moves inside the big one: its size and how far its middle can go, in degrees and dots."""
    size = tuple(2 * math.degrees(math.atan(share * t)) for t in (WIDE, HIGH))
    move = tuple(math.degrees(math.atan((1.0 - share) * t)) for t in (WIDE, HIGH))
    return {"size_deg": size, "move_deg": move, "dots": (share * PROJ.width, share * PROJ.height)}


# --- turning the crown in clicks ------------------------------------------------------------------------------------

CLICK, TRAVEL = 7.5, 90.0  # degrees: one click, and how far to either side


def freest(room: int, clicks: bool) -> tuple[float, float]:
    """The widest upright picture, in degrees, that no fin spoils, straight at the direction ``room``; and the turn of
    the crown that gives it. 0 if a fin or the mirror's stop is in the way."""
    steps = range(-round(TRAVEL / CLICK), round(TRAVEL / CLICK) + 1) if clicks else (0,)
    best = (0.0, 0.0)
    for turn in sorted((k * CLICK for k in steps), key=abs):
        pan = math.radians(room - turn)
        if _open(round(1e6 * math.remainder(pan, math.tau))):
            wide = oc.upright(math.degrees(pan))
            if wide > best[0] + 1e-9:
                best = (wide, turn)
    return best


@lru_cache(maxsize=4096)
def _open(pan_micro: int) -> bool:
    pan = 1e-6 * pan_micro
    return oc._faces(GEN1, pan) and oc.in_shadow(GEN1, pan) == 0.0


def clicking(step: int = 3) -> dict[str, float]:
    """All directions of the room, with the crown fixed and with it free to click round."""
    out = {}
    for name, clicks in (("fixed", False), ("clicks", True)):
        wide = [freest(room, clicks)[0] for room in range(0, 360, step)]
        out[name] = {"clear": sum(w > 0 for w in wide) / len(wide), "average": sum(wide) / len(wide),
                     "worst": min(wide)}
    return out


def coarsest_click() -> float:
    """The largest click that always finds a place with no fin in the wide picture in front."""
    return 2.0 * oc.free_each_side(GEN1, 0.0)


def slip() -> dict[str, float]:
    """N m about the staff. ``fin``: a hand on one fin starts to bend it. ``roll``: the off-centre crown of a level
    staff tries to turn. The clicks have to hold between the two."""
    lever = 0.5 * (GEN1.fin.inner + GEN1.fin.outer) / MM
    return {"fin": oc.Frame().grab() * lever, "roll": 1.3 * G * 0.010}


# --- what the sensors see -------------------------------------------------------------------------------------------

AXIAL_CAMERA = (51.0, 29.0, 135.0)  # mm: lens of the camera beside the window
AXIAL_VIEW = math.radians(120.0)  # its field of view, at least
RANGER, RANGER_VIEW = (50.0, -28.0, 117.0), math.radians(45.0)  # VL53L5CX: 45 x 45 degrees
CAMERA_NOISE = 0.02  # share of the distance by which the ranger may be wrong. Assumed


def ring_sees(distance: float, grid: tuple[int, int] = (39, 23)) -> float:
    """Share of the axial picture, ``distance`` metres from the deck, that any camera in the collar can see at all."""
    cams = RingCamera()
    z = distance * MM + DECK_TOP
    eye_z = -230.0  # the collar's cameras, below the crown's tilt axis
    seen = 0
    spots = rays(grid)
    for x, y in spots:
        p = x * (z - SCANNER), y * (z - SCANNER)
        for c in cams.centres:
            up = math.atan2(z - eye_z, math.hypot(p[0] - MM * c[0], p[1] - MM * c[1]))
            if up <= cams.el_max:
                seen += 1
                break
    return seen / len(spots)


def covered_from(sensor: tuple[float, float, float], view: float, square: bool) -> float:
    """The distance in metres beyond which a sensor on the deck sees the whole axial picture."""
    t = math.tan(0.5 * view)
    for mm in range(0, 3000):
        z = DECK_TOP + mm
        a, b = half(z)
        dx, dy, up = a + abs(sensor[0]), b + abs(sensor[1]), z - sensor[2]
        if up > 0 and (max(dx, dy) if square else math.hypot(dx, dy)) <= t * up:
            return mm / MM
    return math.inf


def eye_mask_error(distance: float, wrong: float = CAMERA_NOISE) -> float:
    """mm by which a mask lands beside an eye, because the camera is not where the light starts."""
    away = math.hypot(*AXIAL_CAMERA[:2])
    return away * wrong * distance * MM / (distance * MM + DECK_TOP - SCANNER)


# --- eye safety -----------------------------------------------------------------------------------------------------

def eyes(rate: float = 120.0) -> dict[str, float]:
    """Exposure over the Class 2 limit where a person can first reach the light. ``rate``: degrees a second of aim."""
    beam = RasterBeam(lumens=PROJ.output_lumens)
    return {"straight": beam.worst_ratio((DECK_TOP - SCANNER) / MM)[0],
            "wall": beam.worst_ratio((GEN1.throw + GEN1.fin.outer) / MM)[0],
            "nearest_allowed": beam.worst_ratio(0.1)[0],
            "sweeping": slew_concentration(math.radians(rate), beam)}


# --- in the hands ---------------------------------------------------------------------------------------------------

FRONT_HAND, REAR_HAND = 1.205, 0.70  # m from the tip: under the grip switch, and near the arming key
ORDERED = Body(((4.58, 0.99, 0.0),))  # the staff to build, with the open crown on it: ``cad.weights.to_build``


def hold(front: float = FRONT_HAND, rear: float = REAR_HAND, body: Body = ORDERED) -> dict[str, float]:
    """A level staff in two hands, N; and what one hand at ``front`` would have to do alone, N m."""
    weight = body.mass * G
    lifts = weight * (body.cg - rear) / (front - rear)
    return {"mass_kg": body.mass, "cg_m": body.cg, "front_N": lifts, "rear_N": weight - lifts,
            "one_hand_Nm": weight * (front - body.cg)}


# --- is the hollow top stiff enough? --------------------------------------------------------------------------------

@dataclass(frozen=True)
class Bar:
    """Straight bar between two nodes. N, mm. ``up`` lies in the plane of the second moment ``tall``."""

    a: int
    b: int
    stretch: float
    shear: float
    area: float
    tall: float
    flat: float
    twist: float
    up: tuple[float, float, float] = (0.0, 0.0, 1.0)


def _unit(v: tuple[float, float, float]) -> tuple[float, float, float]:
    n = math.hypot(*v)
    return v[0] / n, v[1] / n, v[2] / n


def _cross(a, b) -> tuple[float, float, float]:
    return a[1] * b[2] - a[2] * b[1], a[2] * b[0] - a[0] * b[2], a[0] * b[1] - a[1] * b[0]


def frame(nodes: list[tuple[float, float, float]], bars: list[Bar], held: Iterable[int],
          loads: dict[int, tuple[float, ...]], stands: dict[int, list[list[float]]] | None = None) -> list[list[float]]:
    """Movement of every node, (x, y, z, turns about x, y, z), of a frame of straight bars. Small movements.

    ``stands``: nodes that rest on something springy, each with its 6 x 6 stiffness."""
    n = 6 * len(nodes)
    k = [[0.0] * n for _ in range(n)]
    for node, spring in (stands or {}).items():
        for i in range(6):
            for j in range(6):
                k[6 * node + i][6 * node + j] += spring[i][j]
    for bar in bars:
        p, q = nodes[bar.a], nodes[bar.b]
        ex = _unit(tuple(q[i] - p[i] for i in range(3)))
        ey = _unit(_cross(bar.up, ex))  # across, level for a level bar
        ez = _cross(ex, ey)
        long, e, g = math.dist(p, q), bar.stretch, bar.shear
        own = [[0.0] * 12 for _ in range(12)]

        def put(i: int, j: int, v: float) -> None:
            own[i][j] += v
            if i != j:
                own[j][i] += v

        for d, stiff in ((0, e * bar.area / long), (3, g * bar.twist / long)):
            put(d, d, stiff)
            put(d + 6, d + 6, stiff)
            put(d, d + 6, -stiff)
        for move, turn, second, sign in ((1, 5, bar.flat, 1.0), (2, 4, bar.tall, -1.0)):
            c = e * second / long**3
            for i, j, v in ((move, move, 12), (move + 6, move + 6, 12), (move, move + 6, -12),
                            (turn, turn, 4 * long**2), (turn + 6, turn + 6, 4 * long**2), (turn, turn + 6, 2 * long**2),
                            (move, turn, sign * 6 * long), (move, turn + 6, sign * 6 * long),
                            (turn, move + 6, -sign * 6 * long), (move + 6, turn + 6, -sign * 6 * long)):
                put(i, j, c * v)
        axes = (ex, ey, ez)
        place = [6 * bar.a + i for i in range(6)] + [6 * bar.b + i for i in range(6)]
        half_way = [[sum(own[i][3 * (j // 3) + m] * axes[m][j % 3] for m in range(3)) for j in range(12)]
                    for i in range(12)]
        for i in range(12):
            for j in range(12):
                k[place[i]][place[j]] += sum(axes[m][i % 3] * half_way[3 * (i // 3) + m][j] for m in range(3))
    fixed = {6 * i + d for i in held for d in range(6)}
    free = [i for i in range(n) if i not in fixed]
    push = [0.0] * n
    for node, load in loads.items():
        for d, v in enumerate(load):
            push[6 * node + d] += v
    moved = solve_linear([[k[i][j] for j in free] for i in free], [push[i] for i in free])
    out = [0.0] * n
    for i, v in zip(free, moved):
        out[i] = v
    return [out[6 * i:6 * i + 6] for i in range(len(nodes))]


NYLON, METAL = (1700.0, 620.0), (69e3, 26e3)  # stretch and shear, N/mm2: sintered PA12, by estimate, and aluminium
WALL_T, DRUM, FLOOR_T, DECK_T = 3.0, 18.0, 3.0, 3.0


def rim_width(azimuth: float, z: float, gap: float = 1.5) -> float:
    """mm of floor or deck between the window's edge and the outside, in one direction."""
    a, b = half(z)
    c, s = abs(math.cos(azimuth)), abs(math.sin(azimuth))
    reach = min((a + gap) / max(c, 1e-9), (b + gap) / max(s, 1e-9), WINDOW + 0.2)
    return GEN1.top[-1][0] - reach


def _section(azimuth: float, hollow: bool, glued: bool) -> tuple[float, float, float, float]:
    """Of drum wall, floor and deck together, as if all were nylon: area, second moments (tall, flat), twist."""
    ratio = METAL[0] / NYLON[0]
    out = GEN1.top[-1][0]
    floor = rim_width(azimuth, 93.5) if hollow else out - 5.0
    deck = rim_width(azimuth, 111.5) if hollow else out - 5.0
    pieces = [(1.0, WALL_T, DRUM - FLOOR_T, out - 1.5, FLOOR_T + 0.5 * (DRUM - FLOOR_T)),
              (1.0, floor, FLOOR_T, out - 0.5 * floor, 0.5 * FLOOR_T),
              (ratio, deck, DECK_T, out - 0.5 * deck, DRUM + 0.5 * DECK_T)]
    area = sum(e * w * h for e, w, h, _, _ in pieces)
    x0, z0 = (sum(e * w * h * p[i] for e, w, h, *p in pieces) / area for i in (0, 1))
    tall = flat = 0.0
    for e, w, h, x, z in pieces:
        tall += e * (w * h**3 / 12.0 + (w * h * (z - z0) ** 2 if glued else 0.0))
        flat += e * (h * w**3 / 12.0 + (w * h * (x - x0) ** 2 if glued else 0.0))
    twist = sum(e * max(w, h) * min(w, h) ** 3 / 3.0 for e, w, h, _, _ in pieces)
    return area, tall, flat, twist


@lru_cache(maxsize=32)
def fin_spring(azimuth: float, fin: oc.Fin, slices: int = 12) -> list[list[float]]:
    """What a fin does to the hub's rim, with its foot held: forces and moments for each way its top end moves.

    A hollow fin is not only slim: its middle line bulges outward, so a push along it bends it as well."""
    low, high = fin.ends
    c, s = math.cos(azimuth), math.sin(azimuth)
    nodes, bars, metal = [], [], fin.metal
    for i in range(slices + 1):
        z = low + (high - low) * i / slices
        r = fin.outer - 0.5 * fin.depth(z)
        nodes.append((r * c, r * s, z))
        if i:
            here = fin.at(z - 0.5 * (high - low) / slices)
            area, weak, strong = here.section()
            bars.append(Bar(i - 1, i, metal.stretch, metal.shear, area, strong, weak, area * fin.thick**2 / 3.0,
                            (c, s, 0.0)))
    gives = [frame(nodes, bars, [0], {slices: tuple(float(i == j) for j in range(6))})[slices] for i in range(6)]
    columns = [solve_linear(gives, [float(i == j) for j in range(6)]) for i in range(6)]
    return [[0.5 * (columns[j][i] + columns[i][j]) for j in range(6)] for i in range(6)]


@lru_cache(maxsize=16)
def top_stiffness(hollow: bool = True, glued: bool = False, step: int = 15) -> dict[str, float]:
    """Four fins, held at the neck, under the drum with its deck. ``glued``: deck and drum bend as one piece; if not,
    the screws only keep them side by side. The truth is between. N/mm sideways, and N mm per radian of twist.
    ``least`` is sideways in the softest direction."""
    turns = range(0, 360, step)
    r, z = 0.5 * (GEN1.fin.inner + GEN1.fin.outer), GEN1.top[-1][1]
    ring = [(r * math.cos(math.radians(a)), r * math.sin(math.radians(a)), z) for a in turns]
    bars = []
    for i, a in enumerate(turns):
        area, tall, flat, twist = _section(math.radians(a + 0.5 * step), hollow, glued)
        bars.append(Bar(i, (i + 1) % len(ring), *NYLON, area, tall, flat, twist))
    stands = {round(math.degrees(a)) // step: fin_spring(a, fin) for a, fin in GEN1.standing}
    each, moves = 1.0 / len(ring), []
    for way in ((1.0, 0.0), (0.0, 1.0)):
        moved = frame(ring, bars, (), {i: (way[0] * each, way[1] * each, 0, 0, 0, 0) for i in range(len(ring))}, stands)
        moves.append([sum(m[j] for m in moved) * each for j in (0, 1)])
    (xx, xy), (_, yy) = moves
    turned = frame(ring, bars, (), {i: (-p[1] / r / r * each, p[0] / r / r * each, 0, 0, 0, 0)
                                    for i, p in enumerate(ring)}, stands)
    return {"front": 1.0 / xx, "side": 1.0 / yy, "least": 1.0 / (0.5 * (xx + yy) + math.hypot(0.5 * (xx - yy), xy)),
            "twist": len(ring) * r / sum((p[0] * m[1] - p[1] * m[0]) / r for p, m in zip(ring, turned))}


# The open crown with its metal neck and nylon hub: its slowest sway and its twist. From cad/crown_grip.json.
TODAY = {"sway_hz": 30.0, "twist_hz": 31.1, "kg": oc.Frame().load}


def shakes(carried: float) -> dict[str, float]:
    """Sway and twist in Hz with ``carried`` kg on the fins: the open crown's as calculated from its real parts, plus
    what the hole through the top adds. The load is taken to lie as high and as wide as that crown's."""
    out = {}
    for name, ways in (("sway", ("front", "side", "least")), ("twist", ("twist",))):
        # More give than the closed top, as a share of all that the fins and the closed top give.
        gives = (math.tau * TODAY[f"{name}_hz"]) ** -2 / TODAY["kg"]  # mm/N x 1e-3, or the same about the staff
        about = 1.0 if name == "sway" else 0.5 * GEN1.top[-1][0] ** 2
        softer = max(1.0 / top_stiffness(True, glued)[w] - 1.0 / top_stiffness(False, glued)[w]
                     for w in ways for glued in (False, True))
        out[name] = 1.0 / (math.tau * math.sqrt(carried * (gives + 1e-3 * about * softer)))
    return out


# --- report ---------------------------------------------------------------------------------------------------------

ELS = (-40, -30, -20, -10, 0, 10, 20, 30, 40)
STEERS = (5.0, 10.0, 15.0)


def _by(keys: Iterable, make: Callable) -> dict[str, object]:
    return {f"{k:g}": make(k) for k in keys}


def report() -> dict:
    scope = Periscope()
    share, off = scope.best()
    small, small_off = scope.crop()
    best, turn = todays_best()
    ring = through(RING_HOLES)
    return {
        "picture": {"wide_deg": math.degrees(PROJ.fov_h), "high_deg": math.degrees(PROJ.fov_v),
                    "corner_deg": math.degrees(math.atan(CORNER)), "at_height_mm": _by((62, 76, 92, 113), half),
                    "far": _by((1, 2, 3, 5), picture)},
        "today": {"past_the_tray": best, "tray_at_deg": turn, "through_hub": 0.0},
        "A": {"straight": straight(), "swept": swept(),
              "parked": beside() | {"ring_play_deg": ring_play(), "ring_at_90": parked_at(90.0)},
              "round_hole": {f"{r:g} at {z:g}": through([(r, z)]) for r, z in ((37.5, 72), (49.3, 72), (53, 113))},
              "limits_deg": oc.aims(FLASH), "limits_open_deg": oc.aims(GEN1), "between_deg": between(),
              "out": _by(ELS, lambda el: wall_light(FLASH, (el,))[el]),
              "out_open": _by(ELS, lambda el: wall_light(GEN1, (el,))[el]),
              "leaves_from_mm": {"open": leaves_from(GEN1), "flash": leaves_from(FLASH)}},
        "B": {"pod_mm": scope.pod, "share": share, "offset_mm": off, "crop": small, "crop_offset_mm": small_off,
              "crop_deg": crop(small)["size_deg"], "path_mm": scope.path(off), "crown_across_mm": scope.crown_across(),
              "smallest_pod_across_mm": Periscope(pod=12.0).crown_across(), "mirrors_mm": scope.mirrors(off),
              "second_glass_g": scope.grams(off)},
        "C": {"glass_mm": {f"{90 - s:g}": glass_for(90 - s) for s in (15, 25, 30, 40, 60)}, "risley": risley(15.0),
              "steered": {w: _by(STEERS, lambda s, w=w: steered(s, w) / ring) for w in ("wide", "high")},
              "crop": _by((0.75, 0.5, 0.33), crop)},
        "clicks": clicking() | {"coarsest_deg": coarsest_click(), "slip": slip()},
        "sensors": {"ring_sees": _by((1.0, 2.0, 5.0), ring_sees),
                    "camera_from_m": covered_from(AXIAL_CAMERA, AXIAL_VIEW, False),
                    "ranger_from_m": covered_from(RANGER, RANGER_VIEW, True),
                    "mask_error_mm": _by((0.5, 1.0, 3.0), eye_mask_error)},
        "eyes": eyes(), "hold": hold(),
        "stiffness": {f"{'hollow' if h else 'closed'}, deck {'glued' if g else 'loose'}": top_stiffness(h, g)
                      for h in (False, True) for g in (False, True)} | {"rigid": oc.Frame().sideways()},
    }
