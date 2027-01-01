"""The six contacts between a grip's bay and a module, how the controller knows what is in the bay, and when it gives power.

    python3 -m hardware.electrical.grip_bay     # the tables of docs/MODULAR_GRIP.md

Both bays are alike, and so are the contacts of all modules. A module may be pulled out or pushed in while the staff
runs. Nothing in here touches the laser: a grip can ask for a darker picture, and the interlock does not know it.
"""

from __future__ import annotations

import math
from dataclasses import dataclass, field

LOGIC, SUPPLY = 3.3, 5.0  # V


@dataclass(frozen=True)
class Contact:
    """One spring pin of a module, and the gold pad that it stands on."""

    number: int
    name: str
    does: str
    thumb_pin: str  # of the Waveshare RP2350-Zero, by its chip's numbers
    finger_pin: str


CONTACTS = (
    Contact(1, "GND", "return", "GND", "GND"),
    Contact(2, "5V", "supply, only while a module is known to be there", "GP6 by a load switch", "GP13 by a load switch"),
    Contact(3, "SDA", "I²C data, 400 kHz", "GP4", "GP10"),
    Contact(4, "SCL", "I²C clock", "GP5", "GP11"),
    Contact(5, "INT", "the module has news", "GP2", "GP12"),
    Contact(6, "DET", "a resistor in the module says what it is", "GP26, analog", "GP27, analog"),
)

# What each module has between DET and GND, and the I²C addresses that must answer then.
PULL = 10_000.0  # ohm, from DET to 3.3 V, in the controller
MODULES = {"stick": 1_000.0, "mouse": 2_200.0, "pad": 4_700.0, "screen": 10_000.0}
ADDRESS = {"stick": (0x48,), "mouse": (0x22, 0x20), "pad": (0x74,), "screen": (0x42,)}
MADE_OF = {"stick": "converter for the two potentiometers and both keys", "mouse": "TMAG5273 under the wheel, and a "
           "port chip for the four switches", "pad": "IQS550", "screen": "the display's own processor"}
SWEAT = 50_000.0  # ohm between neighbouring contacts, when they are wet. Assumed
TOLERANCE = 0.01  # of all resistors
ADC_ERROR = 0.03  # V. Assumed, for the converter and its reference together

# A module is what its voltage says, between these limits. Above the last one the bay is empty.
LIMITS = {"stick": (0.15, 0.48), "mouse": (0.48, 0.87), "pad": (0.87, 1.40), "screen": (1.40, 2.35)}


def level(ohms: float, wet: bool = False, supplied: bool = False, k: float = 1.0) -> float:
    """Volts on DET. ``ohms`` may be infinite. ``wet`` has a film of sweat to ground, and to 5 V if that is on. ``k`` is
    how far the module's resistor is off, over the controller's."""
    up, down = 1.0 / PULL, 1.0 / (k * ohms) if math.isfinite(ohms) else 0.0
    amps, per_ohm = LOGIC * up, up + down
    if wet:
        amps, per_ohm = amps + (SUPPLY / SWEAT if supplied else 0.0), per_ohm + 1.0 / SWEAT
    return min(LOGIC, amps / per_ohm)


def span(ohms: float) -> tuple[float, float]:
    """Lowest and highest reading, dry or wet, with and without the supply, and with every error the wrong way."""
    k = (1.0 + TOLERANCE) / (1.0 - TOLERANCE)
    all_ = [level(ohms, wet, on, f) for wet in (False, True) for on in (False, True) for f in (1.0 / k, k)]
    return min(all_) - ADC_ERROR, max(all_) + ADC_ERROR


def named(volts: float) -> str | None:
    """The module that belongs to a voltage. None for an empty bay, and for a short to ground."""
    return next((name for name, (low, high) in LIMITS.items() if low <= volts < high), None)


# --- power to a module, and away from it --------------------------------------------------------------------------------

STEADY = 0.050  # s that a module must lie still before it gets power
RAMP = 0.005  # s in which the load switch brings the 5 V up
ANSWER = 0.5  # s in which the module's chips have to answer. A screen with a processor is slow to start
AGAIN = 2.0  # s until the next try, after one that failed
TRIES = 3


@dataclass
class Bay:
    """One bay, as the controller's program has to treat it. Call ``step`` every millisecond or so."""

    state: str = "empty"  # empty, settling, starting, ready, waiting, refused
    module: str | None = None
    power: bool = False
    held: frozenset[str] = frozenset()  # what is pressed, as the staff's program hears it
    since: float = 0.0
    failed: int = 0
    log: list[str] = field(default_factory=list)

    def _to(self, state: str, now: float) -> None:
        self.state, self.since = state, now
        self.power = state in ("starting", "ready")
        if state != "ready":
            self.held = frozenset()  # a button that leaves with its module is not pressed any more
        self.log.append(state)

    def step(self, now: float, volts: float, answers: frozenset[int] = frozenset(),
             pressed: frozenset[str] = frozenset()) -> None:
        """``volts`` on DET, the addresses that answer on this bay's bus, and what the module says is pressed."""
        there = named(volts)
        if there != self.module:  # pulled out, pushed in, or bouncing
            self.module, self.failed = there, 0
            self._to("settling" if there else "empty", now)
            return
        waited = now - self.since
        if there is None:
            return
        if self.state == "settling" and waited >= STEADY:
            self._to("starting", now)
        elif self.state == "starting" and waited >= RAMP:
            if set(ADDRESS[there]) <= answers:
                self._to("ready", now)
            elif waited >= ANSWER:  # not what its resistor says, or broken
                self.failed += 1
                self._to("waiting" if self.failed < TRIES else "refused", now)
        elif self.state == "ready":
            if set(ADDRESS[there]) <= answers:
                self.held = pressed
            else:
                self._to("waiting", now)
        elif self.state == "waiting" and waited >= AGAIN:
            self._to("starting", now)


