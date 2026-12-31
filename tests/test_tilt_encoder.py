"""The tool that programs the tilt encoder, against a chip made from its data sheet."""

import ctypes as ct
import re
import struct
from pathlib import Path

import pytest

from runtime import cli
from runtime import tilt_encoder as tool
from runtime.tilt_encoder import Mt6835, Trouble, crc8, run

ROOT = Path(__file__).resolve().parent.parent


class Chip:
    """An MT6835 bit by bit: registers that forget, a memory that does not, a shaft with a magnet."""

    def __init__(self, degrees: float = 123.4):
        self.memory = bytearray(0x13)
        self.degrees, self.shake, self.status = degrees, 0.0, 0
        self.live, self.takes_writes, self.saves = True, True, True
        self.saved = 0
        self.power()

    def power(self):
        self.registers = bytearray(self.memory)

    @property
    def zero(self):
        return self.registers[0x9] << 4 | self.registers[0xA] >> 4

    def _angle(self):
        self.degrees += self.shake
        n = round((self.degrees - self.zero * 360 / 4096) % 360 / 360 * 2**21) % 2**21
        three = (n << 3 | self.status).to_bytes(3, "big")
        return three + bytes([crc8(three)])

    def exchange(self, out):
        if not self.live:
            return bytes(len(out))
        command, at = out[0] >> 4, (out[0] & 15) << 8 | out[1]
        if command == 0b0011:
            assert len(out) == 3
            return bytes((0, 0, self.registers[at]))
        if command == 0b0110:
            assert len(out) == 3 and at not in range(0x3, 0x7)
            if self.takes_writes:
                self.registers[at] = out[2]
        elif command == 0b1100:
            if not self.saves:
                return bytes(3)
            self.memory[:], self.saved = self.registers, self.saved + 1
            return bytes((0, 0, 0x55))
        elif command == 0b0101:
            assert at == 0
            n = round(self.degrees * 4096 / 360) % 4096
            self.registers[0x9], self.registers[0xA] = n >> 4, (n & 15) << 4 | self.registers[0xA] & 15
            return bytes((0, 0, 0x55))
        elif command == 0b1010:
            assert at == 3
            return bytes(2) + self._angle()[:len(out) - 2]
        else:
            raise AssertionError(f"no such command: {command:04b}")
        return bytes(len(out))


def go(chip, **kw):
    said, waited = [], []
    return run(chip, say=said.append, wait=waited.append, **kw), "\n".join(said), sum(waited)


# --- the way it should go ---------------------------------------------------------------------------------------
def test_a_new_chip_is_set_up_for_good():
    chip = Chip()
    assert Mt6835(chip).pulses == 1  # as it leaves the factory
    code, said, waited = go(chip)
    assert code == 0 and "1 pulses a turn" in said and "16,384 pulses a turn" in said and waited >= 10
    chip.power()
    assert go(chip, check=True)[0] == 0
    # data sheet, chapter 10: 16,384 pulses, outputs on, not swapped; zero pulse of 16 steps, rising edge at zero
    assert (chip.memory[0x7], chip.memory[0x8], chip.memory[0xA] & 0x0F) == (0xFF, 0xFC, 0x04)


def test_nothing_else_in_the_chip_changes():
    chip = Chip()
    chip.memory[:] = bytes(range(0x40, 0x53))
    chip.power()
    before = bytes(chip.memory)
    go(chip)
    changed = {k for k in range(0x13) if chip.memory[k] != before[k]}
    assert changed <= {0x7, 0x8, 0xA} and chip.memory[0xA] >> 4 == before[0xA] >> 4


@pytest.mark.parametrize("place", [0.0, 0.02, 90.0, 123.4, 359.97])
def test_zero_goes_to_where_the_mirror_is_held(place):
    chip = Chip(place)
    assert go(chip)[0] == 0
    assert go(chip, zero=True)[0] == 0
    chip.power()
    left = Mt6835(chip).angle()
    assert min(left, 360 - left) < 0.05
    chip.degrees += 10
    assert Mt6835(chip).angle() == pytest.approx(10, abs=0.05)
    assert go(chip, check=True)[0] == 0  # the resolution has survived it


