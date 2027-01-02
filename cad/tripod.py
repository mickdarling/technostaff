"""The three spring-loaded legs of G1 v1.3-H as real parts: do they fold, open and latch without touching? (#92)

    python3 -m cad.tripod            # build the parts into cad/tripod/, check them, and draw
    python3 -m cad.tripod --check    # only check
    python3 -m cad.tripod --draw     # only the drawing

A study: nothing is ordered for it. A collar clamped low on the shaft carries the hinges, a sleeve above it opens the
legs when a foot pushes it down, and two hooks hold it there. ``sim.tripod`` works out the forces from the same
dimensions. See docs/FREESTANDING_LEGS.md.
"""

from __future__ import annotations

import json
import math
import sys
from concurrent.futures import ProcessPoolExecutor
from functools import lru_cache
from itertools import combinations
from pathlib import Path

from sim import tripod as model

from . import assembly as asm
from . import three_fin
from .kernel import CadError, Solid, read_stl, write_stl
from .parts import Part, grams

FOLDER = Path(__file__).parent / "tripod"
RESULTS = FOLDER / "report.json"
PARTS = tuple(Part(name, "study", title, material, process, lambda p: None, qty=qty, infill=1.0)
              for name, title, material, process, qty in (
    ("tripod_collar", "Collar with the hinges", "al6061", "cnc", 1),
    ("tripod_sleeve", "Sleeve with the pedal", "pa12cf", "print", 1),
    ("tripod_fork", "Fork at the inner end of a leg", "al6061", "cnc", 3),
    ("tripod_leg", "Leg, tube 5/8 x 0.058 in", "al6061", "stock", 3),
    ("tripod_strut", "Strut, sheet 3 mm", "al6061", "cut", 6),
    ("tripod_hook", "Hook of the catch, sheet 3 mm", "inox", "cut", 2),
    ("tripod_toe", "Toe plate", "pa12cf", "print", 1),
    ("tripod_foot", "Rubber foot", "tpu", "print", 3),
))
BY_NAME = {p.name: p for p in PARTS}
TPU = 1.20  # g/cm3: the feet, printed solid
STEEL, RUBBER = 7.85, 1.20
# g. By estimate: nothing of it has been weighed.
# The clamp's screw, the hooks' spring and clips; the lining and clips; clips.
SMALL = {"collar": 4.0 + 1.0 + 1.5, "sleeve": 3.0 + 1.5, "leg": 1.5}

ITEMS = ("collar", "sleeve", "forks", "legs", "feet", "struts", "hooks", "toe", "pins", "springs", "cords", "rest")
MOVES = ("sleeve", "forks", "legs", "feet", "struts", "pins", "springs", "cords")
# Rubber that is squeezed: a foot on its tube, and the ring that a folded leg rests on.
SQUEEZED = {("legs", "feet"), ("legs", "rest")}
# What is there already, and never moves. In its dock the staff stands with its legs folded.
STAFF = ("spine_tube", "ferrule", "tip_ring", "contact_board")
DOCKED = ("dock_base", "dock_socket", "dock_contacts", "dock_mat")
PRESSED = 10.0  # degrees that a toe turns the hooks to let go


def program(name: str):
    return asm.program(name)


D = program("tripod_lib").values()
OPEN = D["tp_open"]
# Folded, on the way, open, and as far as a foot can push it beyond the catch.
ANGLES = (0.0, 2.0, 5.0, 10.0, 20.0, 35.0, 50.0, 65.0, 80.0, 92.0, 100.0, 104.0, OPEN, OPEN + 1.9)


def sleeve_at(t: float) -> float:
    """Height of the sleeve's pins above the staff's tip, mm."""
    return 1000.0 * model.CHOSEN.sleeve_at(t)


def pressed(t: float) -> float:
    """The hooks at this angle of the legs: pushed aside while the sleeve's pin goes by, and back over it at the end."""
    pin = sleeve_at(t) + D["tp_catch_pin"][1] - D["tp_pawl"][1]
    return PRESSED if t < OPEN and pin < 45.0 else 0.0


