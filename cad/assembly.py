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
       "yoke_bearing_arm", "trunnion_pin", "trunnion_bearing", "tilt_motor", "photodiodes", "filter_eye",
       "reed_switches", "head_electronics")
FIXED = ("low_bearing", "top_bearing", "pan_motor", "bearing_cap", "pan_housing", "tof_boards", "camera_ring",
         "camera_core", "ring_cameras", "camera_board", "shaft_tube", "compute_sled", "processor",
         "accelerator", "heat_shoe", "safety_sled", "relay", "battery_sleds", "cells", "foot_hub", "foot_lid",
         "foot_legs", "ballast", "service_endcap", "switch_saddles", "stop_button", "key_switch",
         "ring_electronics", "ribbon_couplers", "supply_and_fan", "interlock_board", "protection_board", "main_fuse",
         "safety_loom", "work_loom", "battery_wires")
ITEMS = TILT + PAN + FIXED
# The finned top section replaces the one-piece shaft; the computer, stop and grip move with it.
RADIATOR = ("lower_tube", "radiator_collar")
LOOMS = ("supply_and_fan", "safety_loom", "work_loom")
MOVED = ("compute_sled", "processor", "accelerator", "heat_shoe", "switch_saddles", "stop_button", *LOOMS)
# Blades through a carbon shaft, on two bonded collars. The computer goes below them, the key between them.
SPINE = ("spine_tube", "spine_collars", "spine_blades", "heat_pipes", "spine_shoe")
SPINE_MOVED = ("compute_sled", "processor", "accelerator", "switch_saddles", "key_switch", *LOOMS)
# A crown that stands still, on four fins. Only the tray, the yoke and what is on them turn.
CROWN_TILT = ("crown_tray", "crown_mirror")
CROWN_PAN = ("crown_yoke", "trunnion_pin", "trunnion_bearing", "tilt_motor")
CROWN_FIXED = ("crown_neck", "crown_lid", "crown_cradle", "crown_shelf", "crown_vents", "crown_fan", "crown_fins",
               "crown_cable_fin",
               "crown_hub", "crown_deck", "crown_posts", "crown_films", "crown_drives", "crown_board",
               "crown_electronics", "deck_cameras")
CROWN = CROWN_TILT + CROWN_PAN[:1] + CROWN_FIXED
CROWN_OUT = ("mirror_carrier", "mirror", "crown_shell", "window_glass", "head_base", "spindle", "projector_cradle",
             "filter_holder", "camera_bracket", "yoke_motor_arm", "yoke_bearing_arm", "head_electronics",
             "low_bearing", "bearing_cap", "pan_housing")
CROWN_MOVED = ("video_board", "reed_switches", "trunnion_pin", "trunnion_bearing", "tilt_motor", "pan_motor",
               "top_bearing")
# option -> (items it takes out, items it brings, items it moves)
OPTIONS = {"radiator": (("shaft_tube",), RADIATOR, MOVED),
           "spine": (("shaft_tube", "heat_shoe"), SPINE, SPINE_MOVED),
           "crown": (CROWN_OUT, CROWN, CROWN_MOVED)}


# The staff to build has no legs: a ferrule closes the shaft, and a dock holds it up at home.
LEGS = ("foot_hub", "foot_lid", "foot_legs", "ballast", "service_endcap")
FERRULE = ("ferrule", "tip_ring", "contact_board")
DOCK = ("dock_base", "dock_socket", "dock_contacts", "dock_mat")
LEGLESS = tuple(i for i in ITEMS if i not in LEGS) + FERRULE
# It has two options at once: the carbon tube with its cooling blades, and the open crown. They move different items.
# "built" goes wherever one option goes: ``legless("built")``, ``place(item, None, "built")``.
BUILT = ("spine", "crown")


def fixed(option: str = "") -> tuple[str, ...]:
    """Everything below the pan bearing. The open crown has most of its own items there as well."""
    out, new, _ = OPTIONS[option] if option else ((), (), ())
    if option == "crown":
        new = tuple(i for i in PAN if i not in out + CROWN_PAN) + CROWN_FIXED
    return tuple(i for i in FIXED if i not in out) + new


def legless(option: str = "") -> tuple[str, ...]:
    """The staff without its legs, and with an option fitted. ``built`` is the staff to build."""
    fitted = BUILT if option == "built" else (option,) if option else ()
    out = {i for o in fitted for i in OPTIONS[o][0]}
    return tuple(i for i in LEGLESS if i not in out) + tuple(i for o in fitted for i in OPTIONS[o][1])


def places(item: str, option: str) -> str:
    """Which single option puts this item where it is. None does for most items: they are where they always were."""
    fitted = BUILT if option == "built" else (option,) if option else ()
    return next((o for o in fitted if item in OPTIONS[o][2]), "")


# Overlaps below this are facets of nominally touching round faces, not collisions.
TOUCH_MM3 = 6.0


@lru_cache(maxsize=None)
def program(name: str = "assembly", option: str = "") -> Program:
    return Program(SCAD / f"{name}.scad", {option: 1.0} if option else None)


@lru_cache(maxsize=None)
def dims(option: str = "") -> dict:
    """Every number in params.scad."""
    return program("params", option).values()


@lru_cache(maxsize=256)
def place(item: str, el: float | None = None, option: str = "") -> Solid:
    """One item where it sits in the staff, with the head at pan 0."""
    if option != (single := places(item, option)):
        return place(item, el, single)
    if option:
        return program(option=option).solid(f"at_{item}")
    if item in TILT + CROWN_TILT and el:
        # The mirror turns by half the beam's angle about the tilt axis.
        half, z = math.radians(0.5 * el), dims()["tilt_z"]
        c, s = math.cos(half), math.sin(half)
        return place(item).transform(((c, 0.0, -s, s * z), (0.0, 1.0, 0.0, 0.0), (s, 0.0, c, z - c * z)))
    return program().solid(f"at_{item}", **({"el": 0.0} if item in TILT + CROWN_TILT else {}))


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
