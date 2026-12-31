"""Tables in the shop pages and the build manual that come from the CAD, the eye-safety sums and the bench protocol."""

from __future__ import annotations

import re
from pathlib import Path

from cad.parts import BY_NAME
from runtime import bench
from sim.eyesafety import RasterBeam

from .schedule import BY_PART, CROWN_MACHINED, HERE, D

PAGES = (HERE / "cnc_rfq_package.md", HERE / "cfrp_tube_and_galvanic_spec.md", HERE / "optics_and_filter_spec.md",
         HERE.parent / "docs" / "BUILD_AND_COMMISSIONING_MANUAL.md")
BLOCK = re.compile(r"(<!-- table: (.+?) -->\n)(.*?)(<!-- end -->)", re.S)

LOTS = (("A", "Head base, pan spindle, trunnion pin", ("head_base", "spindle", "trunnion_pin"), "After the bench test"),
        ("B", "Dock base, steel", ("dock_base",), "With lot A, from a laser or waterjet service"),
        ("C", "Projector cradle", ("projector_cradle",), "After the projector's pin holes have been measured"),
        ("D", "Switch saddles", ("switch_saddle",), "After both switches have been measured"),
        ("E", "Spine shoe, collars, blades, ferrule, dock socket",
         ("spine_shoe", "thermal_spine_collar", "spine_blade", "ferrule", "dock_socket"),
         "After the tube has been measured"))
# (part, which feature of the schedule, its name here, what goes wrong)
FITS = (("spindle", 0, "Lower bearing seat, 40 g6", "The head wobbles or the bearing binds"),
        ("spindle", 1, "Upper bearing seat, 45 g6", "The same"),
        ("trunnion_pin", 0, "Journal, 8 g6", "Backlash in the tilt axis"),
        ("projector_cradle", 0, "Two pin holes, 2 H7, 30.5 apart", "The scanner sits off the pan axis"),
        ("thermal_spine_collar", 0, "Outside, after the coat", "It will not enter the tube, or the glue is too thick"),
        ("dock_socket", 0, "Bore", "The staff sticks or rocks"))


def table(head: str, rows) -> str:
    """Columns whose title ends in a colon are set to the right."""
    names = head.split("|")
    marks = ["---:" if n.endswith(":") else "---" for n in names]
    return "\n".join("| " + " | ".join(r) + " |" for r in [[n.rstrip(":") for n in names], marks, *rows])


def pieces(part: str) -> int:
    return BY_NAME[part].qty + BY_PART[part].spare


def lot_usd(parts) -> float:
    return sum(BY_PART[p].unit_usd * pieces(p) for p in parts)


def lots() -> str:
    return table("Lot|Parts|Pieces, with spares:|When|Estimate:",
                 ([name, what, str(sum(map(pieces, parts))), when, f"${lot_usd(parts):,.0f}"]
                  for name, what, parts, when in LOTS))


def crown() -> str:
    """The metal of the crown that stands still."""
    rows = [[BY_NAME[m.part].title, m.stock, str(pieces(m.part)), m.order[0].upper() + m.order[1:],
             f"${lot_usd([m.part]):,.0f}"] for m in CROWN_MACHINED]
    return table("Part|Stock|Pieces, with spares:|When|Estimate:", rows)


def fits() -> str:
    rows = []
    for part, n, name, wrong in FITS:
        f = BY_PART[part].features[n]
        rows.append([BY_NAME[part].title, name, f"{f.low:.3f} to {f.high:.3f}", wrong])
    return table("Part|Feature|Finished size, mm|If it is wrong", rows)


def cuts() -> str:
    """Heights along the carbon tube, from its lower end."""
    d = D
    low = d["tube_z"]
    row = [d["sp_z"][n] + d["sp_over"] - low for n in (0, 1)]
    shoe = [d["compute_z"] + 13 + h - low for h in (12, d["shoe_len"] - 12)]
    slot = f"{d['sp_slot']:g} wide, {d['sp_len']:g} long, full round ends"
    screw = f"Ø{d['tube_screw_d']:g}"
    return table("Feature|Where, mm|Size, mm|Tolerance", [
        ["Lower row, 8 slots at 45°", f"{row[0]:g} to {row[0] + d['sp_len']:g}", slot,
         "Width +0.1/0, in line within 0.2, angle ±0.2°"],
        ["Upper row, 8 slots at 45°", f"{row[1]:g} to {row[1] + d['sp_len']:g}", "The same", "The same"],
        ["Ferrule screws, 3 at 60, 180 and 300°", f"{d['ferrule_screw_z'] - low:g}", "Ø3.4, countersunk Ø6", "±0.2"],
        ["Heat shoe screws, 2 at 0°", f"{shoe[0]:g} and {shoe[1]:g}", f"{screw}, opened to fit the plastic sleeves",
         "±0.2"],
        ["Arming key, 1 at 180°", f"{d['key_z'] - low:g}", "Ø16.2", "±0.2"],
        ["Stop button, 1 at 180°", f"{d['stop_z'] - low:g}", "Ø16.2", "±0.2"],
        ["Camera ring screws, 3 at 60, 180 and 300°", f"{d['collar_z'] + 14 - low:g}", screw, "±0.2"]])


STRENGTHS = (0.0, 0.3, 0.4, 0.5, 0.6)


def ratio(density: float, width_mm: float) -> float:
    """Worst exposure over the Class 2 limit behind a filter."""
    return RasterBeam(lumens=34.0 * 10 ** -density, beam_diameter=1e-3 * width_mm).worst_ratio()[0]


def strengths() -> str:
    rows = []
    for density in STRENGTHS:
        got = [ratio(density, w) for w in (0.6, 0.8, 1.0)]
        verdict = ("Passes at every width" if max(got) < 0.9 else "Fails" if min(got) > 1 else
                   "Depends on the beam" if max(got) > 1 else "Passes, with nothing to spare")
        cells = ["none" if not density else f"OD {density:g}", f"{100 * 10 ** -density:.0f}%",
                 f"{34 * 10 ** -density:.1f}", *(f"{q:.2f}" for q in got), verdict]
        rows.append([f"**{c}**" for c in cells] if density == 0.5 else cells)
    return table("Filter|Lets through:|Lumens left:|0.6 mm beam:|0.8 mm beam:|1.0 mm beam:|Verdict", rows)


def gate() -> str:
    rows = []
    for r in bench.DISTANCES:
        mark = bench.BY_ID[f"R4-{1000 * r:.0f}"].most
        rows.append([f"{1000 * r:.0f}", f"{bench.aperture_mw(r, bench.BARE):.2f}", f"{bench.aperture_mw(r):.2f}",
                     f"**{mark:.2f}**"])
    return table("Distance from the scanning mirror, mm:|Expected without the filter, mW:|"
                 "Expected with it, mW:|Pass at or below, mW:", rows)


def tables() -> dict[str, str]:
    return {"lots": lots(), "crown": crown(), "fits": fits(), "cuts": cuts(), "strengths": strengths(),
            "gate": gate()} | {
        f"bench {n}": bench.stage_table(n) for n in range(len(bench.STAGES))}


def filled(text: str) -> str:
    fresh = tables()
    return BLOCK.sub(lambda m: f"{m[1]}{fresh[m[2]]}\n{m[4]}", text)


def stale() -> list[Path]:
    return [p for p in PAGES if filled(p.read_text(encoding="utf-8")) != p.read_text(encoding="utf-8")]
