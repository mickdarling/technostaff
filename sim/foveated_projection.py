"""A sharp picture that follows the gaze over a wide coarse one. Every derived number in
docs/FOVEATED_PROJECTION.md is here:

1. eye        how fine a picture the eye can use, away from where it looks
2. gain       sharpness and light in the small picture against the wide one
3. size       how big the sharp patch must be, for each way of tracking the gaze
4. mirror     how far, how wide, how hard to turn; what can be bought; what a wide beam costs in focus
5. time       jumps of the eyes against tracker, picture and mirror
6. steering   gaze, detail or both: how often the sharp patch is where it is wanted
7. seam       what shows at the edge, and what hides it
8. tripod     two projectors from a shop and a servo mirror
9. crown      one, two or three projectors: weight, power, risk

The steering and the pictures are not modelled twice: this study runs the code of
``mapping/foveated_renderer.py``, the same that drives the demo.

``python3 -m sim foveated`` prints the numbers and draws the figures.
"""

from __future__ import annotations

import math
import random
from collections.abc import Sequence
from dataclasses import dataclass, replace

from mapping.foveated_renderer import (
    COVER,
    FoveatedRig,
    Look,
    Pane,
    Steering,
    SteeringMirror,
    eased,
    folding,
    jump_seconds,
    jump_speed,
    light_of,
    onto,
    reflected,
)
from mapping.homography import apply, invert
from mapping.lens import Beam, Lens, View
from mapping.scene import Detail

from .holodeck import CINEBEAM, GREEN, HD309, Engine, black_lux, effective_ppd, focus_free_limit, lens_hazard, lux
from .holodeck import scanned_class2_lumens as class2_lumens
from .parallax import ARRANGEMENTS, EYE_HEIGHT, FRONT, TILES_4K, Wall, tile_toward
from .vec import Vec, add, angle_between, dot, norm, scale, sub, unit

STAFF = ARRANGEMENTS[2].staff  # ahead of the viewer and to one side
VIEWER: Vec = (0.0, 0.0, EYE_HEIGHT)
STAFF_AWAY = dot(sub(STAFF, FRONT.corner), FRONT.normal)  # m from the wall
VIEWER_AWAY = dot(sub(VIEWER, FRONT.corner), FRONT.normal)


# --- 1. the eye -----------------------------------------------------------------------------------

EYE_FINEST = 1.0 / 48.0  # degrees per stripe pair where one looks (Guenter et al. 2012)
EYE_SLOPE = 0.022  # more degrees per stripe pair, for each degree away from there: their careful value


def finest(away: float) -> float:
    """The finest stripe pair, in radians, that can be seen ``away`` radians from the line of sight."""
    return math.radians(EYE_FINEST + EYE_SLOPE * math.degrees(away))


def enough_beyond(ppd: float) -> float:
    """How far from the line of sight a picture of ``ppd`` pixels per degree is as fine as the eye can use."""
    return math.radians(max(0.0, (2.0 / ppd - EYE_FINEST) / EYE_SLOPE))


def pixels_the_eye_uses(field_h: float, field_v: float, cells: int = 200) -> tuple[float, float]:
    """(pixels if all of a field were as sharp as its middle, pixels the eye can use), for one fixed gaze."""
    full = used = 0.0
    step_h, step_v = field_h / cells, field_v / cells
    for i in range(cells):
        for j in range(cells):
            x, y = (i + 0.5) * step_h - 0.5 * field_h, (j + 0.5) * step_v - 0.5 * field_v
            full += step_h * step_v * (2.0 / finest(0.0)) ** 2
            used += step_h * step_v * (2.0 / finest(math.hypot(x, y))) ** 2
    return full, used


# --- 2. sharpness and light -----------------------------------------------------------------------

def narrowed(e: Engine, field_h: float, **changes) -> Engine:
    """The same projector behind a lens that makes its picture ``field_h`` wide. All its light goes with it."""
    return e.zoomed(math.tan(0.5 * e.fov_h) / math.tan(0.5 * field_h), **changes)


def stopped(e: Engine, aperture: float) -> Engine:
    """The same lens with its opening reduced: less light, more depth of focus."""
    if aperture >= e.aperture:
        return e
    return replace(e, aperture=aperture, lumens=e.lumens * (aperture / e.aperture) ** 2)


def as_seen(ppd: float, thrown: float = STAFF_AWAY, viewed: float = VIEWER_AWAY) -> float:
    """Pixels per degree for the viewer. Someone who stands farther off than the projector sees them smaller."""
    return ppd * viewed / thrown


WIDE = narrowed(CINEBEAM, math.radians(100.0))  # one 4K projector behind a strong wide lens
FULL_HD = replace(CINEBEAM, name="1080p DLP", width=1920, height=1080, shift=1)
NARROW = narrowed(FULL_HD, math.radians(34.0))


