"""The figures and tables of docs/AXIAL_FLASHLIGHT_MODE.md, and ``axial_flashlight.json`` with the numbers it quotes."""

from __future__ import annotations

import json
import math
import time
from collections.abc import Callable, Iterable
from pathlib import Path

from . import axial_flashlight as ax
from . import flashlight_grip as grip
from . import open_crown as oc
from .axial_flashlight import DECK_TOP, FLASH, HIGH, SCANNER, half
from .demo import finite, rounded
from .figures import AQUA, BLUE, INK, MUTED, ORANGE, SURFACE, Axes, Svg
from .holodeck_figures import OUTLINE, PALE, WALL_FILL
from .holodeck_tables import _table
from .open_crown import GEN1, MM
from .staff import aim

GLASS, METAL, LOST = "#dff3ef", "#cfcfcb", "#8d8d8a"
At = Callable[[float, float], tuple[float, float]]


# --- the crown cut open ---------------------------------------------------------------------------------------------

def _box(svg: Svg, at: At, x0: float, z0: float, x1: float, z1: float, fill: str = METAL, line: str = OUTLINE) -> None:
    svg.path([at(x0, z0), at(x1, z0), at(x1, z1), at(x0, z1)], line, 0.8, fill, close=True)


def _tray(svg: Svg, at: At, normal: float, ghost: bool = False) -> None:
    """The mirror from the side: the glass is the green edge."""
    a = math.radians(normal)
    c, s = math.cos(a), math.sin(a)
    hl = 0.5 * FLASH.mirror_long + FLASH.rim

    def corner(deep: float, along: float) -> tuple[float, float]:
        return at(-(FLASH.back + deep) * c - along * s, -(FLASH.back + deep) * s + along * c - FLASH.drop)

    lo, hi = FLASH.mirror_shift - hl, FLASH.mirror_shift + hl
    shape = [corner(0.0, lo), corner(0.0, hi), corner(FLASH.tray, hi), corner(FLASH.tray, lo)]
    if ghost:
        svg.path(shape, MUTED, 1.0, "none", close=True, dash="4 3")
        return
    svg.path(shape, INK, 0.8, "#4a4a48", close=True)
    svg.path(shape[:2], AQUA, 3.0)


def _crown(svg: Svg, at: At, window: bool = True) -> None:
    """What stands still, cut along the staff between two fins. The front is on the right."""
    for side in (-1, 1):
        x0, x1 = sorted((side * GEN1.fin.inner * math.sqrt(0.5), side * GEN1.fin.outer * math.sqrt(0.5)))
        _box(svg, at, x0, GEN1.held, x1, 92.0, "#efefec", "#d9d9d5")  # the fins stand 45 degrees beside this cut
        inner, outer = sorted((side * 45.0, side * 51.5))
        _box(svg, at, inner, -140.0, outer, -54.0)
        svg.path([at(side * x, z) for x, z in GEN1.lid], INK, 2.4)
        if not window:
            continue
        a, b = sorted((side * 50.6, side * 57.4))
        _box(svg, at, a, 62.0, b, 76.0, "#4a4a48")
        a, b = sorted((side * 58.2, side * 59.5))
        _box(svg, at, a, 62.5, b, 92.0)
        for z0, z1, more in ((92.0, 95.0, 2.0), (110.0, 113.0, 1.5)):
            a, b = sorted((side * (half(z1)[0] + more), side * 75.0))
            _box(svg, at, a, z0, b, z1)
        a, b = sorted((side * 72.0, side * 75.0))
        _box(svg, at, a, 95.0, b, 110.0)
    _box(svg, at, -31.0, -101.0, 31.0, -50.0, WALL_FILL)
    if window:
        _box(svg, at, -86.9, 92.0, -75.0, 110.0)
        _box(svg, at, -84.0, 84.2, -44.0, 101.0, "#b9b9b5")
        _box(svg, at, -71.1, 70.4, -57.1, 75.6, "#b9b9b5")
        _box(svg, at, 44.0, 113.0, 58.0, 138.0, "#4a4a48")


