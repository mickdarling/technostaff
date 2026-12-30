"""Which displays are plugged in and where the system has put them, so that the picture lands on the projector.

macOS is asked through its own CoreGraphics library, Linux through ``xrandr``. No package is needed.
"""

from __future__ import annotations

import ctypes
import re
import subprocess
import sys
from collections.abc import Sequence
from dataclasses import dataclass


@dataclass(frozen=True)
class Display:
    number: int  # 0 is the main one
    x: int  # its top left corner on the desktop
    y: int
    width: int
    height: int
    name: str = ""


class _Rect(ctypes.Structure):
    _fields_ = [(n, ctypes.c_double) for n in ("x", "y", "width", "height")]


def _mac() -> list[Display]:
    cg = ctypes.CDLL("/System/Library/Frameworks/CoreGraphics.framework/CoreGraphics")
    cg.CGDisplayBounds.restype, cg.CGDisplayBounds.argtypes = _Rect, [ctypes.c_uint32]
    numbers, count = (ctypes.c_uint32 * 16)(), ctypes.c_uint32()
    if cg.CGGetActiveDisplayList(16, numbers, ctypes.byref(count)):
        return []
    out = []
    for k in range(count.value):  # the main display comes first
        r = cg.CGDisplayBounds(numbers[k])
        out.append(Display(k, int(r.x), int(r.y), int(r.width), int(r.height)))
    return out


LINE = re.compile(r"^\s*\d+:\s+\+(\*?)(\S+)\s+(\d+)/\d+x(\d+)/\d+\+(\d+)\+(\d+)", re.M)


def from_xrandr(text: str) -> list[Display]:
    """What ``xrandr --listmonitors`` prints."""
    found = sorted(LINE.findall(text), key=lambda m: not m[0])
    return [Display(k, int(x), int(y), int(w), int(h), name) for k, (_, name, w, h, x, y) in enumerate(found)]


def displays() -> list[Display]:
    """The main one first. An empty list means this system cannot be asked."""
    try:
        if sys.platform == "darwin":
            return _mac()
        return from_xrandr(subprocess.run(["xrandr", "--listmonitors"], capture_output=True, text=True, timeout=5,
                                          check=True).stdout)
    except (OSError, subprocess.SubprocessError, AttributeError):
        return []


def projector_among(found: Sequence[Display], wanted: int | None = None,
                    pixels: tuple[int, int] | None = None) -> Display:
    """The display asked for. Otherwise the only extra one, or the only extra one with the projector's ``pixels``."""
    if wanted is not None:
        for d in found:
            if d.number == wanted:
                return d
        there = ", ".join(str(d.number) for d in found) or "none"
        raise ValueError(f"there is no display {wanted}. There are: {there}")
    others = [d for d in found if d.number]
    if len(others) > 1:
        others = [d for d in others if (d.width, d.height) == pixels] or others
    if len(others) != 1:
        raise ValueError("plug the projector in and set it to extend the desktop, not to mirror it" if not others else
                         "more than one extra display: say which with --display")
    return others[0]