def gain(wide: Engine, narrow: Engine, thrown: float = STAFF_AWAY, viewed: float = VIEWER_AWAY,
         path: float | None = None) -> dict[str, float]:
    """``path`` is how far the narrow light travels, by way of the mirror, if not as far as the wide."""
    path = path or thrown
    a, b = as_seen(effective_ppd(wide, thrown), thrown, viewed), as_seen(effective_ppd(narrow, path), path, viewed)
    ratio = lux(narrow, path) / lux(wide, thrown)
    return {
        "wide_ppd_seen": a, "narrow_ppd_seen": b, "wide_arcmin": 60.0 / a, "narrow_arcmin": 60.0 / b,
        "wide_addressed_arcmin": 60.0 / as_seen(wide.nominal_ppd, thrown, viewed),
        "narrow_addressed_arcmin": 60.0 / as_seen(narrow.nominal_ppd, path, viewed),
        "sharper": b / a, "smaller": wide.solid_angle * thrown**2 / (narrow.solid_angle * path**2),
        "wide_lux": lux(wide, thrown), "narrow_lux": lux(narrow, path), "brighter": ratio,
        "lumens_to_match": narrow.lumens / ratio,
        "levels_left": 255.0 * min(1.0, 1.0 / ratio) ** (1.0 / 2.2),
        "narrow_width_m": 2.0 * path * math.tan(0.5 * narrow.fov_h),
        "narrow_height_m": 2.0 * path * math.tan(0.5 * narrow.fov_v),
        "eye_content_beyond_deg": math.degrees(enough_beyond(a)),
    }


LAMP_LIGHT = 5.0  # lux on the wall from the rest of the room, one lamp on in the evening


def grey_frame(wide: Engine, narrow: Engine, matched: bool, room: float, thrown: float = STAFF_AWAY,
               path: float | None = None) -> float:
    """How much lighter black is inside the narrow projector's frame than outside it, as a share.

    A chip never quite shuts its light off, so the whole frame glows a little, not only the round patch.
    ``matched``: a grey filter brings the narrow projector's white down to the wide one's.
    """
    path = path or thrown
    filtered = min(1.0, lux(wide, thrown) / lux(narrow, path)) if matched else 1.0
    return black_lux(narrow, path) * filtered / (black_lux(wide, thrown) + room)


# --- 3. how big the sharp patch must be -------------------------------------------------------------

@dataclass(frozen=True)
class GazeTracker:
    """What it takes to know where someone looks, at the distance of a living room.

    Makers give the mean angle between the true gaze and the measured one. For a round cloud of errors
    that is 1.25 times the spread each way.
    """

    name: str
    rate: float  # samples per second
    delay: float  # s from the middle of the exposure to an answer
    error: float  # rad, mean, stays the same until recalibrated
    noise: float  # rad, one sigma each way, differs from sample to sample
    wander: float = 0.0  # rad, one sigma each way, differs from look to look

    @property
    def bias(self) -> float:
        """One sigma each way."""
        return self.error / math.sqrt(0.5 * math.pi)


# A webcam's delay is 35 ms at 60 frames per second and 60 ms at 30, and finding the face takes 10 ms more.
TRACKERS = (
    GazeTracker("Glasses or a zoomed infrared camera, 120 Hz", 120.0, 0.008, math.radians(1.0), math.radians(0.3)),
    GazeTracker("Webcam 1 m from the face, 60 Hz", 60.0, 0.045, math.radians(4.0), math.radians(1.5)),
    GazeTracker("Webcam 1 m from the face, 30 Hz", 30.0, 0.070, math.radians(4.0), math.radians(1.5)),
    GazeTracker("Webcam across the room, 30 Hz: the head only", 30.0, 0.070, math.radians(4.0), math.radians(1.5),
                math.radians(8.0)),
)
FEATHER = math.radians(3.0)
FOVEA = math.radians(2.5)  # half of the 5 degrees over which the eye sees finest


def patch_radius(tracker: GazeTracker, wide_ppd_seen: float) -> float:
    """Half-angle of the sharp patch, as seen, that keeps the gaze and the fine part of sight inside it."""
    return (max(FOVEA, enough_beyond(wide_ppd_seen))
            + COVER * math.hypot(tracker.bias, tracker.wander, tracker.noise / 3.0))


def field_for(radius: float, thrown: float = STAFF_AWAY, viewed: float = VIEWER_AWAY) -> tuple[float, float]:
    """(width, height) of the 16:9 picture that holds a round patch and its soft edge. The height decides."""
    half = viewed * math.tan(radius + FEATHER) / thrown
    return 2.0 * math.atan(half * 16.0 / 9.0), 2.0 * math.atan(half)


ARM = 4.2e-3  # m from the centre of the cornea's curve to the pupil: 7.8 mm less 3.6 mm


def gaze_pixels(distance: float, field_h: float, width: int = 1280) -> float:
    """How far the pupil moves against its own glint, in camera pixels, for one degree of gaze."""
    return ARM * math.radians(1.0) / (2.0 * distance * math.tan(0.5 * field_h) / width)


def camera_field_for(distance: float, error_deg: float = 1.0, spot: float = 0.15, width: int = 1280) -> float:
    """The widest camera field that still tells ``error_deg`` of gaze, finding a spot to ``spot`` pixels."""
    pixel = ARM * math.radians(error_deg) / spot
    return 2.0 * math.atan(0.5 * width * pixel / distance)


# --- 4. the mirror ----------------------------------------------------------------------------------

