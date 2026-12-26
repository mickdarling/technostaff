"""Figures and tables for two modes and several viewers in docs/HOLODECK_PARALLAX.md, and ``volume.json``."""

from __future__ import annotations

import json
import math
import os
import time
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path

from . import split_room, volume
from .demo import finite, rounded
from .figures import AQUA, BLUE, GRID, INK, MUTED, ORANGE, SURFACE, Axes, Svg, png_bytes
from .holodeck_figures import OUTLINE, WALL_FILL
from .holodeck_tables import _table
from .parallax import FRONT, gallery_colour
from .split_room import CASES, HALF_LONG, HALF_WIDE, ROOM, STAFF, core_of, plan
from .vec import sub, unit

RULE = {"seam": (BLUE, "split, flat at the seam"), "lock": (ORANGE, "first viewer keeps it all"),
        "shared": (AQUA, "one shared picture")}


# --- figure 1: two viewers ---------------------------------------------------------------------------

def _plan_view(svg: Svg, x0: float, y0: float, k: float, name: str, words: str) -> None:
    """The room from above, each wall coloured by whose picture it shows."""
    def at(x: float, y: float) -> tuple[float, float]:
        return x0 + k * x, y0 - k * y

    viewers = CASES[name]
    svg.rect(*at(-HALF_WIDE, HALF_LONG), 2 * k * HALF_WIDE, 2 * k * HALF_LONG, WALL_FILL, OUTLINE, 1.2)
    drawn = plan(viewers)
    colours = {v.name: c for v, c in zip(viewers, (BLUE, ORANGE, AQUA))}
    for v in viewers:
        reach = [p.at for p in core_of(v, drawn) if p.owner == v.name]
        ends = sorted(reach, key=lambda p: math.remainder(
            math.atan2(p[1] - v.eye[1], p[0] - v.eye[0]) - math.atan2(v.gaze[1], v.gaze[0]), 2 * math.pi))
        svg.path([at(*v.eye[:2]), at(*ends[0][:2]), at(*v.target[:2]), at(*ends[-1][:2])], fill=colours[v.name],
                 close=True, opacity=0.15)
        svg.path([at(*STAFF[:2]), at(*ends[0][:2]), at(*ends[-1][:2])], fill="none", stroke=MUTED, width=1,
                 close=True, dash="3 3", opacity=0.8)
    for p in drawn:
        if p.owner and abs(p.at[2] - 1.45) < 0.051:
            n = ROOM[p.wall].normal
            r = ROOM[p.wall].right
            a, b = ((p.at[0] + s * 0.052 * r[0] - 0.05 * n[0], p.at[1] + s * 0.052 * r[1] - 0.05 * n[1])
                    for s in (-1, 1))
            svg.line(*at(*a), *at(*b), colours[p.owner], 6)
    for v in viewers:
        svg.circle(*at(*v.eye[:2]), 10, SURFACE, colours[v.name], 2.5)
        svg.text(at(*v.eye[:2])[0], at(*v.eye[:2])[1] + 4.5, v.name, 12, INK, "middle", "600")
    svg.circle(*at(*STAFF[:2]), 5.5, INK)
    svg.text(at(*STAFF[:2])[0] - 9, at(*STAFF[:2])[1] - 9, "staff", 11.5, INK, "end", halo=True)
    svg.text(x0, y0 + k * HALF_LONG + 24, name, 12.5, INK, "middle", "600")
    svg.text(x0, y0 + k * HALF_LONG + 41, words, 11.5, MUTED, "middle")


