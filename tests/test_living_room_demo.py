"""The demo from the command line, every step of it, with a made-up room behind the real program."""

import json
import math
import sys
import xml.etree.ElementTree as ET
from dataclasses import replace

import pytest

from demos import living_room_demo as demo
from demos import steps
from demos.gear import MadeUpGear, MadeUpScreen, passer, stroll, tracker_for
from demos.shade import before, in_shade, standing, taken
from demos.showcase.stage import missing as stage_missing
from mapping import structured_light_live as sl
from mapping import webcam_eye_tracker as wt
from mapping.adapters import osc
from mapping.foveated_renderer import Steering
from mapping.homography import apply
from mapping.lens import Lens, View, turned_by
from mapping.projector_output import Latest
from mapping.raster import Raster
from runtime.demo_rig import SMALL_PROJECTOR, DemoRig, placed
from sim.vec import dist, sub

TINY = {**SMALL_PROJECTOR.__dict__, "name": "small for tests", "width": 160, "height": 90}


def room(**changes) -> DemoRig:
    rig = DemoRig.for_tier("small")
    rig.custom, rig.draw_width = dict(TINY), 64
    for name, value in changes.items():
        setattr(rig, name, value)
    return rig


@pytest.fixture
def file(tmp_path):
    room().save(tmp_path / "room.json")
    return tmp_path / "room.json"


class Heard(list):
    """Keeps what the program says."""

    def __call__(self, text):
        self.append(text)

    @property
    def all(self):
        return "\n".join(self)


def play(file, *words, gear=None):
    heard = Heard()
    code = demo.main(["--rig", str(file), *words], gear or MadeUpGear(DemoRig.load(file)), heard)
    return code, heard.all


# --- starting -----------------------------------------------------------------------------------------------

def test_help_lists_every_command(capsys):
    with pytest.raises(SystemExit) as end:
        demo.main(["--help"])
    assert end.value.code == 0
    text = capsys.readouterr().out
    for command in ("simulate", "doctor", "models", "new", "align", "tags", "scan", "check", "lag", "stand", "run",
                    "foveate"):
        assert f"living_room_demo {command}" in text


def test_new_writes_a_file_and_never_over_an_old_one(tmp_path):
    file, gear = tmp_path / "room.json", MadeUpGear(room())
    code, text = play_new(file, gear, "--tier", "medium", "--width", "2.0")
    assert code == 0 and "2.00 m apart across, 1.12 m up" in text and "1.07 m from the wall" in text
    assert "1.05 m above the floor" in text
    assert DemoRig.load(file).tier == "medium"
    code, text = play_new(file, gear)
    assert code == 2 and "there already" in text and DemoRig.load(file).tier == "medium"


def play_new(file, gear, *words):
    heard = Heard()
    return demo.main(["--rig", str(file), "new", *words], gear, heard), heard.all


def test_the_doctor_names_what_is_missing(file, tmp_path, monkeypatch):
    monkeypatch.setenv("TECHNOSTAFF_MODELS", str(tmp_path / "none"))
    code, text = play(file, "doctor")
    assert code == 1 and "MISSING face finder yunet" in text and "living_room_demo models" in text
    assert "-       face finder mediapipe" in text  # not needed for this set-up
    assert "ok      projector: display 1" in text and "delays are assumed" in text
    code, text = play_doctor(tmp_path / "other.json")
    assert code == 1 and "living_room_demo new" in text


def play_doctor(file):
    heard = Heard()
    return demo.main(["--rig", str(file), "doctor"], MadeUpGear(room()), heard), heard.all


def test_commands_without_a_set_up_file_say_how_to_get_one(tmp_path):
    heard = Heard()
    assert demo.main(["--rig", str(tmp_path / "none.json"), "run"], MadeUpGear(room()), heard) == 2
    assert "living_room_demo new" in heard.all


# --- setting up by hand ----------------------------------------------------------------------------------------

