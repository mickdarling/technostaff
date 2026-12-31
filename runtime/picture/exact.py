"""What one pixel has to show, in plain Python: the measure for ``scene.glsl``.

The geometry is not a copy of the shader's. A pixel's light is followed over the real mirror into the room, and the
rules for sharing a wall are those of ``sim/split_room.py``. Only ``hall``, what there is to see behind the wall, is the
same text twice. Far too slow for a whole picture.
"""
from __future__ import annotations

import math

from sim import split_room
from sim.vec import Vec, dot, sub

from ..projection_engine import Mode, Order
from .numbers import DEPTH, DIM, GAMMA

Colour = tuple[float, float, float]
SKY, GROUND, SUN = (0.12, 0.18, 0.42), (0.95, 0.55, 0.25), (1.0, 0.92, 0.7)
SIDE, CEILING, FLOOR, LINE = (0.16, 0.24, 0.34), (0.10, 0.12, 0.22), (0.36, 0.24, 0.16), (0.55, 0.85, 1.0)
# place as a share of half the width, distance, half the thickness, share of the height
POSTS = ((-0.55, 0.9, 0.12, 0.75), (0.45, 1.9, 0.15, 0.55), (0.05, 3.1, 0.2, 0.9))
POST = (0.85, 0.30, 0.22)


def _mix(a: Colour, b: Colour, s: float) -> Colour:
    return tuple(x + (y - x) * s for x, y in zip(a, b))  # type: ignore[return-value]


def _step(low: float, high: float, x: float) -> float:
    return split_room.smooth((x - low) / (high - low))


def _lines(colour: Colour, at: tuple[float, float], soft: float) -> Colour:
    off = (0.5 * abs((2.0 * a + 0.5) % 1.0 - 0.5) for a in at)
    return _mix(colour, LINE, max(1.0 - _step(0.008, 0.008 + soft, d) for d in off))


def hall(at: tuple[float, float], m: tuple[float, float], size: tuple[float, float]) -> Colour:
    """What is seen through place ``at`` of a window of this size, when a metre further in is ``m`` further along."""
    side, high = 0.5 * size[0], size[1]
    px, py = at[0] - side, at[1]
    mx, my = (1e-6 if abs(v) < 1e-6 else v for v in m)
    tx, ty = ((side if mx > 0.0 else -side) - px) / mx, ((high if my > 0.0 else 0.0) - py) / my
    t = min(DEPTH, tx, ty)
    qx, qy, soft = px + t * mx, py + t * my, 0.008 + 0.004 * t
    if DEPTH <= min(tx, ty):
        sky = _mix(GROUND, SKY, min(1.0, max(0.0, qy / high)))
        colour = _mix(SUN, sky, _step(0.30, 0.33, math.hypot(qx + 0.3 * side, qy - 0.6 * high)))
    elif tx < ty:
        colour = _lines(SIDE, (t, qy), soft)
    else:
        colour = _lines(CEILING if my > 0.0 else FLOOR, (t, qx), soft)
    for place, away, half, share in POSTS:
        x = sorted((place * side + s * half - px) / mx for s in (-1.0, 1.0))
        top = (share * high - py) / my
        front, back, above = max(away - half, x[0]), min(away + half, x[1]), False
        if my > 0.0:
            back = min(back, top)
        elif top > front:
            front, above = top, True
        if front < back and front < t:
            t = front
            shade = 1.15 if above else 0.6 if front > away - half else 1.0
            colour = tuple(shade * c for c in POST)  # type: ignore[assignment]
    return tuple((1.0 - 0.10 * t) * c for c in colour)  # type: ignore[return-value]


def seen(order: Order, x: Vec, wall: split_room.Wall, name: str) -> tuple[Vec, float] | None:
    """Whose eyes this place on a wall is drawn for, and with how much of the depth. None: nobody looks there."""
    if order.mode is Mode.CAMERA:
        return (order.lens.eye, 1.0) if order.lens else None
    patch = split_room.RULES[order.rule](order.viewers, x, name, wall)
    return (patch.drawn_for, patch.depth) if patch.drawn_for else None


def pixel(order: Order, u: float, v: float) -> Colour | None:
    """The scene at this place of the picture, before the mask. None where the light does not leave the crown."""
    ray = order.optics.trace(u, v)
    if ray is None:
        return None
    hit = order.room.hit(order.place.point(ray[0]), order.place.dir(ray[1]))
    if hit is None or hit[0].use == "never":
        return 0.0, 0.0, 0.0
    surface, x = hit
    wall = surface.wall
    who = seen(order, x, wall, surface.name) if surface.use == "picture" else None
    if who is None:
        plain = (DIM * order.brightness) ** (1.0 / GAMMA)
        return plain, plain, plain
    eye, share = who
    away = sub(x, eye)
    before = max(0.05, -dot(away, wall.normal))
    slope = share * dot(away, wall.right) / before, share * dot(away, wall.up) / before
    full = order.brightness ** (1.0 / GAMMA)
    colour = hall(wall.coordinates(x), slope, (wall.width, wall.height))
    return tuple(full * min(1.0, c) for c in colour)  # type: ignore[return-value]
