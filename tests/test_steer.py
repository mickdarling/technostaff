"""The bench tool for the motor drivers, on the simulated ones."""
import csv
import math
import os
import pty
import threading
import time

import pytest

from runtime import drives
from runtime.cli import main
from runtime.steer import COLUMNS, SILENT, steer


def run(name, at=0.1, during=None, middle=None, **kw):
    """The tool on one simulated driver. ``during`` gets the driver and what was said, before each bit of time."""
    d, said = drives.SimulatedDrive(name, at), []

    def wait(seconds):
        if during:
            during(d, said)
        d.run(seconds)

    middle = d.middle if middle is None else middle
    code = steer(d, name, middle=middle, say=said.append, clock=lambda: d.now, wait=wait, **kw)
    return code, said, d


@pytest.mark.parametrize("name, places", [("pan", (10.0, -10.0, 100.0)), ("tilt", (5.0, -5.0, 20.0))])
def test_it_moves_and_times(name, places, tmp_path):
    code, said, d = run(name, places=places, log=tmp_path / "moves.csv")
    assert code == 0, said
    rows = [x for x in said if "mrad" in x]
    assert [float(x.split("°")[0]) for x in rows] == list(places)
    assert all(float(x.split("°: ")[1].split(" s")[0]) < 3.5 for x in rows)
    assert any(x.startswith("0 bad readings") for x in said)
    with open(tmp_path / "moves.csv", newline="") as f:
        table = list(csv.DictReader(f))
    assert tuple(table[0]) == COLUMNS and len(table) > 800
    assert float(table[-1]["angle"]) == pytest.approx(math.radians(places[-1]), abs=2e-3)
    d.run(0.3)
    assert not d.host.out.on  # it lets go at the end


@pytest.mark.parametrize("name", drives.AXES)
def test_by_hand_it_finds_the_middle(name):
    def hand(d, said):
        if said and "by hand" in said[-1]:  # one radian and a half a second, there and back
            d.host.shove = min(max(0.1 * ((1.5 if (d.now // 5) % 2 else -1.5) - d.host.rate), -0.03), 0.03)

    code, said, d = run(name, at=0.05, during=hand, middle=0, free=True, seconds=15.0)
    assert code == 0, said
    found = int(said[-1].split(": ")[1])
    steps = 1 << int(drives.axis(name)["bits"])
    assert abs(math.remainder(found - d.middle, steps)) < steps / 360 * 0.4, (found, d.middle)


def test_a_hand_that_stops_half_way_is_told():
    code, said, _ = run("pan", free=True, seconds=1.0)
    assert code == 1 and "Did it reach both?" in said[-1]


def test_what_goes_wrong_is_said():
    def cut(d, _): d.cut = True
    def hold(d, _): d.host.finger = 0.3 if d.now > 3.0 else 0.0
    assert run("pan", during=cut)[:2] == (1, [SILENT])
    code, said, _ = run("pan", during=hold, places=(0.0, 60.0))
    assert code == 1 and any("BLOCKED: something holds the mirror" in x for x in said)
    with pytest.raises(ValueError, match="173 degrees"):
        run("pan", places=(180.0,))
    d = drives.SimulatedDrive("tilt")
    with pytest.raises(ValueError, match="this is the tilt driver"):
        steer(d, "pan", clock=lambda: d.now, wait=d.run, say=lambda _: None)


def test_the_command_on_a_serial_port(capsys, tmp_path):
    """The real thing but for the motor: a pseudo terminal, real time, and the driver at its other end."""
    d, (far, near) = drives.SimulatedDrive("pan", 0.0), pty.openpty()
    os.set_blocking(far, False)
    stop = threading.Event()

    def board():
        start = time.monotonic()
        while not stop.is_set():
            try:
                d.write(os.read(far, 4096))
            except BlockingIOError:
                pass
            d.run(max(0.0, time.monotonic() - start - d.now))
            try:
                os.write(far, d.read())
            except BlockingIOError:  # a busy computer reads late; a real wire loses such bytes too
                pass
            time.sleep(0.002)

    thread = threading.Thread(target=board, daemon=True)
    thread.start()
    try:
        code = main(["steer", os.ttyname(near), "--axis", "pan", "--to", "5", "--hold", "0.2",
                     "--middle", str(d.middle)])
    finally:
        stop.set()
        thread.join(5)
        os.close(far)
        os.close(near)
    out = capsys.readouterr()
    assert code == 0 and "5.00°:" in out.out and "THE MOTOR WILL MOVE" in out.err, out
    assert main(["steer", str(tmp_path / "nothing"), "--axis", "pan"]) == 1
