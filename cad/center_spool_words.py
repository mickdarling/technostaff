"""Name the parts on the pictures of G1 v1.5-H. ``cad/render_center_spool.py`` calls this when Blender is done.

    python3 -m cad.center_spool_words            # every picture that Blender has drawn
    python3 -m cad.center_spool_words overview   # one of them
    python3 -m cad.center_spool_words --film     # the film

Blender left a bare picture and the places of its named parts in ``out/center_spool/``. Here a title with the version
goes above it, and every name gets a line to its part. The numbers come from ``docs/figures/g1-v1.5-h.json``. Chrome
sets the type, and FFmpeg writes the JPEG and the film.
"""

from __future__ import annotations

import html
import json
import os
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

from .center_spool_film import SAYS

ROOT = Path(__file__).resolve().parent.parent
WORK = ROOT / "out" / "center_spool"
OUT = ROOT / "cad" / "renders" / "g1-v1.5-h"
NAME = "g1-v1.5-h"
DAY = "2 January 2027"
MAC = "/Applications/Google Chrome.app/Contents/MacOS/Google Chrome"
INK, SOFT, GOLD, ORANGE, PAPER = "#10202e", "#41525f", "#9a6a10", "#c8400a", "#eef2f6"
FONT = "'Avenir Next', 'Helvetica Neue', Arial, sans-serif"
TOP, FOOT = 150, 62  # px: the bands above and below a picture that is 2000 px wide


def numbers() -> dict:
    return json.loads((ROOT / "docs/figures/g1-v1.5-h.json").read_text())


# --- the words --------------------------------------------------------------------------------------------------------
# A name: the part, where the words stand (shares of the picture's width and height), on which side of them the line
# starts, the name, and what it does.

def words() -> dict[str, dict]:
    n = numbers()
    m, cable = n["masses"], n["cable"]
    out = cable["payout_mm"] / 1000
    return {
        "overview": {
            "title": "The grip and crown lift off. Their cable lives inside the staff.",
            "names": [
                ("joint", 0.205, 0.300, "r", "No cable to see", "It is all inside"),
                ("crown", 0.700, 0.135, "r", "Projector crown", "Mirror, ring, three fins"),
                ("grip", 0.715, 0.300, "r", "Grip and controls", ""),
                ("ring", 0.905, 0.500, "t", "Gold lock ring", "A 60° turn lets go"),
                ("bell", 0.450, 0.235, "b", "The cable comes", "out of the middle"),
                ("cable", 0.690, 0.545, "t", "USB-C cable", f"{out:.1f} m, springs pull it back in"),
                ("blades", 0.450, 0.480, "r", "Cooling blades", ""),
                ("key", 0.450, 0.585, "r", "Arming key", ""),
                ("body", 0.635, 0.705, "l", "Battery and computer", "stay low, in the shaft"),
                ("pedal", 0.720, 0.830, "l", "Three spring-loaded legs", "A foot opens them"),
            ],
            "under": [(0.250, "1  Together", f"{m['together_kg']:.1f} kg, legs down"),
                      (0.558, "2  The base stays", f"{m['base_kg']:.1f} kg on its legs"),
                      (0.850, "3  In the hand", f"{m['hand_kg']:.1f} kg")],
        },
        "handheld": {
            "title": "What you carry: projector crown, controls and lock ring",
            "names": [
                ("light", 0.420, 0.065, "l", "Light straight up", "through the open ring"),
                ("annulus", 0.420, 0.175, "l", "Ring of mirrors", "Sends light to the floor"),
                ("mirror", 0.420, 0.280, "l", "Main mirror on a cam", "Here it is parked aside"),
                ("fins", 0.420, 0.385, "l", "Three crown fins", "Hold the ring, shed heat"),
                ("ribs", 0.420, 0.490, "l", "Cooling ribs", "The projector's heat"),
                ("cameras", 0.420, 0.590, "l", "Cameras all round", ""),
                ("keys", 0.420, 0.735, "l", "Finger keys, wheel", ""),
                ("catch", 0.420, 0.835, "l", "Red thumb catch", "Press it to turn the ring"),
                ("stop", 0.985, 0.600, "L", "Red stop button", ""),
                ("screen", 0.985, 0.680, "L", "Thumb screen", ""),
                ("hooks", 0.985, 0.755, "L", "Hooks", "They carry the weight"),
                ("lock", 0.985, 0.855, "L", "Gold lock ring", "Joins it to the base"),
                ("lead", 0.985, 0.945, "L", "One USB-C cable", "Power and picture"),
            ],
            "under": [(0.230, "Front", ""), (0.706, "Back", "")],
        },
        "spool": {
            "title": "The spool, cut open. The cable runs up and down between two sets of wheels.",
            "names": [
                ("plug", 0.370, 0.060, "l", "USB-C plug", "of the handheld unit"),
                ("lock", 0.370, 0.235, "l", "Gold lock ring", ""),
                ("fixed", 0.370, 0.325, "l", "Two fixed wheels", ""),
                ("loops", 0.370, 0.500, "l", "Six lengths of cable", "side by side"),
                ("carriage", 0.370, 0.690, "l", "Three sliding wheels", "on a carriage"),
                ("springs", 0.370, 0.830, "l", "Two springs", "always pull them down"),
                ("blades", 0.172, 0.600, "r", "Cooling blades", "as before"),
                ("key", 0.172, 0.800, "r", "Arming key", "moved down"),
                ("leaves", 0.985, 0.060, "B", f"Out: {out:.2f} m of cable", "over a smooth gold bell"),
                ("risen", 0.985, 0.340, "L", f"The wheels rose {cable['travel_mm'] / 10:.0f} cm",
                 "1 cm gives 6 cm of cable"),
                ("strips", 0.985, 0.560, "L", "Springs unrolled", "Let go: they wind it back in"),
            ],
            "under": [(0.250, "Joined", "cable inside"), (0.6375, "Lifted off", "cable out")],
        },
        "inside": {
            "title": "Inside the base: battery, computer, cooling, and the new cable spool",
            "names": [
                ("battery", 0.160, 0.170, "b", "Battery", "low, for balance"),
                ("safety", 0.345, 0.170, "b", "Safety boards", ""),
                ("computer", 0.475, 0.170, "b", "Computer", ""),
                ("pipes", 0.545, 0.850, "t", "Heat pipes", "to the blades, cut short here"),
                ("key", 0.600, 0.170, "b", "Arming key", ""),
                ("spool", 0.770, 0.850, "t", "Cable spool", "new, where the shaft was empty"),
                ("blades", 0.735, 0.170, "b", "Cooling blades", ""),
                ("bell", 0.915, 0.170, "b", "Cable comes out", ""),
                ("foot", 0.065, 0.850, "t", "Foot", ""),
            ],
            "under": [],
        },
        "steps": {"title": "How it comes off, and how the cable disappears", "names": [], "under": []},
    }


