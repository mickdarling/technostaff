"""The open crown as real parts: does it fit, does the light get out, what turns?

``sim.open_crown`` treats the crown as an ideal mirror, ideal plates and round rims. Here the
same rays meet the meshes that will be made, and the parts meet each other. The crown is the
option "crown" in ``assembly``. See docs/OPEN_CROWN.md.
"""

from __future__ import annotations

import math
from collections.abc import Iterable
from functools import lru_cache
from itertools import combinations

from sim.open_crown import GEN1, Crown
from sim.staff import RingCamera, aim
from sim.vec import cross, dot, sub, unit

from . import assembly as asm
from . import checks
from .kernel import Solid
from .parts import BY_NAME, grams

OPTION = "crown"
STILL = asm.fixed(OPTION)
# What stands still inside the crown or touches it. Everything else ends below the camera ring's top.
NEAR = tuple(i for i in STILL
             if i in asm.CROWN + asm.CROWN_MOVED + asm.PAN + ("tof_boards", "camera_ring", "camera_core"))
TILTS = (-55.0, -30.0, 0.0, 30.0, 55.0)
PANS = (0.0, 15.0, 30.0, 45.0, 60.0, 75.0)  # the fins' inner edges repeat every 90 degrees

# Everything that turns, and everything that light may meet on its way. The rest is below the neck's floor.
LIT = ("crown_tray", "crown_yoke", "trunnion_pin", "trunnion_bearing", "tilt_motor", "pan_motor", "top_bearing",
       "crown_neck", "crown_lid", "crown_fins", "crown_cable_fin", "crown_films",
       "crown_hub", "crown_deck", "beam_camera", "crown_shelf", "photodiodes", "filter_eye")


@lru_cache(maxsize=512)
def place(item: str, el: float | None = None, pan: float = 0.0) -> Solid:
    """One item of the open crown. ``el`` and ``pan`` only matter for what turns."""
    solid = asm.place(item, el if item in asm.CROWN_TILT else None, OPTION if item in asm.CROWN_MOVED else "")
    return asm.turned(solid, pan) if pan else solid


def jobs() -> list[tuple]:
    """Every pair worth testing, as ``(item, item, el, pan)``."""
    out = [(a, b, None, 0.0) for group in (asm.CROWN_PAN, NEAR) for a, b in combinations(group, 2)]
    out += [(*asm.CROWN_TILT, 0.0, 0.0)]
    out += [(a, b, el, 0.0) for a in asm.CROWN_TILT for b in asm.CROWN_PAN for el in TILTS]
    out += [(a, b, el, pan) for a in asm.CROWN_TILT for b in NEAR for el in TILTS for pan in PANS[::3]]
    out += [(a, b, None, pan) for a in asm.CROWN_PAN for b in NEAR for pan in PANS]
    return out


def clash(job: tuple) -> tuple:
    """The job with the volume, in mm3, that its two items share."""
    a, b, el, pan = job
    first = place(a, el, pan if b in STILL else 0.0)
    return (*job, asm.overlap(first, place(b, el)))


def swept() -> dict[str, float]:
    """How near the turning parts come to the fins, in mm: the largest radius of each group."""
    def reach(items: Iterable[str], tilts: Iterable[float | None]) -> float:
        return max(math.hypot(v[0], v[1]) for i in items for el in tilts for f in place(i, el).facets for v in f.verts)

    inner = asm.dims()["oc_fin_in"]
    return {"yoke": inner - reach(asm.CROWN_PAN, (None,)),
            "mirror": inner - reach(asm.CROWN_TILT, [float(a) for a in range(-55, 56, 5)])}


REAR, FRONT = (-22.5, 0.0), (16.0, 10.0)  # the two openings in the cradle's flange


def cable_run(fin: int, look: float | None = 0.0) -> tuple[float, float]:
    """Millimetres of flat cable up fin 0 to 3: from the camera collar to the slit in the neck, and on from there.

    ``look`` is where a deck camera faces, in degrees: its cable starts at the four-camera board. Without one it is
    ribbon W, from the ring board to the crown board. Straight from point to point, so a real cable needs some slack.
    """
    d = asm.dims(OPTION)
    board = asm.place("ring_electronics" if look is None else "camera_board")
    turn = math.radians(d["oc_fin_a"] + 90.0 * fin)
    slot = 26.0, turn - math.radians(22.5)  # where crown_deck.scad lets this fin's cable through
    slit, face = d["oc_foot_z"] + 44.0, 0.5 * (d["oc_fin_in"] + 0.5 * d["oc_across"])

    def on(r: float, a: float, z: float) -> tuple[float, float, float]:
        return r * math.cos(a), r * math.sin(a), z

    def run(points: list) -> float:
        return sum(math.dist(p, q) for p, q in zip(points, points[1:]))

    top = d["oc_deck_z"] + d["oc_deck_t"]
    gate = on(0.5 * d["oc_neck_od"], turn, slit)
    way = [gate, on(face, turn, slit + 20.0), on(face, turn, d["tilt_z"] + d["oc_floor"] + 6.0)]
    if look is None:
        socket = place("crown_board")
        side = socket.hi if math.cos(turn) > 0 else socket.lo
        way.append((side[0], 0.5 * (socket.lo[1] + socket.hi[1]), socket.hi[2]))
    else:  # the connector is at the camera's lower edge
        way += [on(*slot, top - d["oc_deck_t"]), on(*slot, top), on(d["oc_post_x"], math.radians(look), top + 6.0)]
    door = FRONT if math.cos(turn) > 0 else REAR
    return run([(0.5 * (board.lo[0] + board.hi[0]), 0.0, board.hi[2]), (*door, d["deck_z"]), gate]), run(way)


