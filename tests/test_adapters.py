"""The wrappers round other people's programs. Most tests need none of them; the rest are skipped if one is missing.

No camera is opened, no window appears and nothing is fetched here.
"""

import hashlib
import importlib.util
import io
import json
import math
import os
import shutil
import struct
import subprocess
import sys
import time
from types import SimpleNamespace

import pytest

from mapping.adapters import displays, ffmpeg, mediapipe_faces, models, opencv, realsense
from mapping.adapters import open3d as o3d
from mapping.homography import apply, from_points
from mapping.lens import Lens, View
from mapping.raster import Raster, cv2, np
from mapping.structured_light_live import Mesh
from mapping.webcam_eye_tracker import Face
from sim.vec import dist

needs_cv = pytest.mark.skipif(cv2 is None, reason="OpenCV is not installed")
WHERE = os.environ.get("TECHNOSTAFF_MODELS")


# --- the camera ---------------------------------------------------------------------------------------

class Device:
    """Stands in for ``cv2.VideoCapture``: a new picture every two milliseconds, each a little brighter."""

    def __init__(self, opened=True, dies_after=None):
        self.opened, self.dies_after, self.count, self.values, self.released = opened, dies_after, 0, {}, False

    def isOpened(self):
        return self.opened

    def set(self, key, value):
        self.values[key] = min(value, 640) if value == 1280 else value  # this one can only do 640
        return True

    def get(self, key):
        return self.values.get(key, 0.0)

    def read(self):
        time.sleep(0.002)
        self.count += 1
        if self.dies_after is not None and self.count > self.dies_after:
            return False, None
        picture = np.zeros((4, 6, 3), np.uint8)
        picture[:, :, 0] = min(255, self.count)  # OpenCV's first colour is blue
        return True, picture

    def release(self):
        self.released = True


@needs_cv
def test_a_camera_hands_over_new_pictures_in_red_green_blue():
    device = Device()
    camera = opencv.Webcam(0, opener=lambda index: device)
    asked = time.monotonic()
    before = device.count
    when, picture = camera.read()
    assert when > asked and picture.pixel(0, 0)[2] >= before + 1 and picture.pixel(0, 0)[:2] == (0, 0)
    assert (picture.width, picture.height) == (6, 4)
    assert camera.newest()[0] >= when
    assert camera.report["width"] == (1280.0, 640.0)  # asked for, and got
    camera.close()
    assert device.released


@needs_cv
def test_a_camera_that_does_not_open_or_stops_says_so(monkeypatch):
    with pytest.raises(RuntimeError, match="does not open"):
        opencv.Webcam(3, opener=lambda index: Device(opened=False))
    monkeypatch.setattr(opencv.time, "sleep", lambda seconds: None)
    camera = opencv.Webcam(0, opener=lambda index: Device(dies_after=1))
    with pytest.raises(RuntimeError, match="stopped sending"):
        for _ in range(100):
            camera.read()
    camera.close()


def test_without_opencv_the_message_says_what_to_install(monkeypatch):
    monkeypatch.setattr(opencv, "cv2", None)
    with pytest.raises(RuntimeError, match="requirements-live"):
        opencv.need_cv()


# --- tags -------------------------------------------------------------------------------------------------

@needs_cv
def test_printed_tags_are_found_at_the_right_place():
    page = Raster(640, 480, fill=(255, 255, 255))
    for number, x, y in ((0, 60, 50), (7, 400, 300)):
        for j, row in enumerate(opencv.tag_squares(number)):
            for i, cell in enumerate(row):
                if cell == "#":
                    page.fill(x + 12 * i, y + 12 * j, 12, 12, (0, 0, 0))
    found = opencv.find_tags(page)
    assert set(found) == {0, 7}
    assert found[0] == [pytest.approx(p, abs=0.6) for p in ((60, 50), (156, 50), (156, 146), (60, 146))]
    assert opencv.tag_middle(found[7]) == pytest.approx((448, 348), abs=0.3)
    assert opencv.find_tags(Raster(64, 48)) == {}


