"""High-resolution crown options: every derived number in docs/HOLODECK_HIRES.md.

Sharpness is judged the way display standards do it. Show finer and finer
stripes until their contrast falls to 25 % (the ICDM threshold for pictures);
two pixels per stripe pair at that point is the *effective* resolution. It can
never exceed the addressed pixels, and for most real engines it is well below.

``python3 -m sim holodeck`` prints the numbers and draws the figures.
"""

from __future__ import annotations

import math
import statistics
from dataclasses import dataclass, replace

from .eyesafety import RasterBeam, white_power
from .stabilize import Sway
from .staff import Projector
from .trades import (
    LOADS_W,
    MASSES,
    bending_mode_hz,
    mirror_footprint,
    runtime_hours,
    shaft_mode_hz,
    spot_diameter,
    tip_over,
)
from .vec import Vec, add, along, cross, dot, scale, sub, unit

GREEN = 532e-9  # m, where the eye resolves best
PICTURE_CONTRAST = 0.25  # ICDM threshold for pictures; text needs 0.5
ACUITY_20_20, ACUITY_LIMIT = 60.0, 94.0  # px/deg: 20/20 vision; mean limit in Ashraf et al. 2025
LENS_SIGMA = 0.2  # assumed lens blur, in native pixels (one sigma)


@dataclass(frozen=True)
class Engine:
    """One projector. ``aperture`` is the beam where it leaves, in metres.

    A scanned engine draws with one thin beam, so its aperture is the 1/e^2 beam
    diameter and nothing needs focusing. An imaged engine (DLP, LCoS) throws a
    whole picture through a lens; its aperture is the lens exit pupil.
    """

    name: str
    width: int
    height: int
    fov_h: float
    fov_v: float
    lumens: float
    scanned: bool
    aperture: float
    shift: int = 1  # 2: each axis is doubled by shifting a coarser chip
    contrast: float = math.inf  # full on / full off with the light source steady
    watts: float = 0.0
    kg: float = 0.0
    usd: float = 0.0
    box: tuple[float, float, float] = (0.0, 0.0, 0.0)  # m: width, height, length along the beam

    @property
    def nominal_ppd(self) -> float:
        return self.width / math.degrees(self.fov_h)

    @property
    def pixel(self) -> float:
        """Addressed pixel pitch, radians."""
        return self.fov_h / self.width

    @property
    def solid_angle(self) -> float:
        return Projector(fov_h=self.fov_h, fov_v=self.fov_v).solid_angle

    def zoomed(self, power: float, **changes) -> Engine:
        """The same engine behind an afocal lens: ``power`` > 1 narrows and sharpens."""
        def squeeze(fov: float) -> float:
            return 2.0 * math.atan(math.tan(0.5 * fov) / power)

        return replace(self, fov_h=squeeze(self.fov_h), fov_v=squeeze(self.fov_v),
                       aperture=self.aperture * power, **changes)


def _throw(width_mm: float, height_mm: float, distance_mm: float) -> tuple[float, float]:
    return (2.0 * math.atan(0.5 * width_mm / distance_mm), 2.0 * math.atan(0.5 * height_mm / distance_mm))


HD309 = Engine("HD309 laser scanner", 1280, 720, math.radians(39), math.radians(23),
               34 * 10**-0.5, True, 0.8e-3, watts=5.5, kg=0.047, usd=223.44,
               box=(0.0384, 0.0152, 0.052))
# LG owner's manual: 1107 x 623 mm at 1328 mm; 80 x 135 x 135 mm; 65 W; 1.49 kg.
# Exit pupil: 12.4 mm focal length at an assumed f/2. Contrast: typical of the chip.
_H, _V = _throw(1107, 623, 1328)
CINEBEAM = Engine("4K RGB-laser DLP (CineBeam Q)", 3840, 2160, _H, _V, 500, False, 6.2e-3, shift=2,
                  contrast=1500, watts=65, kg=1.49, usd=999, box=(0.080, 0.135, 0.135))
