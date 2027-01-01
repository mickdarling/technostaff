//! A staff held level, like a flashlight: what tells a hand from a fall?
//!
//! A staff in its dock may not lean. One that shines straight ahead has to, and it may as long as all of this is true:
//! - Somebody holds the grip switch. It has three positions: let go, held, clenched. Only the middle one closes it.
//! - The staff has its weight. In a fall it has little or none.
//! - It turns slowly, and the way up that the gyroscope remembers is the way that the weight shows.
//! - The mirror stands in its resting place, so the light goes where the staff points.
//!
//! The Gen 1 staff has neither the switch nor the resting place, and `aim_mode` is 0. See
//! `docs/AXIAL_FLASHLIGHT_MODE.md`.

use crate::words::Settings;

/// Two contacts of one switch never close at the same moment, but they do not take this long.
const SPLIT_MS: u32 = 100;

/// A message about the grip switch, the mirror and the way ahead.
#[derive(Clone, Copy, Debug, Default, PartialEq, Eq)]
pub struct Hand {
    /// Counts the messages.
    pub number: u32,
    /// The grip switch's two contacts are closed.
    pub grip: [bool; 2],
    /// Two unlike sensors find the mirror in its resting place.
    pub stowed: [bool; 2],
    /// The nearest thing straight ahead, in mm. `None`: the sensor has nothing good to say.
    pub ahead_mm: Option<u32>,
}

/// What is known of the hand that holds the staff.
#[derive(Clone, Copy, Debug, Default)]
pub(crate) struct Grip {
    now: u32,
    last: Option<(u32, Hand)>,
    /// When something good was last heard of the way ahead, and how far it is free.
    ahead: Option<(u32, u32)>,
    /// The switch was seen open since the key was turned: it is not taped down.
    open_seen: bool,
    closed_since: u32,
    split_since: u32,
    /// When a hand last held a staff that leans.
    held: Option<u32>,
    /// It leans, and nobody holds it.
    pub loose: bool,
}

impl Grip {
    pub fn read(&mut self, now: u32, message: Option<Hand>, set: &Settings) {
        self.now = now;
        let Some(new) = message.filter(|_| set.aim_mode != 0) else { return };
        if self.last.is_some_and(|(_, old)| old.number == new.number) {
            return; // the same message again counts as silence
        }
        self.last = Some((now, new));
        self.open_seen |= new.grip == [false, false];
        if let Some(mm) = new.ahead_mm {
            self.ahead = Some((now, mm));
        }
    }

    /// The last message, if it is not too old.
    fn known(&self, set: &Settings) -> Option<Hand> {
        self.last.filter(|&(at, _)| self.now.wrapping_sub(at) < set.aim_ms).map(|(_, hand)| hand)
    }

    /// The switch has to be seen open again, and a hand has to hold it again.
    pub const fn forget(&mut self) {
        self.open_seen = false;
        self.held = None;
    }

    /// Nothing heard, or nothing for too long.
    pub fn silent(&self, set: &Settings) -> bool {
        self.known(set).is_none()
    }

    /// Does the light go straight out of the top, past the mirror?
    pub fn stowed(&self, set: &Settings) -> bool {
        self.known(set).is_some_and(|hand| hand.stowed == [true, true])
    }

    /// How far it is free straight ahead, if that was measured in the last `ms`.
    pub fn ahead(&self, ms: u32) -> Option<u32> {
        self.ahead.filter(|&(at, _)| self.now.wrapping_sub(at) < ms).map(|(_, mm)| mm)
    }

    /// May the staff lean? Has to run every time.
    pub fn allows(&mut self, leaning: bool, set: &Settings) -> bool {
        let closed = self.open_seen && self.known(set).is_some_and(|hand| hand.grip == [true, true]);
        let holding = super::interlock::lasting(self.now, &mut self.closed_since, closed, set.grip_ms);
        self.loose = false;
        if set.aim_mode == 0 {
            return false;
        }
        if !leaning {
            self.held = None; // a switch let go while the staff stands gives no leave to lean
            return false;
        }
        if holding {
            self.held = Some(self.now);
        }
        self.loose = !holding;
        // Let go by a staff that leans: the picture is black at once, and for a while the hand may come back.
        self.stowed(set) && self.held.is_some_and(|at| self.now.wrapping_sub(at) <= set.regrip_ms)
    }

    /// Do the switch's two contacts disagree for too long? Has to run every time.
    pub fn split(&mut self, set: &Settings) -> bool {
        let split = self.known(set).is_some_and(|hand| hand.grip[0] != hand.grip[1]);
        super::interlock::lasting(self.now, &mut self.split_since, split, SPLIT_MS)
    }
}
