"""What the C and Python programs answer, written down for the Rust crates to agree with.

    python3 rust/golden.py            # are the files in rust/golden/ still what the programs say?
    python3 rust/golden.py --write    # write them again, after one of the programs has changed

Numbers go in, numbers come out, and no rule is written down here. So a mistake in Rust cannot hide in a second copy of
the same mistake. The interlock's part is a small staff round the board's own C code, one millisecond at a time.
"""
from __future__ import annotations

import argparse
import copy
import ctypes as ct
import json
import math
import random
import struct
import sys
import zlib
from collections.abc import Iterator
from pathlib import Path
from types import SimpleNamespace

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from runtime import firmware, heartbeat, link  # noqa: E402
from runtime.system import Runtime  # noqa: E402
from runtime.thermal_power import LIMITS, PowerManager  # noqa: E402

FOLDER = Path(__file__).resolve().parent / "golden"


# --- the interlock ----------------------------------------------------------------------------------------------------

def _names(kind: type[ct.Structure]) -> Iterator[tuple[str, bool]]:
    """Every 32-bit word of a C structure: its name, and whether it has a sign."""
    for name, of in kind._fields_:  # type: ignore[misc]
        if isinstance(of, type) and issubclass(of, ct.Array):
            for k in range(of._length_):
                if issubclass(of._type_, ct.Structure):
                    yield from ((f"{name}{k}_{n}", s) for n, s in _names(of._type_))
                else:
                    yield f"{name}{k}", of._type_ is ct.c_int32
        else:
            yield name, of is ct.c_int32


WORDS = [n for n, _ in _names(firmware.Inputs)]
SIGNED = [s for _, s in _names(firmware.Inputs)]
AT = {name: k for k, name in enumerate(WORDS)}
ONCE = [AT[n] for n in ("motion_new", "power_new", "beat_new", "node_new", "mirror_new")]  # true for one step only
COUNT = 1 / 0.0175  # of the gyroscope, in one degree a second


