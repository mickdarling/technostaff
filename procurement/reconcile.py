"""Proof that the shopping list, the parts list, the CAD, the wiring and the order sheets are one design.

Each check returns the disagreements it found, in words. ``python3 procurement/reconcile.py`` runs them all and
fails if there is one. ``--write`` first rebuilds what is generated: order sheets, tables, and the prices and weights
in ``docs/bom.csv``.
"""

from __future__ import annotations

import argparse
import csv
import io
import re
import sys
from collections import Counter
from collections.abc import Callable
from decimal import Decimal
from pathlib import Path

if __package__ in (None, ""):  # run as a script
    sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from cad import fasteners, weights
from cad.assembly import dims
from cad.parts import BY_NAME
from hardware.electrical import __main__ as electrical
from hardware.electrical import harness
from manufacturing.schedule import BY_PART, CROWN_PRINTED, MANIFEST, PRINTED, in_build, in_crown
from procurement import crown, master, orders, pages
from procurement.master import BASES, NEEDS, WAVES, Line
from sim import holodeck

DOCS = weights.BOM

# Rows of docs/bom.csv that nobody should order, and why.
NOT_ORDERED = {
    "shaft_tube": "the carbon shaft of the thermal spine replaces it",
    "shaft_tube_thin": "only in the Light build",
    "heat_shoe": "the spine's own shoe replaces it",
    "radiator_collar": "the finned radiator, which the thermal spine replaced",
    "lower_tube": "the finned radiator, which the thermal spine replaced",
    "bond": "the finned radiator, which the thermal spine replaced",
    "foot_lid_metal": "only in the Heavy build",
    "foot_leg_light": "only in the Light build",
}
SCREW_IDS = {
    ("M2 × 6", "self-tapping"): "m2x6_selftap", ("M3 × 8", "pan head"): "m3x8_pan",
    ("M3 × 16", "countersunk"): "m3x16_csk", ("M2.5 × 10", "socket head"): "m2p5x10_shcs",
    ("M2.5 × 8", "self-tapping"): "m2p5x8_selftap", ("M3 × 12", "countersunk"): "m3x12_csk",
    ("M3 × 8", "socket head, washer"): "m3x8_shcs", ("M2.5 × 10", "pan head"): "m2p5x10_pan",
    ("M2.5 × 20", "socket head"): "m2p5x20_shcs", ("M3 × 6", "pan head"): "m3x6_pan",
    ("M3 × 10", "countersunk"): "m3x10_csk", ("M4 × 12", "countersunk"): "m4x12_csk",
    ("M3 × 8", "countersunk"): "m3x8_csk", ("M5 × 20", "countersunk"): "m5x20_csk"}
# Fixings that the CAD's screw list leaves out, because no driver has to reach them in the staff.
LOOSE_SCREWS = {
    "m2p5x8_selftap": (4, "interlock board to the safety sled"),
    "m3x8_shcs": (1, "mirror carrier into the trunnion pin"),
    "m2p5x10_pan": (4, "mirror carrier to the tilt motor"),
    "m3x6_pan": (2, "head board to its brackets"),
    "head_bracket": (2, "head board to the head base"),
    "m1p6x4": (4, "video board to the cradle"),
    "m2x8_pan": (8, "motor drivers, computer and fan to their sleds"),
    "m2_nut": (8, "the same"),
    "m3_nyloc": (2, "ends of the battery's tie rod"),
    "dowel_2mm": (4, "two locate the projector, two the filter holder"),
}
HANDMADE = {"solder", "pads", "board_itself"}  # ends of cables that need no part
# What each test of stage 0 is done with. All of it has to arrive with wave 1.
GEAR = {
    "R1": "goggles beam_stop laser_sign rig_frame", "R2": "power_meter hand_tools", "R3": "power_meter aperture_7mm",
    "R4": "power_meter aperture_7mm nd_filter filter_holder asa_filament", "R5": "power_meter nd_filter",
    "R6": "power_meter hand_tools", "R7": "fast_photodiode oscilloscope bench_supply",
    "R8": "fast_photodiode oscilloscope bench_wiring", "R9": "projector bench_supply", "R10": "projector",
    "R11": "hdmi_slim", "R12": "beam_camera ring_stand_in wide_lens projector",
    "R13": "hot_mirror eyetap_camera eyetap_bandpass", "R14": "hot_mirror eyetap_camera eyetap_bandpass",
    "R15": "photodiode nd_filter filter_holder", "R16": "projector", "R17": "projector", "R18": "dummy_staff",
    "R19": "salt_test bench_wiring multimeter", "R20": "relay safety_mcu oscilloscope bench_wiring bench_cables"}