def test_a_slanted_tags_middle_is_not_the_mean_of_its_corners():
    h = from_points([(0, 0), (1, 0), (1, 1), (0, 1)], [(10, 10), (60, 20), (55, 45), (12, 80)])
    corners = [apply(h, p) for p in ((0, 0), (1, 0), (1, 1), (0, 1))]
    true = apply(h, (0.5, 0.5))
    assert opencv.tag_middle(corners) == pytest.approx(true)
    assert math.dist(true, [sum(c) / 4 for c in zip(*corners)]) > 1.0


# --- the network-less helper -------------------------------------------------------------------------------

def packet(width, height):
    return struct.pack("<II", width, height) + bytes(3 * width * height)


def test_the_helper_answers_each_picture_and_ends_with_the_pipe():
    out = io.BytesIO()
    pictures = io.BytesIO(packet(4, 2) + packet(2, 2) + packet(4, 2)[:-1])  # the last one is cut short
    count = mediapipe_faces.serve(lambda data, w, h: [[{"nose tip": [w, h]}, None]], pictures, out)
    lines = [json.loads(x) for x in out.getvalue().splitlines()]
    assert count == 2 and lines == ["ready", [[{"nose tip": [4, 2]}, None]], [[{"nose tip": [2, 2]}, None]]]


HELPER = """
import sys
from mapping.adapters import mediapipe_faces as m
def find(data, w, h):
    if data[0] == 255: raise SystemExit(5)
    return [[{"nose tip": [w / 2, h / 2]}, [[1, 2], [3, 4]]]]
m.serve(find, sys.stdin.buffer, sys.stdout.buffer)
"""


def test_marks_come_back_through_the_pipe_in_the_pictures_own_pixels():
    first = [Face({"right eye": (100.0, 60.0), "left eye": (130.0, 60.0)})]
    finder = mediapipe_faces.MediaPipeFinder("unused", lambda p: first, command=[sys.executable, "-c", HELPER])
    (face,) = finder(Raster(320, 180))
    side = 108  # 3.6 times the distance between the marks
    assert face.marks["nose tip"] == (115.0, 60.0)
    assert face.irises == ((115 - side / 2 + 1, 60 - side / 2 + 2), (115 - side / 2 + 3, 60 - side / 2 + 4))
    finder.first = None
    assert finder(Raster(32, 18))[0].marks["nose tip"] == (16.0, 9.0)
    with pytest.raises(RuntimeError, match="ended .code 5."):
        finder(Raster(32, 18, fill=(255, 0, 0)))
    finder.close()


def test_cutting_out_a_face_at_the_edge_pads_with_black():
    picture = Raster(6, 4, fill=(9, 9, 9))
    cut = mediapipe_faces.cut_out(picture, -2, -1, 4)
    assert cut.pixel(0, 1) == (0, 0, 0) and cut.pixel(2, 1) == (9, 9, 9) and cut.pixel(2, 0) == (0, 0, 0)
    assert not any(mediapipe_faces.cut_out(picture, 10, 10, 4).data)


def test_each_system_has_its_way_of_cutting_a_program_off():
    def there(name):
        return "/bin/" + name

    assert mediapipe_faces.isolation("darwin", there)[-1].endswith("(deny network*)")
    assert mediapipe_faces.isolation("linux", there) == ["unshare", "--map-root-user", "--net"]
    assert mediapipe_faces.isolation("win32", there) is None
    assert mediapipe_faces.isolation("linux", lambda name: None) is None


def isolated(code):
    wrap = mediapipe_faces.isolation()
    if wrap is None:
        pytest.skip("no way to cut a program off on this system")
    return subprocess.run([*wrap, sys.executable, "-c", code], capture_output=True, text=True, timeout=60)


def test_the_helper_really_has_no_network():
    probe = isolated("from mapping.adapters.mediapipe_faces import cut_off; print(cut_off())")
    if probe.returncode and "unshare" in probe.stderr:
        pytest.skip("this Linux does not let users make an empty network")
    assert probe.stdout.strip() == "True", probe.stderr


def test_a_helper_that_could_reach_the_network_stops(monkeypatch):
    monkeypatch.setattr(mediapipe_faces, "cut_off", lambda: False)
    assert mediapipe_faces.main("model") == mediapipe_faces.NOT_CUT_OFF
    command = [sys.executable, "-c", f"raise SystemExit({mediapipe_faces.NOT_CUT_OFF})"]
    with pytest.raises(RuntimeError, match="could reach the network"):
        mediapipe_faces.MediaPipeFinder("unused", command=command)


