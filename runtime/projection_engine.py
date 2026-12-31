"""From sensors to the next picture: steady it, bend it for whoever looks, and black out every head.

One call of ``Engine.frame`` makes one ``DrawList``: which piece of the scene belongs in each tile of the raster, the
matrices a graphics program needs, and which tiles stay dark. The mathematics is the project's own (``sim/``); this file
puts it in order and keeps the state between frames.

The last step is always the mask. Nothing is lit unless a mask was computed for this very frame, from a camera picture
that is fresh enough. When in doubt the frame is black.

Python draws no pixels. ``runtime/picture`` does, on a graphics unit, from the ``Order`` that comes with each list. The
tiles in the list are the same picture in coarse: a reference, and something for people to look at. They take most of
the time, 25 ms while the mirror turns. With ``tiles`` off a picture takes about one.
"""
from __future__ import annotations

import json
import math
import time
from collections import deque
from collections.abc import Iterable, Sequence
from dataclasses import asdict, dataclass, field, replace
from enum import Enum
from typing import Any

from sim import open_crown, split_room, volume
from sim.interlock import Detection, Inputs, Interlock, SafetyConfig, State, Zone
from sim.parallax import FRONT, Matrix, Wall, off_axis
from sim.stabilize import LeanFilter
from sim.staff import Optics, Staff, aim, tilted
from sim.vec import Rigid, Vec, add, along, azel, dist, scale, sub, unit

from . import edge_strip, hal
from .sharp_part import Sharp, SharpPart

HOME = Rigid()
REACH = 8.0  # m
GEN1_DELAY = 2 / 60  # s from handing over a picture to its light: assumed, to be measured
RING_DELAY = 0.045  # s from the camera ring's exposure to its result: assumed, to be measured
OUTER = volume.OUTER


# --- the room -----------------------------------------------------------------------------------------------

@dataclass(frozen=True)
class Surface:
    """A flat rectangle seen from inside the room. ``use`` says what may be drawn on it."""

    name: str
    corner: Vec
    right: Vec
    up: Vec
    width: float
    height: float
    use: str = "picture"  # picture, plain (light but no picture) or never (doors, mirrors, windows with people behind)

    USES = ("picture", "plain", "never")

    def __post_init__(self) -> None:
        if self.use not in self.USES:
            raise ValueError(f"unknown use {self.use!r}")
        if not (0.05 <= self.width <= 30.0 and 0.05 <= self.height <= 30.0):
            raise ValueError("a surface is between 5 cm and 30 m wide and high")
        for v in (self.corner, self.right, self.up):
            if len(v) != 3 or not all(math.isfinite(c) for c in v):
                raise ValueError("three finite numbers are needed")
        a, b = unit(self.right), unit(self.up)
        if abs(sum(x * y for x, y in zip(a, b))) > 0.02:
            raise ValueError("the two sides have to be at right angles")
        object.__setattr__(self, "corner", tuple(float(c) for c in self.corner))
        object.__setattr__(self, "right", a)
        object.__setattr__(self, "up", b)

    @property
    def wall(self) -> Wall:
        return Wall(self.corner, self.right, self.up, self.width, self.height)

    def meet(self, origin: Vec, d: Vec) -> tuple[float, Vec] | None:
        """Distance and place where a ray from inside the room lands on it."""
        wall = self.wall
        x = wall.meet(origin, d)
        if x is None:
            return None
        u, v = wall.coordinates(x)
        return (dist(origin, x), x) if -1e-9 <= u <= self.width + 1e-9 and -1e-9 <= v <= self.height + 1e-9 else None


