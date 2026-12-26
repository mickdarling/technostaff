"""The assembled staff: what moves with what, and whether anything collides.

Positions live in ``scad/assembly.scad``. This module only names the items, groups
them by the axis they turn with, and measures overlaps between them.
"""

from __future__ import annotations

import math
from functools import lru_cache
from itertools import combinations
from pathlib import Path

from .kernel import Solid
from .scad import Program

SCAD = Path(__file__).parent / "scad"

# Turn with the mirror.
TILT = ("mirror_carrier", "mirror")
# Turn with the head.
PAN = ("crown_shell", "window_glass", "head_base", "spindle", "projector_cradle", "module_clamps", "projector",
       "video_board", "filter_holder", "filter_glass", "camera_bracket", "beam_camera", "yoke_motor_arm",
       "yoke_bearing_arm", "trunnion_pin", "trunnion_bearing", "tilt_motor")
FIXED = ("low_bearing", "top_bearing", "pan_motor", "bearing_cap", "pan_housing", "tof_boards", "camera_ring",
         "camera_core", "ring_cameras", "camera_board", "shaft_tube", "compute_sled", "processor",
         "accelerator", "heat_shoe", "safety_sled", "relay", "battery_sleds", "cells", "foot_hub", "foot_lid",
         "foot_legs", "ballast", "service_endcap", "switch_saddles", "stop_button", "key_switch")
ITEMS = TILT + PAN + FIXED
# The finned top section replaces the one-piece shaft; the computer, stop and grip move with it.
RADIATOR = ("lower_tube", "radiator_collar")
MOVED = ("compute_sled", "processor", "accelerator", "heat_shoe", "switch_saddles", "stop_button")


# The staff to build has no legs: a ferrule closes the shaft, and a dock holds it up at home.
LEGS = ("foot_hub", "foot_lid", "foot_legs", "ballast", "service_endcap")
FERRULE = ("ferrule", "tip_ring", "contact_board")
DOCK = ("dock_base", "dock_socket", "dock_contacts", "dock_mat")
LEGLESS = tuple(i for i in ITEMS if i not in LEGS) + FERRULE


def fixed(radiator: bool = False) -> tuple[str, ...]:
    """Everything below the pan bearing."""
    return tuple(i for i in FIXED if i != "shaft_tube") + RADIATOR if radiator else FIXED


# Overlaps below this are facets of nominally touching round faces, not collisions.
TOUCH_MM3 = 6.0


@lru_cache(maxsize=None)
def program(name: str = "assembly", radiator: bool = False) -> Program:
    return Program(SCAD / f"{name}.scad", {"radiator": 1.0} if radiator else None)


@lru_cache(maxsize=None)
def dims(radiator: bool = False) -> dict:
    """Every number in params.scad."""
    return program("params", radiator).values()


@lru_cache(maxsize=256)
def place(item: str, el: float | None = None, radiator: bool = False) -> Solid:
    """One item where it sits in the staff, with the head at pan 0."""
    if radiator and item not in MOVED:
        return place(item, el)
    if radiator:
        return program(radiator=True).solid(f"at_{item}")
    if item in TILT and el:
        # The mirror turns by half the beam's angle about the tilt axis.
        half, z = math.radians(0.5 * el), dims()["tilt_z"]
        c, s = math.cos(half), math.sin(half)
        return place(item).transform(((c, 0.0, -s, s * z), (0.0, 1.0, 0.0, 0.0), (s, 0.0, c, z - c * z)))
    return program().solid(f"at_{item}", **({"el": 0.0} if item in TILT else {}))


def turned(solid: Solid, pan: float) -> Solid:
    c, s = math.cos(math.radians(pan)), math.sin(math.radians(pan))
    return solid.transform(((c, -s, 0.0, 0.0), (s, c, 0.0, 0.0), (0.0, 0.0, 1.0, 0.0)))


def overlap(a: Solid, b: Solid) -> float:
    """Shared volume in mm3."""
    return (a & b).volume()


def jobs(tilts=(-55.0, -30.0, 0.0, 30.0, 55.0), pans=(0.0, 20.0, 45.0)) -> list[tuple]:
    """Every pair worth testing, as ``(item, item, el, pan)``."""
    out = [(a, b, None, 0.0) for group in (PAN, FIXED) for a, b in combinations(group, 2)]
    out += [(a, b, el, 0.0) for a in TILT for b in PAN for el in tilts]
    out += [(a, b, None, pan) for a in PAN for b in FIXED for pan in pans]
    out += [(a, b, 0.0, 0.0) for a, b in combinations(TILT, 2)]
    return out


def clash(job) -> tuple:
    a, b, el, pan = job
    first = place(a, el)
    if pan:
        first = turned(first, pan)
    return (*job, overlap(first, place(b, el)))
