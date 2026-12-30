"""Real cameras and projectors: their lenses, where they stand, and how to find out.

A projector is a camera run backwards, so both are handled the same way.

``Lens``  what a lens does to directions: focal length, middle, and how much straight lines bow
``View``  a lens at a place in the room
``Beam``  a projector found by looking at its own patterns. It needs no data sheet, and it does not
          mind a lens that throws its picture upwards, as nearly all of them do
"""

from __future__ import annotations

import math
from collections.abc import Sequence
from dataclasses import dataclass, replace

from sim.parallax import Tile, Wall
from sim.solve import levenberg_marquardt, solve_linear
from sim.vec import Mat, Vec, add, cross, dot, matmul, matvec, norm, rotation, scale, sub, transpose, unit

from .homography import Matrix, Point, from_points, invert, multiply

PixelOnWall = tuple[Point, Point]  # (metres right and up on a wall, pixels)
PixelInRoom = tuple[Vec, Point]  # (place in the room, pixels)


@dataclass(frozen=True)
class Lens:
    """Pixels count from the top left corner of the picture. ``k1`` and ``k2`` bow straight lines."""

    width: int
    height: int
    fx: float
    fy: float
    cx: float
    cy: float
    k1: float = 0.0
    k2: float = 0.0

    @classmethod
    def from_field(cls, width: int, height: int, field_h: float) -> Lens:
        """From the angle of view across, as data sheets give it. Good to a few per cent."""
        f = 0.5 * width / math.tan(0.5 * field_h)
        return cls(width, height, f, f, 0.5 * width, 0.5 * height)

    @classmethod
    def from_diagonal(cls, width: int, height: int, field_d: float) -> Lens:
        f = 0.5 * math.hypot(width, height) / math.tan(0.5 * field_d)
        return cls(width, height, f, f, 0.5 * width, 0.5 * height)

    def scaled(self, width: int, height: int) -> Lens:
        """The same lens with the picture made larger or smaller."""
        a, b = width / self.width, height / self.height
        return Lens(width, height, a * self.fx, b * self.fy, a * self.cx, b * self.cy, self.k1, self.k2)

    def to_pixel(self, x: float, y: float) -> Point:
        """From slopes to the right and down."""
        r2 = x * x + y * y
        bow = 1.0 + r2 * (self.k1 + r2 * self.k2)
        return self.fx * x * bow + self.cx, self.fy * y * bow + self.cy

    def slopes(self, p: Point) -> Point:
        """Back from a pixel to slopes, by a few rounds of correction."""
        u, v = (p[0] - self.cx) / self.fx, (p[1] - self.cy) / self.fy
        x, y = u, v
        if self.k1 or self.k2:
            for _ in range(12):
                r2 = x * x + y * y
                bow = 1.0 + r2 * (self.k1 + r2 * self.k2)
                x, y = u / bow, v / bow
        return x, y


@dataclass(frozen=True)
class View:
    """A camera in the room. ``axes`` point right, down and forward, as its picture sees them."""

    lens: Lens
    origin: Vec
    axes: Mat

    @classmethod
    def toward(cls, lens: Lens, origin: Vec, target: Vec) -> View:
        f = unit(sub(target, origin))
        r = unit(cross(f, (0.0, 0.0, 1.0)))
        return cls(lens, origin, (r, cross(f, r), f))

    def pixel(self, x: Vec) -> Point | None:
        rel = sub(x, self.origin)
        r, d, f = self.axes
        ahead = dot(rel, f)
        return self.lens.to_pixel(dot(rel, r) / ahead, dot(rel, d) / ahead) if ahead > 0.0 else None

    def ray(self, p: Point) -> Vec:
        x, y = self.lens.slopes(p)
        return unit(self.room((x, y, 1.0)))

    def room(self, d: Vec) -> Vec:
        """A direction in the camera's own axes, in the room's."""
        r, down, f = self.axes
        return add(add(scale(r, d[0]), scale(down, d[1])), scale(f, d[2]))

    def place(self, x: Vec) -> Vec:
        """A point in the camera's own axes, in the room's."""
        return add(self.origin, self.room(x))


