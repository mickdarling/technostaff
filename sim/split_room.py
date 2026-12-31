"""Several people, each with a window of their own: who owns which piece of wall.

A wall shows one picture, but a room has several walls. Every tracked viewer gets the wall they
look at, drawn for their eyes. Numbers for section 6 of docs/HOLODECK_PARALLAX.md:

1. zones      each small patch of wall goes to the viewer whose gaze is nearest to it
2. exact      what each owner sees in their own zone, checked through the graphics matrix
3. overlap    three ways to share when two gazes meet on one wall, and what each costs
4. changes    a director that picks one of them and does not flicker between two
5. eyes       every tracked eye stays dark, whoever owns the light that would reach it
6. projectors what it takes to light two walls at once

``python3 -m sim volume --tables`` draws the figures and prints the tables.
"""

from __future__ import annotations

import math
from collections.abc import Iterable, Sequence
from dataclasses import dataclass, field
from functools import lru_cache

from .antimap import MaskPolicy
from .holodeck import CINEBEAM
from .parallax import (
    EYE_HEIGHT,
    FRONT,
    LIMIT,
    TILES_4K,
    Tile,
    Wall,
    drawn_at,
    fair_view,
    gen1_tile,
    off_axis,
    shadow,
    shared_depth,
    through,
    tile_toward,
)
from .turret import DRAG, GAP, MOTOR
from .vec import Vec, add, angle_between, dot, norm, scale, sub, unit

CORE = math.radians(30.0)  # half-angle a person looks round in without turning the head far, assumed
FADE = math.radians(10.0)  # a margin past that, still drawn for them
SEAM = math.radians(25.0)  # depth is back in full once a patch is this much nearer to one gaze than the other
CELL = 0.10  # m, one patch of wall
HALF_WIDE, HALF_LONG = 2.25, 3.0  # m: the room is 4.5 x 6
STAFF = (2.0, 0.0, 1.65)

ROOM = {
    "north": FRONT,
    "east": Wall((HALF_WIDE, HALF_LONG, 0.1), (0.0, -1.0, 0.0), (0.0, 0.0, 1.0), 2 * HALF_LONG, 2.5),
    "south": Wall((HALF_WIDE, -HALF_LONG, 0.1), (-1.0, 0.0, 0.0), (0.0, 0.0, 1.0), 2 * HALF_WIDE, 2.5),
    "west": Wall((-HALF_WIDE, -HALF_LONG, 0.1), (0.0, 1.0, 0.0), (0.0, 0.0, 1.0), 2 * HALF_LONG, 2.5),
}


@dataclass(frozen=True)
class Viewer:
    """Someone in the room: the point midway between the eyes, and what they look at."""

    name: str
    eye: Vec
    target: Vec

    @property
    def gaze(self) -> Vec:
        return unit(sub(self.target, self.eye))

    def off_gaze(self, x: Vec) -> float:
        """Radians between where they look and ``x``."""
        return angle_between(self.gaze, sub(x, self.eye))


# --- 1. zones -------------------------------------------------------------------------------------

@dataclass(frozen=True)
class Patch:
    """One patch of wall and what is drawn there."""

    wall: str
    at: Vec
    owner: str | None  # None: nobody looks here, so it is background
    drawn_for: Vec | None
    depth: float = 1.0  # share of the scene's depth


def patches(walls: Iterable[str] = ROOM) -> list[tuple[str, Vec]]:
    """The middle of every patch."""
    out = []
    for name in walls:
        wall = ROOM[name]
        n, m = round(wall.width / CELL), round(wall.height / CELL)
        out += [(name, wall.point((i + 0.5) * wall.width / n, (j + 0.5) * wall.height / m))
                for j in range(m) for i in range(n)]
    return out


def claims(viewers: Sequence[Viewer], x: Vec) -> list[tuple[float, Viewer]]:
    """Everyone whose gaze reaches ``x``, nearest gaze first."""
    got = [(v.off_gaze(x), v) for v in viewers]
    return sorted(((a, v) for a, v in got if a <= CORE + FADE), key=lambda c: (c[0], c[1].name))


