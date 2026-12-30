"""What is behind the wall: flat pictures standing in a virtual hall.

Every surface is a rectangle with a picture on it. Seen from one eye through one wall, each is a
single matrix, so a whole hall takes about a dozen quick paint jobs and no graphics card.
They are painted from the farthest to the nearest.
"""

from __future__ import annotations

from collections.abc import Callable, Sequence
from dataclasses import dataclass, field

from sim.parallax import FRONT, GALLERY, TINTS, Wall
from sim.room import Box
from sim.vec import Vec, add, dist, dot, scale, sub

from .homography import (
    Matrix,
    Point,
    clipped,
    edge_distance,
    invert,
    metres_to_texture,
    multiply,
    overlap,
    wall_to_plane,
)
from .raster import Raster, Target, Texture, number, outline, paint


@dataclass(frozen=True)
class Panel:
    """A rectangle with a picture. Its ``place.normal`` points to the side it is seen from."""

    name: str
    place: Wall
    picture: Texture
    detail: float = 0.0  # how much it is worth looking at closely, 0 to 1

    @property
    def middle(self) -> Vec:
        return self.place.point(0.5 * self.place.width, 0.5 * self.place.height)


@dataclass(frozen=True)
class Detail:
    """A place that rewards a sharp picture: a face, a line of text, whoever is speaking."""

    name: str
    at: Vec
    weight: float
    radius: float  # m, about half its size


@dataclass
class VirtualScene:
    """Things to see through the wall. ``solids`` are groups of panels that hide what is behind them."""

    backdrop: list[Panel]
    solids: list[list[Panel]] = field(default_factory=list)
    background: tuple[int, int, int] = (10, 10, 12)

    def groups(self, eye: Vec) -> list[list[Panel]]:
        """Everything, farthest first, whichever way it faces."""
        def distance(group: Sequence[Panel]) -> float:
            return sum(dist(p.middle, eye) for p in group) / len(group)

        return [*([p] for p in self.backdrop), *sorted(self.solids, key=distance, reverse=True)]

    def panels(self, eye: Vec) -> list[Panel]:
        """Every panel that faces ``eye``, farthest first."""
        return [p for g in self.groups(eye) for p in g if dot(sub(eye, p.place.corner), p.place.normal) > 1e-6]

    def depth(self, wall: Wall) -> float:
        """Metres from the wall to the farthest thing behind it."""
        spots = [p.place.point(u, v) for g in [self.backdrop, *self.solids] for p in g
                 for u in (0.0, p.place.width) for v in (0.0, p.place.height)]
        return max((-dot(sub(x, wall.corner), wall.normal) for x in spots), default=0.0)

    def details(self) -> list[Detail]:
        """What a sharp patch could be pointed at, best first."""
        everything = [*self.backdrop, *(p for g in self.solids for p in g)]
        found = [Detail(p.name, p.middle, p.detail, 0.5 * max(p.place.width, p.place.height))
                 for p in everything if p.detail > 0.0]
        return sorted(found, key=lambda d: (-d.weight, d.name))

    def draw(self, target: Target, wall: Wall, eye: Vec, to_pixel: Matrix, backend: str | None = None,
             only: Sequence[Point] | None = None) -> int:
        """Paint the view from ``eye`` through ``wall`` into a projector's pixels. Returns the panels painted.

        ``to_pixel`` leads from metres on the wall to those pixels. Only the wall is painted, and only
        inside ``only``, a convex shape in metres on the wall. Whatever a nearer panel hides is skipped.
        """
        region: list[Point] = [(0.0, 0.0), (wall.width, 0.0), (wall.width, wall.height), (0.0, wall.height)]
        if only is not None:
            region = overlap(region, only)
            if not region:
                return 0
        shape = clipped(to_pixel, region, target.width, target.height)
        if shape is not None and not shape:
            return 0
        to_wall = invert(to_pixel)
        jobs: list[tuple[Texture | Raster, Matrix]] = [
            (Raster(1, 1, fill=self.background), multiply(metres_to_texture(wall.width, wall.height, 1, 1), to_wall))]
        for p in self.panels(eye):
            jobs.append((p.picture, multiply(
                metres_to_texture(p.place.width, p.place.height, p.picture.width, p.picture.height),
                wall_to_plane(wall, eye, p.place), to_wall)))
        first = 0
        if shape is not None:
            for k in range(len(jobs) - 1, 0, -1):
                edge = outline(*jobs[k])
                if edge is not None and all(edge_distance(edge, c) > 0.5 for c in shape):
                    first = k  # this one hides everything behind it
                    break
        for picture, h in jobs[first:]:
            paint(target, picture, h, shape, backend)
        return len(jobs) - first


