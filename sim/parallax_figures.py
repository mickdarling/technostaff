"""The figure and tables of docs/HOLODECK_PARALLAX.md, and ``parallax.json`` with every number it quotes."""

from __future__ import annotations

import json
import os
import time
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path

from . import parallax
from .demo import finite, rounded
from .figures import BLUE, GRID, INK, MUTED, SURFACE, Svg, png_bytes
from .holodeck_figures import OUTLINE, PALE, WALL_FILL
from .holodeck_tables import _table
from .parallax import EYE_HEIGHT, FRONT, GALLERY, drawn_at

LEFT, RIGHT = (-1.1, 0.3, EYE_HEIGHT), (1.1, 0.3, EYE_HEIGHT)
SHOWN = {"near": "#f47230", "tall": "#257de0", "far": "#00a07f"}


# --- figure ----------------------------------------------------------------------------------

def _picture(job) -> bytes:
    """Four rays for each pixel."""
    viewer, drawn_for, width, height = job
    fine, w = parallax.seen_by(viewer, drawn_for, 2 * width, 2 * height), 2 * width
    return png_bytes(width, height, [
        tuple(0.25 * (fine[k][c] + fine[k + 1][c] + fine[k + w][c] + fine[k + w + 1][c]) for c in range(3))
        for j in range(height) for k in range(2 * j * w, (2 * j + 1) * w, 2)])


def _plan(svg: Svg, x0: float, y0: float, k: float) -> None:
    """The room from above. The hall behind the wall exists only in the computer."""
    def at(x: float, y: float) -> tuple[float, float]:
        return x0 + k * x, y0 - k * y

    left, right = FRONT.corner[0], FRONT.corner[0] + FRONT.width
    svg.path([at(left, 3.0), at(left, 7.0), at(right, 7.0), at(right, 3.0)], OUTLINE, 1.2, "#fafafa", dash="4 4")
    svg.path([at(-2.75, 3.0), at(-2.75, -0.9), at(2.75, -0.9), at(2.75, 3.0)], OUTLINE, 1.5, WALL_FILL)
    staff = (1.9, 1.1, 1.65)
    svg.path([at(*staff[:2]), at(left, 3.0), at(right, 3.0)], fill=PALE, close=True, opacity=0.55)
    svg.path([at(left, 3.0), at(right, 3.0)], INK, 4)
    for eye, dash in ((LEFT, ""), (RIGHT, "5 4")):
        for box in GALLERY.objects:
            c = (left + box.center[0], 3.0 + box.center[1], EYE_HEIGHT)
            hit = drawn_at(FRONT, eye, c)
            svg.path([at(*eye[:2]), at(*c[:2])], SHOWN[box.name], 1.3, dash=dash, opacity=0.9)
            svg.circle(*at(*hit[:2]), 4, SURFACE if dash else SHOWN[box.name], SHOWN[box.name], 1.8)
    for box in GALLERY.objects:
        w, d = box.size[0], box.size[1]
        x, y = at(left + box.center[0] - w / 2, 3.0 + box.center[1] + d / 2)
        svg.rect(x, y, k * w, k * d, SHOWN[box.name], INK, 0.8, 2)
    for eye, name in ((LEFT, "A"), (RIGHT, "B")):
        svg.circle(*at(*eye[:2]), 11, SURFACE, INK, 1.8)
        svg.text(*at(eye[0], eye[1] - 0.07), name, 12.5, INK, "middle", "600")
    svg.circle(*at(*staff[:2]), 6, BLUE, INK, 1)
    svg.text(at(*staff[:2])[0] + 10, at(*staff[:2])[1] + 4, "staff", 12, INK)
    svg.text(*at(-2.62, 2.72), "room", 12, MUTED)
    svg.text(*at(-2.15, 6.72), "virtual hall, behind the wall", 12, MUTED)
    svg.text(at(0, 3.0)[0], at(0, 3.0)[1] + 18, "real wall", 12, INK, "middle", halo=True)


