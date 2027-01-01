"""Every screw that holds the staff together, in the order they go in.

A part can fit perfectly and still be impossible to bolt on. Each group of screws
lists where its heads are, which way the driver comes from and what is already
fitted at that moment. ``blocked`` slides a screwdriver, as wide as the screw's
head, along that path and reports anything in the way.
"""

from __future__ import annotations

import math
from collections.abc import Callable
from dataclasses import dataclass
from functools import lru_cache

from . import assembly as asm
from .kernel import Solid, prism
from .parts import values

HEAD_MM = {"M2": 4.0, "M2.5": 4.7, "M3": 6.0, "M4": 8.0, "M5": 10.0}
UP, DOWN, OUT = (0.0, 0.0, 1.0), (0.0, 0.0, -1.0), None  # OUT: straight away from the shaft


@dataclass(frozen=True)
class Screws:
    step: str
    size: str
    kind: str
    into: str
    heads: Callable[[dict], list[tuple]]  # positions in the staff, head at pan 0
    toward: tuple | None  # where the driver is
    fitted: tuple[str, ...]
    reach: float = 160.0  # clear length needed, mm
    times: int = 1  # drawn once, fitted this often

    @property
    def thread(self) -> str:
        return self.size.split(" ")[0]


def around(r: float, angles, z: float) -> list[tuple]:
    return [(r * math.cos(math.radians(a)), r * math.sin(math.radians(a)), z) for a in angles]


HOUSING = ("pan_motor", "pan_housing")
COLLAR = ("camera_core", "camera_ring", "ring_cameras")
STAGE = HOUSING + COLLAR + ("low_bearing", "top_bearing", "spindle", "bearing_cap")
OPTICS = ("head_base", "projector_cradle", "projector", "module_clamps", "video_board")
YOKE = ("yoke_motor_arm", "yoke_bearing_arm", "tilt_motor", "trunnion_pin", "trunnion_bearing", "mirror_carrier",
        "mirror")
SHAFT = ("shaft_tube", "camera_ring", "pan_housing", "foot_hub")


def _camera_boards(d):
    y, z = d["cam_holes"][0] / 2, d["cam_holes"][1] / 2
    return [(d["cam_pcb_r"], s * y, d["ring_z"] + t * z) for s in (-1, 1) for t in (-1, 1)]


def _cradle(d):
    c = values("projector_cradle")
    x, z = c.face + d["mod_thk"] + 3.2, d["deck_z"]
    return [(x, y, z + h) for y in (c.near - c.side / 2, c.far + c.side / 2) for h in (12.5, 43.5)]


def _tilt_motor(d):
    y = values("yoke_motor_arm").inner + values("yoke_motor_arm").arm_t
    r = d["motor_bolt_r0"] + 2.0
    return [(r * math.cos(a), y,
             d["tilt_z"] + r * math.sin(a)) for a in (math.pi / 4 + k * math.pi / 2 for k in range(4))]