class Staff:
    """A healthy staff round the board's logic. What is set here stays until it is set again.

    ``log`` has every input and output that differs from the step before."""

    def __init__(self, cut: bool = True, seed: int = 4711, start: int = 2 ** 32 - 700, **settings: int) -> None:
        self.lock = firmware.Interlock(seed, cut, **settings)
        self.head = {"seed": seed, "cut": cut, "settings": settings}
        self.now, self.t = start, 0
        self.key = "off"
        self.rate = self.lean = 0.0  # degrees a second and degrees
        self.push = (0.0, 0.0, 0.0)  # g
        self.quiet: set[str] = set()
        self.frozen = self.wrong = False
        self.mask_stops = False
        self.flags = 0
        self.mm = 2500
        self.hop = 1
        self.patch: dict[str, int] = {}
        self.relay = self.scanning = self.mask = self.mask_at = 0
        self.relay_sticks = self.switch_sticks = self.relay_dead = False
        self.steered = bool(settings.get("mirror_axes"))
        self.window = (0, 300)
        self.glass = [0, 0]
        self.beyond = 0
        self.begin()

    def begin(self) -> None:
        self.steps = 0
        self.ins: list[int] = []  # steps since the change before, which word, its new value
        self.outs: list[int] = []
        self.last_in = self.last_out = 0
        self.was_in = getattr(self, "was_in", [0] * len(WORDS))
        self.was_out = getattr(self, "was_out", [0] * 11)

    def fork(self) -> Staff:
        """Another staff in the same state."""
        twin = copy.copy(self)
        lock = twin.lock = copy.copy(self.lock)
        lock.memory = type(self.lock.memory).from_buffer_copy(self.lock.memory)
        lock.inputs, lock.out = firmware.Inputs(), firmware.Outputs.from_buffer_copy(self.lock.out)
        twin.quiet, twin.patch, twin.glass = set(self.quiet), dict(self.patch), list(self.glass)
        twin.was_in, twin.was_out = list(self.was_in), list(self.was_out)
        twin.begin()
        return twin

    def words(self) -> list[int]:
        """The next step's input."""
        out, t, w = self.lock.out, self.t, dict(zip(WORDS, self.was_in))
        for k in ONCE:
            w[WORDS[k]] = 0
        pulled = out.pump and not self.relay_dead
        self.relay = min(30, self.relay + 1) if pulled else max(0, self.relay - 1)
        closed = self.relay > 10 or self.relay_sticks
        armed = self.key == "arm"
        switched = (out.solid and armed) or self.switch_sticks
        lit = switched and closed
        self.scanning = self.scanning + 1 if lit and out.light_ok else 0
        w |= {"now_ms": self.now & 0xffffffff, "key_run": self.key != "off", "key_arm": armed, "stop1_ok": armed,
              "stop2_ok": armed, "cover_ok": 1, "filter_ok": 1, "relay_nc": not closed, "battery_dc": 250,
              "head_dc": 310, "beat_window": self.steered}
        for k in (0, 1):
            on = self.scanning > 40
            w |= {f"light{k}_edges": 45 * on, f"light{k}_gap_us": 3200 if on else 100_000, f"light{k}_high_us": 0}
        self.lean += self.rate / 1000
        if t % 5 == 0 and "motion" not in self.quiet:
            shake = 0 if self.frozen else t // 5 % 7
            up = (0.0, math.sin(math.radians(self.lean)), math.cos(math.radians(self.lean)))
            w |= {"motion_new": 1, "gx": round(self.rate * COUNT) + 40 - shake, "gy": 30, "gz": -25}
            w |= {n: round(4096 * (u + p)) + shake for n, u, p in zip(("ax", "ay", "az"), up, self.push)}
        if t % 10 == 3 and "power" not in self.quiet:
            w |= {"power_new": 1, "pack_mv": 15_000, "switch_mv": 15_000 * switched, "laser_mv": 15_000 * lit,
                  "laser_ma": 420 * lit, "pack_ma": 1800}
        if t % 16 == 0 and not self.mask_stops:
            self.mask, self.mask_at = self.mask + 1, t
        if t % 5 == 2 and "beat" not in self.quiet:
            w |= {"beat_new": 1, "beat_answer": firmware.answer(out.challenge ^ self.wrong, self.mask & 0xffff),
                  "mask_seq": self.mask & 0xffff, "mask_age_ms": 30 + t - self.mask_at, "beat_flags": self.flags}
            if self.steered:
                w |= {f"window_at{k}": self.window[0] & 0xffff for k in (0, 1)}
                w |= {f"window_half{k}": self.window[1] for k in (0, 1)}
        if t % 50 == 7 and "node" not in self.quiet:
            w |= {"node_new": 1, "node_mm": self.mm}
        if self.steered and t % 2 == 0 and "mirror" not in self.quiet:
            swings = self.window[1] in (300, 450)
            swing = abs(t % 1200 - 600) * 3 if swings else self.window[0]
            if swings:
                self.window = (swing, self.window[1])
            if not self.frozen:
                self.glass = [swing + self.beyond + t % 7, swing + t % 5]
            w |= {"mirror_new": 1, "mirror_good": 3, "mirror_count": t & 0xff}
            w |= {f"mirror_turn{k}": a & 0xffff for k, a in enumerate(self.glass)}
        w |= self.patch
        return [int(w[n]) for n in WORDS]

    def tick(self, n: int = 1) -> Staff:
        for _ in range(n):
            words = self.words()
            self.step(words)
            self.now, self.t = self.now + self.hop, self.t + self.hop
            self.hop = 1
        return self

    def step(self, words: list[int]) -> None:
        """Gives the board one input, and writes down what changed."""
        raw = struct.pack(f"<{len(words)}I", *(v & 0xffffffff for v in words))
        ct.memmove(ct.byref(self.lock.inputs), raw, len(raw))
        out = self.lock.step()
        expected = list(self.was_in)
        expected[0] = self.was_in[0] + 1 & 0xffffffff
        for k in ONCE:
            expected[k] = 0
        for k, v in enumerate(words):
            if v != expected[k]:
                self.ins += [self.steps - self.last_in, k, v]
                self.last_in = self.steps
        now = [getattr(out, name) for name, _ in out._fields_]
        for k, v in enumerate(now):
            if v != self.was_out[k]:
                self.outs += [self.steps - self.last_out, k, v]
                self.last_out = self.steps
        self.was_in, self.was_out = words, now
        self.steps += 1

    def until(self, state: str, most: int = 3000) -> Staff:
        for _ in range(most):
            if self.lock.state == state:
                return self
            self.tick()
        raise AssertionError(f"still {self.lock.state}, {self.lock.fault}, {self.lock.hold}")

    def run(self, name: str, after: str = "") -> dict:
        head = {"after": after} if after else self.head
        return {"name": name, **head, "ends": f"{self.lock.state} {self.lock.fault}", "steps": self.steps,
                "in": self.ins, "out": self.outs}


