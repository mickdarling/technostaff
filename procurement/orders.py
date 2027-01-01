"""One order sheet for each seller in each wave, as a table to upload and as a page to read."""

from __future__ import annotations

import csv
import io
import re
from collections.abc import Iterable
from decimal import Decimal
from pathlib import Path

from . import master, tiers
from .master import FIELDS, NEEDS, WAVES, Line, usd

OUT = master.HERE / "orders"
HEADERS = {f: f.replace("_", " ").capitalize() for f in FIELDS} | {
    "part_id": "Part ID", "design_id": "Design ID", "mpn": "MPN", "vendor_sku": "Vendor SKU", "url": "URL",
    "spares": "Spares qty", "unit_usd": "Unit USD", "extended_usd": "Extended USD", "wave": "Order wave",
    "mass_g_each": "Mass g each", "ship_notes": "Shipping and hazmat notes",
    "substitute": "Substitute or second source", "lead_time": "Estimated lead time"}
SHOWN = ("#", "Part ID", "Description", "Manufacturer", "MPN / SKU", "Vendor", "Qty", "Spares", "Order", "Unit $",
         "Extended $", "Wave", "Lead time", "Shipping notes", "Substitute", "Notes")
RIGHT = {"#", "Qty", "Spares", "Order", "Unit $", "Extended $", "Wave"}

# What to send or do besides the list. Links are from orders/waveN/.
HOW = {
    "Machine shop, by quote": "Ask three shops. Send the "
        "[machining package](../../../manufacturing/cnc_rfq_package.md), its schedules for the "
        "[shaft](../../../manufacturing/cnc_parts_schedule.csv) and the "
        "[crown](../../../manufacturing/crown_cnc_schedule.csv), the drawings named below and the part's file "
        "from [`cad/step`](../../../cad/step). **Check first which parts wait for a measurement**: the schedules' "
        "column *order* says so. The crown's cradle waits until the projector has been measured.",
    "JLC3DP": "Upload the STL files named below. **Choose the material for each: the crown's neck is aluminium 6061, "
        "printed in metal, and the others are nylon, in one colour.** Upload the neck first and look at its price, "
        "which is a guess here. Settings and what to ream and tap afterwards are in the "
        "[print package](../../../manufacturing/3d_print_sls_package.md).",
    "Printed at home": "Not an order: a list of print jobs. Settings are in the "
        "[print package](../../../manufacturing/3d_print_sls_package.md). The filament is on Amazon's sheet in wave 1.",
    "JLCPCB": "**Cannot be ordered yet: the Gerber files do not exist.** Someone has to draw the boards from the "
        "[board specification](../../../hardware/electrical/pcb_spec.md), and someone else has to check them. The "
        "small parts below are fitted by the board maker from its own stock. Numbers starting with C are "
        "those of LCSC, its supplier, and so are the prices. **The crown board is the exception:** "
        "[its files](../../../hardware/electrical/pcb_spec.md#the-crown-boards-files) are made and pass the project's "
        "own check. Have somebody look at them first, then order it with the others.",
    "PCBWay": "**Cannot be ordered yet: the Gerber files do not exist.** Hard gold on the rings, at least 0.75 µm. "
        "See the [board specification](../../../hardware/electrical/pcb_spec.md).",
    "DragonPlate": "Ask for the slotting before buying the tube, and buy the tube from whoever will slot it. Send the "
        "[tube specification](../../../manufacturing/cfrp_tube_and_galvanic_spec.md) and the "
        "[drawing](../../../cad/drawings/spine_tube.svg).",
    "SendCutSend": "Two orders, both in millimetres. **The crown's fins come first:** upload their DXF files, choose "
        "304 stainless, .074 in, and no other service. The shop does "
        "[not countersink](https://sendcutsend.com/services/countersinking/) steel, and it does not sell "
        "[2.0 mm](https://sendcutsend.com/stainless-steel). At home: round both long edges, then countersink the two "
        "holes that the drawing names. **The spine's blades wait for the measured tube:** "
        "[`spine_blade.dxf`](../../../cad/dxf/spine_blade.dxf), bare, without their anodising. They then go to the "
        "anodiser with the collars, so that the black matches.",
    "First Surface Mirror": "Write first: do they cut corners, and how flat is their 3 mm glass? Ask for a price for "
        "two. The second costs little when it is cut with the first.",
    "OSH Cut": "Upload [`dock_base.dxf`](../../../cad/dxf/dock_base.dxf), in millimetres. Countersinks and powder coat "
        "at the same shop, if it will.",
    "DigiKey": "The site takes the CSV beside this page: choose *MPN* and *Order units* as columns. Check every match.",
    "Newark": "The site takes the CSV beside this page: choose *MPN* and *Order units* as columns.",
    "McMaster-Carr": "Paste *Vendor SKU* and *Order units* into the order pad. The part numbers were not checked on "
        "the site, which hides its pages from programs: compare each size with the description.",
    "Akizuki Denshi": "Through a buying service with an address in Japan. **Ask Ultimems for the FDA accession number "
        "first**, see [the playbook](../../ORDERING_PLAYBOOK.md#the-projectors-import).",
    "Battery Junction": "Lithium cells, by ground only. See "
        "[the playbook](../../ORDERING_PLAYBOOK.md#lithium-cells).",
    "BesTech Power": "Ask by e-mail for the trip current and its delay. If they cannot say, take the substitute.",
    "Thorlabs": "The meter is most of this sheet. **Before buying it, ask for a week's rent**: see "
        "[the playbook](../../ORDERING_PLAYBOOK.md#wave-1).",
}


