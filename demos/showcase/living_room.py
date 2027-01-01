"""Film 1: an ordinary projector finds its wall, and the wall turns into a window for whoever walks past.

What runs is the weekend demo itself: ``steps.scan`` shows its stripes and reads them from photographs, ``steps``' grid
proves that the picture sits on the marks, and then ``projector_output.Show`` draws for the eyes that a tracker reports,
with ``Director`` at the keys. Only the wall, the webcam's photographs, the tracker and the viewer are made up.
"""
from __future__ import annotations

import math
import time
from collections.abc import Callable
from dataclasses import dataclass, field, replace
from typing import Any

from demos import steps
from demos.gear import MadeUpGear, middle_between
from demos.living_room_demo import Director
from mapping import structured_light_live as sl
from mapping.homography import apply, invert
from mapping.lens import View
from mapping.projector_output import Shown
from mapping.raster import CARD as THE_CARD
from mapping.raster import Raster
from mapping.webcam_eye_tracker import SyntheticTracker
from runtime.demo_rig import DemoRig, placed
from sim.vec import Vec, add, dist, scale

from .page import BAR, BLUE, CARD, GREEN, GRID, ORANGE, QUIET, TEXT, Graph, Page, as_array, ease, np
from .reel import Reel
from .stage import LIGHT, Block, Figure, Lamp, Room, Stage, camera, toward

NAME = "demo_living_room_instantiated"
TITLE = "A wall turns into a window"
FLOOR = -1.0  # m: the two lower marks are a metre above it
SOFA, OAK, WHITE = (0.13, 0.145, 0.175), (0.20, 0.125, 0.075), (0.58, 0.58, 0.60)
BRIGHT = 1 / 1500.0  # one over the lux that a photograph shows nearly white
MAIN = (40, BAR + 8, 1240, 697.5)  # the large photograph's place on the page
SIDE = 1320, 560  # the right column: where it begins and how wide it is
SCAN_SPEED = 2.0


def furniture(rig: DemoRig) -> tuple[Block, ...]:
    x, y, z = placed(rig.lens)
    s = rig.sofa[1]
    return (Block((x, -s - 0.45, FLOOR + 0.21), (1.9, 0.85, 0.42), SOFA, 0.06),
            Block((x, -s - 0.82, FLOOR + 0.50), (1.9, 0.24, 0.86), SOFA, 0.08),
            Block((x - 0.98, -s - 0.45, FLOOR + 0.31), (0.2, 0.85, 0.62), SOFA, 0.06),
            Block((x + 0.98, -s - 0.45, FLOOR + 0.31), (0.2, 0.85, 0.62), SOFA, 0.06),
            Block((x, y - 0.10, z - 0.075), (0.75, 0.45, 0.03), OAK, 0.01),
            Block((x, y - 0.10, 0.5 * (z - 0.09 + FLOOR)), (0.10, 0.10, z - 0.09 - FLOOR), OAK, 0.01),
            Block((x, y - 0.13, z), (0.31, 0.23, 0.11), WHITE, 0.02),
            Block(add(placed(rig.room_camera["at"]), (0.0, -0.03, 0.0)), (0.09, 0.04, 0.03), (0.02, 0.02, 0.02), 0.01))


def tags(rig: DemoRig) -> tuple[Block, ...]:
    """The four printed tags: white paper with something dark in the middle."""
    return tuple(Block((u, -0.001 * k, v), (size, 0.004, size), (tone,) * 3, 0.001) for u, v in rig.spots
                 for k, size, tone in ((1, 0.17, 0.80), (3, 0.08, 0.05)))


class Webcam:
    """The demo's room camera. It photographs what the stage shows, and is as noisy as webcams are."""

    size = 640, 360

    def __init__(self, gear: Filmed, view: View):
        self.gear, self.view, self.rng = (gear, View(view.lens.scaled(*self.size), view.origin, view.axes),
                                         np.random.default_rng(1))
        self.stage = Stage(*self.size, fine=1)

    def read(self) -> tuple[float, Raster]:
        now = self.gear.now()
        shown = self.gear.lit.at(now - self.gear.camera_lag)
        lamps = [Lamp(self.gear.beam, self.gear.lumens, as_array(shown))] if shown else []
        photo = self.stage.photograph(self.view, self.gear.scene, lamps, exposure=0.55 * BRIGHT, soft=0.0)
        photo = np.clip(photo + self.rng.normal(0.0, 1.0, photo.shape), 0.0, 255.0).astype(np.uint8)
        self.gear.photo = photo
        return now, Raster(*self.size, bytearray(photo.tobytes()))

    def hold_exposure(self, seconds: float | None = None) -> bool:
        return True

    def close(self) -> None:
        pass


