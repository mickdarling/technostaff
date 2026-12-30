"""Does a turning plate with sensors round it fit the Gen 1 crown? Block shapes in the real 3D model.

Space claims, not drawings: a 36 mm square plate at 45 degrees on a thin ring bearing, tried
at eight azimuths, and four sensors standing round it at the shared distance. Positions are
in millimetres from the scanner, as in ``eyetap``. See docs/MULTISENSOR_TURRET.md.
"""

from __future__ import annotations

import math
from functools import lru_cache

from sim.staff import Staff, aim
from sim.turret import swept

from . import assembly as asm
from . import checks
from .eyetap import BOARD, LENS_FRONT, MM, PLATE_T, PUPIL, D, _lean
from .eyetap import REPLACED as FILTER
from .kernel import Solid, box, prism

REPLACED = (*FILTER, "filter_eye")  # this sensor sits in the filter holder, whose place the ring bearing takes

SPACE = {k: MM * v for k, v in swept().items()}
HALF_PLATE = 0.5 * SPACE["slope"] + 1.0  # half the side of a square plate, 1 mm to spare
SLIDE = math.sqrt(0.5) * (SPACE["high"] + SPACE["low"] - 2.0 * D)  # its middle, up the slope from the axis
BEARING = (30.0, 37.0, 4.0)  # bore, outside, width: size 6706, round the filter
BEARING_Z = 11.5
FRONT = -PUPIL[0] - LENS_FRONT  # lens front to the axis
AZIMUTHS = tuple(45.0 * k for k in range(8))
PLACES = {"infrared": 0.0, "colour": 90.0, "power": 180.0, "thermal": 270.0}  # plate azimuth that serves each
DEEP = {"full camera": 25.0, "flat module": 9.0, "photodiode": 6.0}  # mm from its front to its back
WIDE = {"full camera": BOARD, "flat module": 13.0, "photodiode": 8.0}


def _round(solid: Solid, degrees: float) -> Solid:
    c, s = math.cos(math.radians(degrees)), math.sin(math.radians(degrees))
    return solid.transform(((c, -s, 0.0, 0.0), (s, c, 0.0, 0.0), (0.0, 0.0, 1.0, 0.0)))


@lru_cache(maxsize=None)
def plate(azimuth: float) -> Solid:
    """The plate, long enough up its slope for the camera's whole view at every azimuth."""
    h = HALF_PLATE
    return _round(_lean(box((SLIDE - h, -h, -PLATE_T), (SLIDE + h, h, 0.0)), 45.0, (0.0, 0.0, D)), azimuth)


@lru_cache(maxsize=None)
def bearing() -> Solid:
    def disc(across: float, z0: float, z1: float) -> Solid:
        turn = [math.tau * k / 48 for k in range(48)]
        return prism([(0.5 * across * math.cos(t), 0.5 * across * math.sin(t)) for t in turn], z0, z1)

    bore, outside, wide = BEARING
    return disc(outside, BEARING_Z, BEARING_Z + wide) - disc(bore, BEARING_Z - 1.0, BEARING_Z + wide + 1.0)


@lru_cache(maxsize=None)
def sensor(azimuth: float, kind: str) -> Solid:
    """A sensor whose front stands where the plate looks when it faces ``azimuth``."""
    z, half = PUPIL[2], 0.5 * WIDE[kind]
    if kind == "full camera":  # lens barrel, then the board
        body = box((-FRONT - 18.0, -7.0, z - 7.0), (-FRONT, 7.0, z + 7.0)) | box(
            (-FRONT - DEEP[kind], -half, z - half), (-FRONT - 18.0, half, z + half))
    else:
        body = box((-FRONT - DEEP[kind], -half, z - half), (-FRONT, half, z + half))
    return _round(body, azimuth)


def raised(solid: Solid) -> Solid:
    """From the scanner's frame to the staff's."""
    z = asm.dims()["tilt_z"] - asm.dims()["pivot_drop"]
    return solid.transform(((1.0, 0.0, 0.0, 0.0), (0.0, 1.0, 0.0, 0.0), (0.0, 0.0, 1.0, z)))


def neighbours() -> tuple[str, ...]:
    return tuple(n for n in asm.TILT + asm.PAN if n not in REPLACED)


TILTS = (-55.0, -30.0, 0.0, 30.0, 55.0)


def _worst(job: tuple) -> tuple:
    """(what, item, mm3): the largest overlap of one block with one part of the head."""
    what, at, item = job
    block = raised(bearing() if what == "bearing" else plate(at) if what == "plate" else sensor(at, what))
    return what, at, item, max(asm.overlap(block, asm.place(item, el))
                               for el in (TILTS if item in asm.TILT else (None,)))


def jobs() -> list[tuple]:
    parts = [("plate", a) for a in AZIMUTHS] + [("bearing", 0.0)]
    parts += [(kind, a) for kind in DEEP for a in PLACES.values()]
    return [(what, at, item) for what, at in parts for item in neighbours()]


def touching(pool, least: float = 0.5) -> dict[str, list[str]]:
    """Which old parts each new block runs into."""
    out: dict[str, list[str]] = {}
    for what, at, item, volume in pool.map(_worst, jobs(), chunksize=4):
        out.setdefault(f"{what} {at:.0f}", [])
        if volume > least:
            out[f"{what} {at:.0f}"].append(item)
    return out


def among_themselves() -> list[tuple[str, str, float]]:
    """The turning plate against the bearing and full cameras at all four places."""
    still = {"bearing": bearing()} | {f"camera {a:.0f}": sensor(a, "full camera") for a in PLACES.values()}
    return [(f"plate {a:.0f}", name, asm.overlap(plate(a), solid))
            for a in AZIMUTHS for name, solid in still.items()]


def clipped(azimuth: float, el: float, grid: tuple[int, int] = (13, 9)) -> float:
    """Share of the picture that meets the plate again on its way from the mirror to the window."""
    staff = Staff()
    optics = staff.at(aim(0.0, math.radians(el)))
    w, h = staff.proj.width, staff.proj.height
    faces = [("plate", f.verts[0], f.verts[i], f.verts[i + 1])
             for f in raised(plate(azimuth)).facets for i in range(1, len(f.verts) - 1)]
    count = lost = 0
    for i in range(grid[0]):
        for j in range(grid[1]):
            got = optics.trace(i * w / (grid[0] - 1), j * h / (grid[1] - 1))
            if got is not None:
                count += 1
                q, out = tuple(MM * x for x in got[0]), got[1]
                lost += any(checks._hit(t, q, out, checks.REACH) for t in faces)
    return lost / count


def free_tilts(azimuth: float, tilts=tuple(range(-55, 56, 5))) -> list[int]:
    """Beam elevations at which the plate clears the mirror and its carrier."""
    block = raised(plate(azimuth))
    return [el for el in tilts if all(asm.overlap(block, asm.place(i, float(el))) < 0.5 for i in asm.TILT)]
