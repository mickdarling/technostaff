"""Does a second mirror fit under the open crown's yoke, and does its light get past the real parts to the floor?

Space claims, not drawings: a pane of glass, the plate that carries it and two pads that hold the plate to the
yoke, tried in the real 3D model. The yoke is the drawn one with its two hard stops moved, by the same two numbers
that a builder would change in ``params.scad``. See docs/NEAR_GROUND.md.
"""

from __future__ import annotations

import math
from collections.abc import Iterable
from functools import lru_cache

from sim import near_ground as study
from sim.near_ground import GEN1, SECOND
from sim.vec import sub, unit

from . import assembly as asm
from . import open_crown as crown
from .kernel import Solid, box, prism
from .scad import Program

GLASS_T, PLATE_T = 2.0, 2.0
CUT = 3.0  # off the plate's two outer corners, for 2 mm of air at the fins
NYLON, GLASS = 1.01e-3, 2.51e-3  # g/mm3
PARTS = ("glass", "plate", "pads")
TILTS = (-65.0, -55.0, -30.0, 0.0, 20.0, 40.0, 55.0, 62.0, 70.0)
HUB_PANS = tuple(float(a) for a in range(-120, 211, 15))  # the lug under the hub is in one place only
COLLAR_FOOT = ("camera_ring",)  # what the light still has to pass, besides what ``open_crown`` knows


@lru_cache(maxsize=1)
def _with_stops() -> Program:
    return Program(asm.SCAD / "assembly.scad", {"crown": 1.0, "tilt_stop_up": SECOND.top, "tilt_stop_down": SECOND.low})


@lru_cache(maxsize=None)
def yoke() -> Solid:
    """The yoke with its stops where the second mirror needs them."""
    return _with_stops().solid("at_crown_yoke")


@lru_cache(maxsize=None)
def part(name: str, pan: float = 0.0) -> Solid:
    """One of the new parts where it sits in the staff."""
    if pan:
        return asm.turned(part(name), pan)
    t, lift = math.radians(SECOND.tilt), asm.dims()["tilt_z"]
    c, s = math.cos(t), math.sin(t)
    mid = 0.5 * (SECOND.inner + SECOND.outer)
    long, wide, more = 0.5 * SECOND.length, SECOND.half, SECOND.plate
    if name == "pads":  # from the plate to the underside of the yoke's disc
        low, high = lift + 59.0, lift + _disc()
        return box((13.5, 5.0, low), (20.0, 12.0, high)) | box((13.5, -12.0, low), (20.0, -5.0, high))
    x, y = long + more, wide + more
    solid = (box((-long, -wide, 0.0), (long, wide, GLASS_T)) if name == "glass" else
             prism(((-x, -y), (x - CUT, -y), (x, CUT - y), (x, y - CUT), (x - CUT, y), (-x, y)),
                   GLASS_T, GLASS_T + PLATE_T))
    # The face is the underside. Out from the staff it slopes down.
    return solid.transform(((c, 0.0, s, mid), (0.0, 1.0, 0.0, 0.0), (-s, 0.0, c, SECOND.height(mid) + lift)))


def _disc() -> float:
    """Underside of the yoke's disc, above the tilt axis."""
    return asm.dims()["oc_rotor"] - 4.5


# --- fit --------------------------------------------------------------------------------------------------

TURNS_WITH_IT = ("trunnion_pin", "trunnion_bearing", "tilt_motor")
CABLES = ("crown_cable_fin", "crown_films")  # in one place only, at the back, like the lug under the hub
STILL = ("crown_hub", "crown_fins", *CABLES, "crown_neck", "crown_lid", "crown_deck", "pan_motor", "top_bearing",
         "beam_camera")


def _pans(item: str) -> tuple[float, ...]:
    """Turns of the yoke to try against a part that stands still."""
    return tuple(p + 180.0 for p in crown.PANS) if item in CABLES else crown.PANS


def jobs() -> list[tuple]:
    """Every pair worth testing, as ``(new part, old one, el, pan)``."""
    out = [(p, i, None, 0.0) for p in PARTS for i in ("yoke", *TURNS_WITH_IT)]
    out += [(p, i, el, 0.0) for p in PARTS for i in asm.CROWN_TILT for el in TILTS]
    out += [(p, i, None, pan) for p in PARTS for i in STILL for pan in (HUB_PANS if i == "crown_hub" else _pans(i))]
    # The mirror beyond its old stops, against everything round it.
    ends = (SECOND.low, SECOND.top)
    out += [("yoke", i, el, 0.0) for i in asm.CROWN_TILT for el in ends]
    out += [(i, j, el, pan) for i in asm.CROWN_TILT for j in STILL for el in ends for pan in _pans(j)[::3]]
    return out


def clash(job: tuple) -> tuple:
    """The job with the volume, in mm3, that its two items share."""
    a, b, el, pan = job
    first = yoke() if a == "yoke" else part(a, pan) if a in PARTS else crown.place(a, el, pan)
    return (*job, asm.overlap(first, yoke() if b == "yoke" else crown.place(b, el)))


