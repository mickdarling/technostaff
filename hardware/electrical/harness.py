"""Every cable in the staff: what it joins, how thick, how long, and what is crimped on each end.

Lengths are not typed in. Each cable has a route up the shaft, and the heights come from the CAD dimensions, so moving
a part moves the cut length. The staff to order has the thermal spine; the plain shaft is worked out beside it.

``CABLES`` is the staff with the closed head. ``CROWN_CABLES`` is the same staff with the open crown, the one to build: nothing in the shaft
changes, except that the video cable goes on to the projector.
"""
from __future__ import annotations

import math
from collections.abc import Sequence
from dataclasses import dataclass, field, replace

from cad.assembly import dims

from .boards import ALL, NC, RIBBON_SAFE, RIBBON_WORK

# AWG -> (ohm per metre at 20 C, outside diameter mm, grams per metre). Thin-wall hook-up wire, from makers' tables, by
# estimate. The plugs set the limits: Micro-Fit takes 20 AWG up to 1.85 mm over the insulation, GH takes 26 to 30 AWG.
WIRE = {16: (0.0132, 3.0, 19.0), 20: (0.0333, 1.8, 7.5), 22: (0.0530, 1.6, 5.0), 26: (0.1340, 1.0, 2.1),
        28: (0.2130, 0.9, 1.5)}
RIBBON_OHM_PER_M = 1.15  # one conductor of a 0.5 mm ribbon, 0.3 x 0.05 mm of copper
RIBBON_STOCK_MM = 800  # sold in fixed lengths; it cannot be cut
COLOURS = {"GND": "black", "PACK_F": "red", "VPACK_S": "red", "CELL_4": "red", "CELL_0": "black", "VSYS_F": "red", "VMOT": "yellow",
           "LASER_V": "violet", "L5V": "violet", "5V_SYS": "orange", "3V3_SAFE": "orange", "5V_SAFE": "orange", "3V3_TOF": "orange",
           "ARM_5V": "brown", "LASER_ON_N": "violet"}
SPARE_COLOURS = ("white", "blue", "green", "grey", "white/blue", "white/green", "white/brown", "white/red")

# connector family -> (part key of the housing for n ways, part key of the contact)
PLUGS = {"mf": ("mf_hsg_{n}", "mf_contact"), "mf2": ("mf_hsg_2x2", "mf_contact"), "gh": ("gh_hsg_{n}", "gh_contact")}


@dataclass(frozen=True)
class End:
    at: str  # board.ref, as in boards.py
    how: str  # mf, mf2 (two rows), gh, solder, or the part key of a ready-made plug
    height: str  # name in heights()
    skip: int = 0  # ground pins of a shared plug that another cable has taken


@dataclass(frozen=True)
class Cable:
    id: str
    name: str
    a: End
    b: End
    wires: tuple[tuple[str, int], ...]  # (net, AWG), one per conductor; empty for a ready-made cable
    slack: int  # mm: service loop, bends and stripping, both ends together
    part: str = ""  # a ready-made cable's key in the master parts list
    od: float = 0.0  # outside diameter of a ready-made cable, mm
    grams: float = 0.0  # the whole ready-made cable
    group: str = "trunk"  # trunk: along the shaft; head; battery; ring; dock
    strain: str = ""
    note: str = ""
    nets: tuple[str, ...] = field(default=())  # what a ready-made cable carries, for the netlist check
    stock_mm: int = 0  # a ready-made cable comes in this length

    def length(self, option: str = "spine") -> int:
        """Cut length in mm, rounded up to the next centimetre."""
        z = heights(option)
        return int(math.ceil((abs(z[self.a.height] - z[self.b.height]) + self.slack) / 10.0) * 10)

    def diameter(self) -> float:
        """Of the tied bundle of its own conductors."""
        if self.od:
            return self.od
        return math.sqrt(sum(WIRE[g][1] ** 2 for _, g in self.wires) / 0.75)

    def mass(self, option: str = "spine") -> float:
        """Grams, with its plugs."""
        plugs = sum(0.35 * len(self.wires) if e.how in PLUGS else 0.0 for e in (self.a, self.b))
        return self.grams + plugs + sum(WIRE[g][2] for _, g in self.wires) * self.length(option) / 1000


