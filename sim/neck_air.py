"""How much air a 30 mm fan moves through the neck of the open crown: in through one vent, past the projector, down
through the cradle's opening for the cables and out through the other vent.

Fans push less the more the way resists, so the maker's curve is laid over the resistance of that way. The loss
coefficients come from textbooks, not from a test of these parts: ``spread`` says what that leaves open.

Lengths are metres, flow m3/s, pressure Pa.
"""

from __future__ import annotations

from dataclasses import dataclass

RHO, VISCOUS = 1.19, 1.55e-5  # air at 22 C: kg/m3, m2/s
CFM, INCH = 0.3048**3 / 60.0, 249.1  # to m3/s, and inches of water to Pa


@dataclass(frozen=True)
class SmallFan:
    """30 x 30 x 10 mm, 5 V, 7.8 g, three holes of 3.2 mm on a pitch of 24 mm. ``curve`` is CFM and inches of water,
    read by eye from the printed curve: Sunon, DC Brushless Fan & Blower, page 18."""

    name: str
    curve: tuple[tuple[float, float], ...]
    watts: float
    decibels: float  # dB(A) at 1 m, in free air
    milliamps: float

    def pushes(self, flow: float) -> float:
        points = [(SLOWER * CFM * q, SLOWER**2 * INCH * p) for q, p in self.curve]
        for (q0, p0), (q1, p1) in zip(points, points[1:]):
            if flow <= q1:
                return p0 + (p1 - p0) * (flow - q0) / (q1 - q0)
        return 0.0


FANS = {
    "quiet": SmallFan("MF30100V3-1000U-A99", ((0.0, 0.070), (0.5, 0.047), (1.0, 0.030), (1.5, 0.019), (2.0, 0.015),
                                              (2.5, 0.0)), 0.23, 10.2, 45.0),
    "middle": SmallFan("MF30100V2-1000U-A99", ((0.0, 0.170), (1.0, 0.113), (1.5, 0.083), (2.0, 0.057), (2.5, 0.048),
                                               (3.0, 0.048), (3.5, 0.040), (4.0, 0.023), (4.7, 0.0)), 0.40, 21.0, 80.0),
    "strong": SmallFan("MF30100V1-1000U-A99", ((0.0, 0.200), (1.0, 0.145), (2.0, 0.085), (2.5, 0.067), (3.0, 0.064),
                                               (4.0, 0.052), (5.0, 0.015), (5.5, 0.0)), 0.60, 23.0, 120.0),
}
FAN = FANS["quiet"]
CLOSE = 0.8  # share of its pressure that a fan keeps with a vent right against its face. By estimate, 0.65 to 0.9
SLOWER = 4.7 / 5.0  # the diode on the head board keeps 0.3 V for itself. Speed and flow follow the voltage


@dataclass(frozen=True)
class Vent:
    """One vent, cad/scad/crown_vent.scad: ten channels that go up and down again at 45 degrees."""

    ways: int = 10
    wide: float = 10.4e-3
    tall: float = 4.2e-3  # upright; square to the air it is 0.707 of that
    legs: tuple[float, float] = (5.3e-3, 7.0e-3)  # outward, before and after the bend
    clear: float = 0.92  # share that the sleeves round the fan's screws leave, measured on the drawn part

    @property
    def gap(self) -> float:
        return self.tall / 2**0.5

    @property
    def area(self) -> float:
        return self.clear * self.ways * self.wide * self.gap

    def takes(self, flow: float, rough: float = 1.0) -> float:
        """Pa: going in, rubbing along flat walls, the corner, and the speed that is lost at the far end."""
        if flow <= 0.0:
            return 0.0
        speed = flow / self.area
        across, flat = 2.0 * self.gap * self.wide / (self.gap + self.wide), self.gap / self.wide
        # Shah and London's formula for a slow stream between four walls: friction factor times Reynolds number.
        rubs = 96.0 * (1.0 - 1.3553 * flat + 1.9467 * flat**2 - 1.7012 * flat**3 + 0.9564 * flat**4 - 0.2537 * flat**5)
        long = sum(self.legs) * 2**0.5
        k = 0.8 + 1.2 + 1.5 + 1.0 + rubs / (speed * across / VISCOUS) * long / across
        return rough * k * 0.5 * RHO * speed**2


VENT = Vent()
CABLES = 40e-6  # m2 of the rear opening that the picture's cable and two others fill. By estimate
REAR, FRONT = 15e-3 * 18e-3 - CABLES, 9e-3 * 16e-3  # m2: the cradle's two openings. The front one is stuffed with foam
SHARP = 2.7  # loss of a hole with sharp edges, in times the speed's pressure


def resists(flow: float, opening: float = REAR, rough: float = 1.0) -> float:
    """Pa that the whole way takes."""
    return 2.0 * VENT.takes(flow, rough) + rough * SHARP * 0.5 * RHO * (flow / opening) ** 2


def settles(fan: SmallFan = FAN, close: float = CLOSE, opening: float = REAR, rough: float = 1.0) -> float:
    """Flow at which the fan pushes as hard as the way resists."""
    low, high = 0.0, SLOWER * CFM * fan.curve[-1][0]
    for _ in range(40):
        mid = 0.5 * (low + high)
        low, high = (mid, high) if close * fan.pushes(mid) > resists(mid, opening, rough) else (low, mid)
    return low


def spread(fan: SmallFan = FAN) -> tuple[float, float]:
    """The flow if every guess is wrong in the bad direction, and if in the good one."""
    return settles(fan, 0.65, rough=1.6), settles(fan, 0.9, rough=0.7)


if __name__ == "__main__":
    print(f"one vent: {1e6 * VENT.area:.0f} mm2")
    for key, one in FANS.items():
        flow, (low, high) = settles(one), spread(one)
        print(f"{key:7s} {one.name}: {1e3 * flow:.2f} L/s ({1e3 * low:.2f} to {1e3 * high:.2f}) against "
              f"{resists(flow):.1f} Pa; front opening left open {1e3 * settles(one, opening=REAR + FRONT):.2f} L/s")