# JVC DLA-VS2600 with its 0.94-1.30 lens at 1.2: a native 4K chip, for comparison.
NATIVE_4K = Engine("Native 4K LCoS (JVC DLA-VS2600)", 4096, 2160, 2 * math.atan(0.5 / 1.2),
                   2 * math.atan(0.5 / 1.2 * 2160 / 4096), 1300, False, 7.0e-3, contrast=30000,
                   watts=330, kg=14.4, box=(0.450, 0.181, 0.476))
LED_1080P = Engine("1080p LED DLP (DLP4710 class)", 1920, 1080, 2 * math.atan(0.5 / 1.2),
                   2 * math.atan(0.5 / 1.2 * 9 / 16), 450, False, 7.0e-3, contrast=1000)


# --- sharpness --------------------------------------------------------------------

def _sinc(x: float) -> float:
    return 1.0 if abs(x) < 1e-9 else math.sin(x) / x


def _disc(x: float) -> float:
    """Contrast left by a uniform disc of blur, 2 J1(x) / x."""
    if x < 1e-6:
        return 1.0
    n = 48
    j1 = sum(math.cos(t - x * math.sin(t)) for t in (math.pi * (k + 0.5) / n for k in range(n))) / n
    return 2.0 * j1 / x


def _diffraction(s: float) -> float:
    return 0.0 if s >= 1.0 else 2.0 / math.pi * (math.acos(s) - s * math.sqrt(1.0 - s * s))


def contrast_at(e: Engine, f: float, z: float, focus: float | None = None, smear: float = 0.0) -> float:
    """Contrast of a sine pattern of ``f`` cycles per radian on a wall ``z`` metres away.

    ``focus`` is the distance the lens is set to (``None``: exactly on the wall).
    ``smear`` is how far the picture moves, in radians, while one frame is held.
    """
    if e.scanned:
        spot = spot_diameter(z, e.aperture) / z
        return _sinc(math.pi * f * e.pixel) * math.exp(-((math.pi * spot * f) ** 2) / 8.0)
    native = e.pixel * e.shift
    blur = 0.0 if focus is None else e.aperture * abs(1.0 / z - 1.0 / focus)
    return (_sinc(math.pi * f * native) * math.exp(-2.0 * (math.pi * LENS_SIGMA * native * f) ** 2)
            * _disc(math.pi * blur * f) * _diffraction(f * GREEN / e.aperture)
            * _sinc(math.pi * smear * f))


def effective_ppd(e: Engine, z: float = 3.0, focus: float | None = None, smear: float = 0.0,
                  contrast: float = PICTURE_CONTRAST) -> float:
    """Pixels per degree that survive: capped by the addressed pixels."""
    top = 0.5 / e.pixel
    steps = 400
    for k in range(1, steps + 1):
        if contrast_at(e, top * k / steps, z, focus, smear) < contrast:
            lo, hi = top * (k - 1) / steps, top * k / steps
            for _ in range(30):
                mid = 0.5 * (lo + hi)
                lo, hi = (mid, hi) if contrast_at(e, mid, z, focus, smear) >= contrast else (lo, mid)
            return 2.0 * math.radians(1.0) * lo
    return e.nominal_ppd


IDEAL = Engine("unlimited pixels", 40000, 40000, math.radians(45), math.radians(45), 1, False, 1e-3)


def focus_free_limit(e: Engine = IDEAL, near: float = 1.5, far: float = 5.0) -> tuple[float, float]:
    """Best sharpness a lens that never refocuses can hold from ``near`` to ``far``.

    A wide lens blurs out of focus and a narrow one blurs by diffraction, so one
    aperture in between is best. Returns ``(px/deg at the worse end, that
    aperture in metres)``, with the focus set midway in dioptres.
    """
    focus = 2.0 / (1.0 / near + 1.0 / far)

    def worst(aperture: float) -> float:
        return min(effective_ppd(replace(e, aperture=aperture), z, focus) for z in (near, far))

    sizes = [0.5e-3 * 1.05**k for k in range(50)]
    best = max(sizes, key=worst)
    return worst(best), best


