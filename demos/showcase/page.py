"""One frame of a film: photographs, words and small graphs on a dark page of 1920 x 1080.

Everything is placed in those pixels. A film may be drawn smaller, for a test, and the page shrinks with it.
"""
from __future__ import annotations

import math
from collections.abc import Sequence
from typing import Any

from mapping.raster import Raster, np
from mapping.raster import cv2 as cv

WIDE, HIGH = 1920, 1080
Colour = tuple[int, int, int]
PAGE: Colour = (17, 17, 17)
CARD: Colour = (25, 25, 25)
GRID: Colour = (51, 51, 51)
TEXT: Colour = (239, 239, 239)
QUIET: Colour = (156, 156, 156)
BLUE: Colour = (51, 140, 237)  # the colours of Mindscope's dark page
ORANGE: Colour = (231, 102, 36)
GREEN: Colour = (53, 182, 99)
RED: Colour = (238, 106, 106)
BAR, FOOT = 92, 56  # height of the title and of the last line
HONEST = "SIMULATED: room, people, sensors.   REAL: the program, which made every projected picture."


def missing() -> str | None:
    if cv is None:
        return "OpenCV is not installed: python -m pip install -r mapping/requirements-live.txt"
    return None if hasattr(cv, "FontFace") else "OpenCV 5 is needed, for its letters"


class Page:
    def __init__(self, width: int = WIDE, design: str = ""):
        self.k = width / WIDE
        self.design = design  # which hardware is seen: sim/versions.py
        self.width, self.height = width, 2 * round(0.5 * HIGH * self.k)
        self.raster = Raster(self.width, self.height)
        self.data = self.raster.view  # the same memory
        self.font = cv.FontFace("sans")
        self.clear()

    def clear(self) -> None:
        self.data.fill(PAGE[0])  # a grey, so all three are the same

    def _px(self, v: float) -> int:
        return round(v * self.k)

    def _at(self, x: float, y: float) -> tuple[int, int]:
        """For lines: sixteenths of a pixel."""
        return round(16 * self.k * x), round(16 * self.k * y)

    def _thick(self, v: float) -> int:
        return max(1, round(v * self.k))

    # --- words -----------------------------------------------------------------------------------------------------
    def long(self, words: str, size: float = 30, weight: int = 400) -> float:
        """How many pixels of the page it takes."""
        s = max(4, round(size * self.k))
        box = cv.getTextSize((0, 0), words, (0, 0), self.font, s, weight)
        return (box[0] + box[2]) / self.k

    def write(self, words: str, x: float, y: float, size: float = 30, colour: Colour = TEXT, weight: int = 400,
              side: str = "left") -> float:
        """``y`` is the line the letters stand on. Returns where they end."""
        long = self.long(words, size, weight)
        x -= long if side == "right" else 0.5 * long if side == "middle" else 0.0
        size = max(4, round(size * self.k))
        cv.putText(self.data, words, (self._px(x), self._px(y)), colour, self.font, size, weight)
        return x + long

    def lines(self, words: str, x: float, y: float, wide: float, size: float = 28, colour: Colour = TEXT,
              weight: int = 400, step: float = 1.38) -> float:
        """Wrapped to ``wide``. Returns where the next line would stand."""
        line = ""
        for word in words.split():
            if line and self.long(f"{line} {word}", size, weight) > wide:
                self.write(line, x, y, size, colour, weight)
                y, line = y + step * size, ""
            line = f"{line} {word}".strip()
        if line:
            self.write(line, x, y, size, colour, weight)
            y += step * size
        return y

    # --- shapes ----------------------------------------------------------------------------------------------------
    def box(self, x: float, y: float, w: float, h: float, colour: Colour = CARD, share: float = 1.0) -> None:
        a, b, c, d = self._px(x), self._px(y), self._px(x + w), self._px(y + h)
        if share < 1.0:
            part = self.data[max(0, b):d, max(0, a):c]
            part[:] = part * (1.0 - share) + np.array(colour) * share
        elif c > a and d > b:
            cv.rectangle(self.data, (a, b), (c - 1, d - 1), colour, -1)

    def frame(self, x: float, y: float, w: float, h: float, colour: Colour, thick: float = 3) -> None:
        self.path([(x, y), (x + w, y), (x + w, y + h), (x, y + h)], colour, thick, True)

    def path(self, points: Sequence[tuple[float, float]], colour: Colour, thick: float = 3, closed: bool = False
             ) -> None:
        spots = np.array([self._at(*p) for p in points], np.int32)
        cv.polylines(self.data, [spots], closed, colour, self._thick(thick), cv.LINE_AA, 4)

    def area(self, points: Sequence[tuple[float, float]], colour: Colour) -> None:
        cv.fillPoly(self.data, [np.array([self._at(*p) for p in points], np.int32)], colour, cv.LINE_AA, 4)

    def dot(self, x: float, y: float, r: float, colour: Colour) -> None:
        cv.circle(self.data, self._at(x, y), round(16 * self.k * r), colour, -1, cv.LINE_AA, 4)

    def ring(self, x: float, y: float, r: float, colour: Colour, thick: float = 3) -> None:
        cv.circle(self.data, self._at(x, y), round(16 * self.k * r), colour, self._thick(thick), cv.LINE_AA, 4)

    def outline(self, where: Any, x: float, y: float, w: float, h: float, colour: Colour, thick: float = 3) -> None:
        """A line round every part of a picture that is marked in ``where``, if the picture lies at this place."""
        high, wide = where.shape
        found, _ = cv.findContours(where.astype(np.uint8), cv.RETR_EXTERNAL, cv.CHAIN_APPROX_NONE)
        for c in found:
            self.path([(x + w * (p[0] + 0.5) / wide, y + h * (p[1] + 0.5) / high) for p in c[:, 0]], colour, thick,
                      True)

    # --- pictures --------------------------------------------------------------------------------------------------
    def room_for(self, w: float, h: float) -> tuple[int, int]:
        """The pixels that a picture of this size on the page really gets."""
        return max(2, self._px(w)), max(2, self._px(h))

    def put(self, picture: Any, x: float, y: float, w: float, h: float, crisp: bool = False) -> None:
        """Any picture, stretched to fit. ``crisp`` leaves its pixels as squares."""
        a, b = self._px(x), self._px(y)
        c, d = min(self.width, a + self._px(w)), min(self.height, b + self._px(h))
        size = c - a, d - b
        if (picture.shape[1], picture.shape[0]) != size:
            smaller = picture.shape[1] > size[0]
            how = cv.INTER_NEAREST if crisp else cv.INTER_AREA if smaller else cv.INTER_CUBIC
            picture = cv.resize(picture, size, interpolation=how)
        self.data[b:d, a:c] = picture

    # --- what every page has ---------------------------------------------------------------------------------------
    def titles(self, title: str, runs: str) -> None:
        """What is seen, and which programs are running."""
        self.box(0, 0, WIDE, BAR, PAGE)
        self.write(title, 40, 60, 40, TEXT, 600)
        self.write(runs, WIDE - 40, 58, 24, QUIET, 400, "right")
        self.box(0, HIGH - FOOT, WIDE, FOOT, PAGE)
        self.write(HONEST, 40, HIGH - 19, 24, QUIET)
        self.write(self.design, WIDE - 40, HIGH - 19, 24, TEXT, 600, "right")

    def label(self, words: str, x: float, y: float, colour: Colour = TEXT, size: float = 26) -> None:
        """Words on a photograph, on a dark strip so that they can be read on anything."""
        long = self.long(words, size, 500)
        self.box(x, y, long + 28, size * 1.75, (0, 0, 0), 0.62)
        self.write(words, x + 14, y + 1.22 * size, size, colour, 500)

    def figure(self, value: str, what: str, x: float, y: float, colour: Colour = TEXT, size: float = 54) -> None:
        self.write(value, x, y, size, colour, 600)
        self.write(what, x, y + 36, 24, QUIET)


