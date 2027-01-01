"""The grip with exchangeable controls as real parts: does it fit, for a left and a right, a small and a large hand?

    python3 -m cad.modular_grip            # build the parts into cad/grip/, check them, and draw
    python3 -m cad.modular_grip --check    # only check the parts that are there
    python3 -m cad.modular_grip --draw     # only the pictures

A study: nothing is ordered for it. Two sleeves of two halves each go round the shaft below the red stop button. The
upper one has a bay for the thumb, at the back, and the lower one a bay for the fingers, and turns. Both take the same
modules. ``sim.grip`` says where thumbs and fingers land. See docs/MODULAR_GRIP.md.
"""

from __future__ import annotations

import json
import math
import sys
from collections.abc import Iterator
from concurrent.futures import ProcessPoolExecutor
from functools import lru_cache
from itertools import combinations, product
from pathlib import Path

from . import assembly as asm
from .kernel import CadError, Facet, Mesh, Solid, read_stl, write_stl
from .parts import Part, grams

FOLDER = Path(__file__).parent / "grip"
RESULTS = FOLDER / "report.json"
BED = 250.0  # mm: the printer

PARTS = tuple(Part(name, "study", title, "pa12cf", "print", lambda p: None, qty=qty, infill=infill)
              for name, title, qty, infill in (
    ("grip_thumb_half", "Upper sleeve, half with the thumb's bay", 1, 1.0),
    ("grip_pod_half", "Upper sleeve, half with the controller's pod", 1, 1.0),
    ("grip_hook", "Hook that rests on the side of the hand", 2, 1.0),
    ("grip_bay_half", "Turning sleeve, half with the fingers' bay", 1, 1.0),
    ("grip_palm_half", "Turning sleeve, half for the palm", 1, 1.0),
    ("grip_stick", "Module: thumbstick and two keys", 1, 1.0),
    ("grip_key", "Key beside the thumbstick", 2, 1.0),
    ("grip_mouse", "Module: two mouse buttons and a wheel", 1, 1.0),
    ("grip_bar", "Mouse button", 2, 1.0),
    ("grip_wheel", "Scroll wheel", 1, 1.0),
    ("grip_pad", "Module: touch surface without a screen", 1, 1.0),
    ("grip_screen", "Module: seat for the screen", 1, 1.0),
    ("grip_dial", "Housing of the round touch screen, leaning", 1, 1.0),
    ("grip_cover", "Module: blank", 1, 1.0),
))
BY_NAME = {p.name: p for p in PARTS}
FILE = {**{n: "grip_upper" for n in ("grip_thumb_half", "grip_pod_half", "grip_hook")},
        **{n: "grip_lower" for n in ("grip_bay_half", "grip_palm_half")}}
D = asm.dims()

# What goes into a bay together, in the module's own axes.
MODULES = {
    "stick": ("grip_stick", "grip_stick_board", "grip_stick_body", "grip_keys", "grip_key_switches"),
    "mouse": ("grip_mouse", "grip_mouse_board", "grip_mouse_switches", "grip_bars", "grip_wheel", "grip_axle"),
    "pad": ("grip_pad", "grip_pad_board", "grip_film"),
    "screen": ("grip_screen", "grip_screen_board", "grip_dial", "grip_display"),
    "cover": ("grip_cover",),
}
LEANS = ("grip_dial", "grip_display", "grip_glass")  # turned over for the other hand
THUMB, FINGERS = ("stick", "screen", "pad", "cover"), ("mouse", "pad", "cover")  # what each bay is meant for
CONFIGS = {"A": ("stick", "mouse"), "B": ("stick", "pad"), "C": ("screen", "mouse")}
UPPER = ("grip_thumb_half", "grip_pod_half", "grip_hook_right", "grip_hook_left", "grip_controller", "grip_liner_upper")
LOWER = ("grip_bay_half", "grip_palm_half", "grip_liner_lower")  # these turn
STAFF = ("shaft_tube", "stop_button", "switch_saddles", "spine_tube")
TURNS = (-90.0, -74.0, -50.0, -18.0, 0.0, 18.0, 50.0, 74.0, 90.0)


# --- parts and places -------------------------------------------------------------------------------------------------

def drawn(name: str) -> Mesh:
    """A part as ``cad/scad`` has it now, in its own axes."""
    return asm.program(FILE.get(name, "grip_modules")).solid(name).mesh()


def build(name: str) -> dict:
    """Write one part's mesh, and return its size and weight."""
    path = FOLDER / f"{name}.stl"
    write_stl(path, drawn(name), name)
    mesh = read_stl(path)
    part, wrong = BY_NAME[name], mesh.problems()
    if mesh.shells() != 1:
        wrong.append(f"{mesh.shells()} separate bodies")
    if max(mesh.size) > BED:
        wrong.append(f"{max(mesh.size):.1f} mm is too long for the printer")
    if wrong:
        raise CadError(f"{name}: " + "; ".join(wrong))
    return {"title": part.title, "qty": part.qty, "size_mm": [round(v, 1) for v in mesh.size],
            "volume_cm3": round(mesh.volume() / 1000.0, 2), "mass_g": round(grams(part, mesh), 1)}


