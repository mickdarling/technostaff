"""A black and white picture: every row is one whole number, every bit a dot. Copper is easy to grow and compare so.

A dot is black if its middle lies in the shape. ``step`` is the dot's size in millimetres.
"""
from __future__ import annotations

import math
from collections.abc import Iterable, Iterator, Sequence

Point = tuple[float, float]


class Bits:
    def __init__(self, width: float, height: float, step: float, rows: list[int] | None = None):
        self.width, self.height, self.step = width, height, step
        self.nx, self.ny = round(width / step), round(height / step)
        self.rows = [0] * self.ny if rows is None else rows

    def _like(self, rows: list[int]) -> Bits:
        return Bits(self.width, self.height, self.step, rows)

    # --- paint ----------------------------------------------------------------------------------------------------

    def _span(self, j: int, low: float, high: float, on: bool = True) -> None:
        a = max(0, math.ceil(low / self.step - 0.5 - 1e-9))
        b = min(self.nx - 1, math.floor(high / self.step - 0.5 + 1e-9))
        if a <= b:
            mask = ((1 << (b - a + 1)) - 1) << a
            self.rows[j] = self.rows[j] | mask if on else self.rows[j] & ~mask

    def _lines(self, low: float, high: float) -> Iterator[tuple[int, float]]:
        a = max(0, math.ceil(low / self.step - 0.5 - 1e-9))
        b = min(self.ny - 1, math.floor(high / self.step - 0.5 + 1e-9))
        return ((j, (j + 0.5) * self.step) for j in range(a, b + 1))

    def rect(self, x: float, y: float, w: float, h: float, grow: float = 0.0, on: bool = True) -> Bits:
        """A rectangle round (x, y), or everything nearer to it than ``grow``."""
        for j, v in self._lines(y - h / 2 - grow, y + h / 2 + grow):
            out = max(0.0, abs(v - y) - h / 2)
            reach = w / 2 + math.sqrt(max(0.0, grow * grow - out * out))
            self._span(j, x - reach, x + reach, on)
        return self

    def disc(self, x: float, y: float, r: float, on: bool = True) -> Bits:
        return self.rect(x, y, 0.0, 0.0, r, on)

    def line(self, a: Point, b: Point, r: float, on: bool = True) -> Bits:
        """Everything within ``r`` of the straight way from a to b."""
        (ax, ay), (bx, by) = a, b
        length = math.hypot(bx - ax, by - ay)
        if length < 1e-9:
            return self.disc(ax, ay, r, on)
        nx, ny = -(by - ay) / length * r, (bx - ax) / length * r
        corners = [(ax + nx, ay + ny), (bx + nx, by + ny), (bx - nx, by - ny), (ax - nx, ay - ny)]
        for j, v in self._lines(min(ay, by) - r, max(ay, by) + r):
            xs = []
            for cx, cy in (a, b):
                if abs(v - cy) <= r:
                    s = math.sqrt(r * r - (v - cy) ** 2)
                    xs += [cx - s, cx + s]
            for (px, py), (qx, qy) in zip(corners, corners[1:] + corners[:1]):
                if min(py, qy) <= v <= max(py, qy) and abs(qy - py) > 1e-12:
                    xs.append(px + (v - py) / (qy - py) * (qx - px))
            if xs:
                self._span(j, min(xs), max(xs), on)
        return self

    def polygon(self, ring: Sequence[Point], on: bool = True) -> Bits:
        """Inside a closed line that does not cross itself."""
        for j, v in self._lines(min(p[1] for p in ring), max(p[1] for p in ring)):
            xs = sorted(px + (v - py) / (qy - py) * (qx - px)
                        for (px, py), (qx, qy) in zip(ring, [*ring[1:], ring[0]]) if (py <= v) != (qy <= v))
            for low, high in zip(xs[::2], xs[1::2]):
                self._span(j, low, high, on)
        return self

    # --- reckon ---------------------------------------------------------------------------------------------------

    def __or__(self, other: Bits) -> Bits:
        return self._like([a | b for a, b in zip(self.rows, other.rows, strict=True)])

    def __and__(self, other: Bits) -> Bits:
        return self._like([a & b for a, b in zip(self.rows, other.rows, strict=True)])

    def __sub__(self, other: Bits) -> Bits:
        return self._like([a & ~b for a, b in zip(self.rows, other.rows, strict=True)])

    def __bool__(self) -> bool:
        return any(self.rows)

    def flipped(self) -> Bits:
        full = (1 << self.nx) - 1
        return self._like([full & ~r for r in self.rows])

    def grown(self, r: float) -> Bits:
        """Every dot nearer than ``r`` to a black one."""
        reach, full = int(r / self.step + 1e-9), (1 << self.nx) - 1
        out = [0] * self.ny
        for d in range(reach + 1):
            k = int(math.sqrt(max(0.0, (r / self.step) ** 2 - d * d)) + 1e-9)
            for j, row in enumerate(self.rows):
                if row:
                    wide = _smeared(row, k) & full
                    if j + d < self.ny:
                        out[j + d] |= wide
                    if d and j >= d:
                        out[j - d] |= wide
        return self._like(out)

    def shrunk(self, r: float) -> Bits:
        return self.flipped().grown(r).flipped()

    def opened(self, r: float) -> Bits:
        """Without anything narrower than ``2 * r``."""
        return self.shrunk(r).grown(r) & self

    def at(self, x: float, y: float) -> bool:
        i, j = int(x / self.step), int(y / self.step)
        return 0 <= i < self.nx and 0 <= j < self.ny and bool(self.rows[j] >> i & 1)

    def area(self) -> float:
        return sum(r.bit_count() for r in self.rows) * self.step ** 2

    # --- pieces ---------------------------------------------------------------------------------------------------

    def pieces(self) -> list[Bits]:
        """The parts that hang together, edge to edge, the largest first."""
        parent: list[int] = []

        def root(n: int) -> int:
            while parent[n] != n:
                parent[n] = parent[parent[n]]
                n = parent[n]
            return n

        runs: list[tuple[int, int, int]] = []  # row, first dot, one past the last
        above: list[int] = []
        for j, row in enumerate(self.rows):
            here = []
            for a, b in _runs(row):
                n = len(runs)
                runs.append((j, a, b))
                parent.append(n)
                here.append(n)
            i = 0
            for n in here:
                _, a, b = runs[n]
                while i < len(above) and runs[above[i]][2] <= a:
                    i += 1
                k = i
                while k < len(above) and runs[above[k]][1] < b:
                    parent[root(above[k])] = root(n)
                    k += 1
            above = here
        out: dict[int, list[int]] = {}
        for n, (j, a, b) in enumerate(runs):
            out.setdefault(root(n), [0] * self.ny)[j] |= ((1 << (b - a)) - 1) << a
        return sorted((self._like(rows) for rows in out.values()), key=lambda p: -p.area())

    def outlines(self, slack: float) -> list[tuple[bool, list[Point]]]:
        """Closed lines round every piece (True) and every hole (False), the largest first.

        Painted in this order, each over the last, they give the picture again, to within ``slack`` millimetres.
        """
        after: dict[tuple[int, int], list[tuple[int, int]]] = {}
        rows = [0, *self.rows, 0]
        for j in range(self.ny + 1):  # level edges, black on the left of the way
            low, high = rows[j], rows[j + 1]
            for a, b in _runs(high & ~low):
                for i in range(a, b):
                    after.setdefault((i, j), []).append((i + 1, j))
            for a, b in _runs(low & ~high):
                for i in range(a, b):
                    after.setdefault((i + 1, j), []).append((i, j))
        for j, row in enumerate(self.rows):
            for a, b in _runs(row):
                after.setdefault((a, j + 1), []).append((a, j))
                after.setdefault((b, j), []).append((b, j + 1))
        found = []
        while after:
            start = here = next(iter(after))
            came, ring = (0, 0), []
            while True:
                ring.append(here)
                ways = after[here]
                # Where two dots touch at a corner, turn left: the pieces stay apart.
                nxt = ways[0] if len(ways) == 1 else max(
                    ways, key=lambda w: came[0] * (w[1] - here[1]) - came[1] * (w[0] - here[0]))
                ways.remove(nxt)
                if not ways:
                    del after[here]
                came, here = (nxt[0] - here[0], nxt[1] - here[1]), nxt
                if here == start:
                    break
            twice = sum(p[0] * q[1] - p[1] * q[0] for p, q in zip(ring, ring[1:] + ring[:1]))
            thin = simplified([(x * self.step, y * self.step) for x, y in ring], slack)
            found.append((abs(twice), twice > 0, thin))
        return [(black, ring) for _, black, ring in sorted(found, key=lambda f: (-f[0], f[2]))]


