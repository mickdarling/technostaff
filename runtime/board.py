"""A simulated interlock board: the controller's real program, with a model of the parts it switches and reads.

One step is one millisecond. The wiring follows hardware/electrical: the same names, the same faults, the same delays.
What is modelled: relay and switch with their delays, supply lines that take time to empty, a projector that needs time
to start and scans in frames, two photodiodes, and sensors that can go silent. What is not: noise on the wires, contact
bounce, and anything faster than a millisecond.
"""
from __future__ import annotations

import math
import random
from collections.abc import Callable
from dataclasses import dataclass, field

from hardware.electrical import interlock_logic as wiring
from hardware.electrical import power
from sim.flashlight_grip import Hand
from sim.knocks import Felt

from . import firmware, link, motion_chip
from .edge_strip import ACTIVE_MS, FRAME_MS, LINES_PER_MS, NONE
from .ring_node import RingNode

LEANS = 300.0  # degrees a second, when ``lean_deg`` is given another value
PULL_IN_MS, RELEASE_MS, PUMP_MS = 8, round(power.RELAY_OFF_MS), round(power.PUMP_MS)
START_MS, RIDE_MS = round(power.start_ms()[0]), round(power.ride_ms()[1])  # of each range the worse end
REST_MS = 600  # the key has to be off for so long before it can start the supply again
PACK_OHM = 0.06
MIN_V = 5.6  # below this the projector's converter gives up
SHIVER = math.radians(0.068)  # noise of an AS5047P angle sensor, one sigma, by its data sheet
OLD = 0.0016  # s: oldest reading of the mirror that the program can be looking at


@dataclass
class Projector:
    """The HD309 as far as its supply and the photodiodes can tell."""

    boot_ms: int = 4000  # unknown: to be measured
    lag_ms: int = 34  # from a new picture on HDMI to the light: two frames, assumed
    lit: bool = False  # the picture being sent has the strip at the raster's edge in it
    strip: tuple[int, ...] = ()  # and where: see edge_strip.py. Empty: along every line
    fault: str = ""  # "", "stalled": beam stands still, "stopped": no light, "slow": half the line rate, "stays lit"
    boot_light: bool = False  # shows something of its own while it starts
    on_for: int = 0
    scanned: tuple[int, ...] = ()  # the strip that the light has in it now
    _queue: list[tuple[bool, tuple[int, ...]]] = field(default_factory=list)

    def tick(self, volts: float) -> bool:
        """One millisecond. True while light leaves the module."""
        self._queue.append((self.lit, self.strip))
        shown, self.scanned = self._queue.pop(0) if len(self._queue) > self.lag_ms else (False, ())
        if volts < MIN_V:
            self.on_for, self._queue = 0, []
            return False
        self.on_for += 1
        if self.on_for < self.boot_ms:
            return self.boot_light and self.on_for > self.boot_ms // 2
        return (shown or self.fault == "stays lit") and self.fault != "stopped"