def _cut(ms: int, **changes: object):
    """Something happens to a lit staff, and is as it was ``ms`` later. Then somebody turns the key back."""
    def go(s: Staff) -> None:
        before = {k: copy.copy(getattr(s, k)) for k in changes}
        for k, v in changes.items():
            setattr(s, k, v)
        s.tick(ms)
        for k, v in before.items():
            setattr(s, k, v)
        s.tick(30)
        s.key = "run"
        s.tick(260)
    return go


def _only(ms: int, **changes: object):
    """The same, and it ends there."""
    def go(s: Staff) -> None:
        for k, v in changes.items():
            setattr(s, k, v)
        s.tick(ms)
    return go


def _comes_back(**changes: object):
    """The picture goes dark and returns by itself."""
    def go(s: Staff) -> None:
        before = {k: getattr(s, k) for k in changes}
        for k, v in changes.items():
            setattr(s, k, v)
        s.tick(300)
        for k, v in before.items():
            setattr(s, k, v)
        s.until("lit")
        s.tick(20)
    return go


def _shuts_down(s: Staff) -> None:
    s.key = "off"
    s.tick(20)
    s.flags = firmware.BEAT_HALTED
    s.tick(10)
    s.quiet = {"beat"}
    s.tick(2050)


def _linux_says_nothing(s: Staff) -> None:
    s.key = "off"
    s.quiet = {"motion", "power", "node"}
    s.tick(3050)


def _keeps_light(s: Staff) -> None:
    """A knock of half a g for 40 ms, and a slow lean to ten degrees: neither is a fall."""
    s.push = (0.5, 0.0, 0.0)
    s.tick(40)
    s.push = (0.0, 0.0, 0.0)
    s.rate = 20.0
    s.tick(500)
    s.rate = 0.0
    s.tick(200)


def _goes_on(edges: int):
    """Ordered dark, and there is still light."""
    def go(s: Staff) -> None:
        s.flags = firmware.BEAT_DARK
        s.patch = {f"light{k}_{n}": v for k in (0, 1) for n, v in (("edges", edges), ("gap_us", 3200))}
        s.tick(110)
    return go


