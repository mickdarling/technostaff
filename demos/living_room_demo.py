"""A wall in your living room turns into a window, for whoever stands in front of it.

    python -m demos.living_room_demo simulate             no hardware: a made-up room, pictures into a folder

    python -m demos.living_room_demo doctor               what is there and what is missing
    python -m demos.living_room_demo models               fetch the face finder, once (0.2 MB)
    python -m demos.living_room_demo new --tier small     write room.json with starting values
    python -m demos.living_room_demo align                steer a cross onto four marks with the arrow keys
    python -m demos.living_room_demo tags                 or print four tags ...
    python -m demos.living_room_demo scan                 ... and let a camera do it
    python -m demos.living_room_demo check                a grid to hold a tape measure against
    python -m demos.living_room_demo lag                  measure the delay of camera and projector
    python -m demos.living_room_demo stand                measure which way the eye camera faces
    python -m demos.living_room_demo run                  the demo

    python -m demos.living_room_demo foveate              pictures for two projectors, one with a steered mirror
    python -m demos.living_room_demo foveate --calibrate  how a camera measures the two into one picture
    python -m demos.living_room_demo mirror run           the real thing: see docs/TWO_PROJECTORS.md

While it runs: Escape ends it. ``s`` draws only what you look at in full, ``g`` changes how that is steered
(gaze, detail, hybrid), ``c`` shows a cross to look at, which takes out the gaze's steady error. Space holds
the picture still while you move, to see what the tracking is for.

docs/WEEKEND_DEMO_QUICKSTART.md has the whole afternoon on one page.
"""

from __future__ import annotations

import argparse
import importlib.util
import math
import platform
import random
import shutil
import sys
import time
from collections.abc import Sequence
from dataclasses import replace
from pathlib import Path
from typing import Any

from mapping.adapters import graphics_card, models
from mapping.adapters.displays import projector_among
from mapping.adapters.dynamixel import Live
from mapping.adapters.mediapipe_faces import isolation
from mapping.blackout import Ball
from mapping.foveated_renderer import MODES, FoveatedRenderer, Look, Steering, jump_seconds
from mapping.homography import apply, invert, multiply
from mapping.lens import Beam, Lens, View
from mapping.projector_output import OscFeed, PngFolder, Show, Shown, Sink, Stats, run
from mapping.raster import BACKENDS, CARD, Raster, Texture, number, paint
from mapping.scene import Detail, Panel, hall, write
from mapping.webcam_eye_tracker import TRACKERS, EyeTrackerBackend, SyntheticTracker
from runtime.demo_rig import DRAW_WITH, PROJECTORS, TIERS, DemoRig, face_angle, placed
from runtime.pair_rig import Second
from sim import foveated_projection as study
from sim.parallax import FRONT, Wall
from sim.vec import Vec, add, angle_between, dist, scale, sub, unit

from . import mirror, steps
from .gear import Gear, MadeUpGear, guard_for, middle_between, passer, stroll, tracker_for
from .mirror import Beside
from .shade import arrives, standing, taken

SAID = {"nobody": "nobody seen", "one viewer": "one viewer: the whole wall is drawn for them",
        "together": "two viewers look at one place: the picture is drawn for the middle between them",
        "apart": "two viewers: each has the side of the wall that they look at"}
SIMULATED = "SIMULATED: made-up room, made-up viewer. This says nothing about your projector."


# --- the show, with somebody at the keys ----------------------------------------------------------------------

