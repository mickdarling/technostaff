"""The modular grip in pictures: its real parts, and a jointed wooden hand with the measures of ``sim.grip``.

    python3 -m cad.modular_grip --draw     # writes docs/figures/grip_*.svg

The hand is a stand-in made of capsules. Its palm, its fingers and its thumb are as long as the model's, and its
fingertips lie where the model puts them. It shows a posture. It does not prove that the posture is comfortable.
"""

from __future__ import annotations

import math
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path

from sim import grip as hand
from sim.figures import INK, MUTED, Svg, png_bytes
from sim.vec import Vec, dot, sub, unit

from . import modular_grip as grip
from .kernel import Mesh, box
from .views import View, bounds, linear, looking, shade

OUT = Path(__file__).parents[1] / "docs/figures"
CUT = (-150.0, 128.0)  # mm: how much of the shaft is shown

SLEEVE, TURNING, HOOKS, WOOD, TUBE = "#4b5058", "#6d747e", "#a9b3be", "#e0c39c", "#d9dadd"
BLUE, LIGHT_BLUE, ORANGE, LIGHT_ORANGE, STRAP = "#2f6fb0", "#8db8e2", "#c8691f", "#f0ae74", "#2c6e57"
COLOURS = {
    "grip_thumb_half": SLEEVE, "grip_pod_half": SLEEVE, "grip_bay_half": TURNING, "grip_palm_half": TURNING,
    "grip_hook_right": HOOKS, "grip_hook_left": HOOKS, "shaft_tube": TUBE, "switch_saddles": TUBE,
    "stop_button": "#c0281f", "grip_stick_body": "#1e2126", "grip_display": "#15181c", "grip_glass": "#86d3c4",
    "grip_dial": LIGHT_BLUE, "grip_keys": LIGHT_BLUE, "grip_bars": LIGHT_ORANGE, "grip_wheel": "#1e2126",
    "grip_film": LIGHT_ORANGE}
SEEN = {"stick": ("grip_stick", "grip_keys", "grip_stick_body"),
        "screen": ("grip_screen", "grip_dial", "grip_display", "grip_glass"),
        "mouse": ("grip_mouse", "grip_bars", "grip_wheel"), "pad": ("grip_pad", "grip_film"), "cover": ("grip_cover",)}
SLEEVES = ("grip_thumb_half", "grip_pod_half", "grip_hook_right", "grip_hook_left", "grip_bay_half", "grip_palm_half",
           "shaft_tube", "switch_saddles", "stop_button")


# --- the hand ---------------------------------------------------------------------------------------------------------

def capsule(p: Vec, q: Vec, r0: float, r1: float, around: int = 26, caps: int = 6) -> Mesh:
    """A rod with round ends, from ``p`` to ``q``."""
    way = unit(sub(q, p))
    side = unit((way[1], -way[0], 0.0)) if abs(way[2]) < 0.9 else unit((0.0, way[2], -way[1]))
    other = (way[1] * side[2] - way[2] * side[1], way[2] * side[0] - way[0] * side[2],
             way[0] * side[1] - way[1] * side[0])
    rows = [(p, r0, -90.0 + 90.0 * k / caps) for k in range(1, caps + 1)]
    rows += [(q, r1, 90.0 * k / caps) for k in range(caps)]
    points = [tuple(p[i] - r0 * way[i] for i in range(3))]
    for middle, r, a in rows:
        out, along = r * math.cos(math.radians(a)), r * math.sin(math.radians(a))
        for k in range(around):
            c, s = out * math.cos(math.tau * k / around), out * math.sin(math.tau * k / around)
            points.append(tuple(middle[i] + c * side[i] + s * other[i] + along * way[i] for i in range(3)))
    points.append(tuple(q[i] + r1 * way[i] for i in range(3)))
    end, faces = len(points) - 1, []
    for k in range(around):
        n = (k + 1) % around
        faces += [(0, 1 + n, 1 + k), (end, end - around + k, end - around + n)]
        for row in range(len(rows) - 1):
            a, b = 1 + row * around, 1 + (row + 1) * around
            faces += [(a + k, a + n, b + n), (a + k, b + n, b + k)]
    return Mesh(points, faces, [0] * len(faces))  # type: ignore[arg-type]