def test_arrow_keys_steer_the_cross_onto_the_marks(file):
    gear = MadeUpGear(DemoRig.load(file))
    pins = sl.CornerPins(160, 90, room().spots)
    keys = []
    for k, spot in enumerate(room().spots):
        goal, at = gear.beam.pixel(gear.wall.point(*spot)), pins.pins[k]
        dx, dy = (round(g - a) for g, a in zip(goal, at))
        keys += (["f"] * 2 if k == 0 else [])  # from the widest step to the finest
        keys += ["right" if dx > 0 else "left"] * abs(dx) + ["down" if dy > 0 else "up"] * abs(dy) + ["enter"]
    gear.lit.keys = keys
    code, text = play(file, "align", gear=gear)
    assert code == 0 and "updated" in text
    rig = DemoRig.load(file)
    middle = (0.85, 0.5)
    assert math.dist(apply(rig.beam().wall_to_pixel(rig.wall), middle),
                     apply(gear.beam.wall_to_pixel(rig.wall), middle)) < 0.8  # whole pixels only


def test_align_starts_from_the_last_time_and_can_go_back(file):
    gear = MadeUpGear(DemoRig.load(file))
    rig = room()
    rig.to_pixel = [list(row) for row in gear.beam.wall_to_pixel(rig.wall)]
    rig.save(file)
    gear.lit.keys = ["enter", "b", "enter", "enter", "enter", "enter"]
    assert play(file, "align", gear=gear)[0] == 0
    again = DemoRig.load(file)
    assert math.dist(apply(again.beam().wall_to_pixel(rig.wall), (1.0, 0.5)),
                     apply(gear.beam.wall_to_pixel(rig.wall), (1.0, 0.5))) < 1e-6


def test_escape_leaves_the_file_alone(file):
    gear = MadeUpGear(DemoRig.load(file))
    before = file.read_text()
    gear.lit.keys = ["right", "enter", "escape"]
    code, text = play(file, "align", gear=gear)
    assert code == 1 and "Nothing was changed" in text and file.read_text() == before


def test_the_grid_agrees_with_a_tape_measure(file):
    rig = room()
    renderer = rig.renderer()
    renderer.scene = steps.grid_scene(rig)
    beam = renderer.beam.scaled(640, 360)
    renderer.beam = beam
    picture = renderer.picture(placed(rig.sofa))
    # On a bright line 0.5 m and 1.0 m from the left, between them on nothing.
    for u, bright in ((0.5, True), (1.0, True), (0.55, False), (1.45, False)):
        x, y = beam.pixel(rig.wall.point(u, 0.45))
        row = [max(picture.pixel(int(x) + k, int(y))) for k in range(-1, 2)]
        assert (max(row) > 120) == bright, u
    gear = MadeUpGear(rig)
    gear.lit.keys = ["", "", "x"]
    assert play(file, "check", gear=gear)[0] == 0


# --- setting up with a camera -----------------------------------------------------------------------------------

def test_a_scan_finds_projector_and_camera_and_writes_the_room(file, tmp_path):
    gear = MadeUpGear(DemoRig.load(file), size=(160, 90))
    code, text = play(file, "scan", "--mesh", str(tmp_path / "room.obj"), gear=gear)
    assert code == 0, text
    rig = DemoRig.load(file)
    for spot in ((0.2, 0.2), (0.85, 0.5), (1.5, 0.8)):
        lit = apply(rig.beam().wall_to_pixel(rig.wall), spot)
        back = gear.wall.coordinates(gear.wall.meet(gear.beam.origin, gear.beam.ray(*lit)))
        assert math.dist(back, spot) < 0.012  # a projector pixel is 15 mm wide here
    view = rig.view(rig.room_camera)
    assert "100 % of them on one flat wall" in text and "note: " not in text and '"guard": "webcam"' in text
    assert (tmp_path / "room.obj").read_text().count("\nf ") > 300
    assert turned_by(view.axes, gear.view.axes) < math.radians(0.2)
    assert dist(view.origin, gear.view.origin) < 0.01


def test_a_mark_outside_the_light_is_noticed(file):
    gear = MadeUpGear(DemoRig.load(file), askew=0.06, size=(160, 90))
    code, text = play(file, "scan", gear=gear)
    assert code == 2 and "does not reach one of the marks" in text
    assert DemoRig.load(file).to_pixel is None


def test_a_missing_tag_is_named(file):
    class Three(MadeUpGear):
        def tags(self, picture):
            return {k: v for k, v in super().tags(picture).items() if k != 2}

    code, text = play(file, "scan", gear=Three(DemoRig.load(file)))
    assert code == 2 and "upper right mark" in text and "align" in text


