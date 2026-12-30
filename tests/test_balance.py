"""The legless staff: its weight, how it falls, what would catch it, and what a flywheel does."""

import json
import math
import xml.etree.ElementTree as ET
from pathlib import Path

import pytest

from cad import weights
from cad.assembly import dims
from sim import balance as b
from sim.__main__ import main
from sim.demo import finite, rounded
from sim.solve import solve_linear
from sim.trades import shaft_mode_hz
from tests.near import difference

REPORT = json.loads((Path(__file__).resolve().parent.parent / "docs/figures/balance.json").read_text())
STAFF = b.Body()
OLD = b.Body(tuple(b.LEGGED.values()))
FIVE = math.radians(5.0)


def test_committed_numbers_match_the_code():
    assert difference(REPORT, json.loads(json.dumps(rounded(finite(b.report()))))) is None


# --- the staff and its dock -----------------------------------------------------------------------

def test_the_model_weighs_what_the_parts_list_weighs():
    listed = weights.carrying(weights.legless("balanced"))
    assert STAFF.mass == pytest.approx(listed["mass_kg"], abs=0.002)
    assert STAFF.cg == pytest.approx(listed["cg_m"], abs=0.002)
    assert OLD.mass == pytest.approx(weights.handling(weights.masses("balanced"))["mass_kg"], abs=0.002)
    foot = weights.weighed(weights.LEGLESS).values()
    kg = sum(m for m, _ in foot)
    assert b.FERRULE == (pytest.approx(kg, abs=0.001), pytest.approx(sum(m * z for m, z in foot) / kg, abs=0.001))
    assert b.DOCK == (pytest.approx(weights.dock()[0], abs=0.001), pytest.approx(weights.dock()[1], abs=0.001))
    d = dims()
    assert b.DOCK_RIM == pytest.approx(5e-4 * (d["dock_od"] - 8))  # the rubber ring's outside
    assert b.DOCK_FLOOR == pytest.approx(1e-3 * (d["dock_t"] + d["dock_mat"]), abs=1e-4)


def test_legless_numbers_mick_asked_for():
    assert 3.5 < STAFF.mass < 4.5
    assert STAFF.mass < 0.6 * OLD.mass
    assert STAFF.cg > OLD.cg + 0.3
    # The feet stood on the floor, so they never helped or hurt a fall.
    assert STAFF.topple == pytest.approx(OLD.topple, rel=0.03)


def test_inertia_of_a_plain_rod_and_a_point():
    rod = b.Body(((3.0, 0.5, 1.0),))
    assert rod.inertia == pytest.approx(3.0 / 3.0)  # m L^2 / 3 about its end
    assert rod.inertia_cg == pytest.approx(3.0 / 12.0)
    both = rod.plus(2.0, 1.5)
    assert both.mass == 5.0 and both.cg == pytest.approx((1.5 + 3.0) / 5.0)
    assert both.inertia == pytest.approx(1.0 + 4.5)


def test_dock_tips_when_the_weight_passes_its_rim():
    got = b.docked()
    # Lean the whole thing by that angle: its weight now stands exactly over the rim.
    a = math.radians(got["tip_angle_deg"])
    x = -b.DOCK_RIM * math.cos(a) + got["cg_m"] * math.sin(a)
    assert x == pytest.approx(0.0, abs=1e-9)
    assert got["push_to_tip_N"] * b.PUSH_AT == pytest.approx(got["mass_kg"] * b.G * b.DOCK_RIM)
    needed = b.dock_kg_for(30.0)
    assert b.docked(dock=(needed, 0.0))["push_to_tip_N"] == pytest.approx(30.0)


# --- falling and catching -------------------------------------------------------------------------

@pytest.mark.parametrize("degrees", [1.0, 5.0, 30.0])
def test_torque_is_m_g_h_sin(degrees):
    a = math.radians(degrees)
    assert b.lean_torque(STAFF, a) == pytest.approx(STAFF.mass * 9.81 * STAFF.cg * math.sin(a), rel=1e-3)
    assert b.hand_force(STAFF, a) * b.GRIP * math.cos(a) == pytest.approx(b.lean_torque(STAFF, a))


def test_old_staff_at_five_degrees():
    """The brief's own case, with today's weight: 6.9 kg, 5 degrees."""
    assert b.lean_torque(OLD, FIVE) == pytest.approx(6.93 * 9.81 * 0.564 * math.sin(FIVE), rel=0.01)


