"""The set-up file: do the three sizes make sense, are mistakes caught, and does the light stay off when it must?"""

import json
import math

import pytest

from mapping import webcam_eye_tracker as wt
from mapping.lens import Lens, View
from runtime import demo_rig as dr
from runtime.demo_rig import DemoRig


@pytest.fixture(params=dr.TIERS)
def rig(request) -> DemoRig:
    return DemoRig.for_tier(request.param)


def test_every_size_starts_out_possible_and_allowed(rig):
    assert rig.mistakes() == [] and rig.refusals() == []


def test_at_first_the_picture_is_a_little_larger_than_the_marks(rig):
    beam = rig.beam()
    for spot in rig.spots:
        x, y = beam.pixel(rig.wall.point(*spot))
        assert 0.02 * beam.width < x < 0.98 * beam.width
        assert 0.01 * beam.height < y < 0.99 * beam.height


def test_the_lens_stands_where_the_throw_ratio_puts_it():
    small, medium = (DemoRig.for_tier(t) for t in ("small", "medium"))
    assert small.lens[1] == pytest.approx(1.47 * 1.08 * 1.7, abs=0.01)
    assert medium.lens[1] == pytest.approx(0.496 * 1.08 * 2.2, abs=0.01)


def test_the_viewer_sits_behind_the_projector_and_not_in_its_light(rig):
    assert rig.sofa[1] > rig.lens[1] + 0.5
    assert rig.beam().pixel(dr.placed(rig.sofa)) is None


def test_everything_fits_between_floor_and_ceiling(rig):
    mark = dr.TIERS[rig.tier].mark
    assert mark + rig.picture[1] < 2.4  # m, an ordinary ceiling
    assert 0.5 < mark + rig.lens[2] < 1.0  # the lens on a coffee table or a low stand
    assert mark + rig.sofa[2] == pytest.approx(dr.SEATED)
    # The one who sits looks over the projector at the lowest line of the picture.
    share = rig.lens[1] / rig.sofa[1]
    assert share * rig.sofa[2] > rig.lens[2] + 0.1


def test_the_eye_camera_sees_the_sofa_and_the_room_camera_the_marks(rig):
    x, y = rig.view(rig.eye_camera).pixel(dr.placed(rig.sofa))
    assert (x, y) == pytest.approx((0.5 * rig.eye_camera["width"], 0.5 * rig.eye_camera["height"]))
    view = rig.view(rig.room_camera)
    for spot in rig.spots:
        x, y = view.pixel(rig.wall.point(*spot))
        assert 0 < x < view.lens.width and 0 < y < view.lens.height
    assert dr.face_angle(rig) < math.radians(30)


# --- the file -------------------------------------------------------------------------------------------

def test_a_file_comes_back_as_it_was(rig, tmp_path):
    rig.to_pixel = [[1.0, 0.0, 2.0], [0.0, -1.0, 3.0], [0.0, 0.0, 1.0]]
    rig.save(tmp_path / "room.json")
    assert DemoRig.load(tmp_path / "room.json") == rig


@pytest.mark.parametrize("change, words", [
    ({"tier": "huge"}, "tier must be"), ({"tracker": "crystal ball"}, "tracker must be"),
    ({"steer": "wind"}, "steer must be"), ({"finder": "dog"}, "finder must be"),
    ({"projector": "torch"}, "projector must be"), ({"picture": [2.2]}, "picture needs 2 numbers"),
    ({"picture": [220, 124]}, "in metres"), ({"lens": [1.1, 0.0, 0.1]}, "middle number is not 0"),
    ({"guard": "dog"}, "guard must be"),
    ({"pupils": 0.063}, "in millimetres"), ({"draw_width": 12}, "draw_width"), ({"sofa": [1, 2, None]}, "sofa needs"),
    ({"colour": "blue"}, "entries nobody knows: colour")])
def test_mistakes_in_the_file_are_named(change, words, tmp_path):
    DemoRig().save(tmp_path / "room.json")
    raw = json.loads((tmp_path / "room.json").read_text())
    (tmp_path / "room.json").write_text(json.dumps({**raw, **change}))
    with pytest.raises(ValueError, match=words):
        DemoRig.load(tmp_path / "room.json")


