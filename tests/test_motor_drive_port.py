"""The motor drive's program for its chip: compiled for it, and run on a simulated one.

The simulated chip knows only what somebody wrote down from ST's manual. So this finds slips of the pen, and not a wrong
idea of the chip. For that there is the bench.
"""
import json
import re
import shutil
import subprocess
from pathlib import Path

import pytest

from hardware.electrical import boards
from runtime import drives, link

ROOT = Path(__file__).resolve().parents[1]
SOURCE = ROOT / "firmware" / "motor_drive"


def _compile(tmp_path, *arguments):
    done = subprocess.run([shutil.which("cc"), *arguments], capture_output=True, text=True, cwd=tmp_path)
    assert done.returncode == 0, done.stderr
    return done


def test_the_chip_port_compiles_for_the_chip(tmp_path):
    probe = tmp_path / "probe.c"
    probe.write_text("int f(void) { return 1; }\n")
    target = ["--target=thumbv7em-none-eabihf", "-mcpu=cortex-m4", "-mfloat-abi=hard", "-mfpu=fpv4-sp-d16",
              "-ffreestanding"]
    if subprocess.run([shutil.which("cc"), *target, "-c", str(probe), "-o", str(tmp_path / "p.o")],
                      capture_output=True).returncode:
        pytest.skip("this compiler cannot build for ARM")
    for axis in ("DRIVE_PAN", "DRIVE_TILT"):
        for name in (*drives.LOGIC[:2], "port_stm32g431cb/port.c", "port_stm32g431cb/startup.c"):
            _compile(tmp_path, *target, "-std=c99", "-Os", "-Wall", "-Wextra", "-Wdouble-promotion", "-Werror",
                     f"-DAXIS={axis}", "-c", str(SOURCE / name), "-o", "x.o")


def test_the_port_uses_the_pins_of_the_board():
    """Encoder and serial pins against the harness: the wiring table names the pads, ST's manual the chip's pins."""
    port = (SOURCE / "port_stm32g431cb" / "port.c").read_text()
    for unit in ("pan_driver", "tilt_driver"):
        assert set(boards.BOARDS[unit].components["X1"].pins) >= {"RX", "TX", "U", "V", "W", "AP", "BP", "ZP"}
    for pad, pin in (("AP", "PB6"), ("BP", "PB7"), ("ZP", "PB8"), ("TX", "PB3"), ("RX", "PB4"), ("UH", "PA8"),
                     ("VH", "PA9"), ("WH", "PA10"), ("UL", "PC13"), ("VL", "PA12"), ("WL", "PB15")):
        assert re.search(rf"\b{pin}\b[^\n]*\b{pad}\b", port), (pad, pin)
    assert "PWR_CR3 |= BIT(14)" in port  # or the motor's own switching pulls on PB6 and PB4


class Chip:
    """port.c, built for this computer, with tests/fake_chip.c where the registers were."""

    def __init__(self, folder: Path):
        self.folder, self.port = folder, (SOURCE / "port_stm32g431cb" / "port.c").read_text()

    def build(self, axis: str, change: tuple[str, str] | None = None) -> str:
        """The port as it is, under the sanitizers; or with one change, and quicker."""
        port, name = self.port, f"{axis}{abs(hash(change))}"
        flags = ["-std=c99", "-O1", "-Wall", "-Wextra", "-Werror"]
        if not change:
            flags += ["-fsanitize=undefined,address", "-fno-sanitize-recover=all"]
        rest = f"rest{len(flags)}"
        if not (self.folder / rest).exists():
            (self.folder / rest).mkdir()
            _compile(self.folder / rest, *flags, "-c", str(ROOT / "tests" / "fake_chip.c"),
                     *(str(SOURCE / n) for n in drives.LOGIC[:2]))
        if change:
            assert port.count(change[0]) == 1, change
            port = port.replace(*change)
        (self.folder / f"{name}.c").write_text(port.replace('"../drive.h"', f'"{SOURCE / "drive.h"}"'))
        _compile(self.folder, *flags, "-include", str(ROOT / "tests" / "fake_chip.h"), f"-DAXIS=DRIVE_{axis.upper()}",
                 "-c", f"{name}.c", "-o", f"{name}.o")
        others = map(str, sorted((self.folder / rest).glob("*.o")))
        _compile(self.folder, *flags, f"{name}.o", *others, "-lm", "-o", name)
        return name

    def run(self, name: str, axis: str, goal: float, seconds: float, **changed: float):
        """What the chip's surroundings saw, and the reports it sent."""
        d = drives.SimulatedDrive(axis, 0.1, 1)
        for key, value in changed.items():
            setattr(d.host, key, value)
        (self.folder / f"{name}.machine").write_bytes(bytes(d.host))
        (self.folder / f"{name}.orders").write_bytes(drives.aim_frame(7, goal, d.middle, True, False))
        done = subprocess.run([str(self.folder / name), f"{name}.machine", f"{name}.orders", str(seconds)],
                              capture_output=True, cwd=self.folder, timeout=120)
        assert done.returncode == 0, done.stderr.decode()[-2000:]
        return json.loads(done.stderr), [drives.read_report(p) for _, p in link.Reader().feed(done.stdout)]


