"""The flashlight crown as real parts: does it fit, does the light get out both ways, what does it weigh?

    python3 -m cad.axial_crown            # build the parts into cad/axial/ and check them: some minutes
    python3 -m cad.axial_crown --check    # only check the parts that are there

It is a study, so these parts are not on the lists of ``cad.parts`` and nothing is ordered for them. Neck, lid, fins,
projector and both motors are the open crown's. The hub, the deck, the yoke and the mirror's tray are new, and so is a
puck under the neck that lets a hand turn the whole crown in clicks. ``sim.axial_flashlight`` treats the same crown as
ideal rims and plates. See docs/AXIAL_FLASHLIGHT_MODE.md.
"""

from __future__ import annotations

import json
import math
import sys
from collections.abc import Iterable
from concurrent.futures import ProcessPoolExecutor
from functools import lru_cache
from itertools import combinations
from pathlib import Path

from sim.axial_flashlight import FLASH, HIGH, WIDE, FlashCrown, shakes
from sim.open_crown import SENSORS
from sim.staff import aim
from sim.vec import unit

from . import assembly as asm
from . import checks
from . import open_crown as crown
from .kernel import CadError, Facet, Mesh, Solid, read_stl, write_stl
from .parts import BY_NAME as REGULAR
from .parts import Part, grams

FOLDER = Path(__file__).parent / "axial"
RESULTS = FOLDER / "report.json"
BED = 220.0  # mm, the common desktop printer

PARTS = tuple(Part(name, "study", title, material, process, lambda p: None, qty=1, infill=infill)
              for name, title, material, process, infill in (
    ("axial_yoke", "Ring and arms that carry the mirror", "pa12cf", "print", 0.6),
    ("axial_tray", "Mirror tray, glass set back from the axis", "pa12cf", "print", 0.4),
    ("axial_hub", "Hub with a window", "pa12cf", "print", 0.5),
    ("axial_deck", "Deck with a window", "al6061", "cnc", 1.0),
    ("axial_wheel", "Friction wheel, without its O-rings", "al6061", "cnc", 1.0),
    ("index_base", "Puck: still half", "al6061", "cnc", 1.0),
    ("index_ring", "Puck: turning half", "al6061", "cnc", 1.0),
    ("index_cap", "Puck: cap", "al6061", "cnc", 1.0),
))
BY_NAME = {p.name: p for p in PARTS}

TILT = ("axial_tray", "axial_mirror")
PAN = ("axial_yoke", "axial_pin", "axial_bearing", "axial_tilt_motor")
STILL = ("axial_hub", "axial_deck", "axial_pan_motor", "axial_wheel", "axial_rollers", "axial_board", "axial_camera",
         "axial_tof", "axial_cable")
KEPT = ("crown_neck", "crown_lid", "crown_cradle", "crown_shelf", "crown_vents", "crown_fan", "crown_fins",
        "crown_cable_fin", "crown_films", "crown_posts", "deck_cameras", "projector", "filter_glass", "beam_camera",
        "photodiodes", "filter_eye",
        "module_clamps")
PUCK = ("index_base", "index_ring", "index_cap")
OUT = ("crown_hub", "crown_deck", "crown_yoke", "crown_tray", "crown_mirror", "top_bearing", "pan_motor", "tilt_motor",
       "trunnion_pin", "trunnion_bearing", "crown_drives", "crown_board")  # the open crown's own, not used

# Everything that turns, and everything that light may meet on its way out.
LIT = (*TILT, *PAN, *STILL, "crown_neck", "crown_lid", "crown_fins", "crown_cable_fin", "crown_films", "crown_shelf",
       "crown_posts", "deck_cameras", "beam_camera", "photodiodes", "filter_eye")
D = asm.dims("crown")
PARK, STOP = D["ax_park"], D["ax_stop_up"]
TILTS = (-55.0, -30.0, 0.0, 30.0, 55.0, 75.0, 95.0, PARK, STOP)  # down to up, then over the top to the parked place
TURNS = tuple(float(a) for a in range(-120, 211, 15)) + (-127.0, 217.0)  # the whole travel, between the two lugs


# --- parts and places ---------------------------------------------------------------------------------------

