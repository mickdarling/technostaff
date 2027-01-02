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


def test_no_step_goes_on_after_a_failure():
    """In ``a && b`` the shell forgives ``a``, even with ``set -e``, and goes on with the next line. So GCC's errors in
    the firmware once went unnoticed. (``run: >`` makes one line of all its lines, so nothing comes after it.)"""
    for path in (ROOT / ".github/workflows").glob("*.yml"):
        text = path.read_text()
        for indent, block in re.findall(r"^( +)run: [|]-?\n((?:\1 +.*\n|\n)+)", text, re.M):
            lines = [line.split("#")[0].strip() for line in block.splitlines()]
            lines = [line for line in lines if line]
            assert not [line for line in lines[:-1] if "&&" in line or "||" in line], path.name
    assert re.search(r'make -C "\$program" clean all CC=gcc\n +make -C "\$program" clean all CC=clang\n', CI)


def test_the_workflow_can_only_read_the_repository():
    assert re.search(r"^permissions:\n  contents: read$", CI, re.M)
    assert "secrets." not in CI and "pull_request_target" not in CI