def test_a_wrongly_taped_lens_is_noticed():
    got = steps.Scanned(1000, 0.80, 0.4, 2.4)
    remarks = " ".join(got.remarks(1.47))
    assert "80 %" in remarks and "measure the lens again" in remarks
    assert steps.Scanned(1000, 0.99, 0.4, 1.55).remarks(1.47) == []


def test_the_delay_is_measured_from_a_flicker(file):
    gear = MadeUpGear(DemoRig.load(file), size=(32, 18), screen_lag=0.041, camera_lag=0.052)
    code, text = play(file, "lag", gear=gear)
    assert code == 0, text
    rig = DemoRig.load(file)
    assert rig.camera_delay + rig.projector_lag == pytest.approx(0.093, abs=0.012)  # a picture takes 17 ms
    assert rig.projector_lag == pytest.approx(SMALL_PROJECTOR.lag) and "delays" not in " ".join(rig.cautions())


def test_a_camera_that_does_not_see_the_flicker_is_noticed(file):
    gear = MadeUpGear(DemoRig.load(file), size=(16, 9))
    gear.view = type(gear.view).toward(gear.view.lens, gear.view.origin, (gear.view.origin[0], -9.0, 1.0))
    code, text = play(file, "lag", gear=gear)
    assert code == 2 and "camera" in text


class Portrait(MadeUpGear):
    """A made-up viewer in front of the eye camera, and a finder that sees their face perfectly."""

    def __init__(self, rig, true_view, eyes, pupils=0.063):
        super().__init__(rig, size=(16, 9))
        self.true_view, self.eyes, self.pupils, self.faces = true_view, eyes, pupils, true_view.origin

    def finder(self, name, quick=False):
        view, size = self.true_view, self.pupils / wt.SPAN

        def find(picture):
            x, y, z = self.eyes(self.now())
            out = sub(self.faces, (x, y, z))  # the face is turned to the camera
            across = (-out[1], out[0], 0.0)
            n = math.hypot(*across)
            left = (across[0] / n, across[1] / n, 0.0)
            m = math.hypot(*out)
            ahead = tuple(c / m for c in out)
            up = (ahead[1] * left[2] - ahead[2] * left[1], ahead[2] * left[0] - ahead[0] * left[2],
                  ahead[0] * left[1] - ahead[1] * left[0])
            middle = wt.HEAD["right eye"]
            marks = {}
            for spot, (a, b, c) in wt.HEAD.items():
                b, c = b - middle[1], c - middle[2]
                place = tuple(p + size * (a * left[k] + b * up[k] + c * ahead[k]) for k, p in enumerate((x, y, z)))
                px, py = view.pixel(place)
                marks[spot] = (px * picture.width / view.lens.width, py * picture.height / view.lens.height)
            return [wt.Face(marks)]

        return find


@pytest.mark.parametrize("at", [None, ["0.35,3.2,0.60", "1.35,3.6,0.60"]])  # the usual places; the quickstart's
def test_standing_on_two_marks_shows_where_the_eye_camera_faces(file, at):
    rig = DemoRig.load(file)
    true = rig.view({**rig.eye_camera, "toward": [1.20, 3.3, 0.35]})  # eight degrees off, and nobody knows
    spots = demo.places(at, rig)
    gear = Portrait(rig, true, lambda t: spots[0] if t < 6.5 else spots[1], pupils=0.066)
    code, text = play(file, "stand", *(w for spot in at or () for w in ("--at", spot)), gear=gear)
    assert code == 0, text
    after = DemoRig.load(file)
    assert turned_by(rig.view(rig.eye_camera).axes, true.axes) > math.radians(7)
    assert turned_by(after.view(after.eye_camera).axes, true.axes) < math.radians(0.3)
    assert after.pupils == pytest.approx(66.0, abs=0.5)


class TwoEyed(Portrait):
    """The same viewer before two eye cameras: two webcams, or one box that knows how its two stand."""

    def __init__(self, rig, views, eyes, pupils=0.063):
        super().__init__(rig, views[0], eyes, pupils)
        self.true_views, self.asked, self.boxes = views, 0, []

    def finder(self, name, quick=False):
        self.true_view = self.true_views[self.asked % 2]
        self.asked += 1
        return super().finder(name)

    def pair(self, entry):
        self.boxes.append(Box(self, entry))
        return self.boxes[-1]


