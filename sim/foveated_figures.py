"""The figures and tables of docs/FOVEATED_PROJECTION.md, and ``foveated.json`` with every number it quotes."""

from __future__ import annotations

import json
import math
import os
import time
from concurrent.futures import ProcessPoolExecutor
from dataclasses import replace
from pathlib import Path

from mapping.foveated_renderer import Aim, FoveatedFrame, FoveatedRenderer
from mapping.homography import wall_to_pixel
from mapping.raster import Raster, light
from mapping.scene import hall

from . import foveated_projection as f
from .demo import finite, rounded
from .figures import AQUA, BLUE, CRITICAL, GRID, INK, MUTED, ORANGE, SURFACE, Axes, Svg, png_bytes
from .holodeck_figures import OUTLINE, PALE, WALL_FILL
from .holodeck_tables import _table
from .parallax import FRONT, drawn_at

Spot = tuple[float, float]
Picture = list[tuple[float, float, float]]
THUMB = (308, 171)  # pixels of each small picture in the figure


# --- the pictures: drawn by the code that drives the demo -----------------------------------------------

def _shrunk(picture: Raster, width: int, height: int) -> Picture:
    """In light, every new pixel the mean of the old ones it covers."""
    table = [light(n) for n in range(256)]
    out: Picture = []
    for j in range(height):
        rows = range(j * picture.height // height, (j + 1) * picture.height // height)
        for i in range(width):
            total, count = [0.0, 0.0, 0.0], 0
            for y in rows:
                for x in range(i * picture.width // width, (i + 1) * picture.width // width, 2):
                    k = 3 * (y * picture.width + x)
                    for c in range(3):
                        total[c] += table[picture.data[k + c]]
                    count += 1
            out.append((total[0] / count, total[1] / count, total[2] / count))
    return out


def _on_wall(r: FoveatedRenderer, frame: FoveatedFrame, left: float, low: float, wide: float, high: float,
             width: int, height: int) -> Picture:
    """What a photograph of part of the wall would show. Four samples for each pixel."""
    spots = [(left + (i + 0.25 + 0.5 * a) / width * wide, low + (height - j - 0.25 - 0.5 * b) / height * high)
             for j in range(height) for i in range(width) for b in (0, 1) for a in (0, 1)]
    got = r.wall_light(frame, spots)
    return [tuple(0.25 * sum(got[4 * k + n][c] for n in range(4)) for c in range(3))  # type: ignore[misc]
            for k in range(width * height)]


CLOSE = (0.56, 0.31)  # m of wall in the close-ups


def pictures(job: tuple[bool, bool]) -> dict[str, bytes]:
    """With the inset: both projectors' pictures, the wall, and a close-up of the page. Without: the close-up."""
    inset, fast = job
    rig = f.tripod_rig()
    scene = hall(per_metre=60, text_per_metre=320) if fast else hall()
    size = (480, 270) if fast else None
    r = FoveatedRenderer(rig, scene, core=math.radians(4.2), backend="python", wide_size=size, narrow_size=size)
    page = scene.details()[0]
    spot = drawn_at(FRONT, f.VIEWER, page.at)
    w, h = (THUMB[0] // 4, THUMB[1] // 4) if fast else THUMB
    u, v = FRONT.coordinates(spot)
    box = (u - 0.5 * CLOSE[0], v - 0.62 * CLOSE[1], *CLOSE)
    if not inset:  # only the part of the wide picture that the close-up shows
        wide = replace(rig.wide, width=size[0], height=size[1]) if size else rig.wide
        frame = r.frame(0.0, f.VIEWER, None, blank=True)
        a, b = box[0] + box[2], box[1] + box[3]
        scene.draw(frame.wide, FRONT, f.VIEWER, wall_to_pixel(wide, FRONT), "python",
                   [(box[0], box[1]), (a, box[1]), (a, b), (box[0], b)])
        return {"before": png_bytes(w, h, _on_wall(r, frame, *box, w, h))}
    frame = r.frame(0.0, f.VIEWER, Aim(page.at, 0.0, 0.0, page.name), glass=rig.mirror.aim(rig.narrow, spot))
    close = _on_wall(r, frame, *box, w, h)
    return {"wide": png_bytes(w, h, _shrunk(frame.wide, w, h)), "after": png_bytes(w, h, close),
            "narrow": png_bytes(w, h, _shrunk(frame.narrow, w, h)),
            "wall": png_bytes(w, h, _on_wall(r, frame, 0.0, 0.0, FRONT.width, FRONT.height, w, h))}


def _plan(svg: Svg, x0: float, y0: float, k: float) -> None:
    """The tripod rig from above."""
    def at(x: float, y: float) -> tuple[float, float]:
        return x0 + k * x, y0 - k * y

    rig = f.tripod_rig()
    left, right = FRONT.corner[0], FRONT.corner[0] + FRONT.width
    svg.path([at(left, 3.0), at(left, -0.35), at(right, -0.35), at(right, 3.0)], OUTLINE, 1.2, WALL_FILL)
    lens, pivot = rig.wide.origin, rig.mirror.pivot
    spread = math.tan(0.5 * rig.wide.fov_h) * f.WIDE_AWAY
    svg.path([at(lens[0], lens[1]), at(-spread, 3.0), at(spread, 3.0)], fill=PALE, close=True, opacity=0.6)
    page = hall(per_metre=8, text_per_metre=20).details()[0].at
    spot = drawn_at(FRONT, f.VIEWER, page)
    seen = rig.mirror.mirrored(rig.narrow, *rig.mirror.aim(rig.narrow, spot))
    ends = [FRONT.meet(seen.origin, seen.ray(a, 0.5 * seen.height)) for a in (0.0, float(seen.width))]
    svg.path([at(*pivot[:2]), *(at(*e[:2]) for e in ends if e)], fill=ORANGE, close=True, opacity=0.35)
    svg.line(*at(*f.VIEWER[:2]), *at(*spot[:2]), INK, 1.2, "4 4")
    svg.path([at(left, 3.0), at(right, 3.0)], INK, 4)
    svg.rect(at(*lens[:2])[0] - 9, at(*lens[:2])[1] - 2, 18, 13, BLUE, INK, 0.8, 2)
    svg.rect(at(*pivot[:2])[0] - 9, at(pivot[0], pivot[1] - f.FOLD)[1], 18, 13, ORANGE, INK, 0.8, 2)
    svg.path([at(pivot[0] - 0.14, pivot[1] - 0.06), at(pivot[0] + 0.14, pivot[1] + 0.06)], ORANGE, 5)
    svg.circle(*at(*f.VIEWER[:2]), 9, SURFACE, INK, 1.8)
    svg.text(at(lens[0], lens[1])[0] - 14, at(lens[0], lens[1])[1] + 9, "wide projector", 12, INK, "end", halo=True)
    svg.text(at(*pivot[:2])[0] + 14, at(*pivot[:2])[1] + 5, "mirrors,", 12, INK, halo=True)
    svg.text(at(*pivot[:2])[0] + 14, at(*pivot[:2])[1] + 20, "narrow one", 12, INK, halo=True)
    svg.text(at(*pivot[:2])[0] + 14, at(*pivot[:2])[1] + 35, "behind them", 12, INK, halo=True)
    svg.text(at(*f.VIEWER[:2])[0] + 15, at(*f.VIEWER[:2])[1] + 4, "viewer", 12, INK)
    svg.text(at(left, 3.0)[0] + 6, at(left, 3.0)[1] - 8, "wall, 4.5 m", 12, INK)


def draw_view(shots: dict[str, bytes], r: dict, path: Path) -> None:
    t = r["report"]["tripod"]
    svg = Svg(1000, 582, "A sharp inset in a wide picture",
              "What each of two projectors sends, what the wall shows when both are added, a close-up of a page of "
              "text with and without the inset, and a plan of the tripod rig.")
    svg.heading("Two projectors, one picture: the sharp one is steered by a mirror",
                "Drawn by the program that runs the demo, for two 1080p projectors from a shop. "
                "The dark rounds fit each other.")
    tops = (("wide", "The wide projector sends", "a hole where the sharp patch goes"),
            ("narrow", "The narrow projector sends", "turned and bent, because the mirror is"),
            ("wall", "The wall shows", "both add up, and no edge is left"))
    for n, (name, title, note) in enumerate(tops):
        x = 24 + 322 * n
        svg.text(x, 88, title, 12.5, INK, weight="600")
        svg.text(x, 104, note, 12, MUTED)
        svg.image(x, 114, *THUMB, shots[name])
    bottoms = (("before", "Close up: the wide one alone", f"{t['wide_ppd_seen']:.0f} pixels per degree for the viewer"),
               ("after", "Close up: with the inset", f"{t['narrow_ppd_seen']:.0f} pixels per degree"))
    for n, (name, title, note) in enumerate(bottoms):
        x = 24 + 322 * n
        svg.text(x, 326, title, 12.5, INK, weight="600")
        svg.text(x, 342, note, 12, MUTED)
        svg.image(x, 352, *THUMB, shots[name])
    svg.text(24, 541, f"Each close-up is {100 * CLOSE[0]:.0f} cm of wall.", 12, MUTED)
    svg.text(668, 326, "From above", 12.5, INK, weight="600")
    svg.text(976, 326, "dashed: line of sight", 12, MUTED, "end")
    _plan(svg, 822, 542, 60)
    svg.save(path)


# --- the numbers as pictures --------------------------------------------------------------------------------

def _sharpness(svg: Svg, box: tuple[float, float, float, float], r: dict) -> None:
    ax = Axes(svg, box, (0.0, 40.0), (0.0, 100.0))
    ax.frame((0, 10, 20, 30, 40), (0, 25, 50, 75, 100), "degrees away from where one looks", "", str)
    angles = [0.25 * k for k in range(161)]
    g = r["report"]["gain"]["34"]
    wide, sharp = g["wide_ppd_seen"], g["narrow_ppd_seen"]
    core = r["report"]["patch"][f.TRACKERS[0].name]["radius_deg"]
    eye = [2.0 / math.degrees(f.finest(math.radians(a))) for a in angles]
    ax.band(angles, [0.0] * len(angles), eye, MUTED)
    ax.plot(angles, eye, MUTED, 1.5)
    ax.plot((0.0, 40.0), (wide, wide), BLUE)
    ax.plot((0.0, core, core + math.degrees(f.FEATHER), core + math.degrees(f.FEATHER)), (sharp, sharp, sharp, wide),
            ORANGE)
    svg.text(ax.px(9.0), ax.py(sharp) + 4, f"steered inset, {sharp:.0f}", 12, INK, halo=True)
    svg.text(ax.px(20.0), ax.py(wide) - 8, f"wide projector alone, {wide:.0f}", 12, INK, halo=True)
    svg.text(ax.px(9.5), ax.py(13.0), "what the eye can use", 12, INK, halo=True)


def _lateness(svg: Svg, x: float, y: float, width: float, r: dict) -> None:
    """From the eyes' landing to a sharp picture."""
    k = width / 232.0
    rows = [("Glasses, fast mirror, 240 Hz projector", f.TRACKERS[0], "240 Hz projector", "Fast steering mirror"),
            ("Glasses, fast mirror, 60 Hz projector", f.TRACKERS[0], "60 Hz, one frame of lag", "Fast steering mirror"),
            ("Webcam 60 Hz, fast mirror", f.TRACKERS[1], "60 Hz, one frame of lag", "Fast steering mirror"),
            ("Webcam 30 Hz, servo mirror", f.TRACKERS[2], "60 Hz, one frame of lag", "Servo pan and tilt")]
    for v in (0, 50, 100, 150, 200):
        svg.line(x + k * v, y, x + k * v, y + 148, GRID if v else OUTLINE)
        svg.text(x + k * v, y + 165, str(v), 11.5, MUTED, "middle")
    svg.text(x + 0.5 * width, y + 184, "ms after the eyes land", 12, MUTED, "middle")
    for n, (label, w, picture, mirror) in enumerate(rows):
        got, top = r["report"]["late_ms"][w.name][picture][mirror], y + 4 + 37 * n
        svg.text(x + 5, top + 9, label, 12, INK, halo=True)
        seen, rest = k * got["see"], k * (got["total"] - got["see"])
        svg.rect(x, top + 14, seen - 1, 12, PALE, rx=2)
        svg.rect(x + seen + 1, top + 14, rest - 1, 12, BLUE, rx=2)
        svg.text(x + seen + rest + 6, top + 24, f"{got['total']:.0f}", 11.5, INK, halo=True)
    limit = x + k * 1e3 * f.NOTICED
    svg.line(limit, y - 4, limit, y + 148, CRITICAL, 1.5, "5 4")
    svg.text(limit + 5, y - 6, "nobody notices before 60", 12, INK)


def _steering(svg: Svg, x: float, y: float, width: float, r: dict) -> None:
    k, colours = width / 100.0, {"detail": AQUA, "gaze": PALE, "hybrid": BLUE}
    for v in (0, 25, 50, 75, 100):
        svg.line(x + k * v, y, x + k * v, y + 216, GRID if v else OUTLINE)
        svg.text(x + k * v, y + 233, f"{v}%", 11.5, MUTED, "middle")
    svg.text(x + 0.5 * width, y + 252, "of the time the eyes rest, they rest on the sharp patch", 12, MUTED, "middle")
    top = y + 4
    for name, modes in r["study"].items():
        svg.text(x + 5, top + 9, name, 12, INK, halo=True)
        for n, (mode, got) in enumerate(modes.items()):
            share = 100.0 * got["sharp"]
            svg.rect(x, top + 14 + 14 * n, k * share, 12, colours[mode], rx=2)
            svg.text(x + k * share + 5, top + 24 + 14 * n, f"{share:.0f}", 11.5, INK, halo=True)
        top += 20 + 14 * len(modes)
    for n, (mode, name) in enumerate((("detail", "steered to details"), ("gaze", "to the gaze"),
                                      ("hybrid", "to both, weighed"))):
        svg.rect(x + 132 * n, y + 264, 14, 11, colours[mode], rx=2)
        svg.text(x + 132 * n + 19, y + 274, name, 12, INK)


def draw_numbers(r: dict, path: Path) -> None:
    svg = Svg(1000, 720, "How sharp, how fast, how often",
              "Sharpness against the angle from the line of sight, the delay from the eyes' landing to a sharp "
              "picture, and how often the gaze rests on the sharp patch for each tracker and way of steering.")
    svg.heading("The inset is as sharp as the eye can use. The gaze is the hard part",
                "Calculated, not measured. Viewer 3 m from the wall, staff 2.1 m.")
    svg.text(24, 88, "Pixels per degree, for the viewer", 12.5, INK, weight="600")
    _sharpness(svg, (64, 108, 400, 210), r)
    svg.text(530, 88, "How late the sharp picture comes", 12.5, INK, weight="600")
    _lateness(svg, 530, 118, 440, r)
    for n, (fill, name) in enumerate(((PALE, "finding the gaze"), (BLUE, "drawing, sending and turning the mirror"))):
        svg.rect(530 + 140 * n, 316, 14, 11, fill, rx=2)
        svg.text(549 + 140 * n, 326, name, 12, INK)
    svg.text(24, 396, "How often it is in the right place", 12.5, INK, weight="600")
    reach = math.degrees(f.STEERING_REACH)
    svg.text(24, 412, f"sharp within {reach:.0f}° of its middle; 70% of looks go to one of six details", 12, MUTED)
    _steering(svg, 24, 426, 440, r)
    svg.text(530, 396, "Every frame", 12.5, INK, weight="600")
    steps = ("1  Find the gaze, or pick the detail most worth a look, or weigh both",
             "2  Turn that spot on the wall into two mirror angles, and send them",
             "3  Read where the mirror really is, and mirror the projector in it",
             "4  Draw the scene for both projectors through that geometry",
             "5  Share the light: the narrow one gets a soft round, the wide one the rest",
             "6  Eyes in either beam go dark, last of all")
    for n, line in enumerate(steps):
        svg.text(530, 418 + 21 * n, line, 12, INK)
    svg.save(path)


# --- tables --------------------------------------------------------------------------------------------------

def gains(r: dict) -> list[str]:
    got = r["report"]["gain"]
    rows = [["The wide picture, 100°", f"{got['34']['wide_ppd_seen']:.0f}", f"{got['34']['wide_arcmin']:.1f}′", "1×",
             "1×", "500"]]
    for name, g in sorted(got.items(), key=lambda kv: -float(kv[0])):
        rows.append([f"Inset {name}° wide", f"{g['narrow_ppd_seen']:.0f}", f"{g['narrow_arcmin']:.2f}′",
                     f"{g['sharper']:.1f}×", f"{g['smaller']:.0f}×" if g["smaller"] >= 10 else f"{g['smaller']:.1f}×",
                     f"{g['lumens_to_match']:.0f}"])
    return _table(["", "Pixels per degree, as seen", "Arcminutes per pixel", "Sharper by", "Smaller by",
                   "Lumens needed"], rows)


def patches(r: dict) -> list[str]:
    rows = [[name, f"{g['radius_deg']:.1f}°", f"{g['field_deg'][0]:.0f}° × {g['field_deg'][1]:.0f}°",
             f"{g['arcmin']:.1f}′"] for name, g in r["report"]["patch"].items()]
    return _table(["How the gaze is found", "Sharp radius needed", "Picture that holds it", "Arcminutes per pixel"],
                  rows)


def mirrors(r: dict) -> list[str]:
    def share(v: float | None) -> str:
        return "not stated" if v is None else "no" if v == 0.0 else f"{100 * v:.0f}%"

    rows = []
    for g in f.MIRRORS:
        got = r["report"]["mirrors"][g.name]
        size = f"{1e3 * g.along:g}" if g.along == g.across else f"{1e3 * g.along:.0f} × {1e3 * g.across:.0f}"
        tilt = "not stated" if g.tilt is None else f"±{math.degrees(g.tilt):g}°"
        rows.append([g.name, g.kind, size, tilt, share(got["reach"]), share(got["light_at_the_opening"]),
                     share(got["light_60_mm_out"]), g.time, g.price])
    return _table(["Mirror", "Kind", "Glass, mm", "Tilt", "Share of the sweep needed", "Light it takes, at the lens",
                   "60 mm from it", "Time", "Price"], rows)


def lateness(r: dict) -> list[str]:
    rows = []
    for w in f.TRACKERS[:3]:
        by = r["report"]["late_ms"][w.name]
        rows.append([w.name, f"{next(iter(by.values()))['Fast steering mirror']['see']:.0f}",
                     *(f"{by[p][m]['total']:.0f}" for m in f.TURNS for p in f.PICTURES
                       if (m, p) in SHOWN_TIMES)])
    return _table(["Milliseconds", "To find the gaze", *(f"{m}, {p}" for m, p in SHOWN_TIMES)], rows)


SHOWN_TIMES = (("Fast steering mirror", "240 Hz projector"), ("Fast steering mirror", "60 Hz, one frame of lag"),
               ("Servo pan and tilt", "60 Hz, one frame of lag"))


def steering(r: dict) -> list[str]:
    def cell(modes: dict, mode: str) -> str:
        return f"{100 * modes[mode]['sharp']:.0f}%" if mode in modes else "—"

    rows = [[name, *(cell(modes, m) for m in ("detail", "gaze", "hybrid"))] for name, modes in r["study"].items()]
    return _table(["How the gaze is found", "Steered to details", "To the gaze", "To both"], rows)


def crowns(r: dict) -> list[str]:
    rows = [[name, f"{g['watts']:.0f}", f"{g['kg']:.1f}", f"{g['litres']:.1f}", f"{g['sharpest']:.0f}",
             f"{g['around']:.0f}"] for name, g in r["report"]["crowns"].items()]
    return _table(["In the crown", "W", "kg", "Litres", "Pixels per degree, where one looks", "Elsewhere"], rows)


TABLES = (gains, patches, mirrors, lateness, steering, crowns)


def run(out: str, fast: bool = False, tables: bool = False) -> int:
    started = time.time()
    folder = Path(out)
    folder.mkdir(parents=True, exist_ok=True)
    with ProcessPoolExecutor(max_workers=min(12, os.cpu_count() or 1)) as pool:
        shots = pool.map(pictures, [(True, fast), (False, fast)])
        study = f.steering_study(pool, 4 if fast else 24)
        result = rounded(finite({"report": f.report(), "study": study}))
        draw_view({k: v for part in shots for k, v in part.items()}, result, folder / "foveated_view.svg")
    draw_numbers(result, folder / "foveated_numbers.svg")
    (folder / "foveated.json").write_text(json.dumps(result, indent=2, allow_nan=False) + "\n")
    if tables:
        for make in TABLES:
            print(f"\n{make.__name__}\n", *make(result), sep="\n")
    print(f"Wrote two figures and foveated.json to {folder}/ ({time.time() - started:.0f} s)")
    return 0