def optical(tilt: float, incidence: float = math.radians(45.0)) -> tuple[float, float]:
    """How far the beam turns for a turn of the glass: (in the plane of the fold, across it).

    In the plane of the fold it is twice the turn. Across it the mirror helps less the more slanted it is.
    """
    return 2.0 * tilt, 2.0 * math.cos(incidence) * tilt


def coverage(narrow: Engine, staff: Vec = STAFF) -> dict[str, float]:
    """What the mirror has to do to carry the narrow picture over the whole of the front wall."""
    ahead = scale(FRONT.normal, -1.0)
    corners = [FRONT.point(u, v) for u in (0.0, FRONT.width) for v in (0.0, FRONT.height)]
    beams = [sub(c, staff) for c in corners]
    pan = [math.atan2(dot(d, FRONT.right), dot(d, ahead)) for d in beams]
    lift = [math.atan2(dot(d, FRONT.up), math.hypot(dot(d, FRONT.right), dot(d, ahead))) for d in beams]
    turn = max(pan) - min(pan) - narrow.fov_h  # the picture itself reaches the last half field
    nod = max(lift) - min(lift) - narrow.fov_v
    return {"pan_deg": math.degrees(turn), "lift_deg": math.degrees(nod),
            "tilt_pan_deg": math.degrees(0.5 * turn / optical(1.0)[0]),
            "tilt_lift_deg": math.degrees(0.5 * nod / optical(1.0)[1]),
            "nearest_m": dot(sub(staff, FRONT.corner), FRONT.normal), "farthest_m": max(map(norm, beams))}


def footprint(e: Engine, distance: float, incidence: float = math.radians(45.0),
              extra: float = 0.0) -> tuple[float, float]:
    """(along the slope, across it) in metres: the patch of glass that the whole beam needs.

    ``distance`` is from the lens opening to the glass and ``extra`` the turn of the glass away from
    ``incidence``. Every edge of the opening is followed along every edge of the picture.
    """
    i = incidence + extra
    along, across = [], []
    for k in range(24):
        a = 2.0 * math.pi * k / 24
        px, py = 0.5 * e.aperture * math.cos(a), 0.5 * e.aperture * math.sin(a)
        for sx in (-1.0, 1.0):
            for sy in (-1.0, 1.0):
                tx, ty = sx * math.tan(0.5 * e.fov_v), sy * math.tan(0.5 * e.fov_h)
                # The glass lies where ahead = distance + x tan(i), the ray where x = px + tx ahead.
                ahead = (distance + px * math.tan(i)) / (1.0 - tx * math.tan(i))
                along.append((px + tx * ahead) / math.cos(i))
                across.append(py + ty * ahead)
    return max(along) - min(along), max(across) - min(across)


def disc_inertia(diameter: float, thick: float, density: float = 2500.0) -> float:
    """kg m^2 of a round glass mirror about a line across it."""
    mass = density * 0.25 * math.pi * diameter**2 * thick
    return mass * (diameter**2 / 16.0 + thick**2 / 12.0)


def torque(inertia: float, turn: float, seconds: float) -> float:
    """N m to turn by ``turn`` and stop within ``seconds``, pushing half the way and braking the other half."""
    return inertia * 4.0 * turn / seconds**2


@dataclass(frozen=True)
class Glass:
    """A mirror that can be bought. ``None``: no page that was opened says."""

    name: str
    kind: str
    along: float  # m, the way the light slants across it
    across: float
    tilt: float | None  # rad each way, the smaller of its two axes
    time: str
    price: str


MIRRORS = (
    Glass("Mirrorcle 5 mm", "MEMS", 5.0e-3, 5.0e-3, math.radians(5.0), "not stated",
          "$1,059 each, two at least, plus driver"),
    Glass("Mirrorcle 7.5 mm", "MEMS", 7.5e-3, 7.5e-3, math.radians(1.15), "not stated",
          "$1,379 each, two at least, plus driver"),
    Glass("Optotune MR-15-30", "Voice coil", 15.0e-3, 15.0e-3, math.radians(25.0), "7 ms for 10° of the glass",
          "about C$4,088, plus $1,015 controller"),
    Glass("PI V-931", "Voice coil", 25.4e-3, 25.4e-3, math.radians(2.0), "20 ms for its whole travel", "on request"),
    Glass("Newport FSM-300", "Voice coil", 25.4e-3, 25.4e-3, math.radians(1.5), "not stated", "$12,667"),
    Glass("Thorlabs GVS012", "Two galvos", 14.1e-3, 10.0e-3, math.radians(5.0), "0.4 ms for a small step",
          "not stated"),
    Glass("ScannerMAX Compact 506, two", "Two galvos", 25.4e-3, 25.4e-3, math.radians(25.0),
          "0.8 ms for 2.5° with 10 mm glass", "$350 to $800, plus drivers"),
    Glass("Laser show set, 20 kpps", "Two galvos", 11.0e-3, 5.0e-3, None, "not stated", "$123"),
    Glass("Two Dynamixel XL330 and a 152 mm mirror", "Servos", 0.152, 0.152, math.radians(90.0),
          "about 60 to 120 ms, estimated", "$55, plus $20 to $62"),
)


