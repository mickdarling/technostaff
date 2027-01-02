"""The cam crown as real parts: does it fit, and does its light get to the wall, out of the top, and down to the foot?

    python3 -m cad.cam_crown            # build the parts into cad/cam/, check them, and draw the three states
    python3 -m cad.cam_crown --check    # only check the parts that are there
    python3 -m cad.cam_crown --draw     # only the drawing

A study like ``cad.axial_crown``, which it starts from: neck, lid, fins, projector, motors, deck and the ring that the
yoke turns on are that crown's. New are a cradle on the tilt motor, a tray that slides in it, a plate with the
slot that moves the tray, and the ring of mirrors round the hub. Nothing is ordered for them. ``sim.cam_crown``
treats the same crown as ideal rims and plates. See docs/CAM_CROWN.md.
"""

from __future__ import annotations

import json
import math
import sys
from collections.abc import Iterable
from concurrent.futures import ProcessPoolExecutor
from functools import lru_cache
from itertools import combinations, product
from pathlib import Path

from sim import cam_crown as study
from sim.axial_flashlight import HIGH, WIDE, shakes
from sim.cam_crown import CROWN, RING
from sim.open_crown import SENSORS
from sim.vec import Vec, unit

from . import assembly as asm
from . import axial_crown as axial
from . import checks
from . import open_crown as crown
from .kernel import CadError, Facet, Mesh, Solid, read_stl, write_stl
from .parts import Part, grams

FOLDER = Path(__file__).parent / "cam"
RESULTS = FOLDER / "report.json"

PARTS = tuple(Part(name, "study", title, material, process, lambda p: None, qty=1, infill=infill)
              for name, title, material, process, infill in (
    ("cam_plate", "Cam plate, cut from sheet", "al6061", "cnc", 1.0),
    ("cam_yoke", "Yoke whose free arm carries the cam plate", "pa12cf", "print", 0.6),
    ("cam_cradle", "Cradle with the two rails", "al6061", "cnc", 1.0),
    ("cam_tray", "Sliding tray for the glass", "pa12cf", "print", 0.6),
    ("cam_hub", "The flashlight crown's hub, drilled for the ring", "pa12cf", "print", 0.5),
    ("cam_deck", "The flashlight crown's deck, its motor turned too", "al6061", "cnc", 1.0),
    ("cam_ring", "Ring with four mirrors on its underside", "pa12cf", "print", 0.5),
))
BY_NAME = {p.name: p for p in PARTS}

TURNS = ("cam_cradle", "cam_rails")  # with the tilt motor
SLIDES = ("cam_tray", "cam_mirror", "cam_blocks", "cam_roller")  # and along the rails as well
TILT = TURNS + SLIDES
PAN = ("cam_yoke", "cam_plate", "axial_pin", "axial_bearing", "axial_tilt_motor")
RINGS = ("cam_ring", "cam_panes")
MOVED = {"cam_pan_motor": "axial_pan_motor", "cam_wheel": "axial_wheel"}  # turned toward the cable's fin
STILL = ("cam_hub", "cam_deck", *MOVED, *RINGS,
         *(i for i in axial.STILL if i not in ("axial_hub", "axial_deck", *MOVED.values())))
KEPT = axial.KEPT
LIT = (*(i for i in TILT if i != "cam_mirror"), *PAN, *STILL, *(i for i in axial.LIT if not i.startswith("axial_")))
D = asm.dims("crown")
PARK, LOW = study.aimed(study.PARKED), study.LOW
STOPS = tuple(study.aimed(n) for n in D["cc_ends"])  # where the slot ends
TILTS = (STOPS[0], -60.0, -40.0, -15.0, 10.0, 35.0, 55.0, 75.0, 95.0, PARK, STOPS[1])


# --- parts and places -------------------------------------------------------------------------------------------------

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
    if part.process == "print" and max(mesh.size) > axial.BED:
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


def _bought(name: str) -> Solid:
    """A bought item that turns with the mirror, drawn as it is at el = 0 and taken back to the mirror's own axes."""
    solid = asm.program("cam_assembly", "crown").solid(f"at_{name}", el=0.0)
    a = math.radians(135.0)  # the turn of ``on_axial`` at el = 0: this is that turn undone
    c, s, z = math.cos(a), math.sin(a), D["tilt_z"] - D["ax_drop"]
    back = study.CAM.back(-45.0) if name in SLIDES else 0.0
    return solid.transform(((-c, 0.0, s, -s * z), (0.0, -1.0, 0.0, 0.0), (s, 0.0, c, -c * z + back)))


