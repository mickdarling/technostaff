"""One ordinary projector shows a wall that turns into a window: what the demo draws, thirty to sixty times a second.

1. ``OffAxisRenderer``  the scene behind the wall, seen from the viewer's eye, in the projector's own pixels
2. ``Show``             tracker, viewer, picture and dark patches, with everything timed to when the light arrives
3. sinks                a folder of PNGs, or OSC messages for another program. A real window and a film are in
                        ``mapping/adapters``
4. ``run``              the loop, with its own measurements

The order inside a frame never changes: draw, dim, and last of all switch off every pixel whose light would pass
near an eye. Nothing is drawn after that.
"""

from __future__ import annotations

import math
import time
from collections import deque
from collections.abc import Callable, Sequence
from dataclasses import dataclass, field
from pathlib import Path
from typing import Protocol

from sim.parallax import Wall, fair_view, off_axis
from sim.vec import Vec, add, scale, sub, unit

from .adapters import osc
from .blackout import Ball, cone_spans, dark_part
from .foveated_renderer import Aim, Patch, Steering, grown, mask_of
from .homography import Matrix, multiply
from .lens import Beam
from .raster import Raster, Target, blend, darken, empty, fade, finished, paint
from .scene import VirtualScene
from .shared_wall import Sharing, Split
from .shared_wall import draw as draw_shared
from .webcam_eye_tracker import Audience, EyeTrackerBackend, Viewer

# --- 1. the picture ---------------------------------------------------------------------------------------


