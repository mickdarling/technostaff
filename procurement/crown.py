"""The choice of head. The waves buy the open crown; here are its checks, and what the closed head would need instead.

The crown's own parts are in ``crown_bom.csv``, next to the list of everything else. See docs/OPEN_CROWN.md.
"""

from __future__ import annotations

from collections import Counter
from decimal import Decimal
from pathlib import Path

from cad import fasteners
from cad.assembly import CROWN_OUT, dims
from hardware.electrical import harness

from . import master, orders
from .orders import table

FOLDER = orders.OUT / "closed_head"
STAYS = {"filter_holder": "the bench rig of wave 1 needs it"}  # replaced in the staff, but ordered all the same

# Screws that only the crown has. Every other one comes out of a pack of wave 2.
SCREW_IDS = {("M3 × 16", "pan head"): "m3x16_pan", ("M2.5 × 8", "socket head"): "m2p5x8_shcs",
             ("M2.5 × 8", "self-tapping, countersunk"): "m2p5x8_selftap_csk",
             ("M2.5 × 16", "self-tapping, pan head"): "m2p5x16_selftap",
             ("M3 × 8", "socket head"): "m3x8_shcs", ("M3 × 6", "pan head, washer"): "m3x6_pan"}
CAMERA_SCREWS = {"m2x6_more": 12}  # four for each deck camera and the one beside the projector: no step in the CAD
CHOSEN = {"crown_camera_cable"}  # cables that no wiring table has: they come with a camera of your choice


def replaced() -> list[str]:
    """Left off the sheets is what the crown replaces, and nothing else."""
    want = {x.part_id for x in master.listed() if x.design_id in CROWN_OUT} - set(STAYS) | {"hdmi_ffc"}
    return [f"{k}: " + ("the crown replaces it, but it is still ordered" if k in want else "left out, but still needed")
            for k in sorted(want ^ set(master.CLOSED_HEAD))]


def screws(known: dict[tuple[str, str], str]) -> list[str]:
    """The crown's own screws are on its list, and the packs of wave 2 are large enough for the others."""
    need: Counter[str] = Counter(CAMERA_SCREWS)
    d = dims("crown")
    for s in fasteners.CROWN_SCREWS:
        n = fasteners.count(s, d)
        need[(known | SCREW_IDS)[s.size, s.kind]] += n
        need["m3_washer"] += n if "washer" in s.kind else 0
        need["insert_m3"] += n if s.into == "heat-set insert" and s.step != fasteners.CROWN_SCREWS[0].step else 0
    ours, theirs = ({x.part_id: x for x in some} for some in (master.crown(), master.listed()))
    bad = []
    for k, n in need.items():
        if k in ours and ours[k].quantity != n:
            bad.append(f"{k}: {n} in the crown, {ours[k].quantity} on its list")
        elif k not in ours and k not in theirs:
            bad.append(f"{k}: on neither list")
        elif k not in ours and theirs[k].quantity + n > theirs[k].order_units * theirs[k].pack:
            bad.append(f"{k}: the packs of wave 2 are too small for the crown as well")
    return bad


def wiring() -> list[str]:
    """Every ready-made cable is bought, and the packs of the waves hold enough wire and plugs for this crown."""
    need: dict[str, float] = {}
    for c in harness.CROWN_CABLES:
        parts: list[tuple[str, float]] = [(f"wire_{gauge}", c.length("crown") / 1000) for _, gauge in c.wires]
        parts += [(c.part, 1)] if c.part else []
        parts += [p for end in (c.a, c.b) for p in harness.plug_parts(end, c, harness.CROWN_CABLES)]
        for k, n in parts:
            need[k] = need.get(k, 0) + n
    ours, theirs = ({x.part_id: x for x in some} for some in (master.crown(), master.listed()))
    bad = [f"{k}: bought for the crown, but in none of its cables" for k, x in ours.items()
           if x.design_id == "crown_cables" and k not in need and k not in CHOSEN]
    for k, n in need.items():
        if k in ours and ours[k].quantity != n:
            bad.append(f"{k}: {n} in the crown's cables, {ours[k].quantity} on its list")
        elif k not in ours and (k not in theirs or n > theirs[k].order_units * theirs[k].pack):
            bad.append(f"{k}: the crown's cables need {n:g}, more than the waves bring")
    return bad


# --- pages ------------------------------------------------------------------------------------------------------------

def dearer() -> Decimal:
    """How much more the waves cost with the open crown than with the closed head."""
    return master.total(master.crown()) - master.total(master.closed_head())


def summary() -> str:
    """For the playbook: what the choice of head does to the orders."""
    whole = master.total(x for x in master.lines() if x.wave < 4 and x.need in ("staff", "test"))
    ours, theirs = master.crown(), master.closed_head()
    page = "orders/closed_head/README.md"
    body = [["**Waves 1 to 3, with the open crown**", f"**{whole:,.2f}**"],
            [f"The crown's own {len(ours)} lines", f"−{master.total(ours):,.2f}"],
            [f"[The closed head's]({page}), {len(theirs)} lines", f"{master.total(theirs):,.2f}"],
            ["Waves 1 to 3, with the closed head that turns", f"{whole - dearer():,.2f}"]]
    return table(["", "$"], body, {"$"})


def index() -> str:
    """One page for the head that is not built. Its lines are in the list, and on no sheet."""
    theirs, ours = master.closed_head(), master.crown()
    buy = [[x.description, x.vendor, str(x.wave), str(x.order_units), f"{x.extended_usd:,.2f}",
            master.CLOSED_HEAD[x.part_id]] for x in theirs]
    buy.append(["**Sum**", "", "", "", f"**{master.total(theirs):,.2f}**", ""])
    leave = [[x.description, f"[{x.vendor}](../wave{x.wave}/{orders.slug(x.vendor)}.md)", str(x.wave),
              f"{x.extended_usd:,.2f}"] for x in ours]
    leave.append(["**Sum**", "", "", f"**{master.total(ours):,.2f}**"])
    return "\n".join([
        "# The closed head, which is not on the order sheets", "",
        "**The waves buy the [open crown](../../../docs/OPEN_CROWN.md).** That is Mick's choice of 2027-01-01. The "
        "closed head, where projector, mirror and shroud turn together, stays in this project for comparison. Its "
        "parts are still drawn and tested. **Order one head, not both.**", "",
        f"Whoever wants it all the same buys these {len(theirs)} lines for ${master.total(theirs):,.2f}, and leaves "
        f"out the crown's {len(ours)}, ${master.total(ours):,.2f}.", "",
        "## Buy", "", table(["Part", "Seller", "Wave", "Order", "$", "Why the crown needs none"], buy,
                            {"Wave", "Order", "$"}), "",
        "## Leave out", "", table(["Part", "On the sheet of", "Wave", "$"], leave, {"Wave", "$"}), "",
        "The flat ribbons of wave 1 serve both heads. Three are ordered: the crown uses one, and this head two. Its "
        "cables are in the [first cut list](../../../hardware/electrical/harness_cutlist.csv).", "",
        "This page is generated from [`master_bom.csv`](../../master_bom.csv) by "
        "`python3 -m procurement --write`.", ""])


def files() -> dict[Path, str]:
    return {FOLDER / "README.md": index(), FOLDER / "closed_head.csv": orders.sheet_csv(master.closed_head())}
