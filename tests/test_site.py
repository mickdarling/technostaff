"""The page where the films play: every link to a film leads to a player, and nothing plays by itself (#103)."""
import re
import struct
from dataclasses import replace
from html.parser import HTMLParser
from pathlib import Path

import pytest

from demos import render_video_showcase as show
from demos import site

ROOT = Path(__file__).resolve().parents[1]
README = (ROOT / "README.md").read_text(encoding="utf-8")
WORKFLOW = (ROOT / ".github/workflows/pages.yml").read_text(encoding="utf-8")
EMPTY = {"meta", "link", "br", "img", "source", "hr"}


class Reader(HTMLParser):
    """Which sections there are, and the players in each. It stops at a tag that is not closed."""

    def __init__(self):
        super().__init__()
        self.open, self.players, self.links, self.tags, self.section = [], {}, [], [], None
        self.loads = []  # what a browser fetches without a click

    def handle_starttag(self, tag, attrs):
        named = dict(attrs)
        self.tags.append(tag)
        if tag not in EMPTY:
            self.open.append(tag)
        if tag == "section":
            self.section = named["id"]
            assert self.section not in self.players, "two places with one name"
            self.players[self.section] = []
        elif tag == "video":
            self.players[self.section].append(named)
        elif tag == "a":
            self.links.append(named)
        self.loads += [named[k] for k in ("src", "poster") if k in named]
        if tag == "link":
            self.loads.append(named["href"])

    def handle_endtag(self, tag):
        assert self.open.pop() == tag, f"</{tag}> closes something else"


@pytest.fixture(scope="module")
def bundle(tmp_path_factory):
    out = tmp_path_factory.mktemp("site")
    assert site.main(["--out", str(out)]) == 0
    return out


@pytest.fixture(scope="module")
def page(bundle):
    reader = Reader()
    reader.feed((bundle / "index.html").read_text(encoding="utf-8"))
    reader.close()
    assert not reader.open, "a tag was left open"
    return reader


def test_every_film_has_a_player_that_waits_for_a_click(bundle, page):
    assert list(page.players) == ["living-room", "foveated", "eye-safety", "open-crown", "volume-in-a-stick"]
    for anchor, players in page.players.items():
        player, = players
        assert {"controls", "playsinline"} <= set(player) and player["preload"] == "metadata", anchor
        assert (bundle / player["src"]).stat().st_size > 1e6, anchor
        assert (bundle / player["poster"]).stat().st_size > 1e4, anchor
    assert "autoplay" not in (bundle / "index.html").read_text(encoding="utf-8").lower()


def test_every_film_in_the_repository_is_there(bundle):
    kept = {p.name for p in (ROOT / "cad" / "renders").rglob("*.mp4")}
    assert {p.name for p in bundle.glob("*.mp4")} == kept


def test_a_film_begins_before_all_of_it_is_there(bundle, tmp_path):
    for path in bundle.glob("*.mp4"):
        assert site.begins_at_once(path), path.name

    def box(kind, size):
        return struct.pack(">I4s", 8 + size, kind) + bytes(size)

    late = tmp_path / "late.mp4"
    late.write_bytes(box(b"ftyp", 24) + box(b"mdat", 400) + box(b"moov", 60))
    assert not site.begins_at_once(late)
    with pytest.raises(ValueError, match="late.mp4 would not play until all of it is there"):
        site.build(tmp_path / "out", [replace(site.VOLUME, path=late)])
    assert not (tmp_path / "out").exists()
    for broken in (b"", b"\0\0\0\0junk", b"\0\0"):
        late.write_bytes(broken)
        assert not site.begins_at_once(late)


@pytest.mark.parametrize("name", ["README.md", "CONCEPT.md", "docs/HOLODECK_PARALLAX.md",
                                  "cad/renders/demos/README.md"])
def test_links_to_films_lead_to_a_player(bundle, page, name):
    text = (ROOT / name).read_text(encoding="utf-8")
    anchors = re.findall(re.escape(show.PAGES) + r"#([\w-]+)", text)
    assert anchors and set(anchors) <= set(page.players), set(anchors) - set(page.players)
    files = {Path(t).name for t in re.findall(r"\]\(([^)]+\.mp4)\)", text)}
    assert files <= {p.name for p in bundle.glob("*.mp4")}
    assert not re.search(r"!\[[^]]*\]\([^)]+\)\]\([^)]+\.mp4\)", text), "a picture to click leads to a download"


def test_the_readme_shows_every_film_with_the_cover_it_has_on_the_page(page):
    shown = dict(re.findall(r"!\[[^]]*\]\(([^)]+)\)\]\(" + re.escape(show.PAGES) + r"#([\w-]+)\)", README))
    assert {anchor: Path(cover).name for cover, anchor in shown.items()} == {
        anchor: player["poster"] for anchor, (player,) in page.players.items()}
    for film in site.films():
        assert f"({film.link})" in README and film.path.name in README
        assert f"{film.seconds:.0f} s" in README or f"{film.seconds:.0f}-second" in README, film.title


def test_it_stands_on_its_own_and_keeps_to_the_truth(bundle, page):
    for what in page.loads:
        assert what == "data:," or (bundle / what).exists(), f"{what} comes from elsewhere"
    assert "script" not in page.tags
    text = (bundle / "index.html").read_text(encoding="utf-8")
    assert text.count("are simulated") == len(show.FILMS) and "not a recording" in text
    for link in page.links:
        target = link["href"]
        if target.startswith("#"):
            assert target[1:] in page.players
        elif target.startswith(f"{site.CODE}/blob/main/"):
            assert (ROOT / target.removeprefix(f"{site.CODE}/blob/main/").partition("#")[0]).exists(), target
        else:
            assert target.startswith(site.CODE) or "download" in link or (bundle / target).exists(), target


def test_every_film_that_can_be_made_has_a_place_on_the_page():
    assert sorted(show.ANCHORS) == sorted(site.COVERS) == sorted(show.SHOWS) == sorted(show.FILMS)
    assert len(set(show.ANCHORS.values())) == len(show.ANCHORS)


def test_github_publishes_it_after_every_push_to_main():
    assert re.search(r"^  push:\n    branches: \[main\]$", WORKFLOW, re.M) and "pull_request" not in WORKFLOW
    assert re.search(r"^permissions:\n  contents: read\n  pages: write\n  id-token: write$", WORKFLOW, re.M)
    steps = ("python -m demos.site --out out/site", "actions/configure-pages@", "actions/upload-pages-artifact@",
             "path: out/site", "actions/deploy-pages@")
    places = [WORKFLOW.index(s) for s in steps]
    assert places == sorted(places)
    assert "secrets." not in WORKFLOW and "pip install" not in WORKFLOW
