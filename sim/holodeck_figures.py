"""Figures for the high-resolution roadmap and the eye-tracking mask.

``run`` writes them with ``holodeck.json``, which holds every number the two
documents quote. The numbers come from ``holodeck`` and ``antimap``.
"""

from __future__ import annotations

import json
import math
import os
import time
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path

from . import antimap, holodeck
from .antimap import HALF_PUPIL_GAP, dark_share, keyhole_spans
from .demo import STAFF_XY, rounded
from .figures import AQUA, BLUE, INK, MUTED, ORANGE, SURFACE, Axes, Svg, png_bytes
from .holodeck import CINEBEAM, HD309, Option, effective_ppd, options, stack_crown
from .holodeck_tables import all_tables
from .painting import BLACK
from .render import render_view
from .room import Person, Scene, Sphere, default_room
from .staff import Optics, Staff, StaffParams, aim, upright
from .vec import Vec, add, along, cross, scale, sub, unit

PALE = "#b6d5f8"  # light step of the same blue: pixels sent but not seen
STEPS = ("#84b9f3", "#338ced", "#1b64be", "#0e3d7e")  # ordered: slowest to fastest
WALL_FILL, OUTLINE = "#f3f3f3", "#9a9a9a"


# --- resolution -------------------------------------------------------------------

def draw_ppd(path: Path) -> None:
    svg = Svg(1000, 500, "Sharpness of the crown options",
              "Left: addressed and effective pixels per degree at 3 m. Right: sharpness against distance.")
    svg.heading("How sharp is each crown?",
                "Pixels per degree. Pale: what is sent. Solid: what still shows as detail (25% contrast).")
    rows = []
    for o in options():
        for k, t in enumerate(o.tilings):
            label = {"gen1": "Gen 1: one laser scanner", "a_scan": "A: three scanners in a row",
                     "a_scan_fine": "A: four scanners, squeezed", "b": "B: one 4K laser DLP",
                     "a_4k": "A + B: three 4K DLPs"}.get(o.key) or ("C: wide field", "C: steered inset")[k]
            rows.append((label, t.engine.nominal_ppd, effective_ppd(t.engine)))
    left, top, width, pitch = 200, 104, 350, 46
    k = width / 130.0
    for mark, name in ((60, "20/20 sight"), (94, "limit of sight")):
        x = left + mark * k
        svg.line(x, top - 8, x, top + pitch * len(rows) - 8, MUTED, 1, "4 4")
        svg.text(x, top - 14, f"{name}, {mark}", 11.5, MUTED, "middle")
    for i, (label, nominal, real) in enumerate(rows):
        y = top + i * pitch
        svg.text(left - 12, y + 16, label, 12.5, INK, "end")
        svg.rect(left, y + 2, nominal * k, 20, PALE, rx=4)
        svg.rect(left, y + 2, real * k, 20, BLUE, rx=4)
        svg.rect(left + nominal * k + 5, y + 4, 62, 17, SURFACE)
        svg.text(left + nominal * k + 8, y + 17, f"{real:.0f} of {nominal:.0f}", 12, INK, halo=True)
    svg.line(left, top - 4, left, top + pitch * len(rows) - 8, OUTLINE)
    svg.text(left, top + pitch * len(rows) + 12, "Wall 3 m away, in focus, staff standing still", 12, MUTED)

    ax = Axes(svg, (650, 104, 215, 300), (1.0, 5.0), (0, 70))
    ax.frame((1, 2, 3, 4, 5), (0, 20, 40, 60), "distance to the wall, m", "")
    svg.text(610, 82, "Sharpness by distance", 12.5, INK, weight="600")
    zs = [1.0 + 0.1 * i for i in range(41)]
    series = (
        ("4K, refocused", BLUE, [effective_ppd(CINEBEAM, z) for z in zs], -8),
        ("4K, focus fixed at 3 m", ORANGE, [effective_ppd(CINEBEAM, z, 3.0) for z in zs], 8),
        ("Gen 1 scanner", AQUA, [effective_ppd(HD309, z) for z in zs], 8),
    )
    for name, colour, ys, _ in series:
        ax.plot(zs, ys, colour)
    svg.text(872, ax.py(series[0][2][-1]) + 4, "4K, refocused", 12, INK)
    svg.text(872, ax.py(series[1][2][-1]) - 6, "4K, fixed at 3 m", 12, INK)
    svg.text(872, ax.py(series[2][2][-1]) + 14, "Gen 1 scanner", 12, INK)
    svg.save(path)


