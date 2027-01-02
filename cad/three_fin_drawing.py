"""Dimensioned G1 v1.3 card. Run python3 -m cad.three_fin_drawing."""
from __future__ import annotations

import math

from sim.figures import Svg

from . import cam_crown as cam
from . import three_fin as model
from .kernel import box
from .views import section_loops

D = model.D
OUT = model.ROOT.parent / "docs/figures/g1-v1.3.svg"
INK, GREY, PALE = "#132d42", "#456171", "#d7e4ea"
GREEN, MINT, ORANGE = "#006f65", "#b6f0da", "#c54d22"


def plan(s: Svg):
    x, y = 232, 367

    def xy(a, r):
        return x + r * math.cos(a), y - r * math.sin(a)

    s.circle(x, y, 151, "none", PALE, 1, dash="5 5")
    s.circle(x, y, 122, "none", PALE, 18)
    a = model.HEAD.azimuths[0]
    s.path([(x, y)] + [xy(a * i / 40, 151) for i in range(-40, 41)], GREEN, 1, MINT, True)
    for angle, fin in model.HEAD.standing:
        cable = fin == model.HEAD.cable
        s.line(*xy(angle, 101), *xy(angle, 151), ORANGE if cable else INK, 8)
        s.text(*xy(angle, 174), f"{math.degrees(angle):.0f}°", 16, INK, "middle", "600")
    s.text(107, 397, "Cable", 16, ORANGE, "middle", "600")
    s.line(x - 15, y, x + 165, y, GREEN, 1.5, "5 4")
    s.circle(x, y, 6, GREEN)
    s.text(319, 354, "120°", 23, GREEN, "middle", "700")
    s.text(319, 390, "FRONT", 14, GREEN, "middle", "700")
    s.text(232, 567, "First shadow at ±22°", 21, INK, "middle", "700")
    s.text(232, 595, "G1 v1.2 reached ±9° in the same test", 16, GREY, "middle")


def section(s: Svg):
    # A true XZ cut through the assembly, including the rear cable fin in the plane of the cut.
    x, y, k = 659, 393, 1.81
    for item, colour in (("crown_neck", GREY), ("crown_lid", INK), ("crown_cable_fin", ORANGE),
                         ("cam_hub", GREY), ("cam_deck", INK), ("cam_ring", INK), ("cam_panes", GREEN),
                         ("cam_yoke", GREY), ("cam_cradle", INK), ("cam_tray", GREY),
                         ("cam_mirror", ORANGE), ("projector", PALE)):
        part = (model.fixed(item) if item in ("cam_hub", "cam_deck", "crown_neck", "crown_cable_fin")
                else cam.place(item, cam.PARK))
        half = part & box((-150, 0, D["tilt_z"] - 80), (150, 150, D["tilt_z"] + 140))
        if half:
            loops = section_loops(half.mesh(), 1, 0)
            data = " ".join("M" + " L".join(f"{x+k*a:.2f},{y-k*(c-D['tilt_z']):.2f}" for a, b, c in loop)
                            + " Z" for loop in loops)
            if data:
                s.parts.append(f'<path d="{data}" fill="{colour}" fill-rule="evenodd" '
                               f'stroke="{INK}" stroke-width=".6"/>')
    src = y + k * D["pivot_drop"]
    w = 0.9 * cam.HIGH * (src - 195)
    s.path([(x, src), (x-w, 195), (x+w, 195)], fill=MINT, close=True, opacity=0.65)
    s.line(x, src, x, 191, GREEN, 3)
    s.path([(x-7, 202), (x, 189), (x+7, 202)], GREEN, 3)
    s.text(708, 307, "Annulus", 17, INK, weight="600")
    s.line(698, 298, 751, 237, GREY, 1)
    s.line(631, 379, 586, 346, ORANGE, 1.5)
    s.text(579, 326, "Mirror", 15, ORANGE, "middle", "600")
    s.text(x, 567, "90% width × 90% height", 21, INK, "middle", "700")
    s.text(x, 595, "Forward park  ·  1,681 points clear", 16, GREY, "middle")


