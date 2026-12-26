"""The wall as a window: pictures that change perspective as the viewer moves.

Track the viewer's eyes, draw a virtual scene as seen from there through the wall, and warp
it into the projectors. Every derived number in docs/HOLODECK_PARALLAX.md is here:

1. geometry   the off-centre view through a real wall, and the warp into each projector
2. swim       how far a virtual object slides when the eye position is late or wrong
3. eyes       which camera can see the eyes of someone who is looking at the wall
4. surfaces   slanted light, folds at room corners, and how deep the illusion may go
5. company    what a second person sees, and when to settle for a neutral view
6. computer   pixels, memory traffic and outputs for each board

``python3 -m sim parallax`` prints the numbers and draws the figure.
"""

from __future__ import annotations

import math
import random
from collections.abc import Callable, Sequence
from dataclasses import dataclass
from itertools import combinations

from .antimap import HALF_PUPIL_GAP, NECK_TO_EYE, EyeCamera, EyeFilter, HeadMotion
from .holodeck import CINEBEAM, HD309, Tiling
from .painting import Colour
from .room import Box, Scene, Shell
from .vec import Vec, add, angle_between, cross, dot, norm, rot_z, scale, sub, unit
from .vec import matvec as turn

TILES_4K = Tiling(CINEBEAM, 3, portrait=True)
EYE_HEIGHT = 1.62


# --- 1. geometry ----------------------------------------------------------------------------------

@dataclass(frozen=True)
class Wall:
    """A flat rectangle seen from inside the room. ``corner`` is its lower left."""

    corner: Vec
    right: Vec
    up: Vec
    width: float
    height: float

    @property
    def normal(self) -> Vec:
        """Into the room."""
        return cross(self.right, self.up)

    def point(self, u: float, v: float) -> Vec:
        """Metres along the wall and up it, to a place in the room."""
        return add(self.corner, add(scale(self.right, u), scale(self.up, v)))

    def coordinates(self, x: Vec) -> tuple[float, float]:
        rel = sub(x, self.corner)
        return dot(rel, self.right), dot(rel, self.up)

    def meet(self, o: Vec, d: Vec) -> Vec | None:
        """Where a ray crosses the wall's plane."""
        slope = dot(d, self.normal)
        if slope >= -1e-12:
            return None
        t = dot(sub(self.corner, o), self.normal) / slope
        return add(o, scale(d, t)) if t > 0 else None


FRONT = Wall((-2.25, 3.0, 0.1), (1.0, 0.0, 0.0), (0.0, 0.0, 1.0), 4.5, 2.5)
SIDE = Wall((2.25, 3.0, 0.1), (0.0, -1.0, 0.0), (0.0, 0.0, 1.0), 3.0, 2.5)  # meets FRONT in a corner
Matrix = tuple[tuple[float, ...], ...]


def off_axis(wall: Wall, eye: Vec, near: float = 0.05, far: float = 100.0) -> Matrix:
    """The 4 x 4 matrix a graphics card needs: the view from ``eye`` through ``wall``.

    The window is not centred in front of the eye, so the view pyramid leans. The four
    slopes of its sides are read off the wall's corners.
    """
    r, u, n = wall.right, wall.up, wall.normal
    low, high = sub(wall.corner, eye), sub(wall.point(wall.width, wall.height), eye)
    k = near / -dot(low, n)
    left, right, bottom, top = k * dot(low, r), k * dot(high, r), k * dot(low, u), k * dot(high, u)
    lens = ((2 * near / (right - left), 0.0, (right + left) / (right - left), 0.0),
            (0.0, 2 * near / (top - bottom), (top + bottom) / (top - bottom), 0.0),
            (0.0, 0.0, -(far + near) / (far - near), -2 * far * near / (far - near)),
            (0.0, 0.0, -1.0, 0.0))
    view = tuple((*axis, -dot(axis, eye)) for axis in (r, u, n)) + ((0.0, 0.0, 0.0, 1.0),)
    return tuple(tuple(sum(lens[i][k] * view[k][j] for k in range(4)) for j in range(4)) for i in range(4))


def through(matrix: Matrix, wall: Wall, x: Vec) -> tuple[float, float] | None:
    """Where the matrix draws a virtual point, in metres on the wall."""
    a, b, _, w = (sum(row[k] * (*x, 1.0)[k] for k in range(4)) for row in matrix)
    return (0.5 * (a / w + 1.0) * wall.width, 0.5 * (b / w + 1.0) * wall.height) if w > 0 else None


def drawn_at(wall: Wall, eye: Vec, x: Vec) -> Vec:
    """The same by plain geometry: the line from the eye to the point crosses the wall here."""
    d = sub(x, eye)
    return add(eye, scale(d, dot(sub(wall.corner, eye), wall.normal) / dot(d, wall.normal)))


