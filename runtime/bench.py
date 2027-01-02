"""The tests a person has to do by hand, with their pass marks, and a record that can be trusted later.

Five stages. Each opens only when every gate of the one before has passed:

    0 bench rig      parts on a table, before any money goes to machined parts (GitHub issue 6)
    1 mechanical     the empty staff
    2 electrical     boards and interlock, laser unplugged until its last steps
    3 first light    the finished head: power at every tilt before anyone stands in front of it
    4 calibration    the staff measures itself, then its first picture

A record made on the simulated staff is marked so and never opens a stage: it proves the program, not the hardware.
"""
from __future__ import annotations

import json
import math
import os
from dataclasses import asdict, dataclass, field, replace
from pathlib import Path

from hardware.electrical import power, ratings
from sim import ringlamp
from sim.eyesafety import RasterBeam

from .calibration_pipeline import seal

STAGES = ("Bench rig", "Mechanical", "Electrical and interlock", "First light", "Calibration and first picture")
BARE, FILTERED = RasterBeam(), RasterBeam(lumens=34.0 * 10 ** -0.5)
DISTANCES = (0.100, 0.125, 0.160, 0.200, 0.400)  # m from the scanning mirror, ARCHITECTURE.md section 3.6
METER_ERROR = 0.10  # a good hand-held meter, plus the aim of its 7 mm opening
CLASS2_MW = 1.0  # the plain Class 2 number. A scanned beam may have a little more close up; nobody needs that here
CLASS1_LONG_MW = 0.39  # Class 1 through a 7 mm opening for more than 10 s of visible light: sim/near_ground.py


def aperture_mw(r: float, beam: RasterBeam = FILTERED) -> float:
    """Average power that a 7 mm opening should catch, by calculation."""
    return 1000 * beam.pupil_power(r)


def aperture_limit_mw(r: float) -> float:
    """Greatest reading that still means Class 2 at this distance, less the meter's error.

    It holds only for the beam the calculation assumes: 0.8 mm wide at the mirror, scanning normally.
    """
    return min(CLASS2_MW, (1 - METER_ERROR) * aperture_mw(r, BARE) / max(BARE.ratios(r).values()))


@dataclass(frozen=True)
class Step:
    id: str
    stage: int
    title: str
    do: str
    kind: str  # confirm: yes or no. number: a reading between least and most. note: written down, always passes
    unit: str = ""
    least: float | None = None
    most: float | None = None
    gate: bool = True  # has to pass before the next stage, and before the money of the next order
    why: str = ""

    def judge(self, value) -> bool:
        if self.kind == "confirm":
            if not isinstance(value, bool):
                raise ValueError("answer yes or no")
            return value
        if self.kind == "note":
            if not str(value).strip():
                raise ValueError("write something down")
            return True
        if isinstance(value, bool) or not isinstance(value, (int, float)) or not math.isfinite(value):
            raise ValueError("a number is needed")
        return (self.least is None or value >= self.least) and (self.most is None or value <= self.most)

    @property
    def mark(self) -> str:
        if self.kind == "confirm":
            return "yes"
        if self.kind == "note":
            return "written down"
        low, high = (None if v is None else f"{v:g}" for v in (self.least, self.most))
        return f"{low} to {high} {self.unit}" if low and high else f"{low} {self.unit} or more" if low else \
            f"{high} {self.unit} or less"


