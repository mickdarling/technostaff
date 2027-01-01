//! Battery, heat and dock: how hard the staff may work, and when it has to stop. The same as `runtime/thermal_power.py`.
//!
//! Nothing here protects anyone. The interlock board has its own limits, and cuts the laser without asking. This acts
//! earlier, so that it seldom has to.
//!
//! **On the dock the picture stays on.** That is the owner's decision of 2027-01-01: no lock against light while the
//! staff is charged. Light waits only while the staff is being lifted or set down.

use core::fmt;

/// Cells in a row.
pub const SERIES: f64 = 4.0;
/// What of the battery's 144 Wh can be used.
const USABLE_WH: f64 = 144.0 * 0.85;
const PACK_OHM: f64 = 0.06;
/// Below this the board's own limit is near, whatever the count says.
const PACK_LOW: f64 = 11.6 + 0.2;
/// Shares of charge: say so; no more laser; shut down.
const WARN: f64 = 0.15;
const LAST: f64 = 0.08;
const STOP: f64 = 0.04;

/// Share of charge, and resting volts of one cell.
const CURVE: [(f64, f64); 12] = [
    (0.0, 2.90),
    (0.05, 3.18),
    (0.10, 3.32),
    (0.20, 3.46),
    (0.30, 3.55),
    (0.40, 3.62),
    (0.50, 3.69),
    (0.60, 3.78),
    (0.70, 3.87),
    (0.80, 3.97),
    (0.90, 4.06),
    (1.0, 4.20),
];

/// State of charge from the voltage of a resting battery.
#[must_use]
pub fn charge_from_volts(rest: f64) -> f64 {
    let v = rest / SERIES;
    if v <= CURVE[0].1 {
        return 0.0;
    }
    for pair in CURVE.windows(2) {
        let ((s0, v0), (s1, v1)) = (pair[0], pair[1]);
        if v <= v1 {
            return s0 + (s1 - s0) * (v - v0) / (v1 - v0);
        }
    }
    1.0
}

/// Counts what goes out and what comes in, and leans slowly toward what the voltage says.
#[derive(Clone, Copy, Debug, Default, PartialEq)]
pub struct Gauge {
    /// Share of charge. `None` before the first look.
    pub share: Option<f64>,
    /// Out of the battery since the start, whatever came back.
    pub used_wh: f64,
    /// Below zero while it is charged.
    pub watts: f64,
}

impl Gauge {
    fn update(&mut self, volts: f64, amps: f64, dt: f64) -> f64 {
        let by_volts = charge_from_volts(volts + PACK_OHM * amps);
        self.watts = volts * amps;
        let spent = self.watts * dt / 3600.0;
        self.used_wh += spent.max(0.0);
        let counted = self.share.unwrap_or(by_volts) - spent / USABLE_WH;
        let share = (counted + (dt / 900.0).min(1.0) * (by_volts - counted)).clamp(0.0, 1.0);
        self.share = Some(share);
        share
    }

    /// Does more come in than go out?
    #[must_use]
    pub fn charging(&self) -> bool {
        self.watts < -0.5
    }
}

