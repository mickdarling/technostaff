"""What the pages say about other people's work is what the code and the requirement files really use."""

import inspect
import re
from pathlib import Path

import pytest

from mapping.adapters.models import MODELS, ZOO
from mapping.projector_output import OscFeed
from mapping.webcam_eye_tracker import HEAD, SPAN

ROOT = Path(__file__).resolve().parent.parent
LICENCES = (ROOT / "docs" / "THIRD_PARTY_LICENSES.md").read_text()
STACK = (ROOT / "docs" / "OPEN_SOURCE_STACK.md").read_text()
FILES = {name: (ROOT / "mapping" / f"requirements-{name}.txt").read_text()
         for name in ("live", "faces", "scan", "stereo", "card")}
CALLED = {"numpy", "opencv-contrib-python", "mediapipe", "open3d", "pyrealsense2", "moderngl", "glcontext"}


def pins(name):
    return dict(re.findall(r"^([a-z][\w.-]*)==([\w.]+)", FILES[name], re.M))


def listed(column):
    """The packages in one column of the table of what comes along."""
    table = LICENCES.split("### What they bring along")[1].split("## 3")[0]
    rows = [r.split("|")[1:-1] for r in table.splitlines() if r.startswith("|")][2:]
    return [p for r in rows for p in re.findall(r"[\w.-]+", r[column]) if p != "—"]


@pytest.mark.parametrize("name", FILES)
def test_every_package_is_pinned_to_one_version(name):
    lines = [x for x in FILES[name].splitlines() if x and not x.startswith(("#", " "))]
    assert len(lines) == len(pins(name)) and all("==" in x for x in lines)
    assert name == "card" or pins(name)["numpy"] == pins("live")["numpy"]
    extra = re.search(rf"^{name} = \[(.+)\]$", (ROOT / "pyproject.toml").read_text(), re.M).group(1)
    for package, version in re.findall(r'"([\w-]+)==([\w.]+)"', extra):
        assert pins(name)[package] == version


def test_every_pinned_package_is_on_the_page():
    assert set(listed(1)) == set(pins("faces")) - CALLED
    assert set(listed(2)) == set(pins("scan")) - CALLED
    assert len(listed(1)) == len(set(listed(1))) and len(listed(2)) == len(set(listed(2)))
    for package, version in (pins("live") | {k: v for n in FILES for k, v in pins(n).items() if k in CALLED}).items():
        assert re.search(rf"^\| \[{package}\]\S+ \| {re.escape(version)} \|", LICENCES, re.M), package


def test_the_checksums_on_the_page_are_the_ones_pip_checks():
    for package, name in (("opencv-contrib-python", "live"), ("numpy", "live"), ("moderngl", "card"),
                          ("glcontext", "card")):
        found = re.findall(rf"^\| {package} [^|]+\| `([0-9a-f]{{64}})` \|", LICENCES, re.M)
        assert found and all(f"--hash=sha256:{digest}" in FILES[name] for digest in found)
    assert "--hash" not in FILES["faces"] + FILES["scan"] + FILES["stereo"] and "pinned by version only" in LICENCES


def test_the_two_models_are_described_as_they_are_fetched():
    for model in MODELS.values():
        row = next(r for r in LICENCES.splitlines() if r.startswith(f"| `{model.name}`"))
        assert model.sha256 in row and f"{model.size:,} bytes" in row and f"| {model.licence} |" in row
    assert ZOO in LICENCES


def test_what_was_taken_over_is_what_is_there():
    assert "ten points of an average head" in LICENCES and len(HEAD) == 10
    assert f"{1e3 * SPAN:.0f} mm between the pupils" in LICENCES
    assert "Apache License" in (ROOT / "docs" / "licenses" / "Apache-2.0.txt").read_text()


def test_only_the_adapters_load_other_peoples_code():
    """Outside them, the drawing code may use NumPy and OpenCV's warping, and only if they are there."""
    foreign = re.compile(r"^\s*(?:import|from)\s+(cv2|mediapipe|open3d|numpy|pyrealsense2|moderngl)\b", re.M)
    users = {}
    for folder in ("mapping", "demos", "runtime", "mindscope", "procurement", "sim", "cad"):
        for path in (ROOT / folder).rglob("*.py"):
            for package in foreign.findall(path.read_text()):
                users.setdefault(package, set()).add(str(path.relative_to(ROOT)))
    outside = {k: {p for p in v if not p.startswith("mapping/adapters/")} for k, v in users.items()}
    assert not outside.get("mediapipe") and not outside.get("open3d")
    assert not outside.get("pyrealsense2") and not users.get("moderngl")  # that one is loaded by name, in one place
    assert [str(p.relative_to(ROOT)) for p in (ROOT / "mapping").rglob("*.py") if '"moderngl"' in p.read_text()] == [
        "mapping/adapters/graphics_card.py"]
    assert outside.get("cv2", set()) | outside.get("numpy", set()) <= {
        "mapping/raster.py", "cad/crown_grip.py",  # the second is run by hand, and its results are kept
        "cad/render_walkthrough.py"}  # runs inside Blender, which brings its own


def test_the_osc_table_lists_what_is_sent():
    said = set(re.findall(r"^\| `(/technostaff/[\w/]+)` \|", STACK, re.M))
    assert len(said) == 6 and said == set(re.findall(r"^(/technostaff/\S+)", inspect.getdoc(OscFeed), re.M))


def test_the_tools_ci_installs_are_the_ones_on_the_page():
    ci = (ROOT / ".github" / "workflows" / "ci.yml").read_text()
    installed = {w for line in re.findall(r"pip install (?!-r)(.+)", ci) for w in line.split()}
    on_page = re.findall(r"^\| (pytest|ruff|mypy) \| ([\d.]+) \| MIT", LICENCES, re.M)
    assert installed == {f"{tool}=={version}" for tool, version in on_page}
    assert len(installed) == 3
    for action, version in (("checkout", "v4"), ("setup-python", "v5")):
        assert set(re.findall(rf"actions/{action}@(\S+)", ci)) == {version}
    assert "| actions/checkout, actions/setup-python | v4, v5 | MIT |" in LICENCES
