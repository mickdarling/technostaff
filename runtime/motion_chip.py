"""The motion sensor on the interlock board, an LSM6DSOX, as far as the board's program can tell the difference.

It has registers, and forgets them when its supply fails. It takes orders and gives readings in its own axes and units,
with a little noise and a gyroscope that is never quite still. It has the self-test of the data sheet. The program that
talks to it is the real one, ``firmware/interlock_mcu/motion.c``.
"""
from __future__ import annotations

import ctypes as ct
import math
import random
import struct

from sim.knocks import Felt

from . import firmware

TURN = {0x04: 0.0175, 0x0C: 0.070}  # degrees a second for one count: 500 and 2,000 at most
PUSH = 300.0  # degrees a second: how far the self-test moves the gyroscope. The data sheet allows 150 to 700
FAULTS = ("motion sensor silent", "motion sensor frozen", "gyroscope frozen", "gyroscope off its zero",
          "gyroscope deaf")


class MotionChip:
    def __init__(self, seed: int = 1, zero: tuple[float, float, float] | None = None) -> None:
        chance = random.Random(seed)
        self.zero = zero or tuple(chance.uniform(-1.5, 1.5) for _ in range(3))  # degrees a second; typically 1
        self.registers: dict[int, int] = {}
        self._noise = seed
        self._last = bytes(12)

    def power_cut(self) -> None:
        self.registers.clear()

    def read(self, now: Felt, broken: set[str]) -> bytes:
        """Twelve bytes from 0x22: turning, then acceleration, about and along the sensor's own X, Y and Z."""
        if "motion sensor frozen" in broken:
            return self._last
        r = self.registers
        self._noise = noise = (self._noise * 1103515245 + 12345) & 0x7FFFFFFF
        jitter = [noise // k % 7 - 3 for k in (1, 7, 49, 343, 2401, 16807)]
        turning, force = [0, 0, 0], [0, 0, 0]
        if r.get(0x11, 0) >> 4:
            unit = TURN[r[0x11] & 0x0E]
            deaf = "gyroscope deaf" in broken
            rate = [0.0 if deaf else math.degrees(w) for w in now.turning]
            pushed = PUSH if r.get(0x14) == 0x04 and not deaf else 0.0
            off = 20.0 if "gyroscope off its zero" in broken else 0.0
            turning = [_count((w + z + pushed + off) / unit + j)
                       for w, z, j in zip(_mounted(rate), self.zero, jitter)]
        if r.get(0x10, 0) >> 4:
            assert r[0x10] & 0x0C == 0x08, "4 g"
            force = [_count(f / 0.000122 + 2 * j) for f, j in zip(_mounted(now.force), jitter[3:])]
        raw = struct.pack("<6h", *turning, *force)
        if "gyroscope frozen" in broken:
            raw = self._last[:6] + raw[6:]
        self._last = raw
        return raw


def _mounted(v) -> tuple[float, float, float]:
    """From the staff's axes to the sensor's. The board stands on end: the sensor's Y points to the head."""
    x, y, z = v
    return x, z, -y


def _count(v: float) -> int:
    return round(min(max(v, -32768.0), 32767.0))


Talk = firmware._struct("Talk", [("step", ct.c_uint32), ("count", ct.c_uint32), ("still", ct.c_int32 * 3),
                                 ("pushed", ct.c_int32 * 3), ("failures", ct.c_uint32)])


def converse(talk: ct.Structure, chip: MotionChip, now: Felt, broken: set[str], pins: ct.Structure) -> bool:
    """One message each way, as the port does it every 5 ms. True: there is a new reading in ``pins``."""
    lib, order, ok = firmware.library(), (ct.c_uint8 * 2)(), "motion sensor silent" not in broken
    raw = bytes(12)
    if lib.motion_ask(ct.byref(talk), order):
        if ok:
            chip.registers[order[0]] = order[1]
    elif ok:
        raw = chip.read(now, broken)
    return bool(lib.motion_told(ct.byref(talk), ok, raw, ct.byref(pins)))
