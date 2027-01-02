"""Spikes: the highest voltage each clamp lets through, against what every part behind it can stand.

A clamp diode does not stop a spike at its nominal voltage. The more current it has to carry, the higher the line goes.
So each line here has a current to survive as well as a clamp. Figures are the makers' data-sheet limits. None of this
has been measured: the bench test is a short circuit through each fuse with an oscilloscope on the line.
"""
from __future__ import annotations

import re
from dataclasses import dataclass

from .boards import BOARDS, Component


@dataclass(frozen=True)
class Clamp:
    """A clamp diode between two points of its data sheet: where it starts at the latest, and at its rated pulse."""

    standoff: float
    starts: float
    peak_v: float
    peak_a: float

    def volts(self, amps: float) -> float:
        return self.starts + (self.peak_v - self.starts) * amps / self.peak_a


CLAMPS = {
    "tvs_pack": Clamp(17.0, 20.9, 27.6, 108.7),  # SMDJ17A, 3 kW
    "tvs_batt": Clamp(18.0, 22.1, 29.2, 20.5),  # SMBJ18A, 600 W
    "tvs_coil": Clamp(12.0, 14.7, 19.9, 20.1),  # SMAJ12CA, 400 W, the same both ways
}


@dataclass(frozen=True)
class Line:
    clamp: tuple[str, str]  # board, reference
    amps: float
    nets: tuple[str, ...]
    why: str
    over: float = 0.0  # volts on the clamp's other end, where that is not ground

    @property
    def volts(self) -> float:
        board, ref = self.clamp
        return self.over + CLAMPS[BOARDS[board].components[ref].part].volts(self.amps)


LINES = {
    "battery": Line(("interlock", "D1"), 50.0, (
        "PACK_F", "VPACK", "VPACK_S", "VSW", "VSYS_F", "VLAS_F", "VMOT", "VSAFE_F", "LAS_SW", "LAS_S", "LAS_M", "LASER_V",
        "REV_G", "SYS_G", "SYS_D", "VKEY", "IR_P", "IR_K", "IR_SW", "MON_1P", "MON_1N", "MON_2P", "MON_2N", "MON_3"),
        "a small fuse opens at the most it can break"),
    "laser": Line(("interlock", "D7"), 3.0, ("LASER_V", "LAS_M", "MON_3"), "the laser's cable, at its fuse's rating"),
    "charge contact": Line(("contact", "D1"), 3.0, ("VDOCK", "CHG_G", "CHG_C"), "the charger is unplugged under load"),
    "dock": Line(("dock_control", "D1"), 3.0, ("CHG_F", "DOCK_OUT", "DOCK_G", "DOCK_D"), "the staff is lifted while it charges"),
    "relay coil": Line(("interlock", "D8"), 0.1, ("COIL_N",), "the coil is switched off", over=5.0),
}
PIN_OHM, PIN_MA = 10e3, 5.0  # R13, and what a pin of the controller takes below ground, by ST's data sheet


def coil_kick_ma() -> float:
    """Stop contact 1 opens while the transistor still conducts. The coil pulls the contact's end below ground, and as much
    flows out of the controller's pin D7. Without D8 across the coil nothing but a spark would limit it."""
    line = LINES["relay coil"]
    return 1000 * (line.volts - line.over) / PIN_OHM

# Highest volts to ground, or across it for a transistor, that the maker allows. Not where it works: where it breaks.
LIMITS = {
    "load_switch": 40.0,  # TPS27S100: 40 V running, 48 V for an instant
    "pfet_power": 40.0,
    "nfet_40v": 40.0,
    "nfet_small": 30.0,
    "power_monitor": 26.0,  # INA3221, at any input
    "buck_safe": 50.0, "buck_laser": 50.0, "regulator": 50.0, "buck_ring": 35.0,
    "ir_driver": 42.0,
    "ir_flood": 42.0,  # four lamps in series, fed only through that driver
    "schottky_40": 40.0,
    "motor_driver": 25.2,  # ST names no limit in volts, only a battery of up to six cells
    "ideal_diode": 65.0,
    "ldo_5v": 30.0,
}
# Resistors, wires, contacts and the clamps themselves: all far above these voltages, or made for them.
TOUGH = {"mf_hdr_2", "mf_hdr_2x2", "mf_hdr_4", "gh_hdr_4", "gh_hdr_6", "ffc20_zif", "shunt_5m", "shunt_20m", "relay", "inductor_33u", "inductor_3u9",
         "zener_15", "led_smd", "board_itself", "smd_fuse_5a", "smd_fuse_3a", "smd_fuse_1a", "main_fuse", "key_switch",
         "dock_contacts", *CLAMPS}
UNKNOWN = {"bms": "its maker gives no figure for spikes"}


def peak(net: str) -> float:
    """The highest voltage this net can reach."""
    return max((line.volts for line in LINES.values() if net in line.nets), default=0.0)


def limit(c: Component) -> float | None:
    """None where the part is safe by its nature."""
    if c.part == "smd_passives":
        volts = re.search(r"(\d+)V$", c.value)
        return float(volts[1]) if volts else None  # a resistor, or a small capacitor of 50 V as in PASSIVES_V
    return LIMITS.get(c.part)


PASSIVES_V = 50.0  # small capacitors with no voltage in their value


def table() -> list[dict]:
    """Every part with a limit on a line that can spike, the tightest first."""
    out = []
    for b in BOARDS.values():
        for c in b.components.values():
            volts = max((peak(n) for n in c.pins.values()), default=0.0)
            top = limit(c)
            if volts and top is not None:
                out.append({"board": b.name, "ref": c.ref, "part": c.part, "value": c.value, "sees": volts, "stands": top})
    return sorted(out, key=lambda r: r["stands"] - r["sees"])


def problems() -> list[str]:
    bad = [f"{r['board']}.{r['ref']} {r['value']}: sees {r['sees']:.1f} V, stands {r['stands']:g} V"
           for r in table() if r["stands"] <= r["sees"]]
    for b in BOARDS.values():
        for c in b.components.values():
            if any(peak(n) for n in c.pins.values()) and c.part not in {*LIMITS, *TOUGH, *UNKNOWN, "smd_passives"}:
                bad.append(f"{b.name}.{c.ref} {c.part}: no limit is written down")
    return bad