def drawn(name: str) -> Mesh:
    """A part as ``cad/scad`` has it now, in its own axes."""
    return asm.program(name, "crown").solid(name).mesh()


def build(name: str) -> dict:
    """Write one part's mesh, and return its size and weight."""
    path = FOLDER / f"{name}.stl"
    write_stl(path, drawn(name), name)
    mesh = read_stl(path)
    part, wrong = BY_NAME[name], mesh.problems()
    if mesh.shells() != 1:
        wrong.append(f"{mesh.shells()} separate bodies")
    if part.process == "print" and max(mesh.size) > BED:
        wrong.append(f"{max(mesh.size):.1f} mm is too long for the printer")
    if wrong:
        raise CadError(f"{name}: " + "; ".join(wrong))
    return {"title": part.title, "material": part.material, "size_mm": [round(v, 1) for v in mesh.size],
            "volume_cm3": round(mesh.volume() / 1000.0, 2), "mass_g": round(grams(part, mesh), 1)}


@lru_cache(maxsize=None)
def _made(name: str) -> Solid:
    """A part from its mesh on disk, which is much quicker than building it again."""
    mesh = read_stl(FOLDER / f"{name}.stl")
    return Solid(Facet([mesh.points[i] for i in t]) for t in mesh.triangles)


def _moved(solid: Solid, x: float = 0.0, z: float = 0.0) -> Solid:
    return solid.transform(((1.0, 0.0, 0.0, x), (0.0, 1.0, 0.0, 0.0), (0.0, 0.0, 1.0, z)))


def _tilted(solid: Solid, el: float) -> Solid:
    """From the mirror's own axes to its place on the lowered axis: ``on_axial`` in axial_assembly.scad."""
    a = math.radians(90.0 - 0.5 * (el - 90.0))
    c, s = math.cos(a), math.sin(a)
    return solid.transform(((-c, 0.0, s, 0.0), (0.0, -1.0, 0.0, 0.0), (s, 0.0, c, D["tilt_z"] - D["ax_drop"])))


@lru_cache(maxsize=512)
def place(item: str, el: float | None = None, pan: float = 0.0) -> Solid:
    """One item where it sits. ``el`` only matters for what tilts, and ``pan`` for what turns."""
    if item in TILT:
        if item == "axial_tray":
            solid = _tilted(_made(item), 0.0 if el is None else el)
        else:
            solid = asm.program("axial_assembly", "crown").solid(f"at_{item}", el=0.0 if el is None else el)
    elif item in BY_NAME:
        z = {"axial_yoke": D["tilt_z"] - D["ax_drop"], "axial_hub": D["tilt_z"] + D["oc_floor"],
             "axial_deck": D["oc_deck_z"], "axial_wheel": D["tilt_z"] + D["ax_wheel_z"][0],
             "index_cap": D["pan_z"] + D["ix_h"] - D["ix_lip_t"]}.get(item, D["pan_z"])
        solid = _moved(_made(item), D["ax_motor_x"] if item == "axial_wheel" else 0.0, z)
    elif item in STILL + PAN or item.startswith("aim_"):
        solid = asm.program("axial_assembly", "crown").solid(f"at_{item}")
    else:
        solid = crown.place(item)
    return asm.turned(solid, pan) if pan else solid


# --- does it fit? -------------------------------------------------------------------------------------------

@lru_cache(maxsize=None)
def ring(item: str, el: float | None = None) -> tuple[float, float, float, float]:
    """What an item sweeps when it turns about the staff: inner and outer radius, lowest and highest place."""
    inner, outer, low, high = math.inf, 0.0, math.inf, -math.inf
    for f in place(item, el).facets:
        sides = []
        for p, q in zip(f.verts, (*f.verts[1:], f.verts[0])):
            dx, dy = q[0] - p[0], q[1] - p[1]
            t = max(0.0, min(1.0, -(p[0] * dx + p[1] * dy) / max(dx * dx + dy * dy, 1e-12)))
            inner = min(inner, math.hypot(p[0] + t * dx, p[1] + t * dy))
            sides.append(p[0] * q[1] - p[1] * q[0])
            outer, low, high = max(outer, math.hypot(p[0], p[1])), min(low, p[2]), max(high, p[2])
        if min(sides) >= 0.0 or max(sides) <= 0.0:  # seen from above, the axis goes through this facet
            inner = 0.0
    return inner, outer, low, high


