"""The servos under the mirror: packets as the maker prints them, and a mirror that turns, stops and complains."""

import math
import os
import pty
import tty

import pytest

from mapping.adapters import dynamixel as dx
from mapping.adapters.fake_servo import FakeServo, FakeServoLine


def h(text):
    return bytes.fromhex(text)


# Every example on https://emanual.robotis.com/docs/en/dxl/protocol2/ that this program has a use for.
@pytest.mark.parametrize("servo, instruction, parameters, printed", [
    (1, dx.PING, "", "FF FF FD 00 01 03 00 01 19 4E"),
    (0xFE, dx.PING, "", "FF FF FD 00 FE 03 00 01 31 42"),
    (1, dx.READ, "84 00 04 00", "FF FF FD 00 01 07 00 02 84 00 04 00 1D 15"),
    (1, dx.WRITE, "74 00 00 02 00 00", "FF FF FD 00 01 09 00 03 74 00 00 02 00 00 CA 89"),
    (1, dx.REBOOT, "", "FF FF FD 00 01 03 00 08 2F 4E"),
    (0xFE, dx.SYNC_READ, "84 00 04 00 01 02", "FF FF FD 00 FE 09 00 82 84 00 04 00 01 02 CE FA"),
    (0xFE, dx.SYNC_WRITE, "74 00 04 00 01 96 00 00 00 02 AA 00 00 00",
     "FF FF FD 00 FE 11 00 83 74 00 04 00 01 96 00 00 00 02 AA 00 00 00 82 87"),
])
def test_questions_are_the_makers_byte_for_byte(servo, instruction, parameters, printed):
    assert dx.packet(servo, instruction, h(parameters)) == h(printed)


@pytest.mark.parametrize("printed, servo, data", [
    ("FF FF FD 00 01 07 00 55 00 06 04 26 65 5D", 1, "00 06 04 26"),
    ("FF FF FD 00 02 07 00 55 00 06 04 26 6F 6D", 2, "00 06 04 26"),
    ("FF FF FD 00 01 08 00 55 00 A6 00 00 00 8C C0", 1, "00 A6 00 00 00"),
    ("FF FF FD 00 02 08 00 55 00 1F 08 00 00 BA BE", 2, "00 1F 08 00 00"),
    ("FF FF FD 00 01 04 00 55 00 A1 0C", 1, "00"),
])
def test_answers_are_read_as_the_maker_prints_them(printed, servo, data):
    assert dx.packets(bytearray(h(printed))) == [dx.Heard(servo, dx.STATUS, h(data))]


def test_the_check_sum_table_is_the_makers():
    assert [f"{v:04X}" for v in dx.CRC[:16]] == ["0000", "8005", "800F", "000A", "801B", "001E", "0014", "8011", "8033",
                                                "0036", "003C", "8039", "0028", "802D", "8027", "0022"]


def test_noise_halves_and_damage_do_no_harm():
    good = h("FF FF FD 00 01 08 00 55 00 A6 00 00 00 8C C0")
    broken = bytearray(good)
    broken[9] ^= 4
    buffer = bytearray(b"\x00\xff\xff" + bytes(broken) + b"\x12" + good + good[:6])
    assert [x.data for x in dx.packets(buffer)] == [h("00 A6 00 00 00")]
    assert buffer == good[:6]
    buffer += good[6:]
    assert len(dx.packets(buffer)) == 1 and not buffer
    assert dx.packets(bytearray(h("FF FF FD 00 01 FF FF 55"))) == []


def test_a_header_inside_a_packet_is_marked():
    inside = b"\x74\x00\xff\xff\xfd\x00"
    sent = dx.packet(1, dx.WRITE, inside)
    assert b"\xff\xff\xfd\xfd" in sent and sent[5] == len(inside) + 4
    assert dx.packets(bytearray(sent)) == [dx.Heard(1, dx.WRITE, inside)]


# --- a mirror --------------------------------------------------------------------------------------------------------

class Bench:
    """Two made-up servos, and a clock that moves only when somebody waits."""

    def __init__(self, *servos, **line):
        self.time = 0.0
        self.servos = servos or (FakeServo(1, 1900.0), FakeServo(2, 2100.0))
        self.line = FakeServoLine(lambda: self.time, self.servos, **line)
        self.bus = dx.Bus(self.line, clock=lambda: self.time, wait=self.wait)
        self.mirror = dx.ServoMirror(self.bus)

    def wait(self, s):
        self.time += s