@dataclass(frozen=True)
class Beam:
    """A projector: pixel ``(x, y)`` leaves ``origin`` along ``rays`` times ``(x, y, 1)``."""

    width: int
    height: int
    origin: Vec
    rays: Matrix  # its columns are directions in the room; the sum points forward, out of the lens

    @classmethod
    def from_tile(cls, tile: Tile) -> Beam:
        r, d, f = tile.axes
        a, b = math.tan(0.5 * tile.fov_h), math.tan(0.5 * tile.fov_v)
        x, y = scale(r, 2.0 * a / tile.width), scale(d, 2.0 * b / tile.height)
        middle = sub(f, add(scale(r, a), scale(d, b)))
        return cls(tile.width, tile.height, tile.origin, transpose((x, y, middle)))

    @classmethod
    def from_view(cls, view: View) -> Beam:
        n = view.lens
        r, d, f = view.axes
        middle = sub(f, add(scale(r, n.cx / n.fx), scale(d, n.cy / n.fy)))
        return cls(n.width, n.height, view.origin, transpose((scale(r, 1.0 / n.fx), scale(d, 1.0 / n.fy), middle)))

    @classmethod
    def from_wall(cls, width: int, height: int, origin: Vec, wall: Wall, to_pixel: Matrix) -> Beam:
        """From where the lens is and where its pixels land on one wall. No other data needed."""
        spot = transpose((wall.right, wall.up, sub(wall.corner, origin)))
        return cls(width, height, origin, _facing(multiply(spot, invert(to_pixel)), width, height, wall, origin))

    def scaled(self, width: int, height: int) -> Beam:
        """The same projector fed with a smaller picture, which it stretches. Quicker to draw."""
        a, b = self.width / width, self.height / height
        return Beam(width, height, self.origin, multiply(self.rays, ((a, 0.0, 0.0), (0.0, b, 0.0), (0.0, 0.0, 1.0))))

    def ray(self, x: float, y: float) -> Vec:
        return unit(matvec(self.rays, (x, y, 1.0)))

    def pixel(self, x: Vec) -> Point | None:
        a, b, w = matvec(invert(self.rays), sub(x, self.origin))
        return (a / w, b / w) if w > 0.0 else None

    def wall_to_pixel(self, wall: Wall) -> Matrix:
        """Metres on any wall to pixels. The divisor is positive in front of the lens."""
        return multiply(invert(self.rays), transpose((wall.right, wall.up, sub(wall.corner, self.origin))))

    def throw(self) -> float:
        """Distance over picture width on a screen square to the lens: the data sheet's throw ratio."""
        across, down, corner = transpose(self.rays)
        return abs(dot(corner, unit(cross(across, down)))) / (self.width * norm(across))


def _facing(rays: Matrix, width: int, height: int, wall: Wall, origin: Vec) -> Matrix:
    """A matrix fixes rays up to their sign. The middle one must run from the lens to the wall."""
    middle = matvec(rays, (0.5 * width, 0.5 * height, 1.0))
    away = dot(sub(origin, wall.corner), wall.normal)
    if dot(middle, wall.normal) * away > 0.0:
        rays = transpose(tuple(scale(c, -1.0) for c in transpose(rays)))  # type: ignore[arg-type]
    return rays


# --- finding a camera's place from marks on a wall ---------------------------------------------------

def _turned(axes: Mat, w: Vec) -> Mat:
    """``axes`` turned a little by the rotation vector ``w``."""
    r = rotation(w)
    return tuple(matvec(r, a) for a in axes)  # type: ignore[return-value]


def _squared(axes: Sequence[Vec]) -> Mat:
    """The nearest three directions at right angles to each other."""
    x, y = unit(axes[0]), unit(axes[1])
    half, side = unit(add(x, y)), unit(sub(x, y))  # shares the error between the two
    x, y = unit(add(half, side)), unit(sub(half, side))
    return x, y, cross(x, y)


def pose_on_wall(lens: Lens, wall: Wall, marks: Sequence[PixelOnWall]) -> tuple[View, float]:
    """Where a camera stands, from four or more marks whose place on the wall is known.

    Returns the camera and how far, in pixels, the marks lie from where it says they should.
    """
    straight = [lens.slopes(p) for _, p in marks]
    h = from_points([spot for spot, _ in marks], straight)
    columns = [tuple(h[i][j] for i in range(3)) for j in range(3)]
    size = 0.5 * (norm(columns[0]) + norm(columns[1]))  # type: ignore[arg-type]
    if sum(h[2][0] * u + h[2][1] * v + h[2][2] for (u, v), _ in marks) < 0.0:
        size = -size  # the wall is in front of the camera
    right, up, corner = (scale(c, 1.0 / size) for c in columns)  # type: ignore[arg-type]
    right, up, toward = _squared((right, up))  # the wall's three directions, in the camera's axes
    room = (wall.right, wall.up, wall.normal)
    # Camera axis k, in the room: how much of it lies along each of the wall's directions.
    axes: Mat = tuple(  # type: ignore[assignment]
        add(add(scale(room[0], right[k]), scale(room[1], up[k])), scale(room[2], toward[k])) for k in range(3))
    guess = View(lens, wall.corner, axes)
    guess = replace(guess, origin=sub(wall.corner, guess.room(corner)))
    return _polished(guess, [(wall.point(*spot), p) for spot, p in marks])


