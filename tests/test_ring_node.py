"""The camera ring's program: the same C that goes into the ring, with eight simulated distance sensors."""

import json
import random
import re
import shutil
import struct
import subprocess
from collections import deque
from pathlib import Path

import pytest

from hardware.electrical import boards
from runtime import firmware, link, ring_node
from runtime.board import Board
from runtime.ring_node import RingNode
from tests.strict_c import STRICT

ROOT = Path(__file__).resolve().parents[1]
SOURCE = ROOT / "firmware" / "ring_node"
SET = {name: value for name, (value, _) in ring_node.settings().items()}


class Listener:
    """Collects the frames of both lines."""

    def __init__(self, node: RingNode):
        self.node, self.interlock, self.computer = node, link.Reader(), link.Reader()
        self.answered, self.nearest_mm = 0, 0
        self.nodes: list[tuple[int, int, int]] = []  # when, how many answered, nearest in mm
        self.ring: link.RingReport | None = None
        self.motion: list[tuple] = []

    def tick(self, n: int = 1, command: bytes = b"", motion=None) -> "Listener":
        for _ in range(n):
            to_interlock, to_computer = self.node.tick(command, motion)
            command, motion = b"", None
            for kind, p in self.interlock.feed(to_interlock):
                assert kind == link.NODE
                _, self.answered, self.nearest_mm = struct.unpack("<BBH", p)
                self.nodes.append((self.node.now, self.answered, self.nearest_mm))
            for kind, p in self.computer.feed(to_computer):
                if kind == link.RING:
                    self.ring = link.read_ring(p)
                else:
                    assert kind == link.MOTION
                    self.motion.append(link.read_motion(p))
        return self

    def until(self, test, most: int = 5000) -> int:
        for n in range(most):
            if test(self):
                return n
            self.tick()
        raise AssertionError(f"{self.answered} answered, {self.ring}")


def running(**options) -> Listener:
    ring = Listener(RingNode(quick=True, **options))
    ring.until(lambda r: r.answered == 8)
    return ring.tick(200)


# --- one reading ----------------------------------------------------------------------------------------------

CLEAR = (0, 255, 0)


def _reading(*zones):
    return [*zones, *[CLEAR] * (16 - len(zones))]


def test_the_nearest_good_target_counts():
    assert ring_node.nearest(_reading()) == (4000, 0)
    assert ring_node.nearest(_reading((1, 5, 1800), (1, 9, 900), (1, 6, 2500))) == (900, 0)
    assert ring_node.nearest(_reading((0, 5, 300))) == (4000, 0)  # no target in that zone, whatever the number says
    assert ring_node.nearest(_reading((1, 5, -12))) == (0, 0)  # closer than the sensor can measure


@pytest.mark.parametrize("status", [0, 1, 2, 3, 4, 7, 8, 10, 11, 12, 13, 77])
def test_a_doubtful_target_counts_when_it_stays(status):
    distance, doubt = ring_node.nearest(_reading(CLEAR, (1, status, 400)))
    assert (distance, doubt) == (4000, 0b10)
    assert ring_node.nearest(_reading(CLEAR, (1, status, 410)), doubt) == (410, 0b10)
    assert ring_node.nearest(_reading((1, status, 410)), doubt) == (4000, 0b01)  # somewhere else: begins again


# --- a normal day ----------------------------------------------------------------------------------------------

def test_all_eight_are_up_before_linux_is():
    ring = Listener(RingNode())
    n = ring.until(lambda r: r.answered == 8, 30000)
    assert 8 * ring_node.start_s() < n / 1000 < 8 * ring_node.start_s() + 0.2 < 20
    assert ring.node.host.resets == 8 and ring.ring.loads == 8
    ring.tick(3000)
    assert all(count == 8 for _, count, _ in ring.nodes[-140:])
    assert ring.ring.nearest_m == (2.5,) * 8 and ring.ring.silent == [] and ring.ring.loads == 8
    gaps = {b[0] - a[0] for a, b in zip(ring.nodes, ring.nodes[1:])}
    assert gaps == {SET["SEND_MS"]}