def _steps() -> list[Step]:
    s: list[Step] = []

    def add(*args, **kw):
        s.append(Step(*args, **kw))

    # --- 0: bench rig ------------------------------------------------------------------------------------------
    add("R1", 0, "Room made safe", "Door shut and marked. No mirrors, watches or glossy tools in the beam. A matt "
        "black beam stop behind the target. Goggles on everyone while the filter is out. The projector bolted down.",
        "confirm")
    add("R2", 0, "Meter works", "Zero the power meter with its cap on. Check its date of calibration. Read a laser "
        "pointer of known power.", "confirm")
    for r in DISTANCES:
        mm = round(1000 * r)
        add(f"R3-{mm}", 0, f"Power at {mm} mm, no filter", f"Full white picture, 7 mm opening, {mm} mm from the "
            "scanning mirror. Move the opening about and keep the highest average.", "number", "mW", None,
            round(1.5 * aperture_mw(r, BARE), 2), gate=False, why=f"calculated: {aperture_mw(r, BARE):.2f} mW")
    for r in DISTANCES:
        mm = round(1000 * r)
        add(f"R4-{mm}", 0, f"Power at {mm} mm, with the filter", f"The same with the OD 0.5 filter in place, {mm} mm.",
            "number", "mW", None, round(aperture_limit_mw(r), 2),
            why=f"calculated: {aperture_mw(r):.2f} mW. Above the mark the picture is no longer Class 2 by our sums")
    add("R5", 0, "Filter's strength", "Reading without the filter divided by the reading with it, at 100 mm.", "number",
        "times", 2.8, 3.6, why="OD 0.5 is 3.16")
    add("R6", 0, "Beam at the scanning mirror", "Width of the beam where it leaves the module, along both axes, by "
        "knife edge or camera. Write the narrower one.", "number", "mm", 0.8, 1.5,
        why="narrower beams have a lower limit: at 0.6 mm the margin shrinks from 0.56 to 0.75")
    add("R7", 0, "No light without scanning", "With the photodiode in the beam: pull the video plug, dip the supply to "
        "4 V, shake the module. Does steady light ever appear?", "confirm",
        why="answer yes if it never did. A beam that stands still passes the limit in about a microsecond")
    add("R8", 0, "Time to darkness", "Open the supply switch while the photodiode is on an oscilloscope. From the "
        "switch to the last light.", "number", "ms", None, 6.0, why="2 ms calculated, "
        "with 470 µF assumed inside the projector")
    add("R9", 0, "Comes back by itself?", "Take the supply away and give it back. Write down whether the projector "
        "starts alone, how long it takes, and what it shows meanwhile.", "note")
    add("R10", 0, "Sharp at every distance", "A one-pixel grid at 1.5, 3 and 4.5 m. Can you tell the lines "
        "apart at each?", "confirm")
    add("R11", 0, "Video through the whole cable", "0.9 m of thin HDMI cable. Count dropouts in "
        "an hour.", "number", "dropouts", None, 0)
    add("R12", 0, "Loop from light to dark", "Light a lamp in front of the camera and time until its pixel goes dark "
        "on the wall.", "number", "ms", None, 93, why="77 ms budgeted, plus 20%: past that the masks have to grow")
    add("R13", 0, "Stray light, clean glass", "The EyeTap rig with a clean window: electrons of laser light in the "
        "infrared picture, against the eye's signal.", "number", "% of signal", None, 10, gate=False)
    add("R14", 0, "Stray light, dusty glass", "The same after a week uncovered.", "number", "% of signal", None, 30,
        gate=False)
    add("R15", 0, "Photodiode sees the missing filter", "Reading in the light trap without the filter, divided by the "
        "reading with it.", "number", "times", 2.8, 3.6)
    add("R16", 0, "Wall as a window", "Any projector, a phone on a tripod as the eye. Move the eye 0.5 m, draw again, "
        "photograph again. Do edges stay straight and corners meet within 20 mm?", "confirm")
    add("R17", 0, "Would you want it?", "Look at that picture for ten minutes. Write down what you felt.", "note")
    add("R18", 0, "Carry it for an hour", "A 4.6 kg dummy that balances 0.99 m from the floor. Still happy with it?",
        "confirm", why="before the shaft, the collar and the ferrule are cut")
    add("R19", 0, "Contacts in salt water", "Ferrule and rings in 5 mm of salt water for a minute, with 16.8 V behind "
        "the ideal diode. Current through the water.", "number", "mA", None, 1.0)
    add("R20", 0, "Relay lets go", "Time from the last pulse to both contacts open, on an oscilloscope.", "number",
        "ms",
        None, 30, why=f"{power.PUMP_MS + power.RELAY_OFF_MS:.0f} ms estimated")
    add("R21", 0, "Time to draw a picture", "On the staff's computer, or a Raspberry Pi 5, which has the same chip: "
        "`python3 -m runtime picture --by es --detail 2 --time 500`. The time for 99% of the pictures. "
        "It has to name V3D, not llvmpipe.", "number", "ms", None, 8,
        why="counted: about 5 ms, if 30% of the chip's peak can be used. A picture is due every 16.7 ms")
    # --- 1: mechanical --------------------------------------------------------------------------------------------
    add("M1", 1, "Parts match the drawings", "Every machined part against its drawing. Write down what is out of "
        "tolerance.", "confirm")
    add("M2", 1, "Metal is insulated from carbon", "Resistance between shaft and each collar, dry.", "number", "MΩ", 10,
        why="bare contact would corrode the aluminium")
    add("M3", 1, "Runs true", "Sideways movement at the edge of the mirror's yoke while it turns from stop to stop, "
        "by dial gauge.", "number", "mm", None, 0.3)
    add("M4", 1, "Mirror turns freely", "From stop to stop by hand, 350°, wires in place. No snag, and "
        "2 mm of air at every fin?", "confirm")
    add("M5", 1, "Mass", "The whole staff on a scale, with the parts that are not fitted yet laid beside it.", "number",
        "kg", None, 4.7, why="calculated: 4.60 kg")
    add("M6", 1, "Balance", "Height of the point where it balances on an edge.", "number", "m", 0.94, 1.04,
        why="calculated: 0.99 m")
    add("M7", 1, "Dock holds it", "Pull at 1.5 m with a spring scale until it lifts. The least of eight directions.",
        "number", "N", 9)
    add("M8", 1, "Bump and drop", "Tip it 10 cm against a door frame, five times. Is everything still tight?",
        "confirm")
    add("M9", 1, "Tilt encoder set up", "**Before the yoke is closed.** The module wired to a Raspberry Pi: "
        "`python3 -m runtime tilt-encoder /dev/spidev0.0`. With its magnet on the shaft and the mirror held in the "
        "middle of its travel: the same with `--zero`. Power off and on. Does `--check` say it is ready?", "confirm",
        why="it leaves its factory with one pulse a turn, and the staff has no wires to change that")
    # --- 2: electrical ----------------------------------------------------------------------------------------------
    add("E1", 2, "Schematics reviewed", "Someone who designs boards has been through the schematics, and their points "
        "are closed.", "confirm")
    add("E2", 2, "Nothing shorted", "Battery out. Resistance from each supply to ground, lowest of them.", "number",
        "Ω",
        100)
    add("E3", 2, "Key contacts as drawn", "Meter on each pole in off, run and arm. As in the wiring table?", "confirm")
    add("E4", 2, "Controller's solder bridges", "SB8, SB11 and SB14 closed; SB1, SB2, SB3 and SB12 open. Checked with "
        "a meter?", "confirm")
    add("E5", 2, "Rails", "Bench supply at 14.4 V, 0.5 A limit, laser unplugged. The 5 V rail that is furthest off.",
        "number", "V", 4.85, 5.15)
    add("E6", 2, "Projector's line is dead", "Key on run. Voltage at the projector's supply plug.", "number", "V",
        None, 0.05)
    add("E7", 2, "Interlock: stop button", "A 27 Ω, 10 W resistor in place of the projector. Armed, then stop pressed. "
        "Time to under 5.6 V at the plug.", "number", "ms", None, 5)
    add("E8", 2, "Interlock: relay alone", "The same with the solid-state switch bridged for the test. Take the bridge "
        "out again.", "number", "ms", None, 35)
    add("E9", 2, "Interlock: every fault", "Each row of the firmware's fault table that a hand can bring about. All of "
        "them latched?", "confirm")
    add("E10", 2, "Interlock: wired gate", "Try to arm with the cover off, then with the stop button in. Both proofs "
        "on the screen?", "confirm")
    add("E11", 2, "Interlock: controller held in reset", "Computer unplugged. Armed, then hold the reset button. Does "
        "everything go dead, not only the laser line?", "confirm", why="the key only starts the supply. The controller "
        "holds it")
    add("E12", 2, "Heartbeat under load", "The heartbeat program answers the board. The computer at full load for an "
        "hour, laser line on the resistor. Heartbeat faults.", "number", "faults", None, 0, why="Linux may be too slow "
        "for 15 ms. If so, change the design, not the limit")
    add("E13", 2, "Battery's own protection", "Discharge through a load until the protection board cuts off. Voltage "
        "at that moment.", "number", "V", 9.6, 10.8)
    add("E14", 2, "Charge once, watched", "A full charge on the dock with a thermometer on the pack. Hottest place.",
        "number", "°C", None, 40)
    add("E15", 2, "Hot battery is refused", "Warm the thermostat past 45 °C. Do the dock's pins go dead?", "confirm")
    add("E16", 2, "Clamp holds a spike", "Computer unplugged. Short its supply plug once, which opens fuse F1. Highest "
        "voltage on the battery line, by oscilloscope.", "number", "V", None, 25, why="calculated: "
        f"{ratings.LINES['battery'].volts:.0f} V or less. The switch that turns the laser off sits on this line")
    add("E17", 2, "Watched all round", "Laser line on the resistor, armed. A hand at 0.5 m before each of the eight "
        "distance sensors in turn, then a dark coat. Dark every time?", "confirm")
    add("E18", 2, "A missing sensor counts as somebody", "Armed as before. Pull the plug of one distance sensor. Dark "
        "within a second, and back when it is plugged in?", "confirm")
    lamp = 1000 * ringlamp.irradiance(ringlamp.NEAREST, 0.05) * 0.25 * math.pi * 0.007 ** 2
    limit = 1000 * ringlamp.LONG * 0.25 * math.pi * 0.007 ** 2
    add("E19", 2, "Infrared lamps", "Meter set to 850 nm, 7 mm opening, 100 mm in front of each lamp at full current. "
        "Highest reading.", "number", "mW", None, round(limit - 0.05, 1),
        why=f"calculated: {lamp:.2f} mW. Nobody blinks at light they cannot see")
    add("E20", 2, "Interlock: last resort", "Computer unplugged, resistor in place, key on run. Bridge both relay "
        "contacts, then the solid-state switch. From the second bridge to dead rails, by oscilloscope. Do they "
        "stay dead? Take both bridges out again.", "number", "ms", None, 300,
        why=f"calculated: {power.last_resort_ms():.0f} ms or less. With both switches broken this is all that is left")
    add("E21", 2, "Relay coil's kick", "Oscilloscope on COIL_P. Armed, then stop pressed, ten times. Lowest voltage.",
        "number", "V", -20, None, why=f"calculated: {-ratings.coil_kick_ma() * ratings.PIN_OHM / 1000:.0f} V. Without "
        "its clamp the coil strains the contacts and the controller's pin")
    add("E22", 2, "Only the key wakes it", "Key off. A USB cable from a laptop into the controller for a "
        "minute. Is every other rail dead all the time?", "confirm", why="the chip has to tell a power cut "
        "from a mere reset, by a register that was typed from the manual")
    add("E23", 2, "Steering: angle sensors", "`python3 -m runtime steer`, first pan, then tilt, moving to and fro "
        "for ten minutes each. Bad readings, both together.", "number", "readings", None, 12, why="one in a "
        "million does no harm. The pan sensor is read on three wires, which its maker does not show")
    add("E24", 2, "Steering: a move", "The slowest of ten moves of 10° on each axis, with the mirror fitted, until it "
        "stands.", "number", "s", None, 1.5, why="simulated: 0.3 to 1.1 s. No figure of these motors has been measured")
    add("E25", 2, "Steering: lets go", "Hold the mirror while it moves, five times on each axis. Then pull the "
        "sensor's plug, and the serial plug. Does the motor give up within a second every time, and stay off?",
        "confirm")
    add("E26", 2, "Motion sensor: which way is up", "`python3 -m runtime watch-board PORT`. Wait ten seconds. Then "
        "lean the staff by 10° to the front, back, left and right, with a phone's level on the shaft. Largest error.",
        "number", "degrees",
        None, 1.5, why="the sensor's axes and the board's place in the sled are known from drawings only")
    add("E27", 2, "Motion sensor: an hour of life", "`watch-board PORT --log day.csv` while the staff is set down, "
        "nudged, turned, leaned on and carried, never beyond 10°. Then `python3 -m runtime lean-watch --log day.csv`. "
        "Would the light have stayed on all the time?", "confirm", why="the motions behind the limits are "
        "calculated")
    # --- 3: first light -----------------------------------------------------------------------------------------------
    add("L1", 3, "Everything above, today", "Stop button, cover and key tried again with the projector "
        "still unplugged.", "confirm")
    add("L2", 3, "Alone and with goggles", "Head aimed at the beam stop. Nobody else in the room. Goggles on.",
        "confirm")
    near = round(min(aperture_limit_mw(r) for r in DISTANCES[:3]), 2)
    for tilt in (-42, -22, -2, 18, 38):
        add(f"L3{tilt:+d}", 3, f"Power through the finished head, tilt {tilt:+d}°", "7 mm opening as near as a face "
            "can get, but 100 mm or more from the scanning mirror along the light's path.", "number", "mW", None, near,
            why="Class 2 gate. If one reading fails, nobody uses the staff")
    add("L4", 3, "Moving mirror", "The same opening while the head turns at its fastest.", "number", "mW", None, near,
        why="a mirror that turns with the scan makes the light denser")
    add("L5", 3, "Photodiodes see the scan", "Counts on the telemetry screen for both diodes, the lower one. Again "
        "with a hat on a stand before the left edge of the picture: the strip then moves to the right one.", "number",
        "per 17 ms", 300, 1600)
    add("L6", 3, "Cover off, light off", "Lift the cover while it projects.", "confirm")
    add("L7", 3, "Fall", "Tip the staff over into your hand. Dark before 20°? First with the "
        "resistor in place: `watch-board --log`, then "
        "`lean-watch --falls --log`.", "confirm")
    add("L8", 3, "Floor mirror: the light at the foot", "Only with a floor mirror. The staff in its dock, a white "
        "picture on the floor at its foot. The 7 mm opening looks up into the light, 30 cm above the floor and then "
        "80 cm, where it is strongest. The higher reading.", "number", "mW", None,
        round(CLASS1_LONG_MW * (1 - METER_ERROR), 2), gate=False,
        why="Class 1 for a child or a cat that looks up into it (#101). Calculated: 10% and 15% of the limit")
    add("L9", 3, "Floor mirror: somebody at the foot", "Only with a floor mirror. A dark bag as big as a cat, then a "
        "child's jumper on a box 40 cm high, at ten places round the staff within 60 cm, in daylight. Dark at every "
        "one, and lit again when it is taken away?", "confirm", gate=False,
        why="the seven sensors of the floor watch (#101). How much of a zone a dark coat has to fill is a guess")
    # --- 4: calibration --------------------------------------------------------------------------------------------
    add("C1", 4, "Self-test", "python3 -m runtime selftest. Everything ok?", "confirm")
    add("C2", 4, "Calibration", "python3 -m runtime calibrate. How far the rays miss each other.", "number", "mrad",
        None,
        1.5)
    add("C3", 4, "Marks on the wall", "Project a cross onto a taped cross at 3 m, at eight places. Largest miss.",
        "number",
        "mm", None, 10)
    add("C4", 4, "Dummy head", "A ball on a stick, 0.24 m across, walked through the picture at 1.4 m/s. Times any "
        "light touched it in twenty passes.", "number", "times", None, 0)
    add("C5", 4, "First picture", "A window on the wall, for one person. Does it hold still when the staff is nudged?",
        "confirm")
    return s


