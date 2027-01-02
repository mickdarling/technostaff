"""Four films of the program at work. One command makes them all, picture by picture, out of the program itself.

    python -m demos.render_video_showcase                 # all four, 1080p, into cad/renders/demos
    python -m demos.render_video_showcase --only 2 3      # some of them
    python -m demos.render_video_showcase --quick --out /tmp/films   # small and jerky, to see that all of it runs

The room, the people and the sensors are simulated, and every film says so. The pictures on its walls are the ones that
the program sent to its projector, and the light that leaves the lens is followed from there. See ``demos/showcase/``.

It needs ffmpeg, a graphics card or Mesa's software one, and the packages of ``mapping/requirements-live.txt`` and
``mapping/requirements-card.txt``. No window opens and no camera is used.
"""
from __future__ import annotations

import argparse
import importlib
import json
import shutil
import sys
import time
from collections.abc import Sequence
from pathlib import Path
from typing import Any

from sim.versions import label

from .showcase import page, stage
from .showcase.reel import FULL, QUICK, Reel, Size, commit

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / "cad" / "renders" / "demos"
FILMS = {1: "living_room", 2: "two_projectors", 3: "dark_eyes", 4: "open_crown"}
PAGES = "https://mickdarling.github.io/technostaff/"  # where they play: demos/site.py
ANCHORS = {1: "living-room", 2: "foveated", 3: "eye-safety", 4: "open-crown"}
SHOWS = {
    1: "A projector finds its wall with stripes and a webcam. Then the wall is a window for whoever walks past. In the "
       "light they see their own shadow, and when they turn round no light meets their eyes",
    2: "Two projectors and a mirror: small print turns sharp wherever somebody looks. Then the mirror's cable is "
       "pulled",
    3: "Somebody walks through the beam and looks into the lens. Their eyes stay dark, also when the graphics card's "
       "program is broken and paints everything white",
    4: "The staff is nudged and stays lit. It is knocked over and goes dark. A mirror's motor runs away, and it goes "
       "dark too",
}
MEANS = {
    "spots": "Spots on the wall that the made-up webcam read from the stripes",
    "scan_mm": "Most that the picture is off its place after the scan, mm",
    "eye_cm": "Usual error of the eyes that the window is drawn for, cm",
    "eye_cm_95": "The same, and only one picture in twenty is worse, cm",
    "draw_ms": "The processor's work for one picture, ms",
    "shade": "Most of the picture that the walker's body took away, %",
    "look_lux": "Light on the walker's eyes while they looked into the lens, lux",
    "look_white": "What a white pixel would have thrown there, lux",
    "sharper": "Dots of the second projector for one of the first, along a line",
    "patch_cm": "Width of the sharp picture, cm",
    "on_target": "Share of the time that the sharp picture lay where the reader looked",
    "most_lux": "Brightest light on an eye, lux",
    "bare_lux": "The same without the program's masks, lux",
    "pictures": "Pictures in which somebody was in the beam",
    "white": "Pictures that the broken drawing program painted white",
    "spare_cm": "Least distance from an eye to the first light, cm",
    "foreseen_ms": "How far ahead the eyes are foreseen, ms",
    "lean_1": "Gentle nudge: farthest lean, degrees",
    "felt_1": "Gentle nudge: what a spirit level would say, degrees",
    "stayed_1": "Gentle nudge: the laser stayed on (1 is yes)",
    "lean_2": "Hard nudge: farthest lean, degrees",
    "felt_2": "Hard nudge: what a spirit level would say, degrees",
    "stayed_2": "Hard nudge: the laser stayed on (1 is yes)",
    "dark_lean": "Knocked over: lean when the computer made the picture black, degrees",
    "dark_ms": "Knocked over: from the shove to the black picture, ms",
    "cut_lean": "Knocked over: lean when the board cut the laser's supply, degrees",
    "cut_ms": "Knocked over: from the shove to the cut, ms",
    "mirror_ms": "Motor runs away: from the fault to the cut, ms",
    "mirror_beyond": "Motor runs away: farthest that the mirror got outside its window, degrees",
    "mirror_left_ms": "Motor runs away: time that it was lit outside its window, ms",
}


