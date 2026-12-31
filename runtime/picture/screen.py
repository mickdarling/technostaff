"""What every way of drawing has in common: the four steps, and ``Screen``, which draws, looks, and only then shows."""
from __future__ import annotations

from collections.abc import Callable
from dataclasses import replace

from mapping.raster import Raster

from ..projection_engine import DrawList, Order
from . import numbers, proof

FAILED = "the picture could not be drawn"
LATE = "the picture came too late for its mask"
MAKING = 0.012  # s to work a picture out, draw it and look at it. One is due every 16.7 ms
STEPS = (("mask",), ("scene",), ("last", "scene", "mask"), ("small", "last"))  # each step, and the pictures it reads
SAMPLERS = (("last", "scene", 0), ("last", "mask", 1), ("small", "shown", 0))  # step, name in the shader, place


class Painter:
    """The shaders, and the memory they draw into: ``card.py`` for a desktop, ``es.py`` for the staff's computer.

    ``detail=2`` draws the scene at half the width and height and enlarges it, for a quarter of the work. The mask, the
    strip and the edges of both stay as sharp as they were.
    """

    name = ""

    def __init__(self, width: int = 1280, height: int = 720, cell: int = numbers.CELL, detail: int = 1):
        self.width, self.height, self.cell, self.detail = width, height, cell, detail
        few = width // cell, height // cell
        self.sizes = {"mask": few, "scene": (width // detail, height // detail), "last": (width, height), "small": few}

    def _run(self, name: str, block: bytes, *sources: str) -> None:
        """One step: draw the whole of picture ``name``."""
        raise NotImplementedError

    def read(self, name: str) -> bytes:
        """Red, green, blue and alpha of one of the four pictures, top row first."""
        raise NotImplementedError

    def _trouble(self) -> str:
        """What the driver complains about since the last time, or nothing."""
        raise NotImplementedError

    def draw(self, order: Order, stamp: int) -> bytes:
        """The finished picture is in ``last``. What comes back is its small copy, for ``proof.wrong``."""
        block = numbers.pack(order, stamp, self.cell, self.detail).tobytes()
        for name, *sources in STEPS:
            self._run(name, block, *sources)
        small = self.read("small")
        if why := self._trouble():
            raise RuntimeError(why)
        return small

    def picture(self) -> Raster:
        """The finished picture in ordinary memory, for a test or a file."""
        four, out = self.read("last"), bytearray(3 * self.width * self.height)
        for colour in range(3):
            out[colour::3] = four[colour::4]
        return Raster(self.width, self.height, out)


class Screen:
    """The projector's video output, up to its last step: ``onward`` gets every picture that may be shown.

    Pictures are also drawn and looked at while the laser is off, so the light only comes on for one that is right.
    ``clock`` is the one that the engine's ``now`` comes from. A mask is only good for the moment it was made for.
    """

    draws = True

    def __init__(self, painter: Painter, onward: Callable[[DrawList], object], clock: Callable[[], float],
                 making: float = MAKING):
        self.painter, self.onward, self.clock, self.making = painter, onward, clock, making
        self.stamp, self.refused, self.small = 0, 0, b""

    def check(self, picture: DrawList) -> str:
        """Draws it. Returns why it may not be shown, or nothing."""
        self.small = b""
        if picture.order is None:
            return ""
        self.stamp = self.stamp % 255 + 1
        try:
            small = self.painter.draw(picture.order, self.stamp)
        except Exception as e:  # noqa: BLE001 - drivers fail in every way there is, and then it has to be dark
            return f"{FAILED}: {e}"
        self.small = small
        why = proof.wrong(picture.order, small, self.stamp, self.painter.cell)
        return why or (LATE if self.clock() > picture.made + self.making + 1e-9 else "")

    def show(self, picture: DrawList) -> str:
        why = self.check(picture)
        if why:
            self.refused += 1
            picture = replace(picture, black=True, reason=why, pilot=False)
        elif picture.order and not picture.black:  # what is really lit, for whoever checks where the light goes
            p, cell = picture.order.optics.proj, self.painter.cell
            picture = replace(picture, cols=p.width // cell, rows=p.height // cell, light=self.small[0::4])
        self.onward(picture)
        return why