def test_without_saving_a_power_cut_undoes_it():
    chip = Chip()
    chip.saves = False
    code, said, _ = go(chip)
    assert code == 1 and "did not write its memory" in said
    chip.power()
    assert go(chip, check=True)[0] == 1


# --- things on the table that are wrong -------------------------------------------------------------------------
@pytest.mark.parametrize("how", ["dead", "deaf"])
def test_a_loose_wire_is_not_a_new_chip(how):
    chip = Chip()
    chip.live, chip.takes_writes = how != "dead", how != "deaf"
    for kw in ({}, {"zero": True}, {"check": True}):
        code, said, _ = go(chip, **kw)
        assert code == 1 and "no chip answers" in said and not chip.saved


def test_a_line_stuck_high_is_no_chip_either():
    class High:
        def exchange(self, out):
            return b"\xff" * len(out)

    assert "no chip answers" in go(High())[1]


@pytest.mark.parametrize("status, says", [(0b010, "magnet is too weak"), (0b100, "supply is too low")])
def test_no_zero_with_a_bad_magnet(status, says):
    chip = Chip()
    go(chip)
    chip.status = status
    code, said, _ = go(chip, zero=True)
    assert code == 1 and says in said and chip.saved == 1


def test_no_zero_while_the_shaft_moves_or_before_the_resolution():
    chip = Chip()
    assert "without --zero first" in go(chip, zero=True)[1] and not chip.saved
    go(chip)
    chip.shake = 0.2
    code, said, _ = go(chip, zero=True)
    assert code == 1 and "hold it still" in said and chip.saved == 1


def test_a_damaged_angle_is_refused():
    class Noisy(Chip):
        def _angle(self):
            good = super()._angle()
            return bytes([good[0] ^ 1]) + good[1:]

    with pytest.raises(Trouble, match="damaged"):
        Mt6835(Noisy()).angle()


def test_the_checksum():
    assert crc8(b"123456789") == 0xF4  # the published check value of this polynomial, start 0


# --- the port ---------------------------------------------------------------------------------------------------
def test_the_linux_port_speaks_mode_three(monkeypatch, tmp_path, capsys):
    """The driver's calls are caught, and the memory they point at is read as the kernel would."""
    chip, modes, path = Chip(), [], tmp_path / "spidev0.0"
    path.touch()

    def ioctl(fd, request, argument):
        kind, number, size = request >> 8 & 0xFF, request & 0xFF, request >> 16 & 0x3FFF
        assert kind == ord("k") and size == len(argument) and request >> 30 == 1
        if number == 1:
            modes.append(argument[0])
            return 0
        there, back, long, hertz, delay, bits, change, *rest = struct.unpack("=QQIIHBBBBBB", argument)
        assert number == 0 and bits == 8 and not delay and not change and not any(rest) and hertz <= 1_000_000
        answer = chip.exchange(ct.string_at(there, long))
        ct.memmove(back, answer, long)
        return long

    monkeypatch.setattr(tool.fcntl, "ioctl", ioctl)
    monkeypatch.setattr(tool.time, "sleep", lambda s: None)
    assert cli.main(["tilt-encoder", str(path)]) == 0
    chip.power()
    assert cli.main(["tilt-encoder", str(path), "--check"]) == 0
    shown = capsys.readouterr()
    assert "ready to be built in" in shown.out and "SIMULATED" not in shown.err
    assert modes == [3, 3]
    assert cli.main(["tilt-encoder", str(tmp_path / "nothing")]) == 1


# --- the rest of the staff --------------------------------------------------------------------------------------
def test_the_motor_drivers_program_expects_the_same():
    drive = (ROOT / "firmware/motor_drive/README.md").read_text()
    assert "65,536" in drive and 4 * tool.PULSES == 65_536 and "tilt-encoder" in drive
    manual = (ROOT / "docs/BUILD_AND_COMMISSIONING_MANUAL.md").read_text()
    assert re.search(r"\| M9 \| Tilt encoder", manual)