def draw_coverage(path: Path) -> None:
    """What each crown lights at once on a wall 3 m away, with a person for scale."""
    svg = Svg(1000, 640, "Wall coverage of the crown options",
              "Four views of the same wall, 3 m away and 2.7 m high, with the lit area of each option.")
    svg.heading("What one glance of the staff covers, on a wall 3 m away",
                "Wall 5.6 m wide and 2.7 m high, to scale. Person 1.75 m tall. "
                "Dashed lines: overlap between tiles.")
    chosen = {o.key: o for o in options()}
    k, wall_w, wall_h, crown = 82.0, 5.6, 2.7, 1.60
    panels = (("gen1", 24, 84), ("b", 516, 84), ("a_4k", 24, 362), ("c", 516, 362))
    for key, x0, y0 in panels:
        o: Option = chosen[key]
        data = holodeck.summarise(o)
        svg.rect(x0, y0, wall_w * k, wall_h * k, WALL_FILL, OUTLINE, 1)
        cx = x0 + 0.5 * wall_w * k

        def lit(width: float, height: float, colour: str, opacity: float, at: float = 0.0, z: float = crown):
            up, down = min(wall_h, z + 0.5 * height), max(0.0, z - 0.5 * height)
            svg.rect(cx + (at - 0.5 * width) * k, y0 + (wall_h - up) * k, width * k, (up - down) * k,
                     colour, "none", 1, 0, opacity)

        lit(data["width_at_3m_m"], data["height_at_3m_m"], BLUE, 0.30)
        main = o.tilings[0]
        if main.count > 1:
            up, down = min(wall_h, crown + 1.25), crown - 1.25
            for n in range(main.count - 1):
                yaw = (n - 0.5 * (main.count - 2)) * main.spacing
                for edge in (-0.5, 0.5):
                    x = cx + 3.0 * math.tan(yaw + edge * main.overlap) * k
                    svg.line(x, y0 + (wall_h - up) * k, x, y0 + (wall_h - down) * k, BLUE, 1, "4 3")
        if len(o.tilings) > 1:
            inset = o.tilings[1]
            w, h = (6.0 * math.tan(0.5 * a) for a in inset.field)
            lit(w, h, BLUE, 0.55, 0.9, 1.75)
            svg.text(cx + 0.9 * k, y0 + (wall_h - 1.75) * k + 4,
                     f"inset {data['inset']['effective_ppd_3m']:.0f} px/deg", 11.5, INK, "middle", "600")
        px, head = x0 + 0.55 * k, 0.115 * k  # a person for scale
        svg.circle(px, y0 + (wall_h - 1.635) * k, head, "#8c8c8c")
        svg.rect(px - 0.2 * k, y0 + (wall_h - 1.48) * k, 0.4 * k, 1.48 * k, "#8c8c8c", rx=8)
        y = y0 + wall_h * k + 19
        svg.text(x0, y, o.label, 12.5, INK, weight="600")
        svg.text(x0, y + 17, f"{data['width_at_3m_m']:.1f} x {min(wall_h, data['height_at_3m_m']):.1f} m, "
                 f"{data['effective_ppd_3m']:.0f} px/deg, {data['lux_3m']:.0f} lux", 12, MUTED)
    svg.save(path)


