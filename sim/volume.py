"""The volume in a stick: the off-centre window locked to a viewer's eyes, or to a film camera's lens.

Virtual production stages draw the part of the wall the camera sees at full detail and from
the camera's place, and the rest coarsely, as light for the set. This is the same idea with one
staff and an ordinary wall. Numbers for sections 1, 8 and 9 of docs/HOLODECK_PARALLAX.md:

1. frustums  how much of the picture is inside the view that matters, and what that saves
2. camera    footprint, margin for the delay, sharpness
3. exposure  how bright the wall is for a film camera, and what stray light does to it
4. shutter   which exposures catch whole frames of each projector
5. moire     the projector's pixel grid against the camera's
6. shadow    where the actor's shadow falls, as the camera sees it

``python3 -m sim volume --tables`` draws the figures and prints the tables.
"""

from __future__ import annotations

import math
from collections.abc import Sequence
from dataclasses import dataclass

from .holodeck import CINEBEAM, HD309, LENS_SIGMA, Engine, _disc, _sinc, effective_ppd, lux
from .parallax import (
    BOARDS,
    BYTES,
    EYE_HEIGHT,
    FRONT,
    MARGIN,
    PIPELINES,
    RASTERS,
    SCENE,
    USABLE,
    Tile,
    delay,
    gen1_tile,
    gen2_tiles,
    slide_gain,
)
from .split_room import CORE, FADE
from .turret import GAP
from .vec import Vec, angle_between, cross, dot, norm, sub, unit

PAINT = 0.80  # share of light that a matt white wall sends back
OUTER = 0.25  # detail of the background along each side, as a share of the inner picture's
AIM = FRONT.point(0.5 * FRONT.width, 1.25)
STAFF = (1.9, 0.9, 1.65)


# --- 1. frustums ----------------------------------------------------------------------------------

@dataclass(frozen=True)
class Gaze:
    """Mode 1: a person. The part that matters is a cone round the way they look."""

    eye: Vec = (0.0, 0.0, EYE_HEIGHT)
    target: Vec = AIM
    half: float = CORE + FADE

    def inside(self, x: Vec) -> bool:
        return angle_between(sub(self.target, self.eye), sub(x, self.eye)) <= self.half


@dataclass(frozen=True)
class Camera:
    """Mode 2: a film camera. The part that matters is exactly what its lens takes in, plus a margin."""

    eye: Vec = (0.0, 0.0, 1.5)
    target: Vec = FRONT.point(0.5 * FRONT.width, 1.4)
    focal: float = 35e-3
    sensor: tuple[float, float] = (24.9e-3, 14.0e-3)  # Super 35, 16:9
    pixels: int = 3840
    stop: float = 2.8
    margin: float = 0.0  # rad, drawn past each edge of the frame

    @property
    def field(self) -> tuple[float, float]:
        return tuple(2.0 * math.atan(0.5 * s / self.focal) for s in self.sensor)

    @property
    def axes(self) -> tuple[Vec, Vec, Vec]:
        f = unit(sub(self.target, self.eye))
        r = unit(cross(f, (0.0, 0.0, 1.0)))
        return r, cross(r, f), f

    def inside(self, x: Vec) -> bool:
        r, u, f = self.axes
        d = sub(x, self.eye)
        z = dot(d, f)
        if z <= 0:
            return False
        wide, tall = self.field
        return (abs(math.atan2(dot(d, r), z)) <= 0.5 * wide + self.margin
                and abs(math.atan2(dot(d, u), z)) <= 0.5 * tall + self.margin)

    def picture(self, distance: float) -> tuple[float, float]:
        """Metres of a square-on wall in the frame."""
        return tuple(distance * s / self.focal for s in self.sensor)

    @property
    def ppd(self) -> float:
        return self.pixels / math.degrees(self.field[0])


def inner_share(tiles: Sequence[Tile], view, grid: int = 60) -> dict[str, float]:
    """Of the projectors' pixels: the share on the wall, and the share inside the view."""
    on = inner = count = 0
    for t in tiles:
        for i in range(grid):
            for j in range(grid):
                count += 1
                x = FRONT.meet(t.origin, t.ray((i + 0.5) * t.width / grid, (j + 0.5) * t.height / grid))
                if x is None:
                    continue
                u, v = FRONT.coordinates(x)
                if 0.0 <= u <= FRONT.width and 0.0 <= v <= FRONT.height:
                    on += 1
                    inner += view.inside(x)
    return {"on_wall": on / count, "inner": inner / count, "outer": (on - inner) / count}


