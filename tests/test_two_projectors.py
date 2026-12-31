"""The living-room demo with a second projector and a mirror, from an empty set-up file to a running picture."""

import json
import math
import random
import re
from dataclasses import replace
from pathlib import Path

import pytest

from demos import living_room_demo as demo
from demos.gear import Gear, MadeUpPair, stroll
from demos.mirror import DO, disc
from mapping.adapters import dynamixel as dx
from mapping.adapters.displays import Display
from mapping.blackout import cone_spans
from mapping.foveated_renderer import Aim, Pane, folding, reflected
from mapping.homography import apply, invert
from mapping.lens import Beam, View
from mapping.mirror_calibration import lands
from mapping.pair_output import PairShow
from mapping.projector_output import Latest, run
from mapping.raster import BACKENDS
from mapping.synthetic import centred, knocked
from mapping.webcam_eye_tracker import TRACKERS, SyntheticTracker
from procurement import tiers
from runtime.demo_rig import MEDIUM_PROJECTOR, SMALL_PROJECTOR, DemoRig, placed
from runtime.pair_rig import INSIDE, LEVEL, Second
from sim.foveated_projection import FILTER
from sim.vec import add, dist, scale, sub

needs_numpy = pytest.mark.skipif("numpy" not in BACKENDS, reason="needs numpy")
QUICKER = {"width": 640, "height": 360}


def small(p, **more):
    return {**p.__dict__, "name": f"small {p.name}", **QUICKER, **more}


def room(measured=True, seed=0, metres=0.01, turn=math.radians(2.0)):
    """The medium rig with both projectors made smaller. ``measured``: as if ``scan`` and ``measure`` had run."""
    rig = DemoRig.for_tier("medium")
    rig.custom, rig.draw_width = small(MEDIUM_PROJECTOR), 160
    rig.tracker = "synthetic"
    second = Second.beside(rig)
    second.custom, second.draw_width = small(SMALL_PROJECTOR), 160
    rig.mirror = dict(second.__dict__)
    gear = MadeUpPair(rig, seed=seed, metres=metres, turn=turn)
    if measured:
        rig.to_pixel = [list(row) for row in gear.beam.wall_to_pixel(rig.wall)]
        v, m = gear.second, gear.mirror
        rig.mirror["found"] = {
            "view": {"at": list(v.origin), "axes": [list(a) for a in v.axes], "lens": dict(v.lens.__dict__)},
            "mirror": {"pivot": list(m.pivot), "rest": list(m.rest), "yaw_axis": list(m.yaw_axis), "offset": m.offset,
                       "skew": list(m.skew)}, "lumens": gear.lumens[1], "tint": [1.0, 1.0, 1.0]}
    return rig, gear


def play(tmp_path, rig, gear, *words):
    file, said = tmp_path / "room.json", []
    rig.save(file)
    code = demo.main(["--rig", str(file), *words], gear, said.append)
    return code, "\n".join(said), DemoRig.load(file)


# --- the set-up file -------------------------------------------------------------------------------------------------

@pytest.mark.parametrize("tier", ["small", "medium", "large"])
def test_the_starting_places_make_sense(tier):
    rig = DemoRig.for_tier(tier)
    second = Second.beside(rig)
    assert second.mistakes() == [] == second.refusals()
    view, mirror = second.view(), second.steering_mirror()
    middle = view.ray((960.0, 540.0))
    assert dist(add(view.origin, scale(middle, dist(view.origin, mirror.pivot))), mirror.pivot) < 1e-3
    # The middle of the picture can be sent all over the wall without the glass turning too far.
    beam = Beam.from_view(view)
    for u in (0.15, 0.5, 0.85):
        for v in (0.2, 0.8):
            spot = rig.wall.point(u * rig.wall.width, v * rig.wall.height)
            yaw, pitch = mirror.aim(beam, spot)
            assert mirror.within(yaw, pitch) == (yaw, pitch), (tier, u, v, math.degrees(yaw), math.degrees(pitch))
    # And the mirror does not stand in the first projector's light.
    lit = rig.beam().pixel(add(mirror.pivot, (-0.09, 0.0, 0.0)))
    assert lit is None or not (0.0 <= lit[0] <= rig.beam().width and 0.0 <= lit[1] <= rig.beam().height), lit


