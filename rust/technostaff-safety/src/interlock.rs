//! Once a millisecond: may the projector have power?
//!
//! The same rules as `firmware/interlock_mcu/interlock_fsm.c`, written a second time. The tests give both the same
//! inputs, millisecond by millisecond, and every output has to agree. On the staff the small board runs the C program,
//! and only the board can cut the laser. This one is for the staff's computer: to replay what a board did, to notice a
//! board that does something else, and to test the rest of the program against.
//!
//! What no program can do: protect an eye from a beam that has stopped moving. That takes about a microsecond, and only
//! the filter is in time. See `docs/ARCHITECTURE.md`, section 3.

use crate::hand::{Grip, Hand};
use crate::lean::{Balance, Motion};
use crate::words::{Fault, Hold, Release, Settings, State};

/// A window that allows every angle: only for a picture that is black all over.
pub const ANYWHERE: u32 = 32767;

const LIVE_MV: i32 = 2000; // more than this on a line means it is powered
const GOOD_MV: i32 = 9000; // less than this is not a working supply
const EMPTY_MS: u32 = 150; // the line's own resistor needs about 100 ms to drain it
const FLAT_MS: u32 = 10_000; // a battery sags for a moment when a motor starts; this is no moment
const KEYED_MS: u32 = 50; // the key's pulse lasts six times as long; a supply that bounces as it dies does not
const SLOTS: usize = 17; // one more than a picture's 16.7 ms

/// One photodiode since the last step.
#[derive(Clone, Copy, Debug, Default, PartialEq, Eq)]
pub struct Light {
    /// Pulses.
    pub edges: u32,
    /// Longest time without one, counting one still running.
    pub gap_us: u32,
    /// Longest unbroken light, counting light still on.
    pub high_us: u32,
}

/// What the power monitor measured.
#[derive(Clone, Copy, Debug, Default, PartialEq, Eq)]
pub struct Power {
    /// The battery.
    pub pack_mv: i32,
    /// Behind the solid-state switch.
    pub switch_mv: i32,
    /// Behind the relay as well: what the projector gets.
    pub laser_mv: i32,
    /// And how much it takes.
    pub laser_ma: i32,
}

/// Where the glass of a steered mirror may be, in 65,536ths of a turn.
#[derive(Clone, Copy, Debug, Default, PartialEq, Eq)]
pub struct Window {
    /// The middle.
    pub at: u32,
    /// And how far to either side.
    pub half: u32,
}

/// The computer's answer to the board.
#[derive(Clone, Copy, Debug, Default, PartialEq, Eq)]
pub struct Beat {
    /// [`answer`] to the newest challenge or the one before.
    pub answer: u32,
    /// Counts face masks.
    pub mask_number: u32,
    /// Age of the camera's picture behind that mask, when the answer was sent.
    pub mask_age_ms: u32,
    /// The computer wants black.
    pub dark: bool,
    /// Linux is closing down. Once it has gone silent, the supply may go.
    pub halted: bool,
    /// The face masks are for light that goes straight out of the top, past the mirror.
    pub straight: bool,
    /// For a projector that looks into a steered mirror, and then always.
    pub window: Option<[Window; 2]>,
}

/// What the sensors on the glass itself say, which its drive does not use.
#[derive(Clone, Copy, Debug, Default, PartialEq, Eq)]
pub struct Glass {
    /// Counts the messages.
    pub number: u32,
    /// Which sensors answered without an error.
    pub good: [bool; 2],
    /// Angles, in 65,536ths of a turn.
    pub turn: [u32; 2],
}

/// One reading of everything. For a switch, `true` is the state that allows light.
#[derive(Clone, Copy, Debug, Default, PartialEq, Eq)]
pub struct Input {
    /// A clock that wraps.
    pub now_ms: u32,
    /// The key stands on run or arm.
    pub key_run: bool,
    /// The key stands on arm.
    pub key_arm: bool,
    /// First contact of the stop button. Both are fed through the arming key.
    pub stop1_ok: bool,
    /// Second contact.
    pub stop2_ok: bool,
    /// The head's cover is on.
    pub cover_ok: bool,
    /// The filter is in place.
    pub filter_ok: bool,
    /// The relay's mirror contact is closed: it has let go.
    pub relay_open: bool,
    /// The two photodiodes.
    pub light: [Light; 2],
    /// A new reading of the motion sensor.
    pub motion: Option<Motion>,
    /// A new reading of the power monitor.
    pub power: Option<Power>,
    /// Battery, in tenths of a degree. `None`: the sensor is open or shorted.
    pub battery_dc: Option<i32>,
    /// Head, the same.
    pub head_dc: Option<i32>,
    /// A message from the computer.
    pub beat: Option<Beat>,
    /// A message from the distance sensors: the nearest thing, in mm.
    pub node_mm: Option<u32>,
    /// A message from the sensors on a steered mirror.
    pub glass: Option<Glass>,
    /// A message from a staff that may be held level.
    pub hand: Option<Hand>,
}