def room() -> dict[str, float]:
    """Millimetres of air: to the fins, between the glass and the mirror as it tips, and from its tray to the fins."""
    def reach(solids: Iterable[Solid]) -> float:
        return max(math.hypot(v[0], v[1]) for s in solids for f in s.facets for v in f.verts)

    lift, t = asm.dims()["tilt_z"], math.radians(SECOND.tilt)
    far = range(int(SECOND.low), int(SECOND.top) + 1, 5)
    # How high the tipping parts come, measured square to the glass and only where the glass is.
    high = max(v[0] * math.sin(t) + (v[2] - lift) * math.cos(t) for el in far for i in asm.CROWN_TILT
               for f in crown.place(i, float(el)).facets for v in f.verts if v[0] > SECOND.inner - SECOND.plate - 2.0)
    inner = asm.dims()["oc_fin_in"]
    return {"fins": inner - reach(part(p) for p in PARTS), "mirror": SECOND.gap - high,
            "tray": inner - reach(crown.place(i, float(el)) for i in asm.CROWN_TILT for el in far)}


def grip(el: float) -> float:
    """How much of the mirror's lug is inside a hard stop, mm3. None at all while it is free."""
    return asm.overlap(crown.place("crown_tray", el), yoke())


# --- light ----------------------------------------------------------------------------------------------------

@lru_cache(maxsize=64)
def _tree(name: str, pan: float) -> tuple:
    return crown._boxed([(name, f.verts[0], f.verts[i], f.verts[i + 1])
                         for f in part(name, pan).facets for i in range(1, len(f.verts) - 1)])


def beam(el: float, pan: float = 0.0, grid: tuple[int, int] = (16, 10)) -> dict:
    """What becomes of a raster sent over both mirrors, among the real parts. Shares of the whole picture.

    Three legs for each point: scanner to mirror, mirror to mirror, and down past neck and collar."""
    at = study.setting(GEN1, SECOND, pan, el)
    assert at.second is not None
    w, h = at.first.proj.width, at.first.proj.height
    legs, count = [], grid[0] * grid[1]
    for i in range(grid[0]):
        for j in range(grid[1]):
            u, v = (i + 0.5) * w / grid[0], (j + 0.5) * h / grid[1]
            one, two = at.first.trace(u, v), at.second.trace(u, v)
            if one is None or two is None or two[1][2] >= 0.0:
                continue
            a, b, c = (crown._raised(p) for p in (at.first.origin, one[0], two[0]))
            down = (c[2] - asm.dims()["collar_z"]) / -two[1][2]
            for p, way, long in ((a, unit(sub(b, a)), math.dist(a, b) - 0.6), (b, one[1], math.dist(b, c) - 0.6),
                                 (c, two[1], down)):
                legs.append((tuple(p[k] + 0.3 * way[k] for k in range(3)), way, long - 0.3))
    items = crown.LIT + COLLAR_FOOT
    hits = crown._hits(legs, el, pan, items)
    mine = [_tree(p, pan) for p in ("plate", "pads")]
    hits = [x or ("plate" if any(crown._met(t, leg) for t in mine) else None) for x, leg in zip(hits, legs)]
    blocked: dict[str, float] = {}
    clean = 0
    for k in range(0, len(hits), 3):
        cause = next((c for c in hits[k:k + 3] if c), None)
        if cause:
            blocked[cause] = blocked.get(cause, 0.0) + 1.0 / count
        else:
            clean += 1
    return {"el": el, "pan": pan, "clean": clean / count, "blocked": blocked}


def below_the_crown() -> list[tuple[str, float, float]]:
    """Everything on the staff below the camera collar's top, as (item, height above the floor, radius), in mm.

    Every corner of every mesh that stands out past the bare shaft."""
    shaft = 0.5 * asm.dims()["tube_od"] + 0.1
    return [(i, v[2], math.hypot(v[0], v[1])) for i in asm.legless("built") if i not in crown.NEAR
            and i not in asm.CROWN_TILT + asm.CROWN_PAN for f in asm.place(i, None, "built").facets for v in f.verts
            if math.hypot(v[0], v[1]) > shaft and v[2] < asm.dims()["ring_z"]]


# --- weight ---------------------------------------------------------------------------------------------------

def added() -> dict[str, float]:
    """Grams of the new parts, and what they do to the balance of everything that turns."""
    was = crown.turning()
    grams = moment = spin = 0.0
    for name in PARTS:
        mesh = part(name).mesh()
        g = mesh.volume() * (GLASS if name == "glass" else NYLON)
        grams, moment = grams + g, moment + g * mesh.centroid()[0]
        spin += g * crown._about_z(mesh) / mesh.volume()
    before = was["grams"] * was["off_mm"]
    return {"glass_g": part("glass").volume() * GLASS, "grams": grams, "kg_m2": spin * 1e-9,
            # Worst case: both weights on the same side. Newton millimetres with the staff leaning 30 degrees.
            "lean_mNm_was": before * 9.81e-3 * 0.5, "lean_mNm": (before + moment) * 9.81e-3 * 0.5,
            "counterweight_g": moment / 20.0}