LIT = {
    "cover opens": _cut(40, patch={"cover_ok": 0}),
    "filter is gone": _cut(40, patch={"filter_ok": 0}),
    "one bad reading of the cover": _only(1, patch={"cover_ok": 0}),
    "stop button": _cut(40, patch={"stop1_ok": 0, "stop2_ok": 0}),
    "stop contacts disagree": _cut(40, patch={"stop1_ok": 0}),
    "key back to run": _only(300, key="run"),
    "key off, Linux finishes": _shuts_down,
    "key off, Linux says nothing": _linux_says_nothing,
    "computer silent": _cut(30, quiet={"beat"}),
    "computer answers wrongly": _cut(40, wrong=True),
    "mask stops": _only(1100, mask_stops=True),
    "asked to be dark": _comes_back(flags=firmware.BEAT_DARK),
    "somebody near": _comes_back(mm=350),
    "somebody exactly as near as allowed": _only(60, mm=600),
    "distances stop": _only(2100, quiet={"node"}),
    "falls over": _only(250, rate=90.0),
    "falls freely": _cut(70, push=(0.0, 0.0, -0.95)),
    "upside down": _only(260, patch={"az": -4096}),
    "keeps its light": _keeps_light,
    "motion sensor silent": _only(130, quiet={"motion"}),
    "motion sensor frozen": _only(130, frozen=True),
    "power monitor silent": _only(130, quiet={"power"}),
    "draws too much": _only(50, patch={"laser_ma": 1400}),
    "too hot": _only(1030, patch={"head_dc": 640}),
    "thermistor broken": _only(1030, patch={"battery_dc": firmware.TEMP_BAD}),
    "battery empty": _only(2040, patch={"pack_mv": 11_450}),
    "scan stops": _only(20, patch={"light0_gap_us": 5200, "light0_edges": 0}),
    "scan too slow": _only(40, patch={"light1_edges": 20, "light1_gap_us": 400}),
    "beam stands still": _only(20, patch={"light0_high_us": 350}),
    "not dark when ordered": _goes_on(45),
    "a little light when ordered dark": _goes_on(1),
    "main loop late": _only(5, hop=9),
    "relay sticks": _only(220, relay_sticks=True, patch={"cover_ok": 0}),
    "switch sticks": _only(220, switch_sticks=True, patch={"cover_ok": 0}),
    "both stick": _only(260, relay_sticks=True, switch_sticks=True, patch={"cover_ok": 0}),
}


def _arms(ms: int, **changes: object):
    def go(s: Staff) -> None:
        for k, v in changes.items():
            setattr(s, k, v)
        s.key = "arm"
        s.tick(ms)
    return go


def _not_blocked(s: Staff) -> None:
    """The cover is off, and the switch closes all the same."""
    s.patch = {"cover_ok": 0, "switch_mv": 0}
    s.key = "arm"
    s.until("proof").tick(5)
    s.patch["switch_mv"] = 15_000
    s.tick(60)


def _allows(half: int):
    def go(s: Staff) -> None:
        s.window = (s.window[0], half)
        s.tick(40)
    return go


def _mirror_leaves(s: Staff) -> None:
    """The glass turns steadily. The light has to go before it gets to the edge."""
    at = s.window[0]
    s.window = (at, 600)
    s.tick(20)
    for k in range(30):
        s.patch = {"mirror_turn0": at + 30 * k, "mirror_turn1": at}
        s.tick()


def _mirror_freezes(s: Staff) -> None:
    at = s.window[0]
    s.window = (at, 4000)
    s.tick(30)
    s.patch = {"mirror_turn0": at, "mirror_turn1": at}
    s.tick(520)


def _steps_back(s: Staff) -> None:
    s.mm = 400
    s.key = "arm"
    s.tick(300)
    s.mm = 2500
    s.until("lit")


READY = {
    "whoever arms steps back": _steps_back,
    "relay does not pull in": _arms(400, relay_dead=True),
    "switch stuck while arming": _arms(450, switch_sticks=True),
    "relay stuck while arming": _arms(450, relay_sticks=True),
    "supply does not come up": _arms(400, patch={"switch_mv": 0, "laser_mv": 0}),
    "never scans": _arms(1500, patch={"light0_edges": 0}),
    "gate proved by the cover": _arms(150, patch={"cover_ok": 0, "switch_mv": 0}),
    "gate does not block": _not_blocked,
    "gate proved by the stop button": _arms(150, patch={"stop1_ok": 0, "stop2_ok": 0, "switch_mv": 0}),
}

STEERED = {
    "mirror outside its window": _only(20, beyond=900),
    "mirror on its way out": _mirror_leaves,
    "mirror's sensors silent": _only(20, quiet={"mirror"}),
    "mirror's sensors frozen": _mirror_freezes,
    "window too wide": _allows(6000),
    "any angle allowed": _allows(32767),
}


