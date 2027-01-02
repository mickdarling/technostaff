"""The camera ring's own C program, compiled for this computer, with eight simulated distance sensors.

As with the interlock, there is no second version in Python: firmware/ring_node/ is what the tests run. With
``feet=7`` it is built for a staff with a floor mirror, with seven more sensors on the tube that look down (#101).
"""
from __future__ import annotations

import ctypes as ct
import re
from dataclasses import dataclass, field
from functools import lru_cache
from pathlib import Path

from . import firmware
from .firmware import U32

SOURCE = Path(__file__).resolve().parents[1] / "firmware" / "ring_node"
LOGIC = ("ring.c", "../interlock_mcu/link.c", "port_host/port.c")
SENSORS, ZONES = 8, 16
FEET = 7  # of the floor watch, with a floor mirror
SENSOR_HZ = 15.0

# --- the bus --------------------------------------------------------------------------------------------------
BUS_HZ = 400_000  # the most the multiplexer, a TCA9548A, allows
FIRMWARE_BYTES = 0x15000  # what ST's driver writes into each sensor at every start
START_REST_S = 0.35  # by estimate: its waits, settings and calibration data


def reading_bytes(zones: int) -> int:
    """Size of one reading with ST's driver set to three results: number of targets, distance and status."""
    return 4 + (12 + 4) + (4 + 4) + (zones + 4) + (2 * zones + 4) + (zones + 4) + 20


def bus_share(zones: int = ZONES, hz: float = SENSOR_HZ, bus_hz: float = BUS_HZ, sensors: int = SENSORS) -> float:
    """How much of the bus the sensors need, without the questions whether a reading is ready."""
    return sensors * hz * 9 * (reading_bytes(zones) + 4) / bus_hz


def start_s(bus_hz: float = BUS_HZ) -> float:
    """Time to load one sensor."""
    return 9 * FIRMWARE_BYTES / bus_hz + START_REST_S


# --- the program ----------------------------------------------------------------------------------------------
Zone = firmware._struct("Zone", [("targets", ct.c_uint8), ("status", ct.c_uint8), ("mm", ct.c_int16)])
Motion = firmware._struct("Motion", [("at_us", U32), ("gyro", ct.c_int16 * 3), ("accel", ct.c_int16 * 3)])


def _host(count: int) -> type[ct.Structure]:
    return firmware._struct(f"Host{count}", [
        ("eyes_us", ct.c_uint64), ("busy_us", ct.c_uint64), ("start_us", U32 * count), ("absent", U32 * count),
        ("mute", U32 * count),
        *((n, U32) for n in ("period_us", "bus_hz", "read_bytes", "first_ms", "motion_n", "command_n")),
        ("zone", (Zone * ZONES) * count), ("motion", Motion * 8), ("command", ct.c_uint8 * 64),
        *((n, U32) for n in ("interlock_n", "computer_n", "lamps", "fed", "resets")),
        ("interlock", ct.c_uint8 * 64), ("computer", ct.c_uint8 * 256), ("started_at", ct.c_uint64 * count),
        ("running", U32 * count), ("made", U32 * count), ("taken", U32 * count), ("held", (Zone * ZONES) * count)])


Host = _host(SENSORS)
HOSTS = {0: Host, FEET: _host(SENSORS + FEET)}
# What the sensors of the floor watch see of the empty floor: the ring node's own table, as a reading.
EMPTY_FLOOR = [(1, 5, int(mm)) for mm in re.findall(r"^    \{(\d+),", (SOURCE / "feet.h").read_text(), re.M)]


@lru_cache(maxsize=2)
def library(feet: int = 0) -> ct.CDLL:
    flags = (*firmware.FLAGS, f"-DRING_FEET={feet}u") if feet else firmware.FLAGS
    lib = ct.CDLL(str(firmware.build(SOURCE, LOGIC, flags, name=f"ring{feet or ''}")))
    for name in ("ring_setting_name", "ring_setting_text"):
        getattr(lib, name).restype = ct.c_char_p
        getattr(lib, name).argtypes = [U32]
    for name in ("ring_setting", "host_sizeof"):
        getattr(lib, name).restype = U32
        getattr(lib, name).argtypes = [U32]
    lib.ring_nearest.restype = lib.ring_foot.restype = U32
    return lib


