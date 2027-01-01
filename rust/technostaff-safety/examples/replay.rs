//! Gives the interlock inputs from standard input and writes its outputs to standard output, so that `tests/test_rust.py`
//! can compare it with the board's own program over situations that nobody has thought of.
//!
//! All numbers have 32 bits, lowest byte first. Nine for the start: seed, 1 if the power was cut, `halt_ms`, `boot_ms`,
//! `arm_wait_ms`, `hold_max_ms`, `mirror_axes`, `aim_mode`, `regrip_ms`. Then 50 in and 11 out for every step, in the
//! order of the C structures.

#[path = "../tests/common/mod.rs"]
mod common;

use std::io::{self, BufReader, BufWriter, Read, Write};
use technostaff_safety::interlock::Interlock;
use technostaff_safety::words::Settings;

/// The next `N` numbers, or `None` at the end.
fn numbers<const N: usize>(from: &mut impl Read) -> io::Result<Option<[u32; N]>> {
    let mut all = [0; N];
    for (k, one) in all.iter_mut().enumerate() {
        let mut raw = [0; 4];
        match from.read_exact(&mut raw) {
            Ok(()) => *one = u32::from_le_bytes(raw),
            Err(e) if k == 0 && e.kind() == io::ErrorKind::UnexpectedEof => return Ok(None),
            Err(e) => return Err(e),
        }
    }
    Ok(Some(all))
}

fn main() -> io::Result<()> {
    let (mut from, mut to) = (BufReader::new(io::stdin().lock()), BufWriter::new(io::stdout().lock()));
    let Some([seed, cut, halt_ms, boot_ms, arm_wait_ms, hold_max_ms, mirror_axes, aim_mode, regrip_ms]) =
        numbers(&mut from)?
    else {
        return Ok(());
    };
    let set = Settings {
        halt_ms,
        boot_ms,
        arm_wait_ms,
        hold_max_ms,
        mirror_axes,
        aim_mode,
        regrip_ms,
        ..Settings::default()
    };
    let mut lock = Interlock::new(set, seed, cut != 0);
    while let Some(words) = numbers(&mut from)? {
        for number in common::output(&lock.step(&common::input(&words))) {
            to.write_all(&number.to_le_bytes())?;
        }
    }
    to.flush()
}