# --- light ----------------------------------------------------------------------------------------------------

def _raised(p) -> tuple[float, float, float]:
    """From the study's frame, metres from the tilt axis, to millimetres on the staff."""
    return checks.MM * p[0], checks.MM * p[1], checks.MM * p[2] + asm.dims()["tilt_z"]


def _legs(optics, spots, spread: float) -> list[tuple]:
    """For each point of the picture, light from the scanner to the mirror and on into the room."""
    start = _raised(optics.origin)
    legs = []
    for q, out in spots:
        q = _raised(q)
        for dy in (-spread, spread):
            s, t = (start[0], start[1] + dy, start[2]), (q[0], q[1] + dy, q[2])
            way = sub(t, s)
            legs.append((s, unit(way), math.hypot(*way) - 0.6))
            legs.append((tuple(t[k] + 0.3 * out[k] for k in range(3)), out, checks.REACH))
    return legs


def _hits(legs: list[tuple], el: float, pan: float, items: Iterable[str] = LIT) -> list[str | None]:
    """One of ``items`` that stands in the way of each leg, or None. The mirror's head is turned to ``pan``."""
    trees = [_tree(i, el if i in asm.CROWN_TILT else None, pan if i in asm.CROWN_TILT + asm.CROWN_PAN else 0.0)
             for i in items]
    return [next((i for i, tree in zip(items, trees) if _met(tree, leg)), None) for leg in legs]


@lru_cache(maxsize=512)
def _tree(item: str, el: float | None, pan: float) -> tuple:
    """An item's triangles in a tree of boxes, so that a ray need not be tried against every one."""
    return _boxed([(item, f.verts[0], f.verts[i], f.verts[i + 1])
                   for f in place(item, el, pan).facets for i in range(1, len(f.verts) - 1)])


def _boxed(triangles: list[tuple]) -> tuple:
    """(lowest corner, highest corner, two halves or None, triangles or None)"""
    lo = tuple(min(p[i] for t in triangles for p in t[1:]) for i in range(3))
    hi = tuple(max(p[i] for t in triangles for p in t[1:]) for i in range(3))
    if len(triangles) <= 6:
        return lo, hi, None, triangles
    axis = max(range(3), key=lambda i: hi[i] - lo[i])
    triangles = sorted(triangles, key=lambda t: t[1][axis] + t[2][axis] + t[3][axis])
    half = len(triangles) // 2
    return lo, hi, (_boxed(triangles[:half]), _boxed(triangles[half:])), None


def _met(tree: tuple, leg: tuple) -> bool:
    """Does a leg ``(start, direction, length)`` meet any triangle of the tree?"""
    o, d, reach = leg
    todo = [tree]
    while todo:
        lo, hi, halves, triangles = todo.pop()
        near, far = 0.0, reach
        for i in range(3):
            if abs(d[i]) < 1e-12:
                if not lo[i] <= o[i] <= hi[i]:
                    near = math.inf
            else:
                a, b = (lo[i] - o[i]) / d[i], (hi[i] - o[i]) / d[i]
                near, far = max(near, min(a, b) - 1e-9), min(far, max(a, b) + 1e-9)
        if near > far:
            continue
        if halves:
            todo.extend(halves)
        elif any(checks._hit(t, o, d, reach) for t in triangles):
            return True
    return False


def beam(el: float, pan: float = 0.0, grid: tuple[int, int] = (13, 9), spread: float = 0.75,
         crown: Crown = GEN1) -> dict:
    """What leaves the crown of a raster aimed at ``el`` and ``pan`` (degrees), and what stops the rest."""
    staff = crown.staff()
    optics = staff.at(aim(math.radians(pan), math.radians(el)))
    w, h = staff.proj.width, staff.proj.height
    total = grid[0] * grid[1]
    spots = [optics.trace(i * w / (grid[0] - 1), j * h / (grid[1] - 1)) for i in range(grid[0]) for j in range(grid[1])]
    good = [s for s in spots if s is not None]
    blocked = {"mirror size": total - len(good)} if len(good) < total else {}
    hits = _hits(_legs(optics, good, spread), el, pan)
    clean = 0
    for k in range(len(good)):
        cause = next((c for c in hits[4 * k:4 * k + 4] if c), None)
        if cause:
            blocked[cause] = blocked.get(cause, 0) + 1
        else:
            clean += 1
    return {"el": el, "pan": pan, "clean": clean / total, "blocked": {k: v / total for k, v in sorted(blocked.items())}}


