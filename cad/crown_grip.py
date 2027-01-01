"""How firmly do plastic ears hold the open crown's fins, and what does that do to the deck?

    python3 -m cad.crown_grip      # needs numpy; seconds, or a few minutes if neck or hub have changed

``sim.open_crown.Frame`` takes both ends of a fin as rigid. Here neck and hub are cut into small cubes and solved for
how much they give where the screws hold each fin. Four beams and a rigid deck are then put on them, and the
lowest notes of the whole are found. The results are kept in ``crown_grip.json``, so nothing else needs numpy. How neck
and hub give is kept there too, so new fins need no new solution. A run that was stopped goes on where it was.

Units: newtons, millimetres, kilograms. Each fin has its own axes: x away from the staff, y across the sheet, z up.
"""

from __future__ import annotations

import hashlib
import json
import math
from concurrent.futures import ProcessPoolExecutor
from dataclasses import replace
from functools import lru_cache
from pathlib import Path

from sim.open_crown import DECK, GEN1, SENSORS, STRAIGHT, Crown, Fin, post

from . import assembly as asm
from .parts import solid, values

RESULTS = Path(__file__).with_name("crown_grip.json")
STEPS = Path(__file__).resolve().parents[1] / "out" / "crown_grip"  # finished solutions of a run; not kept
# Part, and size of its cubes in mm. In cubes of 1 mm the same neck gave 33.1 and 28.4 Hz, against 32.9 and 27.9 in
# these: no reason to do eight times the work. The hub's floor is only 3 mm thick and needs the finer ones.
SOLVED = (("neck", 2.0), ("hub", 1.0))
NYLON, METAL = 1700.0, 69e3  # stiffness: sintered PA12, by estimate, and aluminium
POISSON = 0.4
LEAN = 12.0  # degrees: the interlock switches the laser off beyond that
PATCH = 5.0  # mm round a screw's axis in which a fin's foot or tab is taken as held
# Middle of everything the fins carry, mm above the tilt axis, by the drawing. In the order of DECK, then the sensors.
HEIGHTS = (105.0, 80.0, 68.0, 0.0, 30.0, 5.0, 100.0, 60.0, 130.0)


def _np():
    import numpy
    return numpy


# --- a part as cubes ------------------------------------------------------------------------------------------

