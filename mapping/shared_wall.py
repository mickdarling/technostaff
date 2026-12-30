"""One wall, two viewers: each side of the picture is drawn for the person whose side it is.

A picture has to be drawn for one place, and two people stand in two places. On a wall they can both be served,
if each looks mostly at one side of it:

    left part        drawn for the eyes of whoever looks there, exactly
    between them     drawn for a place that slides from one person to the other, a little further with every pixel
    right part       drawn for the other one, exactly

Nothing is mixed and nothing is cut. A line that runs across the seam bends there and stays one line. What lies far
behind the wall is stretched in between, and nothing in the picture says to whom the middle belongs.

``Sharing`` decides who has which side, and when it is better to draw one picture for the place between the two.
"""

from __future__ import annotations

import math
from collections.abc import Sequence
from dataclasses import dataclass, field

from sim.parallax import Wall, fair_view
from sim.vec import Vec, add, dist, dot, scale, sub

from .homography import Matrix, Point, clipped, invert, metres_to_texture, multiply, wall_to_plane
from .raster import STEEPEST, Raster, Slide, Target, paint, paint_sliding, slide
from .scene import VirtualScene
from .webcam_eye_tracker import Viewer


@dataclass(frozen=True)
class Split:
    """For which place each spot of a wall is drawn. ``seam`` and ``width`` are metres along the wall."""

    left: Vec
    right: Vec
    seam: float
    width: float

    @property
    def one(self) -> bool:
        """Both sides are drawn for the same place, so that this is an ordinary picture."""
        return dist(self.left, self.right) < 1e-4

    def share(self, u: float) -> float:
        """0 where the picture is the left one's, 1 where it is the right one's."""
        return slide((u - self.seam) / self.width + 0.5)

    def place(self, u: float) -> Vec:
        return add(self.left, scale(sub(self.right, self.left), self.share(u)))


# --- drawing ------------------------------------------------------------------------------------------------------

def draw(scene: VirtualScene, target: Target, wall: Wall, split: Split, to_pixel: Matrix,
         backend: str | None = None) -> None:
    """As ``VirtualScene.draw``, with a place of its own for every spot along the wall."""
    a, b = (min(wall.width, max(0.0, split.seam + k * split.width)) for k in (-0.5, 0.5))

    def strip(u0: float, u1: float) -> list[Point]:
        return [(u0, 0.0), (u1, 0.0), (u1, wall.height), (u0, wall.height)]

    if a > 0.0:
        scene.draw(target, wall, split.left, to_pixel, backend, strip(0.0, a))
    if b < wall.width:
        scene.draw(target, wall, split.right, to_pixel, backend, strip(b, wall.width))
    shape = clipped(to_pixel, strip(a, b), target.width, target.height)
    if b <= a or (shape is not None and not shape):
        return
    to_wall = invert(to_pixel)
    paint(target, Raster(1, 1, fill=scene.background),
          multiply(metres_to_texture(wall.width, wall.height, 1, 1), to_wall), shape, backend)
    middle = scale(add(split.left, split.right), 0.5)
    way = Slide(to_wall, split.seam - 0.5 * split.width, split.width)
    for group in scene.groups(middle):
        for panel in group:
            fronts = [dot(sub(eye, panel.place.corner), panel.place.normal) for eye in (split.left, split.right)]
            if max(fronts) <= 1e-6:
                continue
            p = panel.place
            flat = metres_to_texture(p.width, p.height, panel.picture.width, panel.picture.height)
            # What a wall's spot shows of a plane is a sum in which the eye's place appears once. So for a place
            # between two others, the matrix is the same mixture of their matrices.
            one, other = (multiply(flat, wall_to_plane(wall, eye, p), to_wall) for eye in (split.left, split.right))
            paint_sliding(target, panel.picture, (one, other), (fronts[0], fronts[1]), way, shape, backend)


# --- who has which side -------------------------------------------------------------------------------------------

NOBODY, ONE, TOGETHER, APART = "nobody", "one viewer", "together", "apart"
MEET, PART = 0.25, 0.40  # m between the spots two people look at: nearer is one place, further is two
STRETCH = 2.5  # times too wide, at most, for the farthest thing on the seam
STEADY = math.radians(3.0)  # a gaze that may be further off than this does not say which side somebody looks at


@dataclass
class _Side:
    """The place one side is drawn for. When it gets another owner it glides there instead of jumping."""

    owner: object = None
    at: Vec | None = None
    off: Vec = (0.0, 0.0, 0.0)

    def follow(self, owner: object, goal: Vec, step: float, glide: float) -> Vec:
        if self.at is not None and owner != self.owner:
            self.off = sub(self.at, goal)
        self.owner = owner
        self.off = scale(self.off, math.exp(-step / glide))
        self.at = add(goal, self.off)
        return self.at


