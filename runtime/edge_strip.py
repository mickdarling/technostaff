"""The lit strip at the picture's edge, by which the interlock board knows that the beam still scans.

Two photodiodes under the filter see its glow and give one pulse for each line. The board latches the laser off if a
gap between pulses grows too long, or if their number changes by 15 %. But a head in front of the strip has to stay
dark. So each line has its pulse at the left end, or at the right end where a head hides the left one. If heads hide
both ends of too many lines, the picture has to go dark in good order, and comes back by itself.

The strip leaves the window with the rest of the picture. It is seen on the wall as a thin line.
"""
from __future__ import annotations

from collections.abc import Sequence

NONE, LEFT, RIGHT = -1, 0, 1
WIDE = 6  # pixels. A guess, until the photodiodes have been tried: bench test L5
FRAME_MS, ACTIVE_MS = 1000 / 60, 720 / (2 * 26.5)  # a frame, and the lit part: 720 lines, two for each cycle
LINES_PER_MS = 53.0

# Both a little inside of what the board allows: gap_us and rate_percent in firmware/interlock_mcu/interlock_fsm.h
MOST_GAP_MS = 4.0
MOST_MISSING = 0.10


def side(left: int, right: int) -> int:
    """Where one line has its pulse. Each end is 0 if it is free, 1 if its light stays inside the crown or lands on
    something unknown, and 2 if it may not be lit."""
    if min(left, right) >= 2:
        return NONE
    return RIGHT if right < left else LEFT


def longest_gap_ms(strip: Sequence[int]) -> float:
    """Longest time without a pulse. The pause between two frames counts too, and joins what is dark on both sides."""
    if not strip or all(s == NONE for s in strip):
        return FRAME_MS
    row, pause = ACTIVE_MS / len(strip), FRAME_MS - ACTIVE_MS
    dark = [s == NONE for s in strip]
    head, tail = dark.index(False), dark[::-1].index(False)
    longest = run = 0
    for d in dark:
        run = run + 1 if d else 0
        longest = max(longest, run)
    return max(pause + (head + tail) * row, longest * row)


def enough(strip: Sequence[int]) -> bool:
    """Would the board still trust the scan?"""
    return (longest_gap_ms(strip) <= MOST_GAP_MS
            and sum(s == NONE for s in strip) <= MOST_MISSING * len(strip))