def work(share: dict[str, float], raster: str, outer: float = OUTER) -> dict[str, float]:
    """Drawing the scene at full detail inside and at ``outer`` detail outside, against full detail everywhere."""
    rate = RASTERS[raster][1]
    pixels = share["inner"] + share["outer"] * outer**2
    drawn = MARGIN * rate * pixels
    return {"of_full": pixels / share["on_wall"], "gflops": 1e-9 * drawn * SCENE,
            "gb_per_s": 1e-9 * (drawn * BYTES["draw the scene"]
                                + rate * (BYTES["warp"] + BYTES["send to the projector"])),
            "times_richer": share["on_wall"] / pixels}


def seen_ppd(e: Engine, thrown: float, viewed: float) -> float:
    """Pixels per degree for someone ``viewed`` metres from a wall that the projector is ``thrown`` metres from."""
    return effective_ppd(e, thrown) * viewed / thrown


LED_PITCH, LED_NITS, LED_FACE = 2.84e-3, 1500.0, 0.05  # m and cd/m2, a stage panel; reflectance assumed


def led_ppd(viewed: float, pitch: float = LED_PITCH) -> float:
    return math.radians(1.0) * viewed / pitch


# --- 2. camera ------------------------------------------------------------------------------------

STAGE_FRAMES = 8.0  # of 24 a second: what one large stage reported from camera move to wall


def margins(pan: float = math.radians(20.0), dolly: float = 0.5, distance: float = 3.0,
            depth: float = 3.0) -> dict:
    """What a delay costs when the camera pans and tracks: picture to draw past the frame, and slide on it."""
    delays = {name: delay(name) for name in PIPELINES} | {"A large LED stage, 8 film frames": STAGE_FRAMES / 24.0}
    return {name: {"ms": 1e3 * t, "margin_deg": math.degrees(pan * t),
                   "slide_mm": 1e3 * dolly * t * slide_gain(distance, depth)} for name, t in delays.items()}


# --- 3. exposure ----------------------------------------------------------------------------------

METER = 12.5  # reflected-light meter constant
WHITE_OVER_GREY = 5.0  # a 90 % white against the 18 % grey the meter sets


def nits(e: Engine, distance: float = 3.0) -> float:
    """Luminance of full white on the wall."""
    return lux(e, distance) * PAINT / math.pi


def iso(luminance: float, stop: float = 2.8, shutter: float = 1 / 48) -> float:
    """Sensitivity that puts that white where a white shirt belongs."""
    return WHITE_OVER_GREY * METER * stop**2 / (shutter * luminance)


def contrast(e: Engine, stray: float, distance: float = 3.0) -> float:
    """White over black on the wall with ``stray`` lux of the set's own light falling on it."""
    white = lux(e, distance)
    return (white + stray) / (white / e.contrast + stray)


def led_contrast(stray: float) -> float:
    glow = stray * LED_FACE / math.pi
    return (LED_NITS + glow) / (LED_NITS / 5000.0 + glow)


def sees(distance: float, width: float = 4.5, height: float = 2.5) -> float:
    """Light on an upright surface facing the middle of a wall, in lux for each cd/m2 of the wall's average."""
    x, y = 0.5 * width / distance, 0.5 * height / distance

    def corner(a: float, b: float) -> float:  # from the axis to one quarter of the wall
        return (a / math.sqrt(1 + a * a) * math.atan(b / math.sqrt(1 + a * a))
                + b / math.sqrt(1 + b * b) * math.atan(a / math.sqrt(1 + b * b))) / 2.0
    return 4.0 * corner(x, y)


def set_light(luminance: float, distance: float = 1.5, average: float = 0.3) -> dict[str, float]:
    """The wall as a lamp for the actor, against what the actor needs to look right beside it."""
    gives = luminance * average * sees(distance)
    needs = math.pi * luminance / 0.9  # makes a white shirt as bright as the wall's white
    return {"gives_lux": gives, "needs_lux": needs, "stops_short": math.log2(needs / gives)}


# --- 4. shutter -----------------------------------------------------------------------------------

DLP_CYCLES, DLP_SHARE = 4, 1 / 3  # colour cycles in each 60 Hz frame, and each colour's share of one; assumed


def flashes(exposure: float, period: float) -> dict[str, float]:
    """A laser scanner lights each spot once a frame. How unevenly an unsynchronised exposure counts them."""
    n = exposure / period
    low, high = math.floor(n + 1e-9), math.ceil(n - 1e-9)
    return {"fewest": low, "most": high, "ripple": (high - low) / n}