def smooth(x: float) -> float:
    x = min(1.0, max(0.0, x))
    return x * x * (3.0 - 2.0 * x)


def split(viewers: Sequence[Viewer], x: Vec, wall: str, place: Wall | None = None) -> Patch:
    """The nearest gaze owns the patch. Its depth flattens toward another viewer's zone, to nothing at the seam.

    A picture without depth is the same for everybody, so the two pictures meet there without a jump. The depth is back
    in full after ``SEAM``, or sooner: where the other's view ends. Or that edge would tear the owner's picture.
    """
    got = claims(viewers, x)
    if not got:
        return Patch(wall, x, None, None)
    near, owner = got[0]
    margin = got[1][0] - near if len(got) > 1 else math.inf
    return Patch(wall, x, owner.name, owner.eye, smooth(margin / max(1e-6, min(SEAM, CORE + FADE - near))))


def lock(viewers: Sequence[Viewer], x: Vec, wall: str, place: Wall | None = None) -> Patch:
    """Whoever comes first in the list keeps everything they look at."""
    for v in viewers:
        if v.off_gaze(x) <= CORE + FADE:
            return Patch(wall, x, v.name, v.eye)
    return Patch(wall, x, None, None)


def blend(viewers: Sequence[Viewer], x: Vec, wall: str, place: Wall | None = None) -> Patch:
    """One picture for everybody who looks at this wall, drawn for the point between them with less depth.

    ``place``: where the wall really is. Without it, ``wall`` is one of the study's own room.
    """
    place = place or ROOM[wall]
    here = [v for v in viewers if looks_at(v, place)]
    if not claims(viewers, x):
        return Patch(wall, x, None, None)
    if len(here) < 2:
        return split(viewers, x, wall)
    middle, depth = common(tuple(v.eye for v in here), place)
    return Patch(wall, x, "+".join(v.name for v in here), middle, depth)


@lru_cache(maxsize=256)
def common(eyes: tuple[Vec, ...], wall: Wall) -> tuple[Vec, float]:
    """The shared point, and the depth that keeps everyone within ``parallax.LIMIT``."""
    middle = fair_view(eyes)
    return middle, shared_depth(eyes, middle, wall=wall)


@lru_cache(maxsize=1024)
def looks_at(v: Viewer, wall: Wall) -> bool:
    """Does the wall hold any of the middle of someone's view?"""
    return any(v.off_gaze(x) <= CORE for x in _coarse(wall))


def _coarse(wall: Wall) -> list[Vec]:
    n, m = max(1, round(wall.width / 0.25)), 10
    return [wall.point((i + 0.5) * wall.width / n, (j + 0.5) * wall.height / m)
            for i in range(n) for j in range(m)]


RULES = {"seam": split, "lock": lock, "shared": blend}


def plan(viewers: Sequence[Viewer], rule: str = "seam", walls: Iterable[str] = ROOM) -> list[Patch]:
    """What is drawn on every patch of the room."""
    return [RULES[rule](viewers, x, name) for name, x in patches(walls)]


# --- 2. exact -------------------------------------------------------------------------------------

def belongs(p: Patch, depth: float) -> Vec:
    """The virtual point drawn on this patch: ``depth`` metres behind the wall, or less where it is flattened."""
    wall = ROOM[p.wall]
    distance = dot(sub(p.drawn_for, wall.corner), wall.normal)
    return add(p.at, scale(sub(p.at, p.drawn_for), p.depth * depth / distance))


def error(v: Viewer, p: Patch, depth: float = 1.0) -> float:
    """Radians between where ``v`` sees that point drawn and where it belongs."""
    return angle_between(sub(p.at, v.eye), sub(belongs(p, depth), v.eye))


