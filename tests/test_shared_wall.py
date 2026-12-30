"""Two viewers, one wall: each side is right for its owner, nothing jumps, and every eye stays dark."""

import math
import random
import re
from pathlib import Path

import pytest

from demos import living_room_demo as demo
from demos import two_viewers
from mapping import projector_output as po
from mapping import shared_wall as sw
from mapping import webcam_eye_tracker as wt
from mapping.foveated_renderer import Look, Steering
from mapping.lens import Beam, Lens, View
from mapping.raster import BACKENDS, Raster, Texture
from mapping.scene import Panel, VirtualScene, living_room
from runtime.demo_rig import DemoRig
from sim.parallax import Wall
from sim.vec import add, dist, scale, sub, unit

ROOT = Path(__file__).resolve().parent.parent
WALL = Wall((0.0, 0.0, 0.0), (1.0, 0.0, 0.0), (0.0, 0.0, 1.0), 2.2, 1.24)  # viewers have y < 0
HOME = (1.1, -2.6, 0.95)
A, B = (0.6, -2.6, 0.95), (1.7, -2.4, 0.90)
SPLIT = sw.Split(A, B, 1.1, 0.8)


def one_size(scene):
    """Without the smaller copies of the textures. Which copy is read depends on how much is drawn at once."""
    for group in [scene.backdrop, *scene.solids]:
        for panel in group:
            del panel.picture.levels[1:]
    return scene


SCENE = one_size(living_room(WALL, 2.5, 60, 120))


def projector(width=192, height=108) -> Beam:
    f = 1.47 * width
    lens = Lens(width, height, f, f, 0.5 * width, 1.1 * height)
    return Beam.from_view(View.toward(lens, (0.9, -3.1, 0.1), (1.1, 0.0, 0.1)))


BEAM = projector()


def shared(split, backend=None, beam=BEAM, scene=SCENE):
    return po.OffAxisRenderer(beam, [WALL], scene, backend).shared(split)


def alone(eye, backend=None, beam=BEAM, scene=SCENE):
    return po.OffAxisRenderer(beam, [WALL], scene, backend).picture(eye)


def along(beam, x, y):
    """Metres along the wall at a pixel's middle. None beside the picture and on its rim, a pixel or two wide."""
    spot = WALL.meet(beam.origin, beam.ray(x + 0.5, y + 0.5))
    u, v = WALL.coordinates(spot)
    rim = 1.5 * WALL.width / beam.width
    return u if rim < u < WALL.width - rim and rim < v < WALL.height - rim else None


def differ(a, b, x, y):
    return max(abs(p - q) for p, q in zip(a.pixel(x, y), b.pixel(x, y)))


# --- the picture --------------------------------------------------------------------------------------------------

@pytest.mark.parametrize("backend", BACKENDS)
def test_each_side_is_the_picture_its_owner_would_have_alone(backend):
    got, left, right = shared(SPLIT, backend), alone(A, backend), alone(B, backend)
    seen = [0, 0]
    for y in range(BEAM.height):
        for x in range(BEAM.width):
            u = along(BEAM, x, y)
            if u is not None and abs(u - SPLIT.seam) > 0.5 * SPLIT.width + 0.03:
                side = u > SPLIT.seam
                assert got.pixel(x, y) == (right if side else left).pixel(x, y)
                seen[side] += 1
    assert min(seen) > 0.24 * BEAM.width * BEAM.height


@pytest.mark.parametrize("backend", BACKENDS)
def test_on_the_seam_each_spot_is_right_for_a_place_between_the_two(backend):
    """Every pixel there is compared with an ordinary picture drawn for its own place."""
    beam = projector(96, 54)
    got = shared(SPLIT, backend, beam)
    bad = checked = 0
    for x in range(30, 66, 3):
        u = along(beam, x, 30)
        assert abs(u - SPLIT.seam) < 0.5 * SPLIT.width
        own = alone(SPLIT.place(u), "numpy" if backend == "cv2" else backend, beam)  # OpenCV's edges are generous
        for y in range(4, 50):
            if along(beam, x, y) is not None:
                checked += 1
                bad += differ(got, own, x, y) > 12
    assert checked > 400 and bad < 0.02 * checked


@pytest.mark.parametrize("backend", [b for b in BACKENDS if b != "python"])
def test_all_ways_of_drawing_agree(backend):
    plain, quick = shared(SPLIT, "python"), shared(SPLIT, backend)
    off = sorted(max(abs(p - q) for p, q in zip(plain.data[k:k + 3], quick.data[k:k + 3]))
                 for k in range(0, len(plain.data), 3))
    assert off[int(0.97 * len(off))] <= 4 and sum(off) / len(off) < 1.5