# --- model files ---------------------------------------------------------------------------------------------

def test_every_model_is_pinned_and_openly_licensed():
    for m in models.MODELS.values():
        assert m.url.startswith("https://") and len(m.sha256) == 64 and m.licence in ("MIT", "Apache-2.0")
        assert "main" not in m.url and "latest" not in m.url
    assert models.ZOO in models.MODELS["yunet"].url and len(models.ZOO) == 40


def test_only_the_right_file_is_kept(tmp_path, monkeypatch):
    data = b"a very small network"
    small = models.Model("net.onnx", "https://example.org/net.onnx", len(data), hashlib.sha256(data).hexdigest(),
                         "MIT", "a test")
    monkeypatch.setitem(models.MODELS, "small", small)
    asked = []

    def get(answer):
        return lambda url, most: asked.append(url) or answer

    with pytest.raises(FileNotFoundError, match="models"):
        models.path("small", tmp_path)
    with pytest.raises(ValueError, match="was not kept"):
        models.fetch("small", tmp_path, get(data[:-1] + b"!"))
    assert list(tmp_path.iterdir()) == []
    assert models.fetch("small", tmp_path, get(data)).read_bytes() == data
    models.fetch("small", tmp_path, get(b""))  # it is there already, so nobody asks for it again
    assert len(asked) == 2 and models.path("small", tmp_path).name == "net.onnx"
    (tmp_path / "net.onnx").write_bytes(b"something else")
    with pytest.raises(ValueError, match="not the file it should be"):
        models.path("small", tmp_path)


# --- displays ---------------------------------------------------------------------------------------------------

XRANDR = """Monitors: 2
 0: +HDMI-1 1920/598x1080/336+2560+0  HDMI-1
 1: +*eDP-1 2560/344x1440/194+0+0  eDP-1
"""


def test_the_projector_is_the_display_that_is_not_the_main_one():
    found = displays.from_xrandr(XRANDR)
    assert found[0].name == "eDP-1" and found[0].number == 0
    beamer = displays.projector_among(found)
    assert (beamer.x, beamer.y, beamer.width, beamer.height) == (2560, 0, 1920, 1080)
    assert displays.projector_among(found, 0).name == "eDP-1"
    with pytest.raises(ValueError, match="plug the projector in"):
        displays.projector_among(found[:1])
    with pytest.raises(ValueError, match="say which"):
        displays.projector_among([*found, displays.Display(2, 0, 0, 800, 600)])
    with pytest.raises(ValueError, match="no display 5"):
        displays.projector_among(found, 5)
    assert displays.from_xrandr("") == []


def test_asking_this_computer_never_fails():
    assert isinstance(displays.displays(), list)


# --- films and meshes ----------------------------------------------------------------------------------------------

@pytest.mark.skipif(shutil.which("ffmpeg") is None, reason="no ffmpeg")
def test_a_film_has_as_many_pictures_as_were_shown(tmp_path):
    film = ffmpeg.Film(tmp_path / "wall.mp4", 64, 36, 30.0)
    for k in range(12):
        film.show(Raster(64, 36, fill=(20 * k, 0, 0)))
    with pytest.raises(ValueError, match="one size"):
        film.show(Raster(32, 18))
    film.close()
    got = subprocess.run(["ffprobe", "-v", "error", "-count_frames", "-show_entries", "stream=nb_read_frames,width",
                          "-of", "csv=p=0", str(tmp_path / "wall.mp4")], capture_output=True, text=True, timeout=60)
    assert got.stdout.strip() == "64,12"


def test_a_film_needs_ffmpeg_and_even_sides(tmp_path, monkeypatch):
    with pytest.raises(ValueError, match="even"):
        ffmpeg.Film(tmp_path / "x.mp4", 63, 36, program="ffmpeg")
    monkeypatch.setattr(ffmpeg.shutil, "which", lambda name: None)
    with pytest.raises(RuntimeError, match="no ffmpeg"):
        ffmpeg.Film(tmp_path / "x.mp4", 64, 36)


