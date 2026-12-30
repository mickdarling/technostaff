"""The HTTP interface without the network: a table of routes, and one function from a request to an answer.

``ROUTES`` is also the source of the list in docs/MINDSCOPE.md and of ``GET /api/v1``.
"""
from __future__ import annotations

import json
import math
import re
from collections.abc import Callable, Mapping
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any
from urllib.parse import parse_qs, unquote, urlsplit

from hardware.electrical.interlock_logic import FAULTS
from runtime import bench, firmware
from runtime.board import Board
from runtime.projection_engine import Mode, Surface
from runtime.sharp_part import STEERS

from . import draw
from .console import RULES, Console, Refused

STATIC = Path(__file__).parent / "static"
FILES = {"/": ("index.html", "text/html"), "/app.js": ("app.js", "text/javascript"),
         "/style.css": ("style.css", "text/css")}
LONGEST_BODY = 64 * 1024
JSON, SVG = "application/json", "image/svg+xml"

HEADERS = {
    "Cache-Control": "no-store",
    "Content-Security-Policy": "default-src 'none'; script-src 'self'; style-src 'self'; connect-src 'self'; "
                               "img-src 'self'; base-uri 'none'; form-action 'none'; frame-ancestors 'none'",
    "Cross-Origin-Resource-Policy": "same-origin",
    "Referrer-Policy": "no-referrer",
    "X-Content-Type-Options": "nosniff",
    "X-Frame-Options": "DENY",
}


@dataclass(frozen=True)
class Answer:
    status: int
    kind: str
    body: bytes
    headers: Mapping[str, str] = field(default_factory=lambda: HEADERS)


# --- checking what comes in ---------------------------------------------------------------------------------

@dataclass(frozen=True)
class Field:
    """One entry of a request's body."""

    kind: type  # bool, float, int or str
    says: str
    needed: bool = True
    choices: tuple[str, ...] = ()
    least: float = -math.inf
    most: float = math.inf
    null: bool = False

    def check(self, name: str, value: Any) -> Any:
        if value is None and self.null:
            return None
        if self.kind is object:
            return value
        if self.kind in (float, int):
            whole = self.kind is int
            if isinstance(value, bool) or not isinstance(value, (int, float)) or not math.isfinite(value) \
                    or (whole and value != int(value)):
                raise Refused(f"{name}: a {'whole ' if whole else ''}number is needed")
            if not self.least <= value <= self.most:
                raise Refused(f"{name}: between {self.least:g} and {self.most:g}")
            return self.kind(value)
        if not isinstance(value, self.kind):
            raise Refused(f"{name}: {'true or false' if self.kind is bool else 'text'} is needed")
        if self.choices and value not in self.choices:
            raise Refused(f"{name}: one of {', '.join(self.choices)}")
        if isinstance(value, str) and len(value) > 500:
            raise Refused(f"{name}: too long")
        return value


@dataclass(frozen=True)
class Route:
    method: str
    path: str  # {name} stands for one part of the path
    does: str
    run: Callable[..., Any]
    body: dict[str, Field] = field(default_factory=dict)
    kind: str = JSON
    query: dict[str, tuple[str, ...]] = field(default_factory=dict)  # allowed values; the first is the default
    simulator_only: bool = False

    @property
    def pattern(self) -> re.Pattern:
        return re.compile("".join(f"(?P<{p[1:-1]}>[^/]+)" if p.startswith("{") else re.escape(p)
                                  for p in re.split(r"(\{\w+\})", self.path)))


ROUTES: list[Route] = []


def route(method: str, path: str, does: str, **more: Any) -> Callable:
    def add(function: Callable) -> Callable:
        ROUTES.append(Route(method, "/api/v1" + path, does, function, **more))
        return function
    return add


# --- looking ------------------------------------------------------------------------------------------------

@route("GET", "", "this list")
def index(c: Console) -> Any:
    return [{"method": r.method, "path": r.path, "does": r.does, "query": {k: list(v) for k, v in r.query.items()},
             "body": {k: {"type": KINDS[f.kind], "says": f.says, "needed": f.needed} for k, f in r.body.items()},
             "simulated_staff_only": r.simulator_only} for r in ROUTES]


KINDS = {bool: "true or false", float: "number", int: "whole number", str: "text", object: "any"}