/// What the board does, and what it tells the computer.
#[derive(Clone, Copy, Debug, PartialEq, Eq)]
pub struct Output {
    /// Solid-state switch on.
    pub solid: bool,
    /// One more millisecond of pulses for the relay.
    pub pump: bool,
    /// The computer may show a picture.
    pub light_ok: bool,
    /// Keep the main supply on: the key only starts it.
    pub sys_hold: bool,
    /// The key was turned to arm, and the laser starts as soon as nothing holds it.
    pub waiting: bool,
    /// What it is doing.
    pub state: State,
    /// Why it is off. In [`State::Safe`] only a remark: the reason why arming would be refused.
    pub fault: Fault,
    /// Why the picture has to be black.
    pub hold: Hold,
    /// To be answered in the next messages.
    pub challenge: u32,
    /// The cover's contact was proved to block the switch, since the power came.
    pub proved_cover: bool,
    /// And the stop button's.
    pub proved_stop: bool,
    /// How long the relay took to let go, at the last arming.
    pub release_ms: u32,
}

/// What the computer has to send back. It depends on the number of the newest face mask, so the program that makes the
/// masks has to work it out.
#[must_use]
pub const fn answer(challenge: u32, mask_number: u32) -> u32 {
    let x = challenge.wrapping_mul(40503).wrapping_add(mask_number.wrapping_mul(25173)).wrapping_add(13849) & 0xffff;
    (x ^ (x >> 7) ^ (challenge << 3)) & 0xffff
}

/// Arming works each switch by itself. Nothing before `Make` can put a voltage on the projector's line.
#[derive(Clone, Copy, Debug, PartialEq, Eq)]
enum Step {
    Empty,
    Switch,
    Relay,
    Release,
    Pull,
    Make,
}

/// As [`State`], but a step of arming exists only while arming.
#[derive(Clone, Copy, Debug, PartialEq, Eq)]
enum Phase {
    Start,
    Safe,
    Proof,
    Prove(Step),
    Warm,
    Lit,
    Hold,
    Fault,
    Halt,
}

impl Phase {
    const fn state(self) -> State {
        match self {
            Self::Start => State::Start,
            Self::Safe => State::Safe,
            Self::Proof => State::Proof,
            Self::Prove(_) => State::Prove,
            Self::Warm => State::Warm,
            Self::Lit => State::Lit,
            Self::Hold => State::Hold,
            Self::Fault => State::Fault,
            Self::Halt => State::Halt,
        }
    }

    const fn powered(self) -> bool {
        matches!(self, Self::Prove(_) | Self::Warm | Self::Lit | Self::Hold)
    }

    /// Solid-state switch and relay. They follow from this alone.
    const fn switches(self) -> (bool, bool) {
        match self {
            Self::Warm | Self::Lit | Self::Hold | Self::Prove(Step::Make) => (true, true),
            Self::Proof | Self::Prove(Step::Switch) => (true, false),
            Self::Prove(Step::Relay | Step::Pull) => (false, true),
            _ => (false, false),
        }
    }
}

/// The main supply feeds everything, this program too. The key only starts it, so this program is able to end it.
#[derive(Clone, Copy, Debug, PartialEq, Eq)]
enum Main {
    /// Power has only just come, and the key has not yet been on for long enough.
    Unheld,
    Held,
    LetGo,
    /// Let go, and the key has been seen on off since.
    KeyOff,
}

#[derive(Clone, Copy, Debug, Default)]
struct Contact {
    raw: bool,
    since: u32,
    level: bool,
}

const RUN: usize = 0;
const ARM: usize = 1;
const STOP1: usize = 2;
const STOP2: usize = 3;
const COVER: usize = 4;
const FILTER: usize = 5;

/// Since when each of these has been true.
#[derive(Clone, Copy, Debug, Default)]
struct Since {
    lean: u32,
    felt: u32,
    fall: u32,
    weight: u32,
    swing: u32,
    hot: u32,
    deaf: u32,
    battery: u32,
    current: u32,
    pair: u32,
    flat: u32,
    live: u32,
    steady: u32,
}

/// Remembers since when `bad` has been true, and says whether that is `ms` or longer.
pub(crate) fn lasting(now: u32, since: &mut u32, bad: bool, ms: u32) -> bool {
    if !bad {
        *since = now;
    }
    bad && now.wrapping_sub(*since) >= ms
}

