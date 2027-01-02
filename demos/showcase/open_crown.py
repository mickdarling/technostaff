"""Film 4: the staff is nudged and stays lit, it is knocked over and goes dark, and so does a mirror that runs away.

What runs is the whole staff of ``runtime``: its engine and its shaders make the picture, and the C programs of the
interlock board and of both motor drivers run beside them. The board feels the motions of ``sim/knocks.py`` through its
own motion sensor and decides alone when the light goes. The runaway mirror is ``runtime/mirror_watch.py``: the same
interlock program with its guard for a steered mirror switched on. The staff's parts come from the CAD in ``cad/``.
"""
from __future__ import annotations

import math
import tempfile
from collections import deque
from dataclasses import dataclass
from pathlib import Path
from typing import Any

from mapping.lens import Beam, View
from runtime import mirror_watch
from runtime.mirror_watch import GONE
from runtime.mock import MockStaff, standing
from runtime.picture.card import CardPainter
from runtime.picture.screen import Screen
from runtime.projection_engine import RoomMap
from runtime.system import Runtime
from sim import knocks
from sim.balance import DOCK_FLOOR, DOCK_RIM
from sim.knocks import MOTIONS, Felt, Motion
from sim.open_crown import GEN1
from sim.staff import Optics, aim, tilted
from sim.vec import Mat, Rigid, Vec, add, matmul, rot_z, scale, sub, transpose
from sim.versions import label

from .living_room import MAIN, SIDE
from .page import BAR, BLUE, GREEN, GRID, ORANGE, QUIET, RED, TEXT, Graph, Page, np
from .reel import Reel
from .stage import ALUMINIUM, GREY_NYLON, MIRROR, NYLON, STEEL, Lamp, Room, Solid, Stage, camera, triangles
from .stage import RED as RED_CAP

NAME = "demo_open_crown_safety"
TITLE = "Knock it over, and it is dark"
RUNS = "runtime.system.Runtime   |   firmware/interlock_mcu   |   firmware/motor_drive"
BRIGHT = 1 / 3.0  # one over the lux that come out nearly white: a dark room, as this projector needs
EDGES = 5.0  # lux of a film lamp that only the staff sees
SEED = 50  # of the mirror's looks: one that runs along the wall and not into the ceiling
EYE = (-1.55, -0.95, 1.62)  # m from the staff's foot: whoever looks on is also the one the window is drawn for
LIMIT = 12.0  # degrees, lean_cos2_ppm in firmware/interlock_mcu/interlock_fsm.h
SLOWER = 400.0  # how many times slower the mirror is shown

LOOKS = {"crown_cable_fin": STEEL, "tilt_motor": STEEL, "pan_motor": STEEL, "camera_ring": GREY_NYLON,
         "ferrule": ALUMINIUM, "shaft_tube": ALUMINIUM, "trunnion_pin": STEEL, "stop_button": RED_CAP,
         "key_switch": STEEL, "crown_mirror": MIRROR, "switch_saddles": ALUMINIUM}
STILL = ("shaft_tube", "camera_ring", "ring_cameras", "tof_boards", "ferrule", "tip_ring", "stop_button", "key_switch",
         "switch_saddles", "projector", "pan_motor", "filter_glass", "crown_neck", "crown_posts", "crown_fins",
         "crown_cable_fin", "crown_films", "crown_hub", "crown_deck", "crown_lid", "deck_cameras",
         "beam_camera")
TURN = ("crown_yoke", "trunnion_pin", "trunnion_bearing", "tilt_motor")  # with the mirror's azimuth
TIP = ("crown_tray", "crown_mirror")  # and these also with its tilt
STAND = ("dock_base", "dock_socket", "dock_mat")
FEW = ("shaft_tube", "crown_fins", "crown_mirror", "dock_base")  # for a quick film


def motion(name: str) -> Motion:
    return next(m for m in MOTIONS if m.name == name)