@route("GET", "/status", "everything at this moment: interlock, laser, eye safety, heat, battery, sway, picture, map")
def status(c: Console) -> Any:
    return c.shot


@route("GET", "/history", "temperatures, charge and power once a second, for the last 15 minutes")
def history(c: Console) -> Any:
    return list(c.history)


@route("GET", "/sway", "lean of the staff in mrad, 20 times a second, for the last 20 seconds")
def sway(c: Console) -> Any:
    return [{"time": t, "sideways": x, "forwards": y} for t, x, y in list(c.sway)]


@route("GET", "/faults", "every fault the interlock board knows, and what clears it")
def faults(c: Console) -> Any:
    return firmware.faults()


@route("GET", "/pictures/{name}", "a drawing: room, raster, temperatures, charge or sway", kind=SVG)
def picture(c: Console, name: str) -> str:
    makers: dict[str, Callable[[], str]] = {
        "room": lambda: draw.room_map(c.shot), "raster": lambda: draw.raster(c.shot),
        "temperatures": lambda: draw.temperatures(list(c.history)), "charge": lambda: draw.charge(list(c.history)),
        "sway": lambda: draw.sway(list(c.sway))}
    if name not in makers:
        raise Refused(f"the drawings are {', '.join(makers)}", 404)
    return makers[name]()


# --- the picture --------------------------------------------------------------------------------------------

@route("POST", "/dark", "black picture on request, or no longer. It is not the emergency stop: that is the red button",
       body={"dark": Field(bool, "true for black")})
def dark(c: Console, dark: bool) -> Any:
    c.do(lambda: c.set_dark(dark))
    return {"dark": dark}


@route("POST", "/mode", "a window for each person, or a background for one film camera",
       body={"mode": Field(str, "personal or camera", choices=tuple(m.value for m in Mode))})
def mode(c: Console, mode: str) -> Any:
    c.do(lambda: c.set_mode(mode))
    return {"mode": mode}


@route("POST", "/rule", "how two people share a wall",
       body={"rule": Field(str, "; ".join(f"{k}: {v}" for k, v in RULES.items()), choices=tuple(RULES))})
def rule(c: Console, rule: str) -> Any:
    c.do(lambda: c.set_rule(rule))
    return {"rule": rule}


@route("POST", "/steer", "which part of the picture gets full detail",
       body={"steer": Field(str, "off: all of it; gaze: where someone looks; detail: what the scene has to look at; "
                            "hybrid: both, weighed", choices=STEERS)})
def steer(c: Console, steer: str) -> Any:
    c.do(lambda: c.set_steer(steer))
    return {"steer": steer}


@route("POST", "/aim", "turn the beam to a place in the room",
       body={k: Field(float, f"{k} in metres from the staff's foot", least=-30, most=30) for k in "xyz"})
def aim(c: Console, x: float, y: float, z: float) -> Any:
    return c.do(lambda: c.aim((x, y, z)))


@route("POST", "/follow", "let the beam go where one person looks",
       body={"person": Field(int, "the person's number, or null to stop", null=True, least=0, most=999)})
def follow(c: Console, person: int | None) -> Any:
    c.do(lambda: c.follow(person))
    return {"person": person}


# --- the map ------------------------------------------------------------------------------------------------

@route("GET", "/room", "all surfaces with their corners in metres")
def room(c: Console) -> Any:
    return c.shot["room"]


def metres(says: str) -> Field:
    return Field(float, says, needed=False, least=0.0, most=30.0)


@route("PUT", "/room/surfaces/{name}", "a window, door or frame on a wall; or a new use for something that is there",
       body={"use": Field(str, "picture, plain (light, no picture) or never", choices=Surface.USES),
             "on": Field(str, "the wall it lies on. Leave it out to change only the use", needed=False),
             "left": metres("metres from the wall's left end, seen from inside"),
             "bottom": metres("metres above the wall's lower edge"),
             "width": metres("metres"), "height": metres("metres")})
def put_surface(c: Console, name: str, use: str, on: str | None = None, left: float | None = None,
                bottom: float | None = None, width: float | None = None, height: float | None = None) -> Any:
    if on is not None and None in (left, bottom, width, height):
        raise Refused("left, bottom, width and height are needed too")
    return c.do(lambda: c.put_surface(name, on, left or 0.0, bottom or 0.0, width or 0.0, height or 0.0, use))


