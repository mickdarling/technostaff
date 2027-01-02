"""Trade-study calculators. Every derived number in docs/ARCHITECTURE.md is here.

Run ``python3 -m sim trades`` to print them. Each function is a few lines of
physics with its assumptions as arguments, so a changed part is a changed call.
"""

from __future__ import annotations

import math
from dataclasses import replace

from .eyesafety import RasterBeam, slew_concentration
from .staff import Projector, Staff, StaffParams, aim
from .structured_light import pattern_count, scan_poses, scan_seconds
from .vec import along, dot, sub

G = 9.81
SIGMA_SB = 5.67e-8


# --- optics ---------------------------------------------------------------------

def mirror_footprint(el: float, distance: float, co_rotating: bool = True,
                     pan: float = 0.0, proj: Projector = Projector()) -> tuple[float, float, float]:
    """Mirror needed to catch the whole raster at elevation ``el``.

    Returns ``(low, high, half_width)`` in metres: extents along the tilt plane
    either side of the tilt axis, and half width along it. Infinite if a raster
    edge runs parallel to the mirror.
    """
    params = StaffParams(proj_distance=distance, co_rotating=co_rotating, mirror_half_len=1e6,
                         mirror_half_wid=1e6, mirror_shift=0.0)
    optics = Staff(params, proj).at(aim(pan, el))
    low, high, wide = 0.0, 0.0, 0.0
    w, h = proj.width, proj.height
    edge = [(x * w / 8, y) for x in range(9) for y in (0, h)]
    edge += [(x, y * h / 8) for x in (0, w) for y in range(9)]
    for u, v in edge:
        cx, cy = (u - 0.5 * w) / proj.fx, (v - 0.5 * h) / proj.fy
        r, d, f = optics.axes
        ray = tuple(cx * r[i] + cy * d[i] + f[i] for i in range(3))
        closing = dot(ray, optics.normal)
        if closing >= -1e-9:
            return -math.inf, math.inf, math.inf
        t = dot(sub(optics.mirror_point, optics.origin), optics.normal) / closing
        rel = sub(along(optics.origin, ray, t), optics.mirror_point)
        along_tilt = dot(rel, optics.mirror_long)
        low, high = min(low, along_tilt), max(high, along_tilt)
        wide = max(wide, abs(dot(rel, optics.mirror_wide)))
    return low, high, wide


def raster_throughput(staff: Staff, el: float, pan: float = 0.0, grid: int = 24) -> float:
    """Fraction of the raster that leaves the crown at elevation ``el``."""
    optics = staff.at(aim(pan, el))
    w, h = staff.proj.width, staff.proj.height
    ok = sum(
        optics.trace((i + 0.5) * w / grid, (j + 0.5) * h / grid) is not None
        for i in range(grid) for j in range(grid)
    )
    return ok / (grid * grid)


def elevation_limits(staff: Staff, keep: float = 0.9) -> tuple[float, float]:
    """Steepest down and up aim (degrees) that keep ``keep`` of the raster."""
    good = [e for e in range(-85, 86) if raster_throughput(staff, math.radians(e), grid=12) >= keep]
    return (min(good), max(good)) if good else (0.0, 0.0)


def upright_window(proj: Projector, roll: float, aspect: float = 16 / 9) -> float:
    """Width in degrees of the largest upright ``aspect`` picture in a rolled raster."""
    c, s = abs(math.cos(roll)), abs(math.sin(roll))
    h, v = math.degrees(proj.fov_h), math.degrees(proj.fov_v)
    return min(h / (c + s / aspect), v / (s + c / aspect))


def spot_diameter(z: float, waist: float = 0.8e-3, wavelength: float = 520e-9) -> float:
    """1/e^2 diameter of a diffraction-limited beam ``z`` metres from its waist."""
    return waist * math.sqrt(1.0 + (4.0 * wavelength * z / (math.pi * waist**2)) ** 2)


def wall_lux(z: float, proj: Projector = Projector()) -> float:
    """Full-white illuminance at normal incidence ``z`` metres away, filter fitted."""
    return proj.output_lumens / (proj.solid_angle * z * z)


def window_deviation(offset: float, inner: float, outer: float, index: float = 1.49) -> float:
    """Angle a cylindrical window bends a ray passing ``offset`` from its axis.

    Along a ray through concentric shells n r sin(angle) is constant, so the four
    refraction angles follow directly. A flat window does not bend rays at all.
    """
    into, inside = math.asin(offset / inner), math.asin(offset / (index * inner))
    onto, out = math.asin(offset / (index * outer)), math.asin(offset / outer)
    return (into - inside) - (out - onto)


def depth_sigma(z: float, baseline: float = 0.23, angle: float = 0.45e-3) -> float:
    """Triangulation depth noise: one-sigma metres for ``angle`` radians of noise."""
    return z * z * angle / baseline


# --- mechanics --------------------------------------------------------------------

