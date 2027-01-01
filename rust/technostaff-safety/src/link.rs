//! The computer's end of the serial line to the interlock board. Frames are as in `firmware/interlock_mcu/link.h`:
//!
//! `0xA5`, kind, length, payload, CRC-16 (low byte first; CCITT, start 0xFFFF, over kind, length and payload)
//!
//! Nothing here asks for memory, and nothing that comes in can make it stop: a message is good, or it is counted as bad.

use crate::interlock::{Window, answer};
use crate::words::{Fault, Hold, State, Unknown};

/// Every frame begins with it.
pub const START: u8 = 0xa5;
/// Longest payload.
pub const LONGEST: usize = 32;
const WHOLE: usize = LONGEST + 5;

/// What a frame is about.
#[derive(Clone, Copy, Debug, PartialEq, Eq)]
#[repr(u8)]
pub enum Kind {
    /// The computer's answer to the interlock board.
    Beat = 0x10,
    /// What the interlock board does.
    Status = 0x20,
    /// Nearest distance, from the camera ring to the interlock board.
    Node = 0x30,
    /// All distances, from the camera ring to the computer.
    Ring = 0x31,
    /// Turning and acceleration of the camera ring.
    Motion = 0x40,
    /// The computer asks the ring for infrared light.
    Lamp = 0x50,
    /// Where the glass of a steered mirror is.
    Mirror = 0x60,
    /// Grip switch, resting mirror and the way ahead of a staff that may be held level.
    Hand = 0x61,
    /// What the board's motion sensor said.
    Felt = 0x70,
}

/// CRC-16, CCITT.
#[must_use]
pub fn crc16(bytes: &[u8]) -> u16 {
    bytes.iter().fold(0xffff, |crc, &byte| {
        (0..8).fold(crc ^ u16::from(byte) << 8, |c, _| if c & 0x8000 == 0 { c << 1 } else { c << 1 ^ 0x1021 })
    })
}

/// Bytes of one frame, ready to send.
#[derive(Clone, Copy, Debug, PartialEq, Eq)]
pub struct Frame {
    bytes: [u8; WHOLE],
    length: usize,
}

impl Frame {
    /// `None`: the payload is too long.
    #[must_use]
    pub fn new(kind: u8, payload: &[u8]) -> Option<Self> {
        let length = payload.len();
        if length > LONGEST {
            return None;
        }
        let mut bytes = [0; WHOLE];
        bytes[..3].copy_from_slice(&[START, kind, length as u8]);
        bytes[3..3 + length].copy_from_slice(payload);
        let crc = crc16(&bytes[1..3 + length]);
        bytes[3 + length..5 + length].copy_from_slice(&crc.to_le_bytes());
        Some(Self { bytes, length: length + 5 })
    }

    /// The bytes.
    #[must_use]
    pub fn bytes(&self) -> &[u8] {
        &self.bytes[..self.length]
    }

    /// First byte after the start.
    #[must_use]
    pub fn kind(&self) -> u8 {
        self.bytes[1]
    }

    /// What it carries.
    #[must_use]
    pub fn payload(&self) -> &[u8] {
        &self.bytes[3..self.length - 2]
    }
}

/// Finds good frames in a stream of bytes. Anything else is counted and dropped.
#[derive(Clone, Debug)]
pub struct Reader {
    waiting: [u8; WHOLE],
    count: usize,
    /// Frames thrown away.
    pub bad: u32,
}

impl Default for Reader {
    fn default() -> Self {
        Self { waiting: [0; WHOLE], count: 0, bad: 0 }
    }
}

impl Reader {
    /// Hands every good frame to `found`, in order.
    pub fn feed(&mut self, bytes: &[u8], mut found: impl FnMut(Frame)) {
        for &byte in bytes {
            // There is room: a whole frame never stays here.
            self.waiting[self.count] = byte;
            self.count += 1;
            while let Some(frame) = self.next() {
                found(frame);
            }
        }
    }

