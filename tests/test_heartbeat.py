"""The small program that answers the interlock board while the picture program is busy."""

import ctypes as ct
import math
import os
import pty
import shutil
import signal
import struct
import subprocess
import time

import pytest

from mapping.mirror_window import Window
from runtime import firmware, hal, heartbeat, link
from runtime.board import Board
from runtime.cli import main
from runtime.heartbeat import SharedLine
from runtime.projection_engine import RoomMap
from runtime.system import Runtime

STRICT = ["-std=c11", "-Wall", "-Wextra", "-Wpedantic", "-Wshadow", "-Wconversion", "-Wsign-conversion", "-Werror"]
SILENT_US = 50_000


class Answerer:
    """The C code that makes the answer, called in the test's own time."""

    def __init__(self, page: bytearray):
        self.lib = ct.CDLL(str(firmware.build(heartbeat.SOURCE, heartbeat.LOGIC, name="heartbeat")))
        self.lib.hb_answer.restype = self.lib.hb_crc.restype = ct.c_uint32
        self.page, self.number, self.count = page, 0, 0

    def engine(self):
        raw = (ct.c_uint8 * 4096).from_buffer_copy(self.page)
        slot = ct.create_string_buffer(48)
        return slot if self.lib.hb_engine_read(raw, slot) else None

    def answer(self, status: bytes, now_us: int) -> bytes:
        slot, out = self.engine(), ct.create_string_buffer(64)
        if slot is None:
            return b""
        self.number += 1
        n = self.lib.hb_answer(slot, status, ct.c_uint8(self.number & 255), ct.c_uint64(now_us), out)
        return out.raw[:n]

    def news(self, status: bytes, now_us: int) -> None:
        self.count += 1
        raw = (ct.c_uint8 * 4096).from_buffer(self.page)
        self.lib.hb_board_write(raw, struct.pack("<4IQ32s", self.count, self.count, 250, 5100, now_us, status))


def fields(frame: bytes) -> tuple:
    ((kind, payload),) = link.Reader().feed(frame)
    assert kind == link.BEAT
    return struct.unpack("<BBHHH", payload)


def asked(challenge: int) -> bytes:
    return struct.pack("<H", challenge) + bytes(30)


@pytest.fixture
def pair():
    now = [10_000_000]
    line = SharedLine(bytearray(4096), clock_us=lambda: now[0])
    return line, Answerer(line.page), now


# --- the answer ---------------------------------------------------------------------------------------------------

def test_it_says_what_the_engine_would_have_said(pair):
    line, c, now = pair
    line.write(link.heartbeat(1, 0, 4711, 0.030))
    now[0] += 7000
    expected = link.heartbeat(1, 0xBEEF, 4711, 0.037)
    assert c.answer(asked(0xBEEF), now[0]) == expected


def test_it_passes_on_where_a_steered_mirror_may_be(pair):
    line, c, now = pair
    window = Window((0.3, -0.2), (0.05, 0.04))
    line.write(link.heartbeat(1, 0, 4711, 0.030, window=window))
    now[0] += 7000
    assert c.answer(asked(0xBEEF), now[0]) == link.heartbeat(1, 0xBEEF, 4711, 0.037, window=window)
    line.write(link.heartbeat(2, 0, 4712, 0.030))  # and says nothing of one where there is none
    assert c.answer(asked(7), now[0]) == link.heartbeat(2, 7, 4712, 0.030)


def test_silence_until_the_engine_has_spoken(pair):
    line, c, now = pair
    assert c.answer(asked(1), now[0]) == b""


def test_a_hung_engine_is_not_covered_up(pair):
    """Its last mask grows old in the answers, and after three pictures the board is told to order black."""
    line, c, now = pair
    line.publish(5, 20, 0)
    for wait_ms, dark in ((0, False), (49, False), (50, True), (400, True), (100_000, True)):
        _, flags, _, mask, age = fields(c.answer(asked(9), now[0] + 1000 * wait_ms))
        assert (mask, age, bool(flags & 1)) == (5, min(65535, 20 + wait_ms), dark)


