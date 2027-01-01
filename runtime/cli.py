"""``python3 -m runtime <command>``

    preflight       may the staff be used today? Self-test, profile, last bench results
    selftest        works every part once, laser off
    calibrate       scans the room and stores a profile
    run-mock        runs the simulated staff and prints what happens
    bench-protocol  the hand tests: list them, record results, write the page
    mindscope       the operator's screen in a browser (http://127.0.0.1:8765)
    watch-board     reads a REAL interlock board through a serial adapter, for the electrical bench tests
    steer           moves one REAL motor through a serial adapter, for the bench tests of the steering
    tilt-encoder    programs the REAL angle sensor of the tilt axis, before it is built in
    mirror-watch    breaks a steered mirror in every way, and times the interlock
    lean-watch      lets the staff fall, and bumps into it, and looks at what the interlock does
    flashlight-watch  aims a staff that is held level, and drops it, and looks at what the interlock does
    picture         draws what the simulated staff projects, on this computer's graphics card, into a PNG file

``watch-board``, ``steer`` and ``tilt-encoder`` are the only commands that talk to hardware. All the rest use the
simulated staff and say so.
"""
from __future__ import annotations

import argparse
import json
import math
import sys
import time
from contextlib import nullcontext
from pathlib import Path

from sim.open_crown import GEN1
from sim.staff import StaffParams

from . import bench, hal
from .calibration_pipeline import (
    FULL,
    QUICK,
    CalibrationError,
    calibrate_staff,
    load,
    self_test,
)
from .mock import MockStaff, standing, walking
from .projection_engine import Mode, RoomMap
from .system import Runtime

STORE = Path("out/runtime")
SIMULATED = "SIMULATED STAFF: these results say nothing about real hardware."
CROWNS = {"turning": StaffParams(), "still": GEN1.params}  # docs/OPEN_CROWN.md


def new_staff(args: argparse.Namespace, people: bool = True) -> tuple[MockStaff, Runtime]:
    who = [standing("reader", -1.2, -1.0, looks_at=(-0.6, 2.8, 1.4)),
           walking("walker", (1.4, 1.2), (-1.8, 1.5))] if people else []
    staff = hal.mock_staff(seed=args.seed, people=who, design=CROWNS[args.crown])
    run = Runtime(staff.devices, room=RoomMap.box(staff.base_xy, staff.scene.shell.size, "simulated room"),
                  nominal=staff.nominal)
    return staff, run


def person_arms(staff: MockStaff, run: Runtime) -> bool:
    """What the person at the key does: run, wait, arm."""
    staff.board.key = "run"
    run.run_for(1.0)
    staff.board.key = "arm"
    return run.run_until(lambda: run.lit, 5.0)


def selftest(args: argparse.Namespace) -> int:
    staff, run = new_staff(args)
    for name in args.break_part:
        staff.board.break_part(name)
    staff.board.key = "run"
    checks = self_test(run)
    for c in checks:
        print(c.line())
    return 0 if all(c.ok for c in checks if c.needed) else 1


def picture(args: argparse.Namespace) -> int:
    from mapping.adapters import graphics_card

    from .picture import es
    from .picture.card import CardPainter
    from .picture.screen import Painter, Screen

    ways = {"es": (es.missing, es.EsPainter), "card": (graphics_card.missing, CardPainter)}
    names = [args.by] if args.by else ["card", "es"]
    why = {name: ways[name][0]() for name in names}
    able = [name for name in names if why[name] is None]
    if not able:
        print("\n".join(f"{name}: {reason}" for name, reason in why.items()), file=sys.stderr)
        return 1
    staff, run = new_staff(args)
    painter: Painter = ways[able[0]][1](detail=args.detail)
    screen = staff.devices.projector = Screen(painter, staff.devices.projector.show, staff.devices.clock.now)
    person_arms(staff, run)
    run.run_for(args.seconds)
    args.out.parent.mkdir(parents=True, exist_ok=True)
    painter.picture().save(args.out)
    print(f"{args.out}: {run.why_dark()}. {screen.refused} pictures refused. Drawn on {painter.name}")
    order = run.engine.last.order if run.engine.last else None
    if args.time and order:
        took = []
        for k in range(args.time):
            start = time.perf_counter()
            painter.draw(order, k % 255 + 1)
            took.append(1000 * (time.perf_counter() - start))
        took.sort()
        print(f"{args.time} pictures, each with its small copy read back: half of them within "
              f"{took[len(took) // 2]:.1f} ms, 99% within {took[int(0.99 * (len(took) - 1))]:.1f} ms. "
              "The goal is 8 ms on the staff's computer")
    return 0


