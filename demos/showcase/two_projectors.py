"""Film 2: one projector covers the wall, and a second one, turned by a mirror, is sharp wherever somebody looks.

What runs is ``mirror run`` of the living-room demo: ``pair_output.PairShow`` draws both pictures, ``Steering`` weighs
the gaze against the page's details, and the mirror's orders go through the servo driver, byte for byte, to two servos
that are made up. Light leaves where those servos really stand. The viewer, their gaze and its errors are made up too.
"""
from __future__ import annotations

import math
from dataclasses import replace
from typing import Any

from demos.gear import MadeUpPair
from mapping.foveated_renderer import folding, jump_seconds
from mapping.lens import View
from mapping.projector_output import Shown
from mapping.raster import CARD, Raster, Texture
from mapping.scene import Panel, VirtualScene, living_room, write
from mapping.webcam_eye_tracker import SyntheticTracker
from runtime.demo_rig import DemoRig, placed
from runtime.pair_rig import Second
from sim.parallax import Wall, drawn_at
from sim.vec import Vec, add, angle_between, cross, dist, scale, sub, unit
from sim.versions import label

from .living_room import FLOOR, MAIN, OAK, SIDE, SOFA, WHITE
from .page import BAR, BLUE, GREEN, GRID, ORANGE, QUIET, TEXT, Graph, Page, as_array, ease, np
from .reel import Reel
from .stage import MIRROR, Block, Figure, Lamp, Room, Solid, Stage, camera, toward

NAME = "demo_foveated_steering"
TITLE = "A sharp picture that follows your eyes"
INK, PAPER = (28, 24, 20), (206, 200, 184)
LETTER = 0.00125  # m, one dot of the small print. A letter is five dots wide
PAGES = (  # where on the wall (shares of it), how far behind (m), and what it says
    ("notes", (0.34, 0.70), 0.25, ("WHY TWO PROJECTORS", "",
                                    "ONE PROJECTOR FOR THE WHOLE WALL HAS", "ROOM FOR TWO MILLION DOTS. SPREAD OVER",
                                    "TWO METRES THEY ARE TOO COARSE TO READ", "SMALL PRINT LIKE THIS FROM THE SOFA.",
                                    "",
                                    "BUT NOBODY LOOKS AT THE WHOLE WALL.", "THE EYE IS SHARP IN ITS MIDDLE ONLY,",
                                    "A FEW DEGREES ACROSS.")),
    ("letter", (0.58, 0.28), 0.55, ("HOW IT KNOWS WHERE TO GO", "",
                                     "A CAMERA SEES THE HEAD AND THE EYES.", "THE PROGRAM KNOWS WHERE THE PRINT IS.",
                                     "IT WEIGHS BOTH, THEN TURNS THE MIRROR.", "",
                                     "WHILE THE MIRROR TURNS, THE SMALL", "PICTURE FADES AND THE LARGE ONE FILLS",
                                     "THE HOLE. NOBODY SHOULD NOTICE.")),
    ("sign", (0.84, 0.68), 0.35, ("IF YOU CAN READ THIS", "",
                                   "THE SECOND PROJECTOR IS ON IT. IT", "THROWS ITS TWO MILLION DOTS ON A",
                                   "PATCH HALF AS WIDE AS THE WALL.", "", "THE MIRROR IS TURNED BY TWO SERVOS,",
                                   "TOLD WHERE TO GO THIRTY TIMES", "A SECOND.")),
)
LOOKS = (("notes", 3.4), ("sign", 2.8), ("letter", 3.0), ("notes", 1.6), ("letter", 1.4), ("sign", 5.0))
STEP = 1 / 30  # s between two pictures of the program
CROP = 0.27  # m of wall in the close-ups
BRIGHT = 1 / 1050.0  # see film 1. This picture is larger, so there is less light on it


