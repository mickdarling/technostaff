"""The wall as a window: exact geometry, honest delay, one viewer or several, and the computer."""

import json
import math
import random
import re
import xml.etree.ElementTree as ET
from pathlib import Path

import pytest

from sim import parallax as p
from sim.__main__ import main
from sim.antimap import HeadMotion
from sim.demo import finite, rounded
from sim.vec import add, angle_between, cross, dist, dot, norm, scale, sub, unit
from tests.near import difference

REPORT = json.loads((Path(__file__).resolve().parent.parent / "docs/figures/parallax.json").read_text())
EYE = (0.4, 0.0, p.EYE_HEIGHT)
WALLS = (p.FRONT, p.SIDE)


def test_committed_numbers_match_the_code():
    assert difference(REPORT["report"], json.loads(json.dumps(rounded(finite(p.report()))))) is None


def test_committed_walking_study_matches_the_code(pool):
    assert difference(REPORT["study"], json.loads(json.dumps(rounded(finite(p.swim_study(pool)))))) is None


# --- from eye to pixel ----------------------------------------------------------------------------

def test_matrix_of_a_centred_eye_is_the_ordinary_one():
    """Straight in front of the middle, the leaning view is the usual symmetric one."""
    wall = p.Wall((-2.0, 3.0, 0.0), (1.0, 0.0, 0.0), (0.0, 0.0, 1.0), 4.0, 2.0)
    m = p.off_axis(wall, (0.0, 0.0, 1.0), near=0.1, far=50.0)
    assert m[0][0] == pytest.approx(3.0 / 2.0) and m[1][2] == pytest.approx(3.0 / 1.0)  # distance over half-size
    assert m[0][1] == pytest.approx(0.0) and m[0][3] == pytest.approx(0.0)


@pytest.mark.parametrize("wall", WALLS, ids=["front", "side"])
@pytest.mark.parametrize("eye", [EYE, (-1.5, 1.8, 1.2), (1.0, -2.0, 1.9)])
def test_the_walls_corners_fill_the_picture(wall, eye):
    m = p.off_axis(wall, eye)
    for u, v in ((0.0, 0.0), (wall.width, 0.0), (0.0, wall.height), (wall.width, wall.height)):
        x = (*wall.point(u, v), 1.0)
        a, b, _, w = (sum(row[k] * x[k] for k in range(4)) for row in m)
        assert (a / w, b / w) == pytest.approx((2 * u / wall.width - 1, 2 * v / wall.height - 1))


def test_depth_runs_from_near_to_far():
    m = p.off_axis(p.FRONT, EYE, near=0.5, far=20.0)
    for ahead, want in ((0.5, -1.0), (20.0, 1.0)):
        x = (*add(EYE, (0.0, ahead, 0.0)), 1.0)
        c, w = (sum(m[i][k] * x[k] for k in range(4)) for i in (2, 3))
        assert c / w == pytest.approx(want)


@pytest.mark.parametrize("wall", WALLS, ids=["front", "side"])
def test_matrix_agrees_with_a_stretched_string(wall):
    """A string from the eye to the virtual point pierces the wall where the matrix draws it."""
    rng = random.Random(3)
    m = p.off_axis(wall, EYE)
    for _ in range(200):
        x = add(wall.point(rng.uniform(0, wall.width), rng.uniform(0, wall.height)),
                scale(wall.normal, rng.uniform(-30.0, 0.8)))
        u, v = p.through(m, wall, x)
        spot = wall.point(u, v)
        assert norm(cross(unit(sub(x, EYE)), sub(spot, EYE))) < 1e-9
        assert dist(spot, p.drawn_at(wall, EYE, x)) < 1e-9
    behind = add(EYE, scale(wall.normal, 1.0))
    assert p.through(m, wall, behind) is None


def tiles():
    staff, aim = p.ARRANGEMENTS[2].staff, p.FRONT.point(0.5 * p.FRONT.width, 1.25)
    return {"gen1": [p.gen1_tile(staff, aim)], "gen2": p.gen2_tiles(staff, aim)}


@pytest.mark.parametrize("name", ["gen1", "gen2"])
def test_projector_pixels_go_out_and_come_back(name):
    for tile in tiles()[name]:
        for u, v in ((0.5, 0.5), (tile.width / 3, tile.height / 2), (tile.width - 1.0, 7.0)):
            ray = tile.ray(u, v)
            assert norm(ray) == pytest.approx(1.0)
            assert tile.pixel(add(tile.origin, scale(ray, 2.7))) == pytest.approx((u, v))
        right, down, ahead = tile.axes
        assert dot(cross(right, down), ahead) == pytest.approx(1.0)
        assert down[2] < 0  # the picture is the right way up
    assert len(tiles()["gen2"]) == 3
    assert len({(t.width, t.height) for t in tiles()["gen2"]}) == 1


