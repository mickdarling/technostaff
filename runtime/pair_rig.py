"""The second projector and its mirror: what the set-up file has to know about them, under ``"mirror"``.

    "mirror": {"projector": "Optoma HD146X", "pivot": [1.5, 1.43, 0.62], "fold": [1.5, 1.43, 0.46], ...}

``pivot`` is where the steered mirror's two axes cross, ``fold`` the spot on the fixed mirror that the middle of the
picture falls on, ``lens`` the front of the second projector's lens. All are measured like everything else from the mark
at the picture's lower left corner: ``[right, out from the wall, up]``. A tape measure is good enough.
``mirror measure`` then finds the rest and writes it under ``"found"``.

The second projector stands level and faces the wall. The fixed mirror before its lens turns the light up, and the
steered one above that sends it to the wall, as in a periscope. Lamp projectors must not be tipped up: the manual of
the HD146X allows 15 degrees. One whose maker allows any position needs no fixed mirror. With ``"fold": null`` it lies
on its back under the steered one, its top toward the wall.
"""

from __future__ import annotations

import math
from collections.abc import Sequence
from dataclasses import asdict, dataclass, field, fields, replace
from typing import Any

from mapping.adapters.dynamixel import Axis
from mapping.foveated_renderer import (
    FoveatedRenderer,
    FoveatedRig,
    Pane,
    Steering,
    SteeringMirror,
    folding,
    light_of,
    reflected,
)
from mapping.lens import Beam, Lens, View
from mapping.mirror_calibration import LightMatch, MirrorCalibration
from mapping.pair_output import Glass, PairShow
from mapping.webcam_eye_tracker import EyeTrackerBackend
from sim.vec import Vec, add, scale, sub, unit

from .demo_rig import HARMLESS, PROJECTORS, SMALL_PROJECTOR, DemoRig, Projector, drawn, measured, placed

INSIDE = 0.05  # m from the front of a lens back to where all its rays cross. A guess, and ``measure`` finds it
BEFORE, RISE = 0.06, 0.16  # m from the front of the lens to the fixed mirror, and from there up to the pivot
ASIDE = 0.4  # m from the middle of the picture to the pivot
NEARER = 0.25  # m that the mirror stands nearer to the wall than the first projector's lens ...
SPREAD = 0.65  # ... but no nearer than this share of the picture's width, or the glass has to turn too far
FILTERS = (0.0, 0.3, 0.6, 0.9)  # densities that are sold as sheets
REST = math.radians(2.5)  # a measured gaze trembles by about a degree, and a moving mirror smears its picture
PORTS = ("/dev/cu.usbserial*", "/dev/ttyUSB*")  # where the servos' USB adapter turns up on a Mac and on Linux