def _wall_rays(n: int = 9, reach: float = 138.0) -> list[list[tuple[float, float]]]:
    """The picture's middle column, traced by ``sim.staff``: scanner, mirror, and ``reach`` mm to the front. x and z."""
    optics = FLASH.staff().at(aim(0.0, 0.0))
    x0, _, z0 = optics.origin
    out = []
    for k in range(n):
        got = optics.trace(0.5 * optics.proj.width, k * optics.proj.height / (n - 1))
        if got is None:
            continue
        (x, _, z), way = got
        far = (reach / MM - x) / way[0]
        out.append([(MM * x0, MM * z0), (MM * x, MM * z), (MM * (x + far * way[0]), MM * (z + far * way[2]))])
    return out


def _light(svg: Svg, at: At, rays: list[list[tuple[float, float]]]) -> None:
    first, last = rays[0], rays[-1]
    svg.path([at(*p) for p in (*first, *reversed(last[1:]))], fill=PALE, close=True, opacity=0.55)
    for ray in rays:
        svg.path([at(*p) for p in ray], BLUE, 1.1)


def _arrow(svg: Svg, x0: float, y0: float, x1: float, y1: float, colour: str = INK) -> None:
    svg.line(x0, y0, x1, y1, colour, 1.4)
    a = math.atan2(y1 - y0, x1 - x0)
    svg.path([(x1, y1), (x1 - 8 * math.cos(a - 0.4), y1 - 8 * math.sin(a - 0.4)),
              (x1 - 8 * math.cos(a + 0.4), y1 - 8 * math.sin(a + 0.4))], colour, 1.0, colour, close=True)


def _note(svg: Svg, at: At, x: float, z: float, tx: float, tz: float, words: str, anchor: str = "start") -> None:
    """A thin line from a part to its name."""
    (a, b), (c, d) = at(x, z), at(tx, tz)
    svg.line(a, b, c, d, MUTED, 0.8)
    svg.text(c + (4 if anchor == "start" else -4), d + 4, words, 11.5, INK, anchor, halo=True)


def _from_above(svg: Svg, cx: float, cy: float, k: float) -> None:
    """The deck from above, front at the top, with the picture where it goes through."""
    def at(x: float, y: float) -> tuple[float, float]:
        return cx - k * y, cy - k * x

    svg.circle(*at(-64.1, 0.0), k * 22.8, WALL_FILL, OUTLINE, 1.2)
    svg.circle(cx, cy, k * 75.0, WALL_FILL, OUTLINE, 1.2)
    a, b = half(DECK_TOP)
    svg.path([at(x, y) for x, y in ((a, b), (a, -b), (-a, -b), (-a, b))], BLUE, 1.6, PALE, close=True)
    svg.circle(*at(-64.1, 0.0), k * 20.0, "#b9b9b5", OUTLINE, 0.8, opacity=0.8)
    for x, y in (ax.AXIAL_CAMERA[:2], ax.RANGER[:2]):
        svg.circle(*at(x, y), 5.0, "#4a4a48", SURFACE, 1.5)
    for f in GEN1.azimuths:
        svg.path([at(r * math.cos(f) - w * math.sin(f), r * math.sin(f) + w * math.cos(f))
                  for r, w in ((60.0, -1.4), (75.0, -1.4), (75.0, 1.4), (60.0, 1.4))], INK, 0.8, INK, close=True)