PROTOCOL: tuple[Step, ...] = tuple(_steps())
BY_ID = {s.id: s for s in PROTOCOL}


@dataclass(frozen=True)
class Record:
    step: str
    value: bool | float | str
    passed: bool
    operator: str
    at: float  # seconds since 1970
    note: str = ""
    simulated: bool = False


@dataclass
class Session:
    """The results so far. Kept in one file with a check sum; every change is written at once."""

    staff_id: str = "gen1-001"
    simulated: bool = False
    path: Path | None = None
    records: list[Record] = field(default_factory=list)  # all of them, also the ones repeated later

    def latest(self) -> dict[str, Record]:
        return {r.step: r for r in self.records}

    def open_stage(self) -> int:
        """The first stage with a gate that has not passed on real hardware."""
        done = self.latest()
        for step in PROTOCOL:
            r = done.get(step.id)
            if step.gate and (r is None or not r.passed or r.simulated != self.simulated):
                return step.stage
        return len(STAGES)

    def released(self, stage: int) -> bool:
        """May the work, and the money, of the stage after this one go ahead?"""
        return not self.simulated and self.open_stage() > stage

    def next_step(self) -> Step | None:
        done = self.latest()
        return next((s for s in PROTOCOL if s.id not in done or (s.gate and not done[s.id].passed)), None)

    def record(self, step_id: str, value, operator: str, at: float, note: str = "") -> Record:
        step = BY_ID.get(step_id)
        if step is None:
            raise KeyError(f"no step {step_id!r}")
        if step.stage > self.open_stage():
            raise PermissionError(f"{STAGES[self.open_stage()]!r} has to pass before {STAGES[step.stage]!r}")
        if not operator.strip():
            raise ValueError("who did the test?")
        r = Record(step_id, value, step.judge(value), operator.strip()[:80], at, note.strip()[:500], self.simulated)
        self.records.append(r)
        if self.path:
            self.save(self.path)
        return r

    def summary(self) -> dict:
        done, out = self.latest(), []
        for n, name in enumerate(STAGES):
            steps = [s for s in PROTOCOL if s.stage == n]
            gates = [s for s in steps if s.gate]
            out.append({"stage": n, "name": name, "steps": len(steps), "gates": len(gates),
                        "passed": sum(s.id in done and done[s.id].passed for s in gates),
                        "failed": [s.id for s in steps if s.id in done and not done[s.id].passed],
                        "open": n <= self.open_stage(), "released": self.released(n)})
        following = self.next_step()
        return {"staff": self.staff_id, "simulated": self.simulated, "stages": out,
                "next": following.id if following else None}

    def to_dict(self) -> dict:
        d = {"version": 1, "staff_id": self.staff_id, "simulated": self.simulated,
             "records": [asdict(r) for r in self.records]}
        d["seal"] = seal(d)
        return d

    def save(self, path: Path) -> None:
        path = Path(path)
        path.parent.mkdir(parents=True, exist_ok=True)
        fresh = path.with_suffix(".new")
        fresh.write_text(json.dumps(self.to_dict(), indent=1))
        os.replace(fresh, path)

    @staticmethod
    def load(path: Path) -> Session:
        d = json.loads(Path(path).read_text())
        if d.get("seal") != seal(d):
            raise ValueError(f"{path} was changed by hand or is damaged")
        records = [Record(**r) for r in d["records"]]
        records = [replace(r, passed=BY_ID[r.step].judge(r.value))  # pass marks may have become stricter since
                   for r in records if r.step in BY_ID]
        return Session(d["staff_id"], d["simulated"], Path(path), records)


def stage_table(stage: int, session: Session | None = None) -> str:
    """One stage's tests, with the results if there are any."""
    done = session.latest() if session else {}
    lines = ["| Step | Test | How | Pass mark | Gate |" + (" Result |" if session else ""),
             "|---|---|---|---|---|" + ("---|" if session else "")]
    for s in PROTOCOL:
        if s.stage == stage:
            how = s.do + (f" *{s.why[0].upper() + s.why[1:]}.*" if s.why else "")
            row = f"| {s.id} | {s.title} | {how} | {s.mark} | {'yes' if s.gate else 'no'} |"
            if session:
                r = done.get(s.id)
                row += " |" if r is None else f" {'pass' if r.passed else 'FAIL'}: {r.value}" \
                                              f"{' (simulated)' if r.simulated else ''} |"
            lines.append(row)
    return "\n".join(lines)


def markdown(session: Session | None = None) -> str:
    """The whole protocol as a page."""
    return "\n\n".join(f"### Stage {n}: {name}\n\n{stage_table(n, session)}"
                       for n, name in enumerate(STAGES)) + "\n"
