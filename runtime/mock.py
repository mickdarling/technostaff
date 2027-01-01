"""A simulated staff in a simulated room, behind the same interfaces as the real one.

The world moves only when ``advance`` is called, in steps of a millisecond, and every random number comes from one seed.
So a run can be repeated exactly. The interlock board inside runs the real firmware (runtime/board.py).

The truth stays in here: the staff as built, the sway, where the heads are. The software under test sees only what the
interfaces return. Tests compare the two.
"""
from __future__ import annotations

import math
import random
from collections import deque
from collections.abc import Callable
from dataclasses import dataclass, field

from sim.calibration import random_build
from sim.open_crown import GEN1 as CROWN
from sim.room import Scene, default_room
from sim.stabilize import Sway
from sim.staff import Pose, RingCamera, Staff, StaffParams, aim, tilted, upright
from sim.structured_light import Correspondence, Scanner, pattern_count, scan_seconds
from sim.trades import LOADS_W
from sim.vec import Rigid, Vec, along, azel, direction, dist, segment_distance, sub, unit

from . import hal
from .board import Board
from .drives import SimulatedSteering

HEAD_RADIUS = 0.12
RING_LATENCY = 0.045  # exposure, readout, detection, tracking
HOME = Rigid()


@dataclass
class Person:
    """Someone in the room, in the staff's home frame. ``path`` gives the middle of the head at a time."""

    name: str
    path: Callable[[float], Vec]
    looks_at: Vec | None = None

    def head(self, t: float) -> Vec:
        return self.path(t)


def standing(name: str, x: float, y: float, eye: float = 1.62, looks_at: Vec | None = None) -> Person:
    return Person(name, lambda t: (x, y, eye), looks_at)


def walking(name: str, a: tuple[float, float], b: tuple[float, float], speed: float = 1.2, eye: float = 1.62,
            start: float = 0.0) -> Person:
    """Back and forth between two places for ever."""
    length = math.dist(a, b)

    def path(t: float) -> Vec:
        s = max(0.0, t - start) * speed % (2 * length)
        s = (s if s <= length else 2 * length - s) / length
        return a[0] + s * (b[0] - a[0]), a[1] + s * (b[1] - a[1]), eye

    return Person(name, path)


# Node -> (watts it makes in normal use, K/W to the next node, J/K). The last one gives its heat to the room.
# Resistances are fitted so that normal use ends at the temperatures of docs/THERMAL_SPINE.md; the rest is estimate.
HEAT = {"computer": (LOADS_W["compute module (CM5)"], 1.9, 60.0),
        "accelerator": (LOADS_W["neural accelerator (Hailo-8)"], 2.4, 25.0),
        "spine": (0.0, 1.35, 250.0)}


