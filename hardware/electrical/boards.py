"""The circuit boards and the bought modules, as data: every part, every pin, and the net each pin is on.

This is the only place where connections are written down. The netlist, the schematics, the pin tables and the board
parts lists are generated from it, and the tests read it to check that the laser cannot come on by accident.

A net name means the same net everywhere in the staff. ``NC`` marks a pin that is left open on purpose.
"""
from __future__ import annotations

from dataclasses import dataclass, field

NC = "NC"


@dataclass(frozen=True)
class Component:
    """``part`` is a key in procurement/master_bom.csv; ``value`` is what gets printed on the schematic."""

    ref: str
    part: str
    value: str
    pins: dict[str, str]
    why: str = ""


@dataclass
class Board:
    name: str
    title: str
    size_mm: tuple[float, float]  # width, height; one number twice for a round board
    layers: int
    where: str
    made: bool = True  # False for a bought module, which appears in the netlist but not in the board order
    components: dict[str, Component] = field(default_factory=dict)

    def add(self, ref: str, part: str, value: str, why: str = "", **pins: str) -> None:
        """Pins named with digits are given as p1, p2 and so on, because Python wants names."""
        assert ref not in self.components, ref
        named = {(k[1:] if k[0] == "p" and k[1:].isdigit() else k): v for k, v in pins.items()}
        self.components[ref] = Component(ref, part, value, named, why)

    def two(self, ref: str, part: str, value: str, a: str, b: str, why: str = "") -> None:
        self.add(ref, part, value, why, p1=a, p2=b)

    def plug(self, ref: str, part: str, value: str, nets: str, why: str = "") -> None:
        """A connector: nets in pin order, separated by spaces."""
        self.components[ref] = Component(ref, part, value, {str(i): n for i, n in enumerate(nets.split(), 1)}, why)


