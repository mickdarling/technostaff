"""Is the interlock in time when the mirror that steers a projector goes astray?

The interlock board of a steered projector runs the same program as the staff's, with one setting changed. It hears from
the computer where the glass may be, looks with two sensors of its own, and cuts the supply when the two disagree. Here
that program, compiled for this computer, looks after a simulated glass, and the glass misbehaves in every way that one
broken part can bring about. What comes out are the numbers that ``mapping.mirror_window.Watch`` needs: how much room to
leave round the planned angles, and how much further the light can get before it is off.

    python3 -m runtime mirror-watch

No steered mirror has been built. The glass is the one of docs/FOVEATED_PROJECTION.md, section 5.
"""
from __future__ import annotations

import math
import random
from collections.abc import Callable
from dataclasses import dataclass, field, replace

from hardware.electrical import power
from hardware.electrical.interlock_logic import MIRROR_FAULTS
from mapping.mirror_window import Pair, Promises, Watch, Window, window_for

from . import link
from .board import SHIVER, Board

DEGREE = math.radians(1.0)
JUMP = 0.020  # s for a turn of 5 degrees. Half of that is possible, and costs far more in darkness: see ``trade``
STRONGER = 1.5  # the drive's current limit has to keep a glass that runs away under this many times its usual push
WATCH = Watch(margin=2.5 * DEGREE, beyond=2.5 * DEGREE, ahead=0.008, lead=0.004)
ERROR = 0.5 * DEGREE  # what is left of a sensor's own error, up to 1.2 degrees by its data sheet, after a comparison
GONE = 1e-3 * math.ceil(power.MCU_TICK_MS + power.SWITCH_OFF_MS)  # s from both outputs off to no light
PICTURE = 1 / 60  # s
SWEEP_WIDE, SWEEP_TIME, SWEEP_HALF = 7.0 * DEGREE, 0.35, 1.8 * DEGREE  # before arming: for each axis, there and back


def push(jump: float = JUMP) -> float:
    """rad/s2 that turn the glass by 5 degrees in ``jump`` seconds, half pushing and half braking."""
    return 4.0 * 5.0 * DEGREE / jump**2


def bang(turn: float, push: float, t: float) -> float:
    """Where a glass is ``t`` after it began to turn by ``turn``: pushed half the way and braked the other half."""
    half = math.sqrt(abs(turn) / push)
    if t <= 0.0:
        return 0.0
    if t >= 2.0 * half:
        return turn
    part = 0.5 * push * t * t if t < half else abs(turn) - 0.5 * push * (2.0 * half - t) ** 2
    return math.copysign(part, turn)


@dataclass
class Glances:
    """The plan: the glass jumps to a new place every third of a second or so, as eyes do."""

    seed: int
    begin: float
    reach: float = 5.0 * DEGREE  # the longest jump of an axis
    jump: float = JUMP
    jumps: list[tuple[float, Pair, Pair]] = field(default_factory=list)  # when, from where, by how much

    def __post_init__(self) -> None:
        rng, t, here = random.Random(self.seed), self.begin, (0.0, 0.0)
        for _ in range(40):
            t += rng.uniform(0.15, 0.45)
            goal = tuple(max(-20 * DEGREE, min(20 * DEGREE, h + rng.uniform(-self.reach, self.reach))) for h in here)
            self.jumps.append((t, here, (goal[0] - here[0], goal[1] - here[1])))
            here = goal[0], goal[1]

    def at(self, t: float) -> Pair:
        when, here, by = max((j for j in self.jumps if j[0] <= t), default=(0.0, (0.0, 0.0), (0.0, 0.0)))
        return here[0] + bang(by[0], push(self.jump), t - when), here[1] + bang(by[1], push(self.jump), t - when)

    def speed(self, t: float) -> Pair:
        a, b = self.at(t - 1e-5), self.at(t + 1e-5)
        return (b[0] - a[0]) / 2e-5, (b[1] - a[1]) / 2e-5


