"""Setting up the second projector and its mirror. docs/TWO_PROJECTORS.md has the whole evening on one page.

    python -m demos.living_room_demo mirror new        write starting places into room.json
    python -m demos.living_room_demo mirror id 2       give a servo its number, with only that one plugged in
    python -m demos.living_room_demo mirror turn 10 5  degrees to the right and up, to see that it moves
    python -m demos.living_room_demo mirror light      a disc of light, to bring it to the middle of both mirrors
    python -m demos.living_room_demo mirror measure    dots, a camera, and the two pictures become one
    python -m demos.living_room_demo mirror run        the demo with both projectors
"""

from __future__ import annotations

import math
from collections.abc import Sequence
from dataclasses import asdict, replace
from typing import Any

from mapping import structured_light_live as sl
from mapping.adapters import dynamixel as dx
from mapping.foveated_renderer import onto
from mapping.mirror_calibration import LightMatch, MirrorCalibration, Through, calibrate, match_light, settings
from mapping.raster import Raster
from runtime.demo_rig import DemoRig
from runtime.pair_rig import Second

from .gear import Gear, Screen
from .steps import Say, Stopped

DO = ("new", "id", "turn", "light", "measure", "run")


class Watched:
    """A screen that ends everything when somebody presses Escape."""

    def __init__(self, screen: Screen):
        self.screen, self.width, self.height = screen, screen.width, screen.height

    def show(self, picture: Raster) -> None:
        self.screen.show(picture)
        if self.screen.pressed() == "escape":
            raise Stopped


def setup(do: str, values: Sequence[float], rig: DemoRig, gear: Gear, say: Say = print) -> bool:
    """Everything but ``run``. True if the set-up file has changed."""
    if do == "new":
        if rig.mirror is not None:
            raise ValueError('there is a "mirror" in the set-up file already. Take it out first')
        new = Second.beside(rig)
        rig.mirror = asdict(new)
        assert new.fold is not None
        say(f"Put the {new.the_projector().name} level, facing the wall, with the front of its lens "
            f"{_place(new.lens)}. The fixed mirror stands {100 * (new.lens[1] - new.fold[1]):.0f} cm before it and "
            f"turns the light straight up. The steered mirror's two axes cross {_place(new.pivot)}, "
            f"{100 * math.dist(new.fold, new.pivot):.0f} cm above the light's spot on the fixed one.")
        yaw, pitch = (math.degrees(v) for v in new.travel())
        say(f"The steered glass may tilt {pitch:.0f} degrees up and down before light misses it.")
        say(f"Grey filter in front of it: density {new.filter}." if new.filter else
            "It needs no grey filter for a picture of this size.")
        finer = new.sharper(rig)
        say(f"Its picture will be {finer:.1f} times as sharp as the first one's." + (
            "" if finer > 1.5 else " That is hardly worth a mirror: it pays only beside a short-throw projector."))
        say("Bring the light to the middle of both mirrors: mirror light. Then measure where the mirrors and the lens "
            "really are and correct them in the file. Two centimetres are good enough.")
        return True
    second = Second.of(rig)
    if do == "id":
        if len(values) != 1 or values[0] != int(values[0]):
            raise ValueError("say which number: mirror id 1 for the servo that turns sideways, mirror id 2 for the "
                             "one that tilts")
        bus = gear.servos(second).bus
        try:
            was = dx.name_only(bus, int(values[0]))
        finally:
            bus.close()
        say(f"This servo is number {int(values[0])} now" + (f"; it was {was}." if was != values[0] else " as before."))
        return False
    if do == "turn":
        if len(values) != 2:
            raise ValueError("say how far in degrees: mirror turn 10 5")
        mirror = gear.servos(second)
        try:
            mirror.start()
            yaw, pitch = mirror.turn(math.radians(values[0]), math.radians(values[1]))
            say(f"The glass stands at {math.degrees(yaw):.1f} degrees sideways and {math.degrees(pitch):.1f} up. "
                "It stays there for five seconds.")
            gear.wait(5.0)
        finally:
            mirror.close()
        return False
    reasons = rig.refusals() + second.refusals()
    if reasons:
        raise PermissionError("; ".join(reasons))
    if do == "light":
        show_light(rig, second, gear, say)
        return False
    got, light = measure(rig, second, gear, say)
    second.keep(got, light)
    rig.mirror = asdict(second)
    tilt = math.degrees(second.travel()[1])
    if tilt < 5.0:
        say(f"note: the glass may tilt only {tilt:.0f} degrees before light misses it, because the light does not fall "
            "on its middle. Put that right with: mirror light. Then measure again.")
    return True


