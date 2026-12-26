"""Does an EyeTap diverter fit the Gen 1 crown? Block shapes tried in the real 3D model.

These are space claims for bought parts and a printed holder, not a drawing of one. They
replace the filter holder and move the same filter glass 5 mm lower. The mirror, motors,
projector, side camera, window and shell stay exactly where they are.

Positions are in millimetres from the scanner: x out toward the window, y along the
mirror's tilt axis, z up. See docs/EYETAP_COAXIAL.md section 7.
"""

from __future__ import annotations

import math
from functools import lru_cache

from sim.eyetap import GEN1, STOCK_PLATE, Plate, camera_place
from sim.staff import Staff, aim
from sim.vec import dot, sub, unit

from . import assembly as asm
from . import checks
from .kernel import Solid, box

MM = 1000.0
D = MM * GEN1.plate
PUPIL = tuple(MM * v for v in camera_place(Plate(GEN1.plate)))
PLATE_T = 1.1
ACROSS, ALONG = (MM * v for v in STOCK_PLATE)
PLATE_Y = (-12.6, -12.6 + ALONG)  # shifted away from the side camera
RAIL = 2.0  # printed edge that holds the plate
LENS_FRONT = 3.5  # entrance pupil behind the front of an M12 lens, typical
BOARD = 25.0
TRAP = ((9.8, 31.8), (28.8, 12.8))  # black glass, top and bottom edge in x, z
TRAP_T = 1.0
TRAP_Y = 19.5
POCKET_FLOOR = -16.0
REPLACED = ("filter_holder", "filter_glass")


def _lean(solid: Solid, degrees: float, at: tuple[float, float, float]) -> Solid:
    """Turn about the y axis (positive lifts the +x side), then move to ``at``."""
    c, s = math.cos(math.radians(degrees)), math.sin(math.radians(degrees))
    return solid.transform(((c, 0.0, -s, at[0]), (0.0, 1.0, 0.0, at[1]), (s, 0.0, c, at[2])))


@lru_cache(maxsize=None)
def blocks() -> dict[str, Solid]:
    """Every new block, in the scanner's frame."""
    px, _, pz = PUPIL
    front = px + LENS_FRONT
    half = 0.5 * ACROSS
    rail_lo, rail_hi = (-half - 1.0, -PLATE_T - 1.5), (half - 1.0, 1.0)
    (x0, z0), (x1, z1) = TRAP
    fall = math.hypot(x1 - x0, z1 - z0)
    return {
        "plate": _lean(box((-half, PLATE_Y[0], -PLATE_T), (half, PLATE_Y[1], 0.0)), 45.0, (0.0, 0.0, D)),
        "rail_near": _lean(box((rail_lo[0], PLATE_Y[0] - RAIL, rail_lo[1]), (rail_hi[0], PLATE_Y[0], rail_hi[1])),
                           45.0, (0.0, 0.0, D)),
        "rail_far": _lean(box((rail_lo[0], PLATE_Y[1], rail_lo[1]), (rail_hi[0], PLATE_Y[1] + RAIL, rail_hi[1])),
                          45.0, (0.0, 0.0, D)),
        "filter": _lean(box((-12.5, 0.9 - 12.5, -1.5), (12.5, 0.9 + 12.5, 1.5)), 5.0, (0.0, 0.0, 13.0)),
        "lens": box((front - 18.0, -7.0, pz - 7.0), (front, 7.0, pz + 7.0)),
        "camera_board": box((front - 25.0, -0.5 * BOARD, pz - 0.5 * BOARD),
                            (front - 18.0, 0.5 * BOARD, pz + 0.5 * BOARD)),
        "lamp": box((-7.0, 16.0, 26.0), (0.0, 21.0, 30.0)),
        "trap_glass": _lean(box((0.0, -TRAP_Y, 0.0), (fall, TRAP_Y, TRAP_T)), -45.0, (x0, 0.0, z0)),
        "trap_front": box((x1, -TRAP_Y, POCKET_FLOOR), (x1 + 1.2, TRAP_Y, z1)),
        "trap_floor": box((9.6, -TRAP_Y, POCKET_FLOOR), (x1, TRAP_Y, POCKET_FLOOR + 1.5)),
    }


@lru_cache(maxsize=None)
def placed(name: str) -> Solid:
    """A block where it sits in the staff."""
    z = asm.dims()["tilt_z"] - asm.dims()["pivot_drop"]
    return blocks()[name].transform(((1.0, 0.0, 0.0, 0.0), (0.0, 1.0, 0.0, 0.0), (0.0, 0.0, 1.0, z)))


def neighbours() -> tuple[str, ...]:
    return tuple(n for n in asm.TILT + asm.PAN + ("bearing_cap", "pan_housing") if n not in REPLACED)


def jobs(tilts=(-55.0, -30.0, 0.0, 30.0, 55.0)) -> list[tuple]:
    return [(b, item, el) for b in blocks() for item in neighbours()
            for el in (tilts if item in asm.TILT else (None,))]


def clash(job) -> tuple:
    block, item, el = job
    return (*job, asm.overlap(placed(block), asm.place(item, el)))


# --- light -----------------------------------------------------------------------------

SOLID_TO_LIGHT = ("rail_near", "rail_far", "lens", "camera_board", "lamp", "trap_glass", "trap_front",
                  "trap_floor")


