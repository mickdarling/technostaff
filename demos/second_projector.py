"""Two projectors and a mirror, measured into one picture, in a made-up room.

    python -m demos.living_room_demo foveate --calibrate

The rig is that of docs/FOVEATED_PROJECTION.md, section 9. Somebody has measured it with a tape and a level, so
everything is a centimetre and a few degrees off. The camera then does what it would do in a living room: it looks at
stripes from the first projector, at dots from the second one by way of the mirror, and at a few plain greys.
"""

from __future__ import annotations

import math
import random
from collections.abc import Callable
from dataclasses import replace
from pathlib import Path

from mapping import structured_light_live as sl
from mapping.foveated_renderer import Aim, FoveatedFrame, FoveatedRenderer, FoveatedRig, light_of, onto
from mapping.homography import Point, apply
from mapping.lens import Beam, Lens, View
from mapping.mirror_calibration import Through, calibrate, lands, match_light, paired, settings
from mapping.raster import Raster, number
from mapping.scene import hall
from mapping.synthetic import FakeMirror, FakeScreen, Shining, WallCamera, knocked
from sim import foveated_projection as study
from sim.parallax import Tile, Wall, drawn_at
from sim.vec import add, scale

from .living_room_demo import SIMULATED, sheet
from .steps import Say

TINTED = (1.0, 0.94, 0.82)  # its white is a little yellower than the first one's
EDGE = 0.10  # share of its light missing in the corners


def lens_of(tile: Tile) -> Lens:
    """The data sheet's lens."""
    return Lens(tile.width, tile.height, 0.5 * tile.width / math.tan(0.5 * tile.fov_h),
                0.5 * tile.height / math.tan(0.5 * tile.fov_v), 0.5 * tile.width, 0.5 * tile.height)


def by_tape() -> tuple[FoveatedRig, View]:
    """The rig as somebody measured it, and its second projector."""
    rig = study.tripod_rig()
    narrow = rig.narrow
    if not isinstance(narrow, Tile):
        raise TypeError("the study's projectors come from data sheets")
    return replace(rig, narrow_lumens=rig.narrow_lumens * 10.0 ** -study.FILTER), View(lens_of(narrow), narrow.origin,
                                                                                 narrow.axes)


def as_it_stands(rig: FoveatedRig, view: View, rng: random.Random, metres: float = 0.01,
                 turn: float = math.radians(3.0)) -> tuple[FoveatedRig, View]:
    """What is really there: everything ``metres`` and ``turn`` from where the tape says, and the lens 2 % off."""
    n = view.lens
    lens = replace(n, fx=1.02 * n.fx, fy=1.02 * n.fy, cx=n.cx + 0.01 * n.width, cy=n.cy - 0.012 * n.width)
    real = knocked(replace(view, lens=lens), metres, turn, rng)
    m = rig.mirror
    # The mirror's axes and its face are three directions, so a made-up view carries them along.
    pivot = knocked(View(lens, m.pivot, (m.yaw_axis, m.rest, (0.0, 0.0, 1.0))), metres, turn, rng)
    face = knocked(View(lens, m.pivot, (m.rest, m.rest, m.rest)), 0.0, turn, rng)
    mirror = replace(m, pivot=pivot.origin, yaw_axis=pivot.axes[0], rest=face.axes[0], offset=m.offset + 0.002,
                     skew=(rng.gauss(0.0, 0.008), rng.gauss(0.0, 0.008)))
    least = min(TINTED)
    return replace(rig, narrow=Beam.from_view(real), mirror=mirror, narrow_lumens=least * rig.narrow_lumens,
                   tint=(least / TINTED[0], least / TINTED[1], least / TINTED[2])), real


