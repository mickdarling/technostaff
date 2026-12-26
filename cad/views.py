"""Look at meshes: parallel projection, depth buffer, hidden-line drawing, shading."""

from __future__ import annotations

import math
from collections import defaultdict
from dataclasses import dataclass

from .kernel import Mesh, _normal

Vec = tuple[float, float, float]

NOTHING = -1e30


def _unit(v) -> Vec:
    n = math.hypot(*v)
    return (v[0] / n, v[1] / n, v[2] / n)


def _dot(a, b) -> float:
    return a[0] * b[0] + a[1] * b[1] + a[2] * b[2]


def _cross(a, b) -> Vec:
    return (a[1] * b[2] - a[2] * b[1], a[2] * b[0] - a[0] * b[2], a[0] * b[1] - a[1] * b[0])


@dataclass(frozen=True)
class View:
    """Parallel projection. ``right`` and ``up`` lie in the picture, ``toward`` points at the viewer."""

    right: Vec
    up: Vec

    @property
    def toward(self) -> Vec:
        return _cross(self.right, self.up)

    def flat(self, p) -> tuple[float, float]:
        return _dot(p, self.right), _dot(p, self.up)


def looking(from_direction: Vec, up: Vec = (0.0, 0.0, 1.0)) -> View:
    """View from a direction, with ``up`` as near to vertical as it can be."""
    n = _unit(from_direction)
    right = _unit(_cross(up, n))
    return View(right, _cross(n, right))


VIEWS = {
    "top": View((1.0, 0.0, 0.0), (0.0, 1.0, 0.0)),
    "bottom": View((1.0, 0.0, 0.0), (0.0, -1.0, 0.0)),
    "front": View((1.0, 0.0, 0.0), (0.0, 0.0, 1.0)),       # from -y
    "back": View((-1.0, 0.0, 0.0), (0.0, 0.0, 1.0)),       # from +y
    "right": View((0.0, 1.0, 0.0), (0.0, 0.0, 1.0)),       # from +x, the beam side
    "left": View((0.0, -1.0, 0.0), (0.0, 0.0, 1.0)),       # from -x
    "iso": looking((1.0, -1.1, 0.75)),
    "iso_back": looking((-1.0, -1.1, 0.75)),
    "iso_low": looking((1.0, -1.1, -0.75)),
}


class DepthBuffer:
    """Nearest surface at every pixel, seen along a view."""

    def __init__(self, view: View, lo: tuple[float, float], hi: tuple[float, float], pixel: float):
        self.view, self.pixel = view, pixel
        self.x0, self.y0 = lo[0] - 3 * pixel, lo[1] - 3 * pixel
        self.width = math.ceil((hi[0] - lo[0]) / pixel) + 6
        self.height = math.ceil((hi[1] - lo[1]) / pixel) + 6
        self.depth = [NOTHING] * (self.width * self.height)
        self.owner = [-1] * (self.width * self.height)

    def add(self, mesh: Mesh, first_owner: int = 0) -> None:
        """Draw a mesh. Triangle k is recorded as owner ``first_owner + k``."""
        right, up, toward = self.view.right, self.view.up, self.view.toward
        px, x0, y0 = self.pixel, self.x0, self.y0
        spots = [((_dot(p, right) - x0) / px, (_dot(p, up) - y0) / px, _dot(p, toward)) for p in mesh.points]
        width, depth, owner = self.width, self.depth, self.owner
        for n, (i, j, k) in enumerate(mesh.triangles):
            ax, ay, az = spots[i]
            bx, by, bz = spots[j]
            cx, cy, cz = spots[k]
            area = (bx - ax) * (cy - ay) - (by - ay) * (cx - ax)
            if area <= 1e-9:
                continue  # faces away, or edge on
            # Depth is a plane over the picture: z = az + gx*(x-ax) + gy*(y-ay)
            gx = ((bz - az) * (cy - ay) - (cz - az) * (by - ay)) / area
            gy = ((cz - az) * (bx - ax) - (bz - az) * (cx - ax)) / area
            tag = first_owner + n
            corners = ((ax, ay), (bx, by), (cx, cy))
            for row in range(max(0, math.ceil(min(ay, by, cy) - 0.5)),
                             min(self.height - 1, math.floor(max(ay, by, cy) - 0.5)) + 1):
                y = row + 0.5
                left, right_end = 1e30, -1e30
                for e in range(3):
                    x1, y1 = corners[e]
                    x2, y2 = corners[e - 2]
                    if (y1 <= y) != (y2 <= y):
                        x = x1 + (y - y1) * (x2 - x1) / (y2 - y1)
                        left, right_end = min(left, x), max(right_end, x)
                if left > right_end:
                    continue
                start, stop = max(0, math.ceil(left - 0.5)), math.floor(right_end - 0.5) + 1
                z = az + gx * (start + 0.5 - ax) + gy * (y - ay)
                at = row * width
                for q in range(at + start, at + min(stop, width)):
                    if z > depth[q]:
                        depth[q], owner[q] = z, tag
                    z += gx

    def sees(self, x: float, y: float, z: float, slack: float) -> bool:
        """Is a point at picture (x, y) and depth z in front of everything, give or take a pixel?"""
        col, row = int((x - self.x0) / self.pixel), int((y - self.y0) / self.pixel)
        limit, w, depth = z + slack, self.width, self.depth
        for r in (row, row - 1, row + 1):
            if not 0 <= r < self.height:
                return True
            for c in (col, col - 1, col + 1):
                if not 0 <= c < w or depth[r * w + c] <= limit:
                    return True
        return False


