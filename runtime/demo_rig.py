"""The living-room demo without a staff: a projector on a stand, a webcam, and a computer that is already there.

Three sizes of the same rig. All of them run the same program, ``demos/living_room_demo.py``; the set-up file
says which camera, projector and tracker are there. Moving from a webcam to an infrared tracker is one word.

Places are given the way a tape measures them, from the mark at the picture's lower left corner:
``[right, out from the wall, up]`` in metres.

Prices and shops are in ``procurement/tiers.py``. This file holds only what the program needs to know.
"""

from __future__ import annotations

import json
import math
from collections.abc import Sequence
from dataclasses import asdict, dataclass, field, fields
from pathlib import Path
from typing import Any

from mapping.foveated_renderer import MODES, Steering
from mapping.homography import Matrix
from mapping.lens import Beam, Lens, View
from mapping.projector_output import OffAxisRenderer, Show
from mapping.raster import CARD
from mapping.scene import living_room
from mapping.structured_light_live import rectangle
from mapping.webcam_eye_tracker import SPAN, TELLS_WHEN, TRACKERS, EyeTrackerBackend, Traits
from sim.parallax import Wall
from sim.vec import Vec, sub, unit

# --- light: what may be run with what -------------------------------------------------------------------------

# Laser classes (IEC 60825-1) and lamp risk groups (IEC 62471), the ones any viewer may meet by accident.
HARMLESS = ("Class 1", "Class 2", "RG0", "RG1", "RG2")
STRONG = ("Class 3R", "Class 3B", "Class 4", "RG3")


@dataclass(frozen=True)
class Projector:
    name: str
    width: int
    height: int
    throw: float  # distance over picture width, at the widest setting
    offset: float  # top of the picture over the lens axis, as a share of its height: 1.16 means "116 %"
    lumens: float
    lag: float  # s, one 60 Hz picture, as rated or measured
    hazard: str  # one of the above, as a maker states it
    stated: bool  # did a maker's page or label say so? If not, it is what such projectors usually are
    note: str = ""
    any_way: bool = False  # does its maker allow it to point up or down? Lamp projectors have to stand level

    def distance(self, picture: float) -> float:
        """From the lens to the wall, for a picture this wide."""
        return self.throw * picture

    def lens(self) -> Lens:
        f = self.throw * self.width
        return Lens(self.width, self.height, f, f, 0.5 * self.width, self.offset * self.height)

    def square_on(self, at: Vec) -> Beam:
        """Standing level and facing the wall, before anything has been measured."""
        return Beam.from_view(View(self.lens(), at, ((1.0, 0.0, 0.0), (0.0, 0.0, -1.0), (0.0, 1.0, 0.0))))


@dataclass(frozen=True)
class Camera:
    name: str
    width: int
    height: int
    rate: float
    field: float  # degrees, corner to corner


# Lag: the first and second are the makers' figures; the third was measured by ProjectorCentral at 1080p60.
SMALL_PROJECTOR = Projector("Optoma HD146X", 1920, 1080, 1.47, 1.16, 3600.0, 0.016, "RG2", False,
                            "lamp projector; no risk group found, taken as RG2")
MEDIUM_PROJECTOR = Projector("Optoma GT2400HDR", 1920, 1080, 0.496, 1.16, 4200.0, 0.0167, "RG2", False,
                             "laser phosphor; no risk group found, taken as RG2")
# Its lens can be shifted up and down, so the offset is a choice: this one lets it stand on a coffee table.
LARGE_PROJECTOR = Projector("XGIMI TITAN Noir Max", 3840, 2160, 0.98, 0.85, 5105.0, 0.010, "RG2", False,
                            "RGB laser; no class or risk group found, taken as RG2. Read the label before use")

C920 = Camera("Logitech C920x", 1280, 720, 30.0, 78.0)
C922 = Camera("Logitech C922", 1280, 720, 60.0, 78.0)
B0332 = Camera("Arducam B0332", 1280, 800, 100.0, 79.1)  # 70 degrees across
D455 = Camera("RealSense D455", 1280, 800, 30.0, 96.5)  # 87 degrees across; its colour camera
D455_PAIR = Camera("RealSense D455, its two grey cameras", 848, 480, 90.0, 95.0)  # 87 degrees across as well


