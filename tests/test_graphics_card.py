"""The graphics card draws what the processor draws, and eyes stay dark whatever it does.

The first half needs moderngl and a card, and is skipped without them. The second half runs everywhere.
"""

import math
import re
import threading
from dataclasses import replace
from pathlib import Path
from unittest import mock

import pytest

from demos import living_room_demo as demo
from demos.gear import Gear, MadeUpGear
from mapping import foveated_renderer as fr
from mapping import projector_output as po
from mapping import webcam_eye_tracker as wt
from mapping.adapters import graphics_card as gc
from mapping.blackout import cone_spans
from mapping.lens import Beam, Lens, View
from mapping.raster import CARD, Raster, Texture, darken, empty, finished, paint
from mapping.scene import hall, living_room
from mapping.shared_wall import Split
from runtime.demo_rig import MEDIUM_PROJECTOR, DemoRig, drawn, placed
from runtime.pair_rig import Second
from sim import foveated_projection as study
from sim.parallax import Wall, drawn_at
from sim.vec import add, scale, sub, unit

ROOT = Path(__file__).resolve().parent.parent
WHY = gc.missing()
needs_card = pytest.mark.skipif(WHY is not None, reason=str(WHY))
WALL = Wall((0.0, 0.0, 0.0), (1.0, 0.0, 0.0), (0.0, 0.0, 1.0), 2.2, 1.24)  # viewers have y < 0
HOME = (1.1, -2.6, 0.95)
SCENE = living_room(WALL, 2.5, 60, 120)


def projector(width, height) -> Beam:
    f = 1.47 * width
    lens = Lens(width, height, f, f, 0.5 * width, 1.1 * height)
    return Beam.from_view(View.toward(lens, (0.9, -3.1, 0.1), (1.1, 0.0, 0.1)))


def alike(a: Raster, b: Raster) -> tuple[float, int]:
    """Share of the numbers that differ by more than one, and by how much 99 % of them differ at most."""
    assert (a.width, a.height) == (b.width, b.height) and max(a.data) > 100
    off = [abs(p - q) for p, q in zip(a.data, b.data)]
    return sum(d > 1 for d in off) / len(off), sorted(off)[int(0.99 * len(off))]


def at_a_face(rig):
    """What is looked at, where it is seen on the wall, and how the glass has to stand for that."""
    aim = fr.Aim(hall().details()[0].at, 0.0, 0.0, "a face")
    spot = drawn_at(rig.wall, study.VIEWER, aim.at)
    return aim, spot, rig.mirror.within(*rig.mirror.aim(rig.narrow, spot))


# --- the same picture ---------------------------------------------------------------------------------------------

@needs_card
@pytest.mark.parametrize("what", ["plain", "dimmed", "patch", "two viewers"])
def test_the_card_draws_the_same_picture(what):
    # So small that the plain way works out its soft mask for every pixel, as the card always does.
    beam = projector(56, 31) if what == "patch" else projector(160, 90)
    eye = add(HOME, (0.21, 0.13, 0.07))
    pictures = []
    for backend in ("python", CARD):
        r = po.OffAxisRenderer(beam, [WALL], SCENE, backend)
        if what == "patch":
            toward = unit(sub(SCENE.details()[0].at, eye))
            pictures.append(r.picture(eye, toward, math.radians(5.0), math.radians(4.0)))
        elif what == "two viewers":
            pictures.append(r.shared(Split(add(eye, (-0.4, 0.0, 0.0)), add(eye, (0.4, 0.1, 0.0)), 1.1, 0.8)))
        else:
            pictures.append(r.picture(eye, level=0.3 if what == "dimmed" else 1.0))
    many, usual = alike(*pictures)
    assert many < 0.002 and usual <= 1


