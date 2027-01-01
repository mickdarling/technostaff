"""The page where the films play, for GitHub Pages. One file of HTML, the films, and a picture for each.

    python -m demos.site                  # into out/site
    python -m demos.site --out _site

A link to an MP4 on GitHub offers a download. Here the film plays when somebody clicks it, and not before.
``.github/workflows/pages.yml`` runs this after every push to ``main`` and publishes what it makes. The films come from
``cad/renders``, and their captions and numbers from the notes beside them. A new film needs a name, a link and a cover
in the tables here and in ``render_video_showcase``, and nothing else.
"""
from __future__ import annotations

import argparse
import json
import shutil
import struct
from collections.abc import Sequence
from dataclasses import dataclass
from html import escape
from pathlib import Path

from .render_video_showcase import ANCHORS, MEANS, OUT, PAGES, ROOT, SHOWS

CODE = "https://github.com/mickdarling/technostaff"
COVERS = {1: "window", 2: "sharp", 3: "walks_through", 4: "falling"}  # the still before the film plays: README's too
STYLE = """
:root { color-scheme: light dark; --page: #ffffff; --ink: #1b1b1b; --quiet: #5c5c5c; --line: #dcdcdc; --link: #1f5fae; }
@media (prefers-color-scheme: dark) {
  :root { --page: #111111; --ink: #efefef; --quiet: #a3a3a3; --line: #333333; --link: #7db4f5; }
}
* { box-sizing: border-box; }
body { margin: 0 auto; max-width: 68rem; padding: 1.5rem 1rem 4rem; background: var(--page); color: var(--ink);
  font: 1.0625rem/1.5 system-ui, -apple-system, "Segoe UI", Roboto, sans-serif; }
h1 { font-size: 1.9rem; line-height: 1.2; margin: 0 0 0.5rem; }
h2 { font-size: 1.4rem; line-height: 1.25; margin: 0 0 0.75rem; }
h2 a { color: inherit; text-decoration: none; }
p { margin: 0.75rem 0; max-width: 46rem; }
a { color: var(--link); }
nav ul { display: flex; flex-wrap: wrap; gap: 0.25rem 1.25rem; list-style: none; margin: 1rem 0 0; padding: 0; }
nav a { display: inline-block; padding: 0.35rem 0; }
section { border-top: 1px solid var(--line); margin-top: 2rem; padding-top: 1.5rem; scroll-margin-top: 0.5rem; }
video { display: block; width: 100%; height: auto; aspect-ratio: 16 / 9; background: #000000; border-radius: 4px; }
.quiet { color: var(--quiet); font-size: 0.95rem; }
.links a { margin-right: 1.25rem; }
summary { cursor: pointer; padding: 0.35rem 0; }
table { border-collapse: collapse; width: 100%; max-width: 46rem; font-size: 0.95rem; }
th, td { border-bottom: 1px solid var(--line); font-weight: normal; padding: 0.35rem 0; text-align: left;
  vertical-align: top; }
td { font-variant-numeric: tabular-nums; padding-left: 1rem; text-align: right; }
"""


@dataclass(frozen=True)
class Film:
    anchor: str
    title: str
    path: Path
    poster: Path
    shows: str
    honest: str  # what in it is real
    seconds: float
    more: tuple[str, str]  # words, and the page of the repository that they lead to
    size: tuple[int, int] = (1920, 1080)
    measured: tuple[tuple[str, str], ...] = ()
    made_by: str = ""  # the commit

    @property
    def link(self) -> str:
        return f"{PAGES}#{self.anchor}"


VOLUME = Film(
    "volume-in-a-stick", "The Volume in a Stick", ROOT / "cad/renders/volume_in_a_stick_demo.mp4",
    ROOT / "cad/renders/walkthrough_frame_02_parallax_pov.png",
    "Where it is going: one staff turns the walls you already have into windows that follow your eyes, or the lens of "
    "a camera. The film goes round the staff, then past a window, and ends with two people at two walls",
    "A computer animation of what the study predicts, not a recording. No staff like this exists.", 16.0,
    ("What is worked out in it, and what is drawn in", "docs/HOLODECK_PARALLAX.md#93-the-film"))


