"""Land patterns: the copper that a part is soldered to, from the makers' own drawings.

Millimetres, seen from above. Plugs are drawn with their leads up and their mouth down. (0, 0) is the middle of the
row of leads, or of the part. No library of land patterns was copied: each one names the drawing it was read from.
"""
from __future__ import annotations

from dataclasses import dataclass

TAB = "TAB"  # a pad that only holds the part down; it joins the ground copper

JST = "https://www.jst-mfg.com/product/pdf/eng/eGH.pdf"
HIROSE = ("https://www.physics.utoronto.ca/~astummer/Archives/2014%20Micro%203D%20Magnetometer/Docs/"
          "Hirose%20FH12-16S-1SV(55),%20FFC%20connector,%20SMT%201mm%2016-pos.pdf")
ST = "https://www.st.com/resource/en/datasheet/usblc6-2.pdf"
KEMET_CHIP = "https://content.kemet.com/datasheets/KEM_C1002_X7R_SMD.pdf"
KEMET_POLYMER = "https://content.kemet.com/datasheets/KEM_T2076_T52X-530.pdf"


@dataclass(frozen=True)
class Pad:
    pin: str
    x: float
    y: float
    w: float
    h: float
    paste: tuple[float, float] | None = None  # opening in the solder stencil, if it is not the whole pad


@dataclass(frozen=True)
class Land:
    name: str
    pads: tuple[Pad, ...]
    body: tuple[float, float, float, float]  # left, bottom, right, top of the part itself
    tall: float  # most, above the board
    source: str
    page: str


def gh(ways: int) -> Land:
    """JST GH, side entry. Way 1 is at the left."""
    end = 0.625 * (ways - 1)
    pads = [Pad(str(k + 1), 1.25 * k - end, 0.0, 0.6, 1.7) for k in range(ways)]
    pads += [Pad(TAB, s * (end + 1.35 + 0.5), -3.2, 1.0, 2.7) for s in (-1, 1)]
    half = end + 2.25  # dimension B of the maker's table
    return Land(f"JST SM{ways:02d}B-GHS-TB", tuple(pads), (-half, -4.3, half, 0.55), 4.35, JST,
                "page 2, side entry type; page 3")


def fh12(ways: int) -> Land:
    """Hirose FH12, 0.5 mm, contacts toward the board. The maker's triangle, taken for way 1, is at the left."""
    end = 0.25 * (ways - 1)
    pads = [Pad(str(k + 1), 0.5 * k - end, 0.0, 0.3, 1.3, (0.25, 1.3)) for k in range(ways)]
    inner = end + 1.0  # half of dimension C
    pads += [Pad(TAB, s * (inner + 0.9), -3.25, 1.8, 2.2) for s in (-1, 1)]
    half = end + 2.3  # half of the outline's dimension C
    return Land(f"Hirose FH12-{ways}S-0.5SH", tuple(pads), (-half, -6.25, half, 0.15), 2.0, HIROSE,
                "pages 4 and 11. 4.8 mm tall while its lock is open")


def sot23_6() -> Land:
    pads = [Pad(str(k + 1), 0.95 * (k - 1), -1.15, 0.6, 1.2) for k in range(3)]
    pads += [Pad(str(6 - k), 0.95 * (k - 1), 1.15, 0.6, 1.2) for k in range(3)]
    return Land("SOT23-6L", tuple(pads), (-1.525, -1.5, 1.525, 1.5), 1.45, ST, "figure 19 and table 3")


def _two(name: str, gap: float, length: float, width: float, body: tuple[float, float], tall: float, source: str,
         page: str) -> Land:
    """Two pads side by side: pin 1, or plus, at the left."""
    x = 0.5 * (gap + length)
    pads = (Pad("1", -x, 0.0, length, width), Pad("2", x, 0.0, length, width))
    return Land(name, pads, (-body[0] / 2, -body[1] / 2, body[0] / 2, body[1] / 2), tall, source, page)


CHIPS = {  # case: gap, length and width of the pads (density level B); length, width and most height of the part
    "0603": (0.80, 0.95, 1.00, (1.6, 0.8), 0.95),
    "0805": (0.90, 1.15, 1.45, (2.0, 1.25), 1.45),
    "1206": (1.50, 1.15, 1.80, (3.2, 1.6), 1.80),
    "1210": (1.50, 1.15, 2.70, (3.2, 2.5), 2.70),
}


def chip(case: str) -> Land:
    gap, length, width, body, tall = CHIPS[case]
    return _two(case, gap, length, width, body, tall, KEMET_CHIP, "table 3, density level B")


def polymer_v() -> Land:
    """KEMET T521, case V, 7343-20. The bar on the part marks plus, pin 1."""
    return _two("7343-20", 3.87, 2.37, 2.43, (7.6, 4.6), 2.1, KEMET_POLYMER, "table 2, density level B, case V")
