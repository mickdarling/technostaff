"""G1 v1.5-H: the heavy staff comes apart below the grip, and its USB-C lead lives inside the shaft.

    python3 -m cad.center_spool            # build the parts into cad/spool/, check and weigh them, write the results
    python3 -m cad.center_spool --check    # only check the parts that are there

A cold fit study. Shapes are in ``cad/scad/center_spool.scad``; the cable's way through them is worked out here, as a
line with a thickness. Three wheels ride on a carriage that two springs pull down the shaft, two more stand still at
the top. Six lengths of cable lie between them, so one millimetre of the carriage is six of the cable. Nothing here
talks to hardware. Masses in kg, forces in N, lengths in mm unless a name says otherwise. See docs/CENTER_SPOOL.md.
"""

from __future__ import annotations

import json
import math
import sys
from concurrent.futures import ProcessPoolExecutor
from functools import lru_cache
from itertools import combinations
from pathlib import Path

from sim import legs

from . import assembly as asm
from . import tether, tripod
from .kernel import CadError, Facet, Solid, read_stl, write_stl
from .scad import Program

VERSION = "G1 v1.5-H"
ROOT = Path(__file__).resolve().parent.parent
RESULTS = ROOT / "docs/figures/g1-v1.5-h.json"
FOLDER = ROOT / "cad/spool"
OPTIONS = {"v13": 1, "crown": 1, "spine": 1}
G = 9.81


@lru_cache(None)
def program() -> Program:
    return Program(ROOT / "cad/scad/center_spool.scad", OPTIONS)


S = program().values()
LOW, HIGH = S["cs_low_z"]
TRAVEL = HIGH - LOW
OPEN = S["cs_lock_turn"]
CLEAR = S["cs_bell_top"] - S["cs_split"]  # the handheld unit has to rise this far before it can move sideways

CARTRIDGE = ("spool_foot", "spool_head", "spool_rods", "spool_springs", "spool_carriage", "spool_low_wheels",
             "spool_low_bearings", "spool_high_wheels", "spool_high_bearings")
RISES = ("spool_carriage", "spool_low_wheels", "spool_low_bearings")
BASE = ("spool_base_tube", "spool_tenon", "spool_bell", "spool_collars", "spool_blades", "side_saddle", "side_key",
        *CARTRIDGE)
HAND = ("spool_head_tube", "spool_socket", "spool_lock", "spool_catch", "spool_plug", "spool_board")
# What the earlier staff has in the same place, and what of it is near enough to touch.
NEAR_BASE = ("heat_pipes", "compute_sled", "supply_and_fan")
NEAR_HAND = ("stop_button",)
# The legs of v1.3-H end just below the key and the lower blades when they are folded.
LEGS = ("tripod_legs", "tripod_feet", "tripod_rest", "tripod_sleeve")
NEAR_LEGS = ("side_saddle", "side_key", "spool_blades", "spool_collars", "spool_base_tube")


# --- places -----------------------------------------------------------------------------------------------------------

def build(item: str) -> dict:
    """Write one item's mesh, in its place on the staff. Returns the box round it and its volume."""
    mesh = (_staff() if item in NEAR_BASE + NEAR_HAND else program()).solid(f"at_{item}").mesh()
    if wrong := mesh.problems():
        raise CadError(f"{item}: " + "; ".join(wrong))
    write_stl(FOLDER / f"{item}.stl", mesh, item)
    return {"lo": [round(v, 1) for v in mesh.lo], "hi": [round(v, 1) for v in mesh.hi],
            "cm3": round(mesh.volume() / 1000, 2), "bodies": mesh.shells()}


@lru_cache(None)
def _staff() -> Program:
    return Program(ROOT / "cad/scad/assembly.scad", OPTIONS)


@lru_cache(None)
def kept(item: str):
    """The mesh of an item as it was built."""
    return read_stl(FOLDER / f"{item}.stl")


@lru_cache(None)
def _still(item: str) -> Solid:
    mesh = kept(item)
    return Solid(Facet([mesh.points[i] for i in t]) for t in mesh.triangles)


@lru_cache(maxsize=256)
def place(item: str, go: float = 0.0, lift: float = 0.0, turn: float = 0.0) -> Solid:
    """One item where it sits. ``go``: the carriage above its lowest place. ``lift``: the handheld unit above its
    seat. ``turn``: the lock ring, in degrees from locked."""
    if item == "spool_springs":
        return program().solid("at_spool_springs", go=go)
    if item in LEGS:
        return tripod.place(item.removeprefix("tripod_"), 0.0)  # folded
    solid = _still(item)
    if item == "spool_lock" and turn:
        solid = asm.turned(solid, turn)
    z = go if item in RISES else lift if item in HAND + NEAR_HAND else 0.0
    return solid.transform(((1, 0, 0, 0), (0, 1, 0, 0), (0, 0, 1, z))) if z else solid


