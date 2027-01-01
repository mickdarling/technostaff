"""How much laser light gets out through the two vents in the open crown's neck?

    python3 -m cad.neck_vent      # about a minute; writes cad/neck_vent.json

The neck holds stray light: the filter on its lid throws a little of every picture back down. The vents let air through
that room's wall, so light may find the way too. Here rays start on the inner face of a vent, as drawn, with the neck's
wall and its windows round it. They go from wall to wall until nothing is left of them or they are out. What gets out is
held against the strictest limit there is, Class 1 for blue light, as if all of it went into one eye.

Walls are as rough as a print: they scatter what they do not swallow, and at a flat angle they also shine like gloss.

Units: millimetres, watts.
"""

from __future__ import annotations

import json
import math
import random
from concurrent.futures import ProcessPoolExecutor
from functools import lru_cache
from pathlib import Path

from sim.eyesafety import AEL_PHOTOCHEMICAL, RasterBeam, white_power
from sim.vec import Vec, cross, dot, unit

from .open_crown import _boxed
from .parts import solid, values

RESULTS = Path(__file__).with_name("neck_vent.json")
BLACK, WORN = 0.06, 0.20  # share of the light that a matt black print, and a dusty one, scatter back. By estimate
KINDS = {"matt black": (BLACK, False), "black and glossy": (BLACK, True), "grey with dust, and glossy": (WORN, True)}
INDEX = 1.5  # of the plastic, for its gloss
FILTER_BACK = 0.047  # of the picture that bare glass throws back into the neck: 4.3% from its first face, and from
# its second what has passed the dark glass twice
WALLS = 0.10  # share that the inside of the neck scatters back: black paint, boards, a lens
FAINT = 1e-7  # a ray with less than this left is given up
EDGE = (17.5, 22.5)  # mm beside and above the middle of a window: beyond it the neck is wall, and is left out here
Tri = tuple[str, Vec, Vec, Vec]


def _triangles(name: str, lift: float, keep) -> list[Tri]:
    """A part's faces as triangles, moved up by ``lift``. ``keep`` says which of them matter."""
    out = []
    for facet in solid(name).facets:
        ring = [(x, y, z + lift) for x, y, z in facet.verts]
        out += [(name, ring[0], ring[i], ring[i + 1]) for i in range(1, len(ring) - 1)]
    return [t for t in out if keep(t[1:])]


@lru_cache(maxsize=None)
def scene() -> tuple:
    """The front vent in its window, sorted for the search. z = 0 is the middle of the window."""
    v = values("crown_vent")

    def near(corners) -> bool:
        lo, hi = ([f(p[i] for p in corners) for i in range(3)] for f in (min, max))
        return hi[0] > v.face - 1 and lo[1] < EDGE[0] and hi[1] > -EDGE[0] and lo[2] < EDGE[1] and hi[2] > -EDGE[1]

    return _boxed(_triangles("crown_vent", 0.0, lambda _: True) + _triangles("crown_neck", -v.oc_vent_z[0], near))


def nearest(o: Vec, d: Vec) -> tuple[float, Vec] | None:
    """Distance to the first face that a ray meets, and that face's direction toward the ray."""
    best, face = math.inf, None
    todo = [scene()]
    back = [1.0 / c if abs(c) > 1e-12 else math.copysign(1e12, c) for c in d]
    while todo:
        lo, hi, halves, triangles = todo.pop()
        near, far = 0.0, best
        for i in range(3):
            a, b = (lo[i] - o[i]) * back[i], (hi[i] - o[i]) * back[i]
            near, far = max(near, min(a, b) - 1e-9), min(far, max(a, b) + 1e-9)
        if near > far:
            continue
        if halves:
            todo.extend(halves)
            continue
        for _, a, b, c in triangles:
            e1, e2 = (b[0] - a[0], b[1] - a[1], b[2] - a[2]), (c[0] - a[0], c[1] - a[1], c[2] - a[2])
            p = cross(d, e2)
            det = dot(e1, p)
            if abs(det) < 1e-12:
                continue
            s = (o[0] - a[0], o[1] - a[1], o[2] - a[2])
            u = dot(s, p) / det
            if u < 0.0 or u > 1.0:
                continue
            q = cross(s, e1)
            w = dot(d, q) / det
            if w < 0.0 or u + w > 1.0:
                continue
            t = dot(e2, q) / det
            if 1e-6 < t < best:
                best, face = t, cross(e1, e2)
    if face is None:
        return None
    n = unit(face)
    return best, n if dot(n, d) < 0 else (-n[0], -n[1], -n[2])


def scattered(n: Vec, rng: random.Random) -> Vec:
    """A direction away from a rough face: most often straight off it, seldom flat along it."""
    side = unit(cross(n, (1.0, 0.0, 0.0) if abs(n[0]) < 0.8 else (0.0, 1.0, 0.0)))
    up = cross(n, side)
    r2, turn = rng.random(), math.tau * rng.random()
    r, h = math.sqrt(r2), math.sqrt(1.0 - r2)
    a, b = r * math.cos(turn), r * math.sin(turn)
    return unit(tuple(a * side[i] + b * up[i] + h * n[i] for i in range(3)))  # type: ignore[arg-type]


