"""Shaded renders and the general arrangement sheet of the whole staff."""

from __future__ import annotations

from concurrent.futures import Executor
from pathlib import Path

from sim.figures import png_bytes
from sim.versions import SHEETS

from . import assembly as asm
from .drawings import DIM, EDGE, FAINT, HEIGHT, INK, WIDTH, Paper, hatch, number
from .kernel import Mesh, box
from .views import VIEWS, View, linear, looking, section_loops, shade, visible_lines

LIGHT, DARK, METAL, STEEL, BOARD = "#d6d7d9", "#3a3d42", "#adb0b4", "#7a7d82", "#2f6b45"
COLOURS = {
    LIGHT: "crown_shell pan_housing camera_ring shaft_tube",
    METAL: "head_base spindle projector_cradle trunnion_pin heat_shoe ferrule spine_shoe",
    DARK: "module_clamps filter_holder camera_bracket yoke_motor_arm yoke_bearing_arm mirror_carrier camera_core "
          "bearing_cap compute_sled safety_sled battery_sleds foot_hub foot_lid service_endcap "
          "foot_legs dock_base dock_socket",
    STEEL: "low_bearing top_bearing pan_motor ballast relay trunnion_bearing tilt_motor key_switch",
    BOARD: "video_board tof_boards camera_board processor accelerator head_electronics ring_electronics "
           "ribbon_couplers supply_and_fan interlock_board protection_board",
    "#1b1e22": "ring_cameras beam_camera window_glass tip_ring dock_contacts dock_mat photodiodes filter_eye "
               "reed_switches",
    "#a5702f": "work_loom main_fuse battery_wires", "#7a4fb0": "safety_loom",
    "#b8913a": "contact_board",
    "#5c6670": "projector", "#dfe9f2": "mirror", "#54506b": "filter_glass", "#3f7fbf": "cells",
    "#b3261e": "stop_button",
    "#5d6168": "radiator_collar", "#3f4248": "lower_tube",
    # the open crown, the head that gets built
    "#585c63": "crown_neck crown_cradle", "#4a4e55": "crown_hub crown_deck crown_posts crown_yoke crown_tray",
    "#52565d": "crown_fins crown_cable_fin", "#25282c": "crown_lid crown_shelf crown_vents crown_fan crown_films "
                                                         "deck_cameras",
    "#e6edf3": "crown_mirror", "#2f6b46": "crown_drives crown_board crown_electronics",
    "#2b2e33": "spine_tube", "#585b62": "spine_blades spine_collars switch_saddles", "#b5713a": "heat_pipes",
}
COLOUR = {item: linear(c) for c, items in COLOURS.items() for item in items.split()}

MACHINED = {"head_base", "spindle", "projector_cradle", "trunnion_pin", "heat_shoe", "shaft_tube", "foot_legs",
            "ballast", "radiator_collar", "ferrule", "dock_base", "dock_socket", "spine_collars", "spine_blades",
            "spine_shoe", "switch_saddles"}
PRINTED = {"crown_shell", "pan_housing", "camera_ring", "module_clamps", "filter_holder", "camera_bracket",
           "yoke_motor_arm", "yoke_bearing_arm", "mirror_carrier", "camera_core", "bearing_cap", "compute_sled",
           "safety_sled", "battery_sleds", "foot_hub", "foot_lid", "service_endcap"}


def piece(job) -> Mesh | None:
    """Mesh of one item, trimmed to a box ``(lo, hi)`` if one is given."""
    item, trim, option = job
    body = asm.place(item, None, option)
    if trim:
        lo, hi = trim
        if any(body.hi[i] <= lo[i] or body.lo[i] >= hi[i] for i in range(3)):
            return None
        if any(body.lo[i] < lo[i] or body.hi[i] > hi[i] for i in range(3)):
            body = body & box(lo, hi)
    return body.mesh() if body else None


def heights(z0: float, z1: float):
    return (-400.0, -400.0, z0), (400.0, 400.0, z1)