def draw_modes(r: dict, path: Path) -> None:
    svg = Svg(1000, 936, "One crown, two ways out for the light",
              "Two sections through the crown to scale: with the mirror in the beam the light goes to the walls, with "
              "the mirror parked beside the beam it goes straight out of the top. Below: the deck from above, and the "
              "share of the light that gets out against the direction.")
    svg.heading("The mirror swings out of the beam, and the wall projector is a flashlight",
                "The crown cut open, to scale, front on the right. The rays are traced. In flashlight mode they meet "
                "no glass after the projector's filter.")
    k = 1.56
    for cx, title, line in ((214.0, "Wall mode, 360°", "The mirror turns and tilts. The crown stands still."),
                            (716.0, "Flashlight mode", "The mirror stands 12° from upright, behind the beam.")):
        def at(x: float, z: float, cx: float = cx) -> tuple[float, float]:
            return cx + k * x, 134.0 + k * (150.0 - z)

        svg.text(cx - 190, 84, title, 13.5, INK, weight="600")
        svg.text(cx - 190, 101, line, 12, MUTED)
        _crown(svg, at)
        wall = cx < 500
        if wall:
            _light(svg, at, _wall_rays())
            _tray(svg, at, -45.0)
            _note(svg, at, 22.0, 22.0, 66.0, 50.0, "mirror")
            _note(svg, at, 0.0, -80.0, 66.0, -100.0, "projector")
            _note(svg, at, -48.0, 0.0, -84.0, 24.0, "fin", "end")
            _note(svg, at, -64.0, 90.0, -92.0, 62.0, "pan motor", "end")
            _arrow(svg, *at(108.0, 1.0), *at(150.0, 1.0), BLUE)
        else:
            rays = [[(0.0, SCANNER), (HIGH * (2 * j / 8 - 1) * (152.0 - SCANNER), 152.0)] for j in range(9)]
            _light(svg, at, rays)
            _tray(svg, at, -45.0, ghost=True)
            _tray(svg, at, FLASH.parked)
            _note(svg, at, -30.0, 10.0, -84.0, 24.0, "mirror, parked", "end")
            _note(svg, at, 54.0, 70.0, 84.0, 52.0, "ring that turns")
            _note(svg, at, 66.0, 111.5, 84.0, 92.0, "window in the deck")
            _note(svg, at, 50.0, 126.0, 84.0, 126.0, "camera, distance sensor")
            _note(svg, at, 36.0, 38.0, 84.0, 24.0, "mirror in wall mode")
            _arrow(svg, *at(0.0, 122.0), *at(0.0, 158.0), BLUE)
        svg.circle(*at(0.0, -FLASH.drop), 3.5, SURFACE, INK, 1.4)
    svg.text(24, 610, "The deck from above", 12.5, INK, weight="600")
    a, b = r["A"]["straight"]["at_deck_mm"]
    svg.text(24, 627, f"The picture is {a:.0f} × {b:.0f} mm here, and the", 12, MUTED)
    svg.text(24, 643, f"window leaves {r['A']['straight']['rim_mm']:.1f} mm of rim at its corners.", 12, MUTED)
    _from_above(svg, 210.0, 768.0, 1.36)
    svg.text(210, 772, "light", 11.5, INK, "middle")
    svg.text(210, 768 + 1.36 * 64.1 + 4, "pan motor", 11, INK, "middle")
    svg.text(24, 922, "Black dots: camera and distance sensor. Black bars: fins.", 11.5, MUTED)
    svg.text(440, 610, "Light that gets out, by direction above level", 12.5, INK, weight="600")
    axes = Axes(svg, (476, 646, 490, 220), (-40, 105), (0, 100))
    low, high = r["A"]["between_deg"]
    svg.rect(axes.px(low), axes.y, axes.px(high) - axes.px(low), axes.h, "#f3f3f0")
    axes.frame((-40, -20, 0, 20, 40, 60, 80, 90), (0, 50, 100), fmt=lambda v: f"{v:g}".replace("-", "−"))
    svg.text(axes.x + axes.w / 2, axes.y + axes.h + 38, "degrees above level, staff upright; 90 is straight up", 12,
             MUTED, "middle")
    svg.text(axes.x - 8, axes.y - 8, "%", 11.5, MUTED, "end")
    for name, colour in (("out_open", ORANGE), ("out", BLUE)):
        by = r["A"][name]
        axes.plot([float(e) for e in by], [100 * v for v in by.values()], colour)
    up = 100 * r["A"]["straight"]["out"]
    axes.plot([high, 101.5], [up, up], BLUE, 4.0)
    svg.text(axes.px(90), axes.py(up) + 20, "flashlight", 11.5, INK, "middle")
    svg.text(axes.px(90), axes.py(up) + 35, "mode", 11.5, INK, "middle")
    svg.text(axes.px(0.5 * (low + high)), axes.py(75), "neither mode:", 11.5, INK, "middle")
    svg.text(axes.px(0.5 * (low + high)), axes.py(75) + 15, "tilt the staff", 11.5, INK, "middle")
    svg.line(axes.px(-36), axes.py(24), axes.px(-31), axes.py(24), BLUE, 2.5)
    svg.text(axes.px(-30), axes.py(24) + 4, "this crown", 12, INK)
    svg.line(axes.px(-36), axes.py(12), axes.px(-31), axes.py(12), ORANGE, 2.5)
    svg.text(axes.px(-30), axes.py(12) + 4, "today's open crown", 12, INK)
    svg.save(path)


