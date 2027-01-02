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
from demos.shade import covers, standing, taken
from mapping import structured_light_live as sl
from mapping.blackout import Ball
from mapping.homography import apply, invert
from mapping.lens import View
from mapping.projector_output import Shown
from mapping.raster import CARD as THE_CARD
from mapping.raster import Raster
from mapping.webcam_eye_tracker import TRACKERS, Sighting, SyntheticTracker, Traits
from runtime.demo_rig import DemoRig, placed
from sim.vec import Vec, add, angle_between, cross, dist, scale, sub, unit
from sim.versions import label

from .page import BAR, BLUE, CARD, GREEN, GRID, ORANGE, QUIET, TEXT, Graph, Page, as_array, cv, ease, np
from .reel import Reel
from .stage import LIGHT, Block, Figure, Lamp, Meter, Room, Stage, camera, toward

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


def webcam(rig: DemoRig) -> Block:
    """The one that watches the viewer's eyes."""
    return Block(add(placed(rig.eye_camera["at"]), (0.0, 0.02, 0.0)), (0.09, 0.04, 0.03), (0.02, 0.02, 0.02), 0.01)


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
        self.scene = Room((-1.9, -4.9, FLOOR), (3.6, 0.0, 1.55), lamp=36.0,
                          blocks=(*furniture(rig), webcam(rig), *tags(rig)))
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


class Walk:
    """Somebody walks about and looks at the wall: beside the light, through it, and behind the projector.

    In the light they stop, and for a moment they turn round and look into the lens. Stops are seconds, metres to the
    right of the picture's middle, and metres from the wall (less than nothing, as in the room's own axes).
    """

    STOPS = ((0.0, -1.00, -2.35), (0.6, -1.00, -2.35), (3.0, -0.95, -1.55), (5.0, 0.25, -0.90), (9.4, 0.25, -0.90),
             (11.4, 1.02, -1.95), (12.9, 0.98, -3.16), (16.0, -0.95, -3.16), (16.8, -0.95, -3.16), (20.0, 0.95, -3.16),
             (20.8, 0.95, -3.16), (23.0, 0.10, -3.16), (99.0, 0.10, -3.16))
    TALL = 0.50  # m, eyes above the lower marks: 1.50 m above the floor. In the light their head is in it, too
    TURNS = (6.3, 7.1, 8.4, 9.2)  # they begin to turn, look into the lens, turn back, look at the wall again
    HELD = (16.4, 20.4)  # the picture is held still
    LASTS = 23.5

    def __init__(self, rig: DemoRig):
        wide, high = rig.picture
        self.x = placed(rig.sofa)[0]
        self.page: Vec = (0.5 * wide, 0.75, 0.58 * high)
        self.lens = placed(rig.lens)

    def eyes(self, t: float) -> Vec:
        t = max(0.0, t)
        a, b = next((p, q) for p, q in zip(self.STOPS, self.STOPS[1:]) if t <= q[0] or q is self.STOPS[-1])
        s = ease((t - a[0]) / (b[0] - a[0]))
        moves = (a[1:] != b[1:]) * math.sin(math.pi * min(1.0, max(0.0, s)))
        return (self.x + a[1] + s * (b[1] - a[1]), a[2] + s * (b[2] - a[2]),
                self.TALL + 0.012 * math.sin(9.0 * t) * moves)

    def turned(self, t: float) -> float:
        """0 with the eyes on the wall, 1 with the eyes on the lens."""
        a, b, c, d = self.TURNS
        return ease((t - a) / (b - a)) - ease((t - c) / (d - c))

    def look(self, t: float, at: Vec) -> Vec:
        """The way they look if it is ``at`` that they look at on the wall. They turn round by their right side."""
        eye, s = self.eyes(t), self.turned(t)
        one, two = toward(eye, at), toward(eye, self.lens)
        if s == 0.0:
            return one
        here, there = (math.atan2(v[1], v[0]) for v in (one, two))
        round_ = here - s * ((here - there) % (2.0 * math.pi))
        up = (1.0 - s) * math.asin(one[2]) + s * math.asin(two[2])
        return math.cos(up) * math.cos(round_), math.cos(up) * math.sin(round_), math.sin(up)

    def __call__(self, t: float) -> tuple[Vec, Vec, Vec]:
        """Right eye, left eye, and a spot that they look at, as a tracker wants it."""
        eye, way = self.eyes(t), self.look(t, self.page)
        aside = scale(unit((way[1], -way[0], 0.0)), 0.0315)
        return add(eye, aside), add(eye, scale(aside, -1.0)), add(eye, scale(way, dist(eye, self.page)))