def slug(vendor: str) -> str:
    return re.sub(r"[^a-z0-9]+", "-", vendor.lower()).strip("-")


def groups() -> dict[tuple[int, str], list[Line]]:
    """(wave, seller) -> lines, dearest seller first within a wave."""
    out: dict[tuple[int, str], list[Line]] = {}
    for x in master.lines():
        out.setdefault((x.wave, x.vendor), []).append(x)
    return dict(sorted(out.items(), key=lambda g: (g[0][0], -master.total(due(g[1])), g[0][1])))


def due(some: Iterable[Line]) -> list[Line]:
    """What the build itself needs. Tools and options are up to the buyer."""
    return [x for x in some if x.need in ("staff", "test")]


def slowest(some: Iterable[Line]) -> str:
    lines = list(some)
    return max(lines, key=lambda x: (x.lead_days[1], x.lead_days[0])).lead_time if lines else ""


def grams(some: Iterable[Line]) -> Decimal:
    """Weight of the pieces ordered, where it is known."""
    return sum(((x.quantity + x.spares) * x.mass_g_each for x in some), Decimal())


def sheet_csv(lines: list[Line]) -> str:
    rows = list(csv.reader(io.StringIO(master.dump(lines))))
    out = io.StringIO()
    csv.writer(out, lineterminator="\n").writerows([[HEADERS[f] for f in rows[0]], *rows[1:]])
    return out.getvalue()


def read(path: Path) -> list[Line]:
    back = {v: k for k, v in HEADERS.items()}
    with path.open(newline="", encoding="utf-8") as f:
        return [master.line({back[k]: v for k, v in row.items()}) for row in csv.DictReader(f)]


def table(head: Iterable[str], rows: Iterable[Iterable[str]], right: Iterable[str] = RIGHT) -> str:
    names, right = list(head), set(right)
    marks = ["---:" if n in right else "---" for n in names]
    body = [[str(c).replace("|", "/").replace("\n", " ") for c in r] for r in rows]
    return "\n".join("| " + " | ".join(r) + " |" for r in [names, marks, *body])


def part_name(x: Line) -> str:
    code = x.mpn if not x.vendor_sku or x.vendor_sku == x.mpn else f"{x.mpn} / {x.vendor_sku}"
    if re.match(r"(cad|hardware)/", code):
        return f"[{Path(code).name}](../../../{code})"
    return f"[{code}]({x.url})" if x.url else code


def rows(lines: list[Line], first: int = 1) -> list[list[str]]:
    guess = {"listed": "", "converted": " ᶜ", "estimate": " ᵉ"}
    return [[str(n), f"`{x.part_id}`", x.description, x.manufacturer, part_name(x), x.vendor,
             master.plain(x.quantity), master.plain(x.spares),
             str(x.order_units) + (f" × {master.plain(x.pack)}" if x.pack != 1 else ""),
             usd(x.unit_usd) + guess[x.price_basis], usd(x.extended_usd), str(x.wave), x.lead_time, x.ship_notes or "—",
             x.substitute, x.notes or "—"] for n, x in enumerate(lines, first)]


TITLES = {"staff": "Parts of the staff", "test": "Test and safety gear", "tool": "Tools, only if you have none",
          "option": "Optional"}