def light_through(e: Engine, g: Glass, distance: float, tilt: float = 0.0) -> float:
    """Share of the projector's light the glass can take, with the lens stopped down until the beam fits.

    0 when the picture is too wide for the glass even through a pinhole.
    """
    lo, hi = 0.0, e.aperture
    for _ in range(40):
        mid = 0.5 * (lo + hi)
        along, across = footprint(replace(e, aperture=mid), distance, extra=tilt)
        lo, hi = (mid, hi) if along <= g.along and across <= g.across else (lo, mid)
    return (lo / e.aperture) ** 2 if lo > 1e-3 * e.aperture else 0.0


def judged(e: Engine, need: float) -> dict[str, dict]:
    """Every mirror on the list, for this projector and a glass that must tilt ``need`` each way."""
    return {g.name: {"reach": None if g.tilt is None else min(1.0, g.tilt / need),
                     "light_at_the_opening": light_through(e, g, 0.0, min(need, g.tilt or need)),
                     "light_60_mm_out": light_through(e, g, 0.06, min(need, g.tilt or need))} for g in MIRRORS}


def sharp_pupil(pixel: float) -> float:
    """Smallest lens opening whose own blur by diffraction stays within one pixel."""
    return 1.22 * GREEN / pixel


def focus_pupil(pixel: float, near: float, far: float) -> float:
    """Largest opening that keeps the blur within one pixel from ``near`` to ``far`` without refocusing."""
    return pixel / (0.5 * (1.0 / near - 1.0 / far))


def focus_depth(aperture: float, pixel: float, distance: float) -> tuple[float, float]:
    """Nearest and farthest distance in focus, with the lens set to ``distance``."""
    d = pixel / aperture
    return 1.0 / (1.0 / distance + d), (1.0 / (1.0 / distance - d) if d < 1.0 / distance else math.inf)


# --- 5. time ------------------------------------------------------------------------------------------

PICTURES = {  # s: draw, wait for the projector, and half of the time it is shown
    "240 Hz projector": (0.004, 0.0042, 0.0021),
    "60 Hz, one frame of lag": (0.008, 0.0167, 0.0083),
    "60 Hz, two frames of lag": (0.008, 0.0333, 0.0083),
}
TURNS = {"Fast steering mirror": 0.010, "Servo pan and tilt": 0.120}  # s for a jump of 10 degrees
NOTICED = 0.060  # s after the eyes land before a late sharp picture is noticed (Loschky and Wolverton 2007)


def late(tracker: GazeTracker, picture: str, mirror: str) -> dict[str, float]:
    """Seconds from the eyes' landing to a sharp picture there, on average.

    The mirror turns while the picture is being drawn and sent, so only the slower of the two counts.
    """
    seen = 0.5 / tracker.rate + tracker.delay
    drawn, turned = sum(PICTURES[picture]), TURNS[mirror]
    return {"see": seen, "picture": drawn, "mirror": turned, "total": seen + max(drawn, turned)}


# --- 6. steering ----------------------------------------------------------------------------------------

SPOTS = (  # what there is to look at: metres across and up on the front wall, weight, half size
    ("face of the one speaking", (1.55, 1.75), 1.0, 0.12), ("face of the one listening", (2.95, 1.70), 0.6, 0.12),
    ("page of text", (2.25, 1.15), 0.8, 0.22), ("lamp", (0.55, 1.95), 0.25, 0.10),
    ("door", (3.95, 1.20), 0.35, 0.30), ("something on the floor", (1.05, 0.35), 0.2, 0.15),
)


def details() -> list[Detail]:
    return [Detail(name, FRONT.point(*at), weight, size) for name, at, weight, size in SPOTS]


@dataclass(frozen=True)
class Glance:
    """One steady look: when it begins and ends, and where it rests. A jump leads to the next."""

    begin: float
    end: float
    toward: Vec


def glances(seconds: float, rng: random.Random, on_details: float = 0.70, eye: Vec = VIEWER) -> list[Glance]:
    """Someone looking round the wall. Each look lasts a third of a second or so."""
    spots = details()
    out: list[Glance] = []
    now, before = 0.0, None
    while now < seconds:
        if rng.random() < on_details:
            d = rng.choices(spots, [s.weight for s in spots])[0]
            at = add(d.at, (rng.gauss(0.0, 0.5 * d.radius), 0.0, rng.gauss(0.0, 0.5 * d.radius)))
        else:
            at = FRONT.point(rng.uniform(0.3, FRONT.width - 0.3), rng.uniform(0.3, FRONT.height - 0.3))
        toward = unit(sub(at, eye))
        if before is not None:
            now += jump_seconds(angle_between(before, toward))
        stay = min(1.2, max(0.12, rng.lognormvariate(math.log(0.30), 0.45)))
        out.append(Glance(now, now + stay, toward))
        now, before = now + stay, toward
    return out


def gaze_at(path: Sequence[Glance], t: float, k: int = 0) -> tuple[Vec, float, int]:
    """(where the eyes point, seconds since they landed, which look). Negative seconds while they move.

    ``k`` is where to start searching: the look returned last time.
    """
    while k + 1 < len(path) and path[k + 1].begin <= t:
        k += 1
    here = path[k]
    if t <= here.end or k + 1 == len(path):
        return here.toward, t - here.begin, k
    onward = path[k + 1]
    s = eased((t - here.end) / (onward.begin - here.end))
    return unit(add(scale(here.toward, 1.0 - s), scale(onward.toward, s))), t - onward.begin, k


