"""The figure and tables of docs/MULTISENSOR_TURRET.md, and ``turret.json`` with every number it quotes."""

from __future__ import annotations

import json
import math
import time
from pathlib import Path

from . import strobe, turret
from .demo import finite, rounded
from .eyetap import FRAME, GEN1, HD309_ACTIVE, STROBE
from .eyetap_figures import GLASS_FILL
from .figures import AQUA, BLUE, CRITICAL, GRID, INK, MUTED, ORANGE, SURFACE, Axes, Svg
from .holodeck import HD309
from .holodeck_figures import OUTLINE, PALE, STEPS, WALL_FILL
from .holodeck_tables import _table

SENSOR_FILL = "#fdeee6"


# --- figure ---------------------------------------------------------------------------------

def _plan(svg: Svg, cx: float, cy: float, k: float) -> None:
    """Looking down the beam at the plate and the four stations, in millimetres."""
    d = 1e3 * GEN1.plate
    ring = 0.5e3 * turret.ring_diameter(GEN1.plate)

    def at(r: float, side: float, azimuth: float) -> tuple[float, float]:
        a = math.radians(azimuth)
        return cx + k * (r * math.cos(a) - side * math.sin(a)), cy - k * (r * math.sin(a) + side * math.cos(a))

    def block(r0: float, r1: float, half: float, azimuth: float, fill: str, stroke: str, width=1.4) -> None:
        svg.path([at(r0, -half, azimuth), at(r1, -half, azimuth), at(r1, half, azimuth), at(r0, half, azimuth)],
                 stroke, width, fill, close=True)

    svg.circle(cx, cy, k * ring, WALL_FILL, OUTLINE, 1.5)
    fan = math.tan(0.5 * HD309.fov_h)
    svg.path([at(0, 0, 180), at(ring - 9, (ring - 9) * fan, 180), at(ring - 9, -(ring - 9) * fan, 180)],
             fill=PALE, close=True, opacity=0.75)
    front = d - 1e3 * turret.LENS_AHEAD
    for azimuth in (0, 90):  # whole cameras: barrel, board, plug
        block(front, front + 18, 7, azimuth, SENSOR_FILL, ORANGE)
        block(front + 18, front + 25, 12.5, azimuth, SENSOR_FILL, ORANGE)
    block(front, front + 4, 4, 180, SENSOR_FILL, ORANGE)
    block(front, front + 9, 6, 270, SENSOR_FILL, ORANGE)
    half = 0.5e3 * 0.036
    block(-half * math.sqrt(0.5), half * math.sqrt(0.5), half, 0, GLASS_FILL, AQUA, 2.4)
    svg.path([at(0, 0, 0), at(front, 0, 0)], ORANGE, 2.4, dash="5 6")
    svg.circle(cx, cy, 8, SURFACE, BLUE, 2.2)
    svg.circle(cx, cy, 2.6, BLUE)
    # Which way it would turn.
    arc = [at(30, 0, a) for a in range(28, 66, 3)]
    svg.path(arc, MUTED, 1.6)
    (x0, y0), (x1, y1) = arc[-2:]
    a = math.atan2(y1 - y0, x1 - x0)
    svg.path([(x1 + s * math.cos(a + t), y1 + s * math.sin(a + t)) for s, t in ((8, 0), (5, 2.2), (5, -2.2))],
             fill=MUTED, close=True)

    def words(x: float, y: float, title: str, *lines: str, anchor: str = "start") -> None:
        svg.text(x, y, title, 12.5, INK, anchor, "600", halo=True)
        for n, line in enumerate(lines):
            svg.text(x, y + 15 * (n + 1), line, 11.5, MUTED, anchor, halo=True)

    edge = k * ring
    words(cx + edge + 8, cy - 22, "0° infrared eyes", "Works. The plate", "stays here")
    words(cx, cy - edge - 38, "90° colour", "Sharp picture, but the camera beside the lens sees colour better",
          anchor="middle")
    words(cx - edge - 8, cy - 22, "180° photodiode", "Works. The waste", "light lands here", anchor="end")
    words(cx, cy + edge + 20, "270° thermal", "The front window blocks it: give it its own hole in the collar",
          anchor="middle")
    x, y = at(-26, -30, 0)
    svg.line(cx - 6, cy + 6, x + 4, y - 11, MUTED, 1)
    svg.text(x, y, "beam, toward you", 11.5, INK, "middle", halo=True)
    x, y = at(-17, 21, 0)
    svg.text(x, y, "plate", 11.5, INK, "middle", halo=True)