@dataclass(frozen=True)
class Tile:
    """One projector as a pinhole: where it is, its axes (right, down, forward), and its raster."""

    origin: Vec
    axes: tuple[Vec, Vec, Vec]
    fov_h: float
    fov_v: float
    width: int
    height: int

    def ray(self, u: float, v: float) -> Vec:
        """Direction of pixel position ``u, v``."""
        r, d, f = self.axes
        x = (2.0 * u / self.width - 1.0) * math.tan(0.5 * self.fov_h)
        y = (2.0 * v / self.height - 1.0) * math.tan(0.5 * self.fov_v)
        return unit(add(f, add(scale(r, x), scale(d, y))))

    def pixel(self, x: Vec) -> tuple[float, float] | None:
        rel = sub(x, self.origin)
        r, d, f = self.axes
        w = dot(rel, f)
        if w <= 0:
            return None
        return (0.5 * self.width * (1.0 + dot(rel, r) / w / math.tan(0.5 * self.fov_h)),
                0.5 * self.height * (1.0 + dot(rel, d) / w / math.tan(0.5 * self.fov_v)))


def tile_toward(origin: Vec, target: Vec, fov_h: float, fov_v: float, width: int, height: int,
                yaw: float = 0.0) -> Tile:
    f = unit(sub(target, origin))
    r = unit(cross(f, (0.0, 0.0, 1.0)))
    r, f = turn(rot_z(yaw), r), turn(rot_z(yaw), f)
    return Tile(origin, (r, cross(f, r), f), fov_h, fov_v, width, height)


def gen1_tile(origin: Vec, target: Vec) -> Tile:
    return tile_toward(origin, target, HD309.fov_h, HD309.fov_v, HD309.width, HD309.height)


def gen2_tiles(origin: Vec, target: Vec) -> list[Tile]:
    """Three 4K projectors on their sides, fanned across the wall."""
    e = TILES_4K.engine
    return [tile_toward(origin, target, e.fov_v, e.fov_h, e.height, e.width, k * TILES_4K.spacing)
            for k in (1, 0, -1)]


@dataclass(frozen=True)
class Texture:
    """The first pass: something sampled on a grid across the wall."""

    wall: Wall
    columns: int
    rows: int
    texels: list[Vec]

    def sample(self, x: Vec) -> Vec:
        """The second pass reads between the four nearest samples."""
        u, v = self.wall.coordinates(x)
        a = min(max(u / self.wall.width * self.columns - 0.5, 0.0), self.columns - 1.001)
        b = min(max(v / self.wall.height * self.rows - 0.5, 0.0), self.rows - 1.001)
        i, j = int(a), int(b)
        p, q = a - i, b - j
        t = self.texels
        k = j * self.columns + i
        return tuple((1 - q) * ((1 - p) * t[k][n] + p * t[k + 1][n])
                     + q * ((1 - p) * t[k + self.columns][n] + p * t[k + self.columns + 1][n]) for n in range(3))


def first_pass(wall: Wall, eye: Vec, look: Callable[[Vec, Vec], Vec], columns: int, rows: int) -> Texture:
    """Ask the scene what lies along the line from the eye through each sample of the wall."""
    texels = []
    for j in range(rows):
        for i in range(columns):
            p = wall.point((i + 0.5) * wall.width / columns, (j + 0.5) * wall.height / rows)
            texels.append(look(eye, unit(sub(p, eye))))
    return Texture(wall, columns, rows, texels)


def two_pass_error(tile: Tile, eye: Vec, wall: Wall = FRONT, depth: float = 2.0, columns: int = 480,
                   rows: int = 270, grid: int = 24) -> dict[str, float]:
    """The full chain against a direct trace, for a steeply slanted virtual picture behind the wall.

    Each projector pixel is followed to the wall and reads the first pass there. What it read
    should lie on the viewer's own sight line through that spot. Millimetres on the wall.
    The picture stands ``depth`` behind the middle of the wall, turned 45 degrees to it.
    """
    back = wall.normal
    facing = unit(add(back, scale(wall.right, 1.0)))
    pivot = add(wall.point(0.5 * wall.width, 0.5 * wall.height), scale(back, -depth))

    def look(o: Vec, d: Vec) -> Vec:
        return add(o, scale(d, dot(sub(pivot, o), facing) / dot(d, facing)))

    texture = first_pass(wall, eye, look, columns, rows)
    worst = total = count = 0
    for i in range(grid):
        for j in range(grid):
            spot = wall.meet(tile.origin, tile.ray((i + 0.5) * tile.width / grid, (j + 0.5) * tile.height / grid))
            if spot is None:
                continue
            u, v = wall.coordinates(spot)
            edge = wall.width / columns
            if not (edge < u < wall.width - edge and edge < v < wall.height - edge):
                continue
            miss = 1e3 * norm(sub(drawn_at(wall, eye, texture.sample(spot)), spot))
            worst, total, count = max(worst, miss), total + miss, count + 1
    return {"worst_mm": worst, "mean_mm": total / count, "share": count / grid**2}


# --- 2. swim --------------------------------------------------------------------------------------