class Faces(SyntheticTracker):
    """A made-up camera that finds a face only where a real one would: in its picture, and turned toward it."""

    WIDEST = math.radians(60.0)

    def __init__(self, path: Walk, traits: Traits, view: View, seed: int, person: int = 0):
        super().__init__(path, traits, view.origin, seed, person=person)
        self.view = view

    def finds(self, s: Sighting) -> bool:
        spot, lens = self.view.pixel(s.middle), self.view.lens
        return (spot is not None and 0.0 < spot[0] < lens.width and 0.0 < spot[1] < lens.height and s.gaze is not None
                and angle_between(s.gaze.direction, sub(self.seen_from, s.middle)) < self.WIDEST)

    def poll(self, now: float) -> list[Sighting]:
        return [s for s in super().poll(now) if self.finds(s)]


def on_eye(meter: Meter, picture: Raster, eye: Vec) -> tuple[float, float]:
    """Lux on an eye that looks into the lens, and what a white pixel would throw there."""
    share, white = meter.at(eye)
    return meter.lux(picture, eye), white if share else 0.0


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
        go = look + min(1.0, speed / 0.5) * max(-1.0, min(1.0, math.remainder(go - look, 2.0 * math.pi)))
        vx, vy = speed * math.cos(go), speed * math.sin(go)
    return Figure(eyes, looks, eyes[2] - FLOOR, (vx, vy), walked)