@needs_card
def test_both_pictures_of_a_foveated_pair_are_the_same():
    rig = replace(study.tripod_rig(), narrow_lumens=900.0, tint=(1.0, 0.95, 0.86))
    aim, _, glass = at_a_face(rig)
    made = [fr.FoveatedRenderer(rig, hall(), backend=b, wide_size=(56, 31), narrow_size=(56, 31)).frame(
        1.0, study.VIEWER, aim, glass=glass, then=glass) for b in ("python", CARD)]
    assert made[0].patch == made[1].patch and made[0].patch.strength > 0.5
    for a, b in ((made[0].wide, made[1].wide), (made[0].narrow, made[1].narrow)):
        many, usual = alike(a, b)
        assert many < 0.004 and usual <= 1


@needs_card
@pytest.mark.parametrize("size", [(40, 8), (30, 17), (1, 1)])
def test_every_size_comes_back_whole(size):
    """A width that four divides comes back packed, any other the slow way."""
    source = Raster(*size, bytearray((7 * k) % 251 for k in range(3 * size[0] * size[1])))
    canvas = empty(*size, CARD)
    paint(canvas, source, ((1.0, 0.0, 0.0), (0.0, 1.0, 0.0), (0.0, 0.0, 1.0)))
    assert finished(canvas).data == source.data


@needs_card
def test_the_card_keeps_its_memory_in_order():
    r = po.OffAxisRenderer(projector(64, 36), [WALL], SCENE, CARD)
    toward = unit(sub(SCENE.details()[0].at, HOME))

    def used():
        return sum(len(v) for v in gc.card().free.values()), len(gc.card().known)

    for _ in range(3):
        r.picture(HOME, toward, 0.1, 0.1)
    before = used()
    for _ in range(10):
        r.picture(HOME, toward, 0.1, 0.1)
    assert used() == before


@needs_card
def test_only_one_thread_draws():
    said = []

    def other():
        try:
            empty(8, 8, CARD)
        except RuntimeError as e:
            said.append(str(e))

    t = threading.Thread(target=other)
    empty(8, 8, CARD)
    t.start()
    t.join()
    assert said and "thread" in said[0]


@needs_card
def test_a_gain_that_the_card_does_not_know_is_refused():
    patch = fr.Patch(WALL, HOME, (0.0, 1.0, 0.0), 0.1, 0.1)
    with pytest.raises(TypeError):
        fr.soft_mask(patch, projector(64, 36), lambda u, v: 0.5, CARD)


@needs_card
def test_the_demo_runs_on_the_card(tmp_path):
    rig = DemoRig.for_tier("medium")
    rig.custom = {**MEDIUM_PROJECTOR.__dict__, "name": "small", "width": 160, "height": 90}
    rig.draw_with, rig.tracker = CARD, "synthetic"
    rig.save(tmp_path / "room.json")
    said = []
    words = ["--rig", str(tmp_path / "room.json"), "run", "--seconds", "0.5", "--sharp-patch", "--png",
             str(tmp_path / "png"), "--every", "10"]
    assert demo.main(words, MadeUpGear(rig), said.append) == 0
    assert "160 x 90 on the graphics card" in "\n".join(said) and list((tmp_path / "png").glob("*.png"))


# --- eyes ---------------------------------------------------------------------------------------------------------

class Broken:
    """A card that answers every order with full light."""

    name = "broken"

    def __init__(self, width, height):
        self.width, self.height = width, height

    def copy(self):
        return self

    def fetch(self):
        return Raster(self.width, self.height, fill=(255, 255, 255))

    paint = paint_sliding = dim = colour = blend = lambda self, *_: None


@pytest.fixture(params=["broken", pytest.param("real", marks=needs_card)])
def any_card(request, monkeypatch):
    if request.param == "broken":
        monkeypatch.setattr(gc, "card", lambda: mock.Mock(canvas=Broken))
    return request.param


def in_the_beam(beam, wall):
    """Eyes a third of the way from the lens to the wall, a little above and beside the middle of the light."""
    way = sub(wall.point(0.5 * wall.width, 0.55 * wall.height), beam.origin)
    middle = add(beam.origin, scale(way, 0.35))
    return lambda t: (add(middle, (0.0315, 0.0, 0.0)), sub(middle, (0.0315, 0.0, 0.0)), beam.origin)


