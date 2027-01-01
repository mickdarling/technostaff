"""Flat parts as DXF outlines, the file that a laser or waterjet shop asks for.

    python3 -m cad.dxf            writes cad/dxf/*.dxf
    python3 -m cad.dxf --check    fails if one of them is out of date

The outline is cut from the same solid as the part's STL file. Short facets that lie on one circle become a real arc
again, and round holes become circles. A countersunk hole is drawn at the size that goes right through: the shop cuts
that, and the countersink comes afterwards. Millimetres, DXF release 12, one layer, closed outlines.
"""

from __future__ import annotations

import argparse
import math
from dataclasses import dataclass
from functools import lru_cache
from pathlib import Path

from .kernel import Solid, _area2, _Welder
from .parts import BY_NAME, MATERIALS, solid

OUT = Path(__file__).resolve().parent / "dxf"
Flat = tuple[float, float]

# part -> (axis the sheet's thickness runs along, side it is drawn from)
FLAT = {"crown_fin": ("y", -1), "crown_cable_fin": ("y", -1), "spine_blade": ("y", -1), "dock_base": ("z", 1)}


@dataclass(frozen=True)
class Circle:
    at: Flat
    radius: float


@dataclass(frozen=True)
class Outline:
    """A closed line. Each corner carries the bulge of the edge after it: tan(sweep / 4), 0 for a straight one."""

    corners: tuple[tuple[float, float, float], ...]


Shape = Circle | Outline


def section(body: Solid, axis: str, height: float, side: int = 1) -> list[list[Flat]]:
    """Closed lines where a plane across ``axis`` cuts the solid. Outer ones run anticlockwise, holes clockwise."""
    k = "xyz".index(axis)
    u, v = (k + 1) % 3, (k + 2) % 3
    if side < 0:
        u, v = v, u
    weld, follows = _Welder(), {}
    for f in body.facets:
        up = down = None
        for a, b in zip(f.verts, (*f.verts[1:], f.verts[0])):
            da, db = a[k] - height, b[k] - height
            if (da < 0.0) == (db < 0.0):
                continue
            t = da / (da - db)
            at = weld.index((a[u] + t * (b[u] - a[u]), a[v] + t * (b[v] - a[v]), 0.0))
            if da < 0.0:
                up = at
            else:
                down = at
        if up is not None and down is not None and up != down:
            start, end = (down, up) if side > 0 else (up, down)
            follows.setdefault(start, []).append(end)
    loops = []
    while follows:
        first = here = next(iter(follows))
        loop = []
        while True:
            loop.append(weld.points[here][:2])
            ends = follows[here]
            nxt = ends.pop()
            if not ends:
                del follows[here]
            here = nxt
            if here == first:
                break
            if here not in follows:
                raise ValueError("the section is not closed")
        loops.append(_straight(loop))
    return loops


def _straight(loop: list[Flat]) -> list[Flat]:
    """Without the points in the middle of straight edges."""
    out = list(loop)
    n = 0
    while n < len(out) and len(out) > 3:
        a, b, c = out[n - 1], out[n], out[(n + 1) % len(out)]
        off = abs((b[0] - a[0]) * (c[1] - a[1]) - (b[1] - a[1]) * (c[0] - a[0])) / max(math.dist(a, c), 1e-9)
        if off < 1e-4:
            out.pop(n)
            n = max(0, n - 1)
        else:
            n += 1
    return out


