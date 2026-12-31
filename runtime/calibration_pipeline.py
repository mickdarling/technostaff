"""Start-up test, room scan, and the calibration profile that is kept between runs.

1. ``self_test``  works every part a little and says what does not answer
2. ``scan``       turns the head through a schedule of directions and collects matches
3. ``solve``      finds how this staff was really built, checked on matches the solver did not use
4. ``map_room``   finds the walls in the scan
5. ``Profile``    keeps the result in a file that notices damage, age and another staff

A profile is refused rather than used with a doubt: a wrong one would put the masks in the wrong place.
"""
from __future__ import annotations

import hashlib
import json
import math
import os
import random
import tempfile
from collections.abc import Callable, Iterable, Sequence
from dataclasses import asdict, dataclass, field
from pathlib import Path
from typing import TYPE_CHECKING, Any

from sim.calibration import PARAMETERS, calibrate, pack, unpack
from sim.recovery import find_planes, fuse
from sim.staff import Pose, RingCamera, Staff, StaffParams, aim
from sim.structured_light import Correspondence, scan_poses
from sim.vec import cross, dot, scale, sub

from .projection_engine import RoomMap, Surface

if TYPE_CHECKING:
    from .system import Runtime

VERSION = 1
GOOD_MRAD = 1.5  # greatest usual miss between camera ray and projector ray that is accepted
FEWEST = 150  # matches
BUILD_LIMIT = 1.6  # times the build tolerance: beyond that something is assembled wrongly
MAX_AGE_DAYS = 30.0


class CalibrationError(RuntimeError):
    pass


# --- 1. start-up test ---------------------------------------------------------------------------------------

@dataclass(frozen=True)
class Check:
    name: str
    ok: bool
    detail: str
    needed: bool = True  # False: worth knowing, but the staff may run

    def line(self) -> str:
        return f"{'ok  ' if self.ok else 'FAIL' if self.needed else 'warn'}  {self.name}: {self.detail}"


def self_test(run: Runtime, move: bool = True) -> list[Check]:
    """Everything that can be tested with the laser off. Takes a few seconds."""
    d, out = run.devices, []
    run.run_for(0.6)
    s = run.status
    if s is None:
        return [Check("interlock board", False, "no message; is the key on run?")]
    out.append(Check("interlock board", True, f"answers, state {s.state}"))
    out.append(Check("interlock ready", s.fault == "NONE", "nothing to object to" if s.fault == "NONE"
                     else f"{s.fault}: {run.fault_text(s.fault)}"))
    armed = s.state in ("prove", "warm", "lit", "hold")
    out.append(Check("laser supply", armed or s.laser_v < 1.0, f"{s.laser_v:.1f} V at the projector's line"
                     + ("" if armed or s.laser_v < 1.0 else " although the interlock is not armed")))
    out.append(Check("battery", s.pack_v > 13.0, f"{s.pack_v:.1f} V, about {100 * (run.power.gauge.share or 0):.0f}%"))
    out.append(Check("proof of the wired gate", s.proved_cover and s.proved_stop,
                     "both contacts proved since power-up" if s.proved_cover and s.proved_stop else
                     "try to arm once with the cover off and once with the stop button in", needed=False))
    lean = math.degrees(math.hypot(*run.engine.lean()))
    out.append(Check("standing upright", lean < 5.0, f"{lean:.1f}° from vertical"))
    look = run.engine.look
    out.append(Check("camera ring", look is not None and d.clock.now() - look.captured < 0.15,
                     "sees nothing" if look is None
                     else f"last picture {1000 * (d.clock.now() - look.captured):.0f} ms ago"))
    out.append(Check("motion sensor", run.motion_count > 100, f"{run.motion_count} readings"))
    for name, celsius in run.temperatures.items():
        out.append(Check(f"temperature, {name}", celsius is not None and -10 < celsius < 60,
                         "no answer" if celsius is None else f"{celsius:.0f} °C"))
    if move:
        out.append(_moves(run))
    return out


def _moves(run: Runtime) -> Check:
    g, start = run.devices.gimbal, run.devices.gimbal.read()
    worst = 0.0
    for az, el in ((start.azimuth + 0.35, 0.2), (start.azimuth - 0.35, -0.2), (start.azimuth, start.elevation)):
        g.move(az, el)
        run.run_until(lambda: g.read().settled, 2.0)
        at = g.read()
        worst = max(worst, abs(math.remainder(at.azimuth - az, 2 * math.pi)), abs(at.elevation - el))
    return Check("pan and tilt", worst < math.radians(0.2), f"furthest from its order: {math.degrees(worst):.2f}°")


# --- 2. scan ------------------------------------------------------------------------------------------------

FULL, QUICK = scan_poses(), scan_poses(60.0, (-42.0, -2.0, 38.0))


