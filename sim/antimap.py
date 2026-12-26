"""Anti-projection mapping: find the eyes, predict them, and leave them dark.

The projector paints everything except a small disc over each eye. Four parts:

1. ``EyeCamera``      near-infrared stereo pair beside the lens, and its errors
2. ``EyeFilter``      constant-acceleration Kalman filter that looks ahead
3. ``keyhole_spans``  the dark pixels, in closed form, one projector line at a time
4. ``MaskPolicy``     a keyhole must be earned; any doubt goes back to the whole head

Comfort and extra margin only. Nothing here may be the reason a beam is safe:
see ``fault_tree`` and docs/EYE_SAFE_ANTIMAP.md.
"""

from __future__ import annotations

import math
import random
from collections.abc import Iterator, Sequence
from dataclasses import dataclass, field

from .staff import Optics
from .vec import Vec, add, cross, dist, dot, norm, scale, sub, unit

CORNEA = 6e-3  # m, half the 11.7 mm visible width of the cornea
EYE_RADIUS = 8e-3  # m, r_pupil_cornea: the cornea, plus 2 mm for a flick of gaze during the loop
HALF_PUPIL_GAP = 0.0315  # m, half of a 63 mm interpupillary distance
NECK_TO_EYE = 0.10  # m, eyes ahead of the axis the head turns about


# --- the closed-form safety margin ---------------------------------------------------

@dataclass(frozen=True)
class EyeCamera:
    """Stereo pair of global-shutter cameras: 1280 pixels over one 45-degree tile."""

    pixel: float = math.radians(45.0) / 1280  # rad
    centroid: float = 0.25  # px, one sigma on the centre of a pupil blob
    baseline: float = 0.12  # m between the two cameras
    offset: float = 0.03  # m from the nearer camera to the projector lens
    calibration: float = 0.4e-3  # rad, camera-to-projector alignment left after calibration

    def lateral_sigma(self, z: float) -> float:
        return z * self.pixel * self.centroid

    def range_sigma(self, z: float) -> float:
        return z * z * math.sqrt(2.0) * self.centroid * self.pixel / self.baseline

    def sigma_3d(self, z: float) -> float:
        """Error across the beam at the eye: noise, alignment, and range seen off-axis."""
        parallax = self.offset * self.range_sigma(z) / z
        return math.sqrt(self.lateral_sigma(z) ** 2 + (z * self.calibration) ** 2 + parallax**2)

    def pupil_pixels(self, z: float, pupil: float = 4e-3) -> float:
        return pupil / z / self.pixel


def mask_radius(speed: float, loop: float, accel: float = 10.0, sigma: float = 1.5e-3,
                eye: float = EYE_RADIUS) -> float:
    """r_mask = r_pupil_cornea + v t + a t^2 / 2 + 3 sigma, in metres.

    ``loop`` runs from the shutter to the *last* moment the mask is on the wall:
    it includes the time the mask is held, not just the time to compute it. This
    is the radius that needs no prediction at all.
    """
    return eye + speed * loop + 0.5 * accel * loop * loop + 3.0 * sigma


def predicted_radius(loop: float, accel: float = 10.0, sigma: float = 1.5e-3, speed_sigma: float = 0.10,
                     eye: float = EYE_RADIUS) -> float:
    """The same margin when the filter carries the eye forward: v drops out.

    What is left is the acceleration the filter did not know about and its error
    in speed. It assumes a tracked eye; a lost one gets no such discount.
    """
    return eye + 0.5 * accel * loop * loop + 3.0 * math.hypot(sigma, speed_sigma * loop)


def keyholes_merge(radius: float) -> bool:
    """True once the two eyes' discs touch and become one dark band."""
    return radius >= HALF_PUPIL_GAP


def loop_for_radius(radius: float, speed: float, accel: float = 10.0, sigma: float = 1.5e-3) -> float:
    """Longest loop, in seconds, that keeps the unpredicted mask inside ``radius``."""
    room = radius - EYE_RADIUS - 3.0 * sigma
    return (math.sqrt(speed * speed + 2.0 * accel * room) - speed) / accel if room > 0 else 0.0