# --- three ways -----------------------------------------------------------------------------------------------------

def _fan(svg: Svg, at: At, start: tuple[float, float], ways: Iterable[tuple[float, float]], top: float,
         good: Callable[[float], bool]) -> None:
    """Rays from ``start`` by slope, up to the height ``top`` if ``good``, else grey as far as the deck."""
    for slope, blocked_at in ways:
        x0, z0 = start
        ok = good(x0 + slope * (DECK_TOP - z0))
        end = top if ok else blocked_at
        svg.path([at(x0, z0), at(x0 + slope * (end - z0), end)], BLUE if ok else LOST, 1.2, dash="" if ok else "4 3")


def draw_options(r: dict, path: Path) -> None:
    svg = Svg(1000, 560, "Three ways to let the light out along the staff",
              "Sections to one scale: a mirror that swings away, a periscope round a solid middle, and optics that "
              "steer the light about the axis.")
    svg.heading("Only an open middle lets the whole picture out of a crown 150 mm across",
                "Sections to one scale. Blue: light that gets out. Grey, dashed: light that hits something.")
    k, tops = 1.18, 118.0
    names = (("A. Hole and flip mirror", 172.0), ("B. Periscope round a solid middle", 500.0),
             ("C. Steering at the scanner, by 15°", 828.0))
    for name, cx in names:
        def at(x: float, z: float, cx: float = cx) -> tuple[float, float]:
            return cx + k * x, tops + k * (150.0 - z)

        svg.text(cx - 148, 88, name, 13, INK, weight="600")
        _crown(svg, at, window=name[0] != "B")
        slopes = [HIGH * (2 * j / 8 - 1) for j in range(9)]
        if name[0] == "A":
            _light(svg, at, [[(0.0, SCANNER), (s * (148.0 - SCANNER), 148.0)] for s in slopes])
            _tray(svg, at, FLASH.parked)
        elif name[0] == "B":
            scope, off = ax.Periscope(), r["B"]["offset_mm"]
            _box(svg, at, -scope.pod, 58.0, scope.pod, 113.0, "#b9b9b5")
            for side in (-1, 1):
                a, b = sorted((side * 72.0, side * 75.0))
                _box(svg, at, a, 80.0, b, 113.0)
            for length, x in zip((m[0] for m in r["B"]["mirrors_mm"]), (0.0, off)):
                h = 0.5 * length * math.sqrt(0.5)
                svg.path([at(x - h, -h), at(x + h, h)], AQUA, 3.0)
            for s in slopes:  # the first mirror is x = z, the second x = z + off; after both the slope is back
                hit = s * -SCANNER / (1.0 - s)
                second = hit + off / (1.0 - s)
                x_deck = off + s * scope.path(off)
                ok = scope.pod + scope.margin <= x_deck <= scope.outer
                end = 148.0 if ok else 58.0 if x_deck < scope.pod + 2 else 80.0
                at_end = second + s * (end - second + off)
                svg.path([at(0.0, SCANNER), at(hit, hit), at(second, second - off), at(at_end, end)],
                         BLUE if ok else LOST, 1.2, dash="" if ok else "4 3")
            svg.text(*at(0.0, 84.0), "motor", 11, INK, "middle")
        else:
            bend = math.tan(math.radians(15.0))
            for s in slopes:
                t = (s + bend) / (1.0 - s * bend)
                ok = t * (DECK_TOP - SCANNER) <= half(DECK_TOP)[0] + 1.5
                end = 148.0 if ok else (62.0 if t * (62.0 - SCANNER) >= 50.6 else 92.0)
                svg.path([at(0.0, SCANNER), at(t * (end - SCANNER), end)], BLUE if ok else LOST, 1.2,
                         dash="" if ok else "4 3")
            _tray(svg, at, FLASH.parked)
    b, c = r["B"], r["C"]
    lines = (
        (f"{100 * r['A']['straight']['out']:.0f}% of the light, no extra glass",
         "The mirror's own tilt motor moves it", "Motors and cable go round the hole"),
        (f"{100 * b['share']:.0f}% of the light in a 150 mm crown",
         f"All of it needs a crown {b['crown_across_mm']:.0f} mm wide",
         "Two mirrors, and one more thing to move away"),
        (f"{100 * c['steered']['high']['15']:.0f}% of the light in the short direction",
         f"A prism pair on top: {c['risley']['across']:.0f} mm, {2 * c['risley']['grams'] / 1000:.1f} kg",
         f"Half the picture's width can move by {c['crop']['0.5']['move_deg'][0]:.0f}°, for free"),
    )
    for (_, cx), words in zip(names, lines):
        for i, line in enumerate(words):
            svg.text(cx - 148, 486 + 19 * i, line, 12.5, INK if i == 0 else MUTED, weight="600" if i == 0 else "normal")
    svg.save(path)