# --- wires --------------------------------------------------------------------------------------------------------------

AMPS = {"stick": 0.003, "mouse": 0.005, "pad": 0.006, "screen": 0.15}  # by estimate. The screen's has to be measured
TRACK = (0.3, 0.035, 150.0)  # mm: a conductor of the flexible circuit: wide, thick, long
COPPER = 1.72e-5  # ohm mm
PIN_OHM = 0.05  # one spring pin on its pad, at the end of its life. Assumed
INRUSH_UF = 22.0  # the most that a module may have across its supply
PULL_UP, BUS_PF = 2_200.0, 120.0  # ohm; pF of cable, pads and chips together. By estimate
SERIES, CUT_MS = 33.0, 1.0  # ohm in every signal line; ms in which the supply has to be off


def wiring() -> dict[str, float]:
    wide, thick, long = TRACK
    there_and_back = 2.0 * (COPPER * long / (wide * thick) + PIN_OHM)
    return {"drop_mV": 1e3 * max(AMPS.values()) * there_and_back, "ohm": there_and_back,
            "inrush_A": INRUSH_UF * 1e-6 * SUPPLY / RAMP, "rise_ns": 0.8473 * PULL_UP * BUS_PF * 1e-3,
            "usb_A": 0.05 + AMPS["screen"] + AMPS["mouse"]}


# --- what it costs ------------------------------------------------------------------------------------------------------

@dataclass(frozen=True)
class Item:
    what: str
    usd: float
    used_in: str  # sleeves, or the name of a module
    link: str = ""  # without one the price is a guess


ITEMS = (
    Item("Controller, Waveshare RP2350-Zero", 5.79, "sleeves", "https://www.waveshare.com/rp2350-zero.htm"),
    Item("Flexible cable with gold pads, five of each in an order", 25.00, "sleeves"),
    Item("Two load switches, protection diodes, small board", 12.00, "sleeves"),
    Item("Screws, brass inserts, 1 m of silicone strip", 12.00, "sleeves"),
    Item("Strap of 20 mm with a catch that lets go, and cord", 12.00, "sleeves"),
    Item("Nylon with carbon fibre for both sleeves, 150 g", 9.00, "sleeves"),
    Item("Thumbstick, Adafruit 5628", 4.50, "stick", "https://www.adafruit.com/product/5628"),
    Item("Board, converter, two switches, pins, nylon", 18.00, "stick"),
    Item("Wheel sensor TMAG5273, ring magnet, axle", 5.00, "mouse"),
    Item("Board, four switches, port chip, pins, nylon", 20.00, "mouse"),
    Item("Curved touch surface as a flexible circuit, five in an order", 25.00, "pad"),
    Item("IQS550, board, pins, nylon", 16.00, "pad"),
    Item("Round touch screen, Waveshare ESP32-S3-Touch-LCD-1.28", 21.99, "screen",
         "https://www.waveshare.com/product/esp32-s3-touch-lcd-1.28.htm"),
    Item("Small board, pins, nylon", 10.00, "screen"),
)


def cost(*modules: str) -> float:
    return sum(i.usd for i in ITEMS if i.used_in in ("sleeves", *modules))


# --- tables -------------------------------------------------------------------------------------------------------------

def _table(head: list[str], rows: list[list[str]]) -> list[str]:
    return ["| " + " | ".join(head) + " |", "|" + "---|" * len(head), *("| " + " | ".join(r) + " |" for r in rows)]


def pins() -> list[str]:
    return _table(["Contact", "Name", "What it does", "Thumb's bay", "Fingers' bay"],
                  [[str(c.number), c.name, c.does, c.thumb_pin, c.finger_pin] for c in CONTACTS])


def names() -> list[str]:
    rows = []
    for name, ohms in MODULES.items():
        low, high = span(ohms)
        rows.append([name, f"{ohms / 1000:g} kΩ", f"{level(ohms):.2f} V", f"{low:.2f} to {high:.2f} V",
                     f"{LIMITS[name][0]:.2f} to {LIMITS[name][1]:.2f} V",
                     ", ".join(f"0x{a:02x}" for a in ADDRESS[name]), MADE_OF[name]])
    low, _ = span(math.inf)
    rows.append(["nothing", "none", f"{LOGIC:.2f} V", f"{low:.2f} V or more", f"above {LIMITS['screen'][1]:.2f} V", "none",
                 "no power on any contact"])
    return _table(["Module", "Resistor", "DET, dry", "DET, sweaty, and every error the wrong way", "Taken for it",
                   "Must answer at", "Inside"], rows)


def prices() -> list[str]:
    where = {"sleeves": "both sleeves, hooks, controller"}
    rows = [[f"[{i.what}]({i.link})" if i.link else i.what, where.get(i.used_in, i.used_in), f"${i.usd:,.2f}",
             "maker's page" if i.link else "guess"] for i in ITEMS]
    return _table(["Part", "For", "Price", "From"], rows)


TABLES = (pins, names, prices)


if __name__ == "__main__":
    for make in TABLES:
        print("\n".join(make(), ), end="\n\n")
    print({k: round(v, 3) for k, v in wiring().items()})
    print({k: cost(*m) for k, m in (("A", ("stick", "mouse")), ("B", ("stick", "pad")), ("C", ("screen", "mouse")))},
          "everything:", cost(*MODULES))