@pytest.mark.parametrize("sensor", [0, 3, 7])
def test_somebody_who_steps_near_is_reported_in_time(sensor):
    """The issue asks for 40 ms from a reading. This counts from the step itself, the wait for a reading included."""
    ring, worst = running(), 0
    for phase in range(0, 67, 9):
        ring.tick(200 + phase)
        ring.node.distance_m[sensor] = 0.4
        worst = max(worst, ring.until(lambda r: r.nearest_mm == 400))
        ring.node.distance_m[sensor] = 2.5
    assert 40 < worst <= SET["PERIOD_MS"] + SET["SEND_MS"]


def test_nothing_in_sight_reads_as_four_metres():
    ring = running(distance_m=[9.0] * 8)
    assert ring.nearest_mm == 4000 and ring.answered == 8


# --- sensors that fail ----------------------------------------------------------------------------------------

@pytest.mark.parametrize("how", ["absent", "mute"])
def test_a_silent_sensor_is_missed_at_once_and_comes_back(how):
    ring = running()
    getattr(ring.node, how).add(2)
    assert ring.until(lambda r: r.answered == 7) <= SET["FRESH_MS"] + SET["SEND_MS"]
    ring.tick(100)
    assert ring.ring.silent == [2] and ring.ring.nearest_m[3] == 2.5
    ring.tick(3000)
    assert all(count < 8 for t, count, _ in ring.nodes if t > ring.node.now - 2900)
    getattr(ring.node, how).clear()
    ring.until(lambda r: r.answered == 8, SET["RETRY_MOST_MS"])
    ring.tick(500)
    assert ring.answered == 8


def test_loading_one_sensor_again_does_not_start_a_chain():
    """While one sensor loads for two seconds nobody asks the others, and that silence is not their fault."""
    ring = running()
    ring.node.host.start_us[4] = 2_300_000
    ring.node.mute.add(4)
    ring.tick(600)
    ring.node.mute.clear()
    ring.until(lambda r: r.answered == 8, 8000)
    ring.tick(2000)
    assert ring.answered == 8 and ring.ring.loads == 9  # eight at the start, one again


def test_a_dead_sensor_is_tried_less_and_less_often():
    ring = running()
    ring.node.absent.add(6)
    ring.tick(130_000)
    assert 8 < ring.ring.loads <= 8 + 10
    assert ring.answered == 7


def test_a_sensor_core_that_hangs_is_noticed_and_restarted():
    ring = running()
    ring.node.stalled = True
    ring.tick(SET["FRESH_MS"] + SET["SEND_MS"] + 1)
    assert ring.answered == 0
    ring.tick(SET["STALL_MS"])
    fed = ring.node.host.fed
    ring.tick(300)
    assert ring.node.host.fed == fed  # the watchdog, set to 200 ms, restarts the processor


def test_eight_never_covers_an_old_reading():
    """People walk about and sensors fail at random. Whenever the frame says eight, its distance is a recent truth."""
    rng = random.Random(5)
    ring = running()
    past = deque(maxlen=SET["PERIOD_MS"] + SET["FRESH_MS"] + SET["SEND_MS"] + 3)
    checked = 0
    for _ in range(40_000):
        if rng.random() < 0.02:
            ring.node.distance_m[rng.randrange(8)] = rng.choice((0.3, 0.8, 1.5, 2.5, 3.9))
        if rng.random() < 0.0004:
            rng.choice((ring.node.absent, ring.node.mute)).symmetric_difference_update({rng.randrange(8)})
        if rng.random() < 0.0006:
            ring.node.absent.clear()
            ring.node.mute.clear()
        past.append(tuple(round(1000 * d) for d in ring.node.distance_m))
        before = len(ring.nodes)
        ring.tick()
        if len(ring.nodes) > before and ring.answered == 8:
            seen = [set(column) for column in zip(*past)]  # for each sensor, what it can have seen
            assert any(ring.nearest_mm in s for s in seen)
            assert ring.nearest_mm <= min(max(s) for s in seen)
            checked += 1
    assert checked > 300


