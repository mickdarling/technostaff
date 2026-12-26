"""Laser eye-safety arithmetic for a raster-scanned beam (IEC 60825-1:2014).

An engineering estimate for design decisions, NOT a classification. The rules
are the visible-band, retinal-thermal and photochemical limits of Edition 3 as
applied to scanned emission in K. Schulmeister, "Extended Source AEL Analysis of
Scanned Laser Emission", Seibersdorf Labor, 2026, whose worked example is used
to validate this module (tests/test_eyesafety.py).

Modelled: the eye accommodated to the MEMS pivot, which is the restrictive case
for a raster because the retinal image then stands still while energy piles up.
Three emission durations are checked at every distance: one line crossing the
pupil, one frame's burst of lines, and the full 0.25 s.
"""

from __future__ import annotations

import math
from dataclasses import dataclass

PUPIL = 7e-3  # m, measurement aperture
T_BLINK = 0.25  # s, Class 2 / 3R time base
T_MICRO = 5e-6  # s, below this the limit is a constant energy
ALPHA_MIN = 1.5  # mrad
AEL_PHOTOCHEMICAL = 3.9e-5  # W, C3 = 1, Class 1, 100 s time base, blue
CLASS_FACTOR = {"2": 1.0, "3R": 5.0}


# --- colour: how many watts make a white lumen --------------------------------

def _lobe(x: float, mu: float, s1: float, s2: float) -> float:
    return math.exp(-0.5 * ((x - mu) / (s1 if x < mu else s2)) ** 2)


def cie_xyz(nm: float) -> tuple[float, float, float]:
    """CIE 1931 colour-matching functions (Wyman, Sloan & Shirley 2013 fit)."""
    x = (1.056 * _lobe(nm, 599.8, 37.9, 31.0) + 0.362 * _lobe(nm, 442.0, 16.0, 26.7)
         - 0.065 * _lobe(nm, 501.1, 20.4, 26.2))
    y = 0.821 * _lobe(nm, 568.8, 46.9, 40.5) + 0.286 * _lobe(nm, 530.9, 16.3, 31.1)
    z = 1.217 * _lobe(nm, 437.0, 11.8, 36.0) + 0.681 * _lobe(nm, 459.0, 26.0, 13.8)
    return x, y, z


def white_power(lumens: float, wavelengths=(640.0, 520.0, 450.0)) -> tuple[float, float, float]:
    """Optical watts per primary for ``lumens`` of D65 white."""
    from .solve import solve_linear

    target = (0.95047, 1.0, 1.08883)
    cmf = [cie_xyz(w) for w in wavelengths]
    p = solve_linear([[c[i] for c in cmf] for i in range(3)], target)
    k = lumens / (683.0 * sum(pi * c[1] for pi, c in zip(p, cmf)))
    return tuple(k * pi for pi in p)  # type: ignore[return-value]


# --- the limits ---------------------------------------------------------------

def alpha_max(t: float) -> float:
    """Largest angular subtense that earns extended-source credit, mrad."""
    if t < 625e-6:
        return 5.0
    return 200.0 * math.sqrt(t) if t < 0.25 else 100.0


def ael_thermal(t: float) -> float:
    """Point-source retinal thermal AEL in joules (Class 1 and 2, t <= 10 s)."""
    return 7.7e-8 if t <= T_MICRO else 7e-4 * t**0.75


def c5(t: float, pulses: float, alpha_long: float) -> float:
    """Multiple-pulse factor for a 0.25 s time base (Class 2 and visible 3R)."""
    if t >= T_BLINK or t <= T_MICRO:  # one exposure; or micro-cavitation regime
        return 1.0
    n = max(1.0, pulses)
    if alpha_long <= 5.0 or alpha_long >= 100.0:
        return 1.0
    floor = 0.4 if alpha_long <= alpha_max(t) else 0.2
    return max(floor, n**-0.25)


def exposure_ratio(energy: float, t: float, pulses: float, alpha: float) -> float:
    """AE / AEL(Class 2) for ``energy`` joules through the pupil in time ``t``.

    ``alpha`` is the unclipped subtense of a stationary retinal image, mrad.
    Light outside ``alpha_max`` is not counted, per the acceptance-angle rule.
    """
    a_max = alpha_max(t)
    seen = 1.0 if alpha <= a_max else (a_max / alpha) ** 2
    c6 = min(max(alpha, ALPHA_MIN), a_max) / ALPHA_MIN
    return energy * seen / (ael_thermal(t) * c6 * c5(t, pulses, alpha))