HEAD = heights(1296.0, 1760.0)
CROWN_HEAD = heights(1296.0, 1800.0)
CROWNED = asm.legless("built")  # the staff to build: the open crown, the carbon tube with its blades, no legs
FINS_OFF = tuple(i for i in CROWNED if i not in ("crown_fins", "crown_cable_fin", "crown_films"))
BACK_HALF = (-400.0, 0.0, 1296.0), (400.0, 400.0, 1760.0)
FOOT = heights(-10.0, 420.0)
INSIDE = ("battery_sleds", "cells", "safety_sled", "relay", "interlock_board", "protection_board", "main_fuse")
COMPUTE = ("compute_sled", "processor", "accelerator", "heat_shoe", "supply_and_fan", "safety_loom", "work_loom")
OPEN = tuple(i for i in asm.ITEMS if i not in ("crown_shell", "window_glass"))

FINNED = asm.TILT + asm.PAN + asm.fixed("radiator")
COLLAR = heights(985.0, 1480.0)
HOME, TIP = heights(-30.0, 330.0), heights(-10.0, 150.0)

# name -> panels side by side: (items, trim, view, mm per pixel, option fitted)
RENDERS = {
    "overview": [(CROWNED, None, "iso", 1.45, "built"), (CROWNED, CROWN_HEAD, "iso", 0.40, "built"),
                 (FINS_OFF, CROWN_HEAD, "iso", 0.40, "built")],
    "shaft_inside": [(INSIDE, None, "lying", 0.42, ""), (COMPUTE, None, "lying", 0.42, "")],
    "foot": [(asm.ITEMS, FOOT, "iso", 0.62, ""), (asm.ITEMS, FOOT, "iso_low", 0.62, "")],
    "radiator": [(FINNED, None, "iso", 1.45, "radiator"), (FINNED, COLLAR, "iso", 0.42, "radiator")],
    "legless": [(CROWNED + asm.DOCK, None, "iso", 1.45, "built"),
                (CROWNED + asm.DOCK, HOME, "iso", 0.62, "built"),
                (CROWNED, TIP, "iso_low", 0.30, "built")],
}
# Staff on its side, foot to the left, seen from the front and a little above.
EXTRA_VIEWS = {"lying": looking((0.8, -0.55, 0.0), up=(0.55, 0.8, 0.0))}


def _lying() -> View:
    n = looking((0.85, 0.5, 0.0)).toward
    right = (0.0, 0.0, 1.0)
    up = (n[1] * right[2] - n[2] * right[1], n[2] * right[0] - n[0] * right[2], n[0] * right[1] - n[1] * right[0])
    return View(right, up)


EXTRA_VIEWS["lying"] = _lying()


def _panel(args):
    meshes, view, pixel = args
    look = EXTRA_VIEWS.get(view) or VIEWS[view]
    parts = [(m, COLOUR[i], 0.3 if i == "window_glass" else 1.0) for i, m in meshes]
    return shade(parts, look, pixel, margin=6 * pixel)


def beside(panels, gap: int = 40):
    """Join pictures left to right on white, centred on the tallest."""
    tall = max(h for _, h, _ in panels)
    rows = [[] for _ in range(tall)]
    white = (1.0, 1.0, 1.0)
    for n, (w, h, px) in enumerate(panels):
        top = (tall - h) // 2
        for y, row in enumerate(rows):
            if n:
                row += [white] * gap
            row += px[(y - top) * w:(y - top + 1) * w] if top <= y < top + h else [white] * w
    return len(rows[0]), tall, [p for row in rows for p in row]


