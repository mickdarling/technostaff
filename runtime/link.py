"""The computer's side of the serial lines to the interlock board and to the camera ring's processor.

Frames are as in firmware/interlock_mcu/link.h."""
from __future__ import annotations

import math
import struct
from collections.abc import Sequence
from dataclasses import dataclass

from mapping.mirror_window import Window

from . import firmware

BAUD = 230_400
START, LONGEST = 0xA5, 32
BEAT, STATUS, NODE, RING, MOTION, LAMP, MIRROR, FELT = 0x10, 0x20, 0x30, 0x31, 0x40, 0x50, 0x60, 0x70
HAND = 0x61
PINS = ("key_run", "key_arm", "stop1_ok", "stop2_ok", "cover_ok", "filter_ok", "relay_open", "docked")
OUTS = ("solid", "pump", "light_ok", "sys_hold", "waiting", "stowed", "gripped")


def crc16(data: bytes) -> int:
    crc = 0xFFFF
    for byte in data:
        crc ^= byte << 8
        for _ in range(8):
            crc = ((crc << 1) ^ 0x1021 if crc & 0x8000 else crc << 1) & 0xFFFF
    return crc


def frame(kind: int, payload: bytes) -> bytes:
    if len(payload) > LONGEST:
        raise ValueError("payload too long")
    body = bytes((kind, len(payload))) + payload
    return bytes((START,)) + body + struct.pack("<H", crc16(body))


class Reader:
    """Finds good frames in a stream of bytes. Anything else is counted and dropped."""

    def __init__(self) -> None:
        self._buffer = bytearray()
        self.bad = 0

    def feed(self, data: bytes) -> list[tuple[int, bytes]]:
        buf = self._buffer
        out: list[tuple[int, bytes]] = []
        buf += data
        while True:
            start = buf.find(START)
            if start < 0:
                buf.clear()
                return out
            del buf[:start]
            if len(buf) < 3:
                return out
            length = buf[2]
            if length > LONGEST:
                self.bad += 1
                del buf[:1]
                continue
            if len(buf) < length + 5:
                return out
            body, tail = bytes(buf[1:3 + length]), struct.unpack_from("<H", buf, 3 + length)[0]
            if crc16(body) != tail:
                self.bad += 1
                del buf[:1]
                continue
            del buf[:length + 5]
            out.append((body[0], body[2:]))


@dataclass(frozen=True)
class Status:
    """What the interlock board reports every 5 ms."""

    challenge: int
    state: str
    fault: str
    hold: str
    pins: dict[str, bool]
    outs: dict[str, bool]
    proved_cover: bool
    proved_stop: bool
    relay_release_ms: int
    arming_step: int
    pack_v: float
    pack_a: float  # out of the battery; below zero while it is charged
    switch_v: float
    laser_v: float
    laser_a: float
    battery_c: float | None
    head_c: float | None
    dock_v: float
    nearest_m: float
    scan_counts: tuple[int, int]

    @property
    def laser_powered(self) -> bool:
        return self.outs["solid"] and self.outs["pump"]


@dataclass(frozen=True)
class Reading:
    """What the board's motion sensor said, along and about the staff's own axes. z points to the head."""

    ms: int  # by the board's clock, which begins again after 65,536
    force: tuple[float, ...]  # g
    turning: tuple[float, ...]  # degrees a second
    lean: float | None  # degrees, as the board sees it, or None if it does not know yet


def read_felt(payload: bytes) -> Reading:
    ms, *n = struct.unpack("<H9h", payload)
    up, long = n[6:], math.hypot(*n[6:])
    lean = math.degrees(math.acos(max(-1.0, min(1.0, up[2] / long)))) if long else None
    return Reading(ms, tuple(v / 4096 for v in n[:3]), tuple(0.0175 * v for v in n[3:6]), lean)


def _degrees(raw: int) -> float | None:
    return None if raw == -32768 else raw / 10


def read_status(payload: bytes) -> Status:
    n = struct.unpack("<H8B H h H H h h h H H H H", payload)
    challenge, state, fault, hold, pins, outs, proved, release, step = n[:9]
    pack_mv, pack_ma, switch_mv, laser_mv, laser_ma, battery, head, dock_mv, nearest, count_a, count_b = n[9:]
    return Status(challenge, firmware.states()[state], list(firmware.faults())[fault], firmware.holds()[hold],
                  {name: bool(pins >> i & 1) for i, name in enumerate(PINS)},
                  {name: bool(outs >> i & 1) for i, name in enumerate(OUTS)}, bool(proved & 1), bool(proved & 2),
                  release, step, pack_mv / 1000, pack_ma / 1000, switch_mv / 1000, laser_mv / 1000, laser_ma / 1000,
                  _degrees(battery), _degrees(head), dock_mv / 1000, nearest / 1000, (count_a, count_b))


