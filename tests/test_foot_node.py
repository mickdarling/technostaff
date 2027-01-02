"""The ring node's floor watch (#101): the same C that goes into the ring, fed by the rays of ``sim/foot_watch.py``."""

import math
import random
from pathlib import Path

import pytest

from runtime import link, ring_node
from runtime.board import Board
from runtime.ring_node import EMPTY_FLOOR, FEET, SENSORS, RingNode
from sim import foot_watch as fw

ROOT = Path(__file__).resolve().parents[1]
SET = {name: value for name, (value, _) in ring_node.settings().items()}
FAR = 4000
WAY = fw.CHOSEN


def test_the_table_is_the_one_the_study_makes():
    """If this fails: python3 -m sim.foot_watch > firmware/ring_node/feet.h"""
    assert (ROOT / "firmware/ring_node/feet.h").read_text() == fw.c_table()


def test_the_ring_node_keeps_the_study_s_rules():
    assert FEET == len(WAY.sensors) and len(EMPTY_FLOOR) == fw.ZONES**2
    assert SET["FOOT_MARGIN_MM"] == round(1000 * fw.MARGIN) and SET["FOOT_AHEAD_MM"] == round(1000 * fw.AHEAD)
    first = sorted(round(z.calm, 4) for z in WAY.watching[0])
    assert all(sorted(round(z.calm, 4) for z in zones) == first for zones in WAY.watching), \
        "the floor and the dock are round, so one table serves every sensor"


def test_the_empty_floor_is_nobody():
    assert ring_node.foot(EMPTY_FLOOR) == (FAR, 0)
    just = [(t, s, mm - SET["FOOT_MARGIN_MM"] + 1) for t, s, mm in EMPTY_FLOOR]
    assert ring_node.foot(just)[0] == FAR  # a rug, or a low box, is not somebody


@pytest.mark.parametrize("zone", [0, 6, 15])
@pytest.mark.parametrize("nothing", [(0, 0, 0), (1, 255, 1600)], ids=["no target", "no valid range"])
def test_a_zone_that_does_not_see_the_floor_counts_as_somebody(zone, nothing):
    """There is always a floor to see. One empty reading may be chance; two running are a covered window."""
    hidden = list(EMPTY_FLOOR)
    hidden[zone] = nothing
    once = ring_node.foot(hidden)
    assert once == (FAR, 1 << zone)
    assert ring_node.foot(hidden, once[1]) == (0, 1 << zone)
    assert ring_node.foot(EMPTY_FLOOR, once[1]) == (FAR, 0)  # and the floor is back


@pytest.mark.parametrize("zone", [0, 7, 15])
def test_a_floor_that_is_too_far_means_the_staff_is_not_in_its_dock(zone):
    farther = list(EMPTY_FLOOR)
    t, s, mm = farther[zone]
    farther[zone] = (t, s, mm + SET["FOOT_SLACK_MM"] + 1)
    assert ring_node.foot(farther)[0] == 0
    farther[zone] = (t, s, mm + SET["FOOT_SLACK_MM"])
    assert ring_node.foot(farther)[0] == FAR


def test_a_doubtful_zone_counts_only_when_it_stays():
    near = list(EMPTY_FLOOR)
    near[12] = (1, 4, 600)
    got, doubt = ring_node.foot(near)
    assert got == FAR and doubt == 1 << 12
    assert ring_node.foot(near, doubt)[0] < FAR


def _borderline(zones: list[list[tuple[int, int, int]]]) -> bool:
    return any(abs(mm + SET["FOOT_MARGIN_MM"] - empty) <= 2 for row in zones
               for (_, _, mm), (_, _, empty) in zip(row, EMPTY_FLOOR) if mm)


def test_the_c_program_reports_what_the_study_finds():
    """For bodies all round the staff, the ring node's C and the study agree to 3 mm."""
    rng, tried = random.Random(101), 0
    for body in (*fw.BODIES, *fw.RESTING, fw.standing()):
        for _ in range(12):
            r, a = rng.uniform(0.1, 1.1), rng.uniform(0.0, 2.0 * math.pi)
            who = fw.Placed(body, r * math.cos(a), r * math.sin(a), rng.uniform(0.0, 360.0))
            if not fw.fits(who):
                continue
            zones = fw.readings(WAY, who)
            if _borderline(zones):
                continue
            tried += 1
            study = fw.found(WAY, who)
            c = min(ring_node.foot(row)[0] for row in zones)
            if math.isinf(study):
                assert c == FAR, (body.name, who)
            else:
                assert abs(c - 1000 * study) <= 3, (body.name, who, c, study)
    assert tried > 50