def render_all(pool: Executor, out: Path) -> list[str]:
    jobs = {}
    for panels in RENDERS.values():
        for items, trim, _, _, option in panels:
            for i in items:
                jobs.setdefault((i, trim, option), None)
    keys = list(jobs)
    for key, mesh in zip(keys, pool.map(piece, keys)):
        jobs[key] = mesh
    tasks, owner = [], []
    for name, panels in RENDERS.items():
        for items, trim, view, pixel, option in panels:
            meshes = [(i, jobs[i, trim, option]) for i in items]
            tasks.append(([(i, m) for i, m in meshes if m], view, pixel))
            owner.append(name)
    done = {}
    for name, picture in zip(owner, pool.map(_panel, tasks)):
        done.setdefault(name, []).append(picture)
    out.mkdir(parents=True, exist_ok=True)
    for name, panels in done.items():
        (out / f"{name}.png").write_bytes(png_bytes(*beside(panels)))
    return sorted(done)


# --- general arrangement ----------------------------------------------------------------

# number, name, point on the section (x, z)
CALLS = [
    ("Head shroud", (-68, 1700)), ("Window, anti-reflection glass", (50, 1716)),
    ("Tilt mirror, 75 mm", (30, 1683)),
    ("Mirror carrier", (-21.5, 1635)), ("Tilt motor, GM3506", (13, 1665)),
    ("OD 0.5 filter in its holder", (12.6, 1606)), ("Projector, HD309U2", (3, 1570)),
    ("Projector cradle, also the heat path", (-9, 1590)), ("Head base", (35, 1543.5)),
    ("Pan bearings, 6809 and 6808", (25.5, 1532.5)), ("Pan spindle", (18, 1500)),
    ("Pan motor, GM3506 with encoder", (12, 1455)),
    ("Time-of-flight sensors, 8", (31, 1452)), ("Ring cameras, 4", (30, 1420)), ("Camera core", (-11.7, 1424)),
    ("Four-camera board", (0, 1370)), ("Camera ring", (36, 1350)), ("Shaft tube", (24.6, 1300)),
]