def tip_over(masses: dict[str, tuple[float, float]], foot_radius: float,
             feet: int = 5, push_height: float = 1.5) -> dict[str, float]:
    """Static stability of a free-standing staff.

    ``masses`` maps part -> (kg, height). The weak axis of an n-foot base is the
    inscribed radius, not the foot radius.
    """
    total = sum(m for m, _ in masses.values())
    cg = sum(m * h for m, h in masses.values()) / total
    inner = foot_radius * math.cos(math.pi / feet)
    return {
        "mass_kg": total,
        "cg_m": cg,
        "tip_angle_deg": math.degrees(math.atan2(inner, cg)),
        "push_to_tip_N": total * G * inner / push_height,
    }


def bending_mode_hz(od: float, wall: float, length: float, tip_mass: float,
                    modulus: float = 69e9, density: float = 2700.0) -> float:
    """First cantilever mode of a tube with a tip mass (rigid base)."""
    bore = od - 2.0 * wall
    inertia = math.pi / 64.0 * (od**4 - bore**4)
    tube = density * math.pi / 4.0 * (od**2 - bore**2) * length
    return math.sqrt(3.0 * modulus * inertia / length**3 / (tip_mass + 0.24 * tube)) / (2 * math.pi)


def shaft_mode_hz() -> float:
    """First mode of the drawn shaft with its own head and camera collar on top."""
    (head, z_head), (ring, z_ring) = MASSES["head and pan stage"], MASSES["camera collar"]
    tip = head + ring
    return bending_mode_hz(0.0508, 1.651e-3, (head * z_head + ring * z_ring) / tip, tip)


# --- heat ---------------------------------------------------------------------------

def shaft_rise(watts: float, od: float = 0.0508, wall: float = 1.65e-3,
               conductivity: float = 167.0, spreader: float = 0.15, ambient: float = 298.0) -> float:
    """Shaft surface rise (K) at a heat source clamped to the inside of the tube.

    The tube is an infinite fin each side of a ``spreader`` metres long. Natural
    convection (Churchill-Chu, horizontal conduction neglected) plus radiation at
    emissivity 0.9 (painted or anodised), iterated to a fixed point.
    """
    rise = 10.0
    for _ in range(60):
        h_conv = 1.42 * (rise / 0.5) ** 0.25  # vertical plate, 0.5 m scale
        h_conv = max(h_conv, 1.32 * (rise / od) ** 0.25 * 0.6)
        hot = ambient + rise
        h_rad = 0.9 * SIGMA_SB * (hot**2 + ambient**2) * (hot + ambient)
        h = h_conv + h_rad
        fin = math.sqrt(conductivity * wall / h)
        area = math.pi * od * (spreader + 2.0 * fin)
        rise = 0.5 * rise + 0.5 * watts / (h * area)
    return rise


def chimney_watts(rise: float, height: float = 1.0, gap: float = 6e-3,
                  perimeter: float = 0.10, ambient: float = 298.0) -> float:
    """Heat carried up a slot of width ``gap`` by buoyancy alone (laminar)."""
    rho, mu, cp = 1.18, 1.85e-5, 1006.0
    speed = rho * G * rise / ambient * gap**2 / (12.0 * mu)  # pressure drop = buoyancy
    return rho * cp * speed * gap * perimeter * rise


# --- power --------------------------------------------------------------------------

LOADS_W = {  # typical, playing content
    "projector (HD309 + HDMI board)": 5.5,
    "compute module (CM5)": 7.0,
    "neural accelerator (Hailo-8)": 3.0,
    "camera ring (4x OV9281 + hub)": 1.6,
    "beam-side camera (USB)": 0.5,
    "850 nm flood ring (pulsed)": 2.0,
    "pan + tilt gimbal drives": 2.0,
    "time-of-flight ring (8, continuous)": 2.5,  # at 3.3 V. Their boards' regulators are linear: from 5 V it is 4 W
    "supply of the distance sensors": 0.3,  # what making that 3.3 V loses, on the ring board (#106)
    "safety MCU, relay coil, fan": 1.1,
}


def runtime_hours(cells: int = 8, wh_per_cell: float = 18.0, usable: float = 0.85,
                  conversion: float = 0.90, load: float | None = None) -> float:
    load = sum(LOADS_W.values()) if load is None else load
    return cells * wh_per_cell * usable * conversion / load


# The Balanced staff in docs/bom.csv: section -> (kg, height of its centre).
# `python3 -m cad.weights` prints these lines; a test compares them.
MASSES = {
    "head and pan stage": (1.287, 1.573),
    "camera collar": (0.271, 1.383),
    "compute bay": (0.206, 1.045),
    "shaft tube": (0.904, 0.676),
    "grip, switches, wiring": (0.441, 0.972),
    "battery and safety bay": (0.841, 0.223),
    "foot and ballast": (2.984, 0.024),
}


# --- latency -------------------------------------------------------------------------

VISION_LATENCY_MS = {  # worst-case chain from photon on sensor to photon on wall
    "exposure (global shutter)": 4.0,
    "wait for next camera frame (60 Hz)": 16.7,
    "readout over MIPI": 8.0,
    "detector inference": 12.0,
    "tracking and mask raster": 3.0,
    "wait for next video frame": 16.7,
    "module frame buffer (one frame, unverified)": 16.7,
}