# --- the whole chain: sensors, ring node, interlock -------------------------------------------------------------

class Staff:
    """A board with its interlock, and a ring node with the seven sensors of the floor watch."""

    def __init__(self):
        self.node = RingNode(quick=True, feet=FEET)
        self.board = Board(ring=self.node)
        self.board.projector.boot_ms = 60
        self.mask = 0
        self.board.key = "run"
        self.tick(1500)
        self.board.key = "arm"
        for _ in range(8000):
            if self.board.program.state == "lit":
                break
            self.tick()
        self.tick(100)

    def tick(self, n: int = 1) -> None:
        board = self.board
        for _ in range(n):
            if board.now % 16 == 0:
                self.mask += 1
            if board.status and board.now % 5 == 0:
                board.to_board += link.heartbeat(board.now, board.status.challenge, self.mask, 0.03)
            if board.status:
                board.projector.lit = board.status.outs["light_ok"]
            board.tick()

    def lit(self) -> None:
        """Until the projector shows light again."""
        for _ in range(5000):
            if self.board.light:
                return
            self.tick()
        raise AssertionError(f"still dark: {self.board.program.hold}")

    def dark_within(self, ms: int) -> int:
        for n in range(ms):
            if not self.board.program.out.light_ok:
                return n
            self.tick()
        raise AssertionError("still lit")

    def comes(self, who: fw.Placed | None) -> None:
        self.node.floor = dict(enumerate(fw.readings(WAY, who))) if who else {}


@pytest.fixture(scope="module")
def staff():
    return Staff()


@pytest.mark.parametrize("body, x, y, heading", [(fw.child(0.30), 0.30, 0.10, 200.0), (fw.cat(0.20), -0.25, 0.20, 0.0),
                                                 (fw.cat(0.30), 0.05, -0.45, 90.0)],
                         ids=["child", "cat", "another cat"])
def test_a_child_or_a_cat_beside_the_staff_puts_the_light_out(staff, body, x, y, heading):
    """The second box of #101: two C programs, joined by their own frames."""
    staff.lit()
    staff.comes(fw.Placed(body, x, y, heading))
    took = staff.dark_within(400)
    assert took <= SET["PERIOD_MS"] * (SENSORS + FEET) // 4 + SET["SEND_MS"] + 50
    assert staff.board.program.hold == "near"
    staff.comes(None)
    staff.lit()  # it lights again once they have gone


def test_somebody_a_step_away_keeps_the_light(staff):
    staff.lit()
    staff.comes(fw.Placed(fw.standing(), 1.0, 0.0, 0.0))
    staff.tick(600)
    assert staff.board.program.out.light_ok
    staff.comes(None)


def test_a_silent_sensor_of_the_floor_watch_counts_as_somebody():
    staff = Staff()
    staff.lit()
    staff.node.mute.add(SENSORS + 2)
    staff.dark_within(SET["FRESH_MS"] + SET["SEND_MS"] + 200)
    assert staff.board.program.hold == "near"


def test_a_covered_window_of_the_floor_watch_puts_the_light_out():
    staff = Staff()
    staff.lit()
    staff.node.floor = {3: [(0, 255, 0)] * 16}  # tape over one of the seven
    assert staff.dark_within(400) <= 2 * SET["PERIOD_MS"] + SET["SEND_MS"] + 50
    assert staff.board.program.hold == "near"


def test_a_window_covered_from_the_start_is_never_good_news():
    """Not even for the first reading after the sensor has started."""
    node, reader, told = RingNode(quick=True, feet=FEET, floor={1: [(0, 255, 0)] * 16}), link.Reader(), []
    for _ in range(1500):
        for _, p in reader.feed(node.tick()[0]):
            told.append(int.from_bytes(p[2:4], "little"))
    assert len(told) > 50 and set(told) == {0}


def test_lifted_out_of_the_dock_it_goes_dark():
    staff = Staff()
    staff.lit()
    staff.node.floor = {k: [(t, s, mm + 400) for t, s, mm in EMPTY_FLOOR] for k in range(FEET)}
    staff.dark_within(400)
    assert staff.board.program.hold == "near"


def test_the_first_crown_knows_nothing_of_them():
    """Built without them, the node is what it was: eight sensors, and the same frames."""
    plain = RingNode(quick=True)
    assert plain.feet == 0 and len(plain.host.start_us) == SENSORS