def _interlock() -> Board:
    """The safety board. Everything that can switch the laser on is here, and the computer is not."""
    b = Board("interlock", "Interlock and distribution board", (39, 100), 4, "safety sled, facing the beam side")
    # Battery in: clamp, reverse polarity, measurement, master switch.
    b.plug("J1", "mf_hdr_2x2", "PACK", "PACK_F GND VPACK_S GND",
           "two rows. Pins 1, 2: from the protection board, through the main fuse. Pins 3, 4: charge from the ferrule, "
           "which joins behind the shunt")
    b.two("D1", "tvs_pack", "SMDJ17A", "PACK_F", "GND", "holds a spike under 25 V when a small fuse opens on a short")
    b.add("Q1", "pfet_power", "AO4485", "reverse polarity: conducts only the right way round",
          p1="VPACK", p2="VPACK", p3="VPACK", p4="REV_G", p5="PACK_F", p6="PACK_F", p7="PACK_F", p8="PACK_F")
    b.two("R1", "smd_passives", "100k", "REV_G", "GND")
    b.two("D2", "zener_15", "15 V", "VPACK", "REV_G", "keeps the gate inside its limit; cathode on VPACK")
    b.two("R2", "shunt_5m", "5 mohm", "VPACK", "VPACK_S", "all that leaves the pack, and all that charges it")
    b.add("Q2", "pfet_power", "AO4485", "master switch: the key starts it, and from then on only the controller holds it",
          p1="VPACK_S", p2="VPACK_S", p3="VPACK_S", p4="SYS_G", p5="VSW", p6="VSW", p7="VSW", p8="VSW")
    b.two("R3", "smd_passives", "100k", "VPACK_S", "SYS_G", "off by default")
    b.two("D3", "zener_15", "15 V", "VPACK_S", "SYS_G", "cathode on VPACK_S")
    b.two("R4", "smd_passives", "10k", "SYS_G", "SYS_D")
    b.add("Q3", "nfet_small", "AO3400A", "pulls the master switch on", G="SYS_ON", S="GND", D="SYS_D")
    b.two("C13", "smd_passives", "10u 10V", "KEY_RUN", "KEY_P", "turning the key gives one pulse, not a level")
    b.add("D12", "bat54s", "BAT54S", "lets C13 empty when the key goes off, ready for the next start", A1="GND", K2=NC,
          COM="KEY_P")
    b.add("D4", "bat54c", "BAT54C", "the key's pulse OR the controller", A1="KEY_P", A2="SYS_HOLD", K="SYS_ON")
    b.two("R5", "smd_passives", "100k", "SYS_ON", "GND", "off by default")
    b.two("C14", "smd_passives", "220n", "SYS_ON", "GND", "bridges a restart of the controller, 13 ms or more")
    b.two("R6", "smd_passives", "4k7", "VPACK_S", "VKEY", "limits current into a shorted key lead to 4 mA")
    b.two("D5", "zener_3v3", "3.3 V", "KEY_RUN", "GND", "cathode on KEY_RUN: makes the key a 3.3 V signal")
    b.two("R7", "smd_passives", "20k", "KEY_RUN", "GND", "a cut lead reads as key off")
    # One fuse for each branch, so that a fault in one leaves the others.
    b.two("F1", "smd_fuse_5a", "5 A", "VSW", "VSYS_F", "computer")
    b.two("F2", "smd_fuse_3a", "3 A", "VSW", "VLAS_F", "laser supply")
    b.two("F3", "smd_fuse_3a", "3 A", "VSW", "VMOT", "motors and infrared lamps")
    b.two("F4", "smd_fuse_1a", "1 A", "VSW", "VSAFE_F", "this board")
    b.two("C1", "smd_passives", "22u 35V", "VSW", "GND")
    b.two("C2", "smd_passives", "10u 35V", "VLAS_F", "GND")
    b.two("C3", "smd_passives", "10u 35V", "VSAFE_F", "GND")
    b.add("U3", "buck_safe", "5 V safety", "feeds the controller and the relay coil only",
          VIN="VSAFE_F", GND="GND", VOUT="5V_SAFE", EN=NC)
    b.two("C4", "smd_passives", "22u 10V", "5V_SAFE", "GND")
    # Controller, on two 15-way sockets.
    b.add("U1", "safety_mcu", "NUCLEO-G431KB", "runs firmware/interlock_mcu and nothing else",
          D0="LINK_RX", D1="LINK_TX", D2="KEY_ARM", D3="SYS_HOLD", D4="I2C_SDA", D5="I2C_SCL", D6="ESTOP2_OK",
          D7="COIL_OK", D8="KEY_RUN", D9="PULSE", D10="LASER_ON_N", D11="SOLID", D12="NODE_TX", D13="LED_BEAT",
          A0="PD_A", A1="COVER_A", A2="DOCK_V", A3="BAT_T", A4="HEAD_T", A5="PD_B", A6="FILTER_OK", A7="RELAY_NC",
          **{"5V": "5V_SAFE", "3V3": "3V3_SAFE", "GND": "GND", "GND2": "GND", "VIN": NC, "AREF": NC,
             "NRST": NC, "NRST2": NC})
    b.add("D6", "led_smd", "beat", "blinks while the controller runs", A="LED_BEAT", K="LED_K")
    b.two("R10", "smd_passives", "1k", "LED_K", "GND")
    b.two("R11", "smd_passives", "10k", "ARM_5V", "KEY_ARM", "5 V to 3.3 V")
    b.two("R12", "smd_passives", "20k", "KEY_ARM", "GND")
    b.two("R13", "smd_passives", "10k", "COIL_P", "COIL_OK", "tells whether stop contact 1 is closed")
    b.two("R14", "smd_passives", "20k", "COIL_OK", "GND")
    b.two("R15", "smd_passives", "100k", "VDOCK", "DOCK_V", "16.8 V to 2.6 V")
    b.two("R16", "smd_passives", "18k", "DOCK_V", "GND")
    # Laser path, in the order the current meets it: fuse, solid-state switch, two relay contacts, its own wire pair.
    b.add("U4", "load_switch", "TPS27S100A", "40 V switch; off when its input is open; limits a short to 13 A",
          IN="VLAS_F", OUT="LAS_SW", EN="GATE_OUT", ILIM="GND", DIAG_EN="GND", FLT=NC, GND="GND", PAD="GND")
    b.two("R17", "smd_passives", "4k7", "LAS_SW", "GND", "drains the switch's leakage, so that off reads as off")
    b.two("C5", "smd_passives", "22n", "LAS_SW", "GND")
    b.two("R18", "shunt_20m", "20 mohm", "LAS_SW", "LAS_S", "laser current")
    b.add("K1", "relay", "SF2D-DC5V", "force-guided: if a contact welds, the mirror contact cannot close",
          coil_p="COIL_P", coil_n="COIL_N", no1a="LAS_S", no1b="LAS_M", no2a="LAS_M", no2b="LASER_V",
          nc1a="3V3_SAFE", nc1b="RELAY_NC", nc2a=NC, nc2b=NC)
    b.two("R19", "smd_passives", "10k", "RELAY_NC", "GND")
    b.two("D7", "tvs_batt", "SMBJ18A", "LASER_V", "GND")
    b.plug("J4", "mf_hdr_2", "LASER", "LASER_V GND", "up the shaft to the head, in a sleeve of its own")
    # Relay coil: arming key, stop contact 1, then a transistor that needs a moving signal.
    b.add("Q4", "nfet_small", "AO3400A", "coil", G="PUMP", S="GND", D="COIL_N")
    b.two("D8", "tvs_coil", "SMAJ12CA", "COIL_N", "COIL_P", "across the coil, both ways: its current dies here, whether "
          "the transistor opens or a contact does")
    b.add("D13", "schottky_40", "SS14", "the coil's way back when the key opens: without it, through the controller's pins",
          A="GND", K="ARM_5V")
    b.two("C6", "smd_passives", "1u", "PULSE", "PUMP_AC", "blocks a level: a stuck pin cannot hold the relay")
    b.add("D9", "bat54s", "BAT54S", "charge pump", A1="GND", K2="PUMP", COM="PUMP_AC")
    b.two("C7", "smd_passives", "100n", "PUMP", "GND")
    b.two("R20", "smd_passives", "47k", "PUMP", "GND", "empties the pump 5 ms after the last pulse")
    # Hard-wired gate for the solid-state switch.
    b.add("U5", "and_gate", "74LVC1G11", "all three, or no laser",
          A="SOLID", B="ESTOP2_OK", C="COVER_B", Y="GATE_OUT", VCC="3V3_SAFE", GND="GND")
    b.two("R21", "smd_passives", "10k", "SOLID", "GND")
    b.two("R22", "smd_passives", "10k", "ESTOP2_OK", "GND")
    b.two("R23", "smd_passives", "10k", "COVER_B", "GND")
    b.two("R24", "smd_passives", "10k", "GATE_OUT", "GND")
    b.two("R25", "smd_passives", "10k", "COVER_A", "GND")
    b.two("R26", "smd_passives", "10k", "FILTER_OK", "GND")
    # Measurement.
    b.add("U6", "motion", "LSM6DSOX", "lean and fall, seen by the controller itself",
          VDD="3V3_SAFE", VDDIO="3V3_SAFE", GND="GND", SCL="I2C_SCL", SDA="I2C_SDA", CS="3V3_SAFE", SA0="GND",
          SDX="GND", SCX="GND", INT1=NC, INT2=NC, OCS_AUX=NC, SDO_AUX=NC)
    b.add("U7", "power_monitor", "INA3221", "1: pack. 2: laser current. 3: laser voltage after the relay",
          VS="3V3_SAFE", GND="GND", SCL="I2C_SCL", SDA="I2C_SDA", A0="GND", IN1P="MON_1P", IN1N="MON_1N",
          IN2P="MON_2P", IN2N="MON_2N", IN3P="MON_3", IN3N="MON_3", VPU="3V3_SAFE", PV=NC, CRI=NC, WAR=NC, TC=NC)
    for ref, line, pin in (("R31", "VPACK", "MON_1P"), ("R32", "VPACK_S", "MON_1N"), ("R33", "LAS_SW", "MON_2P"),
                           ("R34", "LAS_S", "MON_2N"), ("R35", "LASER_V", "MON_3")):
        b.two(ref, "smd_passives", "10R", line, pin, "this chip breaks at 26 V: its maker asks for 10 ohm at each input")
    b.two("R27", "smd_passives", "4k7", "I2C_SDA", "3V3_SAFE")
    b.two("R28", "smd_passives", "4k7", "I2C_SCL", "3V3_SAFE")
    b.two("R29", "smd_passives", "10k", "BAT_T", "3V3_SAFE")
    b.two("R30", "smd_passives", "10k", "HEAD_T", "3V3_SAFE")
    b.two("C8", "smd_passives", "10u 10V", "3V3_SAFE", "GND")
    for i, ref in enumerate(("U4", "U5", "U6", "U7"), 9):
        b.two(f"C{i}", "smd_passives", "100n", "VLAS_F" if ref == "U4" else "3V3_SAFE", "GND", f"beside {ref}")
    b.add("D10", "esd_4", "4 x ESD", "wires that leave the board", IO1="ESTOP2_OK", IO2="COVER_A", IO3="COVER_B",
          IO4="NODE_TX", GND="GND")
    b.add("D11", "esd_4", "4 x ESD", "wires that leave the board", IO1="PD_A", IO2="PD_B", IO3="LINK_RX",
          IO4="LINK_TX", GND="GND")
    b.plug("J2", "mf_hdr_2", "COMPUTER", "VSYS_F GND")
    b.plug("J3", "mf_hdr_2", "MOTORS", "VMOT GND")
    b.plug("J5", "gh_hdr_4", "STOP", "ARM_5V COIL_P ARM_5V ESTOP2_OK", "two separate contacts, both fed by the arming key")
    b.plug("J6", "gh_hdr_4", "KEY", "VKEY KEY_RUN 5V_SAFE ARM_5V", "off, run, arm")
    b.plug("J7", "gh_hdr_10", "HEAD", "3V3_SAFE GND PD_A PD_B COVER_A COVER_B FILTER_OK HEAD_T LASER_ON_N NODE_TX")
    b.plug("J8", "gh_hdr_4", "LINK", "GND LINK_TX LINK_RX NC", "the computer's only connection to this board")
    b.plug("J9", "gh_hdr_4", "BATTERY", "VDOCK BAT_T GND NC")
    return b


