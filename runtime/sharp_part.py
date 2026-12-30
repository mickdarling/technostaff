"""Which part of the staff's picture deserves full detail, and how a second, steered projector would get there.

The steering is that of docs/FOVEATED_PROJECTION.md: by where someone looks, by what the scene has to offer, or by both.
On the Gen 1 staff it saves drawing: everything else is drawn with a quarter of the detail along each side. On a head
with a narrow second projector the same spot gives the angles of its mirror. No such head exists yet, so the angles are
only shown.

The camera ring sees which way a head is turned, not where the eyes point. That is a poor guide, and ``doubt`` says so:
the part grows until it covers the gaze 95 % of the time, or until it fills the narrow picture.
"""
from __future__ import annotations

import math
from collections.abc import Callable, Sequence
from dataclasses import dataclass, field

from mapping.foveated_renderer import MODES, Aim, Look, Steering, SteeringMirror, grown
from mapping.scene import Detail, hall
from mapping.webcam_eye_tracker import HEAD_ONLY
from sim.parallax import Wall
from sim.vec import Vec, angle_between, sub, unit

STEERS = ("off", *MODES)
FOVEA = math.radians(2.5)  # what an eye sees sharply, to each side
INSET, EDGE = math.radians(34.0), math.radians(3.0)  # the Gen 2 crown's narrow picture: its width, its soft edge
MOST = math.atan(math.tan(0.5 * INSET) * 9 / 16) - EDGE  # its height sets the limit of a round part
UP: Vec = (0.0, 0.0, 1.0)


def hall_behind(wall: Wall) -> tuple[Detail, ...]:
    """What the built-in scene has to look at behind this wall. Its pictures are not needed, so they stay tiny."""
    return tuple(hall(wall, per_metre=4, text_per_metre=8).details())


@dataclass(frozen=True)
class Sharp:
    """The sharp part of one picture."""

    person: int
    eye: Vec
    spot: Vec  # on the wall
    surface: str
    radius: float  # rad, as this person sees it
    wanted: float  # rad: what would cover the gaze 95 % of the time. More than ``radius``: the picture is too small
    aim: Aim
    glass: tuple[float, float]  # rad: turn and tilt of a mirror above a narrow projector that looks straight up.
    # At zero it sends the light level to the middle of the wall

    def covers(self, place: Vec) -> bool:
        return angle_between(sub(self.spot, self.eye), sub(place, self.eye)) <= self.radius


@dataclass
class SharpPart:
    """Chooses it, once for every picture."""

    late: float  # s from a look until its picture is on the wall
    scene: Callable[[Wall], Sequence[Detail]] = hall_behind
    mode: str = "off"
    _steering: dict[int, Steering] = field(default_factory=dict)
    _details: tuple[Wall, Sequence[Detail]] | None = None

    def set(self, mode: str) -> None:
        if mode not in STEERS:
            raise ValueError(f"steering is one of {', '.join(STEERS)}")
        self.mode, self._steering = mode, {}

    def see(self, captured: float, heads: Sequence[tuple[int, Vec, Vec | None]]) -> None:
        """Person, middle of the head, facing: as the camera ring reports them."""
        if self.mode == "off":
            return
        self._steering = {k: s for k, s in self._steering.items() if any(k == h[0] for h in heads)}
        for person, head, facing in heads:
            if facing is not None:
                self._of(person).see(Look(captured, head, unit(facing), *HEAD_ONLY))

    def _of(self, person: int) -> Steering:
        if person not in self._steering:
            self._steering[person] = Steering(self.mode)
        return self._steering[person]

    def details(self, wall: Wall) -> Sequence[Detail]:
        if self._details is None or self._details[0] != wall:
            self._details = wall, self.scene(wall)
        return self._details[1]

    def choose(self, now: float, person: int, eye: Vec, surface: str, wall: Wall, crown: Vec) -> Sharp | None:
        """For ``person``, whose window is on ``wall``. None if nothing on that wall is worth it or nobody knows."""
        if self.mode == "off":
            return None
        aim = self._of(person).aim(now, self.details(wall), eye)
        spot = wall.meet(eye, unit(sub(aim.at, eye))) if aim else None
        if aim is None or spot is None:
            return None
        u, v = wall.coordinates(spot)
        if not (0.0 <= u <= wall.width and 0.0 <= v <= wall.height):
            return None
        wanted = grown(FOVEA, aim, self.late)
        ahead = sub(wall.point(0.5 * wall.width, 0.5 * wall.height), crown)
        mirror = SteeringMirror(crown, unit(sub(unit((ahead[0], ahead[1], 0.0)), UP)))
        glass = mirror.angles(unit(sub(unit(sub(spot, crown)), UP)))
        return Sharp(person, eye, spot, surface, min(MOST, wanted), wanted, aim, glass)