@dataclass
class OffAxisRenderer:
    """What one projector has to show so that the walls look like windows, from one eye.

    With ``patch`` it also plays both parts of a foveated projector: everything is drawn ``coarse`` times
    coarser, and only the patch in full. That shows what a second, steered projector would do, before buying one.
    """

    beam: Beam
    walls: Sequence[Wall]
    scene: VirtualScene
    backend: str | None = None
    coarse: int = 4

    def _draw(self, target: Target, eye: Vec, shrink: Matrix | None = None, patches: Sequence[Patch] = ()) -> None:
        for k, wall in enumerate(self.walls):
            to_pixel = self.beam.wall_to_pixel(wall)
            if shrink:
                to_pixel = multiply(shrink, to_pixel)
            self.scene.draw(target, wall, eye, to_pixel, self.backend, patches[k].outline() if patches else None)

    def picture(self, eye: Vec, toward: Vec | None = None, core: float = 0.0, feather: float = 0.0,
                level: float = 1.0) -> Raster:
        """The whole frame at a share of its light. With ``toward`` only what lies near that direction is sharp."""
        out = self._one(eye, toward, core, feather)
        fade(out, level)
        return finished(out)

    def _one(self, eye: Vec, toward: Vec | None, core: float, feather: float) -> Target:
        w, h = self.beam.width, self.beam.height
        out = empty(w, h, self.backend)
        if toward is None or self.coarse < 2:
            self._draw(out, eye)
            return out
        a, b = max(1, w // self.coarse), max(1, h // self.coarse)
        small = empty(a, b, self.backend)
        self._draw(small, eye, ((a / w, 0.0, 0.0), (0.0, b / h, 0.0), (0.0, 0.0, 1.0)))
        paint(out, small, ((a / w, 0.0, 0.0), (0.0, b / h, 0.0), (0.0, 0.0, 1.0)), None, self.backend)
        patches = [Patch(wall, eye, toward, core, feather) for wall in self.walls]
        sharp = out.copy()  # so that nothing black can leak in at the patch's rim
        self._draw(sharp, eye, None, patches)
        for patch in patches:
            if patch.wall.meet(eye, toward):
                share = mask_of(patch, w, h, self.beam.wall_to_pixel(patch.wall), backend=self.backend)
                blend(out, sharp, share, self.backend)
        return out

    def shared(self, split: Split, level: float = 1.0) -> Raster:
        """The whole frame, one side for one viewer and the other for another."""
        out, (wall,) = empty(self.beam.width, self.beam.height, self.backend), self.walls
        draw_shared(self.scene, out, wall, split, self.beam.wall_to_pixel(wall), self.backend)
        fade(out, level)
        return finished(out)


# --- 2. the show ----------------------------------------------------------------------------------------------

@dataclass
class Shown:
    """One frame, and everything that went into it."""

    picture: Raster
    eye: Vec  # drawn for here
    viewers: list[Viewer]
    balls: list[Ball]  # kept dark
    dark: float  # share of the picture that is switched off for them
    level: float  # share of full light
    aim: Aim | None = None
    core: float = 0.0  # radius of the sharp patch, rad
    split: Split | None = None  # with it, ``eye`` is only the place that the middle of the wall is drawn for
    sharing: str = ""  # on a divided wall: "nobody", "one viewer", "together" or "apart"
    second: Raster | None = None  # what a second projector shows at the same time


@dataclass
class Show:
    """Turns sightings into frames. It needs no clock of its own: every call says what time it is.

    With nobody in sight the picture dims to ``waiting``. For a projector that could harm an eye that must be
    0: a tracker that has lost someone cannot tell an empty room from a face it does not see.

    ``tracker`` watches the people who look at the wall. The light meets the eyes of people who look the other
    way, back at the projector, and that camera sees only the backs of their heads. ``guards`` are trackers that
    look along the beam. They keep eyes dark and have no say in the picture.

    With ``divide`` two viewers get a side of the wall each (``shared_wall.py``).
    """

    renderer: OffAxisRenderer
    tracker: EyeTrackerBackend
    home: Vec  # drawn for here while nobody is seen
    lead: float = 0.060  # s from asking for a frame until its light is on the wall: drawing, cable, projector
    hold: float = 1 / 60  # s a picture stays up
    waiting: float = 0.2
    for_all: bool = False  # draw for the point that is fairest to everybody, not for the first viewer
    divide: bool = False
    steering: Steering | None = None  # with it, only what is looked at is drawn sharp
    core: float = math.radians(5.0)
    feather: float = math.radians(4.0)
    slack: float = 0.02
    guards: Sequence[EyeTrackerBackend] = ()
    fixed: Vec | None = None  # draw for this place whoever moves, to see what the tracking adds. Eyes stay dark
    audience: Audience = field(init=False)
    _eye: Vec | None = None
    _level: float = 0.0
    _last: float | None = None
    _owner: int | None = None
    _off: Vec = (0.0, 0.0, 0.0)  # left over from a change of viewer, fading out
    _looked: dict[int, float] = field(default_factory=dict)

    def __post_init__(self) -> None:
        self.audience = Audience(self.tracker.traits, slack=self.slack)
        self._guarded = [(g, Audience(g.traits, slack=self.slack)) for g in self.guards]
        self._sharing = None
        if self.divide:
            if len(self.renderer.walls) != 1 or self.steering or self.for_all:
                raise ValueError("a divided picture needs one wall, and goes neither with a sharp patch nor with one "
                                 "picture for everybody")
            wall = self.renderer.walls[0]
            self._sharing = Sharing(wall, self.renderer.scene.depth(wall))

    def _drawn_for(self, viewers: Sequence[Viewer], step: float) -> Vec:
        """Where to draw from. A change of viewer slides over a third of a second instead of jumping."""
        owner = None if not viewers else -1 if self.for_all else viewers[0].person
        if not viewers:
            goal = self.home
        elif self.for_all and len(viewers) > 1:
            goal = fair_view([v.middle for v in viewers])
        else:
            goal = viewers[0].middle
        if self._eye is not None and owner != self._owner:
            self._off = sub(self._eye, goal)
        self._owner = owner
        self._off = scale(self._off, math.exp(-step / 0.12))
        return self.fixed or add(goal, self._off)

    def _aim(self, now: float, viewers: Sequence[Viewer], eye: Vec) -> Aim | None:
        if self.steering is None:
            return None
        look = viewers[0].look if viewers else None
        if look is not None and look.time > self._looked.get(viewers[0].person, -math.inf):
            self._looked = {viewers[0].person: look.time}
            self.steering.see(look)
        return self.steering.aim(now - self.tracker.traits.late, self.renderer.scene.details(), eye)

    def _brighter(self, viewers: Sequence[Viewer], step: float) -> None:
        """Up in half a second when someone comes, down in a quarter when the last one is lost."""
        goal = 1.0 if viewers else self.waiting
        change = goal - self._level
        self._level += min(change, 2.0 * step) if change > 0.0 else max(change, -4.0 * step)
        if not viewers and self.waiting == 0.0:
            self._level = 0.0

    def _dark(self, now: float, *lenses: Vec) -> list[Ball]:
        """Every ball that must stay dark, for light that comes from any of ``lenses``. Ask once for each frame."""
        for guard, passers in self._guarded:
            passers.see(guard.poll(now))
        return [ball for a in (self.audience, *(a for _, a in self._guarded)) for lens in lenses
                for ball in a.dark(now, self.lead, lens, self.hold)]

    def frame(self, now: float) -> Shown:
        """The frame to send out at time ``now``."""
        step = 0.0 if self._last is None else max(0.0, now - self._last)
        self._last = now
        self.audience.see(self.tracker.poll(now))
        viewers = self.audience.at(now, self.lead + 0.5 * self.hold)
        split, sharing = None, ""
        if self._sharing:
            split, sharing = self._sharing.step(now, viewers, self.home), self._sharing.state
            eye = split.place(0.5 * self.renderer.walls[0].width)
            if self.fixed:
                split, eye = None, self.fixed
        else:
            eye = self._eye = self._drawn_for(viewers, step)
        self._brighter(viewers, step)
        aim, core = self._aim(now, viewers, eye), 0.0
        if self._level <= 0.0:
            picture = Raster(self.renderer.beam.width, self.renderer.beam.height)
        elif aim is not None:
            core = grown(self.core, aim, self.lead + self.tracker.traits.late)
            picture = self.renderer.picture(eye, unit(sub(aim.at, eye)), core, self.feather, self._level)
        elif split is not None and not split.one:
            picture = self.renderer.shared(split, self._level)
        else:
            picture = self.renderer.picture(split.left if split else eye, level=self._level)
        balls = self._dark(now, self.renderer.beam.origin)
        spans = cone_spans(self.renderer.beam, balls)
        darken(picture, spans)  # last of all, whoever has drawn the rest
        return Shown(picture, eye, viewers, balls, dark_part(self.renderer.beam, spans), self._level, aim, core, split,
                     sharing)


# --- 3. where the frames go ---------------------------------------------------------------------------------------

class Sink(Protocol):
    """Anything that takes frames: a window, a film, a folder, another program."""

    def show(self, picture: Raster) -> None: ...

    def close(self) -> None: ...


class PngFolder:
    """Every ``every``-th frame as a numbered picture."""

    def __init__(self, folder: Path | str, every: int = 1):
        self.folder, self.every, self.count = Path(folder), max(1, every), 0
        self.folder.mkdir(parents=True, exist_ok=True)

    def show(self, picture: Raster) -> None:
        if self.count % self.every == 0:
            picture.save(self.folder / f"frame_{self.count:05d}.png")
        self.count += 1

    def close(self) -> None:
        pass


class Latest:
    """Keeps only the last frame, for tests and for pages that ask when they like."""

    def __init__(self) -> None:
        self.picture: Raster | None = None
        self.count = 0

    def show(self, picture: Raster) -> None:
        self.picture, self.count = picture, self.count + 1

    def close(self) -> None:
        pass


class OscFeed:
    """Tells another program (TouchDesigner, openFrameworks, Unity) what it needs to draw the frame itself.

    /technostaff/eye        x y z        metres in the room
    /technostaff/level      s            share of full light
    /technostaff/view/N     16 numbers   the camera matrix for wall N, row by row, for a graphics card
    /technostaff/warp/N     9 numbers    metres on wall N to projector pixels, row by row
    /technostaff/dark       n            how many balls follow
    /technostaff/dark/K     x y z r      each one must stay black: the other program has to do that last
    """

    def __init__(self, renderer: OffAxisRenderer, host: str = "127.0.0.1", port: int = 9000):
        self.renderer, self.sender = renderer, osc.Sender(host, port)

    def messages(self, shown: Shown) -> list[bytes]:
        out = [osc.encode("/technostaff/eye", *map(float, shown.eye)), osc.encode("/technostaff/level", shown.level)]
        for k, wall in enumerate(self.renderer.walls):
            view, warp = off_axis(wall, shown.eye), self.renderer.beam.wall_to_pixel(wall)
            out.append(osc.encode(f"/technostaff/view/{k}", *(float(v) for row in view for v in row)))
            out.append(osc.encode(f"/technostaff/warp/{k}", *(float(v) for row in warp for v in row)))
        out.append(osc.encode("/technostaff/dark", len(shown.balls)))
        out += [osc.encode(f"/technostaff/dark/{k}", *map(float, middle), float(radius))
                for k, (middle, radius) in enumerate(shown.balls)]
        return out

    def send(self, shown: Shown) -> None:
        self.sender.send(*self.messages(shown))

    def close(self) -> None:
        self.sender.close()


# --- 4. the loop ------------------------------

@dataclass
class Stats:
    frames: int = 0
    seconds: float = 0.0
    drawing: float = 0.0  # s, usual time to make a frame
    slowest: float = 0.0  # s, 95 % are quicker

    @property
    def rate(self) -> float:
        return self.frames / self.seconds if self.seconds > 0 else 0.0


def run(show: Show, sinks: Sequence[Sink], seconds: float | None = None, rate: float = 60.0,
        projector_lag: float | None = None, each: Callable[[float, Shown], bool | None] | None = None,
        clock: Callable[[], float] = time.monotonic, wait: Callable[[float], None] = time.sleep,
        second: Sequence[Sink] = ()) -> Stats:
    """Make and show frames until ``seconds`` have passed or ``each`` returns True.

    ``second`` gets the second projector's pictures, if the show makes any.

    With ``projector_lag`` the lead is kept up to date: the lag of cable and projector, plus what drawing
    really takes on this computer.
    """
    began = clock()
    times: deque[float] = deque(maxlen=240)
    stats, due = Stats(), began
    while seconds is None or clock() - began < seconds:
        now = clock()
        shown = show.frame(now)
        if shown.second is not None:
            for sink in second:  # first, because the first window's own turn also draws the second one
                sink.show(shown.second)
        for sink in sinks:
            sink.show(shown.picture)
        done = clock()
        times.append(done - now)
        stats.frames += 1
        usual = sorted(times)
        stats.drawing, stats.slowest = usual[len(usual) // 2], usual[int(0.95 * (len(usual) - 1))]
        if projector_lag is not None and stats.frames >= 10:
            show.lead = projector_lag + stats.slowest
            show.hold = max(1.0 / rate, stats.slowest)
        if each is not None and each(now, shown):
            break
        due = max(due + 1.0 / rate, done)
        if due > done:
            wait(due - done)
    stats.seconds = clock() - began
    return stats
