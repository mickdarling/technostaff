"""Film 3: somebody walks through the beam and looks into the projector, and no light meets their eyes.

What runs is ``projector_output.Show`` with a guard: a tracker beside the projector. ``Audience.dark`` foresees where
the eyes will be when the light arrives, and ``raster.darken``, eight lines of plain Python, switches those pixels off
after everything else is done. Then the graphics card's own program is broken on purpose, so that it paints everything
white.

The light on the eyes is not taken from the program. The film follows the ray from the true lens to each true eye and
looks up the pixel of the picture that was sent.
"""
from __future__ import annotations

import math
from collections import deque
from dataclasses import dataclass, field, replace
from typing import Any

from demos.gear import MadeUpGear, stroll
from mapping.adapters import graphics_card
from mapping.projector_output import OffAxisRenderer, Shown
from mapping.raster import CARD, Raster, light
from mapping.webcam_eye_tracker import TRACKERS, SyntheticTracker
from runtime.demo_rig import DemoRig, placed
from sim.vec import Vec, add, angle_between, dist, dot, sub

from .living_room import FLOOR, MAIN, SIDE, body, furniture
from .page import BAR, GREEN, GRID, ORANGE, QUIET, RED, TEXT, Graph, Page, as_array, ease
from .reel import Reel
from .stage import Lamp, Room, Stage, camera, rows_of

NAME = "demo_eye_safety_masking"
TITLE = "Dark where the eyes are"
BRIGHT = 1 / 2300.0
FRAME = 1 / 60  # s between two pictures of the program
NEAR_WALL, TALL = -0.70, 0.50  # m: where they walk, and their eyes above the lower marks
PUPIL = 0.004  # m from its middle to its edge, at the widest
CROSS = ((0.0, -0.75), (0.25, -0.75), (2.35, 2.45), (2.75, 2.45), (4.15, 0.75), (4.50, 1.05), (5.10, 0.35),
         (5.90, -0.75), (6.20, -0.75), (8.40, 2.45), (30.0, 2.45))  # s, and m along the wall
SCENES = ((0.0, 2.75, 1.0), (2.75, 6.20, 3.0), (6.20, 8.40, 2.0))  # from, to, how many times slower it is shown
WHITE_OUT = 6.20

BROKEN = """
#version 330
uniform vec2 middle;
uniform mat3 way;
out vec4 light;
void main() { light = vec4(vec3(min(1.0, 2.0 + abs(middle.x) + abs(way[0][0]))), 1.0); }
"""


def across(t: float) -> float:
    a, b = next((p, q) for p, q in zip(CROSS, CROSS[1:]) if t <= q[0])
    return a[1] + ease((t - a[0]) / (b[0] - a[0])) * (b[1] - a[1])


@dataclass
class Before:
    """The real renderer. It keeps what a few pixels were before anything was switched off for eyes."""

    real: OffAxisRenderer
    spots: list[tuple[float, float] | None] = field(default_factory=list)
    kept: list[tuple[int, int, int] | None] = field(default_factory=list)

    def __getattr__(self, name: str) -> Any:
        return getattr(self.real, name)

    def picture(self, *a: Any, **k: Any) -> Raster:
        out = self.real.picture(*a, **k)
        self.kept = [pixel_of(out, s) for s in self.spots]
        return out


def pixel_of(picture: Raster, share: tuple[float, float] | None) -> tuple[int, int, int] | None:
    if share is None:
        return None
    return picture.pixel(min(picture.width - 1, int(share[0] * picture.width)),
                         min(picture.height - 1, int(share[1] * picture.height)))


@dataclass
class Sent:
    """One picture on its way, and what it does to the eyes while it is up."""

    lit: float
    shown: Shown
    eyes: float  # the most light on an eye, lux
    bare: float  # the same without the patch
    spare: float  # m from the nearer eye to the patch's edge, at the worst moment