def sweep(t: float) -> Pair:
    """Before the laser starts, one axis after the other turns there and back in the dark."""
    def one(t: float) -> float:
        s = min(1.0, max(0.0, t / SWEEP_TIME))
        return 0.5 * SWEEP_WIDE * math.sin(2.0 * math.pi * s)

    return one(t), one(t - SWEEP_TIME)


Way = Callable[[Glances, float, random.Random], Callable[[float], Pair]]


def _runs_away(plan: Glances, since: float, rng: random.Random) -> Callable[[float], Pair]:
    here, speed = plan.at(since), plan.speed(since)
    way = [math.copysign(1.0, v) if v else rng.choice((-1.0, 1.0)) for v in speed]
    way[rng.randrange(2)] *= rng.choice((0.0, 1.0))
    if not any(way):
        way[0] = 1.0

    def at(t: float) -> Pair:
        d = max(0.0, t - since)
        a, b = (h + v * d + 0.5 * w * STRONGER * push(plan.jump) * d * d for h, v, w in zip(here, speed, way))
        return a, b

    return at


def _stuck(plan: Glances, since: float, rng: random.Random) -> Callable[[float], Pair]:
    here = plan.at(since)
    return lambda t: here


def _elsewhere(plan: Glances, since: float, rng: random.Random) -> Callable[[float], Pair]:
    by = rng.choice((-1, 1)) * rng.uniform(5.0, 20.0) * DEGREE

    def at(t: float) -> Pair:
        a, b = plan.at(t)
        return a + bang(by, push(plan.jump), t - since), b

    return at


def _slips(plan: Glances, since: float, rng: random.Random) -> Callable[[float], Pair]:
    here = plan.at(since)

    def at(t: float) -> Pair:
        a, b = plan.at(t)
        return here[0] + 0.4 * (a - here[0]), here[1] + 0.4 * (b - here[1])

    return at


def _drifts(plan: Glances, since: float, rng: random.Random) -> Callable[[float], Pair]:
    rate = rng.choice((-1, 1)) * rng.uniform(5.0, 60.0) * DEGREE

    def at(t: float) -> Pair:
        a, b = plan.at(t)
        return a, b + rate * (t - since)

    return at


# The faults of hardware/electrical/interlock_logic.py: what the glass does instead of the plan, or what else breaks.
WAYS: dict[str, Way] = {"runs away": _runs_away, "sticks": _stuck, "goes to the wrong place": _elsewhere,
                        "slips on its shaft": _slips, "is measured wrongly by its drive": _drifts}
BREAKS = {"own sensors silent": "mirror sensors silent", "one own sensor in error": "one mirror sensor in error",
          "own sensors repeat themselves": "mirror message repeated", "own sensors frozen": "mirror sensors frozen"}


@dataclass(frozen=True)
class Outcome:
    named: str  # the fault, or "" if the light stayed on
    after: float  # s from the breakage to no light
    left: float  # s from the glass leaving the window of a picture in the light to no light; 0 if it never left
    beyond: float  # rad: how far outside it was at worst before the light went; below zero if it stayed inside


