"""What has to be true for the projector to have power, and what one broken part can and cannot do.

The projector's supply passes a solid-state switch and then two relay contacts. The switch and the relay are driven by
different signals through different contacts of the same buttons. This module writes that down as logic, so that the
tests can break every part in turn and press every button.
"""
from __future__ import annotations

from dataclasses import dataclass, replace

from .boards import BOARDS


@dataclass(frozen=True)
class Wants:
    """What people and the controller ask for."""

    key: str = "arm"  # off, run, arm
    stop_pressed: bool = False
    cover_on: bool = True
    controller: str = "on"  # on, off, crashed high (all its pins stuck high), crashed low


# Each single fault: name -> what it does to the signals below.
FAULTS: dict[str, dict[str, bool]] = {
    "none": {},
    "solid-state switch shorted": {"switch": True},
    "one relay contact welded": {"relay_1": True},
    "both relay contacts welded": {"relay_1": True, "relay_2": True},
    "relay coil transistor shorted": {"pulse": True},
    "gate chip output stuck high": {"gate": True},
    "controller's switch line shorted high": {"solid": True},
    "stop contact 1 welded": {"stop_1": True},
    "stop contact 2 welded": {"stop_2": True},
    "cover switch B stuck closed": {"cover_b": True},
    "key pole 2 welded": {"key_arm": True},
    "wire to stop contact 1 cut": {"stop_1": False},
    "wire to stop contact 2 cut": {"stop_2": False},
    "wire to cover switch B cut": {"cover_b": False},
    "wire to key pole 2 cut": {"key_arm": False},
    "3.3 V supply lost": {"gate": False, "solid": False, "pulse": False},
    "safety 5 V supply lost": {"key_arm": False, "solid": False, "pulse": False, "gate": False},
}
# The faults that a self-test at every arming finds before the laser can come on, and how.
FOUND_BY = {
    "solid-state switch shorted": "voltage after the switch while the controller holds it off",
    "one relay contact welded": "mirror contact stays open",
    "both relay contacts welded": "mirror contact stays open",
    "relay coil transistor shorted": "mirror contact opens before the pulses start",
    "gate chip output stuck high": "voltage after the switch while the controller holds it off",
    "controller's switch line shorted high": "voltage after the switch while the controller holds it off",
    "stop contact 1 welded": "the two stop contacts disagree when the button is pressed",
    "stop contact 2 welded": "the two stop contacts disagree when the button is pressed",
    "cover switch B stuck closed": "voltage after the switch when arming is tried with the cover off",
    "key pole 2 welded": "the arm signal never goes away, so the next arming is refused",
}


def signals(want: Wants, fault: str = "none") -> dict[str, bool]:
    """Every signal in the chain, in the order it is made."""
    broken = FAULTS[fault]

    def s(name: str, value: bool) -> bool:
        return broken.get(name, value)

    out = {}
    out["run"] = want.key in ("run", "arm")
    out["key_arm"] = s("key_arm", want.key == "arm") and out["run"]
    out["stop_1"] = s("stop_1", not want.stop_pressed)
    out["stop_2"] = s("stop_2", not want.stop_pressed)
    out["cover_b"] = s("cover_b", want.cover_on)
    # The controller sees the key only through pole 2 itself, so it believes a welded one.
    alive = want.controller == "on" and out["key_arm"] and not want.stop_pressed and want.cover_on
    out["solid"] = s("solid", (alive or want.controller == "crashed high") and out["run"])
    out["pulse"] = s("pulse", alive)  # a stuck pin, high or low, makes no pulses
    out["gate"] = s("gate", out["solid"] and out["key_arm"] and out["stop_2"] and out["cover_b"])
    coil = out["key_arm"] and out["stop_1"] and out["pulse"]
    out["switch"] = s("switch", out["gate"])
    out["relay_1"] = s("relay_1", coil)
    out["relay_2"] = s("relay_2", coil)
    out["laser_power"] = out["run"] and out["switch"] and out["relay_1"] and out["relay_2"]
    return out


