"""EyeTap optics: the camera and the projector looking out through one shared point.

Steve Mann's EyeTap puts a camera's centre of projection at the centre of the
wearer's eye by means of a half-silvered mirror, the *diverter*. Here the projector
takes the place of the eye. Every derived number in docs/EYETAP_COAXIAL.md is here:

1. pupil matching   where the camera goes, how big the diverter is, what its glass does
2. parallax         what an offset costs in aim and in mask size
3. light            what each diverter passes, returns and scatters
4. bright pupil     how strongly an eye glows, and how far the lamp may sit from the lens
5. fit              the Gen 2 head; the Gen 1 crown is checked in cad/eyetap.py

``python3 -m sim eyetap`` prints the numbers and draws the figures.
"""

from __future__ import annotations

import math
import random
from dataclasses import dataclass, replace

from .antimap import (
    CORNEA,
    EyeCamera,
    EyeFilter,
    Trial,
    blind_sliver,
    eye_errors,
    loop_timing,
    mask_radius,
    predicted_radius,
    scenario_trials,
)
from .eyesafety import white_power
from .holodeck import CINEBEAM, HD309, lux
from .solve import solve_linear
from .vec import Vec, add, along, cross, dot, norm, scale, sub, unit

# --- 1. pupil matching -------------------------------------------------------------

HALF = math.sqrt(0.5)
GLASS = 1.46  # fused silica


@dataclass(frozen=True)
class Plate:
    """A flat diverter at 45 degrees. The projector pupil is the origin and fires along +z.

    ``distance`` runs from the projector pupil to the coated face, which is the face
    toward the room. The projector shines through the glass; returning light is
    reflected by the coating before it ever enters the glass, toward -x.
    """

    distance: float
    thickness: float = 1.1e-3
    index: float = GLASS

    @property
    def normal(self) -> Vec:
        return (-HALF, 0.0, HALF)

    def reflect(self, x: Vec) -> Vec:
        """Mirror image of a point in the coated face."""
        n = self.normal
        return sub(x, scale(n, 2.0 * dot(n, sub(x, (0.0, 0.0, self.distance)))))

    def exit_ray(self, x: float, y: float) -> tuple[Vec, Vec]:
        """A projector ray with slopes ``x, y`` after the glass: point on the coating, direction."""
        d, n = unit((x, y, 1.0)), self.normal
        cos_i = dot(d, n)
        back = sub((0.0, 0.0, self.distance), scale(n, self.thickness))
        enter = scale(d, dot(back, n) / cos_i)
        cos_t = math.sqrt(1.0 - (1.0 - cos_i * cos_i) / self.index**2)
        inside = add(scale(d, 1.0 / self.index), scale(n, cos_t - cos_i / self.index))
        return along(enter, inside, self.thickness / cos_t), d


def field_slopes(engine=HD309, steps: int = 5) -> list[tuple[float, float]]:
    """Ray slopes over the picture, short side across the fold (x), long side along it (y)."""
    a, b = math.tan(0.5 * engine.fov_v), math.tan(0.5 * engine.fov_h)
    grid = [2.0 * k / (steps - 1) - 1.0 for k in range(steps)]
    return [(a * p, b * q) for p in grid for q in grid]


def apparent_pupil(plate: Plate, engine=HD309) -> tuple[Vec, float]:
    """The point the projector's rays seem to come from once they have crossed the glass.

    Returns ``(point, largest miss)``: the least-squares crossing of the rays and the
    farthest any ray passes from it.
    """
    rays = [plate.exit_ray(x, y) for x, y in field_slopes(engine)]
    m = [[0.0] * 3 for _ in range(3)]
    rhs = [0.0] * 3
    for o, d in rays:
        for i in range(3):
            for j in range(3):
                w = (i == j) - d[i] * d[j]
                m[i][j] += w
                rhs[i] += w * o[j]
    best = tuple(solve_linear(m, rhs))
    return best, max(norm(cross(sub(best, o), d)) for o, d in rays)


def camera_place(plate: Plate, engine=HD309) -> Vec:
    """Where the camera's entrance pupil belongs: the apparent pupil, mirrored in the coating."""
    return plate.reflect(apparent_pupil(plate, engine)[0])


def disagreement(plate: Plate, camera: Vec, depth: float, engine=HD309) -> float:
    """Largest gap, in metres at ``depth``, between a projector ray and the camera's view of it.

    The camera is calibrated on a surface 2 m away and then never told the range.
    A true EyeTap keeps the two together at every depth with that one calibration.
    """
    seen_from = plate.reflect(camera)
    worst = 0.0
    for x, y in field_slopes(engine):
        o, d = plate.exit_ray(x, y)
        sight = unit(sub(along(o, d, 2.0 / d[2]), seen_from))
        spot = along(o, d, depth / d[2])
        worst = max(worst, norm(cross(sub(spot, seen_from), sight)))
    return worst


def footprint(distance: float, fold: float, along_axis: float) -> dict[str, float]:
    """Diverter needed for a picture with half-angles ``fold`` (across the tilt) and ``along_axis``."""
    t = math.tan(fold)
    near, far = distance / (1.0 + t), distance / (1.0 - t)
    return {
        "slope_low": math.sqrt(2.0) * (distance - near),
        "slope_high": math.sqrt(2.0) * (far - distance),
        "slope": math.sqrt(2.0) * (far - near),
        "width": 2.0 * far * math.tan(along_axis),
        "near": near,
        "far": far,
    }