def arrangement(pool: Executor) -> str:
    """One sheet: the whole staff at 1:10 and a section through the head at 1:2."""
    p = asm.dims()
    paper = Paper("Technostaff: general arrangement",
                  "Whole staff at 1:10 with heights, and a section through the head at 1:2 with its parts named")
    paper.rect(EDGE, EDGE, WIDTH - 2 * EDGE, HEIGHT - 2 * EDGE, width=0.5)

    whole = [m for m in pool.map(piece, [(i, None, "") for i in asm.LEGLESS if i not in INSIDE + COMPUTE]) if m]
    cut = [(i, m) for i, m in zip(asm.ITEMS, pool.map(piece, [(i, BACK_HALF, "") for i in asm.ITEMS])) if m]

    # Whole staff, seen from the beam side so the window shows.
    ox, floor = 92.0, HEIGHT - EDGE - 34.0
    lines = visible_lines(whole, VIEWS["right"], 0.8)
    paper.path([[(ox + 0.1 * x, floor - 0.1 * y) for x, y in line] for line in lines], width=0.22)
    paper.path([[(ox - 36, floor), (ox + 36, floor)]], stroke=FAINT, width=0.2)
    top = p["head_z"] + p["head_h"]
    marks = [(top, "top"), (p["tilt_z"], "beam axis"), (p["pan_z"], "pan stage"), (p["ring_z"], "ring cameras"),
             (p["collar_z"], "collar"), (p["compute_z"] + p["compute_len"], "compute bay, top"),
             (p["stop_z"], "emergency stop, at the back"), (p["compute_z"], "compute bay"),
             (p["key_z"], "arming key, at the back"),
             (p["safety_z"] + p["safety_len"], "safety switch, top"), (p["safety_z"], "safety switch"),
             (p["battery_z"], "battery")]
    last = -10.0
    for z, name in sorted(marks, reverse=True):
        y = floor - 0.1 * z
        at = max(y, last + 4.0)
        last = at
        paper.path([[(ox - 9, y), (ox - 18, y), (ox - 22, at), (ox - 24, at)]], stroke=DIM, width=0.13)
        paper.text(ox - 25, at + 1.0, f"{name}  {number(z)}" if name else number(z), size=2.8, fill=DIM,
                   anchor="end")
    paper.text(ox, floor + 7.5, f"shaft and ferrule Ø{number(p['tube_od'])}", size=2.8, fill=DIM)
    paper.text(ox, floor + 13, "From the beam side, 1:10", fill=FAINT)

    # Section through the head.
    sx, base = 208.0, 252.0
    scale = 0.5
    low = HEAD[0][2]

    def put(x, z):
        return sx + scale * x, base - scale * (z - low)

    for item, mesh in cut:
        loops = [[put(q[0], q[2]) for q in loop] for loop in section_loops(mesh, 1, 0.0)]
        if loops:
            fill = "#dce5ef" if item in MACHINED else "#ececec" if item in PRINTED else "#f6e6d2"
            paper.path(loops, stroke="none", fill=fill, close=True, width=0)
            if item in MACHINED:
                paper.path(hatch(loops, 1.5), stroke="#b9c7d6", width=0.13)
    lines = visible_lines([m for _, m in cut], VIEWS["front"], 0.35)
    paper.path([[put(*q) for q in line] for line in lines], width=0.22)
    paper.text(sx, base + 7, "Section through the head at y = 0, 1:2", fill=FAINT)
    # The beam, straight out.
    beam = [put(0, p["tilt_z"] - p["pivot_drop"]), put(0, p["tilt_z"]), put(105, p["tilt_z"])]
    paper.path([beam], stroke="#c22f2f", width=0.35, dash="2 1")
    paper.arrow(*beam[-1], 1, 0)

    x_text = 292.0
    slots = [24.0 + 11.6 * k for k in range(len(CALLS))]
    for (name, (x, z)), y in zip(CALLS, slots):
        px, py = put(x, z)
        paper.path([[(px, py), (x_text - 6, y), (x_text - 2, y)]], stroke=DIM, width=0.13)
        paper.path([[(px - 0.5, py), (px + 0.5, py)]], stroke=DIM, width=0.9)
        paper.text(x_text, y + 1.1, name, anchor="start")

    y = HEIGHT - EDGE - 40.0
    paper.path([[(x_text - 6, y), (WIDTH - EDGE, y)]], width=0.3)
    paper.path([[(x_text - 6, y), (x_text - 6, HEIGHT - EDGE)]], width=0.3)
    paper.text(x_text, y + 9.5, "General arrangement", size=6, anchor="start", weight="bold", halo=False)
    paper.text(x_text, y + 15.5, f"Technostaff {' · '.join(SHEETS['assembly'])}", size=3.4, anchor="start",
               weight="bold", halo=False)
    for k, (fill, name) in enumerate((("#dce5ef", "machined or cut"), ("#ececec", "3D printed"), ("#f6e6d2",
                                                                                                  "bought"))):
        paper.rect(x_text + 38 * k, y + 21, 5, 4, fill=fill, stroke=INK, width=0.15)
        paper.text(x_text + 38 * k + 7, y + 24.2, name, size=2.8, anchor="start", halo=False)
    paper.text(x_text, y + 33, "Millimetres. Scales are for A3.", size=2.8, fill=FAINT, anchor="start", halo=False)
    return paper.svg()


# --- thermal spine -----------------------------------------------------------------------------------

SPINE_CUT = ("spine_tube", "spine_collars", "spine_blades", "heat_pipes", "spine_shoe")
SPINE_FILL = {"spine_tube": "#4a4e55", "spine_collars": "#dce5ef", "spine_blades": "#b9cbe0",
              "heat_pipes": "#e2a878", "spine_shoe": "#dce5ef", "compute_sled": "#ececec", "processor": "#cfe3d4",
              "accelerator": "#cfe3d4", "key_switch": "#f6e6d2", "switch_saddles": "#ececec"}
SPINE_BOX = heights(470.0, 1130.0)


