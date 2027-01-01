#!/usr/bin/env python3
"""Build every fabricated part of the staff from ``cad/scad``.

    python3 cad/generate_parts.py              # everything, about 30 s on a laptop
    python3 cad/generate_parts.py spindle      # one or more parts and their manifest entries, no renders

Writes, with the Python standard library only:

    cad/stl/<part>.stl         binary STL in millimetres, lying ready to print
    cad/drawings/<part>.svg    dimensioned drawing on an A3 sheet
    cad/drawings/assembly.svg  the whole staff with its parts named
    cad/drawings/thermal_spine.svg  the slotted shaft with its blades and heat pipes
    cad/renders/*.png          shaded pictures
    cad/manifest.json          size, volume, weight and height of every part

A part that is not one closed body, or is too big for a 220 mm printer, stops the run.
"""

from __future__ import annotations

import argparse
import json
import math
import multiprocessing
import os
import sys
import time
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path

HERE = Path(__file__).resolve().parent
if __package__ in (None, ""):  # run as a script
    sys.path.insert(0, str(HERE.parent))
    # Workers must import this file as part of the package too.
    __package__ = "cad"
    import cad  # noqa: F401

from cad import assembly as asm  # noqa: E402
from cad.drawings import draw  # noqa: E402
from cad.kernel import CadError, Mesh, Solid, read_stl, write_stl  # noqa: E402
from cad.parts import BY_NAME, PARTS, Part, grams, solid  # noqa: E402

BED = 220.0  # mm, the common desktop printer
OUTPUTS = ("stl", "drawings", "renders")

# Assembly item that holds a part, where the names differ.
ITEM = {"module_clamp": "module_clamps", "battery_sled": "battery_sleds", "foot_leg": "foot_legs",
        "ballast_ring": "ballast", "switch_saddle": "switch_saddles", "spine_blade": "spine_blades",
        "thermal_spine_collar": "spine_collars", "crown_fin": "crown_fins", "crown_post": "crown_posts",
        "crown_vent": "crown_vents"}


def laid_down(part: Part) -> Solid:
    """The part turned for the print bed, standing on z = 0 and centred."""
    a, b = (math.radians(v) for v in part.lay)
    ca, sa, cb, sb = (round(f(v), 12) for v in (a, b) for f in (math.cos, math.sin))
    turned = solid(part.name).transform(
        ((cb, sb * sa, sb * ca, 0.0), (0.0, ca, -sa, 0.0), (-sb, cb * sa, cb * ca, 0.0)))
    x = -0.5 * (turned.lo[0] + turned.hi[0])
    y = -0.5 * (turned.lo[1] + turned.hi[1])
    return turned.transform(((1.0, 0.0, 0.0, x), (0.0, 1.0, 0.0, y), (0.0, 0.0, 1.0, -turned.lo[2])))


def faults(part: Part, mesh: Mesh) -> list[str]:
    """Reasons this mesh cannot be made."""
    found = mesh.problems()
    if mesh.shells() != 1:
        found.append(f"{mesh.shells()} separate bodies")
    # Legs are cut from plate, so only printed parts have to fit the printer.
    if part.process == "print" and max(mesh.size) > BED:
        found.append(f"{max(mesh.size):.1f} mm is too long for a {BED:.0f} mm printer")
    return found


def build(name: str, out: Path) -> dict:
    """Write one part's STL and drawing; return its manifest entry."""
    part = BY_NAME[name]
    mesh = laid_down(part).mesh()
    entry = {"title": part.title, "material": part.material, "process": part.process, "quantity": part.qty}
    if part.process != "stock":
        path = out / "stl" / f"{name}.stl"
        write_stl(path, mesh, name)
        mesh = read_stl(path)  # judge the file, not the model in memory
        entry |= {"stl": f"stl/{name}.stl", "triangles": len(mesh.triangles)}
    wrong = faults(part, mesh)
    if wrong:
        raise CadError(f"{name}: " + "; ".join(wrong))
    (out / "drawings" / f"{name}.svg").write_text(draw(part), encoding="utf-8")
    placed = asm.place(ITEM.get(name, name), None, part.option if part.option in asm.OPTIONS else "").mesh()
    return entry | {
        "size_mm": [round(v, 2) for v in mesh.size],
        "volume_cm3": round(mesh.volume() / 1000.0, 2),
        "mass_g": round(grams(part, mesh), 1),
        "height_mm": round(placed.centroid()[2], 1),  # centre of mass above the floor, all pieces together
    }


def build_all(names: list[str], out: Path, workers: int) -> list[dict]:
    """Manifest entries in the order of ``names``.

    Each part gets a new process. The kernel gives planes that nearly coincide one
    shared equation, so a used process would pass on rounding from the part before.
    """
    with multiprocessing.get_context("spawn").Pool(workers, maxtasksperchild=1) as pool:
        return pool.starmap(build, [(n, out) for n in names], chunksize=1)


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    parser.add_argument("parts", nargs="*", choices=[[], *BY_NAME], metavar="part", help="only these parts")
    parser.add_argument("--out", type=Path, default=HERE, help="where to write (default: cad/)")
    args = parser.parse_args(argv)
    names = args.parts or [p.name for p in PARTS]
    for folder in OUTPUTS:
        (args.out / folder).mkdir(parents=True, exist_ok=True)

    begun = time.perf_counter()
    workers = min(12, os.cpu_count() or 1)
    manifest = dict(zip(names, build_all(names, args.out, workers)))
    for name, m in manifest.items():
        size = " x ".join(f"{v:g}" for v in m["size_mm"])
        print(f"{name:18s} {m['quantity']} x {m['mass_g']:7.1f} g   {size}")
    listed = args.out / "manifest.json"
    if args.parts and listed.exists():
        known = json.loads(listed.read_text(encoding="utf-8")) | manifest
        listed.write_text(json.dumps({p.name: known[p.name] for p in PARTS if p.name in known}, indent=1) + "\n",
                          encoding="utf-8")
    elif not args.parts:
        from cad import pictures

        with ProcessPoolExecutor(max_workers=workers) as pool:
            (args.out / "drawings" / "assembly.svg").write_text(pictures.arrangement(pool), encoding="utf-8")
            (args.out / "drawings" / "thermal_spine.svg").write_text(pictures.spine_sheet(pool), encoding="utf-8")
            pictures.render_all(pool, args.out / "renders")
            listed.write_text(json.dumps(manifest, indent=1) + "\n", encoding="utf-8")
    print(f"{len(names)} parts, all closed, in {time.perf_counter() - begun:.0f} s: {args.out}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