class LivingRoom:
    def __init__(self, reel: Reel):
        self.reel, self.size = reel, reel.size
        self.page = Page(self.size.width, label(reel.path.name) or "")
        self.rig = DemoRig.for_tier("small")
        # At its usual place, low before the wall, the eye camera sees people who stand from two metres on. Above the
        # picture it also sees somebody who comes near.
        self.rig.eye_camera |= {"at": [0.85, 0.05, 1.07], "toward": [0.85, 2.2, 0.21]}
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
    def window(self) -> None:
        gear, rig, size = self.gear, self.rig, self.size
        gear.scene = replace(gear.scene, blocks=(*furniture(rig), webcam(rig)))
        path = self.path = Walk(rig)
        # A test sees four seconds of it: the way into the light, the shadow, and the look into the lens.
        begins, ends = (0.0, path.LASTS) if size.haste == 1.0 else (4.0, 8.4)
        held = path.HELD if size.haste == 1.0 else (ends - 0.4, ends)
        tracker = Faces(path, rig.traits(), rig.view(rig.eye_camera), seed=4)
        guard = Faces(path, TRACKERS["webcam"], rig.view(rig.room_camera), seed=6, person=1)
        show = self.show = replace(rig, draw_width=size.draw, guard="webcam").show(tracker, THE_CARD, guards=[guard])
        said: list[str] = []
        director = Director(show, rig, None, said.append)
        lead = show.lead + 0.5 * show.hold
        steps_, last = max(1, round(30.0 / size.rate)), None
        self.walked, self.held, self.took = 0.0, held, list[float]()
        self.meter = Meter(gear.beam, gear.lumens)
        self.off: list[tuple[float, float]] = []
        self.shades: list[float] = []
        self.looks: list[tuple[float, float]] = []  # lux on their eyes, and what a white pixel would throw there
        keys = {round((h - begins) * size.rate) for h in held}
        shown: Shown | None = None
        graph = Graph(SIDE[0] + 62, BAR + 810, SIDE[1] - 62, 90, (begins, ends), (0.0, 2.0),
                      "Eyes to where it is drawn for", ((0.0, "0"), (2.0, "2 m")))
        for k in range(round((ends - begins) * size.rate)):
            for j in range(steps_):
                now = begins + (k + j / steps_) / size.rate
                if j == 0 and k in keys and shown:
                    director.press(" ", now, shown)
                began = time.process_time()  # not by the clock: the computer may have other things to do
                shown = show.frame(now)
                self.took.append(time.process_time() - began)
            assert shown is not None
            lit = now + lead
            eyes = path.eyes(lit)
            self.walked += dist(eyes, last) if last else 0.0
            last = eyes
            self.off.append((now, dist(shown.eye, eyes)))
            self.shades.append(taken(gear.beam, standing(eyes, body(path, lit, 0.0).looks, FLOOR)))
            into = path.turned(lit) > 0.5
            self.looks.append(max(on_eye(self.meter, shown.picture, e) for e in path(lit)[:2]) if into else (0.0, 0.0))
            self.one(shown, lit, graph, k)
        calm = [(held[0] - 0.1, held[1] + 0.4), (path.TURNS[0], path.TURNS[3] + 0.8), (begins, begins + 1.0)]
        usual = sorted(e for t, e in self.off if not any(a < t < b for a, b in calm)) or [self.off[-1][1]]
        self.numbers |= {"eye_cm": 100 * usual[len(usual) // 2], "eye_cm_95": 100 * usual[int(0.95 * (len(usual) - 1))],
                         "draw_ms": 1e3 * sorted(self.took)[len(self.took) // 2], "shade": 100 * max(self.shades),
                         "look_lux": max(a for a, _ in self.looks), "look_white": max(w for _, w in self.looks)}

    def rim(self, ball: Ball, points: int = 180) -> list[Vec]:
        """Where the edge of a ball's shadow lies on the wall."""
        lens, (middle, r) = self.gear.beam.origin, ball
        way, far = toward(lens, middle), dist(lens, middle)
        side = unit(cross(way, (0.0, 0.0, 1.0)))
        up, slant = cross(side, way), math.tan(math.asin(min(0.99, r / far)))
        out = []
        for k in range(points + 1):
            a = math.tau * k / points
            ray = add(way, add(scale(side, slant * math.cos(a)), scale(up, slant * math.sin(a))))
            if ray[1] > 0.05:
                out.append(add(lens, scale(ray, -lens[1] / ray[1])))
        return out

    def from_the_lens(self, shown: Shown, figure: Figure, x: float, y: float, wide: float) -> None:
        """What is sent, and who stands in it. What lies on the body does not get to the wall."""
        page, (w, h) = self.page, self.page.room_for(wide, wide * 9 / 16)
        page.write("From the lens: who stands in the picture", x, y - 16, 26, TEXT, 500)
        sent = cv.resize(as_array(shown.picture), (w, h), interpolation=cv.INTER_AREA)
        high = w * self.gear.beam.height / self.gear.beam.width
        marked = []
        for balls in (standing(figure.eyes, figure.looks, FLOOR), shown.balls):
            there = np.zeros((h, w), bool)
            for row, a, b in covers(self.gear.beam, balls, w):
                there[min(h - 1, int(row * h / high)), int(a):math.ceil(b)] = True
            marked.append(there)
        sent[marked[0]] = (0.45 * sent[marked[0]] + 0.55 * np.array(ORANGE)).astype(np.uint8)
        page.put(sent, x, y, wide, wide * 9 / 16)
        page.outline(marked[1], x, y, wide, wide * 9 / 16, GREEN, 3)
        page.frame(x, y, wide, wide * 9 / 16, GRID, 2)

    def one(self, shown: Shown, lit: float, graph: Graph, k: int) -> None:
        """A frame: what the walker sees, and what somebody else sees who stands at the side."""
        page, gear, path, held = self.page, self.gear, self.path, self.held
        now, eyes, shade, still = self.off[-1][0], path.eyes(lit), self.shades[-1], bool(self.show.fixed)
        figure, into = body(path, lit, self.walked), path.turned(lit) > 0.5
        lamp = Lamp(gear.beam, gear.lumens, as_array(shown.picture))
        view = camera(self.main.width, self.main.height, eyes, add(eyes, path.look(lit, self.middle)),
                      62.0 + 14.0 * ease((eyes[1] + 1.6) / 0.7))  # near the wall they take in more of it
        opened = BRIGHT * (1.0 + 1.2 * path.turned(lit))  # eyes open up for the dark side of a room
        page.clear()
        page.titles(TITLE, "demos.living_room_demo run   |   mapping.projector_output.Show")
        # The walker is in both photographs. Their own eyes do not see them, but they do see their shadow.
        page.put(self.main.photograph(view, gear.scene, [lamp], [replace(figure, seen=False)], exposure=opened,
                                      screen=self.middle), *MAIN)
        masked = [m for m in shown.balls if taken(gear.beam, [m], 64) > 0.0]
        for m in masked if not into else ():
            line = [view.pixel(p) for p in self.rim(m)]
            for p, q in zip(line, line[1:]):
                if all(v and 0.0 < v[0] < self.main.width and 0.0 < v[1] < self.main.height for v in (p, q)):
                    page.path([(MAIN[0] + v[0] / page.k, MAIN[1] + v[1] / page.k) for v in (p, q) if v], GREEN, 3)
        page.label("3  Through the eyes of the person who walks", MAIN[0] + 18, MAIN[1] + 18)
        words, colour = (
            ("They look into the lens. The light toward their eyes is off.", GREEN) if into else
            ("Held still: now it is only a picture on a wall", ORANGE) if still else
            ("They stand in the light and see their own shadow.", ORANGE) if shade > 0.02 else
            ("Behind the projector: no shadow", TEXT) if eyes[1] < path.lens[1] else
            ("Beside the light: no shadow", TEXT))
        page.label(words, MAIN[0] + 18, MAIN[1] + 74, colour)
        if masked and not into:
            page.label("Inside the green line the program sends nothing: their head is there.", MAIN[0] + 18,
                       MAIN[1] + 130, GREEN)
        if into:
            got = view.pixel(path.lens)
            if got:
                page.ring(MAIN[0] + got[0] / page.k, MAIN[1] + got[1] / page.k, 26, GREEN, 4)
        x, wide = SIDE
        page.write("The same moment, from the side", x, BAR + 34, 26, TEXT, 500)
        page.put(self.beside.photograph(self.corner, replace(gear.scene, haze=0.02), [lamp], [figure], exposure=BRIGHT,
                                        screen=self.middle), x, BAR + 50, wide, wide * 9 / 16)
        self.from_the_lens(shown, figure, x, BAR + 430, wide)
        graph.draw(page)
        for (a, b), tone in ((path.TURNS[::3], GREEN), (held, ORANGE)):
            b = min(b, now)
            if b > a:
                (x0, _), (x1, _) = graph.spot(a, 0.0), graph.spot(b, 0.0)
                page.box(x0, graph.y, x1 - x0, graph.h, tone, 0.22)
        graph.line(page, self.off, BLUE, 4)
        graph.now(page, now)
        y = MAIN[1] + MAIN[3] + 70
        calm = sorted(e for _, e in self.off[-round(self.size.rate):])
        page.figure(f"{100 * calm[len(calm) // 2]:.1f} cm" if shown.viewers else "nobody",
                    "eyes to where it is drawn for" if shown.viewers else "looks at the wall just now", 40, y,
                    ORANGE if still or not shown.viewers else TEXT)
        page.figure(f"{100 * shade:.0f} %", "of the picture lies in their shadow", 460, y,
                    ORANGE if shade > 0.02 else TEXT)
        if into:
            lux, white = self.looks[-1]
            page.figure(f"{lux:,.0f} lux", f"on their eyes, and not {white:,.0f}", 900, y,
                        GREEN if lux < 1.0 else ORANGE)
        else:
            some = sorted(self.took[-120:])
            page.figure(f"{1e3 * some[len(some) // 2]:.0f} ms", "of processor time for a picture", 900, y)
        page.lines("A second webcam beside the projector has found their face. The first one sees nobody, so the "
                   "picture goes dim." if into else
                   "The light that falls on their back does not get to the wall. It is missing there for everybody who "
                   "looks." if shade > 0.02 else
                   "The posts stand 40 cm to 2 m behind the wall. They keep their places while you move.", 40, y + 90,
                   1200, 26, QUIET)
        self.reel.add(page)
        for name, t in (("window", 2.4), ("own_shadow", 5.9), ("into_the_lens", 7.8), ("behind", 14.4),
                        ("held_still", 18.6)):
            if k == round((t - graph.times[0]) * self.size.rate):
                self.reel.still(page, name)

    def end(self) -> None:
        n, page = self.numbers, self.page
        page.clear()
        page.titles(TITLE, "python -m demos.render_video_showcase")
        rows = ((f"{n['scan_mm']:.1f} mm", "The picture sits on the wall this well, after one scan with a webcam",
                 GREEN),
                (f"{n['eye_cm']:.1f} cm", "is how far from the walking eyes the picture is drawn, half of the time",
                 TEXT),
                (f"{n['shade']:.0f} %", "of the picture is gone at the worst, for whoever stands in the light", ORANGE))
        for j, (value, words, colour) in enumerate(rows):
            page.write(value, 520, 330 + 130 * j, 72, colour, 600, "right")
            page.write(words, 570, 325 + 130 * j, 32, TEXT)
        page.path([(170, 700), (1750, 700)], GRID, 2)
        page.lines("So keep the sofa behind the projector, or stand beside the light. Nobody has seen this on a real "
                   "wall yet. It takes a projector, a webcam and a laptop: "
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