def test_flags_pass_through(pair):
    line, c, now = pair
    line.write(link.heartbeat(1, 0, 1, 0.0, dark=True, halted=True))
    assert fields(c.answer(asked(0), now[0]))[1] == firmware.BEAT_DARK | firmware.BEAT_HALTED


def test_no_mask_yet_is_as_old_as_can_be(pair):
    line, c, now = pair
    line.write(link.heartbeat(1, 0, 0, 1e9))
    assert fields(c.answer(asked(0), now[0]))[4] == 65535


def test_a_time_from_the_future_is_not_believed(pair):
    line, c, now = pair
    line.publish(5, 0, 0)
    _, flags, _, _, age = fields(c.answer(asked(0), now[0] - 1))
    assert age == 65535 and flags & firmware.BEAT_DARK


# --- shared memory ---------------------------------------------------------------------------------------------------

def test_a_slot_that_is_half_written_is_passed_over(pair):
    line, c, now = pair
    line.publish(7, 0, 0)
    line.publish(8, 0, 0)
    at = heartbeat.ENGINE_AT + (line._count & 1) * heartbeat.SLOT
    for k in range(heartbeat.ENGINE.size + 4):  # whatever byte is wrong
        line.page[at + k] ^= 0x10
        assert fields(c.answer(asked(0), now[0]))[3] == 7
        line.page[at + k] ^= 0x10
    assert fields(c.answer(asked(0), now[0]))[3] == 8
    for i in range(2):
        line.page[heartbeat.ENGINE_AT + i * heartbeat.SLOT + 4] ^= 1
    assert c.answer(asked(0), now[0]) == b""


def test_an_engine_that_starts_again_is_heard(pair):
    line, c, now = pair
    for n in range(5):
        line.publish(n, 0, 0)
    again = SharedLine(line.page, clock_us=lambda: now[0])
    again.publish(77, 0, 0)
    assert fields(c.answer(asked(0), now[0]))[3] == 77


def test_the_boards_messages_come_back_once(pair):
    line, c, now = pair
    assert line.read() == b"" and line.timing() == {}
    status = bytes(range(32))
    c.news(status, now[0])
    assert line.read() == link.frame(link.STATUS, status) and line.read() == b""
    late = SharedLine(line.page, clock_us=lambda: now[0])
    assert late.read() == b""  # said before this engine began
    c.news(status[::-1], now[0])
    assert late.read() == link.frame(link.STATUS, status[::-1])
    assert line.read() == link.frame(link.STATUS, status[::-1])
    assert line.timing() == {"answers": 2, "slowest_ms": 0.25, "longest_gap_ms": 5.1}
    assert isinstance(line, hal.SafetyPort)


def test_somebody_elses_file_is_left_alone(tmp_path, capsys):
    for content in (b"a letter", b"x" * 4096):
        page = tmp_path / "file"
        page.write_bytes(content)
        with pytest.raises(ValueError, match="not the memory"):
            SharedLine(page)
        assert main(["watch-board", str(page), "--helper", "--seconds", "0"]) == 1
        assert page.read_bytes() == content
    assert "cannot use the port" in capsys.readouterr().out


def test_no_empty_recording_is_made(tmp_path, capsys):
    """The heartbeat program keeps the motion sensor's readings to itself."""
    assert main(["watch-board", str(tmp_path / "page"), "--helper", "--log", str(tmp_path / "log.csv")]) == 1
    assert "without --helper" in capsys.readouterr().out and not list(tmp_path.iterdir())


# --- the whole staff --------------------------------------------------------------------------------------------------

