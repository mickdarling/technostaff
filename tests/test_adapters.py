"""The wrappers round other people's programs. Most tests need none of them; the rest are skipped if one is missing.

No camera is opened, no window appears and nothing is fetched here.
"""

import hashlib
import io
import json
import math
import os
import shutil
import struct
import subprocess
import sys
import time

import pytest

from mapping.adapters import displays, ffmpeg, mediapipe_faces, models, opencv
from mapping.adapters import open3d as o3d
from mapping.homography import apply, from_points
from mapping.raster import Raster, cv2, np
from mapping.structured_light_live import Mesh
from mapping.webcam_eye_tracker import Face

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