def glass_shift(thickness: float, incidence: float, index: float = GLASS) -> float:
    """Sideways step of a ray through a parallel plate."""
    s = math.sin(incidence)
    return thickness * s * (1.0 - math.cos(incidence) / math.sqrt(index**2 - s * s))


def ghost(thickness: float, coating: float, back: float, wedge: float = 0.0,
          incidence: float = math.pi / 4, index: float = GLASS) -> dict[str, float]:
    """The faint second picture from light that bounces once inside the plate.

    With parallel faces it leaves parallel to the first and only a step to one side.
    A wedge turns it, and then the gap grows with distance.
    """
    inner = math.sqrt(index**2 - math.sin(incidence) ** 2)
    return {
        "strength": coating * back,
        "step_m": 2.0 * thickness * math.sin(incidence) * math.cos(incidence) / inner,
        "turn_rad": 2.0 * wedge * inner / math.cos(incidence),
    }


def edge_at(incidence: float, edge_45: float, effective_index: float = 1.73) -> float:
    """Edge wavelength of a dichroic at another angle, given its edge at 45 degrees."""
    def slide(a: float) -> float:
        return math.sqrt(1.0 - (math.sin(a) / effective_index) ** 2)

    return edge_45 * slide(incidence) / slide(math.pi / 4)


# --- 2. parallax --------------------------------------------------------------------

OFFSETS = (0.0, 2e-3, 5e-3, 15e-3, 35e-3)
DEPTHS = (0.5, 1.0, 2.0, 3.0, 5.0)
DEPTH_ERRORS = (0.0, 0.05, 0.10, 0.20)
SPEEDS = (1.0, 2.0, 4.0, 6.0)


def parallax(offset: float, z: float, error: float) -> float:
    """Aiming miss at an eye ``z`` away whose range was judged ``error`` too short.

    Too short is the worse sign: the same error the other way divides by ``z + error``.
    """
    return offset * error / (z - error)


def fixed_map_miss(offset: float, z: float, calibrated: float = 2.0) -> float:
    """Miss with no range at all: one camera-to-projector map, made at one distance."""
    return offset * abs(1.0 - z / calibrated)


def mask_needed(core: float, offset: float, z: float, error: float) -> float:
    """Radius to draw at a judged range ``z`` that still covers an eye anywhere within ``error`` of it.

    Two things go wrong with a bad range. The aim slips by the offset, and the disc is too
    small for an eye that is closer than judged. An EyeTap removes the first only:

        extra = (core + offset) * error / (z - error)
    """
    return core + (core + offset) * error / (z - error)


def core_radius(speed: float, loop: float, z: float, predict: bool) -> float:
    """What motion and camera noise need before any range error: see ``antimap``."""
    sigma = EyeCamera(offset=0.0).sigma_3d(z)
    return predicted_radius(loop, sigma=sigma) if predict else mask_radius(speed, loop, sigma=sigma)


GROUPS = {"0.9 to 1.5 m": (0.9, 1.5, 0.25), "1.8 to 3.5 m": (1.8, 3.5, 1.0)}  # near, far, share of walk toward it
STUDY_LOOPS = ("Bought parts, 4K at 60 Hz", "Bought parts, 1080p at 240 Hz")
MOTIONS = ("standing, looking around", "walking, glancing about", "hurrying, sharp glances")
SIDE = 0.035  # m, one camera as close beside the lens as its housing allows


@dataclass(frozen=True)
class Lone:
    """One camera ``offset`` to the side of the lens, and a range that is wrong by ``error``."""

    trial: Trial
    offset: float
    error: float


def bearing_errors(job: Lone, step: float = 1e-3) -> list[float]:
    """Mask radius each moment would have needed, for a single camera that tracks direction only.

    A single camera cannot measure range, so it follows the eye in angle. An EyeTap's
    angles are the projector's angles and go straight to the mask. A camera to the side
    has to shift its answer by offset / range, and gets the range from another sensor.
    Both need the range once more, to turn a radius into an angle. Moments with the eye
    inside 0.6 m are left out: the staff is dark then.
    """
    trial, camera = job.trial, EyeCamera()
    rng = random.Random(trial.seed)
    period, usual = 1.0 / trial.rate, trial.motion.distance
    noise = camera.pixel * camera.centroid
    needed: list[float] = []
    for side in (-1.0, 1.0):
        bias = [rng.gauss(0.0, camera.calibration) for _ in range(2)]
        wrong = job.error * rng.choice((-1.0, 1.0))
        tracker = EyeFilter(noise=noise, jerk=3e4 / usual**2)
        for k in range(int(trial.seconds / period)):
            shot = k * period
            x, y, z = trial.motion.eye(shot, side)
            if rng.random() >= trial.miss:
                tracker.update(shot, ((y - job.offset) / x + bias[0] + rng.gauss(0.0, noise),
                                      z / x + bias[1] + rng.gauss(0.0, noise), 0.0))
            begin = shot + trial.latency
            if not tracker.state or begin < 0.4:
                continue
            across, up, _ = tracker.predict(begin + 0.5 * period)
            aim = unit((1.0, across + job.offset / (x + wrong), up))
            for n in range(max(1, round(period / step))):
                eye = trial.motion.eye(begin + (n + 0.5) * step, side)
                if norm(eye) >= 0.6:
                    needed.append((norm(cross(eye, aim)) + CORNEA) * (1.0 + wrong / eye[0]))
    return needed


