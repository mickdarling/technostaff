"""The four films: every one runs from end to end, plays everywhere, says what is simulated, and shows what it claims.

The films are made small and jerky here, through the same scenes. That needs OpenCV, moderngl and ffmpeg, as in the live
job on GitHub, and is skipped without them. The last tests look at the finished films in ``cad/renders/demos``.
"""
import json
import math
import re
import shutil
import subprocess
from pathlib import Path

import pytest

from demos import render_video_showcase as show
from demos.showcase.page import HONEST, WIDE, Page
from demos.showcase.reel import FULL, PLAYS, QUICK
from sim.versions import FILMS, label

WHY = show.missing()
needs_all = pytest.mark.skipif(WHY is not None, reason=str(WHY))
PROBE = shutil.which("ffprobe")
needs_probe = pytest.mark.skipif(PROBE is None, reason="ffprobe is not installed")
DONE = sorted(show.OUT.glob("demo_*.mp4"))


def probe(path: Path) -> dict:
    said = subprocess.run([str(PROBE), "-v", "error", "-count_packets", "-show_streams", "-show_format", "-of", "json",
                           str(path)], capture_output=True, text=True, check=True)
    return json.loads(said.stdout)


def plays_everywhere(path: Path, width: int, height: int, frames: int) -> None:
    """What QuickTime, Photos, an iPhone and a browser ask for."""
    told = probe(path)
    video, = told["streams"]
    assert (video["codec_name"], video["pix_fmt"], video["profile"]) == ("h264", "yuv420p", "High")
    assert (video["width"], video["height"], int(video["nb_read_packets"])) == (width, height, frames)
    assert video["color_space"] == "bt709" and video["codec_tag_string"] == "avc1"
    assert "Simulated" in told["format"]["tags"]["comment"]
    begin = path.read_bytes()[:4096]
    assert b"moov" in begin, "a browser can begin before all of it is there"


@pytest.fixture(scope="module")
def folder(tmp_path_factory):
    return tmp_path_factory.mktemp("films")


# GLSL 3.30, section 3.6: words kept for later. Some compilers let them pass as names. Linux does not.
RESERVED = set("""common partition active asm class union enum typedef template this packed goto inline noinline
    volatile public static extern external interface long short half fixed unsigned superp input output hvec2 hvec3
    hvec4 fvec2 fvec3 fvec4 sampler3DRect filter sizeof cast namespace using row_major""".split())


@needs_all
def test_shaders_keep_to_the_standard_and_not_to_one_maker_s_card(tmp_path):
    from demos.showcase import dark_eyes, stage
    pairs = {"room": (stage.CORNERS, "#version 330\n" + stage.ROOM), "solid": (stage.SOLID, stage.SOLID_COLOUR),
             "shrink": (stage.CORNERS, stage.SHRINK), "spread": (stage.CORNERS, stage.SPREAD),
             "broken": (stage.CORNERS, dark_eyes.BROKEN.lstrip())}
    for name, both in pairs.items():
        for text in both:
            words = set(re.findall(r"[A-Za-z_]\w*", re.sub(r"//.*", "", text)))
            assert not words & RESERVED, (name, words & RESERVED)
        checker = shutil.which("glslangValidator")
        if checker:
            paths = [tmp_path / f"{name}.vert", tmp_path / f"{name}.frag"]
            for path, text in zip(paths, both):
                path.write_text(text)
            done = subprocess.run([checker, "-l", *paths], capture_output=True, text=True, timeout=60)
            assert done.returncode == 0, done.stdout


CLAIMS = {
    1: lambda n: (n["spots"] > 1000 and n["scan_mm"] < 5.0 and n["eye_cm"] < 10.0 and 15.0 < n["shade"] < 60.0
                  and n["look_lux"] == 0.0 and n["look_white"] > 3000.0),
    2: lambda n: n["sharper"] > 1.9 and n["on_target"] > 0.5,
    3: lambda n: n["most_lux"] == 0.0 and n["bare_lux"] > 1000.0 and n["white"] > 0 and n["spare_cm"] > 5.0,
    4: lambda n: (n["stayed_1"] == n["stayed_2"] == 1.0 and n["felt_2"] > 20.0 and 9.0 < n["cut_lean"] < 15.0
                  and n["mirror_ms"] < 20.0 and n["mirror_beyond"] < 2.5),
}