# --- the cable's way --------------------------------------------------------------------------------------------------

Point = tuple[float, float, float]


def _add(p, q, k=1.0) -> Point:
    return p[0] + k * q[0], p[1] + k * q[1], p[2] + k * q[2]


def _unit(p, q) -> Point:
    n = math.dist(p, q)
    return (q[0] - p[0]) / n, (q[1] - p[1]) / n, (q[2] - p[2]) / n


def rounded(corners: list[tuple[Point, float]], step: float = 4.0) -> list[Point]:
    """A line through corners, each rounded to a radius. The first and the last are its ends."""
    out = [corners[0][0]]
    for (p, _), (c, r), (q, _) in zip(corners, corners[1:], corners[2:]):
        a, b = _unit(c, p), _unit(c, q)
        bend = math.pi - math.acos(max(-1.0, min(1.0, sum(x * y for x, y in zip(a, b)))))
        if bend < 1e-6:
            out.append(c)
            continue
        back = r * math.tan(bend / 2)
        if back > 0.999 * min(math.dist(p, c), math.dist(c, q)):
            raise ValueError("no room for this bend")
        start, middle = _add(c, a, back), _unit((0, 0, 0), _add(a, b))
        centre = _add(c, middle, r / math.cos(bend / 2))
        u = _unit(centre, start)
        v = _unit((0, 0, 0), _add(_unit(centre, _add(c, b, back)), u, -math.cos(bend)))
        n = max(2, math.ceil(r * bend / step))
        out += [_add(_add(centre, u, r * math.cos(bend * k / n)), v, r * math.sin(bend * k / n)) for k in range(n + 1)]
    return [*out, corners[-1][0]]


def half_turn(x: float, z: float, over: bool, n: int = 16) -> list[Point]:
    """Over a wheel from +y to -y, or under one from -y to +y: always the same way round."""
    r, s = S["cs_r"], 1.0 if over else -1.0
    return [(x, s * r * math.cos(math.pi * k / n), z + s * r * math.sin(math.pi * k / n)) for k in range(n + 1)]


def inside(go: float = 0.0) -> list[Point]:
    """The middle of the cable, from the computer's end to the bell, with the unit in its seat."""
    low, high, (ux, uy) = LOW + go, S["cs_high_z"], S["cs_up"]
    first, r = S["cs_turn_x"], S["cs_r"]
    # Up the back of the shaft and sideways to the saddle. This length never moves.
    out = rounded([((ux, uy, 690.0), 0), ((ux, uy, high - 24), 25), ((first, r, high - 8), 25), ((first, r, high), 0)])
    out += half_turn(first, high, True)[1:]
    for k, x in enumerate(S["cs_low_x"]):
        out += half_turn(x, low, False)
        if k < len(S["cs_high_x"]):
            out += half_turn(S["cs_high_x"][k], high, True)
    shoe, (_, throat) = S["cs_shoe"], S["cs_throat"]
    out += rounded([(out[-1], 0), (tuple(shoe), S["cs_bell_r"] + S["cs_cable"] / 2),
                    ((0.0, 0.0, throat), S["cs_bell_low"][0] + S["cs_cable"] / 2),
                    ((0.0, 0.0, S["cs_bell_top"]), 0)])[1:]
    return out


def length(way: list[Point]) -> float:
    return sum(math.dist(p, q) for p, q in zip(way, way[1:]))


def payout(go: float = TRAVEL) -> float:
    """Cable that has left the staff with the carriage ``go`` above its lowest place."""
    return length(inside(0.0)) - length(inside(go))


def sags(span: float, rise: float, pull: float, heavy: float, n: int = 40) -> list[tuple[float, float]]:
    """A hanging cable from (0, 0) to (span, rise), in m, when its level pull is ``pull`` N and it weighs ``heavy``
    N per m: points along it."""
    a = pull / heavy
    b = 0.5 * span - a * math.asinh(rise / (2 * a * math.sinh(span / (2 * a))))
    return [(x, a * (math.cosh((x - b) / a) - math.cosh(b / a))) for x in (span * k / n for k in range(n + 1))]