def _may_meet(a: str, b: str, el: float | None) -> bool:
    """False if the two rings have nothing in common. Then no angle can bring the items together."""
    (r0, r1, z0, z1), (s0, s1, y0, y1) = (ring(i, el if i in TILT else None) for i in (a, b))
    return r0 < s1 and s0 < r1 and z0 < y1 and y0 < z1


def jobs() -> list[tuple]:
    """Every pair that could touch, as ``(item, item, el, pan)``. The first of a pair turns."""
    out = [(a, b, None, 0.0) for a, b in combinations(STILL, 2)]
    out += [(a, b, None, 0.0) for a in STILL for b in KEPT]
    out += [(a, b, None, 0.0) for a, b in combinations(PAN, 2)] + [(*TILT, 0.0, 0.0)]
    out += [(a, b, el, 0.0) for a in TILT for b in PAN for el in TILTS]
    out += [(a, b, el, pan) for a in TILT for b in STILL + KEPT for el in TILTS for pan in (0.0, 40.0, 90.0, 180.0)]
    out += [(a, b, None, pan) for a in PAN for b in STILL + KEPT for pan in TURNS]
    return [j for j in out if _may_meet(*j[:3])]


def clash(job: tuple) -> tuple:
    """The job with the volume, in mm3, that its two items share."""
    a, b, el, pan = job
    turns = pan if b not in TILT + PAN else 0.0
    return (*job, asm.overlap(place(a, el, turns), place(b, el)))


UNDER_NECK = ("camera_ring", "camera_core", "ring_cameras")
OVER_PUCK = ("crown_neck", "crown_cradle", "tof_boards", "crown_fins")
CLICKS = (-95.0, -45.0, 0.0, 7.5, 95.0)


def puck_jobs() -> list[tuple]:
    """The puck and its neighbours, as ``(item, item, turn)``. The crown above it stands ``ix_h`` higher."""
    out = [(a, b, t) for a, b in (("index_ring", "index_base"), ("index_ring", "index_cap")) for t in CLICKS]
    out += [("index_cap", "index_base", 0.0)] + [("index_ring", b, 0.0) for b in UNDER_NECK]
    out += [(a, b, 0.0) for a in ("index_base", "index_cap") for b in UNDER_NECK]
    return out + [(a, b, t) for a in OVER_PUCK for b in PUCK + UNDER_NECK[:1] for t in (0.0, 45.0)]


def puck_clash(job: tuple) -> tuple:
    a, b, turn = job
    first = _moved(place(a), z=D["ix_h"]) if a in OVER_PUCK else place(a)
    return (*job, asm.overlap(asm.turned(first, turn), place(b)))


def trigger_clash(other: str) -> tuple[str, float]:
    """The grip switch against what is inside the shaft at its height."""
    return other, asm.overlap(place("aim_trigger"), asm.place(other, None, "built"))


def swept(tilts: Iterable[float] = tuple(range(-55, 119, 3))) -> dict[str, float]:
    """The largest radius, in mm, of what turns: the mirror with its tray, and the rest."""
    def reach(items: Iterable[str], els: Iterable[float | None]) -> float:
        return max(math.hypot(v[0], v[1]) for i in items for el in els for f in place(i, el).facets for v in f.verts)

    return {"mirror": reach(TILT, [float(a) for a in tilts]), "yoke": reach(PAN, (None,))}


# --- light ----------------------------------------------------------------------------------------------------

@lru_cache(maxsize=512)
def _tree(item: str, el: float | None, pan: float) -> tuple:
    return crown._boxed([(item, f.verts[0], f.verts[i], f.verts[i + 1])
                         for f in place(item, el, pan).facets for i in range(1, len(f.verts) - 1)])


def _hits(legs: list[tuple], el: float, pan: float, items: Iterable[str]) -> list[str | None]:
    trees = [(i, _tree(i, el if i in TILT else None, pan if i in TILT + PAN else 0.0)) for i in items]
    return [next((i for i, tree in trees if crown._met(tree, leg)), None) for leg in legs]


