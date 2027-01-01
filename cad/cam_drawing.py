"""The cam crown in its three states, cut down the middle, from the real parts. Lines only, no Blender.

    python3 -m cad.cam_crown --draw     # writes docs/figures/cam_crown_states.svg

The light is the model's: each line is one point of the picture, and ``cad.cam_crown`` has checked that such lines pass.
"""

from __future__ import annotations

import math
from collections.abc import Iterable
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path

from sim import cam_crown as study
from sim.axial_flashlight import HIGH
from sim.cam_crown import CROWN
from sim.figures import AQUA, BLUE, INK, MUTED, ORANGE, Svg

from . import cam_crown as cam
from .kernel import Mesh, box, plane
from .views import VIEWS, section_loops, visible_lines

OUT = Path(__file__).parents[1] / "docs/figures/cam_crown_states.svg"
LOW, WIDE = -122.0, 129.0  # mm: where the drawing ends, below the tilt axis and to the sides
TILT_Z = cam.D["tilt_z"]
METAL, NYLON, FAINT, PALE = "#b9bec5", "#7d838c", "#9aa0a8", "#eceef1"

STANDS = {"crown_neck": METAL, "crown_lid": NYLON, "projector": PALE, "crown_fins": METAL, "cam_hub": NYLON,
          "cam_deck": METAL, "cam_ring": NYLON, "cam_panes": AQUA}
MOVES = {"cam_yoke": NYLON, "axial_tilt_motor": PALE, "cam_cradle": METAL, "cam_rails": PALE, "cam_tray": NYLON,
         "cam_mirror": AQUA}
STATES = (("Steered", "level, at a wall", 0.0, BLUE), ("Retracted", "straight up, through the top", cam.PARK, BLUE),
          ("Down to the foot", "up to the ring, and down outside", 56.0, ORANGE))
RAYS = 7


def _halved(job: tuple[str, float]) -> tuple[str, Mesh]:
    """The half of an item that lies behind the cut, and not below the drawing's lower edge."""
    item, el = job
    solid = cam.place(item, el)
    lo, hi = ([c - 1.0 for c in solid.lo], [c + 1.0 for c in solid.hi])
    lo[1], lo[2] = 0.0, max(lo[2], TILT_Z + LOW)
    return item, (solid & box(tuple(lo), tuple(hi))).mesh()


def _light(el: float, colour: str) -> list[list[tuple[float, float]]]:
    """Rays in the plane of the cut, as (x, z) in mm from the tilt axis of the open crown."""
    at, out = study.optics(CROWN, 0.0, el), []
    if el == cam.PARK:
        for k in range(RAYS):
            slope = HIGH * (2.0 * k / (RAYS - 1) - 1.0)
            out.append([(0.0, -60.0), (slope * 200.0, 140.0)])
        return out
    u, rows = 0.5 * at.proj.width, [(k + 0.5) * at.proj.height / 60 for k in range(60)]
    if colour == ORANGE:
        lines = [p for p in cam.paths(el, 0.0, [(u, v) for v in rows]) if p]
        flat = [[(p[0], p[2] - TILT_Z) for p in line] for line in lines]
    else:
        flat = []
        for v in rows:
            got = at.trace(u, v)
            if got:
                x, z, d = 1000.0 * got[0][0], 1000.0 * got[0][2], got[1]
                flat.append([(0.0, -60.0), (x, z), (x + 300.0 * d[0], z + 300.0 * d[2])])
    return [flat[round(k * (len(flat) - 1) / (RAYS - 1))] for k in range(RAYS)]


def _state(job: tuple[float, str]) -> dict:
    el, colour = job
    pieces = dict(_halved((i, el)) for i in (*STANDS, *MOVES))
    beyond = visible_lines(list(pieces.values()), VIEWS["front"], 0.5)
    cut = {i: [[(p[0], p[2]) for p in loop] for loop in section_loops(m, 1, 0.0)] for i, m in pieces.items()}
    return {"cut": cut, "beyond": beyond, "light": _light(el, colour)}


def _clip(svg: Svg, name: str, x: float, y: float, w: float, h: float) -> None:
    svg.parts.append(f'<clipPath id="{name}"><rect x="{x:.1f}" y="{y:.1f}" width="{w:.1f}" height="{h:.1f}"/>'
                     "</clipPath>")


def _fill(svg: Svg, loops: Iterable[list[tuple[float, float]]], colour: str, line: str = INK,
          width: float = 0.5) -> None:
    d = "".join("M" + "L".join(f"{x:.1f} {y:.1f}" for x, y in loop) + "Z" for loop in loops)
    if d:
        svg.parts.append(f'<path d="{d}" fill="{colour}" fill-rule="evenodd" stroke="{line}" stroke-width="{width}"/>')


