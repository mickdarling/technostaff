"""The real things the demo touches: display, camera, face finder, clock. Tests and ``simulate`` bring others."""

from __future__ import annotations

import glob
import math
import random
import time
from collections.abc import Callable
from dataclasses import replace
from pathlib import Path
from typing import Any, Protocol

from mapping.adapters import dynamixel as dx
from mapping.adapters import models
from mapping.adapters.displays import Display, displays, projector_among
from mapping.adapters.fake_servo import FakeServo, FakeServoLine
from mapping.foveated_renderer import Pane
from mapping.homography import Point
from mapping.lens import Beam, View
from mapping.raster import CARD, Raster
from mapping.stereo import First, PairSource, Together
from mapping.synthetic import FakeCamera, FakeRoom, FakeScreen, Shining, Surface, WallCamera, centred, knocked
from mapping.webcam_eye_tracker import (
    PAIRS,
    TELLS_WHEN,
    TRACKERS,
    EyeTrackerBackend,
    Face,
    InBackground,
    PictureSource,
    open_tracker,
)
from runtime.demo_rig import UNMEASURED, DemoRig, placed
from runtime.pair_rig import PORTS, Second
from sim.parallax import Wall
from sim.vec import Vec, add, scale


class Screen(Protocol):
    """A window on the projector."""

    width: int
    height: int

    def show(self, picture: Raster) -> None: ...

    def pressed(self) -> str: ...

    def close(self) -> None: ...


class Camera(PictureSource, Protocol):
    def read(self) -> tuple[float, Raster]: ...

    def hold_exposure(self, seconds: float | None = None) -> bool: ...


class Pair(PairSource, Protocol):
    """One box with two cameras that knows how they stand to each other."""

    def views(self, left: View) -> tuple[View, View]: ...


class Gear:
    """What is plugged in. Everything is opened only when it is needed."""

    def now(self) -> float:
        return time.monotonic()

    def wait(self, seconds: float) -> None:
        time.sleep(seconds)

    def displays(self) -> list[Display]:
        return displays()

    def screen(self, rig: DemoRig) -> Screen:
        from mapping.adapters.opencv import Window

        p = rig.the_projector()
        d = projector_among(self.displays(), rig.display, (p.width, p.height))
        return Window(d.width, d.height, (d.x, d.y))

    def painter(self, rig: DemoRig) -> str | None:
        """Who draws: the graphics card, or None for the processor."""
        if rig.draw_with == "processor":
            return None
        from mapping.adapters import graphics_card

        why = graphics_card.missing()
        if why and rig.draw_with == CARD:
            raise ValueError(f"the graphics card cannot draw: {why}")
        return None if why else CARD

    def second_screen(self, rig: DemoRig, second: Second) -> Screen:
        """The other projector: the display its entry names, or the only one that is left."""
        from mapping.adapters.opencv import Window

        found = self.displays()
        first = projector_among(found, rig.display, (rig.the_projector().width, rig.the_projector().height))
        wanted = second.display
        if wanted is None:
            left = [d.number for d in found if d.number not in (0, first.number)]
            if len(left) != 1:
                raise ValueError('say which display is the second projector, with "display" under "mirror". There are: '
                                 + ", ".join(f"{d.number} ({d.width} x {d.height})" for d in found))
            wanted = left[0]
        if wanted == first.number:
            raise ValueError("both projectors have the same display number")
        d = projector_among(found, wanted)
        return Window(d.width, d.height, (d.x, d.y), title="Technostaff, sharp")

    def servos(self, second: Second) -> dx.ServoMirror:
        """The mirror's two servos, on the port the entry names or on the only USB adapter."""
        port = second.port
        if port is None:
            there = sorted(p for pattern in PORTS for p in glob.glob(pattern))
            if len(there) != 1:
                raise ValueError(("no USB adapter for the servos was found. Is it plugged in?" if not there else
                                  f"there are several USB adapters: {', '.join(there)}") +
                                 ' Name the right one with "port" under "mirror"')
            port = there[0]
        yaw, pitch = second.axes()
        return dx.ServoMirror(dx.Bus(dx.open_line(port, second.baud), second.baud, self.now, self.wait), yaw, pitch,
                              second.travel())

    def live(self, servos: dx.ServoMirror) -> dx.Live:
        return dx.Live(servos)

    def camera(self, entry: dict[str, Any]) -> Camera:
        from mapping.adapters.opencv import Webcam

        return Webcam(entry["index"], entry["width"], entry["height"], entry["rate"])

    def pair(self, entry: dict[str, Any]) -> Pair:
        from mapping.adapters.realsense import RealSensePair

        return RealSensePair(entry["width"], entry["height"], entry["rate"], entry.get("device"))

    def finder(self, name: str, quick: bool = False) -> Callable[[Raster], list[Face]]:
        """``quick`` is for a pair of cameras, which has two pictures to look at and gets distance another way."""
        from mapping.adapters.opencv import FaceFinder

        first = FaceFinder(models.path("yunet"), close=224 if quick else 320, beside=quick)
        if name == "yunet":
            return first
        from mapping.adapters.mediapipe_faces import MediaPipeFinder

        return MediaPipeFinder(models.path("mediapipe"), first)

    def tags(self, picture: Raster) -> dict[int, list[Point]]:
        from mapping.adapters.opencv import find_tags

        return find_tags(picture)

    def aside(self, tracker: EyeTrackerBackend) -> EyeTrackerBackend:
        """Let a tracker work while the picture is drawn."""
        return InBackground(tracker, self.now)

    def film(self, path: Path, width: int, height: int, rate: float) -> Any:
        from mapping.adapters.ffmpeg import Film

        return Film(path, width, height, rate)


