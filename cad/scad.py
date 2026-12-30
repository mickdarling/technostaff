"""A small OpenSCAD reader, so the ``.scad`` files are the only source of geometry.

It covers the part of the language used in ``cad/scad/``: expressions, vectors,
ranges, list comprehensions, functions, modules with ``children()``, ``for``,
``if``, ``let``, ``assert``, the three booleans, transforms, the usual 2D and 3D
primitives, 2D ``hull``, and both extrusions. Anything else is an error rather
than a silent difference. It is also stricter than OpenSCAD on purpose: unknown
names, unknown arguments and variables set twice in one scope all stop the build.
"""

from __future__ import annotations

import math
import re
from dataclasses import dataclass, field
from functools import reduce
from pathlib import Path

from . import kernel
from .kernel import CadError, Solid


class ScadError(CadError):
    """The source file has a mistake, or uses something this reader does not support."""


# --- lexer and parser ---------------------------------------------------------------

_TOKEN = re.compile(r"""
    (?P<skip>\s+|//[^\n]*|/\*.*?\*/)
  | (?P<path>(?<=include\ )<[^>]+>|(?<=use\ )<[^>]+>)
  | (?P<num>(?:\d+\.?\d*|\.\d+)(?:[eE][-+]?\d+)?)
  | (?P<str>"(?:[^"\\]|\\.)*")
  | (?P<name>\$?[A-Za-z_]\w*)
  | (?P<op><=|>=|==|!=|&&|\|\||[-+*/%^<>=!?:;,.()\[\]{}\#])
""", re.X | re.S)


@dataclass
class Token:
    kind: str
    text: str
    line: int


def _lex(source: str, name: str) -> list[Token]:
    out, at, line = [], 0, 1
    while at < len(source):
        m = _TOKEN.match(source, at)
        if not m:
            raise ScadError(f"{name}:{line}: unexpected {source[at]!r}")
        if m.lastgroup != "skip":
            out.append(Token(m.lastgroup, m.group(), line))
        line += m.group().count("\n")
        at = m.end()
    out.append(Token("end", "", line))
    return out


