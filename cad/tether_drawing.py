"""Render the v1.4-H joint directly from the CAD solids, with a schematic of the detached state."""
from __future__ import annotations

import json

from sim.figures import Svg, png_bytes

from . import tether as t
from .scad import Program
from .views import linear, looking, shade

INK, TEXT, LINE = "#112d42", "#405c6b", "#d6e3e7"
TEAL, MINT, RED = "#006e63", "#b5f1db", "#bd4621"
FIG = t.ROOT / "docs/figures/g1-v1.4-h.svg"


def release(s, x, slide, lift):
    p = Program(t.ROOT / "cad/scad/tether_joint.scad", {"withdraw": slide, "lift": lift})
    colours = ("#486a81", "#364552", "#9caec2", "#149584", "#364552", "#ed7030")
    solids = p.pieces()
    # The two components of the bottom band (ring and alignment dog) may be joined by the evaluator.
    extra = len(solids) - len(colours)
    colours = (colours[0],) * extra + colours
    parts = [(body.mesh(), linear(c), 1) for body, c in zip(solids, colours)]
    w, h, pixels = shade(parts, looking((-0.8, -1, 0.58)), 0.23, margin=2)
    k = min(235 / w, 218 / h)
    s.image(x - w*k/2, 175 + (218 - h*k)/2, w*k, h*k, png_bytes(w, h, pixels))


def system(s):
    # Vertical scale of the detached staff and head is 400 px/m. Spread the parts for visibility.
    x, tip, k = 272, 708, 400
    boundary = tip - t.SPLIT*k
    s.line(54, tip, 523, tip, LINE, 2)
    s.rect(x-11, boundary, 22, tip-boundary, INK, rx=3)
    for z in t.D["sp_z"]:
        for a in (-15, -8, 0, 8, 15):
            s.rect(x+a-2, tip-(z+140)*0.4, 4, 48, "#72919e", rx=2)
    s.rect(x-16, boundary, 32, 9, TEXT)
    s.rect(x-9, boundary-7, 18, 7, "#94b0bd")
    for dx in (-200, 200, 38):
        s.line(x, tip-62, x+dx, tip-5, INK, 7)
        s.line(x+dx-7, tip-4, x+dx+7, tip-4, TEAL, 8)
    s.rect(x-14, tip-75, 28, 20, TEXT, rx=4)
    s.text(54, 252, "Base stays planted", 20, TEAL, weight="700")
    s.text(54, 276, "Battery + compute", 16, TEXT)
    s.text(54, 298, "Cooling + tripod", 16, TEXT)
    s.line(199, 290, 245, 312, TEXT)
    # The grip is shown translated to the side, with its stop at the top.
    h, bottom = 444, 464
    s.rect(h-12, bottom-200, 24, 200, INK, rx=3)
    s.rect(h-18, bottom-75, 36, 63, TEAL, rx=6)
    s.rect(h-22, bottom-55, 44, 6, "#48b8a4", rx=2)
    s.rect(h-18, bottom-9, 36, 9, TEAL)
    s.circle(h-13, bottom-85, 5, RED)
    s.rect(h-17, bottom-145, 34, 50, TEXT, rx=4)
    for i in range(3):
        s.circle(h+11*(i-1), bottom-119, 4, INK, "#ffffff", 1)
    s.rect(h-24, bottom-205, 48, 63, INK, rx=4)
    for a in range(-18, 19, 6):
        s.line(h+a, bottom-191, h+a, bottom-154, "#80a6b6", 2)
    for a in (-27, 0, 27):
        s.line(h+a, bottom-209, h+a, bottom-269, TEXT, 3)
    s.line(h-10, bottom-220, h+9, bottom-253, TEAL, 6)
    s.rect(h-43, bottom-278, 86, 10, INK, rx=3)
    s.rect(h-32, bottom-213, 64, 8, TEXT, rx=2)
    s.text(50, 414, "Grip lifts with", 19, TEAL, weight="700")
    s.text(50, 438, "controls, stop,", 17, TEXT)
    s.text(50, 461, "cameras and crown", 17, TEXT)
    s.line(204, 460, 231, 477, TEXT)
    s.line(231, 477, 401, 477, TEXT)
    s.line(401, 477, 422, 451, TEXT)
    s.parts.append('<path d="M444 464 C454 590 424 675 309 548" stroke="#bd4621" fill="none" stroke-width="4"/>')
    s.rect(231, 525, 82, 46, "#fff1e9", RED, 1.5, rx=6)
    for a in (253, 291):
        s.circle(a, 548, 10, "#d57a53")
    s.parts.append('<path d="M262 537 C233 515 233 581 262 559 L282 537 C311 515 311 581 282 559 Z" '
                   'fill="none" stroke="#a53b19" stroke-width="2.5"/>')
    s.text(54, 539, "Manual payout", 18, RED, weight="700")
    s.text(54, 564, "0.40 m above tip", 16, TEXT)
    s.line(188, 549, 225, 549, RED)
    s.text(352, 631, "USB-C  /  2 m", 17, RED, weight="600")
    s.text(54, 752, "Schematic  ·  legs deployed before release", 17, TEXT)


def draw():
    r = json.loads(FIG.with_suffix(".json").read_text())
    s = Svg(1360, 862, "Technostaff G1 v1.4-H", "Detached crown and grip next to the base, with three CAD views.")
    s.rect(0, 0, 1360, 100, INK)
    s.text(44, 41, "TECHNOSTAFF    /    G1 v1.4-H", 22, MINT, weight="700")
    s.text(44, 77, "Lift the grip and crown together", 30, "white", weight="700")
    s.text(1312, 60, "TETHER STUDY     /     02 JAN 2027", 17, "white", "end", "600")
    s.line(550, 130, 550, 766, LINE, 2)
    s.text(45, 151, "01    Detached configuration", 22, TEAL, weight="700")
    s.text(588, 151, "02    Joint motion   /   CAD", 22, TEAL, weight="700")
    system(s)
    for i, (move, lift, name) in enumerate(((0, 0, "Seated"), (40, 0, "Slide keeper 40 mm"),
                                            (40, 22, "Lift grip 22 mm"))):
        x = 695 + 254*i
        release(s, x, move, lift)
        s.text(x, 416, name, 18, INK, "middle", "700")
    s.text(588, 459, "Orange keeper retains both bands. The pilot stays on the base.", 17, TEXT)
    s.text(588, 486, "The collar occupies 44 mm of the 61.5 mm gap below the grip.", 17, TEXT)
    s.line(586, 513, 1316, 513, LINE, 2)
    s.text(588, 559, "03    Estimated loads and reach", 22, TEAL, weight="700")
    mid = r["nominal"]
    for x, val, name in [(588, mid["hand_kg"], "kg in hand"), (836, mid["base_kg"], "kg on tripod"),
                         (1085, r["payout"]["reach_m"]["1.2"], "m sideways reach")]:
        s.text(x, 623, f"{val:.2f}", 42, INK, weight="700")
        s.text(x, 651, name, 17, TEXT)
    s.text(588, 704, f'Balance sits {mid["above_hook_mm"]} mm above the hand. Keep the grip upright.', 18, INK)
    s.text(588, 737, "Reach assumes a 1.2 m grip height and 0.5 m reserved for routing and slack.", 17, TEXT)
    s.rect(0, 793, 1360, 69, "#eef5f6")
    s.text(44, 835, "Cold fit only   /   Secondary latch, cable flex, electronics and load strength remain unverified.",
           18, TEXT, weight="600")
    s.save(FIG)


if __name__ == "__main__":
    draw()