@dataclass(frozen=True)
class Run:
    mode: str
    tracker: GazeTracker | None
    reach: float  # rad, sharp radius of the patch, as seen
    picture: str = "60 Hz, one frame of lag"
    mirror: str = "Fast steering mirror"
    foresee: bool = True
    seconds: float = 40.0
    seed: int = 0


def follow(run: Run, step: float = 0.004) -> dict[str, float]:
    """Let someone look round the wall and steer the patch after them. Shares of the time the eyes rest."""
    rng = random.Random(run.seed)
    path = glances(run.seconds, rng)
    steering, spots = Steering(run.mode, foresee=run.foresee), details()
    after = max(sum(PICTURES[run.picture]), TURNS[run.mirror])
    orders: list[tuple[float, Vec]] = []
    w, rate, at = run.tracker, run.tracker.rate if run.tracker else 10.0, 0
    shift = [rng.gauss(0.0, w.bias) if w else 0.0 for _ in range(2)]
    turned = [(rng.gauss(0.0, w.wander), rng.gauss(0.0, w.wander)) if w else (0.0, 0.0) for _ in path]
    for n in range(int(run.seconds * rate)):
        t = n / rate
        if w:
            true, _, at = gaze_at(path, t, at)
            across, up = (s + e + rng.gauss(0.0, w.noise) for s, e in zip(shift, turned[at]))
            steering.see(Look(t, VIEWER, unit(add(true, (across, 0.0, up))), w.noise, w.bias, w.wander))
        aim = steering.aim(t, spots, VIEWER)
        if aim is not None:
            orders.append((t + after + (w.delay if w else 0.0), unit(sub(aim.at, VIEWER))))
    rests = sharp = noticed = moves = k = at = 0
    for n in range(int(run.seconds / step)):
        t = n * step
        while k + 1 < len(orders) and orders[k + 1][0] <= t:
            k += 1
            moves += angle_between(orders[k][1], orders[k - 1][1]) > math.radians(2.0)
        true, since, at = gaze_at(path, t, at)
        if since < 0.0 or t < 0.5:
            continue
        rests += 1
        good = orders[k][0] <= t and angle_between(orders[k][1], true) <= run.reach
        sharp += good
        noticed += not good and since > NOTICED
    return {"sharp": sharp / rests, "noticed": noticed / rests, "moves_per_s": moves / run.seconds,
            "steady_error_deg": math.degrees(steering.steady_error)}


STEERING_REACH = math.radians(5.0)  # sharp radius the comparison is made with


def steering_study(pool, count: int = 24) -> dict:
    """How often the gaze rests inside the sharp patch, for each tracker and way of steering."""
    groups = [("No tracker", "detail", Run("detail", None, STEERING_REACH))]
    groups += [(w.name, mode, Run(mode, w, STEERING_REACH)) for w in TRACKERS for mode in ("gaze", "hybrid")]
    done = iter(pool.map(follow, [replace(r, seed=s) for _, _, r in groups for s in range(count)]))
    out: dict = {}
    for name, mode, _ in groups:
        rows = [next(done) for _ in range(count)]
        out.setdefault(name, {})[mode] = {k: sum(r[k] for r in rows) / count for k in rows[0]}
    return out


# --- 7. the seam ----------------------------------------------------------------------------------------

STEEPEST = 1.5  # slope of the soft edge at its middle, over the mean slope


def ripple(misplaced: float, feather: float = FEATHER) -> float:
    """How far the light at the seam is off, as a share, when the two pictures lie ``misplaced`` radians apart."""
    return STEEPEST * misplaced / feather


def feather_for(misplaced: float, visible: float = 0.02) -> float:
    """Softest edge needed to keep that under ``visible``."""
    return STEEPEST * misplaced / visible


# --- 8. on a tripod --------------------------------------------------------------------------------------

def from_a_shop(name: str, throw: float, lumens: float) -> Engine:
    """A 1080p projector by its data sheet. Opening and contrast are typical of the kind, not published."""
    return Engine(name, 1920, 1080, 2.0 * math.atan(0.5 / throw), 2.0 * math.atan(0.5 / throw * 9.0 / 16.0), lumens,
                  False, 7.0e-3, contrast=1000)


SHORT_THROW = from_a_shop("Optoma GT2400HDR", 0.496, 4200.0)
PLAIN = from_a_shop("Optoma HD146X", 1.47, 3600.0)
PLAIN_OFFSET = 1.16  # its picture's upper edge over the lens axis, as a share of the picture's height
WIDE_AWAY, PATH = 2.1, 2.0  # m: short throw to wall, and plain one to wall by way of its two mirrors
# The plain one has a lamp, and its maker wants it level (manual, page 16: never tilted by more than 15 degrees). So a
# fixed mirror in front of its lens turns the light up to the steered one, as in a periscope.
FOLD, RISE = 0.11, 0.16  # m from inside its lens, where all its rays cross, to the fixed mirror, and from there up
TO_GLASS = FOLD + RISE
PANE, PANE_THICK = Pane(0.152, 0.152, 0.016, on_corner=True), 3.0e-3  # m. The fixed mirror is a second one of these
SERVO_STEP = math.radians(360.0 / 4096)
SERVO_SPEED, SERVO_TORQUE = math.radians(618.0), 0.20  # rad/s without load; N m, well inside its 0.52 at a standstill


