"""Frames become a film that QuickTime, Photos, an iPhone and a browser play."""
from __future__ import annotations

import subprocess
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

from mapping.adapters.ffmpeg import Film

from .page import WIDE, Page, cv

RATE = 30
# H.264 in the form that every player takes, and the colours of a television picture, said out loud.
PLAYS = ("-vf", "scale=out_color_matrix=bt709:out_range=tv,format=yuv420p", "-c:v", "libx264", "-profile:v", "high",
         "-preset", "veryfast", "-colorspace", "bt709", "-color_primaries", "bt709", "-color_trc", "bt709",
         "-color_range", "tv")


@dataclass(frozen=True)
class Size:
    """How finely a film is drawn. ``QUICK`` is for a test: small, jerky, and through every scene all the same."""

    width: int = WIDE
    rate: float = RATE  # frames for each second of the story
    fine: int = 2  # looks for each pixel, each way
    draw: int = 1920  # pixels across that the demo's own pictures have
    haste: float = 1.0  # each scene ends after this part of its time: one over so much
    quality: int = 21  # of the film, less is better


FULL = Size()
QUICK = Size(320, 3.0, 1, 320, 4.0, 30)


@dataclass
class Reel:
    """Where the frames of one film go. ``still`` keeps the present frame as a picture too."""

    path: Path
    size: Size = FULL
    notes: str = ""
    stills: list[Path] = field(default_factory=list)
    frames: int = 0
    width: int = 0
    height: int = 0
    _film: Any = None

    def add(self, page: Page) -> None:
        if self._film is None:
            self.path.parent.mkdir(parents=True, exist_ok=True)
            self.width, self.height = page.width, page.height
            self._film = Film(self.path, page.width, page.height, min(RATE, self.size.rate), options=(
                *PLAYS, "-crf", str(self.size.quality), "-metadata", f"comment={self.notes}"))
        self._film.show(page.raster)
        self.frames += 1

    def still(self, page: Page, name: str) -> None:
        path = self.path.with_name(f"{self.path.stem}_{name}.jpg")
        cv.imwrite(str(path), page.data[:, :, ::-1], [cv.IMWRITE_JPEG_QUALITY, 90])
        self.stills.append(path)

    @property
    def seconds(self) -> float:
        return self.frames / min(RATE, self.size.rate)

    def close(self) -> None:
        if self._film is not None:
            self._film.close()
            self._film = None


def commit(root: Path) -> str:
    """Which state of the program made the film. ``+`` if something was changed since."""
    def git(*words: str) -> str:
        return subprocess.run(["git", "-C", str(root), *words], capture_output=True, text=True).stdout.strip()

    try:
        return git("rev-parse", "--short", "HEAD") + ("+" if git("status", "--porcelain", "-uno") else "")
    except OSError:
        return "unknown"
