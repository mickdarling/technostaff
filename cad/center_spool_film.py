"""What happens when in the film of G1 v1.5-H. ``cad/render_center_spool.py --film`` draws it.

The legs open, the ring turns, the unit lifts off and goes aside, and everything runs backwards to the start. Every
moment of the way out is drawn once. The way back shows the same pictures in reverse. Time is counted in pictures.
"""

from __future__ import annotations

from itertools import accumulate

RATE = 12.5  # pictures a second. A GIF counts in hundredths of a second: eight of them
OPEN = 106.9  # degrees, the legs of sim.tripod
STANDS = 0.005  # m that the open legs hold the tip off the floor
TURN, UP, ASIDE, DROP, LEAN = 60.0, 0.115, 1.17, -0.06, 7.0  # degrees, m, m, m, degrees

STEPS = {"legs": 12, "turn": 9, "lift": 10, "aside": 32}  # pictures for each step of the way out
RESTS = {"start": 13, "legs": 6, "turn": 4, "lift": 4, "aside": 18, "end": 16}  # and how long it then stands still
SAYS = {"start": ("Walking staff", "No cable to see."), "legs": ("Legs down", "A foot pushes the pedal."),
        "turn": ("Turn the gold ring", "60° unlocks it."),
        "lift": ("Lift it off", "The cable comes out of the middle."),
        "aside": ("Use it", "The wheels rise, and the cable follows."),
        "back": ("Bring it back", "Two springs pull the cable in."), "end": ("Gone again", "")}

ENDS = dict(zip(STEPS, accumulate(STEPS.values())))
LAST = ENDS["aside"]  # the pictures to draw are 0 to this


def _share(k: int, step: str) -> float:
    """How much of a step is done in picture ``k``, slow at both ends."""
    x = min(1.0, max(0.0, (k - ENDS[step]) / STEPS[step] + 1.0))
    return x * x * (3 - 2 * x)


def path(k: int) -> dict:
    """Where everything is in picture ``k``."""
    legs, aside = _share(k, "legs"), _share(k, "aside")
    return {"legs": f"{OPEN * legs:.1f}", "stands": STANDS * max(0.0, 5 * legs - 4), "turn": TURN * _share(k, "turn"),
            "up": UP * _share(k, "lift") + DROP * aside, "aside": ASIDE * aside, "lean": LEAN * aside}


def phases() -> dict:
    """Which drawn picture is shown when, and what is said from which to which."""
    order, said = [], []

    def shows(says: str, pictures: list[int], rests: int) -> None:
        said.append({"says": says, "from": len(order)})
        order.extend(pictures + pictures[-1:] * rests)
        said[-1]["to"] = len(order) - 1

    shows("start", [0], RESTS["start"])
    for step, end in ENDS.items():
        shows(step, list(range(end - STEPS[step] + 1, end + 1)), RESTS[step])
    shows("back", list(range(LAST - 1, -1, -1)), 0)
    shows("end", [0], RESTS["end"])
    return {"rate": RATE, "order": order, "said": said}