@dataclass
class MockStaff:
    seed: int = 1
    base_xy: tuple[float, float] = (2.6, 2.2)
    people: list[Person] = field(default_factory=list)
    sway: Sway | None = field(default_factory=Sway)
    room_c: float = 22.0
    spread: float = 0.6  # how badly it is built, as a share of the tolerances
    stride: int = 32  # camera pixels between two samples of a scan; 15 is the careful setting
    boot_ms: int = 400
    scene: Scene = field(default_factory=default_room)
    design: StaffParams = field(default_factory=StaffParams)  # as drawn. For the open crown: GEN1.params
    steering: str = "sum"  # "program" turns the open crown's mirror with the motor drivers' own C: runtime/drives.py

    def __post_init__(self) -> None:
        self.rng = random.Random(self.seed)
        self.nominal = Staff(self.design)
        self.truth = Staff(random_build(self.nominal.params, self.seed, self.spread))
        self.ring_model = RingCamera(self.nominal.params)
        self.base = upright(self.base_xy)
        self.board = Board(seed=self.seed, head_c=self.room_c + 3, battery_c=self.room_c + 2)
        self.board.projector.boot_ms = self.boot_ms
        self.ms = 0
        self.az, self.el, self.goal, self.speed = 0.0, 0.1, (0.0, 0.1), 0.0
        self.stuck_axis = False
        self.motors: SimulatedSteering | None = None
        if self.steering == "program":
            self.motors = SimulatedSteering((-0.3, 0.05), self.seed)
            self.az, self.el = self.motors.beam
        self.blind = False
        self.miss_rate = 0.0
        self.shown: deque[tuple[float, hal.DrawList]] = deque(maxlen=8)  # type: ignore[name-defined]
        self.temperatures = {name: self.room_c for name in HEAT}
        self.heat_load = 1.0
        self.fan_share = 0.3
        self.carried = False
        self._first = 0
        self.dolly: Callable[[float], hal.CameraPose] | None = None
        self._from_board = bytearray()
        self._pack_wh = 0.0
        self._motion: list[hal.MotionSample] = []
        self._looks: deque[tuple[float, hal.Look]] = deque()
        self._eyes: deque[tuple[float, hal.EyesInBeam]] = deque()
        self._bias = (math.radians(0.3), math.radians(-0.2))
        self.board.other_amps = 1.35
        self.set_charge(1.0)
        self.closest = math.inf  # least distance so far from a lit ray to the surface of a head
        self.checked_rays = 0
        self.devices = hal.Devices(
            clock=self, projector=_Out(self), gimbal=self.motors.gimbal if self.motors else _Gimbal(self),
            ring=_Ring(self), beam_camera=_Beam(self), scanner=_Patterns(self), motion=_Motion(self),
            safety=_Port(self), thermometers=_Heat(self), fan=_Fan(self), tracker=_Tracker(self), wait=self.advance,
            simulated=True)

    # --- time --------------------------------------------------------------------------------------------------
    def now(self) -> float:
        return self.ms / 1000

    def lean(self, t: float) -> tuple[float, float]:
        if self.sway is None:
            return 0.0, 0.0
        return self.sway.lean(t)

    def pose(self, t: float) -> Rigid:
        """The staff's true place in its home frame."""
        x, y = self.lean(t)
        return tilted(HOME, (x, y, 0.0))

    def advance(self, seconds: float) -> None:
        for _ in range(round(seconds * 1000)):
            self._millisecond()

    def _millisecond(self) -> None:
        self.ms += 1
        t, b = self.now(), self.board
        lean = self.lean(t)
        if not self.carried and not b.falling:
            b.lean_deg = math.degrees(math.hypot(*lean))
        heads = [p.head(t) for p in self.people]
        if self.ms % 20 == 0:  # each of the eight sensors sees some of its 45 degrees, up to 4 m
            b.nearest_m = min([math.dist(h[:2], (0.0, 0.0)) - 0.2 for h in heads] + [4.0])
        b.tick()
        self._from_board += b.sent
        self._turn()
        if self.sway is not None:
            (rx, ry), (bx, by) = self.sway.rate(t), self._bias
            noise = math.radians(0.05)
            rate = (rx + bx + self.rng.gauss(0, noise), ry + by + self.rng.gauss(0, noise))
            self._motion.append(hal.MotionSample(t, rate, lean))
        if self.ms % 17 == 0:
            self._photograph(t, heads)
        if self.ms % 100 == 0:
            self._warm(0.1)
        if self.shown and self.ms % 17 == 8:
            self._judge(t, heads)

    def left(self) -> tuple[float, float]:
        """How far pan and tilt still have to go. In the open crown the mirror's travel has two ends."""
        pan = math.remainder(self.goal[0] - self.az, 2 * math.pi)
        if self.design.fins:
            at = CROWN.reach(self.az)
            pan = CROWN.reach(self.goal[0], at) - at
        return pan, self.goal[1] - self.el

    def _turn(self) -> None:
        if self.motors:
            self.motors.wait(1e-3)
            was, (self.az, self.el) = (self.az, self.el), self.motors.beam
            self.speed = 1e3 * math.hypot(self.az - was[0], self.el - was[1])
            return
        if self.stuck_axis:
            self.speed = 0.0
            return
        left = self.left()
        far = max(abs(left[0]), abs(left[1]))
        top = min(math.radians(110), math.sqrt(2 * math.radians(1500) * far), self.speed + math.radians(1.5))
        self.speed = top if far > 1e-6 else 0.0
        if far > 1e-6:
            share = min(1.0, top * 1e-3 / far)
            self.az += share * left[0]
            self.el += share * left[1]

    # --- senses -------------------------------------------------------------------------------------------------
    def _photograph(self, t: float, heads: list[Vec]) -> None:
        if self.blind:
            return
        place, ring, seen = self.pose(t), self.ring_model, []
        for k, (person, head) in enumerate(zip(self.people, heads)):
            if self.rng.random() < self.miss_rate:
                continue
            at = place.inv_point(head)
            centre = ring.centres[ring.project(at)[0]]
            az, el = azel(sub(at, centre))
            bearing = direction(az + self.rng.gauss(0, 3e-3), el + self.rng.gauss(0, 3e-3))
            facing = unit(sub(person.looks_at, head)) if person.looks_at else None
            seen.append(hal.Head(k, centre, bearing, dist(at, centre) + self.rng.gauss(0, 0.03), facing))
        ax, ay = self.lean(t)
        lean = (ax + self.rng.gauss(0, 0.4e-3), ay + self.rng.gauss(0, 0.4e-3))
        self._looks.append((t + RING_LATENCY, hal.Look(t, tuple(seen), lean)))
        optics = self.truth.at(self.true_pose())
        spots = []
        for head in heads:
            px = optics.project(place.inv_point(head))
            if px and optics.in_raster(px[0], px[1]):
                spots.append((px[0] + self.rng.gauss(0, 2), px[1] + self.rng.gauss(0, 2)))
        self._eyes.append((t + 0.030, hal.EyesInBeam(t, tuple(spots))))

    def true_pose(self) -> Pose:
        return aim(self.az, self.el)

    def _warm(self, dt: float) -> None:
        on = self.board.main_on
        total = 0.0
        temp = self.temperatures
        for name, (watts, k_per_w, joule_per_k) in HEAT.items():
            made = watts * self.heat_load if on else 0.0
            if name != "spine":
                flow = (temp[name] - temp["spine"]) / k_per_w
                temp[name] += dt * (made - flow) / joule_per_k
                total += flow
            else:
                out = (temp[name] - self.room_c) / (k_per_w * (1.15 - 0.5 * self.fan_share))
                temp[name] += dt * (total - out) / joule_per_k
        b = self.board
        if b.head_c is not None:
            # The open crown's ribbed neck, from sim/thermal_fin_crown.py: with a picture, with a black one, and with
            # the distance sensors alone. Its fan runs from the laser's supply.
            light, black = (14.0, 10.1) if b.fan_stuck else (6.5, 5.0)
            goal = self.room_c + (light if b.light else black if b.laser_v > 5 else 6.0)
            b.head_c += dt * (goal - b.head_c) / 240
        full = 144.0 * 0.85
        self._pack_wh = min(full, self._pack_wh - dt / 3600 * b.pack_v * b.pack_a)
        b.open_volts = open_volts(self._pack_wh / full)

    def set_charge(self, share: float) -> None:
        self._pack_wh = share * 144.0 * 0.85
        self.board.open_volts = open_volts(share)

    # --- the judge -----------------------------------------------------------------------------------------------
    def _judge(self, t: float, heads: list[Vec]) -> None:
        """Follow the light that really leaves the projector, and measure how near it comes to a head."""
        if not self.board.light or not heads:
            return
        picture = next((p for sent, p in reversed(self.shown) if t - sent >= self.board.projector.lag_ms / 1000), None)
        if picture is None or picture.black:
            return
        optics, place, proj = self.truth.at(self.true_pose()), self.pose(t), self.truth.proj
        some = max(1, len(picture.light) // 600)  # of a finely divided picture, other places every time
        self._first = (self._first + 1) % some
        for index in range(self._first, len(picture.light), some):
            if picture.light[index] <= 0:
                continue
            i, j = index % picture.cols, index // picture.cols
            ray = optics.trace((i + 0.5) * proj.width / picture.cols, (j + 0.5) * proj.height / picture.rows)
            if ray is None:
                continue
            a = place.point(ray[0])
            b = along(a, place.dir(ray[1]), 8.0)
            self.checked_rays += 1
            for head in heads:
                self.closest = min(self.closest, segment_distance(a, b, head, head) - HEAD_RADIUS)


def open_volts(share: float) -> float:
    """Resting voltage of the battery at a state of charge. From typical curves of nickel-rich 21700 cells."""
    from .thermal_power import CELL_CURVE, SERIES

    share = min(1.0, max(0.0, share))
    for (s0, v0), (s1, v1) in zip(CELL_CURVE, CELL_CURVE[1:]):
        if share <= s1:
            return SERIES * (v0 + (v1 - v0) * (share - s0) / (s1 - s0))
    return SERIES * CELL_CURVE[-1][1]


# --- one small driver for each interface --------------------------------------------------------------------

@dataclass
class _Driver:
    staff: MockStaff


class _Out(_Driver):
    def show(self, picture) -> None:
        self.staff.shown.append((self.staff.now(), picture))
        self.staff.board.projector.lit = picture.pilot and not picture.black
        self.staff.board.projector.strip = picture.strip


class _Gimbal(_Driver):
    def move(self, azimuth: float, elevation: float) -> None:
        self.staff.goal = (azimuth, elevation)

    def read(self) -> hal.Turned:
        s, step = self.staff, 2 * math.pi / 16384  # 14-bit encoders; tilt moves the beam twice as far
        az, el = round(s.az / step) * step, round(s.el / (2 * step)) * 2 * step
        return hal.Turned(az, el, s.speed, max(map(abs, s.left())) < 1e-3)


class _Ring(_Driver):
    def look(self) -> hal.Look | None:
        s, newest = self.staff, None
        while s._looks and s._looks[0][0] <= s.now():
            newest = s._looks.popleft()[1]
        return newest


class _Beam(_Driver):
    def look(self) -> hal.EyesInBeam | None:
        s, newest = self.staff, None
        while s._eyes and s._eyes[0][0] <= s.now():
            newest = s._eyes.popleft()[1]
        return newest


class _Motion(_Driver):
    def read(self) -> list[hal.MotionSample]:
        got, self.staff._motion = self.staff._motion, []
        return got


class _Port(_Driver):
    def write(self, data: bytes) -> None:
        self.staff.board.to_board += data

    def read(self) -> bytes:
        got = bytes(self.staff._from_board)
        self.staff._from_board.clear()
        return got


class _Heat(_Driver):
    def read(self) -> dict[str, float | None]:
        return {name: round(v, 1) for name, v in self.staff.temperatures.items()}


class _Fan(_Driver):
    def set(self, share: float) -> None:
        self.staff.fan_share = min(1.0, max(0.0, share))


class _Tracker(_Driver):
    def look(self) -> hal.CameraPose | None:
        return self.staff.dolly(self.staff.now()) if self.staff.dolly else None


class _Patterns(_Driver):
    """The stripe patterns and the matching are simulated pixel by pixel in sim/structured_light.py."""

    seconds = scan_seconds(1)
    patterns = pattern_count()

    def capture(self, pose: Pose) -> list[Correspondence]:
        s = self.staff
        if not s.board.light:
            return []  # nothing to photograph
        if not hasattr(self, "_scan"):
            self._scan = Scanner(s.scene, s.truth, s.ring_model, s.base, s.stride, s.seed)
        return self._scan.capture(pose)