class Filmed(MadeUpGear):
    """The made-up gear, with a film camera beside it. Whenever the program waits, time passes and frames are taken."""

    def __init__(self, rig: DemoRig, each: Callable[[], None], rate: float):
        super().__init__(rig, size=Webcam.size, seed=2)
        self.lumens = rig.the_projector().lumens
        self.scene = Room((-1.9, -4.9, FLOOR), (3.6, 0.0, 1.55), lamp=36.0, blocks=(*furniture(rig), *tags(rig)))
        self.each, self.step, self.due = each, SCAN_SPEED / rate, 0.0
        self.photo: Any = None
        self.camera_view = self.view

    def camera(self, entry: dict[str, Any]) -> Any:
        return Webcam(self, self.camera_view)

    def wait(self, seconds: float) -> None:
        end = self.time + seconds
        while self.due <= end + 1e-9:
            self.time = max(self.time, self.due)
            self.each()
            self.due += self.step
        self.time = end


@dataclass
class Reading:
    """How far the stripes have been read, for the eye: the same rules as in ``structured_light_live.decode``. The
    finest stripes come first, so at the beginning the numbers repeat every few centimetres."""

    patterns: sl.PatternSet
    white: Any = None
    black: Any = None
    last: Any = None
    done: int = 0
    codes: dict[str, tuple[Any, int, Any]] = field(default_factory=dict)  # each axis: the code, its digits, its doubts

    def take(self, name: str, photo: Any) -> None:
        shone, words = LIGHT[photo].mean(axis=2), name.split()
        self.done += 1
        if name == "white":
            self.white = shone
        elif name == "black":
            self.black = shone
        elif words[1] == "code" and len(words) == 3:
            self.last = shone
        elif words[1] == "code":
            code, digits, doubts = self.codes.get(words[0], (0, 0, 0))
            on, unsure = self.last > shone, abs(self.last - shone) < 0.25 * (self.white - self.black)
            self.codes[words[0]] = code | on.astype(np.int32) << int(words[2]), digits + 1, doubts + unsure

    def picture(self) -> Any:
        """Across as blue, down as orange, as fine as it is known yet. Dark where no light was seen."""
        out = np.zeros((*self.white.shape, 3), np.float32)
        dark = np.median(self.white) if self.black is None else self.black  # most of what the webcam sees is dark
        lit = self.white - dark > 0.04
        for _, _, doubts in self.codes.values():  # light that has come by way of the walls says nothing
            lit &= doubts <= 1
        out[lit] = 40.0
        for axis, tint, size in (("x", BLUE, self.patterns.width), ("y", ORANGE, self.patterns.height)):
            code, digits, _ = self.codes.get(axis, (None, 0, None))
            if code is None:
                continue
            cell = code.copy()
            for k in range(1, digits):
                cell ^= code >> k
            share = (cell + 0.5) / min(2.0**digits, size / self.patterns.cell)
            out[lit] += (share[lit][:, None] * np.array(tint, np.float32)) * 0.85
        return np.clip(out, 0, 255).astype(np.uint8)


def walk(rig: DemoRig, begins: float) -> Callable[[float], tuple[Vec, Vec, Vec]]:
    """Someone gets up beside the projector, walks to one side, to the other, and nearer. They look at the page."""
    x, _, _ = placed(rig.sofa)
    wide, high = rig.picture
    page = (0.5 * wide, 0.75, 0.58 * high)
    stops = ((0.0, -0.95, -2.30), (1.5, -0.95, -2.30), (3.6, 0.80, -2.15), (4.6, 0.80, -2.15), (7.2, -0.75, -1.75),
             (8.6, -0.75, -1.75), (11.6, 0.90, -2.35), (12.6, 0.90, -2.35), (15.5, -0.10, -1.55), (30.0, -0.10, -1.55))

    def at(t: float) -> tuple[Vec, Vec, Vec]:
        t = max(0.0, t - begins)
        a, b = next((p, q) for p, q in zip(stops, stops[1:]) if t <= q[0] or q is stops[-1])
        s = ease((t - a[0]) / (b[0] - a[0]))
        eye = (x + a[1] + s * (b[1] - a[1]), a[2] + s * (b[2] - a[2]), 0.60 + 0.012 * math.sin(9.0 * t) * (0 < s < 1))
        return add(eye, (0.0315, 0.0, 0.0)), add(eye, (-0.0315, 0.0, 0.0)), page

    return at


