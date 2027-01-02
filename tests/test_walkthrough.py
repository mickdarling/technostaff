"""The film: its geometry is the real one, and the file plays on a phone.

Blender is not needed. The paths, the lens and the masks are plain functions, checked here
against ``sim``. The video is read from its bytes, and by ffprobe where that is installed.
"""

import json
import math
import shutil
import struct
import subprocess
from pathlib import Path

import pytest

from cad import label
from cad import render_walkthrough as film
from sim import split_room
from sim.parallax import Wall, off_axis, through
from sim.vec import add, cross, dot, norm, sub, unit

RENDERS = Path(__file__).resolve().parent.parent / "cad" / "renders"
EVERY = range(0, film.FRAMES, 6)
CUTS = [sum(film.SECONDS[:n]) * film.FPS for n in range(len(film.SECONDS) + 1)]


def wall_of(w):
    """The same rectangle as a wall of the parallax study."""
    corner = w.point(0, 0)
    right = unit(sub(w.point(1, 0), corner))
    return Wall(corner, right, (0.0, 0.0, 1.0), w.wide, w.tall)


# --- the picture on the wall ---------------------------------------------------------------------------

@pytest.mark.parametrize("w", [film.WIDE, film.FOR_A, film.FOR_B], ids=["wide", "A", "B"])
def test_blenders_lens_is_the_off_axis_matrix(w):
    """What the film draws on a wall is what ``sim.parallax`` says belongs there, to a hundredth of a pixel."""
    wall = wall_of(w)
    assert dot(sub((0.0, 0.0, 1.0), wall.corner), wall.normal) > 0  # it faces the room
    for eye in ((0.3, 0.9, 1.62), (-0.2, -1.7, 1.62), (1.4, -1.6, 1.75)):
        matrix = off_axis(wall, eye)
        for u, v, behind in ((0.1, 0.2, 0.2), (0.5, 0.5, 3.0), (0.8, 0.9, 40.0), (0.3, 0.6, 5000.0)):
            thing = w.point(u, v, behind)
            across, up = through(matrix, wall, thing)
            assert film.seen_at(w, eye, thing) == pytest.approx((across / w.wide, up / w.tall), abs=1e-5)


def test_the_lens_in_blenders_units():
    """Straight on: no shift, and a picture as wide as it is far fills a lens as long as the film is wide."""
    got = film.through_window(film.WIDE, (0.0, -1.0, 1.4))
    assert got == pytest.approx({"distance": 4.0, "lens": 1.0, "shift_x": 0.0, "shift_y": 0.0})
    # One step to the right moves the frame left, by the same share of its width.
    assert film.through_window(film.WIDE, (1.0, -1.0, 1.4))["shift_x"] == pytest.approx(-0.25)


def test_the_parallax_in_the_walk_cannot_be_missed():
    start, stop = (film.windows(f)["wide"][1] for f in (CUTS[1], CUTS[2] - 1))
    chair, peak = (0.55, 4.75, 0.6), (300.0, 6000.0, 700.0)
    moved = [film.seen_at(film.WIDE, stop, x)[0] - film.seen_at(film.WIDE, start, x)[0] for x in (chair, peak)]
    assert abs(moved[1] - moved[0]) > 0.25  # of the picture's width


def test_every_frame_is_drawn_for_the_eye_that_looks():
    for f in EVERY:
        n, _ = film.shot(f)
        shown = film.windows(f)
        if n < 2:
            assert [eye for _, eye in shown.values()] == [film.camera(f)[0]]
        else:
            assert {k: eye for k, (_, eye) in shown.items()} == {k: p["eye"] for k, p in film.people(f).items()}


# --- the staging is possible -------------------------------------------------------------------------------

def test_the_projectors_reach_every_picture():
    """Three in a fan for the wide window. One each, aimed on its own, for the two people."""
    fan = split_room.fan(film.SOURCE, (0.18, 3.0, 1.30), 3)
    one_a = split_room.fan(film.SOURCE, (0.0, 3.0, 1.40), 1, portrait=False)
    one_b = split_room.fan(film.SOURCE, (-2.25, -0.30, 1.35), 1, portrait=False)
    for w, tiles in ((film.WIDE, fan), (film.FOR_A, one_a), (film.FOR_B, one_b)):
        assert all(split_room.lights(tiles, w.point(i / 12, j / 12)) for i in range(13) for j in range(13))


def test_each_window_belongs_to_the_person_facing_it():
    """The split of ``sim.split_room`` gives each their own window, for the whole shot."""
    for f in range(CUTS[2], CUTS[3], 12):
        who = film.people(f)
        faces = {"A": (0.0, 1.0, 0.0), "B": (-1.0, 0.0, 0.0)}
        viewers = [split_room.Viewer(k, p["eye"], film.windows(f)[k][0].point(0.5, 0.5)) for k, p in who.items()]
        for k, (w, _) in film.windows(f).items():
            nose = film.turned((0.0, 1.0, 0.0), who[k]["faces"])
            assert dot(nose, faces[k]) > math.cos(math.radians(25))  # they look at its middle from beside it
            for i in range(11):
                got = split_room.split(viewers, w.point(i / 10, 0.5), w.wall)
                assert got.owner == k or got.owner is None