def slide_gain(distance: float, depth: float) -> float:
    """Millimetres the drawing must move on the wall for each millimetre the eye moves sideways.

    ``depth`` is behind the wall; negative stands out in front of it. Far behind, the drawing
    keeps up with the viewer. In front, it runs the other way, and faster the nearer it comes.
    """
    return 1.0 if math.isinf(depth) else depth / (distance + depth)


def swim(speed: float, delay: float, distance: float = 3.0, depth: float = 1.0) -> float:
    """Metres a virtual object is out of place on the wall while the viewer walks past."""
    return speed * delay * abs(slide_gain(distance, depth))


PIPELINES = {  # typical, not worst: ms from the middle of the exposure to the middle of the shown frame
    "Gen 1 as designed, ring cameras": {
        "camera": 2.0 + 8.0, "find the viewer": 12.0, "track": 3.0, "draw the scene": 12.0, "warp": 2.0,
        "wait for video frame": 8.3, "projector": 16.7, "half a frame": 8.3},
    "Gen 1 with an eye camera, late warp": {
        "camera": 0.5 + 4.0, "find the viewer": 4.0, "track": 0.5, "draw the scene": 12.0, "warp": 2.0,
        "wait for video frame": 0.0, "projector": 16.7, "half a frame": 8.3},
    "Gen 2, 4K at 60 Hz, late warp": {
        "camera": 0.5 + 4.0, "find the viewer": 4.0, "track": 0.5, "draw the scene": 10.0, "warp": 2.0,
        "wait for video frame": 0.0, "projector": 16.7, "half a frame": 8.3},
    "Gen 2, 1080p at 240 Hz, late warp": {
        "camera": 0.25 + 2.0, "find the viewer": 2.0, "track": 0.3, "draw the scene": 3.5, "warp": 0.7,
        "wait for video frame": 0.0, "projector": 4.2, "half a frame": 2.1},
}


def delay(name: str, late: bool | None = None) -> float:
    """Seconds from seeing the eye to light on the wall.

    With a late warp the drawing uses the eye as it was, and the warp corrects it with a
    fresher one, so the time spent drawing drops out of what the viewer notices.
    """
    stages = PIPELINES[name]
    late = "late warp" in name if late is None else late
    return 1e-3 * (sum(stages.values()) - (stages["draw the scene"] if late else 0.0))


def late_warp_left(moved: float, depth: float, assumed: float = 1.0, distance: float = 3.0) -> float:
    """What a late warp leaves wrong. It slides the whole picture as if all of it were ``assumed`` deep."""
    return moved * abs(slide_gain(distance, depth) - slide_gain(distance, assumed))


@dataclass(frozen=True)
class Watcher:
    """What tells the computer where the viewer is."""

    name: str
    across: float  # rad, one sigma of direction in each look
    near_far: float  # share of the distance, one sigma of range in each look
    rate: float  # looks per second
    sees_eyes: bool  # False: it follows the head, and guesses the eyes from its middle


EYES = EyeCamera()
WATCHERS = (
    Watcher("Eye camera pair at the wall", EYES.pixel * EYES.centroid, EYES.range_sigma(2.5) / 2.5, 120.0, True),
    Watcher("Ring cameras and range sensors, seeing the face", 0.5 * math.radians(0.125), 0.02, 60.0, True),
    Watcher("Ring cameras and range sensors, from behind", 0.5 * math.radians(0.125), 0.02, 60.0, False),
)
WALKS = {  # speed m/s, peak head turn deg/s
    "standing still": (0.0, 0.0),
    "strolling, looking around": (0.5, 60.0),
    "walking, glancing about": (1.0, 105.0),
    "hurrying": (2.0, 200.0),
}


def middle(motion: HeadMotion, t: float) -> Vec:
    """Half way between the eyes, metres from the wall along x and across it along y."""
    return scale(add(motion.eye(t, -1.0), motion.eye(t, 1.0)), 0.5)


def _head(motion: HeadMotion, t: float) -> Vec:
    yaw = motion._yaw(t)
    return add(middle(motion, t), (NECK_TO_EYE * math.cos(yaw), NECK_TO_EYE * math.sin(yaw), 0.0))


@dataclass
class ViewerFilter:
    """The eye tracker's predictor, run twice: once for direction, once for range.

    Range from the ring is ten times worse than direction. Filtered together, that noise
    would be taken for real movement and predicted forward; apart, the range is simply
    believed less. Each prediction is also cut back when the speed it rests on is no larger
    than the filter's own doubt about it, so a viewer who stands still sees a still picture.
    """

    watcher: Watcher
    distance: float  # m, typical, to turn an angle into the filter's metres
    doubt: float = 3.0  # standard errors of speed at which half of the prediction is used
    way: EyeFilter = None
    far: EyeFilter = None

    def __post_init__(self) -> None:
        self.way = EyeFilter(noise=self.watcher.across * self.distance, jerk=300.0)
        self.far = EyeFilter(noise=self.watcher.near_far * self.distance, jerk=30.0)

    def update(self, t: float, seen: Vec) -> None:
        z = norm(seen)
        self.way.update(t, scale(seen, self.distance / z))
        self.far.update(t, (z, 0.0, 0.0))

    def at(self, t: float | None = None) -> Vec:
        """The eye at time ``t``, or where it was last believed to be."""
        way, far = (f.state[0] if t is None else self._ahead(f, t) for f in (self.way, self.far))
        return scale(unit(way), far[0])

    def _ahead(self, f: EyeFilter, t: float) -> Vec:
        speed = dot(f.state[1], f.state[1])
        trust = speed / (speed + self.doubt**2 * f.cov[1][1])
        return add(f.state[0], scale(sub(f.predict(t), f.state[0]), trust))


