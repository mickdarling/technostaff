"""The fabricated parts: material, how each is made, and what its drawing shows.

Shapes live in ``scad/*.scad``. Dimension lines here name two points on the part;
the number printed on the drawing is measured between them, and a test checks that
both points are really on the mesh. Coordinates are those of the part's own file.
"""

from __future__ import annotations

import math
from collections.abc import Callable
from dataclasses import dataclass
from functools import lru_cache
from types import SimpleNamespace

from .assembly import program
from .kernel import Mesh


@dataclass(frozen=True)
class Material:
    title: str
    density: float  # g/cm3
    printed: bool = False


# Filament densities from makers' data sheets; see docs/BOM_AND_WEIGHTS.md for links.
MATERIALS = {
    "asa": Material("ASA, light grey", 1.07, True),
    "asa_black": Material("ASA, matt black", 1.07, True),
    "pa12cf": Material("PA12-CF nylon", 1.06, True),
    "al6061": Material("6061-T6 aluminium", 2.70),
    "steel": Material("A36 mild steel plate", 7.85),
    "carbon": Material("Carbon tube, roll-wrapped", 1.57),
    "inox": Material("304 stainless sheet", 8.0),
}


@dataclass(frozen=True)
class Dim:
    """Distance between two points, along ``h`` (across the picture) or ``v`` (up it)."""

    view: str
    a: tuple
    b: tuple
    along: str
    side: str  # which side of the view the line sits on: top, bottom, left, right
    text: str = "{}"


@dataclass(frozen=True)
class Hole:
    """Leader to a round feature, whose diameter is checked against the mesh."""

    view: str
    centre: tuple
    dia: float
    to: tuple  # where the text goes, paper mm from the centre
    text: str


@dataclass(frozen=True)
class Note:
    """Leader to a point on the surface."""

    view: str
    at: tuple
    to: tuple
    text: str


@dataclass(frozen=True)
class Sheet:
    views: tuple  # rows of view names; a capital letter is a section
    marks: tuple
    cuts: dict | None = None  # letter -> (axis, position); looks at the part beyond it
    notes: tuple = ()


@dataclass(frozen=True)
class Part:
    name: str
    group: str  # a to j, as in docs/DRAWINGS.md
    title: str
    material: str
    process: str  # print, cnc, cut or stock
    sheet: Callable[[SimpleNamespace], Sheet]
    qty: int = 1
    lay: tuple = (0, 0)  # degrees about x, then y, that put it on the print bed
    bed: str = ""  # the same in words
    infill: float = 0.4
    supports: str = "none"
    fit: str = ""  # the tolerance that matters
    instead: str = ""  # another way to make it
    option: str = ""  # not in the standard staff: the option it belongs to


@lru_cache(maxsize=None)
def values(name: str) -> SimpleNamespace:
    """Every dimension a part file can see, including params.scad."""
    return SimpleNamespace(**{k: v for k, v in program(name).values().items() if not k.startswith("$")})


@lru_cache(maxsize=None)
def solid(name: str):
    return program(name).solid(name)


def at(r: float, degrees: float, z: float) -> tuple:
    return (r * math.cos(math.radians(degrees)), r * math.sin(math.radians(degrees)), z)


def beside(r: float, y: float) -> float:
    """How far out a round wall is, ``y`` beside its middle."""
    return math.sqrt(r * r - y * y)


# --- a. crown and pan stage ------------------------------------------------------------

def _crown_shell(p):
    half = math.sqrt(p.head_ir**2 - p.glass_land**2)
    tall = p.head_h - p.roof_t - p.base_t - 1  # as window_glass in bought.scad
    return Sheet(
        views=(("bottom", "right", "A", "iso"),), cuts={"A": ("y", 0)},
        marks=(
            Dim("bottom", (0, -p.head_r, 0.8), (0, p.head_r, 0.8), "v", "left", "Ø{}"),
            Dim("bottom", (-p.head_r, 0, 0.8), (p.front_x, 0, p.head_h - p.roof_t), "h", "top"),
            Dim("bottom", (-p.head_r, 0, 0.8), (p.glass_land, half, 0), "h", "bottom", "{} to glass land"),
            Hole("bottom", at(p.shell_bolt_r, 128, p.block_z), 4.0, (18, -34),
                 "4 × Ø4.0 × 8 deep, M3 heat-set insert"),
            Hole("bottom", at(p.shell_bolt_r, 180, p.block_z), 5.1, (10, 56), "Ø5.1 × 3.1, magnet 5 × 3"),
            Dim("right", (p.glass_land, -half, 0), (p.glass_land, half, 0), "h", "bottom", "{} opening"),
            Dim("right", (0, 0.8 - p.head_r, 0), (0, p.head_r - 2.5, p.head_h), "v", "right"),
            Dim("A", (p.glass_land, 0, p.head_h - p.roof_t), (40, 0, p.head_h), "v", "right", "roof {}"),
            Dim("A", (-p.head_r, 0, 10), (-p.head_ir, 0, 10), "h", "bottom", "wall {}"),
            Dim("A", at(p.shell_bolt_r - 5, 128, p.block_z), (-p.head_r + 0.8, 0, 0), "v", "left", "{} to blocks"),
        ),
        notes=(f"Glass {p.glass_w:g} × {tall:g} × {p.glass_t:g} bonds to the two cut edges with "
               f"{p.glass_gap:g} mm of adhesive. Its face is flush with the edge of the roof.",
               "Seam at the back, behind the magnet block. Paint the inside matt black."))


def _head_base(p):
    chord = p.glass_land - 0.8
    r = p.head_ir - p.base_clear
    return Sheet(
        views=(("top", "bottom"), ("A", "iso")), cuts={"A": ("y", 0)},
        marks=(
            Dim("top", (0, -r, p.base_t), (0, r, p.base_t), "v", "left", "Ø{}"),
            Dim("top", (p.front_x, -44.9, 0), (p.front_x, 44.9, 0), "v", "right", "sill {}"),
            Dim("top", (chord, math.sqrt(r * r - chord * chord), p.base_t), (0, r, p.base_t), "h", "top"),
            Hole("top", at(p.hub_bolt_r, 90, p.base_t), 6.4, (46, 34), "6 × Ø3.4, countersunk Ø6.4, on Ø37.5"),
            Hole("top", (-22, 27, p.base_t), 2.5, (-54, 24), "7 × M3 tapped through"),
            Hole("bottom", at(p.shell_bolt_r, 52, 0), 6.4, (34, -26), "4 × Ø3.4, countersunk, on Ø122"),
            Hole("bottom", (9, -55.5, 0), 6.4, (52, 14), "4 × Ø3.4, countersunk, yoke arms"),
            Dim("bottom", (0, 24.3, -p.boss_h), (0, -24.3, -p.boss_h), "v", "left", "boss Ø{}"),
            Dim("A", (-r, 0, 0.5), (p.front_x, 0, 0), "h", "bottom"),
            Dim("A", (p.front_x, 0, 0), (p.front_x, 0, p.base_t), "v", "right"),
            Dim("A", (-24.3, 0, -p.boss_h), (-r + 0.5, 0, 0), "v", "left"),
            Dim("A", (-p.spindle_bore / 2, 0, -p.boss_h), (p.spindle_bore / 2, 0, -p.boss_h), "h", "bottom",
                "Ø{}"),
        ),
        notes=("Deburr the cable channel: flat ribbons slide over its edges.",
               "Black anodise. Leave the projector and spindle seats bare if the shop can mask them."))


def _spindle(p):
    s = p.shoulder
    return Sheet(
        views=(("top", "bottom", "iso"), ("A", "left")), cuts={"A": ("y", 0)},
        marks=(
            Hole("top", at(p.hub_bolt_r, 35, p.spindle_len), 2.5, (30, 22), "6 × M3 tapped, 9 deep, on Ø37.5"),
            Note("bottom", at(p.motor_bolt_r1 + 1.45, 45, 0), (24, -16),
                 "4 slots 2.9 wide: open out to the motor's own pattern"),
            Dim("A", (-20, 0, 0.5), (20, 0, 0.5), "h", "bottom", "Ø{} g6, 6808 bearing"),
            Dim("A", (-22.5, 0, s), (22.5, 0, s), "h", "top", "Ø{} g6, 6809 bearing"),
            Dim("A", (24, 0, s), (22, 0, p.spindle_len), "v", "right"),
            Dim("A", (24, 0, s), (19.5, 0, 0), "v", "right"),
            Dim("A", (-22, 0, p.spindle_len), (-19.5, 0, 0), "v", "left"),
            Dim("A", (-p.spindle_bore / 2, 0, p.spindle_len), (p.spindle_bore / 2, 0, p.spindle_len), "h", "top",
                "bore Ø{}"),
            Dim("A", (-6.6, 0, 0), (6.6, 0, 0), "h", "bottom", "Ø{}"),
            Dim("left", (-math.sqrt(400 - 49), 7, 32), (-math.sqrt(400 - 49), -7, 32), "h", "bottom", "slot {}"),
        ),
        notes=("Both bearing seats and the lower face in one set-up: concentric within 0.03, square within 0.03.",
               "Measure the motor's rotor bolt circle before drilling the lower end."))


def _bearing_cap(p):
    return Sheet(
        views=(("top", "iso"), ("A",)), cuts={"A": ("y", 0)},
        marks=(
            Dim("top", (0, -p.ring_od / 2, 0), (0, p.ring_od / 2, 0), "v", "left", "Ø{}"),
            Dim("top", (0, -27.2, p.cap_t), (0, 27.2, p.cap_t), "v", "right", "Ø{}"),
            Hole("top", at(p.cap_bolt_r, 60, p.cap_t), 2.8, (30, 14), "6 × Ø2.8 on Ø62.6"),
            Dim("A", (p.ring_od / 2, 0, 0), (27.5, 0, p.cap_t), "v", "right"),
        ))