def _swim(svg: Svg, x: float, y: float, width: float, r: dict) -> None:
    """How far out of place an object 1 m behind the wall is while the viewer walks."""
    k = width / 28.0
    names = (("Gen 1 as designed, ring cameras", "Gen 1 as designed, ring cameras"),
             ("Gen 2, 4K at 60 Hz, late warp", "Gen 2, 4K at 60 Hz, eye camera"),
             ("Gen 2, 1080p at 240 Hz, late warp", "Gen 2, 1080p at 240 Hz, eye camera"))
    for v in (0, 5, 10, 15, 20, 25):
        svg.line(x + k * v, y, x + k * v, y + 162, GRID if v else OUTLINE)
        svg.text(x + k * v, y + 179, str(v), 11.5, MUTED, "middle")
    svg.text(x + 0.5 * width, y + 198, "mm on the wall", 12, MUTED, "middle")
    for n, (key, name) in enumerate(names):
        got = r["study"]["delay"][key]["walking, glancing about"]
        top = y + 4 + 54 * n
        svg.text(x + 6, top + 10, name, 12, INK, halo=True)
        for dy, label, fill in ((16, "as seen", PALE), (30, "predicted", BLUE)):
            svg.rect(x, top + dy, k * got[label], 12, fill, rx=2)
            svg.text(x + k * got[label] + 5, top + dy + 10, f"{got[label]:.1f}", 11.5, INK, halo=True)


def draw(r: dict, pictures: list[bytes], path: Path) -> None:
    svg = Svg(1000, 860, "A wall drawn as a window",
              "Three pictures of the same wall: from the left, from the right, and as a second person sees it. "
              "Below, a plan with sight lines, and the picture's error while the viewer walks.")
    svg.heading("The wall becomes a window for the person being tracked, and only for them",
                "Pictures are ray traced through the wall from each viewer's eye. "
                "The hall behind the wall does not exist.")
    titles = (("Seen from A, drawn for A", "right"), ("Walked 2.2 m to B, drawn for B", "right"),
              ("A second person at A, drawn for B", "bent: only the tracked view is right"))
    for n, (png, (title, note)) in enumerate(zip(pictures, titles)):
        x = 24 + 322 * n
        svg.text(x, 88, title, 12.5, INK, weight="600")
        svg.text(x, 104, note, 12, MUTED)
        svg.image(x, 114, 308, 205, png)
    svg.text(24, 364, "From above", 12.5, INK, weight="600")
    svg.text(24, 380, "circles: where the wall must show each block, filled for A, open for B", 12, MUTED)
    _plan(svg, 262, 768, 52)
    svg.text(590, 364, "Error while walking at 1 m/s and glancing about", 12.5, INK, weight="600")
    svg.text(590, 380, "object 1 m behind the wall; 95% of the time it is less than this", 12, MUTED)
    _swim(svg, 590, 396, 380, r)
    for n, (fill, name) in enumerate(((PALE, "drawn for the eye as last seen"),
                                      (BLUE, "drawn for where the eye will be"))):
        svg.rect(590, 614 + 20 * n, 14, 11, fill, rx=2)
        svg.text(611, 624 + 20 * n, name, 12, INK)
    steps = ("1  Cameras find the eyes; a filter predicts where they will be",
             "2  Draw the hall from that point, through the wall's four corners",
             "3  Warp the drawing from the wall into each projector's own pixels",
             "4  Just before sending, shift it once more for the newest eye position")
    svg.text(590, 684, "Every frame", 12.5, INK, weight="600")
    for n, line in enumerate(steps):
        svg.text(590, 704 + 19 * n, line, 12, INK)
    svg.save(path)


# --- tables ---------------------------------------------------------------------------------------

def _inf(key: str) -> str:
    return "very far" if key == "inf" else f"{key} m"


def swim(r: dict) -> list[str]:
    rows = []
    for depth, by in r["report"]["swim_mm"].items():
        for speed, got in by.items():
            rows.append([_inf(depth), f"{speed} m/s",
                         *(f"{v:.0f}" if v >= 10 else f"{v:.1f}" for v in got.values())])
    times = next(iter(next(iter(r["report"]["swim_mm"].values())).values()))
    return _table(["Object behind the wall", "Head speed", *(f"{t} ms, mm" for t in times)], rows)


def delays(r: dict) -> list[str]:
    names = list(parallax.PIPELINES)
    stages = list(parallax.PIPELINES[names[0]])
    rows = [[s[0].upper() + s[1:], *(f"{parallax.PIPELINES[n][s]:g}" for n in names)] for s in stages]
    got = r["report"]["delay_ms"]
    rows.append(["**From eye to light**", *(f"**{got[n]['total']:.0f}**" for n in names)])
    rows.append(["**Left for the prediction to cover**", *(f"**{got[n]['felt']:.0f}**" for n in names)])
    return _table(["Milliseconds", *names], rows)


