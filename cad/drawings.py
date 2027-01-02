"""Dimensioned drawings on A3 sheets, as SVG.

A sheet is measured in millimetres of paper. Views are laid out on a grid at the
largest standard scale that fits, each with its own label, so nothing depends on
knowing which projection convention was used.
"""

from __future__ import annotations

import math
from dataclasses import dataclass, field
from html import escape

from sim.versions import SHEETS

from .kernel import Mesh, Solid, box
from .parts import MATERIALS, Dim, Hole, Part, grams, solid, values
from .views import VIEWS, DepthBuffer, View, bounds, section_loops, visible_lines

WIDTH, HEIGHT = 420.0, 297.0
EDGE = 8.0
FOOT = 46.0  # notes and title block
SCALES = [(5, "5:1"), (4, "4:1"), (3, "3:1"), (2, "2:1"), (1.5, "3:2"), (1, "1:1"), (0.75, "3:4"), (0.5, "1:2"),
          (0.4, "1:2.5"), (0.25, "1:4"), (0.2, "1:5"), (0.1, "1:10")]
INK, DIM, FAINT, CUT = "#191919", "#1d5fa8", "#8a8f96", "#c9d3de"
FONT = "Helvetica,Arial,sans-serif"
TEXT = 3.1
STEP = 6.0  # between stacked dimension lines
FIRST = 7.0  # from the view to its first dimension line

LABELS = {"top": "from above", "bottom": "from below", "front": "from -y", "back": "from +y",
          "right": "from +x, the beam side", "left": "from -x", "iso": "", "iso_low": "from below", "iso_back": ""}


def number(v: float) -> str:
    return f"{v + 1e-9:.2f}".rstrip("0").rstrip(".")


class Paper:
    """SVG in millimetres."""

    def __init__(self, title: str, description: str, width: float = WIDTH, height: float = HEIGHT):
        w, h = round(3 * width), round(3 * height)
        self.parts = [
            f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {w} {h}" '
            f'width="{width:g}mm" height="{height:g}mm" role="img" '
            f'font-family="{FONT}">',
            f"<title>{escape(title)}</title><desc>{escape(description)}</desc>",
            f'<rect width="{w}" height="{h}" fill="#ffffff"/><g transform="scale(3)">']

    def path(self, lines, stroke=INK, width=0.3, fill="none", close=False, dash=""):
        d = "".join("M" + "L".join(f"{x:.2f} {y:.2f}" for x, y in line) + ("Z" if close else "") for line in lines)
        extra = f' stroke-dasharray="{dash}"' if dash else ""
        rule = ' fill-rule="evenodd"' if fill != "none" else ""
        if d:
            self.parts.append(f'<path d="{d}" fill="{fill}"{rule} stroke="{stroke}" stroke-width="{width}" '
                              f'stroke-linecap="round" stroke-linejoin="round"{extra}/>')

    def text(self, x, y, s, size=TEXT, fill=INK, anchor="middle", turn=0.0, weight="normal", halo=True):
        around = f' transform="rotate({turn:g} {x:.2f} {y:.2f})"' if turn else ""
        edge = ' stroke="#ffffff" stroke-width="1" paint-order="stroke" stroke-linejoin="round"' if halo else ""
        self.parts.append(f'<text x="{x:.2f}" y="{y:.2f}" font-size="{size}" fill="{fill}" text-anchor="{anchor}" '
                          f'font-weight="{weight}"{around}{edge}>{escape(s)}</text>')

    def rect(self, x, y, w, h, fill="none", stroke=INK, width=0.3):
        self.parts.append(f'<rect x="{x:.2f}" y="{y:.2f}" width="{w:.2f}" height="{h:.2f}" fill="{fill}" '
                          f'stroke="{stroke}" stroke-width="{width}"/>')

    def arrow(self, x, y, dx, dy, size=1.9):
        """Filled arrow head at (x, y) pointing along (dx, dy)."""
        n = math.hypot(dx, dy)
        ux, uy = dx / n * size, dy / n * size
        self.path([[(x, y), (x - ux - 0.28 * uy, y - uy + 0.28 * ux), (x - ux + 0.28 * uy, y - uy - 0.28 * ux)]],
                  stroke="none", fill=DIM, close=True, width=0)

    def svg(self) -> str:
        return "\n".join(self.parts) + "\n</g></svg>\n"