def fields() -> list[str]:
    """Every line can be ordered from: price, seller, lead time and a second source."""
    bad = []
    every = (*master.listed(), *master.crown())
    rows = [r for path in (master.PATH, master.CROWN)
            for r in csv.DictReader(io.StringIO(path.read_text(encoding="utf-8")))]
    for name, count in Counter(x.part_id for x in every).items():
        if count > 1:
            bad.append(f"{name}: {count} lines share this part_id")
    for x, row in zip(every, rows, strict=True):
        say = f"{x.part_id}: "
        for name in ("part_id", "description", "manufacturer", "mpn", "vendor", "lead_time", "substitute"):
            if not getattr(x, name):
                bad.append(say + f"no {name}")
        if x.need not in NEEDS or x.price_basis not in BASES or x.wave not in WAVES:
            bad.append(say + "unknown need, price basis or wave")
        if x.price_basis != "estimate" and not (x.url and re.fullmatch(r"2026-\d\d-\d\d", x.checked)):
            bad.append(say + "a price that was seen needs its page and its date")
        if x.pack <= 0 or min(x.quantity, x.spares, x.unit_usd, x.mass_g_each) < 0 or not x.quantity + x.spares:
            bad.append(say + "impossible quantity, pack, price or weight")
        if x.need == "staff" and not x.design_id or x.need != "staff" and x.design_id:
            bad.append(say + "only parts of the staff have a row in docs/bom.csv, and all of them do")
        if bool(x.wave == 4) != (x.need == "option" and x.part_id.startswith("gen2_")):
            bad.append(say + "wave 4 is for Gen 2, and Gen 2 is for wave 4")
        if not master.LEAD.fullmatch(x.lead_time):
            bad.append(say + f"cannot read the lead time {x.lead_time!r}")
        if (row["order_units"], row["extended_usd"]) != (str(x.order_units), master.usd(x.extended_usd)):
            bad.append(say + "order_units or extended_usd does not follow from the other columns")
    return bad


def docs_rows() -> list[dict[str, str]]:
    with DOCS.open(newline="", encoding="utf-8") as f:
        return list(csv.DictReader(f))


def design() -> list[str]:
    """No orphans: every part of the staff is ordered, and everything ordered is a part of the staff."""
    needed, ordered = set(wanted()), set(bought())
    bad = [f"{k}: in the staff, but not on the shopping list" for k in sorted(needed - ordered)]
    bad += [f"{k}: on the shopping list, but not in the staff" for k in sorted(ordered - needed)]
    for r in weights.bom():
        k = r["id"]
        skipped = k.startswith("alt_") or weights.is_foot(r) or k in NOT_ORDERED
        if k not in needed and not skipped:
            bad.append(f"{k}: neither ordered nor explained")
        if k in needed and k in NOT_ORDERED:
            bad.append(f"{k}: explained as not ordered, but needed")
    return bad


def wanted() -> dict[str, int]:
    """Rows of docs/bom.csv and how many of each, for either head: all of them are in the two lists."""
    return weights.closed_order() | {r["id"]: weights.pieces(r) for r in weights.marked(weights.CROWN)}