@dataclass
class Second:
    projector: str = SMALL_PROJECTOR.name
    custom: dict[str, Any] | None = None  # as in the set-up file itself
    display: int | None = None
    filter: float = 0.6  # density of the grey filter in front of it
    pivot: list[float] = field(default_factory=lambda: [1.5, 1.43, 0.62])
    fold: list[float] | None = field(default_factory=lambda: [1.5, 1.43, 0.46])
    lens: list[float] = field(default_factory=lambda: [1.5, 1.49, 0.431])
    glass: float = 0.004  # m from the pivot to the steered mirror's face
    pane: dict[str, Any] = field(default_factory=lambda: {"wide": 0.152, "high": 0.152, "above": 0.016,
                                                          "on_corner": True})  # the steered glass: see ``Pane``
    limits: list[float] = field(default_factory=lambda: [50.0, 25.0])  # degrees each way, sideways and up. Up and down
    # it goes no further than the light stays on the pane
    port: str | None = None  # of the servos; None: the only USB adapter there is
    baud: int = 57600
    yaw: dict[str, int] = field(default_factory=lambda: {"servo": 1, "zero": 2048, "sign": 1})
    pitch: dict[str, int] = field(default_factory=lambda: {"servo": 2, "zero": 2048, "sign": 1})
    draw_width: int | None = None  # as in the set-up file itself; 960 on the processor
    found: dict[str, Any] | None = None  # what ``mirror measure`` wrote

    @classmethod
    def beside(cls, rig: DemoRig) -> Second:
        """Sensible places, to the right of the first projector's light and a little in front of it."""
        out = cls()
        right, away = 0.5 * rig.picture[0] + ASIDE, max(SPREAD * rig.picture[0], rig.lens[1] - NEARER)
        out.pivot = [round(right, 3), round(away, 3), round(0.5 * rig.picture[1], 3)]
        level = View(out.the_projector().lens(), (0.0, 0.0, 0.0), LEVEL)
        middle, spot = level.ray((0.5 * level.lens.width, 0.5 * level.lens.height)), placed(out.pivot)
        spot = sub(spot, (0.0, 0.0, RISE))
        out.fold = measured(spot)
        inside = sub(spot, scale(middle, (INSIDE + BEFORE) / middle[1]))
        out.lens = measured(add(inside, scale(LEVEL[2], INSIDE)))
        needed = out.needed(rig)
        out.filter = max((d for d in FILTERS if needed * 10.0**d <= 1.4), default=0.0)  # there it carries 0.7
        return out

    def sharper(self, rig: DemoRig) -> float:
        """How many times as fine as the first picture's pixels its own are, in the middle of the wall."""
        pair, wall = self.pair(rig), rig.wall
        spot = wall.point(0.5 * wall.width, 0.5 * wall.height)
        seen = pair.mirror.mirrored(pair.narrow, *pair.mirror.aim(pair.narrow, spot))
        fine, coarse = (light_of(p, p.width * p.height, wall).lux(*wall.coordinates(spot)) for p in (seen, pair.wide))
        return math.sqrt(fine / coarse)  # light of one lumen a pixel counts the pixels in a square metre

    def needed(self, rig: DemoRig) -> float:
        """The share of its unfiltered light that the second projector needs over three quarters of its way."""
        pair, wall, shares = replace(self, filter=0.0, found=None).pair(rig), rig.wall, []
        full = light_of(pair.wide, pair.wide_lumens, wall)
        for k in range(21):
            u, v = (0.2 + 0.03 * k) * wall.width, 0.5 * wall.height
            seen = pair.mirror.mirrored(pair.narrow, *pair.mirror.aim(pair.narrow, wall.point(u, v)))
            shares.append(full.lux(u, v) / light_of(seen, pair.narrow_lumens, wall).lux(u, v))
        return sorted(shares)[15]

    @classmethod
    def of(cls, rig: DemoRig) -> Second:
        """From the set-up file. Raises ``ValueError`` for whatever cannot be right."""
        if rig.mirror is None:
            raise ValueError("no second projector in the set-up file yet. Write its starting values with: "
                             "python -m demos.living_room_demo mirror new")
        unknown = sorted(set(rig.mirror) - {f.name for f in fields(cls)})
        if unknown:
            raise ValueError(f"mirror has entries nobody knows: {', '.join(unknown)}")
        out = cls(**rig.mirror)
        wrong = out.mistakes()
        if wrong:
            raise ValueError("mirror: " + "; ".join(wrong))
        return out

    def mistakes(self) -> list[str]:
        out = []
        if self.custom is None and self.projector not in PROJECTORS:
            out.append(f"projector must be one of {', '.join(PROJECTORS)}, or be described under custom")
        for name in ("pivot", "lens", *(["fold"] if self.fold is not None else [])):
            value = getattr(self, name)
            if len(value) != 3 or not all(isinstance(v, (int, float)) and math.isfinite(v) for v in value):
                out.append(f"{name} needs three numbers")
        for name in ("yaw", "pitch"):
            if set(getattr(self, name)) != {"servo", "zero", "sign"} or getattr(self, name)["sign"] not in (1, -1):
                out.append(f'{name} needs a servo, a zero, and a sign that is 1 or -1')
        if set(self.pane) != {"wide", "high", "above", "on_corner"} or min(self.pane["wide"], self.pane["high"]) <= 0:
            out.append("pane needs wide, high, above and on_corner")
        if not out and self.yaw["servo"] == self.pitch["servo"]:
            out.append("both axes have the same servo number")
        if not (0.0 <= self.filter < 4.0 and 64 <= (self.draw_width or 64) <= 7680):
            out.append("filter is a density such as 0.6, and draw_width lies between 64 and 7680")
        way = [self.lens, *([self.fold] if self.fold is not None else []), self.pivot]
        if not out and not all(0.03 < math.dist(a, b) < 1.0 for a, b in zip(way, way[1:])):
            out.append("from the lens to the fixed mirror, and from there to the pivot, it is three centimetres to a "
                       "metre")
        if not out and self.fold is None and not self.the_projector().any_way:
            out.append(f"{self.the_projector().name} has to stand level, so it needs a fixed mirror: a fold. Only if "
                       'its maker allows any position, describe it under custom with "any_way": true')
        if not out and self.found is None and self.travel()[1] < SHORT:
            out.append("the light does not fit on the steered glass. Its middle must fall in front of the pivot, and "
                       "from the lens to there it may be some 26 centimetres for a pane of 15")
        return out

    def refusals(self) -> list[str]:
        """The rules for the first projector are in ``DemoRig.refusals``. Here they are stricter."""
        p = self.the_projector()
        if p.hazard in HARMLESS:
            return []
        return [f"{p.name} is {p.hazard}, and nothing watches where the mirror sends its light: only Class 1 or 2, or "
                "Risk Group 0 to 2, may be used here"]

    def the_projector(self) -> Projector:
        return Projector(**self.custom) if self.custom else PROJECTORS[self.projector]

    def axes(self) -> tuple[Axis, Axis]:
        return Axis(**self.yaw), Axis(**self.pitch)

    def view(self) -> View:
        """The second projector as the steered mirror sees it, in the fixed one: as found by the camera, or by hand."""
        if self.found:
            v = self.found["view"]
            r, d, f = (_vec(a) for a in v["axes"])
            return View(Lens(**v["lens"]), _vec(v["at"]), (r, d, f))
        axes = LEVEL if self.fold is not None else ON_ITS_BACK
        there = View(self.the_projector().lens(), sub(placed(self.lens), scale(axes[2], INSIDE)), axes)
        if self.fold is None:
            return there
        spot = placed(self.fold)
        middle = there.ray((0.5 * there.lens.width, 0.5 * there.lens.height))
        return reflected(there, spot, folding(sub(spot, middle), spot, placed(self.pivot)))

    def travel(self) -> tuple[float, float]:
        """How far the steered mirror may turn each way, in radians: no further than the patch's light stays on it."""
        a, b = (math.radians(v) for v in self.limits)
        return a, self._mirror(a, b).tilt_within(Beam.from_view(self.view()), Pane(**self.pane))

    def steering_mirror(self) -> SteeringMirror:
        return self._mirror(*self.travel())

    def _mirror(self, a: float, b: float) -> SteeringMirror:
        if self.found:
            m = self.found["mirror"]
            return SteeringMirror(_vec(m["pivot"]), _vec(m["rest"]), _vec(m["yaw_axis"]), m["offset"],
                                  (m["skew"][0], m["skew"][1]), a, b)
        return SteeringMirror(placed(self.pivot), unit((0.0, 1.0, -1.0)), offset=self.glass, yaw_limit=a,
                              pitch_limit=b)

    def lumens(self) -> float:
        return self.found["lumens"] if self.found else self.the_projector().lumens * 10.0 ** -self.filter

    def pair(self, rig: DemoRig) -> FoveatedRig:
        tint = self.found["tint"] if self.found else (1.0, 1.0, 1.0)
        return FoveatedRig(rig.wall, rig.beam(), Beam.from_view(self.view()), self.steering_mirror(),
                           rig.the_projector().lumens, self.lumens(), (tint[0], tint[1], tint[2]))

    def keep(self, got: MirrorCalibration, light: LightMatch) -> None:
        """Write down what the camera found. Unrounded: a thousandth of a degree is a hair on the wall."""
        v, m = got.fit.view, got.fit.mirror
        self.found = {
            "view": {"at": list(v.origin), "axes": [list(a) for a in v.axes], "lens": asdict(v.lens)},
            "mirror": {"pivot": list(m.pivot), "rest": list(m.rest), "yaw_axis": list(m.yaw_axis), "offset": m.offset,
                       "skew": list(m.skew)},
            "lumens": light.lumens, "tint": list(light.tint), "error_mm": round(1e3 * got.fit.error, 2),
            "check_mm": round(1e3 * got.check, 2)}

    def show(self, rig: DemoRig, tracker: EyeTrackerBackend, glass: Glass, guards: Sequence[EyeTrackerBackend] = (),
             backend: str | None = None) -> PairShow:
        """Both pictures, short of two windows. Raises if the light must not be switched on."""
        reasons = rig.refusals() + self.refusals()
        if reasons:
            raise PermissionError("; ".join(reasons))
        if self.travel()[1] < SHORT:
            raise ValueError("the second projector's light falls beside the middle of the steered glass. Put it right "
                             "with: mirror light, and then: mirror measure")
        one = rig.renderer(backend)
        rigged, p = self.pair(rig), self.the_projector()
        wide = drawn(self.draw_width, p.width, 960, backend)
        pair = FoveatedRenderer(rigged, one.scene, backend=backend, wide_size=(one.beam.width, one.beam.height),
                                narrow_size=(wide, round(wide * p.height / p.width / 2) * 2), rest=REST)
        first = rig.projector_lag if rig.projector_lag is not None else rig.the_projector().lag
        return PairShow(one, tracker, placed(rig.sofa), lead=max(first, p.lag) + 0.030, for_all=rig.everybody,
                        waiting=0.2, steering=Steering(rig.steer), core=math.radians(4.0), feather=math.radians(3.0),
                        guards=guards, pair=pair, glass=glass)


# Right, down and forward in its picture. On its back, "right" is left in the room.
SHORT = math.radians(1.0)  # tilt below which a steered mirror is not worth the name
LEVEL = ((1.0, 0.0, 0.0), (0.0, 0.0, -1.0), (0.0, 1.0, 0.0))
ON_ITS_BACK = ((-1.0, 0.0, 0.0), (0.0, -1.0, 0.0), (0.0, 0.0, 1.0))


def _vec(v: Sequence[float]) -> Vec:
    return float(v[0]), float(v[1]), float(v[2])
