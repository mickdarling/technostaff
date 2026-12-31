"""What the operator can see and do, without any HTTP in it.

One thread owns the staff. It keeps the staff's program going, runs orders between two of its steps, and puts out a new
picture of everything five times a second. Requests read that picture, so a slow browser never holds up the staff.

What an order can do is limited on purpose. It can make the staff darker, and take that back. It can aim, choose the
picture and edit the map. It cannot arm the laser, clear a fault, change a limit or mark a test as passed that failed.
"""
from __future__ import annotations

import json
import math
import os
import re
import threading
import time
from collections import deque
from collections.abc import Callable
from concurrent.futures import Future
from functools import partial
from pathlib import Path
from queue import Empty, SimpleQueue
from typing import Any

from runtime import bench
from runtime.calibration_pipeline import FULL, QUICK, CalibrationError, calibrate_staff
from runtime.mock import MockStaff, walking
from runtime.projection_engine import Mode, RoomMap, Surface
from runtime.sharp_part import STEERS
from runtime.system import Runtime
from sim.vec import add, scale

NAME = re.compile(r"[A-Za-z0-9][A-Za-z0-9 _-]{0,39}")
RULES = {"seam": "a soft edge between two people's windows", "lock": "one person has a whole wall at a time"}
VISITOR = "visitor"


class Refused(Exception):
    """An order that is not carried out. ``status`` is the HTTP code."""

    def __init__(self, text: str, status: int = 400) -> None:
        super().__init__(text)
        self.status = status


def named(text: str) -> str:
    if not isinstance(text, str) or not NAME.fullmatch(text):
        raise Refused("a name has 1 to 40 letters, digits, spaces, - or _, and starts with a letter or digit")
    return text