def bought() -> dict[str, list[Line]]:
    """Row of docs/bom.csv -> its lines in the two lists, whichever head they are for."""
    return master.by_design(master.listed()) | master.by_design(master.crown())


def synced(row: dict[str, str]) -> dict[str, str]:
    """A row of docs/bom.csv with its price, seller and weight taken from the shopping list."""
    parts = bought().get(row["id"])
    if not parts:
        return row
    count = Decimal(wanted()[row["id"]])
    real = [x for x in parts if x.mass_g_each] or parts
    first, alone = real[0], len({x.mpn for x in real}) == 1
    worst = max((x.price_basis for x in parts), key=list(BASES).index)
    new = {"price_usd": f"{sum(x.build_usd for x in parts) / count:.2f}", "mass_g": master.plain(
        (sum(x.build_g for x in parts) / count).normalize()),
        "price_basis": worst if alone else "estimate", "vendor": first.vendor if alone else "several",
        "url": first.url if alone else "", "checked": first.checked if alone else ""}
    if row["id"] not in BY_NAME:
        new["part_number"] = first.mpn if alone else ""
    return row | new


def docs_text() -> str:
    rows = [synced(r) for r in docs_rows()]
    out = io.StringIO()
    writer = csv.DictWriter(out, list(rows[0]), lineterminator="\n")
    writer.writeheader()
    writer.writerows(rows)
    return out.getvalue()


def money() -> list[str]:
    """Dollars agree to the cent, row by row."""
    bad, counts = [], wanted()
    docs = {r["id"]: r for r in docs_rows()}
    for k, parts in bought().items():
        if k not in counts or k not in docs:
            continue  # design() reports it
        ours, theirs = sum(x.build_usd for x in parts), Decimal(docs[k]["price_usd"]) * counts[k]
        if ours != theirs:
            bad.append(f"{k}: ${ours} on the shopping list, ${theirs} in docs/bom.csv")
    return bad


def mass() -> list[str]:
    """Grams agree exactly, row by row and for the whole staff."""
    bad, counts = [], wanted()
    docs = {r["id"]: r for r in docs_rows()}
    for k, parts in bought().items():
        if k not in counts or k not in docs:
            continue
        ours, theirs = sum(x.build_g for x in parts), Decimal(docs[k]["mass_g"]) * counts[k]
        if ours != theirs:
            bad.append(f"{k}: {ours} g on the shopping list, {theirs} g in docs/bom.csv")
    listed, designed = float(staff_grams()), 1000 * sum(kg for kg, _ in weights.to_build().values())
    if abs(listed - designed) > 1e-6:
        bad.append(f"the staff weighs {listed} g by the shopping list and {designed} g by the parts list")
    return bad


def dock_ids() -> set[str]:
    return {r["id"] for r in weights.marked(weights.DOCK)}


def staff_grams() -> Decimal:
    """The staff with the open crown. What only the bench rig needs of its parts stays on the bench."""
    return sum((x.build_g for x in master.pick(None, "staff") if x.design_id not in {*dock_ids(), *crown.STAYS}),
               Decimal())


def dock_grams() -> Decimal:
    return sum((x.build_g for x in master.pick(None, "staff") if x.design_id in dock_ids()), Decimal())


def cad_parts() -> list[str]:
    """Every fabricated part: count, spares, price and weight as in the CAD and the shop schedules."""
    bad, make = [], in_build() | in_crown()
    ours = {x.part_id: x for x in (*master.listed(), *master.crown()) if x.part_id in BY_NAME}
    for k in sorted(set(ours) ^ set(make)):
        bad.append(f"{k}: " + ("not to be made for this staff" if k in ours else "drawn, but not ordered"))
    for k in set(ours) & set(make):
        x, part = ours[k], make[k]
        if x.quantity != part.qty or x.mass_g_each != Decimal(str(MANIFEST[k]["mass_g"])):
            bad.append(f"{k}: {x.quantity} of {x.mass_g_each} g, but the CAD has {part.qty} of "
                       f"{MANIFEST[k]['mass_g']} g")
        if k in BY_PART and (x.unit_usd, x.spares) != (Decimal(str(BY_PART[k].unit_usd)), BY_PART[k].spare):
            bad.append(f"{k}: price or spares differ from the machining schedule")
        if k not in {*BY_PART, *(q.part for q in (*PRINTED, *CROWN_PRINTED)), "spine_tube"}:  # the tube has its page
            bad.append(f"{k}: in no shop schedule")
    return bad