def test_a_missing_or_broken_file_says_what_to_do(tmp_path):
    with pytest.raises(ValueError, match="living_room_demo new"):
        DemoRig.load(tmp_path / "none.json")
    (tmp_path / "bad.json").write_text("{")
    with pytest.raises(ValueError, match="not readable"):
        DemoRig.load(tmp_path / "bad.json")
    with pytest.raises(ValueError, match="no tier"):
        DemoRig.for_tier("tiny")


def test_measured_marks_and_projector_are_used():
    rig = DemoRig(marks=[[0.0, 0.0], [1.7, 0.01], [1.69, 0.97], [0.0, 0.956]],
                  custom={"name": "mine", "width": 1280, "height": 720, "throw": 1.2, "offset": 1.0, "lumens": 500.0,
                          "lag": 0.05, "hazard": "RG1", "stated": True})
    assert rig.mistakes() == [] and rig.spots[1] == (1.7, 0.01)
    assert rig.the_projector().name == "mine" and rig.beam().width == 1280
    assert not any("label" in c for c in rig.cautions())


def test_places_are_given_as_a_tape_measures_them():
    assert dr.placed([1.0, 2.5, 0.3]) == (1.0, -2.5, 0.3)
    assert dr.measured(dr.placed([1.0, 2.5, 0.3])) == [1.0, 2.5, 0.3]
    view = View.toward(Lens.from_field(640, 360, 1.0), (1.0, -0.4, 0.2), (1.3, -3.0, 1.1))
    rig = DemoRig()
    again = rig.view({**rig.eye_camera, **dr.camera_entry(view)})
    assert again.origin == pytest.approx(view.origin)
    for a, b in zip(again.axes, view.axes):
        assert a == pytest.approx(b, abs=1e-5)


def test_a_measured_lens_replaces_the_data_sheet():
    rig = DemoRig()
    lens = Lens(1280, 720, 900.0, 905.0, 650.0, 355.0, -0.05, 0.01)
    assert rig.view({**rig.eye_camera, "lens": lens.__dict__}).lens == lens


# --- light that could harm ------------------------------------------------------------------------------------

def strong(**changes) -> DemoRig:
    rig = DemoRig(**changes)
    rig.custom = {**dr.SMALL_PROJECTOR.__dict__, "name": "a bright laser", "hazard": "Class 3B", "stated": True}
    return rig


def test_a_webcam_may_not_guard_eyes_from_a_strong_laser():
    rig = strong(tracker="infrared", guard="webcam", interlock=True)
    assert len(rig.refusals()) == 1 and "too slow" in rig.refusals()[0]
    with pytest.raises(PermissionError, match="Class 3B"):
        rig.show(wt.SyntheticTracker(lambda t: None))


def test_software_alone_may_not_guard_them_either():
    assert "interlock" in strong(tracker="infrared", guard="infrared").refusals()[0]
    rig = strong(tracker="webcam", guard="infrared", interlock=True)
    assert rig.refusals() == []
    assert rig.show(wt.SyntheticTracker(lambda t: None, wt.INFRARED)).waiting == 0.0  # nobody seen: no light at all


def test_a_tracker_that_looks_the_other_way_is_no_guard():
    """It sees who faces the wall. Whoever looks into the light shows it the back of the head."""
    rig = strong(tracker="infrared", interlock=True)
    assert "No camera looks along the beam" in rig.refusals()[0]
    assert "stay behind the projector" in " ".join(DemoRig().cautions()).lower()
    assert "along the beam" not in " ".join(DemoRig(guard="webcam").cautions())


def test_a_class_nobody_has_heard_of_is_refused():
    rig = DemoRig()
    rig.custom = {**dr.SMALL_PROJECTOR.__dict__, "hazard": "probably fine"}
    assert "read the label" in rig.refusals()[0]


