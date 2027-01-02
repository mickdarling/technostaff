"""The picture of the near floor: it shows the real parts, light that the model says is there, and the right numbers."""

import json
import math
from pathlib import Path

import pytest

from cad import assembly as asm
from cad import render_near_ground as picture
from sim import near_ground as ng

ROOT = Path(__file__).resolve().parent.parent
REPORT = json.loads((ROOT / "docs/figures/near_ground.json").read_text())


def test_picture_is_whole_and_in_the_page():
    data = (ROOT / "cad/renders/near_ground_projection.png").read_bytes()
    assert data[:8] == b"\x89PNG\r\n\x1a\n" and len(data) > 200_000  # not an empty frame
    assert (int.from_bytes(data[16:20], "big"), int.from_bytes(data[20:24], "big")) == picture.SIZE
    assert "renders/near_ground_projection.png" in (ROOT / "docs/NEAR_GROUND.md").read_text()


def test_it_shows_the_parts_of_the_staff():
    shown = set(picture.items())
    assert set(picture.NEW) <= shown and {*asm.CROWN_TILT, *asm.CROWN_PAN[:1], "crown_fins", "dock_base"} <= shown
    everything = {*asm.legless("built"), *asm.DOCK, *picture.NEW}
    assert shown <= everything and {*picture.CUT, *picture.WHOLE} <= everything
    assert set(picture.SHADES) <= shown


def test_light_starts_and_lands_where_the_model_says():
    light = picture.describe()
    at = ng.setting(ng.GEN1, ng.SECOND, 0.0, picture.EL)
    lift = ng.HEIGHT / 1000 + picture.DOCK
    assert light["start"] == pytest.approx([*at.last.v_origin[:2], at.last.v_origin[2] + lift])
    half = ng.spread(at, ng.SECOND)
    assert [light[k] for k in ("near", "far", "width")] == [half[k] for k in ("near_m", "far_m", "wide_m")]
    assert light["near"] == pytest.approx(REPORT["positions"][f"{picture.EL:g}"]["near_m"], rel=1e-3)
    assert ng.pixel(at, *light["shadow"][:2]) is None  # the mark is in the dark, with light on both sides of it
    beside = [math.atan2(light["shadow"][1], light["shadow"][0]) + math.radians(a) for a in (-8.0, 8.0)]
    assert all(ng.pixel(at, 0.4 * math.cos(a), 0.4 * math.sin(a)) for a in beside)
    assert len(light["rays"]) == 7
    for scanner, one, two, floor in light["rays"]:
        assert scanner[2] < one[2] < two[2] and floor[2] < 0.01  # up, up, and down
        assert two[0] == pytest.approx(0.0315, abs=0.018) and 0.15 < floor[0] < 0.6
        # just behind the cut, beside the rib that stands in its plane, and on floor that is really lit
        assert all(-1e-9 < p[1] < 0.02 for p in (scanner, one, two, floor)) and floor[1] > 0.0
        assert ng.pixel(at, floor[0], floor[1]) is not None


def test_slide_is_dark_where_no_light_reaches_the_floor(monkeypatch):
    monkeypatch.setattr(picture, "TEXELS", (48, 27))
    monkeypatch.setattr(picture, "ROWS", 27)
    light, pixels = picture.describe(), picture.rows(0)
    at = ng.setting(ng.GEN1, ng.SECOND, 0.0, picture.EL)
    lit = 0
    for n, colour in enumerate(pixels):
        a = light["wide"] * (2.0 * (n % 48 + 0.5) / 48 - 1.0)
        b = light["high"] * (1.0 - 2.0 * (n // 48 + 0.5) / 27)
        way = [light["ahead"][k] + a * light["right"][k] + b * light["up"][k] for k in range(3)]
        t = -ng.HEIGHT / 1000 - at.last.v_origin[2]
        spot = [at.last.v_origin[k] + t / way[2] * way[k] for k in (0, 1)] if way[2] < 0.0 else (9.0, 9.0)
        assert any(colour) is (ng.pixel(at, *spot) is not None)
        lit += any(colour)
    assert 0.15 * len(pixels) < lit < 0.35 * len(pixels)


def test_labels_carry_the_models_numbers():
    ring = picture.rings()
    assert ring["today"] == max(v["today_m"] for v in REPORT["reach"].values())
    assert ring["now"] == max(v["from_m"] for v in REPORT["reach"].values())
    words = " ".join(text for panel in picture.labels(picture.describe(), ring).values() for text, *_ in panel)
    assert f"{ring['today']:.2f} m from the staff" in words and f"{100 * ring['now']:.3g} cm from the staff" in words


def test_the_pattern_has_lines_arrows_and_ground():
    colours = {picture.pattern(0.01 * i, 0.01 * j + 0.001) for i in range(15, 55) for j in range(-40, 41)}
    assert len(colours) == 3 and all(0.0 <= c <= 1.0 for colour in colours for c in colour)
    far = math.hypot(0.23, 0.0)
    assert picture.pattern(far, 0.0) != picture.pattern(0.45, 0.02)
