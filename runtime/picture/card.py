"""Runs the four shaders on a graphics card, by way of moderngl (MIT, optional). See ``runtime/picture/__init__.py``.

This is for a laptop: it draws into the card's own memory and opens no window. On the staff's computer the same shaders
and the same numbers have to go through OpenGL ES, and the finished picture to the projector's video output. That part
is not written. ``Screen`` is what both have in common: draw, look again, and only then show.
"""
from __future__ import annotations

from collections.abc import Callable
from dataclasses import replace
from typing import Any

from mapping.adapters import graphics_card
from mapping.raster import Raster

from ..projection_engine import DrawList, Order
from . import numbers, proof

FAILED = "the picture could not be drawn"


class Painter:
    """The shaders, and the memory they draw into. ``draw`` gives the finished picture back small.

    ``detail=2`` draws the scene at half the width and height and enlarges it, for a quarter of the work. The mask, the
    strip and the edges of both stay as sharp as they were.
    """

    def __init__(self, width: int = 1280, height: int = 720, cell: int = numbers.CELL, detail: int = 1,
                 kind: str = "desktop"):
        self.ctx: Any = graphics_card.card().ctx
        self.width, self.height, self.cell, self.detail = width, height, cell, detail
        self.programs = {name: self.ctx.program(vertex_shader=numbers.corners(kind),
                                                fragment_shader=numbers.shader(name, kind)) for name in numbers.SHADERS}
        self.shapes = {name: self.ctx.vertex_array(p, []) for name, p in self.programs.items()}
        whole, drawn, few = (width, height), (width // detail, height // detail), (width // cell, height // cell)
        self.pictures = {name: self.ctx.texture(size, 4)
                         for name, size in (("mask", few), ("scene", drawn), ("last", whole), ("small", few))}
        self.frames = {name: self.ctx.framebuffer([t]) for name, t in self.pictures.items()}
        for name, source, unit in (("last", "scene", 0), ("last", "mask", 1), ("small", "shown", 0)):
            self.programs[name][source].value = unit

    def _run(self, name: str, block: bytes, *sources: str) -> None:
        own = self.programs[name]["order"]
        own.write(block[:16 * own.array_length])  # a driver keeps the block only up to the last number that is read
        for unit, source in enumerate(sources):
            self.pictures[source].use(unit)
        frame = self.frames[name]
        frame.use()
        frame.clear()
        self.shapes[name].render(self.ctx.TRIANGLES, vertices=3)

    def draw(self, order: Order, stamp: int) -> bytes:
        block = numbers.pack(order, stamp, self.cell, self.detail).tobytes()
        self.ctx.disable(self.ctx.BLEND)
        self._run("mask", block)
        self._run("scene", block)
        self._run("last", block, "scene", "mask")
        self._run("small", block, "last")
        small = self.read("small")
        if self.ctx.error != "GL_NO_ERROR":
            raise RuntimeError("the graphics card reports an error")
        return small

    def read(self, name: str) -> bytes:
        """Red, green, blue and alpha of one of the four pictures, top row first."""
        return self.frames[name].read(components=4, alignment=1)

    def picture(self) -> Raster:
        """The finished picture in ordinary memory, for a test or a file."""
        return Raster(self.width, self.height, bytearray(self.frames["last"].read(components=3, alignment=1)))


class Screen:
    """The projector's video output, up to its last step: ``onward`` gets every picture that may be shown.

    Pictures are also drawn and looked at while the laser is off, so the light only comes on for one that is right.
    """

    draws = True

    def __init__(self, painter: Painter, onward: Callable[[DrawList], object]):
        self.painter, self.onward, self.stamp, self.refused, self.small = painter, onward, 0, 0, b""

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
        return proof.wrong(picture.order, small, self.stamp, self.painter.cell)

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
