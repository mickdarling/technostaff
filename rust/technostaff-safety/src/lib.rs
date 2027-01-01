//! What decides whether the staff may show light.
//!
//! | Module | What it is | Checked against |
//! |---|---|---|
//! | [`interlock`] | The interlock's rules, once a millisecond | `firmware/interlock_mcu/interlock_fsm.c` |
//! | [`lean`] | Which way is up, and is it falling | the same |
//! | [`hand`] | Is it held level by a hand, like a flashlight | the same |
//! | [`link`] | Messages to and from the interlock board | `runtime/link.py`, `runtime/heartbeat_c` |
//! | [`power`] | Heat, battery and dock | `runtime/thermal_power.py` |
//! | [`light`] | The permit for one picture | `runtime/system.py` |
//! | [`words`] | States, faults and limits | `firmware/interlock_mcu/interlock_fsm.h` |
//!
//! **None of this cuts the laser.** The small board does, with its own program in C, and the filter keeps the light weak
//! enough whatever any program does. See `firmware/interlock_mcu/README.md`.
#![no_std]
#![forbid(unsafe_code)]

pub mod hand;
pub mod interlock;
pub mod lean;
pub mod light;
pub mod link;
pub mod power;
pub mod words;
