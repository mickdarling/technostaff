"""A real camera, a real window and two finders, by way of OpenCV (Apache-2.0). Nothing here goes on the network.

``Webcam``      reads pictures in the background, so that nobody waits and the newest one is always at hand
``Window``      fills a second display, and hands over key presses
``FaceFinder``  OpenCV's small face finder YuNet (MIT): eyes, nose and mouth of every face down to 10 pixels
``find_tags``   printed square tags, for finding a camera's place and the marks on a wall
"""

from __future__ import annotations

import sys
import threading
import time
from collections.abc import Callable, Sequence
from concurrent.futures import Future, ThreadPoolExecutor
from pathlib import Path
from typing import Any

from ..homography import Point
from ..raster import Raster, cv2, np
from ..webcam_eye_tracker import Face


def need_cv() -> None:
    if cv2 is None:
        raise RuntimeError("this needs OpenCV: pip install -r mapping/requirements-live.txt")


# --- a camera ---------------------------------------------------------------------------------------

class Webcam:
    """An ordinary camera. ``newest`` never waits; ``read`` waits for a picture taken after it was asked.

    Focus, exposure and white balance have to stand still while patterns are shown. Not every driver
    lets a program hold them (macOS lets it do little), so ``report`` tells what was asked and what came.
    """

    def __init__(self, index: int | str = 0, width: int = 1280, height: int = 720, rate: float = 30.0,
                 opener: Callable[[int | str], Any] | None = None, clock: Callable[[], float] = time.monotonic):
        if opener is None:
            need_cv()
            opener = self._open
        self.clock, self.rate = clock, rate
        self.device = opener(index)
        if not self.device.isOpened():
            raise RuntimeError(f"camera {index} does not open. Is another program using it? On a Mac, allow the "
                               "terminal in System Settings, Privacy & Security, Camera")
        self.report: dict[str, tuple[float, float]] = {}
        if cv2 is not None:
            self.device.set(cv2.CAP_PROP_FOURCC, cv2.VideoWriter_fourcc(*"MJPG"))  # raw pictures need too much USB
            for name, key, value in (("width", cv2.CAP_PROP_FRAME_WIDTH, width),
                                     ("height", cv2.CAP_PROP_FRAME_HEIGHT, height),
                                     ("rate", cv2.CAP_PROP_FPS, rate), ("buffer", cv2.CAP_PROP_BUFFERSIZE, 1),
                                     ("autofocus", cv2.CAP_PROP_AUTOFOCUS, 0)):
                self._ask(name, key, value)
        self._new = threading.Condition()
        self._shot: tuple[float, Any] | None = None
        self._made: tuple[float, Raster] | None = None
        self._error = ""
        self._stop = False
        self._thread = threading.Thread(target=self._run, daemon=True)
        self._thread.start()

    @staticmethod
    def _open(index: int | str) -> Any:
        way = {"darwin": cv2.CAP_AVFOUNDATION, "linux": cv2.CAP_V4L2}.get(sys.platform, cv2.CAP_ANY)
        return cv2.VideoCapture(index, way if isinstance(index, int) else cv2.CAP_ANY)

    def _ask(self, name: str, key: int, value: float) -> None:
        self.device.set(key, value)
        self.report[name] = (float(value), float(self.device.get(key)))

    def hold_exposure(self, seconds: float | None = None) -> bool:
        """Stop the camera from adjusting itself, for a scan. False if the driver does not go along."""
        linux = sys.platform.startswith("linux")
        manual, automatic = (1.0, 3.0) if linux else (0.25, 0.75)
        self._ask("automatic exposure", cv2.CAP_PROP_AUTO_EXPOSURE, automatic if seconds is None else manual)
        self._ask("automatic white", cv2.CAP_PROP_AUTO_WB, float(seconds is None))
        if seconds is not None:
            self._ask("exposure", cv2.CAP_PROP_EXPOSURE, 1e4 * seconds if linux else seconds)
        wanted, got = self.report["automatic exposure"]
        return wanted == got

    def _run(self) -> None:
        misses = 0
        while not self._stop:
            fine, picture = self.device.read()
            now = self.clock()
            with self._new:
                if fine:
                    self._shot, misses = (now, picture), 0
                else:
                    misses += 1
                    if misses > 50:
                        self._error, self._stop = "the camera has stopped sending pictures", True
                self._new.notify_all()
            if not fine:
                time.sleep(0.02)

    @staticmethod
    def _raster(picture: Any) -> Raster:
        out = Raster(picture.shape[1], picture.shape[0])
        if cv2 is not None:
            cv2.cvtColor(picture, cv2.COLOR_BGR2RGB, dst=out.view)  # ten times as fast as turning it with NumPy
        else:
            out.view[:] = picture[:, :, ::-1]  # OpenCV keeps blue first
        return out

    def newest(self) -> tuple[float, Raster] | None:
        """Raises once the camera has fallen silent: a dead camera must not look like an empty room."""
        with self._new:
            shot, error = self._shot, self._error
        if error:
            raise RuntimeError(error)
        if shot and (self._made is None or self._made[0] != shot[0]):
            self._made = shot[0], self._raster(shot[1])
        return self._made

    def read(self) -> tuple[float, Raster]:
        """The second picture from now: the next one may have been half exposed already."""
        with self._new:
            for _ in range(2):
                before = self._shot
                if not self._new.wait_for(lambda: self._shot is not before or self._stop, timeout=3.0) or self._stop:
                    raise RuntimeError(self._error or "no picture has come from the camera for three seconds")
            shot = self._shot
        assert shot is not None
        return shot[0], self._raster(shot[1])

    def close(self) -> None:
        self._stop = True
        self._thread.join(timeout=2.0)
        self.device.release()


