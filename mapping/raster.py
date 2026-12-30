"""Pictures, and moving them through a 3 x 3 matrix. Runs on bare Python; uses OpenCV or NumPy if present.

A picture is a plain ``bytearray`` of red, green, blue, one byte each, as a projector takes them.
NumPy and OpenCV look at that same memory, so nothing is copied between them and the plain version.
All three give the same picture to within a few levels in 255; the tests compare them.

Light and numbers are not the same thing. A projector turns the number ``n`` into light like
``(n / 255) ** 2.2``. To dim a pixel to a share ``s`` of its light, its number is multiplied by
``s ** (1 / 2.2)``. Everything here that blends or dims does so in light.
"""

from __future__ import annotations

import importlib
import math
import struct
import zlib
from array import array
from collections.abc import Callable, Iterable, Sequence
from dataclasses import dataclass
from pathlib import Path
from typing import Any, Protocol

from .homography import Matrix, Point, invert, weight
from .homography import apply as carried

GAMMA = 2.2


def _load(name: str) -> Any:
    try:
        return importlib.import_module(name)
    except ImportError:
        return None


np: Any = _load("numpy")
cv2: Any = _load("cv2") if np else None
BACKENDS = tuple(name for name, there in (("cv2", cv2), ("numpy", np), ("python", True)) if there)
CARD = "card"  # the graphics card draws only if somebody asks for it by this name


