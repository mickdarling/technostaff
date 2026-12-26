"""Two modes of one window: locked to a person's eyes, or to a film camera's lens."""

import math

import pytest

from sim import volume as v
from sim.holodeck import CINEBEAM, HD309
from sim.parallax import FRONT, gen1_tile, gen2_tiles, off_axis, through
from sim.vec import add, dot, scale, sub

REPORT = v.report()


# --- one window, two things to lock it to --------------------

def photograph(camera: v.Camera, x):
    """Where a pinhole camera records a point, in pixels from the middle."""
    r, u, f = camera.axes
    d = sub(x, camera.eye)
    grain = camera.sensor[0] / camera.pixels
    return dot(d, r) / dot(d, f) * camera.focal / grain, dot(d, u) / dot(d, f) * camera.focal / grain


@pytest.mark.parametrize("eye", [(0.0, 0.0, 1.5), (-1.2, 0.8, 1.7), (1.5, 1.6, 0.9)])
def test_a_camera_films_the_flat_picture_as_if_the_scene_were_there(eye):
    """Creator mode is the same matrix with the lens in place of the eye. The film cannot tell."""
    camera = v.Camera(eye=eye)
    matrix = off_axis(FRONT, eye)
    for u, h, depth in ((0.8, 0.6, 0.3), (2.2, 1.4, 2.0), (3.6, 2.1, 40.0), (1.4, 1.0, 4000.0)):
        thing = add(FRONT.point(u, h), scale(FRONT.normal, -depth))
        got = through(matrix, FRONT, thing)
        painted = FRONT.point(*got)
        assert photograph(camera, painted) == pytest.approx(photograph(camera, thing), abs=1e-5)


def test_a_picture_locked_to_the_wrong_lens_shows():
    near, far = (add(FRONT.point(2.2, 1.4), scale(FRONT.normal, -d)) for d in (0.3, 40.0))
    lens, beside = v.Camera(), v.Camera(eye=(0.3, 0.0, 1.5))
    matrix = off_axis(FRONT, lens.eye)
    slips = [photograph(beside, FRONT.point(*through(matrix, FRONT, x)))[0] - photograph(beside, x)[0]
             for x in (near, far)]
    assert abs(slips[1] - slips[0]) > 100  # pixels


def test_the_frame_of_a_lens():
    wide, tall = (math.degrees(a) for a in v.Camera().field)
    assert (wide, tall) == pytest.approx((39.2, 22.6), abs=0.1)
    across, up = v.Camera().picture(3.0)
    half = across / 2
    assert v.Camera().inside((half - 0.01, 3.0, 1.4)) and not v.Camera().inside((half + 0.03, 3.0, 1.4))
    assert v.Camera(margin=math.radians(2.0)).inside((half + 0.03, 3.0, 1.4))
    assert up == pytest.approx(across * 14.0 / 24.9)


# --- inner and outer --------------------

@pytest.mark.parametrize("mode", v.MODES)
def test_inner_and_outer_make_up_the_wall(mode):
    for share in REPORT["modes"][mode].values():
        assert share["inner"] + share["outer"] == pytest.approx(share["on_wall"])
        assert share["work"]["times_richer"] == pytest.approx(1.0 / share["work"]["of_full"])


def test_a_tighter_view_leaves_more_to_spend():
    order = ["A person, whole view", "A person, only where the eyes point", "A camera, 35 mm lens",
             "A camera, 85 mm lens"]
    for rig in ("Gen 1, 720p at 60 Hz", "Gen 2, three 4K at 60 Hz"):
        richer = [REPORT["modes"][m][rig]["work"]["times_richer"] for m in order]
        assert richer == sorted(richer) and richer[0] < 1.05
    # The limit is a wall that is all background: a sixteenth of the work.
    assert max(richer) < 1 / v.OUTER**2


def test_the_inner_part_has_the_sharpness_the_optics_give():
    """Splitting the wall moves effort. It makes no new pixels, except where a projector zooms in."""
    ppd = REPORT["ppd"]
    assert ppd["gen1"] == pytest.approx(v.effective_ppd(HD309, 3.0))
    assert ppd["gen2"] == pytest.approx(v.effective_ppd(CINEBEAM, 3.0))
    assert ppd["led"] < ppd["gen1"] < ppd["gen2"] < ppd["gen2_zoomed"] < 2 * ppd["gen2"]
    assert v.seen_ppd(CINEBEAM, 3.0, 6.0) == pytest.approx(2 * ppd["gen2"])  # further back, finer


def test_the_margin_covers_a_quick_turn_of_the_head_and_a_pan():
    assert REPORT["head_turn_margin_deg"] < REPORT["fade_deg"]
    lag = REPORT["margins"]
    assert lag["Gen 2, 4K at 60 Hz, late warp"]["margin_deg"] < 2.0
    assert lag["A large LED stage, 8 film frames"]["ms"] == pytest.approx(333.3, abs=0.1)


# --- exposure --------------------