# --- a window on the projector ------------------------------------------------------------------------

class Window:
    """A picture without a frame around it, over the whole of one display."""

    def __init__(self, width: int, height: int, place: tuple[int, int] = (0, 0), fullscreen: bool = True,
                 title: str = "Technostaff"):
        need_cv()
        self.width, self.height, self.title, self.key = width, height, title, ""
        cv2.namedWindow(title, cv2.WINDOW_NORMAL | cv2.WINDOW_FREERATIO)
        cv2.moveWindow(title, *place)  # first onto the right display, then as large as that display
        cv2.resizeWindow(title, width, height)
        if fullscreen:
            cv2.waitKey(50)
            cv2.setWindowProperty(title, cv2.WND_PROP_FULLSCREEN, cv2.WINDOW_FULLSCREEN)

    def draw(self, picture: Raster) -> None:
        """It appears as soon as any window asks for keys."""
        cv2.imshow(self.title, cv2.cvtColor(picture.view, cv2.COLOR_RGB2BGR))

    def show(self, picture: Raster) -> None:
        self.draw(picture)
        code = cv2.waitKeyEx(1)
        if code >= 0:
            self.key = KEYS.get(code, chr(code & 0xFF))

    def pressed(self) -> str:
        """The last key since the last call: a letter, or left, right, up, down, enter, escape."""
        key, self.key = self.key, ""
        return key

    def close(self) -> None:
        cv2.destroyWindow(self.title)
        cv2.waitKey(1)


KEYS = {27: "escape", 13: "enter", 10: "enter", 9: "tab",
        63232: "up", 63233: "down", 63234: "left", 63235: "right",  # macOS
        65362: "up", 65364: "down", 65361: "left", 65363: "right"}  # Linux


# --- faces ----------------------------------------------------------------------------------------------

MARKS = ("right eye", "left eye", "nose tip", "mouth right", "mouth left")  # the person's own right and left
Box = tuple[float, float, float]  # middle and half width of a face, camera pixels