@dataclass(frozen=True)
class Walk:
    motion: HeadMotion
    watcher: Watcher
    late: float  # s, eye seen to light on the wall
    predict: bool = True
    depth: float = 1.0
    seconds: float = 5.0
    seed: int = 0


def swim_errors(job: Walk) -> list[float]:
    """Metres a virtual object is out of place on the wall, sampled while someone moves.

    The wall is x = 0 and the scene lies behind it. The object is straight ahead of the
    middle of the walk.
    """
    rng = random.Random(job.seed)
    w, period = job.watcher, 1.0 / job.watcher.rate
    tracker = ViewerFilter(w, job.motion.distance)
    target = (-job.depth, 0.0, 0.0)
    wall = Wall((0.0, 5.0, -5.0), (0.0, -1.0, 0.0), (0.0, 0.0, 1.0), 10.0, 10.0)
    out: list[float] = []
    for k in range(int(job.seconds / period)):
        shot = k * period
        true = middle(job.motion, shot) if w.sees_eyes else sub(_head(job.motion, shot), (NECK_TO_EYE, 0.0, 0.0))
        z = norm(true)
        far = 1.0 + rng.gauss(0.0, w.near_far)
        seen = (true[0] * far, true[1] * far + rng.gauss(0.0, w.across * z), true[2] * far
                + rng.gauss(0.0, w.across * z))
        tracker.update(shot, seen)
        if shot < 0.5:
            continue
        eye = tracker.at(shot + job.late if job.predict else None)
        now = middle(job.motion, shot + job.late)
        out.append(norm(sub(drawn_at(wall, eye, target), drawn_at(wall, now, target))))
    return out


def walks(name: str, watcher: Watcher, late: float, predict: bool, count: int = 12,
          depth: float = 1.0) -> list[Walk]:
    speed, rate = WALKS[name]
    out = []
    for k in range(count):
        rng = random.Random(f"{name}/{k}")
        motion = HeadMotion(speed, math.radians(rate), distance=rng.uniform(2.0, 3.0), phase=rng.random(),
                            heading=rng.uniform(-0.5, 0.5), turn_every=rng.uniform(1.0, 2.0),
                            turn_angle=math.radians(40.0))
        out.append(Walk(motion, watcher, late, predict, depth, seed=rng.randrange(1 << 30)))
    return out


def usual(values: Sequence[float], share: float = 0.95) -> float:
    got = sorted(values)
    return got[min(len(got) - 1, int(share * len(got)))]


def swim_study(pool, count: int = 12) -> dict:
    """95 % of the time the object is no farther out of place than this, mm on the wall."""
    plans: list[tuple[tuple, list[Walk]]] = []
    for pipe in PIPELINES:
        watcher = WATCHERS[1] if "ring" in pipe else WATCHERS[0]
        for name in WALKS:
            for predict in (False, True):
                plans.append((("delay", pipe, name, predict), walks(name, watcher, delay(pipe), predict, count)))
    for watcher in WATCHERS:
        for name in WALKS:
            plans.append((("watcher", watcher.name, name, True),
                          walks(name, watcher, delay("Gen 2, 4K at 60 Hz, late warp"), True, count)))
    jobs = [job for _, group in plans for job in group]
    done = iter(pool.map(swim_errors, jobs, chunksize=8))
    out: dict = {"delay": {}, "watcher": {}}
    for (kind, label, name, predict), group in plans:
        errors = [e for _ in group for e in next(done)]
        spot = out[kind].setdefault(label, {}).setdefault(name, {})
        spot["predicted" if predict else "as seen"] = 1e3 * usual(errors)
    return out


# --- 3. whose eyes can be seen --------------------------------------------------------------------

@dataclass(frozen=True)
class Arrangement:
    """Staff and viewer in the room of ``FRONT``. The viewer looks at the middle of the wall."""

    name: str
    staff: Vec
    viewer: Vec = (0.0, 0.0, EYE_HEIGHT)


ARRANGEMENTS = (
    Arrangement("Staff behind the viewer", (0.6, -1.0, 1.65)),
    Arrangement("Staff beside the viewer", (1.2, 0.0, 1.65)),
    Arrangement("Staff ahead and to one side", (1.2, 0.9, 1.65)),
)
WALL_CAMERA = (0.0, 2.95, 0.5)  # a small eye camera pair below the picture
PUPILS_TO, FACE_TO = math.radians(45.0), math.radians(75.0)  # how far round a face still shows them, assumed