def grip(s: Svg):
    x, k = 975, 0.75
    def y(z):
        return 192 + (1280 - z) * k

    tube, blade = k * D["tube_od"], k * D["sp_od"]
    s.rect(x - tube/2, y(1280), tube, k * 610, PALE, INK, 1)
    grip_low, grip_top = D["gr_z"] + D["gr_low"], D["gr_z"] + D["gr_top"]
    s.rect(x - 26, y(grip_top), 52, y(grip_low)-y(grip_top), INK, rx=9)
    s.rect(x - 39, y(D["gr_z"])-6, 78, 10, GREEN, rx=4)
    for z in D["sp_z"]:
        h = D["sp_len"] + 2 * D["sp_over"]
        s.rect(x - tube/2, y(z+h), tube, k*h, "#facbb3", ORANGE)
        for i in (-1, -0.67, 0, 0.67, 1):
            a = x + i * (blade - 3) / 2
            s.rect(a-2, y(z+h-D["sp_over"]), 4, k*D["sp_len"], ORANGE, rx=2)
    s.circle(x, y(D["sp_key_z"]), 6, "white", INK, 2)
    for z, title, desc in [(1202, "Hand saddle", "Free fingers for keys"), (1072, "61.5 mm", "Bare tube to collar"),
                           (950, "Ø88 mm", "8 blades per bank"), (863, "Key switch", "865 mm above tip"),
                           (751, "120 mm", "Blade length")]:
        s.line(1017, y(z), 1041, y(z), GREY)
        s.text(1050, y(z)+3, title, 18, INK, weight="700")
        s.text(1050, y(z)+25, desc, 16, GREY)
    s.line(939, y(grip_low), 939, y(1040), GREEN, 2)
    for z in (grip_low, 1040):
        s.line(933, y(z), 945, y(z), GREEN, 2)


def draw():
    s = Svg(1320, 838, "Technostaff G1 v1.3", "Plan, CAD section at forward park and grip envelope.")
    s.rect(0, 0, 1320, 101, INK)
    s.text(42, 43, "TECHNOSTAFF    /    G1 v1.3", 23, MINT, weight="700")
    s.text(42, 78, "Three-fin crown and extended hand clearance", 27, "white", weight="600")
    s.text(1276, 61, "DESIGN STUDY     /     02 JAN 2027", 17, "white", "end", "600")
    for i, title in enumerate(("01    Crown plan", "02    Axial section", "03    Grip envelope")):
        s.text(44 + 433*i, 150, title, 23, GREEN, weight="700")
    for x in (444, 871):
        s.line(x, 129, x, 606, PALE, 2)
    plan(s)
    section(s)
    grip(s)
    s.rect(24, 642, 1272, 130, "#eff5f6", rx=9)
    s.line(660, 663, 660, 752, "#bdcfd9", 2)
    loads = model.loads()
    for x, code, mode, equip in [(49, "L", "Walking", "Grip B  ·  tip planted"),
                                 (690, "H", "Tripod", "Grip C  ·  three spring-loaded legs")]:
        r = loads[code]
        s.text(x, 681, f"G1 v1.3-{code}    /    {mode}", 21, GREEN, weight="700")
        s.text(x, 726, f'{r["kg"]:.2f} kg', 34, INK, weight="700")
        s.text(x+161, 710, equip, 18, INK, weight="600")
        detail = (f'{r["planted_N"]["5"]:.1f} N sideways at 5° lean with tip planted' if code == "L"
                  else "500 mm stance radius when deployed")
        s.text(x+161, 738, detail, 17, GREY)
    s.text(44, 813, "Estimated loads  /  Plan and grip schematic  /  Section from CAD  /  Bench validation pending",
           17, GREY)
    s.save(OUT)


if __name__ == "__main__":
    draw()
