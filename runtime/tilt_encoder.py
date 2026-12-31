"""Programs the tilt axis's angle sensor, an MT6835, for good. This has to happen before it is built in.

It leaves its factory giving one pulse a turn, and the motor driver's program counts on 16,384. Only the chip's SPI port
can change that, and the staff's harness has no wires for it. So the module lies on a table first, wired to a Raspberry
Pi with its SPI port switched on:

    module   VCC    GND   CSN   SCK   MOSI   MISO
    Pi pin    1      6     24    23    19     21         3.3 V, never 5: the Pi's pins cannot bear it

    python3 -m runtime tilt-encoder /dev/spidev0.0          writes resolution and zero pulse into its memory
    power off, power on
    python3 -m runtime tilt-encoder /dev/spidev0.0 --check  is it still there?

The zero pulse has to come inside the mirror's travel. That can only be set once the magnet sits on the shaft and the
module on the yoke, with the SPI wires still on. Hold the mirror in the middle of its travel and run it with ``--zero``.

Registers and commands: MagnTek's data sheet MT6835 Rev. 1.0, chapters 7.6, 8 and 10. Never tried on a real chip.
"""
from __future__ import annotations

import ctypes as ct
import fcntl
import os
import struct
import time
from collections.abc import Callable
from typing import Protocol

READ, WRITE, SAVE, ZERO, ANGLE = 0x30, 0x60, 0xC0, 0x50, 0xA0  # the first four bits of a message
DONE = 0x55  # the chip's answer to SAVE and ZERO
USER, FIRST, RES_HIGH, RES_LOW, ZERO_LOW = 0x001, 0x003, 0x007, 0x008, 0x00A
PULSES = 16_384  # a turn, on A and on B: firmware/motor_drive counts all four edges, 65,536
WIDTH = {0: 1, 1: 2, 2: 4, 3: 8, 4: 16}  # code -> width of the zero pulse in 65,536ths of a turn
WIDE = 4
WRITING_S = 10.0  # the data sheet names no time for its memory. This is a guess on the safe side
STILL = 0.3  # degrees: more than that, and nobody is holding it still


class Spi(Protocol):
    def exchange(self, out: bytes) -> bytes: ...


class LinuxSpi:
    """/dev/spidevX.Y in mode 3. The numbers are those of linux/spi/spidev.h."""

    WR_MODE, MESSAGE, MODE_3 = 0x40016B01, 0x40206B00, 3

    def __init__(self, path: str, hertz: int = 500_000) -> None:
        self.hertz, self.fd = hertz, os.open(path, os.O_RDWR)
        fcntl.ioctl(self.fd, self.WR_MODE, bytes([self.MODE_3]))

    def exchange(self, out: bytes) -> bytes:
        there, back = ct.create_string_buffer(out, len(out)), ct.create_string_buffer(len(out))
        fcntl.ioctl(self.fd, self.MESSAGE, struct.pack(
            "=QQIIHBBBBBB", ct.addressof(there), ct.addressof(back), len(out), self.hertz, 0, 8, 0, 0, 0, 0, 0))
        return back.raw

    def close(self) -> None:
        os.close(self.fd)


class Trouble(RuntimeError):
    """Nothing is wrong with the program: something is wrong on the table."""


def crc8(data: bytes) -> int:
    """x^8 + x^2 + x + 1, highest bit first. The data sheet does not name the start value; 0 is assumed."""
    crc = 0
    for byte in data:
        crc ^= byte
        for _ in range(8):
            crc = (crc << 1 ^ 0x07 if crc & 0x80 else crc << 1) & 0xFF
    return crc