def side_tile_ppd(e: Engine, wall: float, yaw: float, portrait: bool = True) -> tuple[float, float]:
    """Sharpness at (centre, worst edge) of a tile aimed ``yaw`` off square to a flat wall.

    The lens focuses a flat plane square to its own axis; the wall is not that
    plane, so the picture's two side edges fall in front of and behind focus.
    """
    half = 0.5 * (e.fov_v if portrait else e.fov_h)
    def depth(angle: float) -> float:  # along the lens axis
        return wall / math.cos(yaw + angle) * math.cos(angle)

    focus = 2.0 / (1.0 / depth(-half) + 1.0 / depth(half))
    return effective_ppd(e, depth(0.0), focus), min(effective_ppd(e, depth(a), focus) for a in (-half, half))


def sway_smear(sway: Sway = Sway(bump=0.0), hold: float = 1 / 60) -> float:
    """RMS angle the picture slides during one held frame of a rocking staff, radians."""
    rates = [math.hypot(*sway.rate(0.01 * k)) for k in range(1000)]
    return hold * math.sqrt(statistics.fmean(r * r for r in rates))


# --- light --------------------------------------------------------------------------

def lux(e: Engine, z: float = 3.0) -> float:
    return e.lumens / (e.solid_angle * z * z)


def black_lux(e: Engine, z: float = 3.0) -> float:
    """Grey glow where the picture should be black."""
    return lux(e, z) / e.contrast


def scanned_class2_lumens(e: Engine) -> float:
    """Brightest white that keeps a scanned engine inside Class 2 (estimate)."""
    beam = RasterBeam(lumens=34.0, fov_h=e.fov_h, fov_v=e.fov_v, beam_diameter=e.aperture)
    return beam.max_lumens("2")


BLUE_WEIGHT = {645.0: 0.001, 525.0: 0.032, 465.0: 0.70}  # ICNIRP 2013, table of B(lambda)


def lens_hazard(e: Engine, r: float) -> dict[str, float]:
    """An imaged engine against the projector limits, looking into the lens at ``r`` metres.

    Retinal thermal limit 28 000 / alpha W m^-2 sr^-1 for a blink; blue-light limit
    10^6 J m^-2 sr^-1. Both average over at least 11 mrad (IEC 62471-5, ICNIRP 2013).
    """
    wavelengths = tuple(BLUE_WEIGHT)
    power = white_power(e.lumens, wavelengths)
    alpha = max(0.011, e.aperture / r)
    per_watt = 1.0 / (e.solid_angle * r * r) / (0.25 * math.pi * alpha * alpha)
    blue = per_watt * sum(p * BLUE_WEIGHT[w] for p, w in zip(power, wavelengths))
    return {
        "optical_watts": sum(power),
        "thermal_ratio": per_watt * sum(power) / (28000.0 / min(alpha, 0.1)),
        "blue_radiance": blue,
        "blue_ratio_to_group_1": blue / 1e4,  # Risk Group 1 allows 100 s
        "blue_limit_seconds": 1e6 / blue,
    }


def speckle_floor(e: Engine, viewer: float = 3.0, wall: float = 3.0, pupil: float = 3e-3) -> float:
    """Lowest speckle contrast per colour, however well the light is scrambled.

    A lens can average no more independent patterns than the number of eye-pupil
    sized patches it presents to the wall (Goodman). A thin beam presents one.
    """
    patches = (e.aperture / wall) ** 2 / (pupil / viewer) ** 2
    return min(1.0, patches**-0.5)


# --- tiling -------------------------------------------------------------------------

@dataclass(frozen=True)
class Tiling:
    engine: Engine
    count: int
    portrait: bool = False
    overlap: float = math.radians(3.0)

    def _across(self) -> tuple[float, int]:
        e = self.engine
        return (e.fov_v, e.height) if self.portrait else (e.fov_h, e.width)

    @property
    def spacing(self) -> float:
        return self._across()[0] - (self.overlap if self.count > 1 else 0.0)

    @property
    def field(self) -> tuple[float, float]:
        """Seamless picture, radians (width, height)."""
        e, (fov, _) = self.engine, self._across()
        return fov + (self.count - 1) * self.spacing, e.fov_h if self.portrait else e.fov_v

    @property
    def pixels(self) -> tuple[int, int]:
        e, (fov, px) = self.engine, self._across()
        shared = px * self.overlap / fov
        return round(self.count * px - (self.count - 1) * shared), e.width if self.portrait else e.height

    def effective_megapixels(self, z: float = 3.0) -> float:
        share = effective_ppd(self.engine, z) / self.engine.nominal_ppd
        w, h = self.pixels
        return w * h * share * share / 1e6