def pane_inertia() -> float:
    """kg m^2 of the steered glass about the upright axis, where it leans 45 degrees. About the other it has less."""
    return 2500.0 * PANE.wide * PANE.high * PANE_THICK * (PANE.wide**2 + 0.5 * PANE.high**2) / 12.0


def servo_seconds(turn: float) -> float:
    """Shortest time to turn the pane by ``turn`` and stop, before anything a real controller adds."""
    push = SERVO_TORQUE / pane_inertia()
    top = min(SERVO_SPEED, math.sqrt(turn * push))
    return 2.0 * top / push + max(0.0, turn - top**2 / push) / top


FILTER = 0.6  # density of the grey filter on the narrow one: a sheet that lets a quarter through
MIRROR_ASIDE = 0.4  # m to the right of the wall's middle, clear of the wide projector's light


def tripod() -> dict:
    width = 2.0 * WIDE_AWAY * math.tan(0.5 * SHORT_THROW.fov_h)
    rig = tripod_rig()
    got = straight_ahead(rig)
    # The light comes straight up into the steered mirror. Panning turns the glass about the incoming beam, and
    # the outgoing one swings along with it, one for one. Tilting counts double, as usual, and the glass must still
    # catch all of the patch's light.
    travel = 0.5 * (width - got["narrow_width_m"])  # m that the middle of the narrow picture may move each way
    pan = [math.degrees(math.atan((travel + s * MIRROR_ASIDE) / (PATH - TO_GLASS))) for s in (1.0, -1.0)]
    nod = rig.mirror.pitch_limit

    def oval(tilt: float) -> list[float]:
        across, up = zip(*rig.mirror.patch_on(rig.narrow, 0.0, tilt))
        return [1e3 * (max(across) - min(across)), 1e3 * (max(up) - min(up))]

    seen = 2.0 * SERVO_STEP * 0.5 * PATH / VIEWER_AWAY  # the glass is known to half a step, and doubles it
    beam_turn = math.radians(10.0) * VIEWER_AWAY / PATH
    return {**got, "wide_width_m": width, "wide_height_m": width * 9.0 / 16.0, "pan_deg": pan,
            "tilt_deg": math.degrees(nod),
            "swept_height_m": got["narrow_height_m"] + 2.0 * (PATH - TO_GLASS) * math.tan(2.0 * nod),
            "radius_with_edge_deg": math.degrees(math.atan(0.5 * got["narrow_height_m"] / VIEWER_AWAY)),
            "patch_on_glass_mm": oval(0.0), "patch_on_glass_tilted_mm": oval(-nod),
            "servo_misplaced_deg": math.degrees(seen), "servo_misplaced_mm": 1e3 * seen * VIEWER_AWAY,
            "servo_ripple": ripple(seen), "servo_ms_for_10_deg": 1e3 * servo_seconds(beam_turn),
            "grey_frame": grey_frame(SHORT_THROW, PLAIN, False, LAMP_LIGHT, WIDE_AWAY, PATH),
            "grey_frame_filtered": grey_frame(SHORT_THROW, PLAIN, False, LAMP_LIGHT, WIDE_AWAY, PATH) * 10.0 ** -FILTER,
            **slanting(rig, travel)}


def straight_ahead(rig: FoveatedRig) -> dict[str, float]:
    """The sharp picture where it falls squarely on the wall, against the wide one there."""
    seen, wall = rig.mirror.mirrored(rig.narrow, 0.0, 0.0), rig.wall
    to_wall, w, h = invert(onto(seen, wall)), float(seen.width), float(seen.height)
    ends = [apply(to_wall, p) for p in ((0.0, 0.5 * h), (w, 0.5 * h), (0.5 * w, 0.0), (0.5 * w, h), (0.5 * w, 0.5 * h))]
    left, right, top, foot, middle = (e for e in ends if e)
    per_metre = math.sqrt(light_of(seen, w * h, wall).lux(*middle))  # light of one lumen a pixel counts the pixels
    fine = per_metre * VIEWER_AWAY * math.radians(1.0)
    coarse = as_seen(effective_ppd(SHORT_THROW, WIDE_AWAY), WIDE_AWAY)
    lit, under = light_of(seen, rig.narrow_lumens, wall).lux(*middle), lux(SHORT_THROW, WIDE_AWAY)
    return {"wide_ppd_seen": coarse, "narrow_ppd_seen": fine, "sharper": fine / coarse, "wide_lux": under,
            "narrow_lux": lit, "brighter": lit / under, "narrow_width_m": math.dist(left, right),
            "narrow_height_m": math.dist(top, foot)}


