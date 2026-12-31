"""A second look at a finished picture, before anybody sees it.

The mask is worked out on the graphics unit, from numbers that were packed for it. A slip in the packing, in a shader or
in a driver would light up a face, and nothing after it would notice. So the finished picture comes back, small, and is
held against sums of a different kind: each head is put into the picture with the 3 x 4 matrix, as a disc, and every
cell under the disc has to be black. This uses neither the packed numbers nor the shaders' way of following light.
"""
from __future__ import annotations

import math
from collections.abc import Iterator

from sim.vec import along, dist, sub

from .. import edge_strip
from ..projection_engine import REACH, Order
from .numbers import CELL

LOST = "the finished picture did not come back"
OTHER = "the finished picture is not the one that was ordered"
HEAD = "the finished picture would light up a head"
STRIP = "the finished picture has no strip for the photodiodes"


def discs(order: Order) -> Iterator[tuple[float, float, float, float]]:
    """Where heads are in the picture: middle and half axes, in pixels. A little smaller than the mask makes them."""
    optics, p = order.optics, order.optics.proj
    matrix, origin = optics.matrix(order.place), order.place.point(optics.v_origin)
    for zone in order.zones:
        for share in (0.0, 0.5, 1.0):
            middle = along(zone.near, sub(zone.far, zone.near), share)
            u, v, away = (sum(a * b for a, b in zip(row, (*middle, 1.0))) for row in matrix)
            if away > 0.05 and dist(origin, middle) < REACH:
                yield u / away, v / away, 0.98 * zone.radius * p.fx / away, 0.98 * zone.radius * p.fy / away
    for x, y in order.spots:
        yield x, y, 0.98 * order.around, 0.98 * order.around


def _stays_inside(order: Order, col: int, row: int, cell: int) -> bool:
    """Only for the edge strip: its light may be on where all of it ends inside the crown."""
    wide = order.optics.proj.width
    if col == 0:
        ends = (0.0, float(edge_strip.WIDE))
    elif col == wide // cell - 1:
        ends = (float(wide - edge_strip.WIDE), float(wide))
    else:
        return False
    heights = [(row + share) * cell for share in (0.0, 0.5, 1.0)]
    return all(order.optics.trace(x, y) is None for x in ends for y in heights)


def wrong(order: Order, small: bytes, stamp: int, cell: int = CELL) -> str:
    """What is wrong with this picture, in a few words. Nothing if it may be shown."""
    p = order.optics.proj
    cols, rows = p.width // cell, p.height // cell
    if len(small) != 4 * cols * rows:
        return LOST
    brightest, pulse, marks = small[0::4], small[1::4], small[3::4]
    if marks != bytes((stamp,)) * (cols * rows):
        return OTHER
    for x, y, wide, high in discs(order):
        for j in range(max(0, int((y - high) // cell)), min(rows, int((y + high) // cell) + 1)):
            off = max(0.0, j * cell - y, y - (j + 1) * cell) / high
            if off >= 1.0:
                continue
            half = wide * math.sqrt(1.0 - off * off)
            first, last = max(0, int((x - half) // cell)), min(cols, int((x + half) // cell) + 1)
            if first >= last:  # beside the picture
                continue
            row = brightest[j * cols + first:j * cols + last]
            if any(row) and not all(_stays_inside(order, first + k, j, cell) for k, light in enumerate(row) if light):
                return HEAD
    strip = [edge_strip.LEFT if pulse[j * cols] > 127 else edge_strip.RIGHT if pulse[(j + 1) * cols - 1] > 127
             else edge_strip.NONE for j in range(rows)]
    return "" if edge_strip.enough(strip) else STRIP
