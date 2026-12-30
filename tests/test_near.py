"""The comparison helpers forgive another computer's rounding and nothing more."""
import json
import math
import os
import subprocess
import sys
from pathlib import Path

from tests.near import difference, drawing_difference, strokes

ROOT = Path(__file__).resolve().parent.parent
SQUARE = '<svg><path d="M0 0 L10 0 L10 10 L0 10 L0 0" fill="none"/><text x="5">10.0</text></svg>'


def test_reports_forgive_the_last_digit_only():
    assert difference({"a": [1.234, None, "x"]}, {"a": [1.235, None, "x"]}) is None
    assert difference({"a": 1e-9}, {"a": -2e-10}) is None
    assert ".a[0]" in difference({"a": [1.234]}, {"a": [1.24]})
    assert difference({"a": 1}, {"b": 1}) and difference([1], [1, 2]) and difference(1, 2)
    assert difference(True, 1.0) and difference(None, 0.0)


def test_drawings_may_start_anywhere_but_must_draw_the_same_lines():
    turned = SQUARE.replace("M0 0 L10 0 L10 10 L0 10 L0 0", "M10 10 L0 10 L0 0 L10 0 L10 10")
    assert drawing_difference(SQUARE, turned) is None
    assert drawing_difference(SQUARE, SQUARE.replace("L10 10", "L10.1 10"))
    assert drawing_difference(SQUARE, SQUARE.replace(" L0 0", ""))
    assert drawing_difference(SQUARE, SQUARE.replace(">10.0<", ">10.1<"))
    assert drawing_difference(SQUARE, SQUARE.replace('"none"', '"red"'))


def test_a_closed_path_returns_to_its_start():
    assert strokes("M0 0 L1 0 L1 1 Z") == [((0, 0), (1, 0)), ((1, 0), (1, 1)), ((1, 1), (0, 0))]


def test_a_part_rebuilt_with_another_maths_library_is_the_same_part(tmp_path):
    """The first CI run failed on Linux here: same part, outlines started at another corner."""
    job = ("import tests.libm_jitter, math, sys\nfrom pathlib import Path\nfrom cad.generate_parts import build\n"
           "assert math.sin.__name__ == 'nudged'\nbuild('crown_shell', Path(sys.argv[1]))\n")
    for folder in ("stl", "drawings"):
        (tmp_path / folder).mkdir()
    subprocess.run([sys.executable, "-c", job, str(tmp_path)], cwd=ROOT, check=True,
                   env={**os.environ, "PYTHONPATH": str(ROOT)})
    fresh, kept = ((d / "drawings/crown_shell.svg").read_text() for d in (tmp_path, ROOT / "cad"))
    assert drawing_difference(fresh, kept) is None


def test_the_nudge_really_nudges():
    job = "import math; a = math.sin(1.1); import tests.libm_jitter, json\n" \
          "print(json.dumps([a] + [math.sin(1.1 + i) - math.sin(1.1 + i + 0.0) for i in range(3)]" \
          " + [math.sin(k / 7) for k in range(1, 40)]))"
    out = json.loads(subprocess.run([sys.executable, "-c", job], cwd=ROOT, check=True, capture_output=True).stdout)
    moved = [abs(y - math.sin(k / 7)) for k, y in enumerate(out[4:], 1)]
    assert out[1:4] == [0, 0, 0] and any(moved) and max(moved) < 1e-15