def test_exposure_follows_the_ordinary_rules():
    assert v.iso(80.0) == pytest.approx(v.iso(40.0) / 2)
    assert v.iso(40.0, stop=4.0) == pytest.approx(2 * v.iso(40.0, stop=2.83), rel=0.01)
    # A sheet of white paper in full sun, 100,000 lux: sunny sixteen says f/16 and 1/ISO.
    sun = 100_000 * 0.9 / math.pi
    assert v.iso(sun, stop=16.0, shutter=1 / 100) == pytest.approx(100, rel=0.6)


def test_only_gen_2_is_bright_enough_to_film():
    light = REPORT["exposure"]
    assert light["Gen 2, one projector"]["iso_60"] < 800 < 10_000 < light["Gen 1"]["iso"]
    assert 4.5 < REPORT["brighter_led_stops"] < 6.0
    for rig in light.values():
        assert rig["set"]["stops_short"] > 2.0  # the wall alone never lights the actor


def test_light_from_a_wall_onto_the_actor():
    """Against a sum over small patches of the wall."""
    n, distance = 160, 1.5
    total = 0.0
    for i in range(n):
        for j in range(n):
            x, y = ((i + 0.5) / n - 0.5) * 4.5, ((j + 0.5) / n - 0.5) * 2.5
            far = x * x + y * y + distance**2
            total += (distance**2 / far**2) * (4.5 / n) * (2.5 / n)
    assert v.sees(distance) == pytest.approx(total, rel=1e-3)
    assert v.sees(1e-3) == pytest.approx(math.pi, rel=1e-2)  # pressed against it, the wall is all there is


def test_stray_light_ruins_a_white_wall_long_before_an_led_panel():
    c = REPORT["contrast"]
    assert c["20"]["gen2"] < 10 < 1000 < c["20"]["led"]
    for rig in ("gen1", "gen2", "led"):
        falling = [c[k][rig] for k in ("1", "5", "20", "100")]
        assert falling == sorted(falling, reverse=True)


# --- shutter --------------------

def counted(exposure, cycle, share, steps=600):
    """Light caught by exposures that start at every phase of the cycle, summed the slow way."""
    fine = 400
    got = []
    for k in range(0, steps, 6):
        start = cycle * k / steps
        n = round(exposure / cycle * fine)
        got.append(sum(((start + exposure * (i + 0.5) / n) / cycle) % 1.0 < share for i in range(n)) / n)
    return (max(got) - min(got)) / (sum(got) / len(got))


@pytest.mark.parametrize("name", v.SHUTTERS)
def test_bands_agree_with_counting_the_light(name):
    x = v.SHUTTERS[name].exposure
    for cycle in (1 / 240,):
        assert v.ripple(x, cycle) == pytest.approx(counted(x, cycle, v.DLP_SHARE), abs=0.03)


def test_which_shutters_are_clean():
    s = REPORT["shutters"]
    for name in ("24 fps, 1/60 s (144°)", "30 fps, 1/60 s (180°)", "60 fps, 1/60 s (360°)"):
        assert max(s[name][k] for k in ("gen1", "gen2_60", "gen2_240")) < 1e-9
    film = s["24 fps, 1/48 s (180°)"]
    assert film["gen1"] > 0.5 and film["gen2_240"] < 1e-9 and film["frames_240"] == pytest.approx(5.0)
    assert film["frames_60"] == pytest.approx(1.25)  # clean in brightness, but it mixes two pictures
    assert min(s["24 fps, 1/50 s (173°)"][k] for k in ("gen1", "gen2_60", "gen2_240")) > 0.1


def test_two_free_clocks_cross_every_few_minutes():
    assert REPORT["drift"]["minutes_between_lines"] == pytest.approx(1 / (60 * 50e-6) / 60)


# --- moire and shadow --------------------

def test_the_projector_beats_the_led_wall_on_moire():
    grid = REPORT["moire"]
    assert grid["on the wall"]["projector"]["share"] < 0.05 < 1.0 < grid["on the wall"]["led"]["share"]
    assert grid["on the actor"]["led"]["share"] < 0.05  # which is why stages keep the wall out of focus


def test_a_staff_to_the_side_hides_its_shadow():
    lamps = REPORT["lamps"]
    assert lamps["Beside the camera, 0.6 m to the right"]["shadow_m"] > 0.4
    for name in ("Off to one side, level with the actor", "Off to one side, ahead of the actor"):
        assert lamps[name]["shadow_m"] == 0.0 and not lamps[name]["actor_lit"]
    # On the lens axis the shadow is there, exactly behind the actor.
    assert v.shadow_shows(v.LENS, v.LENS, v.ACTOR) == pytest.approx(0.0, abs=1e-9)


def test_the_rigs_are_the_ones_on_the_other_pages():
    aim, staff = v.AIM, v.STAFF
    assert len(gen2_tiles(staff, aim)) == 3 and gen1_tile(staff, aim).width == HD309.width