class Director:
    """Answers the keys while the show runs."""

    CROSS = 1.8  # s the cross is shown
    SETTLE = 0.7  # s until the eyes surely rest on it

    def __init__(self, show: Show, rig: DemoRig, keys: Any = None, say: steps.Say = print):
        self.show, self.rig, self.keys, self.say = show, rig, keys, say
        self.cross_since: float | None = None
        self.looks: list[Look] = []
        self.told = -math.inf
        self.sharing = "nobody" if show.divide else ""
        self.glass: Live | None = None  # the mirror of a second projector
        self.trouble = ""
        self.frames = 0
        wall, size = rig.wall, 0.09 * rig.picture[1]
        picture = Raster(9, 9, fill=(0, 0, 0))
        picture.fill(4, 0, 1, 9, (255, 255, 255))
        picture.fill(0, 4, 9, 1, (255, 255, 255))
        corner = wall.point(0.5 * (wall.width - size), 0.5 * (wall.height - size))
        self.cross = [Panel("cross", Wall(corner, wall.right, wall.up, size, size), Texture(picture))]

    def each(self, now: float, shown: Shown) -> bool:
        """Called after every frame. True ends the show."""
        self.frames += 1
        key = self.keys.pressed() if self.keys else ""
        if key == "escape":
            return True
        self.press(key, now, shown)
        self._watch_cross(now, shown)
        if shown.sharing != self.sharing:
            self.sharing = shown.sharing
            self.say(f"  {SAID[self.sharing]}")
        if self.glass and self.glass.trouble != self.trouble:
            self.trouble = self.glass.trouble
            self.say(f"  the mirror: {self.trouble}. Its picture is dark until this is put right")
        if now - self.told >= 5.0:
            if self.frames > 1:
                who = (f"viewer {dist(shown.eye, self.rig.wall.point(0.5 * self.rig.picture[0], 0.0)):.1f} m away"
                       if shown.viewers else "nobody seen")
                self.say(f"  {who}, {self.frames / (now - self.told):.0f} pictures/s, {100 * shown.dark:.0f} % dark "
                         "for eyes")
            self.told, self.frames = now, 0
        return False

    def press(self, key: str, now: float, shown: Shown) -> None:
        show = self.show
        if show.divide and key and key in "sgc":
            self.say("  a sharp patch does not go together with a divided wall")
        elif key == "s":
            show.steering = None if show.steering else Steering(self.rig.steer)
            plain = "  the second projector rests" if self.glass else "  everything sharp"
            self.say("  sharp only where you look" if show.steering else plain)
        elif key == "g":
            self.rig.steer = MODES[(MODES.index(self.rig.steer) + 1) % len(MODES)]
            if show.steering:
                show.steering = Steering(self.rig.steer)
            self.say(f"  steered by {self.rig.steer}")
        elif key == " ":
            show.fixed = None if show.fixed else shown.eye
            self.say("  held still" if show.fixed else "  follows you again")
        elif key == "c" and self.cross_since is None:
            if show.steering is None:
                show.steering = Steering(self.rig.steer)
            self.cross_since, self.looks = now, []
            show.renderer.scene.solids.append(self.cross)
            self.say("  look at the cross")

    def _watch_cross(self, now: float, shown: Shown) -> None:
        if self.cross_since is None or self.show.steering is None:
            return
        look = shown.viewers[0].look if shown.viewers else None
        if look and look.time > self.cross_since + self.SETTLE and (not self.looks or look.time > self.looks[-1].time):
            self.looks.append(look)
        if now - self.cross_since < self.CROSS:
            return
        self.show.renderer.scene.solids.remove(self.cross)
        self.cross_since = None
        if len(self.looks) < 5:
            self.say("  your eyes were not seen for long enough. Press c to try again")
            return
        self.show.steering.trim(self.looks, self.cross[0].middle)
        self.say(f"  corrected from {len(self.looks)} looks")


def on_air(rig: DemoRig, gear: Gear, args: argparse.Namespace, say: steps.Say = print,
           second: Second | None = None) -> Stats:
    """The demo itself: tracker, show, window, and whatever else wants the pictures.

    With ``second``, the second projector and its mirror too.
    """
    for line in rig.cautions():
        say(f"note: {line}.")
    trackers: list[EyeTrackerBackend] = []
    sinks: list[Sink] = []
    others: list[Sink] = []
    screen = None
    feed = None
    glass: Live | None = None
    painter = gear.painter(rig)
    try:
        trackers.append(tracker_for(rig, gear))
        trackers += guard_for(rig, gear)
        show: Show
        if second is None:
            show = rig.show(trackers[0], painter, trackers[1:])
        else:
            servos = gear.servos(second)
            try:
                servos.start(watchdog=0.5)
            except BaseException:
                servos.close()
                raise
            glass = gear.live(servos)
            show = second.show(rig, trackers[0], glass, trackers[1:], painter)
        if not args.no_window:
            if second is not None:
                others.append(Beside(gear.second_screen(rig, second)))
            screen = gear.screen(rig)
            sinks.append(screen)
        beam = show.renderer.beam
        if args.film:
            sinks.append(gear.film(Path(args.film), beam.width, beam.height, args.rate))
        if args.png:
            sinks.append(PngFolder(args.png, args.every))
        if args.osc:
            host, _, port = args.osc.rpartition(":")
            feed = OscFeed(show.renderer, host or "127.0.0.1", int(port))
        director = Director(show, rig, screen, say)
        director.glass = glass

        def each(now: float, shown: Shown) -> bool:
            if feed:
                feed.send(shown)
            return director.each(now, shown)

        lag = rig.projector_lag if rig.projector_lag is not None else rig.the_projector().lag
        if second is not None:
            lag = max(lag, second.the_projector().lag)
        stats = run(show, sinks, args.seconds, args.rate, lag, each, gear.now, gear.wait, others)
    finally:
        for tracker in trackers:
            tracker.close()
        for sink in [*sinks, *others]:
            sink.close()
        if feed:
            feed.close()
        if glass:  # last, when nothing shines on the mirror any more
            glass.close()
    say(f"{stats.frames} pictures in {stats.seconds:.0f} s, {stats.rate:.0f} a second. Drawing took "
        f"{1e3 * stats.drawing:.0f} ms, at worst {1e3 * stats.slowest:.0f}. {beam.width} x {beam.height} on the "
        f"{WHO[painter]}.")
    if stats.slowest > 1.0 / 30.0:
        say(f"That is slow. Draw less: set draw_width below {beam.width} in the set-up file."
            + ("" if painter else " Or let the graphics card draw: see doctor."))
    return stats