def _pan_housing(p):
    return Sheet(
        views=(("top", "bottom", "iso"), ("A", "front")), cuts={"A": ("y", 0)},
        marks=(
            Dim("top", (0, -p.body_r, 50), (0, p.body_r, 50), "v", "left", "Ø{}"),
            Hole("top", at(31.3, 60, p.cap_seat), 2.1, (34, 14), "6 × Ø2.1 × 8 deep, on Ø62.6"),
            Hole("bottom", at(p.collar_bolt_r, 45, 0), 3.4, (30, -18), "4 × Ø3.4, countersunk inside, on Ø61"),
            Note("bottom", at(p.motor_bolt_r1 + 1.6, -45, 0), (32, 18), "4 slots 3.2 wide, motor"),
            Note("top", at(p.top_r, 38, p.cap_seat), (40, 2), "4 channels 14° wide, driver access"),
            Dim("A", (-p.top_r, 0, p.top), (p.top_r, 0, p.top), "h", "top", "Ø{} +0.05/0, 6809"),
            Dim("A", (-p.low_r, 0, p.low), (p.low_r, 0, p.low), "h", "bottom", "Ø{} +0.05/0, 6808"),
            Dim("A", (p.top_r, 0, p.top), (p.body_r - 0.6, 0, p.pan_h), "v", "right"),
            Dim("A", (p.low_r, 0, p.low), (p.top_r, 0, p.top), "v", "right"),
            Dim("A", (p.body_r - 0.6, 0, 0), (p.low_r, 0, p.low), "v", "right"),
            Dim("A", (-p.body_r + 0.6, 0, 0), (-p.body_r + 0.6, 0, p.pan_h), "v", "left"),
            Note("front", at(p.body_r, -67.5, p.tof_h - 7), (36, -14),
                 "8 cones Ø6 to Ø15, time-of-flight sensors"),
        ),
        notes=("Print a 10 mm test ring of each bearing seat first and adjust the hole compensation.",))


# --- b. projector and mirror --------------------------------------------------------------

def _projector_cradle(p):
    f, b = p.face, p.face - p.back
    return Sheet(
        views=(("top", "iso"), ("right", "left", "front")),
        marks=(
            Dim("top", (b - 19, -20, 0), (f - 1 + p.depth + 1, p.far, 0), "h", "bottom"),
            Dim("top", (b - 19, -20, 0), (b - 19, p.far + p.side, 0), "v", "left"),
            Hole("top", (-22, 15.5, 5), 4.2, (-34, 26), "3 × Ø4.2"),
            Hole("top", (f - 2.5, p.filter_screw_y[1], p.wall_h), 2.05, (14, 24), "2 × M2.5 tapped, 8 deep"),
            Dim("right", (f + p.depth, p.near, 0), (f + p.depth, p.far, 0), "h", "bottom", "{} +0.1/0"),
            Dim("right", (f, 0, 0), (f, 0, p.wall_h), "v", "right"),
            Hole("right", (f, p.pin_y, p.pin_z), 2.0, (-26, 14), "2 × Ø2.0 H7, dowel pins"),
            Dim("right", (f, p.pin_y + 1, p.pin_z), (f, p.pin_y + 1, p.pin_z - p.mod_pin_pitch), "v", "left",
                "{} ±0.05"),
            Hole("left", (b, 23.5, 52), 1.25, (-24, 12), "4 × M1.6 tapped, video board"),
            Dim("left", (b, -3.5 + 0.625, 18), (b, 23.5 + 0.625, 18), "h", "top"),
            Dim("left", (b, 23.5, 18 + 0.625), (b, 23.5, 52 + 0.625), "v", "left"),
            Dim("front", (f, p.near - p.side, 0), (f + p.depth, p.near - p.side, 0), "h", "bottom"),
        ),
        notes=("Video board stands on four 5 mm nylon spacers.",
               "Pin position sets the scanner on the pan axis. Everything else can be ±0.2.",
               "Thermal pad 0.5 mm between the module's base plate and the back wall."))


def _module_clamp(p):
    return Sheet(
        views=(("top", "iso"), ("front",)),
        marks=(
            Dim("top", (-p.bar_l / 2, -p.bar_w / 2, 0), (p.bar_l / 2, -p.bar_w / 2, 0), "h", "bottom"),
            Dim("top", (-p.bar_l / 2, -p.bar_w / 2, 0), (-p.bar_l / 2, p.bar_w / 2, 0), "v", "left"),
            Hole("top", (p.bar_l / 2 - 1.75, 0, p.bar_t), 2.7, (12, 16), "2 × Ø2.7"),
            Dim("front", (p.bar_l / 2, -p.bar_w / 2, 0), (p.bar_l / 2, -p.bar_w / 2, p.bar_t), "v", "right"),
        ))


def _filter_holder(p):
    c, s = math.cos(math.radians(p.filter_tilt)), math.sin(math.radians(p.filter_tilt))
    under = 0.5 * p.filter_t
    seat = (12 * c - under * s, p.glass_y, p.glass_h - 12 * s - under * c)
    return Sheet(
        views=(("top", "bottom"), ("A", "right", "iso")), cuts={"A": ("y", p.glass_y)},
        marks=(
            Dim("top", (-14.8, -13.2, 0), (14.8, -13.2, 0), "h", "bottom"),
            Dim("top", (-14.8, -13.2, 0), (-14.8, 30.5, 0), "v", "left"),
            Hole("top", (0, p.glass_y, p.body_h), 26.6, (42, 22), "Ø26.6 above the glass"),
            Hole("top", (-p.mod_pivot_base - 2.5, p.filter_screw_y[1], p.body_h), 2.7, (-26, 16), "2 × Ø2.7"),
            Hole("bottom", (0, p.glass_y, 0.9), 21, (40, -26), "Ø21 clear"),
            Dim("A", (-14.8, p.glass_y, 0), (-14.8, p.glass_y, p.body_h), "v", "left"),
            Note("A", seat, (26, 18), f"seat Ø25.4 tilted 5°, 25 × {p.filter_t:g} mm OD 0.5 glass"),
            Dim("right", (14.8, -13.2, -3), (14.8, -13.2, 0), "v", "left", "skirt {}"),
        ),
        notes=("Bond the glass all round, then fit two 2 × 20 mm pins above it.",
               "Two photodiodes go in from the bore, the filter sensor from behind. Pot both in black epoxy.",
               "Print black, 100 % infill: this part must not leak light."))


def _mirror_carrier(p):
    out = 0.25 + p.rim
    low = p.plate_top - p.plate_t
    return Sheet(
        views=(("top", "bottom"), ("front", "back", "iso")),
        marks=(
            Dim("top", (p.x0 - out, 0, -4), (p.x1 + out, 0, -4), "h", "bottom"),
            Dim("top", (p.x0 - 0.25, 0, p.plate_top), (p.x1 + 0.25, 0, p.plate_top), "h", "top",
                "{} +0.2/0, mirror"),
            Dim("top", (7, -p.cheek_y1, 7), (7, p.cheek_y1, 7), "v", "left", "{} over cheeks"),
            Dim("front", (p.x0 - out, 0, low), (0, -p.cheek_y1, p.cheek_r), "v", "left"),
            Hole("front", (0, -p.cheek_y1, 0), 12.6, (34, 20), "Ø12.6, tilt axis"),
            Note("front", (0, -p.cheek_y1, -p.motor_bolt_r1 - 1.45), (22, -10),
                 "4 slots 2.9: motor rotor, measure first"),
            Hole("back", (0, p.cheek_y1, 0), 8, (-24, 24), "Ø8 H7 spigot seat, Ø3.2 through"),
        ),
        notes=("The mirror's silvered face must lie on the axis: 0.4 mm of soft adhesive, set on a flat plate.",
               "Check the finished mirror turns freely by hand between the two stops."))


def _trunnion_pin(p):
    top = p.collar_t + p.journal
    return Sheet(
        views=(("A", "iso"),), cuts={"A": ("y", 0)},
        marks=(
            Dim("A", (-6, 0, p.collar_t), (6, 0, p.collar_t), "h", "bottom", "Ø{}"),
            Dim("A", (-4, 0, p.collar_t), (4, 0, p.collar_t), "h", "top", "Ø{} g6, 688 bearing"),
            Dim("A", (-3.7, 0, -p.spigot), (-3.7, 0, top), "v", "left"),
            Dim("A", (6, 0, 0), (6, 0, p.collar_t), "v", "right"),
            Dim("A", (3.7, 0, -p.spigot), (6, 0, 0), "v", "right"),
            Note("A", (3.025, 0, top - 1), (22, 14), "Ø6.05 × 2.6, magnet 6 × 2.5"),
            Note("A", (1.25, 0, -p.spigot + 1.5), (24, -10), "M3 tapped, 5 deep"),
        ),
        notes=("Brass or 6061 only. Steel would pull the encoder magnet's field aside.",))


def _yoke_motor_arm(p):
    y = p.inner
    return Sheet(
        views=(("back", "right", "iso_back"), ("bottom",)),
        marks=(
            Dim("back", (p.arm_r, y + p.arm_t, p.axis_h), (-p.arm_r, y + p.arm_t, p.axis_h), "h", "top"),
            Dim("back", (-14, y + p.arm_t, 0), (0, y + p.arm_t, p.axis_h + p.arm_r), "v", "right"),
            Dim("back", (-14, y + p.arm_t, 0), (-6.5, y + p.arm_t, p.axis_h), "v", "left", "{} to tilt axis"),
            Hole("back", (0, y + p.arm_t, p.axis_h), 13, (34, 12), "Ø13, wires"),
            Note("back", (at(p.motor_bolt_r1 + 1.6, 45, 0)[0], y + p.arm_t, p.axis_h - at(p.motor_bolt_r1 + 1.6,
                                                                                          45, 0)[1]),
                 (-36, -18), "4 slots 3.2 wide, motor"),
            Dim("right", (14, y, 0), (14, y + p.arm_t, 0), "h", "bottom"),
            Dim("bottom", (-14, y - 15, 0), (-14, y + p.arm_t, 0), "v", "left"),
            Hole("bottom", (9, 51, 0), 4.0, (28, 6), "2 × Ø4.0 × 7, M3 insert"),
        ))


def _yoke_bearing_arm(p):
    y = -p.inner
    return Sheet(
        views=(("front", "back", "right", "iso"), ("bottom",)),
        marks=(
            Dim("front", (-17, y - p.arm_t, p.axis_h), (17, y - p.arm_t, p.axis_h), "h", "top"),
            Dim("front", (14, y - p.arm_t, 0), (0, y - p.arm_t, p.axis_h + 17), "v", "right"),
            Hole("front", (0, y - p.arm_t, p.axis_h), 13, (-30, 14), "Ø13"),
            Hole("front", (11, y - p.arm_t, p.axis_h - 9), 1.7, (26, 6), "2 × Ø1.7, encoder board"),
            Hole("back", (0, y, p.axis_h), 16, (30, 10), "Ø16 +0.03/0 × 5.2, 688 bearing"),
            Note("back", (13.4 * math.sin(math.radians(45)), y, p.axis_h + 13.4 * math.cos(math.radians(45))),
                 (-14, 16), "stop groove 2.4 deep, 67°"),
            Dim("back", (14, y, 0), (8, y, p.axis_h), "v", "left", "{} to tilt axis"),
            Dim("right", (14, y - p.arm_t, 0), (14, y, 0), "h", "bottom"),
            Hole("bottom", (9, -55.5, 0), 4.0, (28, 6), "2 × Ø4.0 × 7, M3 insert"),
        ))


