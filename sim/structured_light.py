"""Structured light: project patterns, observe with the camera ring, decode.

A ring pixel is wide: it covers about four projector pixels, so it cannot see
stripes that fine. The code is therefore a hybrid. Binary Gray patterns, each
with its inverse, name an 8-pixel cell; four phase-shifted sinusoids of 16-pixel
period then place the ring pixel inside it to a fraction of a projector pixel.

Exposures cover whole 60 Hz frames. A flying-spot display shows nothing coherent
on anything shorter.
"""

from __future__ import annotations

import math
import random
from dataclasses import dataclass

from .room import Scene
from .staff import Optics, Pose, RingCamera, Staff
from .vec import Rigid, Vec, cross, dot, scale, sub, unit

PERIOD = 16  # projector pixels per cycle of the sinusoid
CELL = PERIOD // 2  # projector pixels per Gray-code step
STEPS = 4  # phase shifts


def gray_encode(n: int) -> int:
    return n ^ (n >> 1)


def gray_decode(g: int) -> int:
    n = 0
    while g:
        n ^= g
        g >>= 1
    return n


@dataclass(frozen=True)
class Correspondence:
    """Ring pixel ``(cam, ix, iy)`` saw projector pixel ``(u, v)`` at ``pose``."""

    pose: Pose
    cam: int
    ix: int
    iy: int
    u: float
    v: float


@dataclass(frozen=True)
class SensorModel:
    """Photo-electron budget for an OV9281-class 3 um mono sensor at f/2.2.

    34 lm at 3 m is about 14 lux. A 0.7-albedo wall then gives about 190
    electrons in one 16.7 ms frame; everything scales from that point. The safety
    filter leaves a third of that, hence several frames per pattern.
    """

    electrons_ref: float = 2440.0  # e- x m^2 per unit albedo at 34 lm, normal incidence
    ambient_electrons: float = 70.0  # per frame, dim room, about 5 lux
    read_noise: float = 4.0
    min_contrast: float = 5.0  # full-on/full-off modulation needed, in sigmas
    ray_error: float = 0.4e-3  # rad, lens-calibration residual (about 0.2 pixel)
    frames: int = 4  # projector frames integrated per pattern


def gray_level(coord: float, bit: int, cells: int, blur: float) -> float:
    """Gray plane ``bit`` at a fractional pixel, averaged over ``blur`` pixels."""
    left, right = (coord - 0.5 * blur) / CELL, (coord + 0.5 * blur) / CELL
    a, b = math.floor(left), math.floor(right)  # blur < CELL, so two cells at most
    share = 1.0 if a == b else (b - left) / (right - left)
    on_a, on_b = ((gray_encode(min(max(c, 0), cells - 1)) >> bit) & 1 for c in (a, b))
    return share * on_a + (1.0 - share) * on_b


def fine_position(cell: int, phase: float) -> float:
    """Pixel coordinate from the Gray cell and the sinusoid's phase.

    The nearest cycle to the cell centre is taken, so a Gray step misread at a
    cell edge costs nothing.
    """
    p = phase / (2.0 * math.pi) * PERIOD
    return p + PERIOD * round(((cell + 0.5) * CELL - p) / PERIOD)


