"""Figures for docs/EYETAP_COAXIAL.md, and ``eyetap.json`` with every number it quotes."""

from __future__ import annotations

import json
import math
import os
import time
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path

from . import eyetap
from .demo import rounded
from .drawings import WINDOW_FACE
from .eyetap import GEN1, OFFSETS, STOCK_PLATE, Plate, camera_place, gen2_head
from .eyetap_tables import all_tables
from .figures import AQUA, BLUE, INK, MUTED, ORANGE, SURFACE, Axes, Svg
from .holodeck import CINEBEAM
from .holodeck_figures import OUTLINE, PALE, STEPS, WALL_FILL
from .staff import Staff, aim
from .vec import along

GLASS_FILL, PART_FILL = "#e9eef5", "#dcdcdc"


# --- the light path ------------------------------------------------------------------------

def _double(svg: Svg, points) -> None:
    """One path, two directions: picture going out (blue) and infrared coming back (orange dashes)."""
    svg.path(points, BLUE, 2.4, opacity=0.85)
    svg.path(points, ORANGE, 2.0, dash="5 7")


def _callout(svg: Svg, tip, label, text: str, anchor: str = "start") -> None:
    svg.line(*tip, *label, MUTED, 1)
    svg.circle(*tip, 2, MUTED)
    svg.text(label[0] + (4 if anchor == "start" else -4), label[1] + 4, text, 12, INK, anchor, halo=True)


def _gen1_section(svg: Svg, x_axis: float, z_axis: float, k: float) -> None:
    """Side section of the crown, in millimetres from the scanner."""
    def at(x: float, z: float) -> tuple[float, float]:
        return x_axis + k * x, z_axis - k * z

    staff = Staff()
    optics = staff.at(aim(0.0, 0.0))
    base = optics.origin[2]
    d = 1e3 * GEN1.plate
    top, bottom, back, window = 106.0, -50.0, -69.85, 1e3 * WINDOW_FACE
    svg.path([at(window, bottom), at(back, bottom), at(back, top), at(window, top)], OUTLINE, 1.5, WALL_FILL)
    svg.path([at(window, bottom), at(window, top)], AQUA, 3)

    ends = [along(optics.mirror_point, optics.mirror_long, optics.shift + s * optics.half_len) for s in (-1, 1)]
    svg.path([at(1e3 * e[0], 1e3 * (e[2] - base)) for e in ends], INK, 5)
    x, y = at(-6.7, 10.5)
    svg.rect(x, y, 15.2 * k, 52 * k, GLASS_FILL, BLUE, 1.5, 3)
    x, y = at(-12.5, 14.5)
    svg.rect(x, y, 25 * k, 3 * k, "#8a8f98", "none", 1, 1)

    px, _, pz = (1e3 * v for v in camera_place(Plate(GEN1.plate)))
    x, y = at(px + 3.5 - 18, pz + 7)
    svg.rect(x, y, 18 * k, 14 * k, "#fdeee6", ORANGE, 1.5, 3)
    x, y = at(px + 3.5 - 25, pz + 12.5)
    svg.rect(x, y, 7 * k, 25 * k, "#fdeee6", ORANGE, 1.5, 2)
    svg.path([at(9.8, 31.8), at(28.8, 12.8)], INK, 3.5)
    svg.path([at(28.8, 12.8), at(28.8, -16), at(9.6, -16)], INK, 2.5)
    x, y = at(-7, 30)
    svg.rect(x, y, 7 * k, 4 * k, SURFACE, ORANGE, 1.2, 2)

    slopes = [math.tan(0.5 * staff.proj.fov_v) * s for s in (-1, 0, 1)]
    for v, slope in zip((720, 360, 0), slopes):
        ray = optics.trace(640, v)
        if ray is None:
            continue
        q, out = ray
        far = along(q, out, (0.070 - q[0]) / out[0])
        # Slope of this ray in the drawing, from the traced point on the mirror.
        s = q[0] / (q[2] - base)
        hit = (d * s / (1 - s), d / (1 - s))  # on the 45-degree plate
        path = [at(*hit), *(at(1e3 * p[0], 1e3 * (p[2] - base)) for p in (q, far))]
        svg.path([at(0, 0), at(*hit)], BLUE, 2.2, opacity=0.85)
        _double(svg, path)
        svg.path([at(*hit), at(px, pz)], ORANGE, 2.0, dash="5 7")
        away = (1.0, s)  # rejected light leaves forward with the same slope
        t = (9.8 + 31.8 - hit[0] - hit[1]) / (away[0] + away[1])
        meet = (hit[0] + t, hit[1] + t * s)
        svg.path([at(*hit), at(*meet), at(meet[0] + 28 * s, max(-16, meet[1] - 30))], BLUE, 1, opacity=0.35)
    half = 0.5e3 * STOCK_PLATE[0] * math.sqrt(0.5)
    svg.path([at(-half, d - half), at(half, d + half)], AQUA, 4)

    for x, z in ((0, 0), (px, pz)):
        svg.circle(*at(x, z), 4.5, SURFACE, INK, 1.8)
    left = at(-44, 72)
    svg.text(left[0] - 62, left[1] - 14, "The same point, seen twice", 12.5, INK, weight="600")
    svg.text(left[0] - 62, left[1] + 2, f"Camera pupil and scanner are each {d:.0f} mm", 12, MUTED)
    svg.text(left[0] - 62, left[1] + 17, "from the middle of the diverter", 12, MUTED)
    _callout(svg, at(half - 2, d + half - 2), at(16, 46), "diverter: passes the picture, turns 850 nm")
    _callout(svg, at(-3.5, 28), at(-16, 48), "lamp", "end")
    _callout(svg, at(px - 14, pz - 7), at(-40, 0), "infrared camera", "end")
    _callout(svg, at(-12, 13), at(-24, -10), "same dark filter, 5 mm lower", "end")
    _callout(svg, at(0, -26), at(-24, -30), "laser scanner", "end")
    _callout(svg, at(28.8, -4), at(33, -24), "light trap")
    _callout(svg, at(16, 76), at(-6, 92), "tilting mirror", "end")
    svg.text(*at(53, -44), "window", 12, INK)