# --- the mask --------------------------------------------------------------------------

def keyhole_spans(optics: Optics, eyes: Sequence[tuple[Vec, float]],
                  spill: float = 0.0) -> Iterator[tuple[int, float, float]]:
    """Dark interval ``(line, u0, u1)`` for every projector line near an eye.

    ``eyes`` are ``(centre in the staff frame, radius)``. A ray misses the ball
    when its angle from the eye exceeds asin(radius / distance). In pixel
    coordinates that is one quadratic in ``u`` per line, so the mask needs no
    frame buffer: two numbers per line per eye. ``spill`` is the half-angle of
    the light beside a pixel's centre ray. Half a pixel's diagonal is always added.
    """
    p = optics.proj
    r, d, f = optics.v_axes
    guard = spill + 0.5 * math.hypot(1.0 / p.fx, 1.0 / p.fy)
    for centre, radius in eyes:
        rel = sub(centre, optics.v_origin)
        reach = norm(rel)
        half = math.asin(min(1.0, radius / reach)) + guard if reach > radius else math.pi
        ex, ey, ez = dot(rel, r) / reach, dot(rel, d) / reach, dot(rel, f) / reach
        if half >= math.pi / 2 or ez < -math.sin(half):  # on top of the lens, or behind it
            if half >= math.pi / 2:
                yield from ((v, 0.0, float(p.width)) for v in range(p.height))
            continue
        c2 = math.cos(half) ** 2
        polar = math.acos(max(-1.0, min(1.0, ez)))
        if polar + half < math.pi / 2:  # rows the cone can reach
            tilt = math.atan2(ey, ez)
            swing = math.asin(min(1.0, math.sin(half) / math.hypot(ey, ez)))
            first = math.floor(p.fy * math.tan(tilt - swing) + 0.5 * p.height - 0.5)
            last = math.ceil(p.fy * math.tan(tilt + swing) + 0.5 * p.height - 0.5)
        else:
            first, last = 0, p.height - 1
        for v in range(max(0, first), min(p.height - 1, last) + 1):
            y = (v + 0.5 - 0.5 * p.height) / p.fy
            # (ex x + ey y + ez)^2 = c2 (x^2 + y^2 + 1)
            k = ey * y + ez
            a, b, c = ex * ex - c2, ex * k, k * k - c2 * (y * y + 1.0)
            disc = b * b - a * c
            if disc <= 0.0:
                continue
            root = math.sqrt(disc)
            if a < 0.0:
                lo, hi = (-b + root) / a, (-b - root) / a
                if ex * 0.5 * (lo + hi) + k <= 0.0:  # the cone's mirror image, behind the lens
                    continue
            else:  # the cone runs off sideways; darken from its near edge outward
                edge = (-b + math.copysign(root, ex)) / a
                lo, hi = (edge, math.inf) if ex > 0 else (-math.inf, edge)
            u0 = max(0.0, p.fx * lo + 0.5 * p.width) if lo > -math.inf else 0.0
            u1 = min(float(p.width), p.fx * hi + 0.5 * p.width) if hi < math.inf else float(p.width)
            if u1 > u0:
                yield v, u0, u1


def spans_cover(spans: Sequence[tuple[int, float, float]], u: float, v: float) -> bool:
    row = int(v)
    return any(line == row and u0 <= u < u1 for line, u0, u1 in spans)


def dark_share(optics: Optics, eyes: Sequence[tuple[Vec, float]]) -> float:
    """Share of the picture given up. Overlapping keyholes are counted once."""
    rows: dict[int, list[tuple[float, float]]] = {}
    for v, u0, u1 in keyhole_spans(optics, eyes):
        rows.setdefault(v, []).append((u0, u1))
    dark = 0.0
    for intervals in rows.values():
        end = -1.0
        for u0, u1 in sorted(intervals):
            dark += max(0.0, u1 - max(u0, end))
            end = max(end, u1)
    return dark / (optics.proj.width * optics.proj.height)


def mirror_image(point: Vec, on_mirror: Vec, normal: Vec) -> Vec:
    """Where a flat mirror makes ``point`` appear to be."""
    return sub(point, scale(normal, 2.0 * dot(normal, sub(point, on_mirror))))


