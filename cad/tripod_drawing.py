"""The sheet of G1 v1.3-H's tripod: folded and open, the spring inside a leg, and the catch. Every outline is cut from
the CAD.

    python3 -m cad.tripod --draw     # writes docs/figures/g1-v1.3-H_tripod.svg
"""

from __future__ import annotations

import math
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path

from sim import tripod as model
from sim.figures import Svg, png_bytes

from . import tripod as legs
from .kernel import Solid, box
from .three_fin_drawing import GREEN, GREY, INK, MINT, ORANGE, PALE
from .views import bounds, linear, looking, section_loops, shade

OUT = Path(__file__).parents[1] / "docs/figures/g1-v1.3-H_tripod.svg"
D, OPEN = legs.D, legs.OPEN
STEEL, ALU, DARK = "#6c7a86", "#aab6bf", "#2b3138"
COLOURS = {"collar": ALU, "sleeve": ORANGE, "forks": ALU, "legs": "#54708a", "feet": DARK, "struts": ALU,
           "hooks": STEEL, "toe": GREEN, "pins": STEEL, "springs": "#7d8a94", "cords": "#1d9a6c", "rest": DARK,
           "spine_tube": "#dfe5e8", "ferrule": "#9aa7b0", "tip_ring": DARK}
SHOWN = ("collar", "sleeve", "forks", "legs", "feet", "struts", "hooks", "toe", "pins", "rest", "spine_tube", "ferrule",
         "tip_ring")
TOP = 715.0  # mm: how much of the shaft is shown
# Picture -> legs' angle, from where, window in mm (left, right, low, high), mm per pixel.
PICTURES = {"folded": (0.0, (0.9, -1.0, 0.28), (-66.0, 66.0, -24.0, 690.0), 0.62),
            "open": (OPEN, (0.9, -1.0, 0.36), (-500.0, 480.0, -250.0, 660.0), 0.86),
            "close": (OPEN, (-0.62, 0.78, 0.62), (-92.0, 92.0, 52.0, 222.0), 0.30)}


def item(name: str, t: float, press: float = 0.0) -> Solid:
    solid = legs.place(name, t if name in legs.MOVES else 0.0, press if name in ("hooks", "toe") else 0.0)
    return solid & box((-60.0, -60.0, -5.0), (60.0, 60.0, TOP)) if name == "spine_tube" else solid


def picture(name: str) -> tuple[int, int, bytes]:
    """One panel, shaded."""
    t, way, (x0, x1, y0, y1), pixel = PICTURES[name]
    parts = [(item(i, t).mesh(), linear(COLOURS[i]), 1.0) for i in SHOWN]
    view = looking(way)
    w, h, pixels = shade(parts, view, pixel)
    lo, hi = bounds([m for m, _, _ in parts], view)
    left, top = round((x0 - lo[0]) / pixel), round((hi[1] - y1) / pixel)
    wide, tall = round((x1 - x0) / pixel), round((y1 - y0) / pixel)
    out = []
    for row in range(top, top + tall):
        out += [pixels[row * w + col] if 0 <= row < h and 0 <= col < w else (1.0, 1.0, 1.0)
                for col in range(left, left + wide)]
    return wide, tall, png_bytes(wide, tall, out)


class Panel:
    """A picture on the sheet, and where a point of the staff lies in it."""

    def __init__(self, s: Svg, name: str, drawn: tuple[int, int, bytes], x: float, y: float, k: float):
        _, way, (self.left, right, low, self.high), _ = PICTURES[name]
        self.s, self.view, self.x, self.y, self.k = s, looking(way), x, y, k
        s.image(x, y, round(k * (right - self.left), 1), round(k * (self.high - low), 1), drawn[2])

    def at(self, p) -> tuple[float, float]:
        u, v = self.view.flat(p)
        return self.x + self.k * (u - self.left), self.y + self.k * (self.high - v)

    def name(self, p, tx: float, ty: float, *words: str) -> None:
        pointer(self.s, *self.at(p), tx, ty, *words)


def pointer(s: Svg, x: float, y: float, tx: float, ty: float, *words: str) -> None:
    """A label at ``tx, ty`` with a line to the point it names."""
    after = tx >= x
    s.line(x, y, tx + (-4 if after else 4), ty - 5, INK, 1)
    s.circle(x, y, 2.4, INK)
    for k, word in enumerate(words):
        s.text(tx, ty + 19 * k, word, 16 if k == 0 else 15, INK if k == 0 else GREY, "start" if after else "end",
               "600" if k == 0 else "normal", halo=True)


def around(degrees: float, r: float, z: float) -> tuple[float, float, float]:
    return (r * math.cos(math.radians(degrees)), r * math.sin(math.radians(degrees)), z)