def slanting(rig: FoveatedRig, travel: float, density: float = FILTER) -> dict:
    """What share of its light the narrow projector needs as its picture moves over the wall.

    Toward the ends its light falls slantwise, on more wall. With a filter the share grows. Where it passes 1, the
    patch carries only a part of the light, and the wide picture under it the rest.
    """
    wall, needed = rig.wall, []
    full = light_of(rig.wide, rig.wide_lumens, wall)
    for k in range(101):
        u = 0.5 * wall.width + travel * (k / 50.0 - 1.0)
        seen = rig.mirror.mirrored(rig.narrow, *rig.mirror.aim(rig.narrow, wall.point(u, 0.5 * wall.height)))
        needed.append(full.lux(u, 0.5 * wall.height) / light_of(seen, rig.narrow_lumens, wall).lux(
            u, 0.5 * wall.height))
    through = [n * 10.0**density for n in needed]
    return {"needed": [min(needed), max(needed)], "full_patch": sum(n <= 1.0 for n in through) / len(through),
            "weakest_patch": 1.0 / max(1.0, *through)}


def under_the_mirror(pivot: Vec, wall: Wall = FRONT) -> View:
    """The plain projector as the fixed mirror shows it: under the steered one, looking straight up.

    It really stands level and looks at the wall, with its lens ``FOLD`` before the fixed mirror.
    """
    f = PLAIN.width / (2.0 * math.tan(0.5 * PLAIN.fov_h))
    lens = Lens(PLAIN.width, PLAIN.height, f, f, 0.5 * PLAIN.width, PLAIN_OFFSET * PLAIN.height)
    level = View(lens, (0.0, 0.0, 0.0), (wall.right, scale(wall.up, -1.0), scale(wall.normal, -1.0)))
    middle = level.ray((0.5 * lens.width, 0.5 * lens.height))
    spot = sub(pivot, scale(wall.up, RISE))
    there = replace(level, origin=sub(spot, scale(middle, FOLD)))
    return reflected(there, spot, folding(there.origin, spot, pivot))


def tripod_rig(wall: Wall = FRONT, wide: Engine = SHORT_THROW) -> FoveatedRig:
    """The same, standing in the room."""
    def out(across: float, away: float, high: float) -> Vec:
        return add(wall.point(across, high), scale(wall.normal, away))

    middle = 0.5 * wall.width
    pivot = out(middle + MIRROR_ASIDE, PATH - TO_GLASS, 0.5 * wall.height)
    under = Beam.from_view(under_the_mirror(pivot, wall))
    mirror = SteeringMirror(pivot, unit(add(scale(wall.normal, -1.0), (0.0, 0.0, -1.0))), offset=0.004,
                            yaw_limit=math.radians(60.0), speed=SERVO_SPEED, settle=0.030)
    return FoveatedRig(
        wall, tile_toward(out(middle - 0.3, WIDE_AWAY, 0.5 * wall.height), wall.point(middle, 0.5 * wall.height),
                          wide.fov_h, wide.fov_v, wide.width, wide.height),
        under, replace(mirror, pitch_limit=mirror.tilt_within(under, PANE)), wide.lumens, PLAIN.lumens)


# --- 9. in the crown --------------------------------------------------------------------------------------

@dataclass(frozen=True)
class Crown:
    name: str
    engines: tuple[Engine, ...]
    sharpest: float  # px/deg as seen, where one looks
    around: float  # px/deg as seen, elsewhere
    extra_watts: float = 0.0  # mirror and its driver
    extra_kg: float = 0.0

    @property
    def watts(self) -> float:
        return sum(e.watts for e in self.engines) + self.extra_watts

    @property
    def kg(self) -> float:
        return sum(e.kg for e in self.engines) + self.extra_kg

    @property
    def litres(self) -> float:
        return 1e3 * sum(math.prod(e.box) for e in self.engines)


# A small LED or laser DLP module, 1080p. Size, weight and draw are guesses from pocket projectors.
SMALL_ENGINE = replace(NARROW, name="Small 1080p DLP behind a narrow lens", lumens=150.0, watts=20.0, kg=0.35,
                       box=(0.075, 0.030, 0.110))
SMALL_STOP = 6.0e-3
CROWN_GLASS, CROWN_THICK = 0.055, 2.0e-3  # m: a round mirror 30 mm beyond the lens opening


def crowns() -> list[Crown]:
    def seen(e: Engine) -> float:
        return as_seen(effective_ppd(e, STAFF_AWAY))

    small = stopped(SMALL_ENGINE, SMALL_STOP)
    half_wide = replace(WIDE, width=1920, height=1080, shift=1)
    scanner = narrowed(HD309, math.radians(20.0))
    return [
        Crown("Three 4K projectors side by side (the present plan)", (CINEBEAM,) * 3, seen(CINEBEAM), seen(CINEBEAM)),
        Crown("One wide 4K, one small narrow one with a mirror", (WIDE, small), seen(small), seen(WIDE), 6.0, 0.35),
        Crown("One 4K projector, its picture shared by two lenses", (WIDE,), seen(NARROW), seen(half_wide), 6.0, 0.45),
        Crown("One wide 4K, one laser scanner with a mirror", (WIDE, scanner), seen(scanner), seen(WIDE), 4.0, 0.15),
    ]