def test_a_small_lean_grows_as_the_formula_says():
    a, w, dt = 1e-4, 0.0, 1e-5
    for _ in range(int(0.5 / dt)):
        w += STAFF.topple * math.sin(a) / STAFF.inertia * dt
        a += w * dt
    assert a == pytest.approx(1e-4 * math.cosh(STAFF.rate * 0.5), rel=1e-3)


@pytest.mark.parametrize("lean, knock", [(5.0, 0.0), (0.0, 10.0), (5.0, 10.0), (2.0, 5.0)])
def test_catching_takes_the_spin_the_formula_says(lean, knock):
    """Step a real fall with a wheel that can fill up: enough spin catches it, a tenth less does not."""
    lean, spin = math.radians(lean), b.bump_spin(STAFF, knock)
    need = b.momentum_to_catch(STAFF, lean, spin)
    free = b.simulate_catch(STAFF, lean, spin)
    assert free["caught"]
    assert free["momentum"] == pytest.approx(need, rel=0.04)
    assert b.simulate_catch(STAFF, lean, spin, limit=1.03 * need)["caught"]
    assert not b.simulate_catch(STAFF, lean, spin, limit=0.90 * need)["caught"]


def test_a_stronger_motor_helps_only_so_far():
    needs = [b.momentum_to_catch(STAFF, FIVE, strength=k) for k in (1.2, 2.0, 5.0, 1000.0)]
    assert needs == sorted(needs, reverse=True)
    assert needs[-1] == pytest.approx(STAFF.inertia * STAFF.rate * FIVE, rel=1e-3)


def test_a_knock_adds_its_own_spin():
    assert b.bump_spin(STAFF, 10.0, 0.1) * STAFF.inertia == pytest.approx(1.5)  # 10 N x 0.1 s x 1.5 m


def test_a_steady_push_needs_a_lean_that_balances_it():
    lean = b.steady_push_lean(STAFF, 10.0)
    assert b.lean_torque(STAFF, lean) == pytest.approx(15.0)


@pytest.mark.parametrize("body", [STAFF, OLD, STAFF.plus(10.0, b.BALANCER_AT)])
def test_fall_keeps_its_energy(body):
    got = b.fall(body)
    assert got["joules"] == pytest.approx(body.topple * math.cos(FIVE), rel=2e-3)
    speed = got["head_m_s"] / b.TOP
    assert 0.5 * body.inertia * speed**2 == pytest.approx(got["joules"])
    assert 0.0 < got["cutoff_after"] < got["seconds"]


# --- wheels ---------------------------------------------------------------------------------------

def test_wheel_by_hand():
    w = b.Wheel("disc", 0.05, 0.01, 6000.0)
    kg = 7850 * math.pi * 0.05**2 * 0.01
    speed = 6000 * math.tau / 60
    assert w.kg == pytest.approx(kg)
    assert w.momentum == pytest.approx(0.5 * kg * 0.05**2 * speed)
    assert w.energy == pytest.approx(0.5 * w.momentum * speed)


def test_gyroscope_weight_scales_like_similar_wheels():
    """Same rim speed, twice the size: eight times the weight and sixteen times the spin."""
    small, large = b.Wheel("s", 0.03, 0.01, 8000.0), b.Wheel("l", 0.06, 0.02, 4000.0)
    assert large.kg / small.kg == pytest.approx(8) and large.momentum / small.momentum == pytest.approx(16)
    assert b.gyro_kg(16.0) / b.gyro_kg(1.0) == pytest.approx(8)
    have = REPORT["gyrubot"]["momentum"] * math.sin(b.SWING)
    assert b.gyro_kg(have) == pytest.approx(b.GYRUBOT["kg"], rel=1e-3)  # the robot itself, at its own size


def test_scissored_pair_pushes_in_one_plane_only():
    """Tip two opposite wheels opposite ways: the sideways parts cancel and 2 L sin(angle) is left."""
    w = b.WHEELS[1]
    a = b.SWING
    first = (w.momentum * math.sin(a), 0.0, w.momentum * math.cos(a))
    second = (w.momentum * math.sin(a), 0.0, -w.momentum * math.cos(a))
    total = [x + y for x, y in zip(first, second)]
    assert total[1:] == [0.0, pytest.approx(0.0)]
    assert b.pairs_needed(total[0], w) == pytest.approx(1.0)


