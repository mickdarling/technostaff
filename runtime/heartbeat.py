"""The engine's side of the small program that answers the interlock board: runtime/heartbeat_c/.

``SharedLine`` is a ``hal.SafetyPort``, so the main loop does not know the difference. What the loop writes is put into
shared memory without its answer to the board, and the small program answers in its place, every 5 ms, even while the
loop is held up.
"""
from __future__ import annotations

import mmap
import os
import struct
import time
import zlib
from collections.abc import Callable, Sequence
from pathlib import Path

from . import link

SOURCE = Path(__file__).resolve().parent / "heartbeat_c"
LOGIC = ("heartbeat.c", "../../firmware/interlock_mcu/link.c", "../../firmware/interlock_mcu/interlock_fsm.c")
PAGE = Path("/dev/shm/technostaff-heartbeat")
HEAD = struct.pack("<2I", 0x42485354, 2)  # "TSHB", version
SIZE, SLOT = 4096, 64
ENGINE_AT, BOARD_AT = 64, 192
ENGINE = struct.Struct("<4I2Q4HI")  # count, mask, flags, windowed, captured, written, window, spare; then the check sum
BOARD = struct.Struct("<4IQ32sI")  # count, answers, slowest, gap, time, message, spare; then the check sum
CRC = struct.Struct("<I")


def monotonic_us() -> int:
    """The clock that the C program reads too."""
    return time.clock_gettime_ns(time.CLOCK_MONOTONIC) // 1000


def _newest(page, at: int, layout: struct.Struct) -> tuple | None:
    good = []
    for i in range(2):
        raw = bytes(page[at + i * SLOT:at + i * SLOT + layout.size + 4])
        fields = layout.unpack(raw[:-4])
        if fields[0] and CRC.unpack(raw[-4:])[0] == zlib.crc32(raw[:-4]):
            good.append(fields)
    return max(good, key=lambda f: f[0]) if good else None


class SharedLine:
    """Shared memory in place of the serial line. ``page`` may be a file or, for tests, a bytearray."""

    def __init__(self, page: Path | str | bytearray = PAGE, clock_us: Callable[[], int] = monotonic_us) -> None:
        self.clock_us = clock_us
        self._reader = link.Reader()
        self._count = self._seen = 0
        self.page: bytearray | mmap.mmap
        if isinstance(page, bytearray):
            self.page = page
        else:
            fd = os.open(page, os.O_RDWR | os.O_CREAT, 0o600)
            try:
                size = os.fstat(fd).st_size
                if size not in (0, SIZE):  # somebody else's file stays as it is
                    raise ValueError(f"{page} is not the memory shared with the heartbeat program")
                if not size:
                    os.ftruncate(fd, SIZE)
                self.page = mmap.mmap(fd, SIZE)
            finally:
                os.close(fd)
        if bytes(self.page[:8]) not in (HEAD, bytes(8)):
            self.close()
            raise ValueError(f"{page} is not the memory shared with the heartbeat program")
        self.page[:8] = HEAD
        old, news = _newest(self.page, ENGINE_AT, ENGINE), _newest(self.page, BOARD_AT, BOARD)
        if old:  # an engine that was here before: carry on after its last number
            self._count = old[0]
        if news:  # said before this engine began
            self._seen = news[0]

    def write(self, data: bytes) -> None:
        for kind, payload in self._reader.feed(data):
            if kind == link.BEAT:
                _, flags, _, mask, age_ms = struct.unpack("<BBHHH", payload[:8])
                self.publish(mask, age_ms, flags, struct.unpack("<4H", payload[8:]) if len(payload) == 16 else ())

    def publish(self, mask: int, age_ms: int, flags: int, window: Sequence[int] = ()) -> None:
        now = self.clock_us()
        self._count = self._count % 0xFFFFFFFF + 1
        body = ENGINE.pack(self._count, mask, flags, bool(window), max(1, now - 1000 * age_ms) if age_ms < 65535 else 0,
                           now, *(window or (0, 0, 0, 0)), 0)
        at = ENGINE_AT + (self._count & 1) * SLOT
        self.page[at:at + len(body) + 4] = body + CRC.pack(zlib.crc32(body))

    def read(self) -> bytes:
        """The board's newest message, once."""
        news = _newest(self.page, BOARD_AT, BOARD)
        if news is None or news[0] == self._seen:
            return b""
        self._seen = news[0]
        return link.frame(link.STATUS, news[5])

    def timing(self) -> dict[str, float]:
        """How well the small program keeps up: this is what bench test E12 is about."""
        news = _newest(self.page, BOARD_AT, BOARD)
        if news is None:
            return {}
        return {"answers": news[1], "slowest_ms": news[2] / 1000, "longest_gap_ms": news[3] / 1000}

    def close(self) -> None:
        if isinstance(self.page, mmap.mmap):
            self.page.close()

    def __enter__(self) -> SharedLine:
        return self

    def __exit__(self, *_) -> None:
        self.close()