def exactness(viewers: Sequence[Viewer], drawn: Sequence[Patch],
              depths: Sequence[float] = (0.25, 1.0, 10.0, 1000.0)) -> dict[str, float]:
    """Millimetres on the wall between each owner's picture and the truth, by the graphics card's own matrix.

    Only patches drawn for one viewer at full depth count. The virtual point is found by geometry from
    the owner's eye, and drawn again through ``off_axis``. Both must give the same spot.
    """
    out = {}
    for v in viewers:
        matrices = {name: off_axis(w, v.eye) for name, w in ROOM.items()
                    if dot(sub(v.eye, w.corner), w.normal) > 0.05}
        worst = 0.0
        for p in drawn:
            if p.owner != v.name or p.depth < 1.0:
                continue
            u = ROOM[p.wall].coordinates(p.at)
            for d in depths:
                got = through(matrices[p.wall], ROOM[p.wall], belongs(p, d))
                worst = max(worst, 1e3 * math.dist(got, u))
        out[v.name] = worst
    return out


# --- 3. overlap -----------------------------------------------------------------------------------

def core_of(v: Viewer, drawn: Sequence[Patch]) -> list[Patch]:
    """What someone looks at: patches inside the middle of their view."""
    return [p for p in drawn if v.off_gaze(p.at) <= CORE]


EXACT = math.radians(0.1)


def judged(v: Viewer, drawn: Sequence[Patch], depth: float = 1.0) -> dict[str, float]:
    """How right the picture is over the middle of someone's view."""
    seen = core_of(v, drawn)
    errors = sorted(error(v, p, depth) for p in seen if p.drawn_for)
    whole = [p for p in seen if p.drawn_for and p.depth > 0.999 and error(v, p, depth) < EXACT]
    return {"exact": len(whole) / len(seen),
            "worst_deg": math.degrees(errors[min(len(errors) - 1, int(0.95 * len(errors)))]),
            "mean_deg": math.degrees(sum(errors) / len(errors)),
            "depth": sum(p.depth for p in seen) / len(seen)}


def jump(viewers: Sequence[Viewer], rule: str, wall: str, depth: float = 1.0) -> float:
    """Largest break, in degrees, that a straight line shows where one viewer's zone meets the next.

    A virtual point at the seam is drawn once for each neighbour. Seen by the owner of one side,
    the two drawings are this far apart. The seam is found to a tenth of a millimetre.
    """
    by, decide = {v.name: v for v in viewers}, RULES[rule]
    drawn = plan(viewers, rule, (wall,))
    across = round(ROOM[wall].width / CELL)
    worst = 0.0
    for p, q in zip(drawn, drawn[1:]):
        if p.at[2] != q.at[2] or not p.owner or not q.owner or p.owner == q.owner:
            continue
        for _ in range(10):
            mid = decide(viewers, scale(add(p.at, q.at), 0.5), wall)
            p, q = (mid, q) if mid.owner == p.owner else (p, mid)
        if not q.owner:
            continue
        other = drawn_at(ROOM[wall], q.drawn_for, belongs(p, depth))
        worst = max(worst, angle_between(sub(p.at, by[p.owner].eye), sub(other, by[p.owner].eye)))
    assert across * round(ROOM[wall].height / CELL) == len(drawn)
    return math.degrees(worst)


def shared_view(a: Viewer, b: Viewer, drawn: Sequence[Patch]) -> float:
    """Share of the smaller of two views that the other person is looking at too."""
    mine, theirs = ({p.at for p in core_of(v, drawn)} for v in (a, b))
    return len(mine & theirs) / min(len(mine), len(theirs))


SIDE_BY_SIDE = 1.2  # m between two people who start by looking at different parts of one wall
STOOD_BACK = 2.2  # m from that wall


def converging(gap: float, back: float = STOOD_BACK, apart: float = SIDE_BY_SIDE) -> tuple[Viewer, Viewer]:
    """Two people in front of the west wall whose gazes land ``gap`` metres apart on it."""
    x = -HALF_WIDE + back
    return tuple(Viewer(name, (x, s * 0.5 * apart, EYE_HEIGHT), (-HALF_WIDE, s * 0.5 * gap, 1.45))
                 for name, s in (("A", -1), ("B", 1)))