# --- does it fit? -----------------------------------------------------------------------------------------------------

def jobs() -> list[tuple]:
    """Pairs that could touch, as (item, item, go, lift, turn), for the cable's travel, the lock and the lift."""
    out = [(a, b, go, 0.0, 0.0) for go in (0.0, TRAVEL / 2, TRAVEL)
           for a, b in combinations((*BASE, *NEAR_BASE), 2)
           if go == 0.0 or {a, b} & {*RISES, "spool_springs"}]
    out += [(a, b, 0.0, 0.0, 0.0) for a, b in combinations((*HAND, *NEAR_HAND), 2)]
    top = ("spool_tenon", "spool_bell", "spool_base_tube", "spool_blades", "spool_head")
    out += [("spool_lock", b, 0.0, 0.0, turn) for turn in (15.0, 30.0, 45.0, OPEN) for b in (*top, "spool_socket")]
    out += [(a, b, 0.0, lift, OPEN) for lift in (0.0, 2.0, 5.0, 10.0, 20.0, 35.0, 50.0, CLEAR)
            for a in (*HAND, *NEAR_HAND) for b in top]
    out += [(a, b, 0.0, 0.0, 0.0) for a in LEGS for b in NEAR_LEGS]
    return out


def _pair(job: tuple) -> tuple[Solid, Solid]:
    a, b, go, lift, turn = job
    p, q = (place(i, go if i in RISES + ("spool_springs",) else 0.0, lift if i in HAND + NEAR_HAND else 0.0,
                  turn if i == "spool_lock" else 0.0) for i in (a, b))
    return p, q


def may_meet(job: tuple) -> bool:
    """False if the boxes round the two items are apart, and then so are the items."""
    p, q = _pair(job)
    return all(p.hi[k] >= q.lo[k] and q.hi[k] >= p.lo[k] for k in range(3))


def clash(job: tuple) -> tuple:
    """The job with the volume, in mm3, that its two items share."""
    return (*job, round(asm.overlap(*_pair(job)), 3))


def _to_triangle(p, a, b, c) -> float:
    """Distance from a point to a triangle. (Ericson, Real-Time Collision Detection, 5.1.5)"""
    ab, ac, ap = ([y - x for x, y in zip(s, t)] for s, t in ((a, b), (a, c), (a, p)))

    def dot(u, v):
        return u[0] * v[0] + u[1] * v[1] + u[2] * v[2]

    d1, d2 = dot(ab, ap), dot(ac, ap)
    bp, cp = [y - x for x, y in zip(b, p)], [y - x for x, y in zip(c, p)]
    d3, d4, d5, d6 = dot(ab, bp), dot(ac, bp), dot(ab, cp), dot(ac, cp)
    if d1 <= 0 and d2 <= 0:
        near = a
    elif d3 >= 0 and d4 <= d3:
        near = b
    elif d6 >= 0 and d5 <= d6:
        near = c
    elif (vc := d1 * d4 - d3 * d2) <= 0 and d1 >= 0 and d3 <= 0:
        near = _add(a, ab, d1 / (d1 - d3))
    elif (vb := d5 * d2 - d1 * d6) <= 0 and d2 >= 0 and d6 <= 0:
        near = _add(a, ac, d2 / (d2 - d6))
    elif (va := d3 * d6 - d5 * d4) <= 0 and d4 - d3 >= 0 and d5 - d6 >= 0:
        near = _add(b, [y - x for x, y in zip(b, c)], (d4 - d3) / ((d4 - d3) + (d5 - d6)))
    else:
        k = 1.0 / (va + vb + vc)
        near = _add(_add(a, ab, vb * k), ac, vc * k)
    return math.dist(p, near)


GUIDES = ("spool_low_wheels", "spool_high_wheels", "spool_head", "spool_bell")  # the cable lies on these