def sheet_md(wave: int, vendor: str, lines: list[Line]) -> str:
    what, when = WAVES[wave]
    need = due(lines)
    out = [f"# Wave {wave}: {vendor}", "",
           f"**Nothing on this sheet has been ordered.** {what}. {when}.", "",
           f"- To order: **${master.total(need):,.2f}** for {len(need)} {'line' if len(need) == 1 else 'lines'}"
           + "".join(f"; {TITLES[n].lower()}: ${master.total(got):,.2f}" for n in ("tool", "option")
                     if (got := [x for x in lines if x.need == n])) + ". Shipping, duty and tax are not in these sums."]
    if weight := grams(lines):
        out.append(f"- Weight of the staff's own parts on this sheet: {weight:,.0f} g, without packing.")
    out += [f"- Slowest line: {slowest(lines)}.",
            "- Ship to: ____________  Order number: ____________  Date: ____________"]
    if vendor in HOW:
        out.append(f"- {HOW[vendor]}")
    n = 1
    for need_kind in NEEDS:
        got = [x for x in lines if x.need == need_kind]
        if got:
            out += ["", f"## {TITLES[need_kind]}", "", table(SHOWN, rows(got, n))]
            n += len(got)
    out += ["", "ᵉ estimated, ᶜ converted from another currency, the rest seen on the seller's page on the date in the "
            f"[CSV]({slug(vendor)}.csv). **Check every price and stock before paying.** This page is generated from "
            "[`master_bom.csv`](../../master_bom.csv) and [`crown_bom.csv`](../../crown_bom.csv) by "
            "`python3 -m procurement --write`.", ""]
    return "\n".join(out)


def index() -> str:
    """The list of sheets."""
    out = ["# Order sheets", "",
           "**Nothing has been ordered.** One sheet for each seller in each wave, generated from "
           "[`master_bom.csv`](../master_bom.csv) and [`crown_bom.csv`](../crown_bom.csv) by "
           "`python3 -m procurement --write`. When to release which wave is "
           "in the [ordering playbook](../ORDERING_PLAYBOOK.md). The three `demo_tier` carts are for the living-room "
           "demo, not for the staff: see [small, medium, large](../TIERS_SML.md).", "",
           "**Which head?** The waves buy the [open crown](../../docs/OPEN_CROWN.md). The closed head, which turns as "
           "a whole, is [not on the sheets](closed_head/README.md)."]
    for wave, (what, when) in WAVES.items():
        title = what if wave == 4 else what.lower()
        out += ["", f"## Wave {wave}: {title}", "", f"{when}.", "", sheets_table(wave, "")]
    return "\n".join([*out, ""])


def sheets_table(wave: int, base: str = "orders/") -> str:
    body = []
    got = {v: x for (w, v), x in groups().items() if w == wave}
    for vendor, lines in got.items():
        extra = master.total(x for x in lines if x.need in ("tool", "option"))
        body.append([f"[{vendor}]({base}wave{wave}/{slug(vendor)}.md)", str(len(lines)),
                     f"{master.total(due(lines)):,.2f}", f"{extra:,.2f}" if extra else "—", slowest(lines)])
    every = [x for lines in got.values() for x in lines]
    extra = master.total(x for x in every if x.need in ("tool", "option"))
    body.append(["**Sum**", f"**{len(every)}**", f"**{master.total(due(every)):,.2f}**",
                 f"**{extra:,.2f}**" if extra else "—", ""])
    return table(["Seller", "Lines", "To order, $", "Tools and options, $", "Slowest line"], body,
                 {"Lines", "To order, $", "Tools and options, $"})


def files() -> dict[Path, str]:
    from . import crown  # it is built on this module

    out = {OUT / "README.md": index()} | crown.files()
    for (wave, vendor), lines in groups().items():
        folder = OUT / f"wave{wave}"
        out[folder / f"{slug(vendor)}.csv"] = sheet_csv(lines)
        out[folder / f"{slug(vendor)}.md"] = sheet_md(wave, vendor, lines)
    return out | {OUT / name: text for name, text in tiers.files().items()}


def stale() -> list[Path]:
    """Sheets that differ from the list, are missing, or belong to nobody."""
    fresh = files()
    old = {p for p in OUT.glob("**/*") if p.is_file()}
    return sorted([p for p, text in fresh.items() if p not in old or p.read_text(encoding="utf-8") != text]
                  + [p for p in old if p not in fresh and p.suffix in (".csv", ".md")])


def write() -> None:
    fresh = files()
    for path in stale():
        if path in fresh:
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_text(fresh[path], encoding="utf-8")
            print(f"wrote {path.relative_to(master.HERE)}")
        else:
            path.unlink()  # a seller that is no longer on the list
            print(f"removed {path.relative_to(master.HERE)}")
