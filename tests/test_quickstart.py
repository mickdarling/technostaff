"""The one-page instructions: every command exists, and every number is the one the program starts with."""

import math
import re
import shlex
from pathlib import Path

import pytest

from demos import living_room_demo as demo
from demos.gear import MadeUpGear
from mapping.adapters import models
from mapping.webcam_eye_tracker import TRACKERS
from procurement import tiers
from runtime.demo_rig import SEATED, TIERS, UNMEASURED, DemoRig

ROOT = Path(__file__).resolve().parent.parent
PAGE = (ROOT / "docs" / "WEEKEND_DEMO_QUICKSTART.md").read_text()
RIG = DemoRig.for_tier("small")
MARK = TIERS["small"].mark
COMMANDS = re.findall(r"^python -m demos\.living_room_demo (.+?)(?:\s+#.*)?$", PAGE, re.M)


def test_it_is_one_page():
    assert len(PAGE.splitlines()) < 100 and len(PAGE.split()) < 1100


@pytest.mark.parametrize("words", COMMANDS)
def test_every_command_is_one_the_program_knows(words):
    demo.parser().parse_args(shlex.split(words))


def test_commands_named_in_the_text_exist_too():
    known = set(re.findall(r"^    python -m demos\.living_room_demo (\w+)", demo.__doc__, re.M))
    assert {"align", "check", "stand", "run", "new", "doctor"} <= {c.split()[0] for c in COMMANDS} <= known
    assert {"lag", "tags", "scan", "foveate"} <= {w for w in re.findall(r"`(\w+)`", PAGE)} & known
    demo.parser().parse_args(["run", "--film", "demo.mp4"])
    demo.parser().parse_args(["run", "--everybody"])
    demo.parser().parse_args(["--display", "1", "doctor"])


def test_the_commands_work_in_the_order_given(tmp_path):
    """What follows ``new`` is played in a made-up room, with these very places, in test_living_room_demo."""
    file, heard = tmp_path / "room.json", []
    order = [c.split()[0] for c in COMMANDS]
    assert order.index("new") < order.index("doctor") < order.index("align") < order.index("check")
    assert order.index("check") < order.index("stand") < order.index("run")
    words = next(c for c in COMMANDS if c.startswith("new"))
    assert demo.main(["--rig", str(file), *shlex.split(words)], MadeUpGear(RIG), heard.append) == 0, heard
    assert DemoRig.load(file) == RIG
    played = (ROOT / "tests" / "test_living_room_demo.py").read_text()
    assert all(spot in played for spot in re.findall(r"--at (\S+)", PAGE))


def test_the_places_are_the_starting_values():
    wide, high = RIG.picture
    assert f"{wide:.2f} m apart across and {high:.2f} m up" in PAGE and f"picture {wide:.2f} × {high:.2f} m" in PAGE
    assert f"lower two {MARK:.2f} m above the floor" in PAGE and f"{MARK + high:.2f} m  ─" in PAGE
    assert f"both diagonals are {math.hypot(wide, high):.2f} m" in PAGE
    assert f"lens {RIG.lens[1]:.2f} m from the wall and {MARK + RIG.lens[2]:.2f} m above the floor" in PAGE
    right, out, up = RIG.eye_camera["at"]
    assert right == RIG.lens[0] == wide / 2  # under the middle of the picture
    assert f"{out:.2f} m in front of the wall" in PAGE and f"webcam {MARK + up:.2f} m" in PAGE
    assert f"{RIG.sofa[1]:.2f} m" in PAGE and f"◉ {SEATED:.2f} m" in PAGE
    assert f"allowing {1e3 * UNMEASURED:.0f} ms" in PAGE


def test_the_places_to_stand_are_behind_the_projector_and_at_eye_height():
    stand = shlex.split(next(c for c in COMMANDS if c.startswith("stand")))
    for spot in demo.places(stand[2::2], RIG):
        assert -spot[1] > RIG.lens[1] + 0.3 and spot[2] + MARK == pytest.approx(1.60)
    assert f"eyes {1.60:.2f} m above the floor" in PAGE


def test_other_figures():
    assert f"**${tiers.cost('small'):,.0f}**" in (ROOT / "README.md").read_text()
    assert f"${tiers.cost('small'):,.0f}" in PAGE
    assert f"finds you {1e3 * TRACKERS['webcam 60'].late:.0f} ms late" in PAGE
    assert f"{models.MODELS['yunet'].size / 1e6:.1f} MB" in PAGE
    assert {"webcam", "global shutter", "infrared"} <= set(TRACKERS)
    assert TRACKERS["webcam"].rate == 30.0


def test_the_webcam_does_not_stand_in_the_light_nor_the_projector_in_its_view():
    """Side view: the light's lower edge passes over the webcam, and the webcam looks over the projector."""
    lens, (_, out, up) = RIG.lens, RIG.eye_camera["at"]
    edge = -0.04 * RIG.picture[1]
    over_camera = edge + (lens[2] - edge) * out / lens[1]
    assert over_camera - up > 0.08
    share = (lens[1] - out) / (RIG.sofa[1] - out)
    assert up + share * (RIG.sofa[2] - up) - lens[2] > 0.15
