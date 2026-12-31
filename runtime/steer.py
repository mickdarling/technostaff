"""``python3 -m runtime steer``: one motor driver on the bench, through a serial adapter.

It moves one axis from place to place, says how long each move took and how well it stood afterwards, and can write
every report of the driver to a file. Those files are the first real figures for the simulated motors in ``drives.py``.

With ``free`` it holds nothing: turn the mirror by hand from stop to stop, and it names the middle, the number that
``Gimbal`` needs. The tilt axis has to look for its zero pulse first, so it moves once by itself.
"""
from __future__ import annotations

import csv
import math
import time
from collections.abc import Callable, Sequence
from pathlib import Path

from . import link
from .drives import AGAIN, AXES, TURNED, Line, Report, aim_frame, axis, faults, read_report, states

COLUMNS = ("time", "goal", "angle", "rate", "behind", "push", "supply", "board", "state", "fault", "bad")
SILENT = "the driver never spoke: has it power, and are the two data wires crossed?"


class Bench:
    """Sends an order every 20 ms and keeps all that comes back."""

    def __init__(self, line: Line, name: str, middle: int, say: Callable[[str], None],
                 clock: Callable[[], float], wait: Callable[[float], None]) -> None:
        self.line, self.name, self.middle, self.say, self.clock, self.wait = line, name, middle, say, clock, wait
        self.reader, self.start = link.Reader(), clock()
        self.goal, self.on, self.number, self.sent = 0.0, True, 0, -math.inf
        self.kept: list[tuple[float, float, Report]] = []
        self.told: tuple[str, str] | None = None

    @property
    def last(self) -> Report | None:
        return self.kept[-1][2] if self.kept else None

    def turn(self) -> None:
        now = self.clock() - self.start
        for kind, payload in self.reader.feed(self.line.read()):
            report = read_report(payload) if kind == TURNED else None
            if report is None:
                continue
            if report.axis != self.name:
                raise ValueError(f"this is the {report.axis} driver, not the {self.name} driver")
            self.kept.append((now, self.goal, report))
            if (report.state, report.fault) != self.told:
                self.told = (report.state, report.fault)
                why = faults()[report.fault]["text"] or states()[report.state]
                self.say(f"{now:8.2f}  {report.state if report.fault == 'NONE' else report.fault}: {why}")
        if now - self.sent >= AGAIN:
            self.sent, self.number = now, self.number + 1
            self.line.write(aim_frame(self.number, self.goal, self.middle, self.on))
        self.wait(0.002)

    def until(self, done: Callable[[Report], bool], seconds: float) -> bool:
        """False if the time is over first, or the driver reports a fault."""
        end = self.clock() + seconds
        while self.clock() < end:
            self.turn()
            if self.last and self.last.state == "FAULT":
                return False
            if self.last and done(self.last):
                return True
        return False

    def let_go(self) -> None:
        self.on, self.sent = False, -math.inf
        self.turn()

    def write(self, path: Path) -> None:
        with open(path, "w", newline="", encoding="utf-8") as f:
            out = csv.writer(f)
            out.writerow(COLUMNS)
            for at, goal, r in self.kept:
                out.writerow([f"{at:.4f}", f"{goal:.6f}", f"{r.angle:.6f}", f"{r.rate:.3f}", f"{r.behind:.5f}",
                              f"{r.push:.3f}", f"{r.supply:.2f}", f"{r.board_c:.1f}", r.state, r.fault, r.bad])


def moves(b: Bench, places: Sequence[float], hold: float) -> int:
    """``places`` in degrees of the shaft."""
    most = math.degrees(axis(b.name)["turn"])
    if any(abs(p) > most for p in places):
        raise ValueError(f"{b.name} goes {most:g} degrees to each side of its middle")
    if not b.until(lambda r: r.state == "RUN" and r.flags["settled"], 15.0):
        b.say("it did not get ready" if b.last else SILENT)
        return 1
    for place in places:
        b.goal, start, sent = math.radians(place), b.clock(), b.number + 1
        way = abs(b.goal - b.last.angle) if b.last else 0.0
        b.sent = -math.inf
        limit = 3.0 + 2.0 * way / axis(b.name)["speed"]
        # the answer to any order for this place, not only to the newest: a slow line is always behind that one
        if not b.until(lambda r: b.number >= sent and r.number - sent & 255 <= b.number - sent & 255
                       and r.flags["settled"] and abs(r.angle - b.goal) < 2e-3, limit):
            b.say(f"{place:8.2f}°: not there after {limit:.1f} s")
            return 1
        took, first = b.clock() - start, len(b.kept)
        if not b.until(lambda r: b.clock() - start >= took + hold, hold + 1.0):
            return 1
        off = [r.angle - b.goal for _, _, r in b.kept[first:]]
        rms = math.sqrt(sum(x * x for x in off) / max(1, len(off)))
        b.say(f"{place:8.2f}°: {took:.2f} s, then {1e3 * rms:.2f} mrad off, by its own sensor")
    assert b.last
    b.say(f"{b.last.bad} bad readings, board at {b.last.board_c:.0f} °C, supply {b.last.supply:.1f} V")
    return 0


def by_hand(b: Bench, seconds: float) -> int:
    """Finds the middle between the stops. Returns 1 if the way between them is not what it should be."""
    if b.name == "tilt" and not b.until(lambda r: r.state == "RUN", 15.0):
        b.say("it did not find its zero" if b.last else SILENT)
        return 1
    b.on = False
    if not b.until(lambda r: r.state == "OFF" and r.flags["known"], 3.0):
        b.say("it does not know where it is" if b.last else SILENT)
        return 1
    b.say("turn it by hand, slowly, from stop to stop")
    first = len(b.kept)
    b.until(lambda r: False, seconds)
    angles = [r.angle for _, _, r in b.kept[first:]]
    low, high, turn = min(angles), max(angles), axis(b.name)["turn"]
    steps = 1 << int(axis(b.name)["bits"])
    middle = b.middle + round(0.5 * (low + high) / math.tau * steps)
    b.say(f"from {math.degrees(low):.1f}° to {math.degrees(high):.1f}°")
    if not 2 * turn < high - low < 2 * turn + 0.15:
        b.say(f"there should be {math.degrees(2 * turn):.0f}° between the stops, or up to 8° more. Did it reach both?")
        return 1
    b.say(f"middle: {middle % steps if b.name == 'pan' else middle}")
    return 0


def steer(line: Line, name: str, places: Sequence[float] = (), middle: int = 0, free: bool = False, hold: float = 1.0,
          seconds: float = 20.0, log: Path | None = None, say: Callable[[str], None] = print,
          clock: Callable[[], float] = time.monotonic, wait: Callable[[float], None] = time.sleep) -> int:
    if name not in AXES:
        raise ValueError(f"no axis {name!r}")
    b = Bench(line, name, middle, say, clock, wait)
    try:
        return by_hand(b, seconds) if free else moves(b, places, hold)
    finally:
        b.let_go()
        if log:
            b.write(log)
            say(f"{len(b.kept)} reports in {log}")
