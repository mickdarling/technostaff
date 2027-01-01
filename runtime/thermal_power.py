"""Battery, heat and dock: how much is left, how hard the staff may work, and when it has to stop.

Nothing here protects anyone. The interlock board has its own limits for the battery's voltage and for heat, and cuts
the laser without asking. This module acts earlier, so that it seldom has to.
"""
from __future__ import annotations

from dataclasses import dataclass, field
from enum import Enum

from hardware.electrical import power

SERIES = power.SERIES
USABLE_WH = power.PACK_WH * 0.85  # what the runtime estimates in docs/ELECTRICAL_AND_HARNESS.md count on

# (share of charge, resting volts of one cell). Typical of nickel-rich 21700 cells, not measured on these.
CELL_CURVE = ((0.0, 2.90), (0.05, 3.18), (0.10, 3.32), (0.20, 3.46), (0.30, 3.55), (0.40, 3.62), (0.50, 3.69),
              (0.60, 3.78), (0.70, 3.87), (0.80, 3.97), (0.90, 4.06), (1.0, 4.20))
PACK_OHM = 0.06

WARN, LAST, STOP = 0.15, 0.08, 0.04  # shares of charge: say so; no more laser; shut down


def charge_from_volts(rest_volts: float) -> float:
    """State of charge from the voltage of a resting battery."""
    v = rest_volts / SERIES
    if v <= CELL_CURVE[0][1]:
        return 0.0
    for (s0, v0), (s1, v1) in zip(CELL_CURVE, CELL_CURVE[1:]):
        if v <= v1:
            return s0 + (s1 - s0) * (v - v0) / (v1 - v0)
    return 1.0


@dataclass
class Gauge:
    """Counts what goes out and what comes in, and leans slowly toward what the voltage says.

    The board measures both in one place. With the key off nothing is awake to count, so after a night in the dock the
    first look at the voltage has to do.
    """

    share: float | None = None
    used_wh: float = 0.0  # out of the battery since the start, whatever came back
    watts: float = 0.0  # below zero while it is charged

    def update(self, volts: float, amps: float, dt: float) -> float:
        by_volts = charge_from_volts(volts + PACK_OHM * amps)
        if self.share is None:
            self.share = by_volts
        self.watts = volts * amps
        spent = self.watts * dt / 3600
        self.used_wh += max(0.0, spent)
        self.share -= spent / USABLE_WH
        self.share = min(1.0, max(0.0, self.share + min(1.0, dt / 900.0) * (by_volts - self.share)))
        return self.share

    @property
    def charging(self) -> bool:
        return self.watts < -0.5

    def hours_left(self) -> float | None:
        if self.share is None or self.watts < 0.5:
            return None
        return max(0.0, self.share - STOP) * USABLE_WH / self.watts

    def hours_to_full(self) -> float | None:
        """At the present rate. The last tenth takes longer, because the charger then lets the current fall."""
        if self.share is None or not self.charging:
            return None
        return (1.0 - self.share) * USABLE_WH / -self.watts


@dataclass(frozen=True)
class Limit:
    """Below ``easy`` nothing changes. From there to ``full`` the staff does less and less. At ``stop`` it stops."""

    easy: float
    full: float
    stop: float
    why: str

    def strain(self, celsius: float) -> float:
        return min(1.0, max(0.0, (celsius - self.easy) / (self.full - self.easy)))


LIMITS = {
    "computer": Limit(72.0, 82.0, 88.0, "the CM5 slows itself down from 80 to 85 °C"),
    "accelerator": Limit(75.0, 90.0, 100.0, "estimate; ask Hailo for the module's limit"),
    "spine": Limit(48.0, 58.0, 65.0, "bare metal beside a hand; 10 seconds of touch at 58 °C is the design limit"),
    "head": Limit(33.0, 36.0, 40.0, "the projector is rated to 35 °C"),
    "battery": Limit(48.0, 55.0, 59.0, "cells are rated to 60 °C while discharging; the board cuts at 60"),
}


class Dock(Enum):
    AWAY = "away"
    LANDING = "landing"  # voltage on the contact, not yet for long enough
    DOCKED = "docked"
    FULL = "full"
    LIFTING = "lifting"