def sphere_megapixels(ppd: float = ACUITY_20_20) -> float:
    """Pixels needed to cover every direction at once."""
    return 4.0 * math.pi * math.degrees(1.0) ** 2 * ppd * ppd / 1e6


def seam_errors(e: Engine, tilt_gradient_k: float = 1.0, leg: float = 0.020, base: float = 0.040,
                expansion: float = 23.6e-6, pupil_gap: float = 0.086, map_error: float = 0.002,
                z: float = 3.0) -> dict[str, float]:
    """What moves two neighbouring tiles apart, in pixels of ``e``."""
    return {
        "mount_px_per_K": expansion * leg * tilt_gradient_k / base / e.pixel,
        "mirror_px_per_K": 2.0 * expansion * leg * tilt_gradient_k / base / e.pixel,
        "map_error_px": pupil_gap * map_error / (z * z) / e.pixel,
        "map_error_for_half_pixel_mm": 1e3 * 0.5 * e.pixel * z * z / pupil_gap,
    }


# --- crown geometry -------------------------------------------------------------------

def stack_crown(t: Tiling, gap: float = 0.006, clearance: float = 0.006, shell: float = 0.003) -> dict:
    """Sealed projectors stacked up the shaft line, each turned one tile further. No mirrors."""
    w, h, length = t.engine.box
    wide, tall = (h, w) if t.portrait else (w, h)
    return {
        "diameter_mm": 1e3 * (math.hypot(wide, length) + 2.0 * (clearance + shell)),
        "height_mm": 1e3 * (t.count * (tall + gap) + 2.0 * shell),
        "pupil_gap_mm": 1e3 * (tall + gap),
        "tiles_meet_at_m": tiles_meet(t, 0.5 * length) if t.count > 1 else None,
    }


def tiles_meet(t: Tiling, radius: float) -> float:
    """Distance from the shaft at which two fanned pictures first touch.

    Each lens sits ``radius`` ahead of the shaft line. Closer than this there is a
    dark gap between neighbours; beyond it they overlap and can be blended.
    """
    fov, half_turn = t._across()[0], 0.5 * t.spacing
    # By symmetry the two facing edges cross on the line half way between the axes.
    start = (radius * math.cos(half_turn), radius * math.sin(half_turn))
    slope = math.tan(0.5 * fov - half_turn)
    return start[0] + start[1] / slope


def shared_mirror_crown(e: Engine, overlap: float = math.radians(3.0), clearance: float = 0.006,
                        shell: float = 0.003) -> dict:
    """Three engines in a ring, tilted inward and firing up at one 45-degree mirror.

    The engines sit as close as their own bodies allow. Their tilt is what makes
    the two upper pictures meet side by side; the third lands centred below them.
    """
    best = None
    for tangential, radial in ((e.box[0], e.box[1]), (e.box[1], e.box[0])):
        inner = 0.5 * tangential / math.tan(math.radians(60))
        corner = math.hypot(inner + radial, 0.5 * tangential)
        if best is None or corner < best[0]:
            best = corner, inner + 0.5 * radial
    corner, lens_radius = best
    tilt = math.asin(math.sin(0.5 * (e.fov_h - overlap)) / math.sin(math.radians(60)))
    drop = lens_radius / math.tan(tilt)
    normal = unit((1.0, 0.0, -1.0))  # reflecting face looks down and out toward +x
    slope, side = unit((1.0, 0.0, 1.0)), (0.0, 1.0, 0.0)
    low = high = wide = 0.0
    for k in range(3):
        psi = 2.0 * math.pi * k / 3.0
        origin = (lens_radius * math.cos(psi), lens_radius * math.sin(psi), -drop)
        axis = unit(scale(origin, -1.0))
        right = unit(cross(axis, (1.0, 0.0, 0.0)))
        down = cross(axis, right)
        for sx in (-1, 0, 1):
            for sy in (-1, 0, 1):
                ray = add(axis, add(scale(right, sx * math.tan(0.5 * e.fov_h)),
                                    scale(down, sy * math.tan(0.5 * e.fov_v))))
                spot: Vec = along(origin, ray, dot(sub((0.0, 0.0, 0.0), origin), normal) / dot(ray, normal))
                low, high = min(low, dot(spot, slope)), max(high, dot(spot, slope))
                wide = max(wide, abs(dot(spot, side)))
    pupil = e.aperture
    return {
        "engine_tilt_deg": math.degrees(tilt),
        "ring_diameter_mm": 2e3 * (corner + clearance + shell),
        "lens_to_mirror_mm": 1e3 * math.hypot(drop, lens_radius),
        "mirror_length_mm": 1e3 * (high - low + pupil * math.sqrt(2.0)),
        "mirror_width_mm": 1e3 * (2.0 * wide + pupil),
    }