@dataclass
class Panel:
    """One view of the part before it is put on the paper."""

    name: str
    view: View
    mesh: Mesh
    label: str
    cut: tuple | None = None
    marks: list = field(default_factory=list)
    lo: tuple = (0.0, 0.0)
    hi: tuple = (0.0, 0.0)

    def __post_init__(self):
        self.lo, self.hi = bounds([self.mesh], self.view)

    def room(self, scale: float) -> tuple[float, float, float, float]:
        """Paper needed on the left, right, top and bottom of the outline."""
        need = dict.fromkeys(("left", "right", "top", "bottom"), 3.0)
        for side in need:
            count = sum(isinstance(m, Dim) and m.side == side for m in self.marks)
            if count:
                need[side] = FIRST + STEP * (count - 1) + 4.0
        for m in self.marks:
            if isinstance(m, Dim):
                continue
            x, y = self.view.flat(m.centre if isinstance(m, Hole) else m.at)
            tx, ty = (x * scale + m.to[0], y * scale + m.to[1])
            wide = 0.52 * TEXT * len(m.text) + 3
            right = tx + (wide if m.to[0] >= 0 else 0) - self.hi[0] * scale
            left = self.lo[0] * scale - (tx - (wide if m.to[0] < 0 else 0))
            need["right"], need["left"] = max(need["right"], right), max(need["left"], left)
            need["top"] = max(need["top"], ty + 3 - self.hi[1] * scale)
            need["bottom"] = max(need["bottom"], self.lo[1] * scale - ty + 3)
        need["bottom"] += 7.0  # label
        return need["left"], need["right"], need["top"], need["bottom"]


def half(body: Solid, axis: int, at: float, keep_above: bool) -> Solid:
    lo, hi = [c - 1.0 for c in body.lo], [c + 1.0 for c in body.hi]
    (lo if keep_above else hi)[axis] = at
    return body & box(tuple(lo), tuple(hi))


# Looking at a section: along +y, or down, or from +x.
SECTION_VIEW = {"x": ("right", False), "y": ("front", True), "z": ("top", False)}


def panels(part: Part) -> list[list[Panel]]:
    sheet = part.sheet(values(part.name))
    body = solid(part.name)
    whole = body.mesh()
    rows = []
    for row in sheet.views:
        out = []
        for name in row:
            marks = [m for m in sheet.marks if m.view == name]
            if name in VIEWS:
                out.append(Panel(name, VIEWS[name], whole, LABELS[name], None, marks))
            else:
                axis, at = sheet.cuts[name]
                view, above = SECTION_VIEW[axis]
                mesh = half(body, "xyz".index(axis), at, above).mesh()
                out.append(Panel(name, VIEWS[view], mesh, f"section at {axis} = {number(at)}", (axis, at), marks))
        rows.append(out)
    return rows


def fit(rows) -> tuple[float, str, list, list]:
    """Largest scale at which the grid of views fits, with rows and columns lined up."""
    usable = WIDTH - 2 * EDGE - 4, HEIGHT - 2 * EDGE - FOOT - 6
    for scale, name in SCALES:
        rooms = [[p.room(scale) for p in row] for row in rows]
        columns = []  # (left room, outline, right room), shared by everything in the column
        for k in range(max(map(len, rows))):
            cells = [(rows[r][k], rooms[r][k]) for r in range(len(rows)) if k < len(rows[r])]
            columns.append((max(m[0] for _, m in cells), scale * max(p.hi[0] - p.lo[0] for p, _ in cells),
                            max(m[1] for _, m in cells)))
        heights = [(max(m[2] for m in rooms[r]), scale * max(p.hi[1] - p.lo[1] for p in rows[r]),
                    max(m[3] for m in rooms[r])) for r in range(len(rows))]
        if sum(map(sum, columns)) <= usable[0] and sum(map(sum, heights)) <= usable[1]:
            return scale, name, columns, heights
    raise ValueError("the views do not fit on the sheet at any scale")


