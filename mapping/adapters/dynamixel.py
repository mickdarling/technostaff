"""The two servos under the mirror: ROBOTIS Dynamixel XL330-M288-T, by their own protocol 2.0. No package is needed.

``Bus``          asks the servos, checks what they answer
``ServoMirror``  yaw and pitch in radians. It turns, waits, and says where the glass really is
``Live``         the same without waiting, for the running picture: orders go out and readings come in all the time

Addresses and units: https://emanual.robotis.com/docs/en/dxl/x/xl330-m288/
Packets and check sums: https://emanual.robotis.com/docs/en/dxl/protocol2/

The servos themselves keep the current and the speed low, so a glass that strikes something pushes with a finger's
force. If the program dies, their watchdog stops them. Written from the maker's pages; it has never moved a real servo.
"""

from __future__ import annotations

import math
import threading
import time
from collections.abc import Callable, Sequence
from dataclasses import dataclass
from typing import Any, Protocol

HEADER = b"\xff\xff\xfd\x00"
PING, READ, WRITE, REBOOT, STATUS, SYNC_READ, SYNC_WRITE = 0x01, 0x02, 0x03, 0x08, 0x55, 0x82, 0x83
EVERYONE = 0xFE
XL330_M288 = 1200  # its model number
STEPS = 4096  # to a turn
STEP = 2.0 * math.pi / STEPS
SPEED = 0.229 * 2.0 * math.pi / 60.0  # rad/s, unit of every speed
PUSH = 214.577 * 2.0 * math.pi / 3600.0  # rad/s2, unit of the acceleration
TORQUE = 0.354  # N m for each ampere, at 5 V

ERRORS = {1: "it could not do that", 2: "it does not know that instruction", 3: "the packet arrived damaged",
          4: "the value is out of range", 5: "the data are too short", 6: "the value is over its own limit",
          7: "that cannot be written now"}
ALARMS = {0: "its supply is not between 3.7 and 6 V", 2: "it is too hot: let it cool for 20 minutes",
          4: "it had an electric shock, or too little current to start", 5: "it was held back for too long"}


@dataclass(frozen=True)
class Item:
    """One entry of the servo's table."""

    at: int
    size: int
    signed: bool = False

    def pack(self, value: int) -> bytes:
        return int(value).to_bytes(self.size, "little", signed=self.signed)

    def unpack(self, data: bytes) -> int:
        return int.from_bytes(data[:self.size], "little", signed=self.signed)


TABLE = {
    # Kept without power. They can be written only while the motor is off.
    "model": Item(0, 2), "id": Item(7, 1), "baud": Item(8, 1), "return delay": Item(9, 1), "drive mode": Item(10, 1),
    "mode": Item(11, 1), "homing": Item(20, 4, True), "hottest": Item(31, 1), "current limit": Item(38, 2),
    "speed limit": Item(44, 4),
    # Gone without power.
    "motor": Item(64, 1), "lamp": Item(65, 1), "alarms": Item(70, 1), "watchdog": Item(98, 1, True),
    "current": Item(102, 2, True), "push": Item(108, 4), "speed": Item(112, 4), "goal": Item(116, 4, True),
    "turning": Item(128, 4, True), "position": Item(132, 4, True), "supply": Item(144, 2), "heat": Item(146, 1),
}
HOLDING = 5  # the mode that goes to a position and never uses more than the current it is allowed


# --- packets ---------------------------------------------------------------------------------------------------------

def _entry(k: int) -> int:
    v = k << 8
    for _ in range(8):
        v = (v << 1 ^ 0x8005 if v & 0x8000 else v << 1) & 0xFFFF
    return v


CRC = tuple(_entry(k) for k in range(256))


def crc(data: bytes) -> int:
    v = 0
    for b in data:
        v = (v << 8 & 0xFFFF) ^ CRC[v >> 8 ^ b]
    return v


def packet(servo: int, instruction: int, parameters: bytes = b"") -> bytes:
    # A header inside the packet gets one more byte, so that nobody takes it for the start of the next one.
    body = (bytes([instruction]) + parameters).replace(HEADER[:3], HEADER[:3] + b"\xfd")
    whole = HEADER + bytes([servo]) + (len(body) + 2).to_bytes(2, "little") + body
    return whole + crc(whole).to_bytes(2, "little")


@dataclass(frozen=True)
class Heard:
    """One whole, undamaged packet."""

    servo: int
    instruction: int
    data: bytes  # what follows the instruction


