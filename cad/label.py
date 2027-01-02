"""Print under each plate which design it shows, and leave the plate itself as it is.

    python3 -m cad.label            # every plate that has no line yet, or an old one
    python3 -m cad.label --check    # only say which ones

The words are those of ``sim/versions.py``. They go on a strip under the picture, and the file remembers them and the
strip's height in a comment of its own, so a second run changes nothing and a new name replaces the old strip. Run it
after any script that draws a plate. The film of ``cad/render_walkthrough.py`` gets the words at the top right, under
"Simulation". It needs OpenCV 5 for its letters, as the other films do, and ffmpeg; the check needs nothing.
"""

from __future__ import annotations

import subprocess
import sys
import tempfile
import zlib
from pathlib import Path

from sim.figures import UNBUILT
from sim.versions import CONCEPTS, FIGURES, PLATES, label

ROOT = Path(__file__).resolve().parents[1]
FOLDERS = ((ROOT / "cad/renders", PLATES), (ROOT / "docs/figures", FIGURES), (ROOT / "docs/renders", CONCEPTS))
FILM = ROOT / "cad/renders/volume_in_a_stick_demo.mp4"  # the films of the program print their own
MARK = b"Design shown: "
PAPER, INK, QUIET = (241, 241, 241), (25, 25, 25), (102, 102, 102)
PNG = b"\x89PNG\r\n\x1a\n"


def plates() -> list[Path]:
    return [folder / name for folder, names in FOLDERS for name in names if not name.endswith(".svg")]


def strip(width: int) -> int:
    """Height of the strip under a picture of this width."""
    return max(24, 2 * round(width / 72))


def size(data: bytes) -> tuple[int, int]:
    """Pixels of a PNG without its strip: as large as it was drawn."""
    wide, high = (int.from_bytes(data[k:k + 4], "big") for k in (16, 20))
    return wide, high - (remembered(data) or ("", 0))[1]


def remembered(data: bytes) -> tuple[str, int] | None:
    """What a file says about its strip: the words, and how high it is."""
    at = data.find(MARK, 0, None if data[4:8] == b"ftyp" else 4096)
    if at < 0:
        return None
    height, _, words = data[at + len(MARK):data.index(b"\n", at)].decode("utf-8").partition(" px ")
    return words, int(height)


def _remember(data: bytes, words: str, height: int) -> bytes:
    """A comment in the file, behind its header, where every reader of PNG or JPEG skips it."""
    note = MARK + f"{height} px {words}\n".encode()
    if data[:8] == PNG:
        body = b"iTXt" + b"Comment\0\0\0\0\0" + note
        end = 8 + 25  # the first block, IHDR, always has this length
        return data[:end] + (len(body) - 4).to_bytes(4, "big") + body + zlib.crc32(body).to_bytes(4, "big") + data[end:]
    assert data[:4] == b"\xff\xd8\xff\xe0", "a JPEG that begins with its JFIF block"
    end = 4 + int.from_bytes(data[4:6], "big")
    return data[:end] + b"\xff\xfe" + (len(note) + 2).to_bytes(2, "big") + note + data[end:]


def sign(path: Path, words: str) -> None:
    import cv2
    import numpy as np

    old = path.read_bytes()
    picture = cv2.imread(str(path), cv2.IMREAD_UNCHANGED)
    if picture is None or picture.shape[2] == 4 and picture[:, :, 3].min() < 255:
        raise SystemExit(f"cannot read {path.name}, or it has holes")
    picture = picture[:, :, :3]
    if had := remembered(old):
        picture = picture[:-had[1]]
    wide = picture.shape[1]
    high = strip(wide)
    line = np.full((high, wide, 3), PAPER, np.uint8)
    font, size = cv2.FontFace("sans"), round(0.5 * high)
    side, base = round(0.6 * high), round(0.68 * high)

    def long(text: str, weight: int) -> int:
        box = cv2.getTextSize((0, 0), text, (0, 0), font, size, weight)
        return box[0] + box[2]

    while long(words, 600) + long(UNBUILT, 400) + 3 * side > wide and size > 8:
        size -= 1
    cv2.putText(line, words, (side, base), INK, font, size, 600)
    cv2.putText(line, UNBUILT, (wide - side - long(UNBUILT, 400), base), QUIET, font, size, 400)
    how = [cv2.IMWRITE_PNG_COMPRESSION, 9] if old[:8] == PNG else [cv2.IMWRITE_JPEG_QUALITY, 95]
    fine, data = cv2.imencode(path.suffix, np.vstack([picture, line]), how)
    if not fine:
        raise SystemExit(f"cannot write {path.name}")
    path.write_bytes(_remember(data.tobytes(), words, high))


def sign_film(path: Path, words: str, right: int = 1845, base: int = 94, size: int = 21) -> None:
    """The words on every frame, in white with a soft shadow. This encodes the film again, so it is done once."""
    import cv2
    import numpy as np

    if remembered(path.read_bytes()):
        raise SystemExit(f"{path.name} already says something else. Draw it again")
    font = cv2.FontFace("sans")
    box = cv2.getTextSize((0, 0), words, (0, 0), font, size, 500)
    letters = np.zeros((1080, 1920), np.uint8)
    cv2.putText(letters, words, (right - box[0] - box[2], base), 255, font, size, 500)
    shadow = np.minimum(255.0, 2.2 * cv2.GaussianBlur(letters, (0, 0), 3.0)) * 0.8
    over = np.dstack([letters, letters, letters, np.maximum(letters, shadow).astype(np.uint8)])
    with tempfile.TemporaryDirectory() as folder:
        tag, new = Path(folder) / "words.png", Path(folder) / path.name
        cv2.imwrite(str(tag), over)
        colours = [w for k in ("colorspace", "color_primaries", "color_trc") for w in (f"-{k}", "bt709")]
        subprocess.run(["ffmpeg", "-y", "-loglevel", "error", "-i", str(path), "-i", str(tag), "-filter_complex",
                        "[1:v]scale=out_color_matrix=bt709:out_range=tv,format=yuva420p[w];[0:v][w]overlay=format=yuv420",
                        "-c:v", "libx264", "-profile:v", "high", "-level:v", "4.1", "-preset", "slow", "-crf", "17",
                        "-pix_fmt", "yuv420p", *colours, "-color_range", "tv", "-movflags", "+faststart", "-metadata",
                        f"comment={MARK.decode()}0 px {words}\n", str(new)], check=True)
        path.write_bytes(new.read_bytes())


def stale() -> list[tuple[Path, str]]:
    """Plates whose strip is missing or says something else."""
    out = []
    for path in [*plates(), FILM]:
        words, had = label(path.name) or "", remembered(path.read_bytes())
        if had is None or had[0] != words:
            out.append((path, words))
    return out


def main(argv: list[str]) -> int:
    todo = stale()
    for path, words in todo:
        if "--check" not in argv:
            (sign_film if path == FILM else sign)(path, words)
        print(f"{path.relative_to(ROOT)}: {words}")
    if not todo:
        print("every plate says which design it shows")
    return 1 if todo and "--check" in argv else 0


if __name__ == "__main__":
    raise SystemExit(main(sys.argv[1:]))
