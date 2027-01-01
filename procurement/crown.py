"""Order sheets for the crown that stands still: what to buy for it, and what to leave off the three waves.

The crown is an option, so its parts are in a list of their own, ``crown_bom.csv``. See docs/OPEN_CROWN.md.
"""

from __future__ import annotations

from collections import Counter
from decimal import Decimal
from functools import lru_cache
from pathlib import Path

from cad import fasteners
from cad.assembly import CROWN_OUT, dims
from hardware.electrical import harness

from . import master, orders
from .master import Line
from .orders import table

PATH = master.HERE / "crown_bom.csv"
FOLDER = orders.OUT / "crown"

# Lines of the shopping list that this crown does without.
LEFT_OUT = {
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
STAYS = {"filter_holder": "the bench rig of wave 1 needs it"}  # replaced in the staff, but ordered all the same

# Screws that only the crown has. Every other one comes out of a pack of wave 2.
SCREW_IDS = {("M3 × 16", "pan head"): "m3x16_pan", ("M2.5 × 8", "socket head"): "m2p5x8_shcs",
             ("M2.5 × 8", "self-tapping, countersunk"): "m2p5x8_selftap_csk",
             ("M3 × 6", "pan head, washer"): "m3x6_pan"}
CAMERA_SCREWS = {"m2x6_more": 12}  # four for each deck camera and the one beside the projector: no step in the CAD
CHOSEN = {"crown_camera_cable"}  # cables that no wiring table has: they come with a camera of your choice

HOW = {
    "Machine shop, by quote": "Ask the shops that quote for wave 2. Send the "
        "[machining package](../../../manufacturing/cnc_rfq_package.md#the-crown-that-stands-still), the crown's "
        "[schedule](../../../manufacturing/crown_cnc_schedule.csv), the drawings named below and the part's file from "
        "[`cad/step`](../../../cad/step). **The cradle waits until the projector has been measured.**",
    "JLC3DP": "Upload the STL files named below, with the parts of wave 2 that stay. **Choose the material for each: "
        "the neck is aluminium 6061, printed in metal, and the others are nylon.** Upload the neck first and look at "
        "its price, which is a guess here. What to ream, what to tap and which inserts go in: the crown's "
        "[print schedule](../../../manufacturing/crown_print_schedule.csv).",
    "Printed at home": "Not an order: a print job. Black ASA, solid. The filament is on Amazon's sheet in wave 1.",
    "SendCutSend": "Upload the DXF file, in millimetres. Choose 304 stainless, .074 in, and no other service: the shop "
        "does [not countersink](https://sendcutsend.com/services/countersinking/) steel, and it does not sell "
        "[2.0 mm](https://sendcutsend.com/stainless-steel). At home: round both long edges, then countersink the two "
        "holes that the drawing names.",
    "JLCPCB": "**Have somebody look at it first.** The files are made and pass the project's own check. What to "
        "upload is in the [board specification](../../../hardware/electrical/pcb_spec.md#the-crown-boards-files). "
        "Order it with the three boards of wave 3.",
    "First Surface Mirror": "Write first: do they cut corners, and how flat is their 3 mm glass? Ask for a price for "
        "two. The second costs little when it is cut with the first.",
}


@lru_cache(maxsize=1)
def lines() -> tuple[Line, ...]:
    return master.read(PATH.read_text(encoding="utf-8"))


def left_out() -> list[Line]:
    return [x for x in master.lines() if x.part_id in LEFT_OUT]


def groups() -> dict[str, list[Line]]:
    """Seller -> lines, dearest seller first."""
    out: dict[str, list[Line]] = {}
    for x in lines():
        out.setdefault(x.vendor, []).append(x)
    return dict(sorted(out.items(), key=lambda g: (-master.total(g[1]), g[0])))


def replaced() -> list[str]:
    """The waves lose what the crown replaces, and nothing else."""
    want = {x.part_id for x in master.lines() if x.design_id in CROWN_OUT} - set(STAYS) | {"hdmi_ffc"}
    return [f"{k}: " + ("the crown replaces it, but it is still ordered" if k in want else "left out, but still needed")
            for k in sorted(want ^ set(LEFT_OUT))]


def screws(known: dict[tuple[str, str], str]) -> list[str]:
    """The crown's own screws are on its list, and the packs of wave 2 are large enough for the others."""
    need: Counter[str] = Counter(CAMERA_SCREWS)
    d = dims("crown")
    for s in fasteners.CROWN_SCREWS:
        n = fasteners.count(s, d)
        need[(known | SCREW_IDS)[s.size, s.kind]] += n
        need["m3_washer"] += n if "washer" in s.kind else 0
        need["insert_m3"] += n if s.into == "heat-set insert" and s.step != fasteners.CROWN_SCREWS[0].step else 0
    ours, theirs = ({x.part_id: x for x in some} for some in (lines(), master.lines()))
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
    ours, theirs = ({x.part_id: x for x in some} for some in (lines(), master.lines()))
    bad = [f"{k}: bought for the crown, but in none of its cables" for k, x in ours.items()
           if x.design_id == "crown_cables" and k not in need and k not in CHOSEN]
    for k, n in need.items():
        if k in ours and ours[k].quantity != n:
            bad.append(f"{k}: {n} in the crown's cables, {ours[k].quantity} on its list")
        elif k not in ours and (k not in theirs or n > theirs[k].order_units * theirs[k].pack):
            bad.append(f"{k}: the crown's cables need {n:g}, more than the waves bring")
    return bad


# --- pages ------------------------------------------------------------------------------------------------------------

def saved() -> Decimal:
    """How much less the waves cost with this crown. Below zero if it is dearer."""
    return master.total(left_out()) - master.total(lines())


def summary() -> str:
    """For the playbook: what the choice of head does to the orders."""
    whole = master.total(x for x in master.lines() if x.wave < 4 and x.need in ("staff", "test"))
    body = [["Waves 1 to 3, with today's head", f"{whole:,.2f}"],
            [f"[Leave out](orders/crown/README.md#leave-out), {len(LEFT_OUT)} lines",
             f"−{master.total(left_out()):,.2f}"],
            [f"[Buy instead](orders/crown/README.md#buy), {len(lines())} lines", f"{master.total(lines()):,.2f}"],
            ["**Waves 1 to 3, with the crown that stands still**", f"**{whole - saved():,.2f}**"]]
    return table(["", "$"], body, {"$"})


def index() -> str:
    late = [x for x in left_out() if x.wave > 1]
    early = [x for x in left_out() if x.wave == 1]
    buy = [[f"[{v}]({orders.slug(v)}.md)", str(len(some)), f"{master.total(some):,.2f}", orders.slowest(some)]
           for v, some in groups().items()]
    buy.append(["**Sum**", f"**{len(lines())}**", f"**{master.total(lines()):,.2f}**", ""])
    out = [[x.description, f"[{x.vendor}](../wave{x.wave}/{orders.slug(x.vendor)}.md)", str(x.wave),
            f"{x.extended_usd:,.2f}", LEFT_OUT[x.part_id]] for x in left_out()]
    out.append(["**Sum**", "", "", f"**{master.total(left_out()):,.2f}**", ""])
    return "\n".join([
        "# Orders for the crown that stands still", "",
        "**Nothing here has been ordered.** These sheets are for the [open crown](../../../docs/OPEN_CROWN.md), with "
        "its four fins and one turning mirror. It takes the place of today's head. **Order one of them, not both.**",
        "",
        f"- **Buy** what is on these sheets: ${master.total(lines()):,.2f}, together with wave 2.",
        f"- **Leave out** {len(LEFT_OUT)} lines of the other sheets: ${master.total(left_out()):,.2f}.",
        f"- **You can decide late.** Only ${master.total(early):,.2f} of wave 1 depends on the head. The other "
        f"${master.total(late):,.2f} waits until the bench rig has passed.",
        "", "## Buy", "", table(["Seller", "Lines", "$", "Slowest line"], buy, {"Lines", "$"}), "",
        "| Step | Order | Waits for |", "|---|---|---|",
        "| a | Fins, mirror, screws, cables | The bench rig's gate, and the glass cutter's answer |",
        "| b | Cradle and deck | The projector's measured pin holes |",
        "| c | Nylon parts, in one order with those of wave 2 | The bolt circles of both motors |",
        "| d | Lid, printed at home | The filter's measured thickness |",
        "| e | Crown board | A review of its files. Then with the three boards of wave 3 |",
        "", "## Leave out", "",
        table(["Part", "On the sheet of", "Wave", "$", "Why"], out, {"Wave", "$"}), "",
        "**The filter holder stays.** The crown's lid takes its place in the staff, but the bench rig needs it.", "",
        "## Not on these sheets", "",
        "- **The head's circuit board.** It is the one of wave 3, as it is. Three of its sockets stay empty.",
        "- **Wires and plugs.** The packs of wave 3 hold enough. Make the shaft's harness as for today's head, and the "
        "rest by the crown's own [cut list](../../../hardware/electrical/crown_harness.csv).",
        "- **Cameras for the deck.** The posts take 25 mm board cameras. Try one camera on its 500 mm cable first.",
        "",
        "This page is generated from [`crown_bom.csv`](../../crown_bom.csv) by `python3 -m procurement --write`.", ""])


def files() -> dict[Path, str]:
    out = {FOLDER / "README.md": index()}
    for vendor, some in groups().items():
        name = orders.slug(vendor)
        out[FOLDER / f"{name}.csv"] = orders.sheet_csv(some)
        out[FOLDER / f"{name}.md"] = orders.sheet_page(
            f"Open crown: {vendor}", "Only for the [crown that stands still](README.md), in place of today's head. "
            "After the bench rig has passed stage 0", vendor, some, HOW, PATH.name)
    return out
