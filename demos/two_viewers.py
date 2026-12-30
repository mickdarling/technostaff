"""Two people who do not exist share a wall: what the projector sends, what each of them sees, and how right it is.

    python -m demos.living_room_demo simulate --split
"""

from __future__ import annotations

import math
from collections.abc import Callable, Sequence
from dataclasses import replace
from pathlib import Path

from mapping.projector_output import Shown
from mapping.shared_wall import APART, Split
from mapping.webcam_eye_tracker import EyeTrackerBackend, Sighting, SyntheticTracker, Traits
from runtime.demo_rig import DemoRig, placed
from sim.parallax import Wall, drawn_at, fair_view
from sim.vec import Vec, add, angle_between, dot, scale, sub

from . import steps
from .living_room_demo import SIMULATED, as_seen, sheet

SEATS = 0.8  # m between two people on one sofa


class Several:
    """The sightings of several trackers in one, as one camera sees several faces."""

    def __init__(self, *trackers: EyeTrackerBackend):
        self.trackers = trackers
        self.traits: Traits = trackers[0].traits

    def poll(self, now: float) -> list[Sighting]:
        return [s for t in self.trackers for s in t.poll(now)]

    def close(self) -> None:
        for t in self.trackers:
            t.close()


def sitters(rig: DemoRig, apart: float = SEATS) -> list[Callable[[float], tuple[Vec, Vec, Vec]]]:
    """Two people beside each other on the sofa, who sway a little and look at what is before them."""
    x, y, z = placed(rig.sofa)
    wide, high = rig.picture

    def person(side: float, tempo: float) -> Callable[[float], tuple[Vec, Vec, Vec]]:
        def at(t: float) -> tuple[Vec, Vec, Vec]:
            u = x + 0.5 * side * apart + 0.04 * math.sin(tempo * t)
            v = z + 0.01 * math.sin(1.7 * tempo * t)
            return (u + 0.0315, y, v), (u - 0.0315, y, v), (0.5 * wide + 0.25 * side * wide, 0.5, 0.5 * high)
        return at

    return [person(-1.0, 0.7), person(1.0, 0.9)]


def off(wall: Wall, eye: Vec, place: Vec, spot: Vec, depth: float) -> float:
    """Radians, as ``eye`` sees it, between where a thing ``depth`` behind the wall is shown and where it belongs.

    The picture was drawn for ``place``, and there the thing shows at ``spot`` on the wall.
    """
    near = dot(sub(place, wall.corner), wall.normal)
    thing = add(spot, scale(sub(spot, place), depth / near))
    return angle_between(sub(spot, eye), sub(drawn_at(wall, eye, thing), eye))


def judge(wall: Wall, eye: Vec, split: Split, side: int, depth: float) -> tuple[float, float]:
    """For one viewer: how much of the wall is right for them, and how far off the rest of their half is at worst."""
    n = 200
    spots = [(k + 0.5) * wall.width / n for k in range(n)]
    errors = [off(wall, eye, split.place(u), wall.point(u, 0.5 * wall.height), depth) for u in spots]
    mine = [e for u, e in zip(spots, errors) if (u > split.seam) == bool(side)]
    return sum(e < math.radians(0.1) for e in errors) / n, max(mine)


def simulate(rig: DemoRig, folder: Path, seconds: float = 4.0, width: int = 640, apart: float = SEATS,
             say: steps.Say = print) -> dict[str, float]:
    say(SIMULATED)
    folder.mkdir(parents=True, exist_ok=True)
    paths = sitters(rig, apart)
    seen_from = placed(rig.eye_camera["at"])

    def watched() -> Several:
        return Several(*(SyntheticTracker(p, rig.traits(), seen_from, k + 1, person=k) for k, p in enumerate(paths)))

    pictures: dict[str, Shown] = {}
    for name in ("split", "one for both"):
        show = replace(rig, draw_width=width, split=name == "split", everybody=name != "split").show(watched())
        for k in range(round(30 * seconds)):
            pictures[name] = show.frame(k / 30.0)
        ahead = (round(30 * seconds) - 1) / 30.0 + show.lead + 0.5 * show.hold
    beam, wall = show.renderer.beam, rig.wall
    eyes = [scale(add(*p(ahead)[:2]), 0.5) for p in paths]
    field = math.degrees(2.3 * math.atan(0.5 * wall.width / rig.sofa[1]))
    columns = [[("sent by the projector", s.picture)]
               + [(f"{who}, {name}", as_seen(beam, wall, s.picture, eye, field=field))
                  for who, eye in zip(("left", "right"), eyes)] for name, s in pictures.items()]
    sheet(columns, folder / "two_viewers.png")

    shown, depth = pictures["split"], show.renderer.scene.depth(wall)
    split = shown.split
    if split is None or shown.sharing != APART:
        raise RuntimeError(f"these two do not get a side each: {shown.sharing or 'nobody shares'}")
    # Where the pictures are right is a matter of the seam. How well the eyes were found is another one, so here
    # the picture is taken as drawn for the eyes themselves.
    exact = Split(eyes[0], eyes[1], split.seam, split.width)
    middle = fair_view(eyes)
    both = Split(middle, middle, split.seam, split.width)
    first = Split(eyes[0], eyes[0], split.seam, split.width)
    out = {"exact": min(judge(wall, eye, exact, k, depth)[0] for k, eye in enumerate(eyes)),
           "off_deg": _worst(wall, eyes, exact, depth), "together_deg": _worst(wall, eyes, both, depth),
           "first_only_deg": _worst(wall, eyes, first, depth), "seam_m": split.width,
           "stretch": stretch(wall, exact, depth)}
    say(f"Two people {apart:.1f} m apart, {rig.sofa[1]:.1f} m from a picture {wall.width:.1f} m wide.")
    say(f"A side each: {100 * out['exact']:.0f} % of the wall is exactly right for each of them. On the seam between, "
        f"{split.width:.2f} m wide, it is off by up to {out['off_deg']:.1f} degrees, and far things look up to "
        f"{out['stretch']:.1f} times as wide.")
    say(f"One picture for the place between them is off by {out['together_deg']:.1f} degrees for both, everywhere. "
        f"Drawn for one of them alone it is off by {out['first_only_deg']:.1f} for the other.")
    say(f"Pictures: {folder / 'two_viewers.png'}")
    return out


def stretch(wall: Wall, split: Split, depth: float) -> float:
    """How many times too wide the farthest thing is drawn, at worst."""
    def shown_at(u: float) -> float:
        place, spot = split.place(u), wall.point(u, 0.5 * wall.height)
        near = dot(sub(place, wall.corner), wall.normal)
        return wall.coordinates(add(spot, scale(sub(spot, place), depth / near)))[0]

    n = 400
    thing = [shown_at(k * wall.width / n) for k in range(n + 1)]
    ways = [b - a for a, b in zip(thing, thing[1:])]
    return max(ways[0], ways[-1]) / min(ways)


def _worst(wall: Wall, eyes: Sequence[Vec], split: Split, depth: float) -> float:
    return math.degrees(max(judge(wall, eye, split, k, depth)[1] for k, eye in enumerate(eyes)))