@dataclass(frozen=True)
class RoomMap:
    surfaces: tuple[Surface, ...] = ()
    name: str = "room"

    def hit(self, origin: Vec, d: Vec) -> tuple[Surface, Vec] | None:
        found = [(m[0], s, m[1]) for s in self.surfaces if (m := s.meet(origin, d))]
        if not found:
            return None
        # Doors and windows lie on walls: at the same distance "never" wins, and then the smaller one.
        nearest = min(f[0] for f in found)
        near = [f for f in found if f[0] < nearest + 0.05]
        _, surface, x = min(near, key=lambda f: (f[1].use != "never", f[1].width * f[1].height))
        return surface, x

    def with_surface(self, s: Surface) -> RoomMap:
        return replace(self, surfaces=(*(o for o in self.surfaces if o.name != s.name), s))

    def without(self, name: str) -> RoomMap:
        if name not in {s.name for s in self.surfaces}:
            raise KeyError(name)
        return replace(self, surfaces=tuple(s for s in self.surfaces if s.name != name))

    def to_dict(self) -> dict:
        return {"name": self.name, "surfaces": [asdict(s) for s in self.surfaces]}

    @staticmethod
    def from_dict(d: dict) -> RoomMap:
        def one(s: dict) -> Surface:
            plain: dict[str, Any] = {k: tuple(v) if isinstance(v, list) else v for k, v in s.items()}
            return Surface(**plain)

        return RoomMap(tuple(one(s) for s in d["surfaces"]), str(d.get("name", "room")))

    @staticmethod
    def box(xy: tuple[float, float], size: Vec, name: str = "room") -> RoomMap:
        """Four plain walls of a room, seen from a staff that stands at ``xy`` in it."""
        x0, y0, x1, y1 = -xy[0], -xy[1], size[0] - xy[0], size[1] - xy[1]
        up, h = (0.0, 0.0, 1.0), size[2]
        return RoomMap((Surface("north", (x0, y1, 0.0), (1.0, 0.0, 0.0), up, size[0], h),
                        Surface("east", (x1, y1, 0.0), (0.0, -1.0, 0.0), up, size[1], h),
                        Surface("south", (x1, y0, 0.0), (-1.0, 0.0, 0.0), up, size[0], h),
                        Surface("west", (x0, y0, 0.0), (0.0, 1.0, 0.0), up, size[1], h)), name)


# --- what a frame is ----------------------------------------------------------------------------------------

class Mode(Enum):
    PERSONAL = "personal"  # a window for each person, drawn for their eyes
    CAMERA = "camera"  # a background for one film camera


@dataclass(frozen=True)
class Layer:
    """One view of the virtual scene: through ``surface``, from ``eye``. ``matrix`` is ready for a graphics card."""

    surface: str
    viewer: str
    eye: Vec
    matrix: Matrix


@dataclass(frozen=True)
class Order:
    """All that one picture depends on, as the engine knew it. A program that draws pixels starts from this, not from
    the tiles: it works out for every pixel what the engine works out for the middle of a tile."""

    optics: Optics
    place: Rigid  # the staff as it will lean when the light comes
    room: RoomMap
    zones: tuple[Zone, ...]  # heads
    spots: tuple[tuple[float, float], ...]  # eyes that the camera in the beam sees, in pixels
    around: float  # pixels that stay dark round each of those
    viewers: tuple[split_room.Viewer, ...]
    rule: str
    mode: Mode
    lens: volume.Camera | None
    brightness: float


@dataclass(frozen=True)
class DrawList:
    number: int
    made: float
    black: bool
    reason: str
    cols: int = 0
    rows: int = 0
    light: Sequence[float] = ()  # for each tile, 0 is dark, after the mask
    layer: tuple[int, ...] = ()  # for each tile, an index into ``layers``, or -1 for no picture
    depth: tuple[float, ...] = ()  # share of the scene's depth in this tile
    detail: tuple[float, ...] = ()  # 1 where it matters, less in camera mode's outer picture and beside a sharp part
    layers: tuple[Layer, ...] = ()
    beam: tuple = ()  # 3 x 4: a place in the room to a pixel of the raster, mirror and lean included
    pilot: bool = False  # the strip at the raster's edge that the photodiodes watch
    strip: tuple[int, ...] = ()  # for each row of tiles, the end where it is lit: edge_strip.LEFT, RIGHT or NONE
    mask_number: int = 0
    mask_captured: float = -math.inf  # when the camera picture behind the mask was taken
    masked: float = 0.0  # share of the raster that the mask keeps dark
    order: Order | None = field(default=None, repr=False)  # for the program that draws the pixels


