"""Can the interlock tell a staff that is aimed from one that is falling?

The same bench as ``lean_watch``: the board's own program, compiled for this computer, has the light on and feels each
motion of ``sim/flashlight_grip.py``. This time the staff has a grip switch and a mirror that stands beside the beam,
and the program runs with ``aim_mode`` on. What comes out is how long the light lasted and how far the beam had moved.

    python3 -m runtime flashlight-watch

Nothing of this has been built: not the switch, not the sensors at the mirror's rest, and not the board that would read
them. See docs/AXIAL_FLASHLIGHT_MODE.md.
"""
from __future__ import annotations

import copy
import math
from dataclasses import dataclass

from hardware.electrical.interlock_logic import AIM_FAULTS
from sim import flashlight_grip as grip
from sim.flashlight_grip import HELD, OPEN, PLAYS, Hand, Play
from sim.knocks import DEG

from . import link
from .board import Board

LATE = 0.15  # s: with one thing wrong, the light has to be out so soon after the hand has opened
FAR = 45 * DEG  # with a stuck switch as well, before the staff has turned so far


@dataclass(frozen=True)
class Outcome:
    play: Play
    dark: float  # s from the beginning until no light leaves the projector; inf if it stayed
    off: float  # s until both outputs were off; inf if they stayed on
    why: str  # the fault, or the hold if there was none; "" if the light stayed
    turned: float  # rad between where it pointed at the beginning and when it was dark
    back: bool  # did the light come back by itself?

    @property
    def right(self) -> bool:
        if self.play.wanted == "lit":
            return math.isinf(self.dark) and math.isinf(self.off)
        if self.play.wanted == "black":
            return math.isfinite(self.dark) and math.isinf(self.off) and self.back
        return math.isfinite(self.dark) and math.isfinite(self.off) and self.turned <= FAR


class Bench:
    """A lit staff that shines straight out, with a computer that knows it."""

    def __init__(self, seed: int = 1, taped: bool = False) -> None:
        self.straight = True  # what the computer says its face masks are for
        self.board = Board(seed=seed)
        self.taped = taped
        self.hands(HELD if taped else OPEN)
        self.board.projector.boot_ms = 60
        self.board.key = "run"
        self.tick(7000)
        self.board.key = "arm"
        for _ in range(6000):
            if self.board.program.state == "lit":
                break
            self.tick()
        else:
            raise RuntimeError(f"no light: {self.board.program.state}, {self.board.program.fault}")
        self.tick(200)

    def hands(self, hand: Hand) -> None:
        self.board.hand = lambda ms: hand

    def tick(self, ms: int = 1) -> None:
        for _ in range(ms):
            b, s = self.board, self.board.status
            if s and b.now % 5 == 0:
                b.to_board += link.heartbeat(b.now, s.challenge, b.now // 16, 0.03, straight=self.straight)
            if s:
                b.projector.lit = s.outs["light_ok"]
            b.tick()

    @property
    def powered(self) -> bool:
        return bool(self.board.program.out.solid and self.board.program.out.pump)

    def level(self) -> Bench:
        """Somebody holds the switch, takes the staff out of its dock and lowers it until it is level."""
        self.hands(HELD)
        self.tick(500)
        start, down = self.board.now, grip.moved(0.0, grip.LEVEL, 2.0)
        self.board.moved = lambda ms: down((ms - start) / 1000)
        self.tick(3000)
        if self.board.program.state != "lit":
            raise RuntimeError(f"no light when level: {self.board.program.state}, {self.board.program.fault}")
        return self

    def play(self, p: Play) -> Outcome:
        start, first = self.board.now, p.at(0.0).lean
        self.board.moved = lambda ms: p.at((ms - start) / 1000)
        self.board.hand = lambda ms: p.hand((ms - start) / 1000)
        dark = off = math.inf
        why, turned, unlit, back = "", 0.0, 0, False
        for ms in range(round(1000 * p.seconds)):
            self.tick()
            if not self.powered and math.isinf(off):
                off, why = ms / 1000, self.board.program.fault
            unlit = 0 if self.board.light else unlit + 1
            if self.board.program.out.hold and not why:
                why = self.board.program.hold
            if unlit == 1 and math.isinf(dark):
                dark, turned = ms / 1000, abs(p.at(ms / 1000).lean - first)
            back = math.isfinite(dark) and self.board.light and self.powered
        return Outcome(p, dark, off, why if math.isfinite(dark) else "", turned, back)


def benches(seed: int = 1, starts: tuple[str, ...] = ("dock", "level", "taped")) -> dict[str, Bench]:
    out = {"dock": Bench(seed)}
    if "level" in starts:
        out["level"] = copy.deepcopy(out["dock"]).level()
    if "taped" in starts:
        out["taped"] = Bench(seed, taped=True)
    return out


def watch(plays: tuple[Play, ...] = PLAYS, seed: int = 1) -> list[Outcome]:
    """Each motion happens to its own copy of the same lit staff, a little later than the one before."""
    ready, out = benches(seed, tuple({p.start for p in plays})), []
    for p in plays:
        ready[p.start].tick(7)
        out.append(copy.deepcopy(ready[p.start]).play(p))
    return out


def breaks(name: str, bench: Bench) -> str:
    """Brings about one of ``AIM_FAULTS`` on a copy of a staff that is held level, and returns the fault it leads to."""
    fault, b = AIM_FAULTS[name], copy.deepcopy(bench)
    if fault.part:
        b.board.break_part(fault.part)
    if name == "the computer mixes up its masks":
        b.straight = False
    elif name in ("the mirror leaves its rest", "a resting sensor sticks"):
        b.hands(Hand((True, True), (False, False)))
    elif name == "a contact welds":
        b.hands(OPEN)
    elif name == "it is swung about":
        start, at = b.board.now, grip.swept(150 * DEG)
        b.board.moved = lambda ms: at((ms - start) / 1000)
    for _ in range(2600):
        b.tick()
        if not b.powered:
            return b.board.program.fault
    return ""


def report(outcomes: list[Outcome]) -> list[str]:
    """The table of firmware/interlock_mcu/README.md."""
    words = {"lit": "stays on", "black": "black, then back"}
    out = ["| The staff | | Light | Turned by then | Supply | Why |", "|---|---|---|---:|---|---|"]
    for o in outcomes:
        dark = f"gone after {o.dark:.2f} s" if math.isfinite(o.dark) else "stays on"
        if o.play.wanted == "black" and o.back:
            dark += ", then back"
        flag = "" if o.right else f" **wrong: {words.get(o.play.wanted, 'should go')}**"
        off = f"off after {o.off:.2f} s" if math.isfinite(o.off) else "stays on"
        turned = f"{math.degrees(o.turned):.0f}°" if math.isfinite(o.dark) else "–"
        why = f"`{o.why}`" if o.why else ""
        out.append(f"| {o.play.name} | {o.play.what} | {dark}{flag} | {turned} | {off} | {why} |")
    return out
