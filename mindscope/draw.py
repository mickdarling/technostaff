"""The console's pictures as SVG, made on the server from the same snapshot that the numbers come from.

Colours are roles, given by static/style.css in a light and a dark set. ``standalone`` adds the light set to a file, for
looking at a drawing outside the page. Text never takes the colour of the thing it names.
"""
from __future__ import annotations

import math
from collections.abc import Iterable, Mapping, Sequence
from typing import Any
from xml.sax.saxutils import escape, quoteattr

# Fixed colour slots. An entity keeps its colour whatever else is on the screen.
SERIES = {"computer": 1, "accelerator": 2, "spine": 3, "battery": 4, "head": 5, "sideways": 1, "forwards": 2,
          "charge": 1}
LIGHT = {"surface-1": "#ffffff", "surface-2": "#f4f4f3", "text-primary": "#191919", "text-secondary": "#666666",
         "grid": "#e4e4e2", "series-1": "#257de0", "series-2": "#f47230", "series-3": "#00b894", "series-4": "#f2a600",
         "series-5": "#ee7fac", "other": "#8d8d8a", "serious": "#d03b3b"}

RULES = """
.ink{fill:var(--text-primary)} .soft{fill:var(--text-secondary)} .grid{stroke:var(--grid)} .none{fill:none}
.line{fill:none;stroke-width:2;stroke-linejoin:round;stroke-linecap:round}
.s1{stroke:var(--series-1)} .s2{stroke:var(--series-2)} .s3{stroke:var(--series-3)} .s4{stroke:var(--series-4)}
.s5{stroke:var(--series-5)} .s0{stroke:var(--other)} .f1{fill:var(--series-1)} .f2{fill:var(--series-2)}
.f3{fill:var(--series-3)} .f4{fill:var(--series-4)} .f5{fill:var(--series-5)} .f0{fill:var(--other)}
.floor{fill:var(--surface-2)} .plain{fill:var(--grid)} .dark{fill:var(--text-primary)} .hole{fill:var(--surface-1)}
.wall{stroke:var(--text-primary)} .soft-line{stroke:var(--text-secondary)} .stop{stroke:var(--serious)}
.coarse{fill-opacity:.35} .beam{fill:var(--series-4);fill-opacity:.16} .cone{fill:var(--text-primary);fill-opacity:.22}
text{font-family:system-ui,sans-serif}
""".strip()


def viewer_slot(name: str) -> int:
    """Colour of a viewer: the first three people have their own, others share grey. The camera has the first."""
    if name == "camera":
        return 1
    number = name.rsplit(" ", 1)[-1]
    return int(number) + 1 if number.isdigit() and int(number) < 3 else 0


def standalone(svg: str) -> str:
    roles = "".join(f"--{k}:{v};" for k, v in LIGHT.items())
    return svg.replace(">", f"><style>svg{{{roles}background:var(--surface-1)}}{RULES}</style>", 1)


def _svg(box: str, label: str, parts: Iterable[str], extra: str = "") -> str:
    return (f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="{box}" role="img" '
            f'aria-label={quoteattr(label)}{extra}>'
            + "".join(parts) + "</svg>")


def _text(x: float, y: float, text: str, size: float, kind: str = "ink", anchor: str = "start") -> str:
    return (f'<text x="{x:.3f}" y="{y:.3f}" font-size="{size:g}" class="{kind}" text-anchor="{anchor}">'
            f'{escape(text)}</text>')


# --- the room from above ------------------------------------------------------------------------------------

def _xy(p: Sequence[float]) -> str:
    return f"{p[0]:.3f},{-p[1]:.3f}"


