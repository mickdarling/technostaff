"""Write or check the shop schedules and the tables in the pages: ``python3 -m manufacturing [--write]``."""

from __future__ import annotations

import argparse
import csv
import io

from . import pages
from .schedule import FILES, HERE


def text(name: str) -> str:
    columns, rows = FILES[name]
    out = io.StringIO()
    writer = csv.DictWriter(out, columns, lineterminator="\n")
    writer.writeheader()
    writer.writerows(rows())
    return out.getvalue()


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(prog="python3 -m manufacturing", description=__doc__.split("\n")[0])
    parser.add_argument("--write", action="store_true", help="rewrite the files instead of checking them")
    args = parser.parse_args(argv)
    stale = [n for n in FILES if not (HERE / n).exists() or (HERE / n).read_text(encoding="utf-8") != text(n)]
    old = pages.stale()
    names = ", ".join([*stale, *(p.name for p in old)])
    if args.write:
        for name in stale:
            (HERE / name).write_text(text(name), encoding="utf-8")
        for page in old:
            page.write_text(pages.filled(page.read_text(encoding="utf-8")), encoding="utf-8")
        print(f"wrote {names}" if names else "nothing to write: everything is current")
        return 0
    print(f"out of date: {names}. Run python3 -m manufacturing --write" if names else "everything is current")
    return 1 if names else 0


if __name__ == "__main__":
    raise SystemExit(main())