def balance() -> list[list[int]]:
    """Readings of the motion sensor, and which way the board then thinks is up: ms since the last, six numbers, three
    numbers. The board keeps that to itself, so its memory is searched for what the first reading has to give."""
    rng, lock, rows, now = random.Random(8), firmware.Interlock(), [], 1000
    force, turning = [123, -2345, 3456], [40, 30, -25]
    at, size = -1, 4096
    for k in range(900):
        ms = 5 if k % 150 else rng.choice((1, 20, 99, 100, 101, 400))
        now += ms
        names = dict(zip(("ax", "ay", "az", "gx", "gy", "gz"), force + turning))
        for name, v in (names | {"now_ms": now, "motion_new": 1}).items():
            setattr(lock.inputs, name, v)
        lock.step()
        memory = bytes(lock.memory)
        if at < 0:
            at = memory.index(struct.pack("<6i", *(4096 * f for f in force), 0, 0, 0))
        rows.append([ms, *force, *turning, *struct.unpack_from("<3i", memory, at)])
        if k % 40 == 0:
            size = rng.choice((1000, 1500, 2100, 4096, 4096, 4096, 4096, 6000, 6300, 40_000))
        way = [math.sin(k / 90), math.sin(k / 70), math.cos(k / 90)]
        force = [round(size * w) + rng.randrange(-20, 20) for w in way]
        turning = [round(3000 * math.sin(k / 50 + j)) + rng.randrange(-20, 20) for j in range(3)]
        if k % 300 > 280:
            turning[k % 3] = rng.choice((-40_000, 40_000))
    return rows


def interlock() -> dict:
    runs = []

    def branch(stem: Staff, name: str, twigs: dict) -> None:
        runs.append(stem.run(name))
        for twig, go in twigs.items():
            s = stem.fork()
            go(s)
            runs.append(s.run(twig, name))

    ready = Staff(boot_ms=1000, halt_ms=2000)
    ready.key = "run"
    branch(ready.tick(620), "ready", READY)
    lit = Staff(halt_ms=3000)
    lit.key = "run"
    lit.tick(420)
    lit.key = "arm"
    branch(lit.until("lit").tick(40), "lit", LIT)
    steered = Staff(mirror_axes=2, start=5)
    steered.key = "run"
    steered.tick(420)
    steered.key = "arm"
    branch(steered.until("lit").tick(40), "lit, with a steered mirror", STEERED)
    loose = Staff(mirror_axes=2)
    loose.window, loose.key = (0, 450), "run"
    loose.tick(420)
    loose.key = "arm"
    runs.append(loose.tick(steered.t - 420).run("a window too wide to prove that the glass turns"))
    for name, made, key in (("settings outside their limits", Staff(heartbeat_ms=99), "run"),
                            ("only reset", Staff(cut=False, seed=0), "run"), ("key never turned", Staff(), "off")):
        made.key = key
        runs.append(made.tick(260).run(name))
    lib = firmware.library()
    return {
        "words": WORDS,
        "states": firmware.states(), "holds": firmware.holds(),
        "faults": [[name, f["limit_ms"], lib.ilk_fault_release(k), f["text"]]
                   for k, (name, f) in enumerate(firmware.faults().items())],
        "settings": [[n, s["least"], s["usual"], s["most"], s["text"]] for n, s in firmware.settings().items()],
        "answers": [[c, m, firmware.answer(c, m)] for c, m in
                    [(0, 0), (65535, 65535), *((7919 * k & 0xffff, 104729 * k & 0xffff) for k in range(1, 60))]],
        "balance": balance(),
        "runs": runs,
    }


SWITCHES = ("frozen", "wrong", "mask_stops", "relay_sticks", "switch_sticks", "relay_dead")