def report() -> dict:
    """All headline trade numbers as one JSON-friendly dict."""
    params = StaffParams()
    staff = Staff(params)
    folded = params.proj_distance
    beams = {d: RasterBeam(beam_diameter=d * 1e-3) for d in (0.6, 0.8, 1.0)}
    nominal = beams[0.8]
    low, high, wide = mirror_footprint(0.0, folded)
    sizing = []
    for deg in range(-40, 41, 10):
        a = mirror_footprint(math.radians(deg), folded, True)
        b = [mirror_footprint(math.radians(deg), folded, False, math.radians(p)) for p in (0, 45, 90)]
        length_fixed = max(x[1] for x in b) - min(x[0] for x in b)
        sizing.append({
            "elevation_deg": deg,
            "co_rotating_length_mm": 1e3 * (a[1] - a[0]),
            "co_rotating_width_mm": 2e3 * a[2],
            "fixed_length_mm": 1e3 * length_fixed,
            "fixed_width_mm": 2e3 * max(x[2] for x in b),
        })
    return {
        "eye_safety": {
            "module_lumens": nominal.lumens,
            "module_power_mW": 1e3 * nominal.power,
            "worst_class2_ratio_by_beam_mm": {
                str(d): dict(zip(("ratio", "distance_m", "criterion"), b.worst_ratio()))
                for d, b in beams.items()
            },
            "class2_lumens_by_beam_mm": {str(d): b.max_lumens("2") for d, b in beams.items()},
            "class3r_lumens_by_beam_mm": {str(d): b.max_lumens("3R") for d, b in beams.items()},
            "class2_lumens_by_standoff_mm": {  # closest reachable point, folded path
                str(mm): {str(d): b.max_lumens("2", mm / 1e3) for d, b in beams.items()}
                for mm in (100, 125, 150, 175, 200, 250)
            },
            "class1_blue_ratio_at_100mm": nominal.blue_ratio(0.1),
            "class1_blue_limited_lumens": nominal.lumens / max(
                nominal.blue_ratio(0.1 * 1.02**i) for i in range(200)),
            "filtered_worst_ratio_by_beam_mm": {
                f"OD{od}": {str(d): replace(b, lumens=b.lumens * 10**-od).worst_ratio()[0]
                            for d, b in beams.items()} for od in (0.3, 0.4, 0.5, 0.6)
            },
            "stalled_beam_time_to_class2_limit_us": 1e6 * nominal.stalled_time_to_limit(),
            "slew_120deg_s_multiplier": slew_concentration(math.radians(120)),
        },
        "mirror": {
            "level_footprint_mm": {"low": 1e3 * low, "high": 1e3 * high, "half_width": 1e3 * wide},
            "by_elevation": sizing,
            "aim_limits_deg_90pct": elevation_limits(staff),
            "aim_limits_deg_50pct": elevation_limits(staff, 0.5),
            "upright_window_deg_by_roll": {
                str(r): upright_window(staff.proj, math.radians(r)) for r in (0, 30, 60, 90)},
        },
        "cylindrical_window_bend_mrad": 1e3 * window_deviation(0.020, 0.062, 0.065),
        "scan": {
            "poses": len(scan_poses()),
            "patterns_per_pose": pattern_count(),
            "seconds": scan_seconds(len(scan_poses())),
        },
        "image": {
            "footprint_share_of_sphere": staff.proj.solid_angle / (4 * math.pi),
            "pixel_pitch_mrad": 1e3 * staff.proj.fov_h / staff.proj.width,
            "spot_mm": {str(z): 1e3 * spot_diameter(z) for z in (0.5, 1, 2, 3, 5)},
            "pixel_mm": {str(z): 1e3 * z * staff.proj.fov_h / staff.proj.width
                         for z in (0.5, 1, 2, 3, 5)},
            "wall_lux_unfiltered": {str(z): wall_lux(z, Projector(filter_od=0.0)) for z in (1, 2, 3, 4)},
            "wall_lux_filtered": {str(z): wall_lux(z) for z in (1, 2, 3, 4)},
            "depth_sigma_mm": {str(z): 1e3 * depth_sigma(z) for z in (1, 2, 3, 4)},
        },
        "mechanics": {
            "stability_3_feet_0.20m": tip_over(MASSES, 0.20, feet=3),
            "stability_5_feet_0.28m": tip_over(MASSES, 0.28, feet=5),
            "bending_mode_hz": shaft_mode_hz(),
        },
        "heat": {
            "shaft_rise_K_by_watts": {str(w): shaft_rise(w) for w in (8, 11, 15, 25)},
            "chimney_W_at_15K": chimney_watts(15.0),
            "chimney_W_at_25K": chimney_watts(25.0),
        },
        "power": {
            "loads_W": LOADS_W,
            "total_W": sum(LOADS_W.values()),
            "runtime_h_8_cells": runtime_hours(8),
            "runtime_h_12_cells": runtime_hours(12),
        },
        "latency_ms": {**VISION_LATENCY_MS, "total": sum(VISION_LATENCY_MS.values())},
    }