@dataclass
class Scheduler:
    """Says when the next picture is due and keeps count of late ones."""

    rate: float = 60.0
    due_at: float | None = None
    made: int = 0
    dropped: int = 0
    spent: deque = field(default_factory=lambda: deque(maxlen=240))  # s of computing for each of the last pictures

    def due(self, now: float) -> bool:
        if self.due_at is None:
            self.due_at = now
        if now < self.due_at - 1e-9:
            return False
        behind = int((now - self.due_at) * self.rate + 1e-9)
        self.dropped += behind  # a late picture is left out, never queued: an old mask is worse than a missing frame
        self.due_at += (behind + 1) / self.rate
        self.made += 1
        return True


# --- the engine ---------------------------------------------------------------------------------------------

class Engine:
    def __init__(self, staff: Staff, room: RoomMap, cols: int = 32, rows: int = 18, rate: float = 60.0,
                 delay: float = GEN1_DELAY, safety: SafetyConfig = SafetyConfig()):
        self.staff, self.room, self.cols, self.rows, self.delay = staff, room, cols, rows, delay
        self.clock = Scheduler(rate)
        self.mode = Mode.PERSONAL
        self.rule = "seam"
        self.viewers: tuple[int, ...] | None = None  # people who get a window; None for everybody
        self.lens_margin = math.radians(2.0)
        self.filters = (LeanFilter(), LeanFilter())
        self.making = 0.0  # s from this engine's clock reading until the finished picture is handed over
        self.vision = Interlock(safety, frame_time=1 / rate + delay)
        self.vision.arm()
        self.look: hal.Look | None = None
        self.eyes: hal.EyesInBeam | None = None
        self.film: hal.CameraPose | None = None
        self.heads: tuple[tuple[int, Vec, Vec | None], ...] = ()  # person, middle of the head, facing
        self.zones: tuple[Zone, ...] = ()
        self.number = self.masks = 0
        self.last: DrawList | None = None
        self.asked_dark = ""
        self.may_show = False  # this engine's own verdict on the last picture, whatever else keeps it dark
        self.why = ""  # and its reason, if it says no
        self.brightness = 1.0
        self.tiles = True  # work out the tiles of every picture. Shaders do not need them, and they take most time
        self.sharp_part = SharpPart(delay + RING_DELAY)
        self.sharp: Sharp | None = None  # in the last picture
        self._steady: dict[int, Vec] = {}
        self._motion_at: float | None = None
        self.strip: tuple[int, ...] = ()  # where the edge strip could be lit, also while the picture is dark
        self._rays: tuple = (None, None, [])
        self._ends: tuple = (None, [], [])  # the same for the strip
        self._plan_key: tuple | None = None
        self._plan: tuple = ()

    def allow(self, making: float) -> None:
        """So much time may pass while a picture is worked out and drawn. Heads move meanwhile, and the staff leans."""
        self.vision.frame_time += making - self.making
        self.making = making

    # --- taking in ----------------------------------------------------------------------------------------------
    def take_motion(self, samples: Iterable[hal.MotionSample]) -> None:
        for s in samples:
            dt = 1e-3 if self._motion_at is None else s.time - self._motion_at
            self._motion_at = s.time
            if 0.0 < dt < 0.1:
                for f, rate in zip(self.filters, s.rates):
                    f.gyro(s.time, rate, dt)
        for f in self.filters:  # the filter only looks back as far as the slowest camera
            if len(f._times) > 1200:
                del f._times[:-600], f._past[:-600]

    def lean(self, ahead: float = 0.0) -> tuple[float, float]:
        return self.filters[0].predict(ahead), self.filters[1].predict(ahead)

    def place(self, ahead: float = 0.0) -> Rigid:
        x, y = self.lean(ahead)
        return tilted(HOME, (x, y, 0.0))

    def take_look(self, look: hal.Look | None) -> tuple[Detection, ...]:
        """A new result from the camera ring. Returns its heads as places in the room."""
        if look is None:
            return ()
        self.look = look
        if look.lean:
            for f, angle in zip(self.filters, look.lean):
                f.vision(look.captured, angle)
        place, found, heads = self.place(), [], []
        for h in look.heads:
            origin, bearing = place.point(h.origin), place.dir(h.bearing)
            found.append(Detection(h.person, origin, bearing, h.range, look.captured))
            heads.append((h.person, along(origin, bearing, h.range), h.facing))
        self.heads = tuple(heads)
        self.sharp_part.see(look.captured, self.heads)
        for person, head, _ in heads:  # steadier than the raw reading, for the picture only; the mask uses the raw one
            old = self._steady.get(person)
            jumped = old is None or dist(old, head) >= 0.5
            self._steady[person] = head if old is None or jumped else along(old, sub(head, old), 0.25)
        self._steady = {k: v for k, v in self._steady.items() if any(h[0] == k for h in heads)}
        return tuple(found)

    # --- the raster's rays ---------------------------------------------------------------------------------------
    def optics(self, turned: hal.Turned) -> Optics:
        """The staff with its mirror as reported. Kept until the mirror moves."""
        key = (turned.azimuth, turned.elevation, self.staff)
        if self._rays[0] != key:
            self._rays = (key, self.staff.at(aim(turned.azimuth, turned.elevation)), [])
        return self._rays[1]

    def rays(self, turned: hal.Turned) -> tuple[Optics, list]:
        """Where each tile's middle leaves the mirror, in the staff's frame."""
        return self.optics(turned), self._tile_rays()

    def _tile_rays(self) -> list:
        key, optics, out = self._rays
        if optics is not None and not out:
            p = optics.proj
            out = [optics.trace((i + 0.5) * p.width / self.cols, (j + 0.5) * p.height / self.rows)
                   for j in range(self.rows) for i in range(self.cols)]
            self._rays = (key, optics, out)
        return out

    def mask(self, place: Rigid, optics: Optics, rays: Sequence, zones: Sequence[Zone]) -> list[bool]:
        """True where a tile must stay dark. The same sums as sim.interlock.blank_mask, on rays already traced."""
        p, wide, high = optics.proj, optics.proj.width / self.cols, optics.proj.height / self.rows
        spots = [((i + 0.5) * wide, (j + 0.5) * high) for j in range(self.rows) for i in range(self.cols)]
        half = 0.5 * math.hypot(p.fov_h / self.cols, p.fov_v / self.rows) * 1.1
        return self._hidden(place, optics, rays, spots, half, zones)

    def _hidden(self, place: Rigid, optics: Optics, rays: Sequence, spots: Sequence[tuple[float, float]], half: float,
                zones: Sequence[Zone]) -> list[bool]:
        """Whether the light round each of these pixels could meet a head. ``half``: how far round, in radians."""
        p = optics.proj
        origin = place.point(optics.v_origin)
        grown = [Zone(z.near, z.far, z.radius + half * (dist(origin, z.far) + z.radius)) for z in zones]
        out = []
        for ray in rays:
            if ray is None:
                out.append(True)
                continue
            a = place.point(ray[0])
            b = along(a, place.dir(ray[1]), REACH)
            out.append(any(z.blocks(a, b) for z in grown))
        for u, v in self.eyes.spots if self.eyes else ():
            # Eyes that the beam camera sees are darkened whatever the ring says, by a whole head at 1 m.
            reach = self.around(optics) + half * p.fx
            for n, (x, y) in enumerate(spots):
                if math.hypot(x - u, y - v) < reach:
                    out[n] = True
        return out

    def around(self, optics: Optics) -> float:
        """Pixels that stay dark round an eye that the camera in the beam sees: a head and its shoulders at 1 m."""
        cfg = self.vision.cfg
        return (cfg.head_radius + cfg.shoulder_margin + 0.1) * optics.proj.fx

    def edges(self, place: Rigid, optics: Optics, zones: Sequence[Zone]) -> tuple[int, ...]:
        """For each row of tiles, the end at which the strip for the photodiodes may be lit."""
        p, wide = optics.proj, edge_strip.WIDE
        if self._ends[0] is not optics:
            spots = [(u, (j + 0.5) * p.height / self.rows) for j in range(self.rows)
                     for u in (0.5 * wide, p.width - 0.5 * wide)]
            self._ends = optics, spots, [optics.trace(*s) for s in spots]
        _, spots, rays = self._ends
        half = 0.5 * math.hypot(wide / p.fx, p.fov_v / self.rows) * 1.1
        cost = []
        for ray, hidden in zip(rays, self._hidden(place, optics, rays, spots, half, zones)):
            if ray is None:  # its light does not leave the crown
                cost.append(1)
                continue
            hit = self.room.hit(place.point(ray[0]), place.dir(ray[1]))
            cost.append(2 if hidden or (hit and hit[0].use == "never") else 0 if hit else 1)
        return tuple(edge_strip.side(a, b) for a, b in zip(cost[::2], cost[1::2]))

    # --- who sees what --------------------------------------------------------------------------------------------
    def seen_by(self) -> list[split_room.Viewer]:
        """The people who get a window. Someone whose face is turned away is taken to look where the beam goes."""
        out = []
        for person, head, facing in self.heads:
            if self.viewers is not None and person not in self.viewers:
                continue
            eye = self._steady.get(person, head)
            target = along(eye, facing, 2.0) if facing else self._beam_middle()
            out.append(split_room.Viewer(f"person {person}", eye, target))
        return out

    def _beam_middle(self) -> Vec:
        optics = self._rays[1]
        if optics is None:
            return 0.0, 3.0, 1.5
        o, d = optics.virtual_ray(0.5 * optics.proj.width, 0.5 * optics.proj.height)
        hit = self.room.hit(o, d)
        return hit[1] if hit else along(o, d, 3.0)

    def choose_sharp(self, now: float) -> Sharp | None:
        """The part that gets full detail: for whoever's window the beam's middle shows, else for the first."""
        viewers = self.seen_by() if self.mode is Mode.PERSONAL and self.sharp_part.mode != "off" else []
        crown = (0.0, 0.0, self.staff.params.mirror_height)
        hit = self.room.hit(crown, sub(self._beam_middle(), crown)) if viewers else None
        if hit is None or hit[0].use != "picture":
            return None
        owner = split_room.RULES[self.rule](viewers, hit[1], hit[0].name, hit[0].wall).owner
        who = next((v for v in viewers if v.name == owner), viewers[0])
        return self.sharp_part.choose(now, int(who.name.split()[-1]), who.eye, hit[0].name, hit[0].wall, crown)

    def lens(self) -> volume.Camera | None:
        film = self.film
        return volume.Camera(film.eye, film.target, film.focal, margin=self.lens_margin) if film else None

    def order(self, place: Rigid, optics: Optics, zones: Sequence[Zone]) -> Order:
        viewers = self.seen_by() if self.mode is Mode.PERSONAL else ()
        spots = tuple((float(x), float(y)) for x, y in self.eyes.spots) if self.eyes else ()
        return Order(optics, place, self.room, tuple(zones), spots, self.around(optics), tuple(viewers), self.rule,
                     self.mode, self.lens(), self.brightness)

    def plan(self, place: Rigid, rays: Sequence) -> tuple:
        """For each tile: which layer, how much depth, how much detail, how much light. Redone when something moves."""
        viewers = self.seen_by() if self.mode is Mode.PERSONAL else []
        film, sharp = self.film, self.sharp
        key = (id(rays), self.room, self.mode, self.rule, self.brightness,
               sharp and (sharp.person, tuple(round(c / 0.02) for c in sharp.spot), round(sharp.radius / 0.005)),
               tuple((v.name, *(round(c / 0.02) for c in (*v.eye, *v.gaze))) for v in viewers),
               film and self.mode is Mode.CAMERA and tuple(round(c, 3) for c in (*film.eye, *film.target)),
               tuple(round(a / 0.003) for a in self.lean()))
        if key == self._plan_key:
            return self._plan
        lens = self.lens()
        rule = split_room.RULES[self.rule]
        layers: dict[tuple[str, str], tuple[int, Layer]] = {}
        layer, depth, detail, light = [], [], [], []
        walls = {s.name: s.wall for s in self.room.surfaces}

        def index(surface: Surface, viewer: str, eye: Vec) -> int:
            name = (surface.name, viewer)
            if name not in layers:
                layers[name] = (len(layers), Layer(surface.name, viewer, eye, off_axis(surface.wall, eye)))
            return layers[name][0]

        for ray in rays:
            hit = self.room.hit(place.point(ray[0]), place.dir(ray[1])) if ray else None
            which, deep, fine, shine = -1, 0.0, 0.0, 0.0
            if hit and hit[0].use != "never":
                surface, x = hit
                shine = 0.25 * self.brightness
                if surface.use == "picture" and self.mode is Mode.CAMERA:
                    if lens:
                        which, deep, shine = index(surface, "camera", lens.eye), 1.0, self.brightness
                        fine = 1.0 if lens.inside(x) else OUTER
                elif surface.use == "picture":
                    patch = rule(viewers, x, surface.name, walls[surface.name])
                    if patch.owner and patch.drawn_for:
                        which, deep, fine = index(surface, patch.owner, patch.drawn_for), patch.depth, 1.0
                        if sharp and not sharp.covers(x):
                            fine = OUTER
                        shine = self.brightness
            layer.append(which)
            depth.append(deep)
            detail.append(fine)
            light.append(shine)
        ordered = tuple(entry[1] for entry in sorted(layers.values(), key=lambda e: e[0]))
        self._plan_key, self._plan = key, (ordered, layer, depth, detail, light)
        return self._plan

    # --- one frame -------------------------------------------------------------------------------------------------
    def frame(self, now: float, turned: hal.Turned, *, look: hal.Look | None = None, eyes: hal.EyesInBeam | None = None,
              film: hal.CameraPose | None = None, motion: Iterable[hal.MotionSample] = (), nearest: float = 9.0,
              temperature: float = 25.0) -> DrawList:
        began = time.perf_counter()
        self.number += 1
        self.take_motion(motion)
        found = self.take_look(look)
        self.eyes = eyes or (self.eyes if self.eyes and now - self.eyes.captured < 0.1 else None)
        self.film = film or self.film
        lean = self.lean(self.delay + self.making)
        captured = self.look.captured if self.look else -math.inf
        if self.vision.state in (State.OFF, State.FAULT):
            self.vision.arm()  # this layer never latches; the interlock board does
        order = self.vision.update(Inputs(now, captured, found, turned.rate, math.hypot(*lean), nearest, temperature))
        optics = self.optics(turned)
        place = self.place(self.delay + self.making)
        self.strip = self.edges(place, optics, order.zones)
        # Without the strip the board would take the scan for lost, and wait for somebody to turn the key.
        scan = edge_strip.enough(self.strip)
        reason = "both edges of the picture have to stay dark" if order.beam_on and not scan else order.reason
        self.zones, self.may_show = order.zones, order.beam_on and scan
        self.why = "" if self.may_show else reason
        self.sharp = self.choose_sharp(now)
        pixels = self.order(place, optics, order.zones)
        if self.asked_dark or not self.may_show:
            picture = DrawList(self.number, now, True, self.asked_dark or reason, mask_number=self.masks,
                               mask_captured=captured, order=pixels)
            if look is not None:  # the mask is up to date even while nothing is shown
                self.masks += 1
                picture = replace(picture, mask_number=self.masks)
        else:
            if look is not None:
                self.masks += 1
            picture = DrawList(self.number, now, False, "", beam=optics.matrix(place), pilot=True, strip=self.strip,
                               mask_number=self.masks, mask_captured=captured, order=pixels)
            if self.tiles:
                picture = self._with_tiles(picture, pixels)
        self.last = picture
        self.clock.spent.append(time.perf_counter() - began)
        return picture

    def _with_tiles(self, picture: DrawList, order: Order) -> DrawList:
        rays = self._tile_rays()
        dark = self.mask(order.place, order.optics, rays, order.zones)
        layers, layer, depth, detail, light = self.plan(order.place, rays)
        aimed = [d for d, r in zip(dark, rays) if r is not None]
        return replace(picture, cols=self.cols, rows=self.rows, layers=layers, layer=tuple(layer), depth=tuple(depth),
                       light=tuple(0.0 if hidden else shine for hidden, shine in zip(dark, light)),
                       detail=tuple(detail), masked=sum(aimed) / max(1, len(aimed)))

    def tiled(self) -> DrawList | None:
        """The last picture with its tiles, for people to look at. Worked out only now if pictures are made without."""
        p = self.last
        if p is not None and p.order is not None and not p.black and not p.cols:
            self.last = p = self._with_tiles(p, p.order)
        return p

    # --- for people to look at --------------------------------------------------------------------------------------
    def lands(self) -> list[tuple[str, Vec] | None]:
        """Where the middle of each tile meets the room, as the staff stands now. None where it meets nothing."""
        place, out = self.place(), []
        for ray in self._tile_rays():
            hit = self.room.hit(place.point(ray[0]), place.dir(ray[1])) if ray else None
            out.append((hit[0].name, hit[1]) if hit else None)
        return out

    def aim_for(self, point: Vec) -> tuple[float, float]:
        """Azimuth and elevation that put a point of the room in the middle of the picture.

        With a crown that stands still, a fin may be in the way. Then the mirror turns a little to one side, so that
        the point is lit and has clean picture round it.
        """
        az, el = azel(sub(point, (0.0, 0.0, self.staff.params.mirror_height)))
        if self.staff.params.fins:
            far = 1000.0 * max(0.3, round(math.hypot(point[0], point[1]), 1))
            az += math.radians(open_crown.step_aside(open_crown.GEN1, round(math.degrees(az)), far))
        return math.remainder(az, math.tau), el

    def cones(self) -> list[dict]:
        """The space kept dark round each head, as the staff sees it."""
        out = []
        source = (0.0, 0.0, self.staff.params.mirror_height)
        for (person, head, _), zone in zip(self.heads, self.zones):
            middle = scale(add(zone.near, zone.far), 0.5)
            az, el = azel(sub(middle, source))
            near = dist(zone.near, source)
            out.append({"person": person, "head": head,
                        "azimuth_deg": math.degrees(az), "elevation_deg": math.degrees(el),
                        "half_angle_deg": math.degrees(math.asin(min(1.0, zone.radius / max(near, zone.radius)))),
                        "radius_m": zone.radius, "from_m": near, "to_m": dist(zone.far, source)})
        return out

    def shares(self) -> dict[str, float]:
        """Share of the raster drawn for each viewer in the last picture."""
        p = self.tiled()
        out: dict[str, float] = {}
        if p is None or p.black:
            return out
        for index, light in zip(p.layer, p.light):
            name = "dark" if light <= 0.0 else "background" if index < 0 else p.layers[index].viewer
            out[name] = out.get(name, 0.0) + 1.0 / len(p.light)
        return out


def to_json(picture: DrawList) -> str:
    """The tiles of one picture, for a log or a screen. What the graphics program is sent is in runtime/picture."""
    def plain(v):
        return None if isinstance(v, float) and not math.isfinite(v) else v

    return json.dumps({k: plain(v) for k, v in asdict(replace(picture, order=None)).items() if k != "order"})


FRONT_SURFACE = Surface("front", FRONT.corner, FRONT.right, FRONT.up, FRONT.width, FRONT.height)