def looking_at() -> Vec:
    return FRONT.point(0.5 * FRONT.width, 1.5)


def face_angle(viewer: Vec, camera: Vec, target: Vec | None = None) -> float:
    """Angle between where a face points and the camera. Beyond 90 degrees it sees hair."""
    return angle_between(sub(target or looking_at(), viewer), sub(camera, viewer))


def shadow(staff: Vec, viewer: Vec, wall: Wall = FRONT, half: float = 0.25) -> tuple[float, float] | None:
    """The stretch of wall, in metres along it, that the viewer's body keeps dark. None if outside."""
    ahead = sub(viewer, staff)
    if dot(ahead, wall.normal) >= -0.05:  # the viewer is not between the staff and the wall
        return None
    side = unit(cross((ahead[0], ahead[1], 0.0), (0.0, 0.0, 1.0)))
    ends = []
    for s in (-half, half):
        spot = wall.meet(staff, sub(add(viewer, scale(side, s)), staff))
        if spot is None:
            return None
        ends.append(wall.coordinates(spot)[0])
    lo, hi = max(0.0, min(ends)), min(wall.width, max(ends))
    return (lo, hi) if hi > lo else None


def arrangement(a: Arrangement) -> dict:
    staff, viewer = a.staff, a.viewer
    dark = shadow(staff, viewer)
    face = face_angle(viewer, staff)
    distance = norm(sub(staff, viewer))
    beam = sub(looking_at(), staff)
    return {"face_deg": math.degrees(face), "distance_m": distance,
            "shows": "pupils" if face < PUPILS_TO else "one side of the face" if face < FACE_TO else "no eyes",
            "off_beam_deg": math.degrees(angle_between(beam, sub(viewer, staff))),
            "in_beam": angle_between(beam, sub(viewer, staff)) < 0.5 * TILES_4K.field[0],
            "eye_faces_lens": face < PUPILS_TO,
            "pupil_px": 4e-3 / distance / math.radians(0.125),
            "wall_m": dot(sub(staff, FRONT.corner), FRONT.normal),
            "shadow_m": None if dark is None else dark[1] - dark[0]}


# --- 4. surfaces ----------------------------------------------------------------------------------

SLANTS = (0.0, 30.0, 45.0, 60.0, 70.0)


def slanted(incidence: float, distance: float = 3.0, engine=CINEBEAM) -> dict[str, float]:
    """One pixel landing at an angle: longer one way, and fainter."""
    across = distance * engine.pixel
    return {"pixel_mm": 1e3 * across, "stretched_mm": 1e3 * across / math.cos(incidence),
            "stretch": 1.0 / math.cos(incidence), "light": math.cos(incidence)}


def fold_kink(eye_error: float, depth: float = 1.0, eye: Vec = (0.0, 0.0, EYE_HEIGHT)) -> float:
    """Bend, in degrees, that a straight virtual rail shows where it crosses the room's corner.

    The rail lies ``depth`` beyond both walls' corner. With the eye where the computer thinks
    it is, the two halves line up. ``eye_error`` metres to one side, they do not.
    """
    used = add(eye, (eye_error, 0.0, 0.0))
    fold = FRONT.point(FRONT.width, 1.4)
    way = unit((1.0, -1.0, 0.25))  # slopes up as it passes behind the corner
    beyond = add(fold, scale(unit(sub(fold, eye)), depth))

    forward = unit(sub(fold, eye))
    across = unit(cross(forward, (0.0, 0.0, 1.0)))
    above = cross(across, forward)

    def shown(t: float) -> tuple[float, float]:
        """On a flat screen square to the line of sight, where straight things look straight."""
        x = add(beyond, scale(way, t))
        hit = drawn_at(FRONT, used, x)
        if hit[0] > fold[0]:
            hit = drawn_at(SIDE, used, x)
        d = sub(hit, eye)
        return dot(d, across) / dot(d, forward), dot(d, above) / dot(d, forward)

    # Find where the drawing crosses the fold, then compare its direction on each side.
    lo, hi = -2.0, 2.0
    for _ in range(60):
        mid = 0.5 * (lo + hi)
        lo, hi = (mid, hi) if drawn_at(FRONT, used, add(beyond, scale(way, mid)))[0] < fold[0] else (lo, mid)
    (x0, y0), (x1, y1), (x2, y2), (x3, y3) = (shown(t) for t in (lo - 0.05, lo - 1e-6, hi + 1e-6, hi + 0.05))
    return abs(math.degrees(math.atan2(y1 - y0, x1 - x0) - math.atan2(y3 - y2, x3 - x2)))