def _tally(hits: list[str | None], each: int, total: int) -> dict:
    blocked: dict[str, float] = {}
    clean = 0
    for k in range(0, len(hits), each):
        cause = next((c for c in hits[k:k + each] if c), None)
        if cause:
            blocked[cause] = blocked.get(cause, 0) + 1 / total
        else:
            clean += 1
    if len(hits) < each * total:
        blocked["mirror size"] = 1.0 - len(hits) / each / total
    return {"clean": clean / total, "blocked": dict(sorted(blocked.items()))}


def wall(el: float, pan: float = 0.0, grid: tuple[int, int] = (14, 8), spread: float = 0.75,
         study: FlashCrown = FLASH) -> dict:
    """Wall mode: what leaves the crown of a raster aimed at ``el`` and ``pan`` degrees, and what stops the rest."""
    staff = study.staff()
    optics = staff.at(aim(math.radians(pan), math.radians(el)))
    w, h = staff.proj.width, staff.proj.height
    spots = [optics.trace((i + 0.5) * w / grid[0], (j + 0.5) * h / grid[1])
             for i in range(grid[0]) for j in range(grid[1])]
    legs = crown._legs(optics, [s for s in spots if s is not None], spread)
    return {"el": el, "pan": pan} | _tally(_hits(legs, el, pan, tuple(i for i in LIT if i != "axial_mirror")), 4,
                                           len(spots))


def axial(pan: float = 0.0, el: float = PARK, grid: tuple[int, int] = (20, 12), spread: float = 0.75,
          edge: bool = False) -> dict:
    """Flashlight mode: what goes straight out of the top. Each point stands for the same share of the picture, or with
    ``edge`` they reach out to its very edge: then a part that only grazes the light is found as well."""
    z = D["tilt_z"] - D["pivot_drop"]
    legs = []

    def at(k: int, n: int) -> float:
        return 2.0 * k / (n - 1) - 1.0 if edge else (2.0 * k + 1.0) / n - 1.0

    for i in range(grid[0]):
        for j in range(grid[1]):
            way = unit((HIGH * at(j, grid[1]), WIDE * at(i, grid[0]), 1.0))
            legs += [((dx, dy, z), way, 320.0) for dx, dy in ((-spread, 0), (spread, 0), (0, -spread), (0, spread))]
    return {"el": el, "pan": pan} | _tally(_hits(legs, el, pan, LIT), 4, grid[0] * grid[1])


# --- weight ----------------------------------------------------------------------------------------------------

BOUGHT = {"axial_tilt_motor": 64.0, "axial_pan_motor": 72.0, "axial_bearing": 5.0, "axial_pin": 1.3,
          "axial_rollers": 4 * 2.0, "axial_board": 20.0, "axial_camera": 8.0, "axial_tof": 2.0, "axial_cable": 1.0}
# g. The motors' are the open crown's; the rollers', the board's and the sensors' are estimates.


def weigh(item: str, mesh: Mesh) -> float:
    if item in BY_NAME:
        return grams(BY_NAME[item], mesh)
    return BOUGHT[item] if item in BOUGHT else mesh.volume() / 1000.0 * checks.MIRROR_DENSITY


def turning() -> dict[str, float]:
    """What the pan motor turns, with the mirror at a wall: g, kg m2 about the staff, and mm off the axis."""
    mass = inertia = x = y = 0.0
    for item in TILT + PAN:
        mesh = place(item).mesh()
        g, c = weigh(item, mesh), mesh.centroid()
        mass, x, y = mass + g, x + g * c[0], y + g * c[1]
        inertia += g * crown._about_z(mesh) / mesh.volume()
    return {"grams": mass, "kg_m2": inertia * 1e-9, "off_mm": math.hypot(x, y) / mass}


def tilting() -> dict[str, float]:
    """The tray with its glass: g, how far its middle lies from the tilt axis, and the torque of its weight, N m."""
    mass = x = z = 0.0
    for item in TILT:
        mesh = place(item, 0.0).mesh()
        g, c = weigh(item, mesh), mesh.centroid()
        mass, x, z = mass + g, x + g * c[0], z + g * (c[2] - D["tilt_z"] + D["ax_drop"])
    arm = math.hypot(x, z) / mass
    return {"grams": mass, "arm_mm": arm, "torque": 1e-6 * mass * arm * 9.81}