def _touches(name: str) -> tuple[Vec, Vec]:
    """What the thumb rests on, and the way out from it."""
    targets = hand.thumb_targets()
    if name == "up":  # off the screen, and out of the eye's way
        return (-62.0, -58.0, 14.0), (0.0, 0.0, 1.0)
    if name == "screen":
        return targets["Screen, middle"], hand.facing(hand.GRIP.wedge)
    if name == "stick":
        return targets["Thumbstick"], (-1.0, 0.0, 0.0)
    return (-hand.GRIP.skin_r, 0.0, 24.0), (-1.0, 0.0, 0.0)


def bones(p: hand.Person, thumb_on: str) -> list[tuple[Vec, Vec, float, float]]:
    """A right hand on the grip as rods: start, end, and the radius at both."""
    g, out = hand.GRIP, []
    z, crease = hand.heights(p), hand.palm_ends(p)[1]
    thin, deep = 0.46 * p.joint, 0.5 * p.deep
    knuckle = crease - 12.0
    wrist_x = (g.palm_r + deep) * math.cos(math.radians(knuckle)) - 0.5 * p.hand
    wrist = (wrist_x, -(g.palm_r + 1.3 * deep), -0.5 * p.breadth)
    lengths = (p.index, p.middle, 1.02 * p.index, 0.8 * p.index)
    for k, length in enumerate(lengths):
        r = g.skin_r if k < 3 else g.palm_r
        near, far = hand.lands(p, length, r)
        tip = hand.ring_at(p) if k == 1 else near + (0.7 if k < 3 else 0.3) * (far - near)
        ends = [hand.around(g.palm_r + deep, knuckle, z[k])]
        for s in range(7):
            f = s / 6
            lift = p.half + (g.wheel_r - g.skin_r if k == 1 and s >= 5 else 0.0)
            ends.append(hand.around(r + lift, crease + 10.0 + f * (tip - crease - 10.0), z[k]))
        out += [(a, b, thin * 1.1 if n == 0 else thin, thin) for n, (a, b) in enumerate(zip(ends, ends[1:]))]
        low = 0.25 * p.breadth / 2  # no room between the bones of the hand's back
        mid = (-4.0, -(g.palm_r + deep), z[k])
        back = (wrist[0], wrist[1], wrist[2] + 0.55 * (z[k] - wrist[2]))
        out += [(ends[0], mid, max(low, deep * 0.9), deep), (mid, back, deep, deep * 1.02)]
    at, way = _touches(thumb_on)
    base, tip_at = hand.thumb_root(p), tuple(at[i] + p.half * way[i] for i in range(3))
    span = math.dist(base, tip_at)
    bulge = math.sqrt(max(0.0, p.thumb**2 - span**2)) / 2
    middle = [(base[i] + tip_at[i]) / 2 for i in range(3)]
    along, away = unit(sub(tip_at, base)), (middle[0], middle[1], 12.0)  # type: ignore[arg-type]
    away = unit(tuple(away[i] - dot(away, along) * along[i] for i in range(3)))  # type: ignore[arg-type]
    joint = tuple(middle[i] + bulge * away[i] for i in range(3))
    start = (wrist[0] + 8.0, wrist[1] + 2.0, wrist[2] + 0.22 * p.breadth)
    out += [(start, base, deep * 0.95, 1.5 * thin), (base, joint, 1.35 * thin, 1.15 * thin),
            (joint, tip_at, 1.15 * thin, 1.05 * thin)]  # type: ignore[list-item]
    rise = 1000.0 * hand.HOOK_AT - 0.5 * p.breadth - p.elbow - 60.0
    down = unit((-math.sqrt(p.forearm**2 - rise**2), 0.0, -rise))
    elbow = tuple(wrist[i] + 240.0 * down[i] for i in range(3))  # the picture's edge cuts it
    for s in (-1.0, -0.33, 0.33, 1.0):  # a forearm is wider than it is deep
        a, b = (tuple(q[i] + (s * 0.16 * p.breadth if i == 2 else 0.0) for i in range(3)) for q in (wrist, elbow))
        out.append((a, b, deep * 1.02, deep * 1.25))  # type: ignore[arg-type]
    return out