# --- c. shared-mirror camera --------------------------------------------------------------

def _camera_bracket(p):
    half = p.beam_cam_board / 2 + 0.2
    left = -half - 2.5
    return Sheet(
        views=(("top", "iso"), ("front", "right")),
        marks=(
            Dim("top", (left, p.y0, p.tray_z), (p.column_x + 18.5, p.y0, 0), "h", "bottom"),
            Dim("top", (left, p.y0, p.tray_z), (left, p.y1, p.tray_z), "v", "left"),
            Dim("top", (-10.5, -p.beam_cam_offset, p.tray_z), (10.5, -p.beam_cam_offset, p.tray_z), "h", "top",
                "{} sq"),
            Note("top", (27, -31 - 1.7, 5), (20, -8), "2 slots 3.4 wide"),
            Hole("top", (half + 1.2, -p.beam_cam_offset + 7, p.tray_z + p.tray_t), 1.7, (16, 14),
                 "4 × Ø1.7, M2 with washer"),
            Dim("front", (p.column_x + 18.5, p.y0, 0), (left, p.y0, p.tray_z + p.tray_t), "v", "left"),
            Dim("front", (p.column_x + 18.5, p.y0, 0), (p.column_x + 18.5, p.y0, 5), "v", "right"),
            Dim("front", (p.column_x, p.y0, 10), (p.column_x + 4, p.y0, 10), "h", "bottom"),
        ),
        notes=("The lens axis is 22 mm from the scanner along the tilt axis and level with it.",
               "No fine adjusters: tighten, calibrate, leave alone."))


# --- d. camera ring ------------------------------------------------------------------------

def _camera_ring(p):
    port = (p.body_r - 1.8, 0, p.port_h)
    return Sheet(
        views=(("top", "bottom", "iso"), ("A", "right")), cuts={"A": ("y", 0)},
        marks=(
            Dim("top", (0, -p.body_r, 50), (0, p.body_r, 50), "v", "left", "Ø{}"),
            Hole("top", at(p.collar_bolt_r, 45, p.collar_h - p.wing_t), 4.0, (30, 14),
                 "4 × Ø4.0 × 8, M3 insert, on Ø61"),
            Dim("bottom", (0, -p.tube_od / 2 - 0.15, 0), (0, p.tube_od / 2 + 0.15, 0), "v", "left",
                "Ø{} +0.1/0, tube"),
            Dim("A", (-p.tube_od / 2 - 0.15, 0, 0), (-p.tube_od / 2 - 0.15, 0, p.socket), "v", "left",
                "socket {}"),
            Dim("A", (p.body_r - 1.2, 0, 0), (p.body_r - 0.6, 0, p.collar_h), "v", "right"),
            Hole("right", port, 22, (36, 16), "4 × Ø22 flat, 1.8 deep"),
            Hole("right", port, p.lens_head_d, (36, -4), "Ø16.5 through, lens"),
            Dim("right", (p.body_r - 1.2, 0, 0), (p.body_r - 1.8, p.lens_head_d / 2, p.port_h), "v", "left",
                "{} to lenses"),
            Note("right", at(p.body_r, 45, p.port_h - 9 - 8), (24, -14), "4 cones Ø5 to Ø15, 850 nm"),
            Dim("A", (-23.5, 0, p.socket), (23.5, 0, p.socket), "h", "bottom", "Ø{}"),
        ),
        notes=("Two pairs of grooves: the 55 × 65 mm four-camera board, and the 52 × 40 mm interface board.",))


def _camera_core(p):
    c = p.core_half
    return Sheet(
        views=(("top", "iso_low"), ("front", "A")), cuts={"A": ("y", 0)},
        marks=(
            Dim("top", (-c, -c, 0), (c, -c, 0), "h", "bottom"),
            Hole("top", at(p.collar_bolt_r, 45, p.core_h), 3.4, (26, 10), "4 × Ø3.4 on Ø61"),
            Dim("front", (-c, -c, 0), (-c, -c, p.core_h), "v", "left"),
            Dim("front", (p.cam_holes[0] / 2, -c - 3.4, p.board_h - p.cam_holes[1] / 2 - 2.2),
                (-p.cam_holes[0] / 2, -c - 3.4, p.board_h - p.cam_holes[1] / 2 - 2.2), "h", "bottom"),
            Dim("front", (p.cam_holes[0] / 2 + 2.2, -c - 3.4, p.board_h - p.cam_holes[1] / 2),
                (p.cam_holes[0] / 2 + 2.2, -c - 3.4, p.board_h + p.cam_holes[1] / 2), "v", "right"),
            Hole("front", (p.cam_holes[0] / 2, -c - 3.4, p.board_h + p.cam_holes[1] / 2), 1.7, (22, 12),
                 "16 × Ø1.7, M2 self-tapping"),
        ),
        notes=("Fit and focus the cameras here before the core goes into the ring.",))


# --- e. sleds ----------------------------------------------------------------------------------

def _battery_sled(p):
    top = p.battery_len
    return Sheet(
        views=(("front", "right", "iso"), ("top", "A")), cuts={"A": ("z", 60)},
        marks=(
            Dim("right", (0, p.sled_r, 0), (0, p.sled_r, top), "v", "right"),
            Dim("right", (3, 0, p.end_t), (3, 0, top - p.end_t), "v", "left", "{} pocket"),
            Dim("top", (0, -p.sled_r, top), (0, p.sled_r, top), "v", "left", "Ø{}"),
            Dim("top", (-p.sled_flat, 0, top), (14, 0, top), "h", "bottom"),
            Hole("top", (p.rod_x, 0, top), 3.4, (-24, 18), "Ø3.4, M3 tie rod"),
            Hole("top", (0, p.cell_y, top), 12, (30, 14), "2 × Ø12, cell links"),
            Note("A", (-p.sled_flat, 5, 60), (-14, 18), "flat back: wiring and air"),
            Dim("A", (-p.sled_flat, 0, 60), (3, 0.05, 60), "h", "bottom"),
        ),
        notes=("Four 21700 cells in 0.1 mm sleeves, 21.9 mm pockets.",
               "Insulate the end links with fishpaper rings. Strap the cells in the two shallow grooves."))


def _safety_sled(p):
    w0, w1 = p.web_x, p.web_x + p.web_t
    return Sheet(
        views=(("right", "left", "iso"), ("top", "A")), cuts={"A": ("z", 72)},
        marks=(
            Dim("right", (0, p.sled_r, 0), (0, p.sled_r, p.safety_len), "v", "right"),
            Hole("right", (p.ilk_x, p.boss_y, p.boss_z[1]), 2.1, (28, 14), "4 × Ø2.1, M2.5 self-tapping"),
            Dim("right", (p.ilk_x, -p.boss_y - 1.05, p.boss_z[0]), (p.ilk_x, -p.boss_y - 1.05, p.boss_z[1]), "v",
                "left", "{} interlock board"),
            Note("left", (w0, 4, p.strap_z[0] + 12), (22, 10), "protection board, two straps"),
            Note("left", (w0, 4, p.fuse_z[0] + 12), (22, 10), "main fuse, two ties"),
            Dim("top", (0, -p.sled_r, p.safety_len - 20), (0, p.sled_r, p.safety_len - 20), "v", "left", "Ø{}"),
            Hole("top", (11, 8.5, p.disc_t), 9, (28, 14), "2 cable notches with tie slots"),
            Dim("A", (w0, 0, 72), (w1, 0, 72), "h", "bottom", "web {}"),
        ),
        notes=("Strain relief: tie every cable to the disc before it reaches a connector.",
               "The four bosses' faces lie within 0.2 of one plane."))


def _compute_sled(p):
    w1 = p.web_x + p.web_t
    return Sheet(
        views=(("right", "front", "iso"), ("top", "A")), cuts={"A": ("z", 60)},
        marks=(
            Dim("right", (0, p.sled_r, 0), (0, p.sled_r, p.compute_len), "v", "right"),
            Hole("right", (w1, 16.5, p.carrier_z + 51.5), 2.7, (26, 10), "4 × Ø2.7 on 33 × 48, processor"),
            Dim("right", (w1, -16.5 - 1.35, p.carrier_z + 3.5), (w1, -16.5 - 1.35, p.carrier_z + 51.5), "v",
                "left"),
            Hole("right", (w1, 7.6, 104), 2.2, (30, 8), "4 × Ø2.2, 5 V regulator"),
            Hole("right", (w1, p.fan_y, 180), 20, (34, 12), "Ø20, 30 mm fan"),
            Dim("top", (0, -p.sled_r, p.compute_len), (0, p.sled_r, p.compute_len), "v", "left", "Ø{}"),
            Hole("top", (-13, 9, p.disc_t), 8, (-24, 14), "2 × Ø8, air"),
            Note("top", (p.notch_x + p.notch_d / 2, 0, p.disc_t), (-30, -14),
                 f"notch {p.notch_d:g}, interlock's wiring"),
            Dim("A", (p.web_x, 0, 60), (w1, 0, 60), "h", "bottom", "web {}"),
        ),
        notes=("Strain relief: tie every cable to the disc before it reaches a connector.",))


def _heat_shoe(p):
    return Sheet(
        views=(("left", "front", "iso"), ("top",)),
        marks=(
            Dim("left", (p.shoe_flat, 19, 0), (p.shoe_flat, 19, p.shoe_len), "v", "left"),
            Hole("left", (p.shoe_flat, 0, p.shoe_len - 12), 3.3, (24, 12), "2 × M4 tapped through"),
            Dim("left", (p.shoe_flat, 1.65, 12), (p.shoe_flat, 1.65, p.shoe_len - 12), "v", "right"),
            Dim("top", (p.shoe_flat, 0, p.shoe_len), (p.shoe_r, 0, p.shoe_len), "h", "bottom"),
            Note("top", at(p.shoe_r, 28.125, p.shoe_len), (24, 6), f"R{p.shoe_r:.2f}, fits the tube's bore"),
        ),
        notes=("Split from Ø50 bar turned to size. Lap the round face to the tube with fine paper.",
               "Thermal grease on the round face, 1 mm thermal pad on the flat one."))


# --- f. foot ---------------------------------------------------------------------------------------

