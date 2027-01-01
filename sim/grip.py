"""A grip with exchangeable controls for either hand: where thumb and fingertips land, what the holder sees of it, and
what carries the staff while the fingers play.

    python3 -m sim grip                # the numbers of docs/MODULAR_GRIP.md
    python3 -m sim grip --out docs/figures --tables

The hand is a string of known length round the shaft. Its length follows from the thickest rod that thumb and middle
finger can just close round, which has been measured on many people. On a thicker rod the two no longer meet, and the
gap between them says how far apart the controls have to be.

Axes of the grip, in mm: x ahead, y left, z up. z = 0 is the underside of the hook, on which the staff hangs. Angles are
in degrees from x, seen from above, counterclockwise. Everything is worked out for a right hand, which comes from behind
and lies on the right of the shaft. A left hand is its mirror image.
"""

from __future__ import annotations

import math
from dataclasses import dataclass

from .vec import Vec, dot, sub, unit

INCH = 25.4
G = 9.81
SHAFT = 50.8  # mm across
STAFF_KG, STAFF_CG = 4.60, 0.99  # the staff to build: cad.weights.to_build. m above the floor
GRIP_KG, GRIP_CG = 0.21, 1.18  # this grip with its heaviest set of controls: cad.modular_grip
LOAD_KG = STAFF_KG + GRIP_KG
LOAD_CG = (STAFF_KG * STAFF_CG + GRIP_KG * GRIP_CG) / LOAD_KG
HOOK_AT = 1.199  # m: the hook's underside. The rest hangs below the stop button


# --- people -----------------------------------------------------------------------------------------------------

# Middle and standard deviation in inches, women and men: NASA Anthropometric Source Book of 1978, as the US Department
# of Defense's ergonomics group reprints it:
# https://www.denix.osd.mil/ergo-wg/denix-files/sites/58/2016/04/AnthropometricGuidelines.doc
NASA = {"hand": ((7.2, 0.4), (7.5, 0.4)), "breadth": ((3.0, 0.2), (3.4, 0.2)), "index": ((2.7, 0.3), (3.0, 0.3)),
        "closes": ((1.7, 0.1), (1.9, 0.2)), "deep": ((1.1, 0.1), (1.3, 0.1)), "joint": ((0.6, 0.04), (0.7, 0.05)),
        "eye": ((59.6, 2.2), (64.7, 2.4)), "elbow": ((40.4, 1.4), (43.5, 1.8)), "forearm": ((12.6, 1.1), (14.2, 0.9)),
        "shoulders": ((15.4, 0.8), (17.9, 0.8))}
THUMB = 0.330  # of the hand's length: thumbs of 38 people, https://pmc.ncbi.nlm.nih.gov/articles/PMC5702813/
MIDDLE = 1.10  # middle finger over index finger. Assumed
FLAT = 0.85  # a finger's thickness over its breadth. Assumed
PAD = 9.0  # mm from the tip of a finger to the middle of its soft part
ARCHED = 0.75  # a finger that arches lands at this share of its full reach. Assumed
EASY = 0.9  # up to this share of its length the thumb arrives with its soft part


@dataclass(frozen=True)
class Person:
    """All sizes at the same percentile, which makes the small one smaller and the large one larger than most are."""

    name: str
    hand: float  # mm, wrist to middle fingertip
    breadth: float  # across the four knuckles
    index: float  # crease to tip
    closes: float  # thickest rod that thumb and middle finger still close round
    deep: float  # thickness of the palm behind the knuckles
    joint: float  # breadth of a finger's middle joint
    eye: float  # above the floor
    elbow: float
    forearm: float  # elbow to the middle of the fist
    shoulders: float

    @property
    def half(self) -> float:
        """From a finger's skin to its bones."""
        return 0.5 * FLAT * self.joint

    @property
    def thumb(self) -> float:
        return THUMB * self.hand

    @property
    def middle(self) -> float:
        return MIDDLE * self.index

    @property
    def palm(self) -> float:
        """From the root of the thumb round to the crease of the fingers, along the bones."""
        return math.pi * (self.closes + 2 * self.half) - self.thumb - self.middle


