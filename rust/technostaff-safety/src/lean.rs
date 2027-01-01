//! Which way is up, and is the staff falling?
//!
//! An accelerometer feels a push as a lean, and a fall as almost none. A gyroscope feels neither, but its zero is off
//! by a degree a second or so, and that adds up. So the gyroscope turns `up` from reading to reading, and the
//! accelerometer pulls it straight over two seconds. If the pull always goes the same way, that is the gyroscope's
//! zero. Whole numbers only, in the same order as on the board, so that both come to the same answer to the last bit.

/// One reading of the motion sensor, along and about the staff's own axes. `z` points to the head.
#[derive(Clone, Copy, Debug, Default, PartialEq, Eq)]
pub struct Motion {
    /// 4,096 is 1 g.
    pub force: [i32; 3],
    /// One count is 17.5 thousandths of a degree a second.
    pub turning: [i32; 3],
}

impl Motion {
    fn clipped(self) -> Self {
        let clip = |v: [i32; 3]| v.map(|x| x.clamp(-32768, 32767));
        Self { force: clip(self.force), turning: clip(self.turning) }
    }
}

const ONE: i64 = 1 << 24;
const PULL_MS: i64 = 2000;
/// In the first six seconds the accelerometer pulls four times as fast, so that the zero is known before anybody can
/// want light.
const START_MS: u32 = 6000;
/// 5 degrees a second. A good sensor stays under 1 or 2.
const ZERO_MOST: i32 = 286 << 16;

/// The staff's own sense of balance.
#[derive(Clone, Debug, Default)]
pub struct Balance {
    /// Where up is, along the staff's own axes. 2^24 is 1.
    up: [i32; 3],
    /// What the gyroscope says when nothing turns, in 65,536ths of a count.
    zero: [i32; 3],
    /// The accelerometer alone, smoothed over about 80 ms, so that a knock is not taken for a lean.
    felt: [i32; 3],
    last: Motion,
    /// Milliseconds since `up` is known, up to [`START_MS`]. 0: it is not.
    known: u32,
    heard: Option<Heard>,
}

#[derive(Clone, Copy, Debug)]
struct Heard {
    at: u32,
    moved: u32,
    turned: u32,
}

fn square(v: [i32; 3]) -> i64 {
    v.iter().map(|&x| i64::from(x) * i64::from(x)).sum()
}

fn cross(a: [i32; 3], b: [i32; 3]) -> [i64; 3] {
    let at = |j: usize, k: usize| i64::from(a[j]) * i64::from(b[k]) - i64::from(a[k]) * i64::from(b[j]);
    [at(1, 2), at(2, 0), at(0, 1)]
}

/// How far a direction moves in `ms` while the staff turns by `w`, in 16ths of a count: 3.0543e-7 / 16 rad for each and
/// every millisecond, or 20,989 / 2^40.
fn carried(v: [i32; 3], w: [i32; 3], ms: i64) -> [i32; 3] {
    cross(v, w).map(|x| (x / 256 * ms * 20989 / (1 << 32)) as i32)
}

/// Does this point further from the staff's own axis than the angle with that cosine squared?
fn beyond(v: [i32; 3], cos2_ppm: u32) -> bool {
    let near = v.map(|x| x / 256);
    let long = i64::from(near[2]);
    near[2] <= 0 || long * long * 1_000_000 < square(near) * i64::from(cos2_ppm)
}

impl Balance {
    /// Takes a reading. After a silence of more than `patience` ms the staff may be anywhere, and it begins again.
    pub fn read(&mut self, now: u32, reading: Motion, patience: u32) {
        let new = reading.clipped();
        let since = now.wrapping_sub(self.heard.map_or(0, |h| h.at));
        if since > patience {
            self.known = 0;
        }
        let first = self.heard.is_none();
        let mut heard = self.heard.unwrap_or(Heard { at: now, moved: now, turned: now });
        heard.at = now;
        if first || new.force != self.last.force {
            heard.moved = now;
        }
        if first || new.turning != self.last.turning {
            heard.turned = now;
        }
        for i in 0..3 {
            let felt = new.force[i] * 4096;
            if first {
                self.felt[i] = felt;
            }
            self.felt[i] += (felt - self.felt[i]) / 16;
        }
        self.last = new;
        self.heard = Some(heard);
        self.orient(since);
    }