class Console:
    def __init__(self, run: Runtime, store: Path, simulator: MockStaff | None = None, pace: float = 1.0) -> None:
        self.run, self.store, self.simulator, self.pace = run, Path(store), simulator, pace
        self.orders: SimpleQueue[tuple[Callable[[], Any], Future]] = SimpleQueue()
        self.owner: threading.Thread | None = None
        self.stopping = threading.Event()
        self.calibration: dict[str, Any] = {"state": "none", "text": "", "log": [], "result": None}
        self._wanted: bool | None = None  # a calibration to start: True for the full one
        self._cancel = False
        self.history: deque[dict[str, Any]] = deque(maxlen=900)  # one a second
        self.sway: deque[tuple[float, float, float]] = deque(maxlen=400)  # twenty a second
        self._next_shot = self._next_sway = self._next_history = self._next_check = 0.0
        self._origin = (time.monotonic(), run.devices.clock.now())
        self.speed = 1.0
        self.books = {name: self._open(name) for name in ("real", "practice")}
        run.between = self._between
        self.shot: dict[str, Any] = self._take()

    # --- the thread that owns the staff --------------------------------------------------------------------------
    def start(self) -> None:
        self.owner = threading.Thread(target=self._loop, name="staff", daemon=True)
        self.owner.start()

    def stop(self) -> None:
        self.stopping.set()
        if self.owner:
            self.owner.join(5.0)
            self.owner = None

    def _loop(self) -> None:
        while not self.stopping.is_set():
            self.turn(0.02)

    def turn(self, seconds: float) -> None:
        """Let the staff run for a while, or do the calibration that somebody asked for."""
        if self._wanted is not None:
            full, self._wanted = self._wanted, None
            self._calibrate(full)
        else:
            self.run.run_for(seconds)

    def do(self, order: Callable[[], Any]) -> Any:
        """Carry out an order between two steps of the staff's program, and wait for its answer."""
        if self.owner is None or threading.current_thread() is self.owner:
            return order()
        answer: Future = Future()
        self.orders.put((order, answer))
        try:
            return answer.result(timeout=10.0)
        except TimeoutError:
            raise Refused("the staff's program does not answer", 503) from None

    def _between(self) -> None:
        done: list[Callable[[], None]] = []
        while True:
            try:
                order, answer = self.orders.get_nowait()
            except Empty:
                break
            try:
                done.append(partial(answer.set_result, order()))
            except Exception as e:  # belongs to whoever gave the order
                done.append(partial(answer.set_exception, e))
        if done:  # whoever hears that an order is done must find it in the next thing they read
            self.shot = self._take()
            for tell in done:
                tell()
        if self.stopping.is_set() and self.calibration["state"] == "running":
            raise CalibrationError("the console was closed")
        if self._cancel:
            self._cancel = False
            raise CalibrationError("stopped by the operator")
        now = self.run.devices.clock.now()
        if now >= self._next_sway:
            self._next_sway = now + 0.05
            x, y = self.run.engine.lean()
            self.sway.append((round(now, 3), round(1000 * x, 3), round(1000 * y, 3)))
        if now >= self._next_shot:
            self._next_shot = now + 0.2
            self.shot = self._take()
        if now >= self._next_history:
            self._next_history = now + 1.0
            self.history.append(self._note(now))
        if self.pace and now >= self._next_check:
            self._next_check = now + 0.01
            wall, sim = self._origin
            ahead = (now - sim) / self.pace - (time.monotonic() - wall)
            if ahead > 0:
                time.sleep(min(ahead, 0.05))
            if now - sim > 2.0:
                self.speed = (now - sim) / max(1e-6, time.monotonic() - wall)
                self._origin = (time.monotonic(), now)

    # --- looking ---------------------------------------------------------------------------------------------------
    def _note(self, now: float) -> dict[str, Any]:
        p = self.run.power
        return {"time": round(now, 1), "temperatures": dict(self.run.temperatures),
                "charge": None if p.gauge.share is None else round(p.gauge.share, 4), "watts": round(p.gauge.watts, 1)}

    def _take(self) -> dict[str, Any]:
        r, e = self.run, self.run.engine
        d = r.telemetry()
        d["room"] = r.engine.room.to_dict()
        d["tiles"] = self._tiles()
        d["lands"] = [None if x is None else [x[0], [round(c, 3) for c in x[1]]] for x in e.lands()]
        d["people"] = [{"name": f"person {n}", "head": [round(c, 3) for c in head]} for n, head, _ in e.heads]
        d["follow"], d["asked_dark"] = r.follow, r.user_dark
        d["calibration_job"] = {k: v if k != "log" else list(v) for k, v in self.calibration.items()}
        d["speed"] = round(self.speed, 2)
        d["simulator"] = self._simulated()
        return d

    def _tiles(self) -> dict[str, Any] | None:
        """Who owns each tile of the picture: a digit for a view, "." plain light, "#" kept dark, " " nothing there."""
        p = self.run.engine.tiled()
        if p is None or p.black:
            return None
        names: list[str] = []
        cells = []
        for light, layer in zip(p.light, p.layer):
            if layer < 0:
                cells.append("." if light > 0 else " ")
                continue
            viewer = p.layers[layer].viewer
            if viewer not in names:
                names.append(viewer)
            cells.append(str(min(9, names.index(viewer))) if light > 0 else "#")
        fine = "".join("1" if light > 0 and layer >= 0 and detail >= 1.0 else "0"
                       for light, layer, detail in zip(p.light, p.layer, p.detail))
        return {"cols": p.cols, "rows": p.rows, "names": names[:10], "cells": "".join(cells), "fine": fine}

    def _simulated(self) -> dict[str, Any] | None:
        s = self.simulator
        if s is None:
            return None
        b = s.board
        return {"key": b.key, "stop_pressed": b.stop_pressed, "cover_on": b.cover_on, "filter_in": b.filter_in,
                "falling": b.falling, "docked": b.dock_volts > 0, "blind": s.blind, "hot": s.heat_load > 1.0,
                "visitor": any(p.name == VISITOR for p in s.people), "broken": sorted(b.broken),
                "light_leaves": b.light, "rays_checked": s.checked_rays,
                "closest_mm": None if math.isinf(s.closest) else round(1000 * s.closest)}

    # --- orders ----------------------------------------------------------------------------------------------------
    def _idle(self) -> None:
        if self.calibration["state"] == "running" or self._wanted is not None:
            raise Refused("a calibration is running", 409)

    def set_dark(self, dark: bool) -> None:
        self.run.set_dark(dark)

    def set_mode(self, mode: str) -> None:
        self._idle()
        self.run.set_mode(Mode(mode))

    def set_rule(self, rule: str) -> None:
        self._idle()
        if rule not in RULES:
            raise Refused(f"the rules are {', '.join(RULES)}")
        self.run.engine.rule = rule
        self.run.command(f"sharing: {rule}")

    def set_steer(self, steer: str) -> None:
        self._idle()
        if steer not in STEERS:
            raise Refused(f"steering is one of {', '.join(STEERS)}")
        self.run.set_steer(steer)

    def aim(self, point: tuple[float, float, float]) -> dict[str, float]:
        self._idle()
        try:
            az, el = self.run.look_at(point)
        except ValueError as e:
            raise Refused(str(e)) from None
        return {"azimuth_deg": round(math.degrees(az), 2), "elevation_deg": round(math.degrees(el), 2)}

    def follow(self, person: int | None) -> None:
        self._idle()
        if person is not None and person not in [h[0] for h in self.run.engine.heads]:
            raise Refused(f"person {person} is not in the room", 404)
        self.run.follow = person
        self.run.command("the beam stays" if person is None else f"the beam follows person {person}")

    def put_surface(self, name: str, on: str | None, left: float, bottom: float, width: float, height: float,
                    use: str) -> dict[str, Any]:
        """A window, door or picture frame on a wall; or a new use for a whole wall when ``on`` is None."""
        self._idle()
        room = self.run.engine.room
        there = {s.name: s for s in room.surfaces}
        if on is None:
            if name not in there:
                raise Refused(f"no surface {name!r}; say which wall it is on", 404)
            old = there[name]
            made = Surface(old.name, old.corner, old.right, old.up, old.width, old.height, use)
        else:
            if on not in there:
                raise Refused(f"no wall {on!r}", 404)
            wall = there[on]
            if on == name:
                raise Refused("a surface cannot lie on itself")
            if left < 0 or bottom < 0 or left + width > wall.width + 1e-6 or bottom + height > wall.height + 1e-6:
                raise Refused(f"it does not fit on {on!r}: {wall.width:.2f} m wide, {wall.height:.2f} m high")
            if len(there) >= 60 and name not in there:
                raise Refused("60 surfaces are the most", 409)
            corner = add(wall.corner, add(scale(wall.right, left), scale(wall.up, bottom)))
            try:
                made = Surface(named(name), corner, wall.right, wall.up, width, height, use)
            except ValueError as e:
                raise Refused(str(e)) from None
        self.run.set_surface(made)
        return self.run.engine.room.to_dict()

    def drop_surface(self, name: str) -> dict[str, Any]:
        self._idle()
        try:
            self.run.set_room(self.run.engine.room.without(name))
        except KeyError:
            raise Refused(f"no surface {name!r}", 404) from None
        self.run.command(f"surface {name} removed")
        return self.run.engine.room.to_dict()

    # --- scenes: the map, the mode and the aim under one name ---------------------------------------------------------
    @property
    def _scenes(self) -> Path:
        return self.store / "scenes"

    def scenes(self) -> list[str]:
        return sorted(p.stem for p in self._scenes.glob("*.json")) if self._scenes.is_dir() else []

    def save_scene(self, name: str) -> None:
        path = self._scenes / f"{named(name)}.json"
        turned = self.run.devices.gimbal.read()
        write(path, {"version": 1, "mode": self.run.engine.mode.value, "rule": self.run.engine.rule,
                     "steer": self.run.engine.sharp_part.mode,
                     "azimuth": turned.azimuth, "elevation": turned.elevation, "room": self.run.engine.room.to_dict()})

    def use_scene(self, name: str) -> None:
        self._idle()
        try:
            d = json.loads((self._scenes / f"{named(name)}.json").read_text())
            room, mode, rule = RoomMap.from_dict(d["room"]), Mode(d["mode"]), d["rule"]
            az, el = float(d["azimuth"]), float(d["elevation"])
            steer = d.get("steer", "off")  # scenes stored before there was such a thing
            allowed = rule in RULES and steer in STEERS and math.isfinite(az) and -1.1 <= el <= 1.35
            if d["version"] != 1 or not allowed:
                raise ValueError("values out of range")
        except FileNotFoundError:
            raise Refused(f"no scene {name!r}", 404) from None
        except (KeyError, TypeError, ValueError) as e:
            raise Refused(f"the scene file is damaged: {e}", 409) from None
        self.run.set_room(room)
        self.run.set_mode(mode)
        self.run.engine.rule, self.run.follow = rule, None
        self.run.set_steer(steer)
        self.run.devices.gimbal.move(az, el)
        self.run.command(f"scene {name}")

    def drop_scene(self, name: str) -> None:
        path = self._scenes / f"{named(name)}.json"
        if not path.exists():
            raise Refused(f"no scene {name!r}", 404)
        path.unlink()

    # --- calibration -------------------------------------------------------------------------------------------------
    def calibrate(self, full: bool) -> None:
        self._idle()
        if not self.run.lit:
            raise Refused(f"the laser is off: {self.run.why_dark()}. Turn the key to arm first", 409)
        self._wanted = full

    def cancel(self) -> None:
        if self.calibration["state"] != "running":
            raise Refused("no calibration is running", 409)
        self._cancel = True

    def _calibrate(self, full: bool) -> None:
        job = self.calibration = {"state": "running", "text": "starting", "log": [], "result": None}

        def progress(text: str) -> None:
            job["text"] = text
            job["log"].append(text)

        try:
            report = calibrate_staff(self.run, poses=FULL if full else QUICK, path=self.store / "profile.json",
                                     wall_clock=time.time(), progress=progress, seconds=None if full else 0.05)
        except CalibrationError as e:
            job["state"], job["text"] = "failed", str(e)
        else:
            s = report.solution
            job["state"] = "done"
            if s:
                job["result"] = {"before_mrad": round(s.before_mrad, 3), "after_mrad": round(s.after_mrad, 3),
                                 "matches": s.matches, "walls": len(self.run.engine.room.surfaces)}
        self._cancel = False
        self.shot = self._take()

    # --- bench tests ------------------------------------------------------------------------------------------
    def _open(self, book: str) -> bench.Session:
        path = self.store / ("bench.json" if book == "real" else "practice.json")
        if path.exists():
            return bench.Session.load(path)
        return bench.Session(self.run.staff_id, book != "real", path)

    def bench(self, book: str) -> dict[str, Any]:
        s = self.books[book]
        done = s.latest()
        steps = [{"id": x.id, "stage": x.stage, "title": x.title, "do": x.do, "kind": x.kind, "unit": x.unit,
                  "mark": x.mark, "gate": x.gate, "why": x.why,
                  "result": None if x.id not in done else
                  {"value": done[x.id].value, "passed": done[x.id].passed, "operator": done[x.id].operator,
                   "at": done[x.id].at, "note": done[x.id].note}} for x in bench.PROTOCOL]
        return s.summary() | {"book": book, "steps": steps}

    def record(self, book: str, step: str, value: Any, operator: str, note: str) -> dict[str, Any]:
        try:
            r = self.books[book].record(step, value, operator, time.time(), note)
        except KeyError as e:
            raise Refused(str(e.args[0]), 404) from None
        except PermissionError as e:
            raise Refused(str(e), 409) from None
        except ValueError as e:
            raise Refused(str(e)) from None
        return {"step": step, "passed": r.passed, "next": self.books[book].summary()["next"]}

    # --- the simulated staff's switches ----------------------------------------------------------------------
    def simulate(self, **wish: Any) -> None:
        """What a person's hands and the world do to the staff. Only the simulated one has this."""
        s = self.simulator
        if s is None:
            raise Refused("this is a real staff: use its own key and buttons", 404)
        b = s.board
        broken = wish.get("break_part")
        if broken is not None:
            try:
                b.break_part(broken)
            except KeyError:
                raise Refused(f"no fault {broken!r}", 404) from None
        if wish.get("mend"):
            b.mend()
        for name in ("key", "stop_pressed", "cover_on", "filter_in", "falling"):
            if wish.get(name) is not None:
                setattr(b, name, wish[name])
        if wish.get("falling") is False:
            b.lean_deg = 0.0
        if wish.get("docked") is not None:
            b.dock_volts = 16.8 if wish["docked"] else 0.0
        if wish.get("blind") is not None:
            s.blind = wish["blind"]
        if wish.get("hot") is not None:
            s.heat_load = 2.2 if wish["hot"] else 1.0
        if wish.get("charge") is not None:
            s.set_charge(wish["charge"])
            self.run.power.gauge.share = wish["charge"]
        if wish.get("visitor") is not None:
            s.people = [p for p in s.people if p.name != VISITOR]
            if wish["visitor"]:
                s.people.append(walking(VISITOR, (0.0, 2.3), (0.1, 0.45), 0.7, start=s.now()))


def write(path: Path, d: dict) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    fresh = path.with_suffix(".new")
    fresh.write_text(json.dumps(d, indent=1))
    os.replace(fresh, path)
