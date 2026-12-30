"""Where the battery's power goes: rails, states, voltage drops, fuses, and how fast the laser's supply empties.

Loads are the ones the rest of the project uses (``sim.trades``). None has been measured on hardware.
"""
from __future__ import annotations

import math

from sim.trades import LOADS_W

from .harness import BY_ID, RIBBON_OHM_PER_M, WIRE

# --- the pack: 4 in series, 2 in parallel, Molicel P50B ----------------------------------------------------
SERIES, PARALLEL = 4, 2
CELL_AH, CELL_V, CELL_MAX, CELL_MIN = 5.0, 3.6, 4.2, 2.5
CELL_MOHM = 14.0  # DC resistance of a warm cell with its links, by estimate
STOP_V = 2.9  # per cell: the runtime shuts down here, above the protection board's own cut-off at 2.5
PACK_V = SERIES * CELL_V
PACK_MAX, PACK_MIN = SERIES * CELL_MAX, SERIES * CELL_MIN
PACK_STOP = SERIES * STOP_V
PACK_AH = PARALLEL * CELL_AH
PACK_WH = PACK_V * PACK_AH
CHARGE_A = 2.0

# --- supplies ---------------------------------------------------------------------------------------------
# name -> (efficiency at this load by estimate, continuous amps the module can give, volts out)
SUPPLIES = {"5V_SYS": (0.90, 5.5, 5.0), "L5V": (0.90, 3.0, 5.0), "5V_SAFE": (0.85, 0.6, 5.0), "VMOT": (1.0, 3.0, PACK_V)}

# What hangs on each rail, with the names of sim.trades. The last line of that list is three things.
RAIL = {"projector (HD309 + HDMI board)": "L5V", "compute module (CM5)": "5V_SYS", "neural accelerator (Hailo-8)": "5V_SYS",
        "camera ring (4x OV9281 + hub)": "5V_SYS", "beam-side camera (USB)": "5V_SYS", "850 nm flood ring (pulsed)": "VMOT",
        "pan + tilt gimbal drives": "VMOT", "time-of-flight ring (8, continuous)": "5V_SYS",
        "safety MCU, relay coil, fan": "5V_SAFE"}
CM5, HAILO, RING, BEAM, IR, DRIVES, TOF, SAFE, PROJ = (
    "compute module (CM5)", "neural accelerator (Hailo-8)", "camera ring (4x OV9281 + hub)", "beam-side camera (USB)",
    "850 nm flood ring (pulsed)", "pan + tilt gimbal drives", "time-of-flight ring (8, continuous)",
    "safety MCU, relay coil, fan", "projector (HD309 + HDMI board)")

# State -> share of each load, 1 being the figure in sim.trades.
STATES = {
    "Off, on the shelf": ({}, "key off; only the protection board's own trickle"),
    "Docked, key off, charging": ({}, "the charger feeds the pack; every rail is off"),
    "Idle, watching": ({CM5: 0.5, HAILO: 0.2, RING: 1, BEAM: 1, IR: 0.5, DRIVES: 0.5, TOF: 1, SAFE: 0.55},
                       "key on run: no laser supply can exist"),
    "Bench rig": ({PROJ: 1, CM5: 0.7, BEAM: 1, DRIVES: 1, TOF: 0.125, SAFE: 1}, "from a bench supply, no ring cameras"),
    "Gen 1, active sweep": ({k: 1 for k in LOADS_W}, "everything on, laser drawing"),
    "Worst minute": ({PROJ: 6.5 / 5.5, CM5: 1.7, HAILO: 1.6, RING: 1, BEAM: 1, IR: 1, DRIVES: 3, TOF: 1, SAFE: 1},
                     "every load at its peak together; used to size wire and fuses"),
    "Fault, latched off": ({CM5: 0.7, HAILO: 0.2, RING: 1, BEAM: 1, IR: 1, DRIVES: 0.2, TOF: 1, SAFE: 0.55},
                           "laser supply open in two places; the computer keeps logging"),
}


def loads(state: str) -> dict[str, float]:
    """Watts at each load."""
    share, _ = STATES[state]
    return {k: share.get(k, 0.0) * w for k, w in LOADS_W.items()}


def rails(state: str) -> dict[str, float]:
    """Watts drawn from each rail."""
    out = dict.fromkeys(SUPPLIES, 0.0)
    for k, w in loads(state).items():
        out[RAIL[k]] += w
    return out


def battery_w(state: str) -> float:
    return sum(w / SUPPLIES[r][0] for r, w in rails(state).items())


def battery_a(state: str, volts: float = PACK_V) -> float:
    return battery_w(state) / volts


def hours(state: str, usable: float = 0.85) -> float:
    w = battery_w(state)
    return PACK_WH * usable / w if w else math.inf


