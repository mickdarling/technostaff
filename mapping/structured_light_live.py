"""Real structured light: a projector shows stripes, a camera looks, and every camera pixel learns its projector pixel.

1. ``PatternSet``   the pictures to show: Gray code with its inverse, four shifted waves, white and black
2. ``decode``       from the camera's pictures to pairs of camera and projector pixels
3. ``flat_wall``    one matrix for a flat wall, and how flat the wall really is
4. ``scan_room``    three-dimensional points by triangulation, the planes among them, and a mesh
5. ``write_obj``, ``write_ply``  the mesh for Blender and everything else
6. ``measure_lag``  how long the projector and the camera take, from a flickering patch

A real projector and camera come in through two small interfaces, ``Screen`` and ``Eye``. The tests
put a made-up room behind them (``mapping/synthetic.py``), so all of this runs without hardware.
"""

from __future__ import annotations

import math
import random
import time
from collections.abc import Callable, Iterable, Sequence
from dataclasses import dataclass, field
from pathlib import Path
from typing import Protocol

from sim.parallax import Wall
from sim.recovery import Plane, Vertex, find_planes
from sim.structured_light import gray_decode, gray_encode, triangulate
from sim.vec import Vec, add, along, cross, dist, dot, norm, scale, sub, unit

from .homography import Matrix, Point, apply, from_points, invert, multiply
from .lens import Beam, View
from .raster import Raster, light, np, number

LIGHT = tuple(light(n) for n in range(256))


# --- 1. the pictures to show ----------------------------------------------------------------------------