@dataclass
class Board:
    """Turn the knobs, call ``tick``, read ``status``."""

    seed: int = 1
    # Things a person can do.
    key: str = "off"
    stop_pressed: bool = False
    cover_on: bool = True
    filter_in: bool = True
    # The world.
    lean_deg: float = 0.0
    falling: bool = False
    battery_c: float | None = 24.0
    head_c: float | None = 26.0
    fan_stuck: bool = False  # the open crown's fan, which cools the projector
    open_volts: float = 15.4  # of the battery, without load
    other_amps: float = 1.0  # everything except the laser
    dock_volts: float = 0.0  # on the ferrule's contacts
    nearest_m: float = 2.5
    ambient: bool = False  # strong light on the photodiodes
    # Things that break: a name from interlock_logic.FAULTS, or one of the names below.
    broken: set[str] = field(default_factory=set)
    projector: Projector = field(default_factory=Projector)
    ring: RingNode | None = None  # the camera ring's own program; without one, its frames are made up here
    glass: Callable[[float], tuple[float, float]] | None = None  # s -> angles of a steered mirror in front of it, rad
    moved: Callable[[int], Felt] | None = None  # ms -> what its motion sensor feels, instead of ``lean_deg``
    hand: Callable[[int], Hand] | None = None  # ms -> grip switch, mirror and way ahead of a staff that may be aimed

    SENSOR_FAULTS = (*motion_chip.FAULTS, "power monitor silent", "distance sensors silent",
                     "one distance sensor missing",
                     "controller stopped", "photodiode A dead", "photodiode B dead",
                     "projector draws too much", "main loop late", "mirror sensors silent", "mirror sensors frozen",
                     "one mirror sensor in error", "mirror message repeated",
                     *wiring.AIM_PARTS)

    def __post_init__(self) -> None:
        self.motion = motion_chip.MotionChip(self.seed)
        self.program = self._new_program(self.seed)
        self.now = 0  # ms
        self.reader = link.Reader()
        self.status: link.Status | None = None
        self.to_board = bytearray()
        self.laser_v = self.switch_v = 0.0
        self.relay = False
        self.main_on = False  # the master switch
        self._powered = False
        self._key_off, self._main_until = REST_MS, 0
        self._coil_since = -10 ** 6
        self._idle_since = -10 ** 6
        self._last_pump = -10 ** 6
        self._phase = 0.0
        self._edges = [0.0, 0.0]
        self._gap_us = [10 ** 6, 10 ** 6]
        self._high_us = [0, 0]
        self._node = self._glances = 0
        self._told, self._seen = b"", (0.0, 0.0)
        self._asked, self._aimed = 0, b""
        self._shiver = random.Random(self.seed)
        self._lean = self.lean_deg
        self._pack = [0.0] * 5
        self.sent = b""  # to the computer, in this millisecond
        self.light = False  # is any light leaving the projector?

    def _new_program(self, seed: int, only_reset: bool = False) -> firmware.Program:
        self._talk = motion_chip.Talk()
        if not only_reset:
            self.motion.power_cut()
        return firmware.Program(seed, 2 if self.glass else 0, only_reset, self.hand is not None)

    # --- wiring ------------------------------------------------------------------------------------------------
    def break_part(self, name: str) -> None:
        if name not in wiring.FAULTS and name not in self.SENSOR_FAULTS:
            raise KeyError(name)
        self.broken.add(name)

    def mend(self, name: str | None = None) -> None:
        self.broken = set() if name is None else self.broken - {name}

    def _s(self, name: str, value: bool) -> bool:
        for fault in self.broken:
            value = wiring.FAULTS.get(fault, {}).get(name, value)
        return value

    def _master(self) -> None:
        """The master switch. Turning the key gives it one pulse. From then on only the controller holds it."""
        if self.key == "off":
            self._key_off += 1
        else:
            if self._key_off >= REST_MS:
                self._main_until = self.now + START_MS
            self._key_off = 0
        if self._powered and self.program.out.sys_hold:
            self._main_until = max(self._main_until, self.now + RIDE_MS)
        self.main_on = self.now < self._main_until

    def restart(self) -> None:
        """The watchdog bites: the program begins again, and its pins are let go until it does."""
        self.program = self._new_program(self.seed + self.now, only_reset=True)

    # --- one millisecond ----------------------------------------------------------------------------------------
    def tick(self) -> None:
        self.now += 1
        self.sent = b""
        self._master()
        if not self.main_on:
            if self._powered:  # the supply has gone: everything forgets
                self._powered = False
                self.program = self._new_program(self.seed + self.now)
            self._electrics(False, False)
            self._light()
            self.status = None
            self.to_board.clear()
            return
        if not self._powered:
            self._powered = True
            self.program = self._new_program(self.seed + self.now)
        out = self.program.out
        self._electrics(bool(out.solid), bool(out.pump))
        self._light()
        if "controller stopped" in self.broken:  # pins keep their level, but the pulses end by themselves
            out.pump = 0
            return
        if "main loop late" in self.broken and self.now % 8:
            out.pump = 0
            return
        self._pins()
        from_ring = self._ring() + self._mirror() + self._aim()
        sent = self.sent = self.program.tick(self.now, bytes(self.to_board[:23]), from_ring)
        del self.to_board[:23]  # 230,400 baud
        for kind, payload in self.reader.feed(sent):
            if kind == link.STATUS:
                self.status = link.read_status(payload)

    def run(self, ms: int) -> None:
        for _ in range(ms):
            self.tick()

    def _electrics(self, solid: bool, pump: bool) -> None:
        main = self.main_on
        arm = self._s("key_arm", self.key == "arm") and main
        stop_1, stop_2 = self._s("stop_1", not self.stop_pressed), self._s("stop_2", not self.stop_pressed)
        if self._s("pulse", pump):
            self._last_pump = self.now
        pumped = self.now - self._last_pump < PUMP_MS
        if arm and stop_1 and pumped:
            self._idle_since = self.now
            if self.now - self._coil_since >= PULL_IN_MS:
                self.relay = True
        else:
            self._coil_since = self.now
            if self.now - self._idle_since >= RELEASE_MS:
                self.relay = False
        gate = self._s("gate", self._s("solid", solid) and arm and stop_2 and self._s("cover_b", self.cover_on))
        closed = main and self._s("switch", gate)
        contacts = self._s("relay_1", self.relay) and self._s("relay_2", self.relay)
        self.switch_v = self.pack_v if closed else self.switch_v * 0.5
        if closed and contacts:
            self.laser_v = self.pack_v
        else:  # the projector empties the line to 5.6 V within a millisecond, a resistor drains the rest
            self.laser_v = min(self.laser_v, MIN_V) * math.exp(-1 / 44)
        self.arm_v = arm

    @property
    def load_a(self) -> float:
        return self.other_amps + self.laser_a if self.main_on else 0.0

    @property
    def charge_a(self) -> float:
        """What the dock sends: at most 2 A, and less once the battery comes near the dock's own voltage."""
        if self.dock_volts < 12.0:
            return 0.0
        return min(power.CHARGE_A, max(0.0, (self.dock_volts - self.open_volts) / PACK_OHM + self.load_a))

    @property
    def pack_a(self) -> float:
        """Out of the battery, or into it if below zero. The shunt sees both."""
        return self.load_a - self.charge_a

    @property
    def pack_v(self) -> float:
        return self.open_volts - PACK_OHM * self.pack_a

    @property
    def laser_a(self) -> float:
        if self.laser_v < MIN_V or not self.projector.on_for:
            return 0.0
        watts = 5.5 if self.light else 3.5
        return (1.6 if "projector draws too much" in self.broken else watts / 0.9 / self.laser_v)

    def _light(self) -> None:
        self.light = self.projector.tick(self.laser_v)
        kind = self.projector.fault
        self._phase = (self._phase + 1) % FRAME_MS
        seen = self._pulses() if self.light and self._phase < ACTIVE_MS else 0.0  # share of these lines with a pulse
        scanning = seen > 0.0
        rate = seen * LINES_PER_MS * (0.5 if kind == "slow" else 1.0)
        for i, name in enumerate("AB"):
            dead = f"photodiode {name} dead" in self.broken
            standing = (self.light and kind == "stalled") or self.ambient
            if dead or (not scanning and not standing):
                self._gap_us[i], self._high_us[i] = self._gap_us[i] + 1000, 0
            elif standing:
                self._gap_us[i], self._high_us[i] = self._gap_us[i] + 1000, self._high_us[i] + 1000
            else:
                self._gap_us[i], self._high_us[i] = round(1000 / rate), 0
                self._edges[i] += rate  # the timer goes on counting when the program is late

    def _pulses(self) -> float:
        """The share of the lines in this millisecond whose end is lit."""
        strip = self.projector.scanned
        if not strip:
            return 1.0
        n, a, b = len(strip), self._phase, min(self._phase + 1.0, ACTIVE_MS)
        lit = sum(max(0.0, min(b, (j + 1) * ACTIVE_MS / n) - max(a, j * ACTIVE_MS / n))
                  for j, end in enumerate(strip) if end != NONE)
        return lit / (b - a)

    def _pins(self) -> None:
        p, n = self.program.pins, self.now
        p.key_run = self.key in ("run", "arm")
        p.key_arm = self.arm_v
        p.stop1_ok = self.arm_v and self._s("stop_1", not self.stop_pressed)
        p.stop2_ok = self.arm_v and self._s("stop_2", not self.stop_pressed)
        p.cover_ok = self._s("cover_a", self.cover_on)
        p.filter_ok = self.filter_in
        p.relay_nc = not (self._s("relay_1", self.relay) or self._s("relay_2", self.relay))
        for i in range(2):
            p.light[i].edges, p.light[i].gap_us, p.light[i].high_us = (
                int(self._edges[i]), min(self._gap_us[i], 2 ** 30), min(self._high_us[i], 2 ** 30))
            self._edges[i] %= 1.0
        p.motion_new = n % 5 == 0 and motion_chip.converse(self._talk, self.motion, self._moves(), self.broken, p)
        p.power_new = n % 5 == 4 and "power monitor silent" not in self.broken
        if n % 5 == 1:
            self._pack = [self.pack_v, self.switch_v, self.laser_v, self.laser_a, self.pack_a]
        if p.power_new:
            p.pack_mv, p.switch_mv, p.laser_mv, p.laser_ma, p.pack_ma = (round(1000 * v) for v in self._pack)
            p.laser_mv = round(1000 * self.laser_v)
        p.battery_dc = firmware.TEMP_BAD if self.battery_c is None else round(10 * self.battery_c)
        p.head_dc = firmware.TEMP_BAD if self.head_c is None else round(10 * self.head_c)
        self.program.host.dock_mv = round(1000 * self.dock_volts)

    def _moves(self) -> Felt:
        if self.moved:
            return self.moved(self.now)
        was, most = self._lean, LEANS * 0.005
        self._lean += min(max(self.lean_deg - was, -most), most)
        a, size = math.radians(self._lean), 0.05 if self.falling else 1.0
        return Felt(a, (-size * math.sin(a), 0.0, size * math.cos(a)),
                    (0.0, math.radians(self._lean - was) / 0.005, 0.0))

    def _mirror(self) -> bytes:
        """Two sensors on the glass itself. A reading is between 0.6 and 1.6 ms old when it counts: 0.1 in the sensor,
        0.5 on the line, and up to 1 until the program looks. The worst of that is assumed here."""
        if self.glass is None or "mirror sensors silent" in self.broken:
            return b""
        if "mirror message repeated" in self.broken and self._told:
            return self._told
        self._glances += 1
        if "mirror sensors frozen" not in self.broken or not self._told:
            turn = self.glass(max(0.0, self.now / 1000 - OLD))
            self._seen = turn[0] + self._shiver.gauss(0.0, SHIVER), turn[1] + self._shiver.gauss(0.0, SHIVER)
        self._told = link.mirror(self._glances, self._seen, 1 if "one mirror sensor in error" in self.broken else 3)
        return self._told

    def _aim(self) -> bytes:
        """Grip switch, resting mirror and the sensor that looks straight ahead, a hundred times a second."""
        if self.hand is None or self.now % 10 != 7 or "grip and rest silent" in self.broken:
            return b""
        if "grip and rest message repeated" in self.broken and self._aimed:
            return self._aimed
        h = self.hand(self.now)
        grip, rest, ahead = list(h.grip), list(h.stowed), h.ahead_m
        for i, one in enumerate("AB"):
            closed = grip[i] or f"grip contact {one} welded" in self.broken
            grip[i] = closed and f"grip wire {one} cut" not in self.broken
        rest[0] = rest[0] or "rest magnet sensor stuck" in self.broken
        self._asked += 1
        self._aimed = link.hand(self._asked, grip, rest, None if "distance ahead silent" in self.broken else ahead)
        return self._aimed

    def _ring(self) -> bytes:
        """The camera ring's own processor reports the nearest distance 50 times a second."""
        if self.ring is not None:
            return self.ring.tick()[0]
        if self.now % 20 or "distance sensors silent" in self.broken:
            return b""
        self._node += 1
        return link.distances(self._node, 7 if "one distance sensor missing" in self.broken else 8, self.nearest_m)