def pair_radius(trial: Trial) -> list[float]:
    """The same for the Phase 3 stereo pair, which measures its own range."""
    return [CORNEA + e for e in eye_errors(trial)]


def group_trials(loop: str, group: str, count: int) -> list[Trial]:
    rate, latency = loop_timing(loop)
    near, far, toward = GROUPS[group]
    trials = [t for name in MOTIONS for t in scenario_trials(name, rate, latency, count)]
    return [replace(t, motion=replace(t.motion, heading=toward * t.motion.heading,
                                      distance=near + (far - near) * (t.motion.distance - 1.8) / 1.7))
            for t in trials]


def tracking_study(pool, count: int = 12) -> dict:
    """Mask radius, in mm, that covers a moving eye 99.9 % of the time."""
    def radius(work, jobs) -> float:
        got = sorted(r for part in pool.map(work, jobs, chunksize=4) for r in part)
        return 1e3 * got[int(0.999 * len(got))]

    out: dict = {}
    for loop in STUDY_LOOPS:
        for group in GROUPS:
            trials = group_trials(loop, group, count)
            out.setdefault(loop, {})[group] = {
                "pair": radius(pair_radius, trials),
                **{name: {f"{1e3 * e:g}": radius(bearing_errors, [Lone(t, b, e) for t in trials])
                          for e in DEPTH_ERRORS} for name, b in (("side", SIDE), ("eyetap", 0.0))}}
    return out


# --- 3. light ------------------------------------------------------------------------

Stokes = tuple[float, float, float, float]

PBS_PASS_P, PBS_PASS_S = 0.85, 0.003  # wire-grid plate at 45 degrees, middle of its data sheet
PBS_BACK_P, PBS_BACK_S = 0.06, 0.90  # the first is assumed, the second from its efficiency
FILM_PASS, FILM_LEAK = 0.85, 1e-3  # assumed linear-polariser film
PLASTER_KEEPS = 0.10  # assumed: how much polarisation survives a matt white wall
DUST_KEEPS = (1 - 0.31) / (1 + 0.31)  # from a linear depolarisation ratio of 0.31


def _polariser(s: Stokes, p_share: float, s_share: float) -> Stokes:
    mean, half, cross_term = 0.5 * (p_share + s_share), 0.5 * (p_share - s_share), math.sqrt(p_share * s_share)
    return (mean * s[0] + half * s[1], half * s[0] + mean * s[1], cross_term * s[2], cross_term * s[3])


def _quarter_wave(s: Stokes, returning: bool) -> Stokes:
    sign = -1.0 if returning else 1.0
    return (s[0], -sign * s[3], s[2], sign * s[1])


def _bounce(s: Stokes, keeps: float) -> Stokes:
    """Straight back off a surface that keeps ``keeps`` of the polarisation; 1 is a mirror."""
    return (s[0], keeps * s[1], -keeps * s[2], -keeps * s[3])


def polarised_return(keeps: float, quarter_wave: bool) -> float:
    """Share of the light *sent to a surface* and bounced back that reaches the camera.

    The camera wears a film that passes only the polarisation the plate reflects.
    """
    s = _polariser((1.0, 1.0, 0.0, 0.0), PBS_PASS_P, PBS_PASS_S)
    sent = s[0]
    if quarter_wave:
        s = _quarter_wave(s, False)
    s = _bounce(s, keeps)
    if quarter_wave:
        s = _quarter_wave(s, True)
    s = _polariser(s, PBS_BACK_P, PBS_BACK_S)
    return _polariser(s, FILM_LEAK, FILM_PASS)[0] / sent


def _film_after(keeps: float) -> float:
    """Dust on the room side of the plate: scattered straight to the camera's film."""
    return _polariser(_bounce((1.0, 1.0, 0.0, 0.0), keeps), FILM_LEAK, FILM_PASS)[0]


def _behind_plate(keeps: float) -> float:
    """Glow from the trap or the plate's far face: through the plate, then the film."""
    s = _polariser(_bounce((1.0, 1.0, 0.0, 0.0), keeps), PBS_PASS_P, PBS_PASS_S)
    return _polariser(s, FILM_LEAK, FILM_PASS)[0]


@dataclass(frozen=True)
class Diverter:
    """Where the light goes. Every field is a share between 0 and 1."""

    name: str
    out: float  # projector light that goes on to the room
    dump: float  # projector light thrown into the trap
    back: float  # returning light from a matt wall that reaches the camera
    glint: float  # the same for a mirror or a pane of glass
    dust: float  # the same for dust on the steering mirror and window
    direct: float  # light from dust on the plate's near face that reaches the camera
    through: float  # light from behind the plate that reaches the camera
    usd: float
    part: str
    picture: bool = True  # False: this camera sees infrared only


def _plain(name: str, out: float, back: float, usd: float, part: str) -> Diverter:
    return Diverter(name, out, back, back, back, back, 1.0, out, usd, part)


