"""Compare a rebuilt file with the committed one, allowing for another computer's rounding.

Linux and macOS disagree in the last digit of sin and cos. That can move the last printed digit of a number, or
make a drawing start an outline at a different corner. Neither changes the design, so neither may fail a test.
"""
import math
import re
from collections import defaultdict

PATH = re.compile(r'<path d="([^"]*)"')
NUMBER = re.compile(r"-?\d+\.?\d*")


def difference(a, b, rel: float = 2e-3, tiny: float = 1e-6, at: str = "") -> str | None:
    """Where two JSON values first differ, or None. Reports are kept to four digits, hence ``rel``."""
    if isinstance(a, dict) and isinstance(b, dict):
        if a.keys() != b.keys():
            return f"{at}: keys {sorted(a.keys() ^ b.keys())}"
        return next((d for k in a if (d := difference(a[k], b[k], rel, tiny, f"{at}.{k}"))), None)
    if isinstance(a, (list, tuple)) and isinstance(b, (list, tuple)):
        if len(a) != len(b):
            return f"{at}: {len(a)} items, not {len(b)}"
        found = (difference(x, y, rel, tiny, f"{at}[{i}]") for i, (x, y) in enumerate(zip(a, b)))
        return next((d for d in found if d), None)
    if {type(a), type(b)} in ({float}, {float, int}):
        return None if math.isclose(a, b, rel_tol=rel, abs_tol=tiny) else f"{at}: {a} is not {b}"
    return None if a == b and type(a) is type(b) else f"{at}: {a!r} is not {b!r}"


def strokes(path: str) -> list:
    """The straight pieces of an SVG path made of M, L and Z commands."""
    out, first, here = [], None, None
    for cmd, x, y in re.findall(r"([ML])\s*(-?[\d.]+)[ ,]+(-?[\d.]+)|Z", path + " "):
        if not cmd:  # Z: back to the start
            if here != first:
                out.append((here, first))
            here = first
            continue
        point = (float(x), float(y))
        if cmd == "M":
            first = point
        else:
            out.append((here, point))
        here = point
    return out


def _dots(lines, step=0.5):
    for (ax, ay), (bx, by) in lines:
        n = max(1, math.ceil(math.dist((ax, ay), (bx, by)) / step))
        for i in range(n + 1):
            yield ax + (bx - ax) * i / n, ay + (by - ay) * i / n


def _uncovered(a, b, tol):
    """How many dots along ``a`` have no line of ``b`` within ``tol``."""
    cell, cells = 2.0, defaultdict(list)
    for line in b:
        (ax, ay), (bx, by) = line
        for x, y in _dots([line], cell / 2):
            key = math.floor(x / cell), math.floor(y / cell)
            for i in (-1, 0, 1):
                for j in (-1, 0, 1):
                    cells[key[0] + i, key[1] + j].append(line)
    lost = 0
    for x, y in _dots(a):
        near = cells.get((math.floor(x / cell), math.floor(y / cell)), ())
        lost += not any(_gap(x, y, *line) <= tol for line in near)
    return lost


def _gap(x, y, a, b):
    ux, uy = b[0] - a[0], b[1] - a[1]
    long = ux * ux + uy * uy
    t = 0.0 if long == 0 else min(1.0, max(0.0, ((x - a[0]) * ux + (y - a[1]) * uy) / long))
    return math.hypot(x - a[0] - t * ux, y - a[1] - t * uy)


def drawing_difference(a: str, b: str, tol: float = 0.03) -> str | None:
    """Where two SVG drawings differ: in their labels, their numbers, or the lines they draw."""
    rest = [PATH.sub("<path", text) for text in (a, b)]
    words = [NUMBER.sub("#", text) for text in rest]
    if words[0] != words[1]:
        return "labels or styles differ"
    x, y = ([float(n) for n in NUMBER.findall(text)] for text in rest)
    far = max((abs(p - q) for p, q in zip(x, y)), default=0.0)
    if far > tol:
        return f"a number outside the outlines differs by {far:.3f}"
    for k, (p, q) in enumerate(zip(PATH.findall(a), PATH.findall(b), strict=True)):
        if p == q:
            continue
        p, q = strokes(p), strokes(q)
        lost = _uncovered(p, q, tol) + _uncovered(q, p, tol)
        if lost:
            return f"path {k}: {lost} points of one outline are not on the other"
    return None