# --- pictures to put on the panels ------------------------------------------------------------------

FONT = {  # 5 x 7 dots, one number for each row, the left dot is worth 16
    "A": (14, 17, 17, 31, 17, 17, 17), "B": (30, 17, 17, 30, 17, 17, 30), "C": (14, 17, 16, 16, 16, 17, 14),
    "D": (30, 17, 17, 17, 17, 17, 30), "E": (31, 16, 16, 30, 16, 16, 31), "F": (31, 16, 16, 30, 16, 16, 16),
    "G": (14, 17, 16, 23, 17, 17, 15), "H": (17, 17, 17, 31, 17, 17, 17), "I": (14, 4, 4, 4, 4, 4, 14),
    "J": (7, 2, 2, 2, 2, 18, 12), "K": (17, 18, 20, 24, 20, 18, 17), "L": (16, 16, 16, 16, 16, 16, 31),
    "M": (17, 27, 21, 21, 17, 17, 17), "N": (17, 25, 21, 19, 17, 17, 17), "O": (14, 17, 17, 17, 17, 17, 14),
    "P": (30, 17, 17, 30, 16, 16, 16), "Q": (14, 17, 17, 17, 21, 18, 13), "R": (30, 17, 17, 30, 20, 18, 17),
    "S": (15, 16, 16, 14, 1, 1, 30), "T": (31, 4, 4, 4, 4, 4, 4), "U": (17, 17, 17, 17, 17, 17, 14),
    "V": (17, 17, 17, 17, 17, 10, 4), "W": (17, 17, 17, 21, 21, 27, 17), "X": (17, 17, 10, 4, 10, 17, 17),
    "Y": (17, 17, 10, 4, 4, 4, 4), "Z": (31, 1, 2, 4, 8, 16, 31), "0": (14, 17, 19, 21, 25, 17, 14),
    "1": (4, 12, 4, 4, 4, 4, 14), "2": (14, 17, 1, 6, 8, 16, 31), "3": (30, 1, 1, 14, 1, 1, 30),
    "4": (2, 6, 10, 18, 31, 2, 2), "5": (31, 16, 30, 1, 1, 17, 14), "6": (14, 16, 16, 30, 17, 17, 14),
    "7": (31, 1, 2, 4, 8, 8, 8), "8": (14, 17, 17, 14, 17, 17, 14), "9": (14, 17, 17, 15, 1, 1, 14),
    ".": (0, 0, 0, 0, 0, 12, 12), ",": (0, 0, 0, 0, 12, 4, 8), "-": (0, 0, 0, 31, 0, 0, 0),
    "'": (12, 4, 8, 0, 0, 0, 0), ":": (0, 12, 12, 0, 12, 12, 0), " ": (0, 0, 0, 0, 0, 0, 0),
    "?": (14, 17, 1, 6, 4, 0, 4), "/": (1, 1, 2, 4, 8, 16, 16), "%": (24, 25, 2, 4, 8, 19, 3),
}


def write(picture: Raster, text: str, x: int, y: int, size: int, colour: Sequence[int]) -> int:
    """Letters ``7 * size`` pixels high, with their top left at ``x, y``. Returns where the next would start."""
    for letter in text.upper():
        for row, bits in enumerate(FONT.get(letter, FONT["?"])):
            for column in range(5):
                if bits >> (4 - column) & 1:
                    picture.fill(x + column * size, y + row * size, size, size, colour)
        x += 6 * size
    return x


def _shade(colour: Sequence[float], lit: float) -> tuple[int, int, int]:
    r, g, b = (round(number(lit * c)) for c in colour)
    return r, g, b