@lru_cache(maxsize=None)
def _made(name: str) -> Solid:
    mesh = read_stl(FOLDER / f"{name}.stl")
    return Solid(Facet([mesh.points[i] for i in t]) for t in mesh.triangles)


def _bought(name: str, **more: float) -> Solid:
    return asm.program("grip_assembly").solid(name, **more)


@lru_cache(maxsize=None)
def own(item: str, hand: str = "right") -> Solid:
    """One item in its own axes: the module's for what sits in one, and the grip's for a sleeve."""
    if item in STAFF:
        return asm.place(item)
    if item in UPPER + LOWER:
        item = "grip_hook" if item.startswith("grip_hook") else item
        return _made(item) if item in BY_NAME else _bought(f"on_{item}")
    if item in LEANS:
        return _bought(f"at_{item}", roll=D["gr_roll"] if hand == "right" else -D["gr_roll"])
    if item in BY_NAME and item != "grip_wheel":
        return _made(item)
    return _bought(f"at_{item}")


def turning(turn: float = 0.0, z: float = 0.0) -> tuple:
    """A turn about the shaft and a shift along it, as rows of a matrix."""
    c, s = math.cos(math.radians(turn)), math.sin(math.radians(turn))
    return (c, -s, 0.0, 0.0), (s, c, 0.0, 0.0), (0.0, 0.0, 1.0, z)


def way(item: str, bay: str = "", turn: float = 0.0) -> tuple:
    """From an item's own axes to the grip's. In the fingers' bay a module hangs head down and turns with its sleeve."""
    if bay == "thumb":
        return turning(180.0, D["gr_bay_z"])
    if bay:
        c, s = math.cos(math.radians(turn)), math.sin(math.radians(turn))
        return (c, s, 0.0, 0.0), (s, -c, 0.0, 0.0), (0.0, 0.0, -1.0, -D["gr_bay_z"])
    if item in STAFF:
        return turning(z=-D["gr_z"])
    return turning(180.0 if item == "grip_hook_right" else turn if item in LOWER else 0.0)


def moved(solid: Solid, turn: float = 0.0, z: float = 0.0) -> Solid:
    return solid.transform(turning(turn, z))


@lru_cache(maxsize=1024)
def place(item: str, bay: str = "", turn: float = 0.0, hand: str = "right") -> Solid:
    """One item where it sits, in the grip's axes: z = 0 is the underside of the hooks, and x points ahead. ``turn`` is
    how far the lower sleeve is turned."""
    return own(item, hand).transform(way(item, bay, turn))


# --- does it fit? -----------------------------------------------------------------------------------------------------

def jobs() -> Iterator[tuple]:
    """Every pair that could touch: two items, each as ``(item, bay, turn, hand)``."""
    hands = {"screen": ("right", "left")}
    for name, items in MODULES.items():
        for hand in hands.get(name, ("right",)):
            for a, b in combinations(items, 2):
                yield (a, "thumb", 0.0, hand), (b, "thumb", 0.0, hand)
    for name in THUMB:
        for hand, item in product(hands.get(name, ("right",)), MODULES[name]):
            yield from (((item, "thumb", 0.0, hand), (b, "", 0.0, "right")) for b in (*UPPER, *STAFF))
            yield from (((item, "thumb", 0.0, hand), (b, "", t, "right")) for b in LOWER for t in TURNS)
    for name in FINGERS:
        for item in MODULES[name]:
            yield from (((item, "fingers", 0.0, "right"), (b, "", 0.0, "right")) for b in LOWER)
            yield from (((item, "fingers", t, "right"), (b, "", 0.0, "right")) for b in (*UPPER, *STAFF) for t in TURNS)
    for a, b in combinations(UPPER, 2):
        yield (a, "", 0.0, "right"), (b, "", 0.0, "right")
    for a, b in combinations(LOWER, 2):
        yield (a, "", 0.0, "right"), (b, "", 0.0, "right")
    for a, b in product(LOWER, UPPER):
        yield from (((a, "", t, "right"), (b, "", 0.0, "right")) for t in TURNS)
    for a, b in product(UPPER + LOWER, STAFF):
        yield (a, "", 0.0, "right"), (b, "", 0.0, "right")
    for a, b in product(THUMB, FINGERS):  # the two modules, when the fingers' bay comes round
        for x, y, t in product(MODULES[a][:1], MODULES[b][:1], TURNS):
            yield (x, "thumb", 0.0, "right"), (y, "fingers", t, "right")


def clash(job: tuple) -> tuple:
    """The job with the volume, in mm3, that its two items share."""
    return (*job, asm.overlap(place(*job[0]), place(*job[1])))


# A module goes in with its tongue first, leaning out, and is then pushed down onto its pins. Degrees, and mm along it.
GRAZE_MM3 = 0.5
WAY_IN = ((10.0, 4.0), (10.0, 2.0), (10.0, 0.4), (8.0, 0.1), (6.0, 0.0), (4.0, 0.0), (2.0, 0.0), (1.0, 0.0))