@lru_cache(maxsize=1)
def settings() -> dict[str, tuple[int, str]]:
    """Setting -> its value and what it means, as the C table has them."""
    lib = library()
    out: dict[str, tuple[int, str]] = {}
    while (name := lib.ring_setting_name(len(out))) != b"?":
        out[name.decode()] = (lib.ring_setting(len(out)), lib.ring_setting_text(len(out)).decode())
    return out


def nearest(zones: list[tuple[int, int, int]], doubt: int = 0) -> tuple[int, int]:
    """One reading, as (targets, status, mm) for each zone. Returns the nearest in mm, and which zones were in doubt."""
    c_zones = (Zone * ZONES)(*(Zone(*z) for z in zones))
    c_doubt = ct.c_uint16(doubt)
    return library().ring_nearest(c_zones, ct.byref(c_doubt)), c_doubt.value


def foot(zones: list[tuple[int, int, int]], doubt: int = 0) -> tuple[int, int]:
    """One reading of a sensor of the floor watch. Returns the distance it reports from the staff's axis in mm, less the
    allowance for a head, and which zones were in doubt."""
    c_zones = (Zone * ZONES)(*(Zone(*z) for z in zones))
    c_doubt = ct.c_uint16(doubt)
    return library().ring_foot(c_zones, ct.byref(c_doubt)), c_doubt.value


@dataclass
class RingNode:
    """The processor and its eight sensors. ``tick`` runs one millisecond."""

    distance_m: list[float] = field(default_factory=lambda: [2.5] * SENSORS)  # 4 m or more: nothing in sight
    absent: set[int] = field(default_factory=set)  # sensors that do not answer
    mute: set[int] = field(default_factory=set)  # sensors that answer but never have a reading
    stalled: bool = False  # the sensor core hangs
    quick: bool = False  # load the sensors in no time, for tests about something else
    first_ms: int = 0
    feet: int = 0  # sensors that look at the floor: 0, or FEET with a floor mirror. Numbered after the crown's eight
    floor: dict[int, list[tuple[int, int, int]]] = field(default_factory=dict)  # what one of them sees, if not the
    # empty floor: targets, status and mm for each zone

    def __post_init__(self) -> None:
        self.lib = library(self.feet)
        host = HOSTS[self.feet]
        if self.lib.host_sizeof(0) != ct.sizeof(host):
            raise RuntimeError("the C structures have changed")
        self.memory = (ct.c_uint8 * self.lib.host_sizeof(1))()
        self.host = host(period_us=round(1e6 / SENSOR_HZ), bus_hz=BUS_HZ, read_bytes=reading_bytes(ZONES),
                         first_ms=self.first_ms)
        self.host.start_us[:] = [1000 if self.quick else round(1e6 * start_s())] * (SENSORS + self.feet)
        self.now = 0
        self._seen: tuple = ()
        self.lib.host_start(ct.byref(self.memory), ct.byref(self.host))

    def tick(self, from_computer: bytes = b"", motion: list | None = None) -> tuple[bytes, bytes]:
        """Returns what went to the interlock and what went to the computer."""
        h = self.host
        self.now += 1
        world = (*self.distance_m, *sorted(self.absent), None, *sorted(self.mute), None,
                 *((k, tuple(v)) for k, v in sorted(self.floor.items())))
        if world != self._seen:
            self._seen = world
            for i, d in enumerate(self.distance_m):
                seen = d < 4.0
                for z in range(ZONES):
                    one = seen and z == 5  # somebody fills one zone of the sixteen
                    h.zone[i][z] = Zone(int(one), 5 if one else 255, round(1000 * d) if one else 0)
            for k in range(self.feet):
                for z, reading in enumerate(self.floor.get(k, EMPTY_FLOOR)):
                    h.zone[SENSORS + k][z] = Zone(*reading)
            for i in range(SENSORS + self.feet):
                h.absent[i], h.mute[i] = int(i in self.absent), int(i in self.mute)
        h.command_n = min(64, len(from_computer))
        if h.command_n:
            ct.memmove(h.command, from_computer, h.command_n)
        for k, sample in enumerate((motion or [])[:8]):
            h.motion[k] = Motion(sample[0], (ct.c_int16 * 3)(*sample[1]), (ct.c_int16 * 3)(*sample[2]))
        h.motion_n = min(8, len(motion or []))
        self.lib.host_tick(ct.byref(self.memory), ct.byref(h), U32(self.now), U32(int(self.stalled)))
        return (bytes(h.interlock[:h.interlock_n]) if h.interlock_n else b"",
                bytes(h.computer[:h.computer_n]) if h.computer_n else b"")