# Two 20-way ribbons turn with the head, beside a third that carries only video. They look alike, so sooner or later
# one will go into the wrong socket, or one of the other kind will be bought, with contacts on opposite sides. That
# kind turns the order of the pins round. Every such mistake is a short circuit that blows a fuse, never a way to
# feed the projector round the interlock. The tests try them all. This is the order at the head and in the crown.
# Ribbon W has four signals that today's head has no use for: the pan driver's, and a serial port for the deck of the open
# crown. So one ring board, one head board and one harness in the shaft serve both heads.
RIBBON_SAFE = (["GND"] + ["LASER_V"] * 4 + ["GND", "3V3_SAFE", "PD_A", "GND", "PD_B", "COVER_A", "COVER_B",
                                            "FILTER_OK", "HEAD_T", "LASER_ON_N"] + ["GND"] * 5)
RIBBON_WORK = (["GND"] * 3 + ["PAN_TX", "PAN_RX", "TILT_TX", "TILT_RX", "GND"] + ["VMOT"] * 4
               + ["GND", "CAM_DM", "CAM_DP", "GND", "DECK_TX", "DECK_RX", "GND", "5V_SYS"])


def other_end(nets: list[str]) -> list[str]:
    """The socket at the ribbon's other end: the same nets from way 20 to way 1.

    Lay two of these sockets on a table, mouth to mouth. The second is the first turned round, so its way 1 is
    opposite the first one's way 20. A flat ribbon with its contacts down at both ends runs straight across. Bending
    or folding it changes nothing. The ribbons to order are of that kind, with contacts on one side.
    """
    return nets[::-1]