@dataclass(frozen=True)
class RasterBeam:
    """Full-white raster. Energy is uniform in angle, as LBS drivers arrange it."""

    lumens: float = 34.0
    fov_h: float = math.radians(39.0)
    fov_v: float = math.radians(23.0)
    frame_rate: float = 60.0
    lines: int = 720
    fast_axis_hz: float = 26500.0
    beam_diameter: float = 0.8e-3  # at the MEMS mirror (1.2 x 1.0 mm)
    wavelengths: tuple = (640.0, 520.0, 450.0)

    @property
    def power(self) -> float:
        """Frame-averaged optical power, W."""
        return sum(white_power(self.lumens, self.wavelengths))

    @property
    def active_frame(self) -> float:
        """Seconds per frame spent writing lines (bidirectional fast axis)."""
        return self.lines / (2.0 * self.fast_axis_hz)

    def pupil_fraction(self, r: float) -> float:
        """Share of the output entering a 7 mm pupil ``r`` metres from the pivot."""
        gamma = PUPIL / r
        return min(1.0, 0.25 * math.pi * gamma * gamma / (self.fov_h * self.fov_v))

    def pupil_power(self, r: float) -> float:
        return self.power * self.pupil_fraction(r)

    def ratios(self, r: float) -> dict[str, float]:
        """AE / AEL(Class 2) at distance ``r`` for each emission duration."""
        gamma = PUPIL / r
        alpha = 1e3 * self.beam_diameter / r
        frame_energy = self.power / self.frame_rate
        across_h, across_v = min(1.0, gamma / self.fov_h), min(1.0, gamma / self.fov_v)
        # Fast axis is sinusoidal; its centre speed is pi * f * full angle.
        t_line = min(gamma / (math.pi * self.fast_axis_hz * self.fov_h), 0.5 / self.fast_axis_hz)
        e_line = frame_energy / self.lines * across_h
        t_burst = across_v * self.active_frame
        e_burst = frame_energy * self.pupil_fraction(r)
        lines_seen = across_v * self.lines
        frames = self.frame_rate * T_BLINK
        return {
            "line": exposure_ratio(e_line, t_line, lines_seen * frames, alpha),
            "frame": exposure_ratio(e_burst, t_burst, frames, alpha),
            "blink": exposure_ratio(e_burst * frames, T_BLINK, 1, alpha),
        }

    def worst_ratio(self, r_access: float = 0.1, r_far: float = 5.0) -> tuple[float, float, str]:
        """Worst AE/AEL(Class 2) over all accessible distances: (ratio, r, criterion).

        ``r_access`` is the closest point a person can reach, measured along the
        folded path from the MEMS pivot. The standard never goes below 100 mm.
        """
        r = max(0.1, r_access)
        knee = self.beam_diameter / 5e-3  # C5 switches off where alpha = 5 mrad
        samples = [r * (r_far / r) ** (i / 240) for i in range(241)]
        samples += [x for x in (knee * 0.9999, knee, self.beam_diameter / 1.5e-3) if x >= r]
        return max((q, s, k) for s in samples for k, q in self.ratios(s).items())

    def max_lumens(self, cls: str = "2", r_access: float = 0.1) -> float:
        """Brightest white that stays inside ``cls`` at every accessible distance."""
        return self.lumens * CLASS_FACTOR[cls] / self.worst_ratio(r_access)[0]

    def blue_ratio(self, r: float) -> float:
        """Blue power through the pupil over the Class 1 photochemical limit."""
        blue = white_power(self.lumens, self.wavelengths)[2] * self.pupil_fraction(r)
        c3 = max(1.0, 10 ** (0.02 * (self.wavelengths[2] - 450.0)))
        seen = min(1.0, (11.0 / (1e3 * self.beam_diameter / r)) ** 2)
        return blue * seen / (AEL_PHOTOCHEMICAL * c3)

    def stalled_time_to_limit(self) -> float:
        """Seconds for a *stationary* full-power beam to exceed the Class 2 limit."""
        peak = self.power / (self.frame_rate * self.active_frame)
        t = (7e-4 / peak) ** 4
        return t if t > T_MICRO else 7.7e-8 / peak


def slew_concentration(output_rate: float, beam: RasterBeam = RasterBeam()) -> float:
    """Exposure multiplier when mirror slew chases the raster's slow axis.

    ``output_rate`` is the beam's angular rate in rad/s (twice the tilt rate).
    """
    raster_rate = beam.fov_v / beam.active_frame
    if output_rate >= raster_rate:
        return math.inf
    return 1.0 / (1.0 - output_rate / raster_rate)