macro_rules! parts {
    ($($one:ident $name:literal $easy:literal $full:literal $stop:literal $why:literal;)*) => {
        /// What can get too warm.
        #[derive(Clone, Copy, Debug, PartialEq, Eq)]
        pub enum Part { $(#[doc = $why] $one,)* }

        impl Part {
            /// All of them.
            pub const ALL: [Self; 5] = [$(Self::$one,)*];

            /// Its name on the screens.
            #[must_use]
            pub const fn name(self) -> &'static str {
                match self { $(Self::$one => $name,)* }
            }

            /// Below the first nothing changes. From there to the second the staff does less and less. At the third it
            /// stops. In °C.
            #[must_use]
            pub const fn limits(self) -> (f64, f64, f64) {
                match self { $(Self::$one => ($easy, $full, $stop),)* }
            }
        }
    };
}

parts! {
    Computer "computer" 72.0 82.0 88.0 "The CM5 slows itself down from 80 to 85 °C.";
    Accelerator "accelerator" 75.0 90.0 100.0 "An estimate.";
    Spine "spine" 48.0 58.0 65.0 "Bare metal beside a hand.";
    Head "head" 33.0 36.0 40.0 "The projector is rated to 35 °C.";
    Battery "battery" 48.0 55.0 59.0 "Cells are rated to 60 °C while discharging, and the board cuts at 60.";
}

/// Where the staff is on its way to or from the dock.
#[derive(Clone, Copy, Debug, Default, PartialEq, Eq)]
pub enum Dock {
    /// In somebody's hand.
    #[default]
    Away,
    /// Voltage on the contact, not yet for long enough.
    Landing,
    /// Charging.
    Docked,
    /// Charged.
    Full,
    /// Being taken out.
    Lifting,
}

impl Dock {
    /// Its name on the screens.
    #[must_use]
    pub const fn name(self) -> &'static str {
        match self {
            Self::Away => "away",
            Self::Landing => "landing",
            Self::Docked => "docked",
            Self::Full => "full",
            Self::Lifting => "lifting",
        }
    }

    /// Light waits while the staff is moved on or off.
    #[must_use]
    pub const fn moving(self) -> bool {
        matches!(self, Self::Landing | Self::Lifting)
    }

    /// Standing on it, charged or not.
    #[must_use]
    pub const fn stands(self) -> bool {
        matches!(self, Self::Docked | Self::Full)
    }
}

const SETTLE: f64 = 1.5;
/// On a sloping floor it never stands upright, and would stay dark for as long as it charges.
const ASKEW: f64 = 5.0;
const CLEAR: f64 = 1.0;

/// What was measured, ten times a second.
#[derive(Clone, Copy, Debug, PartialEq)]
pub struct Measured {
    /// Seconds, on any clock that only goes forward.
    pub now: f64,
    /// Seconds since the last time.
    pub dt: f64,
    /// °C, in the order of [`Part::ALL`]. `None`: the sensor does not answer.
    pub celsius: [Option<f64>; 5],
    /// Battery.
    pub pack_volts: f64,
    /// Out of it.
    pub pack_amps: f64,
    /// On the charging contacts.
    pub dock_volts: f64,
    /// How far the staff leans.
    pub lean_deg: f64,
}

/// Why the staff does less, or has to be dark.
#[derive(Clone, Copy, Debug, PartialEq)]
pub enum Reason {
    /// A part's sensor has been silent for more than five seconds, which counts as hot.
    Silent(Part),
    /// A part is warm.
    Warm(Part, f64),
    /// One is at its limit, or has been and is not cool yet.
    TooHot,
    /// The staff is being set down or lifted.
    Moving(Dock),
    /// Little is left in the battery.
    Low(f64),
    /// Nothing is.
    Empty,
}

impl fmt::Display for Reason {
    fn fmt(&self, f: &mut fmt::Formatter<'_>) -> fmt::Result {
        match self {
            Self::Silent(part) => write!(f, "{}: no temperature", part.name()),
            Self::Warm(part, celsius) => write!(f, "{} at {celsius:.0} °C", part.name()),
            Self::TooHot => f.write_str("too hot"),
            Self::Moving(dock) => write!(f, "dock: {}", dock.name()),
            Self::Low(share) => write!(f, "battery at {:.0}%", 100.0 * share),
            Self::Empty => f.write_str("battery empty"),
        }
    }
}

/// What the rest of the program has to do about it.
#[derive(Clone, Copy, Debug, PartialEq)]
pub struct Orders {
    /// Share of the picture's usual light.
    pub brightness: f64,
    /// Share of full speed for everything except finding heads.
    pub detector_rate: f64,
    /// Share of the fan's full speed.
    pub fan: f64,
    /// May there be light?
    pub laser: bool,
    /// Save everything and switch off.
    pub shut_down: bool,
    reasons: [Option<Reason>; 9],
}