def _foot_hub(p):
    return Sheet(
        views=(("top", "bottom"), ("A", "iso")), cuts={"A": ("y", 0)},
        marks=(
            Dim("top", (0, -p.hub_od / 2, 10), (0, p.hub_od / 2, 10), "v", "left", "Ø{}"),
            Hole("top", at(70, 18, p.hub_h), 4.0, (38, 14), "5 × Ø4.0 × 8, M3 insert"),
            Note("bottom", at(29.5, 30, p.cap_lip + p.cap_r + 0.2 - 29.5), (62, -22),
                 "3 × Ø2.6, M3 self-tapping, on Ø56.4"),
            Dim("bottom", (0, -p.cap_r - 0.2, 0), (0, p.cap_r + 0.2, 0), "v", "right", "Ø{} cap cone"),
            Dim("A", (-p.column_od / 2, 0, 46), (p.column_od / 2, 0, 46), "h", "top", "Ø{}"),
            Dim("A", (-p.tube_od / 2 - 0.15, 0, p.seat), (p.tube_od / 2 + 0.15, 0, p.seat), "h", "bottom",
                "Ø{} +0.1/0, tube"),
            Dim("A", (-p.column_od / 2 + 1.2, 0, p.column_h), (-p.hub_od / 2 + 2, 0, 0), "v", "left"),
            Dim("A", (-p.hub_od / 2 + 0.8, 0, p.hub_h), (-p.hub_od / 2 + 2, 0, 0), "v", "left"),
            Dim("A", (p.hub_od / 2, 0, 11), (p.hub_od / 2 - 2, 0, 0), "v", "right", "slot floor {}"),
            Dim("A", (-p.well_r, 0, 20), (-p.column_od / 2, 0, 20), "h", "bottom", "well {}"),
        ),
        notes=("Pivot pins 6 × 40 mm stainless, 26 mm above the underside, 76 mm from the centre.",))


def _foot_lid(p):
    return Sheet(
        views=(("top", "iso"), ("front",)),
        marks=(
            Dim("top", (0, -p.hub_od / 2, 1), (0, p.hub_od / 2, 1), "v", "left", "Ø{}"),
            Hole("top", (0, 0, p.lid_t), p.column_od + 0.6, (70, -46), "Ø57.8"),
            Hole("top", at(70, 18, p.lid_t), 6.4, (40, 20), "10 × Ø3.4, countersunk, on Ø140"),
            Note("top", (p.nose_r - 0.3, 0, p.lid_t), (62, -12), "5 locking notches, 9.2 wide, to R67.7"),
            Note("top", (*at(p.leg_pivot_r - p.leg_nose - 0.6, 36, 0)[:2], p.lid_t), (70, 34),
                 "5 folding notches, to R59.4"),
            Dim("front", at(p.hub_od / 2, -90, 0), at(p.hub_od / 2 - 0.8, -90, p.lid_t), "v", "right"),
        ),
        notes=("Drop it on with the shallow notches over the legs and fit five screws: no leg can fold.",
               "The legs push here. Cut it from 4 mm 6061 for the heavy build."))


def _foot_leg(p):
    return Sheet(
        views=(("top",), ("front",)),
        marks=(
            Dim("top", (0, 3.05, p.leg_t), (p.tip, p.floor_y, 0), "h", "bottom", "{} to floor contact"),
            Dim("top", (-12, -6, 0), (p.tip + 6, p.floor_y + 1, 0), "h", "bottom"),
            Dim("top", (p.tip - 12, p.floor_y, 0), (4, p.nose_top, 0), "v", "left"),
            Dim("top", (p.tip + 5, p.floor_y, 0), (p.tip + 4, p.floor_y + 12, 0), "v", "right"),
            Hole("top", (0, 0, p.leg_t), 6.1, (22, 22), "Ø6.1, pivot"),
            Note("top", (p.tip, p.floor_y, p.leg_t / 2 + 2.1), (-44, -4), "M5 tapped, 10 deep, bumper"),
            Dim("front", (p.tip + 6, p.floor_y + 1, 0), (p.tip + 6, p.floor_y + 1, p.leg_t), "v", "right"),
        ),
        notes=("Break all edges 0.5 mm. Black oxide or paint. The light build cuts the same file from 8 mm 6061.",
               ))


def _ballast_ring(p):
    return Sheet(
        views=(("top", "iso"), ("front",)),
        marks=(
            Dim("top", (0, -p.ballast_od / 2, 0), (0, p.ballast_od / 2, 0), "v", "left", "Ø{}"),
            Dim("top", (0, -p.ballast_id / 2, 0), (0, p.ballast_id / 2, 0), "v", "right", "Ø{}"),
            Dim("front", (p.ballast_od / 2, 0, 0), (p.ballast_od / 2, 0, p.ballast_t), "v", "right"),
        ),
        notes=("3/8 in plate. Laser tolerance is fine.",))


def _service_endcap(p):
    return Sheet(
        views=(("top", "bottom"), ("A", "iso")), cuts={"A": ("y", 0)},
        marks=(
            Dim("bottom", (0, -p.cap_r, 0.5), (0, p.cap_r, 0.5), "v", "left", "Ø{}"),
            Hole("bottom", at(28.2, 30, 0), 6.0, (28, -18), "3 × Ø3.4, countersunk, on Ø56.4"),
            Hole("top", (0, 0, 14), 16.2, (44, 22), "Ø16.2, GX16-4 socket"),
            Dim("A", (-p.plug_r, 0, 15), (p.plug_r, 0, 15), "h", "top", "Ø{}"),
            Dim("A", (1 - p.plug_r, 0, p.cap_h), (0.5 - p.cap_r, 0, 0), "v", "left"),
            Dim("A", (-12.5, 0, 11), (-20.8, 0, 14), "v", "left", "deck {}"),
            Dim("A", (p.cap_r - p.cap_cone, 0, p.cap_lip + p.cap_cone), (p.cap_r - 0.5, 0, 0), "v", "right"),
            Note("A", (p.cap_r - 4, 0, p.cap_lip + 4), (20, 6), "45°"),
        ))


def _switch_saddle(p):
    r, h = p.saddle_r, p.saddle_h
    return Sheet(
        views=(("top", "right", "A", "iso"),), cuts={"A": ("y", 0)},
        marks=(
            Dim("top", (0, -r, h - 0.6), (0, r, h - 0.6), "v", "left", "Ø{}"),
            Hole("top", (0, 0, h), p.saddle_tap, (62, 30), "M16 × 1 through, tap drill Ø15"),
            Dim("right", (0, r, 0), (0, r - 0.6, h), "v", "right"),
            Dim("A", (p.saddle_tap / 2, 0, p.crest), (p.saddle_tap / 2, 0, h), "v", "right", "{} at the crest"),
        ),
        notes=("Underside R25.4, to sit on the shaft. Bonded on with toughened epoxy and 0.1 mm glass beads.",
               "Measure the switch's thread before tapping. Hard anodise, type III, before the thread is cut."))


def _shaft_tube(p):
    top = p.tube_top_z - p.tube_z
    low = p.hub_z + p.column_h - 14 - p.tube_z
    high = p.collar_z + 14 - p.tube_z
    shoe = p.compute_z + 13 + 12 - p.tube_z
    r = p.tube_od / 2
    near = math.sqrt(r * r - 2.15**2)  # rim of the heat shoe holes
    back = math.sqrt(r * r - 8.1**2)  # and of the switch holes
    return Sheet(
        views=(("right", "left", "top"),),
        marks=(
            Dim("right", (0, r, 0), (0, r, top), "v", "right"),
            Dim("right", (r, 0, 0), (near, 2.15, shoe), "v", "left"),
            Dim("right", (r, 0, 0), (near, 2.15, shoe + p.shoe_len - 24), "v", "left"),
            Hole("right", (r, 0, shoe), 4.3, (40, 8), "2 × Ø4.3, heat shoe"),
            Dim("left", (-r, 0, 0), (-back, 8.1, p.stop_z - p.tube_z), "v", "left"),
            Dim("left", (-r, 0, 0), (-back, -8.1, p.key_z - p.tube_z), "v", "right"),
            Hole("left", (-r, 0, p.key_z - p.tube_z), p.switch_d, (30, 8), "2 × Ø16.2, stop and key"),
            Dim("top", (0, -r, top), (0, r, top), "v", "left", "Ø{}"),
            Hole("top", (0, 0, top), p.tube_id, (16, 12), "Ø47.5 bore"),
        ),
        notes=(f"3 × Ø6 at 60, 180 and 300°, {low:g} and {high:g} from the lower end, for M4 rivet nuts.",
               f"3 × Ø3.4 at the same angles, {p.ferrule_screw_z - p.tube_z:g} from the lower end, countersunk "
               f"Ø6.3 for the ferrule. Without legs, leave out the Ø6 at {low:g}.",
               "Stock 2 × 0.065 in 6061-T6, ends square within 0.2."))


# --- g. finned radiator, an option ---------------------------------------------------------------------