def test_the_filter_fits_the_size_of_the_picture():
    """The larger the first picture, the dimmer it is, and the more of the second one's light is too much."""
    got = [Second.beside(DemoRig.for_tier("medium", width)).filter for width in (1.2, 2.2, 4.2)]
    assert got == [0.3, FILTER, FILTER] and FILTER == 0.6  # the sheet that is in the mirror kit


def test_a_mirror_pays_only_beside_a_short_throw(tmp_path):
    rig, gear = DemoRig.for_tier("medium"), room()[1]
    assert "2.1 times as sharp as the first one's." in play(tmp_path, rig, gear, "mirror", "new")[1]
    assert Second.beside(DemoRig.for_tier("small")).sharper(DemoRig.for_tier("small")) < 1.2
    rig = DemoRig.for_tier("small")
    assert "hardly worth a mirror" in play(tmp_path, rig, gear, "mirror", "new")[1]


def test_new_writes_them_once(tmp_path):
    rig, gear = room()
    rig.mirror = None
    code, text, back = play(tmp_path, rig, gear, "mirror", "new")
    assert code == 0 and "level, facing the wall" in text and "axes cross" in text and "tilt 10 degrees" in text
    assert "6 cm before it" in text and "16 cm above the light's spot" in text
    assert Second.of(back).projector == "Optoma HD146X"
    code, text, _ = play(tmp_path, back, gear, "mirror", "new")
    assert code == 2 and "Take it out first" in text


def test_what_cannot_be_right_is_said(tmp_path):
    rig, gear = room()
    for change, words in (({"pivot": [1.0, 2.0]}, "pivot needs three numbers"),
                          ({"mirrror": 1}, "nobody knows: mirrror"),
                          ({"yaw": {"servo": 2, "zero": 2048, "sign": 1}}, "both axes have the same servo number"),
                          ({"projector": "none", "custom": None}, "projector must be one of"),
                          ({"lens": [9.0, 9.0, 9.0]}, "three centimetres to a metre"),
                          ({"pitch": {"servo": 2, "zero": 2048, "sign": 3}}, "a sign that is 1 or -1")):
        bad = replace(rig, mirror={**rig.mirror, **change})
        with pytest.raises(ValueError, match=re.escape(words)):
            Second.of(bad)
    rig.mirror = None
    code, text, _ = play(tmp_path, rig, gear, "mirror", "run")
    assert code == 2 and "mirror new" in text
    rig, gear = room(measured=False)
    code, text, _ = play(tmp_path, rig, gear, "mirror", "run")
    assert code == 2 and "has not been measured in yet" in text
    code, text, _ = play(tmp_path, rig, gear, "mirror", "measure")
    assert code == 2 and "measure the first projector first" in text


def test_a_strong_projector_may_not_shine_on_the_mirror(tmp_path):
    rig, gear = room()
    rig.mirror["custom"]["hazard"] = "RG3"
    code, text, _ = play(tmp_path, rig, gear, "mirror", "run", "--seconds", "1")
    assert code == 2 and "nothing watches where the mirror sends its light" in text
    assert not gear.sharp.shown and gear.servo_pair[0].get("motor") == 0


def fixed_glass(second):
    """The way it faces, and how steep it stands, in degrees from level."""
    level = View(second.the_projector().lens(), (0.0, 0.0, 0.0), LEVEL)
    n = folding(scale(level.ray((960.0, 540.0)), -1.0), (0.0, 0.0, 0.0), (0.0, 0.0, 1.0))
    return n, math.degrees(math.acos(n[2]))


def test_the_second_projector_stands_level_behind_a_fixed_glass():
    second = Second.beside(DemoRig.for_tier("medium"))
    n, steep = fixed_glass(second)
    real = reflected(second.view(), placed(second.fold), n)  # taken back out of the fixed glass
    for got, want in zip(real.axes, LEVEL):
        assert got == pytest.approx(want, abs=1e-9)
    assert add(real.origin, (0.0, INSIDE, 0.0)) == pytest.approx(placed(second.lens), abs=1e-4)
    assert second.view().ray((960.0, 540.0)) == pytest.approx((0.0, 0.0, 1.0), abs=1e-9) and 50.0 < steep < 54.0


