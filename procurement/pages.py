"""Tables of the ordering playbook and the architecture page that come from the shopping list."""

from __future__ import annotations

import re
from collections.abc import Iterable
from decimal import ROUND_HALF_UP, Decimal
from pathlib import Path

from . import crown, master, orders, tiers
from .master import WAVES, Line
from .orders import due, slowest, table

PAGES = (master.HERE / "ORDERING_PLAYBOOK.md", master.HERE / "TIERS_SML.md",
         master.HERE.parent / "docs" / "ARCHITECTURE.md")
BLOCK = re.compile(r"(<!-- table: (.+?) -->\n)(.*?)(<!-- end -->)", re.S)

SHIPPING = Decimal("0.20")  # sales tax, duty and parcels together: a guess, see the playbook
RESERVE = {1: Decimal("0.15"), 2: Decimal("0.20"), 3: Decimal("0.20"), 4: Decimal("0.20")}
SLOW_DAYS = 28
CAREFUL = re.compile(r"lithium|flammable|laser product|hazard|infrared eye safety|fda", re.I)


def tens(amount: Decimal) -> Decimal:
    return (amount / 10).quantize(Decimal(1), ROUND_HALF_UP) * 10


def allowance(wave: int) -> tuple[Decimal, Decimal, Decimal]:
    """(shipping, reserve, budget) for what a wave has to buy, in dollars."""
    net = master.total(due(master.pick(wave)))
    ship, spare = tens(net * SHIPPING), tens(net * RESERVE[wave])
    return ship, spare, tens(net + ship + spare)


def waves() -> str:
    rows = []
    for wave in (1, 2, 3):
        ship, spare, budget = allowance(wave)
        lines = master.pick(wave)
        rows.append([f"[**{wave}**](orders/README.md#{anchor(wave)})", WAVES[wave][0],
                     *(f"{master.total(x for x in lines if x.need == n):,.0f}" for n in ("staff", "test")),
                     f"{ship:,.0f}", f"{spare:,.0f}", f"**{budget:,.0f}**",
                     f"{master.total(x for x in lines if x.need == 'tool'):,.0f}",
                     f"{master.total(x for x in lines if x.need == 'option'):,.0f}", slowest(due(lines))])
    columns = list(zip(*rows))
    whole = [f"{sum(int(c.strip('*').replace(',', '')) for c in columns[n]):,}" for n in range(2, 9)]
    rows.append(["", "**Together**", *(f"**{c}**" for c in whole), ""])
    head = ["Wave", "What", "Parts of the staff, $", "Test gear, $", "Shipping, duty, tax, $", "Reserve, $",
            "**Budget, $**", "Tools if you have none, $", "Optional, $", "Slowest line"]
    return table(head, rows, set(head[2:9]))


def anchor(wave: int) -> str:
    what = WAVES[wave][0]
    return re.sub(r"[^\w\- ]", "", f"wave {wave}: {what}".lower()).replace(" ", "-")


def slow() -> str:
    lines = [x for x in master.lines() if x.wave < 4 and x.lead_days[1] >= SLOW_DAYS and x.need != "option"]
    lines.sort(key=lambda x: (x.wave, -x.lead_days[1]))
    return table(["Wave", "Part", "Seller", "Lead time", "If it is too slow"],
                 [[str(x.wave), x.description, x.vendor, x.lead_time, x.substitute] for x in lines], {"Wave"})


def careful() -> str:
    lines = [x for x in master.lines() if CAREFUL.search(x.ship_notes)]
    return table(["Wave", "Part", "Seller", "What to mind"],
                 [[str(x.wave), x.description, x.vendor, x.ship_notes] for x in lines], {"Wave"})


def spares() -> str:
    """What the spares cost, dearest first."""
    lines = [(x.extended_usd - x.build_usd, x) for x in master.lines() if x.need == "staff" and x.spares]
    lines = sorted((p for p in lines if p[0] >= 5), key=lambda p: -p[0])
    rows = [[x.description, master.plain(x.spares), f"{cost:.2f}"] for cost, x in lines]
    everything = sum((x.extended_usd - x.build_usd for x in master.pick(None, "staff")), Decimal())
    rows.append(["**All spares, with the small ones**", "", f"**{everything:.2f}**"])
    return table(["Spare", "How many", "$"], rows, {"How many", "$"})


def phase(which: tuple[int, ...], reserve: Decimal) -> str:
    """Cost by seller, for the architecture page."""
    rows, sums = [], []
    for (wave, vendor), lines in orders.groups().items():
        net = master.total(due(lines))
        if wave in which and net:
            dollars = int(net.quantize(Decimal(1), ROUND_HALF_UP))
            sums.append(dollars)
            link = f"../procurement/orders/wave{wave}/{orders.slug(vendor)}.md"
            rows.append([f"[{vendor}]({link})", str(len(due(lines))), f"{dollars:,}"])
    total = Decimal(sum(sums))
    rows += [["**Total**", "", f"**{total:,}**"],
             [f"**With {100 * reserve:.0f}% contingency**", "", f"**{tens(total * (1 + reserve)):,}**"]]
    return table(["Seller", "Lines", "Cost"], rows, {"Lines", "Cost"})


def tables() -> dict[str, str]:
    return {"waves": waves(), "slow": slow(), "careful": careful(), "spares": spares(),
            "crown": crown.summary(), "phase 0": phase((1,), RESERVE[1]), "phase 1": phase((2, 3), RESERVE[2])} | {
        f"sheets {w}": orders.sheets_table(w) for w in WAVES} | tiers.tables()


def filled(text: str) -> str:
    fresh = tables()
    return BLOCK.sub(lambda m: f"{m[1]}{fresh[m[2]]}\n{m[4]}" if m[2] in fresh else m[0], text)


def stale() -> list[Path]:
    return [p for p in PAGES if filled(p.read_text(encoding="utf-8")) != p.read_text(encoding="utf-8")]


def write() -> None:
    for page in stale():
        page.write_text(filled(page.read_text(encoding="utf-8")), encoding="utf-8")
        print(f"wrote the tables of {page.name}")


def quoted(some: Iterable[Line]) -> str:
    """A sum as the pages quote it, to the nearest ten dollars."""
    return f"${tens(master.total(some)):,}"