@pytest.mark.skipif("cv2" not in BACKENDS, reason="needs OpenCV")
@pytest.mark.parametrize("eyes", [(A, B), (B, A)])
def test_the_short_cut_for_large_pictures_shows_the_same(eyes):
    beam, split = projector(960, 540), sw.Split(*eyes, 1.1, 0.8)
    quick, exact = shared(split, "cv2", beam).view.astype(int), shared(split, "numpy", beam).view.astype(int)
    off = abs(quick - exact).max(axis=2)
    assert off.mean() < 0.8 and (off > 24).mean() < 0.01  # the rest are edges, half a pixel generous


def test_two_who_stand_in_one_place_get_the_ordinary_picture():
    assert shared(sw.Split(A, A, 1.1, 0.8), "python").data == alone(A, "python").data
    assert sw.Split(A, A, 1.1, 0.8).one and not SPLIT.one


def column(colour=(255, 255, 255), at=(1.1, 0.0), wide=0.06, normal_to_us=True):
    """A white upright strip on black, ``at`` metres right and behind the wall."""
    right = (1.0, 0.0, 0.0) if normal_to_us else (-1.0, 0.0, 0.0)
    corner = (at[0] - 0.5 * wide * right[0], at[1], 0.2)
    return VirtualScene([Panel("strip", Wall(corner, right, (0.0, 0.0, 1.0), wide, 0.8), Texture(
        Raster(4, 4, fill=colour)))], background=(0, 0, 0))


@pytest.mark.parametrize("eyes", [(A, B), (B, A)])
@pytest.mark.parametrize("behind", [0.4, 2.5])
def test_nothing_behind_the_wall_shows_twice_or_not_at_all(behind, eyes):
    """Also when the two look across each other. The things themselves stand at places all along the wall."""
    split = sw.Split(*eyes, 1.1, sw.seam_width(dist(A, B), 2.4, 2.5))
    beam = projector(240, 135)
    for k in range(7):
        got = shared(split, "python", beam, column(at=(0.5 + 0.2 * k, behind)))
        row = [got.pixel(x, 70)[0] > 128 for x in range(beam.width)]
        pieces = sum(b and not a for a, b in zip(row, row[1:]))
        assert pieces == 1, (k, row)


def test_what_faces_away_is_not_drawn():
    assert max(shared(SPLIT, "python", scene=column(at=(1.1, 0.5), normal_to_us=False)).data) == 0
    assert max(shared(SPLIT, "python", scene=column(at=(1.1, 0.5))).data) == 255


def test_far_things_are_stretched_by_no_more_than_was_allowed():
    for apart in (0.4, 0.8, 1.2):
        eyes = (1.1 - 0.5 * apart, -2.6, 0.9), (1.1 + 0.5 * apart, -2.6, 0.9)
        split = sw.Split(*eyes, 1.1, sw.seam_width(apart, 2.6, 2.5))
        assert two_viewers.stretch(WALL, split, 2.5) == pytest.approx(sw.STRETCH, rel=0.05)


# --- who has which side ---------------------------------------------------------------------------------------------

def viewer(person, at, spot=None, now=0.0, doubt=0.01):
    look = Look(now, at, unit(sub(spot, at)), doubt, 0.0) if spot else None
    half = (0.0315, 0.0, 0.0)
    return wt.Viewer(person, add(at, half), sub(at, half), 0.0, look)


def play(sharing, seconds, people, start=0.0, rate=50):
    """Calls ``people(t)`` for each frame. Returns every split."""
    return [sharing.step(start + k / rate, people(start + k / rate), HOME) for k in range(round(seconds * rate))]


def test_people_side_by_side_have_the_side_before_them():
    s = sw.Sharing(WALL, 2.5)
    last = play(s, 4.0, lambda t: [viewer(7, B), viewer(3, A)])[-1]
    assert s.state == sw.APART and s.owners == (3, 7)
    assert dist(last.left, A) < 1e-3 and dist(last.right, B) < 1e-3
    assert last.seam == pytest.approx(0.5 * (A[0] + B[0])) and 0.3 < last.width < 0.6 * WALL.width + 1e-9