def packets(buffer: bytearray) -> list[Heard]:
    """Take every complete packet out of ``buffer``. Noise and damaged packets are thrown away."""
    out: list[Heard] = []
    while True:
        start = buffer.find(HEADER)
        if start < 0:
            del buffer[:max(0, len(buffer) - 3)]  # the beginning of a header may have arrived
            return out
        del buffer[:start]
        if len(buffer) < 7:
            return out
        end = 7 + int.from_bytes(buffer[5:7], "little")
        if end > 200:  # nothing here is that long: these were not a header and a length
            del buffer[:4]
            continue
        if len(buffer) < end:
            return out
        whole = bytes(buffer[:end])
        if end < 10 or crc(whole[:-2]) != int.from_bytes(whole[-2:], "little"):
            del buffer[:4]
            continue
        del buffer[:end]
        body = whole[7:-2].replace(HEADER[:3] + b"\xfd", HEADER[:3])
        out.append(Heard(whole[4], body[0], body[1:]))


class ServoError(RuntimeError):
    """A servo did not answer, or answered that something is wrong."""


class Line(Protocol):
    """A serial line that never waits."""

    def write(self, data: bytes) -> None: ...

    def read(self) -> bytes: ...

    def close(self) -> None: ...


@dataclass
class Bus:
    """Several servos on one wire. One question at a time."""

    line: Line
    baud: int = 57600
    clock: Callable[[], float] = time.monotonic
    wait: Callable[[float], None] = time.sleep
    patience: float = 0.040  # s beyond the time on the wire. USB adapters keep short answers back for up to 16 ms

    def __post_init__(self) -> None:
        self.sent = 0.0  # when the last question had arrived
        self._buffer = bytearray()

    def on_wire(self, count: int) -> float:
        """Seconds that so many bytes take."""
        return 10.0 * count / self.baud

    def ask(self, question: bytes, answers: Sequence[int], size: int = 0) -> dict[int, bytes]:
        """Send, and collect one answer from every servo in ``answers``. Those that stay silent are missing."""
        self.line.read()  # whatever is left over from before
        self._buffer.clear()
        self.line.write(question)
        self.sent = self.clock() + self.on_wire(len(question))
        until = self.sent + self.on_wire((11 + size) * len(answers)) + self.patience
        got: dict[int, bytes] = {}
        while len(got) < len(answers):
            self._buffer += self.line.read()
            for heard in packets(self._buffer):
                if heard.instruction == STATUS and heard.servo in answers and heard.data:
                    if heard.data[0] & 0x7F:
                        raise ServoError(f"servo {heard.servo}: "
                                         f"{ERRORS.get(heard.data[0] & 0x7F, 'an error nobody knows')}")
                    got[heard.servo] = heard.data[1:]
            if len(got) < len(answers):
                if self.clock() > until:
                    break
                self.wait(0.0005)
        return got

    def _one(self, servo: int, instruction: int, parameters: bytes = b"", size: int = 0) -> bytes:
        for _ in range(3):  # a packet may be lost now and then
            got = self.ask(packet(servo, instruction, parameters), [servo], size)
            if servo in got:
                return got[servo]
        raise ServoError(f"servo {servo} does not answer. Is its 5 V supply on, and is it plugged into the board? "
                         "Out of the box both are number 1: see mirror id")

    def ping(self, servo: int) -> int:
        """Its model number."""
        return int.from_bytes(self._one(servo, PING, size=3)[:2], "little")

    def there(self, upto: int = 20) -> list[int]:
        """The numbers of all servos on the wire. Two with the same number answer at once and are not understood."""
        self.line.read()
        out = []
        for servo in range(upto):
            if servo in self.ask(packet(servo, PING), [servo], 3):
                out.append(servo)
        return out

    def get(self, servo: int, name: str) -> int:
        item = TABLE[name]
        data = self._one(servo, READ, item.at.to_bytes(2, "little") + item.size.to_bytes(2, "little"), item.size)
        return item.unpack(data)

    def put(self, servo: int, name: str, value: int) -> None:
        item = TABLE[name]
        self._one(servo, WRITE, item.at.to_bytes(2, "little") + item.pack(value))

    def put_all(self, name: str, values: dict[int, int]) -> None:
        """To several servos in one packet. None of them answers."""
        item = TABLE[name]
        self.line.write(packet(EVERYONE, SYNC_WRITE, item.at.to_bytes(2, "little") + item.size.to_bytes(2, "little")
                               + b"".join(bytes([s]) + item.pack(v) for s, v in values.items())))

    def motion(self, servos: Sequence[int]) -> tuple[float, dict[int, tuple[int, int]]]:
        """When it was, and speed and position of every servo, all from one question."""
        got = self.ask(packet(EVERYONE, SYNC_READ, (128).to_bytes(2, "little") + (8).to_bytes(2, "little")
                              + bytes(servos)), servos, 8)
        speed, place = TABLE["turning"], TABLE["position"]
        return self.sent, {s: (speed.unpack(d), place.unpack(d[4:])) for s, d in got.items() if len(d) >= 8}

    def close(self) -> None:
        self.line.close()