class _Parser:
    """Recursive descent. Nodes are tuples whose first item names them."""

    BINARY = [("||",), ("&&",), ("==", "!="), ("<", ">", "<=", ">="), ("+", "-"), ("*", "/", "%")]

    def __init__(self, source: str, name: str):
        self.tokens, self.at, self.name = _lex(source, name), 0, name

    @property
    def now(self) -> Token:
        return self.tokens[self.at]

    def fail(self, message: str):
        raise ScadError(f"{self.name}:{self.now.line}: {message}, found {self.now.text or 'end of file'!r}")

    def take(self, text: str | None = None, kind: str | None = None) -> Token:
        t = self.now
        if (text is not None and t.text != text) or (kind is not None and t.kind != kind):
            self.fail(f"expected {text or kind}")
        self.at += 1
        return t

    def maybe(self, text: str) -> bool:
        if self.now.text == text and self.now.kind in ("op", "name"):
            self.at += 1
            return True
        return False

    # statements
    def program(self) -> list:
        out = []
        while self.now.kind != "end":
            out.extend(self.statement())
        return out

    def statement(self) -> list:
        t = self.now
        if self.maybe(";"):
            return []
        if t.text == "{":
            return [("block", self.block(), t.line)]
        if t.text in ("include", "use"):
            self.at += 1
            path = self.take(kind="path").text[1:-1]
            self.maybe(";")
            return [(t.text, path, t.line)]
        if t.text == "module":
            self.at += 1
            name = self.take(kind="name").text
            params = self.params()
            return [("module", name, params, self.body(), t.line)]
        if t.text == "function":
            self.at += 1
            name = self.take(kind="name").text
            params = self.params()
            self.take("=")
            value = self.expr()
            self.take(";")
            return [("function", name, params, value, t.line)]
        if t.text == "if":
            self.at += 1
            self.take("(")
            test = self.expr()
            self.take(")")
            yes = self.body()
            no = self.body() if self.maybe("else") else []
            return [("if", test, yes, no, t.line)]
        if t.text in ("%", "*"):  # background and disabled objects take no part in the solid
            self.at += 1
            self.statement()
            return []
        if t.kind == "name" and self.tokens[self.at + 1].text == "=":
            self.at += 2
            value = self.expr()
            self.take(";")
            return [("assign", t.text, value, t.line)]
        if t.kind == "name":
            self.at += 1
            args = self.arguments()
            return [("call", t.text, args, self.body(), t.line)]
        self.fail("expected a statement")

    def body(self) -> list:
        return self.block() if self.now.text == "{" else self.statement()

    def block(self) -> list:
        self.take("{")
        out = []
        while not self.maybe("}"):
            if self.now.kind == "end":
                self.fail("unclosed {")
            out.extend(self.statement())
        return out

    def params(self) -> list:
        self.take("(")
        out = []
        while not self.maybe(")"):
            name = self.take(kind="name").text
            out.append((name, self.expr() if self.maybe("=") else None))
            if not self.maybe(","):
                self.take(")")
                break
        return out

    def arguments(self) -> list:
        self.take("(")
        out = []
        while not self.maybe(")"):
            name = None
            if self.now.kind == "name" and self.tokens[self.at + 1].text == "=":
                name = self.take().text
                self.take("=")
            out.append((name, self.expr()))
            if not self.maybe(","):
                self.take(")")
                break
        return out

    # expressions
    def expr(self):
        if self.now.text in ("let", "assert") and self.now.kind == "name":
            kind = self.take().text
            args = self.arguments()
            return (kind, args, self.expr())
        test = self.binary(0)
        if self.maybe("?"):
            yes = self.expr()
            self.take(":")
            return ("if", test, yes, self.expr())
        return test

    def binary(self, level: int):
        if level == len(self.BINARY):
            return self.unary()
        left = self.binary(level + 1)
        while self.now.kind == "op" and self.now.text in self.BINARY[level]:
            op = self.take().text
            left = ("op", op, left, self.binary(level + 1))
        return left

    def unary(self):
        if self.now.kind == "op" and self.now.text in "-+!":
            op = self.take().text
            return ("unary", op, self.unary())
        base = self.postfix()
        return ("op", "^", base, self.unary()) if self.maybe("^") else base

    def postfix(self):
        node = self.primary()
        while True:
            if self.maybe("["):
                node = ("index", node, self.expr())
                self.take("]")
            elif self.now.text == "." and self.now.kind == "op":
                self.at += 1
                node = ("index", node, ("value", float("xyz".index(self.take(kind="name").text))))
            else:
                return node

    def primary(self):
        t = self.now
        if t.kind == "num":
            self.at += 1
            return ("value", float(t.text))
        if t.kind == "str":
            self.at += 1
            return ("value", t.text[1:-1])
        if t.kind == "name":
            self.at += 1
            if t.text in ("true", "false", "undef"):
                return ("value", {"true": True, "false": False, "undef": None}[t.text])
            if self.now.text == "(":
                return ("apply", t.text, self.arguments(), t.line)
            return ("name", t.text, t.line)
        if self.maybe("("):
            node = self.expr()
            self.take(")")
            return node
        if self.maybe("["):
            return self.vector()
        self.fail("expected a value")

    def vector(self):
        items = []
        if self.maybe("]"):
            return ("vector", items)
        items.append(self.element())
        if self.maybe(":"):
            second = self.expr()
            third = self.expr() if self.maybe(":") else None
            self.take("]")
            return ("range", items[0], second, third) if third else ("range", items[0], None, second)
        while self.maybe(","):
            if self.now.text == "]":
                break
            items.append(self.element())
        self.take("]")
        return ("vector", items)

    def element(self):
        if self.now.kind == "name" and self.now.text in ("for", "if", "each"):
            kind = self.take().text
            if kind == "each":
                return ("each", self.expr())
            args = self.arguments()
            if kind == "for":
                return ("for", args, self.element())
            node = self.element()
            return ("only", args[0][1], node, self.element() if self.maybe("else") else None)
        return self.expr()


# --- values --------------------------------------------------------------------------

def _exact(turns: float) -> float | None:
    """Sine for multiples of 30 degrees, so right angles stay right."""
    k = round(turns / 30.0)
    if abs(turns - 30.0 * k) > 1e-12:
        return None
    h = math.sqrt(0.75)
    return (0.0, 0.5, h, 1.0, h, 0.5, 0.0, -0.5, -h, -1.0, -h, -0.5)[k % 12]


def sin_deg(a: float) -> float:
    e = _exact(a)
    return math.sin(math.radians(a)) if e is None else e


def cos_deg(a: float) -> float:
    return sin_deg(a + 90.0)