@dataclass(frozen=True)
class Tier:
    """One size of the rig."""

    name: str
    aim: str
    projector: Projector
    room_camera: Camera
    eye_camera: Camera
    tracker: str
    picture: float  # m, the width to start with
    mark: float  # m, the two lower marks above the floor
    interlock: bool
    minutes: int  # from unpacked to running, estimated for a first time


TIERS = {
    "small": Tier("small", "one afternoon, parts from a shop, the computer you have", SMALL_PROJECTOR, C920, C922,
                  "webcam 60", 1.7, 1.00, False, 120),
    "medium": Tier("medium", "a careful bench for the Gen 1 staff: short throw, faster camera", MEDIUM_PROJECTOR, B0332,
                   B0332, "global shutter", 2.2, 1.05, False, 180),
    "large": Tier("large", "bright, 4K, tracked by two lenses at 90 Hz, ready for a film camera", LARGE_PROJECTOR, D455,
                  D455_PAIR, "stereo camera", 3.4, 0.45, True, 480),
}
PROJECTORS = {p.name: p for p in (SMALL_PROJECTOR, MEDIUM_PROJECTOR, LARGE_PROJECTOR)}

SPARE = 1.08  # the projected picture is this much larger than the marks, so that all four are lit
SEATED = 1.15  # m, eyes of someone on a sofa above the floor
DRAW_WITH = ("auto", CARD, "processor")
UNMEASURED = 0.030  # s added to a camera's assumed delay until ``lag`` has been run


# --- the set-up file ---------------------------------------------------------------------------------------------