def fold_mirror(e: Engine, distance: float = 0.070) -> dict[str, float]:
    """One flat 45-degree mirror for one engine, ``distance`` from the exit pupil."""
    low, high, half = mirror_footprint(0.0, distance, proj=Projector(fov_h=e.fov_h, fov_v=e.fov_v))
    return {"length_mm": 1e3 * (high - low + e.aperture * math.sqrt(2.0)),
            "width_mm": 1e3 * (2.0 * half + e.aperture)}


def mirror_blur(e: Engine, sag: float = 5 * 532e-9, size: float = 0.075) -> float:
    """Blur in pixels from a mirror that is bowed by ``sag`` across ``size`` metres."""
    dioptres = 2.0 * 8.0 * sag / (size * size)
    return e.aperture * dioptres / e.pixel


# --- heat, power, weight ----------------------------------------------------------------

def crown_air(watts: float, rise: float = 10.0, speed: float = 2.0) -> dict[str, float]:
    """Air needed to keep sealed projectors within ``rise`` K of the room."""
    flow = watts / (1.18 * 1006.0 * rise)
    return {"litres_per_s": 1e3 * flow, "cfm": flow / 4.719e-4, "vent_cm2": 1e4 * flow / speed}


FULL_KIT = {  # estimates in dollars, on top of the engines
    "pan stage and slip ring for the heavier head": 450,
    "crown shell, frame and air path": 300,
    "computer with enough 4K outputs": 900,
    "near-infrared stereo cameras, two per engine at $62": 372,
    "infrared lamps and their driver": 100,
    "floor battery, 600 Wh": 350,
}
HEAD_TODAY = 139.7  # mm, cad/scad/params.scad
MIRROR_TODAY = 72.0


@dataclass(frozen=True)
class Option:
    """One crown: its engines, and what they need around them."""

    key: str
    label: str
    tilings: tuple[Tiling, ...]  # the first is the main picture, the second an inset
    compute_watts: float  # allowance
    crown_mm: float  # outside diameter
    extras: dict  # what else to buy, dollars, estimates

    @property
    def engines(self) -> int:
        return sum(t.count for t in self.tilings)

    def total(self, field: str) -> float:
        return sum(t.count * getattr(t.engine, field) for t in self.tilings)