def test_the_clock_may_wrap():
    ring = running(first_ms=2**32 - 1500)
    ring.tick(4000)
    assert ring.answered == 8 and ring.ring.loads == 8


# --- lamps and motion -----------------------------------------------------------------------------------------

def test_lamps_burn_only_while_the_computer_asks():
    ring = running()
    assert ring.node.host.lamps == 0
    ring.tick(1, link.lamps(1, 40))
    assert ring.node.host.lamps == 40
    ring.tick(SET["LAMP_MS"] - 1)
    assert ring.node.host.lamps == 40
    ring.tick(1)
    assert ring.node.host.lamps == 0
    ring.tick(1, link.lamps(2, 100))
    assert ring.node.host.lamps == SET["LAMP_MOST"]
    ring.tick(1, link.lamps(3, 0))
    assert ring.node.host.lamps == 0
    damaged = bytearray(link.lamps(4, 50))
    damaged[4] ^= 1
    ring.tick(1, bytes(damaged))
    assert ring.node.host.lamps == 0


def test_loading_a_sensor_holds_up_neither_lamps_nor_motion():
    ring = Listener(RingNode())  # sixteen seconds of loading ahead
    ring.tick(100, link.lamps(0, 30))
    count = 0
    for ms in range(1000):
        sample = [(ms * 1000, (100, -200, 300), (0, 0, 8197))] if ms % 5 < 2 else None  # 400 a second
        count += bool(sample)
        ring.tick(1, motion=sample)
    assert ring.node.host.lamps == 0 and ring.answered < 8
    assert len(ring.motion) == count == 400
    at_us, turning, pull = ring.motion[0]
    assert at_us == 0 and turning[1] == pytest.approx(-0.0611, abs=1e-4) and pull[2] == pytest.approx(9.81, abs=0.01)


def test_the_line_to_the_computer_has_room():
    """416 motion samples and 20 reports a second, ten bits for each byte."""
    motion = len(link.frame(link.MOTION, bytes(17)))
    report = len(link.frame(link.RING, bytes(20)))
    assert 10 * (416 * motion + 20 * report) < 0.5 * link.BAUD


# --- both programs together -----------------------------------------------------------------------------------

def test_the_interlock_goes_dark_when_the_ring_sees_somebody():
    """Two C programs, joined by their own frames: from the step to the order to go dark."""
    node = RingNode(quick=True)
    board = Board(ring=node)
    board.projector.boot_ms = 60
    mask = 0

    def tick(n=1):
        nonlocal mask
        for _ in range(n):
            if board.now % 16 == 0:
                mask += 1
            if board.status and board.now % 5 == 0:
                board.to_board += link.heartbeat(board.now, board.status.challenge, mask, 0.03)
            if board.status:
                board.projector.lit = board.status.outs["light_ok"]
            board.tick()

    board.key = "run"
    tick(1500)
    board.key = "arm"
    for _ in range(5000):
        if board.program.state == "lit":
            break
        tick()
    tick(100)
    assert board.light
    for phase in range(0, 66, 13):
        tick(700 + phase)
        assert board.light
        node.distance_m[5] = 0.5
        for ms in range(300):
            if not board.program.out.light_ok:
                break
            tick()
        assert ms <= SET["PERIOD_MS"] + SET["SEND_MS"] + 3
        node.distance_m[5] = 2.5
        tick(700)
    node.mute.add(1)  # one sensor stops: the same as nobody watching
    tick(SET["FRESH_MS"] + SET["SEND_MS"] + firmware.settings()["node_ms"]["usual"] + 3)
    assert not board.program.out.light_ok and board.program.hold == "node"


# --- the bus, the chip and the page ---------------------------------------------------------------------------

def test_sixteen_zones_fit_the_bus_and_sixty_four_do_not():
    assert ring_node.reading_bytes(16) == 124 and ring_node.reading_bytes(64) == 316
    assert ring_node.bus_share(16) < 0.4 and ring_node.bus_share(64) > 0.8