def table() -> list[dict]:
    out = []
    for name, (_, why) in STATES.items():
        r = rails(name)
        out.append({"state": name, **{k: round(v, 2) for k, v in r.items()}, "battery_w": round(battery_w(name), 1),
                    "a_nominal": round(battery_a(name), 2), "a_low_battery": round(battery_a(name, PACK_STOP), 2),
                    "hours": None if math.isinf(hours(name)) else round(hours(name), 1), "note": why})
    return out


# --- wires and fuses --------------------------------------------------------------------------------------
# Amps that warm a bundled wire by about 30 C, from common chassis-wiring tables, halved for a closed tube.
AMPACITY = {16: 11.0, 20: 5.5, 22: 3.5, 26: 1.7, 28: 1.0}
PLUG_AMPS = {"mf": 5.0, "gh": 1.0}
RIBBON_AMPS = 0.5  # one conductor
FUSES = {  # name -> (amps, volts, amps it can break, what it protects)
    "main": (10.0, 58.0, 1000.0, "all wiring after the cells"),
    "F1": (5.0, 125.0, 50.0, "computer branch"),
    "F2": (3.0, 125.0, 50.0, "laser branch"),
    "F3": (3.0, 125.0, 50.0, "motor and lamp branch"),
    "F4": (1.0, 125.0, 50.0, "safety board"),
}
BRANCH = {"F1": "5V_SYS", "F2": "L5V", "F3": "VMOT", "F4": "5V_SAFE"}


def branch_a(rail: str, state: str = "Worst minute", volts: float = PACK_STOP) -> float:
    return rails(state)[rail] / SUPPLIES[rail][0] / volts


def short_circuit_a() -> float:
    """What a dead short across the pack would draw."""
    return PACK_MAX / (SERIES / PARALLEL * CELL_MOHM / 1000)


def wire_ohm(cable: str, net: str) -> float:
    """One way, all wires of that net together."""
    c = BY_ID[cable]
    metres = c.length() / 1000
    ohm = [RIBBON_OHM_PER_M * metres for n in c.nets if n == net] + [WIRE[g][0] * metres for n, g in c.wires if n == net]
    return 1 / sum(1 / r for r in ohm)


def laser_drop(volts: float = PACK_STOP) -> dict[str, float]:
    """Volts lost between the battery and the head's own 5 V supply, and what would be lost at 5 V instead."""
    watts = LOADS_W[PROJ] * 6.5 / 5.5
    parts = {"solid-state switch": 0.080, "shunt": 0.020, "two relay contacts": 0.060, "four plugs": 0.040,
             "W09": wire_ohm("W09", "LASER_V") + wire_ohm("W09", "GND"),
             "ribbon S": wire_ohm("W20", "LASER_V") + wire_ohm("W20", "GND")}
    amps, direct = watts / SUPPLIES["L5V"][0] / volts, watts / 5.0
    return {"ohm": sum(parts.values()), "amps": amps, "drop": amps * sum(parts.values()),
            "share": amps * sum(parts.values()) / volts, "drop_if_sent_at_5_v": direct * sum(parts.values())}


# --- how fast the projector loses its supply ----------------------------------------------------------------
CAP_BEFORE, CAP_AFTER = 20e-6, 47e-6  # farads on the head board, before and after its 5 V supply
CAP_MODULE = 470e-6  # inside the projector's own board: a guess, to be measured
BUCK_DROPS_OUT = 5.6  # volts in, below which 5 V falls
MODULE_DARK = 4.0  # volts at which the projector is taken to stop: a guess, to be measured


def supply_decay_ms(volts: float = PACK_MAX, watts: float = LOADS_W[PROJ], module_farads: float = CAP_MODULE) -> float:
    """From the switch opening to the projector's supply falling below the voltage it is taken to need."""
    before = 0.5 * CAP_BEFORE * (volts ** 2 - BUCK_DROPS_OUT ** 2) / (watts / SUPPLIES["L5V"][0])
    after = 0.5 * (CAP_AFTER + module_farads) * (5.0 ** 2 - MODULE_DARK ** 2) / watts
    return 1000 * (before + after)


SWITCH_OFF_MS = 0.25  # solid-state switch: 80 us to react, then at least 0.1 V/us
RELAY_OFF_MS = 15.0  # release with the coil clamped at 20 V, by estimate from the data sheet's figure
PUMP_MS = 1000 * 47e3 * 100e-9 * math.log(2.8 / 0.65)  # the charge pump sagging below the transistor's least threshold
MCU_TICK_MS = 1.0


def dark_ms(path: str, module_farads: float = CAP_MODULE) -> float:
    """From the controller deciding, or the button moving, to no supply at the projector."""
    first = {"switch": MCU_TICK_MS + SWITCH_OFF_MS, "stop button": SWITCH_OFF_MS,
             "relay alone": MCU_TICK_MS + PUMP_MS + RELAY_OFF_MS, "stop button, relay alone": RELAY_OFF_MS}[path]
    return first + supply_decay_ms(module_farads=module_farads)