@route("DELETE", "/room/surfaces/{name}", "forget a surface")
def drop_surface(c: Console, name: str) -> Any:
    return c.do(lambda: c.drop_surface(name))


@route("GET", "/scenes", "names of the stored scenes. A scene is the map, the mode, the sharing rule, the steering "
                         "and the aim")
def scenes(c: Console) -> Any:
    return c.scenes()


@route("PUT", "/scenes/{name}", "store what is set now under this name")
def save_scene(c: Console, name: str) -> Any:
    c.do(lambda: c.save_scene(name))
    return c.scenes()


@route("POST", "/scenes/{name}/use", "go back to a stored scene")
def use_scene(c: Console, name: str) -> Any:
    c.do(lambda: c.use_scene(name))
    return {"scene": name}


@route("DELETE", "/scenes/{name}", "delete a stored scene")
def drop_scene(c: Console, name: str) -> Any:
    c.do(lambda: c.drop_scene(name))
    return c.scenes()


# --- calibration --------------------------------------------------------------------------------------------

@route("GET", "/calibration", "state, progress and result of the calibration")
def calibration(c: Console) -> Any:
    return c.shot["calibration_job"] | {"profile": c.shot["calibration"]}


@route("POST", "/calibration", "scan the room and measure how the staff was built. The laser has to be on already",
       body={"full": Field(bool, "all 60 directions with full pattern times; otherwise 18, quickly")})
def calibrate(c: Console, full: bool) -> Any:
    c.do(lambda: c.calibrate(full))
    return {"state": "running"}


@route("DELETE", "/calibration", "stop a running calibration. The old profile stays")
def cancel(c: Console) -> Any:
    c.do(c.cancel)
    return {"state": "stopping"}


# --- bench tests --------------------------------------------------------------------------------------------

BOOKS = ("real", "practice")


@route("GET", "/bench", "the hand tests with their pass marks and results", query={"book": BOOKS})
def bench_state(c: Console, book: str) -> Any:
    return c.bench(book)


@route("POST", "/bench/{book}/records", "store one result. The program decides whether it passed",
       body={"step": Field(str, "the step's id, for example R4-100"), "value": Field(object, "yes/no, number or text"),
             "operator": Field(str, "who did the test"), "note": Field(str, "anything worth keeping", needed=False)})
def record(c: Console, book: str, step: str, value: Any, operator: str, note: str | None = None) -> Any:
    if book not in BOOKS:
        raise Refused("the books are real and practice", 404)
    return c.do(lambda: c.record(book, step, value, operator, note or ""))


@route("GET", "/bench/{book}/artifact", "the sealed record file, as it is on the disk")
def artifact(c: Console, book: str) -> Any:
    if book not in BOOKS:
        raise Refused("the books are real and practice", 404)
    return c.books[book].to_dict()


@route("GET", "/bench/{book}/page", "the protocol with its results as Markdown", kind="text/markdown")
def page(c: Console, book: str) -> str:
    if book not in BOOKS:
        raise Refused("the books are real and practice", 404)
    return bench.markdown(c.books[book])


# --- the simulated staff ------------------------------------------------------------------------------------

@route("GET", "/simulator/faults", "faults that can be tried on the simulated staff", simulator_only=True)
def breakable(c: Console) -> Any:
    return [n for n in FAULTS if n != "none"] + list(Board.SENSOR_FAULTS)


@route("POST", "/simulator", "a person's hands and the world, for the simulated staff", simulator_only=True, body={
    "key": Field(str, "the three-position key", needed=False, choices=("off", "run", "arm")),
    "stop_pressed": Field(bool, "the red button", needed=False),
    "cover_on": Field(bool, "the head's cover", needed=False),
    "filter_in": Field(bool, "the grey filter in the beam", needed=False),
    "falling": Field(bool, "the staff falls over", needed=False),
    "docked": Field(bool, "standing on its dock", needed=False),
    "blind": Field(bool, "all cameras covered", needed=False),
    "hot": Field(bool, "more than twice the usual heat", needed=False),
    "visitor": Field(bool, "somebody walks up to the staff and away", needed=False),
    "charge": Field(float, "charge of the battery", needed=False, least=0, most=1),
    "break_part": Field(str, "a fault from /simulator/faults", needed=False),
    "mend": Field(bool, "true repairs everything", needed=False)})
