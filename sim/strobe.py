"""Can a pulsed laser flash rescue the spinning mirror? Issue #5, and section 4.6 of docs/MULTISENSOR_TURRET.md.

The turret study used a lamp and found 490 times too little light for a flash that freezes a spinning view. A
laser array (VCSEL) is much stronger for its size. This module asks four things of it:

1. light     how many modules give the eye camera today's light in a flash short enough
2. safety    how far the flash is below the Class 1 limit at 850 nm, and what happens if its driver sticks on
3. looks     how often each scheme sees an eye, which no lamp can change
4. use       what the same modules do for a mirror that stands still

The module is a real part, ams OSRAM EGA2000-850-N, from its data sheet DS000698 v3-00.
"""

from __future__ import annotations

import math

from .eyesafety import PUPIL, ael_thermal, alpha_max
from .eyetap import LAMP, STROBE
from .turret import DRIVE, EYE_PIXEL, LAMP_DUTY, drift, flash_snr, longest_flash, smear

# --- the part -------------------------------------------------------------------------------------
MODULE_W = 0.5 * (3.62 + 4.82)  # W at 5 A, the middle of its limits, for 100 us at 2 % duty
MODULE_DUTY = 0.02  # the share of time at which that power is stated
MODULE_FIELD = (math.radians(58.0), math.radians(41.0))  # full angles at half strength
MODULE_FACE = 2.1e-3  # m, side of the square that glows, scaled from the drawing of the package
MODULE_USD = 6.0  # one shop's price for one, 2026-12-30
IN_FIELD = 0.80  # assumed: share of its light inside those angles
DELIVERED = 0.81  # assumed: what the steering mirror and the window let out
LOOKS = 120.0  # eye pictures a second that the mask needs
WALK = 1.4  # m/s

# --- the Class 1 limit at 850 nm ------------------------------------------------------------------
C4 = 10 ** (0.002 * (850.0 - 700.0))  # the eye is less sensitive than to visible light
CLOSEST = 0.100  # m, the standard's nearest measuring distance


def pyramid(a: float, b: float) -> float:
    """Solid angle of a rectangular beam with full angles ``a`` and ``b``."""
    return 4.0 * math.asin(math.sin(0.5 * a) * math.sin(0.5 * b))


def intensity(modules: float = 1.0) -> float:
    """W/sr that leaves the window while ``modules`` of them are lit."""
    return modules * MODULE_W * IN_FIELD * DELIVERED / pyramid(*MODULE_FIELD)


def modules_for(seconds: float, share: float = 1.0) -> float:
    """How many modules give ``share`` of the light of today's 2 ms flash in ``seconds``."""
    return share * LAMP * STROBE / (intensity() * seconds)


def class1_share(strength: float, seconds: float, rate: float, face: float = MODULE_FACE, modules: int = 1) -> dict:
    """Light through a 7 mm pupil at 100 mm against the Class 1 limits, for one flash and for the average.

    ``strength`` W/sr is what all modules give together. The eye images them side by side, so for the short
    limits only what lies within 5 mrad of one of them counts. For the average, all light is counted as if it
    came from a single face, which overstates it.
    """
    solid = 0.25 * math.pi * (PUPIL / CLOSEST) ** 2
    alpha = 1e3 * face / CLOSEST
    top = alpha_max(seconds)
    seen = 1.0 if alpha <= top else (0.25 * math.pi * top**2) / alpha**2
    # Repeated pulses: the smallest factor the standard has for either length of pulse.
    repeated = 0.4 if seconds <= 5e-6 else 1.0 if alpha <= 5.0 else 0.2
    one = strength / modules * solid * seconds * seen
    limit = ael_thermal(seconds) * C4 * min(max(alpha, 1.5), top) / 1.5 * repeated
    hold = 10.0 * 10 ** ((min(max(alpha, 1.5), 100.0) - 1.5) / 98.5)
    average = strength * solid * seconds * rate
    steady = 7e-4 * C4 * min(max(alpha, 1.5), 100.0) / 1.5 * hold**-0.25
    return {"flash": one / limit, "average": average / steady, "pupil_uj": 1e6 * strength * solid * seconds}