def cable_gap(item: str, go: float, far: float = 4.0) -> float:
    """Least distance, in mm, between the cable's skin and a part. ``far`` if it is more than that. On what guides the
    cable it is about zero, and may be a little less: its wheels have flat facets here."""
    mesh, up = (place(item, go).mesh(), 0.0) if item == "spool_springs" else (kept(item), go if item in RISES else 0.0)
    shelves: dict[int, list] = {}
    for t in mesh.triangles:
        tri = [_add(mesh.points[i], (0.0, 0.0, up)) for i in t]
        xs, ys, zs = zip(*tri)
        box = min(xs), max(xs), min(ys), max(ys), min(zs), max(zs), tri
        for k in range(int((min(zs) - far - 2) // 10), int((max(zs) + far + 2) // 10) + 1):
            shelves.setdefault(k, []).append(box)
    half, way = S["cs_cable"] / 2, inside(go)
    spots = [_add(p, _unit(p, q), d) for p, q in zip(way, way[1:]) if math.dist(p, q) > 1e-6
             for d in (i * 5.0 for i in range(int(math.dist(p, q) // 5.0) + 1))]
    best = far + half
    for p in spots:
        x, y, z = p
        for x0, x1, y0, y1, z0, z1, tri in shelves.get(int(z // 10), ()):
            if x0 < x + best and x1 > x - best and y0 < y + best and y1 > y - best and z0 < z + best and z1 > z - best:
                best = min(best, _to_triangle(p, *tri))
    return round(best - half, 2)


def cable_to_itself(go: float) -> float:
    """Least gap between two lengths of the cable, skin to skin."""
    way = inside(go)
    fine, at = [], 0.0
    for p, q in zip(way, way[1:]):
        d = math.dist(p, q)
        n = max(1, math.ceil(d / 3.0))
        fine += [(at + d * k / n, _add(p, _add(q, p, -1.0), k / n)) for k in range(n)]
        at += d
    best = math.inf
    for i, (s, p) in enumerate(fine):
        for t, q in fine[i + 1:]:
            if t - s > 30.0 and abs(p[2] - q[2]) < 8.0:
                best = min(best, math.dist(p, q))
    return round(best - S["cs_cable"], 2)


# --- pull -------------------------------------------------------------------------------------------------------------

STEEL = 190e3  # N/mm2
RUB = 0.2  # cable over the bell's lip: a guess until measured
STIFF = 2.0  # N mm: how much harder the cable is to bend than it is to let straighten again. The unknown that decides


def spring_force() -> float:
    """One spring: the work to straighten a strip coiled to radius R is E b t^3 / 24 R^2 for each millimetre."""
    return STEEL * S["cs_coil"][1] * S["cs_tape"]**3 / (24 * 6.0**2)


def pulls(springs: int = 2, stiff: float = STIFF) -> dict[str, float]:
    """N at the bell. Every wheel that the cable runs over takes ``2 stiff / r`` from it, whichever way it runs."""
    lost, parts = 2 * stiff / S["cs_r"], 2 * len(S["cs_low_x"])
    drag = lost * parts * (parts - 1) / 2
    force, lip = springs * spring_force(), math.exp(RUB * math.pi / 2)
    out, back = (force + drag) / parts, (force - drag) / parts
    return {"springs_N": round(force, 1), "out_N": round(out, 2), "out_sideways_N": round(out * lip, 2),
            "back_N": round(back, 2)}


def stiffest(springs: int = 2, least: float = 0.5) -> float:
    """The stiffest cable, in N mm, that still goes back with ``least`` N."""
    parts = 2 * len(S["cs_low_x"])
    return round((springs * spring_force() - least * parts) / (parts * (parts - 1) / 2) * S["cs_r"] / 2, 2)


# --- weight -----------------------------------------------------------------------------------------------------------

ALU, ACETAL, STEEL_G, NYLON = 2.70, 1.41, 7.85, 1.06
MADE = {"spool_tenon": ALU, "spool_bell": ALU, "spool_head": ACETAL, "spool_foot": NYLON, "spool_rods": STEEL_G,
        "spool_carriage": ALU, "spool_low_wheels": ACETAL, "spool_high_wheels": ACETAL, "spool_low_bearings": STEEL_G,
        "spool_high_bearings": STEEL_G, "spool_socket": ALU, "spool_lock": ALU, "spool_catch": STEEL_G}
LEAD = 0.035  # kg per m: a guess for 4 mm
PLUG, HEAD_BOARDS, BASE_BOARD, FIXINGS = 0.015, 0.060, 0.025, 0.030  # kg, allowances: nothing of this is designed


@lru_cache(None)
def added() -> dict[str, dict[str, tuple[float, float]]]:
    """What this version adds: half -> part -> (kg, m above the tip), the unit in its seat and the cable stowed."""
    def one(item):
        mesh = kept(item)
        return 1e-6 * mesh.volume() * MADE[item], 1e-3 * mesh.centroid()[2]

    base = {i: one(i) for i in MADE if i in BASE}
    hand = {i: one(i) for i in MADE if i in HAND}
    strip = 2 * S["cs_coil"][1] * S["cs_tape"] * (TRAVEL + 70) * STEEL_G * 1e-6
    way = inside(0.0)
    cord = LEAD * length(way) * 1e-3
    base |= {"springs": (strip, 1e-3 * S["cs_coil"][3]), "cable": (cord, 1e-3 * sum(p[2] for p in way) / len(way)),
             "board at the computer": (BASE_BOARD, 0.68)}
    hand |= {"plug": (PLUG, 1.16), "electronics": (HEAD_BOARDS, 1.21), "screws and glue": (FIXINGS, 1.08)}
    return {"base": base, "hand": hand}


def _sum(parts) -> tuple[float, float]:
    kg = sum(m for m, _ in parts)
    return kg, sum(m * z for m, z in parts) / kg


@lru_cache(None)
def masses() -> dict[str, tuple[float, float]]:
    """(kg, m above the tip) of both halves, the cable stowed in the base and the legs out.

    The staff of v1.3-H with its tripod as drawn is shared out as in ``cad.tether``. Carbon goes with the length of each
    half, and the lower collar and the key are where they are now."""
    upper = dict(tether.upper_parts())
    start, end = S["tube_z"], S["tube_top_z"]
    per_mm = upper["upper tube"][0] / (end - 1000 * tether.SPLIT)
    card = json.loads((ROOT / "docs/figures/g1-v1.3.json").read_text())["loads"]
    delta = card["changes_g"]["grip C vs B"] / 1000
    whole = [(card["L"]["kg"], card["L"]["balance_m"]), (delta, 1.18), (tether.TRIPOD_KG, tether.OPEN_CG)]
    left = [*whole, *((-m, z) for m, z in upper.values())]
    left.append((-per_mm * (1000 * tether.SPLIT - S["cs_low_end"]), 1e-3 * (1000 * tether.SPLIT + S["cs_low_end"]) / 2))
    upper["upper tube"] = per_mm * (end - S["cs_high_start"]), 1e-3 * (end + S["cs_high_start"]) / 2
    parts = tether.weights.to_build()
    row = 0.5 * 1e-3 * sum(card["changes_g"][f"{n} fitted"] for n in ("spine_blade", "thermal_spine_collar"))
    left += [(row, 1e-3 * (S["cs_rows"][0] - S["sp_z"][0])), (-row, 0.0)]  # the same weight, higher
    key = parts["key_switch"][0]
    left += [(key, 1e-3 * (S["cs_key_z"] - S["sp_key_z"])), (-key, 0.0)]
    assert start < S["cs_rows"][0]
    more = added()
    return {"hand": _sum([*upper.values(), *more["hand"].values()]), "base": _sum([*left, *more["base"].values()])}


def states() -> dict:
    """Both halves together, and apart with all of the cable out and half its weight on the hand."""
    m = masses()
    (hand, hz), (base, bz) = m["hand"], m["base"]
    out = LEAD * payout() * 1e-3
    held, hook = hand + out / 2, S["gr_z"] / 1000
    total, high = _sum([(hand, hz), (base, bz)])
    grip = (hand * hz + out / 2 * S["cs_split"] / 1000) / held
    new = {half: {k: round(1000 * v, 1) for k, (v, _) in parts.items()} for half, parts in added().items()}
    return {"together_kg": round(total, 2), "together_balance_m": round(high, 3),
            "hand_kg": round(held, 2), "hand_N": round(G * held, 1), "hand_above_hook_mm": round(1000 * (grip - hook)),
            "base_kg": round(base - out, 2), "base_balance_m": round(bz, 3),
            "added_g": {half: round(sum(parts.values())) for half, parts in new.items()}, "parts_g": new}


def tips(height: float, base: tuple[float, float], slope: float) -> float:
    """N, level, at ``height`` m above the tip, that tip the base over the line between two feet."""
    edge, tilt = legs.Stance(3, 0.50).edge, math.radians(slope)
    kg, z = base
    lever = edge * math.cos(tilt) - (z + legs.LIFT) * math.sin(tilt)
    return round(kg * G * lever / ((height + legs.LIFT) * math.cos(tilt) + edge * math.sin(tilt)), 1)


SLACK = 0.20  # m, kept back so that a hand can move at the end of its reach


def reach(hook: float) -> dict[str, float]:
    """How far the handheld unit gets from the staff's axis, its hook ``hook`` m above the floor. All in m."""
    inside_unit = (S["cs_plug_z"] - S["cs_split"]) * 1e-3  # from its open end up to the plug
    seated = (S["cs_plug_z"] - S["cs_bell_top"]) * 1e-3
    free = payout() * 1e-3 + seated - inside_unit
    rise = hook - (S["gr_z"] - S["cs_split"]) * 1e-3 - (S["cs_bell_top"] * 1e-3 + legs.LIFT)
    return {"free_m": round(free, 2), "level_m": round(math.sqrt((free - SLACK)**2 - rise**2), 2)}


# --- all of it --------------------------------------------------------------------------------------------------------

def level_moment() -> float:
    """N m in the joint when the staff is held level by the grip alone, its legs folded: the base hangs from it."""
    kg, z = masses()["base"]
    z += tether.TRIPOD_KG * (tripod.model.CHOSEN.centre[0] - tether.OPEN_CG) / kg
    return kg * G * (S["cs_split"] / 1000 - z)


def joint_strength(moment: float = 40.0) -> dict[str, float]:
    """Nominal stresses when ``moment`` N m bends the seated joint, about twice ``level_moment``."""
    r, hole, long = S["cs_tenon"], S["cs_bore"], S["cs_throat"][1] - S["cs_split"]
    section = math.pi * (r**4 - hole**4) / (4 * r)
    side = 1000 * moment / (2 * long / 3)  # N on each end of the tenon
    return {"moment_Nm": moment, "level_Nm": round(level_moment(), 1),
            "tenon_MPa": round(1000 * moment / section, 1), "side_N": round(side),
            "bearing_MPa": round(side / (2 * r * long / 2), 2)}


def fits(pool) -> dict:
    every = jobs()
    near = [j for j in every if may_meet(j)]
    worst = max(pool.map(clash, near, chunksize=2), key=lambda j: j[-1])
    gaps: dict[str, float] = {}
    ways = [(i, go) for go in (0.0, TRAVEL / 2, TRAVEL)
            for i in (*CARTRIDGE, "spool_bell", "spool_tenon", "spool_collars", "side_key", "heat_pipes")]
    for (item, _), gap in zip(ways, pool.map(cable_gap, *zip(*ways))):
        gaps[item] = min(gap, gaps.get(item, math.inf))
    own = list(pool.map(cable_to_itself, (0.0, TRAVEL / 2, TRAVEL)))
    locked, open_ = (asm.overlap(place("spool_lock", 0.0, 1.0, turn), place("spool_tenon")) for turn in (0.0, OPEN))
    return {"pairs": len(every), "near": len(near), "worst_mm3": worst[-1], "worst_pair": worst[:2],
            "cable_gap_mm": gaps, "cable_to_itself_mm": min(own),
            "locked_1mm_mm3": round(locked, 1), "open_1mm_mm3": round(open_, 1),
            "turned_120_mm3": round(asm.overlap(asm.turned(place("spool_socket"), 120), place("spool_tenon")), 1)}


def report(pool) -> dict:
    fit = fits(pool)
    m, pull = masses(), pulls()
    base = m["base"][0] - LEAD * payout() * 1e-3, m["base"][1]
    return {"version": VERSION,
            "cable": {"across_mm": S["cs_cable"], "bend_mm": S["cs_r"], "travel_mm": TRAVEL,
                      "payout_mm": round(payout()),
                      "whole_mm": round(length(inside(0.0)) + S["cs_plug_z"] - S["cs_bell_top"]),
                      "wheels": len(S["cs_low_x"]) + len(S["cs_high_x"])},
            "pull": pull | {"one_spring": pulls(1), "stiffest_Nmm": stiffest(), "stiff_Nmm": STIFF},
            "reach": {str(h): reach(h) for h in (0.9, 1.2, 1.5)},
            "tips_N": {str(s): tips(S["cs_bell_top"] / 1000, base, s) for s in (0.0, 3.0)},
            "lift_mm": CLEAR, "turn_deg": OPEN, "masses": states(), "joint": joint_strength(), "fit": fit}


def main(argv: list[str]) -> int:
    FOLDER.mkdir(exist_ok=True)
    with ProcessPoolExecutor(max_workers=8) as pool:
        if "--check" not in argv:
            items = [i for i in (*BASE, *HAND, *NEAR_BASE, *NEAR_HAND) if i != "spool_springs"]
            for item, got in zip(items, pool.map(build, items)):
                print(item, got)
        RESULTS.write_text(json.dumps(report(pool), indent=2) + "\n")
    print(f"wrote {RESULTS}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main(sys.argv[1:]))