def test_what_is_not_known_is_said(rig):
    text = " ".join(rig.cautions())
    assert "no maker's page found" in text and "Read the label" in text  # true of all three on 2026-12-30
    assert "delays are assumed" in text and "align or scan" in text
    rig.camera_delay, rig.projector_lag, rig.to_pixel = 0.05, 0.02, [[1, 0, 0], [0, 1, 0], [0, 0, 1]]
    text = " ".join(rig.cautions())
    assert "delays" not in text and "align" not in text


# --- two eye cameras -------------------------------------------------------------------------------------------

def test_a_pair_of_webcams_needs_to_be_told_about_the_second():
    rig = DemoRig(tracker="webcam pair")
    assert len(rig.mistakes()) == 1 and "second" in rig.mistakes()[0]
    rig.eye_camera["second"] = {"index": 1, "at": [1.4, 0.4, -0.2]}
    assert rig.mistakes() == []
    rig.guard = "webcam pair"
    assert "room_camera" in rig.mistakes()[0]
    assert DemoRig(tracker="stereo camera").mistakes() == []  # that one is a single box


def test_the_second_camera_is_like_the_first_in_all_it_does_not_say():
    rig = DemoRig(tracker="webcam pair")
    rig.eye_camera |= {"second": {"index": 1, "at": [1.4, 0.4, -0.2]}, "axes": [[1, 0, 0], [0, 0, -1], [0, -1, 0]],
                       "lens": {}}
    other = rig.second(rig.eye_camera)
    assert (other["width"], other["field"], other["index"]) == (1280, 78.0, 1)
    assert other["toward"] == rig.eye_camera["toward"] and "axes" not in other and "lens" not in other
    assert rig.second({**rig.eye_camera, "second": {"axes": [[1, 0, 0]]}})["axes"] == [[1, 0, 0]]


def test_a_camera_that_says_when_it_looked_needs_no_margin():
    plain, told = DemoRig(tracker="infrared"), DemoRig(tracker="stereo camera", camera_delay=0.09)
    assert plain.delay() == pytest.approx(wt.INFRARED.delay + dr.UNMEASURED)
    assert told.delay() == wt.STEREO.delay  # and what was once measured for a webcam does not count
    assert "with 30 ms on top" in " ".join(plain.cautions()) and "on top" not in " ".join(told.cautions())


# --- another tracker is one word ------------------------------------------------------------------------------

def test_from_a_webcam_to_an_infrared_tracker_is_one_word(tmp_path):
    file = tmp_path / "room.json"
    DemoRig.for_tier("small").save(file)
    before = DemoRig.load(file)
    text = file.read_text()
    assert text.count('"tracker": "webcam 60"') == 1
    file.write_text(text.replace('"tracker": "webcam 60"', '"tracker": "infrared"'))
    after = DemoRig.load(file)

    def stands(t):
        # In the beam, half way to the wall, where a dark patch is needed.
        return (0.88, -1.35, 0.2), (0.82, -1.35, 0.2), (0.85, 0.0, 0.5)

    frames = []
    for rig in (before, after):
        rig.draw_width = 64
        show = rig.show(wt.open_tracker("synthetic", path=stands, traits=rig.traits(),
                                        seen_from=dr.placed(rig.eye_camera["at"])))
        frames.append(show.frame(1.5))
    slow, quick = frames
    assert after.traits().late < before.traits().late
    assert 0.0 < quick.dark < slow.dark
    assert math.dist(slow.eye, quick.eye) < 0.08


def test_until_it_is_measured_the_delay_has_a_margin():
    rig = DemoRig(tracker="webcam")
    assert rig.delay() == pytest.approx(0.060 + dr.UNMEASURED) and rig.traits().delay == rig.delay()
    rig.camera_delay = 0.071
    assert rig.traits().delay == 0.071


def test_less_is_drawn_than_the_projector_has(rig):
    small = rig.renderer().beam
    assert small.width == 1280 and small.height == 720
    a, b = rig.beam().pixel((1.0, 0.0, 0.5)), small.pixel((1.0, 0.0, 0.5))
    k = rig.the_projector().width / 1280
    assert (b[0] * k, b[1] * k) == pytest.approx(a)
