"""Runs the four shaders on a desktop's graphics card, by way of moderngl (MIT, optional). It opens no window."""
from __future__ import annotations

from typing import Any

from mapping.adapters import graphics_card

from ..projection_engine import Order
from . import numbers
from .screen import SAMPLERS, Painter


class CardPainter(Painter):
    def __init__(self, width: int = 1280, height: int = 720, cell: int = numbers.CELL, detail: int = 1,
                 kind: str = "desktop"):
        super().__init__(width, height, cell, detail)
        self.card = graphics_card.card()
        self.card.take()
        self.ctx: Any = self.card.ctx
        self.name = str(self.ctx.info["GL_RENDERER"])
        self.programs = {name: self.ctx.program(vertex_shader=numbers.corners(kind),
                                                fragment_shader=numbers.shader(name, kind)) for name in numbers.SHADERS}
        self.shapes = {name: self.ctx.vertex_array(p, []) for name, p in self.programs.items()}
        self.pictures = {name: self.ctx.texture(size, 4) for name, size in self.sizes.items()}
        self.frames = {name: self.ctx.framebuffer([t]) for name, t in self.pictures.items()}
        for name, sampler, unit in SAMPLERS:
            self.programs[name][sampler].value = unit

    def draw(self, order: Order, stamp: int) -> bytes:
        self.card.take()
        return super().draw(order, stamp)

    def _run(self, name: str, block: bytes, *sources: str) -> None:
        self.ctx.disable(self.ctx.BLEND)
        own = self.programs[name]["order"]
        own.write(block[:16 * own.array_length])  # a driver keeps the block only up to the last number that is read
        for unit, source in enumerate(sources):
            self.pictures[source].use(unit)
        frame = self.frames[name]
        frame.use()
        frame.clear()
        self.shapes[name].render(self.ctx.TRIANGLES, vertices=3)

    def read(self, name: str) -> bytes:
        self.card.take()
        return self.frames[name].read(components=4, alignment=1)

    def _trouble(self) -> str:
        error = self.ctx.error
        return "" if error == "GL_NO_ERROR" else f"the graphics card reports {error}"