def blind_sliver(offset: float, edge: float, eye: float) -> float:
    """Width at the eye, in metres, that the lens can see past an edge but the camera cannot."""
    return offset * (eye - edge) / edge


# --- people -----------------------------------------------------------------------------

@dataclass(frozen=True)
class HeadMotion:
    """A walk with starts and stops, a step bounce, and turns of the head.

    Each turn is a raised cosine in yaw rate, the shape people make. The eyes sit
    ahead of the neck, so turning on the spot still sweeps them sideways.
    """

    speed: float  # m/s, walking
    turn_rate: float  # rad/s, peak of each head turn
    turn_every: float = 0.9  # s
    turn_angle: float = math.radians(60)
    distance: float = 2.5  # m from the projector
    leg: float = 1.6  # m walked at full speed before turning back
    phase: float = 0.0
    heading: float = 0.0  # rad, 0 = across the beam

    def _walked(self, t: float) -> float:
        """Distance along the path: back and forth, starting and stopping at 1 g at most."""
        if self.speed == 0.0:
            return 0.0
        ramp = max(0.25, self.speed / 10.0)  # s to reach speed, and to stop
        half = self.leg / self.speed + 2.0 * ramp
        travel = self.leg + self.speed * ramp
        n, x = divmod(t + 2.0 * self.phase * half, half)
        if x < ramp:
            s = 0.5 * self.speed * x * x / ramp
        elif x < half - ramp:
            s = self.speed * (x - 0.5 * ramp)
        else:
            s = travel - 0.5 * self.speed * (half - x) ** 2 / ramp
        return (s if n % 2 == 0 else travel - s) - 0.5 * travel

    def _yaw(self, t: float) -> float:
        if self.turn_rate == 0.0:
            return 0.0
        length = 2.0 * self.turn_angle / self.turn_rate
        slot = max(self.turn_every, length)
        n, x = divmod(t + self.phase * slot, slot)
        x = min(x / length, 1.0)
        done = x - math.sin(2.0 * math.pi * x) / (2.0 * math.pi)
        return self.turn_angle * ((done if n % 2 == 0 else 1.0 - done) - 0.5)

    def eye(self, t: float, side: float) -> Vec:
        """Eye position with the projector at the origin looking along +x."""
        s = self._walked(t)
        lift = 0.02 * min(1.0, self.speed) * math.sin(2.0 * math.pi * 1.9 * t)
        yaw = self._yaw(t)
        c, w = math.cos(yaw), math.sin(yaw)
        ahead, across = NECK_TO_EYE, side * HALF_PUPIL_GAP
        return (self.distance + s * math.sin(self.heading) - ahead * c + across * w,
                s * math.cos(self.heading) - ahead * w - across * c, lift)


def peak_motion(motion: HeadMotion, seconds: float = 6.0, h: float = 1e-3) -> tuple[float, float]:
    """Fastest speed and hardest acceleration the eye reaches, m/s and m/s^2."""
    path = [motion.eye(k * h, 1.0) for k in range(int(seconds / h))]
    speed = [scale(sub(b, a), 1.0 / h) for a, b in zip(path, path[1:])]
    return max(map(norm, speed)), max(norm(sub(b, a)) / h for a, b in zip(speed, speed[1:]))


WALKING = {  # speed m/s, peak head-turn rate deg/s
    "standing, looking around": (0.0, 105.0),
    "walking, glancing about": (1.4, 200.0),
    "standing, fastest head turns": (0.0, 780.0),
    "hurrying, sharp glances": (2.5, 400.0),
    "running": (6.0, 200.0),
}


# --- prediction ---------------------------------------------------------------------------