def pattern_count(width: int = 1280, height: int = 720) -> int:
    """Patterns per pose: Gray planes with inverses, phase steps, white and black."""
    planes = sum((size // CELL - 1).bit_length() for size in (width, height))
    return 2 * planes + 2 * STEPS + 2


def scan_seconds(poses: int, frames: int = 4, settle: float = 0.5, rate: float = 60.0) -> float:
    """Wall-clock time for a full scan, including moving between poses."""
    return poses * (pattern_count() * frames / rate + settle)


class Scanner:
    """Runs structured-light captures against the *true* staff and scene."""

    def __init__(self, scene: Scene, staff: Staff, ring: RingCamera, base: Rigid,
                 stride: int = 16, seed: int = 1, sensor: SensorModel = SensorModel()):
        self.scene, self.staff, self.ring, self.base = scene, staff, ring, base
        self.stride, self.sensor = stride, sensor
        self.blur = 1.0 + ring.pitch * staff.proj.fx  # laser spot plus camera pixel
        if self.blur >= CELL:
            raise ValueError("ring pixels are too coarse for this pattern")
        self.rng = random.Random(seed)
        self._seen: dict = {}

    def surface_at(self, cam: int, ix: int, iy: int):
        """What a ring pixel looks at: (staff-frame point, hit). Cached.

        The physical ray is off the calibrated one by a fixed per-pixel error, so
        repeated captures do not average that error away.
        """
        key = (cam, ix, iy)
        if key not in self._seen:
            o, d = self.ring.ray(cam, ix, iy)
            side = unit(cross(d, (0.0, 0.0, 1.0)))
            up = cross(side, d)
            e = self.sensor.ray_error
            a, b = self.rng.gauss(0.0, e), self.rng.gauss(0.0, e)
            d = unit(tuple(d[i] + a * side[i] + b * up[i] for i in range(3)))
            hit = self.scene.raycast(self.base.point(o), self.base.dir(d))
            self._seen[key] = (self.base.inv_point(hit.point), hit)
        return self._seen[key]

    def _modulation(self, optics: Optics, x: Vec, hit) -> float | None:
        """Signal electrons per pattern from full white at ``x``; None if unlit."""
        exit_point = optics.mirror_exit(x)
        if exit_point is None:
            return None
        beam = sub(x, exit_point)
        r2 = dot(beam, beam)
        cos_i = -dot(unit(beam), self.base.inv_dir(hit.normal))
        if cos_i <= 0.02:
            return None
        s = self.sensor
        brightness = self.staff.proj.output_lumens / 34.0
        amp = s.electrons_ref * s.frames * brightness * hit.albedo * cos_i / r2
        if amp < s.min_contrast * math.sqrt(amp + s.ambient_electrons * s.frames + s.read_noise**2):
            return None
        if any(c.hit(exit_point, unit(beam), 5.0) for c in optics.occluders):
            return None
        if not self.scene.visible(self.base.point(exit_point), hit.point):
            return None
        return amp

    def _read(self, coord: float, size: int, amp: float) -> float:
        """Expose every pattern along one axis at ``coord`` and decode it."""
        s, cells = self.sensor, size // CELL
        dark = s.ambient_electrons * s.frames + s.read_noise**2

        def expose(level: float) -> float:
            return amp * level + self.rng.gauss(0.0, math.sqrt(amp * level + dark))

        code = 0
        for bit in range((cells - 1).bit_length()):
            level = gray_level(coord, bit, cells, self.blur)
            code |= (expose(level) > expose(1.0 - level)) << bit
        x = math.pi * self.blur / PERIOD
        contrast = math.sin(x) / x
        angle = 2.0 * math.pi * coord / PERIOD
        i0, i1, i2, i3 = (
            expose(0.5 + 0.5 * contrast * math.cos(angle - 2.0 * math.pi * k / STEPS)) for k in range(STEPS))
        return fine_position(gray_decode(code), math.atan2(i1 - i3, i0 - i2))

    def capture(self, pose: Pose) -> list[Correspondence]:
        """One full pattern sequence at ``pose``."""
        optics, proj, ring = self.staff.at(pose), self.staff.proj, self.ring
        found = []
        centre = math.atan2(optics.v_axes[2][1], optics.v_axes[2][0])
        for cam in range(ring.count):
            for ix in range(self.stride // 2, ring.cols, self.stride):
                az = (cam - 0.5) * ring.sector + (ix + 0.5) * ring.pitch
                if abs(math.remainder(az - centre, 2 * math.pi)) > 1.1:
                    continue
                for iy in range(self.stride // 2, ring.rows, self.stride):
                    x, hit = self.surface_at(cam, ix, iy)
                    px = optics.project(x)
                    if px is None or not optics.in_raster(px[0], px[1]):
                        continue
                    amp = self._modulation(optics, x, hit)
                    if amp is None:
                        continue
                    u, v = self._read(px[0], proj.width, amp), self._read(px[1], proj.height, amp)
                    if optics.in_raster(u, v):
                        found.append(Correspondence(pose, cam, ix, iy, u, v))
        return found

    def scan(self, poses: list[Pose]) -> list[Correspondence]:
        return [c for pose in poses for c in self.capture(pose)]


def scan_poses(az_step_deg: float = 30.0,
               elevations_deg: tuple = (-42.0, -22.0, -2.0, 18.0, 38.0)) -> list[Pose]:
    """Pan/tilt schedule covering the room with overlapping footprints."""
    from .staff import aim

    n = round(360.0 / az_step_deg)
    return [aim(math.radians(i * az_step_deg), math.radians(e))
            for e in elevations_deg for i in range(n)]


def triangulate(o1: Vec, d1: Vec, o2: Vec, d2: Vec) -> tuple[float, float, float] | None:
    """Closest approach of two unit rays: (range1, range2, miss distance).

    Returns ``None`` when the rays are too parallel to intersect, which is
    exactly the situation of a truly co-linear camera and projector.
    """
    w = sub(o2, o1)
    c = dot(d1, d2)
    denom = 1.0 - c * c
    if denom < 1e-8:
        return None
    a, b = dot(w, d1), dot(w, d2)
    t1, t2 = (a - c * b) / denom, (c * a - b) / denom
    gap = sub(tuple(o1[i] + t1 * d1[i] for i in range(3)), tuple(o2[i] + t2 * d2[i] for i in range(3)))
    return t1, t2, math.sqrt(dot(gap, gap))


def ray_noise_to_depth(t: float, d_cam: Vec, baseline: Vec, angle: float) -> float:
    """One-sigma range error along ``d_cam`` for ``angle`` radians of ray noise."""
    lateral = sub(baseline, scale(d_cam, dot(baseline, d_cam)))
    return t * t * angle / max(1e-6, math.sqrt(dot(lateral, lateral)))
