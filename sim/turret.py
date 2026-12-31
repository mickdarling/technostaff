"""Several sensors round one diverter, all looking out through the projector's own pupil.

Mick's idea: turn the 45-degree plate about the beam and it hands the same view to
sensors standing round it, each at the same optical distance. Every derived number in
docs/MULTISENSOR_TURRET.md is here:

1. geometry   why every station shares the viewpoint, and what a wrong angle does
2. spinning   how far the view sweeps during an exposure, and how much light is left
3. indexing   how long a quarter turn takes, and what is blind meanwhile
4. stations   infrared eyes, colour, beam power, thermal, range: does each one work?
5. size       how much crown the ring needs, Gen 1 and Gen 2

``python3 -m sim turret`` prints the numbers and draws the figure.
"""

from __future__ import annotations

import math
from dataclasses import dataclass, replace

from .antimap import EyeCamera
from .eyesafety import RasterBeam, white_power
from .eyetap import (
    CAMERA_FIELD,
    CLEAN,
    DIVERTERS,
    FRAME,
    GEN1,
    GEN2,
    HD309_ACTIVE,
    HD309_LINE_HZ,
    PIXEL,
    PRIMARIES,
    READ_NOISE,
    STROBE,
    SUBTRACT,
    Diverter,
    Plate,
    camera_place,
    edge_at,
    field_slopes,
    footprint,
    glass_shift,
    picture_electrons,
    pupil_signal,
    side_camera_stray,
    snr,
    stray,
)
from .holodeck import CINEBEAM, HD309
from .vec import Vec, cross, dist, dot, matvec, norm, rot_z, scale, sub, unit

TURN = 2.0 * math.pi
GAP = FRAME - HD309_ACTIVE  # s, laser dark between two frames
EYE_PIXEL = EyeCamera().pixel  # rad
STATIONS = ("infrared eye camera", "colour camera", "photodiode", "thermal or range sensor")


# --- 1. geometry ----------------------------------------------------------------------------------

def station(plate: Plate, azimuth: float) -> Vec:
    """Where a camera's entrance pupil goes when the plate faces ``azimuth``."""
    return matvec(rot_z(azimuth), camera_place(plate))


def through_plate(plate: Plate, azimuth: float, x: float, y: float) -> tuple[Vec, Vec]:
    """A projector ray with slopes ``x, y`` after a plate turned to ``azimuth``."""
    back, turn = rot_z(-azimuth), rot_z(azimuth)
    d = matvec(back, (x, y, 1.0))
    o, d = plate.exit_ray(d[0] / d[2], d[1] / d[2])
    return matvec(turn, o), matvec(turn, d)


def mirrored(plate: Plate, azimuth: float, point: Vec) -> Vec:
    """Mirror image of ``point`` in the coated face of a plate turned to ``azimuth``."""
    return matvec(rot_z(azimuth), plate.reflect(matvec(rot_z(-azimuth), point)))


def path_length(plate: Plate, azimuth: float, camera: Vec, depth: float = 2.0,
                slopes: tuple[float, float] = (0.0, 0.0)) -> float:
    """Camera pupil to a lit spot ``depth`` metres away, by way of the plate."""
    o, d = through_plate(plate, azimuth, *slopes)
    spot = tuple(o[i] + d[i] * (depth - o[2]) / d[2] for i in range(3))
    return dist(mirrored(plate, azimuth, camera), spot)


def station_check(plate: Plate = Plate(GEN1.plate), count: int = 4, depth: float = 2.0) -> list[dict[str, float]]:
    """Every station against the projector's own rays: path lengths and the largest miss."""
    out = []
    for k in range(count):
        a = TURN * k / count
        camera = station(plate, a)
        seen_from = mirrored(plate, a, camera)
        miss = 0.0
        for x, y in field_slopes():
            o, d = through_plate(plate, a, x, y)
            for z in (0.5, depth, 5.0):
                spot = tuple(o[i] + d[i] * z / d[2] for i in range(3))
                sight = unit(tuple(o[i] + d[i] * depth / d[2] - seen_from[i] for i in range(3)))
                miss = max(miss, norm(cross(sub(spot, seen_from), sight)))
        out.append({"azimuth_deg": math.degrees(a),
                    "camera_to_plate_mm": 1e3 * dist(camera, (0, 0, plate.distance)),
                    "path_m": path_length(plate, a, camera, depth), "miss_mm": 1e3 * miss,
                    "viewpoint_mm": [1e3 * v for v in seen_from]})
    return out