SCREWS = (
    Screws("Ring cameras to the camera core", "M2 × 6", "self-tapping", "plastic", _camera_boards, (1.0, 0.0, 0.0),
           ("camera_core", "ring_cameras"), times=4),
    Screws("Pan motor to the pan housing", "M3 × 8", "pan head", "motor",
           lambda d: around(11.0, (45, 135, 225, 315), d["pan_z"]), DOWN, HOUSING),
    Screws("Pan housing and camera core to the camera ring", "M3 × 16", "countersunk", "heat-set insert",
           lambda d: around(d["collar_bolt_r"], (45, 135, 225, 315), d["pan_z"] + d["pan_floor"]), UP,
           (*HOUSING, *COLLAR, "tof_boards")),
    Screws("Pan spindle to the motor's rotor", "M2.5 × 10", "socket head", "motor",
           lambda d: around(11.0, (45, 135, 225, 315), d["pan_z"] + d["pan_floor"] + d["motor_h_enc"] + 5.0), UP,
           (*HOUSING, "low_bearing", "spindle")),
    Screws("Bearing cap", "M2.5 × 8", "self-tapping", "plastic",
           lambda d: around(31.3, range(0, 360, 60), d["top_brg_z"] + 10.0), UP, STAGE),
    Screws("Head base to the spindle", "M3 × 12", "countersunk", "tapped 6061",
           lambda d: around(d["hub_bolt_r"], d["hub_bolt_a"], d["deck_z"]), UP, (*STAGE, "head_base")),
    Screws("Projector cradle to the head base", "M3 × 8", "socket head, washer", "tapped 6061",
           lambda d: [(-22.0, y, d["deck_z"] + 5.0) for y in (-15.5, 15.5, 27.0)], UP,
           ("head_base", "projector_cradle")),
    Screws("Clamp bars over the projector", "M2.5 × 10", "pan head", "tapped 6061", _cradle, (1.0, 0.0, 0.0),
           OPTICS),
    Screws("Filter holder to the cradle", "M2.5 × 20", "socket head", "tapped 6061",
           lambda d: [(-d["mod_pivot_base"] - 2.5, y, d["deck_z"] + d["mod_top"] - 0.52 + 13.4)
                      for y in d["filter_screw_y"]],
           UP, (*OPTICS, "filter_holder", "filter_glass")),
    Screws("Camera bracket to the head base", "M3 × 8", "socket head, washer", "tapped 6061",
           lambda d: [(27.0, y, d["deck_z"] + 5.0) for y in (-31.0, -17.0)], UP,
           (*OPTICS, "filter_holder", "camera_bracket", "beam_camera")),
    Screws("Tilt motor to its yoke arm", "M3 × 6", "pan head", "motor", _tilt_motor, (0.0, 1.0, 0.0),
           ("yoke_motor_arm", "tilt_motor", "mirror_carrier")),
    Screws("Yoke arms to the head base", "M3 × 10", "countersunk", "heat-set insert",
           lambda d: [(x, y, d["head_z"]) for x in (-9.0, 9.0) for y in (51.0, -55.5)], DOWN,
           (*STAGE, *OPTICS, "filter_holder", "camera_bracket", "beam_camera", *YOKE)),
    Screws("Crown shroud to the head base", "M3 × 10", "countersunk", "heat-set insert",
           lambda d: around(d["shell_bolt_r"], d["shell_bolt_a"], d["head_z"]), DOWN,
           (*STAGE, *OPTICS, *YOKE, "crown_shell", "window_glass")),
    Screws("Heat shoe, through the shaft", "M4 × 12", "countersunk", "tapped 6061",
           lambda d: [(d["tube_od"] / 2, 0.0, d["compute_z"] + 13 + h) for h in (12, d["shoe_len"] - 12)], OUT,
           (*SHAFT, "heat_shoe")),
    Screws("Camera ring to the shaft", "M4 × 12", "countersunk", "rivet nut",
           lambda d: around(d["body_r"], (60, 180, 300), d["collar_z"] + 14), OUT, (*SHAFT, "stop_button")),
    Screws("Foot hub to the shaft", "M4 × 10", "countersunk", "rivet nut",
           lambda d: around(d["column_od"] / 2, (60, 180, 300), d["hub_z"] + d["column_h"] - 14), OUT,
           (*SHAFT, "foot_lid", "foot_legs")),
    Screws("Foot lid", "M3 × 10", "countersunk", "heat-set insert",
           lambda d: around(70.0, range(18, 360, 72), d["hub_z"] + d["hub_h"] + d["lid_t"]), UP,
           (*SHAFT, "foot_lid", "foot_legs")),
    Screws("Service cap", "M3 × 10", "self-tapping, countersunk", "plastic",
           lambda d: around(28.2, (30, 150, 270), d["hub_z"]), DOWN, ("foot_hub", "service_endcap", "foot_legs")),
)


# What changes with the finned radiator. Its lower tube is bonded at both ends.
FINNED = ("radiator_collar", "lower_tube", "camera_ring", "pan_housing", "foot_hub")
RADIATOR_SCREWS = (
    Screws("Heat shoe, between two fins", "M4 × 12", "socket head", "tapped 6061",
           lambda d: [(0.5 * d["fin_root"] - 0.4, 0.0, d["compute_z"] + 13 + h) for h in (12, d["shoe_len"] - 12)],
           OUT, (*FINNED, "heat_shoe")),
    Screws("Camera ring to the radiator", "M4 × 12", "countersunk", "tapped 6061",
           lambda d: around(d["body_r"], (60, 180, 300), d["collar_z"] + 14), OUT, FINNED),
)

# The thermal spine keeps the ordinary screws, at the shoe's new height and through carbon.
SPINE_SCREWS = (
    Screws("Spine shoe, through the carbon", "M4 × 12", "countersunk", "tapped 6061",
           lambda d: [(d["tube_od"] / 2, 0.0, d["compute_z"] + 13 + h) for h in (12, d["shoe_len"] - 12)], OUT,
           ("spine_tube", "spine_shoe", "spine_blades")),
)

# Instead of the foot hub, lid and service cap.
LEGLESS_SCREWS = (
    Screws("Ferrule to the shaft", "M3 × 8", "countersunk", "tapped 6061",
           lambda d: around(d["tube_od"] / 2, (60, 180, 300), d["ferrule_screw_z"]), OUT,
           ("shaft_tube", "ferrule", "tip_ring")),
    Screws("Dock socket to the base, from below", "M5 × 20", "countersunk", "tapped 6061",
           lambda d: around(d["dock_bolt_r"], (45, 135, 225, 315), -d["dock_t"]), DOWN,
           ("dock_base", "dock_socket", "dock_contacts", "dock_mat")),
)

