"""A staff without legs: carrying it, docking it, balancing it, and what a flywheel does for it.

Every derived number in docs/LEGLESS_STAFF.md is here or in ``cad.weights``:

1. the staff     weight, balance point and inertia with a ferrule instead of legs
2. the dock      what it takes to push over a staff parked in its weighted base
3. balancing     how much stored spin catches a lean or a bump, and what that weighs
4. falling       how long, how fast, how hard
5. the flywheel  a heavy rim on the spinning diverter: as a stabiliser, as a gyroscope to push
                 against, and as a source of vibration, on a small bending model of the staff

``python3 -m sim balance`` prints the numbers and draws the figures.
"""

from __future__ import annotations

import math
from dataclasses import dataclass, field
from functools import lru_cache

from .antimap import EyeCamera
from .holodeck import gen2_staff
from .solve import solve_linear
from .trades import MASSES, G

TURN = 2.0 * math.pi


# --- 1. the staff ---------------------------------------------------------------------------------

# The Balanced staff in docs/bom.csv with the ferrule: section -> (kg, height, length it is spread over).
# ``python3 -m cad.weights`` prints the first two; a test compares them.
SPREAD = {"head and pan stage": 0.20, "camera collar": 0.13, "compute bay": 0.20, "shaft tube": 1.318,
          "grip, switches, wiring": 0.90, "battery and safety bay": 0.43}
FERRULE = (0.101, 0.018)
LEGLESS = {name: (*MASSES[name], long) for name, long in SPREAD.items()} | {"ferrule and tip": (*FERRULE, 0.04)}
LEGGED = {name: (*MASSES[name], long) for name, long in SPREAD.items()} | {
    "foot and ballast": (*MASSES["foot and ballast"], 0.04)}
DOCK = (8.187, -0.005)  # kg, height of its centre above the staff's tip
DOCK_RIM, DOCK_FLOOR = 0.136, 0.0209  # m: outside of its rubber ring; floor below the staff's tip
GRIP = 1.207  # m, middle of the grip
TOP = 1.737  # m, roof of the head
PUSH_AT = 1.5  # m, shoulder height


@dataclass(frozen=True)
class Body:
    """The staff as a rigid upright rod on its tip."""

    parts: tuple[tuple[float, float, float], ...] = tuple(LEGLESS.values())

    @property
    def mass(self) -> float:
        return sum(m for m, _, _ in self.parts)

    @property
    def cg(self) -> float:
        return sum(m * z for m, z, _ in self.parts) / self.mass

    @property
    def inertia(self) -> float:
        """About a level axis through the tip, kg m2."""
        return sum(m * (z * z + s * s / 12.0) for m, z, s in self.parts)

    @property
    def inertia_cg(self) -> float:
        return self.inertia - self.mass * self.cg**2

    @property
    def topple(self) -> float:
        """Torque per radian of lean, N m."""
        return self.mass * G * self.cg

    @property
    def rate(self) -> float:
        """How fast a lean grows: it multiplies by e every 1/rate seconds."""
        return math.sqrt(self.topple / self.inertia)

    def plus(self, kg: float, height: float) -> Body:
        return Body((*self.parts, (kg, height, 0.0)))


def lean_torque(body: Body, lean: float) -> float:
    return body.topple * math.sin(lean)


def hand_force(body: Body, lean: float, height: float = GRIP) -> float:
    """Sideways push at the grip that holds a lean."""
    return lean_torque(body, lean) / (height * math.cos(lean))


# --- 2. the dock ----------------------------------------------------------------------------------

def docked(body: Body = Body(), dock: tuple[float, float] = DOCK, rim: float = DOCK_RIM,
           floor: float = DOCK_FLOOR, push_height: float = PUSH_AT) -> dict[str, float]:
    """The parked staff tips over the rim of a round base, the same in every direction."""
    kg = body.mass + dock[0]
    cg = (body.mass * (body.cg + floor) + dock[0] * (dock[1] + floor)) / kg
    return {"mass_kg": kg, "cg_m": cg, "tip_angle_deg": math.degrees(math.atan2(rim, cg)),
            "push_to_tip_N": kg * G * rim / push_height}