def _add(a, b, sign=1.0):
    if isinstance(a, list) and isinstance(b, list):
        if len(a) != len(b):
            raise ScadError("adding vectors of different length")
        return [_add(x, y, sign) for x, y in zip(a, b)]
    return a + sign * b


def _mul(a, b):
    if isinstance(a, list) and isinstance(b, list):
        if a and isinstance(a[0], list):
            return [_mul(row, b) for row in a]
        return math.fsum(x * y for x, y in zip(a, b, strict=True))
    if isinstance(a, list):
        return [_mul(x, b) for x in a]
    if isinstance(b, list):
        return [_mul(a, x) for x in b]
    return a * b


def _fmod(a, b):
    return math.fmod(a, b)


_FUNCTIONS = {
    "sin": sin_deg, "cos": cos_deg, "tan": lambda a: sin_deg(a) / cos_deg(a),
    "asin": lambda v: math.degrees(math.asin(v)), "acos": lambda v: math.degrees(math.acos(v)),
    "atan": lambda v: math.degrees(math.atan(v)),
    "atan2": lambda y, x: math.degrees(math.atan2(y, x)),
    "sqrt": math.sqrt, "abs": abs, "pow": pow, "floor": lambda v: float(math.floor(v)),
    "ceil": lambda v: float(math.ceil(v)), "round": lambda v: float(math.floor(v + 0.5)),
    "min": lambda *v: min(v[0] if isinstance(v[0], list) else v),
    "max": lambda *v: max(v[0] if isinstance(v[0], list) else v),
    "len": lambda v: float(len(v)), "norm": lambda v: math.hypot(*v),
    "concat": lambda *v: [x for part in v for x in (part if isinstance(part, list) else [part])],
    "is_undef": lambda v: v is None,
    "str": lambda *v: "".join(_text(x) for x in v),
}


def _text(v) -> str:
    if isinstance(v, bool):
        return "true" if v else "false"
    if isinstance(v, float):
        return f"{v:g}"
    if isinstance(v, list):
        return "[" + ", ".join(map(_text, v)) + "]"
    return "undef" if v is None else str(v)


# --- 2D shapes -------------------------------------------------------------------------

@dataclass
class Flat:
    """2D boolean tree. It is only evaluated once extruded, as a 3D boolean of prisms."""

    op: str
    parts: list = field(default_factory=list)
    loop: list = field(default_factory=list)

    def map(self, fn) -> Flat:
        return Flat(self.op, [p.map(fn) for p in self.parts], [fn(p) for p in self.loop])

    def points(self) -> list:
        parts = self.parts[:1] if self.op == "difference" else self.parts
        return self.loop + [p for part in parts for p in part.points()]

    def solid(self, make) -> Solid:
        if self.op == "leaf":
            return make(self.loop)
        solids = [p.solid(make) for p in self.parts]
        step = {"union": Solid.__or__, "difference": Solid.__sub__, "intersection": Solid.__and__}[self.op]
        return reduce(step, solids) if solids else Solid([])


def convex_hull(points: list) -> list:
    pts = sorted({(x, y) for x, y in points})
    if len(pts) < 3:
        raise ScadError("hull needs three points")

    def half(seq):
        out = []
        for p in seq:
            while len(out) > 1 and kernel._cross2(out[-2], out[-1], p) <= 1e-9:
                out.pop()
            out.append(p)
        return out[:-1]

    return half(pts) + half(pts[::-1])


# --- evaluation --------------------------------------------------------------------------

class _Scope:
    """Lexical variables, functions and modules. ``$`` names follow the call chain instead."""

    def __init__(self, parent=None, dynamic=None, children=None):
        self.parent = parent
        self.values, self.functions, self.modules = {}, {}, {}
        self.dynamic = dict(dynamic or {})
        self.children = children if children is not None or parent is None else parent.children

    def value(self, name: str, line: int = 0):
        if name.startswith("$"):
            if name in self.dynamic:
                return self.dynamic[name]
        else:
            scope = self
            while scope is not None:
                if name in scope.values:
                    return scope.values[name]
                scope = scope.parent
        raise ScadError(f"line {line}: {name} is not defined")

    def find(self, table: str, name: str):
        scope = self
        while scope is not None:
            if name in getattr(scope, table):
                return getattr(scope, table)[name]
            scope = scope.parent
        return None