def draw_split(r: dict, path: Path) -> None:
    svg = Svg(1000, 520, "Two viewers, two windows",
              "Plans of a room with two viewers whose zones of wall do not overlap, and two charts of what "
              "happens to the second viewer as both come to look at the same place.")
    svg.heading("Looking at different walls, both get an exact window. On one patch, somebody has to give",
                "Thick coloured wall: whose eyes it is drawn for. One staff, with a projector for each person")
    _plan_view(svg, 132, 268, 42, "Opposite walls", "both exact, all of the time")
    _plan_view(svg, 372, 268, 42, "Adjacent walls", "both exact; the other's starts 73° to the side")
    gaps = sorted((float(g) for g in r["split"]["meeting"]), reverse=True)
    for n, (key, title, top, ticks) in enumerate((
            ("worst_deg", "Out of place for the second viewer, degrees", 10, (0, 5, 10)),
            ("depth", "Depth the second viewer keeps, %", 100, (0, 50, 100)))):
        ax = Axes(svg, (560, 120 + 195 * n, 300, 130), (4.0, 0.0), (0, top))
        svg.text(560 - 24, ax.y - 18, title, 12.5, INK, weight="600")
        for t in ticks:
            svg.line(ax.x, ax.py(t), ax.x + ax.w, ax.py(t), GRID if t else OUTLINE)
            svg.text(ax.x - 8, ax.py(t) + 4, f"{t}", 11.5, MUTED, "end")
        for g in (4, 3, 2, 1, 0):
            svg.text(ax.px(g), ax.y + ax.h + 17, f"{g}", 11.5, MUTED, "middle")
        ends = {}
        for rule in ("shared", "lock", "seam"):
            values = [r["split"]["meeting"][f"{g:g}"][rule]["B"][key] * (100 if n else 1) for g in gaps]
            ax.plot(gaps, values, RULE[rule][0], 2.5)
            ends[rule] = values[-1]
        for rule, v in ends.items():
            svg.text(ax.x + ax.w + 8, ax.py(v) + 4, RULE[rule][1], 11.5, INK, halo=True)
            svg.circle(ax.x + ax.w, ax.py(v), 3.5, RULE[rule][0], SURFACE, 1.5)
        if n:
            svg.text(ax.x + ax.w / 2, ax.y + ax.h + 36, "metres between the two places they look at", 12, MUTED,
                     "middle")
    svg.text(24, 500, "Charts: two people 1.2 m apart, 2.2 m from one wall, looking at things 1 m behind it.", 12,
             MUTED)
    svg.save(path)


# --- figure 2: two modes -----------------------------------------------------------------------------

def _wall_picture(job) -> bytes:
    """What is really on the wall: fine inside the view, coarse outside it."""
    mode, width, height = job
    view = volume.MODES[mode]
    coarse, blocks = 8, {}

    def look(i: float, j: float):
        x = FRONT.point((i + 0.5) / width * FRONT.width, (1 - (j + 0.5) / height) * FRONT.height)
        return x, gallery_colour(view.eye, unit(sub(x, view.eye)))

    out = []
    for j in range(height):
        for i in range(width):
            x, colour = look(i, j)
            if not view.inside(x):  # one block, averaged
                key = i // coarse, j // coarse
                if key not in blocks:
                    got = [look((key[0] + a / 4) * coarse, (key[1] + b / 4) * coarse)[1]
                           for a in range(4) for b in range(4)]
                    blocks[key] = tuple(sum(c[n] for c in got) / 16 for n in range(3))
                colour = blocks[key]
            out.append(colour)
    return png_bytes(width, height, out)