def room_map(shot: Mapping[str, Any]) -> str:
    """Metres on the floor, north up. The view box is in metres, so a click gives a place in the room."""
    surfaces = shot["room"]["surfaces"]
    ends = [(s["name"], s["use"], s["corner"],
             [s["corner"][i] + s["width"] * s["right"][i] for i in range(3)]) for s in surfaces]
    xs = [p[0] for e in ends for p in e[2:]] or [-3.0, 3.0]
    ys = [p[1] for e in ends for p in e[2:]] or [-3.0, 3.0]
    side_room = 0.2 + 0.078 * max((len(e[0]) for e in ends), default=0)  # for the names beside the walls
    x0, x1, y0, y1 = min(xs) - side_room, max(xs) + side_room, min(ys) - 0.4, max(ys) + 0.4

    def inside(angle: float, r: float) -> tuple[float, float]:
        """A place at this angle and distance from the staff, but not beyond the walls."""
        dx, dy = math.cos(angle), math.sin(angle)
        for d, low, high in ((dx, min(xs), max(xs)), (dy, min(ys), max(ys))):
            if abs(d) > 1e-9:
                r = min(r, max(low / d, high / d))
        return r * dx, r * dy

    out = [f'<rect x="{min(xs):.3f}" y="{-max(ys):.3f}" width="{max(xs) - min(xs):.3f}" '
           f'height="{max(ys) - min(ys):.3f}" class="floor"/>']
    # The beam: from the staff to where the middle row of tiles lands, with each viewer's share along the wall.
    tiles, lands = shot.get("tiles"), shot.get("lands") or []
    cols = tiles["cols"] if tiles else 16
    middle = lands[(len(lands) // cols // 2) * cols:][:cols] if lands else []
    hits = [(k, x[0], x[1]) for k, x in enumerate(middle) if x]
    if hits:
        out.append(f'<polygon points="0,0 {" ".join(_xy(h[2]) for h in hits)}" class="beam"/>')
    for c in shot["eye_safety"]["cones"]:
        az, half = math.radians(c["azimuth_deg"]), math.radians(c["half_angle_deg"])
        a, b = max(0.1, c["from_m"] - c["radius_m"]), c["to_m"] + c["radius_m"] + 0.8
        edge = [az - half + 2 * half * k / 12 for k in range(13)]
        corners = [inside(t, a) for t in edge] + [inside(t, b) for t in reversed(edge)]
        out.append(f'<polygon points="{" ".join(map(_xy, corners))}" class="cone"><title>kept dark for person '
                   f'{c["person"]}</title></polygon>')
    for name, use, p, q in ends:
        kind, dash = {"picture": ("wall", ""), "plain": ("soft-line", ""),
                      "never": ("stop", ' stroke-dasharray="0.1 0.07"')}[use]
        whole = math.dist(p, q) > 0.9 * min(max(xs) - min(xs), max(ys) - min(ys))
        out.append(f'<line x1="{p[0]:.3f}" y1="{-p[1]:.3f}" x2="{q[0]:.3f}" y2="{-q[1]:.3f}" class="{kind}" '
                   f'stroke-width="{0.03 if whole else 0.08}"{dash}><title>{escape(name)}: {use}</title></line>')
    if tiles:
        row = tiles["cells"][(tiles["rows"] // 2) * cols:][:cols]
        for (k, wall, p), (m, wall2, q) in zip(hits, hits[1:]):
            if m == k + 1 and wall == wall2 and row[k].isdigit() and row[m] == row[k]:
                slot = viewer_slot(tiles["names"][int(row[k])])
                out.append(f'<line x1="{p[0]:.3f}" y1="{-p[1]:.3f}" x2="{q[0]:.3f}" y2="{-q[1]:.3f}" class="s{slot}" '
                           'stroke-width="0.09"/>')
    targets = {v["name"]: v["target"] for v in shot["picture"]["viewers"]}
    for person in shot["people"]:
        x, y = person["head"][:2]
        if person["name"] in targets:
            t = targets[person["name"]]
            out.append(f'<line x1="{x:.3f}" y1="{-y:.3f}" x2="{t[0]:.3f}" y2="{-t[1]:.3f}" class="soft-line" '
                       'stroke-width="0.015" stroke-dasharray="0.06 0.05"/>')
        out.append(f'<circle cx="{x:.3f}" cy="{-y:.3f}" r="0.13" class="f{viewer_slot(person["name"])}"/>')
        out.append(_text(x, -y + 0.32, person["name"], 0.15, "ink", "middle"))
    sharp = shot["picture"].get("sharp")
    if sharp:
        x, y = sharp["spot"][:2]
        x, y = (c + (0.45 if c < -0.6 else -0.45 if c > 0.6 else 0.0) for c in (x, y))  # the name goes inside the wall
        out.append(f'<circle cx="{sharp["spot"][0]:.3f}" cy="{-sharp["spot"][1]:.3f}" r="0.11" class="none wall" '
                   f'stroke-width="0.035"><title>full detail here: {escape(sharp["why"])}</title></circle>')
        out.append(_text(x, -y, "sharp", 0.13, "ink", "middle"))
    film = shot["picture"]["camera"]
    if film:
        (x, y), (tx, ty) = film["eye"][:2], film["target"][:2]
        az, half = math.atan2(ty - y, tx - x), math.atan(0.5 * 24.9e-3 / film["focal"])
        far = math.dist((x, y), (tx, ty))
        for s in (-half, half):
            out.append(f'<line x1="{x:.3f}" y1="{-y:.3f}" x2="{x + far * math.cos(az + s):.3f}" '
                       f'y2="{-(y + far * math.sin(az + s)):.3f}" class="s1" stroke-width="0.02"/>')
        out += [f'<rect x="{x - 0.1:.3f}" y="{-y - 0.08:.3f}" width="0.2" height="0.16" class="f1"/>',
                _text(x, -y + 0.32, "camera", 0.15, "ink", "middle")]
    out += ['<circle cx="0" cy="0" r="0.07" class="dark"/>', _text(0.0, 0.25, "staff", 0.15, "ink", "middle")]
    for name, _, p, q in ends:  # names last, so that nothing covers them
        x, y = 0.5 * (p[0] + q[0]), 0.5 * (p[1] + q[1])
        side = abs(q[1] - p[1]) > abs(q[0] - p[0])
        if side:
            out.append(_text(x + (0.08 if x > 0 else -0.08), -y, name, 0.13, "soft", "start" if x > 0 else "end"))
        else:
            out.append(_text(x, -y + (-0.12 if y > 0 else 0.22), name, 0.13, "soft", "middle"))
    return _svg(f"{x0:.3f} {-y1:.3f} {x1 - x0:.3f} {y1 - y0:.3f}", "The room from above", out)


# --- the picture's tiles ------------------------------------------------------------------------------------

def raster(shot: Mapping[str, Any]) -> str:
    tiles = shot.get("tiles")
    if not tiles:
        return _svg("0 0 640 392", "No picture", [
            '<rect width="640" height="360" rx="4" class="dark"/>',
            _text(320, 384, shot["laser"]["why_dark"] or "no picture", 16, "soft", "middle")])
    cols, rows, out = tiles["cols"], tiles["rows"], ['<rect width="640" height="360" rx="4" class="dark"/>']
    w, h = 640 / cols, 360 / rows
    words = {".": "plain light", "#": "kept dark for eyes", " ": "nothing to draw on"}
    fine = tiles["fine"] if shot["picture"].get("sharp") else ""
    for k, cell in enumerate(tiles["cells"]):
        if cell in "# ":
            continue
        kind = "plain" if cell == "." else f"f{viewer_slot(tiles['names'][int(cell)])}"
        what = words.get(cell) or tiles["names"][int(cell)]
        if fine and cell.isdigit():
            kind, what = (kind, f"{what}, full detail") if fine[k] == "1" else (f"{kind} coarse", f"{what}, coarse")
        out.append(f'<rect x="{k % cols * w + 1:.1f}" y="{k // cols * h + 1:.1f}" width="{w - 2:.1f}" '
                   f'height="{h - 2:.1f}" class="{kind}"><title>{escape(what)}</title></rect>')
    x = 0.0
    shown = [(f"f{viewer_slot(n)}", n, tiles["cells"].count(str(i))) for i, n in enumerate(tiles["names"])]
    shown += [("plain", "plain light", tiles["cells"].count(".")), ("dark", "dark", tiles["cells"].count("#"))]
    for kind, name, count in shown:
        if count:
            text = f"{name} {100 * count / (cols * rows):.0f}%"
            out += [f'<rect x="{x:.0f}" y="372" width="12" height="12" rx="2" class="{kind}"/>',
                    _text(x + 18, 383, text, 14)]
            x += 40 + 7.4 * len(text)
    if fine:
        out.append(_text(640, 383, f"full detail {100 * fine.count('1') / (cols * rows):.0f}%, the rest dimmed", 14,
                         "soft", "end"))
    return _svg("0 0 640 392", "The picture's tiles and who sees them", out)


# --- lines over time ----------------------------------------------------------------------------------------

def _steps(low: float, high: float) -> list[float]:
    """Three to six round numbers that enclose the range."""
    span = max(high - low, 1e-9)
    step = 10 ** math.floor(math.log10(span / 3))
    step *= next(m for m in (1, 2, 5, 10) if span / (m * step) <= 5)
    first, last = math.floor(low / step + 1e-9), math.ceil(high / step - 1e-9)
    return [round(k * step, 9) for k in range(first, last + 1)]


def lines(title: str, unit: str, times: Sequence[float], series: Mapping[str, Sequence[float | None]],
          low: float | None = None, high: float | None = None) -> str:
    """One axis, thin lines, the name and last value of each line at its end."""
    left, right, top, bottom = 44, 508, 30, 186
    head = [_text(0, 14, f"{title}, {unit}", 14)]
    known = [v for values in series.values() for v in values if v is not None]
    if len(times) < 2 or not known:
        return _svg("0 0 640 216", title, [*head, _text(320, 110, "waiting for data", 14, "soft", "middle")])
    ticks = _steps(min(known) if low is None else min(low, *known), max(known) if high is None else max(high, *known))
    lo, hi = ticks[0], ticks[-1] if ticks[-1] > ticks[0] else ticks[0] + 1
    t0, t1 = times[0], times[-1]

    def x(t: float) -> float:
        return left + (right - left) * (t - t0) / max(t1 - t0, 1e-9)

    def y(v: float) -> float:
        return bottom - (bottom - top) * (v - lo) / (hi - lo)

    out = list(head)
    for v in ticks:
        out += [f'<line x1="{left}" x2="{right}" y1="{y(v):.1f}" y2="{y(v):.1f}" class="grid"/>',
                _text(left - 8, y(v) + 4, f"{v:g}", 12, "soft", "end")]
    ago = t1 - t0
    word = f"{ago:.0f} s ago" if ago < 120 else f"{ago / 60:.0f} min ago"
    out += [_text(left, 206, word, 12, "soft"), _text(right, 206, "now", 12, "soft", "end")]
    ends: list[tuple[float, str, float, int]] = []
    for name, values in series.items():
        slot, run, started = SERIES.get(name, 0), [], False
        for t, value in zip(times, values):
            if value is None:
                started = False
                continue
            run.append(f"{'L' if started else 'M'}{x(t):.1f} {y(value):.1f}")
            started = True
        if run:
            out.append(f'<path d="{"".join(run)}" class="line s{slot}"/>')
            last = next(v for v in reversed(values) if v is not None)
            ends.append((y(last), name, last, slot))
    ends.sort()
    places: list[float] = []
    for end in ends:  # labels keep 15 units apart
        places.append(max(end[0], places[-1] + 15) if places else end[0])
    over = max(0.0, places[-1] - bottom)
    for place, (_, name, last, slot) in zip(places, ends):
        out += [f'<circle cx="{right + 12}" cy="{place - over:.1f}" r="4" class="f{slot}"/>',
                _text(right + 21, place - over + 4, f"{name} {last:.{0 if abs(last) >= 20 else 1}f}", 12)]
    return _svg("0 0 640 216", title, out,
                f' data-left="{left}" data-right="{right}" data-from="{t0:.2f}" data-to="{t1:.2f}"')


def temperatures(history: Sequence[Mapping[str, Any]]) -> str:
    names = [n for n in ("computer", "accelerator", "spine", "battery", "head")
             if any(h["temperatures"].get(n) is not None for h in history)]
    return lines("Temperatures", "°C", [h["time"] for h in history],
                 {n: [h["temperatures"].get(n) for h in history] for n in names}, low=20)


def charge(history: Sequence[Mapping[str, Any]]) -> str:
    return lines("Battery", "% of a full charge", [h["time"] for h in history],
                 {"charge": [None if h["charge"] is None else 100 * h["charge"] for h in history]}, low=0, high=100)


def sway(samples: Sequence[tuple[float, float, float]]) -> str:
    return lines("Lean of the staff", "mrad", [s[0] for s in samples],
                 {"sideways": [s[1] for s in samples], "forwards": [s[2] for s in samples]})