def _gen2_plan(svg: Svg, x0: float, y0: float, k: float) -> None:
    """One Gen 2 projector from above, picture going to the right."""
    size = gen2_head(0.0)
    slide, d, recess = size["slide_mm"], size["distance_mm"], 20.0
    front = 1e3 * 0.5 * CINEBEAM.box[2] - slide
    pupil = front - recess

    def at(x: float, y: float) -> tuple[float, float]:
        return x0 + k * x, y0 - k * y

    svg.circle(*at(0, 0), k * 0.5 * size["diameter_mm"], WALL_FILL, OUTLINE, 1.5)
    x, y = at(front - 135, 67.5)
    svg.rect(x, y, 135 * k, 135 * k, GLASS_FILL, BLUE, 1.5, 3)
    tilt = 0.5 * CINEBEAM.fov_v
    for s in (-1, 0, 1):
        t = math.tan(s * tilt)
        hit = (pupil + d / (1 - t), d * t / (1 - t))
        far = (132.0, (132.0 - pupil) * t)
        svg.path([at(pupil, 0), at(*hit)], BLUE, 2.2, opacity=0.85)
        _double(svg, [at(*hit), at(*far)])
        svg.path([at(*hit), at(pupil + d, -d)], ORANGE, 2.0, dash="5 7")
    lo, hi = math.tan(tilt + math.radians(3)), math.tan(tilt + math.radians(3))
    svg.path([at(pupil + d / (1 + lo), -d * lo / (1 + lo)), at(pupil + d / (1 - hi), d * hi / (1 - hi))], AQUA, 4)
    x, y = at(pupil + d - 12.5, -d - 15)
    svg.rect(x, y, 25 * k, 7 * k, "#fdeee6", ORANGE, 1.5, 2)
    x, y = at(pupil + d - 7, -d + 3.5)
    svg.rect(x, y, 14 * k, 18.5 * k, "#fdeee6", ORANGE, 1.5, 3)
    svg.path([at(pupil + d - 13, 15), at(pupil + d + 2, 30)], INK, 3)
    for x, y in ((pupil, 0), (pupil + d, -d)):
        svg.circle(*at(x, y), 4.5, SURFACE, INK, 1.8)
    svg.text(*at(front - 128, 52), "sealed 4K projector", 12.5, INK, weight="600")
    svg.text(*at(front - 128, 42), "not opened", 12, MUTED)
    _callout(svg, at(pupil + d + 6, 7), at(100, 84), "diverter")
    _callout(svg, at(pupil + d + 4, -d - 11), at(80, -94), "infrared camera")
    _callout(svg, at(pupil + d - 6, 22), at(66, 106), "light trap")