def stroll(rig: DemoRig, reach: float = 0.6, period: float = 8.0) -> Callable[[float], tuple[Vec, Vec, Vec]]:
    """Somebody who does not exist walks slowly from side to side in front of the sofa and looks at the page."""
    x, y, z = placed(rig.sofa)
    wide, high = rig.picture
    page = (0.5 * wide, 0.75, 0.58 * high)  # y grows into the wall

    def at(t: float) -> tuple[Vec, Vec, Vec]:
        turn = 2.0 * math.pi * t / period
        eye = (x + reach * math.sin(turn), y + 0.25 * math.sin(0.5 * turn), z + 0.02 * math.sin(4.0 * turn))
        return (eye[0] + 0.0315, eye[1], eye[2]), (eye[0] - 0.0315, eye[1], eye[2]), page

    return at


def passer(rig: DemoRig, share: float = 0.6) -> Callable[[float], tuple[Vec, Vec, Vec]]:
    """Somebody who does not exist stands in the beam, this far along it, and looks straight at the projector."""
    lens = placed(rig.lens)
    spot = (0.4 * rig.picture[0], 0.0, 0.7 * rig.picture[1])
    x, y, z = (a + share * (b - a) for a, b in zip(lens, spot))
    return lambda t: ((x - 0.0315, y, z), (x + 0.0315, y, z), lens)


def eye_cameras(rig: DemoRig, gear: Gear) -> list[tuple[Camera, View]]:
    """Every eye camera that has to be told where it stands, and where the file has it.

    Of two webcams, both. A box with two cameras knows how they stand to each other, so its left one will do.
    """
    view = rig.view(rig.eye_camera)
    if rig.tracker == "stereo camera":
        pair = gear.pair(rig.eye_camera)
        return [(First(pair, gear.wait), pair.views(view)[0])]
    out: list[tuple[Camera, View]] = [(gear.camera(rig.eye_camera), view)]
    if rig.tracker == "webcam pair":
        second = rig.second(rig.eye_camera)
        out.append((gear.camera(second), rig.view(second)))
    return out


def _tracker(name: str, finder: str, rig: DemoRig, gear: Gear, entry: dict[str, Any], delay: float
             ) -> EyeTrackerBackend:
    # The finder first, because a missing file is found out sooner than a missing camera.
    pupils, view = 1e-3 * rig.pupils, rig.view(entry)
    if name not in PAIRS:
        find = gear.finder(finder)
        return gear.aside(open_tracker(name, source=gear.camera(entry), finder=find, view=view, pupils=pupils,
                                       delay=delay))
    finders = gear.finder(finder, True), gear.finder(finder, True)
    source: PairSource
    if name == "stereo camera":
        source = box = gear.pair(entry)
        views = box.views(view)
    else:
        second = rig.second(entry)
        source, views = Together(gear.camera(entry), gear.camera(second)), (view, rig.view(second))
    return gear.aside(open_tracker(name, source=source, finders=finders, views=views, pupils=pupils, delay=delay))


