"""Pan and tilt: the staff's side of the two motor drivers, and both drivers with simulated motors.

``Gimbal`` is the driver behind ``hal.Gimbal``. It speaks to two serial lines, one for each B-G431B-ESC1, and does not
know whether real boards or ``SimulatedDrive`` are at the other end. As with the interlock, there is no second version
of the drive program in Python: ``SimulatedDrive`` runs the C of firmware/motor_drive/ against a motor made of sums.

Angles in the frames are the motor shaft's, from the middle of its travel. Tipping the mirror by one degree moves the
light by two.
"""
from __future__ import annotations

import ctypes as ct
import math
import struct
from collections.abc import Callable
from dataclasses import dataclass, field
from functools import lru_cache
from pathlib import Path
from typing import Any, Protocol

from sim.open_crown import GEN1, Crown

from . import firmware, hal, link
from .firmware import U32

SOURCE = Path(__file__).resolve().parents[1] / "firmware" / "motor_drive"
LOGIC = ("drive.c", "../interlock_mcu/link.c", "port_host/port.c")
AXES = ("pan", "tilt")
AIM, TURNED = 0x70, 0x71
ON, CLEAR = 1, 2
FLAGS = ("settled", "known", "alone", "warned")


# --- frames -----------------------------------------------------------------------------------------------------

def aim_frame(number: int, goal: float, middle: int, on: bool = True, clear: bool = False) -> bytes:
    """``goal`` in radians from the middle. ``middle`` is what the angle sensor says there: for the tilt axis, how far
    it is past the zero pulse."""
    flags = (ON if on else 0) | (CLEAR if clear else 0)
    goal = min(max(goal, -math.pi), math.pi)
    return link.frame(AIM, struct.pack("<BBiH", number & 0xFF, flags, round(1e6 * goal), middle & 0xFFFF))


@dataclass(frozen=True)
class Report:
    """What a driver says every 5 ms."""

    number: int
    axis: str
    state: str
    fault: str
    flags: dict[str, bool]
    angle: float  # rad of the shaft, from the middle
    rate: float  # rad/s
    behind: float  # rad from its own plan
    push: float  # V across a winding
    supply: float  # V
    board_c: float
    bad: int  # readings of the angle sensor thrown away so far


def read_report(payload: bytes) -> Report | None:
    if len(payload) != 20:
        return None
    number, what, fault, flags, angle, rate, behind, push, supply, board, bad = struct.unpack("<BBBBihhhHhH", payload)
    state, axis = what & 15, what >> 4
    if axis >= len(AXES) or state >= len(states()) or fault >= len(faults()):
        return None
    return Report(number, AXES[axis], list(states())[state], list(faults())[fault],
                  {name: bool(flags >> i & 1) for i, name in enumerate(FLAGS)},
                  1e-6 * angle, 1e-3 * rate, 1e-5 * behind, 1e-3 * push, 1e-3 * supply, 0.1 * board, bad)


# --- the driver ---------------------------------------------------------------------------------------------------

class Line(Protocol):
    """One serial line."""

    def write(self, data: bytes) -> object: ...
    def read(self) -> bytes: ...


STALE = 0.050  # s; an older report says nothing about now
AGAIN = 0.020  # s between two orders. The drivers stop when none has come for 0.2 s
LOST = math.radians(1000.0)  # rad/s, reported while the mirror's place is not known: too fast for any light


