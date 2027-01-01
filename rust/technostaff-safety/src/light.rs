//! May the next picture have light in it?
//!
//! The answer is a [`Permit`], and not a yes or no that somebody could forget to ask for. Whatever shows a picture takes
//! one and uses it up. Only [`ask`] can make one, so a program that skips the question is not built at all:
//!
//! ```
//! use technostaff_safety::light::Permit;
//!
//! fn show(_picture: &[u8], _permit: Permit) {}
//! ```
//!
//! Nobody else can make one:
//!
//! ```compile_fail,E0423
//! let permit = technostaff_safety::light::Permit(());
//! ```
//!
//! And it is good for one picture only:
//!
//! ```compile_fail,E0382
//! # use technostaff_safety::light::Permit;
//! fn show(_picture: &[u8], _permit: Permit) {}
//!
//! fn twice(permit: Permit) {
//!     show(b"first", permit);
//!     show(b"second", permit);
//! }
//! ```
//!
//! This keeps the picture black. It does not switch the laser off: only the board does that.

use crate::link::Status;
use crate::power::Orders;

/// Leave to put light into one picture.
#[derive(Debug, PartialEq, Eq)]
#[must_use = "without it the picture has to be black"]
pub struct Permit(());

/// Why there is none. The first that is true counts.
#[derive(Clone, Copy, Debug, PartialEq, Eq)]
pub enum Dark {
    /// Linux is closing down.
    ShuttingDown,
    /// Somebody asked for it.
    Asked,
    /// Heat, battery or dock: [`Orders::reasons`] has the words.
    Power,
    /// No map of the room, so nobody knows where the light would go.
    NoMap,
    /// The interlock board says no, or nothing.
    Board,
}

/// What the program itself knows.
#[derive(Clone, Copy, Debug)]
pub struct Wishes<'a> {
    /// Linux is closing down.
    pub halting: bool,
    /// Somebody asked for a dark picture.
    pub asked_dark: bool,
    /// What heat, battery and dock allow.
    pub orders: &'a Orders,
    /// There is a map of the room.
    pub mapped: bool,
}

/// The one way to a [`Permit`]. `status` is the board's last message, or `None` if that is too old.
///
/// # Errors
///
/// Says why the picture has to be black.
pub fn ask(status: Option<&Status>, wishes: &Wishes<'_>) -> Result<Permit, Dark> {
    if wishes.halting {
        Err(Dark::ShuttingDown)
    } else if wishes.asked_dark {
        Err(Dark::Asked)
    } else if !wishes.orders.laser {
        Err(Dark::Power)
    } else if !wishes.mapped {
        Err(Dark::NoMap)
    } else if !status.is_some_and(|s| s.light_ok) {
        Err(Dark::Board)
    } else {
        Ok(Permit(()))
    }
}