def misplaced(rig: FoveatedRig, view: View, real: FoveatedRig, real_view: View, spots: int = 40, seed: int = 1
              ) -> tuple[float, float]:
    """Metres on the wall between where ``rig`` thinks the second picture lands and where it does: median, worst.

    Its corners, its middle and the middles of its edges, with the mirror turned to ``spots`` places. The angles are
    exact here: how far the servos miss them comes on top.
    """
    rng, wall, off = random.Random(seed), rig.wall, []
    beam, n = Beam.from_view(view), real_view.lens
    for _ in range(spots):
        target = wall.point(rng.uniform(0.15, 0.85) * wall.width, rng.uniform(0.2, 0.8) * wall.height)
        angles = rig.mirror.within(*rig.mirror.aim(beam, target))
        there, here = lands(real_view, real.mirror, wall, *angles), lands(view, rig.mirror, wall, *angles)
        for i in (0.0, 0.5, 1.0):
            for j in (0.0, 0.5, 1.0):
                p = i * n.width, j * n.height
                true, mine = apply(there, p), apply(here, p)
                if true and 0.0 < true[0] < wall.width and 0.0 < true[1] < wall.height:
                    off.append(math.dist(true, mine) if mine else math.inf)
    off.sort()
    return off[len(off) // 2], off[-1]


def second_projector(folder: Path, seed: int = 3, pixels: int = 960, step: float = study.SERVO_STEP, say: Say = print
                     ) -> dict[str, float]:
    say(SIMULATED)
    folder.mkdir(parents=True, exist_ok=True)
    rng = random.Random(seed)
    rig, view = by_tape()
    real, real_view = as_it_stands(rig, view, rng)
    wall = rig.wall
    time = [0.0]

    def clock() -> float:
        return time[0]

    def wait(s: float) -> None:
        time[0] += s

    first, second = (FakeScreen(p.width, p.height, clock, 0.08) for p in (rig.wide, rig.narrow))
    mirror = FakeMirror(step, seed)
    lens = replace(Lens.from_field(pixels, pixels * 9 // 16, math.radians(75.0)), k1=-0.04)
    at = add(wall.point(0.42 * wall.width, 0.55 * wall.height), scale(wall.normal, 3.2))
    wide = Beam.from_tile(rig.wide) if isinstance(rig.wide, Tile) else rig.wide
    behind_glass = Beam.from_view(real_view)
    full = light_of(wide, rig.wide_lumens, wall)
    eye = WallCamera(
        View.toward(lens, at, wall.point(0.5 * wall.width, 0.5 * wall.height)), wall,
        [Shining(first, lambda: wide, rig.wide_lumens, black=1e-3),
         Shining(second, lambda: real.mirror.mirrored(behind_glass, *mirror.angles), rig.narrow_lumens, TINTED, EDGE,
                 1e-3)],
        clock, 0.6 / full.lux(0.5 * wall.width, 0.5 * wall.height), lag=0.05, seed=seed)

    second.show(Raster(second.width, second.height))
    stripes = sl.PatternSet(first.width, first.height)
    matches = sl.decode(stripes, sl.capture(stripes, first, eye, 0.25, 1, wait), stride=max(2, pixels // 240))
    through = Through(matches, onto(wide, wall))
    first.show(Raster(first.width, first.height))
    got = calibrate(view, rig.mirror, wall, second, eye, mirror, through, step, wait=wait)
    light = match_light(wall, wide, rig.wide_lumens, got.fit, settings(view, rig.mirror, wall)[1], (first, second), eye,
                        mirror, through, wait=wait)
    done = paired(rig, got.fit, light)

    before, after = misplaced(rig, view, real, real_view), misplaced(done, got.fit.view, real, real_view)
    say(f"{got.settings} mirror settings, {got.fit.spots} dots. They fit within {1e3 * got.fit.error:.1f} mm, and "
        f"within {1e3 * got.check:.1f} mm where they were only checked. {100 * got.fit.strays:.0f} % were misread.")
    say(f"By tape measure the sharp picture would lie {1e2 * before[0]:.0f} cm off, up to {1e2 * before[1]:.0f}. Now "
        f"it lies {1e3 * after[0]:.1f} mm off, up to {1e3 * after[1]:.1f}.")
    say(f"Its white needs {100 * light.needed:.0f} % of its light at most spots, up to {100 * light.most:.0f} where it "
        "falls slantwise, with red, green and blue at " + ", ".join(f"{100 * t:.0f}" for t in light.tint)
        + f" %. Uneven by {100 * light.uneven:.0f} %.")
    for remark in [*got.remarks, *light.remarks()]:
        say(f"Careful: {remark}.")
    sheet_of(folder / "calibrated.png", rig, done, real, mirror)
    say(f"The wall before and after, with the sharp patch on a face: {folder / 'calibrated.png'}")
    return {"dots": got.fit.spots, "fit_mm": 1e3 * got.fit.error, "check_mm": 1e3 * got.check,
            "before_mm": 1e3 * before[1], "after_mm": 1e3 * after[1], "after_median_mm": 1e3 * after[0],
            "needed": light.needed, "most": light.most, "red": light.tint[0], "blue": light.tint[2],
            "uneven": light.uneven, "remarks": len(got.remarks) + len(light.remarks())}


def sheet_of(path: Path, rig: FoveatedRig, done: FoveatedRig, real: FoveatedRig, mirror: FakeMirror) -> None:
    scene, eye = hall(), study.VIEWER
    detail = max(scene.details(), key=lambda d: d.weight)
    aim = Aim(detail.at, 0.0, 0.0, detail.name)
    columns = []
    for title, belief in (("measured by tape", rig), ("measured by camera", done)):
        r = FoveatedRenderer(belief, scene, core=math.radians(4.0))
        for k in range(3):  # so that the mirror has arrived
            frame = r.frame(k, eye, aim, blank=k < 2)
        glass = mirror.turn(*frame.glass)
        frame = r.frame(3.0, eye, aim, glass=glass)
        truth = replace(frame, seen=real.mirror.mirrored(real.narrow, *mirror.angles))
        shown = FoveatedRenderer(real, scene)
        middle = belief.wall.coordinates(drawn_at(belief.wall, eye, detail.at))
        columns.append([(f"{title}", part_of_wall(shown, truth, belief.wall, middle, 2.4)),
                        ("closer", part_of_wall(shown, truth, belief.wall, middle, 0.9))])
    sheet(columns, path)


def part_of_wall(r: FoveatedRenderer, frame: FoveatedFrame, wall: Wall, middle: Point, across: float,
                 width: int = 360) -> Raster:
    """What the wall shows around ``middle``, ``across`` metres wide."""
    height = round(width * 9 / 16)
    left, top = middle[0] - 0.5 * across, middle[1] + 0.5 * across * height / width
    spots = [(left + (i + 0.5) * across / width, top - (j + 0.5) * across / width)
             for j in range(height) for i in range(width)]
    levels: Callable[[float], int] = lambda c: round(number(min(1.0, c)))  # noqa: E731
    return Raster(width, height, bytearray(levels(c) for lit in r.wall_light(frame, spots) for c in lit))