@dataclass
class EyeFilter:
    """Constant-acceleration Kalman filter with one gain shared by x, y and z.

    Sharing the gain matters: range error then stays along the line of sight,
    where it hardly moves the mask, instead of leaking sideways.
    """

    noise: float = 2e-3  # m, measurement sigma
    jerk: float = 3e4  # m^2/s^5, spectral density of the jerk that drives the model
    state: list[Vec] = field(default_factory=list)  # position, velocity, acceleration
    cov: list[list[float]] = field(default_factory=list)
    time: float = 0.0

    def _advance(self, dt: float) -> None:
        p, v, a = self.state
        self.state = [tuple(p[i] + v[i] * dt + 0.5 * a[i] * dt * dt for i in range(3)),
                      tuple(v[i] + a[i] * dt for i in range(3)), a]
        f = ((1.0, dt, 0.5 * dt * dt), (0.0, 1.0, dt), (0.0, 0.0, 1.0))
        fc = [[sum(f[i][k] * self.cov[k][j] for k in range(3)) for j in range(3)] for i in range(3)]
        q, d = self.jerk, dt
        drive = ((q * d**5 / 20, q * d**4 / 8, q * d**3 / 6), (q * d**4 / 8, q * d**3 / 3, q * d * d / 2),
                 (q * d**3 / 6, q * d * d / 2, q * d))
        self.cov = [[sum(fc[i][k] * f[j][k] for k in range(3)) + drive[i][j] for j in range(3)]
                    for i in range(3)]

    def update(self, t: float, seen: Vec) -> float:
        """Take in a sighting; returns how surprising it was, in metres."""
        if not self.state:
            zero = (0.0, 0.0, 0.0)
            self.state, self.time = [seen, zero, zero], t
            r = self.noise**2
            self.cov = [[r, 0.0, 0.0], [0.0, 4.0, 0.0], [0.0, 0.0, 400.0]]
            return 0.0
        self._advance(t - self.time)
        self.time = t
        miss = sub(seen, self.state[0])
        s = self.cov[0][0] + self.noise**2
        gain = [self.cov[i][0] / s for i in range(3)]
        self.state = [add(x, scale(miss, g)) for x, g in zip(self.state, gain)]
        top = self.cov[0]
        self.cov = [[self.cov[i][j] - gain[i] * top[j] for j in range(3)] for i in range(3)]
        return norm(miss)

    def predict(self, t: float) -> Vec:
        dt = t - self.time
        p, v, a = self.state
        return tuple(p[i] + v[i] * dt + 0.5 * a[i] * dt * dt for i in range(3))


@dataclass
class MaskPolicy:
    """Whole head by default; keyholes only while both eyes are being tracked well."""

    head_radius: float = 0.17
    eye_radius: float = 0.030
    proof: float = 0.10  # s of good tracking before the mask may shrink
    patience: float = 0.025  # s without a sighting before it grows back
    surprise: float = 0.020  # m, a jump bigger than this is not trusted
    _good_since: float | None = None

    def choose(self, now: float, last_seen: Sequence[float], surprises: Sequence[float]) -> str:
        """``"eyes"`` or ``"head"`` for a person whose eyes were last seen at ``last_seen``."""
        ok = (len(last_seen) == 2 and all(0.0 <= now - t <= self.patience for t in last_seen)
              and all(s <= self.surprise for s in surprises))
        if not ok:
            self._good_since = None
            return "head"
        if self._good_since is None:
            self._good_since = now
        return "eyes" if now - self._good_since >= self.proof else "head"


# --- how often is an eye lit? -----------------------------------------------------------------

@dataclass(frozen=True)
class Trial:
    motion: HeadMotion
    rate: float  # tracker frames per second
    latency: float  # s, shutter to first light of the new mask
    radius: float = 0.030
    predict: bool = True
    miss: float = 0.02  # share of frames in which an eye is not found
    seconds: float = 6.0
    seed: int = 0