@pytest.fixture(scope="module")
def chip(tmp_path_factory):
    return Chip(tmp_path_factory.mktemp("chip"))


def _well(seen: tuple, goal: float) -> bool:
    """Is all as it should be, seen from outside the chip and from what it says?"""
    saw, reports = seen
    last = reports[-1] if reports else None
    return bool(last and saw["hz"] == 144_000_000 and saw["baud"] == link.BAUD
                and not any(saw[k] for k in ("bitten", "too_soon", "strange", "pulled_down"))
                and last.state == "RUN" and last.flags["settled"] and last.number == 7 and not last.bad
                and abs(saw["shaft"] - goal) < 1.5e-3 and abs(last.angle - goal) < 1.5e-3
                and abs(last.supply - 14.8) < 0.05 and 33.0 < last.board_c < 40.0)


@pytest.mark.parametrize("axis, goal, seconds", [("pan", 0.5, 3.2), ("tilt", 0.2, 3.6)])
def test_the_port_moves_the_mirror(chip, axis, goal, seconds):
    """From its first register to a mirror on its mark: clock, pins, dead time, converters, sensor, line, watchdog."""
    saw, reports = chip.run(chip.build(axis), axis, goal, seconds)
    assert _well((saw, reports), goal), (saw, reports[-1:])
    assert saw["passes"] == pytest.approx(1e4 * seconds, rel=0.01)
    assert len(reports) == pytest.approx(200 * seconds, rel=0.02)
    assert saw["driving"] and saw["light"] == 1
    assert saw["longest"] < 7200  # half of the time that there is, without the sums: they cost nothing here


def test_the_port_measures_what_the_logic_needs(chip):
    """The sign and the size of the currents: 1.7 ohm is a winding, 1.35 a short circuit."""
    name = chip.build("pan")
    cases = ((dict(ohm=1.7), "NONE"), (dict(ohm=1.35), "WINDING"), (dict(ohm=13.0), "WINDING"),
             (dict(shorted=1), "CURRENT"), (dict(supply_mv=9500), "SUPPLY"), (dict(supply_mv=18500), "SUPPLY"),
             (dict(board_dc=900), "HOT"), (dict(board_dc=700), "NONE"), (dict(word_or=0xFFFF), "SENSOR"))
    for change, fault in cases:
        saw, reports = chip.run(name, "pan", 0.1, 1.15, **change)
        on = fault in ("NONE", "SENSOR")  # without its sensor it brakes for a second: windings shorted
        assert reports[-1].fault == fault and bool(saw["driving"]) == on, (change, reports[-1])


SLIPS = [
    ("pan", "72u << 8", "84u << 8"), ("pan", "PWR_CR3 |= BIT(14);", ""),
    ("pan", "(BIT(3) | 3u) << 14", "(BIT(4) | 3u) << 14"), ("pan", "pin(PC, 13, ALT, 4, 2)", "pin(PC, 13, ALT, 6, 2)"),
    ("pan", "(int32_t)zero[i] - (int32_t)(shunt(i) << 8)", "(int32_t)(shunt(i) << 8) - (int32_t)zero[i]"),
    ("pan", "IDR(PB) >> 8 & 1u", "IDR(PB) >> 7 & 1u"), ("pan", "k < 16; k++", "k < 15; k++"),
    ("pan", "187u / 18u", "169u / 18u"),
    ("tilt", "if (AXIS == DRIVE_PAN) pan_start", "if (AXIS != DRIVE_PAN) pan_start"),
    ("tilt", "T_SMCR(TIM4) = 3u", "T_SMCR(TIM4) = 1u"), ("tilt", "T_CCER(TIM4) = BIT(8)", "T_CCER(TIM4) = 0"),
    ("tilt", "        serial(&drive, &line);",
     "        serial(&drive, &line);\n        if (half == 9000) wait(2000000);")]


@pytest.mark.parametrize("axis, was, now", SLIPS)
def test_the_simulated_chip_notices_a_slip_of_the_pen(chip, axis, was, now):
    """Each of these compiles without a warning."""
    goal = {"pan": 0.5, "tilt": 0.2}[axis]
    assert not _well(chip.run(chip.build(axis, (was, now)), axis, goal, 3.6), goal)
