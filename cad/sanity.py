"""Quick checks on ``scad/params.scad`` alone: ``python3 -m cad.sanity``. Under a second, no solids built.

The slow tests build every part and measure real clearances. These rules only catch a number that cannot be right:
parts stacked through each other along the shaft, a board wider than the bore, a wall too thin to make, or a height
that the simulator does not share. All three shafts are checked: plain, finned radiator and thermal spine.
"""

from __future__ import annotations

import math
from collections.abc import Iterator

from sim.staff import StaffParams

from .assembly import dims

SHAFTS = {"plain shaft": "", "radiator": "radiator", "thermal spine": "spine"}
PRINTED_WALL = 1.2  # mm: two lines of a 0.6 mm nozzle, and more than the least a laser-sintering service accepts
METAL_WALL = 1.0


def stack(d: dict, option: str) -> list[tuple[str, float, float]]:
    """What sits inside the shaft, or passes through its wall, from the bottom up: name, lower end, upper end."""
    switch = d["switch_d"] / 2
    items = [
        ("ferrule", d["tip_t"], d["ferrule_top_z"]),
        ("battery", d["battery_z"], d["battery_z"] + 2 * d["battery_len"]),
        ("safety bay", d["safety_z"], d["safety_z"] + d["safety_len"]),
        ("computer", d["compute_z"], d["compute_z"] + d["compute_len"]),
        ("arming key", d["key_z"] - switch, d["key_z"] + switch),
        ("stop button", d["stop_z"] - switch, d["stop_z"] + switch),
    ]
    if option == "spine":
        reach = d["sp_len"] + 2 * d["sp_over"]
        items += [(f"spine collar {i}", z, z + reach) for i, z in enumerate(d["sp_z"], 1)]
    return sorted(items, key=lambda item: item[1])


def in_circle(half_width: float, *offsets: float) -> float:
    """Radius that a flat board needs: the farthest of its corners from the middle of the shaft."""
    return max(math.hypot(half_width, x) for x in offsets)


def rules(option: str) -> Iterator[tuple[str, bool]]:
    d, sim = dims(option), StaffParams()  # reading the file also runs its own assert() lines
    bore, sled = d["tube_id"] / 2, d["sled_r"]

    items = stack(d, option)
    for (low, _, top), (high, start, _) in zip(items, items[1:]):
        yield f"the {low} ends below the {high}: {top:.1f} and {start:.1f} mm", top <= start + 1e-9
    yield "everything ends below the top of the shaft", max(i[2] for i in items) < d["tube_top_z"]
    if option == "radiator":
        yield "the stop button is below the radiator", d["stop_z"] + d["switch_d"] / 2 < d["rad_z"]

    board, back = d["ilk_board"], d["ilk_x"]
    for name, need, room in (
        ("two cells side by side", d["cell_d"] + d["cell_gap"] / 2, sled),
        ("the interlock board", in_circle(board[0] / 2, back, back + board[2]), sled),
        ("the battery protection board", in_circle(d["bms_size"][1] / 2, d["bms_size"][0] / 2), sled),
        ("the contact board", d["contact_d"] / 2, d["tip_id"] / 2),
        ("the four-camera board", in_circle(d["hub_board"][0] / 2, d["hub_board"][2]), d["body_ir"]),
        ("the ring's own board", in_circle(d["ring_board"][1] / 2, abs(d["ring_board_x"]) + d["ring_board"][0]),
         d["body_ir"]),
        ("the head's own board", in_circle(d["head_board"][1] / 2, abs(d["head_board_x"]) + d["head_board"][0]),
         d["head_ir"]),
        ("the window's corners", in_circle(d["glass_w"] / 2, d["glass_land"]), d["head_r"]),
        ("the heat pipes", d["sp_pipe_r"] + (d["sp_pipe_d"] + d["sp_pipe_fit"]) / 2, d["carbon_id"] / 2),
        ("the lower pan bearing", d["low_brg"][1] / 2 + METAL_WALL, d["body_r"]),
        ("the upper pan bearing", d["top_brg"][1] / 2 + METAL_WALL, d["body_r"]),
        ("the docked staff", d["tube_od"] / 2 + d["dock_fit"], d["dock_sleeve_od"] / 2 - METAL_WALL),
        ("the interlock board, in height", d["ilk_z"] + board[1], d["safety_len"]),
    ):
        yield f"{name} fits: needs {need:.1f} mm of {room:.1f}", need <= room

    for name, wall, least in (
        ("printed head shell", d["head_wall"], PRINTED_WALL),
        ("printed pan housing", d["body_wall"], PRINTED_WALL),
        ("shaft", d["tube_wall"], METAL_WALL),
        ("ferrule", bore - d["ferrule_bore"] / 2, METAL_WALL),
        ("spine collar's ring", d["sp_wall"], METAL_WALL),
        ("metal under a blade's foot", d["sp_rib"], METAL_WALL),
        ("radiator between slot and bore", (d["fin_root"] - d["rad_spigot_id"]) / 2, METAL_WALL),
        ("carbon between two slots", math.pi * d["tube_od"] / d["sp_n"] - d["sp_slot"], 10.0),
    ):
        yield f"{name}: {wall:.2f} mm, at least {least:g}", wall >= least

    for name, drawn, assumed in (
        ("tilt axis height", d["tilt_z"], sim.mirror_height),
        ("scanner to tilt axis", d["pivot_drop"], sim.proj_distance),
        ("mirror's shift", d["mirror_shift"], sim.mirror_shift),
        ("camera ring height", d["ring_z"], sim.ring_height),
        ("camera ring radius", d["ring_r"], sim.ring_radius),
        ("shaft radius", d["tube_od"] / 2, sim.neck_radius),
    ):
        yield f"{name} is the simulator's: {drawn:g} mm", math.isclose(drawn, 1000 * assumed, abs_tol=1e-6)
    yield "the mirror is no smaller than the simulator's", d["mirror_size"] >= 2000 * sim.mirror_half_len
    yield "slots are wider than the blades", d["sp_slot"] >= d["sp_t"] + 2 * d["sp_glue"]
    yield "the pins still press when the staff is docked", 0 < d["pin_squeeze"] < d["pin_travel"]


def main() -> int:
    wrong = 0
    for name, option in SHAFTS.items():
        found = list(rules(option))
        bad = [text for text, ok in found if not ok]
        wrong += len(bad)
        print(f"{name}: {len(found) - len(bad)} of {len(found)} rules hold")
        for text in bad:
            print(f"  WRONG  {text}")
    return 1 if wrong else 0


if __name__ == "__main__":
    raise SystemExit(main())