def test_a_lamp_projector_may_not_look_up():
    second = replace(Second(), fold=None)
    assert "has to stand level" in second.mistakes()[0]
    p = {**SMALL_PROJECTOR.__dict__, "name": "a laser one", "any_way": True}
    second = replace(Second(), fold=None, custom=p, lens=[1.5, 1.48, 0.47])
    assert second.mistakes() == [] and second.view().axes[2] == (0.0, 0.0, 1.0)


def test_light_beside_the_glass_is_noticed(tmp_path):
    """Two centimetres off, and there is no way to tilt the glass without losing light."""
    second = Second()
    assert "does not fit on the steered glass" in replace(second, lens=[1.52, 1.49, 0.431]).mistakes()[0]
    assert "does not fit" in replace(second, pane={**second.pane, "wide": 0.1, "high": 0.1}).mistakes()[0]
    assert "pane needs" in replace(second, pane={"wide": 0.1}).mistakes()[0]
    rig, gear = room()
    found = rig.mirror["found"]
    found["view"]["at"][0] += 0.03
    broken = Second.of(rig)  # measured is measured, so the file is accepted, and mirror light can put it right ...
    with pytest.raises(ValueError, match="mirror light"):  # ... but the light stays off
        broken.show(rig, SyntheticTracker(lambda t: placed(rig.sofa)), None)


def test_light_beside_the_middle_costs_tilt():
    """In rigs a centimetre and two degrees off: two millimetres beside it leave enough, five are too many."""
    rig = DemoRig.for_tier("medium")
    second = Second.beside(rig)
    view, mirror, pane = second.view(), second.steering_mirror(), Pane(**second.pane)
    path = dist(view.origin, mirror.pivot) + second.pivot[1]
    radius = 0.5 * view.lens.height / view.lens.fy * path
    needed = 0.5 * math.degrees(math.atan((0.5 * rig.picture[1] - radius) / second.pivot[1]))
    assert needed == pytest.approx(6.0, abs=0.3)
    left = {}
    for beside in (0.002, 0.005):
        limits = []
        for seed in range(15):
            rng = random.Random(seed)
            real = knocked(view, 0.01, math.radians(2.0), rng)
            axes = knocked(View(view.lens, mirror.pivot, (mirror.yaw_axis, mirror.rest, mirror.rest)), 0.01,
                           math.radians(2.0), rng)
            there = replace(mirror, pivot=axes.origin, yaw_axis=axes.axes[0], rest=axes.axes[1])
            limits.append(math.degrees(there.tilt_within(
                Beam.from_view(centred(real, there, rng, beside)), pane)))
        left[beside] = sorted(limits)[7]
    assert left[0.002] > needed + 1.0 and left[0.005] < 6.0


def test_a_disc_to_bring_to_the_middle(tmp_path):
    rig, gear = room()
    gear.sharp.keys = ["", "", "enter"]
    before = dict(rig.mirror)
    code, text, after = play(tmp_path, rig, gear, "mirror", "light")
    assert code == 0 and "never into the light" in text and after.mirror == before
    assert gear.line.closed and gear.glass() == pytest.approx((0.0, 0.0), abs=dx.STEP)
    picture = disc(320, 180)
    assert picture.pixel(160, 20) == (128, 128, 128) and picture.pixel(160, 90) == (0, 0, 0) == picture.pixel(4, 4)
    lit = sum(picture.pixel(x, y)[0] > 0 for x in range(320) for y in range(180))
    assert lit == pytest.approx(math.pi * 90**2, rel=0.03)


# --- the servos ------------------------------------------------------------------------------------------------------

def test_a_number_and_a_turn(tmp_path):
    rig, gear = room()
    code, text, _ = play(tmp_path, rig, gear, "mirror", "turn", "10", "5")
    assert code == 0 and "10.0 degrees sideways and 5.0 up" in text
    assert gear.servo_pair[0].get("motor") == 0 and gear.line.closed
    code, text, _ = play(tmp_path, rig, gear, "mirror", "id", "2")
    assert code == 2 and "plug in only the servo" in text
    gear.servo_pair[1].loose = True
    code, text, _ = play(tmp_path, rig, gear, "mirror", "id", "3")
    assert code == 0 and "number 3 now; it was 1." in text and gear.servo_pair[0].get("id") == 3
    assert play(tmp_path, rig, gear, "mirror", "id")[0] == play(tmp_path, rig, gear, "mirror", "turn", "3")[0] == 2