# --- a projector behind a steered mirror ----------------------------------------------------------------------
#
# Its interlock is a second board like the first, with ``mirror_axes`` set to 2 in its program. The face mask is good for
# certain angles of the glass only, and the computer says which. The board compares them with two sensors on the glass
# itself. The drive has sensors of its own, on the motors. The two never share a part.

@dataclass(frozen=True)
class MirrorFault:
    text: str
    seen_by: str
    named: tuple[str, ...]  # in the firmware's table; where there are two, whichever comes first


OWN, SILENCE = "the angles from the sensors on the glass", "no good message from the sensors on the glass"
MIRROR_FAULTS = {
    "runs away": MirrorFault("The drive pushes with all it has, whatever it is told", OWN, ("MIRROR",)),
    "sticks": MirrorFault("The glass stands still while the plan goes on", OWN, ("MIRROR",)),
    "goes to the wrong place": MirrorFault("The drive gets a wrong order, or takes a right one wrongly", OWN,
                                           ("MIRROR",)),
    "slips on its shaft": MirrorFault("The motor arrives and says so. The glass does not", OWN, ("MIRROR",)),
    "is measured wrongly by its drive": MirrorFault("The motor's sensor drifts, and the drive follows it", OWN,
                                                    ("MIRROR",)),
    "own sensors silent": MirrorFault("A cut wire", SILENCE, ("MIRROR_SILENT", "MIRROR")),
    "one own sensor in error": MirrorFault("Its magnet is gone, or too far away", SILENCE, ("MIRROR_SILENT", "MIRROR")),
    "own sensors repeat themselves": MirrorFault("Their processor sends its last message for ever", SILENCE,
                                                 ("MIRROR_SILENT", "MIRROR")),
    "own sensors frozen": MirrorFault("They always give the same angle", "the window moving on, or half a second "
                                      "without the usual tremble", ("MIRROR", "MIRROR_FROZEN")),
}


READY = Wants()
DEMANDS = {
    "stop button pressed": replace(READY, stop_pressed=True),
    "key turned to run": replace(READY, key="run"),
    "key turned to off": replace(READY, key="off"),
    "cover lifted": replace(READY, cover_on=False),
    "controller asks for off": replace(READY, controller="off"),
    "controller crashes, pins high": replace(READY, controller="crashed high"),
    "controller crashes, pins low": replace(READY, controller="crashed low"),
}


def matrix() -> dict[str, dict[str, bool]]:
    """Fault -> demand -> does the projector still have power?"""
    return {f: {d: signals(w, f)["laser_power"] for d, w in DEMANDS.items()} for f in FAULTS}


# --- wiring mistakes ------------------------------------------------------------------------------------------

FEEDS = ("PACK_F", "VMOT", "5V_SYS", "VSYS_F")  # live whenever the key is on
GROUND = "GND"


def crossed(from_socket: list[str], to_socket: list[str], turned: bool) -> dict[str, set[str]]:
    """Plug a ribbon from one socket into another, perhaps back to front: net at the head -> nets that reach it."""
    source = from_socket[::-1] if turned else from_socket
    out: dict[str, set[str]] = {}
    for a, b in zip(source, to_socket):
        if a != "NC" and b != "NC":
            out.setdefault(b, set()).add(a)
    return out


def feeds_projector(joined: dict[str, set[str]]) -> str:
    """'' if a live feed cannot reach the laser line, 'fuse' if it does but is shorted to ground, or 'LIVE'."""
    live = {n for n in joined.get("LASER_V", ()) if n in FEEDS}
    if not live:
        return ""
    return "fuse" if any(n in joined.get(GROUND, ()) for n in live) else "LIVE"


def neighbours(pins: list[str]) -> set[tuple[str, str]]:
    """Pairs of different nets on adjacent ways: what a crumb of solder or a crushed cable can join."""
    return {tuple(sorted(p)) for p in zip(pins, pins[1:]) if p[0] != p[1] and "NC" not in p}


def socket(board: str, ref: str) -> list[str]:
    return list(BOARDS[board].components[ref].pins.values())