def preflight(args: argparse.Namespace) -> int:
    staff, run = new_staff(args)
    staff.board.key = "run"
    checks, problems = self_test(run), []
    for c in checks:
        print(c.line())
    problems += [c.name for c in checks if c.needed and not c.ok]
    try:
        profile = load(args.store / "profile.json", run.staff_id, time.time(), run.nominal.params, simulated=True)
        print(f"ok    calibration: rays miss by {profile.miss_mrad:.2f} mrad")
    except CalibrationError as e:
        print(f"FAIL  calibration: {e}")
        problems.append("calibration")
    path = args.store / "bench.json"
    session = bench.Session.load(path) if path.exists() else bench.Session()
    stage = session.open_stage()
    ready = stage >= 3 and not session.simulated
    print(f"{'ok  ' if ready else 'FAIL'}  bench tests: "
          + ("all stages needed for light have passed" if ready else f"stage {stage}, {bench.STAGES[min(stage, 4)]!r}, "
             "is still open on real hardware"))
    if not ready:
        problems.append("bench tests")
    print("GO" if not problems else "NO GO: " + ", ".join(problems))
    return 0 if not problems else 1


def calibrate(args: argparse.Namespace) -> int:
    staff, run = new_staff(args, people=False)
    staff.stride = 15 if args.full else 32
    if not person_arms(staff, run):
        print(f"no light: {run.why_dark()}")
        return 1
    try:
        report = calibrate_staff(run, poses=FULL if args.full else QUICK, path=args.store / "profile.json",
                                 wall_clock=time.time(), progress=lambda text: print(f"  {text}"),
                                 seconds=None if args.full else 0.05)
    except CalibrationError as e:
        print(f"FAILED: {e}")
        return 1
    if report.solution:
        print(f"usual miss {report.solution.before_mrad:.2f} mrad with the drawing's numbers, "
              f"{report.solution.after_mrad:.2f} mrad now")
    print(f"stored in {args.store / 'profile.json'}")
    return 0


def run_mock(args: argparse.Namespace) -> int:
    staff, run = new_staff(args)
    run.set_mode(Mode(args.mode))
    if args.mode == "camera":
        staff.dolly = lambda t: hal.CameraPose(t, (-1.5 + 0.2 * math.sin(t), -1.0, 1.5), (-0.6, 2.8, 1.3))
    run.look_at((-0.6, 2.8, 1.4))
    if not person_arms(staff, run):
        print(f"no light: {run.why_dark()}")
        return 1
    run.run_for(args.seconds)
    if args.json:
        print(json.dumps(run.telemetry(), indent=1))
        return 0
    for e in run.events:
        print(f"{e.time:8.3f}  {e.kind:<12} {e.text}")
    t = run.telemetry()
    print(f"picture {t['picture']['number']}, {t['picture']['dropped']} dropped, shares {t['picture']['shares']}")
    if staff.checked_rays:
        print(f"nearest that light came to a head: {1000 * staff.closest:.0f} mm")
    return 0 if staff.closest > 0 else 1


def bench_protocol(args: argparse.Namespace) -> int:
    path = args.store / "bench.json"
    if args.page:
        print(bench.markdown(bench.Session.load(path) if path.exists() else None))
        return 0
    session = bench.Session.load(path) if path.exists() else bench.Session(simulated=args.simulated, path=path)
    if args.record:
        step, text = args.record
        value: bool | float | str = {"yes": True, "no": False}.get(text.lower(), text)
        if step in bench.BY_ID and bench.BY_ID[step].kind == "number":
            value = float(text)
        try:
            made = session.record(step, value, args.by, time.time(), args.note)
        except (KeyError, ValueError, PermissionError) as e:
            print(f"not recorded: {e.args[0]}")
            return 1
        print(f"{step}: {'pass' if made.passed else 'FAIL'}")
        return 0 if made.passed else 1
    done = session.latest()
    for s in bench.PROTOCOL:
        r = done.get(s.id)
        state = "    " if r is None else "pass" if r.passed else "FAIL"
        print(f"{state}  {s.id:<8} {s.title}  [{s.mark}]{'' if s.gate else ' (not a gate)'}")
    summary = session.summary()
    print(f"next: {summary['next']}")
    return 0


