"""``python3 -m hardware.electrical``: check the committed electrical files, or rebuild them with ``--write``."""
from __future__ import annotations

import argparse
import csv
import io
import json
from pathlib import Path

from . import draw, harness, interlock_logic, power
from .boards import BOARDS, MADE, MATES, NC, SPLICES, nets

HERE = Path(__file__).resolve().parent
MASTER = HERE.parent.parent / "procurement" / "master_bom.csv"


def _csv(rows: list[dict], columns) -> str:
    out = io.StringIO()
    w = csv.DictWriter(out, columns, lineterminator="\n", extrasaction="raise")
    w.writeheader()
    w.writerows(rows)
    return out.getvalue()


def bought() -> dict[str, dict]:
    """Orderable parts by id. Empty until the master parts list exists."""
    if not MASTER.exists():
        return {}
    with MASTER.open(newline="", encoding="utf-8") as f:
        return {r["part_id"]: r for r in csv.DictReader(f)}


def netlist() -> dict:
    return {
        "about": "Generated from hardware/electrical/boards.py and harness.py. Not built, not measured.",
        "boards": {b.name: {
            "title": b.title, "made_to_order": b.made, "size_mm": list(b.size_mm), "layers": b.layers, "where": b.where,
            "components": {c.ref: {"part": c.part, "value": c.value, "pins": c.pins, **({"why": c.why} if c.why else {})}
                           for c in b.components.values()}} for b in BOARDS.values()},
        "nets": nets(),
        "touch_when_docked": [list(m) for m in MATES],
        "spliced": [list(s) for s in SPLICES],
        "cables": {c.id: {"name": c.name, "from": c.a.at, "to": c.b.at, "length_mm": c.length(),
                          "nets": [n for n, _ in c.wires] or sorted(set(c.nets) - {NC})} for c in harness.CABLES},
        "power_states": power.table(),
    }


def pcb_bom() -> list[dict]:
    """Parts of the made boards, equal parts together."""
    parts, groups = bought(), {}
    for b in MADE:
        for c in b.components.values():
            if c.part != "board_itself":
                groups.setdefault((b.name, c.part, c.value), []).append(c.ref)
    out = []
    for (board, part, value), refs in groups.items():
        m = parts.get(part, {})
        out.append({"board": board, "quantity": len(refs), "references": " ".join(refs), "value": value, "part_id": part,
                    "manufacturer": m.get("manufacturer", ""), "mpn": m.get("mpn", ""), "vendor_sku": m.get("vendor_sku", "")})
    return out


def pcb_pins() -> list[dict]:
    """Pin tables of every chip, module and connector on the made boards."""
    return [{"board": b.name, "ref": c.ref, "value": c.value, "pin": pin, "net": net, "note": c.why}
            for b in MADE for c in b.components.values() if len(c.pins) > 2 for pin, net in c.pins.items()]


def files() -> dict[str, str]:
    """Every generated file by name."""
    return {
        "netlist.json": json.dumps(netlist(), indent=1, ensure_ascii=False) + "\n",
        "harness_cutlist.csv": _csv(harness.rows(), harness.COLUMNS),
        "pcb_bom.csv": _csv(pcb_bom(), ("board", "quantity", "references", "value", "part_id", "manufacturer", "mpn",
                                        "vendor_sku")),
        "pcb_pins.csv": _csv(pcb_pins(), ("board", "ref", "value", "pin", "net", "note")),
        "laser_fault_matrix.csv": _csv(
            [{"fault": f, **{d: "POWER" if on else "off" for d, on in row.items()},
              "found_by": interlock_logic.FOUND_BY.get(f, "")} for f, row in interlock_logic.matrix().items()],
            ("fault", *interlock_logic.DEMANDS, "found_by")),
        **draw.sheets(),
    }


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(prog="python3 -m hardware.electrical", description=__doc__)
    ap.add_argument("--write", action="store_true", help="rebuild the committed files")
    args = ap.parse_args(argv)
    stale = []
    for name, text in files().items():
        path = HERE / name
        if args.write:
            path.write_text(text, encoding="utf-8")
        elif not path.exists() or path.read_text(encoding="utf-8") != text:
            stale.append(name)
    print("wrote every file" if args.write else f"out of date: {', '.join(stale)}" if stale else "all files are current")
    return bool(stale)


if __name__ == "__main__":
    raise SystemExit(main())