def outline(name: str, t: float, press: float, turn: float, at: float, window) -> str:
    """An item cut by the plane ``at`` beside a leg or the catch, as an SVG path in mm."""
    c, n = math.cos(math.radians(turn)), math.sin(math.radians(turn))
    solid = item(name, t, press).transform(((c, n, 0.0, 0.0), (-n, c, 0.0, 0.0), (0.0, 0.0, 1.0, 0.0)))
    x0, x1, z0, z1 = window
    half = solid & box((x0, at, z0), (x1, at + 80.0, z1))
    loops = section_loops(half.mesh(), 1, at) if half else []
    return " ".join("M" + " L".join(f"{x:.2f},{-z:.2f}" for x, _, z in loop) + " Z" for loop in loops)


def cut(job: tuple) -> list[tuple[str, str]]:
    names, t, press, turn, at, window = job
    return [(n, d) for n in names if (d := outline(n, t, press, turn, at, window))]


LEG_CUT = ("spine_tube", "sleeve", "collar", "forks", "legs", "springs", "cords", "pins")
CATCH_CUT = ("spine_tube", "sleeve", "collar", "pins", "hooks", "toe")
FOLDED_WINDOW, OPEN_WINDOW = (14.0, 62.0, 112.0, 372.0), (14.0, 220.0, 92.0, 232.0)
CATCH_WINDOW = (14.0, 64.0, 117.0, 197.0)
CUTS = {"folded": (LEG_CUT, 0.0, 0.0, 0.0, 0.0, FOLDED_WINDOW), "open": (LEG_CUT, OPEN, 0.0, 0.0, 0.0, OPEN_WINDOW),
        "holds": (CATCH_CUT, OPEN, 0.0, 60.0, 5.5, CATCH_WINDOW),
        "lets go": (CATCH_CUT, OPEN - 8.0, legs.PRESSED, 60.0, 5.5, CATCH_WINDOW)}


class Section:
    def __init__(self, s: Svg, drawn: list[tuple[str, str]], window, x: float, y: float, k: float):
        self.s, self.x, self.y, self.k, (self.x0, _, _, self.z1) = s, x, y, k, window
        s.parts.append(f'<g transform="translate({x - k * self.x0:.1f} {y + k * self.z1:.1f}) scale({k})">')
        for name, d in drawn:
            s.parts.append(f'<path d="{d}" fill="{COLOURS[name]}" fill-rule="evenodd" stroke="{INK}" '
                           f'stroke-width="{0.7 / k:.2f}"/>')
        s.parts.append("</g>")

    def at(self, x: float, z: float) -> tuple[float, float]:
        return self.x + self.k * (x - self.x0), self.y + self.k * (self.z1 - z)

    def name(self, x: float, z: float, tx: float, ty: float, *words: str) -> None:
        pointer(self.s, *self.at(x, z), tx, ty, *words)

    def strut(self, t: float) -> None:
        """The struts lie beside the plane of the cut, so dashed."""
        half = D["tp_strut_w"] / 2
        r, z = (1000.0 * v for v in model.CHOSEN.at(t, model.CHOSEN.arm))
        top = D["tp_sleeve_r"], legs.sleeve_at(t)
        a = math.atan2(top[0] - r, top[1] - z)
        ends = [(r, z, a + math.pi), (*top, a)]
        line = [self.at(x + half * math.sin(b + q), y + half * math.cos(b + q))
                for x, y, b in ends for q in (math.pi / 2 * (k / 8 - 1) for k in range(17))]
        self.s.path(line, INK, 1.4, close=True, dash="5 4")


def jobs(workers: int = 5) -> tuple[dict, dict]:
    with ProcessPoolExecutor(max_workers=workers) as pool:
        shaded, lines = pool.map(picture, PICTURES), pool.map(cut, CUTS.values())
        return dict(zip(PICTURES, shaded)), dict(zip(CUTS, lines))


