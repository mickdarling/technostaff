"""The fan in the open crown's neck: air gets through its two vents, light does not, and a dead fan does no harm."""

import json
from pathlib import Path

import pytest

from cad import assembly as asm
from cad import neck_vent as light
from cad import open_crown as crown
from cad.parts import solid, values
from hardware.electrical import harness
from hardware.electrical.boards import ALL, BOARDS
from runtime.mock import MockStaff
from runtime.thermal_power import LIMITS, PowerManager
from sim import neck_air as air
from sim import thermal_fin_crown as heat

SAVED = json.loads((Path(__file__).resolve().parent.parent / "cad/neck_vent.json").read_text(encoding="utf-8"))


# --- air --------------------------------------------------------------------------------------------------------

def test_the_vent_in_the_sums_is_the_drawn_one():
    v, a = values("crown_vent"), air.VENT
    assert a.ways == 2 * v.ways
    assert 1e3 * a.wide == pytest.approx(v.way_y[1] - v.way_y[0]) and 1e3 * a.tall == pytest.approx(v.way_h)
    assert [1e3 * x for x in a.legs] == pytest.approx([v.bend - v.face, v.oc_neck_od / 2 - v.bend])
    assert list(v.oc_fan) == [10, 30, 30] and v.fan_hole == 24


def test_as_much_of_it_is_open_as_the_sums_say():
    """Where the sleeves of the fan's screws stand in the channels."""
    v, part, step = values("crown_vent"), solid("crown_vent"), 0.5
    wide = v.way_y[1] - v.way_y[0]
    across = [v.way_y[0] + (k + 0.5) * step for k in range(int(wide / step))]
    up = [-18.0 + (k + 0.5) * step for k in range(int(36.0 / step))]
    free = sum(not part.contains((v.face + 0.6, y, z)) for y in across for z in up) * step * step
    assert free / (v.ways * v.way_h * step * len(across)) == pytest.approx(air.VENT.clear, abs=0.03)


@pytest.mark.parametrize("fan", air.FANS.values(), ids=lambda f: f.name)
def test_fan_and_way_agree(fan):
    flow = air.settles(fan)
    assert air.CLOSE * fan.pushes(flow) == pytest.approx(air.resists(flow), rel=1e-3)
    low, high = air.spread(fan)
    assert low < flow < high < air.CFM * fan.curve[-1][0]
    assert air.settles(fan, opening=air.REAR + air.FRONT) > flow  # the foam left out
    pressures = [fan.pushes(k * flow / 4) for k in range(9)]
    assert pressures == sorted(pressures, reverse=True) and fan.pushes(1.0) == 0.0


def test_more_air_is_cooler_and_a_louder_fan_moves_more():
    flows = [air.settles(air.FANS[k]) for k in ("quiet", "middle", "strong")]
    assert flows == sorted(flows) and heat.FAN == flows[0]
    rises = [heat.settled(heat.CHOSEN, vent=f)["air_K"] for f in (1e-4, *flows)]
    assert rises == sorted(rises, reverse=True)


def test_what_goes_into_the_moving_air_comes_out():
    """Everything the projector and its neighbours make leaves by the wall, by the lid, or with the air."""
    got = heat.settled(heat.CHOSEN, draught=0.0, vent=heat.FAN)
    made = heat.PROJECTOR + heat.LOWER_W + heat.FAN_W
    stream = 1007.0 * 1.19 * heat.FAN * got["below_K"]
    walls = sum(heat.WINDOWS * sum(heat.CHOSEN.outside(got[k], heat.ROOM, *z)) * got[k]
                for k, z in (("wall_K", (heat.LEDGE, heat.HIGH)), ("lower_wall_K", (0.0, heat.LEDGE))))
    lid = made - stream - walls
    assert 0.0 < lid / got["cradle_K"] / heat.LID < 9.0, "W/K for each m2 of lid, less than bare metal would pass"


def test_the_fan_is_worth_having_even_if_every_guess_is_wrong():
    low, _ = air.spread()
    easy = LIMITS["head"].easy
    assert heat.warmest_room(heat.CHOSEN, easy, vent=low, blown=6.0) > 25.0 > heat.warmest_room(heat.CHOSEN, easy) + 5.0


# --- light --------------------------------------------------------------------------------------------------------

def test_no_light_goes_straight_through():
    got = light.through(light.BLACK, False, 1500, 7)
    assert got["straight"] == 0 and got["share"] < 2e-3


def test_an_open_window_would_be_noticed(monkeypatch):
    """The same rays with the vent left out."""
    v = values("crown_vent")
    wall = light._triangles("crown_neck", -v.oc_vent_z[0], lambda p: max(c[0] for c in p) > v.face - 1
                            and min(abs(c[2]) for c in p) < 40)
    tree = light._boxed(wall)
    monkeypatch.setattr(light, "scene", lambda: tree)
    got = light.through(light.BLACK, False, 300, 7)
    assert got["straight"] > 20 and got["share"] > 0.1