@lru_cache(maxsize=None)
def _own_axes(item: str) -> Solid:
    return _made(item) if item in BY_NAME else _bought(item)


@lru_cache(maxsize=512)
def place(item: str, el: float | None = None, pan: float = 0.0) -> Solid:
    """One item where it sits. ``el`` only matters for what tilts, and ``pan`` for what turns."""
    if item in TILT:
        el = 0.0 if el is None else el
        solid = _own_axes(item)
        if item in SLIDES:
            solid = axial._moved(solid, z=-study.CAM.back(study.facing(el)))
        solid = axial._tilted(solid, el)
    elif item == "cam_plate":
        y, z = -D["oc_cheek_y1"] - 2.5, D["tilt_z"] - D["ax_drop"]
        solid = _made(item).transform(((1.0, 0.0, 0.0, 0.0), (0.0, 1.0, 0.0, y), (0.0, 0.0, 1.0, z)))
    elif item in BY_NAME:
        z = {"cam_yoke": D["tilt_z"] - D["ax_drop"], "cam_deck": D["oc_deck_z"]}
        solid = axial._moved(_made(item), z=z.get(item, D["tilt_z"] + D["oc_floor"]))
    elif item in MOVED:
        solid = asm.turned(axial.place(MOVED[item]), D["cc_motor_a"])
    elif item == "cam_panes":
        solid = asm.program("cam_assembly", "crown").solid("at_cam_panes")
    else:
        solid = axial.place(item)
    return asm.turned(solid, pan) if pan else solid


# --- does it fit? -----------------------------------------------------------------------------------------------------

@lru_cache(maxsize=None)
def _room(item: str, el: float | None) -> tuple[float, float, float, float]:
    """What an item sweeps when it turns about the staff: as ``axial_crown.ring``."""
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
    (r0, r1, z0, z1), (s0, s1, y0, y1) = (_room(i, el if i in TILT else None) for i in (a, b))
    return r0 < s1 and s0 < r1 and z0 < y1 and y0 < z1


def jobs() -> list[tuple]:
    """Every pair that could touch and has something new in it, as ``(item, item, el, pan)``. The first one turns."""
    def new(a: str, b: str) -> bool:
        return a.startswith("cam_") or b.startswith("cam_")

    out = [(a, b, None, 0.0) for a, b in combinations(STILL, 2) if new(a, b)]
    out += [(a, b, None, 0.0) for a in STILL for b in KEPT if new(a, b)]
    out += [(a, b, None, 0.0) for a, b in combinations(PAN, 2) if new(a, b)]
    out += [(a, b, el, 0.0) for a, b in (*combinations(TURNS, 2), *combinations(SLIDES, 2)) for el in (0.0,)]
    out += [(a, b, el, 0.0) for a, b in (*product(SLIDES, TURNS), *product(TILT, PAN)) for el in TILTS]
    out += [(a, b, el, pan) for a in TILT for b in STILL + KEPT for el in TILTS for pan in (0.0, 40.0, 90.0, 180.0)]
    out += [(a, b, None, pan) for a in PAN for b in STILL + KEPT for pan in axial.TURNS if new(a, b)]
    return [j for j in out if _may_meet(*j[:3])]


def clash(job: tuple) -> tuple:
    """The job with the volume, in mm3, that its two items share."""
    a, b, el, pan = job
    turns = pan if b not in TILT + PAN else 0.0
    return (*job, asm.overlap(place(a, el, turns), place(b, el)))


def swept(tilts: Iterable[float] = tuple(range(-74, 121, 2))) -> dict[str, float]:
    """The largest radius, in mm, of what turns: the mirror with tray and cradle, and the yoke. And how far the tray
    stays above the lid."""
    def corners(items: Iterable[str], els: Iterable[float | None]):
        return (v for i in items for el in els for f in place(i, el).facets for v in f.verts)

    els = [float(a) for a in tilts]
    top = max(place(i).hi[2] for i in ("crown_lid", "filter_glass"))
    low = min(v[2] for v in corners(("cam_tray", "cam_mirror"), [el for el in els if el > 60.0])
              if math.hypot(v[0], v[1]) < 33.0)
    return {"mirror": max(math.hypot(x, y) for x, y, _ in corners(TILT, els)),
            "yoke": max(math.hypot(x, y) for x, y, _ in corners(PAN, (None,))), "over_the_lid": low - top}


# --- light ------------------------------------------------------------------------------------------------------------