def draw_modes(pictures: list[bytes], path: Path) -> None:
    svg = Svg(1000, 400, "Two modes of one window",
              "The wall as it is drawn for a person and for a film camera. Full detail lies inside the part that "
              "matters, coarse detail outside it.")
    svg.heading("The same window, locked to a pair of eyes or to a lens",
                "What is on the wall: full detail inside the blue line, coarse outside (drawn extra coarse)")
    names = (("A person, only where the eyes point", "Personal mode",
              "25° round the gaze. The rest stays correct, only softer"),
             ("A camera, 35 mm lens", "Creator mode", "the lens's frame and 2° more. The rest is there as light"))
    for n, (mode, title, words) in enumerate(names):
        x0, y0, w, h = 24 + 488 * n, 84, 464, 258
        svg.image(x0, y0, w, h, pictures[n])
        view = volume.MODES[mode]
        ring = []
        for k in range(181):  # the edge of the view on the wall, by bisection outward from its middle
            a = 2 * math.pi * k / 180
            low, high = 0.0, 6.0
            u0, v0 = FRONT.coordinates(view.target)
            for _ in range(30):
                mid = 0.5 * (low + high)
                x = FRONT.point(u0 + mid * math.cos(a), v0 + mid * math.sin(a))
                low, high = (mid, high) if view.inside(x) else (low, mid)
            u, v = u0 + low * math.cos(a), v0 + low * math.sin(a)
            across, up = (min(max(c, 0), 1) for c in (u / FRONT.width, v / FRONT.height))
            ring.append((x0 + w * across, y0 + h * (1 - up)))
        svg.path(ring, "#ffffff", 5, close=True, opacity=0.8)
        svg.path(ring, BLUE, 2.5, close=True)
        svg.text(x0, y0 + h + 22, title, 13, INK, weight="600")
        svg.text(x0, y0 + h + 40, words, 12, MUTED)
    svg.save(path)


# --- tables ----------------------------------------------------------------------------------------

def situations(r: dict) -> list[str]:
    rows = []
    for name, c in r["split"]["cases"].items():
        views = c["viewers"].values()
        begins = [v["others"]["from_deg"] for v in views if v["others"]["from_deg"] is not None]
        rows.append([name, f"{100 * min(v['exact'] for v in views):.0f}%",
                     f"{min(begins):.0f}° from the gaze" if begins else "out of sight",
                     *(f"{100 * share:.0f}%" for share in c["served"].values())])
    return _table(["Who looks where", "Exact, of what each looks at", "The other's picture begins",
                   "Lit by Gen 1's one window", "By Gen 2's three in a fixed fan", "By three aimed one by one",
                   "By six, two or three for each person"], rows)


def meetings(r: dict) -> list[str]:
    rows = []
    for gap, m in r["split"]["meeting"].items():
        s, k, c = m["seam"]["B"], m["lock"], m["shared"]["B"]
        rows.append([f"{gap} m", f"{100 * m['overlap']:.0f}%",
                     f"{s['worst_deg']:.1f}° · {100 * s['depth']:.0f}%",
                     f"{k['A']['worst_deg']:.0f}° and {k['B']['worst_deg']:.1f}° · 100%",
                     f"{c['worst_deg']:.1f}° · {100 * c['depth']:.0f}%"])
    return _table(["They look at places apart by", "Overlap of the two views", "Split with a flat seam, each",
                   "First viewer keeps it, first and second", "One shared picture, each"], rows)


def standing(r: dict) -> list[str]:
    rows = []
    for name, by in r["split"]["places"].items():
        a, b = by["A"], by["B"]
        rows.append([name, f"{a['facing_deg']:.0f}° and {b['facing_deg']:.0f}°",
                     f"{a['shadow_m']:.1f} m and {b['shadow_m']:.1f} m",
                     f"{100 * a['masked']:.0f}% and {100 * b['masked']:.0f}%"])
    return _table(["Staff stands", "Gaze to staff, A and B", "Shadow on their wall", "View lost to head masks"],
                  rows)


def inner(r: dict) -> list[str]:
    rows = []
    for mode, rigs in r["modes"].items():
        for rig, got in rigs.items():
            lit = got["on_wall"]
            rows.append([f"**{mode}**" if rig.startswith("Gen 1") else "", rig.split(",")[0],
                         f"{100 * got['inner'] / lit:.0f}%", f"{100 * got['work']['of_full']:.0f}%",
                         f"{got['work']['gflops']:,.0f}", f"{got['work']['times_richer']:.1f}×"])
    return _table(["Locked to", "Projector", "Picture inside", "Pixels to draw, against all at full detail",
                   "Work, GFLOPS", "Or a scene richer by"], rows)


def lag(r: dict) -> list[str]:
    return _table(["Delay of", "ms", "Draw past the frame, for a pan at 20°/s",
                   "Slide on the wall, camera moving 0.5 m/s"], [
        [name, f"{m['ms']:.0f}", f"{m['margin_deg']:.1f}°", f"{m['slide_mm']:.0f} mm"]
        for name, m in r["margins"].items()])