def paper(lines: tuple[str, ...]) -> tuple[Raster, float, float]:
    """A page of small print: its picture, and how large it is in metres."""
    dot, margin = 3, 10
    wide = (max(map(len, lines)) * 6 + 2 * margin) * dot
    high = (len(lines) * 11 + 2 * margin) * dot
    out = Raster(wide, high, fill=PAPER)
    for k, line in enumerate(lines):
        write(out, line, margin * dot, (margin + 11 * k) * dot, dot, INK)
    return out, wide / dot * LETTER, high / dot * LETTER


def scene_of(wall: Wall) -> VirtualScene:
    """The demo's own hall without its page, and three pages to read."""
    hall = living_room(wall)
    solids = [g for g in hall.solids if g[0].name not in ("page", "box")]
    for g in solids:
        g[:] = [replace(p, detail=0.0) for p in g]
    for name, (u, v), deep, lines in PAGES:
        picture, w, h = paper(lines)
        corner = add(wall.point(u * wall.width - 0.5 * w, v * wall.height - 0.5 * h), scale(wall.normal, -deep))
        solids.append([Panel(name, Wall(corner, wall.right, wall.up, w, h), Texture(picture), 1.0)])
    return VirtualScene(hall.backdrop, solids)


def pane(spot: Vec, n: Vec, side: Vec, up: Vec, half: tuple[float, float], above: float = 0.0,
         kind: int = MIRROR) -> Solid:
    """A pane of glass, seen from both sides."""
    p, a, b = add(spot, scale(up, above)), scale(side, half[0]), scale(up, half[1])
    a, b, c, d = sub(sub(p, a), b), sub(add(p, a), b), add(add(p, a), b), add(sub(p, a), b)
    rows = [(*p, *n) for p in (a, b, c, a, c, d)] + [(*add(p, scale(n, -0.003)), *scale(n, -1.0))
                                                      for p in (a, c, b, a, d, c)]
    return Solid(np.array(rows, np.float32), kind)