COUNT = 65536 / (2 * math.pi)  # counts of a steered mirror's angle in one radian
ANYWHERE = 32767


def window_counts(window: Window) -> tuple[int, ...]:
    """Middle and half width of each axis as the board counts them. Rounded so that a window never grows."""
    return tuple(n for at, half in zip(window.at, window.half)
                 for n in (round(at * COUNT) & 0xFFFF, min(ANYWHERE, max(0, math.floor(half * COUNT - 0.5)))))


def heartbeat(number: int, challenge: int, mask_number: int, mask_age_s: float, dark: bool = False,
              halted: bool = False, window: Window | None = None, straight: bool = False) -> bytes:
    """``mask_number`` counts face masks, so only a running mask program can answer the board's challenge.

    ``window``: only for a projector behind a steered mirror, and then always. See mapping/mirror_window.py.
    ``straight``: the face masks are for light that goes straight out of the top. See docs/AXIAL_FLASHLIGHT_MODE.md."""
    flags = ((firmware.BEAT_DARK if dark else 0) | (firmware.BEAT_HALTED if halted else 0)
             | (firmware.BEAT_STRAIGHT if straight else 0))
    mask_number &= 0xFFFF
    age = min(65535, max(0, round(mask_age_s * 1000)))
    body = struct.pack("<BBHHH", number & 0xFF, flags, firmware.answer(challenge, mask_number), mask_number, age)
    return frame(BEAT, body if window is None else body + struct.pack("<4H", *window_counts(window)))


def mirror(number: int, turn: Sequence[float], good: int = 3) -> bytes:
    """What the sensors on the glass itself tell the interlock board, a thousand times a second. ``good`` has a bit for
    each axis whose sensor answered without an error."""
    return frame(MIRROR, struct.pack("<BBHH", number & 0xFF, good, *(round(a * COUNT) & 0xFFFF for a in turn)))


def hand(number: int, grip: Sequence[bool], stowed: Sequence[bool], ahead_m: float | None) -> bytes:
    """A staff that may be held level says a hundred times a second: the two contacts of its grip switch, the two
    sensors that find the mirror in its resting place, and how far away the nearest thing straight ahead is."""
    bits = sum(bit for bit, on in zip((firmware.GRIP_A, firmware.GRIP_B, firmware.STOW_A, firmware.STOW_B),
                                      (*grip, *stowed), strict=True) if on)
    far = 0 if ahead_m is None else min(65535, round(ahead_m * 1000))
    return frame(HAND, struct.pack("<BBH", number & 0xFF, bits | (0 if ahead_m is None else firmware.AHEAD), far))


def distances(number: int, sensors: int, nearest_m: float) -> bytes:
    """What the small processor in the camera ring sends to the interlock board."""
    return frame(NODE, struct.pack("<BBH", number & 0xFF, sensors, min(65535, round(nearest_m * 1000))))


def lamps(number: int, percent: int) -> bytes:
    """Asks the camera ring for infrared light. It goes out half a second after the last of these."""
    return frame(LAMP, bytes((number & 0xFF, min(100, max(0, percent)))))


@dataclass(frozen=True)
class RingReport:
    """What the camera ring's processor tells the computer 20 times a second."""

    nearest_m: tuple[float | None, ...]  # for each of the eight sensors; None if it is silent
    lamps_percent: int
    loads: int  # times a sensor has been loaded; more than eight means that one was restarted

    @property
    def silent(self) -> list[int]:
        return [i for i, d in enumerate(self.nearest_m) if d is None]


def read_ring(payload: bytes) -> RingReport:
    _, bits, percent, loads, *mm = struct.unpack("<4B8H", payload)
    return RingReport(tuple(d / 1000 if bits >> i & 1 else None for i, d in enumerate(mm)), percent, loads)


GYRO = math.radians(0.0175)  # rad/s for one count, at 500 degrees a second full scale
ACCEL = 9.80665 * 0.000122  # m/s2 for one count, at 4 g full scale


def read_motion(payload: bytes) -> tuple[int, tuple[float, ...], tuple[float, ...]]:
    """Microseconds on the ring's own clock, turning in rad/s, and acceleration in m/s2."""
    _, at_us, *raw = struct.unpack("<BI6h", payload)
    return at_us, tuple(GYRO * v for v in raw[:3]), tuple(ACCEL * v for v in raw[3:])