class Raster:
    """One picture, top row first."""

    __slots__ = ("width", "height", "data")

    def __init__(self, width: int, height: int, data: bytearray | None = None, fill: Sequence[int] = (0, 0, 0)):
        if width < 1 or height < 1:
            raise ValueError("a picture needs at least one pixel")
        self.width, self.height = width, height
        self.data = bytearray(bytes(fill) * (width * height)) if data is None else data
        if len(self.data) != 3 * width * height:
            raise ValueError(f"{len(self.data)} bytes do not make {width} x {height} pixels")

    @property
    def view(self) -> Any:
        """The same memory as a NumPy array of rows, columns, colours."""
        return np.frombuffer(self.data, np.uint8).reshape(self.height, self.width, 3)

    def pixel(self, x: int, y: int) -> tuple[int, int, int]:
        k = 3 * (y * self.width + x)
        return self.data[k], self.data[k + 1], self.data[k + 2]

    def fill(self, x: int, y: int, width: int, height: int, colour: Sequence[int]) -> None:
        """A plain rectangle, cut off at the picture's edge."""
        x0, x1 = max(0, x), min(self.width, x + width)
        for row in range(max(0, y), min(self.height, y + height)):
            if x1 > x0:
                self.data[3 * (row * self.width + x0):3 * (row * self.width + x1)] = bytes(colour) * (x1 - x0)

    def copy(self) -> Raster:
        return Raster(self.width, self.height, bytearray(self.data))

    def halved(self) -> Raster:
        """Half the size each way: every new pixel is the mean of four."""
        w, h = max(1, self.width // 2), max(1, self.height // 2)
        right, down = 3 * (self.width > 1), 3 * self.width * (self.height > 1)
        out = Raster(w, h)
        if np is not None and self.width > 1 and self.height > 1:
            a = self.view[:2 * h, :2 * w].astype(np.uint16)
            out.view[:] = (a[::2, ::2] + a[1::2, ::2] + a[::2, 1::2] + a[1::2, 1::2] + 2) >> 2
            return out
        s = self.data
        for j in range(h):
            for i in range(w):
                k = 6 * (j * self.width + i)
                for c in range(3):
                    out.data[3 * (j * w + i) + c] = (
                        s[k + c] + s[k + right + c] + s[k + down + c] + s[k + down + right + c] + 2) >> 2
        return out

    def png(self) -> bytes:
        rows = b"".join(b"\0" + bytes(self.data[3 * self.width * j:3 * self.width * (j + 1)])
                        for j in range(self.height))

        def chunk(kind: bytes, body: bytes) -> bytes:
            return struct.pack(">I", len(body)) + kind + body + struct.pack(">I", zlib.crc32(kind + body))

        head = struct.pack(">IIBBBBB", self.width, self.height, 8, 2, 0, 0, 0)
        return (b"\x89PNG\r\n\x1a\n" + chunk(b"IHDR", head) + chunk(b"IDAT", zlib.compress(rows, 6))
                + chunk(b"IEND", b""))

    def save(self, path: Path | str) -> None:
        Path(path).write_bytes(self.png())


class Mask:
    """One number from 0 to 1 for each pixel: the share of light that is let through."""

    __slots__ = ("width", "height", "data")

    def __init__(self, width: int, height: int, data: array | None = None, fill: float = 1.0):
        self.width, self.height = width, height
        self.data = array("f", [fill]) * (width * height) if data is None else data
        if len(self.data) != width * height:
            raise ValueError(f"{len(self.data)} shares do not make {width} x {height} pixels")

    @property
    def view(self) -> Any:
        return np.frombuffer(self.data, np.float32).reshape(self.height, self.width)

    def at(self, x: int, y: int) -> float:
        return self.data[y * self.width + x]


class Texture:
    """A picture with smaller copies of itself, so that shrinking it does not make it glitter."""

    def __init__(self, picture: Raster):
        self.levels = [picture]
        while min(self.levels[-1].width, self.levels[-1].height) >= 4 and len(self.levels) < 7:
            self.levels.append(self.levels[-1].halved())

    @property
    def width(self) -> int:
        return self.levels[0].width

    @property
    def height(self) -> int:
        return self.levels[0].height

    def level_for(self, shrink: float) -> int:
        """Which copy to read when each target pixel covers ``shrink`` picture pixels."""
        return min(len(self.levels) - 1, max(0, round(math.log2(max(1.0, shrink)))))


# --- who draws --------------------------------------------------------------------------------------

class Canvas(Protocol):
    """A picture in a graphics card's memory (``adapters/graphics_card.py``). It takes the orders below.

    Its masks are not numbers but the rule that makes them (``foveated_renderer.Rule``).
    """

    width: int
    height: int

    def copy(self) -> Any: ...

    def paint(self, source: Any, h: Matrix, clip: Sequence[Point] | None = None) -> None: ...

    def paint_sliding(self, source: Any, pair: tuple[Matrix, Matrix], fronts: tuple[float, float], way: Slide,
                      clip: Sequence[Point] | None = None) -> None: ...

    def dim(self, mask: Any) -> None: ...

    def colour(self, shares: Sequence[float]) -> None: ...

    def blend(self, over: Any, mask: Any) -> None: ...

    def fetch(self) -> Raster: ...


Target = Raster | Canvas


def empty(width: int, height: int, backend: str | None = None) -> Target:
    """A black picture to draw on, in ordinary memory or in the graphics card's."""
    if backend != CARD:
        return Raster(width, height)
    from .adapters.graphics_card import card

    canvas: Canvas = card().canvas(width, height)
    return canvas


def finished(target: Target) -> Raster:
    """The picture in ordinary memory, where pixels can be switched off for eyes."""
    return target if isinstance(target, Raster) else target.fetch()


# --- painting a picture through a matrix ------------------------------------------------------------

def shrinkage(h: Matrix, x: float, y: float) -> float:
    """How many source pixels one target pixel covers near ``x, y``: the geometric mean of both ways."""
    w = weight(h, (x, y))
    if w == 0.0:
        return 1.0
    u, v = ((h[i][0] * x + h[i][1] * y + h[i][2]) / w for i in (0, 1))
    a, b = (h[0][0] - u * h[2][0]) / w, (h[0][1] - u * h[2][1]) / w
    c, d = (h[1][0] - v * h[2][0]) / w, (h[1][1] - v * h[2][1]) / w
    return math.sqrt(abs(a * d - b * c))


def polygon_spans(points: Sequence[Point], width: int, height: int) -> list[tuple[int, int, int]]:
    """``(row, first, last + 1)`` of the pixels whose centres lie in a convex shape."""
    out = []
    ys = [p[1] for p in points]
    for y in range(max(0, math.ceil(min(ys) - 0.5)), min(height - 1, math.floor(max(ys) - 0.5)) + 1):
        c, hits = y + 0.5, []
        for (x0, y0), (x1, y1) in zip(points, [*points[1:], points[0]]):
            if (y0 <= c) != (y1 <= c):
                hits.append(x0 + (c - y0) * (x1 - x0) / (y1 - y0))
        if len(hits) >= 2:
            a, b = max(0, math.ceil(min(hits) - 0.5)), min(width, math.floor(max(hits) - 0.5) + 1)
            if b > a:
                out.append((y, a, b))
    return out


def outline(source: Target | Texture, h: Matrix) -> list[Point] | None:
    """The source's four corners in the target. None if they do not form one closed shape there."""
    back = invert(h)
    corners = [(0.0, 0.0), (float(source.width), 0.0), (float(source.width), float(source.height)),
               (0.0, float(source.height))]
    signs = [weight(back, c) for c in corners]
    if not (all(w > 1e-12 for w in signs) or all(w < -1e-12 for w in signs)):
        return None
    return [p for p in (carried(back, c) for c in corners) if p is not None]


def surround(target: Target, *shapes: Sequence[Point] | None) -> tuple[int, int, int, int] | None:
    """The pixels ``x0, y0`` up to ``x1, y1`` that can lie in all of the shapes. None if there are none."""
    x0, y0, x1, y1 = 0, 0, target.width, target.height
    for shape in shapes:
        if shape is not None:
            xs, ys = [p[0] for p in shape], [p[1] for p in shape]
            x0, x1 = max(x0, math.floor(min(xs))), min(x1, math.ceil(max(xs)))
            y0, y1 = max(y0, math.floor(min(ys))), min(y1, math.ceil(max(ys)))
    return (x0, y0, x1, y1) if x1 > x0 and y1 > y0 else None


def paint(target: Target, source: Texture | Target, h: Matrix, clip: Sequence[Point] | None = None,
          backend: str | None = None) -> None:
    """Draw ``source`` into ``target``. ``h`` leads from target pixels to source pixels.

    Pixels that ``h`` sends outside the source are left alone. So are those outside ``clip``,
    a convex shape in target pixels.
    """
    if not isinstance(target, Raster):
        return target.paint(source, h, clip)
    edge = outline(source, h)
    box = surround(target, edge, clip)
    if box is None:
        return
    x0, y0, x1, y1 = box
    if isinstance(source, Texture):
        full, source = source, source.levels[source.level_for(shrinkage(h, 0.5 * (x0 + x1), 0.5 * (y0 + y1)))]
        kx, ky = source.width / full.width, source.height / full.height
        h = ((kx * h[0][0], kx * h[0][1], kx * h[0][2]), (ky * h[1][0], ky * h[1][1], ky * h[1][2]), h[2])
    source = finished(source)
    how = backend or BACKENDS[0]
    if how == "python":
        _paint_plain(target, source, h, box, clip)
    elif how == "cv2" and edge is not None:
        _paint_cv(target, source, h, box, edge, clip)
    else:
        _paint_numpy(target, source, h, box, clip)


def _paint_plain(target: Raster, source: Raster, h: Matrix, box: tuple[int, int, int, int],
                 clip: Sequence[Point] | None) -> None:
    x0, y0, x1, y1 = box
    spans = [(y, x0, x1) for y in range(y0, y1)] if clip is None else polygon_spans(clip, target.width, target.height)
    s, out, sw, sh = source.data, target.data, source.width, source.height
    right, down = 3 * (sw > 1), 3 * sw * (sh > 1)
    (a, b, c), (d, e, f), (g, i, j) = h
    for y, first, last in spans:
        cy = y + 0.5
        pu, pv, pw = b * cy + c, e * cy + f, i * cy + j
        for x in range(first, last):
            cx = x + 0.5
            w = g * cx + pw
            if not w:
                continue
            u, v = (a * cx + pu) / w, (d * cx + pv) / w
            if not (0.0 <= u < sw and 0.0 <= v < sh):
                continue
            _copy(s, sw, sh, right, down, u, v, out, 3 * (y * target.width + x))


def _copy(s: bytearray, sw: int, sh: int, right: int, down: int, u: float, v: float, out: bytearray, k: int) -> None:
    """The colour at ``u, v`` in a picture of ``sw`` x ``sh`` goes to byte ``k`` of another."""
    u, v = min(max(u - 0.5, 0.0), sw - 1.0), min(max(v - 0.5, 0.0), sh - 1.0)
    m, n = min(int(u), max(0, sw - 2)), min(int(v), max(0, sh - 2))
    p, q = u - m, v - n
    t = 3 * (n * sw + m)
    for z in range(3):
        out[k + z] = int((1 - q) * ((1 - p) * s[t + z] + p * s[t + right + z])
                         + q * ((1 - p) * s[t + down + z] + p * s[t + down + right + z]) + 0.5)


def _paint_numpy(target: Raster, source: Raster, h: Matrix, box: tuple[int, int, int, int],
                 clip: Sequence[Point] | None) -> None:
    x0, y0, x1, y1 = box
    ys, xs = np.mgrid[y0:y1, x0:x1] + 0.5
    w = h[2][0] * xs + h[2][1] * ys + h[2][2]
    with np.errstate(divide="ignore", invalid="ignore"):
        u = (h[0][0] * xs + h[0][1] * ys + h[0][2]) / w
        v = (h[1][0] * xs + h[1][1] * ys + h[1][2]) / w
        inside = (u >= 0) & (u < source.width) & (v >= 0) & (v < source.height)
    if clip is not None:
        shape = np.zeros((target.height, target.width), bool)
        for y, a, b in polygon_spans(clip, target.width, target.height):
            shape[y, a:b] = True
        inside &= shape[y0:y1, x0:x1]
    target.view[y0:y1, x0:x1][inside] = _read(source, u[inside], v[inside])


def _read(source: Raster, u: Any, v: Any) -> Any:
    """The source's colours at these places, straight lines between its pixels."""
    u, v = np.clip(u - 0.5, 0, source.width - 1), np.clip(v - 0.5, 0, source.height - 1)
    i, j = u.astype(int), v.astype(int)
    i1, j1 = np.minimum(i + 1, source.width - 1), np.minimum(j + 1, source.height - 1)
    p, q = (u - i)[:, None], (v - j)[:, None]
    image = source.view
    return ((1 - q) * ((1 - p) * image[j, i] + p * image[j, i1])
            + q * ((1 - p) * image[j1, i] + p * image[j1, i1]) + 0.5).astype(np.uint8)


def _paint_cv(target: Raster, source: Raster, h: Matrix, box: tuple[int, int, int, int],
              edge: Sequence[Point], clip: Sequence[Point] | None) -> None:
    x0, y0, x1, y1 = box
    size = (x1 - x0, y1 - y0)
    # OpenCV counts from the middle of the first pixel; here positions count from its corner.
    m = np.array([[1, 0, -0.5], [0, 1, -0.5], [0, 0, 1]]) @ np.array(h) @ np.array(
        [[1, 0, x0 + 0.5], [0, 1, y0 + 0.5], [0, 0, 1]])
    got = cv2.warpPerspective(source.view, m, size, flags=cv2.INTER_LINEAR | cv2.WARP_INVERSE_MAP,
                              borderMode=cv2.BORDER_REPLICATE)
    inside = _filled(edge, box)
    if clip is not None:
        inside = cv2.bitwise_and(inside, _filled(clip, box))
    cv2.copyTo(got, inside, target.view[y0:y1, x0:x1])


def _filled(shape: Sequence[Point], box: tuple[int, int, int, int]) -> Any:
    """A convex shape as 255 on 0, over a box of pixels. Its edge may be half a pixel generous."""
    x0, y0, x1, y1 = box
    out = np.zeros((y1 - y0, x1 - x0), np.uint8)
    far = 1 << 14  # keeps OpenCV's whole-number arithmetic from running over
    points = [(min(max(x - x0 - 0.5, -far), far), min(max(y - y0 - 0.5, -far), far)) for x, y in shape]
    cv2.fillConvexPoly(out, np.round(np.array(points) * 16).astype(np.int32), 255, lineType=cv2.LINE_8, shift=4)
    return out


# --- painting with a matrix that changes on the way across ------------------------------------------

ROUND = 0.2  # share of the slide, at each end, over which it starts and stops
STEEPEST = 1.0 / (1.0 - ROUND)  # how much faster the middle slides than it would without that
STEP = 8  # pixels: how coarsely a large picture's matrices are worked out before they are smoothed


def slide(x: float) -> float:
    """From 0 at 0 to 1 at 1, straight in the middle and rounded at both ends."""
    x = min(1.0, max(0.0, x))
    if x > 0.5:
        return 1.0 - slide(1.0 - x)
    return STEEPEST * (x * x / (2.0 * ROUND) if x < ROUND else x - 0.5 * ROUND)


def _slides(x: Any) -> Any:
    x = np.clip(x, 0.0, 1.0)
    near = np.minimum(x, 1.0 - x)
    half = STEEPEST * np.where(near < ROUND, near * near / (2.0 * ROUND), near - 0.5 * ROUND)
    return np.where(x > 0.5, 1.0 - half, half)


@dataclass(frozen=True)
class Slide:
    """How far the slide has got at a pixel. ``to_wall`` leads from pixels to metres along the wall."""

    to_wall: Matrix
    start: float  # m along the wall
    width: float  # m

    def at(self, x: float, y: float) -> float:
        a, _, c = self.to_wall
        return slide(((a[0] * x + a[1] * y + a[2]) / (c[0] * x + c[1] * y + c[2]) - self.start) / self.width)

    def over(self, xs: Any, ys: Any) -> Any:
        a, _, c = self.to_wall
        u = (a[0] * xs + a[1] * ys + a[2]) / (c[0] * xs + c[1] * ys + c[2])
        return _slides((u - self.start) / self.width)


def paint_sliding(target: Target, source: Texture | Target, pair: tuple[Matrix, Matrix], fronts: tuple[float, float],
                  way: Slide, clip: Sequence[Point] | None = None, backend: str | None = None) -> None:
    """As ``paint``, with a matrix that goes from the first of ``pair`` to the second along ``way``.

    The two are mixed as they are, so they must not have been scaled on their own. ``fronts`` go the same way:
    where the mixture is not above 0, the source is seen from behind and is not drawn.
    """
    if not isinstance(target, Raster):
        return target.paint_sliding(source, pair, fronts, way, clip)
    box = surround(target, both_outlines(source, pair), clip)
    if box is None:
        return
    x0, y0, x1, y1 = box
    if isinstance(source, Texture):
        shrink = slide_shrinkage(pair, way, 0.5 * (x0 + x1), 0.5 * (y0 + y1))
        full, source = source, source.levels[source.level_for(shrink)]
        kx, ky = source.width / full.width, source.height / full.height
        a, b = (((kx * h[0][0], kx * h[0][1], kx * h[0][2]), (ky * h[1][0], ky * h[1][1], ky * h[1][2]), h[2])
                for h in pair)
        pair = a, b
    source = finished(source)
    if (backend or BACKENDS[0]) == "python":
        _slide_plain(target, source, pair, fronts, way, box, clip)
    else:
        quick = (backend or BACKENDS[0]) == "cv2" and target.width >= 64 * STEP
        _slide_arrays(target, source, pair, fronts, way, box, clip, quick)


def both_outlines(source: Target | Texture, pair: tuple[Matrix, Matrix]) -> list[Point] | None:
    """All the source's corners through both matrices. In between, each moves along the straight line between its two
    places, so nothing is ever drawn beside them."""
    one, other = (outline(source, h) for h in pair)
    return [*one, *other] if one is not None and other is not None else None


def _between(pair: tuple[Matrix, Matrix], s: float, x: float, y: float) -> Point | None:
    p = [a[0] * x + a[1] * y + a[2] + s * ((b[0] - a[0]) * x + (b[1] - a[1]) * y + b[2] - a[2]) for a, b in zip(*pair)]
    return (p[0] / p[2], p[1] / p[2]) if p[2] else None


def slide_shrinkage(pair: tuple[Matrix, Matrix], way: Slide, x: float, y: float) -> float:
    """How many source pixels one target pixel covers near ``x, y``."""
    here, right, below = (_between(pair, way.at(x + a, y + b), x + a, y + b) for a, b in ((0, 0), (1, 0), (0, 1)))
    if here is None or right is None or below is None:
        return 1.0
    a, b, c, d = right[0] - here[0], right[1] - here[1], below[0] - here[0], below[1] - here[1]
    return math.sqrt(abs(a * d - b * c))


def _slide_plain(target: Raster, source: Raster, pair: tuple[Matrix, Matrix], fronts: tuple[float, float], way: Slide,
                 box: tuple[int, int, int, int], clip: Sequence[Point] | None) -> None:
    x0, y0, x1, y1 = box
    spans = [(y, x0, x1) for y in range(y0, y1)] if clip is None else polygon_spans(clip, target.width, target.height)
    sw, sh = source.width, source.height
    right, down = 3 * (sw > 1), 3 * sw * (sh > 1)
    for y, first, last in spans:
        if not y0 <= y < y1:
            continue
        for x in range(max(x0, first), min(x1, last)):
            s = way.at(x + 0.5, y + 0.5)
            if fronts[0] + s * (fronts[1] - fronts[0]) <= 0.0:
                continue
            p = _between(pair, s, x + 0.5, y + 0.5)
            if p and 0.0 <= p[0] < sw and 0.0 <= p[1] < sh:
                _copy(source.data, sw, sh, right, down, *p, target.data, 3 * (y * target.width + x))


def _slide_arrays(target: Raster, source: Raster, pair: tuple[Matrix, Matrix], fronts: tuple[float, float], way: Slide,
                  box: tuple[int, int, int, int], clip: Sequence[Point] | None, quick: bool) -> None:
    x0, y0, x1, y1 = box
    if quick:
        # The sums before the division bend so little that every eighth pixel will do, and straight lines between.
        cols, rows = (-((a - b) // STEP) + 2 for a, b in ((x0, x1), (y0, y1)))
        xs, ys = (STEP * (np.arange(n) - 0.5) + a for n, a in ((cols, x0), (rows, y0)))
    else:
        xs, ys = np.arange(x0, x1) + 0.5, np.arange(y0, y1) + 0.5
    ys = ys[:, None]
    s = way.over(xs, ys)
    parts = [a[0] * xs + a[1] * ys + a[2] + s * ((b[0] - a[0]) * xs + (b[1] - a[1]) * ys + b[2] - a[2])
             for a, b in zip(*pair)]
    front = fronts[0] + s * (fronts[1] - fronts[0]) if min(fronts) <= 0.0 else None
    if quick:
        def whole(grid: Any) -> Any:
            big = cv2.resize(grid.astype(np.float32), (cols * STEP, rows * STEP), interpolation=cv2.INTER_LINEAR)
            return big[STEP:STEP + y1 - y0, STEP:STEP + x1 - x0]

        x, y, w = (whole(p) for p in parts)
        places = cv2.merge((cv2.divide(x, w), cv2.divide(y, w)))
        mask = cv2.inRange(places, (0.0, 0.0), (source.width - 1e-3, source.height - 1e-3))
        if front is not None:
            mask = cv2.bitwise_and(mask, cv2.compare(whole(front), 0.0, cv2.CMP_GT))
        if clip is not None:
            mask = cv2.bitwise_and(mask, _filled(clip, box))
        got = cv2.remap(source.view, cv2.subtract(places, (0.5, 0.5, 0.0, 0.0)), None, cv2.INTER_LINEAR,
                        borderMode=cv2.BORDER_REPLICATE)
        cv2.copyTo(got, mask, target.view[y0:y1, x0:x1])
        return
    with np.errstate(divide="ignore", invalid="ignore"):
        u, v = parts[0] / parts[2], parts[1] / parts[2]
        inside = (u >= 0) & (u < source.width) & (v >= 0) & (v < source.height)
    if front is not None:
        inside &= front > 0.0
    if clip is not None:
        shape = np.zeros((target.height, target.width), bool)
        for y, a, b in polygon_spans(clip, target.width, target.height):
            shape[y, a:b] = True
        inside &= shape[y0:y1, x0:x1]
    target.view[y0:y1, x0:x1][inside] = _read(source, u[inside], v[inside])


# --- light ------------------------------------------------------------------------------------------

def light(number: float) -> float:
    """Share of full light that a number from 0 to 255 gives."""
    return (number / 255.0) ** GAMMA


def number(share: float) -> float:
    """The number, 0 to 255, that gives this share of full light."""
    return 255.0 * min(1.0, max(0.0, share)) ** (1.0 / GAMMA)


_drive: Any = None


def dim(target: Target, mask: Any, backend: str | None = None) -> None:
    """Let through each pixel's share of the light."""
    global _drive
    if (mask.width, mask.height) != (target.width, target.height):
        raise ValueError("the mask is not the size of the picture")
    if not isinstance(target, Raster):
        return target.dim(mask)
    how = backend or BACKENDS[0]
    if how == "cv2":
        if _drive is None:
            _drive = np.array([round(number(k / 255)) for k in range(256)], np.uint8)
        level = cv2.LUT(cv2.convertScaleAbs(mask.view, alpha=255.0), _drive)
        cv2.multiply(target.view, cv2.merge((level, level, level)), dst=target.view, scale=1.0 / 255.0)
    elif how == "numpy":
        share = np.clip(mask.view, 0.0, 1.0) ** (1.0 / GAMMA)
        target.view[:] = (target.view * share[:, :, None] + 0.5).astype(np.uint8)
    else:
        d = target.data
        for k, share in enumerate(mask.data):
            if share <= 0.0:
                d[3 * k:3 * k + 3] = b"\0\0\0"
            elif share < 1.0:
                g = share ** (1.0 / GAMMA)
                d[3 * k:3 * k + 3] = bytes(int(c * g + 0.5) for c in d[3 * k:3 * k + 3])


def blend(target: Target, over: Target, mask: Any, backend: str | None = None) -> None:
    """Lay ``over`` on ``target`` where the mask says so. Both show the same thing, so numbers may be mixed."""
    if not (target.width, target.height) == (over.width, over.height) == (mask.width, mask.height):
        raise ValueError("both pictures and the mask must be of one size")
    if not isinstance(target, Raster):
        return target.blend(over, mask)
    over = finished(over)
    how = backend or BACKENDS[0]
    if how == "cv2":
        target.view[:] = cv2.blendLinear(over.view, target.view, mask.view, 1.0 - mask.view)
    elif how == "numpy":
        a, b = target.view.astype(np.float32), over.view.astype(np.float32)
        target.view[:] = (a + mask.view[:, :, None] * (b - a) + 0.5).astype(np.uint8)
    else:
        a, b = target.data, over.data
        for k, s in enumerate(mask.data):
            if s > 0.0:
                for i in range(3 * k, 3 * k + 3):
                    a[i] = int(a[i] + s * (b[i] - a[i]) + 0.5)


def fade(target: Target, share: float) -> None:
    """The whole picture at this share of its light."""
    if not isinstance(target, Raster):
        return target.colour((share, share, share)) if share < 1.0 else None
    if share < 1.0:
        g = max(0.0, share) ** (1.0 / GAMMA)
        target.data[:] = target.data.translate(bytes(int(n * g + 0.5) for n in range(256)))


def colour(target: Target, shares: Sequence[float]) -> None:
    """Red, green and blue each at a share of their light."""
    if not isinstance(target, Raster):
        return target.colour(shares) if min(shares) < 1.0 else None
    for c, share in enumerate(shares):
        if share < 1.0:
            g = max(0.0, share) ** (1.0 / GAMMA)
            target.data[c::3] = target.data[c::3].translate(bytes(int(n * g + 0.5) for n in range(256)))


def darken(target: Raster, spans: Iterable[tuple[int, float, float]]) -> None:
    """Switch pixels off: ``(row, from, to)``, rounded outward. Nothing drawn later may undo this.

    Only for a picture in ordinary memory. What a graphics card has drawn comes back first (``finished``).
    """
    w, d = target.width, target.data
    for row, a, b in spans:
        first, last = max(0, math.floor(a)), min(w, math.ceil(b))
        if 0 <= row < target.height and last > first:
            d[3 * (row * w + first):3 * (row * w + last)] = bytes(3 * (last - first))


def make_mask(width: int, height: int, share: Callable[[float, float], float]) -> Mask:
    """Ask ``share`` at every pixel centre. Slow and plain; the fast ways are checked against it."""
    return Mask(width, height, array("f", (share(x + 0.5, y + 0.5) for y in range(height) for x in range(width))))
