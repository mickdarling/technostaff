"""The pictures of the open crown: they show the real parts, and light that the model says is there."""

import math
import re
from pathlib import Path

import pytest

from cad import assembly as asm
from cad import render_crown, render_crown_room, render_exploded, render_staff, render_tripod, tripod
from sim import open_crown as oc
from sim.staff import aim

ROOT = Path(__file__).resolve().parent.parent
RENDERS = ROOT / "cad/renders"


@pytest.mark.parametrize("name, size", [("open_crown", render_crown.SIZE), ("staff_studio", render_staff.SIZE),
                                        ("staff_exploded", render_exploded.SIZE),
                                        ("g1-v1.3-H_tripod", render_tripod.SIZE),
                                        *((n, render_crown_room.SIZE) for n in render_crown_room.VIEWS)])
def test_picture_is_whole_and_in_the_page(name, size):
    data = (RENDERS / f"{name}.png").read_bytes()
    assert data[:8] == b"\x89PNG\r\n\x1a\n" and len(data) > 200_000  # not an empty frame
    assert (int.from_bytes(data[16:20], "big"), int.from_bytes(data[20:24], "big")) == size
    page = {"staff": "DRAWINGS", "g1-v1.3-H": "FREESTANDING_LEGS"}.get(name.split("_")[0], "OPEN_CROWN")
    assert f"renders/{name}.png" in (ROOT / f"docs/{page}.md").read_text()


def test_the_staff_to_build_has_its_cooling_blades_and_its_open_crown():
    """The pictures once showed the crown on a plain aluminium tube. One name, "built", now stands for both options."""
    built = asm.legless("built")
    assert len(set(built)) == len(built) and {*asm.SPINE, *asm.CROWN, *asm.FERRULE} <= set(built)
    assert not set(built) & {*asm.OPTIONS["spine"][0], *asm.CROWN_OUT, *asm.LEGS}
    assert not set(asm.SPINE_MOVED) & set(asm.CROWN_MOVED), "one place each"
    for option in asm.BUILT:
        assert all(asm.places(i, "built") == option for i in asm.OPTIONS[option][2])
    assert asm.places("camera_ring", "built") == asm.places("camera_ring", "crown") == ""
    assert asm.place("key_switch", None, "built") is asm.place("key_switch", None, "spine")
    assert asm.place("key_switch", None, "built").lo[2] - asm.place("key_switch").lo[2] == pytest.approx(
        asm.dims("spine")["key_z"] - asm.dims()["key_z"])  # between the two rows of blades
    assert asm.place("spine_tube").hi[2] == asm.place("shaft_tube").hi[2]  # the crown's neck sits where it always did


def test_every_plate_paints_the_tube_it_shows():
    """Each script has its own paints. One that names a part the staff does not have would leave the real part black."""
    for name in ("staff", "crown_room", "near_ground", "exploded"):
        text = (ROOT / f"cad/render_{name}.py").read_text()
        assert "spine_tube" in text and "shaft_tube" not in text and "heat_shoe" not in text, name


def test_the_blades_side_and_the_crown_s_side_do_not_touch():
    """Each option was tried for collisions by itself. This is where the two meet: the looms run up into the collar."""
    low = [asm.place(i, None, "built") for i in asm.SPINE + asm.SPINE_MOVED]
    high = [asm.place(i, None, "built") for i in asm.CROWN + asm.CROWN_MOVED]
    near = [(a, b) for a in low for b in high if all(a.lo[k] < b.hi[k] and b.lo[k] < a.hi[k] for k in range(3))]
    assert all(asm.overlap(a, b) < asm.TOUCH_MM3 for a, b in near)
    assert max(s.hi[2] for s in low) < asm.dims()["ring_z"]


def test_the_tripod_s_picture_shows_all_its_parts_and_says_what_it_is():
    assert set(tripod.ITEMS) - set(render_tripod.LEGS) == {"springs", "cords"}  # both are inside the legs
    drawn = [(item, opened) for _, item, opened in render_tripod.jobs()]
    assert len(set(drawn)) == len(drawn) == 2 * len(render_tripod.LEGS + render_tripod.STAFF)
    said = [words for words, *_ in render_tripod.WORDS]
    assert render_tripod.OUT.stem.startswith("g1-v1.3-H") and "G1 v1.3-H" in said and "Design study, not built" in said


def test_the_exploded_view_moves_every_part_once():
    grouped = [i for items, *_ in render_exploded.GROUPS.values() for i in items]
    assert sorted(grouped) == sorted(render_exploded.jobs()) == sorted(asm.legless("built") + asm.DOCK)
    assert set(render_exploded.WEARS) <= set(grouped) and set(render_exploded.NAMES) == set(render_exploded.GROUPS)
    rows = {row for *_, row in render_exploded.GROUPS.values()}
    assert rows == {0, 1} and len(render_exploded.ROWS) == 2
    (_, tube, high), (_, collar, low) = [mark for mark in render_exploded.labels() if mark[0] == "A"]
    assert low < high and render_exploded.LEFT < collar < tube < render_exploded.RIGHT  # an A at each end that joins
    said = [words for words, *_ in render_exploded.labels()]
    assert {*render_exploded.NAMES.values(), render_exploded.JOINED, render_exploded.CABLE_FIN} <= set(said)
    tube = asm.dims()
    assert f"{(tube['tube_top_z'] - tube['tube_z']) / 10:.0f} cm long" in render_exploded.NAMES["tube"]