def ripple(exposure: float, cycle: float, share: float = DLP_SHARE) -> float:
    """The same for a colour that is lit for ``share`` of each cycle: largest less smallest, over the mean.

    This is the depth of the bands with a rolling shutter, and of the flicker and tint with a global one.
    """
    n = exposure / cycle
    rest = n - math.floor(n + 1e-9)
    rest = 0.0 if rest < 1e-9 else rest
    return (min(rest, share) - max(0.0, rest - (1.0 - share))) / (n * share)


@dataclass(frozen=True)
class Shutter:
    fps: float
    exposure: float

    @property
    def degrees(self) -> float:
        return 360.0 * self.fps * self.exposure


SHUTTERS = {
    "24 fps, 1/48 s (180°)": Shutter(24.0, 1 / 48), "24 fps, 1/60 s (144°)": Shutter(24.0, 1 / 60),
    "24 fps, 1/50 s (173°)": Shutter(24.0, 1 / 50), "30 fps, 1/60 s (180°)": Shutter(30.0, 1 / 60),
    "60 fps, 1/60 s (360°)": Shutter(60.0, 1 / 60), "24 fps, 1/96 s (90°)": Shutter(24.0, 1 / 96),
}


def shutters() -> dict:
    out = {}
    for name, s in SHUTTERS.items():
        out[name] = {
            "gen1": flashes(s.exposure, 1 / 60)["ripple"],
            "gen2_60": ripple(s.exposure, 1 / (60 * DLP_CYCLES)),
            "gen2_240": ripple(s.exposure, 1 / 240),
            "frames_60": s.exposure * 60.0, "frames_240": s.exposure * 240.0,
        }
    return out


def drift(clock_ppm: float = 50.0, exposure: float = 1 / 60) -> dict[str, float]:
    """Two free-running clocks. The mismatch line crosses the picture this often, and is this wide."""
    slip = clock_ppm * 1e-6
    return {"minutes_between_lines": 1.0 / (60.0 * slip) / 60.0, "line_share": slip,
            "genlock_window_ms": 1e3 * GAP}


# --- 5. moire -------------------------------------------------------------------------------------

def _first_harmonic(fill: float) -> float:
    """Swing of a row of bright bars about its mean, at the grid's own pitch."""
    return 2.0 * abs(_sinc(math.pi * fill))


def grid_seen(pitch: float, fill: float, lens_blur: float, camera: Camera, wall: float, focus: float) -> dict:
    """The wall's pixel grid as the sensor records it, as a share of the picture's brightness.

    ``lens_blur`` is the projector's own, in pixels (one sigma); an LED panel has none.
    """
    grain = wall * camera.sensor[0] / camera.focal / camera.pixels  # m of wall for each camera pixel
    cycles = grain / pitch  # grid cycles for each camera pixel; above a half it shows as moire
    blur = camera.focal / camera.stop * abs(wall - focus) / focus  # m on the wall
    swing = (_first_harmonic(fill) * math.exp(-2.0 * (math.pi * lens_blur) ** 2)
             * abs(_disc(math.pi * blur / pitch)) * abs(_sinc(math.pi * cycles)))
    beat = abs(cycles - round(cycles))
    return {"share": swing, "cycles": cycles, "beat_px": 1.0 / beat if beat > 1e-6 else math.inf,
            "blur_mm": 1e3 * blur}


FILL = {"dlp": 0.96, "led": 0.35}  # lit share of each pixel's width, assumed


def moire(camera: Camera = Camera(), wall: float = 3.0, thrown: float = 3.0) -> dict:
    """Focus on the wall, which is the hard case, and on an actor half way to it.

    A pixel-shifting chip moves its grid by half a pixel within the frame, which hides the first harmonic.
    It is left out here, so the projector looks worse than it should.
    """
    pitch = CINEBEAM.pixel * CINEBEAM.shift * thrown
    return {name: {"projector": grid_seen(pitch, FILL["dlp"], LENS_SIGMA, camera, wall, focus),
                   "led": grid_seen(LED_PITCH, FILL["led"], 0.0, camera, wall, focus)}
            for name, focus in (("on the wall", wall), ("on the actor", 0.5 * wall))}


# --- 6. shadow ------------------------------------------------------------------------------------