def draw(part: Part) -> str:
    rows = panels(part)
    scale, scale_name, columns, heights = fit(rows)
    mesh = solid(part.name).mesh()
    paper = Paper(f"Technostaff: {part.title}",
                  f"Dimensioned drawing of {part.name}, scale {scale_name}, millimetres")
    paper.rect(EDGE, EDGE, WIDTH - 2 * EDGE, HEIGHT - 2 * EDGE, width=0.5)
    spare_x = (WIDTH - 2 * EDGE - sum(map(sum, columns))) / (len(columns) + 1)
    spare_y = (HEIGHT - 2 * EDGE - FOOT - sum(map(sum, heights))) / (len(heights) + 1)
    y = EDGE + spare_y
    for row, tall in zip(rows, heights):
        x = EDGE + spare_x
        for p, wide in zip(row, columns):
            ox = x + wide[0] + 0.5 * wide[1] - 0.5 * scale * (p.lo[0] + p.hi[0])
            oy = y + tall[0] + 0.5 * tall[1] + 0.5 * scale * (p.lo[1] + p.hi[1])
            _panel(paper, p, scale, ox, oy)
            x += sum(wide) + spare_x
        y += sum(tall) + spare_y
    _foot(paper, part, mesh, scale_name)
    return paper.svg()


def _panel(paper: Paper, p: Panel, scale: float, ox: float, oy: float) -> None:
    def put(q):
        x, y = p.view.flat(q) if len(q) == 3 else q
        return ox + scale * x, oy - scale * y

    if p.cut:
        axis, at = "xyz".index(p.cut[0]), p.cut[1]
        loops = [[put(q) for q in loop] for loop in section_loops(p.mesh, axis, at)]
        paper.path(loops, stroke="none", fill="#eef2f6", close=True, width=0)
        paper.path(hatch(loops), stroke=CUT, width=0.18)
    span = max(p.hi[0] - p.lo[0], p.hi[1] - p.lo[1])
    lines = visible_lines([p.mesh], p.view, span / 1100)
    paper.path([[put(q) for q in line] for line in lines], width=0.3)
    x0, x1 = ox + scale * p.lo[0], ox + scale * p.hi[0]
    y0, y1 = oy - scale * p.hi[1], oy - scale * p.lo[1]
    stacked = dict.fromkeys(("left", "right", "top", "bottom"), 0)
    for m in p.marks:
        if isinstance(m, Dim):
            away = FIRST + STEP * stacked[m.side]
            stacked[m.side] += 1
            _dimension(paper, m, put(m.a), put(m.b), scale, (x0, y0, x1, y1), away)
        else:
            _leader(paper, m, put, scale)
    below = p.room(scale)[3]
    title = f"Section {p.name}-{p.name}" if p.cut else ""
    label = ", ".join(s for s in (title, p.label.replace("section ", "")) if s)
    if label:
        paper.text(0.5 * (x0 + x1), y1 + below - 2.0, label[0].upper() + label[1:], fill=FAINT)


def _dimension(paper, m: Dim, a, b, scale, frame, away) -> None:
    x0, y0, x1, y1 = frame
    if m.along == "h":
        a, b = sorted((a, b))
        line = y1 + away if m.side == "bottom" else y0 - away
        size = (b[0] - a[0]) / scale
        gap = 1.0 if line > a[1] else -1.0
        paper.path([[(q[0], q[1] + gap), (q[0], line + 1.2 * gap)] for q in (a, b)], stroke=DIM, width=0.13)
        ends, direction = ((a[0], line), (b[0], line)), (1.0, 0.0)
        middle, turn = (0.5 * (a[0] + b[0]), line - 1.0), 0.0
    else:
        a, b = sorted((a, b), key=lambda q: q[1])
        line = x1 + away if m.side == "right" else x0 - away
        size = (b[1] - a[1]) / scale
        gap = 1.0 if line > a[0] else -1.0
        paper.path([[(q[0] + gap, q[1]), (line + 1.2 * gap, q[1])] for q in (a, b)], stroke=DIM, width=0.13)
        ends, direction = ((line, a[1]), (line, b[1])), (0.0, 1.0)
        middle, turn = (line - 1.0, 0.5 * (a[1] + b[1])), -90.0
    words = m.text.format(number(size))
    length = size * scale
    needed = 0.52 * TEXT * len(words)
    inside = length > 5.0
    out = 0.0 if inside else 4.0
    (ax, ay), (bx, by) = ends
    ux, uy = direction
    paper.path([[(ax - out * ux, ay - out * uy), (bx + out * ux, by + out * uy)]], stroke=DIM, width=0.18)
    paper.arrow(ax, ay, -ux if inside else ux, -uy if inside else uy)
    paper.arrow(bx, by, ux if inside else -ux, uy if inside else -uy)
    if needed > length - 1.0:  # too long for its own line: set it past the end
        if turn:
            middle = (middle[0], by + max(out, 1.5) + 0.5 * needed + 1.0)
        else:
            middle = (bx + max(out, 1.5) + 0.5 * needed + 1.0, middle[1])
    paper.text(*middle, words, fill=DIM, turn=turn)


