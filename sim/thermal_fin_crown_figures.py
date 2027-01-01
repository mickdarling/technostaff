"""The figure and tables of docs/UNIFIED_FIN_CROWN_THERMAL.md, and ``crown_heat.json`` with every number it quotes."""

from __future__ import annotations

import json
import math
import time
from pathlib import Path

from . import open_crown as oc
from . import thermal_fin_crown as heat
from .demo import finite, rounded
from .figures import BLUE, CRITICAL, INK, MUTED, Axes, Svg
from .holodeck_figures import OUTLINE, PALE, WALL_FILL
from .holodeck_tables import _table
from .thermal import PROJECTOR_LIMIT, ROOM

ORDER = ("nylon", "nylon_fan", "metal", "ribs_8", "ribs", "ribs_24")
DRAWN = (*ORDER, "ribs_fan")

# --- figure ---------------------------------------------------------------------------------------------------


def _side(svg: Svg, cx: float, floor: float, k: float) -> None:
    """The crown from the side, straight at one post, so that two others make its outline. ``floor`` is the neck's
    bottom, ``k`` pixels to the millimetre."""
    ribs, crown = heat.RIBS, oc.GEN1
    high, root = 1e3 * heat.HIGH, 500.0 * heat.WIDE
    axis = high - crown.lid[-1][1]  # the mirror's height above the neck's bottom
    under, top = axis + crown.fin.ends[1], axis + crown.fin.ends[1] + 21.0

    def at(x: float, z: float) -> tuple[float, float]:
        return cx + k * x, floor - k * z

    light = [(-150.0, 78.0), (-20.0, 8.0), (20.0, 8.0), (150.0, 78.0), (150.0, -42.0), (30.0, -42.0), (-30.0, -42.0),
             (-150.0, -42.0)]
    svg.path([at(x, axis + z) for x, z in light], fill=PALE, close=True, opacity=0.45)
    svg.path([at(x, z) for x, z in ((-38.0, -60.0), (38.0, -60.0), (38.0, 0.0), (-38.0, 0.0))], OUTLINE, 1.2, WALL_FILL,
             close=True)
    svg.path([at(x, z) for x, z in ((-root, 0.0), (root, 0.0), (root, high), (-root, high))], OUTLINE, 1.2, WALL_FILL,
             close=True)
    svg.path([at(x, z) for x, z in ((-75.0, under), (75.0, under), (75.0, top), (-75.0, top))], OUTLINE, 1.2, WALL_FILL,
             close=True)
    heights = [1e3 * ribs.low + k_ / 40 * 1e3 * ribs.length for k_ in range(41)]
    for n in range(-ribs.count // 4, ribs.count // 4 + 1):
        turn = math.sin(math.tau * n / ribs.count)
        post = n % (ribs.count // 4) == 0
        edge = [at(1e3 * ribs.edge(1e-3 * z) * turn, z) for z in heights]
        if abs(n) == ribs.count // 4:  # seen from its broad side
            back = [at(root * turn, heights[-1]), at(root * turn, heights[0])]
            svg.path([*edge, *back], BLUE, 1.0, BLUE, close=True)
        elif not post:
            svg.path(edge, BLUE, 1.3)
    for side in (-1.0, 1.0):  # two posts, hollow where the light passes, with their feet between the ears
        foot = ((43.5, 0.0), (60.0, 8.0), (75.0, 30.0), (75.0, 56.5), (60.0, 56.5), (43.5, 60.0))
        svg.path([at(side * x, axis + crown.fin.ends[0] - 56.0 + z) for x, z in foot], INK, 1.0, INK, close=True)
        up = [crown.fin.ends[0] + j / 30 * (crown.fin.ends[1] - crown.fin.ends[0]) for j in range(31)]
        inner = [at(side * (crown.fin.outer - crown.fin.depth(z)), axis + z) for z in up]
        outer = [at(side * crown.fin.outer, axis + z) for z in reversed(up)]
        svg.path([*inner, *outer], INK, 1.0, INK, close=True)
    low, tall = crown.fin.ends[0] - 56.0, crown.fin.ends[1]
    svg.path([at(x, axis + z) for x, z in ((-1.0, low), (1.0, low), (1.0, tall), (-1.0, tall))], INK, 1.0, INK,
             close=True)
    for z, words in ((top - 6.0, "deck"), (axis + 30.0, "post: steel, thin"), (axis - 4.0, "the picture's light"),
                     (1e3 * ribs.knee - 14.0, f"{ribs.count - 4} ribs and 4 posts"), (18.0, "neck: the projector is"),
                     (4.0, "inside"), (-34.0, "camera collar")):
        x, y = at(92.0, z)
        svg.text(x, y, words, 12, INK if z > -20 else MUTED, halo=True)


def draw(r: dict, path: Path) -> None:
    svg = Svg(1000, 530, "Ribs round the neck of the open crown, and what they do for the projector",
              "Left, the crown from the side with ribs that sweep up into its posts. Right, the temperature round the "
              "projector in a 22 degree room for seven necks, against the projector's limit of 35 degrees.")
    svg.heading("Plastic bakes the projector. Metal ribs bring it near its limit, and a quiet fan well below",
                f"Calculated, in still air at {ROOM:.0f} °C, with the projector and its {r['lower_W']:.1f} W of "
                "neighbours running all the time")
    _side(svg, 180, 448, 1.0)
    svg.text(36, 88, "From the side, to scale", 13, INK, weight="600")
    plot = Axes(svg, (690, 128, 270, 320), (ROOM, 62.0), (0.0, 1.0))
    svg.text(478, 88, "Air round the projector", 13, INK, weight="600")
    plot.frame((22, 30, 40, 50, 60), (), "°C")
    x = plot.px(PROJECTOR_LIMIT)
    svg.line(x, plot.y - 4, x, plot.y + plot.h, CRITICAL, 1.5, "5 4")
    svg.text(x, plot.y - 10, f"its maker's limit, {PROJECTOR_LIMIT:.0f} °C", 12, INK, "middle", halo=True)
    for n, key in enumerate(DRAWN):
        neck = r["necks"][key]
        y = plot.y + 10 + 44 * n
        mine = key == "ribs_fan"
        svg.text(plot.x - 12, y + 17, neck["name"], 12.5, INK, "end", weight="600" if mine else "normal")
        svg.rect(plot.x, y, plot.px(neck["air_C"]) - plot.x, 24, BLUE if mine else PALE, rx=2)
        end = plot.px(neck["air_C"])
        svg.text((x if x - 24 < end < x else end) + 6, y + 17, f"{neck['air_C']:.0f}", 12.5, INK, halo=True)
    svg.save(path)


# --- tables ---------------------------------------------------------------------------------------------------

WHERE = {"shaft": "Shaft: computer, accelerator, losses of the supplies",
         "neck": "**Neck: projector and distance sensors**", "collar": "Camera collar",
         "hub": "Hub under the deck: two motors, one camera", "foot": "Foot: interlock, relay, fan"}
ROOMS = tuple(f"{t:g}" for t in heat.ROOMS)


def loads(r: dict) -> list[str]:
    total = sum(r["ledger"].values())
    rows = [[WHERE[k], f"{w:.1f}", f"{100 * w / total:.0f}%"] for k, w in
            sorted(r["ledger"].items(), key=lambda kv: -kv[1])]
    return _table(["Where", "W", "Share"], [*rows, ["All of it", f"{total:.1f}", "100%"]])


def necks(r: dict) -> list[str]:
    rows = []
    for key in (*ORDER, "ribs_36", "short"):
        n = r["necks"][key]
        cells = [n["name"], f"{n['air_C']:.0f} °C", f"{n['projector_C']:.0f} °C", f"{n['wall_C']:.0f} °C",
                 f"{round(n['warmest_room_C'])} °C".replace("-", "−")]
        rows.append([f"**{c}**" for c in cells] if key == "ribs" else cells)
    return _table([f"Neck, in a room at {ROOM:.0f} °C", "Air round the projector", "The projector's metal",
                   "The neck, outside", "Good up to a room of"], rows)


def rooms(r: dict) -> list[str]:
    rows = [[r["necks"][k]["name"], *(f"{r['necks'][k]['by_room'][t]:.0f} °C" for t in ROOMS)]
            for k in ("nylon", "metal", "ribs")]
    for name, key in (("The same ribs, distance sensors on half the time", "rest"),
                      ("**The same ribs, and the fan**", "both"), ("All three", "everything")):
        rows.append([name, *(f"{r[key]['by_room'][t]:.0f} °C" for t in ROOMS)])
    return _table(["Air round the projector, in a room at", *(f"{t} °C" for t in ROOMS)], rows)


def light(r: dict) -> list[str]:
    def cell(ends: list[float]) -> str:
        low, high = (f"{100 * share:.0f}%" if share else "off" for share in ends)
        return low if low == high else f"{low.removesuffix('%')} to {high}"

    rows = []
    for key, name in (("ribs", "16 ribs, no fan, or the fan has failed"),
                      ("rest", "No fan, distance sensors on half the time"), ("both", "**16 ribs and the fan**"),
                      ("bad", "The same, with every guess about the air on the bad side")):
        of = r["light"][key]
        rows.append([name, *(cell(of["by_room"][t]) for t in ROOMS), f"{of['full_to_C']:.0f} °C"])
    return _table(["Share of the picture's light, in a room at", *(f"{t} °C" for t in ROOMS), "Full light up to"], rows)


def fans(r: dict) -> list[str]:
    rows = [[f"{f['name'].split('-')[0]}{', **chosen**' if k == 'quiet' else ''}", f"{f['l_per_s']:.2f} L/s",
             f"{f['dBA']:.0f} dB(A)", f"{f['W']:.2f} W", f"{f['air_K']:.0f} K", f"{f['full_to_C']:.0f} °C"]
            for k, f in r["fans"].items()]
    return _table(["Fan from Sunon, 30 × 30 × 10 mm, 5 V", "Air through the neck", "Noise at 1 m", "Draws",
                   "Air round the projector, above the room", "Full light up to"], rows)


def blown(r: dict) -> list[str]:
    rows = [[n["name"], f"{n['air_C']:.0f} °C", f"{n['projector_C']:.0f} °C", f"{n['full_to_C']:.0f} °C"]
            for n in (r["necks"][k] for k in ("nylon_blown", "metal_fan", "ribs_fan"))]
    return _table([f"Neck with the fan, in a room at {ROOM:.0f} °C", "Air round the projector", "The projector's metal",
                   "Full light up to"], rows)


def posts(r: dict) -> list[str]:
    p = r["posts"]
    share = {k: f"{100 * p[k] / p['ribs']:.0f}%" for k in p}
    return _table(["What sheds the heat", "W for each degree", "Against the ribbed neck"], [
        ["Four steel posts, hollow, as drawn", f"{p['steel']:.3f}", share["steel"]],
        ["The same in aluminium", f"{p['aluminium']:.3f}", share["aluminium"]],
        ["Four aluminium posts, 15 mm deep all the way", f"{p['aluminium_straight']:.3f}", share["aluminium_straight"]],
        ["**The ribbed neck**", f"**{p['ribs']:.2f}**", "**100%**"]])


def shaft(r: dict) -> list[str]:
    rows = []
    for key, name in (("collar", "Finned collar, 16 fins"), ("blades", "Thermal spine, 16 blades")):
        for w, words in ((heat.COMPUTE_W, "as planned"), (heat.BUSY_W, "everything flat out")):
            rows.append([f"{name}, {w:g} W, {words}", *(f"{r['shaft'][key][f'{w:g} W, {t} C']:.0f} °C" for t in ROOMS)])
    return _table(["Hottest metal on the shaft, in a room at", *(f"{t} °C" for t in ROOMS)], rows)


def longer(r: dict) -> list[str]:
    rows = [[f"{name[0].upper()}{name[1:]}", f"{v['C']:.0f} °C", f"{v['grams']:.0f}", "yes" if v["holds"] else "no"]
            for name, v in r["longer"].items()]
    return _table([f"Collar at {heat.COMPUTE_W:g} W in a room at {ROOMS[-1]} °C", "Hottest metal", "Finned length, g",
                   f"Under {heat.GRIP:.0f} °C?"], rows)


TABLES = (loads, necks, rooms, light, fans, blown, posts, shaft, longer)


def run(out: str, tables: bool = False) -> int:
    started = time.time()
    folder = Path(out)
    folder.mkdir(parents=True, exist_ok=True)
    result = rounded(finite(heat.report()))
    draw(result, folder / "crown_heat.svg")
    (folder / "crown_heat.json").write_text(json.dumps(result, indent=2, allow_nan=False) + "\n")
    if tables:
        for make in TABLES:
            print(f"\n{make.__name__}\n", *make(result), sep="\n")
    print(f"Wrote a figure and crown_heat.json to {folder}/ ({time.time() - started:.0f} s)")
    return 0