# --- hand or fall ---------------------------------------------------------------------------------------------------

LIMIT_G, LIMIT_TURN = 0.7, 90.0  # firmware/interlock_mcu: weight_counts and swing_counts
GOOD = (("sweeps along a wall", BLUE), ("is carried level", ORANGE), ("is aimed at something else", AQUA))
LOST_ONES = (("falls out of both hands, switch stuck", BLUE), ("slips from the front hand, switch stuck", ORANGE),
             ("goes down with its holder, switch held", AQUA))


def signals(name: str, seconds: float, step: float = 0.005) -> tuple[list[float], list[float], list[float]]:
    """What the motion sensor says during a play: s, g, and degrees a second across the staff."""
    play = next(p for p in grip.PLAYS if p.name == name)
    times = [step * k for k in range(round(seconds / step) + 1)]
    felt = [play.at(t) for t in times]
    return times, [math.hypot(*f.force) for f in felt], [math.degrees(math.hypot(*f.turning[:2])) for f in felt]


def cut_at(name: str) -> float:
    """When the light goes, s: from the first reading beyond a limit, and as long as the firmware waits after that."""
    times, force, turn = signals(name, 1.0, 0.001)
    light = next((t for t, g in zip(times, force) if g < LIMIT_G), math.inf) + 0.040
    fast = next((t for t, w in zip(times, turn) if w > LIMIT_TURN), math.inf) + 0.030
    return min(light, fast)


def draw_grip(path: Path) -> None:
    svg = Svg(1000, 640, "A hand and a fall look different to the motion sensor",
              "Felt weight and turning rate during three kinds of careful aiming and three accidents with a grip "
              "switch that is stuck closed.")
    svg.heading("With its grip switch stuck, a staff lost while aiming still gives itself away in a third of a second",
                "Simulated. Upper row: the weight that the motion sensor feels. Lower row: turning across the staff.")
    for x, seconds, rows, title in ((66, 3.0, GOOD, "In good hands: the light stays on"),
                                    (566, 0.48, LOST_ONES, "Lost, and the switch does not open: dots mark light off")):
        svg.text(x - 42, 84, title, 13, INK, weight="600")
        ticks = (0, 1, 2, 3) if seconds > 1 else (0, 0.1, 0.2, 0.3, 0.4)
        upper = Axes(svg, (x, 140, 400, 160), (0, seconds), (0, 1.5))
        lower = Axes(svg, (x, 372, 400, 160), (0, seconds), (0, 200))
        svg.text(x - 42, 126, "Felt weight, g", 12, MUTED)
        svg.text(x - 42, 358, "Turning, degrees a second", 12, MUTED)
        upper.frame(ticks, (0, 0.5, 1.0, 1.5), fmt=lambda v: f"{v:g}")
        lower.frame(ticks, (0, 50, 100, 150, 200), "seconds", fmt=lambda v: f"{v:g}")
        for axes, limit, words, off in ((upper, LIMIT_G, "less than 0.7 g is a fall", 15),
                                        (lower, LIMIT_TURN, "more than 90°/s is a swing", -7)):
            svg.line(x, axes.py(limit), x + 400, axes.py(limit), MUTED, 1.5, "6 4")
            svg.text(x, axes.py(limit) + off, words, 12, INK, halo=True)
        for name, colour in rows:
            times, force, turn = signals(name, seconds)
            upper.plot(times, force, colour)
            lower.plot(times, turn, colour)
            if rows is LOST_ONES:
                t = cut_at(name)
                k = min(range(len(times)), key=lambda i: abs(times[i] - t))
                for axes, values in ((upper, force), (lower, turn)):
                    svg.circle(axes.px(t), axes.py(values[k]), 5.0, colour, SURFACE, 2.0)
        for i, (name, colour) in enumerate(rows):
            svg.line(x, 588 + 17 * i, x + 18, 588 + 17 * i, colour, 2.5)
            svg.text(x + 24, 592 + 17 * i, name, 12, INK)
    svg.save(path)


