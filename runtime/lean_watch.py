"""Does the interlock put the light out when the staff falls, and leave it on when somebody only bumps into it?

The board's own program, compiled for this computer, has the light on and feels each motion of ``sim/knocks.py`` through
its motion sensor. What comes out is how far the staff really leaned when the light was gone.

    python3 -m runtime lean-watch

``--log FILE`` plays a real recording instead, once there is one: a CSV file with a line for each sample. Its columns
are t (seconds), ax, ay, az (g), gx, gy, gz (degrees a second), and lean (degrees) if something better than the sensor
measured it. ``python3 -m runtime watch-board PORT --log FILE`` writes one. x is the way it leans, z points to the
head, and turning about y makes it lean towards x.
"""
from __future__ import annotations

import copy
import csv
import math
from bisect import bisect_right
from dataclasses import dataclass
from pathlib import Path

from sim import knocks
from sim.knocks import MOTIONS, Felt, Motion

from . import link
from .board import Board
from .mirror_watch import GONE

COLUMNS = ("t", "ax", "ay", "az", "gx", "gy", "gz")
LATE = math.radians(25.0)  # a falling staff has to be dark before it leans this far


@dataclass(frozen=True)
class Outcome:
    name: str
    wanted: bool  # should the light have gone?
    fault: str  # "" if it stayed
    after: float  # s from the beginning to no light
    lean: float  # rad, true, when the light was gone; at the most, if it stayed
    note: str = ""

    @property
    def right(self) -> bool:
        return bool(self.fault) == self.wanted and not (self.wanted and self.lean > LATE)


class Bench:
    """A lit staff with a computer that answers its board."""

    def __init__(self, seed: int = 1) -> None:
        self.board = Board(seed=seed)
        self.board.projector.boot_ms = 60
        self.board.key = "run"
        self.tick(7000)  # long enough for the sensor's own error to be learned
        self.board.key = "arm"
        for _ in range(6000):
            if self.board.program.state == "lit":
                break
            self.tick()
        else:
            raise RuntimeError(f"no light: {self.board.program.state}, {self.board.program.fault}")
        self.tick(200)

    def tick(self, ms: int = 1) -> None:
        for _ in range(ms):
            b, s = self.board, self.board.status
            if s and b.now % 5 == 0:
                b.to_board += link.heartbeat(b.now, s.challenge, b.now // 16, 0.03)
            if s:
                b.projector.lit = s.outs["light_ok"]
            b.tick()

    def feel(self, m: Motion) -> Outcome:
        start = self.board.now
        self.board.moved = lambda ms: m.at((ms - start) / 1000)
        most = 0.0
        for ms in range(round(1000 * m.seconds)):
            most = max(abs(m.at(ms / 1000).lean), most)
            if not (self.board.program.out.solid and self.board.program.out.pump):
                after = ms / 1000 + GONE
                return Outcome(m.name, m.dark, self.board.program.fault, after, abs(m.at(after).lean), m.what)
            self.tick()
        return Outcome(m.name, m.dark, "", math.inf, most, m.what)


    def replay(self, m: Motion) -> list[Outcome]:
        """Plays a long recording to its end, and lists every time the light went. Somebody turns the key each time."""
        start, cuts, dark = self.board.now, [], None
        self.board.moved = lambda ms: m.at((ms - start) / 1000)
        for ms in range(round(1000 * m.seconds)):
            lit = bool(self.board.program.out.solid and self.board.program.out.pump)
            if not lit and dark is None:
                dark = ms
                cuts.append(Outcome(m.name, m.dark, self.board.program.fault, ms / 1000 + GONE,
                                    abs(m.at(ms / 1000 + GONE).lean), m.what))
            elif dark is not None:
                self.board.key = "run" if (ms - dark) % 4000 < 500 else "arm"
                if self.board.program.state == "lit":
                    dark = None
            self.tick()
        return cuts


def watch(motions: tuple[Motion, ...] = MOTIONS, seed: int = 1) -> list[Outcome]:
    """Each motion happens to its own copy of the same lit staff, a little later than the one before."""
    lit, out = Bench(seed), []
    for m in motions:
        lit.tick(7)
        out.append(copy.deepcopy(lit).feel(m))
    return out


def recording(path: Path, dark: bool = False) -> Motion:
    """A log of a real sensor as a motion. Between two samples it holds the earlier one, as the board would."""
    with open(path, newline="", encoding="utf-8") as f:
        rows = list(csv.DictReader(f))
    if not rows or not set(COLUMNS) <= set(rows[0]):
        raise ValueError(f"{path.name}: needs the columns {', '.join(COLUMNS)}")

    def one(r: dict[str, str]) -> Felt:
        turning = tuple(math.radians(float(r[k])) for k in ("gx", "gy", "gz"))
        return Felt(math.radians(float(r.get("lean") or "nan")), (float(r["ax"]), float(r["ay"]), float(r["az"])),
                    (turning[0], turning[1], turning[2]))

    try:
        times, samples = [float(r["t"]) for r in rows], [one(r) for r in rows]
    except (TypeError, ValueError) as e:
        raise ValueError(f"{path.name}: {e}") from None
    if times != sorted(times):
        raise ValueError(f"{path.name}: the times go backwards")
    return Motion(path.stem, dark, times[-1] - times[0],
                  lambda t: samples[max(0, bisect_right(times, times[0] + t) - 1)], "recorded")


def report(outcomes: list[Outcome]) -> list[str]:
    """The table of firmware/interlock_mcu/README.md."""
    out = ["| The staff | | Light | True lean when it is gone | Fault |", "|---|---|---|---:|---|"]
    for o in outcomes:
        light = f"off after {o.after:.2f} s" if o.fault else "stays on"
        lean = f"{math.degrees(o.lean):.0f}°" if o.fault and not math.isnan(o.lean) else "–"
        flag = "" if o.right else " **wrong**"
        out.append(f"| {o.name} | {o.note} | {light}{flag} | {lean} | {f'`{o.fault}`' if o.fault else ''} |")
    return out


def log_report(m: Motion, cuts: list[Outcome]) -> list[str]:
    out = [f"{m.name}: {m.seconds:.1f} s of motion, and the light goes {len(cuts)} times"]
    for o in cuts:
        lean = "" if math.isnan(o.lean) else f", at a lean of {math.degrees(o.lean):.0f} degrees"
        out.append(f"{o.after:9.2f} s  {o.fault}{lean}")
    return out


def height_share(height: float = knocks.AT) -> float:
    """How much of a true lean an accelerometer at this height feels while the staff topples about its foot."""
    body = knocks.Body()
    return 1.0 - height * body.mass * body.cg / body.inertia