def fold_break(map_error: float, projector: Vec, eye: Vec = (0.0, 0.0, EYE_HEIGHT)) -> float:
    """Radians a line jumps at the corner if the map has the side wall ``map_error`` metres out of place."""
    true = Wall(add(SIDE.corner, (map_error, 0.0, 0.0)), SIDE.right, SIDE.up, SIDE.width, SIDE.height)
    want = SIDE.point(0.02, 1.4)
    lands = true.meet(projector, sub(want, projector))
    return angle_between(sub(want, eye), sub(lands, eye))


def eyes_disagree(distance: float, depth: float) -> float:
    """Radians between the two eyes' views that a real object would show and a painted one cannot."""
    gap = 2.0 * HALF_PUPIL_GAP
    real = 0.0 if math.isinf(depth) else gap / (distance + depth)
    return gap / distance - real


def room_to_move(depth_out: float, picture: float, distance: float = 3.0) -> float:
    """How far each way the viewer may step before an object standing out of the wall runs off the picture."""
    return 0.5 * picture / abs(slide_gain(distance, -depth_out))


# --- 5. company -----------------------------------------------------------------------------------

LIMIT = math.radians(2.0)  # largest angle by which a guest may see things out of place, chosen


def misplaced(viewer: Vec, drawn_for: Vec, depth: float, wall: Wall = FRONT) -> float:
    """Radians between where a virtual object belongs and where ``viewer`` sees it."""
    here = wall.coordinates(viewer)
    x = add(wall.point(here[0], here[1]), scale(wall.normal, -depth))
    return angle_between(sub(x, viewer), sub(drawn_at(wall, drawn_for, x), viewer))


def fair_view(viewers: Sequence[Vec]) -> Vec:
    """The point that keeps the farthest viewer as near as possible: a smallest circle, on the plan."""
    if len(viewers) == 1:
        return viewers[0]
    height = sum(v[2] for v in viewers) / len(viewers)
    spots = [scale(add(a, b), 0.5) for a, b in combinations(viewers, 2)]
    for a, b, c in combinations(viewers, 3):
        ax, ay, bx, by = b[0] - a[0], b[1] - a[1], c[0] - a[0], c[1] - a[1]
        d = 2.0 * (ax * by - ay * bx)
        if abs(d) > 1e-9:
            p, q = ax * ax + ay * ay, bx * bx + by * by
            spots.append((a[0] + (by * p - ay * q) / d, a[1] + (ax * q - bx * p) / d, height))

    def reach(s: Vec) -> float:
        return max(math.hypot(s[0] - v[0], s[1] - v[1]) for v in viewers)

    x, y, _ = min((s for s in spots), key=reach)
    return (x, y, height)


def shared_depth(viewers: Sequence[Vec], drawn_for: Vec, depth: float = 1.0, limit: float = LIMIT,
                 wall: Wall = FRONT) -> float:
    """Share of the scene's depth that keeps every viewer within ``limit``."""
    def worst(k: float) -> float:
        return max(misplaced(v, drawn_for, k * depth, wall) for v in viewers)

    if worst(1.0) <= limit:
        return 1.0
    lo, hi = 0.0, 1.0
    for _ in range(40):
        mid = 0.5 * (lo + hi)
        lo, hi = (mid, hi) if worst(mid) <= limit else (lo, mid)
    return lo


@dataclass
class Audience:
    """Whose view is drawn. One person gets the real thing; company fades it to a shared one."""

    fade: float = 1.5  # s to move most of the way to a new choice
    patience: float = 2.0  # s a newcomer must stay before the picture changes
    view: Vec | None = None
    depth: float = 1.0
    _count: int = 0
    _since: float = 0.0
    _time: float = 0.0

    def step(self, now: float, viewers: Sequence[Vec]) -> tuple[Vec | None, float]:
        """(point to draw for, share of depth) at time ``now``."""
        if not viewers:
            return self.view, self.depth  # nobody to fool: hold still
        if self.view is None:
            self.view, self._count, self._time = fair_view(viewers), len(viewers), now
        if len(viewers) != self._count and now - self._since >= self.patience:
            self._count = len(viewers)
        if len(viewers) == self._count:
            self._since = now
        alone = self._count == 1
        near = min(viewers, key=lambda v: norm(sub(v, self.view)))
        goal = near if alone else fair_view(viewers)
        deep = 1.0 if alone else shared_depth(viewers, goal)
        k = 1.0 - math.exp(-max(0.0, now - self._time) / self.fade)
        self._time = now
        if alone and norm(sub(goal, self.view)) < 0.15:
            self.view = goal  # already with this person: follow without any lag
        else:
            self.view = add(self.view, scale(sub(goal, self.view), k))
        self.depth += k * (deep - self.depth)
        return self.view, self.depth


# --- 6. computer ----------------------------------------------------------------------------------

@dataclass(frozen=True)
class Board:
    name: str
    gflops: float  # peak, 32-bit
    memory: float  # GB/s
    watts: float
    outputs: str
    screens_4k60: int


