"""The command line, the picture writers and the figures end to end."""

import json
import struct
import xml.etree.ElementTree as ET
import zlib

import pytest

from sim.__main__ import main
from sim.demo import rounded
from sim.figures import Axes, Svg, png_bytes
from sim.painting import BLACK, CYAN, Frame
from sim.render import LongExposure, side_by_side
from sim.staff import Staff, aim

FIGURES = ("crown_section", "eye_safety", "mirror_size", "room_plan", "safety_walkthrough", "sway")
PICTURES = ("illusion_before_after", "sweep_long_exposure")


def decode_png(data: bytes) -> tuple[int, int, list[tuple[int, int, int]]]:
    """Minimal reader for the writer under test: checks every chunk's CRC."""
    assert data[:8] == b"\x89PNG\r\n\x1a\n"
    at, chunks = 8, {}
    while at < len(data):
        size, kind = struct.unpack(">I4s", data[at:at + 8])
        body = data[at + 8:at + 8 + size]
        assert struct.unpack(">I", data[at + 8 + size:at + 12 + size])[0] == zlib.crc32(kind + body)
        chunks[kind] = body
        at += 12 + size
    width, height, depth, colour = struct.unpack(">IIBB", chunks[b"IHDR"][:10])
    assert (depth, colour) == (8, 2) and b"IEND" in chunks
    raw, row = zlib.decompress(chunks[b"IDAT"]), 1 + 3 * width
    assert len(raw) == row * height
    pixels = [tuple(raw[j * row + 1 + 3 * i:j * row + 4 + 3 * i]) for j in range(height) for i in range(width)]
    return width, height, pixels


def test_png_round_trip_and_clipping():
    pixels = [(0.0, 0.0, 0.0), (1.0, 0.0, 5.0), (-1.0, 1.0, 0.0), (1.0, 1.0, 1.0), (0.0, 0.0, 1.0), (0.2,) * 3]
    width, height, back = decode_png(png_bytes(3, 2, pixels))
    assert (width, height) == (3, 2)
    assert back[:5] == [(0, 0, 0), (255, 0, 255), (0, 255, 0), (255, 255, 255), (0, 0, 255)]
    assert back[5][0] == pytest.approx(255 * 0.2 ** (1 / 2.2), abs=1.5)


def test_svg_escapes_text_and_axes_map_corners(tmp_path):
    svg = Svg(200, 100, "a < b", "x & y")
    axes = Axes(svg, (20, 10, 160, 70), (1, 100), (0, 2), log_x=True)
    svg.text(5, 5, "<script>")
    svg.save(tmp_path / "a.svg")
    root = ET.parse(tmp_path / "a.svg").getroot()
    assert root.find("{*}title").text == "a < b"
    assert (axes.px(1), axes.px(10), axes.px(100)) == pytest.approx((20, 100, 180))
    assert (axes.py(0), axes.py(2)) == pytest.approx((80, 10))
    assert axes.px(1e6) == pytest.approx(180)  # out-of-range data clamps to the plot


def test_long_exposure_gives_each_point_to_one_footprint():
    staff = Staff()
    first, second = staff.at(aim(0.0, 0.0)), staff.at(aim(0.2, 0.0))
    solid = [Frame(1, 1, 1280, 720, [], [c]) for c in (CYAN, (1.0, 0.0, 0.0))]
    light = LongExposure([(first, solid[0]), (second, solid[1])])
    seen = set()
    for y in range(-30, 60):
        lit = light.light_at((3.0, y / 20, 1.6))
        if lit:
            seen.add(lit[1])
            if first.in_raster(*first.project((3.0, y / 20, 1.6))[:2]) and lit[0] is second:
                u = first.project((3.0, y / 20, 1.6))[0]
                assert not 12 <= u <= 1268  # only the trimmed margin is handed on
    assert seen == {CYAN, (1.0, 0.0, 0.0)}
    assert light.light_at((-3.0, 0.0, 1.6)) is None
    joined, width = side_by_side([BLACK] * 4, [CYAN] * 4, 2, 2, gap=1)
    assert width == 5 and joined[5:] == [BLACK, BLACK, (1.0, 1.0, 1.0), CYAN, CYAN]


def test_rounding_keeps_structure():
    assert rounded({"a": 1.23456789, "b": [2, (0.000123456,)], "c": True, "d": "x"}) == {
        "a": 1.235, "b": [2, [0.0001235]], "c": True, "d": "x"}


def test_trades_command_prints_json(capsys):
    assert main(["trades"]) == 0
    report = json.loads(capsys.readouterr().out)
    assert {"eye_safety", "mirror", "image", "mechanics", "heat", "power", "latency_ms"} <= report.keys()


def test_demo_command_writes_every_output(tmp_path, capsys):
    out = tmp_path / "out"
    assert main(["demo", "--fast", "--out", str(out)]) == 0
    assert "FAIL" not in capsys.readouterr().out
    assert {p.name for p in out.iterdir()} == {
        "report.json", *(f"{n}.svg" for n in FIGURES), *(f"{n}.png" for n in PICTURES)}
    report = json.loads((out / "report.json").read_text())
    assert report["all_checks_pass"] is True and len(report["checks"]) == 9
    for name in FIGURES:
        root = ET.parse(out / f"{name}.svg").getroot()
        assert root.tag.endswith("svg") and "nan" not in (out / f"{name}.svg").read_text()
    for name in PICTURES:
        _, _, pixels = decode_png((out / f"{name}.png").read_bytes())
        assert max(b for _, _, b in pixels) > 150  # something is lit


def test_demo_reports_failure(tmp_path, monkeypatch, capsys):
    """A broken check must fail the command, not just print."""
    import sim.demo as demo

    monkeypatch.setattr(demo, "FILTER_OD", 0.0)  # run without the safety filter
    assert demo.run(str(tmp_path), fast=True) == 1
    assert "FAIL  filtered beam inside Class 2" in capsys.readouterr().out