def _crossed(name: str, quarter_wave: bool, usd: float, part: str) -> Diverter:
    return Diverter(name, PBS_PASS_P, PBS_BACK_P, polarised_return(PLASTER_KEEPS, quarter_wave),
                    polarised_return(1.0, quarter_wave), polarised_return(DUST_KEEPS, quarter_wave),
                    _film_after(DUST_KEEPS), _behind_plate(DUST_KEEPS), usd, part)


HOT_PASS, HOT_LOSS, HOT_BACK = 0.85, 0.10, 0.97  # guaranteed visible pass; assumed visible reflection; NIR
DIVERTERS = {
    "npbs_50": _plain("50/50 plate", 0.50, 0.50, 143.64, "Thorlabs BSW10R"),
    "npbs_70": _plain("70/30 plate, most to the wall", 0.70, 0.30, 143.64, "Thorlabs BSS10R"),
    "npbs_30": _plain("30/70 plate, most to the camera", 0.30, 0.70, 143.64, "Thorlabs BST10R"),
    "pellicle": _plain("55/45 pellicle", 0.55, 0.45, 250.0, "Thorlabs CM1-BP1"),
    "pbs": _crossed("Polarising plate, crossed film", False, 222.0, "Wire-grid plate and film"),
    "pbs_qwp": _crossed("Polarising plate + quarter-wave", True, 554.0, "The same and a quarter-wave plate"),
    "hot_visible": _plain("Hot mirror, visible leak", HOT_PASS, HOT_LOSS, 200.0, "Edmund 69-220 class"),
    "hot_nir": Diverter(
        "Hot mirror, infrared", HOT_PASS, HOT_LOSS, HOT_BACK * _film_after(PLASTER_KEEPS),
        HOT_BACK * _film_after(1.0), HOT_BACK * _film_after(DUST_KEEPS), _film_after(DUST_KEEPS),
        1.0 - HOT_BACK, 200.0, "Edmund 69-220 class", picture=False),
}

# Camera: OV9281-class sensor behind an f/2 lens. Efficiency, read noise and well are assumed.
PIXEL, FOCAL, F_NUMBER, LENS_PASS = 3e-6, 0.5 * 1280 * 3e-6 / math.tan(math.radians(22.5)), 2.0, 0.85
QE_VISIBLE, QE_NIR, READ_NOISE, FULL_WELL = 0.60, 0.35, 5.0, 10000.0
PRIMARIES = (640.0, 520.0, 450.0)
NIR = 850.0
FRAME = 1 / 60  # s, one laser frame
HD309_LINE_HZ = 26500.0
HD309_ACTIVE = 720 / (2.0 * HD309_LINE_HZ)  # s of each frame spent drawing
SUBTRACT = 0.01  # assumed: share of the stray light left after subtracting a stored picture of it

# Dust: scatter at 60 degrees off the mirror direction per 1 % of the surface covered.
DUST_BSDF = 1.3e-3  # 1/sr
CLEAN, DUSTY = 0.05, 1.0  # % covered: wiped and sealed; left alone for months
VELVET = 0.01  # diffuse reflectance


def electrons(radiance: float, nm: float, seconds: float, qe: float) -> float:
    """Charge in one pixel looking at a surface of ``radiance`` W per m2 per sr."""
    image = math.pi * radiance * LENS_PASS / (4.0 * F_NUMBER**2)
    return image * PIXEL**2 * seconds * qe / (6.62607e-34 * 2.99792e8 / (nm * 1e-9))


def fresnel(incidence: float, index: float = 1.52) -> float:
    """Unpolarised reflection from one bare glass surface."""
    c, t = math.cos(incidence), math.sqrt(index**2 - math.sin(incidence) ** 2)
    return 0.5 * (((c - t) / (c + t)) ** 2 + ((index**2 * c - t) / (index**2 * c + t)) ** 2)


@dataclass(frozen=True)
class Layout:
    """Distances from the shared pupil to everything that can glow, metres."""

    name: str
    plate: float
    trap: float
    pocket: float
    window: float
    mirror: float | None
    lumens: float
    solid_angle: float
    lamp_side: float  # infrared lamp, sideways from the shared axis
    lamp_lights: tuple[float, ...]  # from the lamp to each surface it lights that the camera sees
    limit: float = 1.0  # largest share of the module's light allowed out

    def filter_pass(self, out: float) -> float:
        """The clearest stock neutral filter that keeps the total under the limit."""
        if self.limit == 1.0:
            return 1.0
        return next(10**-od for od in (0.0, 0.1, 0.2, 0.3, 0.4, 0.5) if out * 10**-od <= self.limit + 1e-9)


# Gen 1: the lamp stands on the unused end of the plate and shines at the steering mirror.
# Gen 2: it looks out through its own hole beside the window, so it lights nothing on the way.
GEN1 = Layout("Gen 1", 0.024, 0.041, 0.080, 0.109, 0.060, HD309.lumens / 10**-0.5, HD309.solid_angle,
              0.018, (0.034, 0.083), 10**-0.5)
GEN2 = Layout("Gen 2", 0.033, 0.053, 0.100, 0.060, None, CINEBEAM.lumens, CINEBEAM.solid_angle, 0.030, ())


def trap_glow(layout: Layout, dust: float, pocket: bool) -> float:
    """Trap brightness as (reflectance / distance squared), 1/m2.

    ``pocket`` False: a wall of black velvet facing the plate. True: a sheet of black
    glass at 45 degrees that folds the light down into a velvet-lined pocket, so the
    camera sees the lining only by reflection and otherwise only dust on the glass.
    """
    if not pocket:
        return VELVET / layout.trap**2
    folded = fresnel(math.pi / 4) ** 2 * VELVET / layout.pocket**2
    return folded + math.pi * DUST_BSDF * dust * HALF / layout.trap**2