BOARDS = (  # arithmetic is cores x 2 x clock; the last is one common card in a small computer
    Board("Raspberry Pi CM5 (in Gen 1)", 77.0, 17.1, 7.0, "two at 4K60", 2),
    Board("Jetson Orin Nano Super", 2090.0, 102.0, 25.0, "one at 4K30", 0),
    Board("Jetson Orin NX 16 GB", 2400.0, 102.4, 25.0, "one port, up to 8K60", 1),
    Board("Small PC with a desktop graphics card, 8 GB class", 15000.0, 272.0, 160.0, "four at 4K60", 4),
)
RASTERS = {"Gen 1, 720p at 60 Hz": (1, 1280 * 720 * 60.0), "Gen 2, three 4K at 60 Hz": (3, 3 * 3840 * 2160 * 60.0),
           "Gen 2, three 1080p at 240 Hz": (3, 3 * 1920 * 1080 * 240.0)}
MARGIN = 1.3  # first pass drawn larger than what is shown, so the late warp has something to pull in
# Bytes moved per pixel: colour, depth and texture reads; four samples and a write; the video signal.
BYTES = {"draw the scene": 4 + 8 + 16, "warp": 16 + 4, "send to the projector": 4}
USABLE = 0.3  # share of peak arithmetic a real scene gets
SCENE = 1000.0  # operations per pixel for a plainly lit scene, assumed


def load(raster: str, detail: float = 1.0) -> dict[str, float]:
    """``detail`` is the first pass's resolution along each side, as a share of the projector's."""
    _, rate = RASTERS[raster]
    drawn = MARGIN * rate * detail**2
    traffic = drawn * BYTES["draw the scene"] + rate * (BYTES["warp"] + BYTES["send to the projector"])
    return {"pixels_per_s": rate, "gb_per_s": 1e-9 * traffic, "gflops": 1e-9 * (drawn * SCENE + rate * 60.0)}


def fits(board: Board, raster: str, detail: float = 1.0) -> dict:
    need = load(raster, detail)
    heads = RASTERS[raster][0]
    arithmetic = need["gflops"] / (USABLE * board.gflops)
    traffic = need["gb_per_s"] / (0.7 * board.memory)
    return {"arithmetic": arithmetic, "memory": traffic, "outputs": board.screens_4k60 >= heads,
            "ops_per_pixel": 1e9 * USABLE * board.gflops / (MARGIN * need["pixels_per_s"] * detail**2),
            "ok": arithmetic <= 1.0 and traffic <= 1.0 and (heads == 1 or board.screens_4k60 >= heads)}


# --- a scene to look at ---------------------------------------------------------------------------

def _gallery() -> Scene:
    """A plain hall behind the wall: floor grid, three blocks. In metres behind the wall, x across."""
    return Scene(Shell((4.5, 4.0, 2.5), 0.8), [
        Box("near", (1.45, 0.75, 0.45), (0.5, 0.5, 0.9)), Box("tall", (3.0, 1.9, 0.9), (0.55, 0.55, 1.8)),
        Box("far", (2.0, 3.2, 0.35), (0.7, 0.5, 0.7))])


GALLERY = _gallery()
TINTS = {"near": (0.90, 0.36, 0.13), "tall": (0.09, 0.34, 0.75), "far": (0.0, 0.55, 0.40)}


def gallery_colour(o: Vec, d: Vec) -> Colour:
    """What lies along a ray behind ``FRONT``: ``o`` and ``d`` in the room, wall plane y = 3."""
    start = (o[0] - FRONT.corner[0], o[1] - 3.0, o[2] - FRONT.corner[2])
    t = -start[1] / d[1]
    enter = tuple(start[i] + (t + 1e-6) * d[i] for i in range(3))
    if not (0.0 < enter[0] < 4.5 and 0.0 < enter[2] < 2.5):
        return (0.05, 0.05, 0.06)
    hit = GALLERY.raycast(enter, d)
    lit = 0.55 + 0.45 * abs(hit.normal[2]) + 0.15 * hit.normal[0]
    if hit.name in TINTS:
        return tuple(min(1.0, lit * c) for c in TINTS[hit.name])
    x, y, z = hit.point
    a, b = (x, y) if hit.name in ("floor", "ceiling") else (y, z) if hit.name.startswith("wall-x") else (x, z)
    line = min(abs(math.remainder(a, 0.5)), abs(math.remainder(b, 0.5))) < 0.018
    shade = (0.62 if hit.name == "floor" else 0.80) * lit * (1.0 - 0.09 * y)
    return (0.35 * shade, 0.38 * shade, 0.42 * shade) if line else (shade, shade, 0.99 * shade)