def body(path: Callable[[float], tuple[Vec, Vec, Vec]], t: float, walked: float) -> Figure:
    """The viewer as the stage draws them: eyes to the wall, shoulders half way toward where they go."""
    right, left, target = path(t)
    eyes, d = middle_between(right, left), 0.02
    ahead = middle_between(*path(t + d)[:2])
    vx, vy = (ahead[0] - eyes[0]) / d, (ahead[1] - eyes[1]) / d
    looks = toward(eyes, target)
    speed = math.hypot(vx, vy)
    if speed > 0.05:  # a head does not turn round on its shoulders
        go, look = math.atan2(vy, vx), math.atan2(looks[1], looks[0])
        go = look + max(-1.0, min(1.0, math.remainder(go - look, 2.0 * math.pi)))
        vx, vy = speed * math.cos(go), speed * math.sin(go)
    return Figure(eyes, looks, eyes[2] - FLOOR, (vx, vy), walked)


class LivingRoom:
    def __init__(self, reel: Reel):
        self.reel, self.size = reel, reel.size
        self.page = Page(self.size.width)
        self.rig = DemoRig.for_tier("small")
        self.middle = self.rig.wall.point(0.5 * self.rig.picture[0], 0.5 * self.rig.picture[1])
        w, h = self.page.room_for(*MAIN[2:])
        self.main = Stage(w, h, self.size.fine)
        w, h = self.page.room_for(SIDE[1], SIDE[1] * 9 / 16)
        self.beside = Stage(w, h, self.size.fine)
        self.over = camera(self.main.width, self.main.height, (3.15, -4.35, 0.75), (0.80, -0.75, -0.05), 64.0)
        self.corner = camera(self.beside.width, self.beside.height, (3.2, -3.9, 0.95), (0.55, -0.95, -0.10), 68.0)
        self.gear = Filmed(self.rig, self.scanning, self.size.rate)
        self.numbers: dict[str, float] = {}

    # --- one: stripes ----------------------------------------------------------------------------------------------
    def scanning(self) -> None:
        """One frame while ``steps.scan`` runs. It is called from inside the program's own waiting."""
        page, gear = self.page, self.gear
        shown = gear.lit.at(gear.now())
        lamps = [Lamp(gear.beam, gear.lumens, as_array(shown))] if shown else []
        page.clear()
        page.titles(TITLE, "demos.living_room_demo scan   |   mapping.structured_light_live")
        page.put(self.main.photograph(self.over, replace(gear.scene, haze=0.02), lamps, exposure=BRIGHT,
                                      screen=self.middle), *MAIN)
        done = self.reading.done
        page.label("1  The projector shows stripes, a webcam looks. Twice as fast as it is.", MAIN[0] + 18,
                   MAIN[1] + 18)
        x, w = SIDE
        page.write("What the webcam sees", x, BAR + 34, 26, TEXT, 500)
        h = w * 9 / 16
        if gear.photo is not None:
            page.put(gear.photo, x, BAR + 50, w, h)
        page.write("Which pixel lit each spot, as far as read", x, BAR + h + 96, 26, TEXT, 500)
        page.box(x, BAR + h + 112, w, h)
        if done:
            page.put(self.reading.picture(), x, BAR + h + 112, w, h)
        y = MAIN[1] + MAIN[3] + 60
        total = len(self.reading.patterns)
        page.figure(f"{done} of {total}", "stripe pictures", 40, y + 10)
        page.box(330, y - 26, 950, 26, CARD)
        page.box(330, y - 26, 950 * done / total, 26, BLUE)
        page.write("Each spot on the wall blinks its own number. Nobody has to measure where the projector stands.",
                   330, y + 46, 25, QUIET)
        self.reel.add(page)
        if done == total // 2 and not self.reel.stills:
            self.reel.still(page, "scan")

    def scan(self) -> None:
        p = self.rig.the_projector()
        self.reading = Reading(sl.PatternSet(p.width, p.height))
        plain = Webcam.read

        def read(camera_: Webcam) -> tuple[float, Raster]:
            got = plain(camera_)
            name = self.patterns_shown()
            if name:
                self.reading.take(name, self.gear.photo)
            return got

        Webcam.read = read  # type: ignore[assignment, method-assign]  # look over its shoulder
        try:
            got = steps.scan(self.rig, self.gear.lit, self.gear, lambda s: None)
        finally:
            Webcam.read = plain  # type: ignore[method-assign]
        true, worst = self.gear.beam.wall_to_pixel(self.rig.wall), 0.0
        found = self.rig.beam().wall_to_pixel(self.rig.wall)
        for u in (0.1, 0.5, 0.9):
            for v in (0.1, 0.5, 0.9):
                spot = (u * self.rig.picture[0], v * self.rig.picture[1])
                lit = apply(found, spot)
                back = apply(invert(true), lit) if lit else None
                worst = max(worst, math.dist(back, spot) if back else math.inf)
        self.numbers |= {"spots": got.spots, "scan_mm": 1e3 * worst}

    def patterns_shown(self) -> str | None:
        """The name of the stripe picture on the wall. The first photograph of all is only for the light."""
        self.photos = getattr(self, "photos", -1) + 1
        return self.reading.patterns.names[self.photos - 1] if self.photos else None

    # --- two: the grid ---------------------------------------------------------------------------------------------
    def grid(self) -> None:
        page, gear, rig = self.page, self.gear, self.rig
        renderer = replace(rig, draw_width=self.size.draw).renderer(THE_CARD)
        renderer.scene = steps.grid_scene(rig)
        lamp = Lamp(gear.beam, gear.lumens, as_array(renderer.picture(placed(rig.sofa))))
        count = round(3.4 * self.size.rate / self.size.haste)
        for k in range(count):
            s = ease(k / count * 1.6 - 0.1)
            at = add(scale(self.over.origin, 1 - s), scale((0.95, -1.75, 0.50), s))
            view = camera(self.main.width, self.main.height, at,
                          add(scale((0.80, -0.75, -0.05), 1 - s), scale(self.middle, s)), 64.0)
            page.clear()
            page.titles(TITLE, "demos.living_room_demo check")
            page.put(self.main.photograph(view, gear.scene, [lamp], exposure=1.6 * BRIGHT, screen=self.middle), *MAIN)
            page.label("2  A grid, to check it. The picture now fits the four marks on the wall.", MAIN[0] + 18,
                       MAIN[1] + 18)
            if s > 0.98:
                for u, v in rig.spots:
                    got = view.pixel(rig.wall.point(u, v))
                    if got:
                        page.ring(MAIN[0] + got[0] / page.k, MAIN[1] + got[1] / page.k, 13, GREEN, 4)
            x, w = SIDE
            page.figure(f"{self.numbers['spots']:,.0f}", "spots were read from the stripes", x, BAR + 120)
            page.figure(f"{self.numbers['scan_mm']:.1f} mm", "is the most that the picture is off its place", x,
                        BAR + 270, GREEN)
            page.lines("The film knows where the made-up projector really points, and can therefore check. The program "
                       "was never told. Before the scan it had the picture 3 cm to one side.", x, BAR + 380, w, 25,
                       QUIET)
            self.reel.add(page)
        self.reel.still(page, "grid")

    # --- three: the window -----------------------------------------------------------------------------------------
    def window(self, seconds: float = 17.0) -> None:
        gear, rig, size = self.gear, self.rig, self.size
        gear.scene = replace(gear.scene, blocks=furniture(rig))
        seconds /= size.haste
        path = walk(rig, 0.0)
        tracker = SyntheticTracker(path, rig.traits(), placed(rig.eye_camera["at"]), seed=4)
        show = replace(rig, draw_width=size.draw).show(tracker, THE_CARD)
        said: list[str] = []
        director = Director(show, rig, None, said.append)
        lead, held = show.lead + 0.5 * show.hold, (7.0 / size.haste, 12.2 / size.haste)
        steps_, walked, last = max(1, round(30.0 / size.rate)), 0.0, None
        keys = {round(h * size.rate) for h in held}
        errors: list[tuple[float, float]] = []
        lost: list[tuple[float, float]] = []
        took: list[float] = []
        shown: Shown | None = None
        graph = Graph(SIDE[0] + 62, BAR + 510, SIDE[1] - 62, 220, (0.0, seconds), (0.0, 1.6),
                      "Eyes to where it is drawn for",
                      ((0.0, "0"), (0.5, "0.5"), (1.0, "1.0"), (1.5, "1.5 m")))
        for k in range(round(seconds * size.rate)):
            for j in range(steps_):
                now = (k + j / steps_) / size.rate
                if j == 0 and k in keys and shown:
                    director.press(" ", now, shown)
                began = time.process_time()  # not by the clock: the computer may have other things to do
                shown = show.frame(now)
                took.append(time.process_time() - began)
            assert shown is not None
            lit = now + lead
            right, left, target = path(lit)
            eyes = middle_between(right, left)
            walked += dist(eyes, last) if last else 0.0
            last = eyes
            off = dist(shown.eye, eyes)
            errors.append((now, off))
            lost.append((now, dist(show.home, eyes)))
            self.show_window(shown, eyes, body(path, lit, walked), bool(show.fixed), graph, errors, held, took, k,
                             seconds)
        usual = sorted(e for t, e in errors[len(errors) // 8:] if not held[0] - 0.1 < t < held[1] + 0.4)
        self.numbers |= {"eye_cm": 100 * usual[len(usual) // 2], "eye_cm_95": 100 * usual[int(0.95 * (len(usual) - 1))],
                         "draw_ms": 1e3 * sorted(took)[len(took) // 2]}

    def show_window(self, shown: Shown, eyes: Vec, figure: Figure, still: bool, graph: Graph,
                    errors: list[tuple[float, float]], held: tuple[float, float], took: list[float], k: int,
                    seconds: float) -> None:
        page, gear = self.page, self.gear
        lamp = Lamp(gear.beam, gear.lumens, as_array(shown.picture))
        w, h = self.main.width, self.main.height
        view = camera(w, h, eyes, self.middle, 58.0)
        page.clear()
        page.titles(TITLE, "demos.living_room_demo run   |   mapping.projector_output.Show")
        page.put(self.main.photograph(view, gear.scene, [lamp], exposure=BRIGHT, screen=self.middle), *MAIN)
        page.label("3  Through the eyes of the person who walks", MAIN[0] + 18, MAIN[1] + 18)
        if still:
            page.label("Held still: now it is only a picture on a wall", MAIN[0] + 18, MAIN[1] + 74, ORANGE)
        x, wide = SIDE
        page.write("The room, from the side", x, BAR + 34, 26, TEXT, 500)
        page.put(self.beside.photograph(self.corner, replace(gear.scene, haze=0.02), [lamp], [figure], exposure=BRIGHT,
                                        screen=self.middle), x, BAR + 50, wide, wide * 9 / 16)
        graph.draw(page)
        a, b = graph.spot(held[0], 0.0)[0], graph.spot(min(held[1], errors[-1][0]), 0.0)[0]
        if b > a:
            page.box(a, graph.y, b - a, graph.h, ORANGE, 0.16)
            page.write("held still", a + 8, graph.y + 28, 22, ORANGE, 500)
        graph.line(page, errors, BLUE, 4)
        graph.now(page, errors[-1][0])
        y = MAIN[1] + MAIN[3] + 70
        calm = sorted(e for _, e in errors[-round(self.size.rate):])
        page.figure(f"{100 * calm[len(calm) // 2]:.1f} cm", "eyes to where it is drawn for", 40, y,
                    ORANGE if still else TEXT)
        page.figure(f"{1e3 * self.lead_ms():.0f} ms", "are foreseen: a webcam is late", 460, y)
        some = sorted(took[-120:])
        page.figure(f"{1e3 * some[len(some) // 2]:.0f} ms", "of processor time for each picture", 870, y)
        page.write("The posts stand 40 cm to 2 m behind the wall. They keep their places while you move.", 40, y + 96,
                   26, QUIET)
        self.reel.add(page)
        names = {round(0.36 * seconds * self.size.rate): "window", round(0.60 * seconds * self.size.rate): "held_still"}
        if k in names:
            self.reel.still(page, names[k])

    def lead_ms(self) -> float:
        """From the light on the viewer's face to the light of the picture made for it."""
        show_lead = (self.rig.projector_lag or self.rig.the_projector().lag) + 0.020
        return self.rig.traits().late + show_lead

    def end(self) -> None:
        n, page = self.numbers, self.page
        page.clear()
        page.titles(TITLE, "python -m demos.render_video_showcase")
        rows = ((f"{n['scan_mm']:.1f} mm", "The picture sits on the wall this well, after one scan with a webcam",
                 GREEN),
                (f"{n['eye_cm']:.1f} cm", "is how far from the walking eyes the picture is drawn, half of the time",
                 TEXT),
                (f"{n['draw_ms']:.0f} ms", "of processor time is what one picture of the demo takes on this computer",
                 TEXT))
        for j, (value, words, colour) in enumerate(rows):
            page.write(value, 520, 330 + 130 * j, 72, colour, 600, "right")
            page.write(words, 570, 325 + 130 * j, 32, TEXT)
        page.path([(170, 700), (1750, 700)], GRID, 2)
        page.lines("Nobody has seen this on a real wall yet. It takes a projector, a webcam and a laptop: "
                   "docs/WEEKEND_DEMO_QUICKSTART.md", 170, 760, 1580, 30, QUIET)
        for _ in range(round(4.0 * self.size.rate / self.size.haste)):
            self.reel.add(page)


def film(reel: Reel) -> dict[str, float]:
    f = LivingRoom(reel)
    f.scan()
    f.grid()
    f.window()
    f.end()
    return f.numbers