def heights(option: str = "spine") -> dict[str, float]:
    """Height above the floor of everything a cable can end at, mm."""
    if option == "crown":
        return _crown_heights()
    d = dims(option)
    safety = d["safety_z"]
    return {
        "contact": d["tip_t"] + d["contact_t"], "cells": d["battery_z"] + d["battery_len"],
        "pack_top": safety - 5, "bms": safety + 100, "board_low": safety + 16, "board_top": safety + 118,
        "sys_buck": d["compute_z"] + 115, "cm5": d["compute_z"] + 40, "cm5_top": d["compute_z"] + 70,
        "fan": d["compute_z"] + 180, "key": d["key_z"], "stop": d["stop_z"], "ring": d["tube_top_z"] + 30,
        "hub": d["tube_top_z"] + 60, "imu": d["ring_z"] + 10, "tof": d["tof_z"], "lamps": d["ring_z"] - 9,
        "pan": d["pan_z"] + 10, "head": d["head_z"] + 8, "camera": d["head_z"] + 31, "filter": d["tilt_z"] - 44,
        "projector": d["tilt_z"] - 80, "tilt": d["tilt_z"], "cover": d["head_z"] + 6, "floor": 0.0, "box": 0.0,
    }


def _crown_heights() -> dict[str, float]:
    """The staff to order, with the open crown on it."""
    d = dims("crown")
    drum = d["tilt_z"] + d["oc_floor"] + d["oc_floor_t"]
    head = d["deck_z"] - d["base_t"] - 3 - d["head_board"][2]
    return heights("spine") | {
        "ring_top": d["tube_top_z"] + 45, "head": head + 20, "head_low": head + 2, "filter": d["tilt_z"] + d["oc_rim"] + 6,
        "cover": d["tilt_z"] + d["oc_rim"] - 11, "drum": drum + 5, "pan": drum - 20, "deck": d["oc_deck_z"] + d["oc_deck_t"] + 6,
        "neck_fan": d["pan_z"] + d["oc_vent_z"][0]}


def _w(nets: str, gauge: int) -> tuple[tuple[str, int], ...]:
    return tuple((n, gauge) for n in nets.split())


HEAD10 = "3V3_SAFE GND PD_A PD_B COVER_A COVER_B FILTER_OK HEAD_T LASER_ON_N NODE_TX"
SAFE_NOTE = "carries what the safety board trusts: keep it out of the computer's bundle"
E = End

