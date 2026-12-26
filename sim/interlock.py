"""Real-time person/face blanking and the emission interlock.

Defence in depth, in order of trust:

1. Passive: a fixed filter keeps the raster inside Class 2 (``eyesafety``).
2. Hardware: a safety MCU cuts module power on any fault, no vision involved.
3. This file: vision keeps the beam off faces. It improves comfort and margin.
   It is never the reason the staff is safe; cameras are not safety-rated.

Every rule fails dark. Old, missing or contradictory data means less light.
"""

from __future__ import annotations

import math
import random
from dataclasses import dataclass, field
from enum import Enum

from .staff import Optics, RingCamera
from .vec import Rigid, Vec, along, azel, direction, dist, segment_distance


@dataclass(frozen=True)
class SafetyConfig:
    head_radius: float = 0.12
    shoulder_margin: float = 0.05
    max_head_speed: float = 2.5  # m/s, brisk indoor movement
    bearing_sigma: float = 4e-3  # rad
    range_error: float = 0.30  # fractional, from apparent head size
    sigmas: float = 3.0
    stale_after: float = 0.150  # s without a fresh detector result -> dark
    track_memory: float = 0.40  # s a vanished person keeps a growing zone
    clear_time: float = 0.50  # s of clean detections before light returns
    near_field: float = 0.60  # m, anyone closer -> dark
    max_slew: float = math.radians(120)  # output beam, rad/s
    max_lean: float = math.radians(12)
    max_temperature: float = 60.0


@dataclass(frozen=True)
class Detection:
    """One head as the ring sees it: a bearing and a rough range."""

    person: int
    origin: Vec  # camera centre, room frame
    bearing: Vec  # unit, room frame
    range: float
    captured: float


@dataclass(frozen=True)
class Zone:
    """Capsule of space no ray may enter: the head could be anywhere inside."""

    near: Vec
    far: Vec
    radius: float

    def blocks(self, origin: Vec, end: Vec) -> bool:
        return segment_distance(origin, end, self.near, self.far) < self.radius


def exclusion_zone(det: Detection, now: float, hold: float, cfg: SafetyConfig) -> Zone:
    """Worst-case head volume until ``now + hold``, when the next mask lands.

    Along the bearing it spans the range uncertainty. Its radius adds how far a
    head can move since the shutter opened to the bearing noise at that range.
    """
    age = now + hold - det.captured
    lo = det.range / (1.0 + cfg.range_error)
    hi = det.range / (1.0 - cfg.range_error)
    radius = (cfg.head_radius + cfg.shoulder_margin + cfg.max_head_speed * age
              + cfg.sigmas * cfg.bearing_sigma * hi)
    return Zone(along(det.origin, det.bearing, lo), along(det.origin, det.bearing, hi), radius)


class State(Enum):
    OFF = "off"  # not armed
    EMIT = "emit"
    HOLD = "hold"  # dark, recovers by itself
    FAULT = "fault"  # dark, latched until a person re-arms it


@dataclass(frozen=True)
class Inputs:
    """Everything the safety MCU and vision report for one frame."""

    now: float
    detector_time: float  # capture time of the newest detector result
    detections: tuple[Detection, ...] = ()
    slew: float = 0.0  # output beam rate, rad/s
    lean: float = 0.0  # rad from vertical
    nearest_tof: float = 9.0  # m, independent proximity ring
    temperature: float = 30.0
    module_ok: bool = True  # MEMS feedback fault line
    shroud_closed: bool = True
    estop: bool = False


@dataclass(frozen=True)
class Command:
    state: State
    beam_on: bool
    zones: tuple[Zone, ...]
    reason: str


@dataclass
class _Track:
    detection: Detection
    last_seen: float