GAPS = (4.0, 3.5, 3.0, 2.5, 2.0, 1.5, 1.0, 0.5, 0.0)  # m


def meeting(gap: float, **where) -> dict:
    """Every rule at one separation."""
    pair = converging(gap, **where)
    out: dict = {}
    for rule in RULES:
        drawn = plan(pair, rule, ("west",))
        out["overlap"] = shared_view(*pair, drawn)
        out[rule] = {v.name: judged(v, drawn) for v in pair}
        if rule != "shared":
            out[rule]["jump_deg"] = jump(pair, rule, "west")
    return out


# --- 4. changes -----------------------------------------------------------------------------------

JOIN, PART = 0.45, 0.30  # overlap at which two views become one, and at which they come apart again


@dataclass
class Director:
    """Chooses how each pair shares, slowly, so that a glance does not change anybody's picture."""

    patience: float = 1.0  # s a new state has to last
    fade: float = 1.5  # s to dissolve from one picture to the other
    rule: str = "seam"
    mixing: float = 1.0  # 1 when the dissolve is over
    _wish: str = "seam"
    _since: float = 0.0
    _time: float = 0.0
    changes: list[tuple[float, str]] = field(default_factory=list)

    def step(self, now: float, overlap: float) -> tuple[str, float]:
        """(rule in force, how far its dissolve has got)."""
        limit = PART if self.rule == "shared" else JOIN
        wish = "shared" if overlap > limit else "seam"
        if wish != self._wish:
            self._wish, self._since = wish, now
        if self._wish != self.rule and now - self._since >= self.patience:
            self.rule, self.mixing = self._wish, 0.0
            self.changes.append((now, self.rule))
        self.mixing = min(1.0, self.mixing + max(0.0, now - self._time) / self.fade)
        self._time = now
        return self.rule, self.mixing


# --- 5. eyes --------------------------------------------------------------------------------------

HEAD, EYE = MaskPolicy().head_radius, MaskPolicy().eye_radius


def dark(source: Vec, toward: Vec, eyes: Sequence[Vec], radius: float = HEAD) -> bool:
    """True if a ray passes within ``radius`` of any tracked eye. Nothing about ownership is asked."""
    d = unit(sub(toward, source))
    for e in eyes:
        rel = sub(e, source)
        along = dot(rel, d)
        if norm(rel) <= radius or (along > 0.0 and norm(sub(rel, scale(d, along))) <= radius):
            return True
    return False


def lit(source: Vec, drawn: Sequence[Patch], eyes: Sequence[Vec], radius: float = HEAD) -> list[Patch]:
    """The last step before light: whatever the plan says, patches behind an eye are left out."""
    return [p for p in drawn if not dark(source, p.at, eyes, radius)]


def lost_to_masks(source: Vec, viewers: Sequence[Viewer], radius: float) -> dict[str, float]:
    """Share of each viewer's own view that the masks round everybody's eyes leave dark."""
    drawn, eyes = plan(viewers), [v.eye for v in viewers]
    kept = {p.at for p in lit(source, drawn, eyes, radius)}
    return {v.name: 1.0 - sum(p.at in kept for p in core_of(v, drawn)) / len(core_of(v, drawn)) for v in viewers}


def facing(source: Vec, v: Viewer) -> float:
    """Degrees between a gaze and the staff: under 90 the light comes from in front."""
    return math.degrees(v.off_gaze(source))


def others(v: Viewer, drawn: Sequence[Patch], reach: float = math.radians(90.0)) -> dict[str, float]:
    """How much of someone's view, out to ``reach``, moves for somebody else, and how far to the side it starts."""
    seen = [(v.off_gaze(p.at), p) for p in drawn]
    seen = [(a, p) for a, p in seen if a <= reach]
    foreign = [a for a, p in seen if p.owner not in (None, v.name)]
    return {"share": len(foreign) / len(seen), "from_deg": math.degrees(min(foreign)) if foreign else math.inf}