def gen2_docked() -> dict[str, float]:
    """The Gen 2 staff without legs, in a dock of this size with its floor battery moved into the base."""
    whole, battery = gen2_staff()["gen2"], (3.2, 0.06)
    foot = LEGGED["foot and ballast"]
    kg = whole["mass_kg"] - foot[0] - battery[0] + FERRULE[0]
    cg = (whole["mass_kg"] * whole["cg_m"] - foot[0] * foot[1] - battery[0] * battery[1]
          + FERRULE[0] * FERRULE[1]) / kg
    base = DOCK[0] + battery[0]
    dock = base, (DOCK[0] * DOCK[1] + battery[0] * battery[1]) / base
    return docked(Body(((kg, cg, 0.0),)), dock) | {"staff_kg": kg, "staff_cg_m": cg}


def dock_kg_for(push: float, body: Body = Body(), rim: float = DOCK_RIM) -> float:
    """Base weight that stands a sideways push at shoulder height."""
    return push * PUSH_AT / (G * rim) - body.mass


# --- 3. balancing ---------------------------------------------------------------------------------
#
# An upright staff on a point falls as  I lean'' = topple * lean - torque.  Everything about the
# fall is in one number, xi = lean + lean' / rate, which grows as e^(rate t). Bring xi to zero and
# the staff coasts upright by itself. A wheel inside the staff can only borrow spin, so what
# matters is the total push it must deliver before it is full.

def momentum_to_catch(body: Body, lean: float, spin: float = 0.0, strength: float = 2.0) -> float:
    """N m s a wheel must take up. ``strength`` is its torque as a multiple of the falling torque.

    With a steady torque k times the falling torque, xi reaches zero after ln(k / (k - 1)) / rate.
    A stronger motor needs less: the limit is I * rate * xi, the spin the fall already has.
    """
    xi = lean + spin / body.rate
    return body.inertia * body.rate * xi * strength * math.log(strength / (strength - 1.0))


def bump_spin(body: Body, force: float = 10.0, seconds: float = 0.1, height: float = PUSH_AT) -> float:
    """rad/s given to the staff by a short knock."""
    return force * seconds * height / body.inertia


def catchable_lean(body: Body, momentum: float, strength: float = 2.0) -> float:
    return momentum / momentum_to_catch(body, 1.0, 0.0, strength)


def steady_push_lean(body: Body, force: float = 10.0, height: float = PUSH_AT) -> float:
    """Lean into a push that does not stop. No wheel can hold against it for longer than it takes to fill."""
    return math.asin(min(1.0, force * height / body.topple))


def simulate_catch(body: Body, lean: float, spin: float = 0.0, strength: float = 2.0, limit: float = math.inf,
                   dt: float = 2e-4, seconds: float = 3.0) -> dict[str, float]:
    """The same catch step by step, with the real sine and a wheel that can fill up."""
    torque = strength * body.topple * (lean + spin / body.rate)
    used, worst = 0.0, abs(lean)
    for k in range(int(seconds / dt)):
        xi = lean + spin / body.rate
        push = max(-torque, min(torque, 2.0 * body.topple * xi + 8.0 * body.inertia * body.rate * body.rate * xi))
        if abs(used + push * dt) > limit:
            push = 0.0
        used += push * dt
        spin += (body.topple * math.sin(lean) - push) / body.inertia * dt
        lean += spin * dt
        worst = max(worst, abs(lean))
        if abs(lean) > math.pi / 2:
            return {"caught": False, "momentum": used, "worst": worst, "seconds": (k + 1) * dt}
    return {"caught": abs(lean) < math.radians(0.5), "momentum": used, "worst": worst, "seconds": seconds}


