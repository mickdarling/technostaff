"""Circuit boards, ready for a maker.

    python3 -m hardware.pcb                      are the files current, and does each board pass its check?
    python3 -m hardware.pcb --write              write them again
    python3 -m hardware.pcb --route crown        find the tracks again, after a part has moved
    python3 -m hardware.pcb --zip crown out.zip  the archive that a board maker's page asks for
"""
from __future__ import annotations

import argparse
import zipfile
from collections.abc import Callable
from pathlib import Path

from ..electrical.__main__ import bought
from . import gerber, layout, picture, verify
from .crown import crown

LAYOUTS: dict[str, Callable[[], layout.Layout]] = {"crown": crown}


def files(lay: layout.Layout) -> dict[str, str]:
    out = gerber.files(lay, bought())
    return {**out, f"{lay.name}.svg": picture.svg(lay, out)}


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(prog="python3 -m hardware.pcb", description=__doc__,
                                 formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--write", action="store_true")
    ap.add_argument("--route", metavar="BOARD", choices=LAYOUTS)
    ap.add_argument("--zip", nargs=2, metavar=("BOARD", "FILE"))
    args = ap.parse_args(argv)
    if args.route:
        layout.make(LAYOUTS[args.route]())
    if args.zip:
        name, target = args.zip
        with zipfile.ZipFile(target, "w", zipfile.ZIP_DEFLATED) as z:
            for path in sorted((layout.HERE / name).glob(f"{name}-*")):
                if path.suffix in (".gbr", ".drl"):
                    z.write(path, path.name)
        print(f"{target}: upload this. For fitting the parts: {name}-parts.csv and {name}-positions.csv")
        return 0
    bad = 0
    for name, board in LAYOUTS.items():
        lay = board().load()
        made = files(lay)
        stale = []
        for file, text in made.items():
            path: Path = layout.HERE / name / file
            if args.write or args.route == name:
                path.write_text(text, encoding="utf-8")
            elif not path.exists() or path.read_text(encoding="utf-8") != text:
                stale.append(file)
        wrong = verify.faults(lay, made)
        print(f"{name}: {len(lay.tracks)} tracks, {len(lay.vias)} vias. "
              + (f"out of date: {', '.join(stale)}. " if stale else "")
              + ("the copper is the netlist, and a maker can make it" if not wrong else "WRONG: " + "; ".join(wrong)))
        bad += bool(stale or wrong)
    return int(bool(bad))


if __name__ == "__main__":
    raise SystemExit(main())