def test_tidying_a_mesh():
    n = 30
    flat = Mesh([(0.01 * i, 0.01 * j, 0.0) for j in range(n) for i in range(n)], [], [(200, 100, 50)] * (n * n))
    for j in range(n - 1):
        for i in range(n - 1):
            a = j * n + i
            flat.triangles += [(a, a + 1, a + n), (a + 1, a + n + 1, a + n)]
    k = len(flat.vertices)
    flat.vertices += [(5.0, 5.0, 5.0), (5.1, 5.0, 5.0), (5.0, 5.1, 5.0)]  # one stray triangle far away
    flat.colours += [(0, 0, 0)] * 3
    flat.triangles.append((k, k + 1, k + 2))
    try:
        got = o3d.tidy(flat, cell=0.02, triangles=200)
    except RuntimeError as e:
        assert "requirements-scan" in str(e)
        pytest.skip("Open3D is not installed")
    assert 0 < len(got.triangles) <= 200 and max(v[0] for v in got.vertices) < 1.0
    assert got.colours and all(abs(c[0] - 200) < 3 for c in got.colours)


def test_among_several_screens_the_projector_is_known_by_its_pixels():
    places = [(0, 0, 0, 3840, 2160), (1, -1692, 0, 1692, 3008), (2, 3840, 0, 1920, 1080)]
    found = [displays.Display(*p) for p in places]
    assert displays.projector_among(found, None, (1920, 1080)).number == 2
    assert displays.projector_among(found, 1, (1920, 1080)).number == 1
    with pytest.raises(ValueError, match="--display"):
        displays.projector_among(found, None, (1280, 720))


# --- the real face finders, if their files are here ----------------------------------------------------------

@needs_cv
@pytest.mark.skipif(not WHERE, reason="set TECHNOSTAFF_MODELS to a folder with the fetched models")
def test_the_real_finder_sees_no_face_in_an_empty_room():
    finder = opencv.FaceFinder(models.path("yunet"))
    room = Raster(640, 360, fill=(90, 80, 70))
    room.fill(100, 80, 200, 150, (180, 170, 160))
    assert finder(room) == [] and finder(room) == []


# --- the stereo camera --------------------------------------------------------------------------------------------

class RealSense:
    """Stands in for the library ``pyrealsense2`` and a D455, as far as ``realsense.py`` asks about them.

    ``now`` is the camera's clock. The calendar clock runs 1.7 thousand million seconds ahead of it.
    """

    CALENDAR = 1.7e9

    def __init__(self, turned=0.0, step=0.095, readout=0.006, focal=447.0, bent=0.0, apart=0.0, dead=False,
                 says=True, missing=False,
                 options=("emitter_enabled", "auto_exposure_limit", "auto_exposure_limit_toggle")):
        self.now, self.readout, self.focal, self.bent, self.apart = 50.0, readout, focal, bent, apart
        self.dead, self.says, self.missing, self.has = dead, says, missing, options
        self.log, self.set, self.running = [], {}, False
        c, s = math.cos(turned), math.sin(turned)
        self.turn = [[c, 0.0, -s], [0.0, 1.0, 0.0], [s, 0.0, c]]  # to the right one's axes: x' = R x + t
        self.t = [-(r[0] * step) for r in self.turn]
        self.last = -1
        rs = self
        names = ("emitter_enabled", "auto_exposure_limit", "auto_exposure_limit_toggle", "global_time_enabled")
        self.option = SimpleNamespace(**{n: n for n in names})
        self.stream, self.format = SimpleNamespace(infrared="infrared"), SimpleNamespace(y8="y8")
        self.frame_metadata_value = SimpleNamespace(frame_timestamp="sent", sensor_timestamp="middle")
        self.timestamp_domain = SimpleNamespace(global_time="global", system_time="system")

        class config:
            def enable_device(self, number):
                rs.log.append(("device", number))

            def enable_stream(self, *what):
                rs.log.append(what)

            def resolve(self, wrapped):
                assert wrapped == ("wrapped", True)
                if rs.missing:
                    raise RuntimeError("No device connected")
                sensor = SimpleNamespace(supports=lambda o: o in rs.has, set_option=rs.choose)
                return SimpleNamespace(get_device=lambda: SimpleNamespace(first_depth_sensor=lambda: sensor))

        class pipeline:
            def start(self, config):
                rs.running = True
                return SimpleNamespace(get_stream=Stream)

            def stop(self):
                rs.running = False

            def poll_for_frames(self):
                n = math.floor((rs.now - rs.readout - 50.0) * 90.0)
                if rs.dead or n <= rs.last:
                    return Frames(None)
                rs.last = n
                return Frames(n)

        class Stream:
            def __init__(self, kind, number):
                assert kind == "infrared"
                self.number = number

            def as_video_stream_profile(self):
                return self

            def get_intrinsics(self):
                return SimpleNamespace(width=848, height=480, fx=rs.focal, fy=rs.focal, ppx=423.5, ppy=239.5,
                                       coeffs=[rs.bent, 0.0, 0.0, 0.0, 0.0])

            def get_extrinsics_to(self, other):
                assert (self.number, other.number) == (1, 2)
                return SimpleNamespace(rotation=[rs.turn[i][j] for j in range(3) for i in range(3)], translation=rs.t)

        class Frames:
            def __init__(self, n):
                self.n = n

            def __bool__(self):
                return self.n is not None

            def get_infrared_frame(self, number):
                return Frame(self.n, number)

        class Frame:
            """Its exposure's middle is ``n / 90`` s after the start. It is sent 2 ms after that."""

            def __init__(self, n, number):
                self.number, self.middle = number, 50.0 + n / 90.0 + (rs.apart if number == 2 else 0.0)

            def get_frame_timestamp_domain(self):
                return "global" if rs.says else "system"

            def supports_frame_metadata(self, what):
                return rs.says

            def get_frame_metadata(self, what):
                return round(1e6 * self.middle) + (2000 if what == "sent" else 0)

            def get_timestamp(self):
                return 1e3 * (RealSense.CALENDAR + self.middle + 0.002)

        self.config, self.pipeline, self.pipeline_wrapper = config, pipeline, lambda p: ("wrapped", bool(p))

    def choose(self, option, value):
        assert not self.running  # a limit on the exposure would count only from the next start
        self.set[option] = value

    def wait(self, seconds):
        self.now += seconds


