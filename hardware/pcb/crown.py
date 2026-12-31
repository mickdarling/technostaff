"""The board in the hub of the crown that stands still: 38 x 26 mm, parts on top only.

Seen from above, with the motor below, a motor driver at the left and the ribbon's fin at the right. Ribbon W comes in
from the right. Both drivers plug in below, the camera and the sensor of the deck above.
"""
from __future__ import annotations

from ..electrical.boards import CROWN
from .lands import chip, fh12, gh, polymer_v, sot23_6
from .layout import GND, TOP, Hole, Layout, Place, Track, Via

ESD = {"IO1": "1 6", "GND": "2", "IO2": "3 4", "VBUS": "5"}  # USBLC6-2: a line goes in at one side, out at the other

PAIR = 0.3  # the camera's two tracks, 0.2 apart and 0.25 from the ground beside them: see ``verify.pair_ohm``


def crown() -> Layout:
    ribbon = [7.75, 8.75, 11.25, 13.75, 15.25, 16.75]  # y of the socket's ground pads: ways 1, 3, 8, 13, 16 and 19
    return Layout(
        CROWN,
        places={
            "J20": Place(fh12(20), 31.4, 12.5, 1),
            "J1": Place(gh(4), 10.1, 4.85),
            "J2": Place(gh(4), 23.8, 4.85),
            "J3": Place(gh(4), 19.2, 21.15, 2),
            "J4": Place(gh(4), 28.0, 21.15, 2),
            "C1": Place(polymer_v(), 17.0, 5.7, 3),
            "C2": Place(chip("1206"), 23.6, 17.2),
            "D1": Place(sot23_6(), 19.2, 17.0),
            "D2": Place(sot23_6(), 28.0, 17.0, 2),
        },
        holes=(Hole(3.5, 3.5, 2.2, 4.4), Hole(34.5, 22.5, 2.2, 4.4)),
        drawn=(
            Track("VMOT", TOP, 1.8, ((31.4, 12.5), (8.225, 12.5))),
            Track("VMOT", TOP, 1.5, ((8.225, 12.5), (8.225, 4.85))),
            Track("VMOT", TOP, 1.5, ((21.925, 12.5), (21.925, 4.85))),
            Track("VMOT", TOP, 2.2, ((17.0, 12.5), (17.0, 8.82))),
            Track("CAM_DM", TOP, PAIR, ((31.4, 14.25), (21.45, 14.25))),  # side by side as long as they can
            Track("CAM_DP", TOP, PAIR, ((31.4, 14.75), (21.45, 14.75))),
            *(Track(GND, TOP, 0.3, ((31.4, y), (32.9, y))) for y in ribbon),
        ),
        ties=tuple(Via(GND, 32.9, y) for y in ribbon),
        width={"5V_SYS": 0.6, "CAM_DM": PAIR, "CAM_DP": PAIR},
        titles={"J20": "RIBBON W", "J1": "PAN", "J2": "TILT", "J3": "CAMERA", "J4": "SENSOR"},
        marks=(("TECHNOSTAFF", 7.0, 21.5, 1.4), ("CROWN V1", 7.0, 19.0, 1.4)),
        first=("CAM_DM", "CAM_DP"),
        through={  # from the ribbon, through the clamp, to the plug
            "CAM_DM": ("J20.14", "D1.3", "D1.4", "J3.2"), "CAM_DP": ("J20.15", "D1.1", "D1.6", "J3.3"),
            "DECK_TX": ("J20.17", "D2.6", "D2.1", "J4.2"), "DECK_RX": ("J20.18", "D2.4", "D2.3", "J4.3"),
        },
        names={"D1": ESD, "D2": ESD},
        buy={"C1": "KEMET T521V476M035ATE100", "C2": "X5R or X7R"},
    )