def mindscope(args: argparse.Namespace) -> int:
    from mindscope.server import serve

    return serve(port=args.port, seed=args.seed, store=args.store, design=CROWNS[args.crown])


def watch_board(args: argparse.Namespace) -> int:
    from .heartbeat import SharedLine
    from .serial_line import SerialLine, watch

    if args.answer:
        print("PRETENDING that masks are made and nobody is near. Only with a resistor in place of the projector.",
              file=sys.stderr)
    try:
        if args.helper and args.log:
            raise ValueError("the heartbeat program passes on no motion: stop it, and record without --helper")
        with SharedLine(args.port) if args.helper else SerialLine(args.port) as line:
            node = SerialLine(args.node) if args.node else None
            try:
                with open(args.log, "w", newline="", encoding="utf-8") if args.log else nullcontext() as log:
                    return watch(line, node, args.answer, args.seconds, log=log)
            finally:
                if node:
                    node.close()
                if isinstance(line, SharedLine) and line.timing():
                    print("the heartbeat program: {answers} answers, slowest {slowest_ms:.1f} ms, longest time between "
                          "two {longest_gap_ms:.1f} ms".format(**line.timing()))
    except KeyboardInterrupt:
        return 0
    except (OSError, ValueError) as e:
        print(f"cannot use the port: {e}")
        return 1


def steer(args: argparse.Namespace) -> int:
    from .serial_line import SerialLine
    from .steer import steer as run

    print("THE MOTOR WILL MOVE. Laser unplugged, supply limited to 1 A, fingers out of the head.", file=sys.stderr)
    try:
        with SerialLine(args.port) as line:
            return run(line, args.axis, args.to * args.times, args.middle, args.free, args.hold, args.seconds, args.log)
    except KeyboardInterrupt:
        return 0
    except (OSError, ValueError) as e:
        print(f"cannot go on: {e}")
        return 1


def tilt_encoder(args: argparse.Namespace) -> int:
    from .tilt_encoder import LinuxSpi, run

    try:
        spi = LinuxSpi(args.port)
    except OSError as e:
        print(f"cannot use the port: {e}")
        return 1
    try:
        return run(spi, args.zero, args.check)
    finally:
        spi.close()


def lean_watch(args: argparse.Namespace) -> int:
    from . import lean_watch as watch

    if not args.log:
        outcomes = watch.watch(seed=args.seed)
        print("\n".join(watch.report(outcomes)))
        return 0 if all(o.right for o in outcomes) else 1
    try:
        motion = watch.recording(args.log, args.falls)
    except (OSError, ValueError) as e:
        print(e, file=sys.stderr)
        return 2
    cuts = watch.Bench(args.seed).replay(motion)
    print("\n".join(watch.log_report(motion, cuts)))
    return 0 if (bool(cuts) and cuts[0].right if args.falls else not cuts) else 1


def flashlight_watch(args: argparse.Namespace) -> int:
    from . import flashlight_watch as watch

    outcomes = watch.watch(seed=args.seed)
    print("\n".join(watch.report(outcomes)))
    return 0 if all(o.right for o in outcomes) else 1