CABLES: list[Cable] = [
    # --- battery bay ---
    Cable("W01", "Main fuse to the protection board", E("fuse.X1", "solder", "pack_top"), E("bms.X1", "solder", "bms"),
          _w("PACK_F", 16), 60, group="battery", strain="tie at the top disc of the upper sled",
          note="the blade fuse sits within 60 mm of the cells; push it in last"),
    Cable("W49", "Battery plus to the main fuse", E("pack.X1", "solder", "pack_top"), E("fuse.X1", "solder", "pack_top"),
          _w("CELL_4", 16), 60, group="battery", strain="sleeve the joint; nothing before the fuse may chafe",
          note="the only unfused wire in the staff: keep it as short as it will go"),
    Cable("W02", "Battery minus", E("pack.X1", "solder", "pack_top"), E("bms.X1", "solder", "bms"),
          _w("CELL_0", 16), 110, group="battery", strain="tie at the top disc of the upper sled"),
    Cable("W03", "Cell taps", E("pack.X1", "solder", "cells"), E("bms.X1", "solder", "bms"),
          _w("CELL_1 CELL_2 CELL_3", 28), 90, group="battery", strain="in the flat back channel, taped",
          note="connect last, lowest cell first; use the plug that comes with the protection board"),
    Cable("W04", "Charging lead", E("contact.J1", "mf", "contact"), E("interlock.J1", "mf2", "board_low", 1),
          _w("VPACK_S GND", 20), 120, group="battery",
          strain="60 mm loop above the ferrule, so the ferrule comes off with the plug in reach",
          note="shares its upper plug with W05. It lands behind the current shunt, so the charge is counted"),
    Cable("W50", "Dock voltage sense", E("contact.J1", "mf", "contact"), E("interlock.J9", "gh", "board_low"),
          _w("VDOCK", 28), 120, group="battery", strain="with W04"),
    Cable("W51", "Dock identity", E("contact.J1", "mf", "contact"), E("charge_stat.X1", "solder", "cells"),
          _w("DOCK_ID", 28), 90, group="battery", strain="with W04",
          note="ends at the thermostat between the cells; its other side joins the ground wire of W06"),
    Cable("W05", "Supply to the safety board", E("bms.X1", "solder", "bms"), E("interlock.J1", "mf2", "board_low"),
          _w("PACK_F GND", 20), 60, group="battery", strain="tie to the sled web"),
    Cable("W06", "Battery temperature", E("battery_ntc.X1", "solder", "cells"), E("interlock.J9", "gh", "board_low"),
          _w("BAT_T GND", 28), 90, group="battery", strain="in the flat back channel, taped"),
    # --- up the shaft ---
    Cable("W07", "Battery feed to the computer's supply", E("interlock.J2", "mf", "board_top"),
          E("sys_buck.X1", "solder", "sys_buck"), _w("VSYS_F GND", 20), 80,
          strain="cable anchor in the compute sled's lower disc"),
    Cable("W08", "Motor supply", E("interlock.J3", "mf", "board_top"), E("ring.J3", "mf", "ring"), _w("VMOT GND", 20),
          120, strain="saddle ties at 700, 905, 1120 and 1300 mm"),
    Cable("W09", "Laser supply", E("interlock.J4", "mf", "board_top"), E("ring.J2", "mf", "ring"),
          _w("LASER_V GND", 20), 120, strain="own braided sleeve, full length; same ties as W08",
          note="a separate sleeve, because a chafed motor wire touching this one would go round the interlock"),
    Cable("W10", "Safety signals from the head", E("interlock.J7", "gh", "board_top"), E("ring.J4", "gh", "ring"),
          _w(HEAD10, 28), 120, strain="same ties as W08", note=SAFE_NOTE),
    Cable("W11", "Emergency stop", E("interlock.J5", "gh", "board_top"), E("estop.X1", "solder", "stop"),
          _w("ARM_5V COIL_P ARM_5V ESTOP2_OK", 26), 130, strain="60 mm loop at the button",
          note="four wires, two contacts; the two pairs are twisted apart from each other"),
    Cable("W12", "Key switch", E("interlock.J6", "gh", "board_top"), E("key.X1", "solder", "key"),
          _w("VKEY KEY_RUN 5V_SAFE ARM_5V", 26), 130, strain="60 mm loop at the switch"),
    Cable("W13", "Heartbeat link", E("interlock.J8", "gh", "board_top"), E("computer.X1", "header", "cm5_top"),
          _w("GND LINK_TX LINK_RX", 28), 90, strain="cable anchor in the compute sled's lower disc",
          note="the computer end is a 0.1 inch female header"),
    Cable("W14", "5 V to the computer", E("sys_buck.X1", "solder", "sys_buck"), E("computer.X1", "header", "cm5_top"),
          _w("5V_SYS 5V_SYS GND GND", 22), 70, strain="tie to the sled web", note="two wires each way: 3.4 A"),
    Cable("W15", "5 V to the camera ring", E("sys_buck.X1", "solder", "sys_buck"), E("ring.J7", "mf", "ring"),
          _w("5V_SYS GND", 20), 120, strain="same ties as W08"),
    Cable("W16", "Serial ports to the ring", E("computer.X1", "header", "cm5_top"), E("ring.J5", "gh", "ring"),
          _w("GND PAN_TX PAN_RX TILT_TX TILT_RX NODE_RX IMU_TX DECK_TX DECK_RX", 28), 120, strain="same ties as W08",
          note="the last two are for the deck of the open crown: with today's head they lead nowhere, but they cannot be "
               "added later. One ground wire is enough, for W15 and W18 bring two more"),
    Cable("W17", "Video to the ring", E("computer.X1", "ready-made", "cm5_top"), E("pan_flex_video", "ready-made", "ring"),
          (), 90, part="hdmi_slim", od=3.6, grams=28, strain="saddle ties; 25 mm bend radius at both plugs",
          note="thin HDMI cable, sold as 3 ft; joins the 20-way ribbon at its plug-in end board", nets=("HDMI",), stock_mm=914),
    Cable("W18", "Beam camera data", E("computer.X1", "header", "cm5"), E("ring.J6", "gh", "ring"),
          _w("CAM_DM CAM_DP GND", 28), 130, strain="same ties as W08",
          note="data pair twisted, 10 mm lay, with the ground; no 5 V, which comes from W15"),
    Cable("W19", "Ring camera data", E("computer.X1", "ready-made", "cm5_top"), E("camera_hub", "ready-made", "hub"), (),
          0, part="hdmi_slim_aa", od=3.6, grams=28, strain="same ties as W08",
          note="a second thin HDMI cable, used only as wire between two camera-ribbon adapters: a bare ribbon is not "
               "advised past 0.5 m. Label both ends: it is not video", nets=("CSI",), stock_mm=914),
    # --- through the turning joint ---
    *[Cable(i, name, E(f"ring.{j}", "ribbon", "ring"), E(f"head.{j}", "ribbon", "head"), (), 610, part="ribbon_20",
            od=0.0, grams=8, group="head", stock_mm=RIBBON_STOCK_MM,
            strain="clamped at the pan housing floor and under the head base; 570 mm of it is the spiral",
            note=f"20 ways, 0.5 mm, contacts on the same side at both ends, so way 1 goes to way 20; paint both ends {colour}",
            nets=tuple(nets))  # as the head counts them
      for i, name, j, nets, colour in (("W20", "Ribbon S: laser and safety", "J1", RIBBON_SAFE, "violet"),
                                       ("W48", "Ribbon W: motors and camera", "J20", RIBBON_WORK, "yellow"))],
    Cable("W21", "Ribbon V: video", E("pan_flex_video", "ribbon", "ring"), E("projector.X1", "ribbon", "head"),
          (), 610, part="hdmi_ffc", od=0.0, grams=12, group="head", strain="lies on the other two all the way",
          note="with its two plug-in end boards; its length limit at 720p60 is a bench test", nets=("HDMI",),
          stock_mm=RIBBON_STOCK_MM),
    # --- head ---
    Cable("W22", "Projector supply", E("head.J2", "gh", "head"), E("projector.X1", "usb_c_tail", "projector"),
          _w("L5V L5V GND GND", 26), 60, group="head", strain="tie to the cradle",
          note="ends in a USB-C plug tail; two wires each way because the plugs at J2 carry 1 A a pin"),
    Cable("W23", "Projector control", E("head.J3", "gh", "head"), E("projector.X1", "solder", "projector"),
          _w("LASER_ON_N GND", 28), 60, group="head", strain="tie to the cradle"),
    Cable("W24", "Beam camera", E("head.J4", "gh", "head"), E("beam_camera.X1", "camera plug", "camera"),
          _w("5V_SYS CAM_DM CAM_DP GND", 28), 90, group="head", strain="tie to the camera bracket"),
    Cable("W25", "Tilt driver", E("head.J5", "gh", "head"), E("tilt_driver.X1", "solder", "head"),
          _w("VMOT GND TILT_TX TILT_RX", 26), 80, group="head", strain="tie to the head base"),
    Cable("W26", "Tilt motor phases", E("tilt_driver.X1", "solder", "head"), E("tilt_motor.X1", "solder", "tilt"),
          _w("TILT_U TILT_V TILT_W", 26), 90, group="head", strain="tie to the yoke arm",
          note="the motor's own leads, if they reach"),
    Cable("W27", "Tilt encoder", E("tilt_driver.X1", "solder", "head"), E("tilt_encoder.X1", "solder", "tilt"),
          _w("VENC_TILT GND TILT_ENC_A TILT_ENC_B TILT_ENC_Z", 28), 160, group="head",
          strain="tie to the bearing-side yoke arm; cross the head base away from W26"),
    Cable("W28", "Photodiode A", E("head.J6", "gh", "head"), E("photodiode_a.X1", "solder", "filter"),
          _w("3V3_SAFE PDK_A", 28), 60, group="head", strain="glue in the filter holder's groove", note="twisted"),
    Cable("W29", "Photodiode B", E("head.J7", "gh", "head"), E("photodiode_b.X1", "solder", "filter"),
          _w("3V3_SAFE PDK_B", 28), 60, group="head", strain="glue in the filter holder's groove", note="twisted"),
    Cable("W30", "Cover switches", E("head.J8", "gh", "head"), E("cover.X1", "solder", "cover"),
          _w("3V3_SAFE COVER_A COVER_B", 28), 100, group="head", strain="glue in the head base's pocket"),
    Cable("W31", "Filter sensor", E("head.J9", "gh", "head"), E("filter_eye.X1", "solder", "filter"),
          _w("3V3_SAFE FILTER_LED FILTER_OK GND", 28), 60, group="head", strain="glue in the filter holder's groove"),
    # --- camera ring ---
    # Four share a plug. Its one supply pin feeds the first of them, and each passes the supply on to the next.
    *[Cable(f"W{32 + k}", f"Distance sensor {k}", E(f"ring.J{8 + k // 4}", "gh", "ring"), E(f"tof{k}.X1", "solder", "tof"),
            _w(("" if k % 4 else "3V3_TOF GND ") + f"TOF{k}_SDA TOF{k}_SCL", 28), 60, group="ring",
            strain="through the pan housing floor", note="" if k % 4 else "brings the supply for four sensors")
      for k in range(8)],
    *[Cable(f"W{53 + n}", f"Supply, distance sensor {k} to {k + 1}", E(f"tof{k}.X1", "solder", "tof"),
            E(f"tof{k + 1}.X1", "solder", "tof"), _w("3V3_TOF GND", 28), 50, group="ring", strain="glue to the wall between the two",
            note="two wires in one hole: twist them before soldering. If one breaks, the sensors after it fall silent, and the "
                 "staff goes dark")
      for n, k in enumerate((0, 1, 2, 4, 5, 6))],
    Cable("W40", "Motion sensor", E("ring.J16", "gh", "ring"), E("imu.X1", "solder", "imu"),
          _w("3V3_NODE GND IMU_SCK IMU_MOSI IMU_MISO IMU_CS", 28), 40, group="ring", strain="tie to the camera core"),
    Cable("W41", "Pan driver", E("ring.J17", "gh", "ring"), E("pan_driver.X1", "solder", "ring"),
          _w("VMOT GND PAN_TX PAN_RX", 26), 80, group="ring", strain="tie to the hub board's edge"),
    Cable("W42", "Pan motor and its encoder", E("pan_driver.X1", "solder", "ring"), E("pan_motor.X1", "solder", "pan"),
          (*_w("PAN_U PAN_V PAN_W", 26), *_w("VENC_PAN GND PAN_ENC_CS PAN_ENC_CLK PAN_ENC_MISO", 28)), 60,
          group="ring", strain="tie under the motor",
          note="the encoder's data-in is joined to its supply at the motor"),
    Cable("W43", "Infrared lamps", E("ring.J18", "gh", "ring"), E("lamps.X1", "solder", "lamps"), _w("IR_P IR_K", 26),
          200, group="ring", strain="in the collar's inner groove", note="one loop round the four lamps, in series"),
    # --- computer bay ---
    Cable("W44", "Fan", E("computer.X1", "header", "cm5"), E("fan.X1", "solder", "fan"), _w("5V_SYS FAN_PWM", 28), 40,
          group="trunk", strain="tie to the sled web"),
    Cable("W45", "Antenna", E("computer.X1", "ready-made", "cm5_top"), E("antenna", "ready-made", "ring"), (), 60,
          part="antenna_extension", od=1.4, grams=4, strain="same ties as W08",
          note="the shaft is a metal or carbon tube, so the antenna goes in the plastic camera ring", nets=("RF",), stock_mm=914),
    # --- floor ---
    Cable("W46", "Dock lead", E("dock_control.J2", "gh", "box"), E("dock_pins.X1", "solder", "floor"),
          _w("DOCK_OUT DOCK_OUT GND GND DOCK_ID SEAT_SW", 26), 600, group="dock",
          strain="cable gland in the dock's base", note="leaves through the gap in the rubber ring"),
    Cable("W47", "Charger lead", E("charger.X1", "charger plug", "floor"), E("dock_control.J1", "mf", "box"),
          _w("CHG_IN GND", 20), 150, group="dock", strain="cable gland in the box",
          note="a short tail with a socket for the charger's own plug"),
]
BY_ID = {c.id: c for c in CABLES}