def _staff(answered_by_c: bool):
    """The simulated staff. With ``answered_by_c`` the C code answers at every message, whatever the runtime does."""
    s = hal.mock_staff()
    if answered_by_c:
        line = SharedLine(bytearray(4096), clock_us=lambda: 1_000_000 + round(1e6 * s.now()))
        c, reader, one_ms = Answerer(line.page), link.Reader(), s._millisecond

        def millisecond():
            one_ms()
            for kind, payload in reader.feed(bytes(s._from_board)):
                if kind != link.STATUS:         # what the motion sensor feels: the C program drops it too
                    continue
                c.news(payload, line.clock_us())
                s.board.to_board += c.answer(payload, line.clock_us())
            s._from_board.clear()

        s._millisecond = millisecond
        s.devices.safety = line
    r = Runtime(s.devices, room=RoomMap.box(s.base_xy, (6.0, 5.0, 2.7)), cols=16, rows=9)
    s.goal = (math.pi / 2, 0.0)
    s.board.key = "run"
    r.run_for(0.8)
    s.board.key = "arm"
    assert r.run_until(lambda: r.lit and r.engine.last is not None and not r.engine.last.black, 4.0), r.why_dark()
    return s, r


@pytest.mark.parametrize("answered_by_c", [False, True])
def test_a_pause_of_forty_milliseconds(answered_by_c):
    """Alone, the runtime loses the laser when Linux holds it up. With the small program the light stays on."""
    s, r = _staff(answered_by_c)
    s.advance(0.040)
    assert s.board.program.fault == ("NONE" if answered_by_c else "HEARTBEAT")
    r.run_for(0.3)
    assert s.board.light == answered_by_c


def test_an_engine_that_hangs_for_good_loses_the_laser():
    s, r = _staff(True)
    for ms in range(400):
        if not s.board.program.out.solid:
            break
        s.advance(0.001)
    assert s.board.program.fault == "NOT_DARK"
    assert ms <= SILENT_US / 1000 + firmware.settings()["dark_ms"]["usual"] + 10


# --- the program itself -------------------------------------------------------------------------------------------

@pytest.fixture(scope="module")
def program(tmp_path_factory):
    out = tmp_path_factory.mktemp("heartbeat") / "heartbeat"
    sources = [heartbeat.SOURCE / f for f in ("main.c", *heartbeat.LOGIC)]
    done = subprocess.run([shutil.which("cc"), *STRICT, "-O1", "-g", "-fsanitize=undefined,address",
                           *map(str, sources), "-o", str(out)], capture_output=True, text=True)
    assert done.returncode == 0, done.stderr
    return out


class Bench:
    """The real program on a pseudo terminal, with the simulated board at the other end.

    The board's clock waits for each answer. The program's clock does not, and on a busy computer it may find the mask
    old by the time it gets to answer. Such an answer is right but no use here, so the board asks again.
    """

    def __init__(self, program, tmp_path):
        self.far, near = pty.openpty()
        self.page = tmp_path / "page"
        self.line = SharedLine(self.page)
        self.process = subprocess.Popen([str(program), os.ttyname(near), str(self.page)], stderr=subprocess.PIPE)
        self.near, self.board, self.mask = near, Board(), 0
        self.board.projector.boot_ms = 60
        self.board.key = "run"
        os.set_blocking(self.far, False)
        self.speaking = True

    def _hear(self, patience: float) -> bytes:
        reader, end = link.Reader(), time.monotonic() + patience
        while time.monotonic() < end:
            try:
                got = os.read(self.far, 4096)
            except BlockingIOError:
                time.sleep(0.0005)
                continue
            if any(kind == link.BEAT for kind, _ in reader.feed(got)):
                return got
        return b""

    def _ask(self, patience: float) -> bytes:
        for _ in range(1000):
            if self.speaking:
                self.line.publish(self.mask, 0, 0)
            os.write(self.far, self.board.sent)
            answer = self._hear(patience)
            if not answer or not self.speaking:
                return answer
            _, flags, _, mask, age = fields(answer)
            if (flags, mask) == (0, self.mask) and age < 20:
                return answer
        raise AssertionError("a thousand late answers")

    def tick(self, n: int = 1, patience: float = 20.0) -> None:
        for _ in range(n):
            self.board.tick()
            if self.board.status:
                self.board.projector.lit = self.board.status.outs["light_ok"]
            if self.board.sent:
                if self.board.now % 15 == 0:
                    self.mask += 1
                self.board.to_board += self._ask(patience)

    def close(self):
        if self.process.poll() is None:
            self.process.kill()
        self.process.wait()
        self.process.stderr.close()
        os.close(self.far)
        os.close(self.near)
        self.line.close()