# --- 6. projectors ----------------------------------------------------------------------------------

def field_of(source: Vec, points: Sequence[Vec]) -> tuple[float, float, float, float]:
    """(middle azimuth, width, lowest, highest) in radians of a set of points, seen from the staff."""
    middle = [sum(c) / len(points) for c in zip(*(unit(sub(p, source))[:2] for p in points))]
    base = math.atan2(middle[1], middle[0])
    around = [math.remainder(math.atan2(p[1] - source[1], p[0] - source[0]) - base, 2 * math.pi) for p in points]
    up = [math.asin(unit(sub(p, source))[2]) for p in points]
    return base + 0.5 * (min(around) + max(around)), max(around) - min(around), min(up), max(up)


def fan(source: Vec, target: Vec, count: int, portrait: bool = True) -> list[Tile]:
    """Gen 2 projectors side by side round one direction."""
    e = CINEBEAM
    size = (e.fov_v, e.fov_h, e.height, e.width) if portrait else (e.fov_h, e.fov_v, e.width, e.height)
    step = size[0] - TILES_4K.overlap
    return [tile_toward(source, target, *size, (k - 0.5 * (count - 1)) * step) for k in range(count)]


def lights(tiles: Sequence[Tile], x: Vec) -> bool:
    for t in tiles:
        at = t.pixel(x)
        if at and 0.0 <= at[0] <= t.width and 0.0 <= at[1] <= t.height:
            return True
    return False


def best(source: Vec, v: Viewer, seen: Sequence[Patch], count: int) -> list[Tile]:
    """``count`` projectors on what one person looks at, whichever way up covers more."""
    ways = [fan(source, v.target, count, portrait) for portrait in (True, False)]
    return max(ways, key=lambda tiles: sum(lights(tiles, p.at) for p in seen))


