"""``python3 -m mindscope <command>``: looks at a console that is already running, from a terminal.

    status     one page about the staff
    watch      the same, again and again, until Ctrl-C
    events     the log
    room       the surfaces of the map
    bench      the hand tests and their results
    get PATH   any GET request, for example: get /faults
    dark       black picture;  light  takes that back
"""
from __future__ import annotations

import argparse
import json
import sys
import time
import urllib.error
import urllib.request
from collections.abc import Callable
from typing import Any

Ask = Callable[..., Any]


def client(url: str) -> Ask:
    def ask(path: str, body: dict | None = None) -> Any:
        data = None if body is None else json.dumps(body).encode()
        headers = {"X-Mindscope": "1", "Content-Type": "application/json"} if data else {}
        with urllib.request.urlopen(urllib.request.Request(f"{url}/api/v1{path}", data, headers), timeout=10) as r:
            raw = r.read()
            return json.loads(raw) if r.headers.get_content_type() == "application/json" else raw.decode()
    return ask


def number(v: float | None, form: str) -> str:
    return "–" if v is None else format(v, form)


def status_text(d: dict[str, Any]) -> str:
    i, p, pic = d["interlock"], d["power"], d["picture"]
    lit = d["laser"]["lit"] and not pic["black"]
    hours = (f"charging, full in {p['hours_to_full']:.1f} h" if p["hours_to_full"] is not None
             else f"{p['hours_left']:.1f} h left" if p["hours_left"] is not None and not p["docked"] else p["dock"])
    rows = [
        ("staff", d["staff"] + ("  SIMULATED" if d["simulated"] else "")),
        ("light", "on" if lit else f"dark: {d['laser']['why_dark']}"),
        ("interlock", "no answer" if i is None else f"{i['state']}" + (
            f", {i['fault']}: {i['fault_text']} (clear with: {i['cleared_by']})" if i["fault"] != "NONE" else "")),
        ("eye safety", f"{100 * d['eye_safety']['class_2_share']:.0f}% of the Class 2 limit, calculated, not measured"),
        ("masks", f"{100 * d['eye_safety']['masked_share']:.0f}% of the picture, "
                  f"{number(d['eye_safety']['mask_age_ms'], '.0f')} ms old, {len(d['people'])} people"),
        ("heat", "  ".join(f"{k} {number(v, '.0f')} °C" for k, v in d["temperatures"].items())),
        ("battery", f"{number(p['charge'], '.0%')}  {p['watts']:.1f} W  {hours}"),
        ("orders", "; ".join(p["orders"]["reasons"]) or "full speed"),
        ("sway", " / ".join(f"{a:.1f}" for a in d["sway"]["lean_mrad"]) + " mrad"),
        ("beam", f"azimuth {d['beam']['azimuth_deg']:.0f}°, elevation {d['beam']['elevation_deg']:.0f}°"),
        ("picture", f"{pic['mode']}, {pic['number']} made, {pic['dropped']} dropped, "
                    + ", ".join(f"{k} {100 * v:.0f}%" for k, v in pic["shares"].items())),
        ("calibration", "none: the drawing's numbers are used" if d["calibration"] is None
         else f"rays miss by {d['calibration']['miss_mrad']:.2f} mrad"),
    ]
    return "\n".join(f"{name:<12}{text}" for name, text in rows)


def bench_text(d: dict[str, Any]) -> str:
    lines = []
    for stage in d["stages"]:
        lines.append(f"{stage['stage']}. {stage['name']}: {stage['passed']} of {stage['gates']} gates passed")
        for s in d["steps"]:
            if s["stage"] == stage["stage"]:
                r = s["result"]
                state = "    " if r is None else "pass" if r["passed"] else "FAIL"
                lines.append(f"   {state} {s['id']:<8} {s['title']}  [{s['mark']}]" + (f"  {r['value']}" if r else ""))
    return "\n".join(lines)


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(prog="python3 -m mindscope", description=__doc__,
                                     formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--url", default="http://127.0.0.1:8765")
    sub = parser.add_subparsers(dest="command", required=True)
    for name in ("status", "events", "room", "dark", "light"):
        sub.add_parser(name)
    sub.add_parser("watch").add_argument("--every", type=float, default=1.0, metavar="SECONDS")
    sub.add_parser("bench").add_argument("--book", choices=("real", "practice"), default="real")
    sub.add_parser("get").add_argument("path")
    args = parser.parse_args(argv)
    ask = client(args.url)
    try:
        if args.command == "watch":
            while True:
                print("\033[2J\033[H" + status_text(ask("/status")), flush=True)
                time.sleep(args.every)
        elif args.command == "status":
            print(status_text(ask("/status")))
        elif args.command == "events":
            for e in ask("/status")["events"]:
                print(f"{e['time']:9.2f}  {e['kind']:<12} {e['text']}")
        elif args.command == "room":
            for s in ask("/room")["surfaces"]:
                print(f"{s['name']:<20} {s['width']:.2f} x {s['height']:.2f} m  {s['use']}")
        elif args.command == "bench":
            print(bench_text(ask(f"/bench?book={args.book}")))
        elif args.command == "get":
            got = ask(args.path)
            print(got if isinstance(got, str) else json.dumps(got, indent=1, ensure_ascii=False))
        else:
            ask("/dark", {"dark": args.command == "dark"})
            print("dark" if args.command == "dark" else "light is allowed again")
    except KeyboardInterrupt:
        return 0
    except urllib.error.HTTPError as e:
        print(f"refused: {json.loads(e.read()).get('error', e.reason)}", file=sys.stderr)
        return 1
    except OSError as e:
        print(f"no console at {args.url}: {e}. Start one with: python3 -m runtime mindscope", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