def _head() -> Board:
    b = Board("head", "Head interface board", (34, 40), 2, "head base, behind the projector")
    b.plug("J1", "ffc20_zif", "RIBBON S", " ".join(RIBBON_SAFE), "laser and safety")
    b.plug("J20", "ffc20_zif", "RIBBON W", " ".join(RIBBON_WORK), "motors and camera")
    b.two("C5", "smd_passives", "10u 35V", "LASER_V", "GND", "small on purpose: it empties in under a millisecond")
    b.two("R10", "smd_passives", "2k2", "LASER_V", "GND", "bleeds the line to zero after a stop")
    b.add("U2", "buck_laser", "5 V laser", "the only 5 V the projector gets, made here so that thin cable drops nothing",
          VIN="LASER_V", GND="GND", VOUT="L5V", EN=NC)
    b.two("C1", "smd_passives", "47u 10V", "L5V", "GND")
    b.two("D2", "tvs_5v", "SMAJ5.0A", "L5V", "GND", "a failed supply blows the fuse, not the projector")
    b.two("R1", "smd_passives", "10k", "L5V", "LASER_ON_N", "holds the module off when no one pulls the line low")
    b.two("R2", "smd_passives", "20k", "LASER_ON_N", "GND", "5 V to 3.3 V")
    b.plug("J2", "gh_hdr_4", "PROJECTOR 5V", "L5V L5V GND GND")
    b.plug("J3", "gh_hdr_4", "PROJECTOR CONTROL", "LASER_ON_N GND NC NC",
           "optional: the HDMI board's manual shows no such pin, so nothing here relies on it")
    b.plug("J4", "gh_hdr_4", "BEAM CAMERA", "5V_SYS CAM_DM CAM_DP GND")
    b.add("D1", "esd_usb", "USBLC6-2", IO1="CAM_DP", IO2="CAM_DM", VBUS="5V_SYS", GND="GND")
    b.plug("J5", "gh_hdr_4", "TILT DRIVER", "VMOT GND TILT_TX TILT_RX")
    b.two("C2", "smd_passives", "100u 35V", "VMOT", "GND")
    for k, x in enumerate("AB", 1):  # two photodiodes, each with its own load and comparator
        b.plug(f"J{5 + k}", "gh_hdr_4", f"PHOTODIODE {x}", f"3V3_SAFE PDK_{x} GND NC")
        b.two(f"R{2 + k}", "smd_passives", "10k", f"PDK_{x}", "GND", "turns the photocurrent into a voltage")
    b.add("U1", "comparator", "TLV3202", "squares both signals; far faster than one line of the picture",
          INA_P="PDK_A", INA_N="PD_REF", OUTA="PD_AO", INB_P="PDK_B", INB_N="PD_REF", OUTB="PD_BO", VCC="3V3_SAFE",
          GND="GND")
    b.two("R5", "smd_passives", "47k", "3V3_SAFE", "PD_REF", "threshold 0.1 V: about 10 uA of photocurrent")
    b.two("R6", "smd_passives", "1k5", "PD_REF", "GND")
    b.two("C3", "smd_passives", "100n", "PD_REF", "GND")
    b.two("R7", "smd_passives", "100R", "PD_AO", "PD_A")
    b.two("R8", "smd_passives", "100R", "PD_BO", "PD_B")
    b.plug("J8", "gh_hdr_4", "COVER", "3V3_SAFE COVER_A COVER_B NC", "two reed switches over one magnet")
    b.plug("J9", "gh_hdr_4", "FILTER", "3V3_SAFE FILTER_LED FILTER_OK GND")
    b.two("R9", "smd_passives", "150R", "3V3_SAFE", "FILTER_LED")
    b.two("TH1", "ntc_smd", "10k NTC", "HEAD_T", "GND", "on the edge nearest the projector")
    b.two("C4", "smd_passives", "100n", "3V3_SAFE", "GND", "beside U1")
    b.plug("J10", "gh_hdr_4", "FAN", "FAN_5V GND NC NC", "only the open crown has one. It runs while the laser has its supply")
    b.add("D3", "schottky_40", "SS14", "one way only: a fan that still turns after a stop cannot feed the projector",
          A="L5V", K="FAN_5V")
    return b