class Bench:
    """A steered projector with its interlock board, a computer that answers it, and a glass that can be broken."""

    def __init__(self, seed: int = 1, watch: Watch = WATCH, reach: float = 5.0 * DEGREE,
                 jump: float = JUMP) -> None:
        self.rng = random.Random(seed)
        self.watch, self.reach, self.jump = watch, reach, jump
        self.phase = self.rng.uniform(0.0, 2.0 * math.pi), self.rng.uniform(0.0, 2.0 * math.pi)
        self.board = Board(seed=seed, glass=self.sensed)
        self.board.projector.boot_ms = 60
        self.plan: Glances | None = None
        self.way: Callable[[float], Pair] | None = None
        self.since = math.inf
        self.swept = -1.0
        self.window: Window | None = None
        self.promises = Promises(watch)
        self.sweeps = True
        self._next = 0.0
        self._lit: list[tuple[float, float, Window]] = []
        self.board.key = "run"
        self.tick(800)

    @property
    def now(self) -> float:
        return self.board.now / 1000

    def planned(self, t: float) -> Pair:
        if self.plan is not None:
            return self.plan.at(t)
        return sweep(t - self.swept) if self.swept >= 0.0 else (0.0, 0.0)

    def truth(self, t: float) -> Pair:
        return self.way(t) if self.way is not None and t >= self.since else self.planned(t)

    def sensed(self, t: float) -> Pair:
        """What a sensor that nothing is wrong with makes of it, apart from its noise."""
        a, b = (v + ERROR * math.sin(2.0 * v + p) for v, p in zip(self.truth(t), self.phase))
        return a, b

    def _pictures(self) -> None:
        """One picture early, as the projector needs it, with the window its mask was made for."""
        while self._next < self.now + 3 * PICTURE:
            first, last = self._next, self._next + PICTURE
            window = window_for(self.planned, first, last, self.watch)
            self.promises.show(first, last, window)
            self._lit = [*self._lit[-7:], (first, last, window)]
            self._next = last

    def outside(self, t: float) -> float:
        """How far the glass is outside the window of the picture that is in the light, rad."""
        turn = self.truth(t)
        return max((w.outside(turn) for first, last, w in self._lit if first <= t <= last), default=-math.inf)

    def _beat(self) -> None:
        s = self.board.status
        if s is None:
            return
        if self.sweeps and s.outs["waiting"] and self.swept < 0.0:
            self.swept = self.now + 0.02
        if self.plan is None:
            at = self.planned(self.now + 0.003)  # half way through the time for which this counts
            self.window = Window(at, (SWEEP_HALF, SWEEP_HALF))
        else:
            self._pictures()
            self.window = self.promises.at(self.now)
        self.board.to_board += link.heartbeat(self.board.now, s.challenge, self.board.now // 16, 0.03,
                                              dark=self.window is None,
                                              window=self.window or Window((0.0, 0.0), (0.0, 0.0)))
        self.board.projector.lit = s.outs["light_ok"]

    def tick(self, ms: int = 1) -> None:
        for _ in range(ms):
            if self.board.now % 5 == 0:
                self._beat()
            self.board.tick()

    def until(self, test: Callable[[Board], bool], most: int) -> int | None:
        for n in range(most):
            if test(self.board):
                return n
            self.tick()
        return None

    def lit(self) -> Bench:
        """Arm it, and begin to look around."""
        self.board.key = "arm"
        if self.until(lambda b: b.program.state == "lit", 6000) is None:
            raise RuntimeError(f"no light: {self.board.program.state}, {self.board.program.fault}, "
                               f"waits for {self.board.program.hold}")
        self._next = self.now
        self.plan = Glances(self.rng.randrange(10**6), self.now + 0.1, self.reach, self.jump)
        self.tick(100)
        return self

    def fail(self, name: str, most: int = 1500) -> Outcome:
        """Break one thing at a moment of its own, and wait for the dark."""
        assert self.plan is not None
        self.tick(self.rng.randrange(20, 400))
        self.since = self.now + self.rng.random() / 1000
        if self.rng.random() < 0.5:  # half of the time in the middle of a jump, where the glass is fastest
            jump = min(j for j in self.plan.jumps if j[0] > self.now)
            self.tick(round(1000 * (jump[0] - self.now)))
            self.since = self.now + self.rng.uniform(0.0, self.jump)
        if name in WAYS:
            self.way = WAYS[name](self.plan, self.since, self.rng)
        else:
            self.board.break_part(BREAKS[name])
        if self.until(lambda b: not (b.program.out.solid and b.program.out.pump), most) is None:
            return Outcome("", math.inf, 0.0, -math.inf)
        off = self.now + GONE
        self.tick(3)
        times = [self.since + k * 1e-4 for k in range(1 + round((off - self.since) * 1e4))] + [off]
        out = [(t, self.outside(t)) for t in times if t > off - 7 * PICTURE]
        left = min((t for t, o in out if o > 0.0), default=off)
        return Outcome(self.board.program.fault, off - self.since, off - left, max(o for _, o in out))


