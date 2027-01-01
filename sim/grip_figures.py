"""The chart and the tables of docs/MODULAR_GRIP.md: four hands round the shaft, and what each thumb reaches."""

from __future__ import annotations

import json
import math
import time
from pathlib import Path

from . import grip
from .demo import rounded
from .figures import GRID, INK, MUTED, Svg
from .grip import GRIP, PEOPLE

SHORT = {"small": "small", "woman": "average woman", "man": "average man", "large": "large"}
STEPS = {"small": "#9cc3ef", "woman": "#5b9be3", "man": "#2468b4", "large": "#123e73"}  # one blue, light to dark
SKIN, SKIN_EDGE, STEEL, NYLON, BLUE, ORANGE = "#ecd6b6", "#b99a6b", "#d9dadd", "#8b929b", "#2f6fb0", "#c8691f"


def _table(head: list[str], rows: list[list[str]]) -> list[str]:
    return ["| " + " | ".join(head) + " |", "|" + "---|" * len(head), *("| " + " | ".join(r) + " |" for r in rows)]


# --- tables -----------------------------------------------------------------------------------------------------------

def hands(r: dict) -> list[str]:
    def free(low: float, high: float) -> str:
        words = [f"{'more than ' if abs(v) >= 60 else ''}{abs(v):.0f}°" for v in (low, high)]
        return f"{words[0]} back, {words[1]} on"

    return _table(["Hand", "Length", "Thickest rod it closes round", "Lower sleeve, right hand", "Left hand",
                   "Three fingers on their buttons", "The hand may turn by"],
                  [[SHORT[k], f"{p['hand'] / 10:.1f} cm", f"{p['closes']:.0f} mm", f"{p['ring_deg']:.0f}° to the left",
                    f"{p['ring_deg']:.0f}° to the right", "yes" if all(p["fingers"].values()) else "no",
                    free(*p["spare_deg"])] for k, p in r["people"].items()])


def thumbs(r: dict) -> list[str]:
    words = {"yes": "", "tip": ", only with its tip", "no": ", **out of reach**"}
    names = list(r["people"]["man"]["thumb_share"])
    return _table(["Way from the thumb's root, as a share of its length", *(SHORT[k] for k in PEOPLE)],
                  [[n, *(f"{100 * p['thumb_share'][n]:.0f}%{words[grip.verdict(p['thumb_share'][n])]}"
                         for p in r["people"].values())] for n in names])


def looks(r: dict) -> list[str]:
    def row(hold: str, wedge: str) -> str:
        v = [p["slant_deg"][hold][wedge] for p in r["people"].values()]
        return f"{min(v):.0f} to {max(v):.0f}°"

    def lines(wedge: str) -> str:
        v = [int(p["text"][wedge]["lines"]) for p in r["people"].values()]
        return f"{min(v)}" if min(v) == max(v) else f"{min(v)} to {max(v)}"

    return _table(["The screen leans by", "Seen at a slant of, arm a little ahead", "With the elbow at the body",
                   "Lines of text that fit", "Stands out from the shaft's middle"],
                  [[f"{float(w):.0f}°" if float(w) else "nothing, it lies flat", *(row(h, w) for h in grip.HOLDS),
                    lines(w), f"{v:.0f} mm"] for w, v in r["juts_mm"].items()])


