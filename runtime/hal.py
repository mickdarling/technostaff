"""What the software needs from the hardware, and nothing about how it is done.

Each part of the staff is one small interface. ``mock_staff()`` returns a complete simulated staff that has them all;
drivers for the real parts will fulfil the same ones. Positions are in the staff's home frame: metres, origin at the
foot, z up, the way the staff stood when it was calibrated.
"""
from __future__ import annotations

from collections.abc import Callable
from dataclasses import dataclass, field
from typing import TYPE_CHECKING, Protocol, runtime_checkable

from sim.staff import Pose
from sim.structured_light import Correspondence
from sim.vec import Vec

if TYPE_CHECKING:
    from .mock import MockStaff
    from .projection_engine import DrawList


@dataclass(frozen=True)
class Turned:
    """Where the mirror points, by its encoders, and how fast the beam turns."""

    azimuth: float
    elevation: float
    rate: float  # rad/s of the beam
    settled: bool


@dataclass(frozen=True)
class MotionSample:
    time: float
    rates: tuple[float, float]  # rad/s about the two level axes
    still_lean: tuple[float, float]  # rad, from gravity: right only when nothing moves


@dataclass(frozen=True)
class Head:
    """One person seen by the camera ring. The bearing is in the staff's own frame at that moment."""

    person: int
    origin: Vec
    bearing: Vec
    range: float
    facing: Vec | None = None


@dataclass(frozen=True)
class Look:
    captured: float
    heads: tuple[Head, ...]
    lean: tuple[float, float] | None = None  # from fixed points on the walls, once they are mapped


@dataclass(frozen=True)
class EyesInBeam:
    """Eyes found by the camera that looks out through the mirror, in pixels of the picture."""

    captured: float
    spots: tuple[tuple[float, float], ...]


@dataclass(frozen=True)
class CameraPose:
    """A film camera's place, from its tracker."""

    captured: float
    eye: Vec
    target: Vec
    focal: float = 35e-3


@runtime_checkable
class Clock(Protocol):
    def now(self) -> float: ...


@runtime_checkable
class ProjectorOut(Protocol):
    """The video output. ``show`` hands over the next frame; light follows a frame or two later.

    An output that draws the pixels looks at them first. If they are wrong it shows black and says why. It has a mark
    ``draws = True``, and then the engine leaves out the tiles. ``making`` is how many seconds may pass until a picture
    is handed over. The masks are made larger by what a head can move in that time, and a later picture is not shown.
    """

    def show(self, picture: DrawList) -> str | None: ...


@runtime_checkable
class Gimbal(Protocol):
    """Pan and tilt, with their encoders."""

    def move(self, azimuth: float, elevation: float) -> None: ...
    def read(self) -> Turned: ...


@runtime_checkable
class CameraRing(Protocol):
    def look(self) -> Look | None: ...  # the newest result, once; None if there is nothing new


@runtime_checkable
class BeamCamera(Protocol):
    """The infrared camera on the projector's own axis."""

    def look(self) -> EyesInBeam | None: ...


@runtime_checkable
class PatternScanner(Protocol):
    """Shows stripe patterns, photographs them with the ring, and matches camera pixels to projector pixels."""

    def capture(self, pose: Pose) -> list[Correspondence]: ...


@runtime_checkable
class Motion(Protocol):
    def read(self) -> list[MotionSample]: ...  # everything since the last call


@runtime_checkable
class SafetyPort(Protocol):
    """The serial line to the interlock board. Battery, dock, photodiodes and switches are all read through it."""

    def write(self, data: bytes) -> None: ...
    def read(self) -> bytes: ...


@runtime_checkable
class Thermometers(Protocol):
    def read(self) -> dict[str, float | None]: ...  # name -> degrees Celsius, None if it does not answer


@runtime_checkable
class Fan(Protocol):
    def set(self, share: float) -> None: ...


@runtime_checkable
class CameraTracker(Protocol):
    def look(self) -> CameraPose | None: ...


@dataclass
class Devices:
    """A whole staff. ``wait`` lets time pass: it sleeps on the real one and steps the world on the simulated one."""

    clock: Clock
    projector: ProjectorOut
    gimbal: Gimbal
    ring: CameraRing
    beam_camera: BeamCamera
    scanner: PatternScanner
    motion: Motion
    safety: SafetyPort
    thermometers: Thermometers
    fan: Fan
    tracker: CameraTracker
    wait: Callable[[float], None]
    simulated: bool = False
    notes: list[str] = field(default_factory=list)

    INTERFACES = {"clock": Clock, "projector": ProjectorOut, "gimbal": Gimbal, "ring": CameraRing,
                  "beam_camera": BeamCamera, "scanner": PatternScanner, "motion": Motion, "safety": SafetyPort,
                  "thermometers": Thermometers, "fan": Fan, "tracker": CameraTracker}

    def __post_init__(self) -> None:
        for name, wanted in self.INTERFACES.items():
            if not isinstance(getattr(self, name), wanted):
                raise TypeError(f"{name} does not provide {wanted.__name__}")


def mock_staff(**options) -> MockStaff:
    """A simulated staff in a simulated room, the same every time for the same options. See runtime/mock.py."""
    from .mock import MockStaff

    return MockStaff(**options)