def _ring() -> Board:
    b = Board("ring", "Ring interface board", (52, 40), 4, "camera ring, in grooves beside the camera hub")
    b.plug("J1", "ffc20_zif", "RIBBON S", " ".join(other_end(RIBBON_SAFE)), "laser and safety")
    b.plug("J20", "ffc20_zif", "RIBBON W", " ".join(other_end(RIBBON_WORK)), "motors and camera")
    b.plug("J2", "mf_hdr_2", "LASER", "LASER_V GND")
    b.plug("J3", "mf_hdr_2", "MOTORS", "VMOT GND")
    b.plug("J4", "gh_hdr_10", "SAFETY",
           "3V3_SAFE GND PD_A PD_B COVER_A COVER_B FILTER_OK HEAD_T LASER_ON_N NODE_TX")
    b.plug("J5", "gh_hdr_10", "COMPUTER", "GND PAN_TX PAN_RX TILT_TX TILT_RX NODE_RX IMU_TX GND DECK_TX DECK_RX")
    b.plug("J6", "gh_hdr_4", "BEAM CAMERA", "NC CAM_DM CAM_DP GND", "its 5 V comes from J7, not from the computer")
    b.plug("J7", "mf_hdr_2", "RING 5V", "5V_SYS GND")
    b.two("C1", "smd_passives", "22u 10V", "5V_SYS", "GND")
    b.add("U1", "ring_node", "XIAO RP2040", "reads the distance sensors and the motion sensor; holds their firmware",
          D0="IR_PWM", D1="TOF_RST", D2="IMU_TX", D3="IMU_CS", D4="NODE_SDA", D5="NODE_SCL", D6="NODE_TX", D7="NODE_RX",
          D8="IMU_SCK", D9="IMU_MISO", D10="IMU_MOSI", **{"5V": "5V_SYS", "3V3": "3V3_NODE", "GND": "GND"})
    b.add("U2", "i2c_mux", "TCA9548A", "all eight sensors have the same address",
          SDA="NODE_SDA", SCL="NODE_SCL", RESET="TOF_RST", VCC="3V3_NODE", GND="GND", A0="GND", A1="GND", A2="GND",
          **{f"SD{k}": f"TOF{k}_SDA" for k in range(8)}, **{f"SC{k}": f"TOF{k}_SCL" for k in range(8)})
    b.two("R1", "smd_passives", "4k7", "NODE_SDA", "3V3_NODE")
    b.two("R2", "smd_passives", "4k7", "NODE_SCL", "3V3_NODE")
    b.two("R3", "smd_passives", "10k", "TOF_RST", "3V3_NODE")
    # The sensors' boards make their 3.3 V with a linear regulator. From 5 V that would burn a third of what they take,
    # 1.5 W in the neck beside the projector (#106). So they get 3.3 V, and it has next to nothing left to burn.
    b.add("U4", "buck_ring", "AP63203", "3.3 V for the distance sensors. 2 A: eight take 0.8, and 1.2 at their peak",
          FB="3V3_TOF", EN="5V_SYS", VIN="5V_SYS", GND="GND", SW="TOF_SW", BST="TOF_BST")
    b.two("L2", "inductor_3u9", "3.9 uH", "TOF_SW", "3V3_TOF")
    b.two("C4", "smd_passives", "10u 10V", "5V_SYS", "GND", "beside U4")
    b.two("C5", "smd_passives", "22u 10V", "3V3_TOF", "GND")
    b.two("C6", "smd_passives", "22u 10V", "3V3_TOF", "GND")
    b.two("C7", "smd_passives", "100n", "TOF_BST", "TOF_SW")
    for ref, name, four in (("J8", "DISTANCE 0-3", range(4)), ("J9", "DISTANCE 4-7", range(4, 8))):
        b.plug(ref, "gh_hdr_10", name, "3V3_TOF GND " + " ".join(f"TOF{k}_SDA TOF{k}_SCL" for k in four),
               "half the ring each: eight plugs of their own found no edge to look over (#107). The supply goes to the first "
               "sensor, and on from board to board")
    b.plug("J16", "gh_hdr_6", "MOTION", "3V3_NODE GND IMU_SCK IMU_MOSI IMU_MISO IMU_CS")
    b.plug("J17", "gh_hdr_4", "PAN DRIVER", "VMOT GND PAN_TX PAN_RX")
    b.add("U3", "ir_driver", "AL8860", "constant current; PWM pin is low, and the lamps dark, until the node drives it",
          VIN="VMOT", SET="IR_P", SW="IR_SW", CTRL="IR_PWM", GND="GND")
    b.two("R4", "smd_passives", "0R33", "VMOT", "IR_P", "sets 0.3 A")
    b.two("R5", "smd_passives", "10k", "IR_PWM", "GND")
    b.two("L1", "inductor_33u", "33 uH", "IR_K", "IR_SW")
    b.add("D1", "schottky_40", "SS14", "", A="IR_SW", K="VMOT")
    b.plug("J18", "gh_hdr_4", "LAMPS", "IR_P IR_K NC NC", "four lamps in series")
    b.two("C2", "smd_passives", "10u 35V", "VMOT", "GND")
    b.two("C3", "smd_passives", "100n", "3V3_NODE", "GND", "beside U2")
    b.add("D2", "esd_usb", "USBLC6-2", IO1="CAM_DP", IO2="CAM_DM", VBUS="5V_SYS", GND="GND")
    return b