@lru_cache(maxsize=512)
def _tree(item: str, el: float | None, pan: float) -> tuple:
    return crown._boxed([(item, f.verts[0], f.verts[i], f.verts[i + 1])
                         for f in place(item, el, pan).facets for i in range(1, len(f.verts) - 1)])


def _hits(legs: list[tuple], el: float, pan: float, items: Iterable[str], tree_for=_tree) -> list[str | None]:
    trees = [(i, tree_for(i, el if i in TILT else None, pan if i in TILT + PAN else 0.0)) for i in items]
    return [next((i for i, tree in trees if crown._met(tree, leg)), None) for leg in legs]


def _raster(at, grid: tuple[int, int]) -> list[tuple[float, float]]:
    return [((i + 0.5) * at.proj.width / grid[0], (j + 0.5) * at.proj.height / grid[1])
            for i in range(grid[0]) for j in range(grid[1])]


def wall(el: float, pan: float = 0.0, grid: tuple[int, int] = (14, 8), spread: float = 0.75,
         *, tree_for=_tree) -> dict:
    """Steered: what leaves the crown of a raster aimed at ``el`` and ``pan`` degrees, and what stops the rest."""
    at = study.optics(CROWN, pan, el)
    spots = [at.trace(u, v) for u, v in _raster(at, grid)]
    legs = crown._legs(at, [s for s in spots if s is not None], spread)
    return {"el": el, "pan": pan} | axial._tally(_hits(legs, el, pan, LIT, tree_for), 4, len(spots))


def straight(pan: float = 0.0, el: float = PARK, grid: tuple[int, int] = (20, 12),
             spread: float = 0.75, *, tree_for=_tree) -> dict:
    """Retracted: what goes straight out of the top, past the parked mirror."""
    z, legs = D["tilt_z"] - D["pivot_drop"], []
    for i, j in product(range(grid[0]), range(grid[1])):
        way = unit((HIGH * ((2 * j + 1) / grid[1] - 1), WIDE * ((2 * i + 1) / grid[0] - 1), 1.0))
        legs += [((dx, dy, z), way, 320.0) for dx, dy in ((-spread, 0), (spread, 0), (0, -spread), (0, spread))]
    return {"el": el, "pan": pan} | axial._tally(_hits(legs, el, pan, (*LIT, "cam_mirror"), tree_for), 4,
                                                      grid[0] * grid[1])


BELOW = ("camera_ring",)  # what light from the ring still has to pass, besides what light for the walls may meet


def paths(el: float, pan: float, pixels: Iterable[tuple[float, float]]) -> list[tuple[Vec, Vec, Vec, Vec] | None]:
    """For each pixel that the model sends to the floor: scanner, first mirror, ring, floor, in the staff's own mm."""
    at, out = study.optics(CROWN, pan, el), []
    for u, v in pixels:
        fate, _, xy = study.follow(CROWN, at, u, v, fins=False)
        got = at.trace(u, v)
        if fate != "floor" or got is None:
            out.append(None)
            continue
        q = tuple(1000.0 * c for c in got[0])
        hit = RING.meets(q, got[1])  # type: ignore[arg-type]
        assert hit is not None
        a, b, c = crown._raised(at.origin), crown._raised(got[0]), (*hit[1][:2], hit[1][2] + D["tilt_z"])
        out.append((a, b, c, (1000.0 * xy[0], 1000.0 * xy[1], 0.0)))
    return out


def foot(el: float, pan: float = 0.0, grid: tuple[int, int] = (20, 12)) -> dict:
    """Down to the foot: what becomes of a raster sent over both mirrors, among the real parts, as shares of it."""
    at, legs = study.optics(CROWN, pan, el), []
    lines = [p for p in paths(el, pan, _raster(at, grid)) if p]
    for line in lines:
        for p, q in zip(line, line[1:]):
            way, far = unit((q[0] - p[0], q[1] - p[1], q[2] - p[2])), math.dist(p, q)
            legs.append((tuple(p[k] + 0.3 * way[k] for k in range(3)), way, min(far, 600.0) - 0.9))
    items = (*(i for i in LIT if i != "cam_panes"), *BELOW)
    return {"el": el, "pan": pan} | axial._tally(_hits(legs, el, pan, items), 3, grid[0] * grid[1])


# --- weight -----------------------------------------------------------------------------------------------------------

BOUGHT = {"cam_blocks": 2 * 1.1, "cam_rails": 2 * 2.3, "cam_roller": 1.1}  # g. Data sheets of size 3 slides
GLASS = ("cam_mirror", "cam_panes")


