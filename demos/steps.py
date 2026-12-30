"""Setting the demo up, one step at a time. Every step changes the set-up file and nothing else.

``align``  steer a cross onto four marks with the arrow keys. Needs no camera
``scan``   the same by itself: the projector shows stripes and a camera looks
``check``  a grid with a line every 10 cm, to hold a tape measure against
``lag``    how late camera and projector are together
``stand``  which way the eye camera faces, from someone who stands on two marks on the floor
"""

from __future__ import annotations

import math
from collections.abc import Callable, Sequence
from dataclasses import dataclass
from pathlib import Path

from mapping import structured_light_live as sl
from mapping.homography import Point, apply, from_points
from mapping.lens import pose_on_wall
from mapping.raster import Raster, Texture
from mapping.scene import Panel, VirtualScene, write
from mapping.webcam_eye_tracker import HEAD, SPAN, camera_from_spots, solve_head
from runtime.demo_rig import DemoRig, camera_entry, placed
from sim.vec import Vec, add, norm, scale

from .gear import Gear, Screen, eye_cameras

Say = Callable[[str], None]


class Stopped(Exception):
    """Somebody pressed Escape."""


# --- printed tags ---------------------------------------------------------------------------------------------

TAG = 160.0  # mm across, black rim included
CORNERS = ("LOWER LEFT", "LOWER RIGHT", "UPPER RIGHT", "UPPER LEFT")


def tag_sheet(number: int, rows: Sequence[str], paper: tuple[float, float] = (215.9, 279.4)) -> str:
    """One tag on one page, as SVG in true millimetres. ``rows`` come from ``opencv.tag_squares``."""
    w, h = paper
    cell, x0, y0 = TAG / len(rows), 0.5 * (w - TAG), 0.5 * (h - TAG)
    cx, cy = 0.5 * w, 0.5 * h
    holes = "".join(f'<rect x="{x0 + i * cell:.3f}" y="{y0 + j * cell:.3f}" width="{cell:.3f}" '
                    f'height="{cell:.3f}"/>' for j, row in enumerate(rows) for i, c in enumerate(row) if c != "#")
    # Short lines at the four edges point at the tag's middle, which goes on the mark.
    ticks = "".join(f'<path d="M{a} {b}L{c} {d}"/>' for a, b, c, d in (
        (cx, y0 - 22, cx, y0 - 12), (cx, y0 + TAG + 12, cx, y0 + TAG + 22), (x0 - 22, cy, x0 - 14, cy),
        (x0 + TAG + 14, cy, x0 + TAG + 22, cy)))
    return (f'<svg xmlns="http://www.w3.org/2000/svg" width="{w}mm" height="{h}mm" viewBox="0 0 {w} {h}">'
            f'<rect width="{w}" height="{h}" fill="#fff"/><rect x="{x0:.3f}" y="{y0:.3f}" width="{TAG}" '
            f'height="{TAG}"/><g fill="#fff">{holes}</g>'
            f'<g stroke="#000" stroke-width="0.4">{ticks}</g>'
            f'<text x="{cx}" y="{h - 20}" font-size="7" text-anchor="middle" font-family="sans-serif">'
            f'{number}: {CORNERS[number].lower()} mark. This way up. The square is {TAG:.0f} mm wide: check it.'
            '</text></svg>\n')


# --- by hand -------------------------------------------------------------------------------------------------------

STEPS = (1, 8, 40)  # pixels for one press of an arrow key