def person(name: str, man: bool, k: float) -> Person:
    return Person(name, **{key: INCH * (two[man][0] + k * two[man][1]) for key, two in NASA.items()})


PEOPLE = {"small": person("Small: 5 of 100 women are smaller", False, -1.645),
          "woman": person("Middle of women", False, 0.0), "man": person("Middle of men", True, 0.0),
          "large": person("Large: 5 of 100 men are larger", True, 1.645)}


# --- the grip ---------------------------------------------------------------------------------------------------

@dataclass(frozen=True)
class Grip:
    """What the hand touches. ``cad/scad/params.scad`` has the same numbers, and a test compares them."""

    palm_r: float = 28.9  # skin of the sleeves where no module sits
    skin_r: float = 32.6  # of the finger module's bars
    wheel_r: float = 38.4  # top of the scroll wheel
    bars: tuple[tuple[float, float], ...] = ((-21.4, -5.9), (-37.4, -26.4), (-56.9, -41.4))  # index, wheel, ring: z
    half_bar: float = 36.0  # degrees to each side of the module's middle
    stick: tuple[float, float] = (42.0, 20.4)  # its cap: from the axis, and up
    keys: tuple[float, float] = (36.9, 27.0)  # a button on each side of it: from the axis, and degrees
    screen: tuple[float, float, float] = (30.0, 20.5, 9.5)  # its seat, and radius and thickness of its housing
    screen_z: float = 24.4
    glass: float = 16.2  # radius of the part that shows
    wedge: float = 25.0  # degrees between the seat and the screen
    stop: tuple[float, float] = (37.4, 84.0)  # the red button, above the grip
    hook: tuple[float, float, float] = (30.1, 51.0, 30.0)  # inner and outer edge, and half its width in degrees
    turns: float = 90.0  # the finger ring goes this far to each side


GRIP = Grip()
PALM_AT = -90.0  # the middle of the palm is under a hook


def around(r: float, a: float, z: float) -> Vec:
    return r * math.cos(math.radians(a)), r * math.sin(math.radians(a)), z


def heights(p: Person) -> tuple[float, float, float, float]:
    """Middle of index, middle, ring and little finger, under the hook."""
    return tuple(-(2 * k + 1) / 8 * p.breadth for k in range(4))  # type: ignore[return-value]


def palm_ends(p: Person, turn: float = 0.0) -> tuple[float, float]:
    """Degrees: the thumb's root, and the crease of the fingers."""
    half = math.degrees(0.5 * p.palm / (GRIP.palm_r + p.half))
    return PALM_AT + turn - half, PALM_AT + turn + half


def lands(p: Person, length: float, r: float = GRIP.skin_r, turn: float = 0.0) -> tuple[float, float]:
    """Degrees between which a finger's soft part can press: arched, and stretched round the shaft."""
    start = palm_ends(p, turn)[1]
    far = math.degrees((length - PAD) / (r + p.half))
    return start + ARCHED * far, start + far


def ring_at(p: Person, turn: float = 0.0) -> float:
    """Where to set the finger ring, in degrees from straight ahead: the wheel under the middle finger's soft part,
    a little short of full stretch."""
    near, far = lands(p, p.middle, turn=turn)
    return max(-GRIP.turns, min(GRIP.turns, near + 0.7 * (far - near)))


def thumb_root(p: Person, turn: float = 0.0) -> Vec:
    return around(GRIP.palm_r + p.half, palm_ends(p, turn)[0], heights(p)[0])