def strap(p: hand.Person, thumb_on: str, wide: float = 20.0, thick: float = 1.6) -> Mesh:
    """A strap pulled tight over the back of a right hand, from the hook's slot down to the foot ring."""
    d, half = grip.D, wide / 2
    begins, ends = (d["gr_slot"][2], 6.0), (d["gr_ring_hole"][1], d["gr_low"] + d["gr_ring"][1])
    lies = [begins, ends]  # out from the shaft's axis, and up
    for a, b, r0, r1 in bones(p, thumb_on):
        for k in range(41):
            q = [a[i] + (b[i] - a[i]) * k / 40 for i in range(3)]
            r = (r0 + (r1 - r0) * k / 40)**2 - max(0.0, abs(q[0]) - half)**2
            if r > 0.0:
                lies += [(-q[1] + math.sqrt(r) * math.cos(t * math.tau / 48), q[2] + math.sqrt(r)
                          * math.sin(t * math.tau / 48)) for t in range(48)]
    line: list[tuple[float, float]] = []  # what a tight band touches, from above to below
    for q in sorted((v for v in lies if ends[1] <= v[1] <= begins[1]), key=lambda v: -v[1]):
        while len(line) > 1 and ((line[-1][0] - line[-2][0]) * (q[1] - line[-2][1])
                                 - (line[-1][1] - line[-2][1]) * (q[0] - line[-2][0])) >= 0.0:
            line.pop()
        line.append(q)
    points: list[Vec] = [(x, -(out + off), z) for out, z in line for off in (0.3, 0.3 + thick) for x in (-half, half)]
    last = 4 * len(line) - 4
    quads = [(0, 2, 3, 1), (last, last + 1, last + 3, last + 2)]
    for a in range(0, last, 4):
        quads += [(a + 2, a + 6, a + 7, a + 3), (a, a + 1, a + 5, a + 4), (a, a + 4, a + 6, a + 2),
                  (a + 1, a + 3, a + 7, a + 5)]
    faces = [f for a, b, c, e in quads for f in ((a, b, c), (a, c, e))]
    return Mesh(points, faces, [0] * len(faces))


def rods(p: hand.Person, thumb_on: str, left: bool) -> list[Mesh]:
    def over(q: Vec) -> Vec:
        return (q[0], -q[1], q[2]) if left else q

    return [capsule(over(a), over(b), r0, r1) for a, b, r0, r1 in bones(p, thumb_on)]


# --- panels -----------------------------------------------------------------------------------------------------------

KNOWN: dict[tuple[str, str], Mesh] = {}  # every item in its own axes, for whoever draws


def _own(key: tuple[str, str]) -> Mesh:
    item, side = key
    solid = grip.own(item, side)
    if item in grip.STAFF:
        z = grip.D["gr_z"]
        solid = solid & box((-60.0, -60.0, z + CUT[0]), (60.0, 60.0, z + CUT[1]))
    return solid.mesh()


def _carried(mesh: Mesh, rows) -> Mesh:
    return Mesh([tuple(r[0] * x + r[1] * y + r[2] * z + r[3] for r in rows) for x, y, z in mesh.points],
                mesh.triangles, mesh.faces)


def _mesh(item: str, bay: str = "", turn: float = 0.0, side: str = "right") -> Mesh:
    key = item, side
    if key not in KNOWN:
        KNOWN[key] = _own(key)
    return _carried(KNOWN[key], grip.way(item, bay, turn))


