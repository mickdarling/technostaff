"""The Rust crates agree with the C and Python programs that they will stand beside.

``cargo test`` compares them with the recorded runs in ``rust/golden/``. Here: those files are still what the programs
say, and where Rust is installed, the interlock is compared with the board's own code over random trouble."""

import importlib.util
import json
import os
import re
import shutil
import struct
import subprocess
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
RUST = ROOT / "rust"
spec = importlib.util.spec_from_file_location("golden", RUST / "golden.py")
golden = importlib.util.module_from_spec(spec)
spec.loader.exec_module(golden)


def table(path: str, name: str) -> dict[str, str]:
    """One table of a TOML file, its values as they are written. Python 3.10 has no reader for such files."""
    found = re.search(rf"^\[{re.escape(name)}\]\n(.*?)(?=^\[|\Z)", (RUST / path).read_text(), re.M | re.S)
    return dict(re.findall(r"^([\w.-]+) = (.+)$", found[1], re.M)) if found else {}


CRATES = re.findall(r'"([\w-]+)"', table("Cargo.toml", "workspace")["members"])
LICENCES = (ROOT / "docs/THIRD_PARTY_LICENSES.md").read_text()


@pytest.fixture(scope="module")
def files():
    return golden.files()


@pytest.mark.parametrize("name", ["interlock.json", "link.json", "power.json"])
def test_recorded_runs_are_what_the_programs_say(files, name):
    """If this fails, run: python3 rust/golden.py --write. Then cargo test shows what Rust has to learn."""
    assert files[name] == (RUST / "golden" / name).read_text(encoding="utf-8")


def test_every_fault_is_in_the_recorded_runs(files):
    """All but the damaged state word, which nothing from outside can bring about."""
    runs = json.loads(files["interlock.json"])["runs"]
    seen = {k for run in runs for _, which, k in zip(*[iter(run["out"])] * 3) if which == 6}
    assert [name for k, name in enumerate(golden.firmware.faults()) if k and k not in seen] == ["CORRUPT"]


@pytest.mark.parametrize("name", CRATES)
def test_no_crate_may_be_unsafe_or_give_up(name):
    assert table(f"{name}/Cargo.toml", "lints") == {"workspace": "true"}
    assert table("Cargo.toml", "workspace.lints.rust")["unsafe_code"] == '"forbid"'
    forbidden = table("Cargo.toml", "workspace.lints.clippy")
    assert {forbidden[k] for k in ("expect_used", "panic", "unwrap_used")} == {'"deny"'}
    assert "#![forbid(unsafe_code)]" in (RUST / name / "src/lib.rs").read_text()


def test_every_package_is_pinned_and_its_licence_is_on_the_page():
    for crate in CRATES:
        assert not table(f"{crate}/Cargo.toml", "dependencies"), "the staff's own program brings nothing along"
        for package, asked in table(f"{crate}/Cargo.toml", "dev-dependencies").items():
            assert 'version = "=' in asked, package
    locked = re.findall(r'^name = "(.+)"\nversion = "(.+)"$', (RUST / "Cargo.lock").read_text(), re.M)
    assert len(locked) > len(CRATES)
    for package, version in locked:
        assert package in CRATES or f"{package} {version}" in LICENCES, package


def test_ci_checks_rust_with_the_version_that_is_pinned():
    version = table("rust-toolchain.toml", "toolchain")["channel"].strip('"')
    assert version.startswith(table("Cargo.toml", "workspace.package")["rust-version"].strip('"'))
    ci = (ROOT / ".github/workflows/ci.yml").read_text()
    for step in (f"rustup toolchain install {version}", "cargo fmt --all --check",
                 "cargo clippy --locked --all-targets -- -D warnings", "cargo test --locked"):
        assert step in ci, step
    assert "rust/target/" in (ROOT / ".gitignore").read_text().split()


@pytest.fixture(scope="module")
def replay():
    """Not the quick build: this one also stops where a number grows too large for its type."""
    cargo = os.environ.get("CARGO") or shutil.which("cargo")
    if not cargo:
        pytest.skip("needs Rust")
    subprocess.run([cargo, "build", "--locked", "--example", "replay"], cwd=RUST, check=True)
    told = subprocess.run([cargo, "metadata", "--locked", "--no-deps", "--format-version", "1"], cwd=RUST, check=True,
                          capture_output=True, text=True).stdout
    return Path(json.loads(told)["target_directory"]) / "debug/examples/replay"


def test_rust_agrees_with_the_board_through_random_trouble(replay):
    """Eight seconds each of twelve staffs to which anything may happen, one number after the other. Half of them are
    held in somebody's hands."""
    states, faults, lit = set(), set(), 0
    for seed in range(12):
        steps = golden.wild(seed, 8000)
        start, _ = next(steps)
        given, wanted = zip(*steps)
        send = struct.pack("<9I", *start) + b"".join(struct.pack("<50I", *(v & 0xffffffff for v in w)) for w in given)
        got = subprocess.run([replay], input=send, capture_output=True, check=True).stdout
        assert len(got) == 44 * len(wanted)
        for step, (have, want) in enumerate(zip(struct.iter_unpack("<11I", got), wanted)):
            assert list(have) == want, f"seed {seed}, step {step}"
        states |= {w[5] for w in wanted}
        faults |= {w[6] for w in wanted}
        lit += sum(w[5] == 5 for w in wanted)
    assert states >= set(range(9)) - {2}, "only proving the cover may be missing"
    assert len(faults) >= 10 and lit > 15_000, "boring runs"