class Box:
    """Stands in for a stereo camera: two pictures of the same moment, and the camera says which."""

    exposed, closed = True, False

    def __init__(self, gear, entry):
        self.gear, self.camera, self.entry = gear, gear.camera(entry), entry

    def newest(self):
        t, picture = self.camera.newest()
        return ((t - self.gear.camera_lag, picture),) * 2

    def views(self, left):
        a, b = self.gear.true_views
        step = sub(b.origin, a.origin)
        at = tuple(sum(p * q for p, q in zip(step, axis)) for axis in a.axes)
        return left, View(left.lens, left.place(at), left.axes)

    def close(self):
        self.closed = True


def beside(view, step):
    """A second camera to the right of the first, looking the same way."""
    return View(view.lens, view.place((step, 0.0, 0.0)), view.axes)


SECOND = {"index": 1, "at": [1.35, 0.4, -0.203]}  # half a metre to the right of the first, along the wall


@pytest.mark.parametrize("name", ["stereo camera", "webcam pair"])
def test_a_pair_places_somebody_whose_pupils_nobody_has_measured(name):
    rig = room(tracker=name)
    first = rig.view(rig.eye_camera)
    rig.eye_camera["second"] = SECOND
    views = (first, beside(first, 0.075)) if name == "stereo camera" else (first, rig.view(rig.second(rig.eye_camera)))
    gear = TwoEyed(rig, views, lambda t: placed(rig.sofa), pupils=0.068)
    tracker = tracker_for(rig, gear)
    seen = []
    for _ in range(40):
        gear.wait(1 / 30)
        seen += tracker.poll(gear.now())
    assert len(seen) == 40 and dist(seen[-1].middle, placed(rig.sofa)) < 0.03  # one webcam: 22 cm
    assert tracker.traits.delay == rig.delay()
    age = gear.now() - seen[-1].time
    assert age == pytest.approx(gear.camera_lag if name == "stereo camera" else rig.delay(), abs=0.018)


@pytest.mark.parametrize("name", ["stereo camera", "webcam pair"])
def test_standing_on_two_marks_shows_where_both_eye_cameras_face(file, name):
    rig = DemoRig.load(file)
    rig.tracker = name
    rig.eye_camera["second"] = SECOND
    rig.save(file)
    first = rig.view({**rig.eye_camera, "toward": [1.20, 3.3, 0.35]})
    other = beside(first, 0.075)
    if name == "webcam pair":
        other = rig.view({**rig.second(rig.eye_camera), "toward": [0.7, 3.3, 0.2]})
    spots = demo.places(None, rig)
    gear = TwoEyed(rig, (first, other), lambda t: spots[0] if t < 6.5 else spots[1], pupils=0.066)
    code, text = play(file, "stand", gear=gear)
    assert code == 0, text
    after = DemoRig.load(file)
    assert turned_by(after.view(after.eye_camera).axes, first.axes) < math.radians(0.3)
    assert after.pupils == pytest.approx(66.0, abs=0.5)
    if name == "webcam pair":
        assert turned_by(after.view(after.second(after.eye_camera)).axes, other.axes) < math.radians(0.3)
    else:
        assert after.eye_camera["second"] == SECOND and gear.boxes[0].closed


def test_two_webcams_that_disagree_about_the_distance_are_not_believed(file):
    """The second one's angle of view is wrong in the file, so its viewer stands somewhere else."""
    rig = DemoRig.load(file)
    rig.tracker, rig.eye_camera["second"] = "webcam pair", {**SECOND, "field": 60.0}
    rig.save(file)
    true = {**rig.second(rig.eye_camera), "field": 78.0}
    spots = demo.places(None, rig)
    gear = TwoEyed(rig, (rig.view(rig.eye_camera), rig.view(true)), lambda t: spots[0] if t < 6.5 else spots[1])
    code, text = play(file, "stand", gear=gear)
    assert code == 2 and "distances differ by" in text and "axes" not in DemoRig.load(file).eye_camera