def trials(r: dict) -> list[str]:
    rows = []
    for pipe, by in r["study"]["delay"].items():
        rows.append([pipe, *(f"{got['as seen']:.1f} → **{got['predicted']:.1f}**" for got in by.values())])
    walks = list(next(iter(r["study"]["delay"].values())))
    return _table(["Error, mm, as seen → predicted", *(w[0].upper() + w[1:] for w in walks)], rows)


def watchers(r: dict) -> list[str]:
    study = r["study"]["watcher"]
    rows = [[name, *(f"{got['predicted']:.1f}" for got in by.values())] for name, by in study.items()]
    walks = list(next(iter(study.values())))
    return _table(["Error with prediction, mm", *(w[0].upper() + w[1:] for w in walks)], rows)


def places(r: dict) -> list[str]:
    rows = []
    for name, a in r["report"]["arrangements"].items():
        dark = "none" if a["shadow_m"] is None else f"{a['shadow_m']:.1f} m of wall"
        rows.append([name, f"{a['face_deg']:.0f}°", a["shows"], "yes" if a["in_beam"] else "no", dark])
    cam = r["report"]["wall_camera"]
    rows.append(["**Small eye camera below the picture**", f"{cam['face_deg']:.0f}°", "both pupils", "—", "—"])
    return _table(["Where it stands", "Off the line of the face by", "Sees", "Viewer stands in the beam",
                   "Viewer's shadow"], rows)


def slants(r: dict) -> list[str]:
    rows = [[f"{a}°", f"{got['gen1']['stretch']:.2f}×", f"{got['gen1']['stretched_mm']:.1f}",
             f"{got['gen2']['stretched_mm']:.2f}", f"{100 * got['gen2']['light']:.0f}%"]
            for a, got in r["report"]["slanted"].items()]
    return _table(["Light meets the wall at", "Pixel stretched by", "Gen 1 pixel, mm", "Gen 2 pixel, mm",
                   "Brightness left"], rows)


def guests(r: dict) -> list[str]:
    by = r["report"]["guest_deg"]
    rows = [[f"{s} m", *(f"{v:.1f}°" for v in got.values())] for s, got in by.items()]
    depths = next(iter(by.values()))
    return _table(["Second person stands away by", *(f"object {d} m behind" for d in depths)], rows)


def boards(r: dict) -> list[str]:
    def word(b: dict) -> str:
        full, half = b["full"], b["half"]
        for got, name in ((full, "yes"), (half, "at half detail")):
            if got["ok"]:
                return f"{name}, {100 * max(got['arithmetic'], got['memory']):.0f}% busy"
        if not full["outputs"] and half["arithmetic"] <= 1.0 and half["memory"] <= 1.0:
            return "too few outputs"
        return f"no, {half['arithmetic']:.0f}× too slow even at half detail"

    rows = []
    for b in parallax.BOARDS:
        got = r["report"]["boards"][b.name]
        rows.append([b.name, f"{b.gflops:,.0f}", f"{b.memory:.0f}", f"{b.watts:.0f}", b.outputs,
                     *(word(got[name]) for name in list(parallax.RASTERS)[:2])])
    return _table(["Computer", "Peak, GFLOPS", "Memory, GB/s", "W", "Outputs", "Gen 1, 720p",
                   "Gen 2, 3 × 4K"], rows)


TABLES = (swim, delays, trials, watchers, places, slants, guests, boards)


def run(out: str, fast: bool = False, tables: bool = False) -> int:
    started = time.time()
    folder = Path(out)
    folder.mkdir(parents=True, exist_ok=True)
    size = (154, 102) if fast else (308, 205)
    with ProcessPoolExecutor(max_workers=min(12, os.cpu_count() or 1)) as pool:
        views = pool.map(_picture, [(a, b, *size) for a, b in ((LEFT, LEFT), (RIGHT, RIGHT), (LEFT, RIGHT))])
        study = parallax.swim_study(pool, 3 if fast else 12)
        pictures = list(views)
    result = rounded(finite({"report": parallax.report(), "study": study}))
    draw(result, pictures, folder / "holodeck_parallax_view.svg")
    (folder / "parallax.json").write_text(json.dumps(result, indent=2, allow_nan=False) + "\n")
    if tables:
        for make in TABLES:
            print(f"\n{make.__name__}\n", *make(result), sep="\n")
    print(f"Wrote a figure and parallax.json to {folder}/ ({time.time() - started:.0f} s)")
    return 0