def bounds(meshes, view: View):
    pts = [view.flat(p) for m in meshes for p in m.points]
    return ((min(p[0] for p in pts), min(p[1] for p in pts)), (max(p[0] for p in pts), max(p[1] for p in pts)))


# --- line drawings -----------------------------------------------------------------

def edges_of(mesh: Mesh):
    """Every mesh edge once: ``(i, j, normal of one side, normal of the other)``."""
    owner = {}
    normals = [_normal(*(mesh.points[i] for i in t)) for t in mesh.triangles]
    out = []
    for n, t in enumerate(mesh.triangles):
        for i in range(3):
            a, b = t[i], t[(i + 1) % 3]
            other = owner.pop((b, a), None)
            if other is None:
                owner[a, b] = n
            else:
                out.append((a, b, normals[n], normals[other]))
    return out


def visible_lines(meshes, view: View, pixel: float, crease: float = 24.0):
    """Outline and crease lines that can be seen, as picture-space polylines."""
    buffer = DepthBuffer(view, *bounds(meshes, view), pixel)
    toward = view.toward
    keep = math.cos(math.radians(crease))
    wanted = []
    for mesh in meshes:
        buffer.add(mesh)
        for a, b, na, nb in edges_of(mesh):
            la, lb = math.hypot(*na), math.hypot(*nb)
            if la < 1e-9 or lb < 1e-9:
                continue
            sharp = _dot(na, nb) < keep * la * lb
            fa, fb = _dot(na, toward) / la, _dot(nb, toward) / lb
            turning = (fa > 1e-6) != (fb > 1e-6)
            if (sharp and (fa > -1e-6 or fb > -1e-6)) or turning:
                wanted.append((mesh.points[a], mesh.points[b]))
    pieces = []
    for p, q in wanted:
        (x0, y0), (x1, y1) = view.flat(p), view.flat(q)
        z0, z1 = _dot(p, toward), _dot(q, toward)
        length = math.hypot(x1 - x0, y1 - y0)
        if length < 1e-6:
            continue
        steps = max(1, math.ceil(length / (1.5 * pixel)))
        run = None
        for s in range(steps):
            f = (s + 0.5) / steps
            if buffer.sees(x0 + f * (x1 - x0), y0 + f * (y1 - y0), z0 + f * (z1 - z0), 0.02):
                run = s if run is None else run
            elif run is not None:
                pieces.append((run / steps, s / steps, x0, y0, x1, y1))
                run = None
        if run is not None:
            pieces.append((run / steps, 1.0, x0, y0, x1, y1))
    segments = []
    for f, g, x0, y0, x1, y1 in pieces:
        segments.append(((x0 + f * (x1 - x0), y0 + f * (y1 - y0)), (x0 + g * (x1 - x0), y0 + g * (y1 - y0))))
    return join(_merge(segments))


def _merge(segments):
    """Unite overlapping pieces of the same straight line, so nothing is drawn twice."""
    lines = defaultdict(list)
    for (x0, y0), (x1, y1) in segments:
        if (x1, y1) < (x0, y0):
            x0, y0, x1, y1 = x1, y1, x0, y0
        n = math.hypot(x1 - x0, y1 - y0)
        ux, uy = (x1 - x0) / n, (y1 - y0) / n
        if ux < 1e-6:  # vertical: always upwards
            ux, uy = abs(ux), abs(uy)
        lines[round(ux, 3), round(uy, 3), round(uy * x0 - ux * y0, 2)].append(
            tuple(sorted(((ux * x0 + uy * y0, (x0, y0)), (ux * x1 + uy * y1, (x1, y1))))))
    out = []
    for pieces in lines.values():
        pieces.sort()
        (_, p), (end, q) = pieces[0]
        for (s, a), (e, b) in pieces[1:]:
            if s > end + 1e-6:
                out.append((p, q))
                p, end, q = a, e, b
            elif e > end:
                end, q = e, b
        out.append((p, q))
    return out