def report() -> dict:
    """Everything that needs no random trials."""
    wide_seen = as_seen(effective_ppd(WIDE, STAFF_AWAY))
    full, used = pixels_the_eye_uses(*TILES_4K.field)
    reach = coverage(NARROW)
    near, far = reach["nearest_m"], reach["farthest_m"]
    fields = {f"{f:g}": narrowed(FULL_HD, math.radians(f)) for f in (10.0, 15.0, 20.0, 34.0)}
    needs = {w.name: patch_radius(w, wide_seen) for w in TRACKERS}
    small, scanner = stopped(SMALL_ENGINE, SMALL_STOP), narrowed(HD309, math.radians(20.0))
    need = math.radians(max(reach["tilt_pan_deg"], reach["tilt_lift_deg"]))
    glass = disc_inertia(CROWN_GLASS, CROWN_THICK)
    return {
        "eye": {"finest_ppd": 2.0 / EYE_FINEST, "uniform_megapixels": 1e-6 * full, "used_megapixels": 1e-6 * used,
                "saved": full / used,
                "ppd_by_angle": {f"{a:g}": 2.0 / math.degrees(finest(math.radians(a))) for a in (0, 2, 5, 10, 20, 40)}},
        "gain": {f: gain(WIDE, e) for f, e in fields.items()},
        "patch": {name: {"radius_deg": math.degrees(r), "field_deg": [math.degrees(a) for a in field_for(r)],
                         "arcmin": 60.0 / as_seen(effective_ppd(narrowed(FULL_HD, field_for(r)[0]), STAFF_AWAY))}
                  for name, r in needs.items()},
        "gaze_camera": {"pixels_per_degree_at_3m_45deg": gaze_pixels(3.0, math.radians(45.0)),
                        "pixels_per_degree_at_0.7m_45deg": gaze_pixels(0.7, math.radians(45.0)),
                        "field_for_1_degree_at_3m_deg": math.degrees(camera_field_for(3.0))},
        "coverage": reach,
        "optical_deg_per_deg": list(optical(1.0)),
        "pupil_mm": {f: {"full": 1e3 * e.aperture, "sharp": 1e3 * sharp_pupil(e.pixel),
                         "focus_free": 1e3 * focus_pupil(e.pixel, near, far)} for f, e in fields.items()},
        "focus": {"narrow_pixel_mrad": 1e3 * NARROW.pixel,
                  "depth_full_pupil_m": list(focus_depth(NARROW.aperture, NARROW.pixel, near)),
                  "depth_3mm_m": list(focus_depth(3e-3, NARROW.pixel, near)),
                  "best_fixed": dict(zip(("ppd", "aperture_m"), focus_free_limit(near=near, far=far)))},
        "footprint_mm": {f"{1e3 * d:g}": [1e3 * v for v in footprint(NARROW, d)] for d in (0.0, 0.03, 0.06, 0.10)},
        "footprint_small_mm": {f"{1e3 * d:g}": [1e3 * v for v in footprint(small, d)]
                               for d in (0.0, 0.01, 0.03, 0.06)},
        "footprint_scanner_mm": [1e3 * v for v in footprint(scanner, 0.015)],
        "mirrors": judged(NARROW, need),
        "crown_mirror": {"kg_m2": glass, "ms": 10.0, "for_10_deg_mNm": 1e3 * torque(glass, math.radians(5.0), 0.010)},
        "black": {name: {"unfiltered": grey_frame(WIDE, e, False, LAMP_LIGHT),
                         "filtered": grey_frame(WIDE, e, True, LAMP_LIGHT),
                         "filtered_dark_room": grey_frame(WIDE, e, True, 0.0)}
                  for name, e in (("chip", NARROW), ("laser scanner", scanner))},
        "tripod": tripod(),
        "jump": {f"{a:g}": {"ms": 1e3 * jump_seconds(math.radians(a)),
                            "deg_s": math.degrees(jump_speed(math.radians(a))),
                            # The beam starts nearer to the wall than the eye, so it has to turn further.
                            "glass_deg": 0.5 * a * VIEWER_AWAY / STAFF_AWAY,
                            "glass_deg_s": 0.5 * math.degrees(jump_speed(math.radians(a))) * VIEWER_AWAY / STAFF_AWAY}
                 for a in (2, 5, 10, 20, 30)},
        "late_ms": {w.name: {p: {m: {k: 1e3 * v for k, v in late(w, p, m).items()} for m in TURNS} for p in PICTURES}
                    for w in TRACKERS},
        "ripple": {f"{d:g}": ripple(math.radians(d)) for d in (0.01, 0.02, 0.05, 0.1)},
        "crowns": {c.name: {"watts": c.watts, "kg": c.kg, "litres": c.litres, "sharpest": c.sharpest,
                            "around": c.around} for c in crowns()},
        "hazard": {"wide": lens_hazard(WIDE, 1.0), "narrow": lens_hazard(NARROW, 1.0),
                   "small": lens_hazard(stopped(SMALL_ENGINE, SMALL_STOP), 1.0),
                   "scanner_class2_lumens": class2_lumens(narrowed(HD309, math.radians(20.0)))},
    }