@pytest.fixture
def plugged_in(monkeypatch):
    """A made-up camera and what the adapter makes of it. The computer's own clock is 40 s ahead of the camera's."""
    monkeypatch.setattr(realsense, "_raster", lambda frame: Raster(4, 2, fill=(frame.number, 0, 0)))

    def plug(device=None, **more):
        rs = RealSense(**more)
        return rs, lambda: realsense.RealSensePair(rs=rs, device=device, clock=lambda: rs.now + 40.0, pause=rs.wait,
                                                   wall_clock=lambda: rs.CALENDAR + rs.now)
    return plug


def test_the_stereo_camera_hands_over_both_pictures_with_the_moment_they_were_taken(plugged_in):
    rs, open_it = plugged_in()
    pair = open_it()
    assert rs.running and rs.log == [("infrared", n, 848, 480, "y8", 90) for n in (1, 2)]
    assert rs.set == {"emitter_enabled": 0.0, "auto_exposure_limit_toggle": 1.0, "auto_exposure_limit": 4000.0}
    rs.wait(0.5)
    (t, left), (u, right) = pair.newest()
    assert (left.pixel(0, 0)[0], right.pixel(0, 0)[0]) == (1, 2)
    age = rs.now + 40.0 - t
    assert t == pytest.approx(u) and rs.readout - 1e-5 <= age < rs.readout + 1 / 90 + 1e-5  # not the arrival
    assert pair.newest()[0][1] is left  # nothing new
    pair.close()
    assert not rs.running


def test_a_camera_that_does_not_say_when_gets_a_usual_delay(plugged_in):
    rs, open_it = plugged_in(says=False)
    pair = open_it()
    rs.wait(0.5)
    assert rs.now + 40.0 - pair.newest()[0][0] == pytest.approx(realsense.UNSAID)


def test_pictures_of_different_moments_are_not_a_pair(plugged_in):
    rs, open_it = plugged_in(apart=0.005)
    with pytest.raises(RuntimeError, match="no pair of pictures"):
        open_it()
    assert not rs.running