@dataclass
class Gimbal:
    """``hal.Gimbal`` on two motor drivers.

    ``middle`` is what the two angle sensors say in the middle of the travel, from calibration on the bench. ``sense``
    is -1 for an axis whose sensor counts the other way round. The first ``read`` wakes both motors. Until they are
    told more, they go to the middle. If a driver is silent, has a fault or does not know where it is, ``read``
    reports a beam that is far too fast, and the software keeps the picture dark.
    """

    pan: Line
    tilt: Line
    now: Callable[[], float]
    crown: Crown = GEN1
    middle: tuple[int, int] = (0, 0)
    sense: tuple[int, int] = (1, 1)

    def __post_init__(self) -> None:
        self._lines = (self.pan, self.tilt)
        self._readers = (link.Reader(), link.Reader())
        self.reports: list[Report | None] = [None, None]
        self._heard = [-math.inf, -math.inf]
        self._sent = -math.inf
        self._number = 0
        self.goal: tuple[float, float] | None = None
        self.on = True
        self._clear = False
        self.swapped = False

    @property
    def centre(self) -> float:
        """Azimuth in the middle of the travel, rad."""
        return math.radians(0.5 * sum(self.crown.swing))

    def shafts(self, azimuth: float, elevation: float) -> tuple[float, float]:
        """Both shafts' angles for a beam, as near as the stops allow."""
        most = axis("tilt")["turn"]
        now = self.goal[0] + self.centre if self.goal else None
        return self.crown.reach(azimuth, now) - self.centre, min(max(0.5 * elevation, -most), most)

    def move(self, azimuth: float, elevation: float) -> None:
        self.goal = self.shafts(azimuth, elevation)
        self._order()

    def let_go(self) -> None:
        self.on = False
        self._order()

    def clear(self) -> None:
        """Forget a fault. The mirror goes on to where it was told to go."""
        self._clear, self.on = True, True
        self._order()

    def _order(self) -> None:
        self._sent = self.now()
        self._number = (self._number + 1) & 0xFF
        goal = self.goal or (0.0, 0.0)
        for k, line in enumerate(self._lines):
            on = self.on and self.goal is not None and not self._clear and not self.swapped
            line.write(aim_frame(self._number, self.sense[k] * goal[k], self.middle[k], on, self._clear))
        self._clear = False

    def _listen(self) -> None:
        for k, line in enumerate(self._lines):
            for kind, payload in self._readers[k].feed(line.read()):
                report = read_report(payload) if kind == TURNED else None
                if report is None:
                    continue
                if report.axis != AXES[k]:
                    self.swapped = True  # the two serial cables, or the two programs: do not move anything
                    continue
                self.reports[k], self._heard[k] = report, self.now()

    def trouble(self) -> str:
        """Why the angles cannot be trusted, in words; empty if they can."""
        if self.swapped:
            return "the serial lines of pan and tilt are swapped"
        for k, name in enumerate(AXES):
            report = self.reports[k]
            if report is None or self.now() - self._heard[k] > STALE:
                return f"the {name} driver is silent"
            if report.fault != "NONE":
                return f"{name}: {faults()[report.fault]['text']}"
            if not report.flags["known"]:
                return f"{name}: {states()[report.state]}"
        return ""

    def read(self) -> hal.Turned:
        self._listen()
        if self.goal is None and None not in self.reports:
            self.goal = (0.0, 0.0)
        if self.now() - self._sent >= AGAIN:
            self._order()
        pan, tilt = self.reports
        if pan is None or tilt is None:
            return hal.Turned(0.0, 0.0, LOST, False)
        a, e = self.sense[0] * pan.angle + self.centre, 2.0 * self.sense[1] * tilt.angle
        if self.trouble():
            return hal.Turned(a, e, LOST, False)
        # ``settled`` belongs to an older order until the answer to the newest has come back.
        at_goal = self.goal is not None and abs(self.goal[0] - self.sense[0] * pan.angle) < 1e-3 \
            and abs(self.goal[1] - self.sense[1] * tilt.angle) < 5e-4
        settled = at_goal and pan.flags["settled"] and tilt.flags["settled"]
        return hal.Turned(a, e, math.hypot(pan.rate * math.cos(e), 2.0 * tilt.rate), settled)


# --- the program on a simulated motor -------------------------------------------------------------------------------

_Axis = firmware._struct("Axis", [*((n, ct.c_float) for n in (
    "turn", "speed", "gain", "inertia", "drag", "kt", "stiff", "creep", "watch", "settled", "behind", "search")),
    ("bits", U32), ("pairs", U32)])
_In = firmware._struct("DriveIn", [("word", ct.c_uint16), ("zero_at", ct.c_uint16), ("zero_new", ct.c_uint8),
                                   ("amps_ma", ct.c_int16 * 3), ("supply_mv", ct.c_int32), ("board_dc", ct.c_int32)])