STEPS = (("step_legs", "1", "Legs down", "Push the pedal with a foot.", (("pedal", 0.95, 0.30, "L", "Pedal", ""),)),
         ("step_turned", "2", "Turn the gold ring", "Press the red catch, turn 60°.",
          (("catch", 0.95, 0.52, "L", "Catch", ""), ("ring", 0.05, 0.60, "R", "Ring", ""))),
         ("step_lifted", "3", "Lift it off", "{lift:.0f} mm up, and it is free.",
          (("bell", 0.95, 0.60, "L", "Bell", ""), ("cable", 0.05, 0.44, "R", "Cable", ""))),
         ("step_home", "4", "Set it back", "The springs pull the cable in.",
          (("ring", 0.03, 0.60, "R", "No cable", ""),)))


# --- drawing them -----------------------------------------------------------------------------------------------------

def text(x: float, y: float, words_: str, size: float, colour: str = INK, weight: int = 500, anchor: str = "start",
         halo: bool = False) -> str:
    ring = f' stroke="{PAPER}" stroke-width="7" stroke-linejoin="round" paint-order="stroke"' if halo else ""
    return (f'<text x="{x:.1f}" y="{y:.1f}" font-size="{size}" font-weight="{weight}" fill="{colour}" '
            f'text-anchor="{anchor}"{ring}>{html.escape(words_)}</text>')