/// One axis of a steered mirror: its last three places, newest first, and how far it swung in the dark.
#[derive(Clone, Copy, Debug, Default)]
struct Axis {
    window: Window,
    turn: [u32; 3],
    turned: u32,
    from: u32,
    low: i32,
    high: i32,
    swung: bool,
}

/// From one angle to another by the shorter way round.
const fn apart(from: u32, to: u32) -> i32 {
    let d = (to.wrapping_sub(from) & 0xffff) as i32;
    if d < 0x8000 { d } else { d - 0x10000 }
}

/// The interlock. Call [`step`](Self::step) once a millisecond.
#[derive(Clone, Debug)]
pub struct Interlock {
    set: Settings,
    phase: Phase,
    fault: Fault,
    hold: Hold,
    started: bool,
    settled: bool,
    blocked: bool,
    now: u32,
    born: u32,
    entered: u32,
    stepped: u32,
    off_since: u32,
    contacts: [Contact; 6],
    arm_seen_low: bool,
    low_since: u32,
    wanted: Option<u32>,
    beat_at: Option<u32>,
    beat: Beat,
    mask_at: u32,
    challenge: u32,
    last_challenge: u32,
    challenge_at: u32,
    node: Option<(u32, u32)>,
    clear_at: u32,
    balance: Balance,
    power_at: Option<u32>,
    power: Power,
    since: Since,
    main: Main,
    window: [[u32; SLOTS]; 2],
    total: [u32; 2],
    slot: usize,
    learned: Option<[u32; 2]>,
    proved_cover: bool,
    proved_stop: bool,
    release_ms: u32,
    axes: [Axis; 2],
    glass_at: [u32; 3],
    glasses: u32,
    glass_number: u32,
    grip: Grip,
}

impl Interlock {
    /// `seed` starts the challenges. `cut`: the chip starts because its power had gone. Otherwise it was only reset, and
    /// the staff is running.
    #[must_use]
    pub fn new(set: Settings, seed: u32, cut: bool) -> Self {
        let first = if seed & 0xffff == 0 { 0xace1 } else { seed & 0xffff };
        Self {
            set,
            phase: Phase::Start,
            fault: Fault::None,
            hold: Hold::None,
            started: false,
            settled: false,
            blocked: false,
            now: 0,
            born: 0,
            entered: 0,
            stepped: 0,
            off_since: 0,
            contacts: [Contact::default(); 6],
            arm_seen_low: false,
            low_since: 0,
            wanted: None,
            beat_at: None,
            beat: Beat::default(),
            mask_at: 0,
            challenge: first,
            last_challenge: first,
            challenge_at: 0,
            node: None,
            clear_at: 0,
            balance: Balance::default(),
            power_at: None,
            power: Power::default(),
            since: Since::default(),
            main: if cut { Main::Unheld } else { Main::Held },
            window: [[0; SLOTS]; 2],
            total: [0; 2],
            slot: 0,
            learned: None,
            proved_cover: false,
            proved_stop: false,
            release_ms: 0,
            axes: [Axis::default(); 2],
            glass_at: [0; 3],
            glasses: 0,
            glass_number: 0,
            grip: Grip::default(),
        }
    }

    // --- small tools -------------------------------------------------------------------------------------------------

    const fn age(&self, then: u32) -> u32 {
        self.now.wrapping_sub(then)
    }

    /// Never heard, or not for this long.
    fn silent(&self, last: Option<u32>, ms: u32) -> bool {
        last.is_none_or(|at| self.age(at) >= ms)
    }

    /// Is the last reading of the power monitor at most 20 ms old?
    fn power_fresh(&self) -> bool {
        !self.silent(self.power_at, 21)
    }

    const fn on(&self, contact: usize) -> bool {
        self.contacts[contact].level
    }

    const fn enter(&mut self, phase: Phase) {
        self.phase = phase;
        self.entered = self.now;
        self.stepped = self.now;
    }

    const fn next(&mut self, step: Step) {
        self.phase = Phase::Prove(step);
        self.stepped = self.now;
    }

    const fn fail(&mut self, fault: Fault) {
        self.fault = fault;
        self.grip.forget();
        self.wanted = None;
        self.arm_seen_low = false;
        self.low_since = self.now;
        self.enter(Phase::Fault);
    }

    /// Axes of the steered mirror, if there is one.
    fn mirror(&self) -> &[Axis] {
        &self.axes[..self.count()]
    }

    const fn count(&self) -> usize {
        if self.set.mirror_axes < 2 { self.set.mirror_axes as usize } else { 2 }
    }

    // --- reading the inputs ------------------------------------------------------------------------------------------