def shadow_shows(camera: Vec, lamp: Vec, actor: Vec, half: float = 0.25) -> float:
    """Metres of the actor's shadow on ``FRONT`` that the camera can see beside the actor."""
    def cast(o: Vec, side: float) -> float:
        way = sub(actor, o)
        across = unit((-way[1], way[0], 0.0))
        spot = FRONT.meet(o, sub((actor[0] + side * across[0], actor[1] + side * across[1], o[2]), o))
        return FRONT.coordinates(spot)[0] if spot else math.nan
    if lamp[1] >= actor[1]:  # the lamp stands nearer the wall than the actor
        return 0.0
    hidden, dark = (sorted(cast(o, s) for s in (-half, half)) for o in (camera, lamp))
    dark = [min(max(v, 0.0), FRONT.width) for v in dark]
    both = max(0.0, min(hidden[1], dark[1]) - max(hidden[0], dark[0]))
    return max(0.0, dark[1] - dark[0] - both)


LENS = (0.0, -0.6, 1.5)
ACTOR = (0.0, 1.2, 1.5)
LAMPS = {"Beside the camera, 0.6 m to the right": (0.6, -0.6, 1.65),
         "Off to one side, level with the actor": (1.9, 1.1, 1.65),
         "Off to one side, ahead of the actor": (1.9, 1.4, 1.65),
         "On the lens axis, through a half mirror": (0.0, -0.6, 1.5)}


def lamps() -> dict:
    out = {}
    for name, at in LAMPS.items():
        aim = sub(FRONT.point(0.5 * FRONT.width, 1.25), at)
        off = angle_between((aim[0], aim[1], 0.0), sub((ACTOR[0], ACTOR[1], 0.0), (at[0], at[1], 0.0)))
        slant = angle_between(aim, (0.0, 1.0, 0.0))
        out[name] = {"shadow_m": shadow_shows(LENS, at, ACTOR), "throw_m": norm(aim),
                     "slant_deg": math.degrees(slant),
                     "actor_off_beam_deg": math.degrees(off), "actor_lit": off < 0.5 * math.radians(69.0)}
    return out


# --- report ---------------------------------------------------------------------------------------

MODES = {"A person, whole view": Gaze(), "A person, only where the eyes point": Gaze(half=math.radians(25.0)),
         "A camera, 35 mm lens": Camera(margin=math.radians(2.0)),
         "A camera, 85 mm lens": Camera(focal=85e-3, margin=math.radians(2.0))}


def report() -> dict:
    """Everything the page quotes."""
    rigs = {"Gen 1, 720p at 60 Hz": [gen1_tile(STAFF, AIM)], "Gen 2, three 4K at 60 Hz": gen2_tiles(STAFF, AIM)}
    throw = norm(sub(AIM, STAFF))
    cam = Camera()
    modes = {}
    for mode, view in MODES.items():
        modes[mode] = {}
        for rig, tiles in rigs.items():
            share = inner_share(tiles, view)
            modes[mode][rig] = share | {"work": work(share, rig)}
    cm5 = BOARDS[0]
    shares = modes["A person, only where the eyes point"]["Gen 1, 720p at 60 Hz"]
    return {
        "modes": modes, "throw_m": throw,
        "head_turn_margin_deg": math.degrees(math.radians(200.0) * delay("Gen 2, 4K at 60 Hz, late warp")),
        "fade_deg": math.degrees(FADE),
        "cm5_ops": {"flat": 1e9 * USABLE * cm5.gflops / (MARGIN * RASTERS["Gen 1, 720p at 60 Hz"][1]),
                    "split": 1e9 * USABLE * cm5.gflops / (MARGIN * RASTERS["Gen 1, 720p at 60 Hz"][1])
                    * shares["work"]["times_richer"]},
        "ppd": {"gen1": seen_ppd(HD309, 3.0, 3.0), "gen2": seen_ppd(CINEBEAM, 3.0, 3.0), "led": led_ppd(3.0),
                "camera": cam.ppd, "gen2_zoomed": seen_ppd(CINEBEAM.zoomed(2.0), 3.0, 3.0)},
        "frame_m": list(cam.picture(3.0)), "field_deg": [math.degrees(a) for a in cam.field],
        "margins": margins(),
        "exposure": {name: {"nits": n, "iso": iso(n), "iso_60": iso(n, shutter=1 / 60), "set": set_light(n)}
                     for name, n in (("Gen 1", nits(HD309)), ("Gen 2, one projector", nits(CINEBEAM)),
                                     ("Gen 2, three on one patch", 3 * nits(CINEBEAM)), ("LED stage", LED_NITS))},
        "contrast": {f"{e:g}": {"gen1": contrast(HD309, e) if e else math.inf, "gen2": contrast(CINEBEAM, e),
                                "led": led_contrast(e)} for e in (0.0, 1.0, 5.0, 20.0, 100.0)},
        "shutters": shutters(), "drift": drift(),
        "moire": moire(), "lamps": lamps(),
        "brighter_led_stops": math.log2(LED_NITS / nits(CINEBEAM)),
    }