def join(segments, snap: float = 1e-3):
    """Drop duplicate segments and chain the rest into polylines."""
    def key(p):
        return round(p[0] / snap), round(p[1] / snap)

    where, links = {}, defaultdict(dict)
    for p, q in segments:
        a, b = key(p), key(q)
        if a == b:
            continue
        where.setdefault(a, p)
        where.setdefault(b, q)
        links[a][b] = links[b][a] = True
    lines = []
    starts = sorted(links, key=lambda k: len(links[k]) == 2)  # ends and junctions first, then closed loops
    for start in starts:
        while links[start]:
            line, here = [start], start
            while links[here]:
                back = line[-2] if len(line) > 1 else None
                nxt = min(links[here], key=lambda k: _bend(back, here, k))
                del links[here][nxt], links[nxt][here]
                line.append(nxt)
                here = nxt
                if len(links[here]) > 1:
                    break
            lines.append([where[k] for k in line])
    return lines


def _bend(back, here, nxt) -> float:
    if back is None:
        return 0.0
    ax, ay, bx, by = here[0] - back[0], here[1] - back[1], nxt[0] - here[0], nxt[1] - here[1]
    return abs(math.atan2(ax * by - ay * bx, ax * bx + ay * by))


def section_loops(mesh: Mesh, axis: int, at: float):
    """Closed outlines of the faces lying in the plane ``p[axis] == at``."""
    after = defaultdict(list)
    for t in mesh.triangles:
        if all(abs(mesh.points[i][axis] - at) < 1e-6 for i in t):
            for i in range(3):
                a, b = t[i], t[(i + 1) % 3]
                if a in after.get(b, ()):
                    after[b].remove(a)
                else:
                    after[a].append(b)
    loops = []
    for start in list(after):
        while after[start]:
            loop, here = [], start
            while after[here]:
                loop.append(mesh.points[here])
                here = after[here].pop()
            loops.append(loop)
    return loops


# --- shaded pictures ------------------------------------------------------------------

LIGHT = _unit((0.55, -0.45, 0.9))
FILL = _unit((-0.8, -0.5, 0.25))


def shade(meshes, view: View, pixel: float, sub: int = 2, background=(1.0, 1.0, 1.0), margin: float = 0.0):
    """Render ``[(mesh, (r, g, b) linear, alpha)]``. Returns ``(width, height, pixels)``.

    Only the nearest surface is kept, so alpha is not blended; pass see-through
    items last with alpha below 1 and they tint what is behind them.
    """
    solid = [(m, c) for m, c, alpha in meshes if alpha >= 1.0]
    glass = [(m, c, alpha) for m, c, alpha in meshes if alpha < 1.0]
    lo, hi = bounds([m for m, _, _ in meshes], view)
    lo, hi = (lo[0] - margin, lo[1] - margin), (hi[0] + margin, hi[1] + margin)
    fine = DepthBuffer(view, lo, hi, pixel / sub)
    colours = _paint(fine, solid)
    layers = []
    for m, c, alpha in glass:
        layer = DepthBuffer(view, lo, hi, pixel / sub)
        layers.append((layer, _paint(layer, [(m, c)]), alpha))
    w, h = fine.width // sub, fine.height // sub
    pixels = []
    for row in range(h - 1, -1, -1):
        for col in range(w):
            r = g = b = 0.0
            for dy in range(sub):
                for dx in range(sub):
                    q = (row * sub + dy) * fine.width + col * sub + dx
                    spot = colours[fine.owner[q]] if fine.owner[q] >= 0 else background
                    for layer, tint, alpha in layers:
                        if layer.owner[q] >= 0 and layer.depth[q] > fine.depth[q]:
                            t = tint[layer.owner[q]]
                            spot = tuple(alpha * t[i] + (1.0 - alpha) * spot[i] for i in range(3))
                    r, g, b = r + spot[0], g + spot[1], b + spot[2]
            n = sub * sub
            pixels.append((r / n, g / n, b / n))
    return w, h, pixels


def _paint(buffer: DepthBuffer, meshes):
    colours, first = [], 0
    for mesh, colour in meshes:
        buffer.add(mesh, first)
        first += len(mesh.triangles)
        for t in mesh.triangles:
            n = _normal(*(mesh.points[i] for i in t))
            size = math.hypot(*n) or 1.0
            n = (n[0] / size, n[1] / size, n[2] / size)
            level = 0.30 + 0.62 * max(0.0, _dot(n, LIGHT)) + 0.18 * max(0.0, _dot(n, FILL)) + 0.06 * n[2]
            colours.append(tuple(min(1.0, c * level) for c in colour))
    return colours


def linear(hex_colour: str) -> Vec:
    """'#rrggbb' to linear light."""
    return tuple((int(hex_colour[i:i + 2], 16) / 255.0) ** 2.2 for i in (1, 3, 5))