@lru_cache(maxsize=None)
def _triangles(names: tuple[str, ...]):
    return [(n, f.verts[0], f.verts[i], f.verts[i + 1])
            for n in names for f in placed(n).facets for i in range(1, len(f.verts) - 1)]


def _hits(legs, el: float, skip: tuple[str, ...] = ()) -> list[str | None]:
    """First thing in the way of each leg, among the old parts and the new blocks."""
    old = checks._first_hits(legs, tuple(n for n in checks.HEAD if n not in REPLACED + skip), el)
    new = _triangles(SOLID_TO_LIGHT)
    return [was or next((t[0] for t in new if checks._hit(t, o, d, r)), None)
            for was, (o, d, r) in zip(old, legs)]


def beam(el: float, grid: tuple[int, int] = (13, 9), spread: float = 0.75) -> dict:
    """Share of the picture that still leaves the head. The same test as ``checks.beam``."""
    staff = Staff()
    optics = staff.at(aim(0.0, math.radians(el)))
    w, h = staff.proj.width, staff.proj.height
    start = tuple(MM * x for x in optics.origin)
    legs, lost = [], {}
    count = grid[0] * grid[1]
    for i in range(grid[0]):
        for j in range(grid[1]):
            got = optics.trace(i * w / (grid[0] - 1), j * h / (grid[1] - 1))
            if got is None:
                lost["mirror size"] = lost.get("mirror size", 0) + 1
                continue
            q, out = tuple(MM * x for x in got[0]), got[1]
            for dy in (-spread, spread):
                s, t = (start[0], start[1] + dy, start[2]), (q[0], q[1] + dy, q[2])
                way = sub(t, s)
                legs.append((s, unit(way), math.hypot(*way) - 0.6))
                legs.append((tuple(t[k] + 0.3 * out[k] for k in range(3)), out, checks.REACH))
    hits = _hits(legs, el)
    clean = 0
    for k in range(0, len(hits), 4):
        cause = next((c for c in hits[k:k + 4] if c), None)
        if cause:
            lost[cause] = lost.get(cause, 0) + 1
        else:
            clean += 1
    return {"el": el, "clean": clean / count, "blocked": {k: v / count for k, v in sorted(lost.items())}}


def side_camera(el: float, distance: float = 2.5, grid: tuple[int, int] = (13, 9)) -> float:
    """Share of the picture today's side camera still sees past the diverter."""
    staff = Staff()
    optics = staff.at(aim(0.0, math.radians(el)))
    lens = (0.0, -asm.dims()["beam_cam_offset"], MM * optics.origin[2])
    n, m = optics.normal, tuple(MM * x for x in optics.mirror_point)
    behind = tuple(lens[i] - 2.0 * dot(n, sub(lens, m)) * n[i] for i in range(3))
    w, h = staff.proj.width, staff.proj.height
    legs = []
    for i in range(grid[0]):
        for j in range(grid[1]):
            o, ray = optics.virtual_ray(i * w / (grid[0] - 1), j * h / (grid[1] - 1))
            way = unit(sub(tuple(MM * (o[k] + distance * ray[k]) for k in range(3)), behind))
            t = dot(sub(m, behind), n) / dot(way, n)
            q = tuple(behind[k] + t * way[k] for k in range(3))
            if optics.on_mirror(tuple(x / MM for x in q)):
                back = sub(lens, q)
                legs.append((tuple(q[k] + 0.3 * way[k] for k in range(3)), way, checks.REACH))
                legs.append((q, unit(back), math.hypot(*back) - 6.0))
    hits = _hits(legs, el, ("beam_camera",))
    return sum(hits[k] is None and hits[k + 1] is None for k in range(0, len(hits), 2)) / (grid[0] * grid[1])


def rejected_light(steps: int = 9) -> dict[str, float]:
    """Follow the light the plate throws forward. All of it must meet the black glass."""
    plate, staff = Plate(GEN1.plate), Staff()
    a, b = math.tan(0.5 * staff.proj.fov_v), math.tan(0.5 * staff.proj.fov_h)
    source = tuple(MM * v for v in plate.reflect((0.0, 0.0, 0.0)))
    (x0, z0), (x1, z1) = TRAP
    caught = total = 0
    lowest = widest = 0.0
    for i in range(steps):
        for j in range(steps):
            sx, sy = a * (2 * i / (steps - 1) - 1), b * (2 * j / (steps - 1) - 1)
            d = (1.0, sy, sx)  # the picture's slopes after the 45-degree fold
            # Meet the glass: x + z = x0 + z0.
            t = (x0 + z0 - source[0] - source[2]) / (d[0] + d[2])
            x, y = source[0] + t * d[0], source[1] + t * d[1]
            total += 1
            caught += x0 <= x <= x1 and abs(y) <= TRAP_Y
            lowest, widest = max(lowest, x), max(widest, abs(y))
    return {"caught": caught / total, "farthest_x": lowest, "widest_y": widest}


def report(pool) -> dict:
    angles = (-42, -38, -34, -30, 0, 30, 38)
    seen = list(pool.map(beam, map(float, angles)))
    side = list(pool.map(side_camera, map(float, angles)))
    return {"picture_out": {str(a): s["clean"] for a, s in zip(angles, seen)},
            "side_camera": {str(a): s for a, s in zip(angles, side)},
            "rejected_light": rejected_light()}