def supports(r: dict) -> list[str]:
    all_ = [p["carried"] for p in r["people"].values()]

    def span(key: str, unit: str) -> str:
        low, high = min(c[key] for c in all_), max(c[key] for c in all_)
        return f"{low:.0f} {unit}" if high - low < 1.0 else f"{low:.0f} to {high:.0f} {unit}"

    c = all_[0]
    return _table(["What carries the staff", "The hand has to squeeze with", "Pressure on the hand", "Let go of it"],
                  [["Nothing: the bare shaft", f"{c['squeeze_N']:.0f} N, and {c['squeeze_wet_N']:.0f} N when wet",
                    "spread over the palm", "the hand opens, and the staff falls"],
                   ["Strap alone", f"nothing, but the strap presses with {c['strap_alone_N']:.0f} N",
                    f"{c['strap_alone_kPa']:.0f} kPa on the back of the hand", "the staff stays in the hand"],
                   ["**Hook alone**", f"{span('fingers_N', 'N')} to keep it upright, or the staff leans by "
                    f"{c['leans_deg']:.0f}°", f"{c['kPa']:.0f} kPa on the side of the hand",
                    "the hand opens and slides out from under the hook"],
                   ["**Hook and strap**", "nothing",
                    f"{c['kPa']:.0f} kPa on the side, {span('strap_kPa', 'kPa')} on the back",
                    f"the strap opens when somebody pulls with {grip.OPENS_N[0]:.0f} to {grip.OPENS_N[1]:.0f} N"]])


TABLES = (hands, thumbs, looks, supports)


# --- the chart --------------------------------------------------------------------------------------------------------

def _arc(cx: float, cy: float, k: float, r: float, a0: float, a1: float) -> list[tuple[float, float]]:
    """Seen from above with straight ahead at the top, so that the right hand lies on the right."""
    n = max(2, int(abs(a1 - a0) / 3))
    return [(cx - k * r * math.sin(math.radians(a)), cy - k * r * math.cos(math.radians(a)))
            for a in (a0 + (a1 - a0) * i / n for i in range(n + 1))]


def _from_above(svg: Svg, key: str, cx: float, cy: float, k: float) -> None:
    p = PEOPLE[key]
    ring, (root, crease) = grip.ring_at(p), grip.palm_ends(p)
    near, far = grip.lands(p, p.middle)
    svg.circle(cx, cy, k * 27.4, STEEL, NYLON, 3.0 * k)
    svg.circle(cx, cy, k * 24.0, "#ffffff", "#aeb2b8", 0.8)
    half = GRIP.half_bar + 5.0
    svg.path(_arc(cx, cy, k, 30.9, ring - half, ring + half), ORANGE, 3.6 * k)
    svg.path(_arc(cx, cy, k, 30.9, 180.0 - half, 180.0 + half), BLUE, 3.6 * k)
    svg.circle(cx, cy + k * 38.0, k * 4.0, BLUE)
    palm = _arc(cx, cy, k, GRIP.palm_r + 0.5 * p.deep, root, crease)
    svg.path(palm, SKIN_EDGE, k * p.deep)
    svg.path(palm, SKIN, k * p.deep - 2.0)
    finger = _arc(cx, cy, k, GRIP.skin_r + p.half + 1.0, crease - 6.0, grip.ring_at(p) + 6.0)
    svg.path(finger, SKIN_EDGE, 2 * k * p.half)
    svg.path(finger, SKIN, 2 * k * p.half - 2.0)
    svg.path(_arc(cx, cy, k, GRIP.skin_r + 2 * p.half + 4.0, near, far), INK, 1.6)
    base, stick = grip.thumb_root(p), (-GRIP.stick[0] - 3.0, 0.0)
    (x0, y0), (x1, y1) = ((cx - k * q[1], cy - k * q[0]) for q in (base, stick))
    mid = (0.5 * (x0 + x1) + 0.16 * (y1 - y0), 0.5 * (y0 + y1) + 0.30 * (x0 - x1))
    for colour, wide in ((SKIN_EDGE, 2.3 * k * p.half), (SKIN, 2.3 * k * p.half - 2.0)):
        svg.path([(x0, y0), mid, (x1, y1)], colour, wide)
        for q in ((x0, y0), mid, (x1, y1)):
            svg.circle(*q, wide / 2, colour)
    x, y = _arc(cx, cy, k, 56.0, ring, ring + 1)[0]
    svg.text(x - (6 if ring > 25 else 0), y + 2, f"{ring:.0f}°", 13, INK, "end" if ring > 25 else "middle", "600")
    svg.line(cx, cy - k * 20, cx, cy - k * 12, MUTED, 1.0)
    svg.text(cx, cy - k * 7 + 3, "ahead", 10.5, MUTED, "middle")