def test_a_camera_that_says_when_it_looked_measures_the_projector_alone(file):
    rig = DemoRig.load(file)
    rig.tracker = "stereo camera"
    rig.save(file)
    view = rig.view(rig.eye_camera)
    gear = TwoEyed(rig, (view, beside(view, 0.075)), lambda t: placed(rig.sofa))
    gear.size, gear.camera_lag, gear.lit = (32, 18), 0.052, MadeUpScreen(160, 90, gear.now, 0.041)
    gear.lit.keys = []
    gear.view = View(gear.view.lens.scaled(32, 18), gear.view.origin, gear.view.axes)
    code, text = play(file, "lag", gear=gear)
    assert code == 0, text
    after = DemoRig.load(file)
    assert after.projector_lag == pytest.approx(0.041, abs=0.012) and after.camera_delay is None
    assert "delays" not in " ".join(after.cautions())


def test_the_doctor_asks_for_the_cameras_library_without_loading_it(file, monkeypatch):
    monkeypatch.delitem(sys.modules, "pyrealsense2", raising=False)  # another file's tests may have loaded it
    rig = DemoRig.load(file)
    rig.tracker = "stereo camera"
    rig.save(file)
    _, text = play(file, "doctor")
    assert "requirements-stereo.txt" in text and "pyrealsense2" not in sys.modules


def test_places_to_stand_are_read_as_a_tape_gives_them():
    assert demo.places(["0.6,2.6,1.5"], room()) == [(0.6, -2.6, 1.5)]
    with pytest.raises(ValueError, match="three numbers"):
        demo.places(["0.6;2.6"], room())


# --- the demo ---------------------------------------------------------------------------------------------------

def test_the_demo_runs_with_a_webcam_from_end_to_end(file, tmp_path):
    """The whole chain but the glass: camera, finder, head, prediction, picture, window."""
    rig = DemoRig.load(file)
    walk = stroll(rig)
    gear = Portrait(rig, rig.view(rig.eye_camera), lambda t: tuple(0.5 * (a + b) for a, b in zip(*walk(t)[:2])))
    code, text = play(file, "run", "--seconds", "5.5", "--rate", "10", "--png", str(tmp_path / "png"), "--every", "20",
                      gear=gear)
    assert code == 0, text
    assert "10 a second" in text and "viewer 3.1 m away" in text and "note: delays are assumed" in text
    assert len(list((tmp_path / "png").glob("*.png"))) == 3
    assert gear.lit.shown[-1][1].width == 64


def test_the_camera_beside_the_projector_darkens_the_picture_for_whoever_looks_into_it(file):
    """The eye camera sees nobody. The guard sees a face in the beam, and its light goes out."""
    rig = DemoRig.load(file)
    rig.guard = "webcam"
    rig.save(file)
    face = passer(rig)(0.0)
    middle = tuple(0.5 * (a + b) for a, b in zip(*face[:2]))

    class Two(Portrait):
        asked = 0

        def finder(self, name, quick=False):
            self.asked += 1
            return super().finder(name) if self.asked == 2 else lambda picture: []

    gear = Two(rig, rig.view(rig.room_camera), lambda t: middle)
    assert play(file, "run", "--seconds", "1.5", "--rate", "10", gear=gear)[0] == 0
    beam = rig.renderer().beam
    for eye in face[:2]:
        x, y = beam.pixel(eye)
        assert max(gear.lit.shown[-1][1].pixel(int(x), int(y))) == 0
    rig.guard = None
    rig.save(file)
    gear = Two(rig, rig.view(rig.room_camera), lambda t: middle)
    assert play(file, "run", "--seconds", "1.5", "--rate", "10", gear=gear)[0] == 0
    assert max(gear.lit.shown[-1][1].pixel(int(x), int(y))) > 0


@pytest.mark.parametrize("tracker", ["webcam", "infrared"])
def test_the_set_up_file_chooses_the_tracker(tracker):
    rig = room(tracker=tracker)
    gear = Portrait(rig, rig.view(rig.eye_camera), lambda t: placed(rig.sofa))
    got = tracker_for(rig, gear)
    gear.wait(1.0)
    seen = got.poll(gear.now())
    assert got.traits.guards == (tracker == "infrared") and got.traits.delay == rig.delay()
    assert dist(seen[0].middle, placed(rig.sofa)) < 0.03