def scan(run: Runtime, poses: Iterable[Pose] = FULL, progress: Callable[[int, int], None] = lambda i, n: None,
         seconds: float | None = None) -> list[Correspondence]:
    """Turn, settle, show the patterns, match. The laser has to be on, so a person has to have armed it."""
    poses, found = list(poses), []
    if not run.lit:
        raise CalibrationError("the laser is off: turn the key to arm and wait for the picture")
    each = run.pattern_seconds if seconds is None else seconds
    for n, pose in enumerate(poses, 1):
        az, el = pose.pan, 2 * pose.beta + math.pi / 2
        run.devices.gimbal.move(az, el)
        if not run.run_until(lambda: run.devices.gimbal.read().settled, 6.0):  # it may have to go the long way round
            raise CalibrationError(f"the head did not reach direction {n} of {len(poses)}")
        run.run_for(each)
        if not run.lit and not run.run_until(lambda: run.lit, 5.0):
            raise CalibrationError(f"stopped at direction {n} of {len(poses)}: {run.why_dark()}")
        turned = run.devices.gimbal.read()
        found += run.devices.scanner.capture(aim(turned.azimuth, turned.elevation))
        progress(n, len(poses))
    if len(found) < FEWEST:
        raise CalibrationError(f"only {len(found)} matches; {FEWEST} are needed. Is the room too bright?")
    return found


# --- 3. solve -----------------------------------------------------------------------------------------------

def misses(staff: Staff, ring: RingCamera, corr: Sequence[Correspondence]) -> list[float]:
    """For each match, the angle by which the camera's ray and the projector's ray pass each other."""
    out: list[float] = []
    at = {pose: staff.at(pose) for pose in {c.pose for c in corr}}
    for c in corr:
        optics = at[c.pose]
        o, d = ring.ray(c.cam, c.ix, c.iy)
        po, pd = optics.virtual_ray(c.u, c.v)
        plane = cross(sub(o, po), pd)
        size = math.sqrt(dot(plane, plane))
        out.append(abs(dot(d, plane)) / size if size > 1e-12 else 0.0)
    return out


def _middle(values: list[float], share: float = 0.5) -> float:
    return sorted(values)[min(len(values) - 1, int(share * len(values)))]


@dataclass(frozen=True)
class Solution:
    staff: Staff
    before_mrad: float  # usual miss with the drawing's numbers
    after_mrad: float  # usual miss on matches the solver never saw
    worst_mrad: float  # 95 of 100 are better than this
    matches: int