def _crown() -> Board:
    b = Board("crown", "Crown board, only for the crown that stands still", (38, 26), 2, "hub, on two posts")
    b.plug("J20", "ffc20_zif", "RIBBON W", " ".join(RIBBON_WORK), "up one fin, straight from the ring board")
    b.plug("J1", "gh_hdr_4", "PAN DRIVER", "VMOT GND PAN_TX PAN_RX")
    b.plug("J2", "gh_hdr_4", "TILT DRIVER", "VMOT GND TILT_TX TILT_RX")
    b.plug("J3", "gh_hdr_4", "DECK CAMERA", "5V_SYS CAM_DM CAM_DP GND", "one USB camera, or anything else with a USB plug")
    b.plug("J4", "gh_hdr_4", "DECK SENSOR", "5V_SYS DECK_TX DECK_RX GND",
           "a serial port of the computer, 3.3 V. A second XIAO with the ring's program can sit here")
    b.two("C1", "smd_passives", "47u 35V", "VMOT", "GND", "both motors start from this. Polymer, at most 4.3 mm tall: KEMET T521V476M035ATE100")
    b.two("C2", "smd_passives", "22u 10V", "5V_SYS", "GND")
    b.add("D1", "esd_usb", "USBLC6-2", IO1="CAM_DP", IO2="CAM_DM", VBUS="5V_SYS", GND="GND")
    b.add("D2", "esd_usb", "USBLC6-2", "a plug that people touch", IO1="DECK_TX", IO2="DECK_RX", VBUS="5V_SYS", GND="GND")
    return b


def _contact() -> Board:
    b = Board("contact", "Ferrule contact board", (25, 25), 2, "inside the rubber tip, 6 mm off the floor")
    b.add("RING", "board_itself", "gold rings", "centre, ring at 5 mm, ring at 10 mm", CENTRE="VDOCK", INNER="DOCK_ID",
          OUTER="GND")
    b.two("D1", "tvs_batt", "SMBJ18A", "VDOCK", "GND")
    b.add("U1", "ideal_diode", "LM74700", "lets current in and never out: the rings are dead on the floor",
          ANODE="VDOCK", CATHODE="VPACK_S", GATE="CHG_G", VCAP="CHG_C", EN="VDOCK", GND="GND")
    b.add("Q1", "nfet_40v", "40 V N-FET", "", G="CHG_G", S="VDOCK", D="VPACK_S")
    b.two("C1", "smd_passives", "100n", "CHG_C", "VDOCK")
    b.two("R1", "smd_passives", "10k", "VDOCK", "GND", "drains leakage, so the rings read zero volts")
    b.plug("J1", "mf_hdr_4", "CHARGE", "VPACK_S GND VDOCK DOCK_ID")
    return b


def _dock() -> Board:
    b = Board("dock_control", "Dock control board, in a small box on the charger's lead", (32, 45), 2, "floor, by the dock")
    b.plug("J1", "mf_hdr_2", "CHARGER", "CHG_IN GND")
    b.two("F1", "smd_fuse_3a", "3 A", "CHG_IN", "CHG_F")
    b.two("D1", "tvs_batt", "SMBJ18A", "CHG_F", "GND")
    b.add("Q1", "pfet_power", "AO4485", "the spring pins are dead until a staff is recognised",
          p1="CHG_F", p2="CHG_F", p3="CHG_F", p4="DOCK_G", p5="DOCK_OUT", p6="DOCK_OUT", p7="DOCK_OUT", p8="DOCK_OUT")
    b.two("R1", "smd_passives", "100k", "CHG_F", "DOCK_G", "off by default")
    b.two("D2", "zener_15", "15 V", "CHG_F", "DOCK_G", "cathode on CHG_F")
    b.two("R2", "smd_passives", "10k", "DOCK_G", "DOCK_D")
    b.add("Q2", "nfet_small", "AO3400A", "", G="ID_GOOD", S="SEAT_SW", D="DOCK_D")
    b.add("U1", "ldo_5v", "78L05", "", IN="CHG_F", GND="GND", OUT="5V_DOCK")
    b.two("C1", "smd_passives", "1u 50V", "CHG_F", "GND")
    b.two("C2", "smd_passives", "1u", "5V_DOCK", "GND")
    b.add("U2", "window_comparator", "LM393", "accepts 3.0 to 6.9 kohm and nothing else",
          IN1P="DOCK_ID", IN1N="ID_LOW", OUT1="ID_GOOD", IN2P="ID_HIGH", IN2N="DOCK_ID", OUT2="ID_GOOD",
          VCC="5V_DOCK", GND="GND")
    b.two("R3", "smd_passives", "10k", "5V_DOCK", "DOCK_ID", "reads the staff's 4.7 kohm as 1.6 V")
    b.two("R4", "smd_passives", "10k", "5V_DOCK", "ID_HIGH", "2.04 V")
    b.two("R5", "smd_passives", "3k01", "ID_HIGH", "ID_LOW", "1.15 V")
    b.two("R6", "smd_passives", "3k9", "ID_LOW", "GND")
    b.two("R7", "smd_passives", "100k", "5V_DOCK", "ID_GOOD")
    b.two("C3", "smd_passives", "4u7", "ID_GOOD", "GND", "half a second of agreement before the pins go live")
    b.add("D3", "led_smd", "charging", "", A="DOCK_OUT", K="LED_K")
    b.two("R8", "smd_passives", "4k7", "LED_K", "GND")
    b.plug("J2", "gh_hdr_6", "PINS", "DOCK_OUT DOCK_OUT GND GND DOCK_ID SEAT_SW",
           "two wires each way: 2 A shared by two 1 A contacts")
    return b