# --- the mirror ------------------------------------------------------------------------------------------------------

@dataclass(frozen=True)
class Axis:
    """One servo. ``zero`` is its position with the glass at rest, ``sign`` -1 if it turns the other way round."""

    servo: int
    zero: int = STEPS // 2
    sign: int = 1

    def steps(self, angle: float) -> int:
        return self.zero + self.sign * round(angle / STEP)

    def angle(self, steps: int) -> float:
        return self.sign * (steps - self.zero) * STEP


Angles = tuple[float, float]


@dataclass
class ServoMirror:
    """Both axes. ``limits`` are the largest angles in rad that anybody may ask for."""

    bus: Bus
    yaw: Axis = Axis(1)
    pitch: Axis = Axis(2)
    limits: Angles = (math.radians(60.0), math.radians(25.0))
    current: float = 0.56  # A, which makes 0.2 N m
    speed: float = 9.6  # rad/s
    push: float = 300.0  # rad/s2

    @property
    def servos(self) -> tuple[int, int]:
        return self.yaw.servo, self.pitch.servo

    def start(self, watchdog: float = 0.0) -> None:
        """Set both up and switch the motors on. The glass stays where it is.

        ``watchdog``: seconds without a word from the program after which they stop by themselves.
        """
        if self.yaw.servo == self.pitch.servo:
            raise ValueError("both axes have the same servo number")
        for servo in self.servos:
            model = self.bus.ping(servo)
            if model != XL330_M288:
                raise ServoError(f"servo {servo} is a model {model}, not an XL330-M288-T ({XL330_M288}): its currents "
                                 "and its supply are others, so this program leaves it alone")
            self.complain(servo)
            self.bus.put(servo, "watchdog", 0)  # which also clears one that has bitten
            self.bus.put(servo, "motor", 0)
            for name, value in (("drive mode", 0), ("mode", HOLDING), ("homing", 0)):
                if self.bus.get(servo, name) != value:  # this memory wears out: write only what is different
                    self.bus.put(servo, name, value)
            self.bus.put(servo, "current", round(1000.0 * self.current))
            self.bus.put(servo, "speed", max(1, round(self.speed / SPEED)))
            self.bus.put(servo, "push", max(1, round(self.push / PUSH)))
            self.bus.put(servo, "goal", self.bus.get(servo, "position"))
            self.bus.put(servo, "motor", 1)
        for servo in self.servos:  # last, or the first one's would bite while the second is set up
            self.bus.put(servo, "watchdog", min(127, math.ceil(watchdog / 0.020)))

    def complain(self, servo: int) -> None:
        alarms = self.bus.get(servo, "alarms")
        why = [text for bit, text in ALARMS.items() if alarms >> bit & 1]
        if why:
            raise ServoError(f"servo {servo} has switched itself off: {', and '.join(why)}. Then take its power away "
                             "and give it back")

    def order(self, yaw: float, pitch: float) -> None:
        """Go there. Does not wait."""
        a, b = (max(-most, min(most, v)) for v, most in zip((yaw, pitch), self.limits))
        self.bus.put_all("goal", {self.yaw.servo: self.yaw.steps(a), self.pitch.servo: self.pitch.steps(b)})

    def look(self) -> tuple[float, Angles, Angles] | None:
        """(when, angles, speeds) or None if one of them did not answer."""
        when, got = self.bus.motion(self.servos)
        if len(got) < 2:
            return None
        (vy, y), (vp, p) = got[self.yaw.servo], got[self.pitch.servo]
        speeds = self.yaw.sign * vy * SPEED, self.pitch.sign * vp * SPEED
        return when, (self.yaw.angle(y), self.pitch.angle(p)), speeds

    def turn(self, yaw: float, pitch: float, patience: float = 3.0) -> Angles:
        """Go there, wait until the glass is still, and say where it stands (``mirror_calibration.Turner``)."""
        self.order(yaw, pitch)
        until, still, last = self.bus.clock() + patience, 0, None
        while still < 4:
            self.bus.wait(0.015)
            seen = self.look()
            if seen is not None:
                _, angles, speeds = seen
                still = still + 1 if angles == last and not any(speeds) else 0
                last = angles
            if self.bus.clock() > until:
                for servo in self.servos:
                    self.complain(servo)
                raise ServoError("the mirror does not come to rest: is something loose, or in its way?")
        assert last is not None
        want = [max(-most, min(most, v)) for v, most in zip((yaw, pitch), self.limits)]
        if math.dist(last, want) > math.radians(3.0):
            raise ServoError(f"the mirror stopped {math.degrees(math.dist(last, want)):.0f} degrees short of where it "
                             "should be: something is in its way, or the glass is too heavy to one side")
        return last

    def stop(self) -> None:
        """Motors off. The glass can then be moved by hand."""
        for servo in self.servos:
            try:
                self.bus.put(servo, "watchdog", 0)
                self.bus.put(servo, "motor", 0)
            except ServoError:
                pass  # the other one still has to be told

    def close(self) -> None:
        self.stop()
        self.bus.close()