def _polished(view: View, marks: Sequence[PixelInRoom]) -> tuple[View, float]:
    """Move and turn a camera until marks land where they are seen."""
    def moved(x: Sequence[float]) -> View:
        return replace(view, origin=add(view.origin, (x[0], x[1], x[2])), axes=_turned(view.axes, (x[3], x[4], x[5])))

    def miss(x: Sequence[float]) -> list[float]:
        v, out = moved(x), []
        for place, (px, py) in marks:
            got = v.pixel(place) or (px + 1e4, py + 1e4)
            out += [got[0] - px, got[1] - py]
        return out

    x, cost = levenberg_marquardt(miss, [0.0] * 6, [1e-5] * 6)
    return moved(x), math.sqrt(cost / len(marks))


# --- finding a projector --------------------------------------------------------------------------------

def beam_from_points(width: int, height: int, pairs: Sequence[PixelInRoom]) -> tuple[Beam, float]:
    """A projector from places in the room and the pixel that lights each. Also the error in pixels.

    Six pairs are the least, and they must not all lie on one plane: from a flat wall alone, a
    projector far away with a narrow lens looks just like a near one with a wide lens.
    """
    if len(pairs) < 6:
        raise ValueError("six or more places are needed to find a projector")
    n = len(pairs)
    middle = scale(_total([p for p, _ in pairs]), 1.0 / n)
    size = max(1e-9, sum(norm(sub(p, middle)) for p, _ in pairs) / n)
    half = 0.5 * width
    ata, atb = [[0.0] * 11 for _ in range(11)], [0.0] * 11
    rows = []
    for p, (u, v) in pairs:
        x, y, z = scale(sub(p, middle), 1.0 / size)
        a, b = u / half - 1.0, v / half - height / width
        rows.append(((x, y, z), (a, b)))
        for row, want in (((x, y, z, 1.0, 0.0, 0.0, 0.0, 0.0, -a * x, -a * y, -a * z), a),
                          ((0.0, 0.0, 0.0, 0.0, x, y, z, 1.0, -b * x, -b * y, -b * z), b)):
            for i, ri in enumerate(row):
                atb[i] += ri * want
                for j, rj in enumerate(row):
                    ata[i][j] += ri * rj
    flat = ValueError("the places all lie on one plane: add some that do not, such as a board held up in the beam")
    if _thickness([p for p, _ in rows]) < 0.01:
        raise flat
    try:
        first = solve_linear(ata, atb)
    except ValueError:
        raise flat from None

    def miss(m: Sequence[float]) -> list[float]:
        out = []
        for (x, y, z), (a, b) in rows:
            w = m[8] * x + m[9] * y + m[10] * z + 1.0
            w = w if abs(w) > 1e-9 else 1e-9
            out += [half * ((m[0] * x + m[1] * y + m[2] * z + m[3]) / w - a),
                    half * ((m[4] * x + m[5] * y + m[6] * z + m[7]) / w - b)]
        return out

    m, cost = levenberg_marquardt(miss, first, [1e-6] * 11, cauchy=2.0)
    # Back from the scaled numbers: pixel = scaling * M * (place - middle) / size.
    left: Matrix = ((m[0], m[1], m[2]), (m[4], m[5], m[6]), (m[8], m[9], m[10]))
    to_pixels: Matrix = ((half, 0.0, half), (0.0, half, 0.5 * height), (0.0, 0.0, 1.0))
    inside = invert(left)
    origin = add(middle, scale(matvec(inside, (-m[3], -m[7], -1.0)), size))
    rays = multiply(inside, invert(to_pixels))
    ahead = sum(dot(matvec(rays, (u, v, 1.0)), sub(p, origin)) for p, (u, v) in pairs)
    if ahead < 0.0:
        rays = transpose(tuple(scale(c, -1.0) for c in transpose(rays)))  # type: ignore[arg-type]
    return Beam(width, height, origin, rays), math.sqrt(cost / n)


def _total(points: Sequence[Vec]) -> Vec:
    x, y, z = (math.fsum(p[i] for p in points) for i in range(3))
    return x, y, z


