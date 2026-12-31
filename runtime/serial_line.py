"""The real serial line to the interlock board, and ``python3 -m runtime watch-board`` to use it on the bench.

The first driver for real hardware behind ``hal.py``. It needs a 3.3 V USB serial adapter on the interlock board's plug
J8, or the computer module's own port. Tested against the simulated board through a pseudo terminal, never on a wire.
"""
from __future__ import annotations

import csv
import os
import termios
import time
import tty
from collections.abc import Callable
from typing import TextIO

from . import firmware, hal, link

BEAT_S, MASK_S, NODE_S = 0.005, 1 / 60, 0.020
CLEAR_ROOM_M = 9.0


class SerialLine:
    """A ``hal.SafetyPort`` on a serial port: raw bytes, 8N1, and nothing here ever waits."""

    def __init__(self, path: str, baud: int = link.BAUD) -> None:
        speed = getattr(termios, f"B{baud}", None)
        if speed is None:
            raise ValueError(f"this computer's serial driver has no {baud} baud")
        self.fd = os.open(path, os.O_RDWR | os.O_NOCTTY | os.O_NONBLOCK)
        try:
            tty.setraw(self.fd)
            settings = termios.tcgetattr(self.fd)
            settings[2] = settings[2] & ~(termios.CSIZE | termios.PARENB | termios.CSTOPB) | (
                termios.CS8 | termios.CLOCAL | termios.CREAD)
            settings[4] = settings[5] = speed
            termios.tcsetattr(self.fd, termios.TCSANOW, settings)
            termios.tcflush(self.fd, termios.TCIOFLUSH)
        except termios.error as e:
            os.close(self.fd)
            raise OSError(*e.args, path) from e

    def write(self, data: bytes) -> None:
        """What does not fit is dropped: an answer that has to queue is already too late to be worth anything."""
        try:
            os.write(self.fd, data)
        except BlockingIOError:
            pass

    def read(self) -> bytes:
        try:
            return os.read(self.fd, 4096)
        except BlockingIOError:
            return b""

    def close(self) -> None:
        os.close(self.fd)

    def __enter__(self) -> SerialLine:
        return self

    def __exit__(self, *_) -> None:
        self.close()


def describe(s: link.Status) -> str:
    """One line for a person with a meter in the other hand."""
    text = s.state + (f"  {s.fault}: {firmware.faults()[s.fault]['text']}" if s.fault != "NONE" else "")
    if s.hold != "none":
        text += f"  waits for {s.hold}"
    pins = " ".join(f"{'+' if on else '-'}{name}" for name, on in s.pins.items())
    outs = " ".join(name for name in ("solid", "pump") if s.outs[name]) or "nothing"
    return (f"{text}\n          pins {pins}\n          drives {outs}; pack {s.pack_v:.2f} V, after the switch "
            f"{s.switch_v:.2f} V, laser line {s.laser_v:.2f} V {s.laser_a:.2f} A")


class MotionLog:
    """Writes the board's motion readings as a CSV file that ``lean-watch --log`` can play back."""

    def __init__(self, file: TextIO) -> None:
        self.out, self.last, self.at, self.lines = csv.writer(file), 0, 0.0, 0
        self.out.writerow(("t", "ax", "ay", "az", "gx", "gy", "gz", "board_lean"))

    def add(self, r: link.Reading) -> None:
        if self.lines:
            self.at += ((r.ms - self.last) & 0xFFFF) / 1000
        self.last, self.lines = r.ms, self.lines + 1
        self.out.writerow((f"{self.at:.3f}", *(f"{v:.4f}" for v in r.force), *(f"{v:.2f}" for v in r.turning),
                           "" if r.lean is None else f"{r.lean:.2f}"))


def watch(line: hal.SafetyPort, node: hal.SafetyPort | None = None, answer: bool = False, seconds: float | None = None,
          say: Callable[[str], None] = print, clock: Callable[[], float] = time.monotonic,
          wait: Callable[[float], None] = time.sleep, log: TextIO | None = None) -> int:
    """Print every change on the board. With ``answer``, also stand in for the computer and the distance sensors.

    That pretends that face masks are being made and that nobody is near. **Only with a resistor in place of the
    projector.** ``log`` gets every reading of the motion sensor. Returns 1 if the board never spoke.
    """
    reader, start, last = link.Reader(), clock(), None
    status: link.Status | None = None
    beats = nodes = 0
    late, shown, told = 0.0, 0.0, 0.0
    motion = MotionLog(log) if log else None
    while seconds is None or clock() - start < seconds:
        now = clock() - start
        for kind, payload in reader.feed(line.read()):
            if kind == link.STATUS and len(payload) == 32:
                status = link.read_status(payload)
                seen = (status.state, status.fault, status.hold, tuple(status.pins.values()),
                        status.outs["solid"], status.outs["pump"])
                if seen != last:
                    last = seen
                    say(f"{now:9.3f} {describe(status)}")
            elif kind == link.FELT and len(payload) == 20:
                r = link.read_felt(payload)
                if motion:
                    motion.add(r)
                if r.lean is not None and abs(r.lean - shown) >= 2.0 and now - told >= 0.5:
                    shown, told = r.lean, now
                    say(f"{now:9.3f} leans by {r.lean:.0f} degrees")
        if answer and status and now >= beats * BEAT_S:
            late = max(late, now - beats * BEAT_S if beats else 0.0)
            beats = int(now / BEAT_S) + 1
            line.write(link.heartbeat(beats, status.challenge, int(now / MASK_S), 0.0))
        if answer and node and now >= nodes * NODE_S:
            nodes = int(now / NODE_S) + 1
            node.write(link.distances(nodes, 8, CLEAR_ROOM_M))
        wait(0.001)
    if status is None:
        say("the board never spoke: is the key on run, and are the two data wires crossed?")
        return 1
    if motion:
        say(f"{motion.lines} readings of the motion sensor in {motion.at:.1f} s")
    if answer:
        say(f"latest answer was {1000 * late:.0f} ms behind time; {reader.bad} damaged messages")
    return 0