def test_a_good_gaze_counts_for_more_than_the_seat():
    across = lambda t: [viewer(3, A, (1.8, 0.0, 0.6), t), viewer(7, B, (0.4, 0.0, 0.6), t)]  # noqa: E731
    s = sw.Sharing(WALL, 2.5)
    assert dist(play(s, 4.0, across)[-1].left, B) < 1e-3 and s.owners == (7, 3)
    poor = sw.Sharing(WALL, 2.5)  # as from the turn of a head alone
    play(poor, 4.0, lambda t: [viewer(3, A, (1.8, 0.0, 0.6), t, 0.14), viewer(7, B, (0.4, 0.0, 0.6), t, 0.14)])
    assert poor.owners == (3, 7)


def test_two_who_look_at_one_place_get_one_picture_for_the_middle():
    s = sw.Sharing(WALL, 2.5)
    last = play(s, 4.0, lambda t: [viewer(3, A, (1.0, 0.0, 0.6), t), viewer(7, B, (1.1, 0.0, 0.6), t)])[-1]
    assert s.state == sw.TOGETHER and last.one
    assert dist(last.left, scale(add(A, B), 0.5)) < 0.01


def test_a_glance_changes_nothing():
    def people(t):
        spot = (1.7, 0.0, 0.6) if 6.0 < t < 6.6 else (0.4, 0.0, 0.6)
        return [viewer(3, A, spot, t), viewer(7, B, (1.7, 0.0, 0.6), t)]

    s = sw.Sharing(WALL, 2.5)
    play(s, 5.0, people)
    for k, split in enumerate(play(s, 5.0, people, 5.0)):
        assert s.state == sw.APART and dist(split.left, A) < 0.01, k


def moves(splits):
    """The farthest that the place drawn for moves from one frame to the next, anywhere on the wall."""
    return max(dist(a.place(u), b.place(u)) for a, b in zip(splits, splits[1:]) for u in (0.1, 0.6, 1.1, 1.6, 2.1))


def test_nothing_jumps_when_people_come_change_their_minds_and_go():
    def people(t):
        one, other = viewer(3, A, (0.4, 0.0, 0.6), t), viewer(7, B, (1.8, 0.0, 0.6), t)
        if t < 3.0:
            return [one]
        if t < 7.0:
            return [one, other]
        if t < 11.0:  # both look at one thing
            return [one, viewer(7, B, (0.5, 0.0, 0.6), t)]
        if t < 15.0:  # and then across each other
            return [viewer(3, A, (1.9, 0.0, 0.6), t), viewer(7, B, (0.3, 0.0, 0.6), t)]
        return [other] if t < 19.0 else []

    s = sw.Sharing(WALL, 2.5)
    s.step(0.0, people(0.0), HOME)  # the very first picture is drawn for whoever is there
    states, splits = [], []
    for k in range(1, 1150):
        splits.append(s.step(k / 50, people(k / 50), HOME))
        if s.state != (states[-1] if states else None):
            states.append(s.state)
    assert states == [sw.ONE, sw.APART, sw.TOGETHER, sw.APART, sw.ONE, sw.NOBODY]
    assert moves(splits) < 0.08  # metres in a fiftieth of a second: the start of a glide over a metre
    assert dist(splits[-1].left, HOME) < 0.01


def test_someone_who_is_lost_for_a_moment_keeps_their_side():
    def people(t):
        return [viewer(3, A), viewer(7, B)] if not 5.0 < t < 5.8 else [viewer(3, A)]

    s = sw.Sharing(WALL, 2.5)
    play(s, 5.0, people)
    assert all(dist(x.right, B) < 0.01 for x in play(s, 3.0, people, 5.0))


def test_a_third_person_changes_nothing():
    two, three = sw.Sharing(WALL, 2.5), sw.Sharing(WALL, 2.5)
    pair = [viewer(3, A), viewer(7, B)]
    assert play(two, 3.0, lambda t: pair) == play(three, 3.0, lambda t: [*pair, viewer(9, (1.2, -1.5, 0.9))])


def test_the_seam_stays_calm_while_the_eyes_are_measured_badly():
    rng, s = random.Random(4), sw.Sharing(WALL, 2.5)

    def people(t):
        def shaken(p):
            return add(p, (rng.gauss(0.0, 0.005), rng.gauss(0.0, 0.03), rng.gauss(0.0, 0.005)))
        return [viewer(3, shaken(A)), viewer(7, shaken(B))]

    seams = [x.seam for x in play(s, 10.0, people)[150:]]
    assert max(seams) - min(seams) < 0.004


# --- the show ------------------------------------------------------------------------------------------------------