def scene(config: tuple[str, str], who: str = "", left: bool = False, turn: float | None = None,
          strapped: bool = False, rests: str = "") -> list[tuple[Mesh, Vec, float]]:
    """Meshes with their colours: the grip with two modules, and a person's hand on it if one is named. ``rests`` is
    where the thumb is, if not on its module."""
    side, out = "left" if left else "right", []
    if turn is None:
        turn = hand.ring_at(hand.PEOPLE[who or "man"]) * (-1.0 if left else 1.0)
    for item in SLEEVES:
        out.append((_mesh(item, "", turn if item in grip.LOWER else 0.0), linear(COLOURS[item]), 1.0))
    for bay, name in zip(("thumb", "fingers"), config):
        out += [(_mesh(i, bay, turn if bay == "fingers" else 0.0, side if name == "screen" else "right"),
                 _colour(i, bay), 1.0) for i in SEEN[name]]
    if who:
        out += [(m, linear(WOOD), 1.0) for m in rods(hand.PEOPLE[who], rests or config[0], left)]
    if who and strapped:
        out.append((strap(hand.PEOPLE[who], config[0]), linear(STRAP), 1.0))
    return out


def _colour(item: str, bay: str) -> Vec:
    if bay == "thumb" and item == "grip_film":
        return linear(LIGHT_BLUE)
    return linear(COLOURS.get(item, BLUE if bay == "thumb" else ORANGE))


def apart() -> list[tuple[Mesh, Vec, float]]:
    """Sleeves, hooks and two modules pulled off the shaft."""
    away = {"grip_thumb_half": (-88.0, 0.0, 34.0), "grip_pod_half": (78.0, 0.0, 34.0),
            "grip_controller": (44.0, 0.0, 34.0),
            "grip_hook_left": (40.0, 46.0, 14.0), "grip_hook_right": (-46.0, -20.0, 2.0),
            "grip_bay_half": (62.0, 0.0, -34.0), "grip_palm_half": (-62.0, 0.0, -34.0), "shaft_tube": (0.0, 0.0, 0.0),
            "stop_button": (0.0, 0.0, 0.0), "switch_saddles": (0.0, 0.0, 0.0)}
    out = [(_carried(_mesh(i), _by(d)), linear(COLOURS.get(i, "#2f6b45")), 1.0) for i, d in away.items()]
    for bay, name, d in (("thumb", "stick", (-138.0, 0.0, 34.0)), ("fingers", "mouse", (122.0, 0.0, -34.0))):
        out += [(_carried(_mesh(i, bay), _by(d)), _colour(i, bay), 1.0) for i in SEEN[name]]
    return out


def _by(d: Vec) -> tuple:
    return (1.0, 0.0, 0.0, d[0]), (0.0, 1.0, 0.0, d[1]), (0.0, 0.0, 1.0, d[2])


def alone(name: str) -> list[tuple[Mesh, Vec, float]]:
    """A module by itself, in its own axes."""
    bay = "fingers" if name in ("mouse", "pad") else "thumb"
    return [(_mesh(i), _colour(i, bay), 1.0) for i in SEEN[name]]


BEHIND, AHEAD = (-1.0, 0.62, 0.42), (1.0, 0.75, 0.22)  # from the holder's side of the staff, and from the far side
FACE = (1.0, 0.55, 0.35)  # at a module in its own axes


def _view(job: dict) -> View:
    """A direction, mirrored for a left hand, or the eyes of somebody."""
    at, left = job["view"], job.get("left", False)
    if isinstance(at, str):
        at = sub(hand.eye(hand.PEOPLE[at]), hand.screen_at(hand.GRIP.wedge))
    return looking((at[0], -at[1], at[2]) if left else at)