def test_the_walker_never_steps_into_the_light():
    for f in range(CUTS[0], CUTS[2]):
        x, y, z = film.camera(f)[0]
        assert abs(x) < film.HALF_WIDE and z < film.CEILING
        assert y < film.STAFF[1] - 0.3  # behind the staff, whose light all goes the other way


def test_the_walk_is_a_walk():
    path = [film.camera(f)[0] for f in range(CUTS[1], CUTS[2])]
    speeds = [film.FPS * math.dist(a, b) for a, b in zip(path, path[1:])]
    assert max(speeds) < 1.4 and math.dist(path[0], path[-1]) > 2.5
    assert all(abs(z - film.EYE) < 0.02 for _, _, z in path)


# --- eyes ------------------------------------------------------------------------------------------------------

def test_the_dark_cone_follows_both_heads():
    """Every line of the cone passes the eyes at the mask's radius. Behind the head it fades out in the air."""
    assert film.HEAD == split_room.HEAD
    for f in (CUTS[2], CUTS[2] + 60, CUTS[3] - 1):
        for p in film.people(f).values():
            verts, faces, gone = film.cone_to(p["eye"])
            far = [norm(sub(x, film.SOURCE)) for x in verts]
            long = norm(sub(p["eye"], film.SOURCE))
            for x in verts:
                way = unit(sub(x, film.SOURCE))
                assert norm(cross(sub(p["eye"], film.SOURCE), way)) == pytest.approx(film.HEAD, abs=1e-6)
                assert abs(x[0]) < film.HALF_WIDE and abs(x[1]) < film.HALF_LONG and 0 < x[2] < film.CEILING
            assert all(g == 0.0 for g, d in zip(gone, far) if d < long + 0.1)  # full strength past the head
            assert all(g == 1.0 for g, d in zip(gone, far) if d == max(far)) and max(gone) == 1.0  # then nothing
            assert all(len(face) == 4 for face in faces)  # an open tube: no disc closes its end


def beside(w, x):
    """Metres from ``x`` to the light on its way to a window, seen from above. Negative inside it."""
    source = film.SOURCE[:2]
    gaps = []
    for u in (0.0, 1.0):
        way = [a - b for a, b in zip(w.point(u, 0.5), source)]
        to = [a - b for a, b in zip(x, source)]
        gaps.append((to[0] * way[1] - to[1] * way[0]) / math.hypot(*way))
    return min(map(abs, gaps)) * (-1 if gaps[0] * gaps[1] < 0 else 1)


def test_nobody_stands_in_any_light():
    """Not the head's mask, the body or the hand that points: so both windows stay whole for the whole shot."""
    for f in range(CUTS[2], CUTS[3]):
        who = film.people(f)
        for w, _ in film.windows(f).values():
            for p in who.values():
                assert beside(w, p["eye"]) > max(film.HEAD, film.BODY) + 0.05
                assert beside(w, film.hand(p)) > 0.10


def test_both_people_face_their_own_window():
    """Nose, toes and the arm that points: all toward the middle of the window, and hair on the far side."""
    for f in range(CUTS[2], CUTS[3], 7):
        for name, p in film.people(f).items():
            middle = film.windows(f)[name][0].point(0.5, 0.5)
            way = unit((middle[0] - p["eye"][0], middle[1] - p["eye"][1], 0.0))
            rods = film.limbs(p)

            def along(part, pick, p=p, rods=rods, way=way):
                """How far a part's rod reaches toward the window, from its start to its end."""
                angle, a, b, *_ = pick(rods[part])
                return dot(unit(sub(film.turned(b, angle), film.turned(a, angle))), way)

            nose = max(rods["skin"], key=lambda r: r[1][1] if r[1][2] > 1.6 else -1)
            assert dot(unit(film.turned((nose[2][0], nose[2][1], 0.0), nose[0])), way) > 0.999
            assert all(along("shoes", lambda r, k=k: r[k]) > 0.85 for k in (0, 1))
            reach = sub(film.hand(p), p["eye"])
            assert dot(unit((reach[0], reach[1], 0.0)), way) > 0.75  # an arm starts at the shoulder
            back = min(rods["hair"], key=lambda r: r[1][1])
            assert dot(film.turned((0.0, back[1][1], 0.0), back[0]), way) < -0.02


def test_the_feet_stay_put_while_they_carry_weight():
    """A sidestep moves one foot at a time. The other must not slide."""
    for name in "AB":
        spots = []
        for f in range(CUTS[2], CUTS[3]):
            p = film.people(f)[name]
            spots.append([add(p["eye"], film.turned(r[1], p["body"])) for r in film.limbs(p)["shoes"]])
        for old, new in zip(spots, spots[1:]):
            slid = [math.dist(a[:2], b[:2]) for a, b in zip(old, new)]
            assert min(slid) < 0.004