def test_the_mirror_goes_where_it_is_told_and_says_where_it_is():
    b = Bench()
    b.mirror.start()
    assert [s.place for s in b.servos] == [1900.0, 2100.0]  # nothing jumps when the motors come on
    got = b.mirror.turn(math.radians(20.0), math.radians(-8.0))
    assert got == pytest.approx((math.radians(20.0), math.radians(-8.0)), abs=0.51 * dx.STEP)
    assert b.line.angles() == [2048 + 228, 2048 - 91]
    for s in b.servos:
        assert s.get("mode") == dx.HOLDING and s.get("current") == 560 and s.get("motor") == 1
    assert 0.56 * dx.TORQUE == pytest.approx(0.2, abs=0.002)


def test_a_motor_that_is_built_in_the_other_way_round():
    b = Bench()
    b.mirror.yaw = dx.Axis(1, 2000, -1)
    b.mirror.start()
    got = b.mirror.turn(math.radians(10.0), 0.0)
    assert got[0] == pytest.approx(math.radians(10.0), abs=dx.STEP) and b.line.angles()[0] == 2000 - 114


def test_nobody_can_turn_it_too_far():
    b = Bench()
    b.mirror.start()
    assert b.mirror.turn(2.0, -1.0) == pytest.approx((math.radians(60.0), math.radians(-25.0)), abs=dx.STEP)


def test_ten_degrees_take_a_tenth_of_a_second():
    b = Bench(FakeServo(1), FakeServo(2))
    b.mirror.start()
    b.mirror.order(math.radians(10.0), 0.0)
    began = b.time
    while abs(b.line.angles()[0] - 2048 - 114) > 1.0:
        b.wait(0.001)
    assert 0.03 < b.time - began < 0.10


def test_what_does_not_change_is_not_written_again():
    """The servo's lasting memory wears out."""
    b = Bench()
    b.mirror.start()
    writes = []
    for s in b.servos:
        real = s.write
        s.write = lambda at, data, real=real: (writes.append(at), real(at, data))[1]
    b.mirror.start()
    assert writes and min(writes) >= 64


def test_lost_and_noisy_answers_are_asked_for_again():
    b = Bench(noise=b"\xff\x00")
    b.mirror.start()
    b.line.lost = 2
    assert b.bus.get(1, "supply") == 50
    b.line.lost = 1
    assert b.mirror.look() is None and b.mirror.look() is not None


def test_a_silent_servo_and_a_strange_one():
    b = Bench()
    b.servos[1].loose = True
    with pytest.raises(dx.ServoError, match="servo 2 does not answer. Is its 5 V supply on"):
        b.mirror.start()
    b = Bench()
    b.servos[0].set("model", 1190)
    with pytest.raises(dx.ServoError, match="model 1190, not an XL330-M288-T"):
        b.mirror.start()
    assert b.servos[0].get("motor") == 0


def test_it_says_why_a_servo_has_switched_itself_off():
    b = Bench()
    b.mirror.start()
    b.servos[0].set("alarms", 0b100100)
    with pytest.raises(dx.ServoError, match="it is too hot.*and it was held back for too long"):
        b.mirror.start()


def test_something_in_the_way():
    b = Bench()
    b.mirror.start()
    b.servos[0].stuck_at = 2060.0
    with pytest.raises(dx.ServoError, match="19 degrees short"):
        b.mirror.turn(math.radians(20.0), 0.0)


def test_a_servo_that_refuses_a_value_says_so():
    b = Bench()
    b.servos[0].set("current limit", 300)
    with pytest.raises(dx.ServoError, match="servo 1: the value is over its own limit"):
        b.mirror.start()


def test_if_the_program_dies_the_servos_stop():
    b = Bench()
    b.mirror.start(watchdog=0.1)
    assert b.servos[0].get("watchdog") == 5
    b.mirror.order(math.radians(-50.0), 0.0)
    b.wait(0.02)
    b.line.angles()
    b.wait(10.0)
    b.line.angles()  # nobody has said a word for ten seconds
    assert b.servos[0].get("watchdog") == -1
    b.mirror.start()
    assert b.servos[0].get("watchdog") == 0 and b.mirror.turn(0.1, 0.0)[0] == pytest.approx(0.1, abs=dx.STEP)


def test_stop_lets_go_of_the_glass():
    b = Bench()
    b.mirror.start()
    b.mirror.close()
    assert [s.get("motor") for s in b.servos] == [0, 0] and b.line.closed


