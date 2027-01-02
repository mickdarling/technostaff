"""Technostaff digital twin.

demo     build, calibrate, map and paint; writes figures and report.json
trades   print every derived trade-study number as JSON
studies  print repeated-trial results for calibration and the interlock
holodeck compare high-resolution crowns and test the eye-tracking mask; writes figures
eyetap   camera and projector through one shared viewpoint: parallax, light, stray light; writes figures
thermal  finned radiator below the crown against a bare shaft: heat, touch temperature, weight; writes figures
spine    blades through a carbon shaft, fed by metal, heat pipes or water; writes a figure
turret   sensors round a turning diverter: smear, light, timing, fit; writes a figure
crown    a crown that stands still, with fins and a turning mirror: shadows, stiffness; writes a figure
crownheat  who makes heat in that staff, and what ribs round its neck do about it; writes a figure
flashlight  the same crown with a hole in its top, for light straight out along the staff; writes four figures
ground   the floor round the staff's own foot: a second mirror, light, eyes; writes a figure
cam      one crown for both: a mirror on a cam, and a ring of mirrors over it; writes a figure
balance  the staff without legs: dock, balancing, falling, flywheels; writes a figure
parallax the wall as a window that follows the viewer: error, delay, company, computers; writes a figure
foveated a sharp picture steered by a mirror over a wide coarse one: gain, size, delay; writes two figures
grip     controls for either hand: where thumb and fingertips land, and what carries the staff; writes a figure
volume   a window for eyes or for a film camera, and one for each of several viewers; writes two figures
airflow  rerun the air movement cases behind ``thermal`` (needs a C compiler; about ten minutes)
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
    hires = commands.add_parser("holodeck", help="high-resolution crowns and the eye mask (about 10 s)")
    hires.add_argument("--out", default="out", help="output directory (default: out)")
    hires.add_argument("--fast", action="store_true", help="fewer trials, smaller pictures (about 2 s)")
    hires.add_argument("--tables", action="store_true", help="also print the tables used in docs/")
    shared = commands.add_parser("eyetap", help="the shared-viewpoint camera (about 10 s)")
    shared.add_argument("--out", default="out", help="output directory (default: out)")
    shared.add_argument("--fast", action="store_true", help="fewer trials (about 2 s)")
    shared.add_argument("--tables", action="store_true", help="also print the tables used in docs/")
    heat = commands.add_parser("thermal", help="the finned radiator (about 10 s)")
    heat.add_argument("--out", default="out", help="output directory (default: out)")
    heat.add_argument("--tables", action="store_true", help="also print the tables used in docs/")
    for name, words, quick in (("turret", "sensors round a turning diverter (about 1 s)", False),
                               ("spine", "the thermal spine (about 1 s)", False),
                               ("crown", "the still crown with fins (about 20 s)", False),
                               ("crownheat", "heat of the still crown (about 5 s)", False),
                               ("flashlight", "light straight out of the top (about 30 s)", False),
                               ("ground", "light on the floor near the staff (about 30 s)", False),
                               ("foot", "sensors that watch the floor at the staff's foot (about 2 minutes)", False),
                               ("legs", "legs that a foot pushes out (about 1 s)", False),
                               ("cam", "a mirror on a cam and a ring over it (about 30 s)", False),
                               ("grip", "hands on the modular grip (about 1 s)", False),
                               ("balance", "the staff without legs (about 2 s)", False),
                               ("volume", "two modes and several viewers (about 3 s)", False),
                               ("parallax", "the wall as a window (about 3 s)", True),
                               ("foveated", "a steered sharp inset (about 30 s)", True)):
        study = commands.add_parser(name, help=words)
        study.add_argument("--out", default="out", help="output directory (default: out)")
        study.add_argument("--tables", action="store_true", help="also print the tables used in docs/")
        if quick:
            study.add_argument("--fast", action="store_true", help="fewer trials, smaller pictures (about 1 s)")
    air = commands.add_parser("airflow", help="rerun the airflow cases (about ten minutes)")
    air.add_argument("--only", nargs="+", metavar="CASE", help="just these cases, by name")
    args = parser.parse_args(argv)

    if args.command == "demo":
        from .demo import run

        return run(args.out, seed=args.seed, fast=args.fast)
    if args.command == "holodeck":
        from .holodeck_figures import run

        return run(args.out, fast=args.fast, tables=args.tables)
    if args.command == "eyetap":
        from .eyetap_figures import run

        return run(args.out, fast=args.fast, tables=args.tables)
    if args.command == "thermal":
        from .thermal_figures import run

        return run(args.out, tables=args.tables)
    if args.command == "turret":
        from .turret_figures import run

        return run(args.out, tables=args.tables)
    if args.command == "crown":
        from .open_crown_figures import run

        return run(args.out, tables=args.tables)
    if args.command == "crownheat":
        from .thermal_fin_crown_figures import run

        return run(args.out, tables=args.tables)
    if args.command == "flashlight":
        from .axial_flashlight_figures import run

        return run(args.out, tables=args.tables)
    if args.command == "cam":
        from .cam_crown_figures import run

        return run(args.out, tables=args.tables)
    if args.command == "grip":
        from .grip_figures import run

        return run(args.out, tables=args.tables)
    if args.command == "ground":
        from .near_ground_figures import run

        return run(args.out, tables=args.tables)
    if args.command == "foot":
        from .foot_watch_figures import run

        return run(args.out, tables=args.tables)
    if args.command == "legs":
        from .legs_figures import run

        return run(args.out, tables=args.tables)
    if args.command == "spine":
        from .spine_figures import run

        return run(args.out, tables=args.tables)
    if args.command == "balance":
        from .balance_figures import run

        return run(args.out, tables=args.tables)
    if args.command == "volume":
        from .volume_figures import run

        return run(args.out, tables=args.tables)
    if args.command == "parallax":
        from .parallax_figures import run

        return run(args.out, fast=args.fast, tables=args.tables)
    if args.command == "foveated":
        from .foveated_figures import run

        return run(args.out, fast=args.fast, tables=args.tables)
    if args.command == "airflow":
        from .airflow import run

        return run(args.only)
    if args.command == "trades":
        from .trades import report
    else:
        from .studies import report
    from .demo import rounded

    print(json.dumps(rounded(report()), indent=2, allow_nan=False))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
