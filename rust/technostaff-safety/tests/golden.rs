//! Agrees with the C and Python programs, number for number. What they answer is in `rust/golden/`, written by
//! `rust/golden.py`.
#![allow(clippy::expect_used, clippy::panic, clippy::unwrap_used)] // a test that cannot go on has failed

mod common;

use common::{WORDS, input, output};
use serde_json::Value;
use std::collections::HashMap;
use technostaff_safety::interlock::{Interlock, Window, answer};
use technostaff_safety::lean::{Balance, Motion};
use technostaff_safety::light::{Dark, Wishes, ask};
use technostaff_safety::link::{Engine, Frame, Reader, Status, beat};
use technostaff_safety::power::{Dock, Manager, Measured, Orders, Part};
use technostaff_safety::words::{Fault, Hold, Settings, State};

fn golden(name: &str) -> Value {
    let path = format!("{}/../golden/{name}", env!("CARGO_MANIFEST_DIR"));
    serde_json::from_str(&std::fs::read_to_string(path).unwrap()).unwrap()
}

fn rows(v: &Value) -> &[Value] {
    v.as_array().unwrap()
}

fn text(v: &Value) -> &str {
    v.as_str().unwrap()
}

/// Any whole number, as the 32 bits it has on the board.
#[allow(clippy::cast_possible_truncation, clippy::cast_sign_loss)]
fn bits(v: &Value) -> u32 {
    v.as_i64().unwrap() as u32
}

fn whole<T: TryFrom<i64>>(v: &Value) -> T {
    v.as_i64().and_then(|n| T::try_from(n).ok()).unwrap_or_else(|| panic!("{v} does not fit"))
}

fn real(v: &Value) -> f64 {
    v.as_f64().unwrap()
}

fn bytes(v: &Value) -> Vec<u8> {
    let digits = text(v);
    (0..digits.len()).step_by(2).map(|at| u8::from_str_radix(&digits[at..at + 2], 16).unwrap()).collect()
}

// --- the interlock ------------------------------------------------------------------------------------------------

#[test]
fn words_and_limits_are_the_boards() {
    let g = golden("interlock.json");
    let listed = |key: &str| rows(&g[key]).iter().map(text).collect::<Vec<_>>();
    assert_eq!(listed("words"), WORDS.split_whitespace().collect::<Vec<_>>());
    assert_eq!(listed("states"), State::ALL.iter().map(|s| s.name()).collect::<Vec<_>>());
    assert_eq!(listed("holds"), Hold::ALL.iter().map(|s| s.name()).collect::<Vec<_>>());
    let faults = rows(&g["faults"]);
    assert_eq!(faults.len(), Fault::ALL.len());
    for (row, fault) in faults.iter().zip(Fault::ALL) {
        assert_eq!((text(&row[0]), bits(&row[1])), (fault.name(), fault.limit_ms()));
        assert_eq!((bits(&row[2]), text(&row[3])), (fault.release() as u32, fault.text()));
    }
    let settings = rows(&g["settings"]);
    assert_eq!(settings.len(), Settings::TABLE.len());
    for (row, (name, least, usual, most, about)) in settings.iter().zip(Settings::TABLE) {
        assert_eq!((text(&row[0]), text(&row[4])), (*name, *about));
        assert_eq!([bits(&row[1]), bits(&row[2]), bits(&row[3])], [*least, *usual, *most], "{name}");
    }
}

#[test]
fn answers_are_the_boards() {
    for row in rows(&golden("interlock.json")["answers"]) {
        assert_eq!(answer(bits(&row[0]), bits(&row[1])), bits(&row[2]), "{row}");
    }
}

/// Changes of numbered values: steps since the change before, which value, what it becomes.
struct Changes<'a> {
    left: std::slice::Iter<'a, [Value; 3]>,
    next: Option<(usize, usize, u32)>,
}

impl<'a> Changes<'a> {
    fn new(list: &'a Value) -> Self {
        let mut it = Self { left: rows(list).as_chunks().0.iter(), next: None };
        it.read(0);
        it
    }