def name(spot, x: float, y: float, side: str, title: str, more: str, scale: float = 1.0) -> str:
    """A name at (x, y) in px with a line to its part. ``side``: where the line leaves the words. l: on the left.
    r: on the right. t and b: above and below. Capitals: the same, for words that end at x instead of starting there."""
    big, small = 40 * scale, 30 * scale
    lines = [(title, big, INK, 650)] + ([(more, small, SOFT, 500)] if more else [])
    lower = side.lower()
    # words that stand left of their part end at x
    anchor = {"l": "start", "L": "end", "r": "end", "R": "start", "t": "middle", "b": "middle", "B": "end"}[side]
    out, at = [], y
    for words_, size, colour, weight in lines:
        out.append(text(x, at, words_, size, colour, weight, anchor, halo=True))
        at += 1.12 * size
    wide = max(0.52 * size * len(w) for w, size, _, _ in lines)
    gap = 14 * scale
    px, py = spot
    if side == "L":  # the words end at x, and the part is on their left
        start = x - wide - gap, y - 0.33 * big
    elif side == "R":
        start = x + wide + gap, y - 0.33 * big
    elif lower == "l":
        start = x - gap, y - 0.33 * big
    elif lower == "r":
        start = x + gap, y - 0.33 * big
    elif lower == "t":
        start = x, y - big
    else:
        start = (x - wide / 2 if side == "B" else x), at - 0.55 * small
    line = (f'<path d="M{start[0]:.1f} {start[1]:.1f} L{px:.1f} {py:.1f}" stroke="{{}}" stroke-width="{{}}" '
            'fill="none" stroke-linecap="round"/>')
    dot = f'<circle cx="{px:.1f}" cy="{py:.1f}" r="{8 * scale:.1f}" fill="{INK}" stroke="{PAPER}" stroke-width="3"/>'
    return line.format(PAPER, 8 * scale) + line.format(INK, 3.2 * scale) + dot + "".join(out)


def page(inner: str, wide: int, high: int, title: str, foot: str) -> str:
    band = (f'<rect width="{wide}" height="{TOP}" fill="{INK}"/>'
            + text(48, 62, "TECHNOSTAFF", 34, "#9fb4c4", 650) + text(48, 120, "G1 v1.5-H", 56, "#ffc14a", 700)
            + text(390, 105, title, 48 if len(title) < 62 else 42, "#ffffff", 600))
    under = (f'<rect y="{high - FOOT}" width="{wide}" height="{FOOT}" fill="{INK}"/>'
             + text(48, high - 21, foot, 27, "#c9d5de", 500)
             + text(wide - 48, high - 21, DAY, 27, "#c9d5de", 500, "end"))
    return (f'<!doctype html><meta charset="utf-8"><style>body{{margin:0;background:{PAPER}}}svg{{display:block;'
            f'font-family:{FONT}}}</style><svg xmlns="http://www.w3.org/2000/svg" width="{wide}" height="{high}" '
            f'viewBox="0 0 {wide} {high}">{inner}{band}{under}</svg>')


NOTE = "Design study from CAD. Not built, not tested."


def picture(key: str, x: float, y: float, wide: float, high: float) -> str:
    return (f'<image href="{(WORK / f"{key}.jpg").as_uri()}" x="{x}" y="{y}" width="{wide}" height="{high}" '
            'preserveAspectRatio="none"/>')


def compose(key: str) -> tuple[str, int, int]:
    """The page for one picture, with its width and height."""
    said = words()[key]
    if key == "steps":
        return steps(said["title"])
    known = json.loads((WORK / f"{key}.json").read_text())
    wide, high = known["size"]
    strip = 120 if said["under"] else 0
    inner = picture(key, 0, TOP, wide, high)
    for part, x, y, side, title, more in said["names"]:
        sx, sy = known["spots"][part]
        inner += name((sx * wide, TOP + sy * high), x * wide, TOP + y * high, side, title, more)
    if strip:
        inner += f'<rect y="{TOP + high}" width="{wide}" height="{strip}" fill="#ffffff"/>'
    for x, title, more in said["under"]:
        both = more and len(title) + len(more) < 60
        inner += text(x * wide, TOP + high + (52 if both else 74), title, 42, INK, 700, "middle")
        inner += text(x * wide, TOP + high + 96, more, 33, SOFT, 500, "middle") if both else ""
    total = TOP + high + strip + FOOT
    return page(inner, wide, total, said["title"], NOTE), wide, total


def turning(x: float, y: float, r: float) -> str:
    """An arrow round the front of the lock ring."""
    bow = f"M{x - r:.0f} {y - 10:.0f} A{r:.0f} {0.34 * r:.0f} 0 0 0 {x + 0.80 * r:.0f} {y + 12:.0f}"
    return f'<path d="{bow}" fill="none" stroke="{ORANGE}" stroke-width="13" marker-end="url(#tip)"/>'


