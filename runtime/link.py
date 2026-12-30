"""The computer's side of the serial line to the interlock board. Frames are as in firmware/interlock_mcu/link.h."""
from __future__ import annotations

import struct
from dataclasses import dataclass

from . import firmware

BAUD = 230_400
START, LONGEST = 0xA5, 32
BEAT, STATUS, NODE = 0x10, 0x20, 0x30
PINS = ("key_run", "key_arm", "stop1_ok", "stop2_ok", "cover_ok", "filter_ok", "relay_open", "docked")
OUTS = ("solid", "pump", "light_ok", "sys_hold", "waiting")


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
    pack_a: float  # out of the battery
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


def heartbeat(number: int, challenge: int, mask_number: int, mask_age_s: float, dark: bool = False,
              halted: bool = False) -> bytes:
    """``mask_number`` counts face masks, so only a running mask program can answer the board's challenge."""
    flags = (firmware.BEAT_DARK if dark else 0) | (firmware.BEAT_HALTED if halted else 0)
    mask_number &= 0xFFFF
    age = min(65535, max(0, round(mask_age_s * 1000)))
    return frame(BEAT, struct.pack("<BBHHH", number & 0xFF, flags, firmware.answer(challenge, mask_number),
                                   mask_number, age))


def distances(number: int, sensors: int, nearest_m: float) -> bytes:
    """What the small processor in the camera ring sends to the interlock board."""
    return frame(NODE, struct.pack("<BBH", number & 0xFF, sensors, min(65535, round(nearest_m * 1000))))