# --- the open crown -------------------------------------------------------------------------------------------
#
# Projector, filter and head board stand in the closed neck, so the laser's supply ends there. One ribbon goes on, up a
# fin: motors, a USB camera, a serial port. Nothing on the fins can light the laser.

_R = {k: BY_ID[k] for k in ("W17", "W20", "W48", "W22", "W23", "W24", "W25", "W26", "W27", "W28", "W29", "W30", "W31", "W41", "W42")}
LID_LOOP = "loop of 120 mm in the neck, so that the lid can be laid beside it"
TWIST = 40  # mm of the tilt motor's wires that hang free in the hollow pan motor and twist when it turns
MOTOR_HOLE = 8.6  # mm, by iFlight's page. It does not say whether the sensor's case leaves the hole open
CROWN_CABLES: list[Cable] = [c for c in CABLES if c.id not in _R and c.id != "W21"] + [
    replace(_R["W17"], name="Video to the projector", b=E("projector.X1", "ready-made", "projector"), part="hdmi_slim_6ft",
            grams=48, stock_mm=1829, strain="saddle ties; what is too long lies in the neck as a coil, 60 mm across",
            note="thin HDMI cable, 6 ft: the 3 ft one ends 0.2 m short. Feed the mini plug down through the cradle; the "
                 "full-size one does not pass"),
    replace(_R["W20"], a=E("ring.J1", "ribbon", "ring_top"), b=E("head.J1", "ribbon", "head_low"), slack=40, part="ribbon_20_short",
            grams=2, stock_mm=200, strain="one tie at the camera core"),
    replace(_R["W48"], name="Ribbon W: motors, deck camera, deck sensor", a=E("ring.J20", "ribbon", "ring_top"),
            b=E("crown.J20", "ribbon", "drum"), slack=120,
            strain="flat on the rear right fin, the one that is not hollow, under black film; what is too long is folded in the neck"),
    replace(_R["W22"], strain="tie to the cradle"),
    replace(_R["W23"], strain="tie to the cradle"),
    replace(_R["W28"], slack=180, strain=LID_LOOP), replace(_R["W29"], slack=180, strain=LID_LOOP),
    replace(_R["W31"], slack=180, strain=LID_LOOP),
    replace(_R["W30"], name="Lid switches", slack=100, strain="glue to the wall of the neck, after both have been tried"),
    replace(_R["W41"], a=E("crown.J1", "gh", "drum"), b=E("pan_driver.X1", "solder", "drum"), slack=90, group="head",
            strain="strapped to the hub with the driver"),
    replace(_R["W42"], a=E("pan_driver.X1", "solder", "drum"), group="head", strain="tie to the driver's strap"),
    replace(_R["W25"], a=E("crown.J2", "gh", "drum"), b=E("tilt_driver.X1", "solder", "drum"), slack=90,
            strain="strapped to the hub with the driver"),
    replace(_R["W26"], a=E("tilt_driver.X1", "solder", "drum"), slack=120, strain="loose inside the hollow pan motor: it twists there "
            "by 175 degrees each way. Tie above the motor and under the yoke, with 5 mm to spare and the mirror "
            "half way between its stops, facing the front left fin", note=""),
    replace(_R["W27"], a=E("tilt_driver.X1", "solder", "drum"), slack=140, strain="with W26"),
    replace(_R["W24"], name="Deck camera", a=E("crown.J3", "gh", "drum"), b=E("beam_camera.X1", "camera plug", "deck"), slack=130,
            strain="through a slot in the deck; tie to the camera's post",
            note="the camera that stands beside the projector in today's head"),
    Cable("W52", "Fan in the neck", E("head.J10", "gh", "head"), E("crown_fan.X1", "solder", "neck_fan"), _w("FAN_5V GND", 28),
          70, group="head", strain="down through the cradle's front opening, with black foam round it",
          note="the fan's own leads are long enough: put the plug on them. Red is plus"),
]
CROWN_BY_ID = {c.id: c for c in CROWN_CABLES}
CROWN_CHANGED = [c for c in CROWN_CABLES if BY_ID.get(c.id) != c]
EMPTY = {  # sockets that nothing is plugged into, with the open crown
    "head.J20": "ribbon W goes on to the crown board", "head.J4": "the camera is on the deck",
    "head.J5": "the tilt driver is in the hub", "ring.J17": "the pan driver is in the hub",
    "crown.J4": "free, for a sensor of your choice"}