def _shaded(job: dict) -> tuple[int, int, bytes]:
    """One panel as a picture. ``frame`` is its window in mm: left, right, low, high."""
    kind, pixel = job["show"], job.get("pixel", 0.34)
    if kind == "apart":
        parts = apart()
    elif kind == "alone":
        parts = alone(job["module"])
    else:
        parts = scene(job["config"], job.get("who", ""), job.get("left", False), job.get("turn"),
                      job.get("strap", False), job.get("rests", ""))
    view = _view(job)
    w, h, pixels = shade(parts, view, pixel)
    lo, hi = bounds([m for m, _, _ in parts], view)
    x0, x1, y0, y1 = job["frame"]
    left, top = round((x0 - lo[0]) / pixel), round((hi[1] - y1) / pixel)
    wide, tall = round((x1 - x0) / pixel), round((y1 - y0) / pixel)
    white, out = (1.0, 1.0, 1.0), []
    for row in range(top, top + tall):
        inside = 0 <= row < h
        out += [pixels[row * w + col] if inside and 0 <= col < w else white for col in range(left, left + wide)]
    return wide, tall, png_bytes(wide, tall, out)


class Panel:
    """A picture on the sheet, and where a point of the grip lies in it."""

    def __init__(self, svg: Svg, job: dict, picture: tuple[int, int, bytes], x: float, y: float, width: float):
        x0, x1, _, self.high = job["frame"]
        self.svg, self.view, self.x, self.y, self.low = svg, _view(job), x, y, x0
        self.scale = width / (x1 - x0)
        self.left = job.get("left", False)
        svg.image(x, y, width, width * picture[1] / picture[0], picture[2])

    def at(self, p: Vec) -> tuple[float, float]:
        u, v = self.view.flat(p)
        return self.x + self.scale * (u - self.low), self.y + self.scale * (self.high - v)

    def name(self, p: Vec, dx: float, dy: float, *words: str) -> None:
        """A label beside a point, with a line to it. ``dx, dy`` is from the point to the text, on the page."""
        x, y = self.at(p)
        anchor = "start" if dx >= 0 else "end"
        up = -6.0 if dy < 0 and abs(dy) > abs(dx) else 0.0
        self.svg.line(x, y, x + dx, y + dy, INK, 0.9)
        self.svg.circle(x, y, 1.8, INK)
        for k, word in enumerate(words):
            self.svg.text(x + dx + (4 if dx >= 0 else -4), y + dy + 4 + 14 * k + up, word, 11.5, INK, anchor)


# --- the sheets -------------------------------------------------------------------------------------------------------

def _save(svg: Svg, name: str) -> None:
    (OUT / f"grip_{name}.svg").write_text("\n".join([*svg.parts, "</svg>"]) + "\n", encoding="utf-8")
    print(f"wrote grip_{name}.svg", flush=True)


WORDS = {"stick": "thumbstick and two keys", "screen": "touch screen on a turning seat",
         "mouse": "two mouse buttons and a wheel", "pad": "touch surface without a screen"}

CONFIG_JOBS = [{"show": "grip", "config": grip.CONFIGS[k], "view": v, "turn": 50.0,
                "frame": (-62.0, 62.0, -124.0, 110.0)}
               for v in (BEHIND, AHEAD) for k in "ABC"]