_Out = firmware._struct("DriveOut", [("duty", ct.c_uint16 * 3), ("on", ct.c_uint8)])
MACHINE = ("ohm", "henry", "kt", "pairs", "inertia", "drag", "sticky", "cogging", "unbalance", "lean", "stop_low",
           "stop_high", "deck_inertia", "deck_stiff", "deck_loss", "dead_volts", "sensor_offset", "sensor_noise",
           "magnet_offset", "zero_at", "zero_wide", "steps", "phase_order", "supply_mv", "board_dc", "finger", "shove")
TROUBLE = ("word_and", "word_or", "flag", "glitch", "counts_lost", "open_phase", "shorted")
_Host = firmware._struct("DriveHost", [
    *((n, ct.c_double) for n in MACHINE), *((n, U32) for n in TROUBLE),
    *((n, ct.c_double) for n in ("at", "rate", "deck", "deck_rate", "id", "iq", "finger_at")),
    *((n, U32) for n in ("finger_on", "seed", "count", "power_count")),
    ("in_", _In), ("out", _Out), ("sent_n", U32), ("turned_on", U32), ("sent", ct.c_uint8 * 256)])

# The simulated motors. Only what is marked "maker" was published; the rest is by estimate, and every one of them has to
# be measured on the bench. A test runs the program on motors that are far off these figures.
MOTOR: dict[str, float] = dict(
    ohm=2.8,  # maker: 5.57 ohm, taken as from wire to wire, so half of it for one winding
    henry=1.0e-3, kt=0.058,  # maker: 2149 to 2375 rpm at 16 V without load
    pairs=11, cogging=0.0015, dead_volts=0.15, supply_mv=14800, board_dc=350, phase_order=1, magnet_offset=1.0,
    drag=0.004, sticky=0.004, steps=65536)
PAN = MOTOR | dict(
    inertia=2.35e-4,  # CAD, with the motor's rotor
    unbalance=0.0244, lean=0.0,  # N m, CAD: 160 g, 15.5 mm off the axis
    stop_low=-math.radians(175.0), stop_high=math.radians(175.0),
    deck_inertia=1.5e-3, deck_stiff=60.0, deck_loss=0.02,  # it twists at 31 Hz: docs/OPEN_CROWN.md
    sensor_noise=1.05e-3, sensor_offset=2.0)  # maker: 0.06 degrees rms
TILT = MOTOR | dict(
    inertia=1.0e-4, unbalance=0.0, lean=0.0, drag=0.003, sticky=0.003,
    stop_low=-math.radians(27.8), stop_high=math.radians(27.8), deck_inertia=2.35e-4, deck_stiff=400.0, deck_loss=0.01,
    sensor_noise=2.6e-5, zero_at=math.radians(5.0), zero_wide=math.radians(0.1))


@lru_cache(maxsize=1)
def library() -> ct.CDLL:
    lib = ct.CDLL(str(firmware.build(SOURCE, LOGIC, name="drive")))
    for name in ("drive_state_name", "drive_state_text", "drive_fault_name", "drive_fault_text", "drive_setting_name",
                 "drive_setting_text"):
        getattr(lib, name).restype = ct.c_char_p
        getattr(lib, name).argtypes = [U32]
    for name in ("drive_setting", "drive_fault_brakes", "host_sizeof"):
        getattr(lib, name).restype = U32
        getattr(lib, name).argtypes = [U32]
    lib.drive_sin.restype, lib.drive_sin.argtypes = ct.c_float, [U32]
    lib.host_axis.restype, lib.host_axis.argtypes = ct.POINTER(_Axis), [U32]
    return lib


def _words(name: str, text: str) -> list[tuple[str, str]]:
    out: list[tuple[str, str]] = []
    while (word := getattr(library(), name)(len(out))) != b"?":
        out.append((word.decode(), getattr(library(), text)(len(out)).decode()))
    return out


@lru_cache(maxsize=1)
def states() -> dict[str, str]:
    return dict(_words("drive_state_name", "drive_state_text"))


@lru_cache(maxsize=1)
def faults() -> dict[str, dict[str, Any]]:
    """Fault -> its words, and whether the drive shorts the windings to slow the mirror."""
    return {name: {"text": text, "brakes": bool(library().drive_fault_brakes(i))}
            for i, (name, text) in enumerate(_words("drive_fault_name", "drive_fault_text"))}