    fn read_contacts(&mut self, input: &Input) {
        let now = self.now;
        let raw = [input.key_run, input.key_arm, input.stop1_ok, input.stop2_ok, input.cover_ok, input.filter_ok];
        for (contact, raw) in self.contacts.iter_mut().zip(raw) {
            if raw != contact.raw {
                contact.raw = raw;
                contact.since = now;
            }
            // Off counts at the second reading. On has to hold for 20 ms.
            if now.wrapping_sub(contact.since) >= if raw { 20 } else { 1 } {
                contact.level = raw;
            }
        }
        // The key on run for 200 ms is what a person has to do before arming, every time.
        if !self.on(RUN) || self.on(ARM) || self.contacts[ARM].raw {
            self.low_since = now;
        }
        if self.age(self.low_since) >= 200 {
            self.arm_seen_low = true;
        }
    }

    fn read_light(&mut self, input: &Input, passed: u32) {
        for _ in 0..passed.min(SLOTS as u32) {
            self.slot = (self.slot + 1) % SLOTS;
            for (window, total) in self.window.iter_mut().zip(&mut self.total) {
                *total -= window[self.slot];
                window[self.slot] = 0;
            }
        }
        for (i, light) in input.light.iter().enumerate() {
            let edges = light.edges.min(10_000);
            self.window[i][self.slot] += edges;
            self.total[i] += edges;
        }
    }

    fn mask_age(&self) -> u32 {
        let waited = self.age(self.mask_at);
        if waited > 0xff_ffff { waited } else { waited + self.beat.mask_age_ms.min(0xffff) }
    }

    fn read_beat(&mut self, beat: Option<Beat>) {
        if self.age(self.challenge_at) >= 20 {
            self.last_challenge = self.challenge;
            self.challenge = (self.challenge >> 1) ^ if self.challenge & 1 == 1 { 0xb400 } else { 0 };
            self.challenge_at = self.now;
        }
        let Some(beat) = beat else { return };
        let right = |challenge| beat.answer == answer(challenge, beat.mask_number);
        // A wrong answer counts as silence. So does a computer that knows nothing of the mirror, or of one that is not
        // there: then nobody would watch it.
        if !(right(self.challenge) || right(self.last_challenge)) || beat.window.is_some() != (self.count() > 0) {
            return;
        }
        if beat.straight && self.set.aim_mode == 0 {
            return;
        }
        for (axis, window) in self.axes.iter_mut().zip(beat.window.unwrap_or_default()) {
            axis.window = Window { at: window.at & 0xffff, half: window.half.min(ANYWHERE) };
        }
        // A mask seen before keeps the older of two ages: the one it has here, and the one the computer reports now.
        let (at, age) = (self.mask_at, self.beat.mask_age_ms);
        let newer =
            self.beat_at.is_none() || beat.mask_number != self.beat.mask_number || beat.mask_age_ms > self.mask_age();
        self.beat = beat;
        if newer {
            self.mask_at = self.now;
        } else {
            (self.mask_at, self.beat.mask_age_ms) = (at, age);
        }
        self.beat_at = Some(self.now);
    }

    /// Where the glass really is, whatever its drive believes.
    fn read_glass(&mut self, glass: Option<Glass>) {
        let (now, count, first) = (self.now, self.count(), self.glasses == 0);
        let Some(glass) = glass else { return };
        if count == 0 || !glass.good[..count].iter().all(|&good| good) {
            return;
        }
        if !first && glass.number == self.glass_number {
            return; // the same message again counts as silence
        }
        self.glass_number = glass.number;
        self.glass_at = [now, self.glass_at[0], self.glass_at[1]];
        let swing = self.set.mirror_swing as i32;
        for (axis, turn) in self.axes[..count].iter_mut().zip(glass.turn) {
            axis.turn = [turn & 0xffff, axis.turn[0], axis.turn[1]];
            if first || axis.turn[0] != axis.turn[1] {
                axis.turned = now;
            }
            // Before arming the glass is led to and fro in a narrow window. Only a sensor that sits on this axis, runs
            // the right way and moves with the glass can stay inside.
            let (half, off) = (axis.window.half as i32, apart(axis.window.at, axis.turn[0]));
            if half > swing / 3 || off > half || off < -half {
                axis.from = axis.turn[0];
                (axis.low, axis.high) = (0, 0);
            }
            let off = apart(axis.from, axis.turn[0]);
            axis.low = axis.low.min(off);
            axis.high = axis.high.max(off);
            if axis.high - axis.low >= swing {
                axis.swung = true;
            }
        }
        self.glasses = (self.glasses + 1).min(3);
    }

    fn forget_swing(&mut self) {
        for axis in &mut self.axes {
            axis.swung = false;
            axis.from = axis.turn[0];
            (axis.low, axis.high) = (0, 0);
        }
    }

    // --- judging them ------------------------------------------------------------------------------------------------

