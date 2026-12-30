"""RealSense D455: two grey global-shutter cameras 95 mm apart, 90 pairs a second, with a calibration of their own.

Its library, ``pyrealsense2`` (Apache-2.0), comes ready-made for Linux and Windows, not for the Mac.

The two cameras see room light and near infrared alike, so a lamp in the room is enough. The dots that the
camera can throw for measuring depth stay off here: a face covered in dots is harder to find.

Written from the library's own headers and its Python binding, version 2.59.2, and tried with a made-up camera.
No real one has been plugged in.
"""

from __future__ import annotations

import importlib
import time
from collections.abc import Callable
from typing import Any

from sim.vec import Mat, Vec, dot, norm

from ..lens import Lens, View
from ..raster import Raster, cv2, np

WAIT = 5.0  # s for the first pair of pictures
SILENT = 1.0  # s without a picture until the camera counts as gone
LONGEST = 4e-3  # s of exposure, where the camera lets one choose: a face that walks at 1 m/s moves by 4 mm
UNSAID = 0.020  # s from the middle of an exposure until the picture is here, if the camera does not say when it was


def library() -> Any:
    try:
        return importlib.import_module("pyrealsense2")
    except ImportError:
        raise RuntimeError("this needs the camera's library, on Linux or Windows: "
                           "pip install -r mapping/requirements-stereo.txt") from None


class RealSensePair:
    """A ``PairSource``. The two pictures are taken at the same moment, and the camera says when."""

    exposed = True

    def __init__(self, width: int = 848, height: int = 480, rate: float = 90.0, device: str | None = None,
                 rs: Any = None, clock: Callable[[], float] = time.monotonic,
                 wall_clock: Callable[[], float] = time.time, pause: Callable[[float], None] = time.sleep):
        """``device`` is the camera's serial number, needed only if more than one is plugged in."""
        self.rs = rs = rs or library()
        self.clock, self.wall_clock = clock, wall_clock
        config = rs.config()
        if device:
            config.enable_device(str(device))
        for number in (1, 2):  # left, right
            config.enable_stream(rs.stream.infrared, number, width, height, rs.format.y8, round(rate))
        self.pipeline = rs.pipeline()
        try:  # the limit on the exposure counts from the next start, says rs_option.h, so it comes first
            self._settle(config.resolve(rs.pipeline_wrapper(self.pipeline)).get_device().first_depth_sensor())
            started = self.pipeline.start(config)
        except RuntimeError as problem:
            raise RuntimeError(f"the stereo camera does not start: {problem}. It needs a USB 3 port, and it sends "
                               "848 x 480 at up to 90 pictures a second, 1280 x 720 at up to 30") from None
        try:
            streams = [started.get_stream(rs.stream.infrared, n).as_video_stream_profile() for n in (1, 2)]
            self.lenses = _lens(streams[0].get_intrinsics()), _lens(streams[1].get_intrinsics())
            self.step = _step(streams[0].get_extrinsics_to(streams[1]))
            self._shots: tuple[tuple[float, Raster], tuple[float, Raster]] | None = None
            self.heard = start = clock()
            while self.newest() is None:
                if clock() - start > WAIT:
                    raise RuntimeError(f"no pair of pictures has come from the camera for {WAIT:.0f} seconds. Is it "
                                       "on a USB 3 port?")
                self.heard = clock()  # it may take its time to start
                pause(0.02)
        except Exception:
            self.close()
            raise

    def _settle(self, sensor: Any) -> None:
        """Dots off, exposure short. Not every model and firmware has every option."""
        option = self.rs.option
        for what, value in ((option.emitter_enabled, 0.0), (option.auto_exposure_limit_toggle, 1.0),
                            (option.auto_exposure_limit, 1e6 * LONGEST), (option.global_time_enabled, 1.0)):
            if sensor.supports(what):
                sensor.set_option(what, value)

    # -- pictures

    def _taken(self, frame: Any) -> float:
        """The middle of the exposure, on this computer's own clock.

        The library puts the moment at which the camera began to send onto the computer's calendar clock. How
        long before that the middle of the exposure was, the camera adds, in microseconds of its own clock.
        """
        value, now = self.rs.frame_metadata_value, self.clock()
        both = value.frame_timestamp, value.sensor_timestamp
        if (frame.get_frame_timestamp_domain() != self.rs.timestamp_domain.global_time
                or not all(frame.supports_frame_metadata(v) for v in both)):
            return now - UNSAID
        sent, middle = (frame.get_frame_metadata(v) for v in both)
        age = self.wall_clock() - 1e-3 * frame.get_timestamp() + 1e-6 * (sent - middle)
        return now - age if 0.0 <= age < 0.2 else now - UNSAID

    def newest(self) -> tuple[tuple[float, Raster], tuple[float, Raster]] | None:
        frames = self.pipeline.poll_for_frames()
        one, other = (frames.get_infrared_frame(n) for n in (1, 2)) if frames else (None, None)
        if one and other:
            self.heard = self.clock()
            t, u = self._taken(one), self._taken(other)
            if abs(t - u) < 0.004:
                self._shots = (t, _raster(one)), (u, _raster(other))
        elif self.clock() - self.heard > SILENT:
            raise RuntimeError("the camera has stopped sending pictures")
        return self._shots

    # -- where the two stand

    def views(self, left: View) -> tuple[View, View]:
        """Both cameras in the room, from where the left one is and which way it looks."""
        at, turn = self.step
        r, d, f = (left.room(axis) for axis in turn)
        return View(self.lenses[0], left.origin, left.axes), View(self.lenses[1], left.place(at), (r, d, f))

    def close(self) -> None:
        self.pipeline.stop()


def _lens(k: Any) -> Lens:
    if not 0.2 < k.fx / k.width < 5.0 or not 0.9 < k.fx / k.fy < 1.1:
        raise RuntimeError("the camera carries no calibration for its lenses. Calibrate it with its maker's tool")
    if any(abs(c) > 1e-3 for c in k.coeffs):  # the camera straightens these two pictures itself
        raise RuntimeError("the camera sends bent pictures. This program expects them straightened")
    return Lens(k.width, k.height, k.fx, k.fy, k.ppx + 0.5, k.ppy + 0.5)  # they count from the first pixel's middle


def _step(e: Any) -> tuple[Vec, Mat]:
    """The right camera in the left one's axes: where it is, and which way its own axes point.

    The library gives ``x' = R x + t`` from the left one's axes to the right one's, ``R`` column by column.
    """
    turn: Mat = tuple(tuple(float(e.rotation[3 * j + i]) for j in range(3)) for i in range(3))  # type: ignore[assignment]
    x, y, z = (-sum(turn[i][j] * float(e.translation[i]) for i in range(3)) for j in range(3))
    square = all(abs(dot(turn[i], turn[j]) - (i == j)) < 1e-2 for i in range(3) for j in range(3))
    if not square or not 0.01 < norm((x, y, z)) < 1.0:
        raise RuntimeError("the camera carries no calibration for its pair. Calibrate it with its maker's tool")
    if x < 0.0:
        raise RuntimeError("the camera says that its left and right are exchanged. Calibrate it with its maker's tool")
    return (x, y, z), turn


def _raster(frame: Any) -> Raster:
    """One grey picture as red, green and blue, all the same. A copy: the library uses its memory again."""
    grey = np.asanyarray(frame.get_data())
    out = Raster(grey.shape[1], grey.shape[0])
    if cv2 is not None:
        cv2.cvtColor(np.ascontiguousarray(grey), cv2.COLOR_GRAY2RGB, dst=out.view)
    else:
        out.view[:] = grey[:, :, None]
    return out
