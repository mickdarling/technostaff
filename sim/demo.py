"""End-to-end demo: build a slightly wrong staff, let it find the room, paint it.

Writes figures and ``report.json`` to the output directory. Every check in the
report compares algorithm output with ground truth the algorithms never saw.
Exit status is non-zero if any check fails.
"""

from __future__ import annotations

import json
import math
import random
import statistics
import time
from pathlib import Path

from . import drawings
from .calibration import calibrate, pointing_error, random_build
from .eyesafety import RasterBeam
from .figures import png_bytes
from .interlock import Detector, Interlock, SafetyConfig, SafetyRun, Walk, exclusion_zone, simulate
from .painting import (
    BLACK,
    CYAN,
    Decal,
    Frame,
    ViewerLocked,
    flat_screen_frame,
    paint,
    percentile,
    registration_errors,
    render_positions,
    sigil,
)
from .recovery import RoomMesh, reconstruct
from .render import LongExposure, render_view, side_by_side
from .room import Person, Scene, default_room
from .stabilize import SwayRun, simulate_sway
from .staff import Optics, Pose, RingCamera, Staff, StaffParams, aim, upright
from .structured_light import Scanner, scan_poses
from .trades import report as trade_report
from .vec import Rigid, Vec, dot, sub

STAFF_XY = (2.6, 2.2)
EYE: Vec = (1.0, 0.8, 1.65)  # where the audience stands
ILLUSION_AT: Vec = (3.68, 4.85, 1.60)  # half on the chimney breast, half on the wall behind it
FILTER_OD = 0.5
FAR_WALL: Vec = (6.0, 2.4, 1.5)


def rad(deg: float) -> float:
    return math.radians(deg)


class Twin:
    """A real room, a staff built with errors, and what the staff learned."""

    def __init__(self, seed: int, stride: int):
        self.scene: Scene = default_room()
        self.base: Rigid = upright(STAFF_XY)
        self.nominal = Staff(StaffParams())
        self.truth = Staff(random_build(self.nominal.params, seed, spread=1.0))
        self.ring = RingCamera(self.nominal.params)
        self.matches = Scanner(self.scene, self.truth, self.ring, self.base, stride, seed).scan(scan_poses())
        self.estimate = calibrate(self.nominal, self.ring, self.matches)
        self.mesh: RoomMesh
        self.mesh, self.grid = reconstruct(self.matches, self.estimate, self.ring, stride)

    def mapped_frame(self, pose: Pose, width: int, height: int) -> Frame:
        """Where the staff believes each projector pixel lands, in room coordinates."""
        frame = render_positions(self.mesh, self.estimate.at(pose), Rigid(), width, height)
        frame.position = [None if p is None else self.base.point(p) for p in frame.position]
        return frame


def measure(twin: Twin) -> dict:
    """Score the staff's own map and calibration against the truth."""
    scene, base, ring = twin.scene, twin.base, twin.ring
    poses = [aim(rad(a), rad(e)) for a in range(0, 360, 30) for e in (-30, 0, 30)]
    before = pointing_error(twin.truth, twin.nominal, poses)
    after = pointing_error(twin.truth, twin.estimate, poses)
    surface = []
    for key, vertex in twin.grid.items():
        o, d = ring.ray(*key)
        hit = scene.raycast(base.point(o), base.dir(d))
        surface.append(abs(dot(sub(base.point(vertex.point), hit.point), hit.normal)))
    landing, naive = [], []
    for a in range(0, 360, 45):
        for e in (-20, 5, 30):
            pose = aim(rad(a), rad(e))
            true_optics = twin.truth.at(pose)
            landing += registration_errors(twin.mapped_frame(pose, 96, 54), true_optics, base, scene, 4)
            flat = flat_screen_frame(twin.nominal.at(pose), base, 3.0, 48, 27)
            naive += registration_errors(flat, true_optics, base, scene, 4)
    return {
        "structured_light_matches": len(twin.matches),
        "mesh_vertices": len(twin.mesh.vertices),
        "mesh_triangles": len(twin.mesh.triangles),
        "planes_found": len(twin.mesh.planes),
        "pointing_error_mrad": {
            "as_built_median": 1e3 * statistics.median(before),
            "calibrated_median": 1e3 * statistics.median(after),
            "calibrated_max": 1e3 * max(after),
        },
        "surface_error_mm": {
            "median": 1e3 * statistics.median(surface),
            "p90": 1e3 * percentile(surface, 0.90),
            "p99": 1e3 * percentile(surface, 0.99),
        },
        "landing_error_mm": {
            "median": 1e3 * statistics.median(landing),
            "p90": 1e3 * percentile(landing, 0.90),
            "p99": 1e3 * percentile(landing, 0.99),
            "uncorrected_median": 1e3 * statistics.median(naive),
        },
    }


