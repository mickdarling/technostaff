"""The CI file: every test file runs in exactly one job, and every folder of code is compiled."""

import re
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
CI = (ROOT / ".github/workflows/ci.yml").read_text()


def test_every_test_file_runs_in_exactly_one_job():
    left_out = re.findall(r"--ignore=(tests/\S+)", CI)
    slow = [f for line in re.findall(r"files: (.+)", CI) for f in line.split()]
    assert sorted(left_out) == sorted(slow) and len(set(slow)) == len(slow)
    assert all((ROOT / f).exists() for f in slow)


def test_every_package_is_compiled():
    listed = set(re.search(r"compileall -q (.+)", CI).group(1).split())
    packages = {p.parent.relative_to(ROOT).parts[0] for p in ROOT.glob("*/**/*.py")
                if not p.parent.relative_to(ROOT).parts[0].startswith((".", "venv", "build", "dist", "out"))}
    assert packages <= listed, packages - listed


def test_the_workflow_can_only_read_the_repository():
    assert re.search(r"^permissions:\n  contents: read$", CI, re.M)
    assert "secrets." not in CI and "pull_request_target" not in CI