def _count(ids: dict[str, Decimal], what: str) -> list[str]:
    """Compares counted quantities with the lines of the same name."""
    lines = {x.part_id: x for x in master.listed()}
    bad = []
    for k, n in ids.items():
        have = lines[k].quantity if k in lines else None
        if have != n:
            bad.append(f"{k}: {n} in {what}, {have} on the shopping list")
    return bad


def screws() -> list[str]:
    """Screws, washers and inserts, counted from the CAD's assembly steps with the closed head. The packs are bought for
    that, and ``crown.screws`` finds that they are enough for the crown."""
    need: Counter[str] = Counter()
    d, skip = dims("spine"), ("Heat shoe", "Foot", "Service cap")
    for s in (*fasteners.SCREWS, *fasteners.LEGLESS_SCREWS, *fasteners.SPINE_SCREWS):
        if s.step.startswith(skip):
            continue
        count = fasteners.count(s, d)
        need[SCREW_IDS[s.size, s.kind]] += count
        need["m3_washer"] += count if "washer" in s.kind else 0
    for k, (count, _) in LOOSE_SCREWS.items():
        need[k] += count
    for q in PRINTED:
        if found := re.match(r"(\d+) × M3", q.insert):
            need["insert_m3"] += int(found[1])
    listed = {x.part_id for x in master.listed() if x.vendor == "McMaster-Carr" and x.design_id == "fasteners"}
    return _count({k: Decimal(n) for k, n in need.items()}, "the staff") + [
        f"{k}: ordered, but nothing is held by it" for k in sorted(listed - set(need))]


def wiring() -> list[str]:
    """Wire by the metre, and every plug and contact, from the closed head's cut-list. ``crown.wiring`` checks that the
    same packs are enough for the crown."""
    metres: dict[str, Decimal] = {}
    plugs: Counter[str] = Counter()
    seen = set()
    with (electrical.HERE / "harness_cutlist.csv").open(newline="", encoding="utf-8") as f:
        for r in csv.DictReader(f):
            if r["part"].startswith("wire_"):
                metres[r["part"]] = metres.get(r["part"], Decimal()) + Decimal(r["length_mm"]) / 1000
            elif r["cable"] not in seen:
                plugs[r["part"]] += 1
            if r["cable"] not in seen:
                seen.add(r["cable"])
                for n, part in re.findall(r"(\d+) x (\w+)", r["from_parts"] + " " + r["to_parts"]):
                    plugs[part] += int(n)
    need = {k: v for k, v in metres.items()} | {k: Decimal(n) for k, n in plugs.items() if k not in HANDMADE}
    bad = _count(need, "the cut-list")
    model = sum(c.mass() for c in harness.CABLES if c.group != "dock")
    ours = sum(x.build_g for x in master.listed() if x.design_id in ("harness", "cable_spiral"))
    if abs(float(ours) / model - 1) > 0.15:
        bad.append(f"harness: {ours} g ordered, {model:.0f} g by the wiring tables")
    return bad


def boards() -> list[str]:
    """Every component on the made boards."""
    need: Counter[str] = Counter()
    with (electrical.HERE / "pcb_bom.csv").open(newline="", encoding="utf-8") as f:
        for r in csv.DictReader(f):
            need[r["part_id"]] += int(r["quantity"])
    return _count({k: Decimal(n) for k, n in need.items()}, "the board tables")