def options() -> list[Option]:
    squeezed = HD309.zoomed(2.0)
    squeezed = replace(squeezed, lumens=min(HD309.lumens, scanned_class2_lumens(squeezed)))
    one, three = Tiling(CINEBEAM, 1), Tiling(CINEBEAM, 3, True)
    wider = HEAD_TODAY + shared_mirror_crown(HD309)["mirror_width_mm"] - MIRROR_TODAY
    return [
        Option("gen1", "Gen 1: one laser scanner", (Tiling(HD309, 1),), 7, HEAD_TODAY, {"filter": 52}),
        Option("a_scan", "A: three laser scanners side by side", (Tiling(HD309, 3),), 15, wider,
               {"filters": 155, "wider mirror and frame": 250, "more video outputs": 150}),
        Option("a_scan_fine", "A: four laser scanners, squeezed 2x", (Tiling(squeezed, 4),), 15, 180,
               {"filters": 206, "beam expanders": 400, "mirrors and frame": 350, "more video outputs": 200}),
        Option("b", "B: one 4K laser DLP", (one,), 15, stack_crown(one)["diameter_mm"],
               {"crown shell, frame and air path": 250, "two near-infrared cameras": 124,
                "infrared lamps and their driver": 100, "bigger battery": 150}),
        Option("a_4k", "A + B: three 4K laser DLPs, portrait", (three,), 60, stack_crown(three)["diameter_mm"],
               FULL_KIT),
        Option("c", "C: 4K wide field plus 4K steered inset",
               (Tiling(CINEBEAM.zoomed(0.5), 1), Tiling(CINEBEAM.zoomed(1.5), 1)), 40, 230,
               {**FULL_KIT, "near-infrared stereo cameras, two per engine at $62": 248,
                "computer with enough 4K outputs": 500, "wide and narrow lens attachments": 600,
                "fast steering mirror": 300}),
    ]


def summarise(o: Option) -> dict:
    main = o.tilings[0]
    e = main.engine
    field = [math.degrees(a) for a in main.field]
    out = {
        "label": o.label,
        "engines": o.engines,
        "field_deg": field,
        "width_at_3m_m": 2 * 3.0 * math.tan(0.5 * main.field[0]) if main.field[0] < 2.6 else None,
        "height_at_3m_m": 2 * 3.0 * math.tan(0.5 * main.field[1]),
        "pixels": list(main.pixels),
        "nominal_ppd": e.nominal_ppd,
        "effective_ppd_3m": effective_ppd(e),
        "effective_megapixels": main.effective_megapixels(),
        "lumens": o.total("lumens"),
        "lux_3m": lux(e),
        "black_lux_3m": black_lux(e),
        "engine_watts": o.total("watts"),
        "engine_kg": o.total("kg"),
        "compute_watts": o.compute_watts,
        "crown_mm": o.crown_mm,
        "usd": o.total("usd") + sum(o.extras.values()),
        "air": crown_air(o.total("watts")),
    }
    if len(o.tilings) > 1:
        inset = o.tilings[1]
        out["inset"] = {
            "field_deg": [math.degrees(a) for a in inset.field],
            "nominal_ppd": inset.engine.nominal_ppd,
            "effective_ppd_3m": effective_ppd(inset.engine),
            "lux_3m": lux(inset.engine),
        }
    return out


def gen2_staff(crown_height: float = 1.60, shell_kg: float = 1.6, battery_kg: float = 3.2,
               battery_wh: float = 600.0) -> dict:
    """The recommended Gen 2 staff: weight, balance, power, cost."""
    target = next(o for o in options() if o.key == "a_4k")
    fixed = {k: v for k, v in MASSES.items() if k not in ("head and pan stage", "battery and safety bay")}
    od, wall = 0.0762, 3.175e-3  # a 3 inch tube, stiff enough for the heavier head
    kg, height = MASSES["shaft tube"]
    fixed["shaft tube"] = (kg * wall * (od - wall) / (1.651e-3 * (0.0508 - 1.651e-3)), height)
    masses = {**fixed, "projectors and head": (target.total("kg") + shell_kg, crown_height),
              "floor battery": (battery_kg, 0.06)}
    support = sum(v for k, v in LOADS_W.items() if "projector" not in k and "CM5" not in k)
    load = target.total("watts") + target.compute_watts + support
    today = tip_over(MASSES, 0.28)
    head = target.total("kg") + shell_kg + MASSES["camera collar"][0]
    return {
        "head_kg": head,
        "shaft_mode_hz": {
            "today": shaft_mode_hz(),
            "same 50.8 mm shaft": bending_mode_hz(0.0508, 1.651e-3, crown_height, head),
            "76.2 mm shaft, 3.2 mm wall": bending_mode_hz(od, wall, crown_height, head),
        },
        "today": today,
        "gen2": tip_over(masses, 0.28),
        "load_W": load,
        "runtime_h_600Wh": runtime_hours(1, battery_wh, load=load),
        "runtime_h_todays_battery": runtime_hours(8, load=load),
        "head_and_support_usd": target.total("usd") + sum(FULL_KIT.values()),
        "extras_usd": FULL_KIT,
    }