def _principle(svg: Svg, x: float, y: float, title: str, note: str, seat: str) -> None:
    """Mann's rule in miniature: two pupils the same distance from one tilted glass."""
    d = 58
    svg.text(x - 74, y - 72, title, 12.5, INK, weight="600")
    svg.text(x - 74, y - 56, note, 11.5, MUTED)
    svg.path([(x - d, y), (x + 74, y)], BLUE if seat == "scanner" else MUTED, 2)
    svg.path([(x + 74, y), (x, y), (x, y + d)], ORANGE, 2, dash="5 6")
    svg.path([(x - 19, y + 19), (x + 19, y - 19)], AQUA, 4)
    svg.circle(x - d, y, 7, SURFACE, INK, 1.8)
    svg.circle(x, y + d, 7, SURFACE, ORANGE, 1.8)
    svg.text(x - d, y - 14, seat, 11.5, INK, "middle")
    svg.text(x + 13, y + d + 4, "camera", 11.5, INK)
    svg.text(x - 0.5 * d - 4, y + 16, "d", 12, MUTED, "middle")
    svg.text(x - 10, y + 0.5 * d + 8, "d", 12, MUTED, "middle")


def draw_optical_path(path: Path) -> None:
    svg = Svg(1000, 740, "EyeTap light paths in both generations",
              "Side section of the Gen 1 crown and plan of one Gen 2 projector, each with a camera whose "
              "entrance pupil coincides with the projector's through a 45-degree diverter.")
    svg.heading("One shared viewpoint: the camera looks out exactly where the light goes out",
                "To scale, each at its own scale. Solid blue: picture going out. "
                "Orange dashes: infrared from an eye coming back along the same line.")
    _gen1_section(svg, 300, 480, 3.9)
    svg.text(24, 706, "Gen 1 crown from the side", 13, INK, weight="600")
    svg.text(24, 724, "Same 140 mm head; only the filter holder is replaced", 12, MUTED)
    _gen2_plan(svg, 768, 480, 1.4)
    svg.text(600, 706, "One Gen 2 projector from above", 13, INK, weight="600")
    across = gen2_head(0.0)["diameter_mm"]
    svg.text(600, 724, f"Head {across:.0f} mm across if the lens is in the middle of its face", 12, MUTED)
    _principle(svg, 716, 164, "Mann's EyeTap", "stands in for the eye", "eye")
    _principle(svg, 896, 164, "Technostaff", "stands in for the scanner", "scanner")
    svg.save(path)


# --- what an offset costs ----------------------------------------------------------------------

