"""A picture of the finished board, drawn from its Gerber files: what the maker will see, not what was meant."""
from __future__ import annotations

from sim.versions import label

from .bits import Point
from .layout import Layout
from .verify import Shape, read_drill, read_gerber

BOARD, COPPER, METAL, INK, HOLE = "#1f5c3d", "#2f7d54", "#d9b75f", "#f4f4ec", "#10161a"
SCALE = 16  # dots per millimetre
GAP = 3.0  # between the two sides


def _path(way: tuple[Point, ...]) -> str:
    return "M" + "L".join(f"{x:.3f} {y:.3f}" for x, y in way)


def _draw(shapes: list[Shape], dark: str, clear: str) -> list[str]:
    out, area = [], []

    def end() -> None:
        if area:
            out.append(f'<path fill="{area[0]}" d="{"".join(area[1:])}"/>')
            area.clear()

    for s in shapes:
        ink = dark if s.dark else clear
        if s.kind == "area":
            if area and area[0] != ink:
                end()
            if not area:
                area.append(ink)
            area.append(_path(s.way) + "Z")
            continue
        end()
        if len(s.way) > 1:
            out.append(f'<path fill="none" stroke="{ink}" stroke-width="{s.size[0]}" stroke-linecap="round" '
                       f'stroke-linejoin="round" d="{_path(s.way)}"/>')
        elif s.kind == "C":
            out.append(f'<circle cx="{s.way[0][0]:.3f}" cy="{s.way[0][1]:.3f}" r="{s.size[0] / 2}" fill="{ink}"/>')
        else:
            (x, y), (w, h) = s.way[0], s.size
            out.append(f'<rect x="{x - w / 2:.3f}" y="{y - h / 2:.3f}" width="{w}" height="{h}" fill="{ink}"/>')
    end()
    return out


def svg(lay: Layout, files: dict[str, str]) -> str:
    """The front, and beside it the back as it looks when the board is turned over sideways."""
    w, h = lay.size
    n = lay.name

    def layer(kind: str) -> list[Shape]:
        return read_gerber(files[f"{n}-{kind}.gbr"])

    def holes(ink: str) -> list[str]:
        every = [*read_drill(files[f"{n}-PTH.drl"]), *read_drill(files[f"{n}-NPTH.drl"])]
        return [f'<circle cx="{x:.3f}" cy="{y:.3f}" r="{d / 2}" fill="{ink}"/>' for x, y, d in every]

    base = f'<rect width="{w}" height="{h}" fill="{BOARD}"/>'
    front = [base, *_draw(layer("F_Cu"), COPPER, BOARD), *_draw(layer("F_Paste"), METAL, METAL),
             *_draw(layer("F_Silk"), INK, INK), *holes(HOLE)]
    back = [base, *_draw(layer("B_Cu"), COPPER, BOARD), *holes(HOLE)]
    wide, m, line = 2 * w + GAP, 1.0, 2.6  # mm: two boards, the edge, and a line that says which design it is for
    return "\n".join([
        f'<svg xmlns="http://www.w3.org/2000/svg" width="{SCALE * (wide + 2 * m):.0f}" '
        f'height="{SCALE * (h + 2 * m + line):.0f}" '
        f'viewBox="{-m} {-m} {wide + 2 * m} {h + 2 * m + line}">',
        f"<title>{lay.board.title}: front, and back as seen after turning it over</title>",
        f'<rect x="{-m}" y="{-m}" width="{wide + 2 * m}" height="{h + 2 * m + line}" fill="#ffffff"/>',
        f'<text x="0" y="{h + m + 1.2:.1f}" font-size="1.7" font-family="Helvetica,Arial,sans-serif" '
        f'font-weight="bold">{label(f"{n}.svg") or ""} · not made yet</text>',
        f'<g transform="translate(0 {h}) scale(1 -1)">', *front, "</g>",
        f'<g transform="translate({wide} {h}) scale(-1 -1)">', *back, "</g>", "</svg>"]) + "\n"