def test_balancer_carries_itself():
    got = b.balancer()
    body = STAFF.plus(got["kg"], b.BALANCER_AT)
    need = b.momentum_to_catch(body, FIVE, b.bump_spin(body))
    assert got["momentum"] == pytest.approx(need, rel=1e-6)
    assert got["kg"] == pytest.approx(2 * b.gyro_kg(need), rel=1e-6)
    assert got["kg"] > 2 * STAFF.mass  # the honest answer


def test_reaction_wheel_pays_in_power():
    got = b.reaction_wheel(3.6, 14.0, rpm=3000.0, radius=0.06)
    assert got["rim_kg"] * 0.06**2 * 100 * math.pi == pytest.approx(3.6)
    assert got["peak_w"] == pytest.approx(14.0 * 100 * math.pi)


@pytest.mark.parametrize("strength", [2.0, 4.0])
def test_rolling_base_stops_under_an_upright_staff(strength):
    """Drive the foot toward the fall, then brake: it must end at rest, with the staff coming upright."""
    got = b.rolling_base(STAFF, strength=strength)
    lean, spin, x, v, dt = math.tan(FIVE), 0.0, 0.0, 0.0, 1e-5  # the small-angle fall
    steps = round(got["seconds"] / dt)
    for k in range(steps):
        a = got["accel"] if k < steps / 2 else -got["accel"]
        v += a * dt
        x += v * dt
        spin += (STAFF.rate**2 * (lean - a / b.G)) * dt
        lean += spin * dt
    assert x == pytest.approx(got["metres"], rel=1e-3)
    assert abs(v) < 1e-3 * got["accel"]
    assert abs(lean + spin / STAFF.rate) < 0.02 * FIVE  # what is left of the lean now dies away by itself
    assert got["force_N"] == pytest.approx((STAFF.mass + 3.0) * got["accel"])


def test_tipping_the_diverter_moves_the_picture():
    momentum = b.rim_momentum(0.2, 0.045, 3600)
    got = b.push_off_the_diverter(momentum)
    assert got["torque"] == pytest.approx(5.0 * momentum)  # gimbal rate times spin
    assert got["pixels"] == pytest.approx(math.radians(2.0) / math.radians(0.035), rel=0.02)
    assert got["most_momentum"] < 0.05 * b.momentum_to_catch(STAFF, FIVE, b.bump_spin(STAFF))


# --- the flywheel on a bending staff --------------------------------------------------------------

def test_rim_spin_and_energy_by_hand():
    omega = 3600 * math.tau / 60
    assert b.rim_momentum(0.3, 0.05, 3600) == pytest.approx(0.3 * 0.0025 * omega)
    assert b.rim_energy(0.3, 0.05, 3600) == pytest.approx(0.5 * 0.3 * 0.0025 * omega**2)
    table = REPORT["rims"]
    assert len(table) == 6
    assert min(r["1800"]["momentum"] for r in table.values()) == pytest.approx(0.0231, abs=1e-4)
    assert max(r["3600"]["momentum"] for r in table.values()) == pytest.approx(0.2827, abs=1e-4)


def test_bending_model_knows_the_staff_as_a_rigid_body():
    """Move it sideways and turn it: mass and inertia come back, and nothing bends."""
    mass, stiff = b.HELD.matrices()
    n = len(b.HELD.nodes)
    slide = [x for _ in range(n) for x in (1.0, 0.0)]
    turn = [x for z in b.HELD.nodes for x in (z, 1.0)]

    def energy(m, v):
        return sum(v[i] * m[i][j] * v[j] for i in range(2 * n) for j in range(2 * n))

    top = b.HELD.nodes[-1]
    lumps = [(m, min(z, top)) for m, z in b.HELD.lumps()]
    assert energy(mass, slide) == pytest.approx(STAFF.mass)
    assert energy(mass, turn) == pytest.approx(sum(m * z * z for m, z in lumps))
    assert energy(mass, turn) == pytest.approx(STAFF.inertia, rel=0.02)
    for v in (slide, turn):
        assert abs(energy(stiff, v)) < 1e-6 * abs(stiff[0][0])


def test_bending_model_against_a_textbook_cantilever():
    """Clamp the lower end, push the top: P L^3 / 3 E I and P L^2 / 2 E I."""
    beam = b.Beam(False, nodes=(0.0, 0.11, 0.3, 0.478, 0.65, 0.85, 1.016, 1.207, 1.3, 1.31, 1.32, 1.33, 1.335))
    _, stiff = beam.matrices()
    n = len(stiff)
    free = range(2, n)
    k = [[stiff[i][j].real for j in free] for i in free]
    force = [0.0] * len(k)
    force[-2] = 1.0
    x = solve_linear(k, force)
    length = beam.nodes[-1]
    assert x[-2] == pytest.approx(length**3 / (3 * b.EI_TUBE), rel=1e-6)
    assert x[-1] == pytest.approx(length**2 / (2 * b.EI_TUBE), rel=1e-6)