def on_the_fins() -> dict[str, float]:
    """Everything that hangs on the fins: g, and the height of its middle above the crown's own tilt axis, mm."""
    mass = moment = 0.0
    for item in TILT + PAN + STILL:
        mesh = place(item, 0.0).mesh()
        g = weigh(item, mesh)
        mass, moment = mass + g, moment + g * (mesh.centroid()[2] - D["tilt_z"])
    return {"grams": mass, "height_mm": moment / mass}


def difference() -> dict[str, float]:
    """Grams that this crown weighs more than the open crown, without the puck, and the puck's own weight."""
    old = 0.0
    for item in ("crown_hub", "crown_deck", "crown_yoke", "crown_tray"):
        old += grams(REGULAR[item], read_stl(FOLDER.parent / "stl" / f"{item}.stl"))
    old += 64.0 + 72.0 + 5.0 + 1.3 + 38.0 + 20.0 + 5.0  # motors, small bearing, pin, thin bearing, drivers, crown board
    old += crown.place("crown_mirror").mesh().volume() / 1000.0 * checks.MIRROR_DENSITY
    return {"crown_g": on_the_fins()["grams"] - old, "puck_g": sum(grams(BY_NAME[i], place(i).mesh()) for i in PUCK)}


# --- all of it ---------------------------------------------------------------------------------------------------

WALL_ELS = (-30.0, -20.0, -10.0, 0.0, 10.0, 20.0, 30.0)


def report(pool) -> dict:
    walls = [(el, pan) for pan in (0.0, 90.0) for el in WALL_ELS]
    seen, straight = pool.map(wall, *zip(*walls)), pool.map(axial, (0.0, 90.0, 180.0))
    blocked, edge = pool.submit(axial, el=90.0), pool.submit(axial, edge=True)
    room, turn, tilt, hung, more = (pool.submit(f) for f in (swept, turning, tilting, on_the_fins, difference))
    return {
        "wall": {f"{pan:g}": {f"{s['el']:g}": s["clean"] for s in part}
                 for pan, part in _by_pan(seen).items()},
        "axial": {f"{pan:g}": s for pan, s in zip((0.0, 90.0, 180.0), straight)},
        "axial_edge": edge.result(), "mirror_in_the_way": blocked.result(),
        "swept_mm": room.result(), "turning": turn.result(), "tilting": tilt.result(), "on_the_fins": hung.result(),
        "difference": more.result(), "shakes_hz": shakes(hung.result()["grams"] / 1000.0 + SENSORS),
    }


def _by_pan(rows: Iterable[dict]) -> dict[float, list[dict]]:
    out: dict[float, list[dict]] = {}
    for r in rows:
        out.setdefault(r["pan"], []).append(r)
    return out


def main(argv: list[str]) -> int:
    from sim.demo import rounded

    FOLDER.mkdir(exist_ok=True)
    known = json.loads(RESULTS.read_text(encoding="utf-8")) if RESULTS.exists() else {}
    with ProcessPoolExecutor(max_workers=6) as pool:
        if "--check" not in argv:
            known["parts"] = dict(zip(BY_NAME, pool.map(build, BY_NAME)))
        pairs = sorted(jobs(), key=lambda j: j[:2])  # so that a worker meets the same parts again
        print(len(pairs), "pairs to test", flush=True)
        found = [(*j[:4], round(j[4], 1)) for j in pool.map(clash, pairs, chunksize=10) if j[4] > asm.TOUCH_MM3]
        found += [(*j[:3], round(j[3], 1)) for j in pool.map(puck_clash, puck_jobs()) if j[3] > asm.TOUCH_MM3]
        for line in found:
            print("collision:", *line, flush=True)
        known |= rounded(report(pool))
    RESULTS.write_text(json.dumps(known, indent=1) + "\n", encoding="utf-8")
    print(json.dumps(known, indent=1))
    return 1 if found else 0


if __name__ == "__main__":
    raise SystemExit(main(sys.argv[1:]))