# --- for the running picture ------------------------------------------------------------------------------------------

class Live:
    """Orders out, readings in, in a thread of its own. The picture asks ``at`` where the glass will be.

    ``None`` means that nobody knows, and then nothing may be drawn through the mirror.
    """

    def __init__(self, mirror: ServoMirror, stale: float = 0.080, aside: bool = True):
        self.mirror, self.stale, self.trouble = mirror, stale, ""
        self.goal: Angles | None = None
        self.seen: tuple[float, Angles, Angles] | None = None
        self._told: Angles | None = None
        self._over = threading.Event()
        self._thread = threading.Thread(target=self._run, daemon=True) if aside else None
        if self._thread:
            self._thread.start()

    def send(self, yaw: float, pitch: float) -> None:
        self.goal = yaw, pitch

    def step(self) -> None:
        """One order and one reading."""
        goal = self.goal
        if goal is not None and goal != self._told:
            self.mirror.order(*goal)
            self._told = goal
        try:
            seen = self.mirror.look()
        except ServoError as e:
            self.trouble = str(e)
            return
        if seen is not None:
            self.seen = seen

    def _run(self) -> None:
        while not self._over.is_set():
            try:
                self.step()
            except OSError as e:  # the plug was pulled
                self.trouble = f"the line to the servos is gone ({e})"
                return
            self._over.wait(0.002)

    def at(self, when: float) -> Angles | None:
        """Where the glass will be at ``when``. It runs on at its present speed, but not past its goal."""
        seen, goal = self.seen, self._told
        now = self.mirror.bus.clock()
        if seen is None or now - seen[0] > self.stale:
            return None
        out = []
        for k in range(2):
            here = seen[1][k]
            there = here + seen[2][k] * (when - seen[0])
            if goal is not None and (goal[k] - here) * (there - goal[k]) > 0.0:
                there = goal[k]
            out.append(there)
        return out[0], out[1]

    def close(self) -> None:
        self._over.set()
        if self._thread:
            self._thread.join(1.0)
        self.mirror.close()


def name_only(bus: Bus, number: int) -> int:
    """Give the one servo on the wire a new number. Returns the old one."""
    if not 0 < number < 20:
        raise ValueError("servo numbers go from 1 to 19 here")
    found = bus.there()
    if len(found) != 1:
        raise ServoError("no servo is understood. Is its 5 V supply on? Two with the same number talk at once, so plug "
                         "in only one" if not found else
                         f"plug in only the servo that is to become number {number}. There are: "
                         f"{', '.join(map(str, found))}")
    bus.put(found[0], "motor", 0)
    if number != found[0]:
        item = TABLE["id"]  # the maker does not say under which number it answers this, so nobody waits for it
        bus.line.write(packet(found[0], WRITE, item.at.to_bytes(2, "little") + item.pack(number)))
        bus.wait(0.1)
        bus.ping(number)
    return found[0]


def open_line(port: str, baud: int) -> Any:
    """The adapter's serial port, on a Mac or on Linux."""
    try:
        from runtime.serial_line import SerialLine
    except ImportError:
        raise ValueError("this needs a Mac or Linux: Windows has no termios") from None
    return SerialLine(port, baud)