    fn orient(&mut self, since: u32) {
        let force = self.last.force;
        let pull = square(force);
        // Half a g to one and a half: there is a down to be felt.
        let calm = pull > 2048 * 2048 && pull < 6144 * 6144;
        if self.known == 0 {
            if calm {
                self.up = force.map(|f| f * 4096);
                self.zero = [0; 3];
                self.known = 1;
            }
            return;
        }
        let ms = i64::from(since);
        let hurry = if self.known < START_MS { 4 } else { 1 };
        let was = self.up;
        let w = core::array::from_fn(|i| self.last.turning[i] * 16 - self.zero[i] / 4096);
        // From where it is halfway: straight from the old place, a staff that spins would seem to lean more and more.
        let first = carried(was, w, ms);
        let half = core::array::from_fn(|i| was[i] + first[i] / 2);
        let step = carried(half, w, ms);
        let off = cross(was, force);
        for i in 0..3 {
            self.up[i] += step[i];
            if calm {
                // The zero follows a sixteenth of the pull for each second: as fast as it can without swinging. In the
                // units here that is 13,410 / 2^36, and more by the square of the hurry.
                let zero = i64::from(self.zero[i]) + off[i] / (1 << 20) * ms * (13410 * hurry * hurry) / (1 << 16);
                self.zero[i] = zero.clamp(i64::from(-ZERO_MOST), i64::from(ZERO_MOST)) as i32;
                let gap = i64::from(force[i]) * 4096 - i64::from(was[i]);
                self.up[i] += (gap * ms * hurry / PULL_MS) as i32;
            }
        }
        if self.known < START_MS {
            self.known += since;
        }
        let long = (square(self.up) / ONE - ONE).min(ONE); // back to a length of 1
        for up in &mut self.up {
            *up -= (i64::from(*up) * long / (2 * ONE)) as i32;
        }
    }

    /// Does it lean by more than this, as far as it knows?
    #[must_use]
    pub fn leans(&self, cos2_ppm: u32) -> bool {
        self.known != 0 && beyond(self.up, cos2_ppm)
    }

    /// The same from the accelerometer alone, in case the gyroscope lies.
    #[must_use]
    pub fn feels_a_lean(&self, cos2_ppm: u32) -> bool {
        self.heard.is_some() && beyond(self.felt, cos2_ppm)
    }

    /// Does it point further below level than the angle with that sine squared?
    #[must_use]
    pub fn dips(&self, sin2_ppm: u32) -> bool {
        let near = self.up.map(|x| x / 256);
        let long = i64::from(near[2]);
        near[2] < 0 && long * long * 1_000_000 > square(near) * i64::from(sin2_ppm)
    }

    /// Does it turn faster than this? Turning about its own axis does not count: the light stays where it is.
    #[must_use]
    pub fn swings(&self, counts: u32) -> bool {
        let of = |i: usize| i64::from(self.last.turning[i] - self.zero[i] / 65536);
        of(0) * of(0) + of(1) * of(1) > i64::from(counts) * i64::from(counts)
    }

    /// Do the gyroscope's up and the felt weight point further apart than the angle with that cosine squared?
    #[must_use]
    pub fn torn(&self, cos2_ppm: u32) -> bool {
        // In 1,024ths, so that the squares fit.
        let (up, felt) = (self.up.map(|x| x / 16384), self.felt.map(|x| x / 16384));
        let dot: i64 = up.iter().zip(felt).map(|(&a, b)| i64::from(a) * i64::from(b)).sum();
        dot <= 0 || dot * dot * 1000 < square(up) * square(felt) * i64::from(cos2_ppm / 1000)
    }

    /// Is hardly anything holding it up?
    #[must_use]
    pub fn falls(&self, below: u32) -> bool {
        self.heard.is_some() && square(self.last.force) < i64::from(below) * i64::from(below)
    }

    /// Silent, or always the same number: a live sensor trembles in its last digits. Or a gyroscope whose zero is so
    /// far off that something in it must have broken.
    #[must_use]
    pub fn lost(&self, now: u32, patience: u32) -> bool {
        let Some(heard) = self.heard else { return true };
        let old = |then: u32| now.wrapping_sub(then) >= patience;
        old(heard.at)
            || self.known == 0
            || self.zero.iter().any(|z| z.abs() == ZERO_MOST)
            || old(heard.moved)
            || old(heard.turned)
    }

    /// Which way is up, along the staff's own axes. 16,777,216 is 1.
    #[must_use]
    pub fn up(&self) -> [i32; 3] {
        self.up
    }
}