def stray(d: Diverter, layout: Layout, dust: float = CLEAN, pocket: bool = True,
          z: float = 3.0, wall: float = 0.5) -> dict[str, float]:
    """Unwanted light in the camera, as a multiple of the light from a wall ``z`` metres away.

    Stray light and picture fade by the same square law, but the stray light has
    centimetres to travel and the picture has metres. That ratio, not the splitter,
    is the problem.
    """
    signal = d.out * d.back * wall / z**2
    speck = math.pi * DUST_BSDF * dust * HALF  # dust as an equivalent matt reflectance
    parts = {
        "trap": d.dump * d.through * trap_glow(layout, dust, pocket),
        "plate dust": speck * (d.out * d.direct + d.through) / layout.plate**2,
        "window dust": speck * d.out * d.dust / layout.window**2,
    }
    if layout.mirror:
        parts["mirror dust"] = speck * d.out * d.dust / layout.mirror**2
    out = {k: v / signal for k, v in parts.items()}
    out["total"] = sum(out.values())
    return out


def lamp_stray(layout: Layout, dust: float = CLEAN, z: float = 3.0, behind_plate: bool = False) -> float:
    """Stray infrared, as a multiple of a perfectly white matt surface seen without films.

    ``behind_plate``: the lamps form a ring round the camera lens, so they light the dust
    on the diverter too. It does not depend on the picture, so it can be stored and subtracted.
    """
    speck = math.pi * DUST_BSDF * dust * HALF * _film_after(DUST_KEEPS)
    if behind_plate:
        near = [layout.plate, layout.window] + ([layout.mirror] if layout.mirror else [])
    else:
        near = list(layout.lamp_lights)
    return z * z * speck * HOT_BACK * sum(1.0 / p**2 for p in near)


def side_camera_stray(layout: Layout, dust: float, z: float = 3.0, wall: float = 0.5) -> float:
    """The same mirror and window dust, for a camera beside the lens with no diverter."""
    speck = math.pi * DUST_BSDF * dust * HALF
    places = [layout.window] + ([layout.mirror] if layout.mirror else [])
    return speck * sum(1.0 / p**2 for p in places) * z * z / wall


def picture_electrons(layout: Layout, share: float, z: float = 3.0, wall: float = 0.5,
                      seconds: float = FRAME) -> float:
    """Charge per pixel from a full-white picture on a wall, with ``share`` of the light surviving."""
    watts = white_power(layout.lumens, PRIMARIES)
    return sum(electrons(wall * w * share / (layout.solid_angle * z * z) / math.pi, nm, seconds, QE_VISIBLE)
               for w, nm in zip(watts, PRIMARIES))


def snr(signal: float, veil: float, pixels: float = 1.0) -> float:
    """Signal to noise after the stored stray light is subtracted, summed over ``pixels``.

    The part of the stray light that the stored picture gets wrong stays put from frame to
    frame, so averaging never beats ``1 / (SUBTRACT * stray)``.
    """
    noise = pixels * (signal + veil + READ_NOISE**2) + (pixels * SUBTRACT * veil) ** 2
    return pixels * signal / math.sqrt(noise)


def light_budget(layout: Layout, z: float = 3.0, wall: float = 0.5) -> dict:
    """Every diverter in one head: light on the wall, light in the camera, stray light."""
    white = replace(CINEBEAM if layout is GEN2 else HD309, lumens=layout.lumens)
    rows = {}

    def on_wall(share: float) -> float:
        return lux(replace(white, lumens=white.lumens * share), z)

    for key, d in DIVERTERS.items():
        nd = layout.filter_pass(d.out)
        row = {"name": d.name, "out": d.out, "filter": nd, "to_wall": d.out * nd, "back": d.back,
               "round_trip": d.out * d.back, "glint": d.glint,
               "lumens": layout.lumens * d.out * nd, "lux_3m": on_wall(d.out * nd),
               "plate_is_safety_part": layout.limit < 1.0 and nd > layout.limit + 1e-6}
        if d.picture:
            signal = picture_electrons(layout, d.out * nd * d.back, z, wall)
            clean = stray(d, layout, CLEAN, True, z, wall)
            row |= {"electrons": signal, "stray": clean,
                    "stray_dusty": stray(d, layout, DUSTY, True, z, wall)["total"],
                    "stray_velvet_only": stray(d, layout, CLEAN, False, z, wall)["trap"],
                    "snr": snr(signal, clean["total"] * signal),
                    "snr_ceiling": 1.0 / (SUBTRACT * clean["total"])}
        rows[key] = row
    side = picture_electrons(layout, layout.limit, z, wall)
    veil = side_camera_stray(layout, CLEAN, z, wall)
    rows["side"] = {"name": "Camera beside the lens, no diverter", "to_wall": layout.limit, "back": 1.0,
                    "lux_3m": on_wall(layout.limit), "electrons": side,
                    "stray": {"total": veil}, "stray_dusty": side_camera_stray(layout, DUSTY, z, wall),
                    "snr": snr(side, veil * side), "snr_ceiling": 1.0 / (SUBTRACT * veil)}
    return rows