@dataclass(frozen=True)
class Verdict:
    name: str
    tried: int
    named: tuple[str, ...]
    slowest: float  # s from leaving the window to no light
    furthest: float  # rad beyond the window


def verdict(name: str, tries: int = 40, seed: int = 1, watch: Watch = WATCH, jump: float = JUMP) -> Verdict:
    seen = [Bench(1000 * seed + k, watch, jump=jump).lit().fail(name) for k in range(tries)]
    return Verdict(name, tries, tuple(sorted({o.named for o in seen})), max(o.left for o in seen),
                   max(o.beyond for o in seen))


def margin(jump: float = JUMP) -> float:
    """rad round the plan that a sound mirror needs: the sensor's own error, its noise, and what looking ahead along a
    straight line makes of hard braking."""
    lead, base = WATCH.lead, 0.002  # s; the board takes the speed from two readings 2 ms apart
    share = lead / base
    return ERROR + 5.5 * SHIVER * math.hypot(1.0 + share, share) + 0.5 * push(jump) * lead * (lead + base)


def quiet(seconds: float, seed: int = 1, watch: Watch = WATCH, jump: float = JUMP) -> str:
    """Nothing is broken. Returns the fault that cut the light all the same, or "" if none did."""
    bench = Bench(seed, watch, jump=jump).lit()
    end = bench.now + seconds
    while bench.now < end:
        bench.tick(100)
        assert bench.plan is not None
        if bench.plan.jumps[-1][0] < bench.now - 0.1:
            here = bench.plan.at(math.inf)
            bench.plan = Glances(seed + bench.board.now, bench.now + 0.2, bench.reach, bench.jump)
            bench.plan.jumps = [(0.0, here, (0.0, 0.0)), *((t, (a[0] + here[0], a[1] + here[1]), by)
                                                           for t, a, by in bench.plan.jumps)]
        if bench.board.program.fault != "NONE":
            return bench.board.program.fault
    return ""


def darkness(jump: float = JUMP, tries: int = 12, seed: int = 3) -> tuple[float, float]:
    """What a mirror that turns by 5 degrees in ``jump`` costs, in rad of glass: the margin round its plan, and how far
    beyond it the glass can get. All of it has to be dark round every eye, and light turns twice as far as glass."""
    watch = replace(WATCH, margin=margin(jump))
    worst = ("runs away", "goes to the wrong place")
    return watch.margin, max(verdict(n, tries, seed, watch, jump).furthest for n in worst)


def around_an_eye(half: float, beyond: float) -> float:
    """rad of light that have to stay free between an eye and the picture, for a glass that stands still."""
    return 2.0 * math.sqrt(2.0) * (half + beyond)


def report(tries: int = 10) -> list[str]:
    out = [f"{'One thing breaks':<36}{'named by the board':<26}{'light off after leaving':>24}{'got beyond':>12}"]
    for name in MIRROR_FAULTS:
        v = verdict(name, tries)
        beyond = f"{v.furthest / DEGREE:.1f} deg" if v.furthest > 0.0 else "inside"
        out.append(f"{name:<36}{', '.join(v.named):<26}{1000 * v.slowest:>21.1f} ms{beyond:>12}")
    out += ["", f"Allowed for: {WATCH.beyond / DEGREE:.1f} degrees of glass beyond a window that leaves "
            f"{WATCH.margin / DEGREE:.1f} round the plan.",
            f"So the sharp picture goes black while an eye is within "
            f"{math.degrees(around_an_eye(WATCH.margin, WATCH.beyond)):.0f} degrees of its light, or of its way."]
    return out