    /// Outside its window, or turning so fast that it will be before the light is off?
    fn astray(&self, axis: &Axis) -> bool {
        let (half, off) = (axis.window.half as i32, apart(axis.window.at, axis.turn[0]));
        if half >= ANYWHERE as i32 {
            return false;
        }
        let took = self.glass_at[0].wrapping_sub(self.glass_at[2]);
        let mut then = off;
        if self.glasses == 3 && took != 0 && took <= 2 * self.set.mirror_ms {
            then += apart(axis.turn[2], axis.turn[0]) * self.set.mirror_lead_ms as i32 / took as i32;
        }
        off.abs() > half || then.abs() > half
    }

    fn mirror_trouble(&self) -> Fault {
        if self.count() == 0 {
            Fault::None
        } else if self.glasses == 0 || self.age(self.glass_at[0]) >= self.set.mirror_ms {
            Fault::MirrorSilent
        } else if self.mirror().iter().any(|axis| self.astray(axis)) {
            Fault::Mirror
        } else if self.mirror().iter().any(|axis| self.age(axis.turned) >= 500) {
            Fault::MirrorFrozen // a live sensor always trembles in its last digits
        } else {
            Fault::None
        }
    }

    /// Only for a staff that may be held level.
    fn aim_trouble(&self) -> Fault {
        let stowed = self.grip.stowed(&self.set);
        if self.set.aim_mode == 0 {
            Fault::None
        } else if self.grip.silent(&self.set) {
            Fault::AimSilent
        } else if !self.beat.dark && self.beat.straight != stowed {
            Fault::Aim
        } else if stowed && self.grip.ahead(self.set.node_lost_ms).is_none() {
            Fault::Node
        } else {
            Fault::None
        }
    }

    /// Tests with a memory have to run every time, so all of them run before the first finding is returned.
    fn trouble(&mut self, input: &Input) -> Fault {
        let (now, set, known) = (self.now, self.set, self.power_at.is_some());
        let (battery, head) = (input.battery_dc, input.head_dc);
        let deaf = battery.is_none() || head.is_none();
        let hot = !deaf && battery.max(head).is_some_and(|t| t > set.hot_dc as i32);
        let armed = self.on(ARM);
        let balance = &self.balance;
        let since = &mut self.since;
        let leans = balance.leans(set.lean_cos2_ppm);
        // In somebody's hands it may lean, and other limits hold.
        let aimed = self.grip.allows(leans, &set);
        let (leans, feels) = if aimed {
            (balance.dips(set.dip_sin2_ppm), balance.torn(set.felt_cos2_ppm))
        } else {
            (leans, balance.feels_a_lean(set.felt_cos2_ppm))
        };
        let lean_long = lasting(now, &mut since.lean, leans, set.lean_ms);
        let felt_long = lasting(now, &mut since.felt, feels, set.felt_ms);
        let fall_long = lasting(now, &mut since.fall, balance.falls(set.fall_counts), set.fall_ms);
        let light = aimed && balance.falls(set.weight_counts);
        let light_long = lasting(now, &mut since.weight, light, set.weight_ms);
        let swing_long = lasting(now, &mut since.swing, aimed && balance.swings(set.swing_counts), set.swing_ms);
        let split_long = self.grip.split(&set);
        let hot_long = lasting(now, &mut since.hot, hot, 1000);
        let deaf_long = lasting(now, &mut since.deaf, deaf, 1000);
        let low = known && self.power.pack_mv < set.pack_mv as i32;
        let low_long = lasting(now, &mut since.battery, low, 2000);
        let much = known && self.power.laser_ma > set.laser_ma as i32;
        let much_long = lasting(now, &mut since.current, much, 20);
        let apart = armed && self.contacts[STOP1].level != self.contacts[STOP2].level;
        let apart_long = lasting(now, &mut since.pair, apart, 20);

        // Both stop contacts are fed through the arming key.
        if armed && !self.on(STOP1) && !self.on(STOP2) {
            Fault::Stop
        } else if armed && apart_long {
            Fault::StopPair
        } else if !self.on(COVER) {
            Fault::Cover
        } else if !self.on(FILTER) {
            Fault::Filter
        } else if fall_long || light_long {
            Fault::Fall
        } else if swing_long {
            Fault::Swing
        } else if lean_long || (felt_long && !aimed) {
            Fault::Lean
        } else if felt_long || self.balance.lost(now, set.motion_ms) {
            Fault::Motion
        } else if self.silent(self.power_at, set.power_ms) {
            Fault::Power
        } else if much_long {
            Fault::Current
        } else if low_long {
            Fault::Battery
        } else if deaf_long {
            Fault::Thermistor
        } else if hot_long {
            Fault::Hot
        } else if self.silent(self.beat_at, set.heartbeat_ms) {
            Fault::Heartbeat
        } else if self.silent(self.node.map(|(at, _)| at), set.node_lost_ms) {
            Fault::Node
        } else if self.mask_age() >= set.mask_lost_ms {
            Fault::Mask
        } else {
            match (self.mirror_trouble(), self.aim_trouble()) {
                (Fault::None, Fault::None) if split_long => Fault::Grip,
                (Fault::None, Fault::None) if input.light.iter().any(|l| l.high_us > set.stuck_us) => Fault::BeamStuck,
                (Fault::None, found) | (found, _) => found,
            }
        }
    }