@dataclass
class Interlock:
    """Turns sensor inputs into a per-frame decision: dark, or light with holes."""

    cfg: SafetyConfig = SafetyConfig()
    frame_time: float = 1 / 60
    state: State = State.OFF
    reason: str = "not armed"
    _tracks: dict[int, _Track] = field(default_factory=dict)
    _clear_since: float | None = None

    def arm(self) -> None:
        """Deliberate human action. The only way out of OFF or FAULT."""
        self.state, self.reason, self._clear_since = State.HOLD, "arming", None
        self._tracks.clear()

    def _fault(self, x: Inputs) -> str | None:
        checks = (
            (x.estop, "emergency stop"),
            (not x.module_ok, "scan failure reported by module"),
            (not x.shroud_closed, "shroud open"),
            (x.lean > self.cfg.max_lean, "staff toppling"),
            (x.temperature > self.cfg.max_temperature, "over temperature"),
        )
        return next((why for bad, why in checks if bad), None)

    def _hold(self, x: Inputs) -> str | None:
        cfg = self.cfg
        if x.now - x.detector_time > cfg.stale_after:
            return "vision stale"
        if x.detector_time > x.now:
            return "vision clock error"
        if x.nearest_tof < cfg.near_field:
            return "proximity sensor"
        if any(t.detection.range < cfg.near_field * (1 + cfg.range_error)
               for t in self._tracks.values()):
            return "person too close"
        if x.slew > cfg.max_slew:
            return "mirror slewing"
        # Dark while any person has vanished without explanation for too long.
        if any(x.now - t.last_seen > cfg.track_memory for t in self._tracks.values()):
            return "person lost"
        return None

    def update(self, x: Inputs) -> Command:
        cfg = self.cfg
        if self.state in (State.OFF, State.FAULT):
            return Command(self.state, False, (), self.reason)
        why = self._fault(x)
        if why:
            self.state, self.reason = State.FAULT, why
            return Command(self.state, False, (), why)

        for det in x.detections:
            track = self._tracks.get(det.person)
            if track is None or det.captured >= track.detection.captured:
                self._tracks[det.person] = _Track(det, x.now)
        why = self._hold(x)
        if why:
            self.state, self.reason, self._clear_since = State.HOLD, why, None
            if why == "person lost":  # forget them only after a clean, dark interval
                limit = cfg.track_memory + cfg.clear_time
                self._tracks = {k: t for k, t in self._tracks.items()
                                if x.now - t.last_seen <= limit}
            return Command(self.state, False, (), why)
        if self.state is State.HOLD:
            self._clear_since = x.now if self._clear_since is None else self._clear_since
            if x.now - self._clear_since < cfg.clear_time:
                return Command(State.HOLD, False, (), "settling")
        self.state, self.reason = State.EMIT, "clear"
        zones = tuple(exclusion_zone(t.detection, x.now, self.frame_time, cfg)
                      for t in self._tracks.values())
        return Command(State.EMIT, True, zones, "clear")


def blank_mask(optics: Optics, staff_to_room: Rigid, zones: tuple[Zone, ...],
               reach: float = 8.0, cols: int = 64, rows: int = 36) -> list[bool]:
    """True where a tile of the raster must be dark.

    Tiles are tested at their centre with the zone grown by the tile's half
    diagonal at the far end of the zone, so no corner of a lit tile can enter it.
    """
    proj = optics.proj
    tile = 0.5 * math.hypot(proj.fov_h / cols, proj.fov_v / rows) * 1.1
    origin = staff_to_room.point(optics.v_origin)
    grown = [Zone(z.near, z.far, z.radius + tile * (dist(origin, z.far) + z.radius)) for z in zones]
    mask = []
    for j in range(rows):
        for i in range(cols):
            traced = optics.trace((i + 0.5) * proj.width / cols, (j + 0.5) * proj.height / rows)
            if traced is None:
                mask.append(True)
                continue
            a = staff_to_room.point(traced[0])
            b = along(a, staff_to_room.dir(traced[1]), reach)
            mask.append(any(z.blocks(a, b) for z in grown))
    return mask


# --- closed-loop simulation -------------------------------------------------------

@dataclass(frozen=True)
class Walk:
    """A person's head moving at constant speed along way-points."""

    path: tuple[Vec, ...]
    speed: float

    def head(self, t: float) -> Vec:
        left = self.speed * t
        for a, b in zip(self.path, self.path[1:]):
            leg = dist(a, b)
            if left <= leg:
                return along(a, tuple((b[i] - a[i]) / leg for i in range(3)), left)
            left -= leg
        return self.path[-1]