def wild(seed: int, steps: int) -> Iterator[tuple[list[int], list[int]]]:
    """A staff to which anything may happen at any time: inputs and outputs of every step."""
    rng = random.Random(seed)
    s = Staff(cut=seed % 2 == 0, seed=rng.randrange(65536), start=rng.randrange(2 ** 32), halt_ms=2000, boot_ms=1000,
              arm_wait_ms=3000, hold_max_ms=1000, mirror_axes=seed % 3)
    yield [s.head["seed"], s.head["cut"], 2000, 1000, 3000, 1000, seed % 3], []
    s.key, left = "run", 0
    for n in range(steps):
        if left:
            left -= 1
            if not left:  # everything is well again
                s.patch, s.quiet, s.push = {}, set(), (0.0, 0.0, 0.0)
                s.flags, s.mm, s.rate, s.lean, s.beyond = 0, 2500, 0.0, 0.0, 0
                s.frozen = s.wrong = s.mask_stops = s.relay_sticks = s.switch_sticks = s.relay_dead = False
        elif rng.random() < 0.002:
            left = rng.choice((1, 2, 30, 200, 1200))
            what = rng.randrange(9)
            if what < 3:
                s.patch = {rng.choice(WORDS[1:]): rng.choice((0, 1, rng.randrange(20_000), rng.randrange(2 ** 31)))}
            elif what == 3:
                s.quiet = {rng.choice(("motion", "power", "beat", "node", "mirror"))}
            elif what == 4:
                s.rate, s.push = rng.uniform(-150, 150), (rng.uniform(-1, 1), 0.0, rng.uniform(-1, 1))
            elif what == 5:
                s.flags, s.mm, s.beyond = rng.randrange(3), rng.choice((300, 2500)), rng.choice((0, 2000))
            elif what == 6:
                setattr(s, rng.choice(SWITCHES), True)
            elif what == 7:
                s.hop = rng.randrange(1, 40)
            else:
                s.key = rng.choice(("off", "run"))
        if not left and n % 1600 in (0, 250):
            s.key = "run" if n % 1600 == 0 else "arm"
        s.tick()
        yield s.was_in, s.was_out


# --- the serial line --------------------------------------------------------------------------------------------------

def _hex(data: bytes) -> str:
    return bytes(data).hex()


def lines() -> dict:
    rng = random.Random(22)
    frames = [[kind, _hex(body), _hex(link.frame(kind, body))] for kind, body in
              ((k, rng.randbytes(n)) for k, n in ((0x10, 8), (0x10, 16), (0x20, 32), (0x30, 4), (0x00, 0), (0xa5, 32)))]
    streams = []
    for k in range(40):
        good = [link.frame(rng.randrange(256), rng.randbytes(rng.randrange(33))) for _ in range(4)]
        if k % 2:  # a byte is lost, changed or added somewhere
            bad = bytearray(good[1])
            at = rng.randrange(len(bad))
            bad[at:at + rng.randrange(2)] = rng.choice((b"", b"\xa5", b"\xa5\x10\x05"))
            good[1] = bytes(bad)
        data = b"".join([rng.randbytes(rng.randrange(5)), *good, link.frame(1, b"end"), bytes(40)])
        reader = link.Reader()
        found = reader.feed(data)
        streams.append([_hex(data), [[kind, _hex(body)] for kind, body in found], reader.bad])
    states, faults, holds = len(firmware.states()), len(firmware.faults()), len(firmware.holds())
    statuses = []
    for _ in range(40):
        head = [rng.randrange(65536), rng.randrange(states), rng.randrange(faults), rng.randrange(holds),
                rng.randrange(256), rng.randrange(32), rng.randrange(4), rng.randrange(256), rng.randrange(7)]
        tail = [rng.randrange(65536), rng.randrange(-32768, 32768), rng.randrange(65536), rng.randrange(65536),
                rng.randrange(-32768, 32768), rng.choice((-32768, rng.randrange(-400, 900))),
                rng.choice((-32768, rng.randrange(-400, 900))), *(rng.randrange(65536) for _ in range(4))]
        raw = struct.pack("<H8B H h H H h h h H H H H", *head, *tail)
        s = link.read_status(raw)
        statuses.append([_hex(raw), {
            "challenge": s.challenge, "state": s.state, "fault": s.fault, "hold": s.hold,
            "pins": [s.pins["key_run"], s.pins["key_arm"], s.pins["docked"]],
            "outs": [s.outs[n] for n in link.OUTS], "proved": [s.proved_cover, s.proved_stop],
            "numbers": [s.relay_release_ms, s.arming_step, round(1000 * s.pack_v), round(1000 * s.pack_a),
                        round(1000 * s.switch_v), round(1000 * s.laser_v), round(1000 * s.laser_a),
                        round(1000 * s.dock_v), round(1000 * s.nearest_m), *s.scan_counts],
            "degrees": [None if t is None else round(10 * t) for t in (s.battery_c, s.head_c)]}])
    return {"frames": frames, "streams": streams, "statuses": statuses, "beats": _beats(rng)}