@dataclass
class DemoRig:
    """Everything the program has to know about one room. Kept as a small JSON file that a person can edit."""

    tier: str = "small"
    tracker: str = "webcam 60"  # the one word to change: see mapping/webcam_eye_tracker.py, TRACKERS
    projector: str = SMALL_PROJECTOR.name
    custom: dict[str, Any] | None = None  # a projector that is not in the list, with Projector's own fields
    picture: list[float] = field(default_factory=lambda: [1.7, 0.956])  # m, between the marks: across, up
    marks: list[list[float]] | None = None  # the four marks if they are not quite square, from ``quadrangle``
    lens: list[float] = field(default_factory=lambda: [0.85, 2.7, -0.203])  # the front of the projector's lens
    to_pixel: list[list[float]] | None = None  # metres on the wall to projector pixels; ``align`` or ``scan``
    draw_with: str = "auto"  # "card": the graphics card. "processor". "auto": the card if it can
    draw_width: int | None = None  # pixels drawn; the projector stretches them. Less is quicker. None: all that the
    # projector has on a graphics card, 1280 on the processor
    display: int | None = None  # which display is the projector; None: the only one that is not the main one
    projector_lag: float | None = None  # s; ``lag`` measures it
    camera_delay: float | None = None  # s; ``lag`` measures it
    eye_camera: dict[str, Any] = field(default_factory=lambda: {
        "index": 0, "width": 1280, "height": 720, "rate": 60.0, "field": 78.0, "at": [0.85, 0.4, -0.203],
        "toward": [0.85, 3.3, 0.15]})
    room_camera: dict[str, Any] = field(default_factory=lambda: {
        "index": 0, "width": 1280, "height": 720, "rate": 30.0, "field": 78.0, "at": [1.1, 2.7, 0.0],
        "toward": [0.85, 0.0, 0.478]})
    guard: str | None = None  # a tracker's name: the room camera, left beside the projector, keeps eyes in the
    # beam dark. The eye camera cannot: it sees who faces the wall, not who looks into the light
    finder: str = "yunet"  # or "mediapipe", which sees irises but only near the camera
    pupils: float = 1e3 * SPAN  # mm between the viewer's pupils; an optician writes it on the prescription
    sofa: list[float] = field(default_factory=lambda: [0.85, 3.3, 0.15])  # eyes of someone sitting: the usual place
    sharp: bool = False  # draw only what is looked at in full: what a second, steered projector would do
    steer: str = "hybrid"
    everybody: bool = False  # one picture for the place between all viewers
    split: bool = False  # two viewers get a side of the wall each
    interlock: bool = False  # is the staff's safety box wired in and tested?
    mirror: dict[str, Any] | None = None  # a second, sharp projector that is steered: see runtime/pair_rig.py

    # -- reading and writing

    @classmethod
    def for_tier(cls, name: str, picture: float | None = None) -> DemoRig:
        """Sensible starting values. Everything is square, level and in the middle until it has been measured."""
        if name not in TIERS:
            raise ValueError(f"no tier is called {name!r}. There are: {', '.join(TIERS)}")
        t = TIERS[name]
        wide = picture or t.picture
        high = round(wide * t.projector.height / t.projector.width, 3)
        away = round(t.projector.distance(SPARE * wide), 2)
        middle = round(0.5 * wide, 3)
        # A home projector throws its picture upwards from the lens, so the lens lies below the lower marks.
        foot = round(-(0.5 * (SPARE - 1.0) + SPARE * (t.projector.offset - 1.0)) * high, 3)
        sofa = [middle, max(2.6, round(away + 0.6, 2)), round(SEATED - t.mark, 2)]  # behind the projector

        # The room camera stands beside the projector, where it can stay and see whoever walks into the beam. A
        # short throw stands so near the wall that the camera needs more distance to see all four marks.
        half = 0.5 * t.room_camera.width / math.hypot(t.room_camera.width, t.room_camera.height)
        reach = 0.6 * wide / (2.0 * half * math.tan(math.radians(0.5 * t.room_camera.field)))
        beside = [round(middle + 0.25, 3), round(max(away, reach), 2), round(foot + 0.2, 3)]

        def camera(c: Camera, at: list[float], toward: list[float]) -> dict[str, Any]:
            return {"index": 0, "width": c.width, "height": c.height, "rate": c.rate, "field": c.field, "at": at,
                    "toward": toward}

        return cls(tier=name, tracker=t.tracker, projector=t.projector.name, picture=[wide, high],
                   lens=[middle, away, foot], sofa=sofa, interlock=False,
                   eye_camera=camera(t.eye_camera, [middle, 0.4, foot], sofa),
                   room_camera=camera(t.room_camera, beside, [middle, 0.0, round(0.5 * high, 3)]))

    @classmethod
    def load(cls, path: Path | str) -> DemoRig:
        try:
            raw = json.loads(Path(path).read_text())
        except FileNotFoundError:
            raise ValueError(f"{path} is not there yet. Make it with: python -m demos.living_room_demo new") from None
        except json.JSONDecodeError as e:
            raise ValueError(f"{path} is not readable: {e}") from None
        known = {f.name for f in fields(cls)}
        unknown = sorted(set(raw) - known)
        if unknown:
            raise ValueError(f"{path} has entries nobody knows: {', '.join(unknown)}")
        rig = cls(**raw)
        wrong = rig.mistakes()
        if wrong:
            raise ValueError(f"{path}: " + "; ".join(wrong))
        return rig

    def save(self, path: Path | str) -> None:
        """One entry a line, so that a person can find and change it."""
        lines = [f"  {json.dumps(k)}: {json.dumps(v)}" for k, v in asdict(self).items()]
        Path(path).write_text("{\n" + ",\n".join(lines) + "\n}\n")

    # -- is it possible, and is it safe

    def mistakes(self) -> list[str]:
        """Entries that cannot be right."""
        out = []
        if self.tier not in TIERS:
            out.append(f"tier must be one of {', '.join(TIERS)}")
        if self.tracker not in TRACKERS:
            out.append(f"tracker must be one of {', '.join(TRACKERS)}")
        if self.steer not in MODES:
            out.append(f"steer must be one of {', '.join(MODES)}")
        if self.guard not in (None, *TRACKERS):
            out.append(f"guard must be null or one of {', '.join(TRACKERS)}")
        for user, name, camera in (("tracker", self.tracker, "eye_camera"), ("guard", self.guard, "room_camera")):
            if name == "webcam pair" and not {"index", "at"} <= set(getattr(self, camera).get("second", ())):
                out.append(f'{user} is a webcam pair, so {camera} needs a "second": {{"index": 1, "at": [...], '
                           '"toward": [...]}')
        if self.split and (self.everybody or self.sharp):
            out.append("split goes neither with everybody nor with sharp")
        if self.draw_with not in DRAW_WITH:
            out.append(f"draw_with must be one of {', '.join(DRAW_WITH)}")
        if self.finder not in ("yunet", "mediapipe"):
            out.append("finder must be yunet or mediapipe")
        if self.custom is None and self.projector not in PROJECTORS:
            out.append(f"projector must be one of {', '.join(PROJECTORS)}, or be described under custom")
        for name, value, count in (("picture", self.picture, 2), ("lens", self.lens, 3), ("sofa", self.sofa, 3)):
            if len(value) != count or not all(isinstance(v, (int, float)) and math.isfinite(v) for v in value):
                out.append(f"{name} needs {count} numbers")
        if not out:
            if not (0.2 < self.picture[0] < 10.0 and 0.1 < self.picture[1] < 6.0):
                out.append("picture is measured in metres, across and up")
            if self.lens[1] <= 0.05 or self.sofa[1] <= 0.3:
                out.append("lens and sofa are [right, out from the wall, up] in metres, so the middle number is not 0")
            if not 50.0 <= self.pupils <= 75.0:
                out.append("pupils is the distance between the pupils in millimetres, 50 to 75")
            if self.draw_width is not None and not 64 <= self.draw_width <= 7680:
                out.append("draw_width must lie between 64 and 7680 pixels, or be null")
        return out

    def refusals(self) -> list[str]:
        """Reasons not to switch the light on. The demo does not start while there is one."""
        p, traits = self.the_projector(), TRACKERS[self.guard] if self.guard else None
        out = []
        if p.hazard not in HARMLESS + STRONG:
            out.append(f"nobody knows a hazard class called {p.hazard!r}: read the label on the projector")
        elif p.hazard in STRONG:
            if traits is None or not traits.guards:
                who = (f"A {traits.name} is too slow and too easily lost to keep it off eyes" if traits else
                       "No camera looks along the beam to keep it off eyes")
                out.append(f"{p.name} is {p.hazard}. {who}. Use an infrared tracker as guard, with the interlock, or a "
                           "projector of Class 2 or Risk Group 2")
            if not self.interlock:
                out.append(f"{p.name} is {p.hazard}, and the interlock is not wired in: software alone may not guard "
                           "eyes from it")
        return out

    def cautions(self) -> list[str]:
        """Things to know that do not stop the demo."""
        p = self.the_projector()
        out = []
        if not p.stated:
            out.append(f"{p.name}: no maker's page found states its class or risk group. Read the label. If it says "
                       "more than Class 2 or Risk Group 2, describe it under custom and stop here")
        if p.hazard in ("RG2", "Class 2"):
            out.append("do not stare into the lens, and keep small children out of the beam: the dark patch is a "
                       "comfort, not a protection")
        used = {"eye_camera": self.tracker, "room_camera": self.guard}
        for camera, name in used.items():
            if name == "stereo camera" and "device" not in getattr(self, camera):
                out.append(f'{camera} has no "device": if two RealSense cameras are plugged in, write its serial '
                           "number there, or the first one found is taken")
        if self.guard is None:
            out.append("no camera looks along the beam, so nothing goes dark for someone who steps in front of the "
                       "projector and looks back at it. Stay behind the projector, or leave the room camera beside it "
                       "and name a tracker under guard")
        if self.projector_lag is None or (self.camera_delay is None and self.tracker not in TELLS_WHEN):
            margin = "" if self.tracker in TELLS_WHEN else f", with {1e3 * UNMEASURED:.0f} ms on top"
            out.append(f"delays are assumed{margin}. Run lag to measure them")
        if self.to_pixel is None:
            out.append("the picture has not been fitted to the marks yet. Run align or scan")
        return out

    # -- the parts, in the room's own axes: right along the wall, y from the viewer into the wall, z up

    def the_projector(self) -> Projector:
        return Projector(**self.custom) if self.custom else PROJECTORS[self.projector]

    @property
    def wall(self) -> Wall:
        return Wall((0.0, 0.0, 0.0), (1.0, 0.0, 0.0), (0.0, 0.0, 1.0), self.picture[0], self.picture[1])

    @property
    def spots(self) -> list[tuple[float, float]]:
        """The four marks in metres: lower left, lower right, upper right, upper left."""
        if self.marks:
            return [(float(x), float(y)) for x, y in self.marks]
        return rectangle(*self.picture)

    def beam(self) -> Beam:
        """The projector as measured, or as the data sheet has it if it has not been."""
        p, at = self.the_projector(), placed(self.lens)
        if self.to_pixel is None:
            return p.square_on(at)
        rows: Matrix = tuple(tuple(float(v) for v in row) for row in self.to_pixel)  # type: ignore[assignment]
        return Beam.from_wall(p.width, p.height, at, self.wall, rows)

    def view(self, camera: dict[str, Any]) -> View:
        lens = Lens.from_diagonal(camera["width"], camera["height"], math.radians(camera["field"]))
        if "lens" in camera:
            lens = Lens(**camera["lens"])
        at = placed(camera["at"])
        if "axes" in camera:
            r, d, f = (unit((float(a[0]), float(a[1]), float(a[2]))) for a in camera["axes"])
            return View(lens, at, (r, d, f))
        return View.toward(lens, at, placed(camera["toward"]))

    def second(self, camera: dict[str, Any]) -> dict[str, Any]:
        """The other camera of a pair of webcams. What it does not say about itself is as with the first."""
        own = ("index", "at", "toward", "axes", "lens", "second")
        toward = {} if "axes" in camera["second"] else {"toward": camera.get("toward", self.sofa)}
        return {**{k: v for k, v in camera.items() if k not in own}, **toward, **camera["second"]}

    def traits(self) -> Traits:
        from dataclasses import replace

        t = TRACKERS[self.tracker]
        return replace(t, delay=self.delay())

    def delay(self) -> float:
        """Of the eye camera: measured, or assumed with a margin. Some cameras say themselves when they looked."""
        if self.tracker in TELLS_WHEN:
            return TRACKERS[self.tracker].delay
        return self.camera_delay if self.camera_delay is not None else TRACKERS[self.tracker].delay + UNMEASURED

    def renderer(self, backend: str | None = None) -> OffAxisRenderer:
        beam = self.beam()
        wide = drawn(self.draw_width, beam.width, 1280, backend)
        small = beam.scaled(wide, round(wide * beam.height / beam.width / 2) * 2)
        return OffAxisRenderer(small, [self.wall], living_room(self.wall), backend)

    def show(self, tracker: EyeTrackerBackend, backend: str | None = None,
             guards: Sequence[EyeTrackerBackend] = ()) -> Show:
        """The running demo, short of a window. Raises if the light must not be switched on."""
        reasons = self.refusals()
        if reasons:
            raise PermissionError("; ".join(reasons))
        p = self.the_projector()
        lag = self.projector_lag if self.projector_lag is not None else p.lag
        return Show(self.renderer(backend), tracker, placed(self.sofa), lead=lag + 0.020, for_all=self.everybody,
                    divide=self.split, waiting=0.0 if p.hazard in STRONG else 0.2,
                    steering=Steering(self.steer) if self.sharp else None, guards=guards)