class Mt6835:
    def __init__(self, spi: Spi) -> None:
        self.spi = spi

    def read(self, register: int) -> int:
        return self.spi.exchange(bytes((READ | register >> 8, register & 0xFF, 0)))[2]

    def write(self, register: int, value: int) -> None:
        self.spi.exchange(bytes((WRITE | register >> 8, register & 0xFF, value)))
        if (now := self.read(register)) != value:
            raise Trouble(f"register 0x{register:03x} was told 0x{value:02x} and says 0x{now:02x}")

    def order(self, command: int, what: str) -> None:
        answer = self.spi.exchange(bytes((command, 0, 0)))[2]
        if answer != DONE:
            raise Trouble(f"the chip did not {what}: it answers 0x{answer:02x} and not 0x55")

    def prove(self) -> None:
        """A new chip is full of zeros, and so is a loose wire. The byte that is free for the user tells them apart."""
        before = self.read(USER)
        try:
            for value in (0x5A, 0xA5):
                self.write(USER, value)
        except Trouble:
            raise Trouble("no chip answers: check the six wires, 3.3 V, and that the Pi's SPI port is on") from None
        self.write(USER, before)

    def angle(self) -> float:
        """Degrees. Refuses a damaged message and a magnet that is too weak."""
        data = self.spi.exchange(bytes((ANGLE | FIRST >> 8, FIRST & 0xFF, 0, 0, 0, 0)))[2:]
        if crc8(data[:3]) != data[3]:
            raise Trouble("a damaged angle: shorter wires, or a common ground")
        if data[2] & 0b010:
            raise Trouble("the magnet is too weak: closer, and in the middle")
        if data[2] & 0b100:
            raise Trouble("its supply is too low")
        return (int.from_bytes(data[:3], "big") >> 3) * 360 / 2**21

    @property
    def pulses(self) -> int:
        return (self.read(RES_HIGH) << 6 | self.read(RES_LOW) >> 2) + 1

    @property
    def outputs(self) -> str:
        """What the last two bits of the resolution do: switch the pulses off, and swap A and B."""
        low = self.read(RES_LOW)
        return "off" if low & 2 else "swapped" if low & 1 else "on"

    @property
    def zero_width(self) -> int:
        return WIDTH.get(self.read(ZERO_LOW) & 7, 0)

    @property
    def ready(self) -> bool:
        return self.pulses == PULSES and self.outputs == "on" and self.zero_width == WIDTH[WIDE]

    def describe(self) -> str:
        return (f"{self.pulses:,} pulses a turn, outputs {self.outputs}, zero pulse "
                + (f"{self.zero_width} steps wide" if self.zero_width else "60 degrees wide or more"))


def _apart(a: float, b: float) -> float:
    return abs((a - b + 180) % 360 - 180)


def _save(chip: Mt6835, say: Callable[[str], None], wait: Callable[[float], None]) -> None:
    chip.order(SAVE, "write its memory")
    say(f"writing its memory; leave it alone for {WRITING_S:.0f} seconds")
    wait(WRITING_S)


def run(spi: Spi, zero: bool = False, check: bool = False, say: Callable[[str], None] = print,
        wait: Callable[[float], None] | None = None) -> int:
    """0 if the chip is as the motor driver needs it. 1 if not, or if something on the table is wrong."""
    chip, wait = Mt6835(spi), wait or time.sleep
    try:
        chip.prove()
        say(f"now:   {chip.describe()}")
        if check:
            say("ready to be built in" if chip.ready else "NOT ready: run it without --check, and do not build it in")
            return 0 if chip.ready else 1
        if zero:
            if not chip.ready:
                raise Trouble("set it up without --zero first")
            places = []
            for _ in range(10):
                places.append(chip.angle())
                wait(0.05)
            if max(_apart(a, places[0]) for a in places) > STILL:
                raise Trouble("the shaft moves: hold it still")
            chip.order(ZERO, "take this place as its zero")
            if _apart(chip.angle(), 0.0) > STILL + 0.1:  # the register counts in steps of 0.09 degrees
                raise Trouble(f"it still says {chip.angle():.2f} degrees here, and not 0")
            say(f"zero moved by {places[0]:.2f} degrees to where the mirror is held")
        else:
            chip.write(RES_HIGH, (PULSES - 1) >> 6)
            chip.write(RES_LOW, (PULSES - 1 & 0x3F) << 2)  # pulses on, A and B not swapped
            chip.write(ZERO_LOW, chip.read(ZERO_LOW) & 0xF0 | WIDE)  # its rising edge is the zero
            say(f"then:  {chip.describe()}")
        _save(chip, say, wait)
        say("now take its power away, give it back, and run --check")
        return 0
    except Trouble as e:
        say(f"stopped: {e}")
        return 1