@dataclass
class Sharing:
    """Who has which side of the wall. It changes its mind only when something has lasted ``patience`` seconds.

    The first two people have a say. A third sees the picture of whoever's side they look at.
    """

    wall: Wall
    depth: float  # m from the wall to the farthest thing behind it
    patience: float = 1.0
    glide: float = 0.35  # s; after three of these a change is over
    state: str = NOBODY
    owners: tuple[int, ...] = ()  # one, or two from left to right
    _wish: tuple[str, tuple[int, ...]] = (NOBODY, ())
    _since: float = 0.0
    _time: float | None = None
    _places: dict[int, Vec] = field(default_factory=dict)
    _spots: dict[int, float] = field(default_factory=dict)
    _sides: tuple[_Side, _Side] = field(default_factory=lambda: (_Side(), _Side()))
    _seam: float | None = None
    _width: float = 1.0

    def spot(self, v: Viewer, now: float) -> float:
        """Where along the wall somebody looks. If their gaze is not known well enough: straight ahead."""
        g, u = v.look, self.wall.coordinates(v.middle)[0]
        if g is not None and now - g.time < 0.5 and math.hypot(g.noise, g.bias, g.wander) < STEADY:
            met = self.wall.meet(v.middle, g.direction)
            if met is not None:
                u = self.wall.coordinates(met)[0]
        return min(self.wall.width, max(0.0, u))

    def _sort(self, viewers: Sequence[Viewer]) -> tuple[str, tuple[int, ...]]:
        """What would be right for these people, just now."""
        if not viewers:
            return NOBODY, ()
        if len(viewers) == 1:
            return ONE, (viewers[0].person,)
        a, b = sorted((v.person for v in viewers[:2]), key=lambda p: (self._spots[p], p))
        gap = self._spots[b] - self._spots[a]
        if {a, b} == set(self.owners) and self.state in (APART, TOGETHER):
            apart = gap > (MEET if self.state == APART else PART)
        else:
            apart = gap > 0.5 * (MEET + PART)
        return (APART, (a, b)) if apart else (TOGETHER, (min(a, b), max(a, b)))

    def step(self, now: float, viewers: Sequence[Viewer], home: Vec) -> Split:
        step = 0.0 if self._time is None else max(0.0, now - self._time)
        self._time = now
        for v in viewers:
            self._places[v.person] = v.middle
            new, old = self.spot(v, now), self._spots.get(v.person)
            # Eyes dart about. Which side is theirs shows over a second or so.
            self._spots[v.person] = new if old is None else old + (new - old) * (1.0 - math.exp(-step / 1.0))
        wish = self._sort(viewers)
        if wish != self._wish:
            self._wish, self._since = wish, now
        # The first one to come and the last one to go are not waited for.
        if NOBODY in (wish[0], self.state) or now - self._since >= self.patience:
            self.state, self.owners = wish
        kept = {*self.owners, *(v.person for v in viewers)}
        self._places = {k: p for k, p in self._places.items() if k in kept}
        self._spots = {k: s for k, s in self._spots.items() if k in kept}

        places = [self._places[p] for p in self.owners]
        if self.state == NOBODY:
            goals: list[tuple[object, Vec]] = [("home", home)] * 2
        elif self.state == ONE:
            goals = [(self.owners[0], places[0])] * 2
        elif self.state == TOGETHER:
            goals = [(self.owners, fair_view(places))] * 2
        else:
            goals = [(p, at) for p, at in zip(self.owners, places)]
            self._place_seam(places, step)
        left, right = (side.follow(*goal, step, self.glide) for side, goal in zip(self._sides, goals))
        return Split(left, right, 0.5 * self.wall.width if self._seam is None else self._seam, self._width)

    def _place_seam(self, places: Sequence[Vec], step: float) -> None:
        """Half way between the two spots, and wide enough not to pull things too far out of shape."""
        u = 0.5 * sum(self._spots[p] for p in self.owners)
        seam = min(0.7 * self.wall.width, max(0.3 * self.wall.width, u))
        near = min(dot(sub(p, self.wall.corner), self.wall.normal) for p in places)
        wide = seam_width(dist(*places), near, self.depth)
        width = min(0.6 * self.wall.width, max(0.15 * self.wall.width, wide))
        flat = self._sides[0].at is None or self._sides[1].at is None or dist(self._sides[0].at,
                                                                             self._sides[1].at) < 1e-3
        k = 1.0 if self._seam is None or flat else 1.0 - math.exp(-step / 0.5)
        old = seam if self._seam is None else self._seam
        self._seam, self._width = old + k * (seam - old), self._width + k * (width - self._width)


def follows(near: float, depth: float) -> float:
    """How far a thing ``depth`` behind the wall moves on it when an eye ``near`` metres before it moves by one."""
    return depth / (depth + max(0.1, near))


def seam_width(apart: float, near: float, depth: float) -> float:
    """Metres, so that the farthest thing is drawn at most ``STRETCH`` times too wide there.

    At ``STEEPEST * follows * apart`` it would be endlessly wide, and on a narrower seam it would show twice.
    """
    return STEEPEST * follows(near, depth) * apart / (1.0 - 1.0 / STRETCH)