def thumb_targets(wedge: float | None = None) -> dict[str, Vec]:
    wedge = GRIP.wedge if wedge is None else wedge
    mid, (one, two) = screen_at(wedge), _across(wedge)
    ends = [tuple(mid[k] + 12.0 * (a * one[k] + b * two[k]) for k in range(3))
            for a, b in ((1, 0), (-1, 0), (0, 1), (0, -1))]
    near, far = (f(ends, key=lambda q: math.dist(q, (-20.0, -25.0, -12.0))) for f in (min, max))
    return {"Thumbstick": (-GRIP.stick[0], 0.0, GRIP.stick[1]),
            "Button beside it": around(GRIP.keys[0], 180.0 + GRIP.keys[1], GRIP.stick[1]),
            "Screen, near side": near, "Screen, middle": mid, "Screen, far side": far,  # type: ignore
            "Red stop button": (-GRIP.stop[0], 0.0, GRIP.stop[1])}


def verdict(share: float) -> str:
    return "yes" if share <= EASY else "tip" if share <= 1.0 else "no"


def thumb_share(p: Person, at: Vec, turn: float = 0.0) -> float:
    """Way to ``at`` over the thumb's length. In a straight line: a real thumb bends and needs a few mm more."""
    return math.dist(thumb_root(p, turn), at) / p.thumb


def fingers(p: Person, turn: float = 0.0) -> dict[str, bool]:
    """Does each of the three fingers find its control, with the ring set for this hand?"""
    at, z, half = ring_at(p, turn), heights(p), 0.5 * p.joint
    out = {}
    for name, length, height, (low, high), reach in (
            ("index", p.index, z[0], GRIP.bars[0], GRIP.half_bar),
            ("middle", p.middle, z[1], GRIP.bars[1], 6.0),
            ("ring", 1.02 * p.index, z[2], GRIP.bars[2], GRIP.half_bar)):
        near, far = lands(p, length, turn=turn)
        across = min(height + half, high) - max(height - half, low)  # mm of the finger on the control
        out[name] = near <= at + reach and far >= at - reach and across > 0.4 * min(p.joint, high - low)
    return out


def spare(p: Person) -> tuple[float, float]:
    """How far the hand may turn round the shaft, in degrees, before the thumb or a finger loses its control."""
    def good(turn: float) -> bool:
        return (thumb_share(p, thumb_targets()["Thumbstick"], turn) <= 1.0 and all(fingers(p, turn).values())
                and -GRIP.turns < ring_at(p, turn) < GRIP.turns)

    ends = []
    for way in (-1, 1):
        turn = 0
        while abs(turn) < 60 and good(turn + way):
            turn += way
        ends.append(float(turn))
    return ends[0], ends[1]


def one_side(p: Person) -> dict[str, float]:
    """All controls within the thumb's reach instead: how long a thumb would have to be for the finger module's three
    controls and the stick, if they stood one above the other on the thumb's side. mm."""
    stick = thumb_targets()["Thumbstick"]
    rows = [(stick[0], 0.0, stick[2] + 24.0 * k) for k in range(4)]
    return {"needs": max(math.dist(thumb_root(p), at) for at in rows) / EASY, "has": p.thumb}


# --- what the holder sees -----------------------------------------------------------------------------------------

EYE_AHEAD = 80.0  # mm from the elbow, when it hangs beside the body, forward to the eyes. Assumed
# mm that the elbow is ahead of the body, and degrees that the forearm is turned inward. Assumed
HOLDS = {"arm a little ahead": (150.0, 30.0), "elbow at the body": (0.0, 0.0)}
ROLL = 45.0  # the wedge looks up and inward alike. Turned over to the other side for a left hand


def eye(p: Person, hold: str = "arm a little ahead") -> Vec:
    """Seen from a grip that stands upright in a hand with a straight wrist. Inward is +y, for a right hand."""
    ahead, turned = HOLDS[hold]
    up = 1000.0 * HOOK_AT - 0.5 * p.breadth - p.elbow - 0.4 * ahead  # an elbow that goes forward goes up as well
    level = math.sqrt(p.forearm**2 - up**2)
    c, s = math.cos(math.radians(turned)), math.sin(math.radians(turned))
    x, y = EYE_AHEAD - ahead - level * c, 0.5 * p.shoulders - level * s
    return x * c + y * s, y * c - x * s, p.eye - 1000.0 * HOOK_AT


