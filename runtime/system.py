"""The program on the staff's computer: answers the interlock board, makes pictures, watches heat and battery.

``Runtime.step`` does whatever is due at this moment and returns. On the simulated staff the world waits for it. On a
real one the three jobs have to be separate programs, because Linux may pause any of them:

* the answer to the interlock board, every 5 ms, with real-time priority and nothing else to do;
* the pictures and masks, 60 times a second;
* everything slow.

The first is written: ``runtime/heartbeat_c``, reached through ``heartbeat.SharedLine``. It passes on the number and the
true age of the newest face mask, and orders black when the second has been silent for 50 ms.
"""
from __future__ import annotations

import math
from collections import deque
from collections.abc import Callable
from dataclasses import asdict, dataclass, field, replace

from sim.staff import Staff, StaffParams
from sim.structured_light import scan_seconds
from sim.vec import Vec

from . import firmware, hal, link
from .calibration_pipeline import Profile
from .projection_engine import Engine, Mode, RoomMap, Surface
from .thermal_power import Dock, PowerManager

BEAT_EVERY, SLOW_EVERY = 0.005, 0.1
WAITS = {"none": "starting", "mask": "the face masks are too old", "near": "somebody is within 0.6 m of the staff",
         "node": "the distance sensors do not answer", "asked": "the picture is not ready",
         "mirror": "the steered mirror has not shown that it moves as told",
         "settling": "all clear, half a second more"}
TELEMETRY_VERSION = 1


@dataclass(frozen=True)
class Event:
    time: float
    kind: str  # interlock, dark, light, power, dock, command, calibration
    text: str


