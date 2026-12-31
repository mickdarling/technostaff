"""Plain capital letters made of straight lines, for the printing on a board."""
from __future__ import annotations

from .bits import Point

# Points are two figures, across (0 to 4) and up (0 to 6). A bar begins a new line.
GLYPHS = {
    "A": "00 04 26 44 40|02 42", "B": "00 06 36 45 44 33 03|33 42 41 30 00", "C": "45 36 16 05 01 10 30 41",
    "D": "00 06 26 44 42 20 00", "E": "46 06 00 40|03 33", "F": "46 06 00|03 33",
    "G": "45 36 16 05 01 10 30 41 43 23", "H": "00 06|40 46|03 43", "I": "10 30|20 26|16 36",
    "J": "01 10 30 41 46", "K": "00 06|46 02|13 40", "L": "06 00 40",
    "M": "00 06 23 46 40", "N": "00 06 40 46", "O": "10 01 05 16 36 45 41 30 10", "P": "00 06 36 45 44 33 03",
    "Q": "10 01 05 16 36 45 41 30 10|22 40", "R": "00 06 36 45 44 33 03|23 40",
    "S": "01 10 30 41 42 33 13 04 05 16 36 45",
    "T": "20 26|06 46", "U": "06 01 10 30 41 46", "V": "06 20 46", "W": "06 10 23 30 46", "X": "00 46|06 40",
    "Y": "06 23 46|23 20", "Z": "06 46 00 40", "0": "10 01 05 16 36 45 41 30 10|01 45", "1": "04 26 20|00 40",
    "2": "05 16 36 45 44 00 40", "3": "05 16 36 45 44 33 13|33 42 41 30 10 01", "4": "30 36 02 42",
    "5": "46 06 04 34 43 41 30 10 01", "6": "45 36 16 05 01 10 30 41 42 33 03", "7": "06 46 10",
    "8": "13 04 05 16 36 45 44 33 13 02 01 10 30 41 42 33", "9": "01 10 30 41 45 36 16 05 04 13 43", " ": "",
    "+": "21 25|03 43", "-": "03 43", ".": "20 21", "/": "00 46",
}
STEP = 0.8  # from one letter to the next, in heights


def letters(words: str, x: float, y: float, tall: float, upright: bool = False) -> list[list[Point]]:
    """Lines that write ``words`` round the point (x, y); ``upright`` reads from below to above."""
    unit, out = tall / 6, []
    left = -0.5 * (STEP * tall * len(words) - (STEP * tall - 4 * unit))
    for n, c in enumerate(words):
        for line in GLYPHS[c].split("|"):
            way = [(left + n * STEP * tall + int(p[0]) * unit, int(p[1]) * unit - tall / 2) for p in line.split()]
            if way:
                out.append([(round(x - v, 4), round(y + u, 4)) if upright else (round(x + u, 4), round(y + v, 4))
                            for u, v in way])
    return out
