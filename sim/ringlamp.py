"""The four infrared lamps in the camera ring against the limits for the eye. Issue #32.

Nobody blinks at light they cannot see, so the sum is done for the worst case: the driver stuck fully on, the brightest
lamps the maker sells under that number, and an eye that keeps looking straight into one of them.

Limits: ICNIRP 2013, incoherent visible and infrared light, which IEC 62471 follows. Not measured on hardware.
"""

from __future__ import annotations

import math

AMPS = 0.1 / 0.33  # the AL8860 holds 0.1 V across its 0.33 ohm resistor
BRIGHTEST = 0.90 * 1.11  # W/sr at 1 A: top of the data sheet's range (SFH 4715AS A01), and its measuring tolerance
PER_AMP = 1.15  # assumed: a lamp gives this much more light for each amp at 0.3 A than at 1 A
HALF_ANGLE = math.radians(40.0)
CHIP = 1.5e-3  # m: the 1 mm chip as its lens shows it, by estimate; a larger one would be safer
LAMPS = 4
MOST = 0.60  # share of the time the ring's program will light them, RING_LAMP_MOST

LONG = 100.0  # W/m2, for the front of the eye, for any time over 1000 s
RETINA_WEIGHT = 10 ** ((700.0 - 850.0) / 500.0)
NEAREST = 0.100  # m, the usual nearest distance at which an eye can look at something


def strength() -> float:
    """W/sr straight ahead of one lamp."""
    return BRIGHTEST * AMPS * PER_AMP


def irradiance(distance: float, ring: float) -> float:
    """W/m2 on an eye ``distance`` in front of a ring of radius ``ring`` metres, where it is highest."""
    power = math.log(0.5) / math.log(math.cos(HALF_ANGLE))
    worst = 0.0
    for step in range(46):  # degrees round from one lamp, to half way to the next
        eye = ((ring + distance) * math.cos(math.radians(step)), (ring + distance) * math.sin(math.radians(step)))
        total = 0.0
        for k in range(LAMPS):
            a = 2.0 * math.pi * k / LAMPS
            dx, dy = eye[0] - ring * math.cos(a), eye[1] - ring * math.sin(a)
            r = math.hypot(dx, dy)
            ahead = (dx * math.cos(a) + dy * math.sin(a)) / r
            total += strength() * max(0.0, ahead) ** power / r**2
        worst = max(worst, total)
    return worst


def allowed_s(w_m2: float) -> float:
    """How long the front of the eye may receive this much."""
    return math.inf if w_m2 <= LONG else (18000.0 / w_m2) ** (4.0 / 3.0)


def retina_share(distance: float = NEAREST) -> float:
    """Radiance against the limit for a source too dim to make anyone look away, for any length of time."""
    angle = max(0.011, CHIP / distance)
    return RETINA_WEIGHT * strength() / CHIP**2 / (6000.0 / angle)


def table(ring: float) -> list[dict[str, float]]:
    out = []
    for distance in (0.02, 0.05, NEAREST, 0.20, 0.60):
        stuck = irradiance(distance, ring)
        out.append({"m": distance, "stuck_w_m2": stuck, "stuck_share": stuck / LONG, "normal_w_m2": MOST * stuck,
                    "allowed_s": allowed_s(stuck)})
    return out