# --- clicks ---------------------------------------------------------------------------------------------------------

def _turned_plan(svg: Svg, cx: float, cy: float, k: float, room: float, turn: float) -> None:
    """The crown from above, itself turned by ``turn`` degrees, with its beam at the direction ``room``."""
    def at(r: float, a: float) -> tuple[float, float]:
        return cx - k * r * math.sin(math.radians(a)), cy - k * r * math.cos(math.radians(a))

    pan = math.radians(room - turn)
    lo, hi = oc.picture_edges(GEN1, pan)
    start = (GEN1.throw, room + 180.0)
    sx, sy = at(*start)

    def out(angle: float, length: float) -> tuple[float, float]:
        a = math.radians(room) + angle
        return sx - k * length * math.sin(a), sy - k * length * math.cos(a)

    svg.circle(cx, cy, k * 75.0, WALL_FILL, OUTLINE, 1.0)
    svg.path([(sx, sy), out(lo, 210.0), out(hi, 210.0)], fill=PALE, close=True, opacity=0.8)
    for a, b in oc.shadows(GEN1, pan):
        if b > lo and a < hi:
            svg.path([out(a, 128.0), out(a, 210.0), out(b, 210.0), out(b, 128.0)], fill="#5b5b5b", close=True)
    for f in GEN1.azimuths:
        a = math.degrees(f) + turn
        svg.path([at(60.0, a), at(75.0, a)], INK, 4.0)
    svg.path([at(75.0, turn), at(84.0, turn)], ORANGE, 4.0)


def draw_clicks(r: dict, path: Path) -> None:
    svg = Svg(1000, 470, "Turning the crown by clicks moves the fins out of a picture",
              "Plans of the crown with a fin in the picture and with the crown turned by a few clicks, and a chart of "
              "the widest upright picture by direction, with and without clicks.")
    room = 45
    wide, turn = ax.freest(room, True)
    svg.heading(f"Clicks of {ax.CLICK:g}° give every direction the picture that only front and back had",
                "From above. The crown stands still until a hand turns it, and the projector turns with it.")
    for cx, t, title in ((122.0, 0.0, "Fixed: a fin in the corner's picture"),
                         (372.0, turn, f"Turned by {abs(turn):g}°: free")):
        svg.text(cx - 98, 88, title, 12.5, INK, weight="600")
        _turned_plan(svg, cx + 34, 300.0, 0.88, float(room), t)
    svg.text(24, 424, "Orange: the crown's front mark. Grey: a fin's shadow.", 11.5, MUTED)
    axes = Axes(svg, (560, 130, 410, 230), (0, 360), (0, 45))
    svg.text(520, 88, "Widest upright 16:9 picture with no shadow in it", 12.5, INK, weight="600")
    axes.frame((), (0, 15, 30, 45), fmt=lambda v: f"{v:g}°")
    for v, name in ((0, "front"), (90, "left"), (180, "back"), (270, "right"), (360, "front")):
        svg.text(axes.px(v), axes.y + axes.h + 18, name, 11.5, MUTED, "middle")
    rooms = list(range(0, 361, 3))
    for clicks, colour in ((False, ORANGE), (True, BLUE)):
        axes.plot(rooms, [ax.freest(d % 360, clicks)[0] for d in rooms], colour)
    axes.legend((("with clicks", BLUE), ("fixed", ORANGE)))
    svg.text(axes.x + axes.w / 2, axes.y + axes.h + 40, "direction in the room", 12, MUTED, "middle")
    svg.save(path)


# --- tables ---------------------------------------------------------------------------------------------------------

def _pct(x: float, digits: int = 0) -> str:
    return f"{100 * x:.{digits}f}%"


def _signed(x: float | str) -> str:
    return f"{float(x):g}°".replace("-", "−")