def grid(width: float, height: float, colour: Sequence[float], per_metre: int = 160, pitch: float = 0.5) -> Raster:
    """A plain surface with fine lines every half metre, so that perspective shows."""
    w, h = max(2, round(width * per_metre)), max(2, round(height * per_metre))
    out = Raster(w, h, fill=_shade(colour, 1.0))
    line, thick = _shade(colour, 0.42), max(1, round(0.018 * per_metre))
    for k in range(int(width / pitch) + 1):
        out.fill(round(k * pitch * per_metre) - thick // 2, 0, thick, h, line)
    for k in range(int(height / pitch) + 1):
        out.fill(0, h - round(k * pitch * per_metre) - thick // 2, w, thick, line)
    return out


LINES = ("THE WALL IS A WINDOW", "THE STAFF STANDS STILL", "THE SHARP PART FOLLOWS YOU",
         "READ ME FROM THREE METRES", "IF YOU CAN READ THIS LINE THE SHARP PICTURE IS ON IT",
         "AND THIS ONE NEEDS ALL OF ITS PIXELS AND A STEADY HAND ON THE FOCUS")


def scroll(per_metre: int = 640, width: float = 0.9, height: float = 0.6) -> Raster:
    """A page of small text: the hardest thing to show, and the first thing eyes go to."""
    w, h = round(width * per_metre), round(height * per_metre)
    out = Raster(w, h, fill=_shade((0.80, 0.76, 0.66), 1.0))
    ink, y = _shade((0.05, 0.04, 0.03), 1.0), h // 14
    for line in LINES:
        size = max(1, int(w * 0.9 / (6 * len(line))))
        write(out, line, w // 20, y, size, ink)
        y += round((7 + 5) * size + 0.03 * h)
    return out


# --- the hall used by the study, the demo and the tests ---------------------------------------------

EAST, NORTH, UP = (1.0, 0.0, 0.0), (0.0, 1.0, 0.0), (0.0, 0.0, 1.0)


def box_panels(name: str, middle: Vec, size: Vec, colour: Sequence[float], per_metre: int = 160,
               detail: float = 0.0) -> list[Panel]:
    """The six faces of a block, each a little lighter or darker by the way it faces."""
    out = []
    for right, up, wide, high, lit in (
            (EAST, UP, 0, 2, 0.80), (scale(EAST, -1.0), UP, 0, 2, 0.60), (NORTH, UP, 1, 2, 0.70),
            (scale(NORTH, -1.0), UP, 1, 2, 0.55), (EAST, NORTH, 0, 1, 1.00), (EAST, scale(NORTH, -1.0), 0, 1, 0.45)):
        side = Wall(middle, right, up, 1.0, 1.0).normal
        depth = 0.5 * abs(dot(side, size))
        middle_of_face = add(middle, scale(side, depth))
        corner = sub(sub(middle_of_face, scale(right, 0.5 * size[wide])), scale(up, 0.5 * size[high]))
        picture = grid(size[wide], size[high], [lit * c for c in colour], per_metre, 0.25)
        out.append(Panel(name, Wall(corner, right, up, size[wide], size[high]), Texture(picture),
                         detail if side[1] < -0.5 else 0.0))
    return out


def hall(wall: Wall = FRONT, depth: float = 4.0, per_metre: int = 160, text_per_metre: int = 640) -> VirtualScene:
    """The plain hall and three blocks of the parallax study, and a page of text hanging in it."""
    r, u, deep = wall.right, wall.up, scale(wall.normal, -1.0)
    c, w, h = wall.corner, wall.width, wall.height

    def inside(x: float, y: float, z: float) -> Vec:
        """Metres along the wall, behind it, and up."""
        return add(c, add(add(scale(r, x), scale(deep, y)), scale(u, z)))

    def panel(name: str, corner: Vec, right: Vec, up: Vec, wide: float, high: float, lit: float) -> Panel:
        picture = grid(wide, high, (0.60 * lit, 0.60 * lit, 0.59 * lit), per_metre)
        return Panel(name, Wall(corner, right, up, wide, high), Texture(picture))

    out = scale(deep, -1.0)
    shell = [panel("far wall", inside(0.0, depth, 0.0), r, u, w, h, 0.62),
             panel("floor", c, r, deep, w, depth, 0.85),
             panel("ceiling", inside(0.0, depth, h), r, out, w, depth, 0.95),
             panel("left side", c, deep, u, depth, h, 0.75),
             panel("right side", inside(w, depth, 0.0), out, u, depth, h, 0.58)]
    solids = []
    if r == EAST:  # the blocks' faces are lined up with the front wall
        for b in GALLERY.objects:
            if isinstance(b, Box) and b.center[0] + b.size[0] < w and b.center[1] + b.size[1] < depth:
                solids.append(box_panels(b.name, inside(*b.center), b.size, TINTS[b.name], per_metre,
                                         0.5 if b.name == "tall" else 0.2))
    page = Wall(inside(0.5 * w - 0.45, 1.2, 1.35), r, u, 0.9, 0.6)
    solids.append([Panel("scroll", page, Texture(scroll(text_per_metre)), 1.0)])
    return VirtualScene(shell, solids)


def living_room(wall: Wall, depth: float = 2.5, per_metre: int = 200, text_per_metre: int = 900) -> VirtualScene:
    """A hall made for one home projector's picture, whatever its size and place.

    Something stands close behind the wall, something far back, and a page of small text hangs in the middle.
    So a step to the side shows at once whether the depth is right.
    """
    r, u, deep = wall.right, wall.up, scale(wall.normal, -1.0)
    w, h = wall.width, wall.height

    def inside(x: float, y: float, z: float) -> Vec:
        return add(wall.corner, add(add(scale(r, x), scale(deep, y)), scale(u, z)))

    def side(name: str, corner: Vec, right: Vec, up: Vec, wide: float, high: float, lit: float,
             tint: Sequence[float] = (0.60, 0.60, 0.59)) -> Panel:
        picture = grid(wide, high, [lit * c for c in tint], per_metre, 0.25)
        return Panel(name, Wall(corner, right, up, wide, high), Texture(picture))

    out = scale(deep, -1.0)
    shell = [side("far wall", inside(0.0, depth, 0.0), r, u, w, h, 0.55),
             side("floor", wall.corner, r, deep, w, depth, 0.85),
             side("ceiling", inside(0.0, depth, h), r, out, w, depth, 0.95),
             side("left side", wall.corner, deep, u, depth, h, 0.72),
             side("right side", inside(w, depth, 0.0), out, u, depth, h, 0.60)]
    solids = []
    for name, x, y, wide, high, tint, detail in (
            ("post", 0.20, 0.35, 0.10, 0.70, (0.80, 0.34, 0.15), 0.3),
            ("pillar", 0.80, 0.55, 0.13, 0.85, (0.16, 0.42, 0.70), 0.3),
            ("box", 0.52, 0.80, 0.22, 0.25, (0.25, 0.60, 0.32), 0.2)):
        solids.append(_block(name, inside, r, u, deep, (x * w, y * depth), wide * h, high * h, tint, per_metre, detail))
    page = Wall(inside(0.5 * w - 0.24 * h, 0.30 * depth, 0.42 * h), r, u, 0.48 * h, 0.32 * h)
    solids.append([Panel("page", page, Texture(scroll(text_per_metre, page.width, page.height)), 1.0)])
    return VirtualScene(shell, solids)


def _block(name: str, inside: Callable[[float, float, float], Vec], r: Vec, u: Vec, deep: Vec,
           at: tuple[float, float], wide: float, high: float, tint: Sequence[float], per_metre: int,
           detail: float) -> list[Panel]:
    """A square block standing on the floor, lined up with the wall. It cannot be seen from below or behind."""
    x, y, half, back = *at, 0.5 * wide, scale(deep, -1.0)
    faces = ((inside(x - half, y - half, 0.0), r, u, wide, high, 1.00, detail),  # towards the viewer
             (inside(x - half, y + half, 0.0), back, u, wide, high, 0.62, 0.0),  # its left
             (inside(x + half, y - half, 0.0), deep, u, wide, high, 0.74, 0.0),  # its right
             (inside(x - half, y - half, high), r, deep, wide, wide, 1.20, 0.0))  # its top
    return [Panel(name, Wall(c, a, b, m, n), Texture(grid(m, n, [min(1.0, lit * t) for t in tint], per_metre, 0.1)), d)
            for c, a, b, m, n, lit, d in faces]


def blank(wall: Wall, colour: Sequence[int] = (255, 255, 255)) -> VirtualScene:
    """One even colour over the whole wall, for looking at seams."""
    return VirtualScene([Panel("wall", wall, Texture(Raster(8, 8, fill=colour)))])
