"""The three spring-loaded legs of G1 v1.3-H as a mechanism: can a foot open them, and what holds them open? (#92)

``sim/legs.py`` says why there are three and how far out they stand. There a leg, its strut and the sleeve lie in one
line when folded, and no push on the sleeve could start them: it would only press on the hinge. Here every pivot is
where a real part has it (``cad/tripod.py``). The leg's own axis lies outside its hinge, and the sleeve's pivot inside
the leg's, so a push swings the leg out from the first millimetre.

In the plane of one leg, in metres and newtons: ``r`` from the staff's axis, ``z`` from its tip. ``angle`` is how far a
leg is open, in degrees from straight up.
"""

from __future__ import annotations

import math
from dataclasses import dataclass, replace

from . import legs
from .balance import Body, G

VERSION = "G1 v1.3-H"
# The staff on these legs, without them: the walking staff v1.3-L with the grip of v1.3-H. kg, balance point in m above
# the tip, kg m2 about it. From ``cad.three_fin.body``, and a test compares the two.
BODY = (4.7456, 0.9984, 1.3526)


@dataclass(frozen=True)
class Spring:
    """A steel extension spring inside each leg, beyond the strut's pin. A cord goes from it to a pin on the collar.

    Century 12341, as its maker lists it: 0.437 in across, wire 0.061 in, 5.81 in long, 4.3 lb/in, 4 lb wound in, 18 lb
    at most. The number of turns follows from the rate. https://www.mwcomponents.com/shop/12341cs, read on 2027-01-02"""

    wire: float = 0.00155  # m
    coil: float = 0.00955  # m, mean diameter
    turns: float = 86.9
    first_N: float = 17.8  # wound into it: the pull at which its coils begin to part
    free: float = 0.1476  # m, taken as inside hook to inside hook
    most_N: float = 80.1
    taut: float = 0.065  # m that it is already stretched with the legs folded
    shear: float = 79e9  # Pa, music wire
    strength: float = 1.98e9  # Pa, music wire of this thickness, the lower end

    @property
    def rate(self) -> float:
        return self.shear * self.wire**4 / (8.0 * self.coil**3 * self.turns)

    @property
    def kg(self) -> float:
        """Of one spring: its turns and two hooks."""
        return math.pi * self.coil * (self.turns + 2.0) * math.pi / 4.0 * self.wire**2 * 7850.0

    def pull(self, more: float = 0.0) -> float:
        """N, when the open leg stretches it by so much ``more``."""
        return self.first_N + self.rate * (self.taut + more)

    def stress(self, pull: float) -> float:
        """Shear in the wire, with Wahl's factor for the bend."""
        c = self.coil / self.wire
        return (8.0 * pull * self.coil / (math.pi * self.wire**3)) * ((4 * c - 1) / (4 * c - 4) + 0.615 / c)