def seen_by(viewer: Vec, drawn_for: Vec, width: int = 168, height: int = 112, half: float = 0.62) -> list[Colour]:
    """The wall as ``viewer`` sees it when the picture is drawn for ``drawn_for``."""
    forward = unit(sub(FRONT.point(0.5 * FRONT.width, 1.25), viewer))
    right = unit(cross(forward, (0.0, 0.0, 1.0)))
    up = cross(right, forward)
    out = []
    for j in range(height):
        for i in range(width):
            x, y = (2.0 * (i + 0.5) / width - 1.0) * half, (1.0 - 2.0 * (j + 0.5) / height) * half * height / width
            d = unit(add(forward, add(scale(right, x), scale(up, y))))
            spot = FRONT.meet(viewer, d)
            u, v = FRONT.coordinates(spot) if spot else (-1.0, -1.0)
            inside = 0.0 < u < FRONT.width and 0.0 < v < FRONT.height
            out.append(gallery_colour(drawn_for, unit(sub(spot, drawn_for))) if inside else (0.05, 0.05, 0.06))
    return out


# --- report ---------------------------------------------------------------------------------------

SPEEDS, DELAYS = (0.5, 1.0, 2.0), (0.016, 0.030, 0.045, 0.060)
DEPTHS = (-1.0, -0.5, 0.5, 1.0, 3.0, math.inf)


def report() -> dict:
    """Everything that needs no random trials."""
    eye = (0.4, 0.0, EYE_HEIGHT)
    staff = ARRANGEMENTS[2].staff
    aim = FRONT.point(0.5 * FRONT.width, 1.25)
    tiles = {"gen1": [gen1_tile(staff, aim)], "gen2": gen2_tiles(staff, aim)}
    matrix = off_axis(FRONT, eye)
    points = [(x, 3.0 + y, z) for x in (-2.0, 0.3, 1.7) for y in (-1.0, 0.5, 4.0, 40.0) for z in (0.3, 1.2, 2.4)]
    drift = max(math.dist(through(matrix, FRONT, p), FRONT.coordinates(drawn_at(FRONT, eye, p))) for p in points)
    pair = [(-0.5, 0.0, EYE_HEIGHT), (0.5, 0.0, EYE_HEIGHT)]
    three = [*pair, (0.0, -0.8, EYE_HEIGHT)]
    wide = [(-1.2, 0.0, EYE_HEIGHT), (1.2, -0.3, EYE_HEIGHT)]
    return {
        "matrix_against_geometry_mm": 1e3 * drift,
        "two_pass": {name: [two_pass_error(t, eye) for t in group] for name, group in tiles.items()},
        "slide_gain": {f"{d:g}": slide_gain(3.0, d) for d in DEPTHS},
        "swim_mm": {f"{d:g}": {f"{v:g}": {f"{1e3 * t:g}": 1e3 * swim(v, t, 3.0, d) for t in DELAYS}
                               for v in SPEEDS} for d in (1.0, math.inf)},
        "mrad_per_mm": 1.0 / 3.0,
        "delay_ms": {name: {"total": 1e3 * delay(name, False), "felt": 1e3 * delay(name)} for name in PIPELINES},
        "late_warp_mm": {f"{d:g}": 1e3 * late_warp_left(0.010, d) for d in DEPTHS},
        "arrangements": {a.name: arrangement(a) for a in ARRANGEMENTS},
        "wall_camera": {"face_deg": math.degrees(face_angle((0.0, 0.0, EYE_HEIGHT), WALL_CAMERA)),
                        "distance_m": norm(sub(WALL_CAMERA, (0.0, 0.0, EYE_HEIGHT)))},
        "slanted": {f"{a:g}": {"gen2": slanted(math.radians(a)), "gen1": slanted(math.radians(a), engine=HD309)}
                    for a in SLANTS},
        "fold_kink_deg": {f"{1e3 * e:g}": fold_kink(e) for e in (0.0, 0.01, 0.03, 0.10)},
        "fold_break_mrad": {f"{1e3 * m:g}": {name: 1e3 * fold_break(m, p) for name, p in
                                             (("staff ahead", staff), ("staff at the viewer", (0.0, 0.0, 1.65)))}
                            for m in (0.002, 0.006, 0.020)},
        "eyes_disagree_arcmin": {f"{d:g}": 60 * math.degrees(eyes_disagree(3.0, d)) for d in DEPTHS},
        "room_to_move_m": {f"{p:g}": {"gen1": room_to_move(p, 2.1), "gen2": room_to_move(p, 4.5)}
                           for p in (0.5, 1.0, 1.5, 2.0)},
        "guest_deg": {f"{s:g}": {f"{d:g}": math.degrees(misplaced((s, 0.0, EYE_HEIGHT), (0.0, 0.0, EYE_HEIGHT), d))
                                 for d in (0.5, 1.0, 3.0)} for s in (0.3, 0.6, 1.0, 2.0)},
        "groups": {name: {"view": list(fair_view(g)), "depth_share": shared_depth(g, fair_view(g)),
                          "worst_full_deg": math.degrees(max(misplaced(v, fair_view(g), 1.0) for v in g))}
                   for name, g in (("two, 1 m apart", pair), ("three", three), ("two, 2.4 m apart", wide))},
        "load": {name: load(name) for name in RASTERS},
        "boards": {b.name: {name: {"full": fits(b, name), "half": fits(b, name, 0.5)} for name in RASTERS}
                   for b in BOARDS},
    }