def guard_for(rig: DemoRig, gear: Gear) -> list[EyeTrackerBackend]:
    """The room camera, still beside the projector after the scan, watching for eyes in the beam."""
    if rig.guard is None:
        return []
    delay = TRACKERS[rig.guard].delay + (0.0 if rig.guard in TELLS_WHEN else UNMEASURED)
    return [_tracker(rig.guard, "yunet", rig, gear, rig.room_camera, delay)]


def tracker_for(rig: DemoRig, gear: Gear) -> EyeTrackerBackend:
    """The tracker the set-up file names. This is all that changes between a webcam and an infrared camera."""
    seen_from = placed(rig.eye_camera["at"])
    if rig.tracker == "synthetic":
        return open_tracker("synthetic", path=stroll(rig), seen_from=seen_from)
    if rig.tracker == "osc":
        return open_tracker("osc", seen_from=seen_from, delay=rig.camera_delay)
    return _tracker(rig.tracker, rig.finder, rig, gear, rig.eye_camera, rig.delay())


# --- a room that does not exist ------------------------------------------------------------------------------

class MadeUpScreen(FakeScreen):
    """Shows its pictures on a made-up wall. ``keys`` are pressed one after the other."""

    keys: list[str]

    def pressed(self) -> str:
        return self.keys.pop(0) if self.keys else ""

    def close(self) -> None:
        pass


class MadeUpCamera(FakeCamera):
    rate = 60.0
    held: float | None = None
    _shot: tuple[int, tuple[float, Raster]] | None = None

    def newest(self) -> tuple[float, Raster]:
        """A new picture sixty times a second, whoever asks how often."""
        k = int(self.clock() * self.rate)
        if self._shot is None or self._shot[0] != k:
            self._shot = k, self.read()
        return self._shot[1]

    def hold_exposure(self, seconds: float | None = None) -> bool:
        self.held = seconds
        return True

    def close(self) -> None:
        pass


class MadeUpGear(Gear):
    """A projector that stands a little askew, a wall, a camera, and a clock that only moves when somebody waits.

    What the set-up steps find can be compared with ``beam`` and ``view``, which they never see.
    """

    def __init__(self, rig: DemoRig, askew: float = 0.01, size: tuple[int, int] = (128, 72), seed: int = 0,
                 screen_lag: float = 0.030, camera_lag: float = 0.045):
        self.time, self.seed, self.size, self.camera_lag = 0.0, seed, size, camera_lag
        self.wall = rig.wall
        p, at = rig.the_projector(), placed(rig.lens)
        middle = 0.5 * rig.picture[0]
        lens = p.lens()
        aim = (middle + askew * rig.lens[1], 0.0, at[2] - 0.4 * askew * rig.lens[1])  # to one side, tipped down
        self.beam = Beam.from_view(View.toward(lens, at, aim))
        margin = 0.35 * rig.picture[0]
        around = Wall(add(self.wall.corner, (-margin, 0.0, -margin)), self.wall.right, self.wall.up,
                      self.wall.width + 2.0 * margin, self.wall.height + 2.0 * margin)
        self.room = FakeRoom([Surface(around)], self.beam)
        asked = rig.view(rig.room_camera)  # the camera is not quite where the file has it either
        self.view = View.toward(asked.lens.scaled(*size), add(asked.origin, (0.06, -0.10, 0.05)),
                                self.wall.point(0.48 * self.wall.width, 0.5 * self.wall.height))
        self.spots = rig.spots
        self.lit = MadeUpScreen(p.width, p.height, self.now, screen_lag)
        self.lit.keys = []

    def now(self) -> float:
        return self.time

    def painter(self, rig: DemoRig) -> str | None:
        """Not everybody has a card, and what is made up should look the same everywhere."""
        return super().painter(rig) if rig.draw_with == CARD else None

    def wait(self, seconds: float) -> None:
        self.time += seconds

    def displays(self) -> list[Display]:
        return [Display(0, 0, 0, 1920, 1080), Display(1, 1920, 0, self.lit.width, self.lit.height)]

    def screen(self, rig: DemoRig) -> MadeUpScreen:
        return self.lit

    def camera(self, entry: dict[str, Any]) -> MadeUpCamera:
        return MadeUpCamera(self.room, self.view, self.lit, self.now, lag=self.camera_lag, seed=self.seed)

    def tags(self, picture: Raster) -> dict[int, list[Point]]:
        """Where the four tags would be seen."""
        out = {}
        for k, (u, v) in enumerate(self.spots):
            corners = [self.view.pixel(self.wall.point(u + 0.08 * a, v + 0.08 * b))
                       for a, b in ((-1, 1), (1, 1), (1, -1), (-1, -1))]
            if all(corners):
                out[k] = [c for c in corners if c]
        return out

    def aside(self, tracker: EyeTrackerBackend) -> EyeTrackerBackend:
        return tracker


