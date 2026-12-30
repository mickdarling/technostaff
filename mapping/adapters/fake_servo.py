"""Two servos that do not exist, on a serial line that does not exist either.

They understand the bytes of protocol 2.0, keep their table, obey their limits and move like a motor with a glass on
it. The driver cannot tell the difference, except that these never wear out.
"""

from __future__ import annotations

import math
from collections.abc import Callable, Sequence
from dataclasses import dataclass, field

from .dynamixel import (
    EVERYONE,
    HOLDING,
    PING,
    PUSH,
    READ,
    REBOOT,
    SPEED,
    STATUS,
    STEP,
    STEPS,
    SYNC_READ,
    SYNC_WRITE,
    TABLE,
    WRITE,
    XL330_M288,
    Heard,
    Item,
    packet,
    packets,
)

KEPT = 64  # below this address the memory needs no power, and is locked while the motor is on
READ_ONLY = ((0, 7), (70, 71), (122, 147))


@dataclass
class FakeServo:
    number: int = 1
    place: float = float(STEPS // 2)  # steps
    speed: float = 0.0  # steps/s
    loose: bool = False  # a cable has come off
    stuck_at: float | None = None  # steps, something stands in the way there
    last_word: float = 0.0
    table: bytearray = field(default_factory=lambda: bytearray(147))

    def __post_init__(self) -> None:
        for name, value in (("model", XL330_M288), ("id", self.number), ("baud", 1), ("return delay", 250),
                            ("mode", 3), ("hottest", 70), ("current limit", 1750), ("speed limit", 445),
                            ("supply", 50), ("heat", 31), ("goal", round(self.place))):
            self.set(name, value)

    def get(self, name: str) -> int:
        item = TABLE[name]
        return item.unpack(bytes(self.table[item.at:item.at + item.size]))

    def set(self, name: str, value: int) -> None:
        item = TABLE[name]
        self.table[item.at:item.at + item.size] = item.pack(value)

    def move(self, seconds: float, now: float) -> None:
        """Speed up, run, slow down, and stop on the goal."""
        watch = self.get("watchdog")
        if self.get("motor") and watch > 0 and now - self.last_word > 0.020 * watch:
            self.set("watchdog", -1)
            self.speed = 0.0
        if self.get("motor") and self.get("watchdog") != -1:
            top = (self.get("speed") or 32767) * SPEED / STEP
            push = (self.get("push") or 32767) * PUSH / STEP
            left, slices = seconds, 1 + int(seconds / 0.0005)
            for _ in range(slices):
                dt = left / slices
                way = self.get("goal") - self.place
                want = math.copysign(min(top, math.sqrt(2.0 * push * abs(way)), abs(way) / dt if dt else 0.0), way)
                self.speed += max(-push * dt, min(push * dt, want - self.speed))
                self.place += self.speed * dt
                if abs(way) < 0.6 and abs(self.speed) < 2.0 * push * dt + 1.0:
                    self.place, self.speed = float(self.get("goal")), 0.0
        else:
            self.speed = 0.0
        if self.stuck_at is not None and self.place > self.stuck_at:
            self.place, self.speed = self.stuck_at, 0.0
        self.set("position", round(self.place))
        self.set("turning", round(self.speed * STEP / SPEED))

    def read(self, at: int, size: int) -> tuple[int, bytes]:
        return (0, bytes(self.table[at:at + size])) if at + size <= len(self.table) else (4, b"")

    def write(self, at: int, data: bytes) -> int:
        """The error number: 0 if it was written."""
        if any(a <= at < b for a, b in READ_ONLY) or (at < KEPT and self.get("motor")):
            return 7
        if self.get("watchdog") == -1 and at in (TABLE["goal"].at, TABLE["current"].at):
            return 4
        name = next((n for n, item in TABLE.items() if item.at == at), None)
        if name is not None:
            item: Item = TABLE[name]
            if len(data) != item.size:
                return 5
            value = item.unpack(data)
            if name == "current" and abs(value) > self.get("current limit"):
                return 6
            if name == "goal" and self.get("mode") != HOLDING and not 0 <= value < STEPS:
                return 4
        self.table[at:at + len(data)] = data
        return 0


@dataclass
class FakeServoLine:
    """The wire, the USB adapter and all servos on it (``dynamixel.Line``)."""

    clock: Callable[[], float]
    servos: Sequence[FakeServo]
    baud: int = 57600
    keeps_back: float = 0.004  # s that the USB adapter keeps an answer
    noise: bytes = b""  # comes before every answer
    lost: int = 0  # so many answers are still to get lost
    closed: bool = False

    def __post_init__(self) -> None:
        self._in = bytearray()
        self._out: list[tuple[float, bytes]] = []
        self._then = self.clock()

    def pass_time(self) -> None:
        now = self.clock()
        for s in self.servos:
            s.move(now - self._then, now)
        self._then = now

    def angles(self) -> list[float]:
        """Where the glass really is, in steps. For the made-up room, not for the program."""
        self.pass_time()
        return [s.place for s in self.servos]

    def write(self, data: bytes) -> None:
        self.pass_time()
        self._in += data
        at = self._then + 10.0 * len(data) / self.baud
        for heard in packets(self._in):
            answers = self._answers(heard)
            if heard.servo != EVERYONE and len(answers) > 1:  # two with one number talk at once
                self._out.append((at + self.keeps_back, b"\xff\xfd\x55\x00\xfe\x01"))
                continue
            for servo, error, answer in answers:
                at += 10.0 * (11 + len(answer)) / self.baud + 2e-6 * servo.get("return delay")
                if self.lost:
                    self.lost -= 1
                else:
                    alert = 0x80 if servo.get("alarms") else 0
                    self._out.append((at + self.keeps_back, self.noise + packet(
                        servo.get("id"), STATUS, bytes([error | alert]) + answer)))

    def _answers(self, heard: Heard) -> list[tuple[FakeServo, int, bytes]]:
        here = [s for s in self.servos if not s.loose]
        mine = [s for s in here if s.get("id") == heard.servo]
        d, out = heard.data, []
        for s in here if heard.servo == EVERYONE else mine:
            s.last_word = self._then
        at, size = int.from_bytes(d[:2], "little"), int.from_bytes(d[2:4], "little")
        if heard.instruction == PING:
            out = [(s, 0, bytes(s.table[0:2]) + bytes([46])) for s in mine]
        elif heard.instruction == READ:
            out = [(s, *s.read(at, size)) for s in mine]
        elif heard.instruction == WRITE:
            out = [(s, s.write(at, d[2:]), b"") for s in mine]
        elif heard.instruction == REBOOT:
            for s in mine:
                s.set("motor", 0)
                s.set("alarms", 0)
                out.append((s, 0, b""))
        elif heard.instruction == SYNC_READ:
            for number in d[4:]:
                out += [(s, *s.read(at, size)) for s in here if s.get("id") == number]
        elif heard.instruction == SYNC_WRITE:
            for k in range(4, len(d), size + 1):
                for s in here:
                    if s.get("id") == d[k]:
                        s.write(at, d[k + 1:k + 1 + size])
        return out

    def read(self) -> bytes:
        self.pass_time()
        ready = [b for t, b in self._out if t <= self._then]
        self._out = [(t, b) for t, b in self._out if t > self._then]
        return b"".join(ready)

    def close(self) -> None:
        self.closed = True