class Graph:
    """A few lines over time. The time runs along the bottom, and the picture is drawn up to now."""

    def __init__(self, x: float, y: float, w: float, h: float, times: tuple[float, float], values: tuple[float, float],
                 title: str, ticks: Sequence[tuple[float, str]] = ()):
        self.x, self.y, self.w, self.h = x, y, w, h
        self.times, self.values, self.title, self.ticks = times, values, title, ticks

    def spot(self, t: float, v: float) -> tuple[float, float]:
        (t0, t1), (v0, v1) = self.times, self.values
        share = min(1.0, max(0.0, (v - v0) / (v1 - v0)))
        return self.x + self.w * (t - t0) / (t1 - t0), self.y + self.h * (1.0 - share)

    def draw(self, page: Page) -> None:
        page.write(self.title, self.x, self.y - 20, 24, TEXT, 500)
        for v, words in self.ticks:
            y = self.spot(self.times[0], v)[1]
            page.path([(self.x, y), (self.x + self.w, y)], GRID, 1)
            page.write(words, self.x - 12, y + 8, 22, QUIET, 400, "right")

    def line(self, page: Page, points: Sequence[tuple[float, float]], colour: Colour, thick: float = 3) -> None:
        if len(points) > 1:
            page.path([self.spot(t, v) for t, v in points], colour, thick)

    def now(self, page: Page, t: float) -> None:
        x = self.spot(t, self.values[0])[0]
        page.path([(x, self.y), (x, self.y + self.h)], QUIET, 1)


def as_array(raster: Any) -> Any:
    """A ``Raster`` as rows of red, green and blue, without a copy."""
    return np.frombuffer(raster.data, np.uint8).reshape(raster.height, raster.width, 3)


def ease(t: float) -> float:
    """0 to 1, slow at both ends."""
    t = min(1.0, max(0.0, t))
    return 0.5 - 0.5 * math.cos(math.pi * t)