@dataclass(frozen=True)
class Wheel:
    """A solid steel flywheel: radius and width in metres."""

    name: str
    radius: float
    width: float
    rpm: float
    density: float = 7850.0

    @property
    def kg(self) -> float:
        return self.density * math.pi * self.radius**2 * self.width

    @property
    def inertia(self) -> float:
        return 0.5 * self.kg * self.radius**2

    @property
    def momentum(self) -> float:
        return self.inertia * TURN * self.rpm / 60.0

    @property
    def energy(self) -> float:
        return 0.5 * self.inertia * (TURN * self.rpm / 60.0) ** 2


# The largest wheel that can still tip inside the 47.5 mm bore, and one in a 140 mm drum on the shaft.
WHEELS = (Wheel("Inside the shaft", 0.017, 0.030, 20000.0),
          Wheel("In a 140 mm drum round the shaft", 0.045, 0.012, 10000.0))
SWING = math.radians(60.0)  # how far a gyroscope is tipped before its push turns the wrong way
GYRUBOT = {"kg": 4.99, "wheel_kg": 2.01, "inertia": 0.01, "rpm": 6000.0}  # a published self-balancing robot


def pairs_needed(momentum: float, wheel: Wheel) -> float:
    """Counter-rotating pairs for one axis. Tipping both by ``SWING`` hands over 2 L sin(swing)."""
    return momentum / (2.0 * wheel.momentum * math.sin(SWING))


def gyro_kg(momentum: float) -> float:
    """Weight of a complete gyroscope unit for one axis, scaled from the published robot.

    At the same rim speed a wheel k times larger weighs k^3 and stores k^4, so weight goes
    as momentum to the power 3/4.
    """
    have = GYRUBOT["inertia"] * TURN * GYRUBOT["rpm"] / 60.0
    return GYRUBOT["kg"] * (momentum / math.sin(SWING) / have) ** 0.75


BALANCER_AT = 0.60  # m, on the shaft between the battery and the computer


def balancer(lean: float = math.radians(5.0), knock: float = 10.0, strength: float = 2.0) -> dict[str, float]:
    """Two-axis gyroscopes for a lean and a knock together. They add to what they must hold up."""
    kg = 0.0
    for _ in range(60):
        body = Body().plus(kg, BALANCER_AT)
        need = momentum_to_catch(body, lean, bump_spin(body, knock), strength)
        kg += 0.5 * (2.0 * gyro_kg(need) - kg)
    return {"momentum": need, "kg": kg, "staff_kg": body.mass, "torque": strength * body.topple * (
        lean + bump_spin(body, knock) / body.rate)}


def reaction_wheel(momentum: float, torque: float, rpm: float = 3000.0, radius: float = 0.060) -> dict[str, float]:
    """The other kind: a motor pushes on a wheel directly and pays for it in power."""
    speed = TURN * rpm / 60.0
    return {"rim_kg": momentum / speed / radius**2, "peak_w": torque * speed}


def rolling_base(body: Body, lean: float = math.radians(5.0), base_kg: float = 3.0,
                 strength: float = 2.0) -> dict[str, float]:
    """Balance from the floor instead: drive the foot under the falling staff.

    The base must accelerate faster than g tan(lean). It pushes against the floor, so it
    never fills up; what it uses is room. It speeds up for a time T and brakes for as long,
    so that base and staff come to rest together. That fixes T:
    strength * (1 - e^(-rate T))^2 = 1.
    """
    accel = strength * G * math.tan(lean)
    each = -math.log(1.0 - 1.0 / math.sqrt(strength)) / body.rate
    return {"accel": accel, "force_N": (body.mass + base_kg) * accel, "metres": accel * each**2,
            "seconds": 2.0 * each}


# --- 4. falling -----------------------------------------------------------------------------------

def fall(body: Body = Body(), lean: float = math.radians(5.0), dt: float = 1e-4) -> dict[str, float]:
    """Let go at ``lean``: seconds to the floor, and how the head arrives."""
    a, w, t = lean, 0.0, 0.0
    late = None
    while a < math.pi / 2:
        w += body.topple * math.sin(a) / body.inertia * dt
        a += w * dt
        t += dt
        if late is None and a >= math.radians(12.0):
            late = t
    return {"seconds": t, "cutoff_after": late or 0.0, "head_m_s": w * TOP, "joules": 0.5 * body.inertia * w * w}