class WholeWallCamera(WallCamera):
    """``WallCamera`` as the demo wants its cameras."""

    def hold_exposure(self, seconds: float | None = None) -> bool:
        return True

    def newest(self) -> tuple[float, Raster]:
        return self.read()

    def close(self) -> None:
        pass


class Stepped(dx.Live):
    def at(self, when: float) -> dx.Angles | None:
        self.step()
        return super().at(when)


class MadeUpPair(MadeUpGear):
    """The same with a second projector and a mirror on two servos. ``measure`` needs numpy, ``run`` does not.

    Both stand a centimetre and some degrees from where the set-up file has them, but the light falls on the middle of
    the glass.
    """

    TINT = (1.0, 0.95, 0.86)

    def __init__(self, rig: DemoRig, size: tuple[int, int] = (640, 360), seed: int = 0, metres: float = 0.01,
                 turn: float = math.radians(2.0)):
        super().__init__(rig, seed=seed)
        self.big = size
        second, rng = Second.of(rig), random.Random(seed)
        self.second = knocked(second.view(), metres, turn, rng)
        m = second.steering_mirror()
        moved = knocked(View(self.second.lens, m.pivot, (m.yaw_axis, m.rest, m.rest)), metres, turn, rng)
        self.mirror = replace(m, pivot=moved.origin, yaw_axis=moved.axes[0], rest=moved.axes[1])
        self.second = centred(self.second, self.mirror, rng)
        self.axes, self.pane = second.axes(), Pane(**second.pane)
        self.servo_pair = FakeServo(self.axes[0].servo), FakeServo(self.axes[1].servo)
        self.line = FakeServoLine(self.now, self.servo_pair)
        p = second.the_projector()
        self.lumens = rig.the_projector().lumens, second.lumens()
        self.sharp = MadeUpScreen(p.width, p.height, self.now, 0.030)
        self.sharp.keys = []

    def glass(self) -> tuple[float, float]:
        """Where it really is now."""
        a, b = self.line.angles()
        return (self.axes[0].sign * (a - self.axes[0].zero) * dx.STEP,
                self.axes[1].sign * (b - self.axes[1].zero) * dx.STEP)

    def behind_glass(self) -> Beam:
        return self.mirror.mirrored(Beam.from_view(self.second), *self.glass())

    def displays(self) -> list[Display]:
        return [*super().displays(), Display(2, 4000, 0, self.sharp.width, self.sharp.height)]

    def second_screen(self, rig: DemoRig, second: Second) -> MadeUpScreen:
        return self.sharp

    def live(self, servos: dx.ServoMirror) -> dx.Live:
        """One reading for every picture, instead of a thread with a clock of its own."""
        return Stepped(servos, aside=False)

    def servos(self, second: Second) -> dx.ServoMirror:
        return dx.ServoMirror(dx.Bus(self.line, clock=self.now, wait=self.wait), *second.axes(), second.travel())

    def camera(self, entry: dict[str, Any]) -> Any:
        view = View(self.view.lens.scaled(*self.big), self.view.origin, self.view.axes)
        area = self.wall.width * self.wall.height * 1.2
        return WholeWallCamera(view, self.room.surfaces[0].place, [
            Shining(self.lit, lambda: self.beam, self.lumens[0], black=1e-3),
            Shining(self.sharp, self.behind_glass, self.lumens[1], self.TINT, black=1e-3,
                    glass=lambda: self.mirror.glass(*self.glass()), pane=self.pane)], self.now,
            0.55 * area / self.lumens[0], lag=self.camera_lag, seed=self.seed)


def middle_between(right: Vec, left: Vec) -> Vec:
    return scale(add(right, left), 0.5)