@dataclass
class Runtime:
    devices: hal.Devices
    staff_id: str = "gen1-001"
    room: RoomMap = field(default_factory=RoomMap)
    nominal: Staff = field(default_factory=lambda: Staff(StaffParams()))
    cols: int = 32
    rows: int = 18

    def __post_init__(self) -> None:
        self.engine = Engine(self.nominal, self.room, self.cols, self.rows)
        self.profile: Profile | None = None
        self.power = PowerManager()
        self.reader = link.Reader()
        self.status: link.Status | None = None
        self.status_at = -math.inf
        self.temperatures: dict[str, float | None] = {}
        self.motion_count = 0
        self.events: deque[Event] = deque(maxlen=400)
        self.pattern_seconds = scan_seconds(1)
        self.user_dark = False
        self.halting = False
        self.between: Callable[[], None] | None = None  # called at every step, also during a calibration
        self.follow: int | None = None  # person whose gaze the beam follows
        self._beats = 0
        self._next_beat = self._next_slow = 0.0
        self._last_state = ("", "", "")
        self._was_black: bool | None = None

    # --- the loop -------------------------------------------------------------------------------------------------
    def step(self) -> None:
        if self.between:
            self.between()
        now = self.devices.clock.now()
        if now >= self._next_beat:
            self._next_beat = now + BEAT_EVERY
            self._answer(now)
        if self.engine.clock.due(now):
            self._picture(now)
        if now >= self._next_slow:
            self._next_slow = now + SLOW_EVERY
            self._slow(now)

    def run_for(self, seconds: float, tick: float = 0.001) -> None:
        end = self.devices.clock.now() + seconds
        while self.devices.clock.now() < end - 1e-9:
            self.step()
            self.devices.wait(tick)

    def run_until(self, test: Callable[[], bool], most: float, tick: float = 0.001) -> bool:
        end = self.devices.clock.now() + most
        while self.devices.clock.now() < end:
            if test():
                return True
            self.step()
            self.devices.wait(tick)
        return test()

    def _answer(self, now: float) -> None:
        for kind, payload in self.reader.feed(self.devices.safety.read()):
            if kind == link.STATUS and len(payload) == 32:
                self.status, self.status_at = link.read_status(payload), now
        s = self.status
        if s is None:
            return
        if now - self.status_at > 0.5:
            self.status = None  # the board is off or gone
            self.log(now, "interlock", "no message from the interlock board")
            return
        state = (s.state, s.fault, s.hold)
        if state != self._last_state:
            self._last_state = state
            why = f", {s.fault}: {self.fault_text(s.fault)}" if s.fault != "NONE" else ""
            self.log(now, "interlock", s.state + why + (f", waits for {s.hold}" if s.hold != "none" else ""))
        picture = self.engine.last
        age = now - picture.mask_captured if picture and math.isfinite(picture.mask_captured) else 60.0
        self._beats += 1
        self.devices.safety.write(link.heartbeat(self._beats, s.challenge, picture.mask_number if picture else 0, age,
                                                 dark=not self.engine.may_show or bool(self._want_dark()),
                                                 halted=self.halting))

    def _want_dark(self) -> str:
        """The computer's own reasons for a black picture. The board's reasons are its own business."""
        if self.halting:
            return "shutting down"
        if self.user_dark:
            return "asked to be dark"
        if not self.power.orders.laser:
            return "; ".join(self.power.orders.reasons) or "power"
        if not self.engine.room.surfaces:
            return "no map of the room"
        return ""

    def _picture(self, now: float) -> None:
        d, s, e = self.devices, self.status, self.engine
        e.asked_dark = self._want_dark() or ("" if s and s.outs["light_ok"] else "interlock")
        e.brightness = self.power.orders.brightness
        e.tiles = not getattr(d.projector, "draws", False)
        e.allow(getattr(d.projector, "making", 0.0))
        motion = d.motion.read()
        self.motion_count += len(motion)
        turned = d.gimbal.read()
        temperature = max((v for v in self.temperatures.values() if v is not None), default=25.0)
        picture = e.frame(now, turned, look=d.ring.look(), eyes=d.beam_camera.look(), film=d.tracker.look(),
                          motion=motion, nearest=s.nearest_m if s else 0.0, temperature=min(temperature, 59.0))
        refused = d.projector.show(picture)
        if refused:  # drawn wrongly, or not at all: the board is told to keep the light off until that has changed
            e.may_show, e.why = False, e.why or refused  # the engine's own reason comes first
            e.last = picture = replace(picture, black=True, reason=picture.reason or refused, pilot=False)
        if picture.black != self._was_black:
            self._was_black = picture.black
            self.log(now, "dark" if picture.black else "light", picture.reason or "picture on")
        if self.follow is not None and e.mode is Mode.PERSONAL:
            self._follow()

    def _follow(self) -> None:
        for person, head, facing in self.engine.heads:
            if person == self.follow and facing:
                hit = self.engine.room.hit(head, facing)
                if hit:
                    az, el = self.engine.aim_for(hit[1])
                    now = self.devices.gimbal.read()
                    turn = max(abs(math.remainder(az - now.azimuth, 2 * math.pi)), abs(el - now.elevation))
                    if turn > math.radians(6):
                        self.devices.gimbal.move(az, el)

    def _slow(self, now: float) -> None:
        d, s = self.devices, self.status
        self.temperatures = d.thermometers.read()
        if s is None or s.pack_v < 5.0:  # no message yet, or the board has not read its own sensors yet
            return
        self.temperatures |= {"battery": s.battery_c, "head": s.head_c}
        dock, laser, down = self.power.dock.state, self.power.orders.laser, self.power.orders.shut_down
        lean = math.degrees(math.hypot(*self.engine.lean()))
        orders = self.power.update(now, SLOW_EVERY, self.temperatures, s.pack_v, s.pack_a, s.dock_v, lean)
        d.fan.set(orders.fan)
        if self.power.dock.state is not dock:
            self.log(now, "dock", self.power.dock.state.value)
        if orders.laser != laser or orders.shut_down != down:
            self.log(now, "power", "; ".join(orders.reasons) or "back to normal")
        if orders.shut_down or not s.pins["key_run"]:
            self.halting = True

    # --- orders from people ------------------------------------------------------------------------------------------
    def log(self, now: float, kind: str, text: str) -> None:
        self.events.append(Event(round(now, 3), kind, text))

    def command(self, text: str) -> None:
        self.log(self.devices.clock.now(), "command", text)

    def use_profile(self, profile: Profile) -> None:
        self.profile = profile
        self.set_room(profile.room)
        self.engine.staff = Staff(profile.params, self.nominal.proj)
        self.log(self.devices.clock.now(), "calibration", f"profile in use, rays miss by {profile.miss_mrad:.2f} mrad")

    def set_room(self, room: RoomMap) -> None:
        self.room = self.engine.room = room

    def set_mode(self, mode: Mode | str) -> None:
        self.engine.mode = Mode(mode)
        self.command(f"mode: {self.engine.mode.value}")

    def set_dark(self, dark: bool) -> None:
        """Black picture on request. The red button is for emergencies; this is for politeness."""
        self.user_dark = bool(dark)
        self.command("dark" if dark else "light allowed")

    def look_at(self, point: Vec) -> tuple[float, float]:
        az, el = self.engine.aim_for(point)
        if not math.radians(-60) <= el <= math.radians(75):
            raise ValueError(f"the mirror cannot reach an elevation of {math.degrees(el):.0f}°")
        self.follow = None
        self.devices.gimbal.move(az, el)
        self.command(f"aim at azimuth {math.degrees(az):.0f}°, elevation {math.degrees(el):.0f}°")
        return az, el

    def set_surface(self, surface: Surface) -> None:
        self.set_room(self.engine.room.with_surface(surface))
        self.command(f"surface {surface.name}: {surface.use}")

    # --- what is going on ---------------------------------------------------------------------------------------
    @property
    def lit(self) -> bool:
        return self.status is not None and self.status.state == "lit" and self.status.outs["light_ok"]

    @staticmethod
    def fault_text(fault: str) -> str:
        return firmware.faults()[fault]["text"]

    def why_dark(self) -> str:
        s, p = self.status, self.engine.last
        if s is None:
            return "the interlock board does not answer"
        if s.fault != "NONE":
            return self.fault_text(s.fault)
        if s.outs["waiting"]:
            why = self.engine.why if s.hold == "asked" else ""
            return f"armed, but {WAITS[s.hold]}" + (f": {why}" if why else "")
        if s.state in ("safe", "start"):
            return "turn the key back to run, then to arm again" if s.pins["key_arm"] else "the key is not on arm"
        if s.hold != "none":
            return self._want_dark() or (self.engine.why if s.hold == "asked" else "") or WAITS[s.hold]
        return self._want_dark() or (p.reason if p and p.black else "lit")

    def set_steer(self, mode: str) -> None:
        self.engine.sharp_part.set(mode)
        self.command("full detail everywhere" if mode == "off" else f"full detail steered by {mode}")

    def _sharp(self) -> dict | None:
        x = self.engine.sharp
        if x is None:
            return None
        turn, tilt = (round(math.degrees(a), 1) for a in x.glass)
        return {"person": f"person {x.person}", "surface": x.surface, "spot": [round(c, 3) for c in x.spot],
                "why": x.aim.why, "radius_deg": round(math.degrees(x.radius), 1),
                "wanted_deg": round(math.degrees(x.wanted), 1), "mirror_deg": [turn, tilt]}

    def telemetry(self) -> dict:
        """Everything a screen needs, as plain JSON types."""
        now, s, e, p = self.devices.clock.now(), self.status, self.engine, self.engine.tiled()
        lean, turned = e.lean(), self.devices.gimbal.read()
        spent = sorted(e.clock.spent)
        margin = EXPOSURE_SHARE * (p is not None and not p.black)
        return {
            "version": TELEMETRY_VERSION, "time": round(now, 3), "simulated": self.devices.simulated,
            "staff": self.staff_id,
            "interlock": None if s is None else {
                "state": s.state, "fault": s.fault, "fault_text": self.fault_text(s.fault), "hold": s.hold,
                "cleared_by": firmware.faults()[s.fault]["release"], "pins": s.pins, "outputs": s.outs,
                "proved_cover": s.proved_cover, "proved_stop": s.proved_stop, "relay_release_ms": s.relay_release_ms,
                "laser_volts": s.laser_v, "laser_amps": s.laser_a, "nearest_m": s.nearest_m,
                "scan_counts": list(s.scan_counts), "age_ms": round(1000 * (now - self.status_at), 1)},
            "laser": {"lit": self.lit, "why_dark": "" if self.lit and p and not p.black else self.why_dark()},
            "eye_safety": {
                "class_2_share": round(margin, 3), "design_share": EXPOSURE_SHARE, "measured": False,
                "mask_age_ms": None if p is None or not math.isfinite(p.mask_captured)
                else round(1000 * (now - p.mask_captured), 1),
                "masked_share": 0.0 if p is None else round(p.masked, 3), "cones": e.cones()},
            "temperatures": dict(self.temperatures),
            "power": {"charge": self.power.gauge.share, "hours_left": self.power.gauge.hours_left(),
                      "hours_to_full": self.power.gauge.hours_to_full(),
                      "watts": round(self.power.gauge.watts, 1), "pack_volts": s.pack_v if s else None,
                      "dock": self.power.dock.state.value, "docked": self.power.dock.state in (Dock.DOCKED, Dock.FULL),
                      "strain": round(self.power.strain, 3), "orders": asdict(self.power.orders)},
            "sway": {"lean_mrad": [round(1000 * a, 2) for a in lean],
                     "rate_mrad_s": [round(1000 * f.rate, 1) for f in e.filters]},
            "beam": {"azimuth_deg": round(math.degrees(turned.azimuth), 2),
                     "elevation_deg": round(math.degrees(turned.elevation), 2), "settled": turned.settled,
                     "rate_deg_s": round(math.degrees(turned.rate), 1)},
            "picture": {"mode": e.mode.value, "rule": e.rule, "number": e.number, "black": p is None or p.black,
                        "reason": "" if p is None else p.reason,
                        "shares": {k: round(v, 3) for k, v in e.shares().items()},
                        "layers": [] if p is None else [{"surface": x.surface, "viewer": x.viewer, "eye": list(x.eye)}
                                                        for x in p.layers],
                        "steer": e.sharp_part.mode, "sharp": self._sharp(),
                        "viewers": [{"name": v.name, "eye": list(v.eye), "target": list(v.target)}
                                    for v in e.seen_by()],
                        "camera": None if e.film is None else asdict(e.film),
                        "rate": e.clock.rate, "dropped": e.clock.dropped,
                        "compute_ms": round(1000 * spent[len(spent) // 2], 2) if spent else None},
            "calibration": None if self.profile is None else {
                "made": self.profile.made, "miss_mrad": round(self.profile.miss_mrad, 3),
                "matches": self.profile.matches, "simulated": self.profile.simulated},
            "events": [asdict(x) for x in list(self.events)[-40:]],
        }


# Brightest exposure of the design as a share of the Class 2 limit: OD 0.5 filter, 0.8 mm beam (ARCHITECTURE.md 3.2).
# A calculation. Nobody has measured this staff's beam.
EXPOSURE_SHARE = 0.56