def _beats(rng: random.Random) -> list:
    """The small C program's answers to the board."""
    lib = ct.CDLL(str(firmware.build(heartbeat.SOURCE, heartbeat.LOGIC, name="heartbeat")))
    lib.hb_answer.argtypes = [ct.c_char_p, ct.c_char_p, ct.c_uint8, ct.c_uint64, ct.c_char_p]
    out = []
    for k in range(40):
        now = rng.randrange(10 ** 9, 10 ** 12)
        captured = (0, now + 5, now - rng.randrange(200_000), now - 10 ** 8)[k % 4]
        written = now - rng.choice((0, 16_000, 49_999, 50_000, 10 ** 7)) if k % 9 else now + 3
        flags, mask, challenge, number = k % 4, rng.randrange(2 ** 32), rng.randrange(65536), rng.randrange(256)
        window = [rng.randrange(65536), rng.randrange(32768), rng.randrange(65536), rng.randrange(32768)]
        aimed = k % 3 == 0
        body = heartbeat.ENGINE.pack(1, mask, flags, aimed, captured, written, *window, 0)
        frame = ct.create_string_buffer(64)
        length = lib.hb_answer(body + struct.pack("<I", zlib.crc32(body)), struct.pack("<H30x", challenge), number, now,
                               frame)
        out.append([mask, flags, captured, written, window if aimed else None, challenge, number, now,
                    _hex(frame.raw[:length])])
    return out


# --- heat, battery and dock -------------------------------------------------------------------------------------------

