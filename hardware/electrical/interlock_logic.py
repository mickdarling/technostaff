"""What has to be true for the projector to have power, and what one broken part can and cannot do.

The projector's supply passes a solid-state switch and then two relay contacts. The switch and the relay are driven by
different signals through different contacts of the same buttons. If both have failed, the controller lets go of the main
supply, and the whole staff goes dark. This module writes that down as logic, so that the tests can break every part, and
every pair of parts, and press every button.
"""
from __future__ import annotations

from dataclasses import dataclass, replace
from itertools import combinations

from .boards import ALL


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
    "cover switch A stuck closed": {"cover_a": True},
    "cover switch B stuck closed": {"cover_b": True},
    "key pole 2 welded": {"key_arm": True},
    "wire to stop contact 1 cut": {"stop_1": False},
    "wire to stop contact 2 cut": {"stop_2": False},
    "wire to cover switch B cut": {"cover_b": False},
    "wire to key pole 2 cut": {"key_arm": False},
    "3.3 V supply lost": {"gate": False, "solid": False, "pulse": False},
    "safety 5 V supply lost": {"key_arm": False, "solid": False, "pulse": False, "gate": False},
}
# The faults that would let the laser on where it should be off, and what finds each of them.
FOUND_BY = {
    "solid-state switch shorted": "voltage after the switch while the controller holds it off",
    "one relay contact welded": "mirror contact stays open",
    "both relay contacts welded": "mirror contact stays open",
    "relay coil transistor shorted": "mirror contact opens before the pulses start",
    "gate chip output stuck high": "voltage after the switch while the controller holds it off",
    "controller's switch line shorted high": "voltage after the switch while the controller holds it off",
    "stop contact 1 welded": "the two stop contacts disagree when the button is pressed",
    "stop contact 2 welded": "the two stop contacts disagree when the button is pressed",
    "cover switch A stuck closed": "no voltage after the switch when arming is tried with the cover off",
    "cover switch B stuck closed": "voltage after the switch when arming is tried with the cover off",
    "key pole 2 welded": "the arm signal never goes away, so the next arming is refused",
}


def signals(want: Wants, *faults: str) -> dict[str, bool]:
    """Every signal in the chain, in the order it is made. Of two faults that contradict each other, the worse counts."""
    stuck = [FAULTS[f] for f in faults]

    def s(name: str, value: bool) -> bool:
        forced = [f[name] for f in stuck if name in f]
        return any(forced) if forced else value

    out = {}
    out["key_arm"] = s("key_arm", want.key == "arm")
    out["stop_1"] = s("stop_1", not want.stop_pressed)
    out["stop_2"] = s("stop_2", not want.stop_pressed)
    out["cover_a"] = s("cover_a", want.cover_on)
    out["cover_b"] = s("cover_b", want.cover_on)
    # The controller sees the world only through these contacts, so it believes one that is welded. The key's pole 1 is
    # a contact of its own: it tells off from the rest.
    runs = want.controller in ("on", "off")
    asks = (want.controller == "on" and want.key != "off" and out["key_arm"] and out["stop_1"] and out["stop_2"]
            and out["cover_a"])
    out["solid"] = s("solid", asks or want.controller == "crashed high")
    out["pulse"] = s("pulse", asks)  # a stuck pin, high or low, makes no pulses
    out["gate"] = s("gate", out["solid"] and out["key_arm"] and out["stop_2"] and out["cover_b"])
    coil = out["key_arm"] and out["stop_1"] and out["pulse"]
    out["switch"] = s("switch", out["gate"])
    out["relay_1"] = s("relay_1", coil)
    out["relay_2"] = s("relay_2", coil)
    live = out["switch"] and out["relay_1"] and out["relay_2"]
    # The key only starts the main supply, and the controller holds it. It lets go a fifth of a second after it finds the
    # laser's line live against its own order.
    out["main"] = want.controller != "crashed low" and not (runs and live and not asks)
    out["laser_power"] = out["main"] and live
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


# --- a staff that may be held level ---------------------------------------------------------------------------
#
# Only for the aim mode of docs/AXIAL_FLASHLIGHT_MODE.md. The Gen 1 staff has neither grip switch nor resting place. The
# switch has two contacts, and two unlike sensors find the mirror: a magnet at its rest, and its own angle sensor.

AIM_PARTS = ("grip contact A welded", "grip contact B welded", "grip wire A cut", "grip wire B cut",
             "rest magnet sensor stuck", "grip and rest silent", "grip and rest message repeated",
             "distance ahead silent")


@dataclass(frozen=True)
class AimFault:
    text: str
    part: str  # one of AIM_PARTS, or "" if it is something that people or the mirror do
    seen_by: str
    named: tuple[str, ...]  # in the firmware's table


AIM_FAULTS = {
    "a contact welds": AimFault("It stays closed when the hand lets go", "grip contact B welded",
                                "black at once, for one open contact is enough; then the two disagree", ("GRIP",)),
    "a wire of the switch breaks": AimFault("One contact never closes", "grip wire A cut",
                                            "the two disagree as soon as somebody squeezes", ("GRIP",)),
    "the switch is taped down": AimFault("Somebody finds holding it a nuisance", "",
                                         "it was not seen open since the key was turned, so it counts for nothing",
                                         ("LEAN",)),
    "the mirror leaves its rest": AimFault("A bump, or its motor", "", "both resting sensors", ("AIM", "LEAN")),
    "a resting sensor sticks": AimFault("The magnet sensor says yes for ever", "rest magnet sensor stuck",
                                        "the mirror's own angle sensor, as soon as the mirror moves", ("AIM", "LEAN")),
    "their line breaks": AimFault("Switch and sensors are silent", "grip and rest silent",
                                  "no good message", ("AIM_SILENT",)),
    "their processor hangs": AimFault("It sends its last message for ever", "grip and rest message repeated",
                                      "the message's number stands still", ("AIM_SILENT",)),
    "nobody looks ahead": AimFault("The distance sensor on the deck fails", "distance ahead silent",
                                   "black after 0.2 s, no supply after 2 s", ("NODE",)),
    "the computer mixes up its masks": AimFault("Masks for the walls, light straight ahead", "",
                                                "every heartbeat says which way its masks are for", ("AIM",)),
    "it is swung about": AimFault("Or knocked out of the hands", "", "the gyroscope", ("SWING", "FALL")),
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


def pairs() -> dict[tuple[str, str], list[str]]:
    """Two parts broken at once -> the demands that then leave the projector with power, where there are any."""
    out = {}
    for two in combinations([f for f in FAULTS if f != "none"], 2):
        still = [d for d, w in DEMANDS.items() if signals(w, *two)["laser_power"]]
        if still:
            out[two] = still
    return out


# --- wiring mistakes ------------------------------------------------------------------------------------------

FEEDS = ("PACK_F", "VPACK_S", "VMOT", "5V_SYS", "VSYS_F")  # live whenever the key is on
GROUND = "GND"


def crossed(from_socket: list[str], to_socket: list[str], turned: bool) -> dict[str, set[str]]:
    """Join two sockets, both written in the order of the head's end: net at the head -> nets that reach it.

    ``turned``: with a ribbon of the wrong kind, whose contacts are on opposite sides at its two ends.
    """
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
    return list(ALL[board].components[ref].pins.values())
