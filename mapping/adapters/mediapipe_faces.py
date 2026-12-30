"""MediaPipe's face marks and irises, found by a helper program that is cut off from the network.

MediaPipe (Apache-2.0) finds the irises, which OpenCV's finder does not, so near the camera it shows where
the eyes point. But its release 1.5.0 sends usage figures to Google and has no switch to stop that. The
pictures stay on the computer, says its notice; the figures do not. A camera in a living room should not
report to anybody. So MediaPipe runs in a helper that the operating system refuses any connection:

    macOS   sandbox-exec, with every network operation denied
    Linux   unshare --net, an empty network of its own

The helper first checks that it really is cut off, and ends if it is not. Pictures go in and marks come out
through a pipe.

Its own face finder is made for faces up to 2 metres away, and in a wide picture it loses them after one
metre. So OpenCV's finder (``opencv.FaceFinder``) says where the faces are, and MediaPipe gets each one cut out.
"""

from __future__ import annotations

import json
import os
import shutil
import socket
import struct
import subprocess
import sys
from collections.abc import Callable
from pathlib import Path
from typing import Any, BinaryIO

from ..raster import Raster
from ..webcam_eye_tracker import Face

# Numbers of MediaPipe's 478 marks. "Right" is the person's own right.
MARKS = {"right eye outer": 33, "right eye inner": 133, "left eye inner": 362, "left eye outer": 263, "nose tip": 1,
         "mouth right": 61, "mouth left": 291, "chin": 152}
IRISES = (468, 473)  # right, left
HEAD = struct.Struct("<II")  # width, height
NOWHERE = ("192.0.2.1", 9)  # an address kept for documentation: no computer has it
NOT_CUT_OFF = 3  # the helper's exit code


def cut_off() -> bool:
    """Does the system refuse to open even a path to the outside? Asking sends nothing."""
    with socket.socket(socket.AF_INET, socket.SOCK_DGRAM) as s:
        try:
            s.connect(NOWHERE)
        except OSError:
            return True
    return False


def isolation(platform: str = sys.platform, which: Callable[[str], str | None] = shutil.which) -> list[str] | None:
    """The words to put before a command so that it runs without a network. None if this system has no such way."""
    if platform == "darwin" and which("sandbox-exec"):
        return ["sandbox-exec", "-p", "(version 1)(allow default)(deny network*)"]
    if platform.startswith("linux") and which("unshare"):
        return ["unshare", "--map-root-user", "--net"]
    return None


class MediaPipeFinder:
    """A face finder like any other. It answers ``finder(picture)`` with the faces, and has to be closed.

    ``first`` finds the faces roughly. Without it MediaPipe searches the whole picture itself.
    """

    def __init__(self, model: Path | str, first: Callable[[Raster], list[Face]] | None = None,
                 command: list[str] | None = None):
        self.first = first
        if command is None:
            wrap = isolation()
            if wrap is None:
                raise RuntimeError("this system has no way to cut MediaPipe off from the network; use OpenCV's finder")
            command = [*wrap, sys.executable, "-m", "mapping.adapters.mediapipe_faces", str(Path(model).resolve())]
        self.child = subprocess.Popen(command, stdin=subprocess.PIPE, stdout=subprocess.PIPE,
                                      cwd=Path(__file__).resolve().parents[2])
        if self._answer() != "ready":
            raise RuntimeError("the MediaPipe helper did not start")

    def _answer(self) -> Any:
        assert self.child.stdout is not None
        line = self.child.stdout.readline()
        if not line:
            code = self.child.wait(timeout=10)
            raise RuntimeError("the MediaPipe helper could reach the network, so it stopped" if code == NOT_CUT_OFF
                               else f"the MediaPipe helper ended (code {code})")
        return json.loads(line)

    def __call__(self, picture: Raster) -> list[Face]:
        if self.first is None:
            return self._ask(picture)
        out = []
        for rough in self.first(picture):
            xs, ys = zip(*rough.marks.values())
            side = max(48, round(3.6 * max(max(xs) - min(xs), max(ys) - min(ys))))  # room for the whole head
            x0, y0 = round(0.5 * (min(xs) + max(xs) - side)), round(0.5 * (min(ys) + max(ys) - side))
            cut = cut_out(picture, x0, y0, side)
            exact = self._ask(cut)
            out += [moved(f, x0, y0) for f in exact[:1]] or [rough]
        return out

    def _ask(self, picture: Raster) -> list[Face]:
        assert self.child.stdin is not None
        try:
            self.child.stdin.write(HEAD.pack(picture.width, picture.height))
            self.child.stdin.write(picture.data)
            self.child.stdin.flush()
        except BrokenPipeError:
            pass  # the answer below says why
        return [Face({k: (x, y) for k, (x, y) in marks.items()},
                     ((irises[0][0], irises[0][1]), (irises[1][0], irises[1][1])) if irises else None)
                for marks, irises in self._answer()]

    def close(self) -> None:
        for pipe in (self.child.stdin, self.child.stdout):
            if pipe:
                pipe.close()
        try:
            self.child.wait(timeout=5)
        except subprocess.TimeoutExpired:
            self.child.kill()
            self.child.wait()