class TwoProjectors:
    def __init__(self, reel: Reel):
        self.reel, self.size = reel, reel.size
        self.page = Page(self.size.width, label(reel.path.name) or "")
        rig = self.rig = replace(DemoRig.for_tier("medium"), draw_width=self.size.draw, tracker="synthetic")
        second = Second.beside(rig)
        second.draw_width, second.filter = self.size.draw, 0.3  # light enough to be sharp all over the wall
        rig.mirror = dict(second.__dict__)
        self.gear = MadeUpPair(rig, seed=3)
        self.gear.lit.lag, self.gear.sharp.lag = rig.the_projector().lag, second.the_projector().lag
        self.measured_in(rig, self.gear)
        self.second = Second.of(rig)
        self.middle = rig.wall.point(0.5 * rig.picture[0], 0.5 * rig.picture[1])
        self.main, self.close, self.far = (Stage(*self.page.room_for(w, h), self.size.fine) for w, h in (
            MAIN[2:], (SIDE[1], SIDE[1] * 9 / 16), MAIN[2:]))
        self.room = Room((-1.6, -4.4, FLOOR), (3.9, 0.0, 1.6), lamp=30.0, blocks=self.furniture())
        self.scene = scene_of(rig.wall)
        self.at: dict[str, Vec] = {d.name: d.at for d in self.scene.details()}
        self.numbers: dict[str, float] = {}

    @staticmethod
    def measured_in(rig: DemoRig, gear: MadeUpPair) -> None:
        """As ``scan`` and ``mirror measure`` leave it. Film 1 shows how the first is done."""
        v, m = gear.second, gear.mirror
        assert rig.mirror is not None
        rig.to_pixel = [list(row) for row in gear.beam.wall_to_pixel(rig.wall)]
        rig.mirror["found"] = {
            "view": {"at": list(v.origin), "axes": [list(a) for a in v.axes], "lens": dict(v.lens.__dict__)},
            "mirror": {"pivot": list(m.pivot), "rest": list(m.rest), "yaw_axis": list(m.yaw_axis), "offset": m.offset,
                       "skew": list(m.skew)}, "lumens": gear.lumens[1], "tint": [1.0, 1.0, 1.0]}

    def furniture(self) -> tuple[Block, ...]:
        x, y, z = placed(self.rig.lens)
        a, b, c = placed(self.second.lens)
        p, q, r = placed(self.second.pivot)
        top, under = c - 0.075, z - 0.075
        return (Block((x - 0.1, y - 0.14, under), (0.62, 0.42, 0.03), OAK, 0.01),
                Block((x - 0.1, y - 0.14, 0.5 * (under + FLOOR)), (0.09, 0.09, under - FLOOR), OAK, 0.01),
                Block((x, y - 0.16, z), (0.31, 0.24, 0.11), WHITE, 0.02),
                Block((a, b - 0.05, top), (0.42, 0.52, 0.03), OAK, 0.01),
                Block((a, b - 0.05, 0.5 * (top + FLOOR)), (0.09, 0.09, top - FLOOR), OAK, 0.01),
                Block((a, b - 0.14, c), (0.31, 0.24, 0.11), WHITE, 0.02),
                Block((p + 0.13, q - 0.02, 0.5 * (r + 0.09 + top)), (0.02, 0.03, r + 0.09 - top), (0.2, 0.2, 0.21),
                      0.004),
                Block((p + 0.105, q - 0.02, r), (0.04, 0.04, 0.05), (0.02, 0.02, 0.02), 0.004),
                Block((1.1, -4.05, FLOOR + 0.21), (2.0, 0.6, 0.42), SOFA, 0.06),
                Block((1.1, -4.30, FLOOR + 0.50), (2.0, 0.2, 0.86), SOFA, 0.08))

    # --- who looks where ------------------------------------------------------------------------------------------
    def eyes(self, t: float) -> Vec:
        """They stand, and nobody stands quite still."""
        x, y, _ = placed(self.rig.sofa)
        return (x - 0.50 + 0.05 * math.sin(0.9 * t), y - 0.15 + 0.03 * math.sin(0.61 * t + 1.0),
                0.60 + 0.006 * math.sin(1.7 * t))  # to the left, or the second projector stands in the way

    def looked_at(self, t: float) -> tuple[Vec, str]:
        """Along the lines of one page, then a jump to the next, as fast as eyes jump."""
        begins, before = 0.0, LOOKS[0][0]
        for name, stays in LOOKS:
            if t < begins + stays or name == LOOKS[-1][0] and begins + stays >= self.reads:
                since = t - begins
                line = min(6, int(since / 0.5))
                across = 0.75 * (since / 0.5 - line) - 0.37
                here = add(self.at[name], (0.36 * across, 0.0, 0.05 - 0.017 * line))
                last = self.at[before]
                jump = jump_seconds(angle_between(sub(last, self.eyes(t)), sub(here, self.eyes(t))))
                s = 1.0 if name == before else ease(since / jump)
                return add(scale(last, 1.0 - s), scale(here, s)), name
            begins, before = begins + stays, name
        return self.at[before], before

    @property
    def reads(self) -> float:
        return sum(s for _, s in LOOKS)

    def path(self, t: float) -> tuple[Vec, Vec, Vec]:
        eye = self.eyes(t)
        return add(eye, (0.0315, 0.0, 0.0)), add(eye, (-0.0315, 0.0, 0.0)), self.looked_at(t)[0]

    # --- the show -------------------------------------------------------------------------------------------------
    def begin(self) -> None:
        rig, gear = self.rig, self.gear
        self.servos = gear.servos(self.second)
        self.servos.start()
        self.glass = gear.live(self.servos)
        tracker = SyntheticTracker(self.path, rig.traits(), placed(rig.eye_camera["at"]), seed=5,
                                   gaze=(math.radians(1.3), math.radians(4.0), 0.0))
        self.show = self.second.show(rig, tracker, self.glass, (), CARD)
        self.show.renderer = replace(self.show.renderer, scene=self.scene)
        assert self.show.pair is not None
        self.show.pair.scene = self.scene
        self.show.hold = STEP
        self.drawn: Shown | None = None

    def step(self) -> None:
        """A thirtieth of a second passes. The program allows itself 30 ms for drawing, so what it was asked for the
        last time leaves now, and it begins with the next two pictures and the next order for the mirror."""
        gear = self.gear
        gear.wait(STEP)
        self.now = gear.now()
        if self.drawn is not None:
            assert self.drawn.second is not None
            gear.lit.show(self.drawn.picture)
            gear.sharp.show(self.drawn.second)
        self.shown = self.drawn = self.show.frame(self.now)

    def lamps(self) -> list[Lamp]:
        """The light that is in the room now. It left the program a moment ago, and the glass stands where it stands."""
        gear, out = self.gear, []
        spot, n, _, _ = gear.mirror.glass(*gear.glass())
        for screen, beam, lumens, glass in ((gear.lit, gear.beam, gear.lumens[0], None),
                                            (gear.sharp, gear.behind_glass(), gear.lumens[1], (spot, n))):
            picture = screen.at(gear.now())
            if picture is not None:
                out.append(Lamp(beam, lumens, as_array(picture), glass))
        return out

    # --- the scenes -----------------------------------------------------------------------------------------------
    def around(self, seconds: float = 4.5) -> None:
        """The whole set-up from behind, while it starts."""
        page = self.page
        for k in range(round(seconds / self.size.haste * self.size.rate)):
            for _ in range(max(1, round(30 / self.size.rate))):
                self.step()
            s = ease(k / (seconds * self.size.rate))
            view = camera(self.far.width, self.far.height, (3.70 - 0.4 * s, -4.10 + 0.15 * s, 1.0 + 0.1 * s),
                          (0.95, -1.00, 0.10), 64.0)
            eye = self.eyes(self.now)
            person = Figure(eye, toward(eye, self.looked_at(self.now)[0]), eye[2] - FLOOR)
            page.clear()
            page.titles(TITLE, "demos.living_room_demo mirror run   |   mapping.pair_output.PairShow")
            page.put(self.far.photograph(view, replace(self.room, haze=0.025), self.lamps(), [person],
                                         [self.turning(), self.fixed()],
                                         exposure=BRIGHT, screen=self.middle), *MAIN)
            page.label("1  One projector covers the wall. A second one goes by way of a mirror.", MAIN[0] + 18,
                       MAIN[1] + 18)
            x, w = SIDE
            sharper = self.numbers["sharper"]
            page.figure(f"{sharper:.1f} x", "as fine are the second one's dots on the wall", x, BAR + 100, GREEN)
            page.figure(f"{sharper**2:.1f} x", "as much light on each spot, lumen for lumen", x, BAR + 250)
            page.lines("So it needs little light: a grey filter takes half of it away. Its picture is only "
                       f"{self.numbers['patch_cm']:.0f} cm wide. The mirror takes it to where somebody looks.", x,
                       BAR + 370, w, 25, QUIET)
            self.reel.add(page)
            if k == round(0.6 * seconds / self.size.haste * self.size.rate):
                self.reel.still(page, "set_up")

    def turning(self) -> Solid:
        p = self.gear.pane
        return pane(*self.gear.mirror.glass(*self.gear.glass()), (0.5 * p.wide, 0.5 * p.high), p.above)

    def fixed(self) -> Solid:
        """The mirror that stands still, under the one that turns."""
        lens, spot, pivot = (placed(p or self.second.pivot) for p in (self.second.lens, self.second.fold,
                                                                     self.second.pivot))
        n = folding(lens, spot, pivot)
        side = (1.0, 0.0, 0.0)
        return pane(spot, n, side, unit(cross(n, side)), (0.055, 0.075))

    def reading(self) -> None:
        """Through the viewer's eyes, with two close-ups of what they look at."""
        size, start = self.size, self.now
        alone = replace(self.rig.renderer(CARD), scene=self.scene)
        seconds = self.reads / size.haste
        graph = Graph(SIDE[0] - 520, MAIN[1] + MAIN[3] + 66, 480, 130, (0.0, self.reads), (0.0, 30.0),
                      "Their look, to the sharp part's middle", ((0.0, "0°"), (15.0, "15°"), (30.0, "30°")))
        away: list[tuple[float, float]] = []
        self.sharp_for, self.pulled = 0, 0.0
        frames = round(seconds * size.rate)
        plug = (self.reads - 3.0) / size.haste  # the plug is pulled so long after the beginning
        self.plan(start)
        for k in range(frames):
            if k == round(plug * size.rate):
                self.gear.line.lost, self.pulled = 10**9, self.now
            for _ in range(max(1, round(30 / size.rate))):
                self.step()
            self.one(alone, graph, away, k, frames)
        self.numbers["on_target"] = self.sharp_for / max(1, round(plug * size.rate))

    def plan(self, start: float) -> None:
        """What was looked at in the first scene does not count: the pages are read from now on."""
        old, home = self.looked_at, start

        def later(t: float) -> tuple[Vec, str]:
            return old(max(0.0, t - home))

        self.looked_at = later  # type: ignore[method-assign]

    def one(self, alone: Any, graph: Graph, away: list[tuple[float, float]], k: int, frames: int) -> None:
        page, gear, t = self.page, self.gear, self.now
        wall, eye = self.rig.wall, self.eyes(t)
        target, name = self.looked_at(t)
        spot = drawn_at(wall, eye, target)
        lamps = self.lamps()
        made = self.show.last
        view = camera(self.main.width, self.main.height, eye, self.middle, 56.0)
        page.clear()
        page.titles(TITLE, "demos.living_room_demo mirror run   |   mapping.foveated_renderer")
        reader = Figure(eye, toward(eye, target), eye[2] - FLOOR, seen=False)  # their shadow, if they throw one
        page.put(self.main.photograph(view, self.room, lamps, [reader], exposure=BRIGHT, screen=self.middle), *MAIN)
        off, there = 30.0, False
        if made is not None and self.shown.aim is not None and made.patch.strength > 0.05:
            off = math.degrees(angle_between(made.patch.toward, sub(target, made.patch.eye)))
            there = made.patch.share(*wall.coordinates(spot)) > 0.5  # most of the light they look at is the fine one
            self.ring(view, add(eye, made.patch.toward), math.tan(made.patch.core), GREEN)
        self.sharp_for += there and not self.pulled
        away.append((len(away) / self.size.rate, min(off, 30.0)))
        got = view.pixel(target)
        if got:
            x, y = MAIN[0] + got[0] / page.k, MAIN[1] + got[1] / page.k
            page.dot(x, y, 7, ORANGE)
            page.ring(x, y, 15, ORANGE, 3)
        page.label("2  Through the eyes of somebody who reads" if not self.pulled else
                   "3  The mirror's cable is pulled", MAIN[0] + 18, MAIN[1] + 18)
        page.dot(MAIN[0] + 32, MAIN[1] + 94, 7, ORANGE)
        page.label("they look here", MAIN[0] + 44, MAIN[1] + 74, ORANGE, 22)
        page.ring(MAIN[0] + 250, MAIN[1] + 94, 10, GREEN, 3)
        page.label("sharp in here", MAIN[0] + 262, MAIN[1] + 74, GREEN, 22)
        # the close-ups
        x, w = SIDE
        h = w * 9 / 16
        near = View.toward(camera(self.close.width, self.close.height, eye, spot,
                                  math.degrees(2.0 * math.atan(0.5 * CROP / dist(eye, spot)))).lens, eye, spot)
        only = Lamp(gear.beam, gear.lumens[0], as_array(alone.picture(self.shown.eye)))
        for j, (words, lit) in enumerate((("First projector alone", [only]), ("With the second", lamps))):
            y = BAR + 50 + j * (h + 62)
            page.write(words + f", {100 * CROP:.0f} cm of the wall", x, y - 16, 26, TEXT, 500)
            page.put(self.close.photograph(near, self.room, lit, [reader], exposure=BRIGHT), x, y, w, h)
            page.frame(x, y, w, h, GRID if j == 0 else GREEN, 2)
        graph.draw(page)
        graph.line(page, away, BLUE, 4)
        graph.now(page, away[-1][0])
        y = MAIN[1] + MAIN[3] + 70
        if self.pulled:
            page.figure("dark", "is the second picture at once", 40, y, ORANGE)
            page.lines("Nobody knows where the glass is, so nothing may go through it. The first picture has filled "
                       "the hole.", 40, y + 90, 690, 26, QUIET)
        else:
            page.figure("sharp" if there else "on its way", f"on the {name}", 40, y, GREEN if there else ORANGE)
            page.figure(f"{self.numbers['sharper']:.1f} x", "as sharp as the first alone", 400, y)
            page.lines("The gaze is made up, and off by 4° as from a webcam a metre away. The true one is a secret.",
                       40, y + 90, 690, 26, QUIET)
        self.reel.add(page)
        for share, what in ((0.13, "sharp"), (0.95, "cable_pulled")):
            if k == round(share * frames):
                self.reel.still(page, what)

    def ring(self, view: View, at: Vec, radius: float, colour: tuple[int, int, int]) -> None:
        """A circle on the large photograph, cut off at its edges. ``radius`` is a share of the distance."""
        got = view.pixel(at)
        if got:
            page = self.page
            r = view.lens.fx * radius / page.k
            x, y = MAIN[0] + got[0] / page.k, MAIN[1] + got[1] / page.k
            points = [(min(MAIN[0] + MAIN[2], max(MAIN[0], x + r * math.cos(a))),
                       min(MAIN[1] + MAIN[3], max(MAIN[1], y + r * math.sin(a))))
                      for a in (2.0 * math.pi * k / 48 for k in range(48))]
            page.path(points, colour, 3, True)

    def end(self) -> None:
        n, page = self.numbers, self.page
        page.clear()
        page.titles(TITLE, "python -m demos.render_video_showcase")
        rows = ((f"{n['sharper']:.1f} x", "as sharp where they look, with two ordinary projectors and a mirror", GREEN),
                (f"{100 * n['on_target']:.0f}%", "of the time the sharp part was where they looked, jumps included",
                 TEXT),
                ("2.3 x", "as sharp and 8.9 x the light: calculated for a pair in the crown, with a finer first one",
                 TEXT))
        for j, (value, words, colour) in enumerate(rows):
            page.write(value, 420, 320 + 130 * j, 72, colour, 600, "right")
            page.write(words, 470, 315 + 130 * j, 32, TEXT)
        page.path([(170, 690), (1750, 690)], GRID, 2)
        page.lines("No mirror has moved yet. From a sofa no webcam can tell where eyes point; there, the page's own "
                   "details steer the sharp part. docs/TWO_PROJECTORS.md", 170, 750, 1580, 30, QUIET)
        for _ in range(round(4.0 * self.size.rate / self.size.haste)):
            self.reel.add(page)

    def geometry(self) -> None:
        """What the second projector gains, reckoned from where both really stand."""
        rig, wall = self.rig, self.rig.wall
        self.numbers["sharper"] = self.second.sharper(rig)
        pair = self.second.pair(rig)
        seen = pair.mirror.mirrored(pair.narrow, *pair.mirror.aim(pair.narrow, self.middle))
        across = [wall.meet(seen.origin, seen.ray(x, 0.5 * seen.height)) for x in (0.0, float(seen.width))]  # type: ignore[union-attr]
        assert across[0] and across[1]
        self.numbers["patch_cm"] = 100 * dist(across[0], across[1])


def film(reel: Reel) -> dict[str, float]:
    f = TwoProjectors(reel)
    f.geometry()
    f.begin()
    f.around()
    f.reading()
    f.end()
    return f.numbers