def check_dark(picture, spans):
    lit = 0
    for row, a, b in spans:
        first, last = max(0, math.floor(a)), min(picture.width, math.ceil(b))
        if 0 <= row < picture.height and last > first:
            assert not any(picture.data[3 * (row * picture.width + first):3 * (row * picture.width + last)])
            lit += last - first
    return lit


def test_eyes_are_dark_in_the_finished_pixels(any_card):
    """Whatever the card has drawn, and even if it has gone mad."""
    beam = projector(240, 134)
    guard = wt.SyntheticTracker(in_the_beam(beam, WALL), wt.INFRARED, seen_from=beam.origin)
    away = wt.SyntheticTracker(lambda t: (add(HOME, (0.03, 0.0, 0.0)), sub(HOME, (0.03, 0.0, 0.0)), (1.1, 0.7, 0.7)),
                               wt.WEBCAM,
                               seen_from=(1.1, -0.4, 0.3))
    show = po.Show(po.OffAxisRenderer(beam, [WALL], SCENE, CARD), away, HOME, guards=[guard])
    for k in range(60):
        shown = show.frame(k / 60)
    dark = check_dark(shown.picture, cone_spans(beam, shown.balls))
    assert dark > 100 and shown.dark == pytest.approx(dark / (beam.width * beam.height), rel=0.05)
    assert max(shown.picture.data) > 100  # and the rest is lit


def test_eyes_are_dark_in_both_pictures_of_a_pair(any_card):
    rig = study.tripod_rig()
    r = fr.FoveatedRenderer(rig, hall(), backend=CARD, wide_size=(240, 134), narrow_size=(240, 134))
    aim, spot, glass = at_a_face(rig)
    seen = rig.mirror.mirrored(rig.narrow, *glass)
    half_way = tuple(0.5 * (a + b) for a, b in zip(seen.origin, spot))
    eyes = [(half_way, 0.06)]
    frame = r.frame(1.0, study.VIEWER, aim, eyes, glass, then=glass)
    assert frame.patch.strength > 0.0
    assert check_dark(frame.narrow, fr.dark_spans(frame.seen.scaled(240, 134), eyes)) > 100
    check_dark(frame.wide, fr.dark_spans(r._sized(rig.wide, (240, 134)), eyes))
    assert max(frame.narrow.data) > 60  # it needs only a seventh of its light there


def test_a_picture_on_the_card_cannot_be_darkened_there(any_card):
    """Pixels are switched off in ordinary memory only, so that nothing can be drawn over them."""
    with pytest.raises(AttributeError):
        darken(empty(8, 8, CARD), [(1, 0.0, 4.0)])


# --- who draws ----------------------------------------------------------------------------------------------------

def test_without_a_card_the_processor_draws(monkeypatch):
    monkeypatch.setattr(gc, "missing", lambda: "moderngl is not installed: pip")
    rig = DemoRig.for_tier("medium")
    assert rig.draw_with == "auto" and Gear().painter(rig) is None
    rig.draw_with = CARD
    with pytest.raises(ValueError, match="moderngl is not installed"):
        Gear().painter(rig)


def test_with_a_card_it_draws_unless_told_not_to(monkeypatch):
    monkeypatch.setattr(gc, "missing", lambda: None)
    rig = DemoRig.for_tier("medium")
    assert Gear().painter(rig) == CARD and MadeUpGear(rig).painter(rig) is None
    rig.draw_with = "processor"
    assert Gear().painter(rig) is None
    rig.draw_with = "crayon"
    assert "draw_with must be one of auto, card, processor" in rig.mistakes()


