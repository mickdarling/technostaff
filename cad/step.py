"""Machined parts as STEP files, the exact solid that a machine shop asks for.

    python3 -m cad.step                    writes cad/step/*.step where a part has changed
    python3 -m cad.step spindle ferrule    only these parts
    python3 -m cad.step --check            writes nothing; fails if a file is out of date

An STL file says "roughly round, in 48 flats". A STEP file says "cylinder, 22.5 mm": the shop's program can measure
it, pick the bore and choose a drill. The solid is the one that the STL file is made of, in the same position.
``cad.brep`` turns its facets back into exact faces, and ``cad.step_check`` reads the finished file and measures it.

ISO 10303-21, schema AP214, one closed solid, millimetres. Threads are holes of the tapping size; the drawing
names them.
"""

from __future__ import annotations

import argparse
import math
import multiprocessing
import os
import re
from pathlib import Path

from .brep import Arc, Curve, Edge, Face, Line, Plane, Point, Shape, add, cross, dot, understand, unit
from .generate_parts import laid_down
from .parts import BY_NAME, MATERIALS, PARTS

OUT = Path(__file__).resolve().parent / "step"
BEFORE = ("heat_shoe", "foot_leg", "ballast_ring", "radiator_collar")  # of the staff with legs; nobody orders them
NAMES = tuple(p.name for p in PARTS if p.process in ("cnc", "cut") and p.name not in BEFORE)
SAME = 5e-5  # mm, numbers of two runs may differ by this much: other computers round the last digits differently

HEAD = """ISO-10303-21;
HEADER;
FILE_DESCRIPTION(({what}),'2;1');
FILE_NAME({file},'2026-12-31T00:00:00',(''),(''),'technostaff cad.step','technostaff','');
FILE_SCHEMA(('AUTOMOTIVE_DESIGN {{ 1 0 10303 214 1 1 1 1 }}'));
ENDSEC;
DATA;
"""


def _num(x: float, digits: int = 7) -> str:
    text = f"{x:.{digits}f}".rstrip("0")
    return "0." if text in ("0.", "-0.") else text


def _string(text: str) -> str:
    """A string of the exchange format, which is plain ASCII."""
    out = "".join(c if " " <= c <= "~" else f"\\X2\\{ord(c):04X}\\X0\\" for c in text)
    return "'" + out.replace("'", "''") + "'"


class _File:
    def __init__(self) -> None:
        self.lines: list[str] = []

    def put(self, text: str) -> str:
        self.lines.append(text)
        return f"#{len(self.lines)}"

    def point(self, p: Point) -> str:
        return self.put(f"CARTESIAN_POINT('',({','.join(_num(v) for v in p)}))")

    def way(self, v: Point) -> str:
        return self.put(f"DIRECTION('',({','.join(_num(x, 10) for x in v)}))")

    def place(self, at: Point, axis: Point, x: Point) -> str:
        return self.put(f"AXIS2_PLACEMENT_3D('',{self.point(at)},{self.way(axis)},{self.way(x)})")

    def curve(self, c: Curve) -> str:
        if isinstance(c, Line):
            vector = self.put(f"VECTOR('',{self.way(c.way)},1.)")
            return self.put(f"LINE('',{self.point(c.start)},{vector})")
        if isinstance(c, Arc):
            place = self.place(c.centre, c.axis, c.x)
            if c.rx == c.ry:
                return self.put(f"CIRCLE('',{place},{_num(c.rx)})")
            return self.put(f"ELLIPSE('',{place},{_num(c.rx)},{_num(c.ry)})")
        points = ",".join(self.point(p) for p in c.points)
        often = ",".join("4" if k in (0, len(c.knots) - 1) else "2" for k in range(len(c.knots)))
        knots = ",".join(_num(k) for k in c.knots)
        return self.put(f"B_SPLINE_CURVE_WITH_KNOTS('',3,({points}),.UNSPECIFIED.,.F.,.F.,({often}),({knots}),"
                        ".UNSPECIFIED.)")

    def edge(self, e: Edge, corners: list[str]) -> str:
        return self.put(f"EDGE_CURVE('',{corners[e.start]},{corners[e.end]},{self.curve(e.curve)},.T.)")

    def surface(self, face: Face, shape: Shape) -> str:
        if isinstance(face.surface, Plane):
            first, onward = face.loops[0][0]
            e = shape.edges[first]
            a, b = shape.corners[e.start if onward else e.end], shape.corners[e.end if onward else e.start]
            n = face.surface.normal
            way = add(b, a, -1.0)
            return self.put(f"PLANE('',{self.place(a, n, unit(add(way, n, -dot(way, n))))})")
        s = face.surface.skin
        axis, slope = (s.axis, s.slope) if s.slope >= 0.0 else (tuple(-v for v in s.axis), -s.slope)
        # Angles are counted from the side away from the face, so no face lies across the place where they start again.
        away = face.about + math.pi
        x = unit(add(tuple(math.cos(away) * v for v in s.x), cross(s.axis, s.x), math.sin(away)))
        place = self.place(s.at, axis, x)
        if s.tube:
            return self.put(f"TOROIDAL_SURFACE('',{place},{_num(s.radius)},{_num(s.tube)})")
        if slope:
            return self.put(f"CONICAL_SURFACE('',{place},{_num(s.radius)},{_num(math.atan(slope), 10)})")
        return self.put(f"CYLINDRICAL_SURFACE('',{place},{_num(s.radius)})")

    def solid(self, name: str, shape: Shape) -> str:
        corners = [self.put(f"VERTEX_POINT('',{self.point(p)})") for p in shape.corners]
        edges = [self.edge(e, corners) for e in shape.edges]
        faces = []
        for face in shape.faces:
            bounds = []
            for k, loop in enumerate(face.loops):
                sides = [self.put(f"ORIENTED_EDGE('',*,*,{edges[e]},{'.T.' if onward else '.F.'})")
                         for e, onward in loop]
                ring = self.put(f"EDGE_LOOP('',({','.join(sides)}))")
                bounds.append(self.put(f"{'FACE_BOUND' if k else 'FACE_OUTER_BOUND'}('',{ring},.T.)"))
            faces.append(self.put(f"ADVANCED_FACE('',({','.join(bounds)}),{self.surface(face, shape)},"
                                  f"{'.T.' if face.outward else '.F.'})"))
        shell = self.put(f"CLOSED_SHELL('',({','.join(faces)}))")
        return self.put(f"MANIFOLD_SOLID_BREP({_string(name)},{shell})")