def twist_takes(degrees: float = 175.0) -> float:
    """Millimetres by which the tilt motor's bundle gets shorter when the mirror turns this far."""
    return math.hypot(TWIST, math.radians(degrees) * 0.5 * twisting()) - TWIST


def twisting() -> float:
    """Diameter of the bundle that hangs in the pan motor, mm."""
    return math.sqrt(sum(WIRE[g][1] ** 2 for k in ("W26", "W27") for _, g in CROWN_BY_ID[k].wires) / FILL)


# Ends that are not boards: couplers and ready-made parts.
LOOSE = {"pan_flex_video": "HDMI to 20-way ribbon coupler, in the camera ring", "camera_hub": "four-camera hub board",
         "antenna": "antenna in the plastic camera ring"}


def pin_of(end: str, net: str, nth: int) -> str:
    """The ``nth`` pin of one connector or module that carries a net."""
    board, ref = end.split(".")
    pins = [p for p, n in ALL[board].components[ref].pins.items() if n == net]
    return pins[min(nth, len(pins) - 1)] if pins else ""


def conductors(cable: Cable) -> list[dict]:
    """One row for each wire, with the pin at both ends and a colour nothing else in the cable has."""
    rows, used, spare = [], {}, iter(SPARE_COLOURS)
    for net, gauge in cable.wires:
        nth = used.get(net, 0)
        used[net] = nth + 1
        rows.append({"net": net, "awg": gauge, "colour": COLOURS.get(net) or next(spare),
                     "from_pin": pin_of(cable.a.at, net, nth + cable.a.skip),
                     "to_pin": pin_of(cable.b.at, net, nth + cable.b.skip)})
    return rows


