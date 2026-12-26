"""Keeping the picture nailed to the wall while the staff sways.

A free-standing staff rocks a fraction of a degree about its foot. The estimate
of that lean comes from a gyro (fast, drifts) and ring-camera re-lock against the
room map (slow, late, does not drift). It is then predicted forward to the moment
the light leaves, and the warp matrix does the rest: no moving parts involved.
"""

from __future__ import annotations

import math
import random
from bisect import bisect_right
from dataclasses import dataclass

from .staff import Staff, aim, tilted
from .vec import Rigid, Vec, azel, sub


@dataclass(frozen=True)
class Sway:
    """Two-axis rocking: a slow lean, the floor/foot mode, and a bumped decay."""

    amplitude: float = math.radians(0.35)
    foot_mode_hz: float = 2.2
    bump: float = math.radians(0.6)
    bump_at: float = 3.0

    def lean(self, t: float) -> tuple[float, float]:
        w = 2 * math.pi * self.foot_mode_hz
        x = self.amplitude * (0.6 * math.sin(0.5 * w * t) + 0.4 * math.sin(w * t + 1.0))
        y = self.amplitude * (0.7 * math.sin(0.37 * w * t + 0.5) + 0.3 * math.sin(1.1 * w * t))
        if t > self.bump_at:
            dt = t - self.bump_at
            ring = self.bump * math.exp(-1.2 * dt) * math.sin(w * dt)
            x, y = x + ring, y + 0.5 * ring
        return x, y

    def rate(self, t: float, h: float = 1e-5) -> tuple[float, float]:
        a, b = self.lean(t - h), self.lean(t + h)
        return (b[0] - a[0]) / (2 * h), (b[1] - a[1]) / (2 * h)


@dataclass(frozen=True)
class SensorNoise:
    gyro_bias: float = math.radians(0.3)  # rad/s, uncalibrated turn-on bias
    gyro_noise: float = math.radians(0.05)  # rad/s rms per 1 kHz sample
    vision_noise: float = 0.4e-3  # rad, re-lock lean noise
    vision_delay: float = 0.040
    vision_rate: float = 30.0


class LeanFilter:
    """Per-axis Kalman-style observer: gyro in, delayed vision corrections.

    Fixed gains; states are lean and gyro bias. A correction measured in the past
    is compared with what the filter believed *then*, not now.
    """

    def __init__(self, gain_angle: float = 0.25, gain_bias: float = 0.6):
        self.angle, self.bias, self.rate = 0.0, 0.0, 0.0
        self.gain_angle, self.gain_bias = gain_angle, gain_bias
        self._times: list[float] = []
        self._past: list[float] = []

    def gyro(self, t: float, measured: float, dt: float) -> None:
        self.rate = measured - self.bias
        self.angle += self.rate * dt
        self._times.append(t)
        self._past.append(self.angle)

    def vision(self, captured: float, angle: float) -> None:
        i = bisect_right(self._times, captured) - 1
        if i < 0:
            return
        innovation = angle - self._past[i]
        self.angle += self.gain_angle * innovation
        self.bias -= self.gain_bias * innovation
        for k in range(i, len(self._past)):  # keep the history consistent
            self._past[k] += self.gain_angle * innovation

    def predict(self, ahead: float) -> float:
        return self.angle + self.rate * ahead


@dataclass
class SwayRun:
    times: list[float]
    raw: list[float]  # metres of picture shift with no correction
    corrected: list[float]


def simulate_sway(staff: Staff, base: Rigid, target: Vec, sway: Sway = Sway(),
                  noise: SensorNoise = SensorNoise(), duration: float = 6.0,
                  display_delay: float = 2 / 60, predict: bool = True, seed: int = 0) -> SwayRun:
    """Hold one picture point on ``target`` (room frame) while the staff sways.

    Judged through the full optics: choose the projector pixel using the
    *estimated* staff pose, emit it from the *true* pose ``display_delay`` later
    and measure where it crosses the target's distance.
    """
    rng = random.Random(seed)
    filters = (LeanFilter(), LeanFilter())
    az, el = azel(sub(base.inv_point(target), (0.0, 0.0, staff.params.mirror_height)))
    optics = staff.at(aim(az, el))
    dt, vision_queue = 1e-3, []
    run = SwayRun([], [], [])
    steps_per_frame, steps_per_look = round(1 / 60 / dt), round(1 / noise.vision_rate / dt)

    def miss(estimate: tuple[float, float], when: float) -> float:
        believed = tilted(base, (*estimate, 0.0))
        actual = tilted(base, (*sway.lean(when), 0.0))
        u, v, _ = optics.project(believed.inv_point(target))
        o, d = optics.virtual_ray(u, v)
        a, b = actual.point(o), actual.dir(d)
        rel = sub(target, a)
        t = rel[0] * b[0] + rel[1] * b[1] + rel[2] * b[2]
        return math.dist(target, tuple(a[i] + t * b[i] for i in range(3)))

    for n in range(round(duration / dt)):
        t = n * dt
        rate, lean = sway.rate(t), sway.lean(t)
        for axis, f in enumerate(filters):
            f.gyro(t, rate[axis] + noise.gyro_bias + rng.gauss(0, noise.gyro_noise), dt)
        if n % steps_per_look == 0:
            seen = tuple(a + rng.gauss(0, noise.vision_noise) for a in lean)
            vision_queue.append((t + noise.vision_delay, t, seen))
        while vision_queue and vision_queue[0][0] <= t:
            _, captured, seen = vision_queue.pop(0)
            for f, angle in zip(filters, seen):
                f.vision(captured, angle)
        if n % steps_per_frame == 0:
            ahead = display_delay if predict else 0.0
            light = t + display_delay
            run.times.append(light)
            run.raw.append(miss((0.0, 0.0), light))
            run.corrected.append(miss(tuple(f.predict(ahead) for f in filters), light))
    return run