def served(viewers: Sequence[Viewer], source: Vec = STAFF) -> dict[str, float]:
    """Share of the middle of the view that is lit, for whoever gets least of it, by each set of projectors."""
    drawn = plan(viewers)
    seen = {v.name: core_of(v, drawn) for v in viewers}
    middle = scale(add(unit(sub(viewers[0].target, source)), unit(sub(viewers[-1].target, source))), 0.5)
    spare = 3 // len(viewers)
    sets = {
        "Gen 1: one window": [gen1_tile(source, viewers[0].target)],
        "Gen 2: three, in one fan": fan(source, add(source, (middle[0], middle[1], 0.0)), 3) if norm(middle) > 0.1
        else fan(source, viewers[0].target, 3),
        "Three, each aimed on its own": [t for v in viewers for t in best(source, v, seen[v.name], spare)],
        "Six, two or three for each person": [
            t for v in viewers for t in best(source, v, seen[v.name], 6 // len(viewers))]}
    return {name: min(sum(lights(tiles, p.at) for p in got) / len(got) for got in seen.values())
            for name, tiles in sets.items()}


def flip_torque(turn: float = math.pi / 2, inside: float = GAP, side: float = 0.075, mass: float = 0.042) -> float:
    """N m to turn the 75 mm mirror by ``turn``, start to stop, in the laser's dark gap between two frames."""
    return mass * side**2 / 12.0 * 4.0 * turn / inside**2


CASES: dict[str, tuple[Viewer, ...]] = {
    "Opposite walls": (Viewer("A", (-0.6, 0.6, EYE_HEIGHT), (-0.6, 3.0, 1.5)),
                       Viewer("B", (-0.6, -0.6, EYE_HEIGHT), (-0.6, -3.0, 1.5))),
    "Adjacent walls": (Viewer("A", (0.4, 0.9, EYE_HEIGHT), (0.4, 3.0, 1.5)),
                       Viewer("B", (-0.2, -0.6, EYE_HEIGHT), (-2.25, -0.6, 1.5))),
    "One long wall, 3.6 m apart": converging(3.6, 1.6, 3.6),
    "The same picture, side by side": converging(0.0),
    "Three people, three walls": (Viewer("A", (0.0, 1.0, EYE_HEIGHT), (0.0, 3.0, 1.5)),
                                  Viewer("B", (0.0, -1.0, EYE_HEIGHT), (0.0, -3.0, 1.5)),
                                  Viewer("C", (-0.7, 0.0, EYE_HEIGHT), (-2.25, 0.0, 1.5))),
}
PLACES = {"Between them, in the middle of the room": (-0.6, 0.0, 1.65), "By the side wall, level with them": STAFF,
          "Behind one of them": (-0.6, -1.8, 1.65)}


def case(viewers: Sequence[Viewer], staff: Vec = STAFF) -> dict:
    drawn = plan(viewers)
    out = {"exact_mm": max(exactness(viewers, drawn).values()), "viewers": {}, "served": served(viewers, staff)}
    for v in viewers:
        zone = [p.at for p in core_of(v, drawn) if p.owner == v.name]
        middle, wide, low, high = field_of(staff, zone)
        tall = high - low
        out["viewers"][v.name] = judged(v, drawn) | {
            "zone_m2": len(zone) * CELL**2, "others": others(v, drawn), "azimuth_deg": math.degrees(middle),
            "wide_deg": math.degrees(wide), "tall_deg": math.degrees(tall),
            "distance_m": norm(sub(v.target, staff))}
    between = [math.degrees(angle_between(sub(a.target, staff), sub(b.target, staff)))
               for n, a in enumerate(viewers) for b in viewers[n + 1:]]
    out["between_deg"], out["fan_deg"] = max(between), math.degrees(TILES_4K.field[0])
    out["masked"] = {"head": lost_to_masks(staff, viewers, HEAD), "eyes": lost_to_masks(staff, viewers, EYE)}
    return out


def places(viewers: Sequence[Viewer] = CASES["Opposite walls"]) -> dict:
    """Where to stand the staff between two people with their backs to each other."""
    out = {}
    for name, at in PLACES.items():
        rows = {}
        for v, wall in zip(viewers, ("north", "south")):
            shades = [shadow(at, w.eye, ROOM[wall]) for w in viewers]
            rows[v.name] = {"facing_deg": facing(at, v), "shadow_m": sum(s[1] - s[0] for s in shades if s),
                            "masked": lost_to_masks(at, viewers, HEAD)[v.name]}
        out[name] = rows
    return out


def picture_at(distance: float) -> tuple[float, float]:
    """Metres one Gen 2 projector covers, straight on."""
    return 2 * distance * math.tan(0.5 * CINEBEAM.fov_h), 2 * distance * math.tan(0.5 * CINEBEAM.fov_v)


def report() -> dict:
    """Everything the page quotes."""
    pace = {}
    for name, overlaps in (("jitters about the limit", lambda t: 0.44 + 0.05 * math.sin(9.0 * t)),
                           ("a one-second glance", lambda t: 0.9 if 3.0 < t < 3.9 else 0.0),
                           ("comes over and stays", lambda t: 0.9 if t > 3.0 else 0.0)):
        d = Director()
        for k in range(601):
            d.step(k / 60.0, overlaps(k / 60.0))
        pace[name] = {"changes": len(d.changes), "at_s": [t for t, _ in d.changes]}
    return {
        "limit_deg": math.degrees(LIMIT), "core_deg": math.degrees(CORE), "seam_deg": math.degrees(SEAM),
        "cases": {name: case(v) for name, v in CASES.items()},
        "meeting": {f"{g:g}": meeting(g) for g in GAPS},
        "director": pace,
        "places": places(),
        "one_projector_m": picture_at(3.0),
        "flip": {"torque_Nm": flip_torque(), "gap_ms": 1e3 * GAP, "times_motor": flip_torque() / (MOTOR - DRAG)},
    }
