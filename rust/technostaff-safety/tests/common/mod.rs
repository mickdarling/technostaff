//! The interlock's inputs and outputs as the numbers that the board's own program uses. Shared by the tests and by
//! `examples/replay.rs`.

use technostaff_safety::hand::Hand;
use technostaff_safety::interlock::{Beat, Glass, Input, Light, Output, Power, Window};
use technostaff_safety::lean::Motion;

/// Every number of `ilk_inputs_t`, in its order.
#[allow(dead_code)] // the example does not need it
pub const WORDS: &str = "now_ms key_run key_arm stop1_ok stop2_ok cover_ok filter_ok relay_nc \
    light0_edges light0_gap_us light0_high_us light1_edges light1_gap_us light1_high_us \
    motion_new ax ay az gx gy gz power_new pack_mv switch_mv laser_mv laser_ma pack_ma battery_dc head_dc \
    beat_new beat_answer mask_seq mask_age_ms beat_flags node_new node_mm \
    beat_window window_at0 window_at1 window_half0 window_half1 \
    mirror_new mirror_good mirror_count mirror_turn0 mirror_turn1 \
    aim_new aim_count aim_bits aim_mm";

/// What the board's program reads for a temperature sensor that is open or shorted.
const TEMP_BAD: i32 = i32::MIN;

/// One step's input.
pub fn input(w: &[u32; 50]) -> Input {
    let whole = |k: usize| i32::from_ne_bytes(w[k].to_ne_bytes());
    let on = |k: usize| w[k] != 0;
    let light = |k: usize| Light { edges: w[k], gap_us: w[k + 1], high_us: w[k + 2] };
    let degrees = |k: usize| Some(whole(k)).filter(|&t| t != TEMP_BAD);
    Input {
        now_ms: w[0],
        key_run: on(1),
        key_arm: on(2),
        stop1_ok: on(3),
        stop2_ok: on(4),
        cover_ok: on(5),
        filter_ok: on(6),
        relay_open: on(7),
        light: [light(8), light(11)],
        motion: on(14)
            .then(|| Motion { force: [whole(15), whole(16), whole(17)], turning: [whole(18), whole(19), whole(20)] }),
        power: on(21).then(|| Power {
            pack_mv: whole(22),
            switch_mv: whole(23),
            laser_mv: whole(24),
            laser_ma: whole(25),
        }),
        battery_dc: degrees(27),
        head_dc: degrees(28),
        beat: on(29).then(|| Beat {
            answer: w[30],
            mask_number: w[31],
            mask_age_ms: w[32],
            dark: w[33] & 1 != 0,
            halted: w[33] & 2 != 0,
            straight: w[33] & 4 != 0,
            window: on(36).then(|| [Window { at: w[37], half: w[39] }, Window { at: w[38], half: w[40] }]),
        }),
        node_mm: on(34).then(|| w[35]),
        glass: on(41).then(|| Glass { number: w[43], good: [w[42] & 1 != 0, w[42] & 2 != 0], turn: [w[44], w[45]] }),
        hand: on(46).then(|| {
            let bit = |k: u32| w[48] & 1 << k != 0;
            Hand { number: w[47], grip: [bit(0), bit(1)], stowed: [bit(2), bit(3)], ahead_mm: bit(4).then(|| w[49]) }
        }),
    }
}

/// The output as the eleven numbers of `ilk_outputs_t`.
pub fn output(o: &Output) -> [u32; 11] {
    [
        o.solid.into(),
        o.pump.into(),
        o.light_ok.into(),
        o.sys_hold.into(),
        o.waiting.into(),
        o.state as u32,
        o.fault as u32,
        o.hold as u32,
        o.challenge,
        u32::from(o.proved_cover) | u32::from(o.proved_stop) << 1,
        o.release_ms,
    ]
}