def _slice(job):
    """The outlines of one item where a plane cuts it."""
    item, axis, at = job
    body = asm.place(item, None, "spine")
    if not body.lo[axis] < at < body.hi[axis]:
        return item, []
    lo, hi = SPINE_BOX
    beyond = body & box(tuple(at if n == axis else v for n, v in enumerate(lo)), hi)
    return item, section_loops(beyond.mesh(), axis, at)


def spine_sheet(pool: Executor) -> str:
    """One sheet: the slotted shaft, a cut along two blades, a cut across, and one slot close up."""
    p = asm.dims("spine")
    paper = Paper("Technostaff: thermal spine",
                  "The slotted carbon shaft from outside and in section at 1:3, a cross-section at 3:2 and one "
                  "blade where it passes the carbon at 6:1, with sizes in millimetres")
    paper.rect(EDGE, EDGE, WIDTH - 2 * EDGE, HEIGHT - 2 * EDGE, width=0.5)
    low, high = p["sp_z"]
    over, long, collar = p["sp_over"], p["sp_len"], p["sp_len"] + 2 * p["sp_over"]

    # From outside, and cut along y = 0, one beside the other at the same scale.
    k, floor = 1 / 3, 254.0
    shown = [m for m in pool.map(piece, [(i, SPINE_BOX, "spine") for i in SPINE_CUT]) if m]

    def up(x0):
        return lambda x, z: (x0 + k * x, floor - k * (z - SPINE_BOX[0][2]))

    out = up(66.0)
    paper.path([[out(*q) for q in line] for line in visible_lines(shown, VIEWS["right"], 0.5)], width=0.22)
    paper.text(66.0, floor + 9, "From the beam side, 1:3", fill=FAINT)
    cut = up(140.0)
    items = (*SPINE_CUT, "compute_sled", "processor", "accelerator", "key_switch", "switch_saddles")
    for item, loops in pool.map(_slice, [(i, 1, 0.0) for i in items]):
        paper.path([[cut(q[0], q[2]) for q in loop] for loop in loops], fill=SPINE_FILL[item], close=True,
                   width=0.13)
    # The pipes lie off this plane: show where they run.
    for x in (p["sp_pipe_r"] * 0.9239 - 3, p["sp_pipe_r"] * 0.9239 + 3):
        paper.path([[cut(x, p["sp_compute_z"] + 14), cut(x, p["sp_compute_z"] + 14 + p["sp_pipe_len"])]],
                   stroke="#b5713a", width=0.25, dash="2 1")
    paper.text(140.0, floor + 9, "Section at y = 0, 1:3. Pipes dashed", fill=FAINT)

    def level(x0, x1, z, words, at=None, side="end"):
        y = floor - k * (z - SPINE_BOX[0][2])
        at = y if at is None else at
        paper.path([[(x0, y), (x0 + 0.5 * (x1 - x0), y), (x1, at)]], stroke=DIM, width=0.13)
        paper.text(x1 + (-1 if side == "end" else 1), at + 1.0, words, size=2.8, fill=DIM, anchor=side)

    def span(x, z0, z1, words):
        a, b = (floor - k * (z - SPINE_BOX[0][2]) for z in (z0, z1))
        paper.path([[(x, a), (x, b)]], stroke=DIM, width=0.18)
        paper.arrow(x, a, 0, 1)
        paper.arrow(x, b, 0, -1)
        paper.text(x - 1.2, 0.5 * (a + b), words, size=2.8, fill=DIM, turn=-90)

    for z, words in ((low, f"lower collar {number(low)}"), (low + over, f"blades {number(low + over)}"),
                     (low + over + long, number(low + over + long)), (low + collar, number(low + collar)),
                     (p["sp_key_z"], f"arming key {number(p['sp_key_z'])}"),
                     (high + over, f"blades {number(high + over)}"),
                     (high + over + long, number(high + over + long)),
                     (high + collar, f"upper collar {number(high + collar)}")):
        level(54.0, 46.0, z, words, at={low + collar: floor - k * (low + collar - 470) + 0.6,
                                        p["sp_key_z"]: floor - k * (p["sp_key_z"] - 470) - 0.4,
                                        }.get(z))
    span(88.0, low + over, low + over + long, f"blade {number(long)}")
    span(88.0, high + over, high + over + long, f"blade {number(long)}")
    shoe = p["sp_compute_z"] + 13
    computer, pipe = p["sp_compute_z"], p["sp_compute_z"] + 14 + p["sp_pipe_len"]
    for z, words in ((pipe, f"pipes to {number(pipe)}"),
                     (high + 0.5 * collar, "collar, glued in"), (p["sp_key_z"], "arming key"),
                     (low + 0.5 * collar, "blade, through the carbon"),
                     (computer + p["compute_len"], f"computer to {number(computer + p['compute_len'])}"),
                     (shoe + 0.5 * p["shoe_len"], "heat shoe, pipes soldered in"),
                     (computer, f"computer from {number(computer)}")):
        level(154.0, 164.0, z, words, side="start")

    # Across, through the lower row of blades, at 3:2.
    cx, cy, s = 280.0, 80.0, 1.5
    middle = low + over + 0.5 * long
    for item, loops in pool.map(_slice, [(i, 2, middle) for i in (*SPINE_CUT,)]):
        flat = [[(cx + s * q[0], cy - s * q[1]) for q in loop] for loop in loops]
        paper.path(flat, fill=SPINE_FILL[item], close=True, width=0.2)
    r_tip, r_out = 0.5 * p["sp_od"], 0.5 * p["tube_od"]
    calls = (((p["sp_pipe_r"] * 0.9239, p["sp_pipe_r"] * 0.3827), -46, f"2 heat pipes, Ø{number(p['sp_pipe_d'])}"),
             ((r_tip - 4, 0.4), -22, f"8 blades, {number(p['sp_t'])} thick"),
             ((r_out * 0.94 - 0.6, -r_out * 0.34), 16, f"carbon, Ø{number(p['tube_od'])}"),
             ((14.9, -14.9), 42, "collar"))
    for (x, y), high_, words in calls:
        a, b = (cx + s * x, cy - s * y), (348.0, cy + high_)
        paper.path([[a, b, (b[0] + 2, b[1])]], stroke=DIM, width=0.18)
        paper.path([[(a[0] - 0.5, a[1]), (a[0] + 0.5, a[1])]], stroke=DIM, width=0.9)
        paper.text(b[0] + 3, b[1] + 1.05, words, fill=DIM, anchor="start")
    y = cy + s * r_tip + 7
    for x in (-r_tip, r_tip):
        paper.path([[(cx + s * x, cy + 3), (cx + s * x, y + 1.2)]], stroke=DIM, width=0.13)
    paper.path([[(cx - s * r_tip, y), (cx + s * r_tip, y)]], stroke=DIM, width=0.18)
    paper.arrow(cx - s * r_tip, y, -1, 0)
    paper.arrow(cx + s * r_tip, y, 1, 0)
    paper.text(cx, y - 1.0, f"Ø{number(p['sp_od'])} over the tips", fill=DIM)
    paper.text(cx, y + 7, f"Across the lower row, at {number(middle)}, 3:2", fill=FAINT)

    _slot_detail(paper, p, 262.0, 228.0, 6.0)

    x_text, top = 292.0, HEIGHT - EDGE - 40.0
    paper.path([[(x_text - 6, top), (WIDTH - EDGE, top)]], width=0.3)
    paper.path([[(x_text - 6, top), (x_text - 6, HEIGHT - EDGE)]], width=0.3)
    paper.text(x_text, top + 9.5, "Thermal spine", size=6, anchor="start", weight="bold", halo=False)
    paper.text(x_text, top + 15.5, f"Technostaff {' · '.join(SHEETS['thermal_spine'])}", size=3.4, anchor="start",
               weight="bold", halo=False)
    for n, (fill, name) in enumerate((("#4a4e55", "carbon"), ("#dce5ef", "aluminium"), ("#e2a878", "copper"))):
        paper.rect(x_text + 38 * n, top + 21, 5, 4, fill=fill, stroke=INK, width=0.15)
        paper.text(x_text + 38 * n + 7, top + 24.2, name, size=2.8, anchor="start", halo=False)
    paper.text(x_text, top + 33, "Millimetres. Heights are above the floor. Scales are for A3.", size=2.8,
               fill=FAINT, anchor="start", halo=False)
    return paper.svg()