TIP = (f'<defs><marker id="tip" viewBox="0 0 10 10" refX="4" refY="5" markerWidth="3.2" markerHeight="3.2" '
       f'orient="auto"><path d="M0 0 L10 5 L0 10 z" fill="{ORANGE}"/></marker></defs>')


def steps(title: str) -> tuple[str, int, int]:
    wide, gap, lift = 2000, 16, numbers()["lift_mm"]
    w = (wide - 3 * gap) / 4
    inner, h = TIP, 0.0
    for k, (key, number, what, how, names) in enumerate(STEPS):
        known = json.loads((WORK / f"{key}.json").read_text())
        h = w * known["size"][1] / known["size"][0]
        x0 = k * (w + gap)
        inner += picture(key, x0, TOP, w, h)
        for part, x, y, side, name_, more in names:
            sx, sy = known["spots"][part]
            inner += name((x0 + sx * w, TOP + sy * h), x0 + x * w, TOP + y * h, side, name_, more, 0.9)
        if key == "step_turned":
            sx, sy = known["spots"]["ring"]
            inner += turning(x0 + sx * w, TOP + sy * h + 64, 0.20 * w)
        if key == "step_lifted":
            sx, sy = known["spots"]["ring"]
            x, y = x0 + 0.86 * w, TOP + sy * h + 10
            inner += (f'<path d="M{x:.0f} {y + 60:.0f} V{y - 70:.0f}" stroke="{ORANGE}" stroke-width="13" '
                      'marker-end="url(#tip)"/>')
        inner += f'<rect x="{x0:.1f}" y="{TOP + h:.1f}" width="{w:.1f}" height="150" fill="#ffffff"/>'
        inner += f'<circle cx="{x0 + 46:.0f}" cy="{TOP + h + 54:.0f}" r="31" fill="{INK}"/>'
        inner += text(x0 + 46, TOP + h + 68, number, 40, "#ffffff", 700, "middle")
        inner += text(x0 + 92, TOP + h + 68, what, 39, INK, 700)
        inner += text(x0 + 24, TOP + h + 124, how.format(lift=lift), 30, SOFT, 500)
    total = round(TOP + h + 150 + FOOT)
    return page(inner, wide, total, title, NOTE), wide, total


def chrome() -> str:
    found = os.environ.get("CHROME") or shutil.which("google-chrome") or shutil.which("chromium") or MAC
    if not Path(found).exists():
        raise SystemExit("Chrome was not found. Install it, or set CHROME to its path.")
    return found


def shoot(markup: str, wide: int, high: int, name_: str, clear: bool = False) -> Path:
    """The page as a PNG in the work folder. Now and then Chrome hangs at its start, so it gets three tries."""
    made, sheet = WORK / f"{name_}.png", WORK / f"{name_}.html"
    sheet.write_text(markup)
    made.unlink(missing_ok=True)
    order = [chrome(), "--headless=new", "--disable-gpu", "--hide-scrollbars", "--no-first-run",
             "--force-device-scale-factor=1", "--allow-file-access-from-files", f"--window-size={wide},{high}",
             f"--screenshot={made}", *(["--default-background-color=00000000"] if clear else [])]
    for _ in range(3):
        with tempfile.TemporaryDirectory(ignore_cleanup_errors=True) as profile:
            try:
                subprocess.run([*order, f"--user-data-dir={profile}", sheet.as_uri()], check=True, capture_output=True,
                               timeout=60)
            except subprocess.TimeoutExpired:
                pass  # it may have hung after the picture was there
        if made.exists():
            return made
    raise SystemExit(f"Chrome made no picture of {sheet}")


