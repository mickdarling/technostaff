"""Shaded renders and the general arrangement sheet of the whole staff."""

from __future__ import annotations

from concurrent.futures import Executor
from pathlib import Path

from sim.figures import png_bytes

from . import assembly as asm
from .drawings import DIM, EDGE, FAINT, HEIGHT, INK, WIDTH, Paper, hatch, number
from .kernel import Mesh, box
from .views import VIEWS, View, linear, looking, section_loops, shade, visible_lines

LIGHT, DARK, METAL, STEEL, BOARD = "#d6d7d9", "#3a3d42", "#adb0b4", "#7a7d82", "#2f6b45"
COLOURS = {
    LIGHT: "crown_shell pan_housing camera_ring shaft_tube",
    METAL: "head_base spindle projector_cradle trunnion_pin heat_shoe ferrule",
    DARK: "module_clamps filter_holder camera_bracket yoke_motor_arm yoke_bearing_arm mirror_carrier camera_core "
          "bearing_cap compute_sled safety_sled battery_sleds switch_saddles foot_hub foot_lid service_endcap "
          "foot_legs dock_base dock_socket",
    STEEL: "low_bearing top_bearing pan_motor ballast relay trunnion_bearing tilt_motor key_switch",
    BOARD: "video_board tof_boards camera_board processor accelerator",
    "#1b1e22": "ring_cameras beam_camera window_glass tip_ring dock_contacts dock_mat",
    "#b8913a": "contact_board",
    "#5c6670": "projector", "#dfe9f2": "mirror", "#54506b": "filter_glass", "#3f7fbf": "cells",
    "#b3261e": "stop_button",
    "#5d6168": "radiator_collar", "#3f4248": "lower_tube",
}
COLOUR = {item: linear(c) for c, items in COLOURS.items() for item in items.split()}

MACHINED = {"head_base", "spindle", "projector_cradle", "trunnion_pin", "heat_shoe", "shaft_tube", "foot_legs",
            "ballast", "radiator_collar", "ferrule", "dock_base", "dock_socket"}
PRINTED = {"crown_shell", "pan_housing", "camera_ring", "module_clamps", "filter_holder", "camera_bracket",
           "yoke_motor_arm", "yoke_bearing_arm", "mirror_carrier", "camera_core", "bearing_cap", "compute_sled",
           "safety_sled", "battery_sleds", "foot_hub", "foot_lid", "service_endcap", "switch_saddles"}


def piece(job) -> Mesh | None:
    """Mesh of one item, trimmed to a box ``(lo, hi)`` if one is given."""
    item, trim, radiator = job
    body = asm.place(item, None, radiator)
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
BACK_HALF = (-400.0, 0.0, 1296.0), (400.0, 400.0, 1760.0)
FOOT = heights(-10.0, 420.0)
INSIDE = ("battery_sleds", "cells", "safety_sled", "relay")
COMPUTE = ("compute_sled", "processor", "accelerator", "heat_shoe")
OPEN = tuple(i for i in asm.ITEMS if i not in ("crown_shell", "window_glass"))

FINNED = asm.TILT + asm.PAN + asm.fixed(radiator=True)
COLLAR = heights(985.0, 1480.0)
HOME, TIP = heights(-30.0, 330.0), heights(-10.0, 150.0)

# name -> panels side by side: (items, trim, view, mm per pixel, with the radiator)
RENDERS = {
    "overview": [(asm.LEGLESS, None, "iso", 1.45, False), (asm.LEGLESS, HEAD, "iso", 0.40, False),
                 (OPEN, HEAD, "iso", 0.40, False)],
    "shaft_inside": [(INSIDE, None, "lying", 0.42, False), (COMPUTE, None, "lying", 0.42, False)],
    "foot": [(asm.ITEMS, FOOT, "iso", 0.62, False), (asm.ITEMS, FOOT, "iso_low", 0.62, False)],
    "radiator": [(FINNED, None, "iso", 1.45, True), (FINNED, COLLAR, "iso", 0.42, True)],
    "legless": [(asm.LEGLESS + asm.DOCK, None, "iso", 1.45, False),
                (asm.LEGLESS + asm.DOCK, HOME, "iso", 0.62, False),
                (asm.LEGLESS, TIP, "iso_low", 0.30, False)],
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
        for items, trim, _, _, radiator in panels:
            for i in items:
                jobs.setdefault((i, trim, radiator), None)
    keys = list(jobs)
    for key, mesh in zip(keys, pool.map(piece, keys)):
        jobs[key] = mesh
    tasks, owner = [], []
    for name, panels in RENDERS.items():
        for items, trim, view, pixel, radiator in panels:
            meshes = [(i, jobs[i, trim, radiator]) for i in items]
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

    whole = [m for m in pool.map(piece, [(i, None, False) for i in asm.LEGLESS if i not in INSIDE + COMPUTE]) if m]
    cut = [(i, m) for i, m in zip(asm.ITEMS, pool.map(piece, [(i, BACK_HALF, False) for i in asm.ITEMS])) if m]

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
    paper.text(x_text, y + 15.5, "Technostaff. cad/scad/assembly.scad", size=2.8, fill=FAINT, anchor="start",
               halo=False)
    for k, (fill, name) in enumerate((("#dce5ef", "machined or cut"), ("#ececec", "3D printed"), ("#f6e6d2",
                                                                                                  "bought"))):
        paper.rect(x_text + 38 * k, y + 21, 5, 4, fill=fill, stroke=INK, width=0.15)
        paper.text(x_text + 38 * k + 7, y + 24.2, name, size=2.8, anchor="start", halo=False)
    paper.text(x_text, y + 33, "Millimetres. Scales are for A3.", size=2.8, fill=FAINT, anchor="start", halo=False)
    return paper.svg()