def test_a_strong_projector_is_never_switched_on_with_a_webcam(file):
    rig = room()
    rig.custom["hazard"] = "Class 4"
    rig.save(file)
    for command in ("run", "align", "check", "lag", "scan", "stand"):
        gear = MadeUpGear(rig)
        code, text = play(file, command, gear=gear)
        assert code == 2 and "Class 4" in text and gear.lit.shown == []


def test_other_programs_get_the_same_frames(file):
    listener = osc.Receiver(0)
    code, _ = play(file, "run", "--tracker", "synthetic", "--seconds", "0.4", "--rate", "10", "--no-window", "--osc",
                   f"127.0.0.1:{listener.port}")
    got = [address for address, _ in listener.poll()]
    listener.close()
    assert code == 0 and got.count("/technostaff/eye") == 4 and "/technostaff/warp/0" in got


def stage(**changes):
    rig = room(**changes)
    gear = MadeUpGear(rig)
    show = rig.show(tracker_for(room(tracker="synthetic"), gear))
    gear.lit.keys = []
    return demo.Director(show, rig, gear.lit, Heard()), gear


def play_keys(director, gear, seconds, rate=20):
    for _ in range(round(seconds * rate)):
        director.each(gear.now(), director.show.frame(gear.now()))
        gear.wait(1 / rate)


def test_keys_change_the_show_while_it_runs():
    d, gear = stage()
    play_keys(d, gear, 1.0)
    gear.lit.keys = ["s"]
    play_keys(d, gear, 0.1)
    assert isinstance(d.show.steering, Steering) and d.show.steering.mode == "hybrid"
    gear.lit.keys = ["g"]
    play_keys(d, gear, 0.1)
    assert d.show.steering.mode == "gaze"
    gear.lit.keys = [" "]
    play_keys(d, gear, 0.1)
    held = d.show.fixed
    play_keys(d, gear, 1.0)
    assert held and d.show.frame(gear.now()).eye == held
    assert d.show.audience.dark(gear.now(), 0.05, d.show.renderer.beam.origin)  # eyes are followed all the same
    gear.lit.keys = [" ", "s"]
    play_keys(d, gear, 0.1)
    assert d.show.fixed is None and d.show.steering is None
    gear.lit.keys = ["escape"]
    assert d.each(gear.now(), d.show.frame(gear.now())) is True


def test_a_look_at_the_cross_corrects_the_gaze():
    d, gear = stage()
    play_keys(d, gear, 1.0)
    scene = d.show.renderer.scene
    before = len(scene.solids)
    gear.lit.keys = ["c"]
    play_keys(d, gear, 0.2)
    assert len(scene.solids) == before + 1
    play_keys(d, gear, 2.0)
    assert len(scene.solids) == before and "corrected from" in d.say.all
    assert d.show.steering._trim is not None


def test_the_cross_goes_away_if_nobody_looks():
    d, gear = stage()
    d.show.tracker.poll = lambda now: []
    gear.lit.keys = ["c"]
    play_keys(d, gear, 2.2)
    assert "not seen for long enough" in d.say.all and d.cross_since is None


# --- without hardware --------------------------------------------------------------------------------------------

def test_the_simulation_goes_through_the_whole_afternoon(tmp_path):
    heard = Heard()
    code = demo.main(["simulate", "--out", str(tmp_path), "--seconds", "1.5", "--width", "64"], None, heard)
    assert code == 0 and heard[0].startswith("SIMULATED")
    for name in ("walk.png", "in_the_beam.png", "own_shadow.png"):
        assert (tmp_path / name).read_bytes()[:4] == b"\x89PNG"
    assert "sees their own shadow" in heard.all


def test_tracking_is_worth_it(tmp_path):
    got = demo.simulate(DemoRig.for_tier("small"), tmp_path, 5.0, 64, say=Heard())
    assert got["scan_mm"] < 5.0
    assert got["dark"] == 0.0 and 0.2 < got["dark_in_beam"] < 0.8
    assert got["eye_cm"] < 5.0 < 0.2 * got["untracked_cm"]
    assert 0.2 < got["shade"] < 0.6


def test_two_projectors_make_one_picture(tmp_path):
    got = demo.foveate(tmp_path, seconds=1.0, width=160, every=15, say=Heard())
    rows = (tmp_path / "mirror.csv").read_text().splitlines()
    assert len(rows) == 31 and got["on_target"] > 0.4
    assert {p.name for p in tmp_path.iterdir()} == {
        "mirror.csv", "sheet.png", *(f"{n}_{k:04d}.png" for n in ("wide", "narrow", "wall") for k in (0, 15))}