def test_each_small_picture_shows_the_whole_window_and_nobody_else():
    for f in range(CUTS[2], CUTS[3], 7):
        who = film.people(f)
        for name, other in (("A", "B"), ("B", "A")):
            w, eye = film.windows(f)[name]
            half = math.atan(18.0 / film.INSET_LENS[name])
            ahead = sub(w.point(0.5, 0.5), eye)

            def aside(x, eye=eye, ahead=ahead):
                to = sub(x, eye)
                return math.atan2(ahead[0] * to[1] - ahead[1] * to[0], ahead[0] * to[0] + ahead[1] * to[1])

            assert all(abs(aside(w.point(u, v))) < 0.93 * half for u in (0, 1) for v in (0, 1))
            there = who[other]["eye"]
            assert abs(aside(there)) - math.atan(0.28 / math.dist(there[:2], eye[:2])) > half


def test_the_first_words_are_there_from_the_first_frame():
    assert film.ARRIVES[0] == 0.0 and len(film.ARRIVES) == len(film.CAPTIONS)


# --- the files ---------------------------------------------------------------------------------------------------

def boxes(data, start=0, stop=None):
    """``(kind, body start, body stop)`` for each box of an MP4 file at one level."""
    stop = len(data) if stop is None else stop
    while start < stop - 8:
        size, kind = struct.unpack_from(">I4s", data, start)
        head = 8
        if size == 1:
            size, head = struct.unpack_from(">Q", data, start + 8)[0], 16
        yield kind.decode("latin1"), start + head, start + (size or stop - start)
        start += size or stop - start


def inside(data, path):
    """The body of a box, by its path."""
    span = (0, len(data))
    for kind in path:
        span = next((a, b) for k, a, b in boxes(data, *span) if k == kind)
    return data[span[0]:span[1]]


@pytest.fixture(scope="module")
def video():
    return (RENDERS / film.FILM).read_bytes()


def test_the_film_is_h264_that_a_phone_can_play(video):
    order = [k for k, _, _ in boxes(video)]
    assert order[0] == "ftyp" and order.index("moov") < order.index("mdat")  # plays before it has all arrived
    table = ("moov", "trak", "mdia", "minf", "stbl")
    entry = inside(video, (*table, "stsd"))
    assert entry[12:16] == b"avc1"
    assert struct.unpack_from(">HH", entry, 40) == film.SIZE
    at = entry.index(b"avcC") + 4
    profile, level = entry[at + 1], entry[at + 3]
    assert profile in (66, 77, 100) and level <= 42  # baseline, main or high: 8 bits, 4:2:0
    if profile == 100:
        sets = entry[at + 6:]
        assert b"\x67" in sets[:4]
        assert _high_profile_colour(entry, at) == (1, 0, 0)
    count = struct.unpack_from(">I", inside(video, (*table, "stsz")), 8)[0]
    assert count == film.FRAMES
    ticks, long = struct.unpack_from(">II", inside(video, ("moov", "mvhd")), 12)
    assert 14.0 <= long / ticks <= 18.0


def _high_profile_colour(entry, at):
    """(chroma format, extra luma bits, extra chroma bits) after the parameter sets. 1 is 4:2:0."""
    pos = at + 5
    count, pos = entry[pos] & 31, pos + 1
    for _ in range(count):
        pos += 2 + struct.unpack_from(">H", entry, pos)[0]
    count, pos = entry[pos], pos + 1
    for _ in range(count):
        pos += 2 + struct.unpack_from(">H", entry, pos)[0]
    return entry[pos] & 3, entry[pos + 1] & 7, entry[pos + 2] & 7


@pytest.mark.skipif(not shutil.which("ffprobe"), reason="ffprobe is not installed")
def test_ffprobe_agrees():
    got = json.loads(subprocess.run(
        ["ffprobe", "-v", "error", "-show_streams", "-show_format", "-of", "json", str(RENDERS / film.FILM)],
        capture_output=True, check=True, text=True).stdout)
    (stream,) = got["streams"]
    assert (stream["codec_name"], stream["pix_fmt"]) == ("h264", "yuv420p")
    assert (stream["width"], stream["height"]) == film.SIZE and stream["r_frame_rate"] == f"{film.FPS}/1"
    assert stream["color_space"] == stream["color_transfer"] == stream["color_primaries"] == "bt709"
    assert float(got["format"]["duration"]) == pytest.approx(film.FRAMES / film.FPS, abs=0.05)


def test_the_film_is_small_enough_to_send(video):
    assert 1_000_000 < len(video) < 25_000_000


@pytest.mark.parametrize("name", film.STILLS)
def test_the_stills(name):
    data = (RENDERS / f"{name}.png").read_bytes()
    assert data[:8] == b"\x89PNG\r\n\x1a\n" and label.size(data) == film.SIZE
    assert len(data) > 300_000


def test_the_stills_come_from_all_three_shots():
    assert [film.shot(f)[0] for f in film.STILLS.values()] == [0, 1, 2]