def draw_crown_layout(path: Path) -> None:
    """The recommended head in elevation and plan, beside today's, all to one scale."""
    tiling = next(o for o in options() if o.key == "a_4k").tilings[0]
    size = stack_crown(tiling)
    svg = Svg(1000, 520, "Gen 2 crown layout",
              "Three sealed projectors on their sides, stacked and fanned, beside the present head.")
    svg.heading("The Gen 2 head: three sealed projectors, stacked and fanned, no mirrors",
                "To scale. Each box lies on its side so its picture stands upright, floor to ceiling.")
    k = 1.0  # px per mm
    od, tall = size["diameter_mm"], size["height_mm"]
    e = CINEBEAM
    w, h, length = (1e3 * v for v in e.box)

    cx, top = 130, 128  # today's head
    svg.rect(cx - 69.85 * k, top + (tall - 196) * k, 139.7 * k, 196 * k, WALL_FILL, OUTLINE, 1.5, 4)
    svg.rect(cx - 25.4 * k, top + tall * k, 50.8 * k, 60, WALL_FILL, OUTLINE, 1.5)
    svg.text(cx, top + tall * k + 84, "Gen 1 head", 12.5, INK, "middle", "600")
    svg.text(cx, top + tall * k + 101, "140 mm across, 196 mm tall", 12, MUTED, "middle")

    cx = 390
    svg.rect(cx - 0.5 * od, top, od, tall, WALL_FILL, OUTLINE, 1.5, 6)
    svg.rect(cx - 38.1, top + tall, 76.2, 60, WALL_FILL, OUTLINE, 1.5)
    for n in range(3):
        yaw = (n - 1) * tiling.spacing
        half = 0.5 * (h * math.cos(yaw) + length * abs(math.sin(yaw)))
        y = top + 6 + n * (w + 6)
        svg.rect(cx - half, y, 2 * half, w, "#e9eef5", BLUE, 1.5, 3)
        lens = cx + 0.5 * length * math.sin(yaw)
        svg.circle(lens, y + 0.5 * w, 17 * k, "#ffffff", BLUE, 1.5)
        svg.circle(lens, y + 0.5 * w, 8 * k, BLUE, opacity=0.5)
    right = cx + 0.5 * od + 16
    svg.line(right, top, right, top + tall, MUTED)
    svg.text(right + 6, top + 0.5 * tall + 4, f"{tall:.0f} mm", 12, INK)
    svg.line(cx - 0.5 * od, top - 14, cx + 0.5 * od, top - 14, MUTED)
    svg.text(cx, top - 20, f"{od:.0f} mm", 12, INK, "middle")
    svg.text(cx, top + tall + 84, "Gen 2 head, from the front", 12.5, INK, "middle", "600")
    svg.text(cx, top + tall + 101, "on a 76 mm shaft", 12, MUTED, "middle")

    cx, cy = 760, top + 0.70 * tall
    svg.circle(cx, cy, 0.5 * od, WALL_FILL, OUTLINE, 1.5)
    for n in range(3):
        yaw = (n - 1) * tiling.spacing
        front = (math.sin(yaw), -math.cos(yaw))
        side = (math.cos(yaw), math.sin(yaw))
        corners = [(cx + a * 0.5 * h * side[0] + b * 0.5 * length * front[0],
                    cy + a * 0.5 * h * side[1] + b * 0.5 * length * front[1])
                   for a, b in ((-1, -1), (1, -1), (1, 1), (-1, 1))]
        svg.path(corners, BLUE, 1.5, "#e9eef5", True, 0.75)
        lens = (cx + 0.5 * length * front[0], cy + 0.5 * length * front[1])
        edges = []
        for s in (-0.5, 0.5):
            a = yaw + s * e.fov_v
            edges.append((lens[0] + 150 * math.sin(a), lens[1] - 150 * math.cos(a)))
        svg.path([lens, *edges], fill=BLUE, close=True, opacity=0.16)
        svg.path([edges[0], lens, edges[1]], BLUE, 1)
    svg.text(cx, top + tall + 84, "Gen 2 head, from above", 12.5, INK, "middle", "600")
    svg.text(cx, top + tall + 101, f"three {math.degrees(e.fov_v):.0f}° pictures join into one of "
             f"{math.degrees(tiling.field[0]):.0f}° from {size['tiles_meet_at_m']:.1f} m outward", 12, MUTED,
             "middle")
    svg.save(path)


# --- safety -----------------------------------------------------------------------------