def window_glint(yaw: float = 0.0, layout: Layout = GEN1, reflect: float = 0.01) -> dict[str, float]:
    """The lens seeing itself in its own flat window, for a window turned ``yaw`` from square."""
    aperture = FOCAL / F_NUMBER
    path = 2.0 * layout.window
    wall = 0.5 * 0.25 * math.pi * aperture**2 / (math.pi * 9.0)  # share of light a wall at 3 m returns
    return {"spot_deg": math.degrees((aperture + HD309.aperture) / path), "times_the_wall": reflect / wall,
            "in_picture": abs(yaw) < 0.5 * HD309.fov_h}


# --- 4. bright pupil ---------------------------------------------------------------------

RETURN_CONE = math.radians(1.5)  # assumed 1/e half-angle: 90 % at 0.5 degrees, 2 % at 3 degrees
FUNDUS = 0.05  # assumed: share of 850 nm light that enters the eye and comes back out
FUNDUS_KEEPS = 0.30  # assumed polarisation kept
EYE_FOCAL = 0.017  # m, reduced eye
LAMP = 1.0  # W/sr leaving the window, while lit
STROBE = 2e-3  # s
LAMP_LENS = 3e-3  # m, apparent diameter of each of the two emitters


def pupil_glow(separation: float, z: float) -> float:
    """How much of the full retinal glow is left with the lamp ``separation`` from the lens."""
    return math.exp(-((math.atan2(separation, z) / RETURN_CONE) ** 2))


def pupil_gain(pupil: float = 4e-3) -> float:
    """Glow of a pupil against a perfectly white matt surface beside it.

    The eye focuses the lamp to a spot and sends the light back in a narrow cone, so
    a few per cent of returned light looks as bright as white paint.
    """
    return FUNDUS * 0.25 * math.pi * pupil**2 / (EYE_FOCAL**2 * math.pi * RETURN_CONE**2)


def pupil_signal(z: float, pupil: float = 4e-3, layout: Layout = GEN1, coaxial: bool = True,
                 dust: float = CLEAN) -> dict[str, float]:
    """Charge and signal-to-noise for one pupil in one strobe."""
    white = electrons(LAMP / z**2 / math.pi, NIR, STROBE, QE_NIR)
    share = HOT_BACK if coaxial else 1.0
    glow = pupil_glow(layout.lamp_side, z)
    signal = white * pupil_gain(pupil) * glow * share * _film_after(FUNDUS_KEEPS)
    skin = white * 0.5 * share * _film_after(PLASTER_KEEPS)
    veil = white * (lamp_stray(layout, dust, z) if coaxial else 0.0)
    pixels = 0.25 * math.pi * EyeCamera().pupil_pixels(z, pupil) ** 2
    fill = min(1.0, pixels)  # a pupil smaller than a pixel shares it with skin
    return {"glow": glow, "electrons_per_pixel": signal, "skin": skin, "stray": veil,
            "pixels": pixels, "snr": snr(fill * signal, skin + veil, max(1.0, pixels))}


def lamp_exposure(closest: float = GEN1.lamp_lights[-1], rate: float = 120.0) -> dict[str, float]:
    """The lamp against the ICNIRP 2013 infrared limits, with an eye touching the window."""
    peak = LAMP / closest**2
    radiance = 0.5 * LAMP / (0.25 * math.pi * LAMP_LENS**2) * 10 ** ((700.0 - NIR) / 500.0)
    return {"stuck_on_w_m2": peak, "average_w_m2": peak * STROBE * rate, "limit_w_m2": 100.0,
            "stuck_on_minutes_allowed": (18000.0 / peak) ** (4.0 / 3.0) / 60.0,
            "stuck_on_retina_share": radiance / (6000.0 / (LAMP_LENS / closest))}


def lamp_dot(layout: Layout = GEN1, reflect: float = 0.02) -> dict[str, float]:
    """The lamp seen by the camera in the flat window, through crossed films."""
    path = layout.lamp_lights[-1] + layout.window
    radiance = 0.5 * LAMP / (0.25 * math.pi * LAMP_LENS**2) * reflect * HOT_BACK * _film_after(1.0)
    return {"dot_deg": math.degrees((LAMP_LENS + FOCAL / F_NUMBER) / path),
            "off_axis_deg": math.degrees(layout.lamp_side / path),
            "electrons": electrons(radiance, NIR, STROBE, QE_NIR)}


# --- 5. fit --------------------------------------------------------------------------------

CAMERA_FIELD = (math.radians(15.0), math.radians(22.5))  # half-angles kept by the Gen 1 diverter
STOCK_PLATE = (0.0252, 0.0356)  # m, across the fold and along it


LENS_SIDE, LENS_DEEP = (0.0, 0.020, 0.035), (0.010, 0.020, 0.035)  # m, the likely range of LG's lens


