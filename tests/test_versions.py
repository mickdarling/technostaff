"""Every drawing, plate and film says on itself which design it shows, and the register of them is complete."""

import re
import subprocess
import xml.etree.ElementTree as ET
from pathlib import Path

import pytest

from cad import assembly as asm
from cad import label as plate
from cad.generate_parts import ITEM
from sim.figures import SIGN, UNBUILT, Svg, signed
from sim.versions import BOARDS, CONCEPTS, DESIGNS, ELECTRICAL, FIGURES, FILMS, OWN, PLATES, SHEETS, label

ROOT = Path(__file__).resolve().parent.parent
SHELVES = (FIGURES, PLATES, CONCEPTS, FILMS, BOARDS, SHEETS)


def words_in(path: Path) -> list[str]:
    """What a reader sees, without the title and the description, which only a machine reads."""
    return ["".join(e.itertext()) for e in ET.parse(path).getroot().iter() if e.tag.endswith("}text")]


def test_no_picture_is_missing_from_the_register_and_none_is_left_over():
    kept = subprocess.run(["git", "-C", str(ROOT), "ls-files", "*.svg", "*.png", "*.jpg", "*.mp4"],
                          capture_output=True, check=True, text=True).stdout.split("\n")
    kept = [Path(p) for p in kept if p and (ROOT / p).exists()]
    if not kept:
        pytest.skip("not a git work tree")
    drawn = {p.name for p in kept if p.parent.as_posix() not in ("cad/drawings", "hardware/electrical")}
    stills = {n for n in drawn if any(n.startswith(f.removesuffix(".mp4") + "_") for f in FILMS)}  # frames of a film
    assert drawn - stills == {*FIGURES, *PLATES, *CONCEPTS, *FILMS, *BOARDS, *OWN}
    assert {p.stem for p in kept if p.parent.as_posix() == "cad/drawings"} == set(SHEETS)
    names = [n for shelf in (FIGURES, PLATES, CONCEPTS, FILMS, BOARDS, OWN) for n in shelf]
    assert len(names) == len(set(names)), "a name stands for one picture"


def test_every_number_is_explained():
    page = (ROOT / "docs/THREE_FIN.md").read_text()
    used = {shown for shelf in SHELVES for shown, _ in shelf.values()} | {ELECTRICAL[0]} | set(OWN.values())
    used = {n for shown in used for n in shown.split(" and ")}
    for name in used - {"G1 v1.3-L / H", "G1 v1.3"}:  # both builds of v1.3 share these
        assert name in DESIGNS, name
    for name in DESIGNS:
        short = name.removeprefix("G1 ") if name.startswith("G1 v0.9-") else name
        assert short in page, f"{name} is not in the table of versions"


@pytest.mark.parametrize("name", [n for n in {**FIGURES, **OWN} if n.endswith(".svg")])
def test_a_figure_says_it_in_the_picture(name):
    said = words_in(ROOT / "docs/figures" / name)
    if name in OWN:
        assert any(OWN[name] in w for w in said)
    else:
        assert said[-2:] == [label(name), UNBUILT]


@pytest.mark.parametrize("name", SHEETS)
def test_a_sheet_says_it_in_its_title(name):
    design, fitted = SHEETS[name]
    said = words_in(ROOT / f"cad/drawings/{name}.svg")
    both = name in ("assembly", "thermal_spine")
    assert {f"Technostaff {design} · {fitted}"} <= set(said) if both else {f"Technostaff {design}", fitted} <= set(said)


def test_the_sheets_name_the_staff_that_has_the_part():
    """Not by hand: the assembly knows what each build is made of."""
    built, closed = ({*asm.legless(o), *asm.DOCK} for o in ("built", ""))
    for name, (design, _) in SHEETS.items():
        item = ITEM.get(name, name)
        if name in ("assembly", "thermal_spine"):
            continue
        if design == "G1 v1.0":
            assert item in built, name
        elif design == "G1 v0.9-F":
            assert item in asm.LEGS and item not in built | closed, name
        elif design == "G1 v0.9-R":
            assert item in asm.OPTIONS["radiator"][1] and item not in built, name
        else:
            assert item in closed - built, name


def test_electrical_sheets_and_boards_say_it_too():
    for path in (ROOT / "hardware/electrical").glob("*.svg"):
        assert " · ".join(ELECTRICAL) in words_in(path), path.name
    for name in BOARDS:
        assert words_in(ROOT / f"hardware/pcb/{Path(name).stem}/{name}") == [f"{label(name)} · not made yet"]


@pytest.mark.parametrize("path", [*plate.plates(), plate.FILM], ids=lambda p: p.name)
def test_a_plate_remembers_what_is_printed_under_it(path):
    """If this fails after a plate was drawn: ``python3 -m cad.label``."""
    words, high = plate.remembered(path.read_bytes()) or ("nothing", 0)
    assert words == label(path.name)
    if path != plate.FILM:
        assert high >= 24


def test_signing_adds_a_line_and_leaves_the_figure_alone(tmp_path):
    svg = Svg(700, 300, "a", "b")
    svg.text(10, 20, "hello")
    svg.save(tmp_path / "unknown.svg")
    plain = (tmp_path / "unknown.svg").read_text()
    svg.save(tmp_path / "sway.svg")
    text = (tmp_path / "sway.svg").read_text()
    assert text == signed(plain, label("sway.svg"))
    root = ET.fromstring(text)
    assert root.get("viewBox") == f"0 0 700 {300 + SIGN}" and root.get("height") == str(300 + SIGN)
    body = plain.split("\n", 1)[1].removesuffix("</svg>\n")
    assert body in text and words_in(tmp_path / "unknown.svg") == ["hello"]


def test_a_new_name_replaces_the_old_strip(tmp_path):
    cv2 = pytest.importorskip("cv2")
    if not hasattr(cv2, "FontFace"):
        pytest.skip("OpenCV 5 is needed, for its letters")
    np = pytest.importorskip("numpy")
    picture = np.random.default_rng(1).integers(0, 255, (200, 720, 3), np.uint8)
    for ending in ("png", "jpg"):
        path = tmp_path / f"a.{ending}"
        cv2.imwrite(str(path), picture)
        plate.sign(path, "G1 v9 · first")
        once = cv2.imread(str(path))
        plate.sign(path, "G1 v9 · second")
        twice = cv2.imread(str(path))
        assert once.shape == twice.shape == (200 + plate.strip(720), 720, 3)
        assert plate.remembered(path.read_bytes()) == ("G1 v9 · second", plate.strip(720))
        assert (once[200:] != twice[200:]).any() and (twice[200:] < 90).any()
        if ending == "png":
            assert (twice[:200] == picture).all()


def test_the_page_about_versions_sends_people_to_the_register():
    page = (ROOT / "docs/THREE_FIN.md").read_text()
    assert "sim/versions.py" in page and re.search(r"python3? -m cad\.label", page)