def power() -> dict:
    """Ten hours of a staff's life in two thousand looks, ten a second while something happens."""
    rng, manager, rows, now = random.Random(5), PowerManager(), [], 0.0
    parts = list(LIMITS)
    warm = {"computer": 55.0, "accelerator": 50.0, "spine": 38.0, "head": 30.0, "battery": 30.0}
    between = 0.5 * (LIMITS["computer"].easy + LIMITS["computer"].full) - warm["computer"]
    #        looks, seconds each, volts, amps, dock volts, lean, and which part is how much warmer
    phases = [(20, 0.1, 15.6, 2.5, 0.0, 3.0, {}), (20, 0.1, 15.6, 2.5, 0.0, 3.0, {"head": 5.0}),
              (30, 0.1, 15.5, 2.5, 0.0, 3.0, {"computer": 40.0}), (10, 0.1, 15.5, 2.5, 0.0, 3.0, {"computer": between}),
              (60, 1.0, 15.5, 2.5, 0.0, 3.0, {}),
              (3, 0.1, 15.5, 2.5, 19.0, 1.0, {}), (15, 0.1, 15.5, 2.5, 0.0, 1.0, {}),  # touched, and not set down
              (1, 0.1, 15.5, 2.5, 19.0, 1.0, {}), (5, 0.1, 15.5, 2.5, 0.0, 1.0, {}),
              (25, 0.1, 15.5, 2.5, 19.0, 1.0, {}),  # into the dock
              (40, 60.0, 16.4, -1.5, 19.0, 0.5, {}), (20, 60.0, 16.75, -0.1, 19.0, 0.5, {}),
              (5, 60.0, 16.2, 1.0, 19.0, 0.5, {}), (20, 0.1, 16.2, 2.5, 0.0, 9.0, {}),  # and out again
              (70, 0.1, 16.2, -1.5, 19.0, 4.0, {}), (20, 0.1, 16.2, 2.5, 0.0, 4.0, {}),  # a dock that stands askew
              (20, 0.1, 16.2, 2.5, 0.0, 3.0, {}), (80, 120.0, 14.6, 3.5, 0.0, 3.0, {}),
              (40, 120.0, 13.0, 3.5, 0.0, 3.0, {}), (20, 120.0, 11.9, 3.0, 0.0, 3.0, {}),
              (5, 0.1, 11.7, 3.0, 0.0, 3.0, {}), (30, 0.1, 12.6, -2.0, 19.0, 0.5, {}),
              (60, 1.0, 13.8, -2.0, 19.0, 0.5, {"battery": 20.0}), (70, 0.1, 14.5, -2.0, 19.0, 0.5, {"spine": None})]
    for looks, dt, volts, amps, dock, lean, hotter in phases:
        for _ in range(looks):
            now = round(now + dt, 3)
            celsius = {p: None if hotter.get(p, 0.0) is None else
                       round(warm[p] + (hotter.get(p) or 0.0) + rng.uniform(-1, 1), 1) for p in parts}
            v, a = round(volts + rng.uniform(-0.03, 0.03), 3), round(amps + rng.uniform(-0.05, 0.05), 3)
            o = manager.update(now, dt, celsius, v, a, dock, lean)
            rows.append([[now, dt, *(celsius[p] for p in parts), v, a, dock, lean],
                         [manager.gauge.share, manager.gauge.used_wh, o.brightness, o.detector_rate, o.fan],
                         manager.dock.state.value, o.laser, o.shut_down, list(o.reasons)])
    return {"parts": [[n, x.easy, x.full, x.stop] for n, x in LIMITS.items()], "rows": rows}


def permits() -> list:
    """Every combination of what may forbid light, and the main loop's word for it."""
    rows = []
    for k in range(48):
        halting, asked, hot, lost = (bool(k >> bit & 1) for bit in range(4))
        board = (None, False, True)[k >> 4]
        loop = SimpleNamespace(
            halting=halting, user_dark=asked, power=SimpleNamespace(orders=SimpleNamespace(laser=not hot, reasons=())),
            engine=SimpleNamespace(room=SimpleNamespace(surfaces=() if lost else ("wall",))))
        rows.append([halting, asked, not hot, not lost, board,
                     Runtime._want_dark(loop) or ("" if board else "interlock")])  # type: ignore[arg-type]
    return rows


def files() -> dict[str, str]:
    """Name of each file, and what has to be in it. One line for each run, so that a change can be read."""
    def text(what: dict) -> str:
        part = []
        for key, value in what.items():
            if isinstance(value, list) and value and isinstance(value[0], (list, dict)):
                rows = ",\n  ".join(json.dumps(v, ensure_ascii=False, separators=(",", ":")) for v in value)
                part.append(f'"{key}": [\n  {rows}\n]')
            else:
                part.append(f'"{key}": {json.dumps(value, ensure_ascii=False, separators=(",", ":"))}')
        return "{\n" + ",\n".join(part) + "\n}\n"

    return {"interlock.json": text(interlock()), "link.json": text(lines()),
            "power.json": text(power() | {"permits": permits()})}


def main(argv: list[str] | None = None) -> int:
    ask = argparse.ArgumentParser(description=(__doc__ or "").split("\n")[0])
    ask.add_argument("--write", action="store_true", help="write the files again")
    given, bad = ask.parse_args(argv), 0
    FOLDER.mkdir(exist_ok=True)
    for name, text in files().items():
        path = FOLDER / name
        if given.write:
            path.write_text(text, encoding="utf-8")
        elif not path.exists() or path.read_text(encoding="utf-8") != text:
            bad += 1
            print(f"{path.name} is out of date: python3 rust/golden.py --write")
    return int(bool(bad))


if __name__ == "__main__":
    raise SystemExit(main())