@dataclass
class DockWatch:
    """Follows the staff on and off its dock. The laser waits while it is moved, and not while it stands and charges."""

    settle: float = 1.5
    askew: float = 5.0  # on a sloping floor it never stands upright, and would stay dark for as long as it charges
    clear: float = 1.0
    state: Dock = Dock.AWAY
    since: float = 0.0

    def update(self, now: float, volts: float, lean_deg: float, pack_volts: float, pack_amps: float = 0.0) -> Dock:
        live, was = volts > 12.0, self.state
        if live and self.state in (Dock.AWAY, Dock.LIFTING):
            self.state = Dock.LANDING
        elif not live and self.state in (Dock.DOCKED, Dock.FULL):
            self.state = Dock.LIFTING
        elif not live and self.state is Dock.LANDING:
            self.state = Dock.LIFTING if now - self.since > 0.2 else Dock.AWAY
        elif self.state is Dock.LANDING and now - self.since >= (self.settle if lean_deg < 2.0 else self.askew):
            self.state = Dock.DOCKED
        elif self.state is Dock.LIFTING and now - self.since >= self.clear and lean_deg < 6.0:
            self.state = Dock.AWAY
        elif self.state is Dock.DOCKED and pack_volts > SERIES * 4.17 and pack_amps > -0.3:
            self.state = Dock.FULL  # the voltage is up, and hardly any current still flows in
        elif self.state is Dock.FULL and pack_volts < SERIES * 4.08:
            self.state = Dock.DOCKED
        if self.state is not was:
            self.since = now
        return self.state

    @property
    def moving(self) -> bool:
        return self.state in (Dock.LANDING, Dock.LIFTING)


@dataclass(frozen=True)
class Orders:
    """What the rest of the runtime has to do about it."""

    brightness: float = 1.0  # share of the picture's usual light
    detector_rate: float = 1.0  # share of full speed for everything except finding heads
    fan: float = 0.3
    laser: bool = True
    shut_down: bool = False
    reasons: tuple[str, ...] = ()


@dataclass
class PowerManager:
    """Call ``update`` ten times a second."""

    gauge: Gauge = field(default_factory=Gauge)
    dock: DockWatch = field(default_factory=DockWatch)
    strain: float = 0.0
    silent: dict[str, float] = field(default_factory=dict)
    hot_stop: bool = False
    orders: Orders = Orders()

    def update(self, now: float, dt: float, temperatures: dict[str, float | None], pack_volts: float,
               pack_amps: float, dock_volts: float, lean_deg: float) -> Orders:
        reasons: list[str] = []
        share = self.gauge.update(pack_volts, pack_amps, dt)
        dock = self.dock.update(now, dock_volts, lean_deg, pack_volts, pack_amps)
        worst, stop = 0.0, False
        for name, limit in LIMITS.items():
            celsius = temperatures.get(name)
            if celsius is None:  # a dead sensor counts as a hot part, after a grace period
                since = self.silent.setdefault(name, now)
                if now - since > 5.0:
                    worst = 1.0
                    reasons.append(f"{name}: no temperature")
                continue
            self.silent.pop(name, None)
            strain = limit.strain(celsius)
            if strain > 0.0:
                reasons.append(f"{name} at {celsius:.0f} °C")
            worst = max(worst, strain)
            stop = stop or celsius >= limit.stop
            if self.hot_stop and celsius > limit.easy:
                stop = True  # after a stop everything has to cool right down
        self.hot_stop = stop
        # Does less at once, more again only slowly: 2% a second.
        self.strain = max(worst, self.strain - 0.02 * dt)
        laser = not stop and not self.dock.moving
        if stop:
            reasons.append("too hot")
        if self.dock.moving:
            reasons.append(f"dock: {dock.value}")
        empty = False
        if dock not in (Dock.DOCKED, Dock.FULL):
            if share <= WARN:
                reasons.append(f"battery at {100 * share:.0f}%")
            if share <= LAST:
                laser = False
            empty = share <= STOP or pack_volts < power.PACK_STOP + 0.2
            if empty:
                reasons.append("battery empty")
        self.orders = Orders(brightness=1.0 - 0.6 * self.strain, detector_rate=1.0 - 0.75 * self.strain,
                             fan=0.3 + 0.7 * self.strain, laser=laser and not empty, shut_down=empty,
                             reasons=tuple(reasons))
        return self.orders