def draw_parallax(study: dict, path: Path) -> None:
    svg = Svg(1000, 470, "What an offset between camera and lens costs",
              "Aiming miss against distance for five offsets; mask radius against range error; "
              "pupil glow against lamp distance.")
    svg.heading("What a gap between camera and lens costs",
                "Left: calculated. Middle: simulated people 0.9 to 1.5 m away. Right: calculated, "
                "with an assumed 1.5° return cone.")
    ax = Axes(svg, (62, 122, 240, 280), (0.5, 5.0), (0, 25))
    ax.frame((0.5, 1, 2, 3, 4, 5), (0, 5, 10, 15, 20, 25), "distance to the eye, m")
    svg.text(30, 84, "Aim missed by (mm)", 12.5, INK, weight="600")
    svg.text(30, 102, "when the range is 200 mm too short", 12, MUTED)
    zs = [0.5 + 0.05 * i for i in range(91)]
    colours = [AQUA, *STEPS]
    for n, (offset, colour) in enumerate(zip(OFFSETS, colours)):
        ax.plot(zs, [1e3 * eyetap.parallax(offset, z, 0.2) for z in zs], colour, 3 if offset == 0 else 2)
        y = 214 - 19 * n
        svg.line(190, y - 4, 208, y - 4, colour, 3)
        svg.text(214, y, f"{1e3 * offset:.0f} mm" + (" (EyeTap)" if offset == 0 else ""), 12, INK, halo=True)
    svg.text(190, 119, "offset", 12, MUTED, halo=True)

    got = study["Bought parts, 1080p at 240 Hz"]["0.9 to 1.5 m"]
    ax = Axes(svg, (388, 122, 220, 280), (0, 200), (0, 25))
    ax.frame((0, 50, 100, 200), (0, 5, 10, 15, 20, 25), "error in range, mm")
    svg.text(356, 84, "Mask radius needed (mm)", 12.5, INK, weight="600")
    svg.text(356, 102, "covers the eye 99.9% of the time, 17 ms loop", 12, MUTED)
    for name, key, colour, dy in (("35 mm to the side", "side", STEPS[3], -10), ("EyeTap", "eyetap", AQUA, 20)):
        errors = [float(e) for e in got[key]]
        ax.plot(errors, list(got[key].values()), colour, 2.5)
        for e, r in zip(errors, got[key].values()):
            svg.circle(ax.px(e), ax.py(r), 4, colour, SURFACE, 1.5)
        svg.text(ax.px(200), ax.py(got[key]["200"]) + dy, name, 12, INK, "end", halo=True)

    ax = Axes(svg, (700, 122, 230, 280), (0, 250), (0, 100))
    ax.frame((0, 50, 100, 150, 200, 250), (0, 25, 50, 75, 100), "lamp to camera lens, mm")
    svg.text(664, 84, "Glow left in the pupil (%)", 12.5, INK, weight="600")
    svg.text(664, 102, "bright pupil needs a high value, dark pupil a low one", 12, MUTED)
    gaps = [2.0 * i for i in range(126)]
    for n, (z, colour) in enumerate(((5.0, STEPS[3]), (3.0, STEPS[1]), (1.0, STEPS[0]))):
        ax.plot(gaps, [100 * eyetap.pupil_glow(1e-3 * g, z) for g in gaps], colour)
        y = ax.y + 48 + 19 * n
        svg.line(ax.px(128), y - 4, ax.px(128) + 18, y - 4, colour, 3)
        svg.text(ax.px(128) + 24, y, f"eye at {z:g} m", 12, INK, halo=True)
    bright = 1e3 * GEN1.lamp_side
    for gap, name, anchor, dx in ((bright, "bright lamp", "start", 4), (230, "dark lamp", "end", -4)):
        svg.line(ax.px(gap), ax.y, ax.px(gap), ax.y + ax.h, MUTED, 1, "4 4")
        y = ax.y + (ax.h - 10 if anchor == "start" else 12)
        svg.text(ax.px(gap) + dx, y, name, 11.5, MUTED, anchor, halo=True)
    svg.save(path)


# --- light through each diverter ------------------------------------------------------------------