    fn read(&mut self, step: usize) {
        self.next = self.left.next().map(|c| (step + whole::<usize>(&c[0]), whole(&c[1]), bits(&c[2])));
    }

    fn apply(&mut self, step: usize, values: &mut [u32]) {
        while let Some((at, which, value)) = self.next.filter(|(at, ..)| *at == step) {
            values[which] = value;
            self.read(at);
        }
    }
}

#[derive(Clone)]
struct Board {
    lock: Interlock,
    fed: [u32; 50],
    said: [u32; 11],
}

/// What is true for one step only: a new reading, or a new message.
const ONCE: [usize; 6] = [14, 21, 29, 34, 41, 46];

#[test]
fn the_interlock_does_what_the_boards_program_does() {
    let g = golden("interlock.json");
    let mut boards: HashMap<&str, Board> = HashMap::new();
    let mut seen = [false; Fault::ALL.len()];
    let mut steps = 0;
    for run in rows(&g["runs"]) {
        let name = text(&run["name"]);
        let mut board = match run.get("after") {
            Some(before) => boards[text(before)].clone(),
            None => {
                let mut set = Settings::default();
                for (key, value) in run["settings"].as_object().unwrap() {
                    assert!(set.set(key, bits(value)), "{name}: {key}");
                }
                let lock = Interlock::new(set, bits(&run["seed"]), run["cut"].as_bool().unwrap());
                Board { lock, fed: [0; 50], said: [0; 11] }
            }
        };
        let (mut given, mut wanted) = (Changes::new(&run["in"]), Changes::new(&run["out"]));
        for step in 0..whole::<usize>(&run["steps"]) {
            board.fed[0] = board.fed[0].wrapping_add(1);
            for k in ONCE {
                board.fed[k] = 0;
            }
            given.apply(step, &mut board.fed);
            wanted.apply(step, &mut board.said);
            let got = board.lock.step(&input(&board.fed));
            assert_eq!(output(&got), board.said, "{name}, step {step}: {got:?}");
            seen[got.fault as usize] = true;
            steps += 1;
        }
        assert!(given.next.is_none() && wanted.next.is_none(), "{name}: something was left over");
        boards.insert(name, board);
    }
    // The board keeps its state twice, to notice when its memory was damaged. Nothing from outside can bring that about.
    let missed: Vec<_> = Fault::ALL.iter().filter(|f| !seen[**f as usize]).collect();
    assert_eq!(missed, [&Fault::Corrupt]);
    assert!(steps > 20_000);
}

#[test]
fn up_is_the_same_way_for_both() {
    let (mut balance, mut now) = (Balance::default(), 1000);
    for (k, row) in rows(&golden("interlock.json")["balance"]).iter().enumerate() {
        let three = |from: usize| [0, 1, 2].map(|i| whole::<i32>(&row[from + i]));
        now += bits(&row[0]);
        balance.read(now, Motion { force: three(1), turning: three(4) }, Settings::default().motion_ms);
        assert_eq!(balance.up(), three(7), "reading {k}");
    }
}

// --- the serial line ----------------------------------------------------------------------------------------------

#[test]
fn frames_are_the_same_bytes() {
    for row in rows(&golden("link.json")["frames"]) {
        let (kind, payload) = (whole(&row[0]), bytes(&row[1]));
        let frame = Frame::new(kind, &payload).unwrap();
        assert_eq!(frame.bytes(), bytes(&row[2]));
        assert_eq!((frame.kind(), frame.payload()), (kind, payload.as_slice()));
    }
}

#[test]
fn a_damaged_stream_gives_the_same_frames() {
    for row in rows(&golden("link.json")["streams"]) {
        let data = bytes(&row[0]);
        let wanted: Vec<(u8, Vec<u8>)> = rows(&row[1]).iter().map(|f| (whole(&f[0]), bytes(&f[1]))).collect();
        for piece in [data.len(), 1, 7] {
            let (mut reader, mut found) = (Reader::default(), Vec::new());
            for part in data.chunks(piece) {
                reader.feed(part, |f| found.push((f.kind(), f.payload().to_vec())));
            }
            assert_eq!(found, wanted, "in pieces of {piece}: {}", row[0]);
            assert_eq!(reader.bad, bits(&row[2]), "in pieces of {piece}: {}", row[0]);
        }
    }
}

