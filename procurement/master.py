"""The master parts list. Money and weights are decimals, so that sums come out exact to the cent."""

from __future__ import annotations

import csv
import io
import math
import re
from collections.abc import Iterable, Mapping
from dataclasses import dataclass, fields, replace
from decimal import Decimal
from functools import lru_cache
from pathlib import Path

HERE = Path(__file__).resolve().parent
PATH = HERE / "master_bom.csv"
CROWN = HERE / "crown_bom.csv"  # the head's own lines
CENT = Decimal("0.01")

NEEDS = {
    "staff": "part of the staff or its dock",
    "test": "needed to build or test it safely, and stays on the bench",
    "tool": "buy only if you have none and cannot borrow one",
    "option": "not needed for Gen 1 to work",
}
BASES = {"listed": "seen on the seller's page on the date shown", "converted": "seen in another currency",
         "estimate": "not seen for this seller: check before ordering"}
WAVES = {
    1: ("Bench rig, laser safety and test gear", "Now"),
    2: ("Mechanical parts", "After the bench rig has passed stage 0"),
    3: ("Electronics, battery, dock and harness", "After the bench rig has passed stage 0"),
    4: ("Gen 2, optional", "Not before Gen 1 works"),
}
# Lines that only the closed head needs, the one that turns as a whole. Mick chose the open crown on 2027-01-01.
CLOSED_HEAD = {
    "hdmi_ffc": "The projector's cable no longer crosses a joint that turns. Bench test R11 then needs only the thin "
                "cable",
    "head_base": "The projector stands in the neck",
    "spindle": "Only the mirror turns, on the pan motor's own shaft",
    "projector_cradle": "The crown's cradle has a round flange",
    "crown_shell": "Four fins, and air",
    "bearing_cap": "Went with the spindle",
    "pan_housing": "The neck takes its place",
    "mirror_carrier": "The crown's mirror has another size",
    "yoke_motor_arm": "The crown's yoke is one piece",
    "yoke_bearing_arm": "The same",
    "camera_bracket": "The shelf in the neck takes its place",
    "mirror": "75 x 75 mm does not turn between the fins",
    "window_glass": "There is no window",
    "glass_cutting": "The same",
    "low_bearing": "One thin bearing is enough",
}
# Of these the closed head uses more: the rest of the packs are spares.
FEWER = {"ribbon_20": 1}  # one goes up a fin; the closed head's second one crosses the joint that turns
LEAD = re.compile(r"(\d+)(?:-(\d+))? (day|week)s?")


@dataclass(frozen=True)
class Line:
    """One thing to order. ``quantity`` is what the build uses, in pieces or metres; a ``pack`` holds that many."""

    part_id: str
    design_id: str  # its row in docs/bom.csv; empty for tools and test gear
    need: str
    description: str
    manufacturer: str
    mpn: str
    vendor: str
    vendor_sku: str
    url: str
    wave: int
    quantity: Decimal
    spares: Decimal
    pack: Decimal
    unit_usd: Decimal  # for one pack
    price_basis: str
    checked: str
    lead_time: str
    ship_notes: str
    substitute: str
    mass_g_each: Decimal  # per piece or metre
    notes: str

    @property
    def order_units(self) -> int:
        return math.ceil((self.quantity + self.spares) / self.pack)

    @property
    def extended_usd(self) -> Decimal:
        """What the order costs, spares included."""
        return self.unit_usd * self.order_units

    @property
    def build_usd(self) -> Decimal:
        """What one staff's share costs: whole packs, without spares."""
        return self.unit_usd * math.ceil(self.quantity / self.pack)

    @property
    def build_g(self) -> Decimal:
        return self.quantity * self.mass_g_each

    @property
    def lead_days(self) -> tuple[int, int]:
        m = LEAD.fullmatch(self.lead_time)
        if not m:
            raise ValueError(f"{self.part_id}: cannot read the lead time {self.lead_time!r}")
        days = 7 if m[3] == "week" else 1
        return int(m[1]) * days, int(m[2] or m[1]) * days


NUMBERS = ("quantity", "spares", "pack", "unit_usd", "mass_g_each")
COMPUTED = {"order_units": lambda line: str(line.order_units), "extended_usd": lambda line: usd(line.extended_usd)}
FIELDS = ("part_id", "design_id", "need", "wave", "description", "manufacturer", "mpn", "vendor", "vendor_sku", "url",
          "quantity", "spares", "pack", "order_units", "unit_usd", "extended_usd", "price_basis", "checked",
          "lead_time", "ship_notes", "substitute", "mass_g_each", "notes")
assert set(FIELDS) == {f.name for f in fields(Line)} | set(COMPUTED)


def usd(amount: Decimal) -> str:
    """Exact cents. Raises when an amount is not a whole number of cents."""
    cents = amount.quantize(CENT)
    if cents != amount:
        raise ValueError(f"{amount} is not in whole cents")
    return f"{cents:.2f}"


def plain(number: Decimal) -> str:
    """12.50 becomes 12.5, and 100 stays 100."""
    text = f"{number:f}"
    return text.rstrip("0").rstrip(".") if "." in text else text


def line(row: Mapping[str, object]) -> Line:
    got = {f.name: str(row.get(f.name) or "").strip() for f in fields(Line)}
    return Line(**{k: Decimal(v or "0") if k in NUMBERS else int(v) if k == "wave" else v
                   for k, v in got.items()})  # type: ignore[arg-type]


def dump(lines: Iterable[Line]) -> str:
    out = io.StringIO()
    writer = csv.writer(out, lineterminator="\n")
    writer.writerow(FIELDS)
    for x in lines:
        writer.writerow([COMPUTED[f](x) if f in COMPUTED else usd(x.unit_usd) if f == "unit_usd" else
                         plain(getattr(x, f)) if f in NUMBERS else getattr(x, f) for f in FIELDS])
    return out.getvalue()


def read(text: str) -> tuple[Line, ...]:
    return tuple(line(r) for r in csv.DictReader(io.StringIO(text)))


@lru_cache(maxsize=1)
def listed() -> tuple[Line, ...]:
    """Every line of the list. Those in ``CLOSED_HEAD`` are not ordered."""
    return read(PATH.read_text(encoding="utf-8"))


@lru_cache(maxsize=1)
def crown() -> tuple[Line, ...]:
    """The open crown's own lines."""
    return read(CROWN.read_text(encoding="utf-8"))


def lines() -> tuple[Line, ...]:
    """What to order: the staff with the open crown, its dock, and the gear to test them."""
    stay = [x for x in listed() if x.part_id not in CLOSED_HEAD]
    for n, x in enumerate(stay):
        if fewer := x.quantity - FEWER.get(x.part_id, x.quantity):
            stay[n] = replace(x, quantity=x.quantity - fewer, spares=x.spares + fewer)
    return (*stay, *crown())


def closed_head() -> list[Line]:
    """What the head that turns as a whole would need in place of the open crown's own lines."""
    return [x for x in listed() if x.part_id in CLOSED_HEAD]


def by_design(some: Iterable[Line] | None = None) -> dict[str, list[Line]]:
    """Row of docs/bom.csv -> the lines that make it up."""
    out: dict[str, list[Line]] = {}
    for x in lines() if some is None else some:
        if x.design_id:
            out.setdefault(x.design_id, []).append(x)
    return out


def total(some: Iterable[Line]) -> Decimal:
    return sum((x.extended_usd for x in some), Decimal())


def pick(wave: int | None = None, *needs: str) -> list[Line]:
    """Lines of a wave, or of all, with any of the needs named."""
    return [x for x in lines() if wave in (None, x.wave) and (not needs or x.need in needs)]