def tipped(solid: Solid, lean: float, out: float) -> Solid:
    """A module that leans out of its bay. It pivots where its tongue meets the floor."""
    a = math.radians(lean)
    c, s, px = math.cos(a), math.sin(a), D["gr_floor"] + 0.1
    lift = D["gr_tongue"][0] * s + 0.02
    return solid.transform(((c, 0.0, s, px - c * px + lift + out * s), (0.0, 1.0, 0.0, 0.0),
                            (-s, 0.0, c, s * px + out * c)))


def goes_in(job: tuple[str, str]) -> dict:
    """Can a module be swapped with everything else in place? mm3 that it shares with its sleeve, for each step."""
    name, bay = job
    sleeve = own("grip_thumb_half" if bay == "thumb" else "grip_bay_half")
    # Into the module's axes. For the fingers' bay the way there is the same as the way back.
    back = turning(180.0, -D["gr_bay_z"]) if bay == "thumb" else way("", bay)
    around = [sleeve.transform(back)]
    if bay == "fingers":  # and the hook, with the sleeve turned so far that the module lies right under it
        around.append(moved(own("grip_hook_left"), -90.0).transform(back))
    return {"module": name, "bay": bay, "worst_mm3": max(
        asm.overlap(tipped(own(MODULES[name][0]), lean, out), s) for lean, out in WAY_IN for s in around)}


# --- size and weight --------------------------------------------------------------------------------------------------

BOUGHT = {"grip_stick_board": 4.0, "grip_stick_body": 6.0, "grip_key_switches": 0.2, "grip_mouse_board": 4.0,
          "grip_mouse_switches": 0.4, "grip_axle": 0.4, "grip_pad_board": 4.0, "grip_film": 1.5,
          "grip_screen_board": 1.5, "grip_display": 16.0, "grip_controller": 7.0, "grip_liner_upper": 6.0,
          "grip_liner_lower": 9.0, "screws": 14.0, "cable": 3.0}  # g. By estimate: nothing of it has been weighed


def weigh(item: str) -> float:
    """g. An item of a module, or of a sleeve."""
    pair = {"grip_keys": ("grip_key", 2), "grip_bars": ("grip_bar", 2), "grip_hook_right": ("grip_hook", 1),
            "grip_hook_left": ("grip_hook", 1)}
    if item in BOUGHT:
        return BOUGHT[item]
    name, n = pair.get(item, (item, 1))
    return n * grams(BY_NAME[name], read_stl(FOLDER / f"{name}.stl"))


def weights() -> dict:
    sleeves = sum(weigh(i) for i in UPPER + LOWER) + BOUGHT["screws"] + BOUGHT["cable"]
    each = {name: sum(weigh(i) for i in items) for name, items in MODULES.items()}
    return {"sleeves_g": sleeves, "modules_g": each,
            "configs_g": {k: sleeves + each[a] + each[b] for k, (a, b) in CONFIGS.items()}}


def reach_out() -> dict[str, float]:
    """How far each thing stands out from the shaft's axis, mm."""
    def far(solid: Solid) -> float:
        return max(math.hypot(v[0], v[1]) for f in solid.facets for v in f.verts)

    out = {name: max(far(own(i)) for i in items) for name, items in MODULES.items()}
    return out | {"hook": far(place("grip_hook_right")), "pod": far(place("grip_pod_half")),
                  "foot_ring": far(place("grip_palm_half"))}


def main(argv: list[str]) -> int:
    from sim.demo import rounded

    from .grip_drawing import draw

    if "--draw" in argv:
        draw()
        return 0
    FOLDER.mkdir(exist_ok=True)
    known = json.loads(RESULTS.read_text(encoding="utf-8")) if RESULTS.exists() else {}
    with ProcessPoolExecutor(max_workers=5) as pool:
        if "--check" not in argv:
            known["parts"] = dict(zip(BY_NAME, pool.map(build, BY_NAME)))
        pairs = sorted(set(jobs()), key=lambda j: (j[0][0], j[1][0]))  # a worker meets the same parts again
        print(len(pairs), "pairs to test", flush=True)
        found = [(*j[:2], round(j[2], 2)) for j in pool.map(clash, pairs, chunksize=12) if j[2] > asm.TOUCH_MM3]
        ways = list(pool.map(goes_in, [(m, "thumb") for m in THUMB] + [(m, "fingers") for m in FINGERS]))
    for line in found:
        print("collision:", *line, flush=True)
    stuck = [w for w in ways if w["worst_mm3"] > GRAZE_MM3]
    for w in stuck:
        print("does not go in:", w, flush=True)
    known |= rounded({"weights": weights(), "out_mm": reach_out(), "ways_in": ways})
    known |= {"pairs": len(pairs), "collisions": len(found)}
    RESULTS.write_text(json.dumps(known, indent=1) + "\n", encoding="utf-8")
    print(json.dumps({k: v for k, v in known.items() if k != "parts"}, indent=1))
    if not found and not stuck and "--no-draw" not in argv:
        draw()
    return 1 if found or stuck else 0


if __name__ == "__main__":
    raise SystemExit(main(sys.argv[1:]))