def weigh(item: str, mesh: Mesh) -> float:
    if item in BY_NAME:
        return grams(BY_NAME[item], mesh)
    if item in GLASS:
        return mesh.volume() / 1000.0 * checks.MIRROR_DENSITY
    return BOUGHT[item] if item in BOUGHT else axial.weigh(MOVED.get(item, item), mesh)


def moving() -> dict[str, dict[str, float]]:
    """What the tilt motor turns, and what slides as well: g, and where its middle is in the glass's own axes: mm behind
    the tilt axis or the silvered face, and up the slope. kg m2 about that middle."""
    out = {}
    for name, items in (("turns", TURNS), ("slides", SLIDES)):
        mass = x = z = spin = 0.0
        for item in items:
            mesh = _own_axes(item).mesh()
            g, c = weigh(item, mesh), mesh.centroid()
            mass, x, z = mass + g, x + g * c[0], z + g * c[2]
            spin += g * _about_y(mesh) / mesh.volume()
        out[name] = {"grams": mass, "deep": -z / mass, "up": x / mass, "kg_m2": 1e-9 * (spin - (x * x + z * z) / mass)}
    return out


def _about_y(mesh: Mesh) -> float:
    """As ``open_crown._about_z``, about y: the mesh with y and z changed over."""
    flipped = Solid(Facet([(mesh.points[i][0], -mesh.points[i][2], mesh.points[i][1]) for i in t])
                    for t in mesh.triangles)
    return crown._about_z(flipped.mesh())


def hanging() -> dict[str, float]:
    """Everything that hangs on the fins, in g, what the ring adds to it, and the note of the crown's top, Hz."""
    mass = ring = 0.0
    for item in TILT + PAN + STILL:
        g = weigh(item, place(item, 0.0).mesh())
        mass, ring = mass + g, ring + (g if item in RINGS else 0.0)
    was = axial.on_the_fins()["grams"]
    return {"grams": mass, "ring_g": ring, "more_than_flashlight_g": mass - was} | {
        f"{k}": v for k, v in shakes(mass / 1000.0 + SENSORS).items()}


# --- all of it --------------------------------------------------------------------------------------------------------

WALL_ELS = (-50.0, -30.0, -15.0, 0.0, 15.0, 25.0, 30.0)
FOOT_ELS = (44.0, 52.0, 60.0)


def report(pool) -> dict:
    walls = list(product((0.0, 90.0), WALL_ELS))
    feet = list(product((0.0, 90.0), FOOT_ELS))
    seen = pool.map(wall, [el for _, el in walls], [pan for pan, _ in walls])
    down = pool.map(foot, [el for _, el in feet], [pan for pan, _ in feet])
    up = pool.map(straight, (0.0, 180.0))
    room, move, hung = (pool.submit(f) for f in (swept, moving, hanging))

    def table(rows) -> dict:
        out: dict = {}
        for r in rows:
            out.setdefault(f"{r['pan']:g}", {})[f"{r['el']:g}"] = {"clean": r["clean"], "blocked": r["blocked"]}
        return out

    return {"wall": table(seen), "foot": table(down), "straight": {f"{s['pan']:g}": s for s in up},
            "swept_mm": room.result(), "moving": move.result(), "hanging": hung.result()}


def main(argv: list[str]) -> int:
    from sim.demo import rounded

    from .cam_drawing import draw

    if "--draw" in argv:
        draw()
        return 0
    FOLDER.mkdir(exist_ok=True)
    known = json.loads(RESULTS.read_text(encoding="utf-8")) if RESULTS.exists() else {}
    with ProcessPoolExecutor(max_workers=6) as pool:
        if "--check" not in argv:
            known["parts"] = dict(zip(BY_NAME, pool.map(build, BY_NAME)))
        pairs = sorted(jobs(), key=lambda j: j[:2])  # so that a worker meets the same parts again
        print(len(pairs), "pairs to test", flush=True)
        found = [(*j[:4], round(j[4], 1)) for j in pool.map(clash, pairs, chunksize=10) if j[4] > asm.TOUCH_MM3]
        for line in found:
            print("collision:", *line, flush=True)
        known |= rounded(report(pool)) | {"pairs": len(pairs), "collisions": len(found)}
    RESULTS.write_text(json.dumps(known, indent=1) + "\n", encoding="utf-8")
    print(json.dumps(known, indent=1))
    if not found:
        draw()
    return 1 if found else 0


if __name__ == "__main__":
    raise SystemExit(main(sys.argv[1:]))