def eye_errors(trial: Trial, camera: EyeCamera = EyeCamera(), step: float = 1e-3) -> list[float]:
    """Distance from the true eye to the centre of its mask, sampled every ``step``.

    Judged across the beam: only the part of the error at right angles to the
    line of sight can uncover an eye. Each mask stays up until the next one.
    """
    rng = random.Random(trial.seed)
    errors: list[float] = []
    period = 1.0 / trial.rate
    settle = 0.4
    for side in (-1.0, 1.0):
        bias = [rng.gauss(0.0, camera.calibration) for _ in range(2)]
        tracker = EyeFilter(noise=0.0)
        last: Vec | None = None
        for k in range(int(trial.seconds / period)):
            shot = k * period
            eye = trial.motion.eye(shot, side)
            if rng.random() >= trial.miss:
                z = norm(eye)
                sight = unit(eye)
                across = unit(cross(sight, (0.0, 0.0, 1.0)))
                up = cross(across, sight)
                s, depth = camera.lateral_sigma(z), camera.range_sigma(z)
                # Range error reaches the mask only through the camera's offset from the lens.
                far = rng.gauss(0.0, depth)
                seen = add(eye, add(scale(sight, far),
                                    add(scale(across, rng.gauss(0.0, s) + z * bias[0] + camera.offset * far / z),
                                        scale(up, rng.gauss(0.0, s) + z * bias[1]))))
                tracker.noise = s
                tracker.update(shot, seen)
                last = seen
            if last is None:
                continue
            begin, end = shot + trial.latency, shot + trial.latency + period
            aim = tracker.predict(0.5 * (begin + end)) if trial.predict else last
            if begin < settle:
                continue
            for n in range(max(1, round(period / step))):
                truth = trial.motion.eye(begin + (n + 0.5) * step, side)
                sight = unit(truth)
                gap = sub(truth, aim)
                errors.append(norm(sub(gap, scale(sight, dot(gap, sight)))))
    return errors


def hit_rate(trial: Trial) -> float:
    """Share of time some light reaches the cornea of a tracked eye."""
    errors = eye_errors(trial)
    return sum(e > trial.radius - CORNEA for e in errors) / len(errors)


def scenario_trials(name: str, rate: float, latency: float, count: int, **options) -> list[Trial]:
    speed, turn = WALKING[name]
    out = []
    for k in range(count):
        rng = random.Random(f"{name}/{k}")
        motion = HeadMotion(speed, math.radians(turn), distance=rng.uniform(1.8, 3.5), phase=rng.random(),
                            heading=rng.uniform(-0.6, 0.6), turn_every=rng.uniform(0.7, 1.3))
        out.append(Trial(motion, rate, latency, seed=rng.randrange(1 << 30), **options))
    return out


# --- where the time goes -------------------------------------------------------------------------

LOOPS_MS = {  # stages from shutter to the last light of a mask; worst case
    "Gen 1 as designed": {
        "exposure": 4.0, "wait for camera frame": 16.7, "readout": 8.0, "find heads": 12.0,
        "track and mask": 3.0, "wait for video frame": 16.7, "projector buffer": 16.7, "mask held": 16.7},
    "Bought parts, 4K at 60 Hz": {
        "exposure": 1.0, "wait for camera frame": 8.3, "readout": 4.0, "find eyes": 4.0,
        "track and mask": 0.5, "wait for video frame": 0.0, "projector buffer": 16.7, "mask held": 16.7},
    "Bought parts, 1080p at 240 Hz": {
        "exposure": 0.5, "wait for camera frame": 4.2, "readout": 2.0, "find eyes": 2.0,
        "track and mask": 0.3, "wait for video frame": 0.0, "projector buffer": 4.2, "mask held": 4.2},
    "Research-grade fast projector": {
        "exposure": 0.3, "wait for camera frame": 1.0, "readout": 1.0, "find eyes": 1.0,
        "track and mask": 0.2, "wait for video frame": 0.0, "projector buffer": 3.0, "mask held": 1.0},
}


PROJECTOR_LAGS_MS = (4.2, 16.7, 25.0, 35.0, 50.0)


def loop_timing(name: str, projector_lag: float | None = None) -> tuple[float, float]:
    """(masks per second, seconds from shutter to first light) of one loop in ``LOOPS_MS``."""
    stages = dict(LOOPS_MS[name])
    if projector_lag is not None:
        stages["projector buffer"] = projector_lag
    held = stages["mask held"]
    return 1e3 / held, 1e-3 * (sum(stages.values()) - held)


# --- fault tree -----------------------------------------------------------------------------------