# --- pictures -----------------------------------------------------------------------

def picture_illusion(twin: Twin, view: tuple[int, int], frame: tuple[int, int], path: Path) -> None:
    """One sigil across the chimney's edge, seen by the audience: raw, then warped."""
    to_target = twin.base.inv_point(ILLUSION_AT)
    rise = to_target[2] - twin.nominal.params.mirror_height
    pose = aim(math.atan2(to_target[1], to_target[0]), math.atan2(rise, math.hypot(*to_target[:2])))
    lit, proj = twin.truth.at(pose), twin.truth.proj

    raw = Frame(*frame, proj.width / frame[0], proj.height / frame[1], [], [])
    for j in range(frame[1]):
        for i in range(frame[0]):
            u, v = raw.pixel_centre(i, j)
            x, y = (u - proj.width / 2) / proj.fx, (proj.height / 2 - v) / proj.fy
            raw.colour.append(sigil(x / 0.17, y / 0.17))
    crown = twin.base.point((0.0, 0.0, twin.nominal.params.mirror_height))
    same_size = 0.17 * math.dist(crown, ILLUSION_AT) / math.dist(EYE, ILLUSION_AT)
    warped = paint(twin.mapped_frame(pose, *frame), ViewerLocked(EYE, ILLUSION_AT, same_size))

    shots = [render_view(twin.scene, twin.base, EYE, ILLUSION_AT, LongExposure([(lit, f)], 0.0), view, rad(24))
             for f in (raw, warped)]
    pixels, width = side_by_side(*shots, *view)
    path.write_bytes(png_bytes(width, view[1], pixels))


def room_dressing():
    """World-locked content: three wall sigils and a half-metre survey grid.

    The grid is offset from the walls so that no surface lies in a grid plane.
    """
    decals = (
        Decal((6.0, 2.9, 1.5), (-1, 0, 0), (0, 0, 1), 0.62),
        Decal((3.0, 4.70, 1.5), (0, -1, 0), (0, 0, 1), 0.52),
        Decal((4.5, 0.0, 1.5), (0, 1, 0), (0, 0, 1), 0.55),
    )

    def content(p: Vec):
        for d in decals:
            if math.dist(p, d.centre) < d.radius * 1.05:
                return d(p)
        near = [abs(math.remainder(c - 0.25, 0.5)) for c in p]
        if sum(n < 0.024 for n in near) >= 2:
            return CYAN
        return (0.05, 0.2, 0.26) if min(near) < 0.009 else BLACK

    return content


def picture_sweep(twin: Twin, view: tuple[int, int], frame: tuple[int, int], path: Path) -> None:
    """What a long exposure of the moving beam would record: 21 footprints."""
    content, footprints = room_dressing(), []
    for a in range(-60, 121, 30):
        for e in (-20, 0, 20):
            pose = aim(rad(a), rad(e))
            footprints.append((twin.truth.at(pose), paint(twin.mapped_frame(pose, *frame), content)))
    pixels = render_view(twin.scene, twin.base, (0.35, 0.45, 1.7), (6.0, 3.9, 1.25),
                         LongExposure(footprints), view, rad(78), spill=0.04)
    path.write_bytes(png_bytes(*view, pixels))


# --- safety and sway ----------------------------------------------------------------

def walk_through(twin: Twin, optics: Optics, seed: int) -> SafetyRun:
    """Two people walk through the live beam at different ranges and speeds."""
    walks = [Walk(((4.2, -0.5, 1.62), (4.0, 5.2, 1.62)), 1.6),
             Walk(((5.3, 5.4, 1.74), (5.1, -0.4, 1.74)), 1.3)]
    lock = Interlock(SafetyConfig())
    lock.arm()
    return simulate(optics, twin.base, walks, Detector(twin.ring, twin.base, random.Random(seed)),
                    lock, duration=5.0)


def sway_rms(run: SwayRun) -> dict[str, float]:
    """RMS picture shift in millimetres, after the first second of settling."""
    settled = sum(t < 1.0 for t in run.times)
    return {name: 1e3 * math.sqrt(statistics.fmean(v * v for v in series[settled:]))
            for name, series in (("uncorrected", run.raw), ("corrected", run.corrected))}