@lru_cache(maxsize=1)
def settings() -> dict[str, tuple[int, str]]:
    """Setting -> its value and what it means, as the C table has them."""
    return {name: (library().drive_setting(i), text)
            for i, (name, text) in enumerate(_words("drive_setting_name", "drive_setting_text"))}


@lru_cache(maxsize=2)
def axis(name: str) -> dict[str, float]:
    """What the program takes for one axis."""
    a = library().host_axis(AXES.index(name)).contents
    return {n: float(getattr(a, n)) for n, *_ in _Axis._fields_}


@dataclass
class SimulatedDrive:
    """One driver board with its motor. It is a ``Line``: write orders, read reports. ``run`` lets time pass."""

    name: str
    at: float = 0.1  # rad, where the shaft stands when the power comes on
    seed: int = 1
    changed: dict[str, float] = field(default_factory=dict)  # figures of the motor that differ from PAN or TILT

    def __post_init__(self) -> None:
        self.lib = library()
        if self.lib.host_sizeof(0) != ct.sizeof(_Host):
            raise RuntimeError("the C structures have changed")
        self.memory = (ct.c_uint64 * (self.lib.host_sizeof(1) // 8 + 1))()
        figures = (PAN if self.name == "pan" else TILT) | self.changed
        self.host = _Host(word_and=0xFFFF, at=self.at, seed=self.seed)
        for key, value in figures.items():
            if key not in MACHINE:
                raise KeyError(key)
            setattr(self.host, key, value)
        self._line = (ct.c_uint8 * 64)()
        self._to, self._from = bytearray(), bytearray()
        self.cut = False  # the serial cable is off
        self.now = 0.0
        self.lib.host_start(ct.byref(self.memory), ct.byref(self.host), U32(AXES.index(self.name)))

    @property
    def shaft(self) -> float:
        """Where the shaft really is against the deck, rad."""
        return self.host.at - self.host.deck

    @property
    def middle(self) -> int:
        """What the angle sensor says in the middle of the travel, as the bench would find it."""
        if self.name == "pan":
            return math.floor(self.host.sensor_offset / math.tau * 16384.0) % 16384
        return -round((self.host.zero_at - 0.5 * self.host.zero_wide) / math.tau * 65536.0)

    def write(self, data: bytes) -> None:
        if not self.cut:
            self._to += data

    def read(self) -> bytes:
        out = bytes(self._from)
        self._from.clear()
        return out

    def run(self, seconds: float) -> None:
        left = round(seconds * 10_000)
        self.now += seconds
        while left > 0:
            steps, frames = min(left, 100), bytes(self._to[:240])
            del self._to[:240]
            self.lib.host_run(ct.byref(self.memory), ct.byref(self.host), ct.byref(self._line),
                              (ct.c_uint8 * max(1, len(frames))).from_buffer_copy(frames or b"\0"), U32(len(frames)),
                              U32(steps))
            if not self.cut:
                self._from += bytes(self.host.sent[:self.host.sent_n])
            left -= steps


@dataclass
class SimulatedSteering:
    """Both drivers behind the real ``Gimbal``. ``wait`` lets time pass."""

    at: tuple[float, float] = (0.4, 0.1)
    seed: int = 1
    changed: tuple[dict[str, float], dict[str, float]] = field(default_factory=lambda: ({}, {}))

    def __post_init__(self) -> None:
        pan, tilt = (SimulatedDrive(n, at, self.seed + k, c)
                     for k, (n, at, c) in enumerate(zip(AXES, self.at, self.changed)))
        self.drives = (pan, tilt)
        self.gimbal = Gimbal(pan, tilt, now=lambda: pan.now, middle=(pan.middle, tilt.middle))

    def wait(self, seconds: float) -> None:
        for d in self.drives:
            d.run(seconds)

    @property
    def beam(self) -> tuple[float, float]:
        """Where the mirror really points: azimuth and elevation, rad."""
        return self.drives[0].shaft + self.gimbal.centre, 2.0 * self.drives[1].shaft