@pytest.mark.parametrize("name", ["gen1", "gen2"])
def test_two_pass_picture_lands_where_the_viewer_must_see_it(name):
    for tile in tiles()[name]:
        got = p.two_pass_error(tile, EYE)
        assert got["worst_mm"] < 0.05 and got["share"] > 0.2


def test_two_pass_error_is_only_the_grid():
    """Half as fine a drawing is four times as wrong, as it should be between samples."""
    tile = tiles()["gen1"][0]
    coarse, fine = (p.two_pass_error(tile, EYE, columns=c, rows=r, grid=16)["mean_mm"]
                    for c, r in ((60, 34), (120, 68)))
    assert coarse / fine == pytest.approx(4.0, rel=0.35)


def test_two_pass_would_notice_a_wrong_eye():
    """Draw for one eye and look from another: millimetres, not micrometres."""
    x = add(p.FRONT.point(2.0, 1.2), (0.0, 2.0, 0.0))
    near = add(EYE, (0.01, 0.0, 0.0))
    assert 1e3 * dist(p.drawn_at(p.FRONT, EYE, x), p.drawn_at(p.FRONT, near, x)) == pytest.approx(4.0, rel=0.01)


def test_overlapping_projectors_agree():
    """A virtual point seen by two of the three lands on one spot of the wall through either."""
    three, checked = tiles()["gen2"], 0
    for k in range(60):
        spot = p.drawn_at(p.FRONT, EYE, (-3.0 + 0.1 * k, 5.0, 1.3))
        places = []
        for tile in three:
            at = tile.pixel(spot)
            if at and 0 <= at[0] <= tile.width and 0 <= at[1] <= tile.height:
                places.append(p.FRONT.meet(tile.origin, tile.ray(*at)))
        checked += len(places) > 1
        assert all(dist(a, spot) < 1e-9 for a in places)
    assert checked > 2


# --- swim -----------------------------------------------------------------------------------------

@pytest.mark.parametrize("depth, gain", [(0.0, 0.0), (3.0, 0.5), (math.inf, 1.0), (-1.5, -1.0), (-1.0, -0.5)])
def test_how_far_the_drawing_follows_the_viewer(depth, gain):
    assert p.slide_gain(3.0, depth) == pytest.approx(gain)


@pytest.mark.parametrize("depth", [-1.0, 0.5, 1.0, 8.0])
@pytest.mark.parametrize("speed, late", [(0.5, 0.016), (2.0, 0.060)])
def test_swim_formula_against_the_wall(speed, late, depth):
    """Move the eye, draw for where it was, and measure along the wall."""
    was, now = (0.0, 0.0, 1.6), (speed * late, 0.0, 1.6)
    x = (0.2, 3.0 + depth, 1.5)
    gap = dist(p.drawn_at(p.FRONT, was, x), p.drawn_at(p.FRONT, now, x))
    assert p.swim(speed, late, 3.0, depth) == pytest.approx(gap)


def test_delay_adds_up_and_a_late_warp_hides_the_drawing():
    for name, stages in p.PIPELINES.items():
        assert p.delay(name, late=False) == pytest.approx(1e-3 * sum(stages.values()))
        saved = 1e-3 * stages["draw the scene"] if "late warp" in name else 0.0
        assert p.delay(name) == pytest.approx(p.delay(name, late=False) - saved)
    assert len({tuple(s) for s in p.PIPELINES.values()}) == 1  # the same stages in every column


def test_late_warp_is_right_at_one_depth():
    assert p.late_warp_left(0.01, 1.0) == 0.0
    assert p.late_warp_left(0.01, 0.0) == pytest.approx(0.0025)
    assert p.late_warp_left(0.01, math.inf) == pytest.approx(0.0075)
    late = p.delay("Gen 2, 4K at 60 Hz, late warp", late=False) - p.delay("Gen 2, 4K at 60 Hz, late warp")
    assert late == pytest.approx(0.010)


def test_prediction_cuts_the_swim():
    for pipe, by in REPORT["study"]["delay"].items():
        for walk in ("strolling, looking around", "walking, glancing about", "hurrying"):
            cut = by[walk]["predicted"] / by[walk]["as seen"]
            assert cut < (0.7 if "ring" in pipe else 0.3), (pipe, walk)
        assert by["standing still"]["predicted"] < 4.0  # noise only, and still small