def options(r: dict) -> list[str]:
    a, b, c = r["A"], r["B"], r["C"]
    return _table(["", "**A. Hole and flip mirror**", "B. Periscope", "C. Steering optics"], [
        ["Light out, in a crown 150 mm across", f"**{_pct(a['straight']['out'], 1)}**", _pct(b["share"]),
         f"{_pct(c['steered']['wide']['15'])} if the scanner bends it by 15°, or as much as A with prisms on top"],
        ["Crown that lets all of it out", "**150 mm**", f"{b['crown_across_mm']:.0f} mm",
         f"150 mm, with prisms of {c['risley']['across']:.0f} mm on top"],
        ["Mirrors after the filter", "**none**", "two", "none, but two prisms"],
        ["Largest whole 16:9 picture", "**39° × 23°**", "{:.0f}° × {:.0f}°".format(*b["crop_deg"]), "39° × 23°"],
        ["Adds to the crown", "a wider hub, a friction wheel, four rollers",
         f"{b['second_glass_g']:.0f} g of glass, its holder, and something that moves it off the wall beam",
         f"{2 * c['risley']['grams'] / 1000:.1f} kg of prisms"],
        ["Colours stay together", "**yes**", "yes", f"no: red and blue {c['risley']['dots']:.0f} dots apart"],
    ])


def aims(r: dict) -> list[str]:
    a = r["A"]
    return _table(["Direction above level", *map(_signed, a["out"])], [
        ["Today's open crown", *(_pct(v) for v in a["out_open"].values())],
        ["**This crown, wall mode**", *(_pct(v) for v in a["out"].values())]])


def far(r: dict) -> list[str]:
    return _table(["From the deck", "Picture", "White, no other light"],
                  [[f"{d} m", f"{w:.1f} × {h:.1f} m", f"{lux:.0f} lux" if lux > 2 else f"{lux:.1f} lux"]
                   for d, (w, h, lux) in r["picture"]["far"].items()])


def fine(r: dict) -> list[str]:
    c = r["C"]
    rows = [[f"Bend the light at the scanner by {float(s):g}°", f"{_pct(c['steered']['wide'][s])} of the light, or "
             f"{_pct(c['steered']['high'][s])} the short way"] for s in c["steered"]["wide"]]
    rows += [[f"Use {_pct(float(s))} of the picture's width and move it inside",
              "{:.0f}° × {:.0f}° that moves by ±{:.0f}° and ±{:.0f}°, {:.0f} × {:.0f} dots".format(
                  *v["size_deg"], *v["move_deg"], *v["dots"])] for s, v in c["crop"].items()]
    return _table(["Way", "What comes out"], rows)


def clicks(r: dict) -> list[str]:
    return _table(["Crown", "Directions with a clean picture", "Widest upright picture, average", "Worst direction"],
                  [[name, _pct(v["clear"]), f"{v['average']:.0f}°", f"{v['worst']:.0f}°"]
                   for name, v in (("Fixed", r["clicks"]["fixed"]), ("**Turned by clicks**", r["clicks"]["clicks"]))])


def stiffness(r: dict) -> list[str]:
    return _table(["Top of the crown", "Sideways, front, N/mm", "Sideways, side, N/mm", "Twist, N·m per degree"],
                  [[name[0].upper() + name[1:], f"{v['front']:.0f}", f"{v['side']:.0f}",
                    f"{math.radians(1.0) * v['twist'] / 1000:.1f}"]
                   for name, v in r["stiffness"].items() if isinstance(v, dict)])


TABLES = (options, aims, far, fine, clicks, stiffness)


def run(out: str, tables: bool = False) -> int:
    started = time.time()
    folder = Path(out)
    folder.mkdir(parents=True, exist_ok=True)
    result = rounded(finite(ax.report()))
    draw(result, folder)
    (folder / "axial_flashlight.json").write_text(json.dumps(result, indent=2, allow_nan=False) + "\n")
    if tables:
        for make in TABLES:
            print(f"\n{make.__name__}\n", *make(result), sep="\n")
    print(f"Wrote four figures and axial_flashlight.json to {folder}/ ({time.time() - started:.0f} s)")
    return 0


def draw(result: dict, folder: Path) -> None:
    draw_modes(result, folder / "axial_flashlight_modes.svg")
    draw_options(result, folder / "axial_flashlight_options.svg")
    draw_grip(folder / "axial_flashlight_grip.svg")
    draw_clicks(result, folder / "axial_flashlight_clicks.svg")