# --- 5. the flywheel ------------------------------------------------------------------------------

RIMS = tuple((kg, r) for kg in (0.1, 0.2, 0.3) for r in (0.035, 0.050))
SPEEDS = (1800.0, 3600.0)
RIM_AT = 1.60  # m, just under the mirror
FRAME = 1.0 / 60.0  # s
SMEAR_4K = math.radians(0.35) * FRAME  # rad in one frame: Gen 2's motion limit, half a 4K pixel


def rim_momentum(kg: float, radius: float, rpm: float) -> float:
    return kg * radius**2 * TURN * rpm / 60.0


def rim_energy(kg: float, radius: float, rpm: float) -> float:
    return 0.5 * kg * radius**2 * (TURN * rpm / 60.0) ** 2


def tip_cost(kg: float, dock: bool = True) -> dict[str, float]:
    """What a rim that high does to the balance."""
    before, after = Body(), Body().plus(kg, RIM_AT)
    return {"cg_mm": 1e3 * (after.cg - before.cg), "swing_share": (kg * (RIM_AT - GRIP) ** 2) / sum(
        m * (z - GRIP) ** 2 for m, z, _ in before.parts), "topple_share": after.topple / before.topple - 1.0,
        "dock_tip_deg": docked(before)["tip_angle_deg"] - docked(after)["tip_angle_deg"]}


def push_off_the_diverter(momentum: float, gimbal: float = math.radians(1.0),
                          rate: float = 5.0) -> dict[str, float]:
    """Use the diverter's own flywheel to push on the staff, by tipping it.

    The plate tips with the wheel, and a mirror doubles the angle, so the shared view swings.
    """
    return {"torque": momentum * rate, "swing_mrad": 2e3 * gimbal, "pixels": 2.0 * gimbal / EyeCamera().pixel,
            "most_momentum": momentum * math.sin(SWING)}


# A small bending model: beam elements up the shaft, two unknowns per node (sideways, slope).

EI_TUBE = 69e9 * math.pi / 64.0 * (0.0508**4 - 0.047498**4)
HEAD_STIFFER = 3.0  # the bearings and housings above the shaft against the tube, assumed
LOSS = 0.03  # share of stiffness that damps: joints, wrap and wires, assumed
ARM_K, ARM_C = 400.0, 30.0  # N/m and N s/m of a hand holding the grip, typical
RUBBER = 2e5  # N/m sideways, rubber tip on the floor, assumed
MAT = 6e4  # N m/rad, the dock's rubber ring on a hard floor, by estimate