def run(out: str, seed: int = 7, fast: bool = False) -> int:
    started = time.time()
    folder = Path(out)
    folder.mkdir(parents=True, exist_ok=True)
    twin = Twin(seed, 15 if fast else 9)
    vision = measure(twin)

    view, frame = ((180, 120), (160, 90)) if fast else ((450, 300), (320, 180))
    wide = view if fast else (2 * view[0], 2 * view[1])
    picture_illusion(twin, view, frame, folder / "illusion_before_after.png")
    picture_sweep(twin, wide, frame, folder / "sweep_long_exposure.png")

    level = twin.truth.at(aim(0.0, 0.0))
    safety = walk_through(twin, level, seed)
    projecting = sum(s == "emit" for s in safety.states) / len(safety.states)
    person = Person(4.3, 2.35)
    certain = Detector(twin.ring, twin.base, random.Random(seed), miss_rate=0.0)
    zone = exclusion_zone(certain.look([person.head], 0.0)[0], 0.06, 1 / 60, SafetyConfig())
    plan = drawings.draw_plan(twin.scene, twin.base, twin.mesh, person, zone, level, folder / "room_plan.svg")

    sway = simulate_sway(twin.truth, twin.base, FAR_WALL, seed=seed)
    shift = sway_rms(sway)
    drawings.draw_crown(twin.nominal, folder / "crown_section.svg")
    drawings.draw_eye_safety(FILTER_OD, folder / "eye_safety.svg")
    drawings.draw_mirror_size(twin.nominal, folder / "mirror_size.svg")
    drawings.draw_safety_run(safety, folder / "safety_walkthrough.svg")
    drawings.draw_sway(sway, folder / "sway.svg")

    filtered = max(RasterBeam(lumens=34 * 10**-FILTER_OD, beam_diameter=d).worst_ratio()[0]
                   for d in (0.6e-3, 0.8e-3, 1.0e-3))
    landing = vision["landing_error_mm"]
    checks = {
        "calibrated pointing, median < 0.6 mrad": vision["pointing_error_mrad"]["calibrated_median"] < 0.6,
        "mapped surfaces, median error < 8 mm": vision["surface_error_mm"]["median"] < 8,
        "picture lands within 8 mm, median": landing["median"] < 8,
        "at least 20x better than uncorrected": landing["uncorrected_median"] > 20 * landing["median"],
        "no lit ray ever touched a head": safety.lit_head_rays == 0,
        "people really did cross the beam": safety.unprotected_rays > 200,
        "still projecting at least half the time": projecting > 0.5,
        "sway reduced at least 10x": shift["uncorrected"] > 10 * shift["corrected"],
        "filtered beam inside Class 2 (estimate)": filtered < 1.0,
    }
    result = {
        "seed": seed,
        "vision": vision,
        "safety_walkthrough": {
            "lit_rays_on_heads": safety.lit_head_rays,
            "rays_on_heads_without_interlock": safety.unprotected_rays,
            "closest_lit_ray_to_a_head_mm": 1e3 * min(safety.clearance),
            "share_of_time_projecting": projecting,
            **plan,
        },
        "sway_rms_mm": shift,
        "filtered_class2_ratio_worst": filtered,
        "trades": trade_report(),
        "checks": checks,
        "all_checks_pass": all(checks.values()),
    }
    (folder / "report.json").write_text(json.dumps(rounded(result), indent=2, allow_nan=False) + "\n")
    for name, ok in checks.items():
        print(f"  {'pass' if ok else 'FAIL'}  {name}")
    print(f"Wrote figures and report.json to {folder}/ ({time.time() - started:.0f} s)")
    return 0 if result["all_checks_pass"] else 1


def finite(value):
    """JSON has no infinity. ``None`` stands for "never" or "without limit"."""
    if isinstance(value, dict):
        return {k: finite(v) for k, v in value.items()}
    if isinstance(value, (list, tuple)):
        return [finite(v) for v in value]
    return None if isinstance(value, float) and math.isinf(value) else value


def rounded(value, digits: int = 4):
    """Trim floats to ``digits`` significant figures so reports diff cleanly."""
    if isinstance(value, dict):
        return {k: rounded(v, digits) for k, v in value.items()}
    if isinstance(value, (list, tuple)):
        return [rounded(v, digits) for v in value]
    return float(f"{value:.{digits}g}") if isinstance(value, float) else value
