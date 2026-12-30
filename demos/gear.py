"""The real things the demo touches: display, camera, face finder, clock. Tests and ``simulate`` bring others."""

from __future__ import annotations

import math
import time
from collections.abc import Callable
from pathlib import Path
from typing import Any, Protocol

from mapping.adapters import models
from mapping.adapters.displays import Display, displays, projector_among
from mapping.homography import Point
from mapping.lens import Beam, View
from mapping.raster import Raster
from mapping.synthetic import FakeCamera, FakeRoom, FakeScreen, Surface
from mapping.webcam_eye_tracker import TRACKERS, EyeTrackerBackend, Face, InBackground, PictureSource, open_tracker
from runtime.demo_rig import UNMEASURED, DemoRig, placed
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

    def camera(self, entry: dict[str, Any]) -> Camera:
        from mapping.adapters.opencv import Webcam

        return Webcam(entry["index"], entry["width"], entry["height"], entry["rate"])

    def finder(self, name: str) -> Callable[[Raster], list[Face]]:
        from mapping.adapters.opencv import FaceFinder

        first = FaceFinder(models.path("yunet"))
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


def guard_for(rig: DemoRig, gear: Gear) -> list[EyeTrackerBackend]:
    """The room camera, still beside the projector after the scan, watching for eyes in the beam."""
    if rig.guard is None:
        return []
    finder = gear.finder("yunet")
    return [gear.aside(open_tracker(rig.guard, source=gear.camera(rig.room_camera), finder=finder,
                                    view=rig.view(rig.room_camera), pupils=1e-3 * rig.pupils,
                                    delay=TRACKERS[rig.guard].delay + UNMEASURED))]


def tracker_for(rig: DemoRig, gear: Gear) -> EyeTrackerBackend:
    """The tracker the set-up file names. This is all that changes between a webcam and an infrared camera."""
    seen_from = placed(rig.eye_camera["at"])
    if rig.tracker == "synthetic":
        return open_tracker("synthetic", path=stroll(rig), seen_from=seen_from)
    if rig.tracker == "osc":
        return open_tracker("osc", seen_from=seen_from, delay=rig.camera_delay)
    finder = gear.finder(rig.finder)  # first, because a missing file is found out sooner than a missing camera
    return gear.aside(open_tracker(rig.tracker, source=gear.camera(rig.eye_camera), finder=finder,
                                   view=rig.view(rig.eye_camera), pupils=1e-3 * rig.pupils, delay=rig.delay()))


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


def middle_between(right: Vec, left: Vec) -> Vec:
    return scale(add(right, left), 0.5)