def draw_budget(path: Path) -> None:
    svg = Svg(1000, 470, "How big the dark keyhole must be",
              "Mask radius against eye speed for four loop times, without and with prediction.")
    svg.heading("How big must the dark spot over each eye be?",
                "Radius that still covers the cornea when the mask arrives late, eye 3 m from the lens. "
                "Above the dashed line both eyes share one hole.")
    sigma, merge = antimap.EyeCamera().sigma_3d(3.0), 1e3 * HALF_PUPIL_GAP

    ax = Axes(svg, (70, 104, 330, 290), (0, 6), (0, 200))
    ax.frame(range(7), (0, 50, 100, 150, 200), "speed of the eye across the beam, m/s", "")
    svg.text(36, 84, "Without prediction: eye + vt + at²/2 + 3σ (mm)", 12.5, INK, weight="600")
    ax.threshold(merge, "", MUTED)
    speeds = [0.1 * i for i in range(61)]
    for t, colour in zip(reversed(antimap.LOOPS), STEPS):
        shown = [(v, r) for v in speeds if (r := 1e3 * antimap.mask_radius(v, t, 10.0, sigma)) <= 200]
        ax.plot(*zip(*shown), colour)
        v, r = shown[-1]
        inside = v > 5.9
        svg.text(ax.px(v) + (6 if inside else -4), ax.py(r) + (4 if inside else 2), f"{1e3 * t:.0f} ms loop", 12,
                 INK, "start" if inside else "end")

    ax = Axes(svg, (580, 104, 250, 290), (0, 40), (0, 80))
    ax.frame((0, 10, 20, 30, 40), (0, 20, 40, 60, 80), "loop time, ms", "")
    svg.text(546, 84, "What prediction saves (mm)", 12.5, INK, weight="600")
    ax.threshold(merge, "", MUTED)
    loops = [0.5 * i for i in range(81)]
    for name, colour, ys in (
        ("no prediction, walking", ORANGE, [1e3 * antimap.mask_radius(1.4, t / 1e3, 10.0, sigma) for t in loops]),
        ("predicted, hardest turn", BLUE, [1e3 * antimap.predicted_radius(t / 1e3, 30.0, sigma) for t in loops]),
        ("predicted, walking", AQUA, [1e3 * antimap.predicted_radius(t / 1e3, 10.0, sigma) for t in loops]),
    ):
        ax.plot(loops, ys, colour)
        svg.text(ax.x + ax.w + 8, ax.py(min(80, ys[-1])) + 4, name, 12, INK)
    svg.save(path)


def draw_hit_rate(study: dict, path: Path) -> None:
    svg = Svg(1000, 480, "How often a tracked eye is lit",
              "Share of time light reaches the cornea against loop latency, for four tracker rates.")
    svg.heading("How often does light still reach a tracked eye?",
                "30 mm keyholes, three kinds of everyday movement. "
                "Simulated, and only for eyes the camera has found.")
    latencies = [1e3 * v for v in antimap.LATENCIES]
    for (key, title), x0 in zip((("no prediction", "Mask goes where the eye was"),
                                 ("predicted", "Mask goes where the eye will be")), (70, 560)):
        ax = Axes(svg, (x0, 104, 330, 300), (5, 30), (0, 60))
        ax.frame((5, 10, 15, 20, 25, 30), (0, 20, 40, 60), "loop latency, shutter to light, ms", "",
                 fmt=lambda v: str(v))
        svg.text(x0 - 34, 84, f"{title} (% of the time)", 12.5, INK, weight="600")
        labels = []
        for rate, colour in zip(antimap.RATES, STEPS):
            ys = [100 * v for v in study["sweep"][key][f"{rate} Hz"].values()]
            ax.plot(latencies, ys, colour)
            labels.append([ax.py(ys[-1]) + 4, f"{rate} Hz", colour])
        labels.sort()
        for above, below in zip(labels, labels[1:]):
            below[0] = max(below[0], above[0] + 15)
        shift = max(0.0, labels[-1][0] - (ax.y + ax.h + 4))
        for y, name, colour in labels:
            svg.line(ax.x + ax.w + 8, y - shift - 4, ax.x + ax.w + 22, y - shift - 4, colour, 2.5)
            svg.text(ax.x + ax.w + 27, y - shift, name, 12, INK)
    svg.save(path)


class MaskedLight:
    """Room-locked content lit by one projector, dark inside the mask."""

    def __init__(self, optics: Optics, content, blocked):
        self.optics, self.content, self.blocked = optics, content, blocked

    def light_at(self, local: Vec):
        px = self.optics.project(local)
        if px is None or not self.optics.in_raster(px[0], px[1]):
            return None
        return self.optics, BLACK if self.blocked(px[0], px[1]) else self.content(local)


def survey_grid(p: Vec):
    """Lines every 10 cm in the wall plane over a soft fill, so shapes stay readable."""
    y, z = (abs(math.remainder(c, 0.10)) for c in p[1:])
    return (0.10, 0.62, 0.72) if min(y, z) < 0.004 else (0.03, 0.17, 0.21)