def show_light(rig: DemoRig, second: Second, gear: Gear, say: Say = print) -> None:
    """The patch as a disc with a cross, on a glass that stands straight, until somebody presses a key."""
    opened: list[Any] = []
    try:
        mirror = gear.servos(second)
        opened.append(mirror)
        mirror.start()
        mirror.turn(0.0, 0.0)
        screen = gear.second_screen(rig, second)
        opened.append(screen)
        picture = disc(screen.width, screen.height)
        say("Look at the two mirrors from the side, never into the light. Move the projector and the fixed mirror "
            "until the disc's cross falls on the marks on both. Enter ends this.")
        while screen.pressed() not in ("enter", "escape"):
            screen.show(picture)
            gear.wait(0.05)
    finally:
        for thing in reversed(opened):
            thing.close()


def disc(width: int, height: int, level: int = 128) -> Raster:
    """As large as the patch can be, with a black cross in its middle."""
    out, r = Raster(width, height), 0.5 * height
    grey, black = (level, level, level), (0, 0, 0)
    for y in range(height):
        half = math.sqrt(r * r - (y + 0.5 - r) ** 2)
        first = round(0.5 * width - half)
        out.fill(first, y, round(0.5 * width + half) - first, 1, grey)
    thick = max(1, height // 180)
    out.fill(round(0.5 * width - 0.2 * r), round(r) - thick, round(0.4 * r), 2 * thick, black)
    out.fill(width // 2 - thick, round(0.8 * r), 2 * thick, round(0.4 * r), black)
    return out


def _place(p: Sequence[float]) -> str:
    return f"{p[1]:.2f} m out from the wall, {p[0]:.2f} m right of the lower left mark and {p[2]:.2f} m above it"


def measure(rig: DemoRig, second: Second, gear: Gear, say: Say = print, settle: float = 0.25, across: int = 320
            ) -> tuple[MirrorCalibration, LightMatch]:
    """The camera stays where it is from the first stripe to the last grey."""
    if rig.to_pixel is None:
        raise ValueError("measure the first projector first: scan or align")
    by_hand = replace(second, found=None)
    pair, start, wide = by_hand.pair(rig), by_hand.view(), rig.beam()
    opened: list[Any] = []
    try:
        mirror = gear.servos(second)
        opened.append(mirror)
        mirror.start()
        one, two = gear.screen(rig), gear.second_screen(rig, second)
        opened += [one, two]
        first, other = Watched(one), Watched(two)
        camera = gear.camera(rig.room_camera)
        opened.append(camera)
        other.show(Raster(other.width, other.height))
        first.show(Raster(first.width, first.height, fill=(255, 255, 255)))
        gear.wait(1.5)
        if not camera.hold_exposure():
            say("This camera does not let a program hold its exposure. The places will be right, but the two whites "
                "may differ.")
        say("Stripes from the first projector ...")
        stripes = sl.PatternSet(wide.width, wide.height)
        pictures = sl.capture(stripes, first, camera, settle, 1, gear.wait)
        stride = max(1, round(pictures["white"].width / across))
        through = Through(sl.decode(stripes, pictures, stride), onto(wide, rig.wall))
        first.show(Raster(first.width, first.height))
        say("Dots from the second one ...")
        done = 0

        def progress(text: str) -> None:
            nonlocal done
            done += 1
            if done % 9 == 0:
                say(f"  {text}")

        got = calibrate(start, pair.mirror, rig.wall, other, camera, mirror, through, dx.STEP, settle, gear.wait,
                        progress)
        say("Greys from both ...")
        light = match_light(rig.wall, wide, pair.wide_lumens, got.fit, settings(start, pair.mirror, rig.wall)[1],
                            (first, other), camera, mirror, through, settle, gear.wait)
    finally:
        for thing in reversed(opened):
            thing.close()
    say(f"{got.fit.spots} dots at {got.settings} mirror angles fit within {1e3 * got.fit.error:.1f} mm, and within "
        f"{1e3 * got.check:.1f} mm where they were only checked.")
    say(f"The second projector needs {100 * light.needed:.0f} % of its light at most places to look like the first.")
    for remark in [*got.remarks, *light.remarks()]:
        say(f"note: {remark}.")
    say("Now: mirror run." if got.good else "Do not trust this yet. Put right what the notes say and measure again.")
    return got, light


class Beside:
    """The second window. The first one asks the system for keys, and that draws both."""

    def __init__(self, screen: Screen):
        self.screen = screen
        self.show = getattr(screen, "draw", screen.show)

    def close(self) -> None:
        self.screen.close()