def _radiator_collar(p):
    tip, root, band, spigot = p.fin_od / 2, p.fin_root / 2, p.rad_band_od / 2, p.tube_od / 2
    low, high, shoe = p.fins_z, p.fins_top, p.shoe_z + 12
    mid = 0.5 * (low + high)
    half = 180 / p.fin_n
    rim = math.sqrt(root**2 - 3.8**2)  # where the flats for the screw heads leave the slot's floor
    tap = math.sqrt(spigot**2 - 1.65**2)
    side = 90 - half  # the fin nearest the edge of the front view
    floor = 2 * math.pi * root / p.fin_n - p.fin_t
    return Sheet(
        views=(("right", "A", "B", "iso"),), cuts={"A": ("y", 0), "B": ("z", mid)},
        marks=(
            Dim("right", (0, band - 1, 0), (0, spigot - 1, p.collar_len), "v", "left"),
            Hole("right", (rim, 0, shoe), 7.6, (30, -8), "2 × Ø7.6 flat, Ø4.3 through"),
            Dim("right", (rim, 3.8, shoe), (rim, 3.8, shoe + p.shoe_len - 24), "v", "right"),
            Note("right", at(tip, side, high - p.fin_corner), (10, 14), f"R{p.fin_corner:g}, all fin corners"),
            Dim("A", (-p.socket_r, 0, p.rad_lap), (p.socket_r, 0, p.rad_lap), "h", "bottom", "socket Ø{}"),
            Dim("A", (-p.bore_r, 0, p.rad_lap), (p.bore_r, 0, p.rad_lap), "h", "bottom", "bore Ø{}"),
            Dim("A", (p.socket_r, 0, p.rad_lap), (band - 1, 0, 0), "v", "right"),
            Dim("A", (band, 0, low), (band - 1, 0, 0), "v", "right"),
            Dim("A", (-p.rad_spigot_id / 2, 0, p.collar_len), (p.rad_spigot_id / 2, 0, p.collar_len), "h",
                "top", "Ø{}"),
            Dim("A", (-spigot, 0, p.collar_len - 1), (spigot, 0, p.collar_len - 1), "h", "top", "spigot Ø{}"),
            Dim("A", (spigot, 0, p.neck_top - 0.2), (spigot - 1, 0, p.collar_len), "v", "right"),
            Note("A", (-tap, 0, p.neck_top + 14 + 1.65), (-10, 16), "3 × M4 at 60, 180, 300°"),
            Hole("B", (0, 0, mid), p.fin_od, (24, 24), f"Ø{p.fin_od:g} over the fins"),
            Hole("B", (0, 0, mid), p.fin_root, (24, -24), f"Ø{p.fin_root:g} slot floor"),
            Hole("B", (0, 0, mid), 2 * p.bore_r, (-10, -30), f"wall {root - p.bore_r:.2f}"),
        ),
        notes=(f"{p.fin_n:g} fins, {p.fin_t:.1f} thick and {tip - root:g} tall, {high - low:g} long. Every edge "
               f"is a full half-round, R{p.fin_t / 2:.1f}.",
               f"Slots are {floor:.1f} wide at the floor and {tip - root:g} deep: Ø8 end mill. The neck above the "
               f"fins, {p.rad_neck:g} tall, stays open.",
               "From 3 in OD × 0.75 in wall 6061-T6 tube, 12 in long. Turn on a mandrel, slot on a rotary axis, "
               "then round the fins.",
               "Bead blast, then black anodise, type II. Mask only the three tapped holes."))


def _lower_tube(p):
    top, r = p.lower_len, p.tube_od / 2
    back = math.sqrt(r * r - 8.1**2)
    return Sheet(
        views=(("right", "left", "top"),),
        marks=(
            Dim("right", (0, r, 0), (0, r, top), "v", "right"),
            Dim("left", (-r, 0, 0), (-back, 8.1, p.rad_stop_z - p.tube_z), "v", "left"),
            Dim("left", (-r, 0, 0), (-back, -8.1, p.key_z - p.tube_z), "v", "right"),
            Hole("left", (-r, 0, p.key_z - p.tube_z), p.switch_d, (30, 8), "2 × Ø16.2, stop and key"),
            Dim("top", (0, -r, top), (0, r, top), "v", "left", "Ø{}"),
            Hole("top", (0, 0, top), p.carbon_id, (16, 12), "Ø47.6 bore"),
        ),
        notes=("Stock roll-wrapped carbon tube, 1.875 in bore. Cut and drill wet, with a backing plug and a mask.",
               "Bond both ends with toughened epoxy: 38 into the radiator, 76 into the foot hub.",
               "Seal the cut ends and holes with thin epoxy: bare carbon must not touch aluminium."))


# --- i. thermal spine, an option ----------------------------------------------------------------------

def _thermal_spine_collar(p):
    r, g, top = p.ring_out, p.groove / 2, p.collar_l
    pipe = p.sp_pipe_d + p.sp_pipe_fit
    return Sheet(
        views=(("front", "top", "iso"),),
        marks=(
            Dim("front", at(r, -80, 0), at(r, -80, top), "v", "left"),
            Hole("top", (0, 0, top), 2 * r, (30, 30), f"Ø{2 * r:.1f} +0/-0.05"),
            Hole("top", (0, 0, top), 2 * (r - p.sp_wall), (-32, 34), f"Ø{2 * (r - p.sp_wall):.1f} between ribs"),
            Hole("top", at(p.sp_pipe_r, p.sp_pipe_a, top), pipe, (22, 12), f"2 × Ø{pipe:g} on R{p.sp_pipe_r:g}"),
            Dim("top", (p.seat_r, -g, top), (p.seat_r, g, top), "v", "right", "8 × {}"),
            Dim("top", (p.seat_r, -g, top), (math.sqrt(r * r - g * g), -g, top), "h", "bottom", "{} deep"),
        ),
        notes=("One section all the way along, wire cut from Ø2 in 6061-T6 bar.",
               f"Eight grooves, 45° apart. The pipe bores lie {p.sp_pipe_a:g}° either side of the front groove.",
               "Hard anodise, type III, 50 µm, and seal. Leave the two pipe bores bare.",
               "Bonded into the carbon tube with toughened epoxy and 0.1 mm glass beads. Not one bare spot may "
               "touch the carbon."))


def _spine_blade(p):
    h, t, c = p.sp_len, p.sp_t / 2, p.sp_corner
    slant = math.sqrt(0.5)
    return Sheet(
        views=(("front", "right", "top", "iso"),),
        marks=(
            Dim("front", (p.foot_x + 4, 0, 0), (p.foot_x + 4, 0, h), "v", "left"),
            Dim("front", (p.foot_x, -t, h / 2), (p.tip_x, 0, h / 2), "h", "bottom"),
            Note("front", (p.tip_x - c + c * slant, 0, h - c + c * slant), (14, 8), f"R{c:g}, both corners"),
            Dim("top", (p.foot_x, -t, h - 2 * t), (p.foot_x, t, h - 2 * t), "v", "left"),
            Note("right", (p.tip_x, 0, h / 2), (16, 12), f"R{t:g}, every edge a hand can reach"),
        ),
        notes=("Cut from 2 mm 6061-T6 sheet, then round the edges with a bull-nose cutter or a radius file.",
               "Hard anodise, type III, 50 µm, dyed black and sealed. Round the edges first: the coat is thin on "
               "sharp ones.",
               "Epoxy in the collar's groove. Soft silicone, not epoxy, where the blade passes the carbon."))


def _spine_shoe(p):
    pipe = p.sp_pipe_d + p.sp_pipe_fit
    sheet = _heat_shoe(p)
    return Sheet(views=sheet.views, marks=(*sheet.marks[:-1], Hole(
        "top", at(p.sp_pipe_r, p.sp_pipe_a, p.shoe_len), pipe, (18, 12), f"2 × Ø{pipe:g} on R{p.sp_pipe_r:g}")),
        notes=(f"The ordinary heat shoe, with bores for two pipes {p.sp_pipe_a:g}° either side of its middle.",
               "Nickel plate the bores and soft solder the pipes in below 140 °C, or use thermal epoxy.",
               "Hard anodise the round face and put glass tape between it and the carbon.",
               "Glass-filled sleeves round both M4 screws."))


def _spine_tube(p):
    r, top = p.tube_od / 2, p.tube_top_z - p.tube_z
    low, high = (z + p.sp_over - p.tube_z for z in p.sp_z)
    gap = p.sp_slot / 2 - 1.0  # room past each end of a blade
    back = math.sqrt(r * r - 8.1**2)
    return Sheet(
        views=(("right", "left", "top"),),
        marks=(
            Dim("right", (0, r, 0), (0, r, top), "v", "right"),
            Dim("right", (r, 0, low - gap), (r, 0, low + p.sp_len + gap), "v", "left"),
            Dim("right", (r, 0, high - gap), (r, 0, high + p.sp_len + gap), "v", "left"),
            Dim("left", (-r, 0, 0), (-back, 8.1, p.stop_z - p.tube_z), "v", "left"),
            Dim("left", (-r, 0, 0), (-back, -8.1, p.sp_key_z - p.tube_z), "v", "right"),
            Hole("left", (-r, 0, p.sp_key_z - p.tube_z), p.switch_d, (30, 8), "2 × Ø16.2, stop and key"),
            Dim("top", (0, -r, top), (0, r, top), "v", "left", "Ø{}"),
            Hole("top", (0, 0, top), p.carbon_id, (16, 12), f"Ø{p.carbon_id:.1f} bore"),
        ),
        notes=(f"16 slots {p.sp_slot:g} wide and {p.sp_len + 2 * gap:g} long, 45° apart, from {low - gap:g} and "
               f"{high - gap:g} above the lower end. Every slot ends in a full round.",
               "Stock roll-wrapped tube. Cut the slots wet with a diamond cutter, on a mandrel. Then bond the "
               "collars in, lined up by a blade at each end.",
               f"3 × Ø4.3, 14 from the top at 60, 180 and 300°, over bonded M4 nut plates. 3 × Ø3.4, "
               f"{p.ferrule_screw_z - p.tube_z:g} from the lower end, for the ferrule.",
               "Wind three turns of carbon or glass tow round the tube just past each end of each row of slots.",
               "Seal every cut edge with two coats of thin epoxy and test it: over 1 MΩ to every blade."))


# --- h. ferrule and home dock ------------------------------------------------------------------------

def _ferrule(p):
    r, plug, top = p.tube_od / 2, p.plug_r, p.ferrule_len
    bore, seat, screw = p.ferrule_bore / 2, (p.contact_d + 0.3) / 2, p.ferrule_screw_z - p.tip_t
    tap = math.sqrt(plug**2 - 1.25**2)
    return Sheet(
        views=(("bottom", "front"), ("A", "iso")), cuts={"A": ("y", 0)},
        marks=(
            Dim("bottom", (0, -r, 1), (0, r, 1), "v", "left", "Ø{}"),
            Hole("bottom", (0, 0, 0), 2 * seat, (34, 20), f"Ø{2 * seat:g} × {p.contact_t:g}, contact board"),
            Dim("front", (r, 0, p.shoulder), (plug - 1, 0, top), "v", "right"),
            Note("front", (-tap, 0, screw + 1.25), (-14, 14), "3 × M3 at 60, 180, 300°"),
            Dim("A", (-plug, 0, top - 1), (plug, 0, top - 1), "h", "top", "plug Ø{}"),
            Dim("A", (-bore, 0, p.floor_t), (bore, 0, p.floor_t), "h", "bottom", "bore Ø{}"),
            Dim("A", (r, 0, p.shoulder), (r - 1, 0, 0), "v", "right"),
            Note("A", (bore + 2, 0, top - 4), (-34, 12), f"counterbore Ø{2 * bore + 4:g} × 8, wiring"),
            Dim("A", (-bore, 0, p.floor_t), (1 - r, 0, 0), "v", "left", "floor {}"),
        ),
        notes=(f"Turned from Ø2 in bar. The rubber ring, Ø{p.tip_od:g} × Ø{p.tip_id:g} × {p.tip_t:g}, is glued to "
               "the lower face with contact cement and replaced when it wears.",
               "Deburr, bead blast, then clear or black anodise. Mask the tapped holes."))


