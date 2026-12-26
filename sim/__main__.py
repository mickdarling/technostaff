"""Technostaff digital twin.

demo     build, calibrate, map and paint; writes figures and report.json
trades   print every derived trade-study number as JSON
studies  print repeated-trial results for calibration and the interlock
"""

from __future__ import annotations

import argparse
import json


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(prog="python3 -m sim", description=__doc__,
                                     formatter_class=argparse.RawDescriptionHelpFormatter)
    commands = parser.add_subparsers(dest="command", required=True)
    demo = commands.add_parser("demo", help="run the digital twin (about 15 s)")
    demo.add_argument("--out", default="out", help="output directory (default: out)")
    demo.add_argument("--seed", type=int, default=7)
    demo.add_argument("--fast", action="store_true", help="coarser scan, smaller pictures (about 5 s)")
    commands.add_parser("trades", help="print trade-study numbers")
    commands.add_parser("studies", help="run repeated trials (under a minute)")
    args = parser.parse_args(argv)

    if args.command == "demo":
        from .demo import run

        return run(args.out, seed=args.seed, fast=args.fast)
    if args.command == "trades":
        from .trades import report
    else:
        from .studies import report
    from .demo import rounded

    print(json.dumps(rounded(report()), indent=2, allow_nan=False))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