def first_user(at: str, cables: Sequence[Cable] = CABLES) -> str:
    """Several cables can share one plug. The first one in the list brings the housing."""
    return next(c.id for c in cables for e in (c.a, c.b) if e.at == at)


def plug_parts(end: End, cable: Cable, cables: Sequence[Cable] = CABLES) -> list[tuple[str, int]]:
    """Part keys and counts for one end of a cable."""
    if end.how == "usb_c_tail":
        return [("usb_c_tail", 1)]
    if end.how not in PLUGS:
        return []
    board, ref = end.at.split(".")
    if not ALL[board].made:
        return []  # the module's own plug
    ways = len(ALL[board].components[ref].pins)
    housing, contact = PLUGS[end.how]
    body = [(housing.format(n=ways), 1)] if first_user(end.at, cables) == cable.id else []
    return [*body, (contact, len(cable.wires))]


def rows(option: str = "spine", some: Sequence[Cable] | None = None) -> list[dict]:
    """The cut list: one row per conductor, or one per ready-made cable."""
    out = []
    every = CROWN_CABLES if option == "crown" else CABLES
    for c in every if some is None else some:
        base = {"cable": c.id, "name": c.name, "from": c.a.at, "to": c.b.at, "group": c.group,
                "length_mm": c.length(option),
                **({} if option == "crown" else {"length_plain_shaft_mm": c.length("")}),
                "from_parts": _parts(c.a, c, every), "to_parts": _parts(c.b, c, every), "strain_relief": c.strain, "note": c.note}
        if not c.wires:
            out.append({**base, "wire": 1, "net": "+".join(dict.fromkeys(n for n in c.nets if n != NC)), "awg": "",
                        "colour": "", "from_pin": "all", "to_pin": "all", "part": c.part})
            continue
        for i, w in enumerate(conductors(c), 1):
            out.append({**base, "wire": i, **w, "part": f"wire_{w['awg']}"})
    return out