def running(people, traits=wt.INFRARED, **more):
    trackers = [wt.SyntheticTracker(p, traits, (1.1, -0.4, 0.3), k + 1, person=k) for k, p in enumerate(people)]
    small = po.OffAxisRenderer(projector(96, 54), [WALL], SCENE)
    return po.Show(small, two_viewers.Several(*trackers), HOME, divide=True, **more)


def sitting(at):
    half = (0.0315, 0.0, 0.0)
    return lambda t: (add(at, half), sub(at, half), (at[0], 0.5, 0.6))


def test_the_show_divides_the_wall_and_says_so():
    s = running([sitting(A), sitting(B)])
    shown = [s.frame(k / 15) for k in range(50)]
    assert list(dict.fromkeys(x.sharing for x in shown)) == [sw.NOBODY, sw.APART]
    last = shown[-1]
    assert dist(last.split.left, A) < 0.12 and dist(last.split.right, B) < 0.12
    s.fixed = HOME
    held = s.frame(4.0)
    assert held.split is None and held.eye == HOME


def test_both_viewers_in_the_beam_keep_their_eyes_dark():
    """They look back at the projector. Whose side of the picture the light belongs to makes no difference."""
    lens = projector(96, 54).origin
    places = [add(lens, scale(sub(WALL.point(u, 0.62), lens), 0.6)) for u in (0.5, 1.7)]
    s = running([sitting(p) for p in places], wt.WEBCAM)
    s.renderer.scene = VirtualScene([Panel("wall", WALL, Texture(Raster(8, 8, fill=(255, 255, 255))))])
    beam = s.renderer.beam
    seen = False
    for k in range(90):
        shown = s.frame(k / 30)
        if k < 15:
            continue
        seen = seen or shown.sharing == sw.APART
        for p in places:
            for eye in sitting(p)(0.0)[:2]:
                x, y = beam.pixel(eye)
                assert shown.picture.pixel(int(x), int(y)) == (0, 0, 0)
    assert seen


def test_a_divided_wall_goes_with_neither_a_sharp_patch_nor_one_picture_for_all():
    for more in ({"steering": Steering()}, {"for_all": True}):
        with pytest.raises(ValueError, match="divided"):
            running([sitting(A)], **more)
    rig = DemoRig.for_tier("small")
    rig.split = rig.everybody = True
    assert any("split" in x for x in rig.mistakes())
    rig.everybody = False
    assert not rig.mistakes() and rig.show(wt.SyntheticTracker(sitting(A))).divide


# --- the command -----------------------------------------------------------------------------------------------------

@pytest.mark.parametrize("tier, exact, seam, off, one", [
    ("small", 30, 0.72, 2.9, 5.8), ("medium", 32, 0.81, 4.1, 8.3), ("large", 42, 0.62, 2.0, 4.0)])
def test_what_sharing_gives_on_each_cart(tmp_path, tier, exact, seam, off, one):
    said = []
    command = ["simulate", "--split", "--tier", tier, "--seconds", "2.5", "--width", "80", "--out", str(tmp_path)]
    assert demo.main(command, say=said.append) == 0
    text = "\n".join(said)
    assert (tmp_path / "two_viewers.png").stat().st_size > 5000 and "SIMULATED" in text
    got = [float(x) for x in re.findall(r"([\d.]+) (?:% of the wall|m wide, it|degrees for both|for the)", text)]
    assert got == pytest.approx([exact, seam, off, one], abs=0.11)


def test_the_pages_give_these_figures():
    tiers = (ROOT / "procurement" / "TIERS_SML.md").read_text()
    quick = (ROOT / "docs" / "WEEKEND_DEMO_QUICKSTART.md").read_text()
    assert "30, 32 and 42% of the wall" in tiers and "2.9, 4.1 and 2.0 degrees" in tiers
    assert f"{sw.STRETCH:g} times" in tiers and "run --split" in tiers and "run --split" in quick


def test_two_who_sit_in_one_place_are_told_that_it_does_not_work(tmp_path):
    with pytest.raises(RuntimeError, match="together"):
        two_viewers.simulate(DemoRig.for_tier("small"), tmp_path, 1.5, 64, apart=0.1, say=lambda s: None)


def test_the_angle_is_nothing_for_whoever_the_picture_was_drawn_for():
    spot = WALL.point(0.7, 0.6)
    assert two_viewers.off(WALL, A, A, spot, 2.5) < 1e-9
    assert math.degrees(two_viewers.off(WALL, B, A, spot, 2.5)) > 5.0