def _compile(tmp_path, *arguments):
    done = subprocess.run([shutil.which("cc"), *arguments], capture_output=True, text=True, cwd=tmp_path)
    assert done.returncode == 0, done.stderr
    return done


@pytest.mark.parametrize("feet", [0, ring_node.FEET])
def test_compiles_without_a_single_warning(tmp_path, feet):
    for name in ring_node.LOGIC:
        _compile(tmp_path, "-std=c99", *STRICT, f"-DRING_FEET={feet}u", "-c", str(SOURCE / name), "-o", "x.o")


@pytest.mark.parametrize("feet", [0, ring_node.FEET])
def test_no_undefined_behaviour_under_random_input(tmp_path, feet):
    _compile(tmp_path, "-std=c99", "-g", "-O1", "-fsanitize=undefined,address", "-fno-sanitize-recover=all", "-I",
             str(SOURCE), f"-DRING_FEET={feet}u", str(SOURCE / "ring.c"), str(SOURCE / "../interlock_mcu/link.c"),
             str(ROOT / "tests" / "fuzz_ring.c"), "-o", "fuzz")
    done = subprocess.run([str(tmp_path / "fuzz")], capture_output=True, text=True, timeout=300)
    assert done.returncode == 0, done.stdout + done.stderr[-2000:]
    counts = json.loads(done.stdout)
    assert counts["frames"] == 10_000 and counts["all"] > 1000


def test_the_port_uses_the_pins_of_the_board():
    """Each net of the ring board against the pin the port drives, by the module maker's table."""
    port = (SOURCE / "port_rp2040" / "port.c").read_text()
    chip = dict(zip("D0 D1 D2 D3 D4 D5 D6 D7 D8 D9 D10".split(), (26, 27, 28, 29, 6, 7, 0, 1, 2, 4, 3)))
    nets = {"IR_PWM": "PIN_LAMPS", "TOF_RST": "PIN_BUS_RESET", "IMU_TX": "PIN_IMU_TX", "IMU_CS": "PIN_IMU_CS",
            "NODE_SDA": "PIN_SDA", "NODE_SCL": "PIN_SCL", "NODE_TX": "PIN_NODE_TX", "NODE_RX": "PIN_NODE_RX",
            "IMU_SCK": "PIN_IMU_SCK", "IMU_MISO": "PIN_IMU_MISO", "IMU_MOSI": "PIN_IMU_MOSI"}
    for label, net in boards.BOARDS["ring"].components["U1"].pins.items():
        if label in chip:
            assert re.search(rf"{nets.pop(net)} = {chip[label]},? +/\* {label}\b", port), (label, net)
    assert not nets


def test_the_drivers_block_sizes_are_the_ones_used_here():
    """The port switches off every result of ST's driver that reading_bytes() does not count."""
    text = (SOURCE / "port_rp2040" / "platform.h").read_text()
    assert set(re.findall(r"#define VL53L5CX_DISABLE_(\w+)", text)) == {
        "AMBIENT_PER_SPAD", "NB_SPADS_ENABLED", "SIGNAL_PER_SPAD", "RANGE_SIGMA_MM", "REFLECTANCE_PERCENT",
        "MOTION_INDICATOR"}


def test_the_page_quotes_the_settings_and_the_sums():
    page = (SOURCE / "README.md").read_text()
    for name, (value, text) in ring_node.settings().items():
        assert f"| `{name}` | {value:,} | {text[0].upper() + text[1:]} |" in page, name
    assert f"{100 * ring_node.bus_share(16):.0f}%" in page and f"{100 * ring_node.bus_share(64):.0f}%" in page
    assert f"{8 * ring_node.start_s():.0f} seconds" in page and "never run" in page
    every = ring_node.SENSORS + ring_node.FEET
    assert f"all thirteen need {100 * ring_node.bus_share(sensors=every):.0f}% of the bus, and are ready after " \
           f"{every * ring_node.start_s():.0f} seconds" in page and every == 13