def solve(nominal: Staff, ring: RingCamera, corr: list[Correspondence], samples: int = 300, seed: int = 0) -> Solution:
    mixed = random.Random(seed).sample(corr, len(corr))
    kept = max(40, len(mixed) // 5)
    held, used = mixed[:kept], mixed[kept:]
    staff = calibrate(nominal, ring, used, samples, seed)
    before, after = misses(nominal, ring, held), misses(staff, ring, held)
    result = Solution(staff, 1000 * _middle(before), 1000 * _middle(after), 1000 * _middle(after, 0.95), len(corr))
    if result.after_mrad > GOOD_MRAD:
        raise CalibrationError(f"the rays still miss each other by {result.after_mrad:.1f} mrad; "
                               f"{GOOD_MRAD} is the most that is accepted")
    problem = _outside_build(staff.params, nominal.params)
    if problem:
        raise CalibrationError(problem)
    return result


def _outside_build(found: StaffParams, nominal: StaffParams) -> str:
    if unpack(pack(found), nominal) != found:
        return "it changes a size that the calibration does not measure"
    for (name, tolerance, _), got, meant in zip(PARAMETERS, pack(found), pack(nominal)):
        if not math.isfinite(got) or abs(got - meant) > BUILD_LIMIT * tolerance:
            return f"{name} came out {abs(got - meant) / tolerance:.1f} times its build tolerance away from the drawing"
    return ""


# --- 4. the room --------------------------------------------------------------------------------------------

def map_room(staff: Staff, ring: RingCamera, corr: list[Correspondence], name: str = "scanned room") -> RoomMap:
    """Walls as rectangles, as far as the scan saw them. Slanted and small faces are left out."""
    grid = fuse(corr, staff, ring)
    planes = find_planes(grid, tries=60, viewpoint=(0.0, 0.0, staff.params.ring_height))
    surfaces: list[Surface] = []
    up = (0.0, 0.0, 1.0)
    for index, plane in enumerate(planes):
        n = plane.normal
        if abs(n[2]) > 0.05:
            continue
        points = [v.point for v in grid.values() if v.plane == index]
        right = cross(up, n)
        size = math.sqrt(dot(right, right))
        right = scale(right, 1 / size)
        along_wall = sorted(dot(p, right) for p in points)
        heights = sorted(p[2] for p in points)
        cut = len(points) // 100  # a hundredth at each end may be stray
        left, end = along_wall[cut], along_wall[-1 - cut]
        low, high = heights[cut], heights[-1 - cut]
        if end - left < 0.8 or high - low < 0.8:
            continue
        flat = scale((n[0], n[1], 0.0), 1 / math.hypot(n[0], n[1]))
        corner = (plane.offset * flat[0] + left * right[0], plane.offset * flat[1] + left * right[1], low)
        surfaces.append(Surface(f"wall {len(surfaces) + 1}", corner, right, up, end - left, high - low))
    if not surfaces:
        raise CalibrationError("no wall found in the scan")
    return RoomMap(tuple(surfaces), name)


# --- 5. the profile -----------------------------------------------------------------------------------------

@dataclass(frozen=True)
class Profile:
    staff_id: str
    made: float  # seconds since 1970
    params: StaffParams
    room: RoomMap
    miss_mrad: float
    worst_mrad: float
    matches: int
    simulated: bool = False
    version: int = VERSION
    notes: str = ""

    def to_dict(self) -> dict:
        d = asdict(self) | {"room": self.room.to_dict()}
        d["seal"] = seal(d)
        return d

    def save(self, path: Path) -> None:
        """Written beside the old file and then swapped, so that a power cut leaves one of the two whole."""
        path = Path(path)
        path.parent.mkdir(parents=True, exist_ok=True)
        fd, temporary = tempfile.mkstemp(dir=path.parent, prefix=path.name, suffix=".new")
        try:
            with os.fdopen(fd, "w") as f:
                json.dump(self.to_dict(), f, indent=1)
                f.flush()
                os.fsync(f.fileno())
            os.replace(temporary, path)
        except BaseException:
            Path(temporary).unlink(missing_ok=True)
            raise


def seal(d: dict) -> str:
    """A check sum over everything else in the file. It finds damage, not forgery."""
    body = json.dumps({k: v for k, v in d.items() if k != "seal"}, sort_keys=True, default=list)
    return hashlib.sha256(json.dumps(json.loads(body), sort_keys=True).encode()).hexdigest()


def load(path: Path, staff_id: str, now: float, nominal: StaffParams = StaffParams(),
         simulated: bool = False) -> Profile:
    """The profile in ``path``, or a CalibrationError that says what is wrong with it."""
    try:
        d = json.loads(Path(path).read_text())
        if d.get("seal") != seal(d):
            raise CalibrationError("the file is damaged: its check sum is wrong")
        if d["version"] != VERSION:
            raise CalibrationError(f"made by version {d['version']} of this program, not {VERSION}")
        plain: dict[str, Any] = {k: tuple(v) if isinstance(v, list) else v for k, v in d["params"].items()}
        params = StaffParams(**plain)
        profile = Profile(d["staff_id"], d["made"], params, RoomMap.from_dict(d["room"]), d["miss_mrad"],
                          d["worst_mrad"], d["matches"], d["simulated"], d["version"], d["notes"])
    except FileNotFoundError:
        raise CalibrationError("no profile yet: run the calibration") from None
    except (KeyError, TypeError, ValueError, AttributeError) as e:
        raise CalibrationError(f"the file cannot be read: {e}") from None
    if profile.staff_id != staff_id:
        raise CalibrationError(f"it belongs to staff {profile.staff_id!r}")
    if profile.simulated and not simulated:
        raise CalibrationError("it was made by the simulation")
    if profile.miss_mrad > GOOD_MRAD or profile.matches < FEWEST:
        raise CalibrationError("it was not good enough when it was made")
    age = (now - profile.made) / 86400
    if not -0.01 < age < MAX_AGE_DAYS:
        raise CalibrationError(f"it is {age:.0f} days old; {MAX_AGE_DAYS:.0f} is the limit")
    problem = _outside_build(params, nominal)
    if problem:
        raise CalibrationError(problem)
    return profile


# --- all of it ----------------------------------------------------------------------------------------------

@dataclass
class Report:
    """What a calibration did, for the operator and the log."""

    checks: list[Check] = field(default_factory=list)
    solution: Solution | None = None
    profile: Profile | None = None
    seconds: float = 0.0


def calibrate_staff(run: Runtime, *, poses: Iterable[Pose] = FULL, path: Path | None = None, wall_clock: float = 0.0,
                    progress: Callable[[str], None] = lambda text: None, seconds: float | None = None,
                    samples: int = 300, patience: float = 60.0) -> Report:
    """From a cold staff to a stored profile. The laser has to be armed by a person on the way."""
    began, report = run.devices.clock.now(), Report()
    progress("testing the parts")
    report.checks = self_test(run)
    bad = [c for c in report.checks if c.needed and not c.ok]
    if bad:
        raise CalibrationError("; ".join(f"{c.name}: {c.detail}" for c in bad))
    if not run.lit:
        progress("waiting for a person to arm the laser")
        if not run.run_until(lambda: run.lit, patience):
            raise CalibrationError(f"the laser did not come on: {run.why_dark()}")
    poses = list(poses)
    corr = scan(run, poses, lambda i, n: progress(f"direction {i} of {n}"), seconds)
    progress(f"solving with {len(corr)} matches")
    ring = RingCamera(run.nominal.params)
    report.solution = solve(run.nominal, ring, corr, samples)
    progress("looking for the walls")
    room = map_room(report.solution.staff, ring, corr)
    s = report.solution
    report.profile = Profile(run.staff_id, wall_clock, s.staff.params, room, s.after_mrad, s.worst_mrad, s.matches,
                             run.devices.simulated)
    if path is not None:
        report.profile.save(path)
    run.use_profile(report.profile)
    report.seconds = run.devices.clock.now() - began
    progress(f"done: rays miss by {s.after_mrad:.2f} mrad, {len(room.surfaces)} walls")
    return report