@dataclass(frozen=True)
class PatternSet:
    """Stripes that number every projector pixel, first across and then down.

    The Gray code names a cell ``cell`` pixels wide. Waves two cells long then place each spot inside
    it. The waves are even in *light*, so they are drawn through the projector's curve.
    """

    width: int
    height: int
    cell: int = 8
    steps: int = 4

    def __post_init__(self) -> None:
        if self.cell < 2 or self.steps < 3:
            raise ValueError("cells need two pixels or more, and waves three steps or more")

    def planes(self, size: int) -> int:
        """Gray code pictures needed for this many pixels."""
        return max(1, (math.ceil(size / self.cell) - 1).bit_length())

    @property
    def names(self) -> list[str]:
        out = ["white", "black"]
        for axis, size in (("x", self.width), ("y", self.height)):
            for bit in range(self.planes(size)):
                out += [f"{axis} code {bit}", f"{axis} code {bit} inverse"]
            out += [f"{axis} wave {k}" for k in range(self.steps)]
        return out

    def __len__(self) -> int:
        return 2 + 2 * (self.planes(self.width) + self.planes(self.height)) + 2 * self.steps

    def level(self, name: str, x: int, y: int) -> float:
        """Light, 0 to 1, of one projector pixel in one picture."""
        words = name.split()
        if words[0] in ("white", "black"):
            return float(words[0] == "white")
        at = x if words[0] == "x" else y
        if words[1] == "code":
            on = gray_encode(at // self.cell) >> int(words[2]) & 1
            return float(on != (len(words) == 4))
        return 0.5 + 0.5 * math.cos(math.pi * (at + 0.5) / self.cell - 2.0 * math.pi * int(words[2]) / self.steps)

    def picture(self, name: str) -> Raster:
        def grey(x: int, y: int) -> int:
            return round(number(self.level(name, x, y)))

        if name[0] == "y":
            rows = b"".join(bytes([grey(0, y)]) * (3 * self.width) for y in range(self.height))
            return Raster(self.width, self.height, bytearray(rows))
        row = b"".join(bytes([grey(x, 0)]) * 3 for x in range(self.width))
        return Raster(self.width, self.height, bytearray(row * self.height))


# --- 2. from pictures to pairs ----------------------------------------------------------------------------

@dataclass(frozen=True)
class Grey:
    """A camera picture without colour, top row first."""

    width: int
    height: int
    data: bytes | bytearray

    @classmethod
    def of(cls, picture: Raster) -> Grey:
        if np is not None:
            v = picture.view
            mixed = (v[:, :, 0] * 77.0 + v[:, :, 1] * 150.0 + v[:, :, 2] * 29.0) / 256.0
            return cls(picture.width, picture.height, mixed.astype(np.uint8).tobytes())
        d = picture.data
        return cls(picture.width, picture.height,
                   bytes((77 * r + 150 * g + 29 * b) >> 8 for r, g, b in zip(d[::3], d[1::3], d[2::3])))


@dataclass(frozen=True)
class Match:
    """Camera pixel ``at`` sees the light of projector pixel ``lit``. Both count from the picture's corner."""

    at: Point
    lit: Point
    contrast: float  # 0 to 1: white less black, as a share of the camera's range


def decode(patterns: PatternSet, pictures: dict[str, Grey], stride: int = 1, contrast: float = 0.04,
           sure: float = 0.25) -> list[Match]:
    """Read every ``stride``-th camera pixel.

    A pixel counts if white is ``contrast`` brighter than black there. A code picture is trusted if it
    differs from its inverse by ``sure`` of that. One doubtful picture for each axis is allowed: at the
    edge between two cells there is always one, and the wave settles it.
    """
    missing = [n for n in patterns.names if n not in pictures]
    if missing:
        raise ValueError(f"pictures missing: {', '.join(missing[:4])}")
    first = pictures["white"]
    if any((p.width, p.height) != (first.width, first.height) for p in pictures.values()):
        raise ValueError("the camera's pictures differ in size")
    white, black = first.data, pictures["black"].data
    axes = []
    for axis, size in (("x", patterns.width), ("y", patterns.height)):
        codes = [(pictures[f"{axis} code {b}"].data, pictures[f"{axis} code {b} inverse"].data)
                 for b in range(patterns.planes(size))]
        turns = [2.0 * math.pi * k / patterns.steps for k in range(patterns.steps)]
        waves = [(pictures[f"{axis} wave {k}"].data, math.cos(a), math.sin(a)) for k, a in enumerate(turns)]
        axes.append((codes, waves, size))
    out = []
    for y in range(stride // 2, first.height, stride):
        for x in range(stride // 2, first.width, stride):
            i = y * first.width + x
            span = LIGHT[white[i]] - LIGHT[black[i]]
            if span < contrast or white[i] >= 254:  # too dark, or burnt out
                continue
            lit = []
            for codes, waves, size in axes:
                code = doubts = 0
                for b, (plain, inverse) in enumerate(codes):
                    gap = LIGHT[plain[i]] - LIGHT[inverse[i]]
                    code |= (gap > 0.0) << b
                    doubts += abs(gap) < sure * span
                c = sum(LIGHT[d[i]] * cos for d, cos, _ in waves)
                s = sum(LIGHT[d[i]] * sin for d, _, sin in waves)
                if doubts > 1 or math.hypot(c, s) < 0.1 * patterns.steps * span:
                    break
                at = patterns.cell * math.atan2(s, c) / math.pi
                middle = (gray_decode(code) + 0.5) * patterns.cell
                at += 2.0 * patterns.cell * round((middle - at) / (2.0 * patterns.cell))
                if not 0.0 <= at <= size or abs(at - middle) > patterns.cell:
                    break
                lit.append(at)
            if len(lit) == 2:
                out.append(Match((x + 0.5, y + 0.5), (lit[0], lit[1]), span))
    return out


# --- a real projector and camera ------------------------------------------------------------------------------

class Patterns(Protocol):
    """Pictures to show one after another, each with a name."""

    @property
    def names(self) -> list[str]: ...

    def picture(self, name: str) -> Raster: ...


class Screen(Protocol):
    """Something that shows a picture on the wall."""

    width: int
    height: int

    def show(self, picture: Raster) -> None: ...


class Eye(Protocol):
    """A camera. ``read`` returns the newest picture and the moment it was taken, in seconds."""

    def read(self) -> tuple[float, Raster]: ...


def capture(patterns: Patterns, screen: Screen, eye: Eye, settle: float = 0.25, average: int = 2,
            wait: Callable[[float], None] = time.sleep, progress: Callable[[str], None] | None = None
            ) -> dict[str, Grey]:
    """Show every pattern and photograph it. ``settle`` must be longer than projector and camera lag together."""
    out = {}
    for name in patterns.names:
        screen.show(patterns.picture(name))
        wait(settle)
        shots = [Grey.of(eye.read()[1]) for _ in range(max(1, average))]
        out[name] = shots[0] if len(shots) == 1 else Grey(
            shots[0].width, shots[0].height,
            bytes(round(sum(v) / len(v)) for v in zip(*(s.data for s in shots))))
        if progress:
            progress(name)
    return out


# --- 3. a flat wall ------------------------------------------------------------------------------------------------

@dataclass(frozen=True)
class FlatFit:
    """``matrix`` carries camera pixels to projector pixels, as if the wall were flat."""

    matrix: Matrix
    error: float  # projector pixels, root mean square, of the matches that fit
    share: float  # of all matches that fit. Well under 1: something stands in front of the wall, or it has a corner


def flat_wall(matches: Sequence[Match], tolerance: float = 2.0, tries: int = 200, seed: int = 0) -> FlatFit:
    """The one matrix most matches agree on."""
    if len(matches) < 8:
        raise ValueError("too few spots were read: more light, less room light, or a longer exposure")
    rng = random.Random(seed)
    pool = rng.sample(list(matches), min(400, len(matches)))

    def fits(h: Matrix, some: Iterable[Match]) -> list[Match]:
        return [m for m in some if (p := apply(h, m.at)) and math.dist(p, m.lit) < tolerance]

    best: list[Match] = []
    for _ in range(tries):
        four = rng.sample(pool, 4)
        try:
            h = from_points([m.at for m in four], [m.lit for m in four])
        except ValueError:
            continue
        got = fits(h, pool)
        if len(got) > len(best):
            best = got
        if len(best) > 0.95 * len(pool):
            break
    if len(best) < 8:
        raise ValueError("the matches do not agree on any flat wall")
    for _ in range(3):
        h = from_points([m.at for m in best], [m.lit for m in best])
        best = fits(h, matches)
    miss = [math.dist(apply(h, m.at) or m.lit, m.lit) for m in best]
    return FlatFit(h, math.sqrt(sum(d * d for d in miss) / len(miss)), len(best) / len(matches))


def rectangle(width: float, height: float) -> list[Point]:
    """The four marks taped on the wall, in metres: lower left, lower right, upper right, upper left."""
    return [(0.0, 0.0), (width, 0.0), (width, height), (0.0, height)]


def quadrangle(bottom: float, right: float, top: float, left: float, diagonal: float) -> list[Point]:
    """The same from five tape measurements, for marks that are not quite square. ``diagonal`` rises to the right."""
    def above(base: float, a: float, b: float) -> tuple[float, float]:
        """A corner ``a`` from the start of ``base`` and ``b`` from its end."""
        x = 0.5 * (base + (a * a - b * b) / base)
        if a * a < x * x:
            raise ValueError("these five lengths do not close: measure them again")
        return x, math.sqrt(a * a - x * x)

    x, y = above(bottom, diagonal, right)
    along_it, off_it = above(diagonal, left, top)
    c, s = x / diagonal, y / diagonal
    return [(0.0, 0.0), (bottom, 0.0), (x, y), (along_it * c - off_it * s, along_it * s + off_it * c)]


def wall_to_projector(marks: Sequence[tuple[Point, Point]], fit: FlatFit) -> Matrix:
    """Metres on the wall to projector pixels, from marks given as (metres, camera pixels)."""
    return multiply(fit.matrix, from_points([m for m, _ in marks], [p for _, p in marks]))


def lit_at(matches: Sequence[Match], at: Point, count: int = 150) -> Point:
    """The projector pixel that lights what the camera sees at ``at``, from the readings nearest to it.

    A webcam bends straight lines by some pixels. Close around one spot that does not matter, so four marks
    read this way and joined by ``from_points`` are free of it.
    """
    near = sorted(matches, key=lambda m: math.dist(m.at, at))[:count]
    if len(near) < 12:
        raise ValueError("too few spots were read near a mark")
    round_it = sorted(math.atan2(m.at[1] - at[1], m.at[0] - at[0]) for m in near)
    gap = max(b - a for a, b in zip(round_it, [*round_it[1:], round_it[0] + 2.0 * math.pi]))
    lit = apply(flat_wall(near, tolerance=1.0).matrix, at)
    if lit is None or gap > math.radians(200.0):  # all the light lies to one side
        raise ValueError("the projector's light does not reach one of the marks: the picture must be a little "
                         "larger than the marks")
    return lit


class CornerPins:
    """Calibration without a camera: steer a cross onto four marks with the arrow keys."""

    def __init__(self, width: int, height: int, marks: Sequence[Point]):
        if len(marks) != 4:
            raise ValueError("four marks are needed")
        self.width, self.height, self.marks = width, height, list(marks)
        inset = 0.15
        self.pins = [[width * x, height * y] for x, y in
                     ((inset, 1 - inset), (1 - inset, 1 - inset), (1 - inset, inset), (inset, inset))]
        self.now = 0

    def nudge(self, right: float, down: float) -> None:
        pin = self.pins[self.now]
        pin[0] = min(float(self.width), max(0.0, pin[0] + right))
        pin[1] = min(float(self.height), max(0.0, pin[1] + down))

    def step(self, by: int = 1) -> None:
        self.now = (self.now + by) % 4

    def matrix(self) -> Matrix:
        """Metres on the wall to projector pixels."""
        return from_points(self.marks, [(x, y) for x, y in self.pins])

    def picture(self) -> Raster:
        """A cross on every pin; the one being moved is bright. Its middle is the corner between four pixels."""
        out = Raster(self.width, self.height)
        reach = self.height // 12
        for k, (x, y) in enumerate(self.pins):
            colour = (255, 255, 255) if k == self.now else (70, 70, 90)
            out.fill(round(x) - reach, round(y) - 1, 2 * reach, 2, colour)
            out.fill(round(x) - 1, round(y) - reach, 2, 2 * reach, colour)
        return out


# --- 4. a room that is not flat ---------------------------------------------------------------------------------------

@dataclass
class RoomScan:
    points: dict[tuple[int, int], Vec]  # by camera pixel, in steps of ``stride``
    planes: list[Plane]
    of_plane: dict[tuple[int, int], int]  # which plane each point lies on
    miss: float  # m, median distance at which the two rays pass each other
    stride: int


def scan_room(matches: Sequence[Match], camera: View, projector: Beam, stride: int, seed: int = 0,
              pixel_noise: float = 0.3) -> RoomScan:
    """Where every pair of rays meets, and the flat surfaces among those points.

    ``camera`` and ``projector`` come from ``mapping/lens.py``. Points whose rays miss each other by more
    than a few times the usual are reflections or misreadings, and are dropped.
    """
    met = []
    for m in matches:
        a, b = camera.ray(m.at), projector.ray(*m.lit)
        got = triangulate(camera.origin, a, projector.origin, b)
        if got and got[0] > 0.0 and got[1] > 0.0:
            met.append((m, a, got))
    usual, far = (sorted(g[k] for _, _, g in met)[len(met) // 2] if met else math.inf for k in (2, 0))
    if usual > 0.03 * far:
        raise ValueError("the rays of camera and projector pass each other: one of them does not stand where the "
                         "calibration says")
    grid: dict = {}
    noise = pixel_noise / camera.lens.fx
    base = sub(projector.origin, camera.origin)
    for m, a, (t, _, gap) in met:
        if gap > max(4.0 * usual, 2e-3):
            continue
        sideways = norm(sub(base, scale(a, dot(base, a))))
        key = (int(m.at[0]) // stride, int(m.at[1]) // stride)
        grid[(0, *key)] = Vertex(along(camera.origin, a, t), t, t * t * noise / max(1e-6, sideways))
    planes = find_planes(grid, seed=seed, viewpoint=camera.origin)
    return RoomScan({k[1:]: v.point for k, v in grid.items()}, planes,
                    {k[1:]: v.plane for k, v in grid.items() if v.plane >= 0}, usual, stride)


def wall_from_plane(plane: Plane, points: Sequence[Vec], up: Vec = (0.0, 0.0, 1.0)) -> Wall:
    """The upright rectangle that holds these points of a wall. Its sides follow the room's ``up``."""
    n = plane.normal
    if abs(dot(n, up)) > 0.7:
        raise ValueError("that plane is a floor or a ceiling, not a wall")
    rise = unit(sub(up, scale(n, dot(up, n))))
    right = cross(rise, n)
    # A stray point must not stretch the wall, so the outermost one in a hundred is ignored each way.
    across = sorted(dot(p, right) for p in points)
    above = sorted(dot(p, rise) for p in points)
    cut = len(points) // 100
    x0, x1, z0, z1 = across[cut], across[-1 - cut], above[cut], above[-1 - cut]
    corner = add(add(scale(right, x0), scale(rise, z0)), scale(n, plane.offset))
    return Wall(corner, right, rise, x1 - x0, z1 - z0)


def corner_line(a: Plane, b: Plane) -> tuple[Vec, Vec] | None:
    """Where two walls meet: a point nearest the origin and the direction. None if they are nearly parallel."""
    d = cross(a.normal, b.normal)
    size = dot(d, d)
    if size < 0.0012:  # within two degrees
        return None
    point = scale(add(scale(cross(b.normal, d), a.offset), scale(cross(d, a.normal), b.offset)), 1.0 / size)
    return point, unit(d)


# --- 5. the mesh ------------------------------------------------------------------------------------------

@dataclass
class Mesh:
    vertices: list[Vec] = field(default_factory=list)
    triangles: list[tuple[int, int, int]] = field(default_factory=list)
    colours: list[tuple[int, int, int]] = field(default_factory=list)  # none, or one for each vertex


PAINTS = ((214, 214, 208), (222, 170, 120), (130, 170, 222), (150, 200, 150), (205, 150, 200), (230, 215, 130))


def mesh_of(scan: RoomScan, longest: float = 3.0) -> Mesh:
    """Neighbouring camera pixels joined into triangles.

    An edge more than ``longest`` times the usual length bridges a gap between a near thing and what is
    behind it, so that triangle is left out.
    """
    order = sorted(scan.points)
    index = {k: i for i, k in enumerate(order)}
    out = Mesh([scan.points[k] for k in order], [], [PAINTS[scan.of_plane.get(k, -1) % len(PAINTS)] if k in
                                                     scan.of_plane else (120, 120, 120) for k in order])
    steps = sorted(dist(scan.points[k], scan.points[(k[0] + 1, k[1])]) for k in order
                   if (k[0] + 1, k[1]) in scan.points)
    if not steps:
        return out
    limit = longest * steps[len(steps) // 2]
    for x, y in order:
        for three in (((x, y), (x, y + 1), (x + 1, y)), ((x + 1, y), (x, y + 1), (x + 1, y + 1))):
            if all(k in index for k in three):
                a, b, c = (scan.points[k] for k in three)
                if max(dist(a, b), dist(b, c), dist(c, a)) < limit:
                    out.triangles.append((index[three[0]], index[three[1]], index[three[2]]))
    return out


def write_obj(mesh: Mesh, path: Path | str) -> None:
    """Wavefront OBJ, in metres, z up."""
    lines = ["# room mesh, metres, z up"]
    tints = mesh.colours or [(255, 255, 255)] * len(mesh.vertices)
    lines += [f"v {x:.5f} {y:.5f} {z:.5f} {r / 255:.3f} {g / 255:.3f} {b / 255:.3f}"
              for (x, y, z), (r, g, b) in zip(mesh.vertices, tints)]
    lines += [f"f {a + 1} {b + 1} {c + 1}" for a, b, c in mesh.triangles]
    Path(path).write_text("\n".join(lines) + "\n")


def write_ply(mesh: Mesh, path: Path | str) -> None:
    """Stanford PLY as text, in metres, z up. Without triangles it is a point cloud."""
    tints = mesh.colours or [(255, 255, 255)] * len(mesh.vertices)
    head = ["ply", "format ascii 1.0", "comment room mesh, metres, z up", f"element vertex {len(mesh.vertices)}",
            "property float x", "property float y", "property float z", "property uchar red", "property uchar green",
            "property uchar blue", f"element face {len(mesh.triangles)}", "property list uchar int vertex_indices",
            "end_header"]
    body = [f"{x:.5f} {y:.5f} {z:.5f} {r} {g} {b}" for (x, y, z), (r, g, b) in zip(mesh.vertices, tints)]
    body += [f"3 {a} {b} {c}" for a, b, c in mesh.triangles]
    Path(path).write_text("\n".join(head + body) + "\n")


# --- 6. how late everything is ---------------------------------------------------------------------------

def flicker(seconds: float, seed: int = 5, shortest: float = 0.12, longest: float = 0.40) -> list[float]:
    """Moments at which a patch goes from dark to light or back. Uneven, so that no other delay fits as well."""
    rng, out, t = random.Random(seed), [], 0.0
    while t < seconds:
        out.append(t)
        t += rng.uniform(shortest, longest)
    return out


def measure_lag(switches: Sequence[float], seen: Sequence[tuple[float, float]], longest: float = 0.5
                ) -> tuple[float, float]:
    """(delay in seconds, how well it fits from 0 to 1) from a flickering patch.

    ``switches`` are the moments the program changed the picture, starting with dark to light. ``seen`` is
    (moment the camera's picture reached the program, its brightness). The delay is projector and camera together.
    """
    if len(seen) < 20 or len(switches) < 6:
        raise ValueError("too few pictures to measure a delay")
    mean = sum(b for _, b in seen) / len(seen)
    spread = math.sqrt(sum((b - mean) ** 2 for _, b in seen))
    if spread < 1e-9:
        raise ValueError("the patch does not flicker in the camera's pictures: is the camera pointed at it?")

    def likeness(delay: float) -> float:
        k, model = 0, []
        for t, _ in seen:
            while k < len(switches) and switches[k] <= t - delay:
                k += 1
            model.append(float(k % 2))
        m = sum(model) / len(model)
        size = math.sqrt(sum((v - m) ** 2 for v in model))
        if size < 1e-9:
            return -1.0
        return sum((v - m) * (b - mean) for v, (_, b) in zip(model, seen)) / size / spread

    steps = [0.001 * k for k in range(round(1e3 * longest) + 1)]
    scores = [likeness(d) for d in steps]
    top = max(scores)
    # Between two pictures every delay fits equally well: take the middle of the best stretch.
    best = [d for d, s in zip(steps, scores) if s > top - 1e-6]
    return 0.5 * (best[0] + best[-1]), max(0.0, top)


def camera_to_wall(marks: Sequence[tuple[Point, Point]]) -> Matrix:
    """Camera pixels to metres on the wall, from marks given as (metres, camera pixels)."""
    return invert(from_points([m for m, _ in marks], [p for _, p in marks]))