@lru_cache(maxsize=None)
def place(item: str, t: float = 0.0, press: float = 0.0) -> Solid:
    """One item on the staff, with the legs ``t`` degrees open. Heights from the staff's tip."""
    if item == "spine_tube":
        return three_fin.fixed(item)
    if item in STAFF + DOCKED:
        return asm.place(item, None, "built")
    more = {"tp_t": t} if item in MOVES else {"tp_press": press} if item in ("hooks", "toe") else {}
    return program("tripod_assembly").solid(f"at_tripod_{item}", **more)


def jobs() -> list[tuple]:
    """Every pair that could touch: two items, the legs' angle and the hooks'."""
    still = [i for i in ITEMS if i not in MOVES]
    out = [(a, b, t, pressed(t)) for a, b in combinations(ITEMS, 2) for t in ANGLES
           if a in MOVES or b in MOVES or t in (0.0, OPEN)]
    out += [(a, b, t, 0.0) for a in MOVES for b in STAFF for t in (0.0, 50.0, OPEN)]
    out += [(a, b, 0.0, p) for a in still for b in STAFF + DOCKED
            for p in ((0.0, PRESSED) if a in ("hooks", "toe") else (0.0,))]
    out += [(a, b, 0.0, 0.0) for a in MOVES for b in DOCKED]
    # Letting go: the hooks turned away, and the sleeve's pin going up past them.
    out += [("hooks", "pins", t, PRESSED) for t in (OPEN + 1.2, OPEN, OPEN - 4.0, OPEN - 8.0, OPEN - 16.0)]
    return sorted(set(out), key=lambda j: (j[2], j[0]))


def clash(job: tuple) -> tuple:
    """The job with the volume, in mm3, that its two items share."""
    a, b, t, press = job
    return (*job, asm.overlap(place(a, t if a in MOVES else 0.0, press if a in ("hooks", "toe") else 0.0),
                              place(b, t if b in MOVES else 0.0, press if b in ("hooks", "toe") else 0.0)))


def positions() -> list[list[tuple]]:
    """The jobs by the legs' angle, so that a worker builds the parts of a position once. Heaps of similar size."""
    at: dict[float, list[tuple]] = {}
    for job in jobs():
        at.setdefault(job[2], []).append(job)
    heaps = [same[k:k + 45] for same in at.values() for k in range(0, len(same), 45)]
    return sorted(heaps, key=len, reverse=True)


def clashes(position: list[tuple]) -> list[tuple]:
    return [clash(job) for job in position]


def collides(found: tuple) -> bool:
    return found[4] > asm.TOUCH_MM3 and found[:2] not in SQUEEZED


def build(name: str) -> dict:
    """Write one part's mesh, and return its size and weight."""
    path, part = FOLDER / f"{name}.stl", BY_NAME[name]
    write_stl(path, program("tripod_parts").solid(name).mesh(), name)
    mesh = read_stl(path)
    wrong = mesh.problems() + ([f"{mesh.shells()} separate bodies"] if mesh.shells() != 1 else [])
    if wrong:
        raise CadError(f"{name}: " + "; ".join(wrong))
    return {"title": part.title, "qty": part.qty, "size_mm": [round(v, 1) for v in mesh.size],
            "mass_g": round(weigh(name), 1)}


@lru_cache(maxsize=None)
def weigh(name: str) -> float:
    """g, one piece of a made part."""
    mesh, part = read_stl(FOLDER / f"{name}.stl"), BY_NAME[name]
    return mesh.volume() / 1000.0 * TPU if part.material == "tpu" else grams(part, mesh)


def rod(d: float, long: float) -> float:
    return math.pi / 4.0 * d * d * long / 1000.0 * STEEL