def bench() -> list[str]:
    """The bench rig is complete once wave 1 has arrived."""
    bad, first = [], {}
    for x in master.pick(1):
        first[x.part_id] = x
    got = Counter({x.design_id: 0 for x in first.values()})
    for x in first.values():
        got[x.design_id] += int(x.quantity) if x.quantity == int(x.quantity) else 1
    for r in weights.bom():
        if r["bench"] > got[r["id"]]:
            bad.append(f"{r['id']}: the bench rig needs {r['bench']}, wave 1 brings {got[r['id']]}")
    for step, gear in GEAR.items():
        bad += [f"{k}: needed for test {step}, but not in wave 1" for k in gear.split() if k not in first]
    return bad


def still_crown() -> list[str]:
    """The crown's list and what it takes off the sheets: nothing twice, nothing missing, enough screws."""
    return crown.replaced() + crown.screws(SCREW_IDS) + crown.wiring()


def gen2() -> list[str]:
    """Wave 4 costs what the Gen 2 study says."""
    study = next(o for o in holodeck.options() if o.key == "a_4k")
    ours, theirs = master.total(master.pick(4)), study.total("usd") + sum(study.extras.values())
    return [] if ours == Decimal(str(theirs)) else [f"wave 4 is ${ours}, the study says ${theirs}"]


def sheets() -> list[str]:
    """The order sheets and tables are the ones this list produces, and together they hold every line once."""
    bad = [f"{p.relative_to(master.HERE)}: out of date" for p in orders.stale()]
    bad += [f"{p.name}: tables out of date" for p in pages.stale()]
    found: list[Line] = []
    for path in sorted(orders.OUT.glob("wave*/*.csv")):
        found += orders.read(path)
    if Counter(found) != Counter(master.lines()):
        bad.append("the order sheets do not add up to what is to be ordered")
    if master.total(found) != master.total(master.lines()):
        bad.append(f"the sheets cost ${master.total(found)}, the list ${master.total(master.lines())}")
    spare = [x for path in crown.FOLDER.glob("*.csv") for x in orders.read(path)]
    if {x.part_id for x in spare} & {x.part_id for x in found}:
        bad.append("something of the closed head is on the order sheets")
    return bad


CHECKS: dict[str, Callable[[], list[str]]] = {
    "every line can be ordered": fields, "no orphan parts": design, "dollars, to the cent": money,
    "grams, exactly": mass, "fabricated parts": cad_parts, "screws and inserts": screws, "wire and plugs": wiring,
    "board components": boards, "bench rig": bench, "open crown": still_crown, "Gen 2 cost": gen2,
    "order sheets and tables": sheets}


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(prog="python3 -m procurement", description=(__doc__ or "").split("\n")[0])
    parser.add_argument("--write", action="store_true", help="rebuild order sheets, tables and docs/bom.csv first")
    args = parser.parse_args(argv)
    if args.write:
        text = docs_text()
        if text != DOCS.read_text(encoding="utf-8"):
            DOCS.write_text(text, encoding="utf-8")
            weights.bom.cache_clear()
            print("wrote docs/bom.csv: now run python3 -m cad.weights --write")
        orders.write()
        pages.write()
    failed = 0
    for name, check in CHECKS.items():
        bad = check()
        failed += len(bad)
        print(f"{'ok  ' if not bad else 'FAIL'} {name}" + "".join(f"\n       {b}" for b in bad))
    needs = {n: master.total(master.pick(None, n)) for n in NEEDS}
    print(f"\n{len(master.lines())} lines. " + ", ".join(f"{n} ${v:,}" for n, v in needs.items()))
    print(f"Staff {staff_grams() / 1000:.3f} kg, dock {dock_grams() / 1000:.3f} kg.")
    print(f"With the closed head instead: ${crown.dearer():,} less.")
    return 1 if failed else 0


if __name__ == "__main__":
    raise SystemExit(main())
