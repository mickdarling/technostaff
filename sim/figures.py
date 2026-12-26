"""Dependency-free PNG and SVG output."""

from __future__ import annotations

import base64
import math
import struct
import zlib
from collections.abc import Sequence
from html import escape
from pathlib import Path

INK, MUTED, GRID, SURFACE = "#191919", "#666666", "#e4e4e4", "#ffffff"
BLUE, ORANGE, AQUA, CRITICAL = "#257de0", "#f47230", "#00b894", "#dc3c3d"
FONT = "system-ui,-apple-system,'Segoe UI',Helvetica,Arial,sans-serif"


def png_bytes(width: int, height: int, pixels: Sequence[tuple[float, float, float]]) -> bytes:
    """Encode linear RGB floats in 0..1 as an sRGB-ish 8-bit PNG."""
    table = [round(255 * (i / 1023) ** (1 / 2.2)) for i in range(1024)]
    raw = bytearray()
    for j in range(height):
        raw.append(0)
        for r, g, b in pixels[j * width:(j + 1) * width]:
            for c in (r, g, b):
                raw.append(table[min(1023, max(0, int(c * 1023)))])

    def chunk(kind: bytes, data: bytes) -> bytes:
        return struct.pack(">I", len(data)) + kind + data + struct.pack(
            ">I", zlib.crc32(kind + data))

    header = struct.pack(">IIBBBBB", width, height, 8, 2, 0, 0, 0)
    return (b"\x89PNG\r\n\x1a\n" + chunk(b"IHDR", header)
            + chunk(b"IDAT", zlib.compress(bytes(raw), 9)) + chunk(b"IEND", b""))


class Svg:
    """Tiny SVG writer in pixel coordinates."""

    def __init__(self, width: int, height: int, title: str, description: str):
        self.width, self.height = width, height
        self.parts = [
            f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {width} {height}" '
            f'width="{width}" height="{height}" role="img" font-family="{FONT}">',
            f"<title>{escape(title)}</title><desc>{escape(description)}</desc>",
            f'<rect width="{width}" height="{height}" fill="{SURFACE}"/>',
        ]

    def line(self, x1, y1, x2, y2, stroke=INK, width=1.0, dash="", opacity=1.0):
        d = f' stroke-dasharray="{dash}"' if dash else ""
        self.parts.append(
            f'<line x1="{x1:.1f}" y1="{y1:.1f}" x2="{x2:.1f}" y2="{y2:.1f}" stroke="{stroke}" '
            f'stroke-width="{width}" stroke-opacity="{opacity}"{d}/>')

    def path(self, points, stroke="none", width=2.0, fill="none", close=False, opacity=1.0, dash=""):
        d = "M" + "L".join(f"{x:.1f} {y:.1f}" for x, y in points) + ("Z" if close else "")
        extra = f' stroke-dasharray="{dash}"' if dash else ""
        self.parts.append(
            f'<path d="{d}" fill="{fill}" stroke="{stroke}" stroke-width="{width}" '
            f'stroke-linejoin="round" opacity="{opacity}"{extra}/>')

    def rect(self, x, y, w, h, fill="none", stroke="none", width=1.0, rx=0.0, opacity=1.0):
        self.parts.append(
            f'<rect x="{x:.1f}" y="{y:.1f}" width="{w:.1f}" height="{h:.1f}" rx="{rx}" '
            f'fill="{fill}" stroke="{stroke}" stroke-width="{width}" opacity="{opacity}"/>')

    def circle(self, x, y, r, fill="none", stroke="none", width=1.0, opacity=1.0, dash=""):
        extra = f' stroke-dasharray="{dash}"' if dash else ""
        self.parts.append(
            f'<circle cx="{x:.1f}" cy="{y:.1f}" r="{r:.1f}" fill="{fill}" stroke="{stroke}" '
            f'stroke-width="{width}" opacity="{opacity}"{extra}/>')

    def text(self, x, y, s, size=12, fill=INK, anchor="start", weight="normal", halo=False):
        style = f' stroke="{SURFACE}" stroke-width="4" paint-order="stroke"' if halo else ""
        self.parts.append(
            f'<text x="{x:.1f}" y="{y:.1f}" font-size="{size}" fill="{fill}" '
            f'text-anchor="{anchor}" font-weight="{weight}"{style}>{escape(s)}</text>')

    def image(self, x, y, w, h, png: bytes):
        data = base64.b64encode(png).decode()
        self.parts.append(
            f'<image x="{x}" y="{y}" width="{w}" height="{h}" image-rendering="pixelated" '
            f'href="data:image/png;base64,{data}"/>')

    def heading(self, title: str, subtitle: str):
        self.text(24, 32, title, 17, INK, weight="600")
        self.text(24, 52, subtitle, 12.5, MUTED)

    def save(self, path: Path) -> None:
        path.write_text("\n".join([*self.parts, "</svg>"]) + "\n")


class Axes:
    """One plot panel: linear or log scales, recessive grid."""

    def __init__(self, svg: Svg, box, x_range, y_range, log_x=False, log_y=False):
        self.svg, (self.x, self.y, self.w, self.h) = svg, box
        self.xr, self.yr, self.log_x, self.log_y = x_range, y_range, log_x, log_y

    @staticmethod
    def _unit(v, lo, hi, log):
        if log:
            v, lo, hi = math.log(max(v, 1e-12)), math.log(lo), math.log(hi)
        return (v - lo) / (hi - lo)

    def px(self, v):
        return self.x + self.w * min(1.0, max(0.0, self._unit(v, *self.xr, self.log_x)))

    def py(self, v):
        return self.y + self.h * (1 - min(1.0, max(0.0, self._unit(v, *self.yr, self.log_y))))

    def frame(self, x_ticks, y_ticks, x_label="", y_label="", fmt=str):
        s = self.svg
        for v in y_ticks:
            s.line(self.x, self.py(v), self.x + self.w, self.py(v), GRID)
            s.text(self.x - 8, self.py(v) + 4, fmt(v), 11.5, MUTED, "end")
        for v in x_ticks:
            s.text(self.px(v), self.y + self.h + 18, fmt(v), 11.5, MUTED, "middle")
        s.line(self.x, self.y + self.h, self.x + self.w, self.y + self.h, "#9a9a9a")
        if x_label:
            s.text(self.x + self.w / 2, self.y + self.h + 38, x_label, 12, MUTED, "middle")
        if y_label:
            s.text(self.x - 40, self.y - 10, y_label, 12, MUTED)

    def plot(self, xs, ys, colour, width=2.0):
        self.svg.path([(self.px(x), self.py(y)) for x, y in zip(xs, ys)], colour, width)

    def band(self, xs, lows, highs, colour):
        pts = [(self.px(x), self.py(y)) for x, y in zip(xs, highs)]
        pts += [(self.px(x), self.py(y)) for x, y in zip(reversed(xs), reversed(lows))]
        self.svg.path(pts, fill=colour, close=True, opacity=0.16)

    def threshold(self, y, label, colour=CRITICAL):
        self.svg.line(self.x, self.py(y), self.x + self.w, self.py(y), colour, 1.5, "5 4")
        self.svg.text(self.x + self.w, self.py(y) - 7, label, 12, INK, "end", halo=True)

    def legend(self, items):
        x = self.x + 6
        for name, colour in items:
            self.svg.line(x, self.y + 10, x + 18, self.y + 10, colour, 2.5)
            self.svg.text(x + 24, self.y + 14, name, 12, INK, halo=True)
            x += 44 + 6.6 * len(name)