def _smear(svg: Svg, box) -> None:
    ax = Axes(svg, box, (1e-6, 2e-2), (0.1, 3000), True, True)
    ax.frame((), (), "", "")
    for v, name in ((1e-6, "1 µs"), (1e-5, "10 µs"), (1e-4, "100 µs"), (1e-3, "1 ms"), (1e-2, "10 ms")):
        svg.line(ax.px(v), ax.y, ax.px(v), ax.y + ax.h, GRID)
        svg.text(ax.px(v), ax.y + ax.h + 17, name, 11.5, MUTED, "middle")
    for v in (0.1, 1, 10, 100, 1000):
        svg.line(ax.x, ax.py(v), ax.x + ax.w, ax.py(v), GRID)
        svg.text(ax.x - 7, ax.py(v) + 4, f"{v:,g}", 11.5, MUTED, "end")
    svg.text(ax.x + ax.w / 2, ax.y + ax.h + 35, "time the sensor collects light", 12, MUTED, "middle")
    for rpm, colour, level in ((15, STEPS[0], 12), (300, STEPS[1], 80), (3600, STEPS[3], 500)):
        times = [1e-6 * 2e4 ** (n / 80) for n in range(81)]
        seen = [(t, turret.smear(rpm, t)) for t in times if 0.1 <= turret.smear(rpm, t) <= 3000]
        ax.plot([t for t, _ in seen], [s for _, s in seen], colour, 2.2)
        t = level * turret.EYE_PIXEL / turret.sweep(rpm, 1.0)
        svg.text(ax.px(t) - 8, ax.py(level), f"{rpm:,} rpm", 11.5, INK, "end", halo=True)
    ax.threshold(turret.SHARP, "half a pixel: still sharp")
    for t, name, up in ((STROBE, "today's flash", 6), (turret.LEPTON_TAU, "thermal pixel", 20)):
        svg.line(ax.px(t), ax.y + 2 - up, ax.px(t), ax.y + ax.h, MUTED, 1.2, "3 4")
        svg.text(ax.px(t) - 4, ax.y - up, name, 11.5, INK, "end")


def _timing(svg: Svg, x: float, y: float, width: float) -> None:
    """Three laser frames, and what each scheme does in them."""
    k = width / (3 * FRAME)
    rows = ("Laser picture", "Infrared flash, plate fixed", "View, plate at 3,600 rpm")
    for n, name in enumerate(rows):
        svg.text(x - 10, y + 13 + 34 * n, name, 12, INK, "end")
    for n in range(3):
        start = x + k * n * FRAME
        dark = start + k * HD309_ACTIVE
        svg.rect(start, y, k * HD309_ACTIVE, 18, BLUE, rx=2)
        svg.rect(dark + 0.5 * k * (turret.GAP - STROBE), y + 34, k * STROBE, 18, ORANGE, rx=2)
        svg.line(dark, y - 4, dark, y + 92, OUTLINE, 1, "3 3")
        svg.line(start + k * FRAME, y - 4, start + k * FRAME, y + 92, OUTLINE, 1, "3 3")
        svg.path([(start, y + 88), (start + k * FRAME, y + 68)], MUTED, 1.6)
        svg.path([(dark, y + 88 - 20 * HD309_ACTIVE / FRAME), (start + k * FRAME, y + 68)], CRITICAL, 3)
    svg.line(x, y + 88, x + width, y + 88, GRID)
    lock = turret.frame_lock(3600)
    svg.text(x, y + 108, f"In each {1e3 * turret.GAP:.1f} ms gap a plate at 3,600 rpm sweeps the view through "
             f"{lock['gap_deg']:.0f}° (red). A sharp picture allows {lock['longest_flash_us']:.1f} µs of light, "
             "not 2 ms.", 12, MUTED)


def draw(path: Path) -> None:
    svg = Svg(1000, 800, "One diverter with sensors all round it",
              "Plan of a 45-degree plate with four stations at the same distance, a chart of smear against "
              "exposure for three spin rates, and a timing strip of three laser frames.")
    svg.heading("Every station shares the projector's viewpoint. Spinning between them smears the picture",
                "Left: looking down the beam, to scale, all four sensors 23.6 mm from the plate. "
                "Orange: light from an eye. Pale blue: rejected laser light.")
    _plan(svg, 290, 330, 2.7)
    svg.text(290, 548, f"Ring of full cameras: Ø{1e3 * turret.ring_diameter(GEN1.plate):.0f} mm in Gen 1",
             12, MUTED, "middle")
    svg.text(620, 92, "Smear in the eye camera, pixels", 12.5, INK, weight="600")
    _smear(svg, (630, 140, 336, 366))
    svg.line(24, 588, 976, 588, GRID)
    svg.text(24, 614, "Timing: three frames of the 60 Hz laser", 12.5, INK, weight="600")
    _timing(svg, 220, 634, 750)
    whole = 1e3 * turret.excursion(turret.SENSORS[2])
    svg.text(220, 778, f"Stepping to another station and back takes {whole:.0f} ms. A walking head moves "
             f"{turret.drift(1e-3 * whole):.2f} m meanwhile, so step only while the picture is dark.", 12, MUTED)
    svg.save(path)


# --- tables ----------------------------------------------------------------------------------------

def _n(x: float) -> str:
    return "—" if x is None else f"{x:.2g}" if x < 10 else f"{x:,.0f}"