def light(r: dict) -> list[str]:
    return _table(["Wall lit by", "White, cd/m²", "ISO at T2.8, 1/48 s", "ISO at T2.8, 1/60 s",
                   "Light on an actor 1.5 m away, lux", "Light the actor needs to match, lux"], [
        [name, f"{e['nits']:,.0f}" if e["nits"] > 2 else f"{e['nits']:.1f}", f"{e['iso']:,.0f}",
         f"{e['iso_60']:,.0f}", f"{e['set']['gives_lux']:,.0f}" if e["set"]["gives_lux"] > 1
         else f"{e['set']['gives_lux']:.1f}", f"{e['set']['needs_lux']:,.0f}"]
        for name, e in r["exposure"].items()])


def stray(r: dict) -> list[str]:
    def ratio(v) -> str:
        return "very high" if v is None else f"{v:,.0f}:1" if v >= 10 else f"{v:.1f}:1"
    return _table(["Stray light on the wall", "Gen 1", "Gen 2", "LED stage"], [
        [f"{float(e):.0f} lux", ratio(c["gen1"]), ratio(c["gen2"]), ratio(c["led"])]
        for e, c in r["contrast"].items()])


def sync(r: dict) -> list[str]:
    def bands(v: float) -> str:
        return "**clean**" if v < 0.005 else f"{100 * v:.0f}% bands"
    return _table(["Camera", "Gen 1 laser scanner, 60 Hz", "Gen 2, 60 Hz", "Gen 2, 240 Hz",
                   "Frames in one exposure, 60 / 240 Hz"], [
        [name, bands(s["gen1"]), bands(s["gen2_60"]), bands(s["gen2_240"]),
         f"{s['frames_60']:g} / {s['frames_240']:g}"] for name, s in r["shutters"].items()])


def grids(r: dict) -> list[str]:
    rows = []
    for name, by in r["moire"].items():
        shares = (by[k]["share"] for k in ("projector", "led"))
        rows.append([f"Focused {name}", *(f"{100 * s:.1f}%" if s > 5e-4 else "under 0.05%" for s in shares),
                     f"{by['led']['blur_mm']:.0f} mm"])
    return _table(["35 mm lens at T2.8, wall 3 m away", "Pixel grid, Gen 2 projector", "Pixel grid, LED wall",
                   "Blur on the wall"], rows)


def placing(r: dict) -> list[str]:
    return _table(["Staff stands", "Shadow the camera sees", "Actor is in the beam", "Slant on the wall"], [
        [name, f"{p['shadow_m']:.2f} m wide" if p["shadow_m"] > 0.005 else "none",
         "yes" if p["actor_lit"] else "no", f"{p['slant_deg']:.0f}°"] for name, p in r["lamps"].items()])


TABLES = (inner, situations, meetings, standing, lag, light, stray, sync, grids, placing)


def run(out: str, tables: bool = False) -> int:
    started = time.time()
    folder = Path(out)
    folder.mkdir(parents=True, exist_ok=True)
    with ProcessPoolExecutor(max_workers=min(4, os.cpu_count() or 1)) as pool:
        pictures = pool.map(_wall_picture, [(m, 464, 258) for m in (
            "A person, only where the eyes point", "A camera, 35 mm lens")])
        split = pool.submit(split_room.report)
        result = rounded(finite(volume.report() | {"split": split.result()}))
        draw_modes(list(pictures), folder / "volume_modes.svg")
    draw_split(result, folder / "volume_split_room.svg")
    (folder / "volume.json").write_text(json.dumps(result, indent=2, allow_nan=False) + "\n")
    if tables:
        for make in TABLES:
            print(f"\n{make.__name__}\n", *make(result), sep="\n")
    print(f"Wrote two figures and volume.json to {folder}/ ({time.time() - started:.0f} s)")
    return 0