def _configs(pictures: list) -> None:
    svg = Svg(1000, 1034, "The modular grip with three sets of controls",
              "Six views of the grip on the staff. Above: from the holder's side, with the thumb's module in blue. "
              "Below: from the far side, with the fingers' module in orange. A has a thumbstick and mouse buttons, B a "
              "thumbstick and a touch surface, C a round touch screen and mouse buttons.")
    svg.heading("One grip, three sets of controls", "Blue goes under the thumb, orange under the fingertips. One "
                "screw holds each module. This is a drawing of parts that nobody has made yet.")
    for k, (job, picture) in enumerate(zip(CONFIG_JOBS, pictures)):
        x, y = 24.0 + 325.0 * (k % 3), 126.0 + 466.0 * (k // 3)
        if k < 3:
            thumb, fingers = job["config"]
            svg.text(x + 4, 88, f"Set {'ABC'[k]}", 14, INK, weight="600")
            svg.text(x + 4, 104, f"thumb: {WORDS[thumb]}", 12, MUTED)
            svg.text(x + 4, 119, f"fingers: {WORDS[fingers]}", 12, MUTED)
        p = Panel(svg, job, picture, x + 66, y, 228)
        if k == 0:
            p.name((-40.0, 0.0, 84.0), 54, -10, "red stop", "button")
            p.name((8.0, 50.0, 5.0), -22, -34, "hook for", "the hand")
            p.name((24.0, 30.0, -31.0), -40, 26, "fingers'", "module")
            p.name((-34.0, -12.0, 45.0), 64, 6, "thumb's", "module")
            p.name((-20.0, -31.0, -95.0), 34, 18, "the strap", "is tied", "to this ring")
        if k == 3:
            p.name((36.0, -8.0, 50.0), -44, -40, "controller", "inside")
            p.name((-5.0, 29.0, -80.0), 52, -8, "this sleeve", "turns, 90°", "each way")
    svg.text(28, 582, "The same, seen from the far side", 13, INK, weight="600")
    _save(svg, "configs")


HAND_JOBS = [
    {"show": "grip", "config": ("stick", "mouse"), "who": "man", "view": BEHIND,
     "frame": (-112.0, 72.0, -124.0, 116.0)},
    {"show": "grip", "config": ("stick", "mouse"), "who": "man", "left": True, "view": BEHIND,
     "frame": (-72.0, 112.0, -124.0, 116.0)},
    {"show": "grip", "config": ("stick", "mouse"), "who": "man", "strap": True, "view": (-0.5, -1.0, 0.25),
     "frame": (-84.0, 100.0, -124.0, 116.0)},
    {"show": "grip", "config": ("stick", "mouse"), "who": "small", "view": AHEAD,
     "frame": (-72.0, 112.0, -124.0, 116.0)},
    {"show": "grip", "config": ("stick", "mouse"), "who": "large", "view": AHEAD,
     "frame": (-72.0, 112.0, -124.0, 116.0)},
    {"show": "grip", "config": ("stick", "mouse"), "who": "large", "left": True, "view": AHEAD,
     "frame": (-112.0, 72.0, -124.0, 116.0)}]


def _hands(pictures: list) -> None:
    people = hand.PEOPLE
    turn = {k: round(hand.ring_at(p)) for k, p in people.items()}
    svg = Svg(1000, 1042, "The grip in a right and a left hand, a small and a large one",
              "Six views of a jointed wooden hand on the grip. Above: a right and a left hand from the holder's side, "
              "with the thumb on the thumbstick, and a right hand from outside with a strap over its back. Below: a "
              "small right hand, a large right hand and a large left hand from the far side. The turning sleeve is set "
              "differently for each, so that the fingertips meet the buttons.")
    svg.heading("The same parts for a right and a left hand", "Above, from the holder's side. The lower sleeve turns, "
                "so that the buttons lie under the fingertips of any hand.")
    titles = (("Right hand", "the thumb rests on the stick"),
              ("Left hand", "the same parts, the sleeve turned to the other side"),
              ("With the strap", "for walking. To stand still, the hook is enough"),
              ("Small right hand", f"sleeve turned {turn['small']}° to the holder's left"),
              ("Large right hand", f"sleeve turned {turn['large']}° to the holder's left"),
              ("Large left hand", f"sleeve turned {turn['large']}° to the holder's right"))
    for k, (job, picture, (title, line)) in enumerate(zip(HAND_JOBS, pictures, titles)):
        x, y = 20.0 + 325.0 * (k % 3), 112.0 + 484.0 * (k // 3)
        svg.text(x + 4, y - 22, title, 13, INK, weight="600")
        svg.text(x + 4, y - 6, line, 12, MUTED)
        p = Panel(svg, job, picture, x, y + 2, 306)
        if k == 2:
            p.name((20.0, -45.0, 6.0), 30, -46, "hook, on", "the hand")
            p.name((0.0, -76.0, -50.0), 74, 86, "strap")
    svg.text(24, 550, "Seen from the far side, where the fingers are", 13, MUTED, weight="600")
    _save(svg, "hands")


SIGHT_JOBS = [
    {"show": "grip", "config": ("screen", "mouse"), "who": "man", "view": "man", "rests": "up",
     "frame": (-62.0, 96.0, -110.0, 84.0)},
    {"show": "grip", "config": ("screen", "mouse"), "who": "man", "left": True, "view": "man",
     "frame": (-96.0, 62.0, -110.0, 84.0)},
    {"show": "grip", "config": ("stick", "mouse"), "who": "man", "view": "man", "frame": (-62.0, 96.0, -110.0, 84.0)}]


def _standing(svg: Svg, x: float, floor: float, k: float) -> None:
    """A person from the side with the staff in hand, k px per mm. Ahead is to the right."""
    p = hand.PEOPLE["man"]
    look = hand.eye(p)
    ahead, turned = hand.HOLDS["arm a little ahead"]
    a = math.radians(turned)

    def at(q: Vec) -> tuple[float, float]:
        """From the grip's axes, which follow the forearm, to the page: only how far ahead, and how high."""
        return (x + k * (q[0] * math.cos(a) - q[1] * math.sin(a)), floor - k * (1000.0 * hand.HOOK_AT + q[2]))

    eye, screen = at(look), at(hand.screen_at(hand.GRIP.wedge))
    svg.line(x - 190, floor, x + 90, floor, MUTED, 1.0)
    for z0, z1, half in ((0.0, 1440.0, 25.4), (1440.0, 1740.0, 70.0)):
        svg.rect(x - k * half, floor - k * z1, 2 * k * half, k * (z1 - z0), "#e3e5e8", "#7d838c", 0.9)
    svg.rect(x - k * 33, floor - k * (1000 * hand.HOOK_AT + 66), 2 * k * 33, k * 163, SLEEVE)
    body = eye[0] - k * hand.EYE_AHEAD
    head = (body + k * 20, eye[1] - k * 5)
    shoulder = (body, floor - k * (p.eye - 300.0))
    for z0, z1, wide in ((p.eye - 260.0, p.eye - 60.0, 90.0), (820.0, p.eye - 215.0, 200.0), (0.0, 880.0, 130.0)):
        svg.rect(body - k * wide / 2, floor - k * z1, k * wide, k * (z1 - z0), WOOD, rx=k * 44)
    svg.circle(head[0], head[1], k * 105, WOOD, "#a58a63", 0.9)
    up = 1000.0 * hand.HOOK_AT - 0.5 * p.breadth - p.elbow - 0.4 * ahead
    elbow = (body + k * ahead, floor - k * (1000.0 * hand.HOOK_AT - 0.5 * p.breadth - up))
    fist = at((0.0, 0.0, -0.5 * p.breadth))
    svg.path([shoulder, elbow, fist], "#a58a63", k * 92)
    svg.path([shoulder, elbow, fist], WOOD, k * 78)
    svg.circle(fist[0], fist[1], k * 52, WOOD, "#a58a63", 0.9)
    svg.line(*eye, *screen, BLUE, 1.8, dash="6 4")
    svg.circle(*eye, 3.2, INK)
    svg.circle(*screen, 3.2, BLUE)
    far = math.dist(look, hand.screen_at(hand.GRIP.wedge))
    svg.text(x + 24, floor - k * 1330, f"{far / 10:.0f} cm from", 11.5)
    svg.text(x + 24, floor - k * 1330 + 14, "eye to screen", 11.5)
    svg.text(x + 24, floor - k * 1600, "projector head", 11.5, MUTED)


def _sight(pictures: list) -> None:
    svg = Svg(1000, 560, "The screen as its holder sees it",
              "On the left a person of middle height stands with the staff in hand, and a dashed line goes from the "
              "eye to the screen on the back of the grip. Then three views along such a line: the screen with a right "
              "hand, the screen with a left hand, and the thumbstick. The fingers' module shows only its edge.")
    svg.heading("What the holder sees", "The eye looks down at the thumb's side. Lift the thumb, and a screen can be "
                "read there. The fingers' module hardly shows.")
    _standing(svg, 176.0, 532.0, 0.236)
    titles = (("Screen, right hand", "the thumb is lifted"), ("Screen, left hand", "the thumb presses a button on it"),
              ("Thumbstick, right hand", "works without looking"))
    for k, (job, picture, (title, line)) in enumerate(zip(SIGHT_JOBS, pictures, titles)):
        x = 300.0 + 232.0 * k
        svg.text(x + 4, 92, title, 13, INK, weight="600")
        svg.text(x + 4, 108, line, 12, MUTED)
        Panel(svg, job, picture, x, 118, 224)
    _save(svg, "sight")


MODULE_ORDER = ("stick", "screen", "mouse", "pad", "cover")
PART_JOBS = [{"show": "apart", "view": (-0.62, 1.0, 0.34), "frame": (-180.0, 180.0, -150.0, 140.0), "pixel": 0.36}] + [
    {"show": "alone", "module": m, "view": FACE, "frame": (-46.0, 14.0, -21.0, 58.0), "pixel": 0.28}
    for m in MODULE_ORDER]


def _parts(pictures: list) -> None:
    svg = Svg(1000, 1040, "The modular grip taken apart",
              "Above: the two halves of both sleeves, the two hooks, the controller and two modules, pulled off the "
              "staff's shaft. Below: the five modules side by side: thumbstick, screen, mouse, touch surface, blank.")
    svg.heading("Taken apart", "A bay is the opening that a module goes into. The shaft gets one new hole, for the "
                "cable. It lies behind the controller and is not seen here.")
    p = Panel(svg, PART_JOBS[0], pictures[0], 130, 80, 740)
    p.name((-170.0, 10.0, 92.0), 20, -62, "thumb's", "module")
    p.name((-114.0, 0.0, 98.0), 4, -56, "half with the", "thumb's bay")
    p.name((58.0, 92.0, 18.0), -42, 8, "hook, one of", "two alike")
    p.name((74.0, 4.0, 92.0), 12, -58, "controller")
    p.name((112.0, 12.0, 84.0), -30, -36, "half with the", "controller's box")
    p.name((-99.0, 0.0, -128.0), 34, -26, "half for", "the palm")
    p.name((98.0, 8.0, -129.0), -34, 10, "half with the", "fingers' bay")
    p.name((154.0, 10.0, -80.0), -26, -20, "fingers'", "module")
    names = ("Thumbstick, two keys", "Round touch screen", "Mouse: two buttons, wheel", "Touch surface", "Blank")
    bays = ("thumb's bay", "thumb's bay", "fingers' bay", "either bay", "either bay")
    for k, picture in enumerate(pictures[1:]):
        x = 22.0 + 194.0 * k
        svg.text(x + 4, 760, names[k], 12.5, INK, weight="600")
        svg.text(x + 4, 775, bays[k], 12, MUTED)
        Panel(svg, PART_JOBS[k + 1], picture, x, 786, 186)
    _save(svg, "parts")


SHEETS = ((CONFIG_JOBS, _configs), (HAND_JOBS, _hands), (SIGHT_JOBS, _sight), (PART_JOBS, _parts))


def draw(workers: int = 5) -> None:
    """All sheets, in about a minute: every picture is worked out in plain Python."""
    jobs = [job for group, _ in SHEETS for job in group]
    items = {*SLEEVES, "grip_controller", *(i for names in SEEN.values() for i in names)}
    keys = [(i, side) for i in sorted(items) for side in (("right", "left") if i in grip.LEANS else ("right",))]
    with ProcessPoolExecutor(workers) as pool:
        known = dict(zip(keys, pool.map(_own, keys)))
    with ProcessPoolExecutor(workers, initializer=KNOWN.update, initargs=(known,)) as pool:
        pictures = list(pool.map(_shaded, jobs))
    for group, paint in SHEETS:
        paint(pictures[:len(group)])
        pictures = pictures[len(group):]


if __name__ == "__main__":
    draw()