def film() -> Path:
    """The two rows of pictures side by side, with words that change, as a GIF. It plays in the middle of a page."""
    known = json.loads((WORK / "film.json").read_text())
    folder = WORK / "film"
    wide, high, top, low = 1500, 940, 124, 132
    tall = top + high + low
    for k, n in enumerate(known["order"]):  # the order in which the pictures are shown
        for side in ("outside", "inside"):
            link = folder / f"show_{side}_{k:04d}.jpg"
            link.unlink(missing_ok=True)
            link.hardlink_to(folder / f"{side}_{n:03d}.jpg")
    frame = (f'<rect width="{wide}" height="{top}" fill="{INK}"/>' + text(36, 50, "TECHNOSTAFF", 27, "#9fb4c4", 650)
             + text(36, 98, "G1 v1.5-H", 46, "#ffc14a", 700)
             + text(310, 86, "The cable lives inside the staff", 40, "#ffffff", 600)
             + text(wide - 36, 86, "Design study, not built", 27, "#c9d5de", 500, "end")
             + f'<rect x="1078" y="{top}" width="6" height="{high}" fill="{INK}"/>'
             + text(1106, top + 46, "Cut", 32, INK, 700) + text(1106, top + 84, "open", 32, INK, 700))
    rx, ry = json.loads((folder / "outside.json").read_text())["spots"]["ring"]
    rx, ry = 1080 * rx, top + high * ry
    bow = f"M{rx - 62:.0f} {ry + 14:.0f} A62 24 0 0 0 {rx + 50:.0f} {ry + 22:.0f}"
    arrows = {"turn": bow, "lift": f"M{rx + 105:.0f} {ry + 30:.0f} V{ry - 70:.0f}"}
    sheets, layers, last = TIP, [], "[film]"
    for k, said in enumerate(known["said"]):  # all of the words on one long page, a sheet for each step
        big, small = SAYS[said["says"]]
        sheets += f'<g transform="translate(0 {k * tall})">{frame}'
        sheets += f'<rect y="{top + high}" width="{wide}" height="{low}" fill="#ffffff"/>'
        if said["says"] in arrows:
            sheets += (f'<path d="{arrows[said["says"]]}" fill="none" stroke="{ORANGE}" stroke-width="10" '
                       'marker-end="url(#tip)"/>')
        sheets += text(36, top + high + 62, big, 46, INK, 700) + text(36, top + high + 108, small, 34, SOFT, 500)
        sheets += "</g>"
        layers.append(f"[2:v]crop={wide}:{tall}:0:{k * tall}[w{k}];"
                      f"{last}[w{k}]overlay=enable='between(n,{said['from']},{said['to']})'[s{k}]")
        last = f"[s{k}]"
    long = len(known["said"]) * tall
    page_ = ('<!doctype html><meta charset="utf-8"><style>body{margin:0;background:transparent}svg{display:block;'
             f'font-family:{FONT}}}</style><svg xmlns="http://www.w3.org/2000/svg" width="{wide}" height="{long}">'
             f'{sheets}</svg>')
    said_ = shoot(page_, wide, long, "film-words", clear=True)
    rows = [v for side in ("outside", "inside") for v in ("-framerate", str(known["rate"]), "-i",
                                                          f"{folder}/show_{side}_%04d.jpg")]
    graph = (f"[0:v]scale=1080:{high}[a];[1:v]scale=420:{high}[b];[a][b]hstack,pad={wide}:{tall}:0:{top}[film];"
             + ";".join(layers))
    whole, out = WORK / "film.mkv", OUT / f"{NAME}-film.gif"
    ffmpeg = ["ffmpeg", "-y", "-loglevel", "error"]
    subprocess.run([*ffmpeg, *rows, "-i", str(said_), "-filter_complex", graph, "-map", last, "-c:v", "ffv1",
                    str(whole)], check=True)
    # Still air must not flicker: that would be most of the file. One palette for all, without dots between its colours.
    subprocess.run([*ffmpeg, "-i", str(whole), "-filter_complex", GIF, "-loop", "0", str(out)], check=True)
    return out


GIF = ("hqdn3d=0:0:6:6,scale=900:-1:flags=lanczos,split[p][q];[p]palettegen=max_colors=200:stats_mode=full[c];"
       "[q][c]paletteuse=dither=none:diff_mode=rectangle")


def main(argv: list[str]) -> int:
    OUT.mkdir(parents=True, exist_ok=True)
    if "--film" in argv:
        out = film()
        print(f"wrote {out.relative_to(ROOT)}, {out.stat().st_size // 1024} kB")
        return 0
    for key in words():
        asked = not argv or key in argv or (key == "steps" and any(a.startswith("step") for a in argv))
        drawn = all((WORK / f"{k}.json").exists() for k in ([s[0] for s in STEPS] if key == "steps" else [key]))
        if not asked or not drawn:
            continue
        made = shoot(*compose(key), f"{NAME}-{key}")
        out = OUT / f"{NAME}-{key}.jpg"
        subprocess.run(["ffmpeg", "-y", "-loglevel", "error", "-i", str(made), "-q:v", "3", str(out)], check=True)
        print(f"wrote {out.relative_to(ROOT)}, {out.stat().st_size // 1024} kB")
    return 0


if __name__ == "__main__":
    raise SystemExit(main(sys.argv[1:]))