def mask_scene() -> tuple[Scene, Optics, list[Vec], object]:
    """A person looking at the staff from 1.9 m, with a wall behind them."""
    person = Person(4.5, 2.30)
    base = upright(STAFF_XY)
    optics = Staff(StaffParams()).at(aim(0.0, math.radians(-1.0)))
    lens = base.point(optics.v_origin)
    facing = unit(sub(lens, person.head))
    side = unit(cross((0.0, 0.0, 1.0), facing))
    eyes = [add(along(person.head, facing, math.sqrt(0.12**2 - HALF_PUPIL_GAP**2) - 0.004),
                scale(side, s * HALF_PUPIL_GAP)) for s in (-1.0, 1.0)]
    solids = [*person.solids(), *(Sphere("eye", e, 0.0121, 0.95) for e in eyes)]
    room = default_room()
    return Scene(room.shell, [*room.objects, *solids]), optics, eyes, person


def mask_panel(job: tuple[str, tuple[int, int]]) -> tuple[list, float]:
    """One panel of the mask picture: (pixels, share of the projector kept dark)."""
    kind, size = job
    scene, optics, eyes, person = mask_scene()
    base = upright(STAFF_XY)
    lens = base.point(optics.v_origin)
    targets = {"none": [], "head": [(base.inv_point(person.head), 0.17)],
               "eyes": [(base.inv_point(e), 0.022) for e in eyes]}[kind]
    rows: dict[int, list[tuple[float, float]]] = {}
    for v, u0, u1 in keyhole_spans(optics, targets):
        rows.setdefault(v, []).append((u0, u1))

    def blocked(u: float, v: float) -> bool:
        return any(a <= u < b for a, b in rows.get(int(v), ()))

    light = MaskedLight(optics, survey_grid, blocked)
    view = add(lens, (0.0, 0.10, 0.05))
    target = add(person.head, (0.0, -0.09, -0.05))
    return render_view(scene, base, view, target, light, size, math.radians(24), 0.05), dark_share(optics, targets)


def draw_mask(pool, path: Path, size: tuple[int, int] = (460, 400)) -> dict:
    kinds = (("none", "No mask", "Light falls straight into both eyes"),
             ("head", "Gen 1: the whole head", "Safe default, and what Phase 1 does"),
             ("eyes", "Anti-projection map: two keyholes", "22 mm radius; the rest of the face stays lit"))
    panels = list(pool.map(mask_panel, [(k, size) for k, _, _ in kinds]))
    w = 310
    h = round(w * size[1] / size[0])
    svg = Svg(1000, h + 150, "The anti-projection mask on a person",
              "Three rendered views from beside the staff: no mask, whole head dark, two eye keyholes dark.")
    svg.heading("The same person in the beam, three ways",
                "Rendered from beside the projector. Person 1.9 m from the lens; grid lines are 10 cm apart.")
    shares = {}
    for k, ((kind, title, note), (pixels, share)) in enumerate(zip(kinds, panels)):
        x = 24 + k * (w + 11)
        svg.image(x, 72, w, h, png_bytes(*size, pixels))
        svg.text(x, h + 94, title, 13, INK, weight="600")
        svg.text(x, h + 112, note, 12, MUTED)
        cost = f"{100 * share:.2g}% of the picture given up" if share else "Nothing given up"
        svg.text(x, h + 129, cost, 12, MUTED)
        shares[kind] = share
    svg.save(path)
    return shares


# --- everything ----------------------------------------------------------------------------

def run(out: str, fast: bool = False, tables: bool = False) -> int:
    started = time.time()
    folder = Path(out)
    folder.mkdir(parents=True, exist_ok=True)
    with ProcessPoolExecutor(max_workers=min(12, os.cpu_count() or 1)) as pool:
        study = antimap.study(pool, 2 if fast else 12)
        shares = draw_mask(pool, folder / "antimap_mask.svg", (150, 130) if fast else (460, 400))
    draw_ppd(folder / "holodeck_ppd.svg")
    draw_coverage(folder / "holodeck_coverage.svg")
    draw_crown_layout(folder / "holodeck_crown.svg")
    draw_budget(folder / "antimap_budget.svg")
    draw_hit_rate(study, folder / "antimap_hit_rate.svg")
    result = {"optics": holodeck.report(), "antimap": {**antimap.closed_form(), "mask_share": shares},
              "study": study}
    result = rounded(result)
    (folder / "holodeck.json").write_text(json.dumps(result, indent=2, allow_nan=False) + "\n")
    if tables:
        for page, parts in all_tables(result).items():
            for name, lines in parts.items():
                print(f"\n{page}: {name}\n", *lines, sep="\n")
    print(f"Wrote six figures and holodeck.json to {folder}/ ({time.time() - started:.0f} s)")
    return 0