class Program:
    """One ``.scad`` file, ready to be asked for its modules and values."""

    def __init__(self, path: Path, overrides: dict | None = None, _loaded: dict | None = None):
        self.path = Path(path)
        self.overrides = dict(overrides or {})
        self._loaded = {} if _loaded is None else _loaded
        self.scope = _Scope(dynamic={"$fn": 0.0, "$fa": 12.0, "$fs": 2.0})
        self.top: list = []
        self._load(self.path, self.scope, top=True)

    # -- public
    def value(self, name: str):
        return self.scope.value(name)

    def values(self) -> dict:
        return dict(self.scope.values)

    def solid(self, module: str, **args) -> Solid:
        """Evaluate ``module(args)`` into one solid."""
        items = self._call(module, [], args, [], self.scope, 0)
        return _join(items, f"{self.path.name}: {module}")

    def pieces(self) -> list[Solid]:
        """Top-level objects of the file, separately, with their colours."""
        return [i for s in self.top for i in self._run([s], self.scope)]

    # -- loading
    def _load(self, path: Path, scope: _Scope, top: bool):
        tree = _Parser(path.read_text(), path.name).program()
        for node in tree:
            if node[0] == "include":
                self._load(path.parent / node[1], scope, top=False)
            elif node[0] == "use":
                other = (path.parent / node[1]).resolve()
                if other not in self._loaded:
                    self._loaded[other] = Program(other, self.overrides, self._loaded)
                used = self._loaded[other].scope
                scope.modules.update({k: v for k, v in used.modules.items()})
                scope.functions.update({k: v for k, v in used.functions.items()})
            elif node[0] in ("module", "function", "assign"):
                self._define(node, scope)
            elif node[0] == "call" and node[1] == "assert":
                self._assert(node[2], scope, node[4])
            elif top:
                self.top.append(node)

    def _define(self, node, scope: _Scope):
        kind, name = node[0], node[1]
        if kind == "assign":
            if name.startswith("$"):
                scope.dynamic[name] = self._eval(node[2], scope)
                return
            if name in scope.values:
                raise ScadError(f"{self.path.name}:{node[3]}: {name} is set twice in the same scope")
            root = scope.parent is None
            scope.values[name] = (self.overrides[name] if root and name in self.overrides
                                  else self._eval(node[2], scope))
        elif kind == "function":
            scope.functions[name] = (node[2], node[3], scope)
        else:
            scope.modules[name] = (node[2], node[3], scope)

    # -- statements
    def _run(self, statements, scope: _Scope) -> list:
        out = []
        for node in statements:
            if node[0] in ("module", "function"):
                self._define(node, scope)
        for node in statements:
            kind = node[0]
            if kind == "assign":
                self._define(node, scope)
            elif kind == "block":
                out += self._run(node[1], _Scope(scope, scope.dynamic))
            elif kind == "if":
                branch = node[2] if self._eval(node[1], scope) else node[3]
                out += self._run(branch, _Scope(scope, scope.dynamic))
            elif kind == "call":
                out += self._call(node[1], node[2], {}, node[3], scope, node[4])
            elif kind in ("include", "use"):
                raise ScadError(f"{self.path.name}:{node[2]}: {kind} belongs at the top of the file")
        return out

    def _call(self, name, args, given, body, scope, line) -> list:
        if name == "for":
            return self._loop(args, body, scope)
        if name == "let":
            inner = _Scope(scope, scope.dynamic)
            for key, expr in args:
                inner.values[key] = self._eval(expr, inner)
            return self._run(body, inner)
        if name == "assert":
            self._assert(args, scope, line)
            return []
        if name == "echo":
            return []
        if name == "children":
            if scope.children is None:
                return []
            statements, outer = scope.children
            if args:
                statements = [statements[int(self._eval(args[0][1], scope))]]
            return self._run(statements, _Scope(outer, {**outer.dynamic, **scope.dynamic}))

        positional = [self._eval(e, scope) for k, e in args if k is None]
        named = {k: self._eval(e, scope) for k, e in args if k is not None} | given
        user = scope.find("modules", name)
        dynamic = {**scope.dynamic, **{k: v for k, v in named.items() if k.startswith("$")}}
        if user is not None:
            params, statements, home = user
            inner = _Scope(home, dynamic, children=(body, scope))
            self._bind(inner, params, positional, named, home, name, line)
            return self._run(statements, inner)
        builtin = getattr(self, f"_do_{name}", None)
        if builtin is None:
            raise ScadError(f"{self.path.name}:{line}: unknown module {name}")
        caller = _Scope(scope, dynamic)
        plain = {k: v for k, v in named.items() if not k.startswith("$")}
        try:
            return builtin(lambda: self._groups(body, caller), dynamic, *positional, **plain)
        except TypeError as error:
            raise ScadError(f"{self.path.name}:{line}: {name}: {error}") from error
        except CadError as error:
            raise ScadError(f"{self.path.name}:{line}: {name}: {error}") from error

    def _groups(self, body, scope) -> list[list]:
        """Results of each child statement separately; booleans treat the first one specially."""
        inner = _Scope(scope, scope.dynamic)
        groups = []
        for node in body:
            if node[0] in ("module", "function"):
                self._define(node, inner)
        for node in body:
            if node[0] == "assign":
                self._define(node, inner)
            elif node[0] not in ("module", "function"):
                groups.append(self._run([node], inner))
        return groups

    def _loop(self, args, body, scope) -> list:
        def nest(k, inner):
            if k == len(args):
                return self._run(body, _Scope(inner, scope.dynamic))
            out = []
            for v in self._sequence(self._eval(args[k][1], inner)):
                step = _Scope(inner, scope.dynamic)
                step.values[args[k][0]] = v
                out += nest(k + 1, step)
            return out

        return nest(0, _Scope(scope, scope.dynamic))

    def _assert(self, args, scope, line):
        if not self._eval(args[0][1], scope):
            message = self._eval(args[1][1], scope) if len(args) > 1 else "assertion failed"
            raise ScadError(f"{self.path.name}:{line}: {message}")

    def _bind(self, inner, params, positional, named, home, name, line):
        if len(positional) > len(params):
            raise ScadError(f"{self.path.name}:{line}: too many arguments for {name}")
        given = dict(zip((p for p, _ in params), positional))
        for key, v in named.items():
            if key.startswith("$"):
                continue
            if key not in {p for p, _ in params}:
                raise ScadError(f"{self.path.name}:{line}: {name} has no argument {key}")
            given[key] = v
        for key, default in params:
            inner.values[key] = given[key] if key in given else (
                None if default is None else self._eval(default, home))

    # -- expressions
    @staticmethod
    def _sequence(v):
        return list(v) if isinstance(v, (list, tuple)) else [v]

    def _eval(self, node, scope: _Scope):
        kind = node[0]
        if kind == "value":
            return node[1]
        if kind == "name":
            return scope.value(node[1], node[2])
        if kind == "op":
            return self._binary(node[1], node[2], node[3], scope)
        if kind == "unary":
            v = self._eval(node[2], scope)
            return (not v) if node[1] == "!" else _mul(v, -1.0) if node[1] == "-" else v
        if kind == "if":
            return self._eval(node[2] if self._eval(node[1], scope) else node[3], scope)
        if kind == "index":
            return self._eval(node[1], scope)[int(self._eval(node[2], scope))]
        if kind == "vector":
            return [v for item in node[1] for v in self._element(item, scope)]
        if kind == "range":
            lo, hi = self._eval(node[1], scope), self._eval(node[3], scope)
            step = 1.0 if node[2] is None else self._eval(node[2], scope)
            return tuple(lo + i * step for i in range(int(math.floor((hi - lo) / step + 1e-9)) + 1))
        if kind in ("let", "assert"):
            inner = _Scope(scope, scope.dynamic)
            if kind == "assert":
                self._assert(node[1], scope, 0)
            else:
                for key, e in node[1]:
                    inner.values[key] = self._eval(e, inner)
            return self._eval(node[2], inner)
        if kind == "apply":
            return self._apply(node, scope)
        raise ScadError(f"unsupported expression {kind}")

    def _element(self, item, scope) -> list:
        kind = item[0]
        if kind == "for":
            out = []

            def nest(k, inner):
                if k == len(item[1]):
                    out.extend(self._element(item[2], inner))
                    return
                for v in self._sequence(self._eval(item[1][k][1], inner)):
                    step = _Scope(inner, inner.dynamic)
                    step.values[item[1][k][0]] = v
                    nest(k + 1, step)

            nest(0, scope)
            return out
        if kind == "only":
            branch = item[2] if self._eval(item[1], scope) else item[3]
            return self._element(branch, scope) if branch else []
        if kind == "each":
            return self._sequence(self._eval(item[1], scope))
        return [self._eval(item, scope)]

    def _binary(self, op, left, right, scope):
        a = self._eval(left, scope)
        if op == "&&":
            return bool(a) and bool(self._eval(right, scope))
        if op == "||":
            return bool(a) or bool(self._eval(right, scope))
        b = self._eval(right, scope)
        if op == "+":
            return _add(a, b)
        if op == "-":
            return _add(a, b, -1.0)
        if op == "*":
            return _mul(a, b)
        if op == "/":
            return _mul(a, 1.0 / b)
        return {"%": _fmod, "^": pow, "==": lambda x, y: x == y, "!=": lambda x, y: x != y,
                "<": lambda x, y: x < y, ">": lambda x, y: x > y,
                "<=": lambda x, y: x <= y, ">=": lambda x, y: x >= y}[op](a, b)

    def _apply(self, node, scope):
        name, args = node[1], node[2]
        positional = [self._eval(e, scope) for k, e in args if k is None]
        named = {k: self._eval(e, scope) for k, e in args if k is not None}
        user = scope.find("functions", name)
        if user is not None:
            params, expr, home = user
            inner = _Scope(home, scope.dynamic)
            self._bind(inner, params, positional, named, home, name, node[3])
            return self._eval(expr, inner)
        if name in _FUNCTIONS:
            return _FUNCTIONS[name](*positional)
        raise ScadError(f"{self.path.name}:{node[3]}: unknown function {name}")

    # -- built-in modules. Each gets its children lazily, the $ variables, then its arguments.
    @staticmethod
    def _corners(dynamic, r, share=1.0) -> int:
        fn = dynamic["$fn"]
        n = max(fn, 3) if fn > 0 else math.ceil(max(min(360 / dynamic["$fa"], r * 2 * math.pi / dynamic["$fs"]),
                                                    5))
        return max(int(n * share), 1)

    @staticmethod
    def _around(n: int, total: float = 360.0, closed: bool = True):
        return [(cos_deg(total * i / n), sin_deg(total * i / n)) for i in range(n if closed else n + 1)]

    def _do_cube(self, _kids, _dyn, size=1.0, center=False):
        size = size if isinstance(size, list) else [size] * 3
        if len(size) != 3:
            raise CadError(f"needs three sizes, not {size}")
        lo = [-0.5 * s if center else 0.0 for s in size]
        return [kernel.box(tuple(lo), tuple(a + s for a, s in zip(lo, size)))]

    def _do_cylinder(self, _kids, dyn, h=1.0, r1=None, r2=None, center=False, r=None, d=None, d1=None, d2=None):
        base = d / 2 if d is not None else r if r is not None else 1.0
        low = d1 / 2 if d1 is not None else r1 if r1 is not None else base
        top = d2 / 2 if d2 is not None else r2 if r2 is not None else base
        if h <= 0 or min(low, top) < 0 or max(low, top) <= 0:
            raise ScadError(f"cylinder has no volume: h={h} r={low},{top}")
        solid = kernel.cone(h, low, top, self._around(self._corners(dyn, max(low, top))))
        return [solid.transform(_shift(0, 0, -h / 2))] if center else [solid]

    def _do_square(self, _kids, _dyn, size=1.0, center=False):
        w, h = size if isinstance(size, list) else (size, size)
        x, y = (-w / 2, -h / 2) if center else (0.0, 0.0)
        return [Flat("leaf", loop=[(x, y), (x + w, y), (x + w, y + h), (x, y + h)])]

    def _do_circle(self, _kids, dyn, r=None, d=None):
        r = d / 2 if d is not None else 1.0 if r is None else r
        return [Flat("leaf", loop=[(r * c, r * s) for c, s in self._around(self._corners(dyn, r))])]

    def _do_polygon(self, _kids, _dyn, points):
        return [Flat("leaf", loop=[tuple(p) for p in points])]

    def _do_hull(self, kids, _dyn):
        items = [i for g in kids() for i in g]
        if not all(isinstance(i, Flat) for i in items):
            raise ScadError("only 2D hull is supported")
        return [Flat("leaf", loop=convex_hull([p for i in items for p in i.points()]))]

    def _do_linear_extrude(self, kids, _dyn, height=1.0, center=False):
        base = -height / 2 if center else 0.0
        return self._extrude(kids, lambda loop: kernel.prism(loop, base, base + height))

    def _do_rotate_extrude(self, kids, dyn, angle=360.0):
        def make(loop):
            n = self._corners(dyn, max(x for x, _ in loop), abs(angle) / 360.0)
            closed = abs(angle) >= 360.0
            around = self._around(n, 360.0 if closed else angle, closed)
            return kernel.revolve(loop, around, closed)

        return self._extrude(kids, make)

    @staticmethod
    def _extrude(kids, make):
        out = []
        for i in (i for g in kids() for i in g):
            if not isinstance(i, Flat):
                raise ScadError("extrusions take 2D children")
            out.append(i.solid(make))
        return out

    def _do_union(self, kids, _dyn):
        return self._combine("union", kids())

    def _do_difference(self, kids, _dyn):
        return self._combine("difference", kids())

    def _do_intersection(self, kids, _dyn):
        return self._combine("intersection", kids())

    @staticmethod
    def _combine(op, groups):
        groups = [g for g in groups if g] if op == "union" else groups
        items = [i for g in groups for i in g]
        if not items or not groups[0]:
            return []
        if isinstance(items[0], Flat):
            whole = [g[0] if len(g) == 1 else Flat("union", g) for g in groups if g]
            return [Flat(op, whole)]
        if op == "union":
            return [reduce(Solid.__or__, items)]
        base = reduce(Solid.__or__, groups[0])
        if op == "difference":  # one tool at a time keeps the partition trees small
            return [reduce(Solid.__sub__, (t for g in groups[1:] for t in g), base)]
        return [reduce(Solid.__and__, (reduce(Solid.__or__, g, Solid([])) for g in groups[1:]), base)]

    def _do_translate(self, kids, _dyn, v):
        return _place(kids(), _shift(*(list(v) + [0.0])[:3]))

    def _do_rotate(self, kids, _dyn, a=0.0, v=None):
        if v is not None:
            return _place(kids(), _turn(v, a))
        if not isinstance(a, list):
            return _place(kids(), _turn([0, 0, 1], a))
        m = _turn([1, 0, 0], a[0])
        m = _compose(_turn([0, 1, 0], a[1]), m)
        return _place(kids(), _compose(_turn([0, 0, 1], (a + [0.0])[2] if len(a) < 3 else a[2]), m))

    def _do_mirror(self, kids, _dyn, v):
        v = (list(v) + [0.0])[:3]
        s = 2.0 / sum(x * x for x in v)
        return _place(kids(), [[(i == j) - s * v[i] * v[j] for j in range(3)] + [0.0] for i in range(3)])

    def _do_multmatrix(self, kids, _dyn, m):
        return _place(kids(), [[float(x) for x in row] for row in m[:3]])

    def _do_color(self, kids, _dyn, c, alpha=1.0):
        items = [i for g in kids() for i in g]
        for i in items:
            if isinstance(i, Solid) and i.colour is None:
                i.colour = (c, alpha)
        return items

    def _do_render(self, kids, _dyn, convexity=1.0):
        return self._combine("union", kids())