def test_a_stereo_camera_that_falls_silent_is_not_an_empty_room(plugged_in):
    rs, open_it = plugged_in()
    pair = open_it()
    rs.dead = True
    rs.wait(0.9)
    pair.newest()
    rs.wait(0.2)
    with pytest.raises(RuntimeError, match="stopped sending"):
        pair.newest()


@pytest.mark.parametrize("turned", [0.0, 0.03])
def test_where_the_right_eye_is_comes_from_the_cameras_own_calibration(plugged_in, turned):
    rs, open_it = plugged_in(turned=turned)
    left = View.toward(Lens(848, 480, 1.0, 1.0, 0.0, 0.0), (1.0, -0.4, 0.5), (1.0, -3.0, 1.0))
    a, b = open_it().views(left)
    assert (a.origin, a.axes) == (left.origin, left.axes)
    assert (a.lens.fx, a.lens.cx, a.lens.cy) == (447.0, 424.0, 240.0)  # and not what the set-up file says
    assert dist(b.origin, left.place((0.095, 0.0, 0.0))) < 1e-9
    # The same spot, by way of the matrix that the library hands out.
    spot = (0.2, -0.1, 2.0)
    x, y, z = (sum(r[k] * spot[k] for k in range(3)) + t for r, t in zip(rs.turn, rs.t))
    assert b.pixel(left.place(spot)) == pytest.approx(b.lens.to_pixel(x / z, y / z))


@pytest.mark.parametrize("wrong,words", [({"step": 0.0}, "for its pair"), ({"step": -0.095}, "exchanged"),
                                         ({"focal": 0.0}, "for its lenses"), ({"bent": 0.1}, "bent pictures"),
                                         ({"missing": True}, "No device connected. It needs a USB 3 port")])
def test_a_camera_that_cannot_be_used_is_refused_and_let_go(plugged_in, wrong, words):
    rs, open_it = plugged_in(**wrong)
    with pytest.raises(RuntimeError, match=words):
        open_it()
    assert not rs.running


def test_one_of_two_stereo_cameras_is_chosen_by_its_number(plugged_in):
    rs, open_it = plugged_in(device=219323070441)
    open_it()
    assert rs.log[0] == ("device", "219323070441")


def test_without_the_cameras_library_the_message_says_where_it_runs(monkeypatch):
    def missing(name):
        raise ImportError

    monkeypatch.setattr(realsense.importlib, "import_module", missing)
    with pytest.raises(RuntimeError, match="on Linux or Windows.*requirements-stereo"):
        realsense.library()


@needs_cv
def test_a_grey_picture_becomes_three_equal_colours():
    grey = np.arange(8, dtype=np.uint8).reshape(2, 4)
    picture = realsense._raster(SimpleNamespace(get_data=lambda: grey))
    grey[:] = 0  # the library uses its memory again
    assert (picture.width, picture.height) == (4, 2) and picture.pixel(3, 1) == (7, 7, 7)


@pytest.mark.skipif(importlib.util.find_spec("pyrealsense2") is None, reason="the camera's library is not installed")
def test_the_real_library_has_everything_the_made_up_one_has():
    rs = realsense.library()
    for path in ("config.enable_device", "config.enable_stream", "config.resolve", "pipeline_wrapper",
                 "pipeline.start", "pipeline.stop", "pipeline.poll_for_frames", "pipeline_profile.get_device",
                 "pipeline_profile.get_stream", "device.first_depth_sensor", "sensor.supports", "sensor.set_option",
                 "stream.infrared", "format.y8", "option.emitter_enabled", "option.auto_exposure_limit",
                 "option.auto_exposure_limit_toggle", "option.global_time_enabled",
                 "stream_profile.as_video_stream_profile", "stream_profile.get_extrinsics_to",
                 "video_stream_profile.get_intrinsics", "extrinsics.rotation", "extrinsics.translation",
                 "intrinsics.fx", "intrinsics.ppx", "intrinsics.coeffs", "composite_frame.get_infrared_frame",
                 "frame.get_timestamp", "frame.get_frame_timestamp_domain", "frame.supports_frame_metadata",
                 "frame.get_frame_metadata", "frame.get_data", "frame_metadata_value.frame_timestamp",
                 "frame_metadata_value.sensor_timestamp", "timestamp_domain.global_time"):
        thing = rs
        for part in path.split("."):
            thing = getattr(thing, part)