def _dock_base(p):
    r = p.dock_od / 2
    return Sheet(
        views=(("bottom",), ("front",)),
        marks=(
            Dim("bottom", (0, -r, 1.5), (0, r, 1.5), "v", "left", "Ø{}"),
            Hole("bottom", (0, 0, 0), p.dock_hole, (66, 22), f"Ø{p.dock_hole:g}, contacts and cable"),
            Hole("bottom", at(p.dock_bolt_r, 45, 0), 10.4, (62, -16), "4 × Ø5.5, countersunk Ø10.4, M5"),
            Dim("front", (r - 1.5, 0, 0), (r - 1.5, 0, p.dock_t), "v", "right"),
        ),
        notes=(f"5/8 in mild steel plate, waterjet or flame cut. Holes on Ø{2 * p.dock_bolt_r:g}, "
               "countersunk from below.",
               "Break both edges 1.5 mm. Powder coat matt black.",
               "Glue a 5 mm rubber ring underneath, with a gap for the cable."))


def _dock_socket(p):
    sleeve, flange, bore, top = p.sleeve_r, p.flange_r, p.bore_r, p.dock_depth
    return Sheet(
        views=(("bottom", "front"), ("A", "iso")), cuts={"A": ("y", 0)},
        marks=(
            Dim("bottom", (0, -flange, 1), (0, flange, 1), "v", "left", "Ø{}"),
            Hole("bottom", at(p.dock_bolt_r, 45, 0), 4.2, (30, -18), "4 × M5, on Ø85"),
            Dim("front", (flange - 1, 0, 0), (sleeve - 1, 0, top), "v", "right"),
            Dim("front", (-sleeve, 0, top - 1), (sleeve, 0, top - 1), "h", "top", "Ø{}"),
            Dim("A", (-bore, 0, 0), (bore, 0, 0), "h", "bottom", "bore Ø{}"),
            Dim("A", (-bore - p.lead, 0, top), (bore + p.lead, 0, top), "h", "top", "mouth Ø{}"),
            Dim("A", (flange - 1, 0, p.flange_t), (flange - 1, 0, 0), "v", "right"),
            Note("A", (bore + p.cord_deep, 0, 15), (26, 14),
                 f"2 grooves {p.cord_w:g} × {p.cord_deep:g}, rubber cord Ø2"),
        ),
        notes=("Turned from 6061. The bore is a free fit on a 2 in tube; the two cords take up the play.",
               "Bead blast, then black anodise.",
               f"Screwed to the base from below, 4 × M5 × 20. The staff goes in {top:g}."))


# --- j. open crown, an option --------------------------------------------------------------------------

def _crown_neck(p):
    out, bore, low = p.outer, p.bore, p.body_r
    ear = out + p.ear
    return Sheet(
        views=(("top", "bottom", "iso"), ("A", "right")), cuts={"A": ("y", 0)},
        marks=(
            Dim("top", (0, -out, p.top), (0, out, p.top), "v", "left", "Ø{}"),
            Hole("top", at(p.flange_bolt_r, 20, p.ledge), p.tap, (44, 12), "4 × M3 × 8, tapped"),
            Dim("bottom", (-p.rib_out, 0, p.rib_knee), (p.rib_out, 0, p.rib_knee), "h", "bottom", "Ø{} over the ribs"),
            Hole("bottom", at(p.collar_bolt_r, 45, 0), 3.4, (34, -14), "4 × Ø3.4, countersunk inside, on Ø61"),
            Dim("A", (-bore, 0, p.top), (bore, 0, p.top), "h", "top", "bore Ø{} +0.1/0"),
            Dim("A", (-p.ledge_r, 0, p.ledge), (p.ledge_r, 0, p.ledge), "h", "bottom", "Ø{} below the ledge"),
            Dim("A", (-low + 0.6, 0, 0), (-out, 0, p.top), "v", "left"),
            Dim("A", (low - 0.6, 0, 0), (bore, 0, p.ledge), "v", "right", "{} to the ledge"),
            Dim("right", (0, -low + 0.6, 0), (0, low - 0.6, 0), "h", "bottom", "Ø{}"),
            Hole("right", (out, 0, p.lid_screw), 5.0, (34, 16), "4 × Ø2.7, countersunk, lid"),
            Note("right", at(low, 22.5, p.tof_z - p.pan_z - 7), (40, -10), "8 cones Ø6 to Ø15, distance sensors"),
            Note("right", (beside(out - p.thin, p.oc_vent_y[1]), p.oc_vent_y[1], p.oc_vent_z[0] - 8), (40, -6),
                 "air: 2 × 12.2 × 30, and low behind"),
        ),
        notes=(f"Four pairs of ears at 45°, {p.ear:g} wide, {p.ear_t:g} thick, {2 * p.gap:g} apart, {2 * ear:g} "
               "across: the tall one has three M3 threads, the low one two Ø3.4 holes.",
               f"These are {p.fin_screws[0]:g}, {p.fin_screws[1]:g} and {p.fin_screws[2]:g} above the fin's lowest "
               f"corner. Wall {p.thin:g} between the ears. Holes Ø7.4 through the ribs let a screwdriver pass.",
               f"{p.ribs:g} places for ribs, {p.rib_t:g} thick, every {360 / p.ribs:g}°: four are posts'. Windows for "
               f"air at 0° and 180°, their middles {p.oc_vent_z[0]:g} and {p.oc_vent_z[1]:g} up.",
               "Printed in 6061. Bore the inside, file the gaps until a 2.0 sheet slides in, tap all sixteen M3, paint "
               "it matt black inside and out."))


def _crown_vent(p):
    y, z, out = (p.oc_vent_y[0] + p.free, p.oc_vent_y[1] - p.free), p.oc_vent_h / 2 - p.free, p.oc_neck_od / 2 - 0.1
    near, far = beside(out, y[0]), beside(out, y[1])
    return Sheet(
        views=(("right", "left", "iso"), ("A", "top")), cuts={"A": ("y", 0.5 * (p.way_y[0] + p.way_y[1]))},
        marks=(
            Dim("right", (near, y[0], z), (far, y[1], z), "h", "top", "2 × {}"),
            Dim("right", (far, y[1], -z), (far, y[1], z), "v", "right"),
            Hole("left", (p.face, p.fan_hole / 2, p.fan_hole / 2), 2.05, (30, 12), "4 × Ø2.05 × 7, fan, 24 apart"),
            Dim("left", (p.face, -p.half, -p.high), (p.face, p.half, -p.high), "h", "bottom"),
            Dim("left", (p.face, p.half, -p.high), (p.face, p.half, p.high), "v", "left"),
            Dim("top", (p.face, -p.half, p.high), (near, -y[0], z), "h", "bottom"),
        ),
        notes=(f"Ten channels, {p.way_h:g} high and {p.way_y[1] - p.way_y[0]:g} wide, up and down again at 45°. "
               "Hold the print against a lamp: nothing may be seen through it.",
               "Print it in matt black on its flat face. Clear powder or strings out of every channel. Two are alike; "
               "the fan stands on the front one.",
               f"Two Ø2.05 holes for the screws from outside, {p.oc_vent_screw[0]:g} beside and {p.oc_vent_screw[1]:g} "
               "above and below the middle. Black silicone round the edge when it goes in."))


def _crown_lid(p):
    return Sheet(
        views=(("top", "bottom"), ("A", "right", "iso")), cuts={"A": ("y", p.glass_y)},
        marks=(
            Dim("top", (0, -p.outer, 0.4), (0, p.outer, 0.4), "v", "left", "Ø{}"),
            Hole("top", (0, -p.beam_cam_offset, p.top), 16, (-44, -20), "Ø16, camera window, Ø18.4 × 1.1 below"),
            Hole("bottom", (0, p.glass_y, p.module_z), 21, (48, -20), "Ø21 clear"),
            Dim("bottom", (0, -p.plug, -p.skirt), (0, p.plug, -p.skirt), "v", "left", "plug Ø{} +0/-0.2"),
            Dim("right", (0, -p.outer, 0), (*at(15.5, -120, 0)[:2], p.top), "v", "left"),
            Dim("right", (0, p.outer, 0), (0, p.plug, -p.skirt), "v", "right", "skirt {}"),
        ),
        notes=(f"Seat Ø{p.filter_d + 0.4:g}, tilted {p.filter_tilt:g}°, for the OD 0.5 glass, {p.filter_d:g} × "
               f"{p.filter_t:g} mm. Bond it all round, then fit two 1.6 mm pins above it.",
               "The camera's window is 18 × 1 mm cover glass, bonded from below. Behind it is no filter: check that no "
               "laser light comes out there.",
               f"Slot for the {p.oc_magnet[0]:g} × {p.oc_magnet[1]:g} mm magnet at 155°, open below. The magnet lies "
               "on its side and points along the rim.",
               "Glue it in only after both lid switches have worked with it.",
               "Print black, 100 % infill: this part must not leak light."))


def _crown_cradle(p):
    f, r = p.face, p.flange_r
    return Sheet(
        views=(("top", "iso"), ("right", "left")),
        marks=(
            Dim("top", (0, -r, -1), (0, r, -1), "v", "left", "Ø{} +0/-0.1"),
            Hole("top", at(34, 160, 0), 6.4, (-30, 26), "4 × Ø3.4, countersunk"),
            Hole("top", (*p.oc_shelf_screw[:2], 0), 2.5, (30, -12), "2 × M3 tapped, shelf"),
            Hole("top", (-17, -13.5, 0), 2.5, (-34, -30), "2 × M3 tapped, 27 apart, head board"),
            Dim("right", (f + p.depth, p.near, 0), (f + p.depth, p.far, 0), "h", "bottom", "{} +0.1/0"),
            Dim("right", (r, 0, -p.base_t), (f, 0, p.wall_h), "v", "right"),
            Hole("right", (f, p.pin_y, p.pin_z), 2.0, (-26, 14), "2 × Ø2.0 H7, dowel pins"),
            Dim("right", (f, p.pin_y + 1, p.pin_z), (f, p.pin_y + 1, p.pin_z - p.mod_pin_pitch), "v", "left",
                "{} ±0.05"),
            Hole("left", (f - p.back, 23.5 + p.oc_video[0], 52 + p.oc_video[1]), 1.25, (-24, 12),
                 "4 × M1.6 tapped, video board"),
        ),
        notes=("As the projector cradle, on a round flange. Pin position sets the scanner on the staff's axis.",
               "Thermal pad 0.5 mm between the module's base plate and the back wall.",
               "The flange has no key: a motor may turn it one day. Mark the front."))