def _leader(paper, m, put, scale) -> None:
    x, y = put(m.centre if isinstance(m, Hole) else m.at)
    tx, ty = x + m.to[0], y - m.to[1]
    n = math.hypot(tx - x, ty - y)
    ux, uy = (tx - x) / n, (ty - y) / n
    rim = 0.5 * m.dia * scale if isinstance(m, Hole) else 0.0
    sx, sy = x + rim * ux, y + rim * uy
    shelf = 2.0 if m.to[0] >= 0 else -2.0
    paper.path([[(sx, sy), (tx, ty), (tx + shelf, ty)]], stroke=DIM, width=0.18)
    paper.arrow(sx, sy, -ux, -uy)
    paper.text(tx + 1.5 * shelf, ty + 1.05, m.text, fill=DIM, anchor="start" if shelf > 0 else "end")


def hatch(loops, gap: float = 1.6):
    """45 degree lines inside a set of outlines, by even-odd crossings."""
    pts = [(x + y, x - y) for loop in loops for x, y in loop]
    if not pts:
        return []
    out = []
    lo, hi = min(q[1] for q in pts), max(q[1] for q in pts)
    for k in range(math.ceil(lo / gap), math.floor(hi / gap) + 1):
        level = (k + 0.137) * gap
        hits = []
        for loop in loops:
            for (x0, y0), (x1, y1) in zip(loop, (*loop[1:], loop[0])):
                s0, s1 = x0 - y0, x1 - y1
                if (s0 > level) != (s1 > level):
                    f = (level - s0) / (s1 - s0)
                    hits.append(x0 + y0 + f * (x1 + y1 - x0 - y0))
        hits.sort()
        for a, b in zip(hits[::2], hits[1::2]):
            out.append([(0.5 * (a + level), 0.5 * (a - level)), (0.5 * (b + level), 0.5 * (b - level))])
    return out


def _gap(p, a, b, c) -> float:
    """Distance from a point to a triangle."""
    def minus(u, v):
        return (u[0] - v[0], u[1] - v[1], u[2] - v[2])

    def dot(u, v):
        return u[0] * v[0] + u[1] * v[1] + u[2] * v[2]

    ab, ac = minus(b, a), minus(c, a)
    n = (ab[1] * ac[2] - ab[2] * ac[1], ab[2] * ac[0] - ab[0] * ac[2], ab[0] * ac[1] - ab[1] * ac[0])
    size = dot(n, n)
    ap = minus(p, a)
    if size > 1e-18:
        high = dot(ap, n) / size
        foot = tuple(ap[i] - high * n[i] for i in range(3))
        d00, d01, d11, d20, d21 = dot(ab, ab), dot(ab, ac), dot(ac, ac), dot(foot, ab), dot(foot, ac)
        v, w = (d11 * d20 - d01 * d21) / size, (d00 * d21 - d01 * d20) / size
        if v >= 0 and w >= 0 and v + w <= 1:
            return abs(high) * math.sqrt(size)
    best = math.inf
    for q, r in ((a, b), (b, c), (c, a)):
        e = minus(r, q)
        t = max(0.0, min(1.0, dot(minus(p, q), e) / (dot(e, e) or 1.0)))
        best = min(best, math.dist(p, tuple(q[i] + t * e[i] for i in range(3))))
    return best


def on_surface(mesh: Mesh, p, slack: float = 0.03) -> bool:
    for t in mesh.triangles:
        corners = [mesh.points[i] for i in t]
        if all(min(c[i] for c in corners) - slack <= p[i] <= max(c[i] for c in corners) + slack for i in range(3)):
            if _gap(p, *corners) <= slack:
                return True
    return False