def stuck_on(strength: float, modules: int, face: float = MODULE_FACE) -> float:
    """Seconds until one flash that never ends passes the Class 1 limit."""
    low, high = 1e-6, 10.0
    for _ in range(60):
        middle = math.sqrt(low * high)
        solid, alpha = 0.25 * math.pi * (PUPIL / CLOSEST) ** 2, 1e3 * face / CLOSEST
        top = alpha_max(middle)
        seen = 1.0 if alpha <= top else (0.25 * math.pi * top**2) / alpha**2
        over = strength / modules * solid * middle * seen > ael_thermal(middle) * C4 * min(alpha, top) / 1.5
        low, high = (low, middle) if over else (middle, high)
    return low


# --- a spinning 45 degree mirror -------------------------------------------------------------------

def spinning(rpm: float) -> dict[str, float]:
    """The eye station of a spinning mirror, lit once a turn with a flash that smears half a pixel."""
    flash, rate = longest_flash(rpm), rpm / 60.0
    count = modules_for(flash)
    safe = class1_share(intensity(count), flash, rate, modules=max(1, round(count)))
    return {"looks_per_s": rate, "blind_ms": 1e3 / rate, "head_moves_m": drift(1.0 / rate, WALK),
            "flash_us": 1e6 * flash, "modules": count, "peak_w": count * MODULE_W, "usd": count * MODULE_USD,
            "class1_flash": safe["flash"], "class1_average": safe["average"]}


# --- a mirror that stands still ---------------------------------------------------------------------

STILL_MODULES = 2  # one each side of the window, where the two lamps are now


def still_flash() -> float:
    """Seconds a flash may last at 120 a second without passing the duty its power is stated for."""
    return MODULE_DUTY / LOOKS


def pan_limit(seconds: float, keep: float = 0.5) -> float:
    """Fastest turn of the head, rad/s, that smears an eye picture by ``keep`` pixels."""
    return keep * EYE_PIXEL / seconds


def still() -> dict[str, float]:
    flash = still_flash()
    strength = intensity(STILL_MODULES)
    safe = class1_share(strength, flash, LOOKS, modules=STILL_MODULES)
    lamp = min(LAMP_DUTY / LOOKS, STROBE)  # the present lamp's shortest useful trick: 5 A at its allowed duty
    return {"flash_us": 1e6 * flash, "light": strength * flash / (LAMP * STROBE),
            "snr": flash_snr(flash, strength / LAMP)["snr"], "snr_lamp": flash_snr(STROBE)["snr"],
            "pan_deg_s": math.degrees(pan_limit(flash)), "pan_lamp_deg_s": math.degrees(pan_limit(STROBE)),
            "room_light": STROBE / flash, "optical_w": STILL_MODULES * MODULE_W * flash * LOOKS,
            "class1_flash": safe["flash"], "class1_average": safe["average"],
            "stuck_ms": 1e3 * stuck_on(strength, STILL_MODULES),
            "lamp_5a_flash_us": 1e6 * lamp, "lamp_5a_light": DRIVE * lamp / STROBE}


def options() -> dict[str, dict]:
    """The ways side by side. ``places`` is how many differently placed sensors share the viewpoint.

    A disc with two coatings, turning once a frame, shows the eye camera its own coating every second look.
    """
    s = still()
    lamp = flash_snr(STROBE)["snr"]
    out = {
        "Mirror stands still, today's lamp": {"looks": LOOKS, "flash_us": 1e6 * STROBE, "smear": 0.0, "snr": lamp,
                                              "modules": 0, "places": 1},
        "Mirror stands still, laser flash": {"looks": LOOKS, "flash_us": s["flash_us"], "smear": 0.0, "snr": s["snr"],
                                             "modules": STILL_MODULES, "places": 1},
        "Disc turning in its own plane": {"looks": 0.5 * LOOKS, "flash_us": 1e6 * STROBE,
                                          "smear": 0.0, "snr": lamp, "modules": 0, "places": 1},
    }
    for rpm in (300, 600, 7200):
        got = spinning(rpm)
        out[f"45° mirror spinning at {rpm:,} rpm, laser flash"] = {
            "looks": got["looks_per_s"], "flash_us": got["flash_us"], "smear": smear(rpm, longest_flash(rpm)),
            "snr": lamp, "modules": math.ceil(got["modules"]), "places": 4}
    return out


def report() -> dict:
    return {"module": {"watts": MODULE_W, "w_per_sr": intensity(), "field_sr": pyramid(*MODULE_FIELD),
                       "usd": MODULE_USD},
            "needed_mj_per_sr": 1e3 * LAMP * STROBE,
            "spinning": {f"{rpm}": spinning(rpm) for rpm in (300, 600, 1800, 3600, 7200)},
            "colour_smear_300": smear(300, 1 / 60), "still": still(), "options": options()}