#[test]
fn a_status_message_reads_the_same() {
    for row in rows(&golden("link.json")["statuses"]) {
        let (s, want) = (Status::try_from(bytes(&row[0]).as_slice()).unwrap(), &row[1]);
        let on = |v: &Value| rows(v).iter().map(|b| b.as_bool().unwrap()).collect::<Vec<_>>();
        assert_eq!(u32::from(s.challenge), bits(&want["challenge"]));
        let words = ["state", "fault", "hold"].map(|key| text(&want[key]));
        assert_eq!([s.state.name(), s.fault.name(), s.hold.name()], words);
        assert_eq!([s.pins.key_run(), s.pins.key_arm(), s.pins.docked()], on(&want["pins"]).as_slice());
        let outs = [s.solid, s.pump, s.light_ok, s.sys_hold, s.waiting, s.stowed, s.gripped];
        assert_eq!(outs, on(&want["outs"]).as_slice());
        assert_eq!([s.proved_cover, s.proved_stop], on(&want["proved"]).as_slice());
        let numbers: [i64; 11] = [
            s.release_ms.into(),
            s.step.into(),
            s.pack_mv.into(),
            s.pack_ma.into(),
            s.switch_mv.into(),
            s.laser_mv.into(),
            s.laser_ma.into(),
            s.dock_mv.into(),
            s.nearest_mm.into(),
            s.scan[0].into(),
            s.scan[1].into(),
        ];
        assert_eq!(numbers.as_slice(), rows(&want["numbers"]).iter().map(whole::<i64>).collect::<Vec<_>>());
        let degrees = [s.battery_dc, s.head_dc].map(|t| t.map(i64::from));
        assert_eq!(degrees.as_slice(), rows(&want["degrees"]).iter().map(Value::as_i64).collect::<Vec<_>>());
    }
}

#[test]
fn a_status_message_of_another_version_is_no_status() {
    let good = bytes(&golden("link.json")["statuses"][0][0]);
    assert!(Status::try_from(&good[..31]).is_err());
    for (at, count) in [(2, State::ALL.len()), (3, Fault::ALL.len()), (4, Hold::ALL.len())] {
        let mut odd = good.clone();
        odd[at] = u8::try_from(count).unwrap();
        assert!(Status::try_from(odd.as_slice()).is_err(), "byte {at}");
    }
}

#[test]
fn the_answer_to_the_board_is_the_same() {
    for row in rows(&golden("link.json")["beats"]) {
        let (flags, captured) = (bits(&row[1]), row[2].as_u64().unwrap());
        let engine = Engine {
            mask: bits(&row[0]),
            dark: flags & 1 != 0,
            halted: flags & 2 != 0,
            captured_us: (captured != 0).then_some(captured),
            written_us: row[3].as_u64().unwrap(),
            window: row[4].as_array().map(|w| {
                [Window { at: bits(&w[0]), half: bits(&w[1]) }, Window { at: bits(&w[2]), half: bits(&w[3]) }]
            }),
        };
        let frame = beat(&engine, whole(&row[5]), whole(&row[6]), row[7].as_u64().unwrap()).unwrap();
        assert_eq!(frame.bytes(), bytes(&row[8]), "{row}");
    }
}

// --- heat, battery and dock ---------------------------------------------------------------------------------------