def test_swim_as_seen_is_what_the_formula_says():
    """Straight walk, no noise, no prediction: the trial and the one-line formula agree."""
    perfect = p.Watcher("perfect", 1e-9, 1e-9, 240.0, True)
    walk = p.Walk(HeadMotion(1.0, 0.0, distance=2.5), perfect, 0.036, predict=False, seconds=1.5)
    got = p.swim_errors(walk)
    # The filter reports the eye as last seen; walking adds a small bob to the 1 m/s.
    assert p.usual(got, 0.5) == pytest.approx(p.swim(1.0, 0.036, 2.5, 1.0), rel=0.10)


def test_a_still_viewer_sees_a_still_picture():
    """The predictor backs off when the speed it sees is only its own noise."""
    noisy = p.WATCHERS[1]
    late = 0.072
    held, let_go = (p.ViewerFilter(noisy, 2.5, doubt=d) for d in (3.0, 1e-9))
    rng = random.Random(5)
    far = {"held": [], "let_go": []}
    true = (2.5, 0.0, 0.0)
    for k in range(600):
        t = k / noisy.rate
        z = 1.0 + rng.gauss(0.0, noisy.near_far)
        seen = (2.5 * z, rng.gauss(0.0, noisy.across * 2.5), rng.gauss(0.0, noisy.across * 2.5))
        for name, f in (("held", held), ("let_go", let_go)):
            f.update(t, seen)
            if t > 1.0:
                far[name].append(norm(sub(f.at(t + late), true)))
    assert p.usual(far["held"]) < 0.75 * p.usual(far["let_go"])


def test_seeing_the_eyes_beats_seeing_the_hair():
    by = REPORT["study"]["watcher"]
    pair, face, back = (by[w.name]["walking, glancing about"]["predicted"] for w in p.WATCHERS)
    assert pair < 0.5 * face < 0.5 * back


# --- where to stand -------------------------------------------------------------------------------

def test_the_staffs_own_camera_does_not_see_the_viewers_eyes():
    for a in p.ARRANGEMENTS:
        assert not p.arrangement(a)["eye_faces_lens"], a.name
    assert p.face_angle((0.0, 0.0, p.EYE_HEIGHT), p.WALL_CAMERA) < p.PUPILS_TO


def test_shadow_by_blocking_light():
    """March along the wall and ask of each spot if the viewer's shoulders cut the ray from the staff."""
    staff, viewer = p.ARRANGEMENTS[0].staff, (0.0, 0.0, p.EYE_HEIGHT)
    ahead = unit((viewer[0] - staff[0], viewer[1] - staff[1], 0.0))
    side = (ahead[1], -ahead[0], 0.0)
    dark = []
    for k in range(4500):
        spot = p.FRONT.point(1e-3 * k, 1.5)
        ray = sub(spot, staff)
        t = dot(sub(viewer, staff), ahead) / dot(ray, ahead)
        at = add(staff, scale(ray, t))
        if abs(dot(sub(at, viewer), side)) < 0.25 and 0 < t < 1:
            dark.append(1e-3 * k)
    lo, hi = p.shadow(staff, viewer)
    assert (lo, hi) == pytest.approx((min(dark), max(dark)), abs=0.003)
    for a in p.ARRANGEMENTS[1:]:
        assert p.shadow(a.staff, a.viewer) is None


# --- slanted walls, corners, depth ----------------------------------------------------------------

def test_slanted_light_by_tracing_a_pixels_edges():
    for degrees in (0.0, 45.0, 60.0):
        a, half = math.radians(degrees), 1e-4
        lands = [3.0 * math.sin(x) / math.cos(a + x) for x in (-half, half)]  # along a wall turned by a, 3 m out
        got = p.slanted(a)
        assert (lands[1] - lands[0]) / (2 * 3.0 * half) == pytest.approx(got["stretch"], rel=1e-3)
        assert got["stretch"] * got["light"] == pytest.approx(1.0)


def test_a_rail_stays_straight_across_the_corner_only_for_the_tracked_eye():
    assert p.fold_kink(0.0) < 1e-3
    bends = [p.fold_kink(e) for e in (0.01, 0.03, 0.10)]
    assert bends == sorted(bends) and bends[0] > 0.0
    assert bends[2] / bends[0] == pytest.approx(10.0, rel=0.25)