impl Default for Orders {
    fn default() -> Self {
        Self { brightness: 1.0, detector_rate: 1.0, fan: 0.3, laser: true, shut_down: false, reasons: [None; 9] }
    }
}

impl Orders {
    /// Why, in the order of being found.
    pub fn reasons(&self) -> impl Iterator<Item = Reason> + '_ {
        self.reasons.iter().flatten().copied()
    }

    fn because(&mut self, reason: Reason) {
        if let Some(free) = self.reasons.iter_mut().find(|r| r.is_none()) {
            *free = Some(reason);
        }
    }
}

/// Call [`update`](Self::update) ten times a second.
#[derive(Clone, Copy, Debug, Default, PartialEq)]
pub struct Manager {
    /// The battery.
    pub gauge: Gauge,
    /// The dock.
    pub dock: Dock,
    dock_since: f64,
    strain: f64,
    silent: [Option<f64>; 5],
    hot_stop: bool,
}

impl Manager {
    fn follow_dock(&mut self, m: &Measured) {
        let (live, waited) = (m.dock_volts > 12.0, m.now - self.dock_since);
        let next = match self.dock {
            Dock::Away | Dock::Lifting if live => Dock::Landing,
            Dock::Docked | Dock::Full if !live => Dock::Lifting,
            Dock::Landing if !live => {
                if waited > 0.2 {
                    Dock::Lifting
                } else {
                    Dock::Away
                }
            }
            Dock::Landing if waited >= if m.lean_deg < 2.0 { SETTLE } else { ASKEW } => Dock::Docked,
            Dock::Lifting if waited >= CLEAR && m.lean_deg < 6.0 => Dock::Away,
            // The voltage is up, and hardly any current still flows in.
            Dock::Docked if m.pack_volts > SERIES * 4.17 && m.pack_amps > -0.3 => Dock::Full,
            Dock::Full if m.pack_volts < SERIES * 4.08 => Dock::Docked,
            same => same,
        };
        if next != self.dock {
            self.dock = next;
            self.dock_since = m.now;
        }
    }

    /// Takes what was measured, and says what to do.
    pub fn update(&mut self, m: &Measured) -> Orders {
        let mut orders = Orders::default();
        let share = self.gauge.update(m.pack_volts, m.pack_amps, m.dt);
        self.follow_dock(m);
        let (mut worst, mut stop) = (0.0_f64, false);
        for (i, part) in Part::ALL.into_iter().enumerate() {
            let Some(celsius) = m.celsius[i] else {
                // A dead sensor counts as a hot part, after a grace period.
                if m.now - *self.silent[i].get_or_insert(m.now) > 5.0 {
                    worst = 1.0;
                    orders.because(Reason::Silent(part));
                }
                continue;
            };
            self.silent[i] = None;
            let (easy, full, most) = part.limits();
            let strain = ((celsius - easy) / (full - easy)).clamp(0.0, 1.0);
            if strain > 0.0 {
                orders.because(Reason::Warm(part, celsius));
            }
            worst = worst.max(strain);
            // After a stop everything has to cool right down.
            stop = stop || celsius >= most || (self.hot_stop && celsius > easy);
        }
        self.hot_stop = stop;
        // Does less at once, more again only slowly: 2% a second.
        self.strain = worst.max(self.strain - 0.02 * m.dt);
        if stop {
            orders.because(Reason::TooHot);
        }
        if self.dock.moving() {
            orders.because(Reason::Moving(self.dock));
        }
        let (mut last, mut empty) = (false, false);
        if !self.dock.stands() {
            if share <= WARN {
                orders.because(Reason::Low(share));
            }
            last = share <= LAST;
            empty = share <= STOP || m.pack_volts < PACK_LOW;
            if empty {
                orders.because(Reason::Empty);
            }
        }
        orders.brightness = 1.0 - 0.6 * self.strain;
        orders.detector_rate = 1.0 - 0.75 * self.strain;
        orders.fan = 0.3 + 0.7 * self.strain;
        orders.laser = !(stop || self.dock.moving() || last || empty);
        orders.shut_down = empty;
        orders
    }
}