# The open crown instead of the turning head. One fin stands for all four: the one at ``oc_fin_a``.
BESIDE = (-math.sqrt(0.5), math.sqrt(0.5), 0.0)  # away from that fin's cable side
NECK = ("crown_neck", "camera_core", "camera_ring", "ring_cameras", "tof_boards")
ENGINE = ("crown_cradle", "projector", "module_clamps", "video_board")
HUB = ("crown_hub", "pan_motor", "top_bearing")


def _by_fin(d, x, y, z):
    c, s = (f(math.radians(d["oc_fin_a"])) for f in (math.cos, math.sin))
    return x * c - y * s, x * s + y * c, z


def _yoke_motor(d):
    y, r = values("crown_yoke").inner + values("crown_yoke").arm_t, d["motor_bolt_r0"] + 2.0
    return [(px, y, d["tilt_z"] + pz) for px, pz, _ in around(r, (45, 135, 225, 315), 0.0)]


def _vent(d, k):
    """Heads of one vent's two screws: the front one's (0) or the rear one's (1)."""
    (y, z), side = d["oc_vent_screw"], 1 - 2 * k
    return [(side * values("crown_neck").vent_head, side * s * y, d["pan_z"] + d["oc_vent_z"][k] + s * z)
            for s in (-1, 1)]


def _crown_board(d):
    (x, y), z = d["oc_board_at"], d["oc_floor"] + d["oc_floor_t"] + d["oc_boss"] + d["oc_board"][2]
    return [(x + s * 15.5, y + s * 9.5, d["tilt_z"] + z) for s in (-1, 1)]


CROWN_SCREWS = (
    Screws("Crown neck and camera core to the camera ring", "M3 × 16", "countersunk", "heat-set insert",
           lambda d: around(d["collar_bolt_r"], (45, 135, 225, 315), d["pan_z"] + d["pan_floor"]), UP, NECK),
    Screws("Fan to the front vent, blowing away from it", "M2.5 × 16", "self-tapping, pan head", "plastic",
           lambda d: [(d["oc_vent_x"] - d["oc_fan"][0] - 1.5, y, d["pan_z"] + d["oc_vent_z"][0] + z)
                      for y, z in ((-12.0, 12.0), (12.0, 12.0), (-12.0, -12.0))], (-1.0, 0.0, 0.0),
           ("crown_fan",), reach=40.0),
    Screws("Rear vent to the neck, from outside", "M2.5 × 8", "self-tapping, countersunk", "plastic",
           lambda d: _vent(d, 1), (-1.0, 0.0, 0.0), (*NECK, "crown_vents")),
    Screws("Clamp bars over the projector", "M2.5 × 10", "pan head", "tapped 6061", _cradle, (1.0, 0.0, 0.0), ENGINE),
    Screws("Head board's brackets to the cradle, from below", "M3 × 6", "pan head", "tapped 6061",
           lambda d: [(-17.0, y, d["deck_z"] - d["base_t"] - 1.0) for y in (-13.5, 13.5)], DOWN, ENGINE),
    Screws("Cradle to the neck's ledge", "M3 × 10", "countersunk", "tapped 6061",
           lambda d: around(34.0, (20, 160, 200, 340), d["deck_z"]), UP,
           (*NECK, *ENGINE)),
    Screws("Front vent and fan to the neck, from outside", "M2.5 × 8", "self-tapping, countersunk", "plastic",
           lambda d: _vent(d, 0), (1.0, 0.0, 0.0), (*NECK, *ENGINE, "crown_vents", "crown_fan")),
    Screws("Camera shelf to the cradle", "M3 × 8", "socket head", "tapped 6061",
           lambda d: [(d["oc_shelf_screw"][0], y, d["deck_z"] + 5.0) for y in d["oc_shelf_screw"][1:]], UP,
           (*NECK, *ENGINE, "crown_vents", "crown_fan", "crown_shelf", "beam_camera")),
    Screws("Lid to the neck", "M2.5 × 8", "self-tapping, countersunk", "plastic",
           lambda d: around(d["oc_neck_od"] / 2, (0, 90, 180, 270), d["tilt_z"] + d["oc_rim"] - 4.0), OUT,
           (*NECK, *ENGINE, "crown_lid")),
    Screws("Fins to the neck, through both ears", "M3 × 16", "pan head", "tapped 6061",
           lambda d: [_by_fin(d, d["oc_neck_od"] / 2 + 5.5, 7.05, d["oc_foot_z"] + z) for z in (12, 28)], BESIDE,
           ("crown_neck", "crown_fins", "crown_cable_fin", "crown_lid"), times=4),
    Screws("Fins to the tall ears, under the cable", "M3 × 8", "countersunk", "tapped 6061",
           lambda d: [_by_fin(d, d["oc_neck_od"] / 2 + 5.5, 1.0, d["oc_foot_z"] + 47)], BESIDE,
           ("crown_neck", "crown_fins", "crown_cable_fin", "crown_lid"), times=4),
    Screws("Pan motor to the hub", "M3 × 8", "pan head", "motor",
           lambda d: around(11.0, (45, 135, 225, 315), d["tilt_z"] + d["oc_floor"] + d["oc_floor_t"]), UP, HUB),
    Screws("Crown board to the hub's two posts", "M2 × 6", "self-tapping", "plastic", _crown_board, UP,
           (*HUB, "crown_drives")),
    Screws("Yoke to the pan motor's rotor", "M2.5 × 8", "socket head", "motor",
           lambda d: around(11.0, (0, 90, 180, 270), d["tilt_z"] + d["oc_rotor"] - 4.0), DOWN, (*HUB, "crown_yoke")),
    Screws("Tilt motor to the yoke", "M3 × 6", "pan head", "motor", _yoke_motor, (0.0, 1.0, 0.0),
           ("crown_yoke", "tilt_motor", "crown_tray", "crown_hub")),
    Screws("Fins to the hub, through its wall", "M3 × 8", "countersunk", "heat-set insert",
           lambda d: [_by_fin(d, (d["oc_fin_in"] + d["oc_across"] / 2) / 2, 1.0, d["tilt_z"] + d["oc_floor"] + 11)],
           BESIDE, (*HUB, "crown_fins", "crown_cable_fin", "crown_neck"), times=4),
    Screws("Deck to the hub", "M3 × 8", "countersunk", "heat-set insert",
           lambda d: around(68.5, (0, 90, 180, 270), d["oc_deck_z"] + d["oc_deck_t"]), UP,
           (*HUB, "crown_fins", "crown_cable_fin", "crown_deck")),
    Screws("Camera posts to the deck", "M3 × 6", "pan head, washer", "tapped 6061",
           lambda d: [(s * (d["oc_post_x"] - 8.0), y, d["oc_deck_z"] + d["oc_deck_t"] + 3.0) for s in (1, -1)
                      for y in (-10.0, 10.0)], UP, ("crown_deck", "crown_posts", "deck_cameras")),
)