@dataclass
class Detector:
    """Ring-camera head detector: noisy, late, and sometimes blind."""

    ring: RingCamera
    staff_to_room: Rigid
    rng: random.Random
    rate: float = 60.0
    latency: float = 0.045  # exposure, frame wait, readout, inference, tracking
    miss_rate: float = 0.05
    bearing_sigma: float = 3e-3
    range_sigma: float = 0.10

    def look(self, heads: list[Vec], t: float) -> tuple[Detection, ...]:
        found = []
        for k, head in enumerate(heads):
            if self.rng.random() < self.miss_rate:
                continue
            cam, _, _ = self.ring.project(self.staff_to_room.inv_point(head))
            origin = self.staff_to_room.point(self.ring.centres[cam])
            rel = tuple(head[i] - origin[i] for i in range(3))
            az, el = azel(rel)
            el_noise = self.rng.gauss(0, self.bearing_sigma)
            bearing = direction(az + self.rng.gauss(0, self.bearing_sigma), el + el_noise)
            reach = dist(head, origin) * (1 + self.rng.gauss(0, self.range_sigma))
            found.append(Detection(k, origin, bearing, max(0.1, reach), t))
        return tuple(found)


@dataclass
class SafetyRun:
    """What happened, judged against where the heads really were."""

    times: list[float] = field(default_factory=list)
    clearance: list[float] = field(default_factory=list)  # lit ray to head surface, m
    blanked: list[float] = field(default_factory=list)  # fraction of the raster
    states: list[str] = field(default_factory=list)
    lit_head_rays: int = 0  # emitted rays that really touched a head
    unprotected_rays: int = 0  # the same without any interlock


def simulate(optics: Optics, staff_to_room: Rigid, walks: list[Walk], detector: Detector,
             interlock: Interlock, duration: float, frame_rate: float = 60.0,
             output_delay: float = 1 / 60, head_radius: float = 0.12,
             cols: int = 32, rows: int = 18, reach: float = 8.0) -> SafetyRun:
    """Run people, detector, interlock and raster together.

    A decision made at frame ``n`` reaches the wall ``output_delay`` later and
    stays there for a whole frame. Truth is checked at the start and end of that
    exposure, against the real head position at that instant.
    """
    run = SafetyRun()
    interlock.frame_time = 1 / frame_rate + output_delay
    pending: list[tuple[float, float, tuple]] = []  # (ready time, capture time, detections)
    newest: tuple[float, tuple] = (-1.0, ())
    next_look = 0.0
    rays = []
    proj = optics.proj
    for j in range(rows):
        for i in range(cols):
            traced = optics.trace((i + 0.5) * proj.width / cols, (j + 0.5) * proj.height / rows)
            if traced:
                a = staff_to_room.point(traced[0])
                rays.append((a, along(a, staff_to_room.dir(traced[1]), reach)))
            else:
                rays.append(None)
    for n in range(round(duration * frame_rate)):
        now = n / frame_rate
        while next_look <= now:
            heads = [w.head(next_look) for w in walks]
            pending.append((next_look + detector.latency, next_look, detector.look(heads, next_look)))
            next_look += 1 / detector.rate
        fresh: tuple = ()
        while pending and pending[0][0] <= now:
            _, captured, fresh = pending.pop(0)
            newest = (captured, fresh)
        cmd = interlock.update(Inputs(now=now, detector_time=newest[0], detections=fresh))
        mask = blank_mask(optics, staff_to_room, cmd.zones, reach, cols, rows) if cmd.beam_on else None
        nearest = math.inf
        for moment in (now + output_delay, now + output_delay + 1 / frame_rate):
            for walk in walks:
                head = walk.head(moment)
                for k, ray in enumerate(rays):
                    if ray is None:
                        continue
                    gap = segment_distance(ray[0], ray[1], head, head) - head_radius
                    run.unprotected_rays += gap < 0
                    if mask is not None and not mask[k]:
                        nearest = min(nearest, gap)
                        run.lit_head_rays += gap < 0
        run.times.append(now)
        run.clearance.append(nearest)
        run.blanked.append(1.0 if mask is None else sum(mask) / len(mask))
        run.states.append(cmd.state.value)
    return run