def test_new_numbers():
    b = Bench(FakeServo(1), FakeServo(1))
    with pytest.raises(dx.ServoError, match="Two with the same number talk at once"):
        dx.name_only(b.bus, 2)
    b = Bench(FakeServo(1))
    assert dx.name_only(b.bus, 2) == 1 and b.servos[0].get("id") == 2 and b.bus.there() == [2]
    assert dx.name_only(b.bus, 2) == 2
    b = Bench()
    assert b.bus.there() == [1, 2]
    with pytest.raises(dx.ServoError, match="plug in only the servo that is to become number 3. There are: 1, 2"):
        dx.name_only(b.bus, 3)
    with pytest.raises(ValueError, match="from 1 to 19"):
        dx.name_only(b.bus, 0)


# --- live ------------------------------------------------------------------------------------------------------------

def test_the_picture_is_drawn_for_where_the_glass_will_be():
    b = Bench(FakeServo(1), FakeServo(2))
    b.mirror.start()
    live = dx.Live(b.mirror, aside=False)
    assert live.at(b.time) is None  # nothing has been read yet
    live.send(math.radians(30.0), 0.0)
    worst = first = 0.0
    for _ in range(25):
        live.step()
        ahead = b.time + 0.010
        guess = live.at(ahead)
        b.wait(0.010)
        real = (b.line.angles()[0] - 2048) * dx.STEP
        worst, first = max(worst, abs(guess[0] - real)), max(first, abs(live.seen[1][0] - real))
    assert worst < 0.45 * first  # reading alone would be far behind
    assert live.at(b.time + 1.0)[0] == pytest.approx(math.radians(30.0), abs=dx.STEP)  # not past the goal


def test_the_time_of_a_reading_is_when_the_servos_were_asked():
    """The adapter keeps answers back for a while. That must not make them look fresher or older."""
    seen = []
    for back in (0.001, 0.016):
        b = Bench(FakeServo(1), FakeServo(2), keeps_back=back)
        b.mirror.start()
        b.time = 5.0
        when, _, _ = b.mirror.look()
        seen.append(when)
        assert b.time > when + back
    assert seen[0] == pytest.approx(seen[1]) and 5.0 < seen[0] < 5.005


def test_nobody_knows_where_a_silent_mirror_is():
    b = Bench()
    b.mirror.start()
    live = dx.Live(b.mirror, aside=False)
    live.step()
    assert live.at(b.time) is not None
    b.servos[1].loose = True
    for _ in range(4):
        live.step()
        b.wait(0.02)
    assert live.at(b.time) is None
    b.servos[1].loose = False
    live.step()
    assert live.at(b.time) is not None
    live.close()


def test_live_in_a_thread():
    line = FakeServoLine(__import__("time").monotonic, (FakeServo(1), FakeServo(2)))
    mirror = dx.ServoMirror(dx.Bus(line))
    mirror.start()
    live = dx.Live(mirror)
    live.send(0.2, 0.1)
    until = mirror.bus.clock() + 5.0
    while mirror.bus.clock() < until and (live.at(mirror.bus.clock()) or (0.0, 0.0))[0] < 0.19:
        mirror.bus.wait(0.005)
    assert live.at(mirror.bus.clock()) == pytest.approx((0.2, 0.1), abs=0.01)
    live.close()
    assert line.closed and not live._thread.is_alive()


def test_over_a_real_serial_port_of_this_computer():
    """A pseudo terminal instead of the USB adapter: same system calls, same driver."""
    ours, theirs = pty.openpty()
    tty.setraw(ours)
    port = dx.open_line(os.ttyname(theirs), 57600)
    try:
        port.write(dx.packet(1, dx.PING))
        assert os.read(ours, 64) == h("FF FF FD 00 01 03 00 01 19 4E")
        os.write(ours, h("FF FF FD 00 01 07 00 55 00 B0 04 2E") + dx.crc(
            h("FF FF FD 00 01 07 00 55 00 B0 04 2E")).to_bytes(2, "little"))
        heard = bytearray()
        for _ in range(200):
            heard += port.read()
            if len(heard) >= 14:
                break
            __import__("time").sleep(0.005)
        assert int.from_bytes(dx.packets(heard)[0].data[1:3], "little") == dx.XL330_M288
    finally:
        port.close()
        os.close(ours)
        os.close(theirs)