def report() -> dict:
    """All numbers quoted in docs/HOLODECK_HIRES.md, JSON-friendly."""
    distances = (1.5, 2.0, 3.0, 4.0, 5.0)
    portrait, landscape = Tiling(CINEBEAM, 3, True), Tiling(CINEBEAM, 3)
    limit, aperture = focus_free_limit()
    slow, slow_aperture = focus_free_limit(CINEBEAM)
    slow_lens = replace(CINEBEAM, aperture=slow_aperture)
    smear = sway_smear()
    squeezed = HD309.zoomed(2.0)
    return {
        "options": {o.key: summarise(o) for o in options()},
        "engines_at_3m": {e.name: {
            "nominal_ppd": e.nominal_ppd, "effective_ppd": effective_ppd(e),
            "text_ppd": effective_ppd(e, contrast=0.5), "lux": lux(e), "black_lux": black_lux(e),
            "speckle_floor": speckle_floor(e)} for e in (HD309, LED_1080P, CINEBEAM, NATIVE_4K)},
        "ppd_by_distance": {
            "scanner": {str(z): effective_ppd(HD309, z) for z in distances},
            "4k_refocused": {str(z): effective_ppd(CINEBEAM, z) for z in distances},
            "4k_fixed_at_3m": {str(z): effective_ppd(CINEBEAM, z, 3.0) for z in distances},
        },
        "focus_free_limit_1.5_to_5m": {"ppd": limit, "aperture_mm": 1e3 * aperture},
        "slow_lens_4k_1.5_to_5m": {
            "ppd": slow, "aperture_mm": 1e3 * slow_aperture, "f_number": 12.4e-3 / slow_aperture,
            "speckle_floor": speckle_floor(slow_lens),
            "thermal_ratio_100mm": lens_hazard(slow_lens, 0.1)["thermal_ratio"]},
        "assumed_f_number_ppd_at_1.5m": {
            f"f/{n}": effective_ppd(replace(CINEBEAM, aperture=12.4e-3 / n), 1.5, 3.0)
            for n in (1.7, 2.0, 2.8, 4.0)},
        "side_tile_3m_wall": dict(zip(("centre_ppd", "worst_edge_ppd"),
                                      side_tile_ppd(CINEBEAM, 3.0, portrait.spacing))),
        "sway": {"smear_mrad": 1e3 * smear, "smear_pixels": smear / CINEBEAM.pixel,
                 "effective_ppd": effective_ppd(CINEBEAM, smear=smear),
                 "steadiness_for_half_pixel_deg_s": math.degrees(0.5 * CINEBEAM.pixel * 60)},
        "squeezed_scanner": {"nominal_ppd": squeezed.nominal_ppd, "effective_ppd_3m": effective_ppd(squeezed),
                             "class2_lumens": scanned_class2_lumens(squeezed),
                             "unsqueezed_class2_lumens": scanned_class2_lumens(HD309)},
        "whole_sphere_megapixels_at_60ppd": sphere_megapixels(),
        "engines_for_whole_sphere": sphere_megapixels() / Tiling(CINEBEAM, 1).effective_megapixels(),
        "lens_hazard": {str(r): lens_hazard(CINEBEAM, r) for r in (0.1, 0.2, 0.5, 1.0, 2.0, 3.0)},
        "seams": seam_errors(CINEBEAM, pupil_gap=stack_crown(portrait)["pupil_gap_mm"] / 1e3),
        "crown": {
            "stack_portrait": stack_crown(portrait),
            "stack_landscape": stack_crown(landscape),
            "shared_mirror_scanners": shared_mirror_crown(HD309),
            "shared_mirror_4k": shared_mirror_crown(CINEBEAM),
            "fold_mirror_4k": fold_mirror(CINEBEAM),
            "stock_mirror_blur_px": mirror_blur(CINEBEAM),
        },
        "gen2_staff": gen2_staff(),
    }