def missing() -> str | None:
    """What stands in the way of a film here, or None."""
    if not shutil.which("ffmpeg"):
        return "ffmpeg is not installed"
    return page.missing() or stage.missing()


def make(number: int, out: Path, size: Size) -> dict[str, Any]:
    """One film, its keyframes, and a note of what it is made of."""
    module = importlib.import_module(f"demos.showcase.{FILMS[number]}")
    state, began = commit(ROOT), time.time()
    reel = Reel(out / f"{module.NAME}.mp4", size,
                f"Technostaff {state}. Simulated room, people and sensors; the program made the projected pictures.")
    try:
        numbers = module.film(reel)
    except BaseException:
        reel.close()
        reel.path.unlink(missing_ok=True)  # half a film looks like a whole one
        raise
    reel.close()
    note = {"film": number, "title": module.TITLE, "design": label(reel.path.name), "file": reel.path.name,
            "stills": [p.name for p in reel.stills],
            "seconds": round(reel.seconds, 1), "frames": reel.frames, "size": [reel.width, reel.height],
            "program": state, "found": {k: round(v, 3) for k, v in numbers.items()}}
    reel.path.with_suffix(".json").write_text(json.dumps(note, indent=1) + "\n", encoding="utf-8")
    print(f"{reel.path}  {reel.seconds:.0f} s, {reel.path.stat().st_size / 1e6:.1f} MB, made in "
          f"{(time.time() - began) / 60:.0f} minutes", flush=True)
    return note


def summary(out: Path) -> str:
    """The page about the films that are there, from their notes."""
    notes = [json.loads(p.read_text(encoding="utf-8")) for p in out.glob("demo_*.json")]
    notes.sort(key=lambda n: n["film"])
    lines = ["# Films of the program at work", "",
             "Made by `python3 -m demos.render_video_showcase`. **Simulated:** the room, the people, the sensors and "
             "the motors. **Real:** the program. It made every picture that is on a wall here, and the light is "
             "followed from the lens to the wall or the eye. No real wall has been lit yet.", "",
             "Click a title and the film plays in your browser.", "",
             "| Film | Shows | Design | Length | File | Made by |", "|---|---|---|---:|---|---|"]
    for n in notes:
        lines.append(f"| [{n['title']}]({PAGES}#{ANCHORS[n['film']]}) | {SHOWS[n['film']]} | {n['design']} | "
                     f"{n['seconds']:.0f} s | "
                     f"[MP4]({n['file']}) | `{n['program']}` |")
    for n in notes:
        w, h = n["size"]
        lines += ["", f"## {n['title']}", "", f"`{n['file']}`, {w} x {h}, {n['frames']} frames", ""]
        lines += [f"![{still.rsplit('.', 1)[0].replace('_', ' ')}]({still})" for still in n["stills"]]
        lines += ["", "| Measured in the film | |", "|---|---:|"]
        lines += [f"| {MEANS[k]} | {v:g} |" for k, v in n["found"].items()]
    return "\n".join(lines) + "\n"


def main(argv: Sequence[str] | None = None) -> int:
    ask = argparse.ArgumentParser(prog="python -m demos.render_video_showcase",
                                  description=(__doc__ or "").split("\n")[0])
    ask.add_argument("--only", type=int, nargs="+", choices=sorted(FILMS), default=sorted(FILMS), help="film numbers")
    ask.add_argument("--out", type=Path, default=OUT, help="folder for the films")
    ask.add_argument("--quick", action="store_true", help="small and jerky, for a test")
    given = ask.parse_args(argv)
    why = missing()
    if why:
        print(f"no films here: {why}", file=sys.stderr)
        return 1
    given.out.mkdir(parents=True, exist_ok=True)
    for number in given.only:
        make(number, given.out, QUICK if given.quick else FULL)
    text = given.out / "README.md"
    text.write_text(summary(given.out), encoding="utf-8")
    print(text)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