def misaim(error: float, plate: Plate = Plate(GEN1.plate)) -> dict[str, float]:
    """What the camera at azimuth 0 sees when the plate stops ``error`` radians short or long.

    The view swings by the error itself, not by twice it, because the plate turns about
    the beam. It also rolls by the same angle, and the viewpoint slides round a circle.
    """
    camera = station(plate, 0.0)
    n = matvec(rot_z(error), plate.normal)

    def bounce(d: Vec) -> Vec:
        return sub(d, scale(n, 2.0 * dot(d, n)))

    axis, side = bounce((1.0, 0.0, 0.0)), bounce((0.0, 1.0, 0.0))
    return {
        "swing": math.acos(max(-1.0, min(1.0, axis[2]))),
        "roll": math.atan2(-side[0], side[1]),
        "viewpoint": dist(mirrored(plate, error, camera), mirrored(plate, 0.0, camera)),
    }


def waste_clearance(count: int, lens: float = 7e-3, plate: Plate = Plate(GEN1.plate)) -> float:
    """Radians between the projector's waste light and the nearest lens; negative if it hits one.

    The plate throws the light it rejects straight away from the camera it faces. With an
    even number of stations another sensor is standing exactly there.
    """
    gap = 0.0 if count % 2 == 0 else math.pi / count
    return gap - 0.5 * HD309.fov_h - math.atan2(lens, plate.distance - 3.5e-3)


# --- 2. spinning ----------------------------------------------------------------------------------

SPINS = (15, 60, 300, 1800, 3600, 7200)  # rpm
FLASHES = (1e-6, 10e-6, 100e-6, 500e-6, 2e-3)  # s
SHARP = 0.5  # pixels of smear that still count as sharp
DRIVE = 5.0  # the lamp at its 5 A pulse limit, if light rose in step with current from 1 A; it rises less
LAMP_DUTY = 0.004  # share of the time the data sheet allows 5 A


def sweep(rpm: float, seconds: float) -> float:
    """Radians the view turns while a sensor collects light."""
    return TURN * rpm / 60.0 * seconds


def smear(rpm: float, seconds: float, pixel: float = EYE_PIXEL) -> float:
    return sweep(rpm, seconds) / pixel


def fastest(seconds: float, pixel: float = EYE_PIXEL, keep: float = SHARP) -> float:
    """Highest spin rate, rpm, that smears the picture by no more than ``keep`` pixels."""
    return 60.0 * keep * pixel / (TURN * seconds)


def longest_flash(rpm: float, pixel: float = EYE_PIXEL, keep: float = SHARP) -> float:
    return keep * pixel / (TURN * rpm / 60.0)


def flash_snr(seconds: float, drive: float = 1.0, z: float = 3.0, pupil: float = 4e-3) -> dict[str, float]:
    """The bright pupil of ``eyetap.pupil_signal`` with a shorter, brighter flash."""
    full = pupil_signal(z, pupil)
    share = seconds * drive / STROBE
    fill = min(1.0, full["pixels"])
    return {"light": share, "electrons": share * full["electrons_per_pixel"],
            "snr": snr(fill * share * full["electrons_per_pixel"], share * (full["skin"] + full["stray"]),
                       max(1.0, full["pixels"]))}


@dataclass(frozen=True)
class Sensor:
    """What a sensor needs: how fine it sees, and how long it has to look."""

    name: str
    pixel: float  # rad; for a sensor with no picture, the angle it accepts
    dwell: float  # s of light it collects for one reading
    settle: float  # s to wait first, after the plate has stopped
    why: str