def test_a_wrong_room_map_cuts_the_line_unless_the_staff_is_at_the_eye():
    assert p.fold_break(0.0, p.ARRANGEMENTS[2].staff) == pytest.approx(0.0, abs=1e-9)
    ahead, beside = (p.fold_break(0.006, at) for at in (p.ARRANGEMENTS[2].staff, (0.0, 0.0, 1.65)))
    assert ahead > 5 * beside
    assert p.fold_break(0.006, (0.0, 0.0, p.EYE_HEIGHT)) < 1e-9  # light and sight share a line


def test_two_eyes_by_their_own_directions():
    left, right = (-p.HALF_PUPIL_GAP, 0.0, 0.0), (p.HALF_PUPIL_GAP, 0.0, 0.0)

    def between(depth):
        x = (0.0, 3.0 + depth, 0.0)
        return angle_between(sub(x, left), sub(x, right))

    assert p.eyes_disagree(3.0, 1.0) == pytest.approx(between(0.0) - between(1.0), rel=1e-3)
    assert p.eyes_disagree(3.0, math.inf) == pytest.approx(between(0.0), rel=1e-3)
    assert p.eyes_disagree(3.0, 0.0) == 0.0


def test_room_to_move_ends_at_the_pictures_edge():
    out, picture = 1.0, 4.5
    step = p.room_to_move(out, picture)
    x = (0.0, 3.0 - out, 1.5)  # stands out of FRONT, in front of its middle
    spot = p.drawn_at(p.FRONT, (step, 0.0, 1.5), x)
    assert abs(spot[0]) == pytest.approx(0.5 * picture)
    assert p.room_to_move(2.0, picture) < p.room_to_move(1.0, picture)


# --- company --------------------------------------------------------------------------------------

@pytest.mark.parametrize("aside, depth", [(0.3, 0.5), (1.0, 1.0), (2.0, 3.0)])
def test_what_a_guest_sees_by_hand(aside, depth):
    """The picture is drawn for x = 0 and the guest stands at x = aside, both 3 m from the wall."""
    drawn = aside * depth / (3.0 + depth)  # how far toward the tracked person it is painted
    got = p.misplaced((aside, 0.0, p.EYE_HEIGHT), (0.0, 0.0, p.EYE_HEIGHT), depth)
    assert math.tan(got) == pytest.approx(drawn / 3.0, rel=1e-6)


def test_patterns_on_the_wall_are_right_for_everyone():
    for aside in (0.5, 2.0):
        assert p.misplaced((aside, 0.0, 1.6), (0.0, 0.0, 1.6), 0.0) == pytest.approx(0.0, abs=1e-9)


def test_fair_view_is_the_smallest_circle():
    rng = random.Random(11)
    for n in (2, 3, 5):
        people = [(rng.uniform(-1.5, 1.5), rng.uniform(-1.0, 1.0), 1.6) for _ in range(n)]
        x, y, _ = p.fair_view(people)

        def reach(a, b, crowd=people):
            return max(math.hypot(a - q[0], b - q[1]) for q in crowd)

        best = min(reach(-1.5 + 0.02 * i, -1.0 + 0.02 * j) for i in range(151) for j in range(101))
        assert reach(x, y) <= best + 1e-9
        assert reach(x, y) > best - 0.02


def test_shared_depth_is_as_deep_as_the_limit_allows():
    pair = [(-0.5, 0.0, 1.62), (0.5, 0.0, 1.62)]
    view = p.fair_view(pair)
    k = p.shared_depth(pair, view)
    assert 0.0 < k < 1.0
    assert max(p.misplaced(v, view, k) for v in pair) == pytest.approx(p.LIMIT, rel=1e-6)
    assert p.shared_depth(pair[:1], pair[0]) == 1.0
    wide = [(-1.2, 0.0, 1.62), (1.2, 0.0, 1.62)]
    assert p.shared_depth(wide, p.fair_view(wide)) < k


def test_audience_follows_one_and_fades_for_two():
    guest, crowd, dt = (1.0, 0.0, 1.62), p.Audience(), 1 / 60
    seen = []
    for k in range(int(20 / dt)):
        t = k * dt
        me = (0.1 * math.sin(t), 0.0, 1.62)
        people = [me, guest] if 5.0 <= t < 12.0 else [me]
        seen.append((t, me, *crowd.step(t, people)))

    def at(when):
        return seen[round(when / dt)]

    for when in (1.0, 4.9, 6.9):  # alone, and for two seconds after the guest walks in
        t, me, view, depth = at(when)
        assert view == me and depth == pytest.approx(1.0)
    _, me, view, depth = at(11.9)
    assert view[0] == pytest.approx(0.5 * (me[0] + guest[0]), abs=0.08) and 0.7 < depth < 0.95
    _, me, view, depth = at(19.9)
    assert view == me and depth > 0.97
    steps = [dist(a[2], b[2]) for a, b in zip(seen, seen[1:])]
    assert max(steps) < 0.16  # never a jump across the room
    held = crowd.step(20.0, [])
    assert held[0] == seen[-1][2]  # nobody there: hold still