def test_the_port_is_found_or_asked_for(monkeypatch):
    second = Second()
    for there, words in (([], "Is it plugged in"), (["/dev/cu.usbserial-A", "/dev/cu.usbserial-B"], "several USB")):
        monkeypatch.setattr("demos.gear.glob.glob", lambda p, there=there: there if "cu" in p else [])
        with pytest.raises(ValueError, match=words):
            Gear().servos(second)
    monkeypatch.setattr("demos.gear.glob.glob", lambda p: ["/dev/cu.usbserial-A"] if "cu" in p else [])
    opened = []
    monkeypatch.setattr(dx, "open_line", lambda port, baud: opened.append((port, baud)))
    mirror = Gear().servos(second)
    assert opened == [("/dev/cu.usbserial-A", 57600)] and mirror.servos == (1, 2)
    assert mirror.limits == second.travel() and mirror.limits[0] == math.radians(50.0)
    assert math.degrees(mirror.limits[1]) == pytest.approx(9.5, abs=1.0)  # not 25: there the light misses the glass


def test_which_display_is_which(monkeypatch):
    opened = []
    monkeypatch.setattr("mapping.adapters.opencv.Window", lambda w, h, place, title: opened.append((w, place, title)))
    three = [Display(0, 0, 0, 3840, 2160), Display(1, 3840, 0, 1920, 1080), Display(2, 5760, 0, 1920, 1080)]

    class Two(Gear):
        def displays(self):
            return three

    rig, _ = room()
    rig.display = 1
    Two().second_screen(rig, Second())
    assert opened == [(1920, (5760, 0), "Technostaff, sharp")]
    with pytest.raises(ValueError, match="same display number"):
        Two().second_screen(rig, Second(display=1))
    three.append(Display(3, 0, 2160, 1920, 1080))
    with pytest.raises(ValueError, match="say which display is the second projector"):
        Two().second_screen(rig, Second())


# --- measuring --------------------------------------------------------------------------------------------------------

@needs_numpy
def test_measure_finds_projector_and_mirror_and_writes_them_down(tmp_path):
    rig, gear = room(measured=True, metres=0.015, turn=math.radians(2.5))
    rig.mirror["found"] = None
    code, text, back = play(tmp_path, rig, gear, "mirror", "measure")
    assert code == 0 and "Now: mirror run." in text, text
    second = Second.of(back)
    view, mirror = second.view(), second.steering_mirror()
    by_hand = replace(second, found=None)
    worst = before = 0.0
    for yaw, pitch in ((0.0, 0.0), (0.35, -0.15), (-0.3, 0.05), (0.1, -0.2)):
        true = lands(gear.second, gear.mirror, rig.wall, yaw, pitch)
        mine = lands(view, mirror, rig.wall, yaw, pitch)
        first = lands(by_hand.view(), by_hand.steering_mirror(), rig.wall, yaw, pitch)
        for p in ((100.0, 60.0), (540.0, 60.0), (320.0, 180.0), (100.0, 300.0), (540.0, 300.0)):
            spot = apply(true, p)
            worst, before = max(worst, math.dist(spot, apply(mine, p))), max(before, math.dist(spot, apply(first, p)))
    assert worst < 0.004 < 0.05 < before
    assert second.found["tint"][2] == 1.0 and second.found["tint"][0] == pytest.approx(0.86, abs=0.03)
    assert second.found["lumens"] == pytest.approx(0.86 * gear.lumens[1], rel=0.05)
    assert gear.servo_pair[0].get("motor") == 0 and gear.line.closed


@needs_numpy
def test_escape_while_it_measures_changes_nothing(tmp_path):
    rig, gear = room()
    gear.sharp.keys = [""] * 20 + ["escape"]
    code, text, back = play(tmp_path, rig, gear, "mirror", "measure")
    assert code == 1 and "Nothing was changed" in text and back == rig
    assert gear.servo_pair[0].get("motor") == 0