def _modules() -> list[Board]:
    """Bought units that the harness plugs into."""
    out = []

    def unit(name, title, part, where, why="", **pins):
        b = Board(name, title, (0, 0), 0, where, made=False)
        b.add("X1", part, title, why, **pins)
        out.append(b)

    unit("pack", "Battery, 4S2P 21700", "cells", "battery sleds", "taps between the four groups",
         BM="CELL_0", B1="CELL_1", B2="CELL_2", B3="CELL_3", BP="CELL_4")
    unit("fuse", "Main fuse, 10 A blade", "main_fuse", "top of the upper battery sled", "", p1="CELL_4", p2="PACK_F")
    unit("bms", "Protection board, 4S", "bms", "safety sled, away from the beam side",
         "disconnects the minus side; charger and staff share its output",
         BM="CELL_0", B1="CELL_1", B2="CELL_2", B3="CELL_3", BP="PACK_F", PP="PACK_F", PM="GND")
    unit("estop", "Emergency stop, two contacts", "stop_button", "top of the grip", "both open when pressed",
         p11="ARM_5V", p12="COIL_P", p21="ARM_5V", p22="ESTOP2_OK")
    unit("key", "Key switch: off, run, arm", "key_switch", "shaft",
         "pole 1 is at rest, and closed, in run and arm; pole 2 is made only in arm; the key comes out only in off",
         COM1="VKEY", NC1="KEY_RUN", NO1=NC, COM2="5V_SAFE", NO2="ARM_5V", NC2=NC)
    unit("sys_buck", "5 V supply for the computer", "regulator", "compute sled",
         "separate from the laser's, so a computer fault cannot reach it",
         VIN="VSYS_F", GND="GND", VOUT="5V_SYS", EN=NC, PG=NC)
    unit("computer", "CM5 on its carrier", "cm5", "compute sled",
         "five serial ports, all used: port 1 goes to the deck of the open crown",
         **{"5V": "5V_SYS", "GND": "GND", "GPIO14": "LINK_RX", "GPIO15": "LINK_TX", "GPIO4": "PAN_TX", "GPIO5": "PAN_RX",
            "GPIO8": "TILT_TX", "GPIO9": "TILT_RX", "GPIO12": "NODE_RX", "GPIO13": "IMU_TX", "GPIO0": "DECK_TX", "GPIO1": "DECK_RX", "USB_DP": "CAM_DP",
            "USB_DM": "CAM_DM", "FAN_P": "5V_SYS", "FAN_N": "FAN_PWM"})
    unit("fan", "30 mm fan", "fan", "compute sled", "", P="5V_SYS", N="FAN_PWM")
    unit("projector", "HD309 on its HDMI board", "projector", "head",
         "fed through its USB-C socket; POWER_OFF, if it can be reached, is off when high",
         VBUS="L5V", VBUS2="L5V", GND="GND", GND2="GND", POWER_OFF="LASER_ON_N")
    unit("beam_camera", "Camera beside the projector", "beam_camera", "head", "", VBUS="5V_SYS", DM="CAM_DM",
         DP="CAM_DP", GND="GND")
    unit("tilt_driver", "Tilt motor driver, B-G431B-ESC1", "motor_driver", "head base", "",
         VBUS="VMOT", GND="GND", RX="TILT_TX", TX="TILT_RX", U="TILT_U", V="TILT_V", W="TILT_W",
         **{"5V": "VENC_TILT", "AP": "TILT_ENC_A", "BP": "TILT_ENC_B", "ZP": "TILT_ENC_Z", "GND2": "GND"})
    unit("tilt_motor", "Tilt motor", "tilt_motor", "yoke", "", U="TILT_U", V="TILT_V", W="TILT_W")
    unit("tilt_encoder", "Tilt encoder, MT6835", "tilt_encoder", "yoke, bearing side", "A, B and Z pulses",
         VCC="VENC_TILT", GND="GND", A="TILT_ENC_A", B="TILT_ENC_B", Z="TILT_ENC_Z")
    unit("pan_driver", "Pan motor driver, B-G431B-ESC1", "motor_driver", "camera ring",
         "the board has three encoder pins, not a full SPI port, so the encoder's data-in is tied high: it then "
         "always answers with the angle",
         VBUS="VMOT", GND="GND", RX="PAN_TX", TX="PAN_RX", U="PAN_U", V="PAN_V", W="PAN_W",
         **{"5V": "VENC_PAN", "AP": "PAN_ENC_CS", "BP": "PAN_ENC_CLK", "ZP": "PAN_ENC_MISO", "GND2": "GND"})
    unit("pan_motor", "Pan motor with AS5048A", "pan_motor", "pan housing", "",
         U="PAN_U", V="PAN_V", W="PAN_W", VCC="VENC_PAN", MOSI="VENC_PAN", CS="PAN_ENC_CS", CLK="PAN_ENC_CLK",
         MISO="PAN_ENC_MISO", GND="GND")
    unit("imu", "Motion sensor, ISM330DHCX", "imu", "camera core", "", VCC="3V3_NODE", GND="GND", SCK="IMU_SCK",
         MOSI="IMU_MOSI", MISO="IMU_MISO", CS="IMU_CS")
    for k in range(8):
        unit(f"tof{k}", f"Distance sensor {k}", "tof", "pan housing", "", VIN="3V3_TOF", GND="GND", SDA=f"TOF{k}_SDA",
             SCL=f"TOF{k}_SCL")
    unit("lamps", "Four infrared lamps in series", "ir_flood", "camera ring", "", A="IR_P", K="IR_K")
    unit("photodiode_a", "Photodiode A, in the light trap", "photodiode", "filter holder", "", K="3V3_SAFE", A="PDK_A")
    unit("photodiode_b", "Photodiode B, far edge of the picture", "photodiode", "filter holder", "", K="3V3_SAFE",
         A="PDK_B")
    unit("cover", "Two reed switches, one magnet", "reed_switch", "head base",
         "closed with the cover on, so a cut wire reads as cover off", COM="3V3_SAFE", OUT_A="COVER_A", OUT_B="COVER_B")
    unit("filter_eye", "Filter-present sensor", "filter_switch", "filter holder",
         "the glass reflects its lamp and pulls the line high; a cut wire reads as no filter",
         A="FILTER_LED", K="GND", C="3V3_SAFE", E="FILTER_OK")
    unit("battery_ntc", "Battery thermistor", "thermistor", "between the cells", "", p1="BAT_T", p2="GND")
    unit("charge_stat", "Thermostat, opens at 45 C, with 4.7 kohm", "thermostat", "between the cells",
         "a hot battery makes the staff invisible to the dock", p1="DOCK_ID", p2="GND")
    unit("dock_pins", "Spring pins and seat switch", "dock_contacts", "dock", "",
         CENTRE="DOCK_OUT", INNER="DOCK_ID", OUTER="GND", SW1="SEAT_SW", SW2="GND")
    unit("charger", "Charger, 16.8 V, 2 A", "charger", "wall", "", P="CHG_IN", N="GND")
    return out