    fn drop_first(&mut self, n: usize) {
        self.waiting.copy_within(n..self.count, 0);
        self.count -= n;
    }

    fn next(&mut self) -> Option<Frame> {
        loop {
            let rubbish = self.waiting[..self.count].iter().position(|&b| b == START).unwrap_or(self.count);
            self.drop_first(rubbish);
            if self.count < 3 {
                return None;
            }
            let length = usize::from(self.waiting[2]);
            if length <= LONGEST {
                let whole = length + 5;
                if self.count < whole {
                    return None;
                }
                let crc = u16::from_le_bytes([self.waiting[whole - 2], self.waiting[whole - 1]]);
                if crc16(&self.waiting[1..whole - 2]) == crc {
                    let mut frame = Frame { bytes: [0; WHOLE], length: whole };
                    frame.bytes[..whole].copy_from_slice(&self.waiting[..whole]);
                    self.drop_first(whole);
                    return Some(frame);
                }
            }
            self.bad = self.bad.wrapping_add(1);
            self.drop_first(1);
        }
    }
}

/// The switches as the board reads them.
#[derive(Clone, Copy, Debug, PartialEq, Eq)]
pub struct Pins(pub u8);

impl Pins {
    /// The key stands on run or arm.
    #[must_use]
    pub const fn key_run(self) -> bool {
        self.0 & 1 != 0
    }

    /// The key stands on arm.
    #[must_use]
    pub const fn key_arm(self) -> bool {
        self.0 & 2 != 0
    }

    /// The staff stands on its charging contacts.
    #[must_use]
    pub const fn docked(self) -> bool {
        self.0 & 128 != 0
    }
}

/// What the interlock board reports every 5 ms.
#[derive(Clone, Copy, Debug, PartialEq, Eq)]
pub struct Status {
    /// To be answered.
    pub challenge: u16,
    /// What it is doing.
    pub state: State,
    /// Why it is off.
    pub fault: Fault,
    /// Why the picture has to be black.
    pub hold: Hold,
    /// Its switches.
    pub pins: Pins,
    /// Solid-state switch on.
    pub solid: bool,
    /// Relay on.
    pub pump: bool,
    /// The computer may show a picture.
    pub light_ok: bool,
    /// The main supply is held on.
    pub sys_hold: bool,
    /// Armed, and waiting for whoever turned the key to step back.
    pub waiting: bool,
    /// The mirror stands beside the beam, and the light goes straight out of the top.
    pub stowed: bool,
    /// Somebody holds the grip switch.
    pub gripped: bool,
    /// The cover's contact was proved to block the switch.
    pub proved_cover: bool,
    /// And the stop button's.
    pub proved_stop: bool,
    /// How long the relay took to let go.
    pub release_ms: u8,
    /// Which step of arming it is at.
    pub step: u8,
    /// Battery.
    pub pack_mv: u16,
    /// Out of the battery. Below zero while it is charged.
    pub pack_ma: i16,
    /// Behind the solid-state switch.
    pub switch_mv: u16,
    /// What the projector gets.
    pub laser_mv: u16,
    /// And takes.
    pub laser_ma: i16,
    /// Battery, in tenths of a degree. `None`: no sensor.
    pub battery_dc: Option<i16>,
    /// Head, the same.
    pub head_dc: Option<i16>,
    /// On the charging contacts.
    pub dock_mv: u16,
    /// Nearest thing round the staff. Or straight ahead, if the light goes there.
    pub nearest_mm: u16,
    /// Pulses of the two photodiodes in 17 ms.
    pub scan: [u16; 2],
}

/// Why a status message cannot be used. Treat it as silence.
#[derive(Clone, Copy, Debug, PartialEq, Eq)]
pub enum Unreadable {
    /// It has to be 32 bytes.
    Length(usize),
    /// It names a state, fault or hold that this program does not know: the two programs are of different versions.
    Word(Unknown),
}

impl From<Unknown> for Unreadable {
    fn from(word: Unknown) -> Self {
        Self::Word(word)
    }
}