# --- running ---------------------------------------------------------------------------------------------------------

def test_the_show_runs_with_both_windows(tmp_path):
    rig, gear = room()
    sharp, wide = [], []
    gear.sharp.show = lambda p: sharp.append(p)
    lit = gear.lit.show
    gear.lit.show = lambda p: (wide.append(p), lit(p))
    code, text, _ = play(tmp_path, rig, gear, "mirror", "run", "--seconds", "1", "--steer", "detail", "--rate", "20")
    assert code == 0 and "20 pictures" in text, text
    assert len(sharp) == len(wide) == 20 and max(sharp[-1].data) > 60 and max(wide[-1].data) > 60
    assert gear.servo_pair[0].get("motor") == 0 and gear.line.closed
    assert (sharp[0].width, wide[0].width) == (160, 160)


def show_of(rig, gear, guards=(), steer="detail"):
    second = Second.of(rig)
    servos = gear.servos(second)
    servos.start()
    tracker = SyntheticTracker(stroll(rig), TRACKERS["infrared"], placed(rig.eye_camera["at"]), seed=1)
    rig.steer = steer
    return second.show(rig, tracker, gear.live(servos), guards)


def frames(show, gear, count, step=0.05):
    out = []
    for _ in range(count):
        out.append(show.frame(gear.now()))
        gear.wait(step)
    return out


def test_the_sharp_picture_lands_on_what_it_was_drawn_for():
    """Drawn for where the servos say the glass is, thrown by where it really is: both must agree on the wall."""
    rig, gear = room()
    show = show_of(rig, gear)
    shown = frames(show, gear, 25)[-1]
    made = show.last
    assert made.patch.strength > 0.5 and shown.aim is not None
    wall, really = rig.wall, gear.behind_glass()
    drawn = made.seen.scaled(really.width, really.height)
    for p in ((100.0, 60.0), (320.0, 180.0), (540.0, 300.0)):
        a, b = (apply(invert(x.wall_to_pixel(wall)), p) for x in (drawn, really))
        assert math.dist(a, b) < 0.003


def test_the_mirror_does_not_tremble_with_the_gaze():
    """A webcam sees the gaze tremble by a degree. A mirror that goes along is never still, and its picture lands beside
    the other one: 25 mm in the film of the demo, which is how this was found."""
    moves = {}
    for rest in (None, 0.0):
        rig, gear = room()
        show = show_of(rig, gear, steer="hybrid")
        if rest is not None:
            show.pair.rest = rest
        frames(show, gear, 25)
        glass = []
        for _ in range(60):
            frames(show, gear, 1, 1 / 30)
            glass.append(gear.glass())
        moves[rest] = sum(math.dist(a, b) > math.radians(0.1) for a, b in zip(glass, glass[1:]))
    assert moves[None] < 15 and moves[0.0] > 30, moves


def test_a_lost_mirror_is_dark_in_the_next_frame():
    rig, gear = room()
    show = show_of(rig, gear)
    frames(show, gear, 25)
    assert max(show.frame(gear.now()).second.data) > 60
    before = show.frame(gear.now()).picture
    gear.servo_pair[1].loose = True
    gear.wait(0.1)
    lost = show.frame(gear.now())
    assert not any(lost.second.data) and lost.aim is None
    # The first projector fills the hole: where the patch was, there is light again.
    middle = apply(show.renderer.beam.wall_to_pixel(rig.wall), rig.wall.coordinates(
        rig.wall.meet(show.last.patch.eye, show.last.patch.toward)))
    x, y = int(middle[0]), int(middle[1])
    assert max(before.pixel(x, y)) < max(lost.picture.pixel(x, y))
    gear.servo_pair[1].loose = False
    frames(show, gear, 10)
    assert max(show.frame(gear.now()).second.data) > 60


