"""Write the projected pictures to a film, through the separate program ``ffmpeg`` if it is installed.

FFmpeg is not part of this project and nothing of it is shipped. Many of its builds are under the GPL.
"""

from __future__ import annotations

import shutil
import subprocess
from collections.abc import Sequence
from pathlib import Path

from ..raster import Raster


class Film:
    """A sink like a window: ``show`` adds one picture."""

    def __init__(self, path: Path | str, width: int, height: int, rate: float = 60.0, program: str | None = None,
                 options: Sequence[str] = ("-pix_fmt", "yuv420p")):
        found = program or shutil.which("ffmpeg")
        if not found:
            raise RuntimeError("no ffmpeg on this computer. Write single pictures instead")
        if width % 2 or height % 2:
            raise ValueError("a film needs an even width and height")
        self.width, self.height, self.count = width, height, 0
        self.child = subprocess.Popen(
            [found, "-loglevel", "error", "-y", "-f", "rawvideo", "-pix_fmt", "rgb24", "-s", f"{width}x{height}",
             "-r", str(rate), "-i", "-", "-an", *options, "-movflags", "+faststart", str(path)],
            stdin=subprocess.PIPE)

    def show(self, picture: Raster) -> None:
        if (picture.width, picture.height) != (self.width, self.height):
            raise ValueError("the pictures of one film are all of one size")
        assert self.child.stdin is not None
        self.child.stdin.write(picture.data)
        self.count += 1

    def close(self) -> None:
        assert self.child.stdin is not None
        self.child.stdin.close()
        if self.child.wait(timeout=120):
            raise RuntimeError("ffmpeg could not write the film")