def test_a_passer_by_changes_nothing():
    crowd = p.Audience()
    me, dt = (0.0, 0.0, 1.62), 1 / 60
    for k in range(int(6 / dt)):
        t = k * dt
        view, depth = crowd.step(t, [me, (1.5, 0.2, 1.7)] if 2.0 < t < 3.5 else [me])
        assert view == me and depth == 1.0


# --- the pictures ---------------------------------------------------------------------------------

def test_the_tracked_viewer_sees_the_hall_and_the_guest_does_not():
    """What the wall shows a tracked viewer is what a hole in the wall would show."""
    here, there = (-1.0, 0.0, 1.62), (1.0, 0.0, 1.62)
    small = {"width": 42, "height": 28}
    wall = p.seen_by(here, here, **small)
    bent = p.seen_by(here, there, **small)
    forward = unit(sub(p.FRONT.point(0.5 * p.FRONT.width, 1.25), here))
    right = unit(cross(forward, (0.0, 0.0, 1.0)))
    up = cross(right, forward)
    hole = []
    for j in range(28):
        for i in range(42):
            x, y = (2 * (i + 0.5) / 42 - 1) * 0.62, (1 - 2 * (j + 0.5) / 28) * 0.62 * 28 / 42
            hole.append(p.gallery_colour(here, unit(add(forward, add(scale(right, x), scale(up, y))))))
    same = sum(max(abs(a - b) for a, b in zip(m, n)) < 1e-6 for m, n in zip(wall, hole))
    assert same > 0.995 * len(hole)
    different = sum(max(abs(a - b) for a, b in zip(m, n)) > 0.02 for m, n in zip(wall, bent))
    assert different > 0.3 * len(hole)


# --- the computer ---------------------------------------------------------------------------------

def test_pixel_counts():
    rates = {name: p.load(name)["pixels_per_s"] for name in p.RASTERS}
    assert rates["Gen 2, three 4K at 60 Hz"] == rates["Gen 2, three 1080p at 240 Hz"] == 1_492_992_000
    assert rates["Gen 1, 720p at 60 Hz"] == 55_296_000


def test_half_detail_is_a_quarter_of_the_drawing():
    name = "Gen 1, 720p at 60 Hz"
    full, half = p.load(name), p.load(name, 0.5)
    warp = 60.0 * full["pixels_per_s"] * 1e-9
    assert (half["gflops"] - warp) / (full["gflops"] - warp) == pytest.approx(0.25)


def test_which_computer_can():
    cm5, nano, nx, pc = p.BOARDS
    one, three = "Gen 1, 720p at 60 Hz", "Gen 2, three 4K at 60 Hz"
    assert not p.fits(cm5, one)["ok"] and p.fits(cm5, one, 0.5)["ok"]
    assert p.fits(nano, one)["ok"] and p.fits(nx, one)["ok"]
    for board in (cm5, nano, nx):
        assert not p.fits(board, three, 0.5)["ok"], board.name
    assert p.fits(nx, three, 0.5)["arithmetic"] < 1.0 and not p.fits(nx, three, 0.5)["outputs"]
    assert p.fits(pc, three)["ok"]


def test_command_rebuilds_the_committed_figure(tmp_path, capsys):
    """If this fails, run: python3 -m sim parallax --out docs/figures"""
    figures = Path(__file__).resolve().parent.parent / "docs/figures"
    assert main(["parallax", "--out", str(tmp_path), "--tables"]) == 0
    assert capsys.readouterr().out.count("|---") > 5
    assert difference(json.loads((tmp_path / "parallax.json").read_text()), REPORT) is None
    text = (tmp_path / "holodeck_parallax_view.svg").read_text()
    drawn = re.sub(r'base64,[^"]*', "", text)  # the pictures inside are data, not words
    assert ET.fromstring(text).tag.endswith("svg") and "nan" not in drawn
    assert len(text) == pytest.approx(len((figures / "holodeck_parallax_view.svg").read_text()), rel=0.02)