def test_the_card_draws_every_pixel_the_projector_has():
    assert drawn(None, 1920, 1280, None) == drawn(None, 1920, 1280, "cv2") == 1280
    assert drawn(None, 1920, 1280, CARD) == 1920 and drawn(None, 854, 1280, None) == 854
    assert drawn(640, 1920, 1280, CARD) == 640 and drawn(9999, 1920, 1280, CARD) == 1920
    rig = DemoRig.for_tier("medium")
    assert (rig.renderer().beam.width, rig.renderer(CARD).beam.width) == (1280, 1920)
    rig.draw_width = 800
    assert rig.renderer(CARD).beam.width == 800
    tracker, glass = wt.SyntheticTracker(lambda t: None, wt.WEBCAM, seen_from=placed(rig.sofa)), mock.Mock()
    second = Second.beside(rig)
    assert second.show(rig, tracker, glass).pair.narrow_size == (960, 540)
    assert second.show(rig, tracker, glass, backend=CARD).pair.narrow_size == (1920, 1080)


def test_a_missing_card_is_explained(monkeypatch):
    for trouble, words in ((ImportError("no"), "requirements-card.txt"), (RuntimeError("shut"), "no OpenGL 3.3")):
        monkeypatch.setattr(gc, "card", mock.Mock(side_effect=trouble))
        assert words in gc.missing()


@pytest.mark.parametrize("system", ["Linux", "Darwin"])
def test_linux_without_a_desktop_tries_egl(system, monkeypatch):
    monkeypatch.setattr(gc.platform, "system", lambda: system)
    gl = mock.Mock()
    gl.create_standalone_context.side_effect = lambda **how: "egl's" if "backend" in how else exec("raise OSError")
    if system == "Linux":
        assert gc._context(gl) == "egl's"
    else:
        with pytest.raises(OSError):
            gc._context(gl)


def test_the_doctor_says_who_draws(tmp_path, monkeypatch):
    rig = DemoRig.for_tier("small")
    rig.draw_width = 640
    rig.save(tmp_path / "room.json")
    monkeypatch.setattr(demo, "BACKENDS", ("cv2", "python"))
    monkeypatch.setattr(demo, "drawing_time", lambda rig, who: (projector(1920, 1080), 0.0071 if who else 0.044))
    for why, words in ((None, ["graphics card: a good one", "the graphics card draws 1920 x 1080", "in 7 ms",
                               "in 44 ms", "holds the drawing to 640"]),
                       ("moderngl is not installed", ["graphics card: moderngl is not installed", "in 44 ms"])):
        monkeypatch.setattr(gc, "missing", lambda why=why: why)
        said = []
        with mock.patch.object(gc, "card", return_value=type("Good", (), {"name": "a good one"})()):
            demo.doctor(tmp_path / "room.json", MadeUpGear(rig), said.append)
        text = "\n".join(said)
        assert all(w in text for w in words) and ("the graphics card draws" in text) == (why is None)


def test_drawing_time_draws(monkeypatch):
    rig = DemoRig.for_tier("small")
    rig.draw_width = 64
    beam, took = demo.drawing_time(rig, None, pictures=3)
    assert beam.width == 64 and took > 0.0


# --- the pages ----------------------------------------------------------------------------------------------------

def test_the_two_packages_are_pinned_with_their_sums():
    text = (ROOT / "mapping/requirements-card.txt").read_text()
    assert re.findall(r"^([a-z]+)==([\d.]+) ", text, re.M) == [("moderngl", "5.13.0"), ("glcontext", "3.3.0")]
    sums = re.findall(r"--hash=sha256:([0-9a-f]{64})\b", text)
    assert len(sums) == len(set(sums)) == 63


def test_a_texture_is_read_at_the_right_size():
    """The smaller copies are chosen by the same rule for both, so a far wall does not glitter on the card either."""
    checks = Texture(Raster(64, 64, bytearray(b"\xff\xff\xff\x00\x00\x00" * (32 * 64))))
    h = ((8.0, 0.0, 0.0), (0.0, 8.0, 0.0), (0.0, 0.0, 1.0))
    backends = ["python"] + ([CARD] if WHY is None else [])
    for backend in backends:
        target = empty(8, 8, backend)
        paint(target, checks, h, backend=backend)
        got = finished(target)
        assert min(got.data) > 120 and max(got.data) < 135
