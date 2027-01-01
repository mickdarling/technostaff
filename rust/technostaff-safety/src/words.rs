//! States, faults, holds and settings, with the names and limits that the interlock board's own program gives them.

/// A number on the serial line that stands for nothing. Whoever gets one has to treat the message as not received.
#[derive(Clone, Copy, Debug, PartialEq, Eq)]
pub struct Unknown(pub u8);

macro_rules! words {
    ($(#[$about:meta])* $name:ident { $($(#[$doc:meta])* $one:ident = $text:literal,)* }) => {
        $(#[$about])*
        #[derive(Clone, Copy, Debug, PartialEq, Eq, Hash)]
        #[repr(u8)]
        pub enum $name { $($(#[$doc])* $one,)* }

        impl $name {
            /// All of them, in the order of their numbers on the serial line.
            pub const ALL: &[Self] = &[$(Self::$one,)*];

            /// The word that the board's program and the screens use.
            #[must_use]
            pub const fn name(self) -> &'static str {
                match self { $(Self::$one => $text,)* }
            }
        }

        impl TryFrom<u8> for $name {
            type Error = Unknown;

            fn try_from(number: u8) -> Result<Self, Unknown> {
                Self::ALL.get(usize::from(number)).copied().ok_or(Unknown(number))
            }
        }
    };
}

words! {
    /// What the interlock is doing.
    State {
        /// Just powered: looks at everything, switches nothing.
        Start = "start",
        /// Laser supply off. Waits for a person to turn the key to arm.
        Safe = "safe",
        /// Relay open. Tries the solid-state switch, to prove that the cover or stop contact blocks it.
        Proof = "proof",
        /// Arming: works each switch in turn and looks for one that is stuck.
        Prove = "prove",
        /// Supply on. Waits for a steady scan from both photodiodes.
        Warm = "warm",
        /// Scanning.
        Lit = "lit",
        /// Supply on, picture must be black. Light returns by itself.
        Hold = "hold",
        /// Supply off and latched. [`Fault::release`] says what ends it.
        Fault = "fault",
        /// Key off, battery flat or Linux closing down: laser off, supply held up until Linux is done.
        Halt = "halt",
    }
}

words! {
    /// Why the picture has to be black for the moment.
    Hold {
        /// It does not have to.
        None = "none",
        /// The face mask is too old.
        Mask = "mask",
        /// Somebody is too near.
        Near = "near",
        /// No distance for too long.
        Node = "node",
        /// The computer asks for it.
        Asked = "asked",
        /// A steered mirror has not been seen to turn yet, or may turn too far for any face mask.
        Mirror = "mirror",
        /// The staff leans, and nobody holds the grip switch.
        Grip = "grip",
        /// All clear, but not yet for long enough.
        Settling = "settling",
    }
}

/// What ends a fault.
#[derive(Clone, Copy, Debug, PartialEq, Eq, Hash)]
#[repr(u8)]
pub enum Release {
    /// There is none.
    Nothing = 0,
    /// The cause has to go, then a person turns the key back to run.
    Key = 1,
    /// Power off and on.
    Power = 2,
}

macro_rules! faults {
    ($($one:ident $name:literal $ms:literal $release:ident $text:literal;)*) => {
        /// Why the laser's supply is off and stays off.
        #[derive(Clone, Copy, Debug, PartialEq, Eq, Hash)]
        #[repr(u8)]
        pub enum Fault { $(#[doc = $text] $one,)* }

        impl Fault {
            /// All of them, in the order of their numbers on the serial line.
            pub const ALL: &[Self] = &[$(Self::$one,)*];

            /// The word that the board's program and the screens use.
            #[must_use]
            pub const fn name(self) -> &'static str {
                match self { $(Self::$one => $name,)* }
            }

            /// Longest time from the event to both switches open, with the usual settings. 0: only looked for while
            /// arming, when there is no light yet.
            #[must_use]
            pub const fn limit_ms(self) -> u32 {
                match self { $(Self::$one => $ms,)* }
            }

            /// What ends it.
            #[must_use]
            pub const fn release(self) -> Release {
                match self { $(Self::$one => Release::$release,)* }
            }

            /// In words.
            #[must_use]
            pub const fn text(self) -> &'static str {
                match self { $(Self::$one => $text,)* }
            }
        }

        impl TryFrom<u8> for Fault {
            type Error = Unknown;

            fn try_from(number: u8) -> Result<Self, Unknown> {
                Self::ALL.get(usize::from(number)).copied().ok_or(Unknown(number))
            }
        }
    };
}

faults! {
    None "NONE" 0 Nothing "none";
    Config "CONFIG" 1 Power "settings outside their limits";
    Corrupt "CORRUPT" 1 Power "state word damaged";
    Tick "TICK" 10 Key "main loop ran late";
    SupplyStuck "SUPPLY_STUCK" 172 Power "laser supply present with everything switched off";
    SwitchStuck "SWITCH_STUCK" 172 Power "solid-state switch does not open";
    RelayStuck "RELAY_STUCK" 152 Power "relay does not let go";
    GateStuck "GATE_STUCK" 41 Power "open cover or stop button does not block the switch by itself";
    Stop "STOP" 2 Key "stop button";
    StopPair "STOP_PAIR" 23 Key "the two stop contacts disagree";
    Cover "COVER" 2 Key "head cover open";
    Filter "FILTER" 2 Key "filter not in place";
    BeamStuck "BEAM_STUCK" 2 Key "light on a photodiode without a break: the beam may be standing still";
    BeamGap "BEAM_GAP" 7 Key "scan rhythm lost";
    BeamRate "BEAM_RATE" 36 Key "scan rhythm wrong";
    NotDark "NOT_DARK" 72 Key "picture still lit after darkness was ordered";
    NoBeam "NO_BEAM" 0 Key "projector never started to scan";
    Heartbeat "HEARTBEAT" 17 Key "computer silent, or answering wrongly";
    Mask "MASK" 1002 Key "no new face mask for too long";
    Node "NODE" 2002 Key "distance sensors silent";
    Lean "LEAN" 32 Key "staff leaning too far";
    Fall "FALL" 52 Key "staff falling";
    Motion "MOTION" 107 Key "motion sensor silent, frozen or out of tune";
    Power "POWER" 102 Key "power monitor silent";
    Current "CURRENT" 32 Key "projector draws too much";
    Hot "HOT" 1002 Key "battery or head too hot";
    Thermistor "THERMISTOR" 1002 Key "temperature sensor open or shorted";
    Battery "BATTERY" 2012 Key "battery empty";
    RelayDead "RELAY_DEAD" 0 Key "relay does not pull in";
    NoSupply "NO_SUPPLY" 0 Key "laser supply does not come up";
    Mirror "MIRROR" 3 Key "steered mirror outside the angles its face mask was made for";
    MirrorSilent "MIRROR_SILENT" 8 Key "the mirror's own angle sensors silent";
    MirrorFrozen "MIRROR_FROZEN" 502 Key "the mirror's own angle sensors frozen";
    Swing "SWING" 42 Key "staff held level, and turning too fast";
    Grip "GRIP" 113 Key "the two contacts of the grip switch disagree";
    Aim "AIM" 13 Key "crown mirror not where the computer's face masks expect it";
    AimSilent "AIM_SILENT" 62 Key "grip switch and the mirror's resting place silent";
}

macro_rules! settings {
    ($($name:ident $least:literal $usual:literal $most:literal $text:literal;)*) => {
        /// Every limit of the interlock. They are part of the safety case: widening one is a change of design.
        #[derive(Clone, Copy, Debug, PartialEq, Eq)]
        pub struct Settings { $(#[doc = $text] pub $name: u32,)* }

        impl Default for Settings {
            fn default() -> Self {
                Self { $($name: $usual,)* }
            }
        }

        impl Settings {
            /// Name, least, usual and greatest value, and meaning of each.
            pub const TABLE: &[(&str, u32, u32, u32, &str)] = &[$((stringify!($name), $least, $usual, $most, $text),)*];

            /// Changes one of them by its name. `false`: there is none of that name.
            pub fn set(&mut self, name: &str, value: u32) -> bool {
                match name {
                    $(stringify!($name) => self.$name = value,)*
                    _ => return false,
                }
                true
            }

            /// Is each within its limits, and do they fit each other? If not, the interlock does not start.
            #[must_use]
            pub fn fit(&self) -> bool {
                $(($least..=$most).contains(&self.$name))&&*
                    && self.edges_min < self.edges_max
                    && self.mask_ms < self.mask_lost_ms
                    && self.node_ms < self.node_lost_ms
                    && self.flat_mv < self.pack_mv
            }
        }
    };
}

settings! {
    heartbeat_ms 8 15 19 "silence allowed from the computer";
    mask_ms 50 150 150 "oldest face mask that may be shown";
    mask_lost_ms 200 1000 1000 "after this long without a new mask, latch off";
    dark_ms 40 70 100 "time for the picture to go black when ordered";
    clear_ms 500 500 60000 "good data needed before light returns";
    hold_max_ms 1000 60000 300000 "longest wait in the dark before the supply is cut";
    arm_wait_ms 0 15000 30000 "time for whoever turned the key to step back";
    near_mm 600 600 5000 "nearest anyone may be";
    node_ms 40 200 200 "oldest distance reading that counts";
    node_lost_ms 200 2000 2000 "after this long without a distance, latch off";
    gap_us 3300 4500 6000 "longest gap in the scan rhythm; the gap between frames is about 3100";
    stuck_us 50 200 500 "longest unbroken light on a photodiode";
    edges_min 250 300 2000 "fewest photodiode pulses in 17 ms";
    edges_max 400 1600 4000 "most photodiode pulses in 17 ms";
    rate_percent 5 15 25 "change allowed from the rate learned at the start";
    boot_ms 1000 15000 30000 "time for the projector to start scanning";
    wake_ms 50 300 500 "time for light to return after a hold";
    steady_ms 100 200 2000 "steady rhythm needed before the scan is trusted";
    lean_cos2_ppm 956773 956773 999000 "cosine squared of the greatest lean, 12 degrees, in millionths";
    lean_ms 10 20 100 "how long a lean has to last";
    felt_cos2_ppm 821394 821394 956773 "the same for the accelerometer alone, 25 degrees";
    felt_ms 50 100 200 "how long that has to last";
    fall_counts 1000 1640 2500 "acceleration below this is a fall; 4096 is 1 g";
    fall_ms 20 40 80 "how long a fall has to last";
    motion_ms 20 100 100 "silence allowed from the motion sensor";
    power_ms 20 100 200 "silence allowed from the power monitor";
    laser_ma 300 1000 1500 "greatest supply current, at battery voltage";
    hot_dc 300 600 600 "greatest temperature, in tenths of a degree Celsius";
    pack_mv 11000 11600 13000 "battery counts as empty below this";
    flat_mv 10400 11200 11600 "below this the staff turns itself off, whatever the key says";
    halt_ms 2000 25000 60000 "longest time the supply is held up for Linux";
    mirror_axes 0 0 2 "axes of a steered mirror to watch; 0 without one";
    mirror_ms 2 5 10 "silence allowed from the mirror's own sensors";
    mirror_lead_ms 0 4 5 "how far ahead the glass's turning is followed";
    mirror_wide 182 4551 6372 "the most the computer may allow the glass to either side; 182 is one degree";
    mirror_swing 546 1092 3640 "how far each axis has to turn in the dark before the laser starts";
    aim_mode 0 0 1 "1 for a staff that may be held level and shine straight ahead";
    aim_ms 20 60 100 "silence allowed from the grip switch and the mirror's resting place";
    grip_ms 200 300 2000 "how long the grip switch has to be held before the staff may lean";
    regrip_ms 0 10000 30000 "how long a level staff may wait in the dark for the grip switch";
    dip_sin2_ppm 0 250000 500000 "sine squared of how far below level it may point, 30 degrees, in millionths";
    swing_counts 2857 5143 6857 "fastest turn while it leans, 90 degrees a second";
    swing_ms 10 30 100 "how long that has to last";
    weight_counts 2048 2867 3482 "acceleration below this, while it leans, is a fall; 4096 is 1 g";
    weight_ms 20 40 80 "how long that fall has to last";
}