class FaceFinder:
    """YuNet. It searches the picture now and then, and in between looks only where the faces were.

    A search goes over the whole picture made small, and in turn over one quarter of it left as sharp as it is.
    The quarters find faces across a room, which are lost in the small picture.

    A search takes several times as long as a look. With ``beside`` it is done in a thread of its own, and the
    looks go on meanwhile. ``close`` is how large every face is cut out, in pixels: 224 takes half the time of 320
    and is about a third less steady.
    """

    def __init__(self, model: Path | str, sure: float = 0.7, whole: int = 640, close: int = 320, every: int = 15,
                 beside: bool = False):
        need_cv()

        def net() -> Any:
            return cv2.FaceDetectorYN.create(str(model), "", (whole, whole), sure, 0.3, 50)

        self.net = net()
        self.searcher = net() if beside else self.net
        self.whole, self.cut, self.every = whole, close, every
        self.boxes: list[Box] = []
        self.count = self.searches = 0
        self._beside = ThreadPoolExecutor(1) if beside else None
        self._job: Future[list[Box]] | None = None

    @staticmethod
    def _look(net: Any, picture: Any) -> list[Any]:
        net.setInputSize((picture.shape[1], picture.shape[0]))
        found = net.detect(picture)[1]
        return [] if found is None else list(found)

    def _search(self, image: Any, turn: int, room: float) -> list[Box]:
        """The whole picture if ``turn`` is even, else a quarter and a little more. ``room`` widens what is found."""
        high, wide = image.shape[:2]
        x0 = y0 = 0
        if turn % 2:
            w, h = round(QUARTER * wide), round(QUARTER * high)
            x0, y0 = (wide - w) * (turn // 2 % 2), (high - h) * (turn // 4 % 2)
            image, wide, high = image[y0:y0 + h, x0:x0 + w], w, h
        # A quarter of a small picture is made larger: YuNet misses a face of 20 pixels and finds one of 30.
        k = min(2.0, 2.0 * QUARTER * self.whole / wide) if turn % 2 else min(1.0, self.whole / wide)
        if k != 1.0:
            image = cv2.resize(image, (round(k * wide), round(k * high)),
                               interpolation=cv2.INTER_AREA if k < 1.0 else cv2.INTER_LINEAR)
        boxes = (self._box(f, k, x0, y0) for f in self._look(self.searcher, np.ascontiguousarray(image)))
        return [(x, y, room * half) for x, y, half in boxes]

    def _add(self, found: list[Box]) -> None:
        for box in found:
            if not any(_same(box, b) for b in self.boxes):
                self.boxes.append(box)

    def _renew(self, image: Any) -> None:
        """Search if it is time to. All the time while nobody is there."""
        if self._job is not None:
            if not self._job.done():
                return
            self._add(self._job.result())
            self._job = None
        if self.boxes and self.count % max(1, self.every // 2):
            return
        turn, self.searches = self.searches, self.searches + 1
        if self._beside is None:
            self._add(self._search(image, turn, 1.0))
        else:  # whoever is found has walked on a little by the time it is known
            self._job = self._beside.submit(self._search, image, turn, 1.3)

    @staticmethod
    def _box(f: Any, k: float, x0: float, y0: float) -> Box:
        """A finding in a picture scaled by ``k`` whose corner lies at ``x0, y0`` of the camera's."""
        return (float(f[0] + 0.5 * f[2]) / k + x0, float(f[1] + 0.5 * f[3]) / k + y0,
                0.65 * float(max(f[2], f[3])) / k)

    def __call__(self, picture: Raster) -> list[Face]:
        image = cv2.cvtColor(picture.view, cv2.COLOR_RGB2BGR)
        self._renew(image)
        self.count += 1
        faces: list[Face] = []
        boxes: list[Box] = []
        for cx, cy, half in self.boxes:
            # Just this face, always equally large. Tried on a portrait: 320 pixels with little room around the
            # face make the distance between the eyes steady to 1 %; 160 pixels with twice the room, to 3 %.
            k = 0.5 * self.cut / half
            x0, y0 = cx - half, cy - half
            found = self._look(self.net, cv2.warpAffine(
                image, np.array([[k, 0.0, -k * x0], [0.0, k, -k * y0]]), (self.cut, self.cut),
                flags=cv2.INTER_AREA if k < 1.0 else cv2.INTER_LINEAR))
            if not found:
                continue
            f = max(found, key=lambda f: float(f[14]))
            box = self._box(f, k, x0, y0)
            if any(_same(box, b) for b in boxes):
                continue  # two boxes have slid onto one face
            boxes.append(box)
            faces.append(Face({name: (float(f[4 + 2 * j]) / k + x0, float(f[5 + 2 * j]) / k + y0)
                               for j, name in enumerate(MARKS)}))
        self.boxes = boxes
        return faces

    def close(self) -> None:
        self.boxes = []
        if self._beside is not None:
            self._beside.shutdown(cancel_futures=True)


QUARTER = 0.5625  # a quarter's share of the width and the height: they overlap, so that no face lies between two


def _same(a: Box, b: Box) -> bool:
    return abs(a[0] - b[0]) + abs(a[1] - b[1]) < 0.5 * max(a[2], b[2])


# --- tags -------------------------------------------------------------------------------------------------

def _dictionary() -> Any:
    need_cv()
    return cv2.aruco.getPredefinedDictionary(cv2.aruco.DICT_APRILTAG_36h11)


def find_tags(picture: Raster) -> dict[int, list[Point]]:
    """Every AprilTag 36h11 in sight: its number, and its corners from the top left clockwise, in pixels."""
    how, book = cv2.aruco.DetectorParameters(), _dictionary()
    how.cornerRefinementMethod = cv2.aruco.CORNER_REFINE_SUBPIX
    corners, numbers, _ = cv2.aruco.ArucoDetector(book, how).detectMarkers(
        cv2.cvtColor(picture.view, cv2.COLOR_RGB2GRAY))
    if numbers is None:
        return {}
    # OpenCV counts from the middle of the first pixel; here positions count from its corner.
    return {int(n): [(float(x) + 0.5, float(y) + 0.5) for x, y in c.reshape(4, 2)]
            for n, c in zip(np.asarray(numbers).ravel(), corners)}


def tag_squares(number: int) -> list[str]:
    """One tag as eight rows of eight letters, ``#`` for black: its black rim and the 6 x 6 pattern inside."""
    image = cv2.aruco.generateImageMarker(_dictionary(), number, 8)
    return ["".join("#" if v < 128 else "." for v in row) for row in image]


def tag_middle(corners: Sequence[Point]) -> Point:
    """Where a tag's two diagonals cross: its true middle, however slanted it is seen."""
    (ax, ay), (bx, by), (cx, cy), (dx, dy) = corners
    rx, ry, sx, sy = cx - ax, cy - ay, dx - bx, dy - by
    t = ((bx - ax) * sy - (by - ay) * sx) / (rx * sy - ry * sx)
    return ax + t * rx, ay + t * ry