def facing(wedge: float) -> Vec:
    """The way the screen looks, for a right hand."""
    a, r = math.radians(wedge), math.radians(ROLL)
    return -math.cos(a), math.sin(a) * math.sin(r), math.sin(a) * math.cos(r)


def screen_at(wedge: float) -> Vec:
    """Middle of the screen's face. Its housing stands with one edge on a flat seat and leans on the wedge."""
    n, a = facing(wedge), math.radians(wedge)
    seat, radius, thick = GRIP.screen[0], GRIP.screen[1], GRIP.screen[2]
    return -(seat + radius * math.sin(a)) + thick * n[0], thick * n[1], GRIP.screen_z + thick * n[2]


def _across(wedge: float) -> tuple[Vec, Vec]:
    """Two directions in the screen's face, square to each other."""
    n = facing(wedge)
    side = unit((n[1], -n[0], 0.0))
    return side, (n[1] * side[2] - n[2] * side[1], n[2] * side[0] - n[0] * side[2], n[0] * side[1] - n[1] * side[0])


def slant(p: Person, wedge: float, hold: str = "arm a little ahead") -> float:
    """Degrees between the line of sight and straight at the screen."""
    return math.degrees(math.acos(dot(facing(wedge), unit(sub(eye(p, hold), screen_at(wedge))))))


LETTER = math.radians(20.0 / 60.0)  # a capital letter that reads easily. A common rule for screens
LINE = 1.5  # from one line to the next, in letters


def text(p: Person, wedge: float, hold: str = "arm a little ahead") -> dict[str, float]:
    """How tall a letter has to be on the screen, and how many lines of such letters fit across its middle."""
    far = math.dist(eye(p, hold), screen_at(wedge))
    tall = far * LETTER / math.cos(math.radians(slant(p, wedge, hold)))
    return {"far_mm": far, "letter_mm": tall, "lines": 2.0 * GRIP.glass / (LINE * tall)}


def _gap(a: Vec, b: Vec, c: Vec, d: Vec) -> float:
    """Shortest way between two straight pieces a-b and c-d."""
    u, v, w = sub(b, a), sub(d, c), sub(a, c)
    uu, uv, vv, uw, vw = dot(u, u), dot(u, v), dot(v, v), dot(u, w), dot(v, w)
    det = uu * vv - uv * uv
    s = 0.0 if det < 1e-9 else max(0.0, min(1.0, (uv * vw - vv * uw) / det))
    t = max(0.0, min(1.0, (uv * s + vw) / vv))
    s = max(0.0, min(1.0, (uv * t - uw) / uu))
    return math.dist([a[i] + s * u[i] for i in range(3)], [c[i] + t * v[i] for i in range(3)])


def seen(p: Person, wedge: float) -> float:
    """Share of the screen that the thumb does not hide while it touches the middle."""
    look, root, mid, n = eye(p), thumb_root(p), screen_at(wedge), facing(wedge)
    tip = tuple(mid[i] + p.half * n[i] for i in range(3))
    one, two = _across(wedge)
    free, spots = 0, 0
    for i in range(15):
        for j in range(15):
            u, v = GRIP.glass * (2 * (i + 0.5) / 15 - 1), GRIP.glass * (2 * (j + 0.5) / 15 - 1)
            if math.hypot(u, v) < GRIP.glass:
                spots += 1
                at = tuple(mid[k] + u * one[k] + v * two[k] for k in range(3))
                free += _gap(at, look, root, tip) > 0.5 * p.joint  # type: ignore[arg-type]
    return free / spots


def sees_fingers(p: Person, hold: str = "arm a little ahead") -> float:
    """Degrees between the line of sight and straight at the finger module. Above 90 it is out of sight."""
    at = ring_at(p)
    spot = around(GRIP.skin_r, at, sum(GRIP.bars[1]) / 2)
    return math.degrees(math.acos(dot(around(1.0, at, 0.0), unit(sub(eye(p, hold), spot)))))