LEPTON_TAU, LEPTON_FRAME = 12e-3, 1 / 8.7
SENSORS = (
    Sensor("Eye camera, 850 nm, today's flash", EYE_PIXEL, STROBE, 0.0, "2 ms flash"),
    Sensor("Eye camera, shortest useful flash", EYE_PIXEL, 10e-6, 0.0, "10 µs flash at the lamp's limit"),
    Sensor("Colour camera", EYE_PIXEL, FRAME, 0.0, "one whole laser frame: each spot is lit once in it"),
    Sensor("Photodiode", math.radians(10.0), 1.0 / HD309_LINE_HZ, 0.0, "one laser line; it forms no picture"),
    Sensor("Thermal camera, uncooled", math.radians(57.0) / 160, LEPTON_TAU, 4.0 * LEPTON_TAU,
           "pixels take 12 ms to warm or cool"),
    Sensor("Range sensor, 8 × 8 zones", math.radians(45.0) / 8, 1 / 15, 0.0, "one 15 Hz reading"),
)

ENCODER = TURN / 2**14  # rad, one step of the 14-bit sensor on the present motors


def frame_lock(rpm: float) -> dict[str, float]:
    """A spindle in step with the laser's 60 frames a second."""
    turns = rpm / 60.0
    return {"looks_per_s": turns, "gap_deg": 360.0 * turns * GAP, "frame_deg": 360.0 * turns * HD309_ACTIVE,
            "quarter_pixel_us": 1e6 * 0.25 * EYE_PIXEL / (TURN * turns),
            "encoder_step_px": ENCODER / EYE_PIXEL,
            "longest_flash_us": 1e6 * longest_flash(rpm)}


def disc_wheel(hub: float, patch: tuple[float, float] = (0.0252, 0.0356), sectors: int = 2) -> dict[str, float]:
    """The other way to spin: a flat tilted disc turning about its *own* face, like a colour wheel.

    The face never tilts, so nothing smears. Only the coating passing the beam changes, and
    every sector sends its light the same way. ``hub`` is the bare radius in the middle.
    """
    across, wide = patch
    outer = math.hypot(hub + across, 0.5 * wide)
    crossing = 2.0 * math.atan(0.5 * wide / hub)  # turn during which a joint lies on the beam
    clean = max(0.0, 1.0 - sectors * crossing / TURN)
    return {"diameter": 2.0 * outer, "clean_share": clean, "wobble_px_per_mrad": 2e-3 / EYE_PIXEL}


# --- 3. indexing ----------------------------------------------------------------------------------

CARRIER_KG, CARRIER_R = 0.045, 0.024  # ring, plate and arms, by estimate, and their radius of gyration
MOTOR, DRAG = 0.050, 0.010  # N m: small gimbal motor; bearing, detent and wire drag
SETTLE = 0.020  # s for the detent to stop ringing, assumed
DETENT = 10e-6  # m, how closely a ball falls back into its notch, assumed, at DETENT_R
DETENT_R = 0.024
INDEX_LOOKS = 1 / 60  # s, one check that the picture is where it should be


def rubber_drag(bore: float, outside: float) -> float:
    """N m: what two rubber seals (2RS) add to a ball bearing's friction, by SKF's sum for its own RS1 seals.

    They rub on a circle a little wider than the bore, in mm; the bore itself is taken, so it is at least this
    much. Metal shields (ZZ) touch nothing and add nothing. https://cdn.skfmediahub.skf.com/api/public/0901d1968065e9e7
    """
    if outside > 62.0:
        raise ValueError("the constants are for bearings up to 62 mm across")
    return 1e-3 * (0.023 * bore**2.25 + 2.0)


def carrier_inertia() -> float:
    return CARRIER_KG * CARRIER_R**2


def index_time(angle: float, inertia: float | None = None, torque: float = MOTOR - DRAG) -> float:
    """Shortest move: full push for half the angle, full brake for the other half."""
    return 2.0 * math.sqrt(angle * (carrier_inertia() if inertia is None else inertia) / torque)


def switch_time(angle: float = TURN / 4) -> float:
    return index_time(angle) + SETTLE + INDEX_LOOKS


def excursion(sensor: Sensor, readings: int = 1, angle: float = TURN / 4) -> float:
    """Seconds without coaxial eye tracking for one trip to another station and back."""
    return 2.0 * switch_time(angle) + sensor.settle + readings * max(sensor.dwell, FRAME)


def drift(seconds: float, speed: float = 1.4) -> float:
    """How far a walking head has gone meanwhile, in metres."""
    return speed * seconds