def weights() -> dict:
    """What turns with a leg, what slides with the sleeve, what stays, and where it all weighs, folded and open.

    Half of a strut counts for the leg and half for the sleeve."""
    half = weigh("tripod_strut") / 2.0
    wide, pin, thin = D["tp_strut_y"] + D["tp_strut_t"] + 1.5, D["tp_pin"], D["tp_post_d"]
    tube, fork, foot = (read_stl(FOLDER / f"tripod_{n}.stl").centroid()[2] for n in ("leg", "fork", "foot"))
    spring = 1000.0 * model.CHOSEN.spring.kg
    far, near = D["tp_anchor"], D["tp_anchor"] - D["tp_spring"][2] - D["tp_spring"][3]
    leg = [  # g, and mm along the leg
        (weigh("tripod_leg"), D["tp_tube_at"] + tube), (weigh("tripod_fork"), fork),
        (weigh("tripod_foot"), D["tp_len"] - foot),
        (spring + 0.3, (far + near) / 2.0), (rod(pin, 2 * wide) + 2 * half + SMALL["leg"], D["tp_arm"]),
        (rod(thin, D["tp_fork"][1]), D["tp_guide"][1]), (rod(thin, D["tp_tube"][0]), far)]
    leg_g = sum(g for g, _ in leg)
    leg_at = sum(g * s for g, s in leg) / leg_g
    sleeve_g = (weigh("tripod_sleeve") + 6 * half + 6 * rod(pin, D["tp_lugs"][1] - D["tp_strut_y"]) + rod(pin, 28.0)
                + SMALL["sleeve"])
    fixed_g = (weigh("tripod_collar") + 2 * weigh("tripod_hook") + weigh("tripod_toe") + 3 * rod(pin, D["tp_fork"][1])
               + 3 * rod(thin, D["tp_lug"]) + rod(pin, 25.0) + SMALL["collar"])
    ring_g = place("rest").volume() / 1000.0 * RUBBER
    total = 3 * leg_g + sleeve_g + fixed_g + ring_g

    def height(t: float) -> float:
        legs = D["tp_hinge"][1] + leg_at * math.cos(math.radians(t)) - D["tp_off"] * math.sin(math.radians(t))
        sleeve = sleeve_at(t) - 10.0
        return (3 * leg_g * legs + sleeve_g * sleeve + fixed_g * (D["tp_low"] + 15.0) + ring_g * D["tp_rest_z"]) / total

    return {"leg_g": leg_g, "leg_at_mm": leg_at, "sleeve_g": sleeve_g, "collar_g": fixed_g, "total_g": total,
            "centre_folded_mm": height(0.0), "centre_open_mm": height(OPEN)}


def reach_out(t: float) -> float:
    """How far the legs and their mechanism stand out from the shaft's axis, mm."""
    return max(math.hypot(v[0], v[1]) for i in ("collar", "sleeve", "forks", "legs", "feet", "struts", "pins", "hooks")
               for f in place(i, t if i in MOVES else 0.0).facets for v in f.verts)


def round_legs() -> float:
    """The same for the folded legs alone, above the sleeve."""
    return max(math.hypot(v[0], v[1]) for i in ("legs", "feet") for f in place(i, 0.0).facets for v in f.verts)


def check() -> tuple[dict, list[tuple]]:
    with ProcessPoolExecutor(max_workers=6) as pool:
        tried = [f for some in pool.map(clashes, positions()) for f in some]
    found = [f for f in tried if collides(f)]
    top = max(place(i, 0.0).hi[2] for i in ("legs", "feet"))
    return {"pairs": len(tried), "collisions": len(found), "weights": weights(), "folded_top_mm": top,
            "low_mm": min(place(i, 0.0).lo[2] for i in MOVES + ("collar", "hooks", "toe")),
            "legs_out_mm": round_legs(), "pedal_out_mm": reach_out(0.0)}, found


def main(argv: list[str]) -> int:
    from sim.demo import rounded

    from .tripod_drawing import draw

    if "--draw" in argv:
        draw()
        return 0
    FOLDER.mkdir(exist_ok=True)
    known = json.loads(RESULTS.read_text(encoding="utf-8")) if RESULTS.exists() else {}
    if "--check" not in argv:
        known = {"version": model.VERSION, "parts": {name: build(name) for name in BY_NAME}}
    more, found = check()
    for a, b, t, press, shared in found:
        print(f"collision: {a} / {b}, legs {t:.1f} deg, hooks {press:.0f} deg, {shared:.1f} mm3", flush=True)
    known |= rounded(more)
    RESULTS.write_text(json.dumps(known, indent=1) + "\n", encoding="utf-8")
    print(json.dumps(known, indent=1))
    if not found and "--no-draw" not in argv:
        draw()
    return 1 if found else 0


if __name__ == "__main__":
    raise SystemExit(main(sys.argv[1:]))