def gen2_head(lens_y: float = 0.0, recess: float = 0.020, camera: tuple[float, float] = (0.025, 0.022),
              turn: float = 0.0, margin: float = math.radians(3.0)) -> dict[str, float]:
    """Gen 2 head with a diverter in front of every lens.

    ``lens_y`` is how far the lens sits from the middle of LG's front face, on the
    side away from the camera, and ``recess`` how far its exit pupil lies behind that
    face. Neither is published. ``camera`` is (board width, depth from lens to connector).
    ``turn`` is the angle between the middle of the picture and the square-on direction,
    positive if the picture turns away from the camera. The box may slide back from the
    shaft line to make room.
    """
    _, wide, length = CINEBEAM.box
    c, s = math.cos(turn), math.sin(turn)
    fold = 0.5 * CINEBEAM.fov_v + margin
    clear = 0.002  # glass to box
    t, half = math.tan(fold), 0.5 * camera[0]
    distance = max((recess + clear) / min((c + s * t) / (1.0 + t), (c - s * t) / (1.0 - t)),
                   (recess + 0.0005 + c * half - min(0.0, s * camera[1])) / (c + s))
    size = footprint(distance, fold, 0.5 * CINEBEAM.fov_h + margin)
    ahead = [(distance + half, -distance - camera[1]), (distance - half, -distance - camera[1]),
             (distance + half, -distance), (size["far"] + clear, size["far"] - distance + clear)]
    turned = [(c * x - s * y, s * x + c * y) for x, y in ahead]
    corners = [(0.5 * length - recess + x, lens_y + y) for x, y in turned]
    corners += [(sx * 0.5 * length, sy * 0.5 * wide) for sx in (-1, 1) for sy in (-1, 1)]

    def reach(slide: float) -> float:
        return max(math.hypot(x - slide, y) for x, y in corners)

    slides = [k * 2.5e-4 for k in range(121)]
    slide = min(slides, key=reach)
    return {"distance_mm": 1e3 * distance, "plate_mm": (1e3 * size["slope"], 1e3 * size["width"]),
            "diameter_mm": 1e3 * 2.0 * (reach(slide) + 0.009), "slide_mm": 1e3 * slide,
            "ahead_of_box_mm": 1e3 * (max(x for x, _ in turned) - recess)}


def head_growth(sign: int) -> list[float]:
    """Millimetres the head grows because LG throws its picture to one side, over the likely lenses.

    ``sign`` +1: the camera sits on the side the picture turns away from. -1: the other side.
    """
    turn = 0.5 * CINEBEAM.fov_v * sign
    return [gen2_head(y, r, turn=turn)["diameter_mm"] - gen2_head(y, r)["diameter_mm"]
            for y in LENS_SIDE for r in LENS_DEEP]


BOM_GEN1 = (  # what changes on the Gen 1 staff: (part, dollars, listed or estimate)
    ("Short-pass dichroic plate, 25.2 × 35.6 mm, edge at 800 nm", 200, "listed, rounded up"),
    ("OV9281 camera with trigger input", 62, "listed"),
    ("6 mm class lens and 850 nm band-pass filter", 60, "estimate"),
    ("Lamp ring and dark lamps, 850 nm, fixed-current driver", 40, "estimate"),
    ("Infrared polarising film, two pieces", 30, "estimate"),
    ("Black glass, velvet, printed holder", 25, "estimate"),
)
BOM_PAIR = (  # the Phase 3 kit for the same lens, EYE_SAFE_ANTIMAP.md section 10
    ("Two OV9281 cameras with trigger input", 124, "listed"),
    ("Two 850 nm band-pass filters", 60, "estimate"),
    ("Lamps and driver", 40, "estimate"),
    ("Rigid bracket", 30, "estimate"),
)


# --- report ----------------------------------------------------------------------------------

def geometry_report() -> dict:
    plate = Plate(GEN1.plate)
    ideal = camera_place(plate)
    pupil, miss = apparent_pupil(plate)
    raster = footprint(GEN1.plate, 0.5 * HD309.fov_v, 0.5 * HD309.fov_h)
    camera = footprint(GEN1.plate, *CAMERA_FIELD)
    beam = 0.5 * HD309.fov_v
    return {
        "camera_mm": [1e3 * v for v in ideal],
        "glass_moves_pupil_mm": 1e3 * norm(pupil),
        "rays_miss_pupil_mm": 1e3 * miss,
        "disagreement_mm": {f"{z:g}": 1e3 * disagreement(plate, ideal, z) for z in (0.5, 1.0, 2.0, 5.0, 50.0)},
        "disagreement_side_35mm": {
            f"{z:g}": 1e3 * disagreement(plate, add(ideal, (0.0, 0.035, 0.0)), z) for z in (0.5, 1.0, 2.0, 5.0)},
        "raster_plate_mm": {k: 1e3 * v for k, v in raster.items()},
        "camera_plate_mm": {k: 1e3 * v for k, v in camera.items()},
        "ghost": {
            "dichroic": ghost(1.1e-3, HOT_LOSS, 0.01), "50/50": ghost(1.0e-3, 0.5, 0.01),
            "wedged_30_arcmin_pixels": ghost(1.0e-3, 0.5, 0.01, math.radians(0.5))["turn_rad"] / HD309.pixel},
        "edge_nm": {name: {f"{math.degrees(a):.1f}": edge_at(a, nm) for a in
                           (math.pi / 4 - CAMERA_FIELD[0], math.pi / 4 - beam, math.pi / 4, math.pi / 4 + beam)}
                    for name, nm in (("dichroic_800", 800.0), ("hot_mirror_725", 725.0))},
    }