@needs_all
@needs_probe
@pytest.mark.parametrize("number", sorted(show.FILMS))
def test_a_film_runs_through_and_shows_what_it_claims(folder, number, monkeypatch):
    from demos.showcase.stage import Stage

    taken, photograph = [], Stage.photograph

    def watched(self, view, room, lamps=(), figures=(), *more, **named):
        taken.append((view.origin, list(figures)))
        return photograph(self, view, room, lamps, figures, *more, **named)

    monkeypatch.setattr(Stage, "photograph", watched)
    note = show.make(number, folder, QUICK)
    # Whoever's eyes the camera is, their body is in the room and throws its shadow (#102).
    eyes = [f.eyes for _, figures in taken for f in figures]
    through = [(at, figures) for at, figures in taken if any(math.dist(at, e) < 0.05 for e in eyes)]
    assert len(through) > 5 if number in (1, 2) else not through
    for at, figures in through:
        assert [f.seen for f in figures if math.dist(f.eyes, at) < 0.05] == [False]
    if number == 1:  # and at the same moment somebody at the side sees them there
        seen = [f.eyes for _, figures in taken for f in figures if f.seen]
        assert seen == [at for at, _ in through]
    film = folder / note["file"]
    plays_everywhere(film, 320, 180, note["frames"])
    assert note["seconds"] >= 4.0 and film.stat().st_size > 10_000
    assert len(note["stills"]) >= 3 and all((folder / s).stat().st_size > 2_000 for s in note["stills"])
    assert CLAIMS[number](note["found"]), "; ".join(f"{k} {v}" for k, v in note["found"].items())
    assert set(note["found"]) <= set(show.MEANS), "a number that the page cannot explain"
    raw = subprocess.run(["ffmpeg", "-v", "error", "-i", str(film), "-vf", "fps=1", "-f", "rawvideo", "-pix_fmt",
                          "gray", "-"], capture_output=True, check=True).stdout
    size = 320 * 180
    pictures = [raw[k:k + size] for k in range(0, len(raw), size)]
    assert len(pictures) >= 4 and all(max(p) - min(p) > 100 for p in pictures), "no empty frame"
    assert len(set(pictures)) >= 3, "and it moves"


@needs_all
def test_half_a_film_is_not_left_behind(tmp_path, monkeypatch):
    from demos.showcase import living_room

    def breaks(reel):
        reel.add(living_room.Page(320))
        raise RuntimeError("the program fell over")

    monkeypatch.setattr(living_room, "film", breaks)
    with pytest.raises(RuntimeError, match="fell over"):
        show.make(1, tmp_path, QUICK)
    assert not list(tmp_path.glob("*"))


def test_it_says_what_is_missing(monkeypatch, capsys, tmp_path):
    monkeypatch.setattr(show.shutil, "which", lambda name: None)
    assert show.main(["--out", str(tmp_path / "films")]) == 1
    assert "ffmpeg is not installed" in capsys.readouterr().err
    assert not (tmp_path / "films").exists()


def test_the_real_thing_is_1080p_and_honest():
    assert (FULL.width, FULL.width * 9 // 16, FULL.rate) == (1920, 1080, 30)
    assert "format=yuv420p" in PLAYS[1] and "libx264" in PLAYS
    assert "SIMULATED" in HONEST and "REAL" in HONEST


@needs_all
@pytest.mark.parametrize("name", [n for n in FILMS if n.startswith("demo_")])
def test_every_frame_says_which_design_it_shows(name, monkeypatch):
    said, write = [], Page.write

    def heard(self, words, x, y, *more, **named):
        said.append((words, x, write(self, words, x, y, *more, **named)))
        return said[-1][-1]

    monkeypatch.setattr(Page, "write", heard)
    Page(WIDE, label(name)).titles("title", "programs")
    honest, design = (next(s for s in said if s[0] == w) for w in (HONEST, label(name)))
    assert design[2] == WIDE - 40 and design[2] - Page().long(design[0], 24, 600) > honest[2] + 30, "side by side"


@pytest.mark.skipif(not DONE, reason="no films are kept here")
def test_the_kept_films_and_their_page_belong_together():
    notes = [json.loads(p.with_suffix(".json").read_text(encoding="utf-8")) for p in DONE]
    assert sorted(n["film"] for n in notes) == sorted(show.FILMS)
    assert (show.OUT / "README.md").read_text(encoding="utf-8") == show.summary(show.OUT)
    for path, note in zip(DONE, notes):
        assert note["size"] == [1920, 1080] and path.stat().st_size < 12e6
        assert note["design"] == label(path.name), "drawn before its name was settled: make the film again"
        assert CLAIMS[note["film"]](note["found"]), note
        assert all((show.OUT / s).exists() for s in note["stills"])
        assert path.name in (show.ROOT / "README.md").read_text(encoding="utf-8")
        if PROBE:
            plays_everywhere(path, 1920, 1080, note["frames"])