def films(folder: Path = OUT) -> list[Film]:
    """The films of the program at work, from their notes, and the one of what it is meant to become."""
    notes = sorted((json.loads(p.read_text(encoding="utf-8")) for p in folder.glob("demo_*.json")),
                   key=lambda n: n["film"])
    made = [Film(
        ANCHORS[n["film"]], n["title"], folder / n["file"],
        folder / f"{Path(n['file']).stem}_{COVERS[n['film']]}.jpg", SHOWS[n["film"]],
        "The room, the people, the sensors and the motors are simulated. The program is the real one.", n["seconds"],
        ("All measurements and more pictures", "cad/renders/demos/README.md"), (n["size"][0], n["size"][1]),
        tuple((MEANS[k], f"{v:,g}") for k, v in n["found"].items()), n["program"]) for n in notes]
    return [*made, VOLUME]


def begins_at_once(path: Path) -> bool:
    """Whether the film's index comes before its pictures. If not, a browser has to fetch all of it first."""
    with path.open("rb") as f:
        while len(head := f.read(8)) == 8:
            size, kind = struct.unpack(">I4s", head)
            if kind in (b"moov", b"mdat"):
                return bool(kind == b"moov")
            if size < 8:
                break
            f.seek(size - 8, 1)
    return False


def section(film: Film) -> str:
    title, file = escape(film.title), escape(film.path.name)
    wide, high = film.size
    rows = "\n".join(f"<tr><th scope=\"row\">{escape(what)}</th><td>{escape(much)}</td></tr>"
                     for what, much in film.measured)
    table = f"<details>\n<summary>Measured in the film</summary>\n<table>\n{rows}\n</table>\n</details>\n"
    measured = table if rows else ""
    state = film.made_by.rstrip("+")
    made = f" Made by the program at <a href=\"{CODE}/commit/{state}\">{state}</a>." if state else ""
    words, page = film.more
    return f"""<section id="{film.anchor}">
<h2><a href="#{film.anchor}">{title}</a></h2>
<video controls playsinline preload="metadata" width="{wide}" height="{high}" poster="{escape(film.poster.name)}" \
src="{file}" aria-label="{title}">
<a href="{file}">{title}, as a file</a>
</video>
<p>{escape(film.shows)}.</p>
<p class="quiet">{film.seconds:.0f} seconds, without sound. {escape(film.honest)}{made}</p>
{measured}<p class="links"><a href="{file}" download>Download the film ({film.path.stat().st_size / 1e6:.1f} MB)</a>
<a href="{CODE}/blob/main/{page}">{escape(words)}</a></p>
</section>"""


def page(shown: Sequence[Film]) -> str:
    links = "\n".join(f"<li><a href=\"#{f.anchor}\">{escape(f.title)}</a></li>" for f in shown)
    sections = "\n".join(section(f) for f in shown)
    return f"""<!doctype html>
<html lang="en">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>Technostaff: the films</title>
<meta name="description" content="A staff that turns walls into windows, and leaves every eye it sees in the dark. \
Films of its program at work.">
<link rel="icon" href="data:,">
<style>{STYLE}</style>
</head>
<body>
<header>
<h1>Technostaff: the films</h1>
<p>A staff that turns walls into windows, and leaves every eye it sees in the dark. It is a hobby project. Its program \
runs, and nothing of it has been built yet. <a href="{CODE}">The whole project on GitHub</a></p>
<nav aria-label="Films">
<ul>
{links}
</ul>
</nav>
</header>
<main>
{sections}
</main>
</body>
</html>
"""


def build(out: Path, shown: Sequence[Film]) -> None:
    for f in shown:
        if not begins_at_once(f.path):
            raise ValueError(f"{f.path.name} would not play until all of it is there. "
                             "ffmpeg -i IN -c copy -movflags +faststart OUT puts that right")
    out.mkdir(parents=True, exist_ok=True)
    for f in shown:
        for path in (f.path, f.poster):
            shutil.copyfile(path, out / path.name)
    (out / "index.html").write_text(page(shown), encoding="utf-8")


def main(argv: Sequence[str] | None = None) -> int:
    ask = argparse.ArgumentParser(prog="python -m demos.site", description=(__doc__ or "").split("\n")[0])
    ask.add_argument("--out", type=Path, default=ROOT / "out" / "site", help="folder for the page")
    given = ask.parse_args(argv)
    shown = films()
    build(given.out, shown)
    size = sum(p.stat().st_size for p in given.out.iterdir()) / 1e6
    print(f"{given.out / 'index.html'}: {len(shown)} films, {size:.0f} MB")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