WHO = {CARD: "graphics card", None: "processor"}


def drawing_time(rig: DemoRig, painter: str | None, pictures: int = 15) -> tuple[Beam, float]:
    """Seconds that one picture with a sharp patch usually takes, and what it was drawn for."""
    renderer, eye, took = rig.renderer(painter), placed(rig.sofa), []
    toward = unit(sub(renderer.scene.details()[0].at, eye))
    for k in range(pictures):
        began = time.perf_counter()
        renderer.picture(add(eye, (0.01 * k, 0.0, 0.0)), toward, math.radians(5.0), math.radians(4.0))
        took.append(time.perf_counter() - began)
    return renderer.beam, sorted(took)[pictures // 2]


# --- without any hardware ----------------------------------------------------------------------------------

def as_seen(beam: Beam, wall: Wall, picture: Raster, eye: Vec, width: int = 480, field: float = 62.0,
            body: Sequence[Ball] = ()) -> Raster:
    """What a camera at the viewer's eye would photograph: the projected picture on the wall, seen from there.

    ``body`` is somebody in the room, mostly the viewer. What falls on them does not get to the wall.
    """
    if body:
        picture = arrives(beam, picture, body)
    height = round(width * 9 / 16)
    view = View.toward(Lens.from_field(width, height, math.radians(field)), eye,
                       wall.point(0.5 * wall.width, 0.5 * wall.height))
    out = Raster(width, height, fill=(26, 24, 22))
    paint(out, picture, multiply(beam.wall_to_pixel(wall), invert(Beam.from_view(view).wall_to_pixel(wall))))
    return out


def paste(target: Raster, source: Raster, x: int, y: int) -> None:
    for j in range(min(source.height, target.height - y)):
        at, start = 3 * ((y + j) * target.width + x), 3 * j * source.width
        target.data[at:at + 3 * source.width] = source.data[start:start + 3 * source.width]


def shrunk(picture: Raster, width: int) -> Raster:
    """A small copy of a picture."""
    out = Raster(width, round(width * picture.height / picture.width))
    k = picture.width / width
    paint(out, Texture(picture), ((k, 0.0, 0.0), (0.0, picture.height / out.height, 0.0), (0.0, 0.0, 1.0)))
    return out


def simulate(rig: DemoRig, folder: Path, seconds: float = 8.0, width: int = 640, film: bool = False,
             gear: Gear | None = None, say: steps.Say = print) -> dict[str, float]:
    """The whole afternoon in a room that does not exist: scan it, then walk about in front of it."""
    say(SIMULATED)
    folder.mkdir(parents=True, exist_ok=True)
    p = rig.the_projector()
    small = replace(rig, custom={**_fields(p), "width": 320, "height": round(320 * p.height / p.width)})
    room = MadeUpGear(small)
    got = steps.scan(small, room.screen(small), room, lambda s: None)
    true = room.beam.wall_to_pixel(rig.wall)
    miss = 0.0
    for u in (0.1, 0.5, 0.9):
        for v in (0.1, 0.5, 0.9):
            spot = (u * rig.picture[0], v * rig.picture[1])
            lit = apply(small.beam().wall_to_pixel(rig.wall), spot)
            back = apply(invert(true), lit) if lit else None
            miss = max(miss, math.dist(back, spot) if back else math.inf)
    say(f"Scan: {got.spots} spots read; the picture lands within {1e3 * miss:.1f} mm of where it should.")

    path = stroll(rig)
    seen_from = placed(rig.eye_camera["at"])
    gaze = (math.radians(1.5), math.radians(4.0), 0.0)
    tracker = SyntheticTracker(path, rig.traits(), seen_from, seed=1, gaze=gaze)
    show = replace(rig, draw_width=width).show(tracker)
    lead = show.lead + 0.5 * show.hold
    time = [0.0]
    eyes: list[float] = []
    still: list[float] = []
    dark: list[float] = []
    shots: list[tuple[float, Raster, Vec]] = []
    want = [seconds * (0.25 + 0.75 * k / 3.0) - 0.05 for k in range(4)]
    home = placed(rig.sofa)

    def each(now: float, shown: Shown) -> bool:
        right, left, _ = path(now + lead)
        there = middle_between(right, left)
        if now > 1.0:
            eyes.append(dist(shown.eye, there))
            still.append(dist(home, there))
            dark.append(shown.dark)
        if len(shots) < 4 and now >= want[len(shots)]:
            shots.append((now, shown.picture.copy(), there))
        return False

    def wait(s: float) -> None:
        time[0] += s

    sinks: list[Sink] = []
    beam = show.renderer.beam
    if film:
        sinks.append((gear or Gear()).film(folder / "projected.mp4", beam.width, beam.height, 30.0))
    try:
        run(show, sinks, seconds, 30.0, None, each, lambda: time[0], wait)
    finally:
        for sink in sinks:
            sink.close()
    # Above, what the projector sends. Below, what the viewer sees from where they stand just then.
    page, floor = path(0.0)[2], -TIERS[rig.tier].mark
    sheet([[(f"sent at {now:.1f} s", picture),
            (f"seen from {_where(rig, eye)}", as_seen(beam, rig.wall, picture, eye,
                                                      body=standing(eye, sub(page, eye), floor)))]
           for now, picture, eye in shots], folder / "walk.png")
    # And somebody steps in front of the projector and looks back at it, seen by the camera that stands beside it.
    step_in = passer(rig)
    guard = SyntheticTracker(step_in, TRACKERS["webcam"], placed(rig.room_camera["at"]), seed=2)
    late = replace(rig, draw_width=width).show(SyntheticTracker(path, rig.traits(), seen_from, seed=3), guards=[guard])
    shown = [late.frame(k / 4) for k in range(9)][-1]
    shown.picture.save(folder / "in_the_beam.png")
    # And somebody stands there and looks at the wall. They see their own shadow.
    eye = (0.5 * rig.picture[0] + 0.25, -rig.lens[1] / 3.0, floor + 1.50)
    body = standing(eye, sub(page, eye), floor)
    near = replace(rig, draw_width=width).show(SyntheticTracker(
        lambda t: (add(eye, (0.0315, 0.0, 0.0)), add(eye, (-0.0315, 0.0, 0.0)), page), rig.traits(), seen_from, seed=4))
    sent = [near.frame(k / 4) for k in range(5)][-1].picture
    sheet([[("sent, dark round the head", sent)],
           *([(words, as_seen(beam, rig.wall, picture, eye, field=100.0, body=body))] for words, picture in (
               ("seen from there", sent), ("the shadow alone", near.renderer.picture(eye))))],
          folder / "own_shadow.png")
    eyes.sort()
    out = {"scan_mm": 1e3 * miss, "eye_cm": 1e2 * eyes[len(eyes) // 2], "eye_cm_95": 1e2 * eyes[int(0.95 * len(eyes))],
           "untracked_cm": 1e2 * sorted(still)[len(still) // 2], "dark": max(dark),
           "dark_in_beam": shown.dark, "shade": taken(beam, body)}
    say(f"Tracking ({rig.traits().name}): the picture was drawn {out['eye_cm']:.1f} cm from where the eyes were, "
        f"{out['eye_cm_95']:.1f} cm at worst. Without tracking it would have been {out['untracked_cm']:.0f} cm.")
    say(f"Dark for eyes: {100 * out['dark']:.0f} % of the picture while the viewer stays behind the projector, "
        f"{100 * out['dark_in_beam']:.0f} % when somebody steps in front of it and looks back.")
    say(f"Shadow: somebody who stands in the light takes {100 * out['shade']:.0f} % of the picture away, and sees "
        "their own shadow.")
    say(f"Pictures: {folder / 'walk.png'}, {folder / 'in_the_beam.png'}, {folder / 'own_shadow.png'}"
        + (f" and {folder / 'projected.mp4'}" if film else ""))
    return out


def _fields(p: Any) -> dict[str, Any]:
    return {k: getattr(p, k) for k in p.__dataclass_fields__}


def sheet(columns: Sequence[Sequence[tuple[str, Raster]]], path: Path, w: int = 480) -> None:
    """Small pictures with their titles, on one page."""
    gap = 12
    small = [[(title, p if p.width == w else shrunk(p, w)) for title, p in column] for column in columns]
    high = max(sum(p.height + 40 for _, p in column) for column in small)
    page = Raster(len(small) * (w + gap) + gap, high + gap, fill=(245, 245, 242))
    for k, column in enumerate(small):
        x, y = gap + k * (w + gap), gap
        for title, picture in column:
            write(page, title, x, y, 2, (40, 40, 40))
            paste(page, picture, x, y + 24)
            y += picture.height + 40
    page.save(path)


def _where(rig: DemoRig, eye: Vec) -> str:
    side = eye[0] - 0.5 * rig.picture[0]
    return "the middle" if abs(side) < 0.05 else f"{abs(side):.1f} m {'right' if side > 0 else 'left'}"


# --- two projectors and a mirror -----------------------------------------------------------------------------

def foveate(folder: Path, mode: str = "hybrid", tracker: str = "webcam 60", seconds: float = 4.0,
            width: int = 960, every: int = 15, seed: int = 3, say: steps.Say = print) -> dict[str, float]:
    """Both pictures and the mirror's angles for the rig of docs/FOVEATED_PROJECTION.md, section 9.

    Somebody who does not exist looks at one thing after another. Their gaze is seen as badly as the tracker
    sees it from 1 m, and the sharp picture follows.
    """
    say(SIMULATED)
    folder.mkdir(parents=True, exist_ok=True)
    rig, traits = study.tripod_rig(), TRACKERS[tracker]
    size = (width, round(width * 9 / 16))
    scene = hall()
    r = FoveatedRenderer(rig, scene, core=math.radians(5.0), late=traits.late + 0.025, wide_size=size,
                         narrow_size=size)
    eye = study.VIEWER
    looks, names = look_about(scene.details(), eye, seconds + 1.0, random.Random(seed))

    def path(t: float) -> tuple[Vec, Vec, Vec]:
        toward, _, _ = study.gaze_at(looks, t)
        return (eye[0] + 0.0315, eye[1], eye[2]), (eye[0] - 0.0315, eye[1], eye[2]), add(eye, scale(toward, 3.0))

    gaze = (math.radians(1.3), math.radians(4.0), 0.0)
    watcher = SyntheticTracker(path, traits, (eye[0], eye[1] + 1.0, 1.0), seed, gaze)
    steering = Steering(mode)
    rows, hits, frames = ["seconds,yaw_deg,pitch_deg,patch,looked_at,off_deg"], 0, round(30 * seconds)
    columns: list[list[tuple[str, Raster]]] = []
    for k in range(frames):
        now = k / 30.0
        for s in watcher.poll(now):
            if s.gaze:
                steering.see(Look(s.time, s.middle, s.gaze.direction, s.gaze.noise, s.gaze.bias, s.gaze.wander))
        aim = steering.aim(now - traits.late, scene.details(), eye)
        frame = r.frame(now, eye, aim, blank=k % every != 0)
        toward, _, which = study.gaze_at(looks, now)
        off = angle_between(toward, frame.patch.toward)
        hits += frame.patch.strength > 0.5 and off < frame.patch.core
        rows.append(f"{now:.3f},{math.degrees(frame.glass[0]):.2f},{math.degrees(frame.glass[1]):.2f},"
                    f"{aim.why if aim else ''},{names[which]},"
                    f"{math.degrees(off):.1f}")
        if k % every == 0:
            together = _on_wall(r, frame)
            for name, picture in (("wide", frame.wide), ("narrow", frame.narrow), ("wall", together)):
                picture.save(folder / f"{name}_{k:04d}.png")
            columns.append([(f"wide, {now:.1f} s", frame.wide), (f"narrow, on {aim.why if aim else 'nothing'}",
                                                                 frame.narrow), ("together on the wall", together)])
    sheet(columns[:4], folder / "sheet.png")
    (folder / "mirror.csv").write_text("\n".join(rows) + "\n")
    share = hits / frames
    say(f"Steered by {mode} with a {traits.name}: sharp where the eyes were {100 * share:.0f} % of the time.")
    say(f"Pictures for both projectors, the wall they make together, and mirror.csv: {folder}")
    return {"on_target": share, "frames": frames}


def look_about(details: Sequence[Detail], eye: Vec, seconds: float, rng: random.Random
               ) -> tuple[list[study.Glance], list[str]]:
    """Someone looks at one listed thing after another, half a second or so each. Eyes jump as fast as they do."""
    looks: list[study.Glance] = []
    names: list[str] = []
    now = 0.0
    while now < seconds:
        d = rng.choice([d for d in details if not names or d.name != names[-1]])
        toward = unit(sub(d.at, eye))
        if looks:
            now += jump_seconds(angle_between(looks[-1].toward, toward))
        stay = min(1.5, max(0.2, rng.lognormvariate(math.log(0.5), 0.45)))
        looks.append(study.Glance(now, now + stay, toward))
        names.append(d.name)
        now += stay
    return looks, names


def _on_wall(r: FoveatedRenderer, frame: Any, width: int = 320) -> Raster:
    height = round(width * FRONT.height / FRONT.width)
    spots = [((i + 0.5) / width * FRONT.width, (height - j - 0.5) / height * FRONT.height)
             for j in range(height) for i in range(width)]
    return Raster(width, height, bytearray(round(number(min(1.0, c))) for lit in r.wall_light(frame, spots)
                                           for c in lit))


# --- is everything there? ---------------------------------------------------------------------------------------

def doctor(rig_file: Path, gear: Gear, say: steps.Say = print, display: int | None = None) -> int:
    """0 if ``run`` can work."""
    bad = 0

    def line(fine: bool | None, text: str) -> None:
        nonlocal bad
        bad += fine is False
        say(f"  {'ok     ' if fine else 'MISSING' if fine is False else '-      '} {text}")

    say(f"Python {platform.python_version()} on {platform.system()} {platform.machine()}")
    there = "cv2" in BACKENDS
    line(there, "OpenCV" if there else "OpenCV: python -m pip install -r mapping/requirements-live.txt")
    rig = None
    if rig_file.exists():
        try:
            rig = DemoRig.load(rig_file)
            line(True, f"{rig_file}: {rig.tier}, {rig.the_projector().name}, {rig.tracker}")
            if display is not None:
                rig.display = display
        except ValueError as e:
            line(False, str(e))
    else:
        line(False, f"{rig_file}: python -m demos.living_room_demo new")
    needed = {"yunet"} | ({"mediapipe"} if rig and rig.finder == "mediapipe" else set())
    for name in models.MODELS:
        try:
            models.path(name)
            line(True, f"face finder {name}")
        except (FileNotFoundError, ValueError) as e:
            line(False if name in needed else None, f"face finder {name}: {e}" + (
                "" if name in needed else " (only for gaze close to the camera)"))
    if rig and rig.finder == "mediapipe":
        line(importlib.util.find_spec("mediapipe") is not None, "MediaPipe (mapping/requirements-faces.txt)")
        line(isolation() is not None, "a way to cut MediaPipe off from the network")
    if rig and "stereo camera" in (rig.tracker, rig.guard):
        line(importlib.util.find_spec("pyrealsense2") is not None, "the stereo camera's library "
             "(mapping/requirements-stereo.txt; there is none for the Mac)")
    why = graphics_card.missing()
    line(None if why else True, f"graphics card: {why or graphics_card.card().name}")
    if rig and there:
        for painter in (CARD, None):
            if painter is None or not why:
                beam, took = drawing_time(rig, painter)
                line(None, f"the {WHO[painter]} draws {beam.width} x {beam.height} with a sharp patch in "
                           f"{1e3 * took:.0f} ms. A picture is due every 17")
        if not why and rig.draw_width and rig.draw_width < rig.the_projector().width:
            line(None, f"the set-up file holds the drawing to {rig.draw_width} pixels across. The card can do more: "
                       '"draw_width": null')
    line(True if shutil.which("ffmpeg") else None, "ffmpeg, only for --film")
    found = gear.displays()
    for d in found:
        line(None, f"display {d.number}: {d.width} x {d.height}{' (the main one)' if not d.number else ''}")
    try:
        pixels = (rig.the_projector().width, rig.the_projector().height) if rig else None
        d = projector_among(found, rig.display if rig else None, pixels)
        line(True, f"projector: display {d.number}, {d.width} x {d.height}")
        if pixels and (d.width, d.height) != pixels:
            line(None, f"the projector has {pixels[0]} x {pixels[1]} pixels, so this may be another screen. If it "
                       "is the projector, set it to that size, or the stripes of a scan will blur")
    except ValueError as e:
        line(False, f"projector: {e}")
    if rig:
        for text in rig.refusals():
            line(False, f"the light stays off: {text}")
        for text in rig.cautions():
            line(None, text)
        note = steps.facing_note(face_angle(rig))
        if note:
            line(None, note)
    say("Ready." if not bad else f"{bad} thing{'s' if bad > 1 else ''} missing.")
    return int(bad > 0)


# --- the command line --------------------------------------------------------------------------------------------

def parser() -> argparse.ArgumentParser:
    top = argparse.ArgumentParser(prog="python -m demos.living_room_demo", description=__doc__,
                                  formatter_class=argparse.RawDescriptionHelpFormatter)
    top.add_argument("--rig", type=Path, default=Path("room.json"), help="the set-up file (room.json)")
    top.add_argument("--display", type=int, help="which display is the projector, if there are several (see doctor)")
    sub_ = top.add_subparsers(dest="command", required=True, metavar="command")

    def add_command(name: str, text: str) -> argparse.ArgumentParser:
        return sub_.add_parser(name, help=text, description=text)

    c = add_command("simulate", "everything in a made-up room, no hardware")
    c.add_argument("--tier", choices=TIERS, default="small")
    c.add_argument("--tracker", choices=TRACKERS)
    c.add_argument("--out", type=Path, default=Path("out/demo"))
    c.add_argument("--seconds", type=float, default=8.0)
    c.add_argument("--width", type=int, default=640, help="pixels across")
    c.add_argument("--film", action="store_true", help="write a film too (needs ffmpeg)")
    c.add_argument("--split", action="store_true", help="two viewers on the sofa, who share the wall")

    add_command("doctor", "what is there and what is missing")
    c = add_command("models", "fetch the face finder, once")
    c.add_argument("--gaze", action="store_true", help="MediaPipe's model too (3.8 MB), for gaze close to the camera")
    c = add_command("new", "write a set-up file with starting values")
    c.add_argument("--tier", choices=TIERS, default="small")
    c.add_argument("--width", type=float, help="m between the lower marks")
    c.add_argument("--projector", choices=PROJECTORS)
    c = add_command("tags", "four tags to print, one for each mark")
    c.add_argument("--out", type=Path, default=Path("out/tags"))
    add_command("align", "steer a cross onto the four marks with the arrow keys")
    c = add_command("scan", "find the marks and the wall with a camera and stripes")
    c.add_argument("--mesh", type=Path, help="write the room too, as .obj or .ply")
    c.add_argument("--tidy", action="store_true", help="clean the mesh with Open3D")
    c.add_argument("--settle", type=float, default=0.25, help="s between showing and photographing")
    add_command("check", "a grid with a line every 10 cm")
    add_command("lag", "how late camera and projector are together")
    c = add_command("stand", "which way the eye camera faces")
    c.add_argument("--at", action="append", metavar="RIGHT,OUT,UP",
                   help="m from the lower left mark to between your eyes; give it twice or more")
    c = add_command("run", "the demo")
    _running(c)
    c.add_argument("--sharp-patch", action="store_true", help="draw only what is looked at in full")
    several = c.add_mutually_exclusive_group()
    several.add_argument("--everybody", action="store_true", help="draw for the fairest place between all viewers")
    several.add_argument("--split", action="store_true", help="two viewers get a side of the wall each")
    m = add_command("mirror", "a second projector and its steered mirror (docs/TWO_PROJECTORS.md)")
    m.add_argument("do", choices=mirror.DO)
    m.add_argument("values", type=float, nargs="*", help="id: the servo's new number. turn: degrees sideways and up")
    _running(m)
    c = add_command("foveate", "simulated pictures for two projectors and a steered mirror")
    c.add_argument("--steer", choices=MODES, default="hybrid")
    c.add_argument("--tracker", choices=TRACKERS, default="webcam 60")
    c.add_argument("--seconds", type=float, default=4.0)
    c.add_argument("--out", type=Path, default=Path("out/foveate"))
    c.add_argument("--calibrate", action="store_true", help="first measure where the second projector and its mirror "
                   "stand, with a made-up camera (about a minute, needs numpy)")
    return top


def _running(c: argparse.ArgumentParser) -> None:
    """What ``run`` and ``mirror run`` have in common."""
    c.add_argument("--tracker", choices=TRACKERS, help="instead of the one in the set-up file")
    c.add_argument("--steer", choices=MODES)
    c.add_argument("--seconds", type=float)
    c.add_argument("--rate", type=float, default=60.0, help="pictures per second at most")
    c.add_argument("--film", help="write what is projected to this file (needs ffmpeg)")
    c.add_argument("--png", help="write pictures into this folder")
    c.add_argument("--every", type=int, default=30, help="with --png: every so many pictures")
    c.add_argument("--osc", metavar="HOST:PORT", help="send eye, camera matrices and dark patches to another program")
    c.add_argument("--no-window", action="store_true", help="open no window: only film, pictures or OSC")
    c.add_argument("--draw", choices=DRAW_WITH, help="who draws the pictures, instead of what the set-up file says")


def places(texts: Sequence[str] | None, rig: DemoRig) -> list[Vec]:
    """The spots to stand on, as given or two good ones."""
    if not texts:
        right, out, up = rig.sofa
        return [placed((right - 0.5, out, up)), placed((right + 0.5, out + 0.4, up))]
    got = []
    for text in texts:
        try:
            right, out, up = (float(v) for v in text.split(","))
        except ValueError:
            raise ValueError(f"--at {text}: three numbers with commas are needed, such as 0.6,2.6,1.55") from None
        got.append(placed((right, out, up)))
    return got


def main(argv: Sequence[str] | None = None, gear: Gear | None = None, say: steps.Say = print) -> int:
    args = parser().parse_args(argv)
    gear = gear or Gear()
    try:
        return _do(args, gear, say)
    except steps.Stopped:
        say("Stopped. Nothing was changed.")
        return 1
    except (ValueError, RuntimeError, PermissionError, FileNotFoundError) as e:
        say(f"{type(e).__name__ if not str(e) else 'Not possible'}: {e}")
        return 2
    except KeyboardInterrupt:
        return 130


def _do(args: argparse.Namespace, gear: Gear, say: steps.Say) -> int:
    command, file = args.command, args.rig
    if command == "simulate":
        rig = DemoRig.for_tier(args.tier)
        rig.tracker = args.tracker or rig.tracker
        if args.split:
            from . import two_viewers

            two_viewers.simulate(rig, args.out, args.seconds, args.width, say=say)
            return 0
        simulate(rig, args.out, args.seconds, args.width, args.film, gear, say)
        return 0
    if command == "foveate":
        if args.calibrate:
            from .second_projector import second_projector

            second_projector(args.out, say=say)
            return 0
        foveate(args.out, args.steer, args.tracker, args.seconds, say=say)
        return 0
    if command == "doctor":
        return doctor(file, gear, say, args.display)
    if command == "models":
        for name in ("yunet", "mediapipe") if args.gaze else ("yunet",):
            say(f"{name}: {models.fetch(name)}")
        return 0
    if command == "tags":
        from mapping.adapters.opencv import tag_squares

        args.out.mkdir(parents=True, exist_ok=True)
        for k in range(4):
            (args.out / f"tag_{k}.svg").write_text(steps.tag_sheet(k, tag_squares(k)))
        say(f"Four pages in {args.out}. Print them at 100 %, not \"fit to page\".")
        return 0
    if command == "new":
        if file.exists():
            raise ValueError(f"{file} is there already. Rename it first, or choose another with --rig")
        rig = DemoRig.for_tier(args.tier, args.width)
        if args.projector:
            rig.projector = args.projector
        rig.save(file)
        say(f"{file} written. Mark the picture's corners on the wall: {rig.picture[0]:.2f} m apart across, "
            f"{rig.picture[1]:.2f} m up, the lower two {TIERS[rig.tier].mark:.2f} m above the floor. Put the "
            f"projector's lens {rig.lens[1]:.2f} m from the wall and the sofa behind it.")
        say("Then measure where the lens, the eye camera and the sofa really are and correct them in the file.")
        return 0

    rig = DemoRig.load(file)
    if args.display is not None:
        rig.display = args.display
    if command == "mirror" and args.do != "run":
        if mirror.setup(args.do, args.values, rig, gear, say):
            rig.save(file)
            say(f"{file} updated.")
        return 0
    if command in ("run", "mirror"):
        rig.tracker = args.tracker or rig.tracker
        rig.steer = args.steer or rig.steer
        rig.draw_with = args.draw or rig.draw_with
    if command == "mirror":
        second = Second.of(rig)
        if second.found is None:
            raise ValueError("the second projector has not been measured in yet: mirror measure")
        rig.everybody = rig.split = rig.sharp = False
        on_air(rig, gear, args, say, second)
        return 0
    if command == "run":
        rig.sharp = rig.sharp or args.sharp_patch
        rig.everybody = args.everybody or (rig.everybody and not args.split)
        rig.split = args.split or (rig.split and not args.everybody)
        if rig.split and args.osc:
            raise ValueError("--osc sends the place of one eye, so it does not go together with a divided wall")
        wrong = rig.mistakes()
        if wrong:
            raise ValueError("; ".join(wrong))
        if rig.refusals():
            raise PermissionError("; ".join(rig.refusals()))
        on_air(rig, gear, args, say)
        return 0
    # Everything below shows light on the wall too.
    if rig.refusals():
        raise PermissionError("; ".join(rig.refusals()))
    spots = places(args.at, rig) if command == "stand" else []
    screen = gear.screen(rig)
    try:
        if command == "align":
            steps.align(rig, screen, gear, say)
            say("Now run check.")
        elif command == "check":
            steps.check(rig, screen, gear, say)
            return 0
        elif command == "scan":
            got = steps.scan(rig, screen, gear, say, args.mesh is not None, settle=args.settle)
            say(f"{got.spots} spots read, {100 * got.flat:.0f} % of them on one flat wall, "
                f"{got.error:.1f} pixels of error.")
            if rig.guard is None:
                say('This camera\'s place is known now. Leave it there and put "guard": "webcam" in the file, and it '
                    "keeps eyes in the beam dark.")
            for remark in got.remarks(rig.the_projector().throw):
                say(f"note: {remark}.")
            if got.mesh and args.mesh:
                mesh = steps.save_mesh(got.mesh, args.mesh, args.tidy)
                say(f"{args.mesh}: {len(mesh.triangles)} triangles, {got.walls} flat surfaces.")
        elif command == "lag":
            whole, fits = steps.lag(rig, screen, gear, say)
            say(f"From changing the picture to seeing it change: {1e3 * whole:.0f} ms (fit {fits:.2f} of 1).")
        elif command == "stand":
            worst = steps.stand(rig, spots, screen, gear, say)
            say(f"Pupils {rig.pupils:.1f} mm apart. The places agree to {1e2 * worst:.0f} cm.")
    finally:
        screen.close()
    rig.save(file)
    say(f"{file} updated.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