def _parts(end: End, cable: Cable, cables: Sequence[Cable] = CABLES) -> str:
    parts = plug_parts(end, cable, cables)
    return "; ".join(f"{n} x {p}" for p, n in parts) if parts else end.how


COLUMNS = ("cable", "wire", "name", "group", "net", "from", "from_pin", "to", "to_pin", "part", "awg", "colour",
           "length_mm", "length_plain_shaft_mm", "from_parts", "to_parts", "strain_relief", "note")
CROWN_COLUMNS = tuple(c for c in COLUMNS if c != "length_plain_shaft_mm")


# --- does it fit in the shaft? ----------------------------------------------------------------------------

FILL = 0.6  # round wires tied by hand fill about this much of the circle round them


def passing(z: float, option: str = "spine") -> list[Cable]:
    """The round cables that cross a height inside the shaft."""
    h = heights(option)
    out = []
    for c in CABLES:
        low, high = sorted((h[c.a.height], h[c.b.height]))
        if c.group in ("trunk", "battery") and low < z < high and c.diameter():
            out.append(c)
    return out


def loom(c: Cable) -> str:
    """Which of the two bundles in the shaft a cable belongs to: the interlock's own, or the computer's."""
    return "safety" if c.group == "trunk" and c.a.at.startswith("interlock.") else "work" if c.group == "trunk" else ""


def bundle(z: float, option: str = "spine", name: str = "") -> float:
    """Diameter of the tied bundle at a height, mm. All of them together unless one is named."""
    cables = [c for c in passing(z, option) if name in ("", loom(c))]
    area = sum(WIRE[g][1] ** 2 for c in cables for _, g in c.wires)
    area += sum(c.od ** 2 for c in cables if not c.wires)
    return math.sqrt(area / FILL)


def wire_metres(option: str = "spine") -> dict[int, float]:
    """Metres of each gauge, before any spare."""
    out: dict[int, float] = {}
    for c in CABLES:
        for _, g in c.wires:
            out[g] = out.get(g, 0.0) + c.length(option) / 1000
    return {g: round(v, 2) for g, v in sorted(out.items())}


def mass(option: str = "spine", groups: tuple[str, ...] = ("trunk", "battery", "head", "ring")) -> float:
    """Grams of wiring carried in the staff."""
    return sum(c.mass(option) for c in (CROWN_CABLES if option == "crown" else CABLES) if c.group in groups)