def parallax_report() -> dict:
    mm = 1e3
    loops = {name: sum(loop_timing(name)[k] ** (-1 if k == 0 else 1) for k in (0, 1)) for name in STUDY_LOOPS}
    fast = loops["Bought parts, 1080p at 240 Hz"]
    return {
        "loop_ms": {k: mm * v for k, v in loops.items()},
        "aim_miss_mm": {f"{z:g}": {f"{mm * e:g}": {f"{mm * b:g}": mm * parallax(b, z, e) for b in OFFSETS}
                                   for e in DEPTH_ERRORS} for z in DEPTHS},
        "no_range_miss_mm": {f"{z:g}": {f"{mm * b:g}": mm * fixed_map_miss(b, z) for b in OFFSETS}
                             for z in DEPTHS},
        "blind_sliver_mm": {f"{mm * b:g}": mm * blind_sliver(b, 1.5, 3.0) for b in OFFSETS},
        "mask_mm": {
            kind: {f"{v:g}": {f"{z:g}": {f"{mm * e:g}": {
                name: mm * mask_needed(core_radius(v, fast, z, predict), b, z, e)
                for name, b in (("offset", 0.035), ("eyetap", 0.0))} for e in DEPTH_ERRORS}
                for z in DEPTHS} for v in SPEEDS}
            for kind, predict in (("where it was", False), ("where it will be", True))},
        "core_mm": {f"{z:g}": mm * core_radius(0.0, fast, z, True) for z in DEPTHS},
        "running_closer_m": {name: 6.0 * loop for name, loop in loops.items()},
        "running_closer_miss_mm": {name: mm * 0.035 * 6.0 * loop / 1.0 for name, loop in loops.items()},
    }


def pupil_report() -> dict:
    return {
        "glow_by_separation": {f"{1e3 * s:g}": {f"{z:g}": pupil_glow(s, z) for z in DEPTHS}
                               for s in (GEN1.lamp_side, 0.035, 0.120, 0.230)},
        "gain_4mm": pupil_gain(), "gain_6mm": pupil_gain(6e-3),
        "coaxial": {f"{z:g}": {f"{1e3 * p:g} mm": pupil_signal(z, p) for p in (4e-3, 6e-3)} for z in DEPTHS},
        "beside": {f"{z:g}": pupil_signal(z, 4e-3, coaxial=False)["snr"] for z in DEPTHS},
        "dusty": {f"{z:g}": pupil_signal(z, 4e-3, dust=DUSTY)["snr"] for z in DEPTHS},
        "gen2": {f"{z:g}": pupil_signal(z, 4e-3, GEN2)["snr"] for z in DEPTHS},
        "ring_round_lens_stray": lamp_stray(GEN1, behind_plate=True) / lamp_stray(GEN1),
        "lamp": lamp_exposure(), "lamp_dot": lamp_dot(),
    }


def visible_leak(layout: Layout, od: float = 4.0) -> float:
    """Picture light that gets past the infrared filter in one strobe, electrons per pixel."""
    d = DIVERTERS["hot_visible"]
    signal = picture_electrons(layout, d.out * layout.filter_pass(d.out) * d.back, seconds=STROBE)
    return signal * (1.0 + stray(d, layout)["total"]) * 10**-od


def surfaces() -> dict[str, dict[str, float]]:
    """What three kinds of camera make of four kinds of surface, against matt white = 1."""
    kinds = {"Matt white plaster": PLASTER_KEEPS, "Dark matt paint": 0.40, "Silver screen or foil": 0.90,
             "Mirror or window pane": 1.0}
    crossed, turned = (polarised_return(PLASTER_KEEPS, q) for q in (False, True))
    return {name: {"plain": 1.0, "crossed": polarised_return(k, False) / crossed,
                   "quarter_wave": polarised_return(k, True) / turned, "keeps": k} for name, k in kinds.items()}


def report() -> dict:
    """Everything that needs no random trials."""
    gap = FRAME - HD309_ACTIVE
    return {
        "geometry": geometry_report(),
        "parallax": parallax_report(),
        "light": {"gen1": light_budget(GEN1), "gen2": light_budget(GEN2)},
        "surfaces": surfaces(),
        "stray": {
            "square_law": {str(mm): (3.0 / (mm * 1e-3)) ** 2 for mm in (24, 41, 60)},
            "velvet_wall_times_picture": stray(DIVERTERS["npbs_50"], GEN1, pocket=False)["trap"],
            "flight_ns": 2.0 * 3.0 / 2.99792e8 * 1e9,
            "pixel_ns": 1e9 / (math.pi * HD309_LINE_HZ * 1280.0),
            "visible_leak_electrons": {"gen1": visible_leak(GEN1), "gen2": visible_leak(GEN2)},
            "laser_gap_ms": 1e3 * gap,
        },
        "window_glint": window_glint(),
        "pupil": pupil_report(),
        "gen2_head": {f"lens {1e3 * y:g} mm off centre, pupil {1e3 * r:g} mm deep": gen2_head(y, r)
                      for y in LENS_SIDE for r in LENS_DEEP},
        "gen2_head_growth_mm": {name: [min(got), max(got)] for name, got in (
            ("camera on the side the picture turns away from", head_growth(1)),
            ("camera on the side it turns toward", head_growth(-1)))},
        "bom_usd": {"eyetap": sum(p for _, p, _ in BOM_GEN1), "pair": sum(p for _, p, _ in BOM_PAIR)},
    }