@dataclass(frozen=True)
class Beam:
    """The staff bending in one plane, held by a hand or standing in its dock."""

    held: bool
    extra: tuple[tuple[float, float], ...] = ()  # more weight: (kg, height)
    damper: tuple[float, float, float] | None = None  # tuned weight on a spring at the head: kg, Hz, damping ratio
    nodes: tuple[float, ...] = field(default=(0.0, 0.11, 0.3, 0.478, 0.65, 0.85, 1.016, 1.207, 1.336, 1.383, 1.45,
                                              1.573, RIM_AT, 1.65))

    def lumps(self) -> list[tuple[float, float]]:
        """Each section cut into six slices along its length."""
        return [(m / 6.0, z + s * ((k + 0.5) / 6.0 - 0.5)) for m, z, s in LEGLESS.values() for k in range(6)
                ] + list(self.extra)

    def matrices(self) -> tuple[list[list[float]], list[list[complex]]]:
        zs = self.nodes
        n = 2 * len(zs)
        mass = [[0.0] * n for _ in range(n)]
        stiff: list[list[complex]] = [[0j] * n for _ in range(n)]
        for e, (a, b) in enumerate(zip(zs, zs[1:])):
            h = b - a
            ei = EI_TUBE * (HEAD_STIFFER if a >= 1.336 else 1.0) * (1.0 + 1j * LOSS)
            k = ((12, 6 * h, -12, 6 * h), (6 * h, 4 * h * h, -6 * h, 2 * h * h),
                 (-12, -6 * h, 12, -6 * h), (6 * h, 2 * h * h, -6 * h, 4 * h * h))
            for i in range(4):
                for j in range(4):
                    stiff[2 * e + i][2 * e + j] += ei / h**3 * k[i][j]
        for m, z in self.lumps():
            shape = self._shape(min(max(z, zs[0]), zs[-1]))
            for i, p in shape:
                for j, q in shape:
                    mass[i][j] += m * p * q
        return mass, stiff

    def _shape(self, z: float) -> list[tuple[int, float]]:
        zs = self.nodes
        e = max(k for k in range(len(zs) - 1) if zs[k] <= z)
        h = zs[e + 1] - zs[e]
        s = (z - zs[e]) / h
        return [(2 * e, 1 - 3 * s * s + 2 * s**3), (2 * e + 1, h * (s - 2 * s * s + s**3)),
                (2 * e + 2, 3 * s * s - 2 * s**3), (2 * e + 3, h * (s**3 - s * s))]

    def at(self, z: float) -> int:
        return self.nodes.index(z)

    def dynamic(self, hz: float, momentum: float = 0.0) -> list[list[complex]]:
        """Force per unit movement at one frequency. ``momentum`` is a spinning rim's, about the shaft.

        A spinning rim ties the two planes of sway together. For a sway that goes round, that
        is one more term, whose sign depends on which way round it goes.
        """
        mass, stiff = self.matrices()
        w = TURN * hz
        d = [[stiff[i][j] - w * w * mass[i][j] for j in range(len(mass))] for i in range(len(mass))]
        if self.held:
            d[0][0] += RUBBER * (1 + 0.1j)
            d[2 * self.at(GRIP)][2 * self.at(GRIP)] += ARM_K + 1j * w * ARM_C
        else:
            for i in (0, 2):  # the socket holds two heights of the shaft, 0.11 m apart
                d[i][i] += 2.0 * MAT / 0.11**2 * (1 + 0.1j)
        if self.damper:
            kg, f0, zeta = self.damper
            w0 = TURN * f0
            i = 2 * self.at(1.65)
            d[i][i] += -w * w * kg * (w0 * w0 + 2j * zeta * w0 * w) / (w0 * w0 - w * w + 2j * zeta * w0 * w)
        r = 2 * self.at(RIM_AT) + 1
        d[r][r] += w * momentum
        return d

    def head_tilt(self, hz: float, push_at: float, momentum: float = 0.0) -> complex:
        """Radians the head tilts for one newton of shaking at height ``push_at``."""
        force = [0j] * (2 * len(self.nodes))
        for i, p in self._shape(push_at):
            force[i] += p
        return solve_linear(self.dynamic(hz, momentum), force)[2 * self.at(1.573) + 1]

    def sway(self, hz: float, push_at: float, momentum: float = 0.0) -> float:
        """Largest tilt for a push in one plane: half of it goes round one way, half the other.

        The rim bends the sway into a narrow ellipse. This is its long half-axis.
        """
        if not momentum:
            return abs(self.head_tilt(hz, push_at))
        return 0.5 * sum(abs(self.head_tilt(hz, push_at, s * momentum)) for s in (1.0, -1.0))

    def modes(self, low: float = 0.3, high: float = 80.0, count: int = 400) -> list[float]:
        """Frequencies at which the head tilts most, Hz."""
        f = [low * (high / low) ** (k / (count - 1)) for k in range(count)]
        got = [abs(self.head_tilt(x, 1.65)) for x in f]
        return [f[k] for k in range(1, count - 1) if got[k - 1] < got[k] > got[k + 1]]


HELD, PARKED = Beam(True), Beam(False)
SHAKES = (1.0, 2.0, 4.0, 8.0)  # Hz: footsteps, arm sway, hand tremor