def _crown_shelf(p):
    top = p.tray_z + p.tray_t
    return Sheet(
        views=(("top", "iso"), ("front", "right")),
        marks=(
            Dim("top", (-10.5, -p.beam_cam_offset, p.tray_z), (10.5, -p.beam_cam_offset, p.tray_z), "h", "top",
                "{} sq"),
            Hole("top", (p.half + 1.2, -p.beam_cam_offset + 5, top), 1.6, (18, 14), "4 × Ø1.6, M2 with washer"),
            Dim("front", (p.column_x, p.column_y[0], 0), (p.column_x, p.column_y[0], top), "v", "right"),
            Dim("front", (p.column_x, p.column_y[0], 10), (p.column_x + 4, p.column_y[0], 10), "h", "bottom"),
        ),
        notes=("Round side follows the neck's bore with 0.6 mm to spare.",
               "The lens axis is 22 mm from the scanner and level with it. Tighten, calibrate, leave alone."))


def _crown_fin(p, hollow: bool = True):
    hole = (p.foot_hole_x, -p.edge, p.foot_holes[0])
    waist = (Dim("front", (p.out_x - p.oc_waist, -p.edge, p.slim_z), (p.out_x, 0, p.slim_z), "h", "bottom"),) * hollow
    return Sheet(
        views=(("front", "right", "iso"),),
        marks=(
            *waist,
            Dim("front", (p.seat_x, -p.edge, 0), (p.tab_x[0], -p.edge, p.tab_top), "v", "left"),
            Dim("front", (p.out_x - p.edge, -p.edge, p.low_edge), (p.out_x - p.edge, -p.edge, p.shoulder), "v",
                "right"),
            Dim("front", (p.seat_x, -p.edge, 0), (p.out_x, 0, p.foot_out), "h", "bottom"),
            Dim("front", (p.in_x, 0, p.shoulder), (p.out_x, 0, p.shoulder), "h", "top"),
            Hole("front", hole, 3.2, (-22, -8), "3 × Ø3.2, 12, 28 and 47 up"),
            Hole("front", ((p.tab_x[0] + p.tab_x[1]) / 2, -p.edge, p.tab_hole), 3.2, (26, 10), "Ø3.2"),
            Dim("right", (p.out_x - p.edge, -p.edge, 40), (p.out_x - p.edge, p.edge, 40), "h", "bottom"),
        ),
        notes=("Laser cut from 304 sheet, 2 mm or .074 in (1.88), flat within 0.3. Then round every long edge, R1.0.",
               "Countersink the hole in the tab and the uppermost in the foot, Ø6.2: from +y.",
               *(("Hollow where the light passes: two arcs, upright at the mirror's height. Matt black paint all over, "
                  "two thin coats.", "Three alike, and two spare, for these are what bends when the staff falls.")
                 if hollow else
                 ("For the cables: they lie on the +y face, one over the other. Matt black film goes over both faces.",
                  "One, for the corner behind the mirror's stop. Keep a spare."))))


def _crown_cable_fin(p):
    return _crown_fin(p, hollow=False)


def _crown_hub(p):
    r, cup = p.out_r, p.cup_r
    return Sheet(
        views=(("top", "bottom"), ("A", "iso")), cuts={"A": ("y", 0)},
        marks=(
            Dim("top", (0, -r, 5), (0, r, 5), "v", "left", "Ø{}"),
            Hole("top", at(p.screw_r, 0, p.oc_hub_h), 4.0, (30, 20), "4 × Ø4.0 × 8, M3 insert, on Ø137"),
            Hole("bottom", (0, 0, 0), 9, (52, -34), "Ø9, tilt motor's wires"),
            Dim("A", (-cup, 0, p.seat - 0.5), (cup, 0, p.seat - 0.5), "h", "bottom", "Ø{}"),
            Dim("A", (-p.top_brg[1] / 2, 0, p.seat + p.top_brg[2]), (p.top_brg[1] / 2, 0, p.seat + p.top_brg[2]), "h",
                "top", "Ø{} +0.05/0, 6809 bearing"),
            Dim("A", (cup, 0, p.seat - 0.5), (r, 0, p.oc_hub_h), "v", "right"),
            Note("bottom", at(0.5 * sum(p.oc_stop_r), p.oc_stop[0] + 90, p.stop_low), (18, 30),
                 "pan stop, 5° wide"),
            Dim("A", (-r + 0.5, 0, 0), (-r, 0, p.oc_hub_h), "v", "left"),
        ),
        notes=("Four slots 12 × 2.8 at 45° for the fins' tabs, each with an ear and an M3 insert, and a hole Ø6.6 in "
               "the wall for the driver.",
               f"Pan stop: a lug from R{p.oc_stop_r[0]:g} to R{p.oc_stop_r[1]:g}, down to {-p.stop_low:g} below the "
               "floor. The yoke's lug meets it after 175° each way.",
               f"Two posts Ø6 × {p.oc_boss:g} with a blind hole Ø1.6 for the crown board, 31 × 19 apart. Four slots "
               "3.2 wide for the motor: measure it first.",
               "Print a 10 mm test ring of the bearing seat first. Matt black underneath."))


def _crown_deck(p):
    r = p.out_r
    return Sheet(
        views=(("top", "iso"), ("A",)), cuts={"A": ("y", 0)},
        marks=(
            Dim("top", (0, -r, 1), (0, r, 1), "v", "left", "Ø{}"),
            Hole("top", at(68.5, 0, p.oc_deck_t), 6.4, (26, 26), "4 × Ø3.4, countersunk, on Ø137"),
            Hole("top", (p.oc_post_x - 8, -10, p.oc_deck_t), 2.5, (56, -18), "8 pairs M3, 20 apart, on 45°"),
            Hole("top", (0, 0, p.oc_deck_t), 5.1, (-40, 44), "1/4-20 tapped through"),
            Dim("A", (r, 0, 0), (r - 0.8, 0, p.oc_deck_t), "v", "right"),
            Dim("A", (-9, 0, -p.boss_h), (9, 0, -p.boss_h), "h", "bottom", "boss Ø{}"),
        ),
        notes=("Four cable slots 16 × 4. Deburr them well.", "Bead blast, then black anodise."))


def _crown_post(p):
    return Sheet(
        views=(("right", "iso"), ("top", "front")),
        marks=(
            Dim("right", (p.back, -p.wide / 2, 0), (p.back, p.wide / 2, 0), "h", "bottom"),
            Dim("right", (p.back, p.wide / 2, 0), (p.back, p.wide / 2, p.high), "v", "right"),
            Hole("right", (p.back, 14.2, 23), 1.6, (22, 14), "4 × Ø1.6, M2 with washer"),
            Dim("front", (-13, -p.wide / 2, 0), (p.back, -p.wide / 2, 0), "h", "bottom"),
            Note("top", (-8, 10 - 1.7, 3), (22, 14), "2 slots 3.4 wide, 20 apart"),
        ),
        notes=(f"For a 25 mm board camera with an M12 lens. On the deck its front stands {p.oc_post_x:g} mm from the "
               "staff's axis.",))


def _crown_yoke(p):
    y, far = p.inner + p.arm_t, -p.free - p.free_t
    rim = p.oc_brg_z + p.top_brg[2] + 1
    seat = p.top_brg[0] / 2
    return Sheet(
        views=(("right", "back", "iso_low"), ("front", "top")),
        marks=(
            Dim("right", (0, far, p.low), (0, y, p.low), "h", "bottom"),
            Dim("right", (0, -seat, rim), (0, far, -17), "v", "left"),
            Dim("right", (0, -seat, rim), (0, seat, rim), "h", "top", "Ø{} g6, 6809 bearing"),
            Hole("back", (0, y, 0), 13, (34, 12), "Ø13, wires"),
            Note("back", (at(p.motor_bolt_r1 + 1.6, 45, 0)[0], y, -at(p.motor_bolt_r1 + 1.6, 45, 0)[1]), (-36, -14),
                 "4 slots 3.2 wide, motor"),
            Hole("front", (0, far, 0), 13, (-34, 14), "Ø13, seat Ø16 +0.03/0 × 5.2 inside"),
            Hole("front", (11, far, -9), 1.7, (26, -6), "2 × Ø1.7, encoder board"),
            Dim("top", (-24, 0, p.oc_brg_z), (24, 0, p.oc_brg_z), "h", "bottom", "Ø{}"),
            Note("top", (0, 0.5 * sum(p.oc_stop_r), p.rim), (24, 10), "pan stop, 5° wide"),
        ),
        notes=(f"Tilt axis {p.oc_rotor:.1f} below the rotor face, ±0.1. Stop groove 2.4 deep, 67°, as in the turning "
               "head.",
               "Screws into the pan motor's rotor go in from below, before the mirror.",
               "Both rings of the thin bearing are bonded: it carries the mirror if the motor's screws let go."))


def _crown_tray(p):
    long, wide = p.oc_mirror[0] / 2 + p.out, p.oc_mirror[1] / 2
    low = p.plate_top - p.plate_t
    return Sheet(
        views=(("top", "bottom"), ("front", "back", "iso")),
        marks=(
            Dim("top", (p.oc_shift - long, 0, -4), (p.oc_shift + long, 0, -4), "h", "bottom"),
            Dim("top", (p.oc_shift - long + p.rim, 0, p.plate_top), (p.oc_shift + long - p.rim, 0, p.plate_top), "h",
                "top", "{} +0.2/0, mirror"),
            Dim("top", (30, -wide - 0.25, p.plate_top), (30, wide + 0.25, p.plate_top), "v", "right", "{} +0.2/0"),
            Dim("front", (p.oc_shift - long, 0, low), (0, -p.oc_cheek_y1, p.cheek_r), "v", "left"),
            Hole("front", (0, -p.oc_cheek_y1, 0), 12.6, (34, 20), "Ø12.6, tilt axis"),
            Hole("back", (0, p.oc_cheek_y1, 0), 8, (-24, 24), "Ø8 H7 spigot seat, Ø3.2 through"),
        ),
        notes=(f"Mirror {p.oc_mirror[0]:g} × {p.oc_mirror[1]:g} × {p.mirror_t:g} mm, corners cut {p.oc_corner:g} × "
               "45°.",
               "Its silvered face must lie on the axis: 0.4 mm of soft adhesive, set on a flat plate.",
               "4 slots 2.9 for the motor's rotor: measure first."))