class Shoves:
    """What happens to the staff, one thing after another. It tells the simulation how the staff leans (it goes over to
    the right, seen from behind), and the board's sensor what it feels."""

    def __init__(self) -> None:
        self.list: list[tuple[float, Motion]] = []

    def at(self, t: float) -> Felt:
        for begins, m in reversed(self.list):
            if t >= begins:
                return m.at(t - begins)
        return knocks.felt(0.0)

    def lean(self, t: float) -> tuple[float, float]:
        return self.at(t).lean, 0.0

    def rate(self, t: float) -> tuple[float, float]:
        return self.at(t).turning[1], 0.0


class Docked(MockStaff):
    """The staff in its dock. Nudged, it rocks about its foot. Knocked over, it takes the dock along, over the rim."""

    def lean(self, t: float) -> tuple[float, float]:
        assert self.sway is not None
        return self.sway.lean(t)

    def pose(self, t: float) -> Rigid:
        lean = self.lean(t)
        turned = tilted(Rigid(), (*lean, 0.0))
        rim = (0.0, -DOCK_RIM, -DOCK_FLOOR)
        return Rigid(turned.R, sub(rim, turned.dir(rim))) if self.over(t) else turned

    def over(self, t: float) -> bool:
        assert isinstance(self.sway, Shoves)
        return bool(self.sway.list) and self.sway.list[-1][1].dark and t >= self.sway.list[-1][0]


@dataclass
class Up:
    """A picture that was sent, and when."""

    sent: float
    picture: Any  # None is black
    order: Any


class Crown:
    """The staff's parts as triangles, from the CAD, and where each of them is."""

    def __init__(self, parts: tuple[str, ...]):
        from cad import studio
        from cad.assembly import CROWN_MOVED, dims

        self.high = dims()["tilt_z"] / 1000
        self.solids: dict[str, Solid] = {}
        with tempfile.TemporaryDirectory() as folder:
            for name in parts:
                path = Path(folder) / f"{name}.stl"
                studio._write((path, name, None, "crown" if name in CROWN_MOVED else "", None))
                if path.exists():
                    self.solids[name] = Solid(triangles(path), LOOKS.get(name, NYLON))

    def put(self, staff: Rigid, dock: Rigid, azimuth: float, elevation: float) -> list[Solid]:
        """``elevation`` is the light's. The mirror tips by half of it."""
        round_ = Rigid(rot_z(azimuth))
        c, s = math.cos(0.5 * elevation), math.sin(0.5 * elevation)
        tip = Rigid(((c, 0.0, -s), (0.0, 1.0, 0.0), (s, 0.0, c)), (s * self.high, 0.0, self.high - c * self.high))
        for name, solid in self.solids.items():
            place = dock if name in STAND else staff
            if name in TURN + TIP:
                place = after(place, round_)
            if name in TIP:
                place = after(place, tip)
            solid.turn, solid.shift = columns(place.R), place.t
        return list(self.solids.values())


def after(a: Rigid, b: Rigid) -> Rigid:
    """First ``b``, then ``a``."""
    return Rigid(matmul(a.R, b.R), a.point(b.t))


def columns(m: Mat) -> tuple[Vec, Vec, Vec]:
    return transpose(m)


def beam_of(optics: Optics, place: Rigid) -> tuple[Beam, tuple[Vec, Vec]]:
    """The light as it leaves the crown: from the scanner's image in the mirror. And the mirror, before which it is."""
    p = optics.proj
    r, d, f = (place.dir(a) for a in optics.v_axes)
    x, y = scale(r, 1.0 / p.fx), scale(d, 1.0 / p.fy)
    middle = sub(f, add(scale(x, 0.5 * p.width), scale(y, 0.5 * p.height)))
    return (Beam(p.width, p.height, place.point(optics.v_origin), transpose((x, y, middle))),
            (place.point(optics.mirror_point), place.dir(optics.normal)))