def steadier(momentum: float, beam: Beam = HELD) -> dict[str, float]:
    """Per cent of the head's sway that a spinning rim takes away; negative if it adds some."""
    return {f"{f:g}": 100.0 * (1.0 - beam.sway(f, GRIP, momentum) / beam.sway(f, GRIP)) for f in SHAKES}


def momentum_to_halve(hz: float, beam: Beam = HELD) -> float:
    """Spin that would really halve the sway at one frequency, N m s."""
    lo, hi = 0.0, 200.0
    if beam.sway(hz, GRIP, hi) > 0.5 * beam.sway(hz, GRIP):
        return math.inf  # the push goes in below the rim, and the shaft bends instead
    for _ in range(40):
        mid = 0.5 * (lo + hi)
        lo, hi = (mid, hi) if beam.sway(hz, GRIP, mid) > 0.5 * beam.sway(hz, GRIP) else (lo, mid)
    return hi


def smear_of(tilt: float, hz: float) -> float:
    """How far a picture shaking by ``tilt`` moves within one frame, at worst."""
    return 2.0 * tilt * (math.sin(math.pi * hz * FRAME) if hz * FRAME < 0.5 else 1.0)


def shove_allowed(hz: float, beam: Beam = HELD) -> float:
    """Newtons of rhythmic push at the grip that smear a 4K picture by half a pixel."""
    return SMEAR_4K / smear_of(beam.sway(hz, GRIP), hz)


def unbalance_allowed(kg: float, rpm: float, beam: Beam, spin_up: bool = False) -> float:
    """Metres the rim's weight may sit off its axis before it smears a 4K picture by half a pixel."""
    speeds = [rpm * k / 60 for k in range(6, 61)] if spin_up else [rpm]
    worst = 0.0
    for r in speeds:
        w = TURN * r / 60.0
        worst = max(worst, smear_of(kg * w * w * abs(beam.head_tilt(r / 60.0, RIM_AT)), r / 60.0))
    return SMEAR_4K / worst


def grade(rpm: float, mm_per_s: float) -> float:
    """Off-centre distance in metres allowed by an ISO balance grade."""
    return 1e-3 * mm_per_s / (TURN * rpm / 60.0)


def tuned(kg: float = 0.2, beam: Beam = PARKED) -> dict[str, float]:
    """The same weight as a tuned damper: hung on a soft spring at the top of a parked staff."""
    main = beam.modes(1.0, 20.0)[0]
    plain = max(abs(beam.head_tilt(main * k / 100, 1.65)) for k in range(60, 141, 2))
    best = None
    for f in range(70, 101, 3):
        for zeta in (0.12, 0.16, 0.20, 0.24, 0.28):
            trial = Beam(beam.held, beam.extra, (kg, main * f / 100, zeta), beam.nodes)
            peak = max(abs(trial.head_tilt(main * k / 100, 1.65)) for k in range(60, 141, 4))
            if best is None or peak < best[0]:
                best = (peak, main * f / 100, zeta)
    dead = max(abs(Beam(beam.held, ((kg, 1.65),), None, beam.nodes).head_tilt(main * k / 100, 1.65))
               for k in range(60, 141, 2))
    return {"mode_hz": main, "tuned_hz": best[1], "damping": best[2], "shake_left": best[0] / plain,
            "dead_weight_left": dead / plain}


# --- report ---------------------------------------------------------------------------------------

LEANS = (1.0, 2.0, 3.0, 5.0, 8.0)