# --- 4. stations ----------------------------------------------------------------------------------

def _both_faces() -> Diverter:
    """Hot coating on the room side, wire grid on the projector side of one plate.

    Both work at every angle and all the time, so nothing has to turn. The colour camera's
    light crosses the hot coating twice; the picture pays the grid's loss for good.
    """
    hot, grid = DIVERTERS["hot_visible"], DIVERTERS["pbs"]
    return replace(grid, name="Hot mirror in front, polariser behind", out=hot.out * grid.out,
                   dump=1.0 - hot.out * grid.out, back=hot.out**2 * grid.back, glint=hot.out**2 * grid.glint,
                   dust=hot.out**2 * grid.dust, usd=hot.usd + grid.usd, part="two plates bonded")


COLOUR = {
    "hot_visible": ("The hot mirror itself", DIVERTERS["hot_visible"]),
    "npbs_50": ("50/50 facet", DIVERTERS["npbs_50"]),
    "pbs": ("Polariser facet, crossed film", DIVERTERS["pbs"]),
    "both": ("Hot mirror in front, polariser behind", _both_faces()),
}
GOAL = 20.0  # signal to noise for 5 % colour


def frames_to(goal: float, signal: float, veil: float) -> float:
    """Frames to average before the stored-picture error and the noise together allow ``goal``."""
    room = signal**2 - (goal * SUBTRACT * veil) ** 2
    if room <= 0.0:
        return math.inf
    return max(1.0, goal**2 * (signal + veil + READ_NOISE**2) / room)


def colour_station(wall: float = 0.5, z: float = 3.0) -> dict[str, dict[str, float]]:
    """What a colour camera at station 2 makes of a wall of reflectance ``wall``.

    The dark filter stays as it is: it is the safety part, and the plates come and go.
    """
    rows = {}
    for key, (name, d) in COLOUR.items():
        signal = picture_electrons(GEN1, d.out * GEN1.limit * d.back, z, wall)
        total = stray(d, GEN1, CLEAN, True, z, wall)["total"]
        rows[key] = {"name": name, "to_wall": d.out * GEN1.limit, "electrons": signal, "stray": total,
                     "snr": snr(signal, total * signal), "best": 1.0 / (SUBTRACT * total),
                     "frames": frames_to(GOAL, signal, total * signal)}
    veil = side_camera_stray(GEN1, CLEAN, z, wall)
    signal = picture_electrons(GEN1, GEN1.limit, z, wall)
    rows["side"] = {"name": "Today's camera beside the lens", "to_wall": GEN1.limit, "electrons": signal,
                    "stray": veil, "snr": snr(signal, veil * signal), "best": 1.0 / (SUBTRACT * veil),
                    "frames": frames_to(GOAL, signal, veil * signal)}
    return rows


DIODE = 5e-3  # m, side of a square photodiode in the light trap
AMPS_PER_WATT = {640.0: 0.40, 520.0: 0.27, 450.0: 0.18}  # plain silicon, typical


def power_station(layout=GEN1) -> dict[str, float]:
    """A photodiode in the light trap, always on the far side of the plate from the camera.

    The hot mirror throws a tenth of the picture there whether anyone wants it or not.
    """
    watts = [w * layout.limit for w in white_power(layout.lumens, PRIMARIES)]  # after the dark filter
    share = DIVERTERS["hot_visible"].dump
    shadow = footprint(layout.plate, 0.5 * HD309.fov_v, 0.5 * HD309.fov_h)
    arm = layout.trap
    area = 4.0 * arm**2 * math.tan(0.5 * HD309.fov_h) * math.tan(0.5 * HD309.fov_v)
    current = sum(w * share * AMPS_PER_WATT[nm] for w, nm in zip(watts, PRIMARIES)) * DIODE**2 / area
    filtered = RasterBeam(lumens=layout.lumens * layout.limit)
    return {"beam_mw": 1e3 * sum(watts), "trap_mw": 1e3 * share * sum(watts), "raster_mm2": 1e6 * area,
            "diode_share": DIODE**2 / area, "current_ua": 1e6 * current,
            "filter_missing_times": 1.0 / layout.limit, "line_us": 1e6 / HD309_LINE_HZ,
            "two_lines_us": 2e6 / HD309_LINE_HZ, "stalled_limit_us": 1e6 * filtered.stalled_time_to_limit(),
            "plate_width_mm": 1e3 * shadow["width"]}