    /// May there be light at all? The board cannot see where the eyes are. But it does not let a computer allow every
    /// angle: that would be the same as no watch.
    fn mirror_led(&self) -> bool {
        self.mirror().iter().all(|axis| axis.swung && axis.window.half <= self.set.mirror_wide)
    }

    fn hold_reason(&mut self) -> Hold {
        // Light that goes straight out is watched straight ahead. The sensors round the crown see only the holder.
        let near = if self.grip.stowed(&self.set) {
            self.grip.ahead(self.set.node_ms)
        } else {
            self.node.filter(|&(at, _)| self.age(at) < self.set.node_ms).map(|(_, mm)| mm)
        };
        let why = if self.mask_age() >= self.set.mask_ms {
            Hold::Mask
        } else if near.is_none() {
            Hold::Node
        } else if near.is_some_and(|mm| mm < self.set.near_mm) {
            Hold::Near
        } else if self.beat.dark {
            Hold::Asked
        } else if !self.mirror_led() {
            Hold::Mirror
        } else if self.grip.loose {
            Hold::Grip
        } else if self.age(self.clear_at) < self.set.clear_ms {
            return Hold::Settling;
        } else {
            return Hold::None;
        };
        self.clear_at = self.now;
        why
    }

    /// With both switches told to open, is anything still live?
    fn stuck(&self, input: &Input) -> Fault {
        if self.age(self.off_since) < EMPTY_MS {
            Fault::None
        } else if !input.relay_open {
            Fault::RelayStuck
        } else if !self.power_fresh() {
            Fault::None // no fresh reading: POWER will say so
        } else if self.power.switch_mv > LIVE_MV {
            Fault::SwitchStuck
        } else if self.power.laser_mv > LIVE_MV {
            Fault::SupplyStuck
        } else {
            Fault::None
        }
    }

    fn main_supply(&mut self) {
        let now = self.now;
        let live = self.power_fresh() && self.power.laser_mv > LIVE_MV && self.age(self.off_since) >= EMPTY_MS;
        let low = self.power_at.is_some() && self.power.pack_mv < self.set.flat_mv as i32;
        let flat = lasting(now, &mut self.since.flat, low, FLAT_MS);
        let closing = self.beat_at == Some(now) && self.beat.halted;
        // Both switches have long been told to open, and the laser's line is live all the same.
        let defied = lasting(now, &mut self.since.live, live, 20);
        // After a power cut a person has to turn the key, and nothing else will do: not the last bounce of a supply that
        // was let go on purpose, and not a USB cable on the bench.
        if self.main == Main::Unheld {
            if !self.on(RUN) || self.age(self.contacts[RUN].since) < KEYED_MS {
                return;
            }
            self.main = Main::Held;
        }
        if self.phase != Phase::Halt && self.settled && (!self.on(RUN) || flat || closing) {
            self.enter(Phase::Halt);
            if flat {
                self.fault = Fault::Battery;
            }
        }
        // Both have failed, and this is the last thing left to open. Linux is not asked: a damaged file is the lesser
        // evil.
        if defied && self.main == Main::Held {
            self.enter(Phase::Halt);
            self.fault = Fault::SupplyStuck;
            self.main = Main::LetGo;
        }
        if self.phase != Phase::Halt {
            return;
        }
        if self.main == Main::Held {
            let gone = self.beat.halted && self.beat_at.is_some_and(|at| self.age(at) >= 2000);
            if gone || self.age(self.entered) >= self.set.halt_ms {
                self.main = Main::LetGo;
            }
        } else if !self.on(RUN) {
            self.main = Main::KeyOff;
        } else if self.main == Main::KeyOff {
            // A new turn of the key, and something else has kept this chip alive: a USB cable.
            self.main = Main::Held;
            self.enter(Phase::Start);
        }
    }

    fn rhythm(&self, input: &Input, i: usize) -> bool {
        let (low, high) = self.learned.map_or((self.set.edges_min, self.set.edges_max), |learned| {
            let part = |percent| learned[i] * percent / 100;
            (part(100 - self.set.rate_percent), part(100 + self.set.rate_percent))
        });
        input.light[i].gap_us <= self.set.gap_us && (low..=high).contains(&self.total[i])
    }

    // --- what to do in each state ------------------------------------------------------------------------------------