def test_the_studio_picture_is_the_staff_to_build_in_its_dock():
    """The open crown, the cooling blades, no legs, the dock; inside parts left out only where nothing shows them."""
    drawn = set(render_staff.jobs())
    whole = set(asm.legless("built") + asm.DOCK)
    assert drawn == whole - render_staff.HIDDEN and render_staff.HIDDEN <= whole
    assert not drawn & set(asm.LEGS) and "crown_shell" not in drawn
    assert {"crown_fins", "crown_neck", "crown_mirror", "dock_base", "ferrule", "stop_button"} <= drawn
    assert {"spine_tube", "spine_blades", "spine_collars"} <= drawn and "shaft_tube" not in drawn
    light, model = render_staff.light(), render_crown.light(render_staff.REACH)
    assert render_crown.REACH != render_staff.REACH  # its own length, without changing the other picture's
    for name, points in light.items():
        for a, b in zip(points, model[name]):
            assert a[:2] == pytest.approx(b[:2]) and a[2] == pytest.approx(b[2] + render_staff.DOCK)


def test_every_part_of_the_crown_is_shown():
    shown = set(render_crown.jobs())
    assert set(render_crown.WEARS) == shown == {*render_crown.NECK, *render_crown.HEAD, *render_crown.DECK}
    assert set(asm.CROWN) - shown == {"crown_electronics"}  # inside the closed neck
    assert not set(asm.CROWN_OUT) & shown


def test_only_what_turns_is_turned():
    turns = {*asm.CROWN_TILT, *asm.CROWN_PAN}
    assert set(render_crown.TURNS) == set(render_crown_room.TURNS) == turns
    room = set(render_crown_room.jobs())
    assert turns <= room and set(render_crown_room.SHADES) <= room
    assert not turns & set(render_crown_room.SHADES)  # they stand behind the light, not in it
    assert render_crown_room.HIDDEN <= set(asm.legless("built") + asm.DOCK)


def test_light_in_the_first_picture_is_the_models():
    light = render_crown.light()
    height = asm.dims()["tilt_z"] / 1000
    optics = oc.GEN1.staff().at(aim(math.radians(render_crown.PAN), math.radians(render_crown.EL)))
    assert light["rising"][0] == pytest.approx([*optics.origin[:2], optics.origin[2] + height])
    for near, far in zip(light["leaving"][:4], light["leaving"][4:]):
        assert math.dist(near, far) == pytest.approx(render_crown.REACH)
        u, v, _ = optics.project((far[0], far[1], far[2] - height))
        assert round(u) in (0, 1280) and round(v) in (0, 720)  # a corner of the raster


@pytest.mark.parametrize("pan", render_crown_room.VIEWS.values())
def test_slide_shows_only_what_gets_out(pan, monkeypatch):
    """Every lit point clears the fins, and every dark one inside the picture's frame would hit one."""
    wide, high = 64, 36
    monkeypatch.setattr(render_crown_room, "TEXELS", (wide, high))
    pixels, light = render_crown_room.slide(pan)
    turn = math.radians(pan)
    optics = oc.GEN1.staff().at(aim(turn, 0.0))
    assert light["start"][:2] == pytest.approx(list(optics.v_origin[:2]))
    half = math.tan(math.radians(0.5 * oc.upright(pan)))
    lit = dark = 0
    for n, colour in enumerate(pixels):
        a = light["wide"] * (2.0 * (n % wide + 0.5) / wide - 1.0)
        b = light["high"] * (1.0 - 2.0 * (n // wide + 0.5) / high)
        d = [light["ahead"][k] + a * light["right"][k] + b * light["up"][k] for k in range(3)]
        u, v, _ = optics.project(tuple(optics.v_origin[k] + 3.0 * d[k] for k in range(3)))
        assert 0 <= u <= 1280 and 0 <= v <= 720
        stopped = oc.obstacle(oc.GEN1, optics, u, v)
        ahead = d[0] * math.cos(turn) + d[1] * math.sin(turn)
        aside = d[0] * math.sin(turn) - d[1] * math.cos(turn)
        inside = abs(aside / ahead) <= half and abs(d[2] / ahead) <= half * 9 / 16
        if any(colour):
            lit += 1
            assert stopped is None and inside
        elif inside:
            dark += 1
            assert stopped == "fins"
    if pan == 0.0:
        assert lit > 0.95 * len(pixels) and dark == 0
    else:
        assert lit > 300 and 5 < dark < 0.15 * lit


def test_the_view_has_an_up_and_a_down():
    top, bottom = render_crown_room.scene_at(0.0, 0.95), render_crown_room.scene_at(0.0, -0.95)
    assert top[2] > 2 * top[0] and bottom[0] > bottom[2]  # night above, the glow of the horizon in the water
    assert all(0.0 <= v <= 1.0 for x in (-1, -0.3, 0.35, 1) for y in (-1, -0.2, 0.06, 1)
               for v in render_crown_room.scene_at(x, y))


def test_page_describes_the_room():
    page = re.sub(r"\s+", " ", (ROOT / "docs/OPEN_CROWN.md").read_text())
    assert f"The room is {2 * render_crown_room.HALF:.0f} m square" in page
    assert [math.degrees(a) for a in oc.GEN1.azimuths] == pytest.approx([45.0, 135.0, 225.0, 315.0])