def drawn(asked: int | None, projector: int, processor: int, backend: str | None) -> int:
    """How many pixels across are drawn for a projector that has so many. ``processor`` is what one can draw in time."""
    return min(projector, asked or (projector if backend == CARD else processor))


def placed(measured: Sequence[float]) -> Vec:
    """``[right, out from the wall, up]`` as a place in the room."""
    return float(measured[0]), -float(measured[1]), float(measured[2])


def measured(place: Vec) -> list[float]:
    """The way back, for writing into the file."""
    return [round(place[0], 4), round(-place[1], 4), round(place[2], 4)]


def camera_entry(view: View) -> dict[str, Any]:
    """A camera's place and direction as they are kept in the file."""
    return {"at": measured(view.origin), "axes": [[round(c, 6) for c in a] for a in view.axes]}


def face_angle(rig: DemoRig) -> float:
    """How far from straight ahead the eye camera sees someone on the sofa who looks at the picture, rad."""
    eye = placed(rig.sofa)
    picture = sub(rig.wall.point(0.5 * rig.picture[0], 0.5 * rig.picture[1]), eye)
    camera = sub(placed(rig.eye_camera["at"]), eye)
    a, b = unit(picture), unit(camera)
    return math.acos(max(-1.0, min(1.0, sum(p * q for p, q in zip(a, b)))))
