"""The pictures of the open crown: they show the real parts, and light that the model says is there."""

import math
import re
from pathlib import Path

import pytest

from cad import assembly as asm
from cad import render_crown, render_crown_room, render_exploded, render_staff
from sim import open_crown as oc
from sim.staff import aim

ROOT = Path(__file__).resolve().parent.parent
RENDERS = ROOT / "cad/renders"


@pytest.mark.parametrize("name, size", [("open_crown", render_crown.SIZE), ("staff_studio", render_staff.SIZE),
                                        *((n, render_crown_room.SIZE) for n in render_crown_room.VIEWS)])
def test_picture_is_whole_and_in_the_page(name, size):
    data = (RENDERS / f"{name}.png").read_bytes()
    assert data[:8] == b"\x89PNG\r\n\x1a\n" and len(data) > 200_000  # not an empty frame
    assert (int.from_bytes(data[16:20], "big"), int.from_bytes(data[20:24], "big")) == size
    page = "DRAWINGS" if name == "staff_studio" else "OPEN_CROWN"
    assert f"renders/{name}.png" in (ROOT / f"docs/{page}.md").read_text()


def test_the_exploded_view_moves_every_part_once():
    grouped = [i for items, *_ in render_exploded.GROUPS.values() for i in items]
    assert sorted(grouped) == sorted(render_exploded.jobs()) == sorted(asm.legless("crown") + asm.DOCK)
    assert set(render_exploded.WEARS) <= set(grouped) and set(render_exploded.NAMES) == set(render_exploded.GROUPS)
    rows = {row for *_, row in render_exploded.GROUPS.values()}
    assert rows == {0, 1} and len(render_exploded.ROWS) == 2


def test_the_studio_picture_is_the_staff_to_build_in_its_dock():
    """The open crown, no legs, the dock; inside parts left out only where nothing shows them."""
    drawn = set(render_staff.jobs())
    whole = set(asm.legless("crown") + asm.DOCK)
    assert drawn == whole - render_staff.HIDDEN and render_staff.HIDDEN <= whole
    assert not drawn & set(asm.LEGS) and "crown_shell" not in drawn
    assert {"crown_fins", "crown_neck", "crown_mirror", "dock_base", "ferrule", "stop_button"} <= drawn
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
    assert render_crown_room.HIDDEN <= set(asm.legless("crown") + asm.DOCK)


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