@lru_cache(maxsize=None)
def _disc(d: float) -> tuple:
    return tuple((0.5 * d * math.cos(2 * math.pi * k / 16),
                  0.5 * d * math.sin(2 * math.pi * k / 16)) for k in range(16))


def driver(at: tuple, toward: tuple | None, d: float, length: float) -> Solid:
    """A rod of diameter ``d`` standing on the screw's head."""
    if toward is None:
        n = math.hypot(at[0], at[1])
        toward = (at[0] / n, at[1] / n, 0.0)
    w = toward
    u = (0.0, 0.0, 1.0) if abs(w[2]) < 0.9 else (1.0, 0.0, 0.0)
    v = (w[1] * u[2] - w[2] * u[1], w[2] * u[0] - w[0] * u[2], w[0] * u[1] - w[1] * u[0])
    # Columns v, u' and w make a right-handed frame when u' = w x v.
    u = (w[1] * v[2] - w[2] * v[1], w[2] * v[0] - w[0] * v[2], w[0] * v[1] - w[1] * v[0])
    rod = prism(_disc(d), 0.3, length)
    return rod.transform(tuple((v[i], u[i], w[i], at[i]) for i in range(3)))


def blocked(screws: Screws) -> dict[str, float]:
    """Parts in the driver's way, with the shared volume in mm3."""
    found: dict[str, float] = {}
    option = next((o for o, group in (("radiator", RADIATOR_SCREWS), ("spine", SPINE_SCREWS), ("crown", CROWN_SCREWS))
                   if screws in group), "")
    # A socket head is narrower than a countersunk one, and its key narrower still.
    wide = 7.0 if screws.kind == "socket head" and screws.thread == "M4" else HEAD_MM[screws.thread]
    for at in screws.heads(asm.dims(option)):
        rod = driver(at, screws.toward, wide, screws.reach)
        for item in screws.fitted:
            shared = asm.overlap(rod, asm.place(item, None, option))
            if shared > 0.5:
                found[item] = found.get(item, 0.0) + round(shared, 1)
    return found


def count(screws: Screws, d: dict) -> int:
    """Pieces of one step."""
    return len(screws.heads(d)) * screws.times


def table(screws: tuple[Screws, ...] = SCREWS, first: int = 1) -> str:
    """The fastener list, in assembly order."""
    rows = ["| Step | Joint | Screw | Qty | Into |", "|---:|---|---|---:|---|"]
    d = asm.dims()
    for n, s in enumerate(screws, first):
        rows.append(f"| {n} | {s.step} | {s.size} {s.kind} | {count(s, d)} | {s.into} |")
    return "\n".join(rows)