def _slot_detail(paper: Paper, p: dict, ox: float, oy: float, k: float) -> None:
    """One blade where it passes the carbon: every layer that keeps carbon off aluminium."""
    ring, bore, skin = 0.5 * p["carbon_id"] - p["sp_fit"], 0.5 * p["carbon_id"], 0.5 * p["tube_od"]
    seat, rib = ring - p["sp_seat"], ring - p["sp_seat"] - p["sp_rib"]
    foot, slot, groove = seat + 0.1, 0.5 * p["sp_slot"], 0.5 * p["sp_t"] + p["sp_glue"]
    half, side, tip = 0.5 * p["sp_t"], 0.5 * p["sp_rib_w"], skin + 4.0

    def at(r, y):
        return ox + k * y, oy - k * (r - rib)

    def block(points, fill, close=True):
        paper.path([[at(*q) for q in points]], fill=fill, close=close, width=0.2)

    glue, soft = "#f3d27a", "#b9dcc0"
    wide = 6.2
    block([(ring - p["sp_wall"], -wide), (ring - p["sp_wall"], -side), (rib, -side), (rib, side),
           (ring - p["sp_wall"], side), (ring - p["sp_wall"], wide), (ring, wide), (ring, groove), (seat, groove),
           (seat, -groove), (ring, -groove), (ring, -wide)], "#dce5ef")
    for s in (-1, 1):
        block([(ring, s * wide), (bore, s * wide), (bore, s * slot), (ring, s * slot)], glue)
        block([(bore, s * wide), (skin, s * wide), (skin, s * slot), (bore, s * slot)], "#4a4e55")
        block([(bore, s * slot), (skin, s * slot), (skin, s * half), (bore, s * half)], soft)
        block([(foot, s * groove), (bore, s * groove), (bore, s * half), (foot, s * half)], glue)
    block([(seat, groove), (seat, -groove), (foot, -groove), (foot, groove)], glue)
    block([(foot, -half), (tip, -half), (tip, half), (foot, half)], "#b9cbe0")
    paper.path([[at(tip, -half - 0.4), at(tip + 0.5, 0.1), at(tip - 0.5, 0.3), at(tip, half + 0.4)]], width=0.2)
    right = at(0, wide)[0] + 6
    for (r, y), high, words in (
            ((skin + 2.2, half), 8.6, f"blade, {number(p['sp_t'])}, hard anodised"),
            ((0.5 * (bore + skin), slot - 0.1), 6.9, f"silicone, {number(slot - half)} each side"),
            ((0.5 * (bore + skin), 4.4), 5.2, f"carbon, {number(skin - bore)}, slot {number(2 * slot)}"),
            ((0.5 * (ring + bore), 5.3), 3.5, f"epoxy with glass beads, {number(bore - ring)}"),
            ((seat + 0.9, groove - 0.05), 1.8, f"epoxy, {number(p['sp_glue'])} each side"),
            ((rib + 0.4, 1.8), 0.1, f"collar, rib {number(p['sp_rib'])} under the foot")):
        a, b = at(r, y), (right, oy - k * high + 2)
        paper.path([[a, b, (b[0] + 2, b[1])]], stroke=DIM, width=0.18)
        paper.path([[(a[0] - 0.4, a[1]), (a[0] + 0.4, a[1])]], stroke=DIM, width=0.8)
        paper.text(b[0] + 3, b[1] + 1.05, words, size=2.8, fill=DIM, anchor="start")
    paper.text(ox, oy + 8, f"One blade where it passes the carbon, {number(k)}:1", fill=FAINT)