def simulate(c: Console, **wish: Any) -> Any:
    c.do(lambda: c.simulate(**wish))
    return c.do(c._simulated)


# --- from a request to an answer ----------------------------------------------------------------------------

def handle(c: Console, method: str, target: str, headers: Mapping[str, str], body: bytes = b"") -> Answer:
    """``headers`` with names in lower case."""
    try:
        return _handle(c, method, target, headers, body)
    except Refused as e:
        return _json(e.status, {"error": str(e)})


def _json(status: int, d: Any) -> Answer:
    return Answer(status, JSON, json.dumps(d, allow_nan=False).encode())


def _handle(c: Console, method: str, target: str, headers: Mapping[str, str], body: bytes) -> Answer:
    # Only pages from this address may talk to it: another site's name that points here does not count as this address.
    host = headers.get("host", "")
    if not re.fullmatch(r"(localhost|127\.0\.0\.1|\[::1\])(:\d+)?", host):
        raise Refused("ask for localhost or 127.0.0.1", 421)
    url = urlsplit(target)
    if method == "GET" and url.path in FILES:
        name, kind = FILES[url.path]
        return Answer(200, f"{kind}; charset=utf-8", (STATIC / name).read_bytes())
    path = unquote(url.path) if "%2f" not in url.path.lower() else url.path
    fits = [(r, m) for r in ROUTES if (m := r.pattern.fullmatch(path))]
    if not fits or (fits[0][0].simulator_only and c.simulator is None):
        raise Refused("nothing here; GET /api/v1 lists what there is", 404)
    found = next(((r, m) for r, m in fits if r.method == method), None)
    if found is None:
        raise Refused(f"use {', '.join(r.method for r, _ in fits)}", 405)
    route, match = found
    values: dict[str, Any] = dict(match.groupdict())
    asked = parse_qs(url.query)
    for name, allowed in route.query.items():
        values[name] = asked.get(name, [allowed[0]])[0]
        if values[name] not in allowed:
            raise Refused(f"{name}: one of {', '.join(allowed)}")
    if method != "GET":
        # A form or script on another site cannot send this header without asking first, and nobody answers yes.
        if headers.get("x-mindscope") != "1":
            raise Refused("changes need the header X-Mindscope: 1", 403)
        if headers.get("origin") not in (None, f"http://{host}"):
            raise Refused("changes only from the console's own page", 403)
        values |= _body(route, headers, body)
    result = route.run(c, **values)
    if route.kind == JSON:
        return _json(200, result)
    return Answer(200, f"{route.kind}; charset=utf-8", result.encode())


def _body(route: Route, headers: Mapping[str, str], body: bytes) -> dict[str, Any]:
    if len(body) > LONGEST_BODY:
        raise Refused("too long", 413)
    if not route.body:
        return {}
    if headers.get("content-type", "").split(";")[0].strip() != JSON:
        raise Refused(f"the body has to be {JSON}", 415)
    try:
        given = json.loads(body)
    except (ValueError, RecursionError):
        raise Refused("this is not JSON") from None
    if not isinstance(given, dict):
        raise Refused("a JSON object is needed")
    unknown = sorted(set(given) - set(route.body))
    if unknown:
        raise Refused(f"unknown: {', '.join(unknown)[:200]}")
    missing = [k for k, f in route.body.items() if f.needed and k not in given]
    if missing:
        raise Refused(f"missing: {', '.join(missing)}")
    return {k: route.body[k].check(k, v) for k, v in given.items()}


def table() -> str:
    """The routes as a Markdown table, for docs/MINDSCOPE.md."""
    rows = ["| Request | What it does | Body |", "|---|---|---|"]
    for r in ROUTES:
        entries = "<br>".join(f"`{k}`{'' if f.needed else ' (optional)'}: {f.says}" for k, f in r.body.items())
        query = "".join(f" `?{k}={'` or `'.join(v)}`" for k, v in r.query.items())
        rows.append(f"| `{r.method} {r.path}`{query} | {r.does[0].upper() + r.does[1:]}"
                    f"{'. Simulated staff only' if r.simulator_only else ''} | {entries} |")
    return "\n".join(rows)