BOARDS: dict[str, Board] = {b.name: b for b in
                            (_interlock(), _head(), _ring(), _contact(), _dock(), *_modules())}
MADE = [b for b in BOARDS.values() if b.made]
CROWN = _crown()  # ordered only with the open crown
CROWN_FAN = Board("crown_fan", "Fan on the front vent of the neck", (0, 0), 0, "neck, in front of the projector", made=False)
CROWN_FAN.add("X1", "crown_fan", "30 mm fan", "sends room air past the projector", P="FAN_5V", N="GND")
ALL = {**BOARDS, CROWN.name: CROWN, CROWN_FAN.name: CROWN_FAN}


# The gold rings and the spring pins touch only while the staff stands in the dock.
# The thermostat and the battery thermistor share one ground wire.
SPLICES = (("charge_stat.X1.2", "battery_ntc.X1.2"),)
MATES = (("dock_pins.X1.CENTRE", "contact.RING.CENTRE"), ("dock_pins.X1.INNER", "contact.RING.INNER"),
         ("dock_pins.X1.OUTER", "contact.RING.OUTER"))


def nets(units: dict[str, Board] = BOARDS) -> dict[str, list[str]]:
    """Net name -> every ``board.ref.pin`` on it. A net that stays on one made board gets that board's name in front."""
    seen: dict[str, dict[str, list[str]]] = {}
    for b in units.values():
        for c in b.components.values():
            for pin, net in c.pins.items():
                if net != NC:
                    seen.setdefault(net, {}).setdefault(b.name, []).append(f"{b.name}.{c.ref}.{pin}")
    out = {}
    for net, by_board in seen.items():
        leaves = any(c.ref[0] in "JX" or c.ref == "RING" for name in by_board for c in units[name].components.values()
                     if net in c.pins.values())
        if leaves:
            out[net] = [p for pins in by_board.values() for p in pins]
        else:
            out.update({f"{name}/{net}": pins for name, pins in by_board.items()})
    return dict(sorted(out.items()))