    fn safe(&mut self, input: &Input, found: Fault) {
        self.fault = found; // only a remark here: the reason why arming would be refused
        if !self.on(ARM) {
            self.wanted = None;
        }
        if let Some(since) = self.wanted {
            // Whoever turned the key stands within its reach, so within near_mm. Wait until they step back.
            if found != Fault::None || self.age(since) >= self.set.arm_wait_ms {
                self.wanted = None;
            } else if self.hold == Hold::None {
                self.wanted = None;
                self.enter(Phase::Prove(Step::Empty));
            }
            return;
        }
        // Let the stop contacts' readings settle: the key has just fed them.
        if !self.on(ARM) || !self.arm_seen_low || self.age(self.contacts[ARM].since) < 60 {
            return;
        }
        self.arm_seen_low = false; // one try for each turn of the key
        self.low_since = self.now;
        if found == Fault::Cover || (found == Fault::Stop && self.on(COVER)) {
            // A chance to test the wired gate: the relay stays open and is seen to be open.
            let both = found == Fault::Cover && !self.on(STOP2);
            if input.relay_open && self.power.laser_mv < LIVE_MV && !both {
                self.enter(Phase::Proof);
            }
        } else if found == Fault::None {
            self.wanted = Some(self.now);
            self.forget_swing(); // the mirror has to be seen to turn, every time
            self.grip.forget(); // and the grip switch to be open
        }
    }

    fn proof(&mut self, input: &Input, found: Fault) {
        let t = self.age(self.entered);
        if self.power_fresh() && t >= 15 && self.power.switch_mv > LIVE_MV {
            self.fail(Fault::GateStuck);
        } else if !matches!(found, Fault::Cover | Fault::Stop) || !input.relay_open || !self.on(ARM) {
            self.enter(Phase::Safe); // something moved: no result
        } else if t >= 40 {
            if self.power_fresh() {
                self.proved_cover |= found == Fault::Cover;
                self.proved_stop |= found == Fault::Stop;
            }
            self.enter(Phase::Safe);
        }
    }

    fn prove(&mut self, input: &Input, step: Step) {
        let t = self.age(self.stepped);
        // The reading was taken in this step.
        let fresh = self.power_at.is_some_and(|at| self.age(at).saturating_add(10) < t);
        let (switch_live, laser_live) = (self.power.switch_mv > LIVE_MV, self.power.laser_mv > LIVE_MV);
        let open = input.relay_open;
        match step {
            Step::Empty if open && fresh && !switch_live && !laser_live => self.next(Step::Switch),
            Step::Empty if t >= 2 * EMPTY_MS => self.fail(match (open, switch_live, laser_live) {
                (false, _, _) => Fault::RelayStuck,
                (true, true, _) => Fault::SwitchStuck,
                (true, false, true) => Fault::SupplyStuck,
                (true, false, false) => Fault::Power,
            }),
            Step::Switch if fresh && laser_live => self.fail(Fault::RelayStuck),
            Step::Switch if t >= 40 && (!fresh || self.power.switch_mv < GOOD_MV) => self.fail(Fault::NoSupply),
            Step::Switch if t >= 40 => self.next(Step::Relay),
            Step::Relay if t >= 60 && open => self.fail(Fault::RelayDead),
            Step::Relay if t >= 60 && fresh && switch_live => self.fail(Fault::SwitchStuck),
            Step::Relay if t >= 60 => self.next(Step::Release),
            Step::Release if open => {
                self.release_ms = t;
                self.next(Step::Pull);
            }
            Step::Release if t >= 40 => self.fail(Fault::RelayStuck),
            // The relay closes first and opens last, so its contacts never break a current.
            Step::Pull if t >= 40 && open => self.fail(Fault::RelayDead),
            Step::Pull if t >= 40 => self.next(Step::Make),
            Step::Make if fresh && self.power.laser_mv > GOOD_MV => {
                self.learned = None;
                self.since.steady = self.now;
                self.enter(Phase::Warm);
            }
            Step::Make if t >= 60 => self.fail(Fault::NoSupply),
            _ => {}
        }
    }

    fn warm(&mut self, input: &Input) {
        let good = self.rhythm(input, 0) && self.rhythm(input, 1);
        let before = self.learned.is_some();
        let enough = if before { 20 } else { self.set.steady_ms };
        let steady = lasting(self.now, &mut self.since.steady, good, enough);
        if self.hold != Hold::None {
            self.enter(Phase::Hold);
        } else if steady {
            self.learned.get_or_insert(self.total);
            self.enter(Phase::Lit);
        } else if self.age(self.entered) >= if before { self.set.wake_ms } else { self.set.boot_ms } {
            self.fail(if before { Fault::BeamGap } else { Fault::NoBeam });
        }
    }