def juts(wedge: float) -> float:
    """How far the screen's outermost edge stands from the shaft's axis."""
    mid, n = screen_at(wedge), facing(wedge)
    return -mid[0] + GRIP.screen[1] * math.sqrt(1.0 - n[0] ** 2)


WEDGES = (0.0, 15.0, 25.0, 35.0)


# --- what carries the staff ---------------------------------------------------------------------------------------

RUB = 0.5  # skin on rubber or cork. 0.3 when wet
SPREAD = 0.6  # share of the hook that really presses. Assumed
MILD, SORE = 100.0, 200.0  # kPa. Discomfort begins about here at the ball of the thumb, and in the palm:
# https://www.mdpi.com/2313-7673/10/8/519
STRAP = (25.0, 75.0)  # mm: wide, and lying on the back of the hand


def hook_centre() -> tuple[float, float]:
    """Area in mm2, and how far its middle is from the shaft's axis."""
    r0, r1, half = GRIP.hook
    a = math.radians(half)
    return a * (r1**2 - r0**2), 2.0 / 3.0 * (r1**3 - r0**3) / (r1**2 - r0**2) * math.sin(a) / a


def carried(p: Person, mass: float = LOAD_KG) -> dict[str, float]:
    """A staff off the floor, standing still, hanging on the hook."""
    weight = mass * G
    area, out = hook_centre()
    top, low = -heights(p)[0], 0.9 * p.breadth
    strap = weight * out / (low - (p.breadth - low))  # both ends pull alike, and the lower one helps the wrong way
    return {"N": weight, "kPa": 1e3 * weight / (SPREAD * area), "out_mm": out,
            "fingers_N": weight * out / (low - top), "strap_N": strap,
            "strap_kPa": 1e3 * 2 * strap / (STRAP[0] * STRAP[1]),
            "leans_deg": math.degrees(math.atan(out / (1000.0 * (HOOK_AT - LOAD_CG)))),
            "squeeze_N": weight / (2 * RUB), "squeeze_wet_N": weight / (2 * 0.3),
            "strap_alone_N": weight / (2 * RUB), "strap_alone_kPa": 1e3 * weight / RUB / (STRAP[0] * STRAP[1]),
            "wrist_Nm": weight * (0.4 * p.hand) / 1000.0}


SCREW_N = 300.0  # an M3 in a brass insert in nylon, tightened by hand. By estimate
OPENS_N = (60.0, 80.0)  # the strap's catch


def clamped(length: float = 66.0, screws: int = 2) -> dict[str, float]:
    """A sleeve of two halves on the shaft, with ``screws`` on each side."""
    pull = screws * SCREW_N
    return {"MPa": 2 * pull / (SHAFT * length), "holds_N": 0.3 * 2 * math.pi * pull,
            "needs_N": 3.0 * LOAD_KG * G}


# --- all of it ----------------------------------------------------------------------------------------------------

def report() -> dict:
    out: dict = {"people": {}}
    for key, p in PEOPLE.items():
        out["people"][key] = {
            "hand": p.hand, "breadth": p.breadth, "closes": p.closes, "thumb": p.thumb, "middle": p.middle,
            "palm_deg": list(palm_ends(p)), "middle_deg": list(lands(p, p.middle)), "ring_deg": ring_at(p),
            "fingers": fingers(p), "spare_deg": list(spare(p)), "one_side": one_side(p),
            "thumb_share": {n: thumb_share(p, at) for n, at in thumb_targets().items()},
            "slant_deg": {h: {f"{w:g}": slant(p, w, h) for w in WEDGES} for h in HOLDS},
            "text": {f"{w:g}": text(p, w) for w in WEDGES}, "seen": seen(p, GRIP.wedge),
            "fingers_slant_deg": {h: sees_fingers(p, h) for h in HOLDS},
            "carried": carried(p)}
    return out | {"juts_mm": {f"{w:g}": juts(w) for w in WEDGES}, "clamp": clamped(), "hook_mm2": hook_centre()[0]}