def _runs(row: int) -> Iterator[tuple[int, int]]:
    """First black dot and one past the last, for each run in a row."""
    at = 0
    while row:
        skip = (row & -row).bit_length() - 1
        row >>= skip
        size = (~row & (row + 1)).bit_length() - 1
        yield at + skip, at + skip + size
        at += skip + size
        row >>= size


def _smeared(row: int, k: int) -> int:
    """Every bit spread by k places to both sides."""
    out, done = row, 0
    while done < 2 * k:
        more = min(done + 1, 2 * k - done)
        out |= out << more
        done += more
    return out >> k


def simplified(ring: list[Point], slack: float) -> list[Point]:
    """A closed line with as few corners as stay within ``slack`` (Douglas and Peucker)."""
    far = max(range(len(ring)), key=lambda i: math.dist(ring[0], ring[i]))
    return [*_thin(ring[:far + 1], slack)[:-1], *_thin([*ring[far:], ring[0]], slack)[:-1]]


def _thin(way: Sequence[Point], slack: float) -> list[Point]:
    keep, todo = {0, len(way) - 1}, [(0, len(way) - 1)]
    while todo:
        a, b = todo.pop()
        (ax, ay), (bx, by) = way[a], way[b]
        length = math.hypot(bx - ax, by - ay)
        worst, at = slack, 0
        for i in range(a + 1, b):
            x, y = way[i]
            off = abs((bx - ax) * (y - ay) - (by - ay) * (x - ax)) / length if length else math.dist(way[i], way[a])
            if off > worst:
                worst, at = off, i
        if at:
            keep.add(at)
            todo += [(a, at), (at, b)]
    return [way[i] for i in sorted(keep)]


def union(width: float, height: float, step: float, some: Iterable[Bits]) -> Bits:
    out = Bits(width, height, step)
    for b in some:
        out |= b
    return out