def align(rig: DemoRig, screen: Screen, gear: Gear, say: Say = print) -> None:
    """Arrow keys move the bright cross, ``f`` changes the step, Enter goes on to the next mark, ``b`` goes back."""
    p = rig.the_projector()
    pins = sl.CornerPins(p.width, p.height, rig.spots)
    if rig.to_pixel:  # start from the last time
        before = rig.beam().wall_to_pixel(rig.wall)
        got = [apply(before, spot) for spot in rig.spots]
        if all(q and 0.0 <= q[0] <= p.width and 0.0 <= q[1] <= p.height for q in got):
            pins.pins = [[q[0], q[1]] for q in got if q]
    way = {"left": (-1, 0), "right": (1, 0), "up": (0, -1), "down": (0, 1)}
    step, fresh = 2, True
    say("Move the bright cross onto the lower left mark with the arrow keys. f: finer or coarser. Enter: next mark. "
        "b: back. Escape: stop.")
    picture = pins.picture()
    while True:
        if fresh:
            picture, fresh = pins.picture(), False
            write(picture, CORNERS[pins.now], p.width // 2 - 15 * p.height // 135, p.height // 2,
                  max(1, p.height // 270), (200, 200, 200))
        screen.show(picture)  # again and again: this is also what asks for keys
        key = screen.pressed()
        if key == "escape":
            raise Stopped
        if key in way:
            pins.nudge(*(STEPS[step] * d for d in way[key]))
            fresh = True
        elif key == "f":
            step = (step - 1) % len(STEPS)
        elif key == "b":
            pins.step(-1)
            fresh = True
        elif key == "enter":
            if pins.now == 3:
                break
            pins.step()
            fresh = True
        gear.wait(0.01)
    rig.to_pixel = [list(row) for row in pins.matrix()]


def grid_scene(rig: DemoRig, pitch: float = 0.1) -> VirtualScene:
    """Lines on the wall itself, not behind it: a tape measure has to agree with them. Every fifth is bright."""
    wall = rig.wall
    k = 400  # dots per metre
    picture = Raster(round(k * wall.width), round(k * wall.height), fill=(12, 12, 16))
    for n in range(int(wall.width / pitch + 1e-6) + 1):
        tint = (255, 255, 255) if n % 5 == 0 else (70, 90, 120)
        picture.fill(round(n * pitch * k) - 1, 0, 2, picture.height, tint)
    for n in range(int(wall.height / pitch + 1e-6) + 1):
        tint = (255, 255, 255) if n % 5 == 0 else (70, 90, 120)
        picture.fill(0, picture.height - round(n * pitch * k) - 1, picture.width, 2, tint)
    return VirtualScene([Panel("grid", wall, Texture(picture))])


def check(rig: DemoRig, screen: Screen, gear: Gear, say: Say = print) -> None:
    renderer = rig.renderer()
    renderer.scene = grid_scene(rig)
    picture = renderer.picture(placed(rig.sofa))
    say("Bright lines are 50 cm apart, faint ones 10 cm, counted from the lower left mark. Any key ends this.")
    while True:
        screen.show(picture)
        if screen.pressed():
            return
        gear.wait(0.02)


# --- with a camera -------------------------------------------------------------------------------------------

@dataclass(frozen=True)
class Scanned:
    """What a scan found out, beside the set-up file's new numbers."""

    spots: int  # camera pixels that were read
    flat: float  # share of them that lie on one flat wall
    error: float  # projector pixels, root mean square
    throw: float  # distance over width, from the measured picture and the taped place of the lens
    mesh: sl.Mesh | None = None
    walls: int = 0

    def remarks(self, rated: float) -> list[str]:
        out = []
        if self.flat < 0.95:
            out.append(f"only {100 * self.flat:.0f} % of the light fell on one flat wall: something stands in front "
                       "of it, or the picture runs round a corner")
        if not 0.93 * rated < self.throw < 1.25 * rated:
            out.append(f"the taped place of the lens gives a throw of {self.throw:.2f}, the data sheet {rated:.2f}: "
                       "measure the lens again, because the dark patch depends on it")
        return out


def scan(rig: DemoRig, screen: Screen, gear: Gear, say: Say = print, mesh: bool = False, across: int = 320,
         settle: float = 0.25) -> Scanned:
    """Stripes on the wall, tags on the four marks, one camera anywhere in front of it.

    About ``across`` camera pixels are read in every row, however many it has.
    """
    p = rig.the_projector()
    camera = gear.camera(rig.room_camera)
    try:
        # Let the camera adjust itself to white light, then keep it there.
        screen.show(Raster(p.width, p.height, fill=(255, 255, 255)))
        gear.wait(1.5)
        if not camera.hold_exposure():
            say("This camera does not let a program hold its exposure. Leave the room as it is until the scan ends.")
        first = camera.read()[1]
        tags = gear.tags(first)
        missing = [CORNERS[k].lower() for k in range(4) if k not in tags]
        if missing:
            raise ValueError(f"no tag seen at the {', '.join(missing)} mark. More light, or the camera nearer. "
                             "Or use align, which needs no camera")
        patterns = sl.PatternSet(p.width, p.height)
        done = 0

        def progress(name: str) -> None:
            nonlocal done
            done += 1
            if done % 10 == 0:
                say(f"  {done} of {len(patterns)} pictures")

        class Screenful:
            width, height = p.width, p.height

            @staticmethod
            def show(picture: Raster) -> None:
                screen.show(picture)
                if screen.pressed() == "escape":
                    raise Stopped

        pictures = sl.capture(patterns, Screenful, camera, settle, 1, gear.wait, progress)
    finally:
        camera.close()
    stride = max(1, round(first.width / across))
    matches = sl.decode(patterns, pictures, stride)
    fit = sl.flat_wall(matches)
    seen = [_middle(tags[k]) for k in range(4)]
    rig.to_pixel = [list(row) for row in from_points(rig.spots, [sl.lit_at(matches, q) for q in seen])]
    beam = rig.beam()
    lens = rig.view(rig.room_camera).lens.scaled(first.width, first.height)  # not every camera gives what is asked
    view, _ = pose_on_wall(lens, rig.wall, list(zip(rig.spots, seen)))
    rig.room_camera = {**rig.room_camera, **camera_entry(view)}
    if not mesh:
        return Scanned(len(matches), fit.share, fit.error, beam.throw())
    room = sl.scan_room(matches, view, beam, stride)
    return Scanned(len(matches), fit.share, fit.error, beam.throw(), sl.mesh_of(room), len(room.planes))


def _middle(corners: Sequence[Point]) -> Point:
    """Where the diagonals cross."""
    a, b, c, d = corners
    h = from_points([(0.0, 0.0), (1.0, 0.0), (1.0, 1.0), (0.0, 1.0)], [a, b, c, d])
    got = apply(h, (0.5, 0.5))
    assert got is not None
    return got


def lag(rig: DemoRig, screen: Screen, gear: Gear, say: Say = print, seconds: float = 8.0) -> tuple[float, float]:
    """The projector flickers and the eye camera watches. Returns the whole delay and how well it fits.

    Only the sum of camera and projector counts for the prediction, so the rated lag of the projector is
    taken as it is, and all the rest is put down to the camera.
    """
    p = rig.the_projector()
    size = (320, 180)
    dark, bright = Raster(*size), Raster(*size, fill=(255, 255, 255))
    camera, *others = (c for c, _ in eye_cameras(rig, gear))
    for other in others:
        other.close()
    try:
        camera.hold_exposure(1 / 100)
        say("The eye camera must see the projected picture now. Turn it to the wall and back again afterwards.")
        screen.show(dark)
        gear.wait(1.0)
        plan, began = sl.flicker(seconds), gear.now()
        switches: list[float] = []
        seen: list[tuple[float, bytes]] = []
        while gear.now() - began < seconds:
            due = sum(t <= gear.now() - began for t in plan)
            if due > len(switches):  # one change at a time, at the moment it is really sent
                switches.append(gear.now())
                screen.show(bright if len(switches) % 2 else dark)
            got = camera.newest()
            if got and (not seen or got[0] > seen[-1][0]):
                seen.append((got[0], _spots(got[1])))
            if screen.pressed() == "escape":
                raise Stopped
            gear.wait(0.002)
    finally:
        camera.close()
    whole, fits = sl.measure_lag(switches, _flickering(seen))
    if fits < 0.7:
        raise ValueError(f"the flicker was seen too faintly to be measured (fit {fits:.2f} of 1). Darken the room, "
                         "and let the picture fill the camera's view")
    if getattr(camera, "exposed", False):  # it says when it looked, so all of this is the projector's
        rig.projector_lag = round(max(0.002, whole), 4)
        return whole, fits
    # The camera's picture reaches the program ``delay`` after the middle of its exposure.
    rig.projector_lag = round(p.lag, 4)
    rig.camera_delay = round(max(0.002, whole - p.lag), 4)
    return whole, fits


def _spots(picture: Raster, across: int = 24, down: int = 14) -> bytes:
    """The green of a few hundred pixels, evenly spread."""
    w, h = picture.width, picture.height
    return bytes(picture.data[3 * (int((j + 0.5) * h / down) * w + int((i + 0.5) * w / across)) + 1]
                 for j in range(down) for i in range(across))


def _flickering(seen: Sequence[tuple[float, bytes]]) -> list[tuple[float, float]]:
    """Mean brightness of the tenth of all spots that change the most: the wall may fill only a part of the view."""
    if not seen:
        return []
    count = len(seen)

    def change(k: int) -> float:
        values = [s[k] for _, s in seen]
        mean = sum(values) / count
        return sum((v - mean) ** 2 for v in values)

    best = sorted(range(len(seen[0][1])), key=change, reverse=True)[:max(1, len(seen[0][1]) // 10)]
    return [(t, sum(s[k] for k in best) / len(best)) for t, s in seen]


def stand(rig: DemoRig, spots: Sequence[Vec], screen: Screen | None, gear: Gear, say: Say = print,
          looks: int = 30, pause: float = 6.0) -> float:
    """Someone stands on each spot in turn and looks at the camera. Returns the largest error left, in metres.

    ``spots`` say where the middle between the eyes is, in the room's axes.
    """
    cameras = eye_cameras(rig, gear)
    finders = [gear.finder(rig.finder) for _ in cameras]
    pairs: list[list[tuple[Vec, Vec]]] = [[] for _ in cameras]
    try:
        for k, spot in enumerate(spots):
            say(f"Place {k + 1} of {len(spots)}: {spot[0]:.2f} m to the right of the lower left mark, {-spot[1]:.2f} m "
                f"out from the wall. Stand still and look at the camera. It starts in {pause:.0f} s.")
            if screen:
                sign = Raster(480, 270, fill=(60, 60, 60))
                write(sign, f"PLACE {k + 1}", 120, 90, 6, (255, 255, 255))
                write(sign, "LOOK AT THE CAMERA", 80, 160, 3, (255, 255, 255))
                screen.show(sign)
            gear.wait(pause)
            seen: list[list[Vec]] = [[] for _ in cameras]
            for _ in range(4 * looks):
                for (camera, guess), finder, places in zip(cameras, finders, seen):
                    picture = camera.read()[1]
                    faces = finder(picture)
                    if len(faces) == 1:
                        lens = guess.lens.scaled(picture.width, picture.height)
                        pose = solve_head(lens, faces[0], 1e-3 * rig.pupils)
                        if pose is not None and pose.error < 5.0:
                            places.append(scale(add(pose.place(HEAD["right eye"]), pose.place(HEAD["left eye"])), 0.5))
                if all(len(places) >= looks for places in seen):
                    break
            for j, places in enumerate(seen):
                if len(places) < looks:
                    which = f" by camera {j + 1}" if len(cameras) > 1 else ""
                    raise ValueError(f"at place {k + 1} no single face was seen{which} for long enough. More light on "
                                     "the face?")
                pairs[j].append((sorted(places, key=norm)[len(places) // 2], spot))
    finally:
        for camera, _ in cameras:
            camera.close()
        for finder in finders:
            if hasattr(finder, "close"):
                finder.close()
    found = [camera_from_spots(guess, mine) for (_, guess), mine in zip(cameras, pairs)]
    sizes = [size for _, size, _ in found]
    if max(sizes) > 1.05 * min(sizes):
        raise ValueError(f"the two cameras' distances differ by {100 * (max(sizes) / min(sizes) - 1):.0f} %. Are their "
                         "places right, and their angles of view?")
    pupils = rig.pupils * sum(sizes) / len(sizes)
    if not 50.0 <= pupils <= 75.0:
        raise ValueError(f"these places would need pupils {pupils:.0f} mm apart (usual is {1e3 * SPAN:.0f}). Is the "
                         "camera's place right, and its angle of view?")
    # A camera that knows its own lens keeps that to itself, so only its place is written down.
    rig.eye_camera = {**rig.eye_camera, **camera_entry(found[0][0])}
    if len(found) > 1:
        rig.eye_camera["second"] = {**rig.eye_camera["second"], **camera_entry(found[1][0])}
    rig.pupils = round(pupils, 1)
    return max(worst for _, _, worst in found)


def save_mesh(mesh: sl.Mesh, path: Path, tidy: bool = False) -> sl.Mesh:
    if tidy:
        from mapping.adapters.open3d import tidy as tidied

        mesh = tidied(mesh)
    (sl.write_ply if path.suffix.lower() == ".ply" else sl.write_obj)(mesh, path)
    return mesh


def facing_note(angle: float) -> str | None:
    """A face turned far from the eye camera is found less often."""
    if angle > math.radians(40.0):
        return (f"the eye camera sees a viewer's face from {math.degrees(angle):.0f} degrees to the side. Put it "
                "nearer to the middle of the picture")
    return None
