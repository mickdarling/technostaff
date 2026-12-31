"""The real serial driver, tried on a pseudo terminal with the simulated interlock board at the other end."""
import csv
import math
import os
import pty

import pytest

from runtime import hal, link
from runtime.board import Board
from runtime.cli import main
from runtime.serial_line import SerialLine, describe, watch


class Wire:
    """The simulated board on one end of a pseudo terminal. Waiting is what makes its time pass."""

    def __init__(self, board):
        self.board, self.far, near = board, *pty.openpty()
        self.path, self.near = os.ttyname(near), near
        os.set_blocking(self.far, False)
        self.script = {}  # ms -> what a person does then

    def clock(self):
        return self.board.now / 1000

    def wait(self, seconds):
        for _ in range(max(1, round(1000 * seconds))):
            action = self.script.pop(self.board.now, None)
            if action:
                action()
            try:
                self.board.to_board += os.read(self.far, 4096)
            except BlockingIOError:
                pass
            self.board.tick()
            if self.board.sent:
                os.write(self.far, self.board.sent)

    def close(self):
        os.close(self.far)
        os.close(self.near)


@pytest.fixture
def wire():
    w = Wire(Board())
    yield w
    w.close()


def run(wire, seconds, **kw):
    said = []
    with SerialLine(wire.path) as line:
        code = watch(line, seconds=seconds, say=said.append, clock=wire.clock, wait=wire.wait, **kw)
    return code, said


def test_it_is_a_safety_port(wire):
    with SerialLine(wire.path) as line:
        assert isinstance(line, hal.SafetyPort)
        assert line.read() == b""  # nothing there: it does not wait
        line.write(b"\xa5\x00\x11\x13\r\n")  # bytes that a terminal would swallow or change
        assert os.read(wire.far, 100) == b"\xa5\x00\x11\x13\r\n"
        os.write(wire.far, b"\x03\x04\n\r\xff")
        assert line.read() == b"\x03\x04\n\r\xff"


def test_watching_shows_pins_and_never_arms(wire):
    wire.board.key = "run"
    wire.script = {300: lambda: setattr(wire.board, "cover_on", False), 600: lambda: setattr(wire.board, "key", "arm")}
    code, said = run(wire, 1.5)
    text = "\n".join(said)
    assert code == 0 and "+cover_ok" in text and "-cover_ok" in text and "+key_arm" in text
    assert not wire.board.relay and wire.board.laser_v < 0.1  # nobody answered, so nothing was switched on
    assert not any("drives solid pump" in s for s in said)


def test_the_boards_motion_can_be_recorded_and_played_back(wire, tmp_path, capsys):
    wire.board.key = "run"
    wire.script = {4000: lambda: setattr(wire.board, "lean_deg", 5.0),
                   5000: lambda: setattr(wire.board, "lean_deg", 30.0)}
    with open(tmp_path / "log.csv", "w", newline="") as f:
        code, said = run(wire, 6.0, log=f)
    with open(tmp_path / "log.csv", newline="") as f:
        rows = [{k: float(v or "nan") for k, v in r.items()} for r in csv.DictReader(f)]
    told = [int(s.split()[3]) for s in said if "leans by" in s]
    assert code == 0 and told[-1] == pytest.approx(30, abs=1) and "readings of the motion sensor" in said[-1]
    assert len(rows) == pytest.approx(200 * (6.0 - 0.5), abs=30)  # after the sensor's own test
    assert all(b["t"] - a["t"] == pytest.approx(0.005) for a, b in zip(rows, rows[1:]))
    quiet = rows[600]
    assert quiet["az"] == pytest.approx(1.0, abs=0.01) and abs(quiet["gy"]) < 2 and quiet["board_lean"] < 1.0
    assert rows[-1]["board_lean"] == pytest.approx(30.0, abs=1.0)
    assert -math.degrees(math.atan2(rows[-1]["ax"], rows[-1]["az"])) == pytest.approx(30.0, abs=0.3)
    assert main(["lean-watch", "--falls", "--log", str(tmp_path / "log.csv")]) == 0
    assert "the light goes 1 times" in capsys.readouterr().out


def test_both_messages_fit_on_the_line():
    """230,400 baud carries 115 bytes in the 5 ms between two reports."""
    board = Board()
    board.key = "run"
    board.run(1000)
    sizes = []
    for _ in range(200):
        board.tick()
        sizes.append(len(board.sent))
    assert max(sum(sizes[k:k + 5]) for k in range(195)) < 0.6 * link.BAUD / 10 * 0.005


def test_answering_arms_a_healthy_board(wire):
    wire.board.key = "run"
    wire.script = {500: lambda: setattr(wire.board, "key", "arm")}
    code, said = run(wire, 2.0, answer=True)
    assert code == 0 and [s.split()[1] for s in said[:-1]][-1] == "warm", said[-3:]  # waits for the scan to begin
    assert "drives solid pump" in "\n".join(said) and "0 damaged" in said[-1]
    # Without answers it goes dark again.
    run(wire, 0.2)
    assert not wire.board.status.laser_powered and wire.board.status.fault == "HEARTBEAT"


def test_a_silent_board_is_reported(wire):
    wire.board.key = "off"
    code, said = run(wire, 0.5, answer=True)
    assert code == 1 and "never spoke" in said[-1]


def test_a_full_line_drops_messages_and_never_waits(wire):
    with SerialLine(wire.path) as line:
        for _ in range(3000):
            line.write(bytes(23))


def test_faults_are_named(wire):
    wire.board.key = "run"
    wire.board.run(300)
    s = wire.board.status
    assert isinstance(s, link.Status) and describe(s).startswith("safe")
    text = describe(link.Status(**{**vars(s), "fault": "STOP"}))
    assert "STOP" in text and "top button" in text


def test_command_refuses_what_is_not_a_port(tmp_path, capsys):
    assert main(["watch-board", str(tmp_path / "nothing")]) == 1
    plain = tmp_path / "file"
    plain.write_text("")
    assert main(["watch-board", str(plain), "--seconds", "0"]) == 1
    assert capsys.readouterr().out.count("cannot use the port") == 2


def test_unknown_speed_is_refused(wire):
    with pytest.raises(ValueError, match="baud"):
        SerialLine(wire.path, 12345)