def draw() -> None:
    pictures, cuts = jobs()
    m = model.CHOSEN
    weight = model.body(m).mass * model.G
    low, high = D["tp_low"], 1000.0 * m.folded_top
    s = Svg(1320, 1290, f"Technostaff {model.VERSION}, tripod",
            "Three spring-loaded legs, folded and open, with the spring and the catch.")
    s.rect(0, 0, 1320, 101, INK)
    s.text(42, 43, f"TECHNOSTAFF    /    {model.VERSION}    /    TRIPOD", 23, MINT, weight="700")
    s.text(42, 78, "Three spring-loaded legs that a foot pushes out", 27, "white", weight="600")
    s.text(1276, 61, "DESIGN STUDY     /     02 JAN 2027", 17, "white", "end", "600")
    for x, title in ((44, "01    Folded"), (322, "02    Open"), (880, "03    From behind and above")):
        s.text(x, 150, title, 23, GREEN, weight="700")
    for x in (298, 856):
        s.line(x, 129, x, 690, PALE, 2)

    p = Panel(s, "folded", pictures["folded"], 30, 172, 0.72)
    p.name(around(0, 46, 560), 158, 306, "Legs", "along the", "shaft")
    p.name((D["tp_sleeve_r"], -30, legs.sleeve_at(0.0) - 20), 158, 478, "Sleeve",
           f"at {legs.sleeve_at(0.0) / 10:.0f} cm")
    p.name((33, -6, low + 8), 158, 590, "Collar", f"{low / 10:.0f} cm up:", "the dock", "still fits")
    p.name(around(0, D["tp_hinge"][0] + D["tp_off"], high - 3), 158, 226, f"{high / 10:.0f} cm")

    p = Panel(s, "open", pictures["open"], 316, 190, 0.54)
    foot = around(240, D["tp_reach"], 5)
    p.name((foot[0], foot[1], 15), 350, 650, "Feet 50 cm", "from the axis")
    p.name((0, -26, legs.sleeve_at(OPEN)), 664, 430, "Sleeve pushed", f"down to {legs.sleeve_at(OPEN) / 10:.0f} cm")
    p.name((0, 0, 2), 606, 640, "Tip 5 mm", "off the floor")

    p = Panel(s, "close", pictures["close"], 872, 176, 2.3)
    z = legs.sleeve_at(OPEN)
    p.name(around(180, 48, z + 13), 1216, 196, "Pedal", "push down")
    p.name(around(60, D["tp_toe"] - 3, D["tp_pawl"][1] + 2), 992, 606, "Toe plate", "press to let go")
    p.name(around(120, 82, 142), 1150, 606, "Leg and", "two struts")

    s.line(24, 708, 1296, 708, PALE, 2)
    for x, title in ((44, "04    Cut through a leg: folded, and open"), (778, "05    The catch: holds, and lets go")):
        s.text(x, 748, title, 23, GREEN, weight="700")
    s.line(756, 728, 756, 1132, PALE, 2)

    c = Section(s, cuts["folded"], FOLDED_WINDOW, 60, 772, 1.35)
    c.strut(0.0)
    c.name(D["tp_sleeve_r"], legs.sleeve_at(0.0), 150, 800, "Strut", "beside the leg")
    spring = D["tp_hinge"][1] + D["tp_anchor"] - 40
    c.name(D["tp_hinge"][0] + D["tp_off"], min(spring, 366), 150, 876, "Spring", "inside the leg")
    c.name(D["tp_hinge"][0] + 5, D["tp_hinge"][1] + 40, 150, 1000, "Cord")
    c.name(*(a + b for a, b in zip(D["tp_hinge"], (0, 0))), 150, 1080, "Hinge")
    c = Section(s, cuts["open"], OPEN_WINDOW, 306, 850, 2.08)
    c.strut(OPEN)
    q = [1000 * v for v in m.at(OPEN, 0.150)]
    c.name(q[0], q[1], 652, 1000, "Spring")
    c.name(D["tp_hinge"][0] + D["tp_post"][0], D["tp_hinge"][1] + D["tp_post"][1], 436, 846,
           "The cord passes above the", "hinge, so it folds the leg")
    s.text(330, 1138, "Struts dashed: beside the cut", 15, GREY)

    for x, name in ((790, "holds"), (1060, "lets go")):
        c = Section(s, cuts[name], CATCH_WINDOW, x, 790, 3.9)
        if name == "holds":
            c.name(D["tp_catch_pin"][0], z + D["tp_catch_pin"][1], 928, 806, "Pin on", "the sleeve")
            c.name(D["tp_pawl"][0], D["tp_pawl"][1], 930, 1058, "Hook turns", "here")
        else:
            c.name(D["tp_toe"] - 4, D["tp_pawl"][1] - 9, 1210, 1062, "Toe", "plate")
    s.text(790, 1122, "The load pulls the hook shut", 15, GREY)
    s.text(1060, 1122, "A toe turns it away", 15, GREY)

    s.rect(24, 1150, 1272, 88, "#eff5f6", rx=9)
    stands = model.stands(m, model.legs.SLOPE)
    for x, big, small in ((49, f"{m.all_kg * 1000:.0f} g", "added to the staff"),
                          (270, f"{model.body(m).mass:.2f} kg", f"{model.VERSION}, all of it"),
                          (510, f"{stands['tip_deg']:.1f}°", "to tip, on a 3° slope"),
                          (760, f"{m.pedal(0.0):.0f} N", "first push of the foot, in the air"),
                          (1040, f"{m.catch_force(weight):.0f} N", "on the catch, standing")):
        s.text(x, 1190, big, 30, INK, weight="700")
        s.text(x, 1219, small, 16, GREY)
    s.text(44, 1268, "Drawn from the CAD  /  Forces calculated, not measured  /  Nothing built, ordered or tried", 17,
           GREY)
    s.save(OUT)
    print(f"wrote {OUT.name}", flush=True)