def cubes(name: str, size: float):
    """The part, turned so that its fins lie along x and y: which cubes are full, and where the first one starts."""
    np = _np()
    mesh = solid(name).mesh()
    p = np.array(mesh.points, float)
    c = math.sqrt(0.5)
    p = np.column_stack([c * (p[:, 0] + p[:, 1]), c * (p[:, 1] - p[:, 0]), p[:, 2]])
    # Faces of cubes lie at y = -1 and +1, where the sheet touches the ears.
    low = np.array([size * math.floor((v + 1.0) / size) - 1.0 - size for v in p.min(0)[:2]]
                   + [size * math.floor(p[:, 2].min() / size) - size])
    count = np.ceil((p.max(0) - low) / size).astype(int) + 1
    at = [low[k] + size * (np.arange(count[k]) + 0.5) for k in range(3)]
    columns, heights = [], []
    for a, b, d in p[np.array(mesh.triangles)]:
        area = (b[0] - a[0]) * (d[1] - a[1]) - (b[1] - a[1]) * (d[0] - a[0])
        if abs(area) < 1e-9:
            continue
        lo, hi = np.minimum(np.minimum(a, b), d), np.maximum(np.maximum(a, b), d)
        i = np.arange(*np.searchsorted(at[0], (lo[0] - 1e-3, hi[0] + 1e-3)))
        j = np.arange(*np.searchsorted(at[1], (lo[1] - 1e-3, hi[1] + 1e-3)))
        if not len(i) or not len(j):
            continue
        x, y = at[0][i][:, None] + 1.3e-4, at[1][j][None, :] + 0.7e-4  # never exactly on an edge
        u = ((x - a[0]) * (d[1] - a[1]) - (y - a[1]) * (d[0] - a[0])) / area
        v = ((b[0] - a[0]) * (y - a[1]) - (b[1] - a[1]) * (x - a[0])) / area
        hit = (u >= 0) & (v >= 0) & (u + v <= 1)
        columns.append((i[:, None] * count[1] + j[None, :])[hit])
        heights.append((a[2] + u * (b[2] - a[2]) + v * (d[2] - a[2]))[hit])
    column, height = np.concatenate(columns), np.concatenate(heights)
    order = np.lexsort((height, column))
    column, height = column[order], height[order]
    if len(column) % 2 or (column[::2] != column[1::2]).any():
        raise ValueError(f"{name}: a line through it goes in and does not come out")
    full = np.zeros(count, bool)
    for k, bottom, top in zip(column[::2], height[::2], height[1::2]):
        first, last = np.searchsorted(at[2], (bottom, top))
        full[k // count[1], k % count[1], first:last] = True
    return full, low


def brick():
    """Stiffness of one cube of side 1 and stiffness 1, eight corners. Extra bending shapes inside keep it from
    being too stiff in thin walls (Wilson's incompatible modes)."""
    np = _np()
    corner = np.array([(i, j, k) for i in (-1, 1) for j in (-1, 1) for k in (-1, 1)], float)
    e = 1.0 / ((1 + POISSON) * (1 - 2 * POISSON))
    law = np.zeros((6, 6))
    law[:3, :3] = e * POISSON
    law[range(3), range(3)] = e * (1 - POISSON)
    law[range(3, 6), range(3, 6)] = 0.5 / (1 + POISSON)
    whole = np.zeros((33, 33))
    g = 1.0 / math.sqrt(3.0)
    for q in ((a, b, c) for a in (-g, g) for b in (-g, g) for c in (-g, g)):
        q = np.array(q)
        slope = [0.125 * corner[n] * np.array([np.prod(1 + corner[n][[b, c]] * q[[b, c]])
                                               for b, c in ((1, 2), (0, 2), (0, 1))]) for n in range(8)]
        slope += [-2.0 * q[k] * np.eye(3)[k] for k in range(3)]
        b = np.zeros((6, 33))
        for n, (x, y, z) in enumerate(2.0 * np.array(slope)):  # the cube is 1 wide, its own coordinates run -1 to 1
            b[:, 3 * n:3 * n + 3] = [[x, 0, 0], [0, y, 0], [0, 0, z], [y, x, 0], [0, z, y], [z, 0, x]]
        whole += 0.125 * b.T @ law @ b
    inner = np.linalg.solve(whole[24:, 24:], whole[24:, :24])
    return whole[:24, :24] - whole[:24, 24:] @ inner


class Block:
    """A part made of cubes, held at some of its corners."""

    def __init__(self, full, low, size: float, held):
        np = _np()
        shape = np.array(full.shape) + 1
        i, j, k = np.nonzero(full)
        steps = [(a, b, c) for a in (0, 1) for b in (0, 1) for c in (0, 1)]
        ids = np.stack([((i + a) * shape[1] + j + b) * shape[2] + k + c for a, b, c in steps], 1)
        used, corners = np.unique(ids, return_inverse=True)
        self.spots = np.column_stack(np.unravel_index(used, shape)) * size + np.asarray(low)
        self.spread = (3 * corners.reshape(ids.shape)[:, :, None] + np.arange(3)).reshape(len(ids), 24)
        self.one = size * brick()
        self.free = np.repeat(~held(self.spots), 3)
        self.count = 3 * len(used)
        self.diagonal = np.bincount(self.spread.ravel(), np.tile(np.diag(self.one), len(ids)), self.count)
        self._lump(8.0 * size)

    def _lump(self, wide: float) -> None:
        """A coarse copy of the part: lumps that each move and turn as one. Solved directly, it carries the long
        bends that would otherwise take the solver thousands of steps."""
        np = _np()
        cell = np.floor((self.spots - self.spots.min(0)) / wide + 0.01).astype(int)
        _, lump = np.unique(cell, axis=0, return_inverse=True)
        lump = lump.ravel()
        n = lump.max() + 1
        size = np.bincount(lump)
        centre = np.stack([np.bincount(lump, self.spots[:, k]) / size for k in range(3)], 1)[lump]
        self.ride = rigid(self.spots, centre).reshape(-1, 3, 6) * self.free.reshape(-1, 3, 1)
        self.into = (6 * lump[:, None] + np.arange(6)).ravel()
        self.lumps = 6 * n
        corners = self.spread[:, ::3] // 3
        whole = np.zeros(self.lumps**2)
        for a in range(8):
            left = np.einsum("eki,kl->eil", self.ride[corners[:, a]], self.one[3 * a:3 * a + 3])
            for b in range(8):
                part = left[:, :, 3 * b:3 * b + 3] @ self.ride[corners[:, b]]
                at = ((6 * lump[corners[:, a]])[:, None, None] + np.arange(6)[None, :, None]) * self.lumps \
                    + (6 * lump[corners[:, b]])[:, None, None] + np.arange(6)[None, None, :]
                whole += np.bincount(at.ravel(), part.ravel(), self.lumps**2)
        whole = whole.reshape(self.lumps, self.lumps)
        whole[range(self.lumps), range(self.lumps)] += 1e-9 * np.trace(whole) / self.lumps  # lumps that are held
        self.coarse = np.linalg.inv(whole)

    def _guess(self, r):
        """Roughly the movement that belongs to a force: each corner alone, plus the lumps."""
        np = _np()
        pull = np.bincount(self.into, np.einsum("nki,nk->ni", self.ride, r.reshape(-1, 3)).ravel(), self.lumps)
        ride = (self.coarse @ pull)[self.into].reshape(-1, 6)
        return r / self.diagonal + np.einsum("nki,ni->nk", self.ride, ride).ravel()

    def push(self, moved):
        """Forces at the corners for given movements."""
        return _np().bincount(self.spread.ravel(), (moved[self.spread] @ self.one).ravel(), self.count) * self.free

    def solve(self, force, near: float = 1e-5):
        """Movements under a force, for a material of stiffness 1. Conjugate gradients."""
        np = _np()
        force = force * self.free
        x, r = np.zeros(self.count), force.copy()
        z = self._guess(r)
        p, rz, goal = z.copy(), r @ z, near * np.linalg.norm(force)
        for self.steps in range(1, 20000):
            ap = self.push(p)
            step = rz / (p @ ap)
            x += step * p
            r -= step * ap
            if np.linalg.norm(r) < goal:
                return x
            z = self._guess(r)
            rz, old = r @ z, rz
            p = z + rz / old * p
        raise ArithmeticError("no solution")


# --- where the fins are held ----------------------------------------------------------------------------------

def rigid(spots, about):
    """3n x 6: how far each spot moves when all of them move and turn as one about a point, or each about its own."""
    np = _np()
    x, y, z = (np.asarray(spots) - np.asarray(about)).T
    o, e = np.zeros_like(x), np.ones_like(x)
    rows = [[e, o, o, o, z, -y], [o, e, o, -z, o, x], [o, o, e, y, -x, o]]
    return np.array([[c for c in r] for r in rows]).transpose(2, 0, 1).reshape(-1, 6)


def quarter(turns: int):
    """6 x 6: a fin's own axes to those of the part."""
    np = _np()
    c, s = ((1, 0), (0, 1), (-1, 0), (0, -1))[turns % 4]
    one = np.array([[c, -s, 0], [s, c, 0], [0, 0, 1.0]])
    return np.block([[one, np.zeros((3, 3))], [np.zeros((3, 3)), one]])


def neck_grip() -> dict:
    v = values("crown_neck")
    x = v.outer + 5.5
    at = [(x, -1.0, v.foot + z) for z in v.fin_screws] + [(x, 1.0, v.foot + z) for z in v.fin_screws[:2]]
    end = 0.5 * (v.oc_fin_in + 0.5 * v.oc_across), 0.0, v.foot + v.tall_ear
    return {"name": "crown_neck", "screws": at, "end": end, "held": lambda s: s[:, 2] < 0.1}


def hub_grip() -> dict:
    """Held at its four screws into the deck, which counts as rigid. The fin's shoulders do not count."""
    np = _np()
    v = values("crown_hub")
    c = v.screw_r * math.sqrt(0.5)

    def held(s):
        away = np.min([np.hypot(s[:, 0] - a * c, s[:, 1] - b * c) for a in (-1, 1) for b in (-1, 1)], axis=0)
        return (s[:, 2] > v.oc_hub_h - 0.1) & (away < PATCH)

    return {"name": "crown_hub", "screws": [(v.tab_x, -1.0, v.tab_hole)], "end": (v.tab_x, 0.0, 0.0), "held": held}


GRIPS = {"neck": neck_grip, "hub": hub_grip}


def shape(which: str) -> str:
    """A short word that changes when the part does."""
    return hashlib.sha256((RESULTS.parent / "stl" / f"crown_{which}.stl").read_bytes()).hexdigest()[:16]


@lru_cache(maxsize=1)
def _ready(which: str, size: float) -> tuple:
    """The part as cubes, and for each of its four fins the corners that hold it."""
    np = _np()
    grip = GRIPS[which]()
    full, low = cubes(grip["name"], size)
    block = Block(full, low, size, grip["held"])
    fits = []
    for turns in range(4):
        own = block.spots @ quarter(turns)[:3, :3]  # in the fin's own axes
        near = np.zeros(len(own), bool)
        for sx, sy, sz in grip["screws"]:
            near |= (abs(own[:, 1] - sy) < 0.01) & (np.hypot(own[:, 0] - sx, own[:, 2] - sz) < PATCH + 0.01)
        fits.append((np.flatnonzero(near), np.linalg.pinv(rigid(own[near], grip["end"]))))
    return block, fits


def pushed(job: tuple[str, float, int]) -> list[float]:
    """24 numbers: how all four ends move, each in its fin's own axes, when the first is pushed or turned in one way.
    For a stiffness of 1."""
    which, size, way = job
    done = STEPS / f"{which}_{shape(which)}_{size:g}mm_{way}.json"
    if done.exists():
        return json.loads(done.read_text(encoding="utf-8"))
    np = _np()
    block, fits = _ready(which, size)
    spots, fit = fits[0]
    force = np.zeros(block.count)
    np.add.at(force, (3 * spots[:, None] + np.arange(3)).ravel(), fit[way])
    moved = block.solve(force).reshape(-1, 3)
    out = [float(f"{x:.9g}") for turns, (spots, fit) in enumerate(fits)
           for x in fit @ (moved[spots] @ quarter(turns)[:3, :3]).ravel()]
    print(f"{which}, cubes of {size:g} mm, way {way + 1} of 6: {block.steps} steps", flush=True)
    STEPS.mkdir(parents=True, exist_ok=True)
    done.write_text(json.dumps(out), encoding="utf-8")
    return out


def all_ends(columns: list[list[float]]):
    """24 x 24, from the six ways of one end. The part looks the same after every quarter turn, so they are enough."""
    np = _np()
    first, whole = np.array(columns).T, np.zeros((24, 24))
    for loaded in range(4):
        for seen in range(4):
            whole[6 * seen:6 * seen + 6, 6 * loaded:6 * loaded + 6] = first[6 * ((seen - loaded) % 4):][:6]
    return 0.5 * (whole + whole.T)


def solutions() -> dict[str, dict]:
    """How neck and hub give: out of the kept results if the part is still the same, or solved again."""
    kept = json.loads(RESULTS.read_text(encoding="utf-8")).get("gives", {}) if RESULTS.exists() else {}
    out = {f"{which}, {size:g} mm": {"part": shape(which)} for which, size in SOLVED}
    jobs = [(which, size, way) for which, size in SOLVED for way in range(6)
            if kept.get(f"{which}, {size:g} mm", {}).get("part") != shape(which)]
    with ProcessPoolExecutor(6) as pool:
        fresh = dict(zip(jobs, pool.map(pushed, jobs)))
    for (which, size), (name, entry) in zip(SOLVED, out.items()):
        again = (which, size, 0) in fresh
        entry["ways"] = [fresh[which, size, way] for way in range(6)] if again else kept[name]["ways"]
    return out


# --- fins and deck on top -------------------------------------------------------------------------------------

def beam(fin: Fin = GEN1.fin):
    """12 x 12 stiffness of one fin, lower end first, in its own axes. Its middle line is taken as straight."""
    np = _np()
    bar, h = post(fin), fin.ends[1] - fin.ends[0]
    k = np.zeros((12, 12))

    def pair(a: int, b: int, stiff: float) -> None:
        for i, j, s in ((a, a, 1), (b, b, 1), (a, b, -1), (b, a, -1)):
            k[i, j] += s * stiff

    pair(2, 8, bar.squash())
    pair(5, 11, bar.spin())
    # Moving along x bends the fin about y, the strong way; moving along y about x, the weak way.
    for move, turn, way, sign in ((0, 4, 1, 1.0), (1, 3, 0, -1.0)):
        a, b, c = bar.bends(way)
        top = fin.ends[1]
        b, c = top * a - b, top * top * a - 2.0 * top * b + c  # counted from its upper end
        upper = np.linalg.inv([[c, b], [b, a]])  # its upper end, when the lower one is held
        moved = np.array([[-1.0, -h * sign, 1.0, 0.0], [0.0, -sign, 0.0, sign]])
        at = [move, turn, move + 6, turn + 6]
        k[np.ix_(at, at)] += moved.T @ upper @ moved
    return k


def deck(neck, hub, crown: Crown = GEN1):
    """6 x 6 stiffness of the deck about the point where the staff's axis meets the hub's underside."""
    np = _np()
    n = crown.fins
    k, soft, reach = np.zeros((12 * n, 12 * n)), np.zeros((12 * n, 12 * n)), []
    for f, (_, fin) in enumerate(crown.standing):
        at = [*range(6 * f, 6 * f + 6), *range(6 * (n + f), 6 * (n + f) + 6)]
        k[np.ix_(at, at)] = beam(fin)
        turn = quarter(f)
        spot = turn[:3, :3] @ np.array([0.5 * (crown.fin.inner + crown.fin.outer), 0.0, 0.0])
        whole = np.eye(6)
        whole[:3] = rigid([spot], (0.0, 0.0, 0.0))
        reach.append(turn.T @ whole)
    soft[:6 * n, :6 * n], soft[6 * n:, 6 * n:] = neck, hub
    top = np.vstack([np.zeros((6 * n, 6)), *reach])
    ends = np.linalg.solve(np.eye(12 * n) + soft @ k, top)
    return top.T @ k @ ends


def notes(stiff) -> dict[str, float]:
    """The six notes of the deck in hertz, by what mostly moves: two sways, the twist, and the rest."""
    np = _np()
    kg = np.array([*DECK.values(), SENSORS])
    high = np.array(HEIGHTS) - GEN1.top[-1][1]
    m, up, r = kg.sum(), kg @ high, GEN1.top[-1][0]
    mass = np.diag([m, m, m, 0.0, 0.0, 0.5 * m * r**2])
    mass[3, 3] = mass[4, 4] = 0.25 * m * r**2 + kg @ high**2
    mass[0, 4] = mass[4, 0] = up
    mass[1, 3] = mass[3, 1] = -up
    root = np.linalg.inv(np.linalg.cholesky(mass))
    squares, shapes = np.linalg.eigh(root @ (0.5 * (stiff + stiff.T)) @ root.T * 1e3)
    hertz = np.sqrt(squares) / math.tau
    weight = np.abs(root.T @ shapes) * np.sqrt(np.diag(mass))[:, None]
    twist = int(np.argmax(weight[5]))
    others = [float(h) for i, h in enumerate(hertz) if i != twist]
    return {"twist_hz": float(hertz[twist]), "sway_hz": others[0], "next_hz": others[2]}


def cases(neck, hub) -> dict[str, dict[str, float]]:
    """What the deck does on ends of each kind. Both matrices are for a stiffness of 1."""
    np = _np()
    none, out = np.zeros((24, 24)), {}
    sold = replace(GEN1, fin=replace(GEN1.fin, thick=1.88), cable=replace(GEN1.cable, thick=1.88))
    for name, lower, upper, crown in (
            ("rigid ends", none, none, GEN1), ("nylon", neck / NYLON, hub / NYLON, GEN1),
            ("nylon, 1.88 mm fins", neck / NYLON, hub / NYLON, sold),
            ("nylon, four straight fins", neck / NYLON, hub / NYLON, STRAIGHT),
            ("nylon neck, metal hub", neck / NYLON, hub / METAL, GEN1),
            ("metal neck, nylon hub", neck / METAL, hub / NYLON, GEN1),
            ("both metal", neck / METAL, hub / METAL, GEN1)):
        stiff = deck(lower, upper, crown)
        loose, pull = np.linalg.inv(stiff), 9.81 * math.sin(math.radians(LEAN)) * (sum(DECK.values()) + SENSORS)
        out[name] = notes(stiff) | {"twist_Nmm": float(stiff[5, 5]), "sway_N_mm": float(1 / loose[0, 0]),
                                    "lean_mm": float(pull * loose[0, 0]), "lean_mrad": float(1e3 * pull * loose[4, 0])}
    return out


def main() -> None:
    solved = solutions()
    neck, hub = (all_ends(s["ways"]) for s in solved.values())
    out: dict = {"stiffness_taken": {"nylon": NYLON, "aluminium": METAL}} | cases(neck, hub)
    for name in [k for k, v in out.items() if "twist_hz" in v]:
        print(name, {k: round(v, 1) for k, v in out[name].items()})
    out["one end, mrad per N m, nylon"] = {
        which: {"about the radius": 1e6 * c[3, 3] / NYLON, "about the tangent": 1e6 * c[4, 4] / NYLON}
        for which, c in (("neck", neck), ("hub", hub))}
    out["gives"] = solved
    RESULTS.write_text(json.dumps(out, indent=1) + "\n", encoding="utf-8")


assert len(HEIGHTS) == len(DECK) + 1 and asm.CROWN

if __name__ == "__main__":
    main()