def _thickness(points: Sequence[Vec]) -> float:
    """Root mean square distance of a cloud from its best plane."""
    n = len(points)
    c = scale(_total(points), 1.0 / n)
    s = [[math.fsum((p[i] - c[i]) * (p[j] - c[j]) for p in points) / n for j in range(3)] for i in range(3)]
    # The smallest eigenvalue of a symmetric 3 x 3 matrix, in closed form.
    q = (s[0][0] + s[1][1] + s[2][2]) / 3.0
    p2 = sum((s[i][i] - q) ** 2 for i in range(3)) + 2.0 * (s[0][1] ** 2 + s[0][2] ** 2 + s[1][2] ** 2)
    if p2 <= 0.0:
        return math.sqrt(max(0.0, q))
    p = math.sqrt(p2 / 6.0)
    b = [[(s[i][j] - (q if i == j else 0.0)) / p for j in range(3)] for i in range(3)]
    det = (b[0][0] * (b[1][1] * b[2][2] - b[1][2] * b[2][1]) - b[0][1] * (b[1][0] * b[2][2] - b[1][2] * b[2][0])
           + b[0][2] * (b[1][0] * b[2][1] - b[1][1] * b[2][0]))
    angle = math.acos(max(-1.0, min(1.0, 0.5 * det))) / 3.0
    return math.sqrt(max(0.0, q + 2.0 * p * math.cos(angle + 2.0 * math.pi / 3.0)))


# --- finding a lens, from several looks at a flat board ----------------------------------------------------

def calibrate_lens(width: int, height: int, looks: Sequence[Sequence[PixelOnWall]],
                   bow: bool = True) -> tuple[Lens, float]:
    """The lens from three or more pictures of one flat board, tilted differently each time (Zhang 2000).

    Each look is a list of (metres on the board, pixels). Returns the lens and the error in pixels.
    """
    if len(looks) < 3:
        raise ValueError("three or more looks at the board are needed")
    middle = (0.5 * width, 0.5 * height)
    # With the middle assumed, two numbers are left: 1 / fx^2 and 1 / fy^2.
    ata, atb = [[0.0, 0.0], [0.0, 0.0]], [0.0, 0.0]
    for look in looks:
        h = from_points([b for b, _ in look], [(p[0] - middle[0], p[1] - middle[1]) for _, p in look])
        k = 1.0 / math.sqrt(sum(h[i][0] ** 2 + h[i][1] ** 2 for i in range(3)))
        a, b = ([k * h[i][j] for i in range(3)] for j in range(2))
        for row, want in (((a[0] * b[0], a[1] * b[1]), -a[2] * b[2]),
                          ((a[0] ** 2 - b[0] ** 2, a[1] ** 2 - b[1] ** 2), b[2] ** 2 - a[2] ** 2)):
            for i in range(2):
                atb[i] += row[i] * want
                for j in range(2):
                    ata[i][j] += row[i] * row[j]
    try:
        ix, iy = solve_linear(ata, atb)
    except ValueError:
        ix = iy = -1.0
    if ix <= 0.0 or iy <= 0.0:
        raise ValueError("the looks are too much alike: tilt the board more, and differently each time")
    lens = Lens(width, height, 1.0 / math.sqrt(ix), 1.0 / math.sqrt(iy), *middle)
    board = Wall((0.0, 0.0, 0.0), (1.0, 0.0, 0.0), (0.0, 0.0, 1.0), 1.0, 1.0)
    views = [pose_on_wall(lens, board, look)[0] for look in looks]
    count = sum(len(look) for look in looks)

    def unpacked(x: Sequence[float]) -> tuple[Lens, list[View]]:
        n = Lens(width, height, lens.fx * math.exp(x[0]), lens.fy * math.exp(x[1]), lens.cx + 100.0 * x[2],
                 lens.cy + 100.0 * x[3], x[4] if bow else 0.0, x[5] if bow else 0.0)
        return n, [View(n, add(v.origin, (q[0], q[1], q[2])), _turned(v.axes, (q[3], q[4], q[5])))
                   for v, q in ((v, x[6 + 6 * k:12 + 6 * k]) for k, v in enumerate(views))]

    def miss(x: Sequence[float]) -> list[float]:
        out = []
        for view, look in zip(unpacked(x)[1], looks):
            for spot, (px, py) in look:
                got = view.pixel(board.point(*spot)) or (px + 1e4, py + 1e4)
                out += [got[0] - px, got[1] - py]
        return out

    size = 6 + 6 * len(looks)
    x, cost = levenberg_marquardt(miss, [0.0] * size, [1e-6] * size, iterations=30,
                                  prior_sigma=[1.0, 1.0, 1.0, 1.0, 0.5, 0.5] + [1e3] * (size - 6))
    return unpacked(x)[0], math.sqrt(cost / count)


def turned_by(a: Mat, b: Mat) -> float:
    """The angle between two sets of axes, rad."""
    m = matmul(a, transpose(b))
    return math.acos(max(-1.0, min(1.0, 0.5 * (m[0][0] + m[1][1] + m[2][2] - 1.0))))