@dataclass(frozen=True)
class Gate:
    """``any`` fails if one input fails; ``all`` fails only if every input fails."""

    kind: str
    inputs: tuple


def cut_sets(node) -> set[frozenset[str]]:
    """Smallest combinations of basic faults that cause ``node``."""
    if isinstance(node, str):
        return {frozenset((node,))}
    parts = [cut_sets(n) for n in node.inputs]
    if node.kind == "any":
        found = set().union(*parts)
    else:
        found = {frozenset()}
        for part in parts:
            found = {a | b for a in found for b in part}
    return {s for s in found if not any(other < s for other in found)}


TRACKER_MISSES = Gate("any", (
    "eye not detected (glasses glare, closed lids opening, odd angle)",
    "eye seen by the lens but hidden from the camera",
    "mask too late for the motion",
    "camera and projector out of alignment",
    "tracking software stops or hangs",
))
BEAM_STANDS_STILL = Gate("all", ("scan mirror stops", "module's own scan-fail cut-off fails"))


def fault_tree(design: str) -> Gate:
    """Top event: light above the class limit reaches an open eye.

    ``"filtered"``  Gen 1: fixed filter keeps the moving beam inside Class 2.
    ``"tracker"``   more power, eye tracking as the main protection.
    ``"rated"``     more power behind a rated two-channel sensor, cut-off and shutter.
    """
    if design == "filtered":
        return Gate("any", (
            Gate("all", ("filter missing or cracked", "filter-present switch fails", TRACKER_MISSES)),
            BEAM_STANDS_STILL))
    if design == "tracker":
        return Gate("any", (TRACKER_MISSES, BEAM_STANDS_STILL))
    if design == "rated":
        cut_off = Gate("all", ("laser supply switch A stuck on", "laser supply switch B stuck on",
                               "beam shutter stuck open"))
        blind = Gate("all", ("rated presence sensor channel A fails unnoticed",
                             "rated presence sensor channel B fails unnoticed"))
        still = Gate("all", (BEAM_STANDS_STILL, "separate scan monitor fails"))
        return Gate("any", (blind, cut_off, still))
    raise ValueError(design)


def allowed_failures_per_hour(level: str) -> float:
    """Top of the ISO 13849-1 band for a performance level."""
    return {"c": 3e-6, "d": 1e-6, "e": 1e-7}[level]


def hours_to_demonstrate(level: str) -> float:
    """Hours of testing without one failure that would show ``level`` with 95% confidence."""
    return 3.0 / allowed_failures_per_hour(level)


# --- report -------------------------------------------------------------------------------------------

LOOPS = (0.005, 0.010, 0.016, 0.033)
SPEEDS = (1.0, 1.4, 2.5, 4.0, 6.0)
RATES = (30, 60, 120, 240)
LATENCIES = (0.005, 0.010, 0.015, 0.020, 0.025, 0.030)
STUDY = ("standing, looking around", "walking, glancing about", "hurrying, sharp glances")


def closed_form() -> dict:
    """Everything that needs no random trials."""
    camera = EyeCamera()
    sigma = camera.sigma_3d(3.0)
    fastest_turn = math.radians(780) * NECK_TO_EYE
    return {
        "camera": {str(z): {
            "pupil_px": camera.pupil_pixels(z), "lateral_sigma_mm": 1e3 * camera.lateral_sigma(z),
            "range_sigma_mm": 1e3 * camera.range_sigma(z), "sigma_3d_mm": 1e3 * camera.sigma_3d(z),
        } for z in (1.0, 2.0, 3.0, 4.0, 5.0)},
        "ring_camera_pupil_px_at_3m": EyeCamera(pixel=math.radians(160 / 1280)).pupil_pixels(3.0),
        "mask_radius_mm": {f"{1e3 * t:g} ms": {
            **{f"{v:g} m/s": 1e3 * mask_radius(v, t, sigma=sigma) for v in SPEEDS},
            "fastest head turn": 1e3 * mask_radius(fastest_turn, t, accel=30.0, sigma=sigma),
        } for t in LOOPS},
        "predicted_radius_mm": {f"{1e3 * t:g} ms": {
            "10 m/s2": 1e3 * predicted_radius(t, 10.0, sigma), "30 m/s2": 1e3 * predicted_radius(t, 30.0, sigma),
        } for t in LOOPS},
        "head_turn_eye_speed_m_s": fastest_turn,
        "longest_loop_for_separate_keyholes_ms": {
            f"{v:g} m/s": 1e3 * loop_for_radius(HALF_PUPIL_GAP, v, sigma=sigma) for v in SPEEDS},
        "loops_ms": {name: {**stages, "total": sum(stages.values())} for name, stages in LOOPS_MS.items()},
        "blind_sliver_mm": 1e3 * blind_sliver(camera.offset, 1.5, 3.0),
        "peak_motion": {name: dict(zip(("m_s", "m_s2"), peak_motion(HeadMotion(v, math.radians(w)))))
                        for name, (v, w) in WALKING.items()},
        "years_of_testing_for_level_d": hours_to_demonstrate("d") / 8766.0,
        "cut_sets": {design: sorted(sorted(s) for s in cut_sets(fault_tree(design)))
                     for design in ("filtered", "tracker", "rated")},
    }