PARTS = [
    Part("crown_shell", "a", "Crown head shroud", "asa", "print", _crown_shell, lay=(180, 0), infill=0.25,
         fit="Window opening ±0.3", instead="5.5 × 0.125 in 6061 tube with a bonded 4 mm roof disc",
         bed="upside down, on its roof"),
    Part("head_base", "a", "Head base", "al6061", "cnc", _head_base, lay=(180, 0),
         fit="Bore and boss ±0.05, flat within 0.1", instead="PA12-CF print for bench tests"),
    Part("spindle", "a", "Pan spindle", "al6061", "cnc", _spindle, fit="Bearing seats g6",
         instead="PA12-CF print for bench tests"),
    Part("bearing_cap", "a", "Bearing cap", "asa_black", "print", _bearing_cap, infill=1.0, fit="±0.2",
         instead="3 mm 6061, laser cut", bed="flat"),
    Part("pan_housing", "a", "Pan housing", "asa", "print", _pan_housing, infill=0.4,
         fit="Bearing seats +0.05/0", instead="6061, turned", bed="upright"),
    Part("projector_cradle", "b", "Projector cradle", "al6061", "cnc", _projector_cradle,
         fit="Pin holes Ø2.0 H7, pitch ±0.05", instead="PA12-CF print, short bench tests only: it traps heat"),
    Part("module_clamp", "b", "Projector clamp bar", "pa12cf", "print", _module_clamp, qty=2, infill=1.0,
         fit="±0.2", bed="flat"),
    Part("filter_holder", "b", "Filter holder, OD 0.5", "asa_black", "print", _filter_holder, infill=1.0,
         lay=(90, 0), supports="brim only", fit="Glass seat +0.2/0", bed="on the side facing the camera"),
    Part("mirror_carrier", "b", "Tilt mirror carrier", "pa12cf", "print", _mirror_carrier, lay=(0, -90),
         infill=0.4, supports="brim only", fit="Mirror pocket +0.2/0, cheeks parallel within 0.2",
         bed="on its near edge, tray upright"),
    Part("trunnion_pin", "b", "Trunnion pin", "al6061", "cnc", _trunnion_pin, fit="Journal g6, spigot h7",
         instead="brass"),
    Part("yoke_motor_arm", "b", "Yoke arm, motor side", "pa12cf", "print", _yoke_motor_arm, lay=(-90, 0),
         infill=0.6, fit="Tilt axis height ±0.1", instead="6061", bed="on its outer face"),
    Part("yoke_bearing_arm", "b", "Yoke arm, bearing and encoder side", "pa12cf", "print", _yoke_bearing_arm,
         lay=(-90, 0), infill=0.6, fit="Bearing seat +0.03/0", instead="6061", bed="on its inner face"),
    Part("camera_bracket", "c", "Beam camera bracket", "pa12cf", "print", _camera_bracket, lay=(90, 0),
         infill=0.6, fit="Lens axis ±0.3", bed="on its side"),
    Part("camera_ring", "d", "360° camera ring and lens mount", "asa", "print", _camera_ring, infill=0.4,
         fit="Tube socket +0.1/0", bed="upright"),
    Part("camera_core", "d", "Camera core", "pa12cf", "print", _camera_core, lay=(180, 0), infill=0.6,
         fit="Board posts coplanar within 0.1 per side", bed="upside down, on its wings"),
    Part("battery_sled", "e", "Battery sled, four cells", "pa12cf", "print", _battery_sled, qty=2, lay=(0, -90),
         infill=0.4, fit="Outside Ø46.4 +0/-0.3", bed="on its flat back"),
    Part("safety_sled", "e", "Safety switch sled", "pa12cf", "print", _safety_sled, infill=0.4,
         supports="brim only", fit="Outside Ø46.4 +0/-0.3", bed="upright, on its disc"),
    Part("compute_sled", "e", "Compute sled", "pa12cf", "print", _compute_sled, infill=0.4,
         supports="brim only", fit="Outside Ø46.4 +0/-0.3", bed="upright, on its disc"),
    Part("heat_shoe", "e", "Heat shoe", "al6061", "cnc", _heat_shoe, fit="Round face ±0.05"),
    Part("foot_hub", "f", "Foot hub", "asa_black", "print", _foot_hub, infill=0.4, fit="Tube socket +0.1/0",
         bed="upright"),
    Part("foot_lid", "f", "Foot lid", "asa_black", "print", _foot_lid, infill=1.0, fit="±0.2",
         instead="4 mm 6061, laser cut", bed="flat, countersinks up"),
    Part("foot_leg", "f", "Folding leg", "steel", "cut", _foot_leg, qty=5, fit="Pivot hole +0.1/0",
         instead="8 mm 6061 for the light build"),
    Part("ballast_ring", "f", "Ballast ring", "steel", "cut", _ballast_ring, qty=2, fit="±0.2"),
    Part("service_endcap", "f", "Service and charging cap", "asa_black", "print", _service_endcap, infill=0.6,
         supports="in the socket well only", fit="Plug Ø46.6 +0/-0.2", bed="outer face down"),
    Part("switch_saddle", "e", "Switch saddle", "al6061", "cnc", _switch_saddle, qty=2, lay=(180, 0),
         fit="Thread 6H, underside R25.4 +0.1/0"),
    Part("shaft_tube", "e", "Shaft tube", "al6061", "stock", _shaft_tube, fit="Holes ±0.2",
         instead="2 × 0.049 in tube for the light staff"),
    Part("radiator_collar", "g", "Finned radiator collar", "al6061", "cnc", _radiator_collar,
         fit="Bore +0.05/0, socket +0.1/0", option="radiator",
         instead="An extruded finned tube, if several are wanted"),
    Part("lower_tube", "g", "Lower shaft tube", "carbon", "stock", _lower_tube, fit="Ends square within 0.2",
         option="radiator", instead="2 × 0.065 in 6061 tube, with rivet nuts at the foot"),
    Part("spine_tube", "i", "Slotted carbon shaft", "carbon", "stock", _spine_tube, option="spine",
         fit="Slots +0.1/0, in line within 0.2"),
    Part("thermal_spine_collar", "i", "Thermal spine collar", "al6061", "cnc", _thermal_spine_collar, qty=2,
         fit="Outside Ø47.3 +0/-0.05", option="spine", instead="An extrusion, if several are wanted"),
    Part("spine_blade", "i", "Spine blade", "al6061", "cut", _spine_blade, qty=16, fit="Foot 2.0 +0/-0.05",
         option="spine"),
    Part("spine_shoe", "i", "Spine heat shoe", "al6061", "cnc", _spine_shoe, fit="Round face ±0.05",
         option="spine"),
    Part("ferrule", "h", "Ferrule", "al6061", "cnc", _ferrule, fit="Plug Ø47.3 +0/-0.1", option="legless",
         instead="brass, 180 g heavier"),
    Part("dock_base", "h", "Dock base", "steel", "cut", _dock_base, fit="±0.5", option="dock",
         instead="two 5/16 in discs, if lighter plate is easier to get"),
    Part("dock_socket", "h", "Dock socket", "al6061", "cnc", _dock_socket, fit="Bore +0.1/0", option="dock",
         instead="PA12-CF print, solid"),
    Part("crown_neck", "j", "Crown neck", "al6061", "melt", _crown_neck, option="crown",
         fit="Bore +0.1/0, ears' gaps +0.1/0", instead="nylon for tests of ten minutes: it traps heat"),
    Part("crown_lid", "j", "Crown lid, OD 0.5 window", "asa_black", "print", _crown_lid, infill=1.0, option="crown",
         lay=(180, 0), supports="under the cone", fit="Glass seat +0.2/0", bed="upside down, on its flat top"),
    Part("crown_cradle", "j", "Crown projector cradle", "al6061", "cnc", _crown_cradle, option="crown",
         fit="Pin holes Ø2.0 H7, pitch ±0.05", instead="PA12-CF print, short bench tests only: it traps heat"),
    Part("crown_shelf", "j", "Crown camera shelf", "pa12cf", "print", _crown_shelf, infill=0.6, option="crown",
         lay=(0, 90), supports="under the tray", fit="Lens axis ±0.3", bed="on its column"),
    Part("crown_vent", "j", "Crown vent", "pa12cf", "print", _crown_vent, qty=2, infill=1.0, option="crown",
         lay=(0, -90), fit="Noses -0.15 all round", bed="on its flat face"),
    Part("crown_fin", "j", "Crown fin", "inox", "cut", _crown_fin, qty=3, option="crown", lay=(90, 0),
         fit="2.0 sheet, holes +0.1/0"),
    Part("crown_cable_fin", "j", "Crown fin for the cables", "inox", "cut", _crown_cable_fin, option="crown",
         lay=(90, 0), fit="2.0 sheet, holes +0.1/0"),
    Part("crown_hub", "j", "Crown hub", "pa12cf", "print", _crown_hub, infill=0.5, option="crown",
         lay=(180, 0), supports="inside the drum", fit="Bearing seat +0.05/0", instead="6061, turned",
         bed="upside down, on its rim"),
    Part("crown_deck", "j", "Crown sensor deck", "al6061", "cnc", _crown_deck, option="crown", lay=(180, 0),
         fit="±0.2"),
    Part("crown_post", "j", "Deck camera post", "pa12cf", "print", _crown_post, qty=2, infill=1.0, option="crown",
         lay=(0, 90), fit="±0.2", bed="on its face"),
    Part("crown_yoke", "j", "Crown yoke", "pa12cf", "print", _crown_yoke, infill=0.6, option="crown", lay=(180, 0),
         supports="under the ends of the bar", fit="Bearing seats +0.03/0, tilt axis ±0.1", instead="6061",
         bed="upside down, on its rim"),
    Part("crown_tray", "j", "Crown mirror tray", "pa12cf", "print", _crown_tray, infill=0.4, option="crown",
         lay=(0, -90), supports="brim only", fit="Mirror pocket +0.2/0, cheeks parallel within 0.2",
         bed="on its near edge, tray upright"),
]
BY_NAME = {p.name: p for p in PARTS}


# --- weight ------------------------------------------------------------------------------------------

WALL = 1.8  # mm of solid skin on a print: four 0.45 mm lines


def grams(part: Part, mesh: Mesh) -> float:
    """Weight of one piece. A print is a solid skin round a part-filled core."""
    volume = mesh.volume() / 1000.0
    if part.process != "print":
        return volume * MATERIALS[part.material].density
    skin = min(volume, mesh.area() * WALL / 1000.0)
    return (skin + part.infill * (volume - skin)) * MATERIALS[part.material].density