def shape(loop: list[Flat]) -> Shape:
    """A circle if every corner is one of a regular polygon's, otherwise an outline with arcs where facets make one."""
    n = len(loop)
    long = [math.dist(loop[i], loop[(i + 1) % n]) for i in range(n)]
    way = [math.atan2(loop[(i + 1) % n][1] - loop[i][1], loop[(i + 1) % n][0] - loop[i][0]) for i in range(n)]
    turn = [math.remainder(way[i] - way[i - 1], math.tau) for i in range(n)]  # at the start of edge i

    def goes_on(i: int) -> bool:
        """Is edge ``i`` the next facet of the arc that edge ``i - 1`` belongs to?"""
        j = i - 1
        return (abs(long[i] - long[j]) < 0.01 * long[i] and abs(turn[i]) < math.radians(31.0)
                and abs(math.sin(turn[i])) > 1e-4)

    if n >= 12 and all(goes_on(i) and abs(turn[i] - turn[0]) < 1e-3 for i in range(n)):
        middle = (sum(p[0] for p in loop) / n, sum(p[1] for p in loop) / n)
        return Circle(middle, sum(math.dist(p, middle) for p in loop) / n)

    start = next((i for i in range(n) if not goes_on(i)), 0)
    out: list[tuple[float, float, float]] = []
    i = 0
    while i < n:
        a = (start + i) % n
        run = 1
        while i + run < n and goes_on((a + run) % n) and abs(turn[(a + run) % n] - turn[(a + 1) % n]) < 1e-3:
            run += 1
        if run < 3:  # two equal edges are a corner, not an arc
            out.append((*loop[a], 0.0))
            i += 1
            continue
        sweep = run * turn[(a + 1) % n]
        parts = [run] if abs(sweep) < 0.9 * math.pi else [run // 2, run - run // 2]
        for part in parts:
            out.append((*loop[(start + i) % n], math.tan(0.25 * sweep * part / run)))
            i += part
    return Outline(tuple(out))


def _middle(loop: list[Flat]) -> Flat:
    return sum(p[0] for p in loop) / len(loop), sum(p[1] for p in loop) / len(loop)


@lru_cache(maxsize=None)
def outline(name: str) -> tuple[Shape, ...]:
    """The part's edge first, then its holes, each at the smallest size it has anywhere in the sheet."""
    axis, side = FLAT[name]
    body, k = solid(name), "xyz".index(axis)
    low, thick = body.lo[k], body.hi[k] - body.lo[k]
    cuts = [section(body, axis, low + thick * share + 1e-4, side) for share in (0.5, 0.04, 0.96)]
    edge = max((loop for loops in cuts for loop in loops), key=_area2)
    holes = []
    for hole in (loop for loop in cuts[0] if _area2(loop) < 0.0):
        at = _middle(hole)
        same = [loop for loops in cuts for loop in loops if _area2(loop) < 0.0 and math.dist(_middle(loop), at) < 0.5]
        holes.append(shape(max(same, key=_area2)))
    if sum(_area2(loop) > 0.0 for loop in cuts[0]) != 1:
        raise ValueError(f"{name}: not one flat piece")
    return shape(edge), *sorted(holes, key=str)


def area(got: Shape) -> float:
    """In square millimetres, arcs included. Always positive."""
    if isinstance(got, Circle):
        return math.pi * got.radius**2
    total = 0.0
    for (x0, y0, bulge), (x1, y1, _) in zip(got.corners, (*got.corners[1:], got.corners[0])):
        total += 0.5 * (x0 * y1 - x1 * y0)
        if bulge:
            sweep = 4.0 * math.atan(bulge)
            radius = 0.5 * math.hypot(x1 - x0, y1 - y0) / math.sin(0.5 * abs(sweep))
            total += 0.5 * radius**2 * (sweep - math.sin(sweep))
    return abs(total)


def thickness(name: str) -> float:
    body, k = solid(name), "xyz".index(FLAT[name][0])
    return body.hi[k] - body.lo[k]


def _num(x: float) -> str:
    return f"{x:.4f}".rstrip("0").rstrip(".") if abs(x) >= 5e-5 else "0"


def text(name: str) -> str:
    part = BY_NAME[name]
    say = (f"technostaff {name}: {part.title}", f"{MATERIALS[part.material].title}, {_num(thickness(name))} mm thick",
           "Units: millimetres. Countersinks are not in this file")
    pairs: list[tuple[int, str]] = [(999, s) for s in say]
    pairs += [(0, "SECTION"), (2, "HEADER"), (9, "$ACADVER"), (1, "AC1009"),
              (9, "$INSUNITS"), (70, "4"), (0, "ENDSEC"),  # 4: millimetres
              (0, "SECTION"), (2, "TABLES"), (0, "TABLE"), (2, "LAYER"), (70, "1"),
              (0, "LAYER"), (2, "CUT"), (70, "0"), (62, "7"), (6, "CONTINUOUS"), (0, "ENDTAB"), (0, "ENDSEC"),
              (0, "SECTION"), (2, "ENTITIES")]
    for got in outline(name):
        if isinstance(got, Circle):
            pairs += [(0, "CIRCLE"), (8, "CUT"), (10, _num(got.at[0])), (20, _num(got.at[1])), (30, "0"),
                      (40, _num(got.radius))]
            continue
        pairs += [(0, "POLYLINE"), (8, "CUT"), (66, "1"), (10, "0"), (20, "0"), (30, "0"), (70, "1")]
        for x, y, bulge in got.corners:
            pairs += [(0, "VERTEX"), (8, "CUT"), (10, _num(x)), (20, _num(y)), (30, "0")]
            if bulge:
                pairs.append((42, f"{bulge:.6f}"))
        pairs += [(0, "SEQEND"), (8, "CUT")]
    pairs += [(0, "ENDSEC"), (0, "EOF")]
    return "".join(f"{code:>3}\n{value}\n" for code, value in pairs)


def files() -> dict[Path, str]:
    return {OUT / f"{name}.dxf": text(name) for name in FLAT}


def stale() -> list[Path]:
    return [p for p, new in files().items() if not p.exists() or p.read_text(encoding="ascii") != new]


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(prog="python3 -m cad.dxf", description=(__doc__ or "").split("\n")[0])
    parser.add_argument("--check", action="store_true", help="write nothing; fail if a file is out of date")
    args = parser.parse_args(argv)
    old = stale()
    for path in old:
        if not args.check:
            OUT.mkdir(exist_ok=True)
            path.write_text(files()[path], encoding="ascii")
        print(f"{'out of date' if args.check else 'wrote'} cad/dxf/{path.name}")
    return 1 if args.check and old else 0


if __name__ == "__main__":
    raise SystemExit(main())