    fn lit(&mut self, input: &Input) {
        if self.blocked {
            return; // the supply is off already, and the switch will be named in a moment, not the beam
        }
        if self.hold != Hold::None {
            self.enter(Phase::Hold);
            return;
        }
        for (i, light) in input.light.iter().enumerate() {
            if light.gap_us > self.set.gap_us {
                self.fail(Fault::BeamGap);
                return;
            }
            // In a pause the count sinks too: wait and see whether it is the gap between frames or the end.
            if light.gap_us < 1000 && !self.rhythm(input, i) {
                self.fail(Fault::BeamRate);
                return;
            }
        }
    }

    fn held(&mut self) {
        let t = self.age(self.entered);
        if t >= self.set.dark_ms && self.total.iter().any(|&n| n > 10) {
            self.fail(Fault::NotDark);
        } else if self.hold == Hold::None {
            self.since.steady = self.now;
            self.enter(Phase::Warm);
        } else if t >= self.set.hold_max_ms {
            self.arm_seen_low = false;
            self.enter(Phase::Safe);
        }
    }

    /// One millisecond.
    pub fn step(&mut self, input: &Input) -> Output {
        let passed = if self.started { input.now_ms.wrapping_sub(self.now) } else { 1 };
        self.now = input.now_ms;
        if !self.started {
            self.started = true;
            for at in [
                &mut self.born,
                &mut self.entered,
                &mut self.stepped,
                &mut self.off_since,
                &mut self.low_since,
                &mut self.clear_at,
                &mut self.challenge_at,
            ] {
                *at = input.now_ms;
            }
            for contact in &mut self.contacts {
                contact.since = input.now_ms;
            }
            if !self.set.fit() {
                self.fail(Fault::Config);
            }
        }
        let was = self.phase;
        self.blocked =
            !(input.key_run && input.key_arm && input.stop1_ok && input.stop2_ok && input.cover_ok && input.filter_ok);
        self.read_contacts(input);
        self.read_light(input, passed);
        if let Some(motion) = input.motion {
            self.balance.read(self.now, motion, self.set.motion_ms);
        }
        if let Some(power) = input.power {
            self.power = power;
            self.power_at = Some(self.now);
        }
        if let Some(mm) = input.node_mm {
            self.node = Some((self.now, mm));
        }
        self.read_beat(input.beat);
        self.read_glass(input.glass);
        self.grip.read(self.now, input.hand, &self.set);
        let found = self.trouble(input);
        self.hold = self.hold_reason();
        if self.age(self.born) >= 100 {
            self.settled = true; // the switches' first readings are in
        }

        self.main_supply();
        if self.phase.powered() && !(1..=5).contains(&passed) {
            self.fail(Fault::Tick);
        } else if self.phase.powered() && !self.on(ARM) {
            self.enter(Phase::Safe); // the key was turned back: not a fault
        } else if self.phase.powered() && found != Fault::None {
            self.fail(found);
        }

        if self.phase == was {
            self.act(input, found);
        }
        self.output()
    }

    fn act(&mut self, input: &Input, found: Fault) {
        match self.phase {
            Phase::Start if self.age(self.entered) >= 200 => self.enter(Phase::Safe),
            Phase::Start | Phase::Halt => {}
            Phase::Safe => match self.stuck(input) {
                Fault::None => self.safe(input, found),
                live => self.fail(live),
            },
            Phase::Proof => self.proof(input, found),
            Phase::Prove(step) => self.prove(input, step),
            Phase::Warm => self.warm(input),
            Phase::Lit => self.lit(input),
            Phase::Hold => self.held(),
            Phase::Fault if self.fault.release() == Release::Power => {}
            Phase::Fault => match self.stuck(input) {
                Fault::None => {
                    if self.fault.release() == Release::Key && self.arm_seen_low && found == Fault::None {
                        self.enter(Phase::Safe);
                    }
                }
                live => self.fail(live),
            },
        }
    }

    fn output(&mut self) -> Output {
        let (mut solid, mut pump) = self.phase.switches();
        // A single bad reading of a switch already opens both, a millisecond before it is believed and latched.
        if self.blocked {
            pump = false;
            solid = solid && self.phase == Phase::Proof;
        }
        if solid || pump {
            self.off_since = self.now;
        }
        Output {
            solid,
            pump,
            light_ok: solid && pump && matches!(self.phase, Phase::Warm | Phase::Lit),
            sys_hold: self.main == Main::Held,
            waiting: self.phase == Phase::Safe && self.wanted.is_some(),
            state: self.phase.state(),
            fault: self.fault,
            hold: self.hold,
            challenge: self.challenge,
            proved_cover: self.proved_cover,
            proved_stop: self.proved_stop,
            release_ms: self.release_ms,
        }
    }
}