#[test]
fn heat_battery_and_dock_give_the_same_orders() {
    let g = golden("power.json");
    for (row, part) in rows(&g["parts"]).iter().zip(Part::ALL) {
        assert_eq!((text(&row[0]), (real(&row[1]), real(&row[2]), real(&row[3]))), (part.name(), part.limits()));
    }
    let close = |a: f64, b: f64| (a - b).abs() <= 1e-9 * b.abs().max(1.0);
    let (mut manager, mut docks) = (Manager::default(), Vec::new());
    for row in rows(&g["rows"]) {
        let m = rows(&row[0]);
        let orders = manager.update(&Measured {
            now: real(&m[0]),
            dt: real(&m[1]),
            celsius: [0, 1, 2, 3, 4].map(|k| m[2 + k].as_f64()),
            pack_volts: real(&m[7]),
            pack_amps: real(&m[8]),
            dock_volts: real(&m[9]),
            lean_deg: real(&m[10]),
        });
        let got =
            [manager.gauge.share.unwrap(), manager.gauge.used_wh, orders.brightness, orders.detector_rate, orders.fan];
        for (have, want) in got.iter().zip(rows(&row[1])) {
            assert!(close(*have, real(want)), "{got:?} instead of {row}");
        }
        assert_eq!(manager.dock.name(), text(&row[2]), "{row}");
        assert_eq!([Some(orders.laser), Some(orders.shut_down)], [row[3].as_bool(), row[4].as_bool()], "{row}");
        let reasons: Vec<String> = orders.reasons().map(|r| r.to_string()).collect();
        assert_eq!(reasons, rows(&row[5]).iter().map(text).collect::<Vec<_>>());
        if docks.last() != Some(&manager.dock) {
            docks.push(manager.dock);
        }
    }
    assert!(docks.len() > 6, "{docks:?}");
}

/// The owner's decision: a staff that stands in its dock and charges goes on showing pictures.
#[test]
fn the_picture_stays_on_while_the_staff_charges() {
    let (mut manager, mut lit_ms) = (Manager::default(), 0);
    let mut look = |tenth: u32, dock_volts: f64, pack_amps: f64| {
        let m = Measured {
            now: f64::from(tenth) / 10.0,
            dt: 0.1,
            celsius: [Some(55.0), Some(50.0), Some(38.0), Some(30.0), Some(30.0)],
            pack_volts: 15.6,
            pack_amps,
            dock_volts,
            lean_deg: 0.5,
        };
        (manager.update(&m), manager.dock, manager.gauge.charging())
    };
    for tenth in 0..50 {
        assert!(look(tenth, 0.0, 2.5).0.laser);
    }
    for tenth in 50..36_050 {
        let (orders, dock, charging) = look(tenth, 19.0, -2.0);
        if tenth >= 100 {
            assert!(charging && dock.stands() && !dock.moving(), "{dock:?}");
            assert!(orders.laser && !orders.shut_down && orders.brightness > 0.99, "{orders:?}");
            lit_ms += 100;
        }
    }
    assert!(lit_ms > 3_500_000, "an hour");
    assert_eq!(manager.dock, Dock::Docked);
}

// --- the permit ---------------------------------------------------------------------------------------------------

#[test]
fn every_reason_for_darkness_counts() {
    let mut status = Status::try_from(bytes(&golden("link.json")["statuses"][0][0]).as_slice()).unwrap();
    let mut lit = 0;
    for row in rows(&golden("power.json")["permits"]) {
        let yes = |k: usize| row[k].as_bool().unwrap();
        let mut orders = Orders::default();
        orders.laser = yes(2);
        let wishes = Wishes { halting: yes(0), asked_dark: yes(1), orders: &orders, mapped: yes(3) };
        status.light_ok = row[4].as_bool().unwrap_or(true);
        let board = row[4].as_bool().map(|_| &status);
        let got = ask(board, &wishes);
        let want = match text(&row[5]) {
            "" => None,
            "shutting down" => Some(Dark::ShuttingDown),
            "interlock" => Some(Dark::Board),
            "power" => Some(Dark::Power),
            "asked to be dark" => Some(Dark::Asked),
            "no map of the room" => Some(Dark::NoMap),
            other => panic!("{other}"),
        };
        assert_eq!(got.as_ref().err(), want.as_ref(), "{row}");
        lit += u32::from(got.is_ok());
    }
    assert_eq!(lit, 1, "of 48 situations one allows light");
}