@lru_cache(maxsize=None)
def report() -> dict:
    body, old = Body(), Body(tuple(LEGGED.values()))
    five = math.radians(5.0)
    knock = bump_spin(body)
    need = {"lean 5 deg": momentum_to_catch(body, five), "knock": momentum_to_catch(body, 0.0, knock),
            "both": momentum_to_catch(body, five, knock)}
    published = GYRUBOT["inertia"] * TURN * GYRUBOT["rpm"] / 60.0
    whole = balancer()
    cases = {"2 deg lean": balancer(math.radians(2.0), 0.0), "5 deg lean": balancer(five, 0.0), "both": whole}
    main = (0.2, 0.045)
    spin = {f"{rpm:.0f}": rim_momentum(*main, rpm) for rpm in SPEEDS}
    return {
        "staff": {name: {"kg": b.mass, "cg_m": b.cg, "inertia": b.inertia, "topple": b.topple,
                         "e_fold_s": 1.0 / b.rate, "torque_5deg": lean_torque(b, five),
                         "hand_N_5deg": hand_force(b, five)} for name, b in (("legless", body), ("legged", old))},
        "dock": docked() | {"kg_for_30N": dock_kg_for(30.0)}, "gen2_dock": gen2_docked(),
        "catch": {f"{d:g}": {"torque": lean_torque(body, math.radians(d)),
                             "momentum": momentum_to_catch(body, math.radians(d)),
                             "with_knock": momentum_to_catch(body, math.radians(d), knock),
                             "hand_N": hand_force(body, math.radians(d))} for d in LEANS},
        "knock_deg_s": math.degrees(knock), "need": need,
        "steady_push_deg": math.degrees(steady_push_lean(body)),
        "wheels": {w.name: {"kg": w.kg, "momentum": w.momentum, "joules": w.energy,
                            "pairs": pairs_needed(need["both"], w),
                            "wheels_kg_two_axes": 4.0 * math.ceil(pairs_needed(need["both"], w)) * w.kg}
                   for w in WHEELS},
        "gyrubot": GYRUBOT | {"momentum": published,
                              "lean_deg": math.degrees(catchable_lean(body, published * math.sin(SWING)))},
        "balancer": {name: got | {"energy_J": 4.0 * WHEELS[1].energy * math.ceil(pairs_needed(got["momentum"],
                                                                                             WHEELS[1]))}
                     for name, got in cases.items()},
        "reaction_wheel": reaction_wheel(need["both"], 2.0 * body.topple * (five + knock / body.rate)),
        "rolling_base": rolling_base(body),
        "fall": {"legless": fall(), "from_1_deg": fall(lean=math.radians(1.0)),
                 "with_balancer": fall(body.plus(whole["kg"], BALANCER_AT))},
        "rims": {f"{1e3 * kg:.0f} g at {1e3 * r:.0f} mm": {
            f"{rpm:.0f}": {"momentum": rim_momentum(kg, r, rpm), "joules": rim_energy(kg, r, rpm),
                           "less_sway_pct": steadier(rim_momentum(kg, r, rpm))}
            for rpm in SPEEDS} | {"cost": tip_cost(kg)} for kg, r in RIMS},
        "shove_N": {name: {f"{f:g}": shove_allowed(f, beam) for f in SHAKES}
                    for name, beam in (("held", HELD), ("parked", PARKED))},
        "to_halve": {f"{f:g}": momentum_to_halve(f) for f in SHAKES},
        "to_halve_parked": {f"{f:g}": momentum_to_halve(f, PARKED) for f in SHAKES},
        "spin_up_s": spin["3600"] / 0.04,  # with the 40 mN m that a stepping plate has to spare
        "inertia_cg": body.inertia_cg, "momentum_to_match_1hz": body.inertia_cg * TURN,
        "wobble_hz": spin["3600"] / body.inertia_cg / TURN,
        "diverter_gimbal": push_off_the_diverter(spin["3600"]),
        "modes": {"held": HELD.modes()[:4], "parked": PARKED.modes()[:4]},
        "unbalance_um": {name: {f"{rpm:.0f}": 1e6 * unbalance_allowed(main[0], rpm, beam) for rpm in SPEEDS}
                         | {"while spinning up": 1e6 * unbalance_allowed(main[0], 3600.0, beam, spin_up=True)}
                         for name, beam in (("held", HELD), ("parked", PARKED))},
        "grades_um": {f"G{g:g}": {f"{rpm:.0f}": 1e6 * grade(rpm, g) for rpm in SPEEDS} for g in (2.5, 6.3)},
        "tuned": tuned(),
    }