def test_the_viewer_sees_straight_lines_where_the_scene_has_them():
    """A white picture on the wall, looked at from the side: only the wall is lit."""
    rig = room()
    beam = rig.renderer().beam
    seen = demo.as_seen(beam, rig.wall, Raster(beam.width, beam.height, fill=(255, 255, 255)), (1.7, -2.4, 0.6), 160)
    lit = sum(v > 200 for v in seen.data[::3]) / (160 * 90)
    assert 0.2 < lit < 0.8 and seen.pixel(1, 1) == (26, 24, 22)


# --- whoever stands in the light throws a shadow -----------------------------------------------------------------

FLOOR = -1.0  # m: the small rig's lower marks are a metre above it
IN_THE_LIGHT, BESIDE, BEHIND = (1.10, -0.90, 0.50), (-0.20, -1.60, 0.50), (0.60, -3.20, 0.50)  # eyes
SIDE = (3.2, -3.9, 0.95)  # a camera at the side of the room


def somebody(eye, at=None):
    """Their body, with the eyes on the picture or on another place."""
    return standing(eye, sub(at or (0.85, 0.0, 0.48), eye), FLOOR)


def spots_of(rig, beam, body, seen_from=None):
    """Spots all over the picture: those that the body keeps the light from, and those that are well clear of it. With
    ``seen_from`` only those that can be seen from there, past the body."""
    dark, lit = [], []
    for i in range(1, 34):
        for j in range(1, 19):
            spot = (0.05 * i, 0.0, 0.05 * j)
            if seen_from and in_shade(seen_from, spot, body) > -0.05:
                continue
            deep = in_shade(beam.origin, spot, body)
            dark += [spot] * (deep > 0.02)
            lit += [spot] * (deep < -0.03)
    return dark, lit


def test_whoever_stands_in_the_light_sees_their_own_shadow():
    """The film showed the whole picture to somebody whose back was in the way of it (#102)."""
    rig = room()
    beam, body = rig.renderer().beam, somebody(IN_THE_LIGHT)
    dark, lit = spots_of(rig, beam, body)
    assert len(dark) > 100 and len(lit) > 250
    fine, sent = beam.scaled(640, 360), Raster(640, 360, fill=(255, 255, 255))
    for eye in (IN_THE_LIGHT, SIDE):  # their own eyes, and somebody else's
        picture = demo.as_seen(fine, rig.wall, sent, eye, 640, 100.0, body)
        whole = demo.as_seen(fine, rig.wall, sent, eye, 640, 100.0)
        view = View.toward(Lens.from_field(640, 360, math.radians(100.0)), eye, rig.wall.point(0.85, 0.478))
        for spots, tone in ((dark, 0), (lit, 255)):
            for spot in spots:
                x, y = view.pixel(spot)
                if 0 <= x < 640 and 0 <= y < 360:
                    assert picture.pixel(int(x), int(y)) == (tone,) * 3, (eye, spot)
                    assert whole.pixel(int(x), int(y)) == (255,) * 3


def test_a_shadow_has_the_place_and_the_shape_of_the_body():
    """The lens is low. So a shadow is larger than the body, and higher up the wall."""
    rig = room()
    beam = rig.renderer().beam
    lens, body = beam.origin, somebody(IN_THE_LIGHT)
    far = -lens[1] / (IN_THE_LIGHT[1] - lens[1])
    head = tuple(lens[i] + far * ((IN_THE_LIGHT[i], IN_THE_LIGHT[1] - 0.088, 0.50)[i] - lens[i]) for i in range(3))
    across = [in_shade(lens, (head[0] + 0.01 * k, 0.0, head[2]), body) > 0.0 for k in range(-40, 41)]
    assert across[40] and 0.15 * far < 0.01 * sum(across) < 0.22 * far, "a head's width"
    lower = [in_shade(lens, (head[0] + 0.01 * k, 0.0, head[2] - 0.40 * far), body) > 0.0 for k in range(-60, 61)]
    assert 0.35 * far < 0.01 * sum(lower) < 0.55 * far, "and shoulders, with the arms"
    smaller = standing((1.10, -0.90, 0.20), (0.0, 1.0, 0.0), FLOOR)
    assert taken(beam, smaller) < taken(beam, body)