def gloss(cosine: float, index: float = INDEX) -> float:
    """Share that a smooth face of plastic throws back like a mirror."""
    inside = math.sqrt(1.0 - (1.0 - cosine * cosine) / index**2)
    s, p = (cosine - index * inside) / (cosine + index * inside), (inside - index * cosine) / (inside + index * cosine)
    return 0.5 * (s * s + p * p)


def through(back: float, shiny: bool, rays: int, seed: int) -> dict[str, float]:
    """Share of the light falling on the vent from inside that gets out, when it comes from all over the room.

    ``straight`` is what gets out without touching anything: it has to be nothing.
    """
    v, rng = values("crown_vent"), random.Random(seed)
    outside, out, straight, squared = v.oc_neck_od / 2 + 0.05, 0.0, 0, 0.0
    for _ in range(rays):
        o: Vec = (v.face - 0.05, rng.uniform(-v.half - 1, v.half + 1), rng.uniform(-v.high - 1, v.high + 1))
        d, left, bounces = scattered((1.0, 0.0, 0.0), rng), 1.0, 0
        while left > FAINT:
            hit = nearest(o, d)
            reach = hit[0] if hit else 200.0
            # Out is where the ray passes the neck's outer face.
            a, b = d[0] ** 2 + d[1] ** 2, o[0] * d[0] + o[1] * d[1]
            root = b * b - a * (o[0] ** 2 + o[1] ** 2 - outside**2)
            leaves = (-b + math.sqrt(root)) / a if a > 1e-12 and root > 0 else math.inf
            if leaves < reach:
                at = [o[i] + leaves * d[i] for i in range(3)]
                if at[0] > v.face and abs(at[1]) < EDGE[0] - 1 and abs(at[2]) < EDGE[1] - 1:
                    out, squared, straight = out + left, squared + left * left, straight + (not bounces)
                break
            if not hit or o[0] + reach * d[0] < v.face - 0.06:
                break  # back into the room, where it is counted as the room's light
            n = hit[1]
            o = tuple(o[i] + reach * d[i] + 1e-5 * n[i] for i in range(3))  # type: ignore[assignment]
            cosine = -dot(d, n)
            mirror = gloss(cosine) if shiny else 0.0
            left, bounces = left * (mirror + back), bounces + 1
            if rng.random() * (mirror + back) < mirror:
                d = unit(tuple(d[i] + 2.0 * cosine * n[i] for i in range(3)))  # type: ignore[arg-type]
            else:
                d = scattered(n, rng)
    share = out / rays
    return {"share": share, "error": math.sqrt(max(0.0, squared / rays - share * share) / rays), "straight": straight}


def face_area() -> float:
    """mm2 that the rays start from."""
    v = values("crown_vent")
    return 4.0 * (v.half + 1) * (v.high + 1)


def rooms_light(lumens: float = 34.0) -> dict[str, float]:
    """Watts of stray light that fall on a vent's inner face: the filter's share, spread over the walls of the room."""
    v = values("crown_neck")
    bore, high = 2.0 * v.bore, v.top - v.ledge
    walls = math.pi * bore * high + 0.5 * math.pi * bore**2  # mm2: round, and both ends
    white = white_power(lumens, RasterBeam().wavelengths)
    inside = FILTER_BACK / (1.0 - WALLS)  # every watt meets a wall 1 / (1 - back) times
    share = face_area() / walls
    return {"picture_lm": lumens, "picture_W": sum(white), "blue_W": white[2], "share": inside * share}


def windows() -> float:
    """m2 of the two halves of one window, seen from outside."""
    v = values("crown_neck")
    return 2e-6 * (v.oc_vent_y[1] - v.oc_vent_y[0]) * v.oc_vent_h


def _job(job: tuple) -> dict[str, float]:
    return through(*job)


def report(pool, rays: int = 9000) -> dict:
    kinds, parts = KINDS, 4
    jobs = [(*how, rays // parts, 100 * k + i) for k, how in enumerate(kinds.values()) for i in range(parts)]
    got, out, light = list(pool.map(_job, jobs)), {}, rooms_light()
    for k, name in enumerate(kinds):
        mine = got[parts * k:parts * (k + 1)]
        share = sum(m["share"] for m in mine) / parts
        out[name] = {"share": share, "error": math.sqrt(sum(m["error"] ** 2 for m in mine)) / parts,
                     "straight": sum(m["straight"] for m in mine),
                     "stray_uW": 1e6 * share * light["share"] * light["picture_W"],
                     "looks_cd_m2": share * light["share"] * light["picture_lm"] / math.pi / windows(),
                     "of_limit": share * light["share"] * light["blue_W"] / AEL_PHOTOCHEMICAL,
                     "whole_beam_of_limit": share * light["blue_W"] / AEL_PHOTOCHEMICAL}
    return {"light": light, "limit_W": AEL_PHOTOCHEMICAL, "rays": rays, "vent": out}


def main() -> None:
    with ProcessPoolExecutor(4) as pool:
        out = report(pool)
    RESULTS.write_text(json.dumps(out, indent=1) + "\n", encoding="utf-8")
    for name, r in out["vent"].items():
        print(f"{name:28s} {100 * r['share']:.3f}% ± {100 * r['error']:.3f}%, straight {r['straight']}, "
              f"{r['stray_uW']:.2f} µW, {100 * r['of_limit']:.2f}% of the limit, {r['looks_cd_m2']:.3f} cd/m2, "
              f"whole beam {r['whole_beam_of_limit']:.1f} x")


if __name__ == "__main__":
    main()