def _reach(svg: Svg, r: dict, x: float, y: float, w: float) -> None:
    """One row for each thing a thumb could want to reach, and a dot for each hand."""
    rows = list(r["people"]["man"]["thumb_share"])
    low, high, step = 0.4, 1.9, 33.0

    def px(v: float) -> float:
        return x + w * (v - low) / (high - low)

    bottom = y + step * len(rows)
    svg.rect(px(low), y - 10, px(grip.EASY) - px(low), bottom - y + 2, "#e9f3ec")
    svg.rect(px(grip.EASY), y - 10, px(1.0) - px(grip.EASY), bottom - y + 2, "#fbf3dc")
    for v, words, anchor in ((0.5 * (low + grip.EASY), "comfortable", "middle"), (grip.EASY + 0.005, "barely", "start"),
                             (1.45, "out of reach", "middle")):
        svg.text(px(v), y - 18, words, 11.5, MUTED, anchor)
    for v in (0.5, 0.75, 1.0, 1.25, 1.5, 1.75):
        svg.line(px(v), y - 10, px(v), bottom - 8, INK if v == 1.0 else GRID, 1.2 if v == 1.0 else 1.0)
        svg.text(px(v), bottom + 10, f"{100 * v:.0f}%", 11.5, MUTED, "middle")
    svg.text(x + w / 2, bottom + 28, "way from the thumb's root, as a share of the thumb's length", 12, MUTED, "middle")
    for i, name in enumerate(rows):
        cy = y + step * i + 8
        svg.text(x - 12, cy + 4, name, 12, INK, "end")
        at = [px(r["people"][k]["thumb_share"][name]) for k in PEOPLE]
        svg.line(min(at), cy, max(at), cy, "#b8c3cf", 2.0)
        for k, v in zip(PEOPLE, at):
            svg.circle(v, cy, 5.5, STEPS[k], "#ffffff", 1.5)
        if name == "Red stop button":
            svg.text(min(at) - 12, cy + 4, "for the other hand to press", 12, INK, "end")
    for i, k in enumerate(PEOPLE):
        svg.circle(x + 148.0 * i - 90, bottom + 52, 5.5, STEPS[k])
        svg.text(x + 148.0 * i - 78, bottom + 56, SHORT[k], 12)


def draw(path: Path, r: dict) -> None:
    svg = Svg(1000, 660, "Four hands on the grip, and what their thumbs reach",
              "Above: a small, two middle and a large right hand round the shaft, from above. The fingers' module, "
              "in orange, has to be turned by 18 to 74 degrees from straight ahead to lie under the fingertips. The "
              "thumb's module, in blue, stays behind. Below: how far the thumb has to go to five controls and to the "
              "red stop button, as a share of its length. All four reach the stick and the keys. None reaches the stop "
              "button.")
    svg.heading("The larger the hand, the further round its fingertips lie", "Right hands from above. Orange: the "
                "fingers' module, turned by the angle beside it. Blue: the thumb's. Black arc: where the middle "
                "finger can press.")
    for i, k in enumerate(PEOPLE):
        cx = 128.0 + 246.0 * i
        svg.text(cx, 88, SHORT[k][0].upper() + SHORT[k][1:], 13, INK, "middle", "600")
        _from_above(svg, k, cx, 214.0, 1.65)
    svg.text(24, 352, "What the thumb reaches", 13, INK, weight="600")
    _reach(svg, r, 200.0, 388.0, 740.0)
    svg.save(path)


def run(out: str, tables: bool = False) -> int:
    started, folder = time.time(), Path(out)
    folder.mkdir(parents=True, exist_ok=True)
    result = rounded(grip.report())
    draw(folder / "grip_reach.svg", result)
    (folder / "grip.json").write_text(json.dumps(result, indent=2, allow_nan=False) + "\n")
    if tables:
        for make in TABLES:
            print(f"\n{make.__name__}\n", *make(result), sep="\n")
    print(f"Wrote a figure and grip.json to {folder}/ ({time.time() - started:.0f} s)")
    return 0