def cut_out(picture: Raster, x0: int, y0: int, side: int) -> Raster:
    """A square of a picture. What lies outside the picture is black."""
    out = Raster(side, side)
    a, b = max(0, x0), min(picture.width, x0 + side)
    for y in range(max(0, y0), min(picture.height, y0 + side)):
        if b > a:
            to = 3 * ((y - y0) * side + a - x0)
            out.data[to:to + 3 * (b - a)] = picture.data[3 * (y * picture.width + a):3 * (y * picture.width + b)]
    return out


def moved(face: Face, x0: float, y0: float) -> Face:
    eyes = face.irises
    return Face({k: (x + x0, y + y0) for k, (x, y) in face.marks.items()},
                ((eyes[0][0] + x0, eyes[0][1] + y0), (eyes[1][0] + x0, eyes[1][1] + y0)) if eyes else None)


# --- the helper's side -------------------------------------------------------------------------------------

Finder = Callable[[bytes, int, int], list]


def serve(find: Finder, pictures: BinaryIO, answers: BinaryIO) -> int:
    """Answer every picture with one line. Ends when the pipe closes. Returns how many it answered."""
    def say(what: Any) -> None:
        answers.write(json.dumps(what).encode() + b"\n")
        answers.flush()

    say("ready")
    count = 0
    while len(head := pictures.read(HEAD.size)) == HEAD.size:
        width, height = HEAD.unpack(head)
        size = 3 * width * height
        data = pictures.read(size)
        if len(data) < size:
            break
        say(find(data, width, height))
        count += 1
    return count


def _landmarker(model: str) -> Finder:
    import mediapipe as mp  # type: ignore[import-not-found,import-untyped,unused-ignore]
    import numpy as np  # type: ignore[import-not-found,unused-ignore]
    from mediapipe.tasks.python import BaseOptions, vision  # type: ignore[import-not-found,import-untyped,unused-ignore]

    finder = vision.FaceLandmarker.create_from_options(vision.FaceLandmarkerOptions(
        base_options=BaseOptions(model_asset_path=model), running_mode=vision.RunningMode.IMAGE, num_faces=4))

    def find(data: bytes, width: int, height: int) -> list:
        image = mp.Image(image_format=mp.ImageFormat.SRGB,
                         data=np.frombuffer(data, np.uint8).reshape(height, width, 3))
        out = []
        for marks in finder.detect(image).face_landmarks:
            place = {name: (width * marks[k].x, height * marks[k].y) for name, k in MARKS.items()}
            irises = [(width * marks[k].x, height * marks[k].y) for k in IRISES] if len(marks) > max(IRISES) else None
            out.append((place, irises))
        return out

    return find


def main(model: str) -> int:
    if not cut_off():
        return NOT_CUT_OFF
    # The library prints to the standard output. The answers go through a copy of it that nothing else knows.
    answers = os.fdopen(os.dup(1), "wb")
    os.dup2(2, 1)
    serve(_landmarker(model), sys.stdin.buffer, answers)
    return 0


if __name__ == "__main__":
    sys.exit(main(*sys.argv[1:]))