def test_no_shadow_beside_the_light_or_behind_the_projector():
    rig = room()
    beam = rig.renderer().beam
    sent = Raster(beam.width, beam.height, fill=(255, 255, 255))
    assert taken(beam, somebody(IN_THE_LIGHT)) > 0.2
    for eye in (BESIDE, BEHIND):
        body = somebody(eye)
        assert taken(beam, body) == 0.0
        assert demo.as_seen(beam, rig.wall, sent, eye, body=body).data == demo.as_seen(beam, rig.wall, sent, eye).data
    assert before(beam, somebody(BEHIND)) == []


@pytest.mark.skipif(stage_missing() is not None, reason=str(stage_missing()))
@pytest.mark.parametrize("looks_at", ["wall", "lens"])
def test_both_photographs_of_the_film_have_the_shadow_where_the_body_is(looks_at):
    """Through their eyes and from the side of the room: one shadow, and it is where the sum in plain Python has it."""
    from demos.showcase import living_room as film
    from demos.showcase.stage import Figure, Lamp, Stage, camera

    rig = DemoRig.for_tier("small")
    beam, eye = rig.beam(), IN_THE_LIGHT
    way = sub((0.85, 0.0, 0.48) if looks_at == "wall" else beam.origin, eye)
    body = standing(eye, way, FLOOR)
    somebody_there = Figure(eye, way, eye[2] - FLOOR)
    white = film.np.full((90, 160, 3), 255, film.np.uint8)
    theatre = Stage(480, 270, fine=1)
    scene = film.Room((-1.9, -4.9, FLOOR), (3.6, 0.0, 1.55), lamp=20.0, blocks=film.furniture(rig))
    views = {"their eyes": (camera(480, 270, eye, (0.85, 0.0, 0.48), 95.0), replace(somebody_there, seen=False), None),
             "the side": (camera(480, 270, SIDE, (0.85, 0.0, 0.48), 40.0), somebody_there, SIDE)}
    for name, (view, figure, seen_from) in views.items():
        photo = theatre.photograph(view, scene, [Lamp(beam, 3600.0, white)], [figure], exposure=1 / 1500.0, soft=0.0)
        dark, lit = spots_of(rig, beam, body, seen_from)
        tones = [[int(photo[int(y), int(x)].mean()) for x, y in map(view.pixel, spots) if 0 <= x < 480 and 0 <= y < 270]
                 for spots in (dark, lit)]
        assert len(tones[0]) > 60 and len(tones[1]) > 100, name
        assert max(tones[0]) < 110 < 200 < min(tones[1]), (name, max(tones[0]), min(tones[1]))
    with pytest.raises(ValueError, match="one head"):
        theatre.photograph(view, scene, (), [replace(somebody_there, seen=False)] * 2)


# --- on paper --------------------------------------------------------------------------------------------------

def test_a_printed_tag_has_its_true_size():
    rows = ["########", *["#.#.#.##"] * 6, "########"]
    page = ET.fromstring(steps.tag_sheet(2, rows))
    assert page.get("width") == "215.9mm" and page.get("viewBox") == "0 0 215.9 279.4"
    group = page.findall("{*}g")[0]
    assert len(group) == sum(row.count(".") for row in rows)
    assert all(float(r.get("width")) == steps.TAG / 8 for r in group)
    _, black = page.findall("{*}rect")
    assert float(black.get("width")) == float(black.get("height")) == steps.TAG
    assert "upper right mark" in page.find("{*}text").text


def test_a_film_or_picture_folder_is_a_sink_like_any_other(file):
    class Filmed(MadeUpGear):
        reel = Latest()

        def film(self, path, width, height, rate):
            assert (width, height, rate) == (64, 36, 10.0)
            return self.reel

    gear = Filmed(DemoRig.load(file))
    assert play(file, "run", "--tracker", "synthetic", "--seconds", "1", "--rate", "10", "--film", "x.mp4",
                gear=gear)[0] == 0
    assert gear.reel.count in (10, 11)


def test_the_set_up_file_is_plain_json(file):
    raw = json.loads(file.read_text())
    assert raw["tracker"] == "webcam 60" and raw["picture"] == [1.7, 0.956]