def misplaced(part: Part) -> list[str]:
    """Marks that do not touch the part, or point at something the view cannot show."""
    bad = []
    for p in (p for row in panels(part) for p in row):
        if not p.marks:
            continue
        span = max(p.hi[0] - p.lo[0], p.hi[1] - p.lo[1])
        buffer = DepthBuffer(p.view, p.lo, p.hi, span / 500)
        buffer.add(p.mesh)

        def shown(q):
            return buffer.sees(*p.view.flat(q), sum(q[i] * p.view.toward[i] for i in range(3)), 0.1)

        for m in p.marks:
            where = f"{part.name}, view {p.name}: {m.text}"
            if isinstance(m, Dim):
                bad += [f"{where}: {q} is off the part" for q in (m.a, m.b) if not on_surface(p.mesh, q)]
            elif isinstance(m, Hole):
                x, y = p.view.flat(m.centre)
                deep = sum(m.centre[i] * p.view.toward[i] for i in range(3))
                rim = [q for q in p.mesh.points if abs(math.dist(p.view.flat(q), (x, y)) - m.dia / 2) < 0.02
                       and abs(sum(q[i] * p.view.toward[i] for i in range(3)) - deep) < 0.05]
                if len(rim) < 6:
                    bad.append(f"{where}: no round edge of that size at {m.centre}")
                elif not any(shown(q) for q in rim):
                    bad.append(f"{where}: hidden in this view")
            elif not on_surface(p.mesh, m.at):
                bad.append(f"{where}: {m.at} is off the part")
            elif not shown(m.at):
                bad.append(f"{where}: hidden in this view")
    return bad


PROCESS = {"print": "3D print", "melt": "3D print in metal", "cnc": "CNC", "cut": "laser or waterjet cut",
           "stock": "cut and drill stock"}


def _foot(paper: Paper, part: Part, mesh: Mesh, scale_name: str) -> None:
    top = HEIGHT - EDGE - FOOT
    left, right = EDGE, WIDTH - EDGE
    split = right - 172.0
    paper.path([[(left, top), (right, top)], [(split, top), (split, HEIGHT - EDGE)]], width=0.3)
    notes = [f"Fit that matters: {part.fit}."] if part.fit else []
    notes += part.sheet(values(part.name)).notes
    if part.instead:
        notes.append(f"Instead: {part.instead}.")
    if part.process == "print":
        notes.append("Untoleranced sizes ±0.2. Break sharp edges.")
    elif part.process == "melt":
        notes.append("Untoleranced sizes as printed: ±0.3, and ±0.4% above 100 mm. Break sharp edges.")
    else:
        notes.append("Untoleranced sizes ±0.1 machined, ±0.2 cut. Break sharp edges 0.2 to 0.4.")
    for k, line in enumerate(notes):
        paper.text(left + 5, top + 8 + 5.4 * k, line, anchor="start", halo=False)
    size = " × ".join(number(round(s, 1)) for s in mesh.size)
    each = grams(part, mesh)
    cells = [("Material", MATERIALS[part.material].title), ("Made by", PROCESS[part.process]),
             ("Quantity", str(part.qty)), ("Weight each", f"{each:.0f} g" if each >= 10 else f"{each:.1f} g"),
             ("Overall", f"{size} mm"), ("Scale on A3", scale_name)]
    paper.text(split + 5, top + 10.5, part.title, size=6.0, anchor="start", weight="bold", halo=False)
    design, fitted = SHEETS[part.name]
    paper.text(right - 5, top + 10.5, f"Technostaff {design}", size=3.6, anchor="end", weight="bold", halo=False)
    paper.text(right - 5, top + 16.5, fitted, size=2.8, fill=FAINT, anchor="end", halo=False)
    paper.text(split + 5, top + 16.5, f"cad/scad/{part.name}.scad", size=2.8, fill=FAINT, anchor="start",
               halo=False)
    for k, (name, value) in enumerate(cells):
        x = split + 5 + 56 * (k % 3)
        y = top + 25 + 11 * (k // 3)
        paper.text(x, y, name, size=2.5, fill=FAINT, anchor="start", halo=False)
        paper.text(x, y + 4.6, value, size=3.2, anchor="start", halo=False)