@dataclass(frozen=True)
class Tripod:
    feet: int = 3
    reach: float = 0.500  # from the staff's axis to where a foot touches the floor
    hinge_r: float = 0.031
    hinge_z: float = 0.156
    offset: float = 0.007  # a leg's axis, outside its hinge
    arm: float = 0.090  # along the leg, from the hinge to the strut's pin
    strut: float = 0.110
    sleeve_r: float = 0.0325  # the strut's upper pin
    post: tuple[float, float] = (0.0020, 0.0100)  # the cord's pin on the collar, from the hinge: out, up
    guide: tuple[float, float] = (0.0048, 0.0180)  # a pin in the leg that the cord bends over: out, and along the leg
    guide_r: float = 0.0022  # to the middle of the cord
    slip: float = 0.10  # friction of the cord on that pin: braided polyethylene on smooth steel
    drag: float = 3.0  # N, the sleeve's lining on the shaft. It also slows the folding legs
    ball: float = 0.011  # radius of a rubber foot
    lift: float = legs.LIFT  # the open legs hold the tip this far off the floor
    pin: float = 0.005  # the steel pins
    latch: tuple[float, float] = (0.0355, -0.024)  # the sleeve's pin in the catch: radius, and up from the struts'
    pawl: tuple[float, float] = (0.0345, 0.145)  # what its hooks turn on: radius, height
    toe: float = 0.060  # radius at which a toe presses them down
    play: float = 0.0001  # of the pin in the hooks' round seats
    lip: float = 0.0008  # the sleeve has to go down this far before the hooks let go
    tube: tuple[float, float] = legs.LEG
    # Weights from the drawn parts, ``cad.tripod.weights``. A test compares them.
    leg_kg: float = 0.1637  # one leg with its foot, fork and spring, and half of its struts
    leg_at: float = 0.2223  # where that weighs, along the leg
    sleeve_kg: float = 0.0966  # the sleeve, and half of every strut
    all_kg: float = 0.721
    centre: tuple[float, float] = (0.332, 0.110)  # above the staff's tip, folded and open
    spring: Spring = Spring()

    # --- where everything is ---

    @property
    def _foot(self) -> tuple[float, float]:
        """The middle of an open leg's foot, from the hinge."""
        return self.reach - self.hinge_r, self.ball - self.lift - self.hinge_z

    @property
    def length(self) -> float:
        """Along the leg, from the hinge to the middle of the foot."""
        out, up = self._foot
        return math.sqrt(out * out + up * up - self.offset**2)

    @property
    def open_angle(self) -> float:
        out, up = self._foot
        return math.degrees(math.atan2(out, up) - math.atan2(self.offset, self.length))

    def at(self, angle: float, along: float) -> tuple[float, float]:
        """A point on a leg's axis."""
        a = math.radians(angle)
        return (self.hinge_r + along * math.sin(a) + self.offset * math.cos(a),
                self.hinge_z + along * math.cos(a) - self.offset * math.sin(a))

    def sleeve_at(self, angle: float) -> float:
        """Height of the sleeve's pins."""
        r, z = self.at(angle, self.arm)
        out = r - self.sleeve_r
        if abs(out) > self.strut:
            raise ValueError("the strut is too short for this angle")
        return z + math.sqrt(self.strut**2 - out**2)

    @property
    def folded_top(self) -> float:
        """The upper end of the folded legs, with their feet."""
        return self.at(0.0, self.length)[1] + self.ball

    def travel(self, angle: float) -> float:
        """How far the sleeve goes down for each radian that the legs open there, in m. Folded it is short, and that is
        why the first push is the hardest. Were it zero, no push would open them."""
        r, z = self.at(angle, self.arm)
        out, up = (self.sleeve_r - r) / self.strut, (self.sleeve_at(angle) - z) / self.strut
        # the strut's line, and how far it passes outside the hinge, over its steepness
        return ((r - self.hinge_r) * up - (z - self.hinge_z) * out) / up

    # --- forces ---

    def cord(self, angle: float) -> tuple[float, float, float]:
        """From the spring's side of the guide to the collar's pin: how long the cord is, in m, how far its line passes
        inside the hinge, and through how many radians it bends."""
        a = math.radians(angle)
        out = self.post[0] * math.cos(a) - self.post[1] * math.sin(a)  # the collar's pin as the leg sees it
        along = self.post[0] * math.sin(a) + self.post[1] * math.cos(a)
        d = self.guide[0] - out, self.guide[1] - along
        far = math.hypot(*d)
        bend = math.atan2(*d) + math.asin(self.guide_r / far)
        lever = along * math.sin(bend) - out * math.cos(bend)
        return math.sqrt(far**2 - self.guide_r**2) + self.guide_r * bend, lever, bend

    def folds(self, angle: float, way: float = 0.0) -> float:
        """N m with which one spring folds its leg. ``way``: 1 while a foot opens it, -1 while it folds, 0 without
        friction."""
        length, lever, bend = self.cord(angle)
        return self.spring.pull(length - self.cord(0.0)[0]) * lever * math.exp(way * self.slip * bend)

    def weighs(self, angle: float) -> float:
        """N m with which one leg's own weight opens it, in the air."""
        return self.leg_kg * G * (self.at(angle, self.leg_at)[0] - self.hinge_r)

    def pedal(self, angle: float) -> float:
        """The push on the sleeve that opens the legs there, with the feet in the air."""
        gain = self.travel(angle)
        if gain <= 0.0:
            return math.inf
        return self.feet * (self.folds(angle, 1.0) - self.weighs(angle)) / gain - self.sleeve_kg * G + self.drag

    def returns(self, angle: float) -> float:
        """What is left to lift the sleeve there, in N, when the catch has let go and the feet are in the air."""
        lifts = self.feet * (self.folds(angle, -1.0) - self.weighs(angle)) / self.travel(angle)
        return lifts - self.sleeve_kg * G - self.drag

    def holds(self) -> float:
        """How many times its own weight, sideways, a folded leg can take before it leaves the staff."""
        return self.folds(0.0) / (self.leg_kg * G * self.leg_at)

    def foot_gain(self) -> float:
        """How many millimetres the staff rises for the sleeve's last one. So the catch holds this times its weight."""
        a = math.radians(self.open_angle)
        return (self.length * math.sin(a) + self.offset * math.cos(a)) / self.travel(self.open_angle)

    def catch_force(self, weight: float) -> float:
        """What the catch holds while the staff stands on its feet. The weight and the springs push the sleeve up."""
        return weight * self.foot_gain() + self.pedal(self.open_angle)

    def lets_go(self, weight: float) -> float:
        """The toe's push that opens the catch while it holds so much weight. Without friction, so it takes more.

        The pin lies under a round seat and has to slip out over its edge. That edge pushes the sleeve down, against the
        whole load."""
        seat = self.pin / 2 + self.play
        edge = math.sqrt(seat**2 - (seat - self.lip)**2)  # inside the pin
        down = seat - self.lip - self.play
        steep = math.sqrt((self.pin / 2)**2 - down**2) / down
        up = self.sleeve_at(self.open_angle) + self.latch[1] + seat - self.lip - self.pawl[1]
        lever = steep * up + self.latch[0] - edge - self.pawl[0]
        return self.catch_force(weight) * lever / (self.toe - self.pawl[0])

    def strut_force(self, foot_N: float) -> float:
        """Along one leg's pair of struts, when its foot carries ``foot_N``."""
        r, z = self.at(self.open_angle, self.arm)
        return foot_N * self.foot_gain() * self.strut / (self.sleeve_at(self.open_angle) - z)

    def leg_stress(self, foot_N: float) -> float:
        """Bending stress in the leg at the strut's pin, Pa."""
        out = self.reach - self.at(self.open_angle, self.arm)[0]
        return foot_N * out * (self.tube[0] / 2) / legs.second_moment(self.tube)

    def snap(self) -> tuple[float, float]:
        """The speed of the feet when the springs have folded the legs, m/s, and the energy of each leg, J."""
        steps = 400
        d = self.open_angle / steps
        work = sum(self.folds(d * (k + 0.5), -1.0) - self.weighs(d * (k + 0.5)) for k in range(steps)) * math.radians(d)
        work -= (self.sleeve_kg * G + self.drag) * (self.sleeve_at(0.0) - self.sleeve_at(self.open_angle)) / self.feet
        about = self.leg_kg * self.leg_at**2 * 4.0 / 3.0  # as a rod that turns about its end
        return math.sqrt(2.0 * max(work, 0.0) / about) * self.length, work


CHOSEN = Tripod()


def body(t: Tripod = CHOSEN, opened: bool = True) -> Body:
    """v1.3-H with its legs, as a rod."""
    m, cg, inertia = BODY
    apart = math.sqrt(inertia / m)
    return Body(((m / 2, cg - apart, 0.0), (m / 2, cg + apart, 0.0), (t.all_kg, t.centre[1 if opened else 0], 0.0)))


def stands(t: Tripod = CHOSEN, slope: float = 0.0) -> dict[str, float]:
    """How far it can lean, the push and the knock at shoulder height that tip it, the weakest way."""
    b = body(t)
    return legs.tipping(b.mass, b.cg + t.lift, legs.Stance(t.feet, t.reach).edge, b.inertia_cg, slope)


def least_reach(t: Tripod = CHOSEN, step: float = 0.001) -> float:
    """The least reach of the feet with which it passes the same tests as in ``sim/legs.py``, on a floor that slopes."""
    reach = 0.30
    while True:
        s = stands(replace(t, reach=reach), legs.SLOPE)
        if s["tip_deg"] >= legs.LEAN_CUT and s["push_N"] >= legs.STEADY_N and s["knock_Ns"] >= legs.BUMP_NS:
            return reach
        reach += step