def _panel(svg: Svg, k: int, state: dict, left: float, top: float, scale: float, colour: str) -> None:
    """One state. ``left, top`` is the panel's corner on the page."""
    def at(x: float, z: float) -> tuple[float, float]:
        return left + scale * (x + WIDE), top + scale * (122.0 - z)

    _clip(svg, f"panel{k}", left, top, 2.0 * scale * WIDE, scale * (122.0 - LOW))
    svg.parts.append(f'<g clip-path="url(#panel{k})">')
    for line in state["beyond"]:
        svg.path([at(x, z - TILT_Z) for x, z in line], FAINT, 0.5)
    for ray in state["light"]:
        svg.path([at(*p) for p in ray], colour, 1.1, opacity=0.9)
    for item, loops in state["cut"].items():
        _fill(svg, [[at(x, z - TILT_Z) for x, z in loop] for loop in loops], {**STANDS, **MOVES}[item])
    svg.parts.append("</g>")


def _plate(svg: Svg, cx: float, cy: float, k: float) -> None:
    """The cam plate from outside, with the roller where it is for a few aims."""
    loops = [[(cx + k * p[0], cy - k * p[2]) for p in loop]
             for loop in section_loops(cam._made("cam_plate").mesh(), 1, 0.0)]
    _fill(svg, loops, PALE, INK, 1.0)
    svg.line(cx - 7, cy, cx + 7, cy, INK, 1.0)
    svg.line(cx, cy - 7, cx, cy + 7, INK, 1.0)
    for el, words, colour, dx, dy, anchor in (
            (study.LOW, "steeply down", BLUE, 24, 0, "start"), (-35.0, "35° down", BLUE, -26, -6, "end"),
            (20.0, "20° up", BLUE, -32, -4, "end"), (60.0, "at the ring", ORANGE, -40, 6, "end"),
            (cam.PARK, "beside the beam", INK, -28, 10, "end")):
        n = study.facing(el)
        r, a = study.CAM.back(n) + study.CAM.follower, math.radians(n)
        x, y = cx - k * r * math.cos(a), cy + k * r * math.sin(a)
        svg.circle(x, y, 2.5 * k, "#ffffff", colour, 2.0)
        svg.text(x + dx, y + dy + 4, words, 11.5, INK, anchor)


def _from_below(svg: Svg, cx: float, cy: float, k: float) -> None:
    """The ring's underside. The front is at the right."""
    for f in cam.place("cam_panes").facets:
        if plane(f.pid)[2] < -0.5:
            _fill(svg, [[(cx + k * v[0], cy + k * v[1]) for v in f.verts]], "#c3ece2", "#c3ece2", 0.6)
    for line in visible_lines([cam.place("cam_ring").mesh(), cam.place("cam_panes").mesh()], VIEWS["bottom"], 0.6):
        svg.path([(cx + k * x, cy - k * y) for x, y in line], INK, 0.7)
    for degrees in (45.0, 135.0, 225.0, 315.0):
        c, s = k * math.cos(math.radians(degrees)), k * math.sin(math.radians(degrees))
        svg.line(cx + 60 * c, cy + 60 * s, cx + 75 * c, cy + 75 * s, INK, 2.4)
    svg.circle(cx, cy, 60.0 * k, "none", FAINT, 0.8, dash="3 3")


def draw(path: Path = OUT, workers: int = 3) -> None:
    with ProcessPoolExecutor(workers) as pool:
        states = list(pool.map(_state, [(el, colour) for _, _, el, colour in STATES]))
    _paint(path, states)
    print(f"wrote {path.name}")


def _paint(path: Path, states: list[dict]) -> None:
    svg = Svg(1000, 800, "The cam crown in three states",
              "Three sections of the crown, drawn from its parts: the mirror steered at a wall, drawn back beside the "
              "beam so that the light goes straight up, and tipped up so that the light meets the top ring and comes "
              "down to the floor. Below them the cam plate with its slot, and the ring's four mirrors from below.")
    svg.heading("One motor, three states", "The same mirror lights walls and floor, gets out of the way, or sends the "
                "light to the ring above. A cam slides it while it turns.")
    scale = 1.24
    for k, ((name, line, _, colour), state) in enumerate(zip(STATES, states)):
        left = 20.0 + 325.0 * k
        svg.text(left + 4, 84, name, 13, INK, weight="600")
        svg.text(left + 4, 100, line, 12, MUTED)
        _panel(svg, k, state, left, 110.0, scale, colour)
    svg.text(24, 486, "The cam plate, from outside", 13, INK, weight="600")
    svg.text(24, 502, "the roller sits behind the mirror, and the slot moves both", 12, MUTED)
    _plate(svg, 300, 680, 2.9)
    svg.text(300, 680 + 52, "tilt axis", 11.5, INK, "middle")
    svg.text(520, 486, "The ring, from below", 13, INK, weight="600")
    svg.text(520, 502, "four flat mirrors. Where two of them meet stands a fin", 12, MUTED)
    _from_below(svg, 700, 655, 1.28)
    svg.text(700, 655, "front to the right", 11.5, MUTED, "middle")
    svg.text(862, 560, "fin", 11.5, INK)
    svg.line(858, 558, 700 + 1.28 * 50, 655 - 1.28 * 50, INK, 0.8)
    svg.text(484, 560, "room for the", 11.5, INK)
    svg.text(484, 574, "pan motor", 11.5, INK)
    svg.line(546, 572, 700 - 1.28 * 80, 655 - 1.28 * 31, INK, 0.8)
    path.write_text("\n".join([*svg.parts, "</svg>"]) + "\n", encoding="utf-8")


if __name__ == "__main__":
    draw()