def study_jobs(count: int) -> list[tuple[tuple, list[Trial]]]:
    """Every (label, trials) pair behind the hit-rate figure and table."""
    jobs = []
    for predict in (False, True):
        for rate in RATES:
            for latency in LATENCIES:
                trials = [t for name in STUDY
                          for t in scenario_trials(name, rate, latency, count, predict=predict)]
                jobs.append((("sweep", predict, rate, latency), trials))
    timings = [("loop", name, loop_timing(name)) for name in LOOPS_MS]
    timings += [("lag", f"{lag:g} ms", loop_timing("Bought parts, 4K at 60 Hz", lag)) for lag in PROJECTOR_LAGS_MS]
    for kind, name, (rate, latency) in timings:
        jobs.append(((kind, name), [t for motion in STUDY
                                    for t in scenario_trials(motion, rate, latency, count)]))
    for name in WALKING:
        for rate, latency in ((60, 0.030), (120, 0.015), (240, 0.005)):
            jobs.append((("scenario", name, rate, latency),
                         scenario_trials(name, rate, latency, 2 * count)))
    return jobs


def study(pool, count: int = 12) -> dict:
    """Run the trials. ``pool`` is anything with ``map``; the answer does not depend on it."""
    jobs = study_jobs(count)
    sized = ("loop", "lag")  # answered as a mask size, not a hit rate
    flat = [t for label, trials in jobs for t in trials if label[0] not in sized]
    rates = iter(list(pool.map(hit_rate, flat, chunksize=4)))
    sweep: dict = {"no prediction": {}, "predicted": {}}
    scenarios: dict = {}
    needed: dict = {kind: {} for kind in sized}
    for label, trials in jobs:
        if label[0] in sized:
            errors = sorted(e for part in pool.map(eye_errors, trials) for e in part)
            needed[label[0]][label[1]] = 1e3 * (CORNEA + errors[int(0.999 * len(errors))])
            continue
        mean = sum(next(rates) for _ in trials) / len(trials)
        if label[0] == "sweep":
            _, predict, rate, latency = label
            line = sweep["predicted" if predict else "no prediction"].setdefault(f"{rate} Hz", {})
            line[f"{1e3 * latency:g} ms"] = mean
        else:
            _, name, rate, latency = label
            scenarios.setdefault(name, {})[f"{rate} Hz, {1e3 * latency:g} ms"] = mean
    return {
        "keyhole_radius_mm": 30.0,
        "sweep": sweep,
        "scenarios": scenarios,
        "radius_for_99.9_percent_mm": needed["loop"],
        "radius_by_projector_lag_mm": needed["lag"],
        "simulated_hours_per_point": count * len(STUDY) * flat[0].seconds / 3600.0,
    }


def closest_approach(origin: Vec, direction: Vec, point: Vec) -> float:
    """Distance from ``point`` to a ray; used to check masks against real light."""
    rel = sub(point, origin)
    t = max(0.0, dot(rel, direction))
    return dist(point, add(origin, scale(direction, t)))