def test_parked_staff_rings_where_the_architecture_says():
    assert REPORT["modes"]["parked"][0] == pytest.approx(shaft_mode_hz(), rel=0.15)


@pytest.mark.parametrize("momentum", [0.17, 40.0])
def test_gyroscope_term_against_both_planes_at_once(momentum):
    """Solve the two planes of sway together, tied by the spinning rim, and compare."""
    hz, beam = 2.0, b.HELD
    plain = beam.dynamic(hz)
    n = len(plain)
    r = 2 * beam.at(b.RIM_AT) + 1
    w = math.tau * hz
    whole = [[0j] * (2 * n) for _ in range(2 * n)]
    for i in range(n):
        for j in range(n):
            whole[i][j] = whole[n + i][n + j] = plain[i][j]
    whole[r][n + r] += 1j * w * momentum  # tilting one way pushes the other way
    whole[n + r][r] -= 1j * w * momentum
    force = [0j] * (2 * n)
    force[2 * beam.at(b.GRIP)] = 1.0
    x = solve_linear(whole, force)
    head = 2 * beam.at(1.573) + 1
    one, other = x[head], x[n + head]
    longest = max(abs((one * math.cos(k * math.pi / 360) + other * math.sin(k * math.pi / 360)))
                  for k in range(360))
    assert beam.sway(hz, b.GRIP, momentum) == pytest.approx(longest, rel=1e-4)


def test_no_rim_in_the_brief_steadies_the_staff():
    for rim in REPORT["rims"].values():
        for rpm in ("1800", "3600"):
            assert max(abs(x) for x in rim[rpm]["less_sway_pct"].values()) < 0.03
    # The model is not blind: a hundred times more spin than any of them does steady it.
    assert b.steadier(40.0)["2"] > 5.0
    assert min(v for v in REPORT["to_halve"].values() if v) > 50.0


def test_halving_really_halves():
    momentum = b.momentum_to_halve(1.0)
    assert b.HELD.sway(1.0, b.GRIP, momentum) == pytest.approx(0.5 * b.HELD.sway(1.0, b.GRIP), rel=1e-3)


def test_shaking_limits_are_half_a_4k_pixel():
    tilt = b.shove_allowed(2.0) * b.HELD.sway(2.0, b.GRIP)
    # One frame of a 2 Hz swing at its fastest, against 0.35 degrees a second.
    assert tilt * math.tau * 2.0 == pytest.approx(math.radians(0.35), rel=0.01)
    e = b.unbalance_allowed(0.2, 1800.0, b.HELD)
    pull = 0.2 * e * (30 * math.tau) ** 2
    assert b.smear_of(pull * abs(b.HELD.head_tilt(30.0, b.RIM_AT)), 30.0) == pytest.approx(b.SMEAR_4K)
    assert b.unbalance_allowed(0.2, 3600.0, b.HELD, spin_up=True) < b.unbalance_allowed(0.2, 3600.0, b.HELD)


def test_balance_grades():
    """G2.5 means the weight's middle may move at 2.5 mm/s."""
    assert b.grade(3600, 2.5) * 3600 * math.tau / 60 == pytest.approx(2.5e-3)
    assert 1e6 * b.grade(3600, 6.3) < REPORT["unbalance_um"]["held"]["while spinning up"]


def test_tuned_damper_works_and_dead_weight_does_not():
    got = REPORT["tuned"]
    assert got["shake_left"] < 0.2 < 0.8 < got["dead_weight_left"]
    assert got["tuned_hz"] < got["mode_hz"]


def test_command_rebuilds_the_committed_figure(tmp_path, capsys):
    """If this fails, run: python3 -m sim balance --out docs/figures"""
    figures = Path(__file__).resolve().parent.parent / "docs/figures"
    assert main(["balance", "--out", str(tmp_path), "--tables"]) == 0
    assert capsys.readouterr().out.count("|---") > 5
    assert difference(json.loads((tmp_path / "balance.json").read_text()), REPORT) is None
    text = (tmp_path / "legless_staff.svg").read_text()
    assert ET.fromstring(text).tag.endswith("svg") and "nan" not in text
    assert len(text) == pytest.approx(len((figures / "legless_staff.svg").read_text()), rel=0.02)