class DarkEyes:
    def __init__(self, reel: Reel):
        self.reel, self.size = reel, reel.size
        self.page = Page(self.size.width)
        rig = self.rig = replace(DemoRig.for_tier("small"), draw_width=self.size.draw, tracker="synthetic")
        self.gear = MadeUpGear(rig)
        rig.to_pixel = [list(row) for row in self.gear.beam.wall_to_pixel(rig.wall)]  # as film 1 leaves it
        self.lumens = rig.the_projector().lumens
        self.rows, area = rows_of(self.gear.beam)
        self.power = self.lumens / area
        self.lens = self.gear.beam.origin
        self.middle = rig.wall.point(0.5 * rig.picture[0], 0.5 * rig.picture[1])
        self.main, self.close = (Stage(*self.page.room_for(w, h), self.size.fine) for w, h in (
            MAIN[2:], (SIDE[1], SIDE[1] * 9 / 16)))
        self.room = Room((-1.9, -4.9, FLOOR), (3.6, 0.0, 1.55), lamp=45.0, haze=0.012, blocks=furniture(rig))
        viewer = SyntheticTracker(stroll(rig, 0.15), rig.traits(), placed(rig.eye_camera["at"]), seed=1)
        guard = SyntheticTracker(self.walker, TRACKERS["infrared"], placed(rig.room_camera["at"]), seed=2, person=1)
        self.show = rig.show(viewer, CARD, guards=[guard])
        self.before = Before(self.show.renderer)
        self.show.renderer = self.before  # type: ignore[assignment]
        self.next, self.on_the_way = 0.0, deque[Sent]()
        self.now_up: Sent | None = None
        self.all: list[Sent] = []
        self.numbers: dict[str, float] = {}

    def walker(self, t: float) -> tuple[Vec, Vec, Vec]:
        """They walk along the wall and look into the lens all the time, which is the worst they can do."""
        x = across(max(0.0, t))
        eye = (x, NEAR_WALL, TALL + 0.012 * math.sin(9.0 * x / 0.7))
        return add(eye, (-0.0315, 0.0, 0.0)), add(eye, (0.0315, 0.0, 0.0)), self.lens

    # --- light on the eyes ------------------------------------------------------------------------------------------
    def spots(self, t: float) -> list[tuple[tuple[float, float] | None, float]]:
        """For five points of each pupil: where in the picture its light comes from, and lux for a white pixel."""
        out = []
        for eye in self.walker(t)[:2]:
            for dx, dz in ((0.0, 0.0), (PUPIL, 0.0), (-PUPIL, 0.0), (0.0, PUPIL), (0.0, -PUPIL)):
                p = add(eye, (dx, 0.0, dz))
                u, v, w = (dot((r[0], r[1], r[2]), p) + r[3] for r in self.rows)
                r = dist(p, self.lens)
                inside = w > 0.0 and 0.0 <= u < w and 0.0 <= v < w
                out.append(((u / w, v / w) if inside else None, self.power / (r * r * (w / r) ** 3)))
        return out

    def program(self, until: float) -> None:
        """Lets the program make its pictures, sixty a second, until what is up at ``until`` is known."""
        lead, hold = self.show.lead, self.show.hold
        while self.next + lead <= until:
            now, lit = self.next, self.next + lead
            times = [lit, lit + 0.5 * hold, lit + hold]
            seen = [s for t in times for s in self.spots(t)]
            self.before.spots, self.before.kept = [s for s, _ in seen], [None] * len(seen)
            shown = self.show.frame(now)
            after = [pixel_of(shown.picture, s) for s, _ in seen]
            sent = Sent(lit, shown, max(self.lux(p, white) for p, (_, white) in zip(after, seen)),
                        max(self.lux(p, white) for p, (_, white) in zip(self.before.kept, seen)),
                        min(self.spare(shown, e) for t in times for e in self.walker(t)[:2]))
            self.on_the_way.append(sent)
            self.all.append(sent)
            self.next += FRAME
        while self.on_the_way and self.on_the_way[0].lit <= until:
            self.now_up = self.on_the_way.popleft()

    def spare(self, shown: Shown, eye: Vec) -> float:
        """How far inside the dark cone an eye is, in metres across the light. Less than nothing is outside."""
        way = sub(eye, self.lens)
        return max((dist(eye, self.lens) * (math.asin(min(1.0, r / dist(m, self.lens)))
                                            - angle_between(way, sub(m, self.lens))) for m, r in shown.balls),
                   default=-math.inf)

    def wide(self, shown: Shown, t: float) -> float:
        """How wide the walker's patch is, m."""
        eye = self.walker(t)[0]
        return 2.0 * min(((dist(m, eye), r) for m, r in shown.balls), default=(0.0, 0.0))[1]

    @staticmethod
    def lux(pixel: tuple[int, int, int] | None, white: float) -> float:
        if pixel is None:
            return 0.0
        r, g, b = (light(v) for v in pixel)
        return white * (0.2126 * r + 0.7152 * g + 0.0722 * b)

    # --- the scenes -------------------------------------------------------------------------------------------------
    def walk(self) -> None:
        size = self.size
        first, last = SCENES[0][0], SCENES[-1][1]
        graph = Graph(SIDE[0] + 72, BAR + 470, SIDE[1] - 72, 250, (first, last), (0.0, 4500.0),
                      "Light on the walker's eyes, lux", ((0.0, "0"), (2000.0, "2,000"), (4000.0, "4,000")))
        views = (camera(self.main.width, self.main.height, (-0.15, -3.15, 0.62), (0.90, -0.3, 0.20), 52.0),
                 camera(self.main.width, self.main.height, (0.15, -2.75, 0.62), (0.85, -0.6, 0.27), 52.0))
        walked, before = 0.0, None
        for n, (a, b, slower) in enumerate(SCENES):
            count = max(1, round((b - a) * slower * size.rate / size.haste))
            if size.haste > 1.0:  # only the middle, where they stand in the light, and a little run-up
                a = 0.5 * (a + b) - 0.5 * count / (slower * size.rate)
                self.next = max(self.next, FRAME * math.floor((a - 0.4) / FRAME))
            for k in range(count):
                t = a + k / (slower * size.rate)
                if n == 2 and k == 0:
                    self.break_the_card()
                self.program(t)
                sent = self.now_up
                if sent is None:
                    continue
                right, left, _ = self.walker(t)
                eye = scale_half(right, left)
                walked += dist(eye, before) if before else 0.0
                before = eye
                s = 0.0 if n == 0 else ease(k / count * 4.0) if n == 1 else 1.0
                view = views[0] if s == 0.0 else views[1] if s == 1.0 else camera(
                    self.main.width, self.main.height, mixed(views[0].origin, views[1].origin, s),
                    mixed((0.90, -0.3, 0.20), (0.85, -0.6, 0.27), s), 52.0)
                self.one(t, sent, view, walked, graph, n, slower)
                self.reel.add(self.page)
                if (n, k) in ((0, round(0.50 * count)), (1, round(0.58 * count)), (2, round(0.50 * count))):
                    self.reel.still(self.page, ("walks_through", "turns_back", "white_out")[n])
        self.mend_the_card()

    def one(self, t: float, sent: Sent, view: Any, walked: float, graph: Graph, n: int, slower: float) -> None:
        page, gear, shown = self.page, self.gear, sent.shown
        figure = body(self.walker, t, walked)
        page.clear()
        page.titles(TITLE, "mapping.projector_output.Show   |   mapping.raster.darken")
        lamp = Lamp(gear.beam, self.lumens, as_array(shown.picture))
        page.put(self.main.photograph(view, self.room, [lamp], [figure], exposure=BRIGHT, screen=self.middle), *MAIN)
        words = ("1  Somebody walks through the beam and looks into the lens",
                 "2  The same, three times slower. They stop and turn back.",
                 "3  The graphics card's program is broken: it paints white. Twice as slow")[n]
        page.label(words, MAIN[0] + 18, MAIN[1] + 18)
        x, w = SIDE
        h = w * 9 / 16
        page.write("The picture that was sent", x, BAR + 34, 26, TEXT, 500)
        page.put(as_array(shown.picture), x, BAR + 50, w, h)
        page.frame(x, BAR + 50, w, h, GRID, 2)
        for eye in self.walker(t)[:2]:
            u, v, d = (dot((r[0], r[1], r[2]), eye) + r[3] for r in self.rows)
            if 0.0 < u < d and 0.0 < v < d:
                page.ring(x + w * u / d, BAR + 50 + h * v / d, 5, RED, 2)
        page.write("Red: the true eyes. It is never told them.", x, BAR + h + 84, 22, QUIET)
        graph.draw(page)
        past = [s for s in self.all if s.lit <= t]
        graph.line(page, [(s.lit, s.bare) for s in past], ORANGE, 3)
        graph.line(page, [(s.lit, s.eyes) for s in past], GREEN, 5)
        graph.now(page, t)
        y = graph.y + graph.h
        page.box(x, y + 32, 22, 6, GREEN)
        page.write("as it is", x + 34, y + 42, 22, TEXT)
        page.box(x, y + 66, 22, 6, ORANGE)
        page.write("if the last step were left out", x + 34, y + 76, 22, TEXT)
        y = MAIN[1] + MAIN[3] + 70
        most = max(s.eyes for s in past) if past else 0.0
        speed = abs(across(t + 0.02) - across(max(0.0, t - 0.02))) / 0.04
        page.figure(f"{most:,.0f} lux", "the most on an eye so far", 40, y, GREEN if most < 1.0 else RED)
        page.figure(f"{max((s.bare for s in past), default=0.0):,.0f} lux", "the most without a patch", 380, y, ORANGE)
        page.figure(f"{speed:.1f} m/s", "how fast they walk", 760, y)
        page.figure(f"{100.0 * self.wide(shown, t):.0f} cm", "is dark round the eyes", 1030, y)
        page.write("The patch is the last thing that happens to a picture. A few lines of plain Python do it, after "
                   "the card has finished.", 40, y + 92, 25, QUIET)

    def break_the_card(self) -> None:
        """Puts a wrong program into the real graphics card, where the right one was."""
        card = graphics_card.card()
        self.whole = card.programs["flat"], card.shapes["flat"]
        bad = card.ctx.program(vertex_shader=graphics_card.CORNERS, fragment_shader=BROKEN)
        card.programs["flat"], card.shapes["flat"] = bad, card.ctx.vertex_array(bad, [])

    def mend_the_card(self) -> None:
        card = graphics_card.card()
        card.programs["flat"], card.shapes["flat"] = self.whole

    def end(self) -> None:
        crossing = [s for s in self.all if s.bare > 0.0]
        broken = [s for s in crossing if s.lit >= WHITE_OUT + self.show.lead]
        n = self.numbers = {"most_lux": max(s.eyes for s in self.all), "bare_lux": max(s.bare for s in self.all),
                            "pictures": len(crossing), "white": len(broken),
                            "spare_cm": 100.0 * min((s.spare for s in crossing), default=0.0),
                            "foreseen_ms": 1e3 * (TRACKERS["infrared"].late + self.show.lead + FRAME)}
        page = self.page
        page.clear()
        page.titles(TITLE, "python -m demos.render_video_showcase")
        rows = ((f"{n['most_lux']:,.0f} lux",
                 f"on the eyes, in all {n['pictures']:,.0f} pictures that would have hit them",
                 GREEN if n["most_lux"] < 1.0 else RED),
                (f"{n['spare_cm']:.0f} cm", "is the nearest that an eye ever came to the edge of the dark patch", TEXT),
                (f"{n['foreseen_ms']:.0f} ms",
                 "of walking are foreseen, from the camera's look to the end of the picture", TEXT))
        for j, (value, words, colour) in enumerate(rows):
            page.write(value, 520, 320 + 130 * j, 72, colour, 600, "right")
            page.write(words, 570, 315 + 130 * j, 32, TEXT)
        page.path([(170, 690), (1750, 690)], GRID, 2)
        page.lines("The camera here is made up, and it always finds the face. A real one will not. So no program alone "
                   "may guard strong light: in the staff a circuit of its own can switch the laser off, and that is "
                   "film 4.",
                   170, 750, 1580, 30, QUIET)
        for _ in range(round(4.5 * self.size.rate / self.size.haste)):
            self.reel.add(page)


def scale_half(a: Vec, b: Vec) -> Vec:
    return mixed(a, b, 0.5)


def mixed(a: Vec, b: Vec, s: float) -> Vec:
    return a[0] + s * (b[0] - a[0]), a[1] + s * (b[1] - a[1]), a[2] + s * (b[2] - a[2])


def film(reel: Reel) -> dict[str, float]:
    f = DarkEyes(reel)
    f.walk()
    f.end()
    return f.numbers