def mirror_watch(args: argparse.Namespace) -> int:
    from . import mirror_watch as watch
    print("\n".join(watch.report(args.tries)))
    return 0


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(prog="python3 -m runtime", description=__doc__,
                                     formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--seed", type=int, default=1, help="another seed is another staff, room noise and sway")
    parser.add_argument("--crown", choices=CROWNS, default="turning",
                        help="the head that turns, or the open crown that stands still")
    parser.add_argument("--store", type=Path, default=STORE, help="folder for the profile and the bench results")
    sub = parser.add_subparsers(dest="command", required=True)
    sub.add_parser("preflight").set_defaults(do=preflight)
    p = sub.add_parser("selftest")
    p.add_argument("--break-part", action="append", default=[], metavar="NAME", help="simulate a broken part")
    p.set_defaults(do=selftest)
    p = sub.add_parser("calibrate")
    p.add_argument("--full", action="store_true", help="all 60 directions with full pattern times")
    p.set_defaults(do=calibrate)
    p = sub.add_parser("run-mock")
    p.add_argument("--seconds", type=float, default=5.0)
    p.add_argument("--mode", choices=[m.value for m in Mode], default="personal")
    p.add_argument("--json", action="store_true", help="print the telemetry instead of the log")
    p.set_defaults(do=run_mock)
    p = sub.add_parser("bench-protocol")
    p.add_argument("--record", nargs=2, metavar=("STEP", "VALUE"))
    p.add_argument("--by", default="", help="who did the test")
    p.add_argument("--note", default="")
    p.add_argument("--simulated", action="store_true", help="mark a new record file as practice")
    p.add_argument("--page", action="store_true", help="print the protocol as Markdown")
    p.set_defaults(do=bench_protocol)
    p = sub.add_parser("mindscope")
    p.add_argument("--port", type=int, default=8765)
    p.set_defaults(do=mindscope)
    p = sub.add_parser("watch-board")
    p.add_argument("port", help="the serial adapter on plug J8, for example /dev/ttyUSB0 or /dev/cu.usbserial-1")
    p.add_argument("--answer", action="store_true", help="stand in for the staff's computer. Never with a projector")
    p.add_argument("--node", metavar="PORT", help="a second adapter that stands in for the distance sensors")
    p.add_argument("--helper", action="store_true", help="the heartbeat program has the line, and PORT is the memory "
                   "it shares, usually /dev/shm/technostaff-heartbeat")
    p.add_argument("--seconds", type=float, help="stop by itself")
    p.add_argument("--log", type=Path, metavar="FILE", help="write what the motion sensor feels to this file, "
                   "for lean-watch")
    p.set_defaults(do=watch_board)
    p = sub.add_parser("steer", help="move one REAL motor on the bench, and time it")
    p.add_argument("port", help="the serial adapter on the motor driver")
    p.add_argument("--axis", choices=("pan", "tilt"), required=True)
    p.add_argument("--to", type=float, nargs="+", default=[0.0], metavar="DEG", help="places, in degrees of the shaft")
    p.add_argument("--times", type=int, default=1, help="go through the places so many times")
    p.add_argument("--middle", type=int, default=0, help="what the sensor says in the middle; --free finds it")
    p.add_argument("--free", action="store_true", help="hold nothing: turn it by hand from stop to stop")
    p.add_argument("--hold", type=float, default=1.0, help="seconds to stand at each place")
    p.add_argument("--seconds", type=float, default=20.0, help="time to turn it by hand")
    p.add_argument("--log", type=Path, help="write every report to this file")
    p.set_defaults(do=steer)
    p = sub.add_parser("tilt-encoder", help="program the REAL angle sensor of the tilt axis, before it is built in")
    p.add_argument("port", help="the SPI port of a Raspberry Pi, usually /dev/spidev0.0")
    p.add_argument("--zero", action="store_true", help="the zero pulse comes where the mirror is held now")
    p.add_argument("--check", action="store_true", help="change nothing, only look")
    p.set_defaults(do=tilt_encoder)
    p = sub.add_parser("lean-watch", help="let the staff fall, bump into it, and look at what the interlock does")
    p.add_argument("--log", type=Path, metavar="FILE", help="play a recording of a real motion sensor (CSV)")
    p.add_argument("--falls", action="store_true", help="the recording is of a fall: the light has to go out")
    p.set_defaults(do=lean_watch)
    p = sub.add_parser("flashlight-watch", help="hold the staff level, aim it, drop it, and look at the interlock")
    p.set_defaults(do=flashlight_watch)
    p = sub.add_parser("picture", help="draw what the simulated staff projects, into a PNG file")
    p.add_argument("--seconds", type=float, default=1.0, help="how long after the light comes on")
    p.add_argument("--detail", type=int, choices=(1, 2), default=1, help="2 draws the scene at half the detail")
    p.add_argument("--by", choices=("card", "es"), help="moderngl on a desktop, or OpenGL ES as on a Raspberry Pi. "
                   "Without this: whichever is there")
    p.add_argument("--time", type=int, default=0, metavar="N", help="then draw it N times more and time it")
    p.add_argument("--out", type=Path, default=Path("out/picture.png"))
    p.set_defaults(do=picture)
    p = sub.add_parser("mirror-watch", help="break a steered mirror in every way, and time the interlock")
    p.add_argument("--tries", type=int, default=10, help="of each failure, every time at another moment")
    p.set_defaults(do=mirror_watch)
    args = parser.parse_args(argv)
    if args.command not in ("bench-protocol", "watch-board", "steer", "tilt-encoder"):
        print(SIMULATED, file=sys.stderr)
    return args.do(args)