def draw_light(light: dict, path: Path) -> None:
    keys = ("npbs_50", "npbs_70", "npbs_30", "pellicle", "pbs", "pbs_qwp", "hot_visible", "hot_nir", "side")
    names = {"side": "No diverter: camera beside lens"}
    one, two = light["gen1"], light["gen2"]
    svg = Svg(1000, 520, "Light budget of each diverter",
              "For eight diverters and a side camera: picture light passed, light returned to the camera, "
              "stray light against the picture, and signal to noise.")
    svg.heading("Where the light goes, diverter by diverter",
                "White matt wall that returns half its light, 3 m away, full-white picture, one 1/60 s frame.")
    left, top, pitch = 226, 128, 38
    height = pitch * len(keys)

    def row_y(n: int) -> float:
        return top + n * pitch + 14

    for n, key in enumerate(keys):
        weight = "600" if key == "hot_nir" else "normal"
        svg.text(left - 12, row_y(n) + 4, names.get(key, one[key]["name"]), 12.5, INK, "end", weight)

    def bars(x0: float, title: str, note: str, values, label) -> None:
        width = 120.0
        svg.text(x0, 88, title, 12.5, INK, weight="600")
        svg.text(x0, 105, note, 11.5, MUTED)
        svg.line(x0, top - 6, x0, top + height - 8, OUTLINE)
        for n, v in enumerate(values):
            svg.rect(x0, row_y(n) - 8, width * v, 16, BLUE, rx=3)
            svg.text(x0 + width * v + 6, row_y(n) + 4, label(v), 12, INK)

    bars(left, "Picture let out", "share of the lens's light", [one[k].get("out", 1.0) for k in keys],
         lambda v: f"{100 * v:.0f}%")
    bars(left + 180, "Returned to camera", "share of light from the wall", [one[k]["back"] for k in keys],
         lambda v: f"{100 * v:.0f}%" + (" with films" if v == one["hot_nir"]["back"] else ""))

    x0, width = left + 372, 170.0
    lo, hi = math.log10(0.5), math.log10(3000)

    def px(v: float) -> float:
        return x0 + width * (math.log10(v) - lo) / (hi - lo)

    svg.text(x0, 88, "Stray light, Gen 1", 12.5, INK, weight="600")
    svg.text(x0, 105, "times the picture, log scale", 11.5, MUTED)
    for v in (1, 10, 100, 1000):
        svg.line(px(v), top - 6, px(v), top + height - 8, "#e4e4e4")
        svg.text(px(v), top + height + 10, f"{v:,}×", 11.5, MUTED, "middle")
    for n, key in enumerate(keys):
        y = row_y(n)
        if "stray" not in one[key]:
            svg.text(x0, y + 4, "sees infrared only: see section 5", 11.5, MUTED)
            continue
        clean, dusty = one[key]["stray"]["total"], one[key]["stray_dusty"]
        svg.line(px(clean), y, px(dusty), y, OUTLINE, 1.5)
        svg.circle(px(clean), y, 5, BLUE)
        svg.circle(px(dusty), y, 5, SURFACE, BLUE, 2)
    y = top + height + 34
    svg.circle(x0 + 5, y - 4, 5, BLUE)
    svg.text(x0 + 15, y, "wiped clean", 11.5, INK)
    svg.circle(x0 + 99, y - 4, 5, SURFACE, BLUE, 2)
    svg.text(x0 + 109, y, "left dusty", 11.5, INK)

    x0, scale_ = left + 590, 110 / 50.0
    svg.text(x0, 88, "Signal to noise", 12.5, INK, weight="600")
    svg.text(x0, 105, "picture, one frame", 11.5, MUTED)
    svg.line(x0, top - 6, x0, top + height - 8, OUTLINE)
    for n, key in enumerate(keys):
        y = row_y(n)
        if "snr" not in one[key]:
            svg.text(x0 + 6, y + 4, "does not see it", 11.5, MUTED)
            continue
        a, b = one[key]["snr"], two[key]["snr"]
        svg.rect(x0, y - 11, scale_ * a, 10, PALE, rx=2)
        svg.rect(x0, y + 1, scale_ * b, 10, BLUE, rx=2)
        svg.text(x0 + scale_ * a + 5, y - 2, f"{a:.1f}", 11, MUTED)
        svg.text(x0 + scale_ * b + 5, y + 10, f"{b:.0f}", 11, INK)
    svg.rect(x0, top + height + 22, 12, 10, PALE, rx=2)
    svg.text(x0 + 17, top + height + 32, "Gen 1", 11.5, INK)
    svg.rect(x0 + 62, top + height + 22, 12, 10, BLUE, rx=2)
    svg.text(x0 + 79, top + height + 32, "Gen 2", 11.5, INK)
    svg.save(path)


# --- everything --------------------------------------------------------------------------------------

def run(out: str, fast: bool = False, tables: bool = False) -> int:
    started = time.time()
    folder = Path(out)
    folder.mkdir(parents=True, exist_ok=True)
    with ProcessPoolExecutor(max_workers=min(12, os.cpu_count() or 1)) as pool:
        study = eyetap.tracking_study(pool, 2 if fast else 12)
    result = rounded({"optics": eyetap.report(), "study": study})
    draw_optical_path(folder / "eyetap_optical_path.svg")
    draw_parallax(study, folder / "eyetap_parallax_vs_offset.svg")
    draw_light(result["optics"]["light"], folder / "eyetap_throughput_snr.svg")
    (folder / "eyetap.json").write_text(json.dumps(result, indent=2, allow_nan=False) + "\n")
    if tables:
        for name, lines in all_tables(result).items():
            print(f"\n{name}\n", *lines, sep="\n")
    print(f"Wrote three figures and eyetap.json to {folder}/ ({time.time() - started:.0f} s)")
    return 0