def stations(r: dict) -> list[str]:
    rows = [[f"{s['azimuth_deg']:.0f}°", name[0].upper() + name[1:], f"{s['camera_to_plate_mm']:.2f}",
             f"{s['path_m']:.3f}", f"{s['miss_mm']:.2f}"] for s, name in zip(r["stations"], turret.STATIONS)]
    return _table(["Station", "Sensor", "Pupil to plate, mm", "Pupil to a spot 2 m out, m",
                   "Most it disagrees with the projector, 0.5 to 5 m, mm"], rows)


def smear(r: dict) -> list[str]:
    rows = [[f"{int(rpm):,}", *(_n(v) for v in by.values())] for rpm, by in r["smear_px"].items()]
    flashes = ("1 µs", "10 µs", "100 µs", "500 µs", "2 ms")
    return _table(["Spin, rpm", *(f"{f}, px" for f in flashes)], rows)


def sensors(r: dict) -> list[str]:
    rows = [[name, s["why"], _n(s["rpm"]), f"{s['excursion_ms']:.0f}", f"{s['drift_m']:.2f}"]
            for name, s in r["sensors"].items()]
    return _table(["Sensor", "How long it must look", "Fastest continuous spin, rpm",
                   "One step there and back, ms", "Walking head moves meanwhile, m"], rows)


def colour(r: dict) -> list[str]:
    rows = []
    for key, pale in r["colour"]["pale"].items():
        dark = r["colour"]["dark"][key]
        frames = "never" if pale["frames"] is None else f"{pale['frames']:,.0f}"
        name = f"**{pale['name']}**" if key == "side" else pale["name"]
        rows.append([name, f"{100 * pale['to_wall']:.0f}%", f"{pale['stray']:.2f}×", f"{pale['snr']:.1f}",
                     f"{pale['best']:.0f}" if pale["best"] >= 10 else f"{pale['best']:.1f}", frames,
                     f"{dark['best']:.0f}" if dark["best"] >= 10 else f"{dark['best']:.1f}"])
    return _table(["Colour camera looks through", "Picture reaching the wall", "Stray light against the picture",
                   "Signal to noise, one frame", "Best after averaging", "Frames to reach 20",
                   "Best on 7% dark paint"], rows)


def windows(r: dict) -> list[str]:
    def pct(x: float) -> str:
        return "0" if x == 0 else f"{100 * x:.0f}%"

    rows = [[name, "passes", *(pct(v) for v in got)] for name, got in r["windows"].items()]
    rows += [[name + " mirror", "reflects", *(pct(v) for v in got)] for name, got in r["mirrors"].items()]
    return _table(["Material", "", "Visible", "850 nm", "8 to 14 µm (body heat)"], rows)


def parts(r: dict) -> list[str]:
    rows = [[name, f"{usd:.0f}", f"{g:.0f}"] for name, usd, _, g in r["bom"]]
    return _table(["Part", "$, estimated", "g"], rows)


def spinning(r: dict) -> list[str]:
    rows = [[f"{int(rpm):,}", f"{s['looks_per_s']:.0f}", f"{s['head_moves_m']:.2f}", _n(s["flash_us"]),
             f"{math.ceil(s['modules']):,}", f"{s['peak_w']:,.0f}", f"{100 * s['class1_flash']:.1g}%"]
            for rpm, s in r["strobe"]["spinning"].items()]
    return _table(["Spin, rpm", "Eye pictures a second", "Walking head moves between two, m",
                   "Longest sharp flash, µs", "Laser modules for today's light", "Light at the peak, W",
                   "Of the Class 1 limit, one flash"], rows)


def schemes(r: dict) -> list[str]:
    rows = [[f"**{name}**" if n < 2 else name, f"{s['looks']:.0f}", _n(s["flash_us"]), f"{s['smear']:g}",
             f"{s['snr']:.1f}", f"{s['modules']:,}" if s["modules"] else "—", f"{s['places']}"]
            for n, (name, s) in enumerate(r["strobe"]["options"].items())]
    return _table(["Scheme", "Eye pictures a second", "Flash, µs", "Smear from turning, pixels",
                   "Signal to noise, eye at 3 m", "Laser modules", "Places a sensor can stand"], rows)


TABLES = (stations, smear, sensors, colour, windows, parts, spinning, schemes)


def report() -> dict:
    return turret.report() | {"strobe": strobe.report()}


def run(out: str, tables: bool = False) -> int:
    started = time.time()
    folder = Path(out)
    folder.mkdir(parents=True, exist_ok=True)
    result = rounded(finite(report()))
    draw(folder / "eyetap_multisensor_turret.svg")
    (folder / "turret.json").write_text(json.dumps(result, indent=2, allow_nan=False) + "\n")
    if tables:
        for make in TABLES:
            print(f"\n{make.__name__}\n", *make(result), sep="\n")
    print(f"Wrote a figure and turret.json to {folder}/ ({time.time() - started:.0f} s)")
    return 0