def _settled(bench) -> None:
    """Until the program has opened its end: a message sent before that is lost."""
    end = time.monotonic() + 60
    while time.monotonic() < end:
        bench.line.publish(0, 0, 0)
        os.write(bench.far, link.frame(link.STATUS, bytes(32)))
        if bench._hear(0.2):
            return
    raise AssertionError("no answer: " + str(bench.process.poll()))


def test_the_program_arms_the_board_and_its_death_cuts_the_laser(program, tmp_path, capsys):
    bench = Bench(program, tmp_path)
    try:
        _settled(bench)
        bench.tick(800)
        assert bench.board.program.fault == "NONE", bench.board.program.fault
        bench.board.key = "arm"
        for _ in range(4000):
            if bench.board.program.state == "lit":
                break
            bench.tick()
        assert bench.board.program.state == "lit", bench.board.program.hold
        assert bench.line.timing()["answers"] > 200
        assert struct.unpack("<H", link.Reader().feed(bench.line.read())[0][1][:2])[0] >= 0
        bench.speaking = False  # the engine hangs: the program itself says so
        time.sleep(SILENT_US / 1e6)
        os.write(bench.far, bench.board.sent or link.frame(link.STATUS, bytes(32)))
        assert fields(bench._hear(20.0))[1] & firmware.BEAT_DARK
        bench.process.send_signal(signal.SIGKILL)
        bench.process.wait()
        bench.tick(25, patience=0.0)
        assert bench.board.program.fault == "HEARTBEAT" and not bench.board.program.out.solid
        assert main(["watch-board", str(bench.page), "--helper", "--seconds", "0.05"]) == 1  # the dead say nothing new
        assert "answers, slowest" in capsys.readouterr().out
    finally:
        bench.close()


def test_the_pages_give_the_real_times():
    page = (firmware.SOURCE / "README.md").read_text()
    s, silent = firmware.settings(), SILENT_US // 1000
    assert f"#define HB_ENGINE_SILENT_US {SILENT_US}u" in (heartbeat.SOURCE / "heartbeat.h").read_text()
    dark, mask = s["dark_ms"]["usual"], s["mask_ms"]["usual"]
    assert f"nothing for {silent} ms" in page and f"black within {dark} ms" in page
    assert f"That is {silent + dark} ms after the hang" in page
    assert f"up to {mask + dark} ms old" in page
    assert f"{mask} ms until the board orders black, {dark} ms to obey" in page


def test_the_program_refuses_what_it_cannot_promise(program, tmp_path):
    def run(*args):
        return subprocess.run([str(program), *map(str, args)], capture_output=True, text=True, timeout=60)

    assert run().returncode == 2 and "usage" in run(1, 2, "--fast").stderr
    assert run(tmp_path / "nothing", tmp_path / "page").returncode == 1
    far, near = pty.openpty()
    try:
        letter = tmp_path / "letter"
        letter.write_text("a letter")
        assert run(os.ttyname(near), letter).returncode == 1 and letter.read_text() == "a letter"
        if os.uname().sysname != "Linux":  # nowhere else can it have the priority it needs
            done = run(os.ttyname(near), tmp_path / "page", "--real-time")
            assert done.returncode == 1 and "real-time" in done.stderr
    finally:
        os.close(far)
        os.close(near)