class OpenCrown:
    def __init__(self, reel: Reel):
        self.reel, self.size = reel, reel.size
        self.quick = reel.size.haste > 1.0
        self.page = Page(self.size.width, label(reel.path.name) or "")
        self.main, self.close = (Stage(*self.page.room_for(w, h), self.size.fine) for w, h in (
            MAIN[2:], (SIDE[1], SIDE[1] * 9 / 16)))
        self.crown = Crown(FEW if self.quick else STILL + TURN + TIP + STAND)
        self.shoves = Shoves()
        s = self.staff = Docked(design=GEN1.params, steering="program", people=[standing("onlooker", *EYE[:2], EYE[2])],
                                sway=self.shoves, stride=64)  # type: ignore[arg-type]
        s.board.moved = lambda ms: self.shoves.at(ms / 1000)
        lx, ly, lz = s.scene.shell.size
        bx, by = s.base_xy
        self.room = Room((-bx, -by, -DOCK_FLOOR), (lx - bx, ly - by, lz), (0.66, 0.65, 0.62), lamp=0.45)
        self.painter = CardPainter()
        self.up: deque[Up] = deque(maxlen=12)
        self.filming = False
        self.screen = Screen(self.painter, self.onward, s.now)
        self.hand_on = s.devices.projector.show
        s.devices.projector = self.screen
        self.run = Runtime(s.devices, room=RoomMap.box(s.base_xy, s.scene.shell.size), cols=16, rows=9,
                           nominal=s.nominal)
        self.numbers: dict[str, float] = {}
        self.base = 0.0, 0.0  # where the light points when nothing goes wrong
        self.gone = self.cut = math.inf  # s from the beginning of a shove to no light, and to no supply for a laser
        self.why = ""  # the computer's own reason for the dark
        self.last_picture: Any = None

    # --- the staff at work ------------------------------------------------------------------------------------------
    def onward(self, picture: Any) -> None:
        """What the engine's screen lets through goes to the made-up projector, and the film keeps a copy."""
        self.hand_on(picture)
        if self.filming:
            shown = None
            if not picture.black:
                four = np.frombuffer(self.painter.read("last"), np.uint8)
                shown = four.reshape(self.painter.height, self.painter.width, 4)[:, :, :3].copy()
            self.up.append(Up(self.staff.now(), shown, picture))

    def begin(self) -> None:
        """Key to run, key to arm, and look at the wall in front."""
        s, r = self.staff, self.run
        s.board.key = "run"
        r.run_for(1.0)
        s.board.key = "arm"
        wall = (s.scene.shell.size[0] - s.base_xy[0], 0.0, 1.45)
        if not r.run_until(lambda: r.lit and r.devices.gimbal.read().settled, 15.0):
            raise RuntimeError(f"the staff stays dark: {r.why_dark()}")
        r.look_at(wall)
        r.run_until(lambda: r.devices.gimbal.read().settled, 3.0)
        r.run_for(0.3)
        self.filming = True
        r.run_for(0.1)
        self.base = s.az, s.el

    def lamps(self) -> list[Lamp]:
        """The light that is really in the room now, if any."""
        s, t = self.staff, self.staff.now()
        if not s.board.light:
            return []
        up = next((u for u in reversed(self.up) if t - u.sent >= s.board.projector.lag_ms / 1000), None)
        if up is None or up.picture is None:
            return []
        beam, glass = beam_of(s.truth.at(s.true_pose()), s.pose(t))
        self.last_picture = up.picture
        return [Lamp(beam, s.truth.proj.output_lumens, up.picture, glass)]

    # --- the scenes -------------------------------------------------------------------------------------------------
    def pushed(self) -> None:
        """Three shoves. Time runs as fast as it is, and ten times slower where the light goes."""
        s, size = self.staff, self.size
        little, hard, over = (motion(n) for n in ("is nudged a little", "is nudged hard", "goes over with its dock"))
        scenes = (("1  Somebody bumps into it: 1° to each side", little, ((-0.4, 1.0), (1.9, 1.0))),
                  ("2  Harder: 3°", hard, ((-0.2, 1.0), (2.2, 1.0))),
                  ("3  Somebody knocks it over", over,
                   ((-0.4, 2.0), (0.0, 10.0), (0.26, 4.0), (0.55, 1.5), (1.45, 1.0))))
        graph = self.lean_graph()
        for n, (words, what, times) in enumerate(scenes):
            self.until(s.now() + (0.5 if self.quick else 2.5), [], 0.0)  # until it stands still again
            begins, self.gone, self.cut, self.why = s.now() - times[0][0], math.inf, math.inf, ""
            self.shoves.list.append((begins, what))
            graph.times = times[0][0], times[-1][0]
            track: list[tuple[float, float, float]] = []
            for (a, slower), (b, _) in zip(times, times[1:]):
                count = max(1, round((b - a) * slower * size.rate / size.haste))
                for k in range(count):
                    t = begins + a + (b - a) * k / count
                    self.until(t, track, begins)
                    self.show(words, slower, track, graph, n)
                    self.reel.add(self.page)
                    if n < 2 and k == round(0.45 * count) or n == 2 and a == 0.0 and k == round(0.55 * count):
                        self.reel.still(self.page, ("nudged", "nudged_hard", "falling")[n])
                if n == 2 and a == 0.26:
                    self.reel.still(self.page, "dark")
            if what.dark:
                self.numbers |= {"dark_lean": math.degrees(what.at(self.gone).lean), "dark_ms": 1e3 * self.gone,
                                 "cut_lean": math.degrees(what.at(self.cut).lean), "cut_ms": 1e3 * self.cut}
            else:
                self.numbers[f"lean_{n + 1}"] = max(math.degrees(abs(true)) for _, true, _ in track)
                self.numbers[f"felt_{n + 1}"] = max(abs(f) for _, _, f in track)
                self.numbers[f"stayed_{n + 1}"] = float(self.gone == math.inf)

    def until(self, t: float, track: list[tuple[float, float, float]], begins: float) -> None:
        """Lets the staff run until ``t``, a millisecond at a time, and writes down how it leans and when light ends."""
        s = self.staff
        while s.now() < t - 5e-4:
            self.run.step()
            s.devices.wait(0.001)
            felt = self.shoves.at(s.now())
            track.append((s.now() - begins, felt.lean, math.degrees(math.atan2(-felt.force[0], felt.force[2]))))
            if self.gone == math.inf and not s.board.light:
                last = self.run.engine.last
                self.gone, self.why = s.now() - begins, last.reason if last else ""
            out = s.board.program.out
            if self.cut == math.inf and not (out.solid and out.pump):
                self.cut = s.now() - begins + GONE

    def lean_graph(self) -> Graph:
        return Graph(SIDE[0] + 66, BAR + 480, SIDE[1] - 66, 236, (0.0, 1.0), (-32.0, 32.0), "Lean, degrees",
                     ((-30.0, "-30°"), (-LIMIT, "-12°"), (0.0, "0"), (LIMIT, "12°"), (30.0, "30°")))

    def views(self, head: Vec) -> tuple[View, View]:
        """Through the onlooker's eyes, and close to the crown, which the second camera follows."""
        far = camera(self.main.width, self.main.height, EYE, (1.45, -0.20, 1.27), 64.0)
        near = camera(self.close.width, self.close.height, add(head, (-0.52, -0.42, 0.17)),
                      add(head, (0.02, 0.0, -0.01)), 42.0)
        return far, near

    def show(self, words: str, slower: float, track: list[tuple[float, float, float]], graph: Graph, n: int) -> None:
        page, s, t = self.page, self.staff, self.staff.now()
        place = s.pose(t)
        dock = place if s.over(t) else Rigid()
        solids = self.crown.put(place, dock, s.az, s.el)
        lamps = self.lamps()
        self.photographs(words, slower, solids, lamps, place.point((0.0, 0.0, self.crown.high)))
        x = SIDE[0]
        since, lean, felt = track[-1] if track else (0.0, 0.0, 0.0)
        graph.draw(page)
        graph.line(page, [(a, c) for a, _, c in track], ORANGE, 3)
        graph.line(page, [(a, math.degrees(b)) for a, b, _ in track], BLUE, 5)
        for when, what, colour, up in ((self.gone, "dark", ORANGE, 38), (self.cut, "laser cut", RED, 10)):
            if when <= since:
                where = graph.spot(when, 0.0)[0]
                page.path([(where, graph.y), (where, graph.y + graph.h)], colour, 3)
                page.write(what, where + 8, graph.y + graph.h - up, 22, colour, 500)
        graph.now(page, since)
        y = graph.y + graph.h
        page.box(x, y + 30, 22, 6, BLUE)
        page.write("how far it really leans", x + 34, y + 40, 22, TEXT)
        page.box(x, y + 62, 22, 6, ORANGE)
        page.write("what a spirit level in it would say", x + 34, y + 72, 22, TEXT)
        y = MAIN[1] + MAIN[3] + 70
        status = s.board.program
        page.figure(f"{math.degrees(lean):.0f}°", "it leans now", 40, y)
        page.figure("on" if lamps else "off", "the laser", 270, y, GREEN if lamps else RED)
        page.figure(status.state if status.fault == "NONE" else status.fault, "says the interlock board", 480, y,
                    TEXT if status.fault == "NONE" else RED)
        if self.cut <= since:
            page.figure(f"{math.degrees(motion('goes over with its dock').at(self.cut).lean):.0f}°",
                        "it leaned when the laser was cut", 860, y, GREEN)
        page.write("A shaken spirit level cannot tell a bump from a fall. The board's gyroscope can." if n < 2 else
                   "The computer makes the picture black. A small board of its own cuts the laser's supply, whatever "
                   "the computer does.",
                   40, y + 92, 25, QUIET)

    def photographs(self, words: str, slower: float, solids: list[Solid], lamps: list[Lamp], head: Vec) -> None:
        page = self.page
        far, near = self.views(head)
        page.clear()
        page.titles(TITLE, RUNS)
        wall = (self.room.high[0], 0.0, 1.45)
        room = Room(self.room.low, self.room.high, self.room.paint, self.room.lamp, 0.03)
        page.put(self.main.photograph(far, room, lamps, (), solids, exposure=BRIGHT, screen=wall, edges=EDGES),
                 *MAIN)
        page.label(words + (f". {slower:.0f} times slower" if slower > 1.0 else ""), MAIN[0] + 18, MAIN[1] + 18)
        x, w = SIDE
        page.write("The crown", x, BAR + 34, 26, TEXT, 500)
        page.put(self.close.photograph(near, room, lamps, (), solids, exposure=BRIGHT, screen=wall, edges=EDGES), x,
                 BAR + 50, w, w * 9 / 16)

    # --- a mirror runs away -----------------------------------------------------------------------------------------
    def runaway(self) -> None:
        """``mirror_watch`` breaks the drive of a steered mirror. At its own speed, then so slowly that one sees it."""
        size = self.size
        bench = mirror_watch.Bench(SEED).lit()
        bench.tick(400)
        assert bench.plan is not None
        begins = bench.now
        bench.tick(1800)
        since = bench.now + 0.0004
        bench.since, bench.way = since, mirror_watch.WAYS["runs away"](bench.plan, since, bench.rng)
        out: list[tuple[float, float]] = []  # ms after it broke, and degrees outside what the picture was made for
        off = math.inf
        for _ in range(60):
            for k in range(10):
                t = bench.now + 1e-4 * k
                out.append((1e3 * (t - since), math.degrees(bench.outside(t))))
            if not (bench.board.program.out.solid and bench.board.program.out.pump) and off == math.inf:
                off = bench.now + GONE
            bench.tick()
        fault = bench.board.program.fault
        picture = self.last_picture
        graph = Graph(SIDE[0] + 66, BAR + 480, SIDE[1] - 66, 236, (-1.0, 1e3 * (off - since) + 3.0), (-4.0, 4.0),
                      "The glass, degrees outside its window", ((-2.5, "-2.5°"), (0.0, "0"), (2.5, "2.5°")))
        out = [(a, b) for a, b in out if a <= graph.times[1] and b > -90.0]
        left = next((a for a, b in out if b > 0.0), math.inf)
        beyond = max(b for a, b in out if a <= 1e3 * (off - since))
        self.numbers |= {"mirror_ms": 1e3 * (off - since), "mirror_beyond": beyond,
                         "mirror_left_ms": 1e3 * (off - since) - left}
        slow = (graph.times[1] - graph.times[0]) / 1e3 * SLOWER
        for seconds, slower in ((1.8, 1.0), (slow, SLOWER)):
            count = max(1, round(seconds * size.rate / size.haste))
            for k in range(count):
                start = begins if slower == 1.0 else since + 1e-3 * graph.times[0]
                t = start + k / count * seconds / slower
                a, b = bench.truth(t)
                self.one_mirror(a, 2.0 * b, picture if t < off else None, slower, t - since, off - since, graph, out,
                                fault)
                self.reel.add(self.page)
                if slower > 1.0 and k == round(0.55 * count):
                    self.reel.still(self.page, "mirror_runs_away")
        for _ in range(round(1.2 * size.rate / size.haste)):
            self.reel.add(self.page)

    def one_mirror(self, azimuth: float, elevation: float, picture: Any, slower: float, since: float, off: float,
                   graph: Graph, out: list[tuple[float, float]], fault: str) -> None:
        page, s = self.page, self.staff
        base = self.base
        az, el = base[0] + azimuth, base[1] + elevation
        solids = self.crown.put(Rigid(), Rigid(), az, el)
        beam, glass = beam_of(s.truth.at(aim(az, el)), Rigid())
        lamps = [Lamp(beam, s.truth.proj.output_lumens, picture, glass)] if picture is not None else []
        words = "4  A mirror that jumps about as eyes do" if slower == 1.0 else "4  Its motor runs away"
        self.photographs(words, slower, solids, lamps, (0.0, 0.0, self.crown.high))
        x, y = SIDE[0], graph.y + graph.h
        if slower > 1.0:
            graph.draw(page)
            ms = 1e3 * since
            graph.line(page, [(a, b) for a, b in out if a <= ms], BLUE, 5)
            for when, what, colour in ((0.0, "breaks", ORANGE), (1e3 * off, "light gone", RED)):
                if ms >= when:
                    where = graph.spot(when, 0.0)[0]
                    page.path([(where, graph.y), (where, graph.y + graph.h)], colour, 3)
                    page.write(what, where + 8, graph.y + graph.h - 10, 22, colour, 500)
            graph.now(page, ms)
            page.write("Outside 0, an eye might be lit. Up to 2.5° beyond", x, y + 40, 22, QUIET)
            page.write("are kept free, so nobody is.", x, y + 70, 22, QUIET)
        else:
            page.lines("The guard of a steered mirror. The computer tells the board where the glass may be. Two "
                       "sensors on the glass tell it where it is.", x, BAR + 470, SIDE[1], 25, QUIET)
        y = MAIN[1] + MAIN[3] + 70
        broken = slower > 1.0 and since > 0.0
        page.figure(f"{1e3 * max(0.0, min(since, off)):.1f} ms" if broken else "–", "since the motor went mad", 40, y)
        page.figure("on" if lamps else "off", "the laser", 400, y, GREEN if lamps else RED)
        page.figure("lit" if lamps else fault, "says the interlock board", 590, y, TEXT if lamps else RED)
        page.write("Meant for the mirror of a second projector (#55), shown on the crown's. Its sensors are not drawn "
                   "yet. The picture is a still.", 40, y + 92, 25, QUIET)

    def end(self) -> None:
        n, page = self.numbers, self.page
        page.clear()
        page.titles(TITLE, "python -m demos.render_video_showcase")
        rows = ((f"{n['lean_2']:.0f}°",
                 f"of rocking leave the light on, although a spirit level would say {n['felt_2']:.0f}°", TEXT),
                (f"{n['cut_lean']:.0f}°",
                 f"is how far a falling staff leans when the laser is cut, {n['cut_ms']:.0f} ms after the shove",
                 GREEN),
                (f"{n['mirror_ms']:.0f} ms",
                 f"after a mirror's motor runs away it is dark, {n['mirror_beyond']:.1f}° beyond its window", GREEN))
        for j, (value, words, colour) in enumerate(rows):
            page.write(value, 420, 320 + 130 * j, 72, colour, 600, "right")
            page.write(words, 470, 315 + 130 * j, 32, TEXT)
        page.path([(170, 690), (1750, 690)], GRID, 2)
        page.lines("The interlock's program is the one for the real board, but it has never run on it, and no staff "
                   "has fallen yet. A real laser draws one dot after another; the film shows the whole picture at "
                   "once.", 170, 750, 1580, 30, QUIET)
        for _ in range(round(4.5 * self.size.rate / self.size.haste)):
            self.reel.add(page)


def film(reel: Reel) -> dict[str, float]:
    f = OpenCrown(reel)
    f.begin()
    f.pushed()
    f.runaway()
    f.end()
    return f.numbers