def slab(index: float) -> float:
    """Share of light through an uncoated window, counting repeated bounces inside it."""
    return 2.0 * index / (index**2 + 1.0)


# material -> (visible, 850 nm, 8 to 14 um) share passed; uncoated crystals from their index
WINDOWS = {
    "Ordinary or anti-reflection glass": (0.985, 0.95, 0.0),
    "Fused silica hot mirror": (0.85, 0.03, 0.0),
    "Germanium, uncoated": (0.0, 0.0, slab(4.0)),
    "Zinc selenide, uncoated": (slab(2.6), slab(2.5), slab(2.4)),
    "Clear zinc sulphide, uncoated": (slab(2.4), slab(2.3), slab(2.2)),
}
MIRRORS = {"Protected gold": (0.60, 0.96, 0.98), "Aluminium": (0.90, 0.85, 0.97)}  # reflected
STEERING = 0.97  # the staff's aluminium steering mirror at 8 to 14 um


def thermal_paths() -> dict[str, float]:
    """Share of body heat that reaches a thermal camera by each route out of the crown."""
    glass, crystal = WINDOWS["Ordinary or anti-reflection glass"][2], WINDOWS["Clear zinc sulphide, uncoated"][2]
    gold = MIRRORS["Protected gold"][2]
    return {
        "through the hot mirror, glass front window": WINDOWS["Fused silica hot mirror"][2] * STEERING * glass,
        "off a gold facet, glass front window": gold * STEERING * glass,
        "off a gold facet, zinc sulphide front window": gold * STEERING * crystal,
        "its own hole in the camera collar": 1.0,
    }


def warmed(seconds: float, tau: float = LEPTON_TAU) -> float:
    """How far a thermal pixel has got toward its new reading."""
    return 1.0 - math.exp(-seconds / tau)


def thermal_view(z: float = 3.0) -> dict[str, float]:
    pixel = math.radians(57.0) / 160
    return {"pixel_mm": 1e3 * z * pixel, "head_px": 0.15 / (z * pixel), "pupil_px": 0.004 / (z * pixel),
            "settled_99_ms": 1e3 * LEPTON_TAU * math.log(100.0), "in_gap": warmed(GAP)}


# --- 5. size --------------------------------------------------------------------------------------

LENS_AHEAD = 3.5e-3  # m, front of the lens ahead of its entrance pupil, as in eyetap
BOARD_BEHIND = 22e-3  # m, pupil to the back of the connector


def swept(distance: float = GEN1.plate, half: float = CAMERA_FIELD[1]) -> dict[str, float]:
    """The space a plate needs if it must work at any azimuth: both half-angles alike."""
    size = footprint(distance, half, half)
    far, near = size["far"], size["near"]
    corner = math.hypot(far - distance, 0.5 * size["width"])
    at_lens = 0.0
    for k in range(101):
        z = near + (far - near) * k / 100
        if abs(z - distance) <= 7e-3:  # the height of a 14 mm lens barrel
            at_lens = max(at_lens, math.hypot(z - distance, z * math.tan(half)))
    return {"slope": size["slope"], "width": size["width"], "low": near, "high": far, "corner_radius": corner,
            "radius_at_lens": at_lens, "lens_front": distance - LENS_AHEAD}


def one_way(distance: float = GEN1.plate) -> dict[str, float]:
    """The plate the picture alone needs when it faces each way: along the short side, then the long."""
    a, b = 0.5 * HD309.fov_v, 0.5 * HD309.fov_h
    return {"short": footprint(distance, a, b), "long": footprint(distance, b, a)}


def ring_diameter(distance: float, behind: float = BOARD_BEHIND, wall: float = 9e-3) -> float:
    """Outside of a housing with full camera boards at opposite stations."""
    return 2.0 * (distance + behind + wall)


def fold_angles() -> dict[str, float]:
    """Angles on the plate at the stations that must fold across the picture's long side."""
    low, high = math.pi / 4 - 0.5 * HD309.fov_h, math.pi / 4 + 0.5 * HD309.fov_h
    return {"low_deg": math.degrees(low), "high_deg": math.degrees(high),
            "edge_at_low_nm": edge_at(low, 800.0), "edge_at_high_nm": edge_at(high, 800.0)}