impl TryFrom<&[u8]> for Status {
    type Error = Unreadable;

    fn try_from(payload: &[u8]) -> Result<Self, Unreadable> {
        let b: &[u8; 32] = payload.try_into().map_err(|_| Unreadable::Length(payload.len()))?;
        let word = |at: usize| u16::from_le_bytes([b[at], b[at + 1]]);
        let signed = |at: usize| i16::from_le_bytes([b[at], b[at + 1]]);
        let degrees = |at: usize| Some(signed(at)).filter(|&t| t != i16::MIN);
        Ok(Self {
            challenge: word(0),
            state: State::try_from(b[2])?,
            fault: Fault::try_from(b[3])?,
            hold: Hold::try_from(b[4])?,
            pins: Pins(b[5]),
            solid: b[6] & 1 != 0,
            pump: b[6] & 2 != 0,
            light_ok: b[6] & 4 != 0,
            sys_hold: b[6] & 8 != 0,
            waiting: b[6] & 16 != 0,
            stowed: b[6] & 32 != 0,
            gripped: b[6] & 64 != 0,
            proved_cover: b[7] & 1 != 0,
            proved_stop: b[7] & 2 != 0,
            release_ms: b[8],
            step: b[9],
            pack_mv: word(10),
            pack_ma: signed(12),
            switch_mv: word(14),
            laser_mv: word(16),
            laser_ma: signed(18),
            battery_dc: degrees(20),
            head_dc: degrees(22),
            dock_mv: word(24),
            nearest_mm: word(26),
            scan: [word(28), word(30)],
        })
    }
}

/// After this long without a word from the program that makes the pictures, the board is asked for black.
pub const ENGINE_SILENT_US: u64 = 50_000;

/// What the program that makes the pictures last said. Another thread answers the board with it, every 5 ms, even while
/// that program is held up.
#[derive(Clone, Copy, Debug, Default, PartialEq, Eq)]
pub struct Engine {
    /// Number of the newest face mask.
    pub mask: u32,
    /// It wants black.
    pub dark: bool,
    /// Linux is closing down.
    pub halted: bool,
    /// When the camera took the picture behind that mask. `None`: there is no mask yet.
    pub captured_us: Option<u64>,
    /// When all this was said.
    pub written_us: u64,
    /// For a projector that looks into a steered mirror.
    pub window: Option<[Window; 2]>,
}

/// The answer to the board's message, as `runtime/heartbeat_c` gives it. There is no answer for an engine that has never
/// said anything: then silence is the truth, and the caller has no [`Engine`] to pass.
#[must_use]
pub fn beat(engine: &Engine, challenge: u16, number: u8, now_us: u64) -> Option<Frame> {
    let mask = engine.mask & 0xffff;
    // A time from the future is a fault, and counts as the oldest there is.
    let age = engine
        .captured_us
        .and_then(|at| now_us.checked_sub(at))
        .map_or(u16::MAX, |age| u16::try_from(age / 1000).unwrap_or(u16::MAX));
    let asleep = now_us.checked_sub(engine.written_us).is_none_or(|age| age >= ENGINE_SILENT_US);
    let flags = u8::from(engine.dark || asleep) | u8::from(engine.halted) << 1;
    let mut body = [0; 16];
    body[..2].copy_from_slice(&[number, flags]);
    body[2..4].copy_from_slice(&(answer(u32::from(challenge), mask) as u16).to_le_bytes());
    body[4..6].copy_from_slice(&(mask as u16).to_le_bytes());
    body[6..8].copy_from_slice(&age.to_le_bytes());
    let Some(window) = engine.window else { return Frame::new(Kind::Beat as u8, &body[..8]) };
    for (at, axis) in body[8..].as_chunks_mut::<4>().0.iter_mut().zip(window) {
        at[..2].copy_from_slice(&(axis.at as u16).to_le_bytes());
        at[2..].copy_from_slice(&(axis.half as u16).to_le_bytes());
    }
    Frame::new(Kind::Beat as u8, &body)
}