def write(name: str, title: str, material: str, shape: Shape) -> str:
    """The text of one file."""
    f = _File()
    app = f.put("APPLICATION_CONTEXT('core data for automotive mechanical design processes')")
    f.put(f"APPLICATION_PROTOCOL_DEFINITION('international standard','automotive_design',2000,{app})")
    product = f.put(f"PRODUCT({_string(name)},{_string(title)},{_string(material)},"
                    f"({f.put(f'''PRODUCT_CONTEXT('',{app},'mechanical')''')}))")
    f.put(f"PRODUCT_RELATED_PRODUCT_CATEGORY('part',$,({product}))")
    formation = f.put(f"PRODUCT_DEFINITION_FORMATION('','',{product})")
    context = f.put(f"PRODUCT_DEFINITION_CONTEXT('part definition',{app},'design')")
    definition = f.put(f"PRODUCT_DEFINITION('design','',{formation},{context})")
    is_shaped = f.put(f"PRODUCT_DEFINITION_SHAPE('','',{definition})")
    mm = f.put("(LENGTH_UNIT()NAMED_UNIT(*)SI_UNIT(.MILLI.,.METRE.))")
    radian = f.put("(NAMED_UNIT(*)PLANE_ANGLE_UNIT()SI_UNIT($,.RADIAN.))")
    steradian = f.put("(NAMED_UNIT(*)SI_UNIT($,.STERADIAN.)SOLID_ANGLE_UNIT())")
    close = f.put(f"UNCERTAINTY_MEASURE_WITH_UNIT(LENGTH_MEASURE(1.E-03),{mm},'distance_accuracy_value','')")
    space = f.put(f"(GEOMETRIC_REPRESENTATION_CONTEXT(3)GLOBAL_UNCERTAINTY_ASSIGNED_CONTEXT(({close}))"
                  f"GLOBAL_UNIT_ASSIGNED_CONTEXT(({mm},{radian},{steradian}))REPRESENTATION_CONTEXT('',''))")
    origin = f.place((0.0, 0.0, 0.0), (0.0, 0.0, 1.0), (1.0, 0.0, 0.0))
    body = f.solid(name, shape)
    shown = f.put(f"ADVANCED_BREP_SHAPE_REPRESENTATION({_string(name)},({origin},{body}),{space})")
    f.put(f"SHAPE_DEFINITION_REPRESENTATION({is_shaped},{shown})")
    head = HEAD.format(what=_string(f"{title}, {material}"), file=_string(f"{name}.step"))
    return head + "".join(f"#{n}={line};\n" for n, line in enumerate(f.lines, 1)) + "ENDSEC;\nEND-ISO-10303-21;\n"


def text(name: str) -> str:
    part = BY_NAME[name]
    return write(name, part.title, MATERIALS[part.material].title, understand(laid_down(part)))


_NUMBER = re.compile(r"(?<![#\w'.])-?\d+\.\d*(?:E-?\d+)?")


def same(old: str, new: str) -> bool:
    """Are these the same file but for the last digits?"""
    if _NUMBER.sub("~", old) != _NUMBER.sub("~", new):
        return False
    return all(abs(float(a) - float(b)) <= SAME for a, b in zip(_NUMBER.findall(old), _NUMBER.findall(new)))


def refresh(name: str, check: bool, out: Path = OUT) -> bool:
    """Bring one file up to date. Says whether it was not."""
    path, new = out / f"{name}.step", text(name)
    if path.exists() and same(path.read_text(encoding="ascii"), new):
        return False
    if not check:
        out.mkdir(exist_ok=True)
        path.write_text(new, encoding="ascii")
    return True


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(prog="python3 -m cad.step", description=(__doc__ or "").split("\n")[0])
    parser.add_argument("parts", nargs="*", choices=[[], *NAMES], metavar="part", help="only these parts")
    parser.add_argument("--check", action="store_true", help="write nothing; fail if a file is out of date")
    args = parser.parse_args(argv)
    names = args.parts or list(NAMES)
    # A new process for each part, for the reason given in generate_parts.build_all.
    with multiprocessing.get_context("spawn").Pool(min(8, os.cpu_count() or 1), maxtasksperchild=1) as pool:
        old = pool.starmap(refresh, [(n, args.check) for n in names], chunksize=1)
    for name, was in zip(names, old):
        if was:
            print(f"{'out of date' if args.check else 'wrote'} cad/step/{name}.step")
    return 1 if args.check and any(old) else 0


if __name__ == "__main__":
    raise SystemExit(main())