def _shift(x, y, z):
    return [[1.0, 0.0, 0.0, x], [0.0, 1.0, 0.0, y], [0.0, 0.0, 1.0, z]]


def _turn(axis, angle):
    size = math.sqrt(sum(a * a for a in axis))
    x, y, z = (a / size for a in axis)
    c, s = cos_deg(angle), sin_deg(angle)
    t = 1.0 - c
    return [[t * x * x + c, t * x * y - s * z, t * x * z + s * y, 0.0],
            [t * x * y + s * z, t * y * y + c, t * y * z - s * x, 0.0],
            [t * x * z - s * y, t * y * z + s * x, t * z * z + c, 0.0]]


def _compose(a, b):
    return [[sum(a[i][k] * b[k][j] for k in range(3)) + (a[i][3] if j == 3 else 0.0) for j in range(4)]
            for i in range(3)]


def _place(groups, m):
    out = []
    for item in (i for g in groups for i in g):
        if isinstance(item, Flat):
            out.append(item.map(lambda p: (m[0][0] * p[0] + m[0][1] * p[1] + m[0][3],
                                           m[1][0] * p[0] + m[1][1] * p[1] + m[1][3])))
        else:
            out.append(item.transform(m))
    return out


def _join(items, name) -> Solid:
    if not items or not all(isinstance(i, Solid) for i in items):
        raise ScadError(f"{name} did not make a solid")
    return reduce(Solid.__or__, items)