def test_what_leaks_is_far_below_the_limit():
    """If this fails, run: python3 -m cad.neck_vent"""
    assert SAVED["light"] == pytest.approx(light.rooms_light())
    assert set(SAVED["vent"]) == set(light.KINDS)
    for name, r in SAVED["vent"].items():
        most = (r["share"] + 3 * r["error"]) / r["share"]
        assert r["straight"] == 0 and most * r["of_limit"] < 0.01, name
        assert most * r["whole_beam_of_limit"] < 1.0, f"{name}: even with the whole laser on the vent"


def test_gloss_and_scatter():
    assert light.gloss(1.0) == pytest.approx(0.04) and light.gloss(0.05) > 0.7
    rng = light.random.Random(3)
    up = [light.scattered((0.0, 0.0, 1.0), rng)[2] for _ in range(4000)]
    assert min(up) >= 0.0 and sum(up) / len(up) == pytest.approx(2 / 3, abs=0.01)


# --- it can be put together --------------------------------------------------------------------------------------

def _moved(part, x, z):
    return part.transform(((1.0, 0.0, 0.0, x), (0.0, 1.0, 0.0, 0.0), (0.0, 0.0, 1.0, z)))


def _slides(job):
    item, other, x, z = job
    return job, asm.overlap(_moved(crown.place(item), x, z), crown.place(other))


def test_vent_and_fan_go_in_past_the_projector_and_the_shelf_after_them(pool):
    """Down beside the projector, held 4.3 mm back, then outward into the window. Then the camera's shelf from above.

    Both vents are one item here. The rear one goes in first, into an empty neck, so only the fan is tried for both.
    """
    jobs = [("crown_fan", o, x, z) for o in ("projector", "module_clamps", "crown_cradle", "video_board")
            for x, z in ((-4.3, 25.0), (-4.3, 0.0), (-2.0, 0.0))]
    jobs += [(i, o, 0.0, z) for i in ("crown_shelf", "beam_camera") for o in ("crown_vents", "crown_fan", "projector")
             for z in (25.0, 8.0)]
    assert {j: round(v, 2) for j, v in pool.map(_slides, jobs, chunksize=3) if v > 0.01} == {}
    assert values("crown_vent").oc_neck_od / 2 - 0.1 - 4.3 < values("crown_neck").bore  # so its noses pass the bore


# --- wires and failure ---------------------------------------------------------------------------------------------

def test_the_fan_hangs_on_the_lasers_supply_and_gives_nothing_back():
    head = BOARDS["head"].components
    assert head["D3"].pins == {"A": "L5V", "K": "FAN_5V"}  # one way: not from the fan to the projector
    assert [r for r, c in head.items() if "FAN_5V" in c.pins.values()] == ["J10", "D3"]
    assert ALL["crown_fan"].components["X1"].pins == {"P": "FAN_5V", "N": "GND"}
    w = harness.CROWN_BY_ID["W52"]
    assert [n for n, _ in w.wires] == ["FAN_5V", "GND"] and w.length("crown") <= 140  # its own leads are 145 mm
    assert "W52" not in harness.BY_ID  # the closed head has none


def _after(hours: float, room: float, stuck: bool) -> float:
    staff = MockStaff()
    staff.room_c, b = room, staff.board
    b.head_c, b.fan_stuck, b.light, b.laser_v = room, stuck, True, 12.0
    for _ in range(round(3600 * hours)):
        staff._warm(1.0)
    return b.head_c


def _orders(head: float):
    return PowerManager().update(0.0, 0.1, {"computer": 50.0, "accelerator": 50.0, "spine": 35.0, "battery": 25.0,
                                            "head": head}, 15.0, 2.0, 0.0, 0.0)


@pytest.mark.parametrize("room", [18.0, 22.0, 26.0])
def test_with_its_fan_the_staff_never_dims_in_a_living_room(room):
    warm = _after(1.0, room, False)
    assert warm - room == pytest.approx(heat.settled(heat.CHOSEN, vent=heat.FAN)["air_K"], abs=0.2)
    assert _orders(warm).brightness == 1.0


def test_a_dead_fan_dims_the_picture_and_then_ends_it():
    """Nothing tells the staff that the fan has stopped. The thermometer does, and the picture is never just left on."""
    mild, hot = _orders(_after(1.0, 22.0, True)), _orders(_after(1.0, 28.0, True))
    assert mild.laser and 0.3 < mild.brightness < 0.8 and any("head" in why for why in mild.reasons)
    assert not hot.laser and "too hot" in hot.reasons
    rises = [_after(h, 22.0, True) for h in (0.02, 0.1, 0.3)]
    assert rises == sorted(rises) and rises[0] < LIMITS["head"].easy  # it has minutes, not seconds