BOM = (  # (part, dollars, listed or estimate, grams)
    ("Photodiode, amplifier and velvet pocket, on the EyeTap's trap", 15, "estimate", 4),
    ("Thermal camera, Lepton 3.5 class, with its board, in the camera collar", 260, "estimate", 4),
    ("Turning plate carrier, 36 mm square hot mirror", 250, "estimate", 25),
    ("Ring bearing, about 42 mm bore, and three-magnet detent", 45, "estimate", 40),
    ("Flat ring motor, driver and encoder ring", 180, "estimate", 90),
    ("Colour camera with crossed film, bonded polariser", 330, "estimate", 20),
)


def report() -> dict:
    return {
        "stations": station_check(),
        "misaim": {f"{1e3 * e:g}": {k: 1e3 * v for k, v in misaim(e).items()} for e in (0.4e-3, 1e-3, 5e-3)},
        "waste_clearance_deg": {str(n): math.degrees(waste_clearance(n)) for n in (2, 3, 4, 5)},
        "eye_pixel_mrad": 1e3 * EYE_PIXEL,
        "pixel_um": 1e6 * PIXEL,
        "smear_px": {f"{rpm}": {f"{1e6 * t:g}": smear(rpm, t) for t in FLASHES} for rpm in SPINS},
        "sweep_deg": {f"{rpm}": {f"{1e6 * t:g}": math.degrees(sweep(rpm, t)) for t in FLASHES} for rpm in SPINS},
        "lock": {f"{rpm}": frame_lock(rpm) for rpm in SPINS},
        "gap_ms": 1e3 * GAP,
        "flash": {f"{1e6 * t:g}": {f"{d:g}": flash_snr(t, d) for d in (1.0, DRIVE)}
                  for t in (*FLASHES, longest_flash(1800), longest_flash(3600), longest_flash(7200))},
        "sensors": {s.name: {"rpm": fastest(s.dwell, s.pixel), "dwell_ms": 1e3 * s.dwell, "why": s.why,
                             "excursion_ms": 1e3 * excursion(s), "drift_m": drift(excursion(s))} for s in SENSORS},
        "disc_wheel": {f"{1e3 * h:g}": disc_wheel(h) for h in (8e-3, 20e-3, 40e-3)},
        "index": {"inertia_kg_m2": carrier_inertia(), "quarter_ms": 1e3 * index_time(TURN / 4),
                  "half_ms": 1e3 * index_time(TURN / 2), "switch_ms": 1e3 * switch_time(),
                  "detent_mrad": 1e3 * DETENT / DETENT_R, "detent_px": DETENT / DETENT_R / EYE_PIXEL,
                  "detent_mm_at_3m": 3e3 * DETENT / DETENT_R, "encoder_px": ENCODER / EYE_PIXEL},
        "spin_w": {f"{rpm}": DRAG * TURN * rpm / 60.0 for rpm in SPINS},
        "colour": {"pale": colour_station(0.5), "dark": colour_station(0.07)},
        "power": power_station(),
        "windows": {k: list(v) for k, v in WINDOWS.items()}, "mirrors": {k: list(v) for k, v in MIRRORS.items()},
        "thermal_paths": thermal_paths(), "thermal": thermal_view(),
        "swept_mm": {k: 1e3 * v for k, v in swept().items()},
        "picture_plate_mm": {k: {n: 1e3 * v for n, v in p.items()} for k, p in one_way().items()},
        "fixed_plate_mm": {k: 1e3 * v for k, v in footprint(GEN1.plate, *CAMERA_FIELD).items()},
        "fold": fold_angles(),
        "glass_circle_mm": 1e3 * glass_shift(1.1e-3, math.pi / 4),
        "ring_mm": {"gen1": 1e3 * ring_diameter(GEN1.plate), "gen2": 1e3 * ring_diameter(GEN2.plate),
                    "gen2_pitch": 1e3 * (CINEBEAM.box[0] + 0.006)},
        "bom": [list(row) for row in BOM],
    }
