"""What a person standing in the room would see."""

from __future__ import annotations

import math
from collections.abc import Sequence

from .painting import BLACK, Colour, Frame
from .room import Scene
from .staff import Optics
from .vec import Rigid, Vec, add, cross, dot, norm, scale, sub, unit

KEY_LIGHT = unit((0.5, 0.35, 0.8))
BRIGHTNESS = 9.0  # picks a pleasant exposure; carries no physical meaning


class LongExposure:
    """Many footprints presented as one, as a camera with its shutter open sees them.

    Overlapping footprints would add up, so each surface point belongs to the
    first footprint that covers it. A real controller blends the seams instead.
    """

    def __init__(self, footprints: Sequence[tuple[Optics, Frame]], margin: float = 12.0):
        self.footprints, self.margin = footprints, margin

    def light_at(self, local: Vec) -> tuple[Optics, Colour] | None:
        """Beam optics and colour aimed at staff-frame point ``local``."""
        m = self.margin
        for optics, frame in self.footprints:
            px = optics.project(local)
            if px and m <= px[0] <= optics.proj.width - m and m <= px[1] <= optics.proj.height - m:
                return optics, frame.sample(px[0], px[1])
        return None


def render_view(scene: Scene, base: Rigid, eye: Vec, target: Vec, light: LongExposure,
                size: tuple[int, int], fov: float, spill: float = 0.05) -> list[Colour]:
    """Perspective view from ``eye`` toward ``target`` in a dim room."""
    width, height = size
    f = unit(sub(target, eye))
    right = unit(cross(f, (0.0, 0.0, 1.0)))
    up = cross(right, f)
    k = math.tan(0.5 * fov) / (0.5 * width)
    out = []
    for j in range(height):
        for i in range(width):
            x, y = (i + 0.5 - 0.5 * width) * k, (0.5 * height - j - 0.5) * k
            hit = scene.raycast(eye, unit(add(f, add(scale(right, x), scale(up, y)))))
            shade = spill * hit.albedo * (0.55 + 0.45 * abs(dot(hit.normal, KEY_LIGHT)))
            colour = (shade, shade, 1.15 * shade)
            local = base.inv_point(hit.point)
            lit = light.light_at(local)
            if lit and lit[1] is not BLACK:
                exit_point = lit[0].mirror_exit(local)
                if exit_point is not None:
                    source = base.point(exit_point)
                    beam = sub(hit.point, source)
                    r = norm(beam)
                    cos_i = -dot(beam, hit.normal) / r
                    if cos_i > 0 and scene.visible(source, hit.point):
                        gain = BRIGHTNESS * hit.albedo * cos_i / (r * r)
                        colour = tuple(a + gain * b for a, b in zip(colour, lit[1]))
            out.append(colour)
    return out


def side_by_side(a: list, b: list, width: int, height: int, gap: int = 6) -> tuple[list, int]:
    """Join two pictures with a white gap; returns the pixels and the new width."""
    white = [(1.0, 1.0, 1.0)] * gap
    rows = []
    for j in range(height):
        rows += a[j * width:(j + 1) * width] + white + b[j * width:(j + 1) * width]
    return rows, 2 * width + gap