def beam_camera(el: float, pan: float = 0.0, distance: float = 2.5, grid: tuple[int, int] = (13, 9),
                crown: Crown = GEN1) -> float:
    """Share of the picture on a wall ``distance`` metres away that the beam camera sees in the mirror.

    The camera stays where it is while the mirror turns, so its view moves round the picture's.
    """
    staff = crown.staff()
    optics = staff.at(aim(math.radians(pan), math.radians(el)))
    lens = (0.0, -asm.dims()["beam_cam_offset"], _raised(optics.origin)[2])
    n, m = optics.normal, _raised(optics.mirror_point)
    behind = tuple(lens[i] - 2.0 * dot(n, sub(lens, m)) * n[i] for i in range(3))
    w, h = staff.proj.width, staff.proj.height
    legs = []
    for i in range(grid[0]):
        for j in range(grid[1]):
            o, ray = optics.virtual_ray(i * w / (grid[0] - 1), j * h / (grid[1] - 1))
            way = unit(sub(_raised(tuple(o[k] + distance * ray[k] for k in range(3))), behind))
            t = dot(sub(m, behind), n) / dot(way, n)
            q = tuple(behind[k] + t * way[k] for k in range(3))
            at = (q[0] / checks.MM, q[1] / checks.MM, (q[2] - asm.dims()["tilt_z"]) / checks.MM)
            if optics.on_mirror(at):
                back = sub(lens, q)
                legs.append((tuple(q[k] + 0.3 * way[k] for k in range(3)), way, checks.REACH))
                legs.append((q, unit(back), math.hypot(*back) - 6.0))
    hits = _hits(legs, el, pan, tuple(i for i in LIT if i != "beam_camera"))
    seen = sum(hits[2 * k] is None and hits[2 * k + 1] is None for k in range(len(legs) // 2))
    return seen / (grid[0] * grid[1])


# --- weight ---------------------------------------------------------------------------------------------------

BOUGHT = {"tilt_motor": 64.0, "crown_mirror": None, "trunnion_bearing": 5.0}  # g; the glass from its volume


def turning() -> dict[str, float]:
    """Mass in g, inertia about the staff's axis in kg m2, and how far off the axis the balance point lies in mm."""
    mass = inertia = x = y = 0.0
    for item in asm.CROWN_TILT + asm.CROWN_PAN:
        mesh = place(item, 0.0 if item in asm.CROWN_TILT else None).mesh()
        volume = mesh.volume()
        known = BOUGHT.get(item, 0.0)
        g = grams(BY_NAME[item], mesh) if item in BY_NAME else known or volume / 1000.0 * checks.MIRROR_DENSITY
        c = mesh.centroid()
        mass, x, y = mass + g, x + g * c[0], y + g * c[1]
        inertia += g * _about_z(mesh) / volume
    return {"grams": mass, "kg_m2": inertia * 1e-9, "off_mm": math.hypot(x, y) / mass}


def _about_z(mesh) -> float:
    """Integral of x2 + y2 over a closed mesh, mm5, summed over tetrahedra that reach to the origin."""
    total = 0.0
    for corners in mesh.triangles:
        a, b, c = (mesh.points[k] for k in corners)
        six = dot(a, cross(b, c))
        total += six * sum(a[i] * a[i] + b[i] * b[i] + c[i] * c[i] + a[i] * b[i] + b[i] * c[i] + c[i] * a[i]
                           for i in (0, 1)) / 60.0
    return total


# --- the cameras in the collar ----------------------------------------------------------------------------------

def ring(camera: int, step: float = 4.0) -> dict[str, float]:
    """The lowest angle, up or down in degrees, at which each part comes into one collar camera's view."""
    cams = RingCamera()
    items = tuple(i for i in (*asm.CROWN_TILT, *asm.CROWN_PAN, *NEAR) if i != "camera_core")
    stride = max(1, round(step / math.degrees(cams.pitch)))
    found: dict[str, float] = {}
    for ix in [*range(0, cams.cols, stride), cams.cols - 1]:
        rows = [*range(0, cams.rows, stride), cams.rows - 1]
        rays = [cams.ray(camera, ix, iy) for iy in rows]
        legs = [(tuple(checks.MM * x for x in o), d, 300.0 / math.hypot(d[0], d[1])) for o, d in rays]
        for iy, cause in zip(rows, _hits(legs, 0.0, 0.0, items)):
            if cause:
                el = abs(math.degrees(cams.el_min + (iy + 0.5) * cams.pitch))
                found[cause] = min(el, found.get(cause, 90.0))
    return found