def test_eyes_stay_dark_in_the_mirrored_beam_too():
    """Somebody stands between the wall and the mirror and looks back into the glass."""
    rig, gear = room()
    spot = rig.wall.point(0.5 * rig.wall.width, 0.55 * rig.wall.height)
    beside = rig.wall.point(0.5 * rig.wall.width + 0.27, 0.55 * rig.wall.height)  # so that not all of it is dark
    eye = add(gear.mirror.pivot, scale(sub(beside, gear.mirror.pivot), 0.85))
    there = (add(eye, (-0.03, 0.0, 0.0)), add(eye, (0.03, 0.0, 0.0)), gear.mirror.pivot)
    guard = SyntheticTracker(lambda t: there, TRACKERS["infrared"], placed(rig.room_camera["at"]), seed=2)
    show = show_of(rig, gear, [guard])
    show._aim = lambda now, viewers, at: Aim(spot, 0.0, 0.0, "test")
    frames(show, gear, 25)
    shown = show.frame(gear.now())
    behind = gear.behind_glass().scaled(160, 90)
    must = {(x, y) for y, a, b in cone_spans(behind, [(e, 0.012) for e in there[:2]], pad=0.0)
            for x in range(math.floor(a), math.ceil(b))}
    assert len(must) > 10 and any(shown.second.data) and shown.dark > 0.0
    assert all(shown.second.pixel(x, y) == (0, 0, 0) for x, y in must)
    show.guards, show._guarded = [], []  # without the camera that watches the beam there is light on that spot
    frames(show, gear, 3)
    assert any(max(show.frame(gear.now()).second.pixel(x, y)) > 0 for x, y in must)


def test_nobody_there_is_darker():
    rig, gear = room()
    show = show_of(rig, gear)
    bright = max(frames(show, gear, 25)[-1].picture.data)
    show.tracker.path = None
    show.tracker.poll = lambda now: []
    dim = frames(show, gear, 40)[-1]
    assert dim.viewers == [] and max(dim.picture.data) < bright


def test_the_loop_feeds_both_sinks():
    rig, gear = room()
    show, one, two = show_of(rig, gear), Latest(), Latest()
    stats = run(show, [one], 0.5, 20.0, clock=gear.now, wait=gear.wait, second=[two])
    assert stats.frames == one.count == two.count and one.picture is not two.picture


def test_a_pair_needs_all_its_parts():
    rig, gear = room()
    show = show_of(rig, gear)
    with pytest.raises(ValueError, match="somebody who steers it"):
        PairShow(show.renderer, show.tracker, show.home, pair=show.pair, glass=None, steering=show.steering)


def test_the_file_survives_a_round_trip(tmp_path):
    rig, _ = room()
    rig.save(tmp_path / "room.json")
    raw = json.loads((tmp_path / "room.json").read_text())
    assert raw["mirror"]["found"]["mirror"]["skew"] == [0.0, 0.0]
    again = Second.of(DemoRig.load(tmp_path / "room.json"))
    assert again.view() == Second.of(rig).view() and again.steering_mirror() == Second.of(rig).steering_mirror()


def test_the_page_uses_the_real_commands():
    page = (Path(__file__).resolve().parent.parent / "docs/TWO_PROJECTORS.md").read_text()
    used = re.findall(r"living_room_demo mirror (\w+)", page)
    assert set(DO) == set(used)
    for line in re.findall(r"python -m demos\.living_room_demo ([^#\n]+)", page):
        demo.parser().parse_args(line.split())  # or this ends the test
    rig = DemoRig.for_tier("medium")
    second = Second.beside(rig)
    named = {"Steered glass": second.pivot, "Fixed glass": second.fold, "Sharp projector": second.lens}
    for name, place in named.items():
        row = next(r for r in page.splitlines() if r.startswith(f"| {name}"))
        assert [float(v) for v in re.findall(r"(\d\.\d\d) m", row)] == [round(v, 2) for v in place]
    assert f"{rig.lens[1]:.2f} m" in page and f"picture {rig.picture[0]:.2f} m wide" in page
    assert round(second.sharper(rig)) == 2 and f"(${tiers.steered_cost():,.0f})" in page
    assert f"middle {1e3 * second.pane['above']:.0f} mm further up" in page
    assert f"leans {90.0 - fixed_glass(second)[1]:.0f}° from upright" in page
    assert 200.0 * second.pivot[1] * math.radians(1.0) == pytest.approx(5.0, abs=0.1)  # cm for a degree of tilt
