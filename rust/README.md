# The staff's own program, in Rust

> "Rust becomes the canonical main on-staff production runtime" — Mick, [#94](https://github.com/mickdarling/technostaff/issues/94)

**The first of five crates is here: what decides whether the staff may show light.** It gives the same answers as the C and Python programs. Nothing on the staff uses it yet. Python stays for models, drawings and as the one to compare with.

| Crate | What it does | State |
|---|---|---|
| [`technostaff-safety`](technostaff-safety/src/lib.rs) | Interlock rules, its serial line, heat, battery, dock, and the permit for each picture | **Here** |
| `technostaff-controls` | The touch grip ([#77](https://github.com/mickdarling/technostaff/issues/77)) and OSC. It will have no way to arm the laser or clear a fault | Next |
| `technostaff-motion` | Motors, tilt and walking | Later |
| `technostaff-optics` | Mirror angles, eye tracking, the wheel with its shutter | Later |
| `technostaff-runtime` | The one program that runs on the staff | Last |

## What it does not do

- **It does not cut the laser.** The [small board](../firmware/interlock_mcu/README.md) does that, with its own program in C. If this crate had a mistake, the board would still go dark by itself.
- **It has not met a real staff.** Everything here is compared with other programs, not with hardware.
- **It does not hold the picture still while the staff falls.** That is [#90](https://github.com/mickdarling/technostaff/issues/90), and it will change the rules for falls first in C, then here.
- **It cannot notice damaged memory.** The board keeps its state twice and compares. Here the fault `CORRUPT` only exists as a word that the board may send.

## Why Rust is worth it here

- **Light needs a permit.** Whatever draws a picture asks [`light::ask`](technostaff-safety/src/light.rs) for a `Permit` first. Nobody can make one up, keep it or use it twice: such a program does not compile. Two tests check that it doesn't.
- **A message is there or it is not.** In C, a flag says whether the numbers beside it are fresh. Here stale numbers cannot be read.
- **No step of arming outside arming.** The compiler knows all nine states, and complains if a rule forgets one.
- **It may not give up.** `unsafe`, `unwrap`, `expect` and `panic` are forbidden. It needs no memory from the heap and no other packages, so it could run on a small board too.

## How we know that it agrees

[`golden.py`](golden.py) runs the real C and Python programs and writes down what they answer. `cargo test` then repeats it:

| What | Compared with | How much |
|---|---|---|
| Interlock | The board's own C | 91 situations, over 50,000 steps of a millisecond, 11 outputs each. Every fault but `CORRUPT` happens |
| Which way is up | The same | 900 readings of the motion sensor, also wild ones |
| Serial line | Python and the heartbeat program in C | 40 damaged streams, 40 status messages, 40 answers |
| Heat, battery and dock | Python | Hours of use, at the docking and lifting ten looks a second |
| Permit | Python | All 48 combinations. One of them allows light |

Then [`test_rust.py`](../tests/test_rust.py) lets anything happen at any time: twelve staffs, 8,000 steps each, every second one of them in somebody's hands. Both programs have to agree after each step.

## Run it

```sh
cd rust
cargo test                              # Rust 1.101.0, which rustup fetches by itself
cargo clippy --all-targets -- -D warnings
cargo fmt --all --check
cd .. && python3 -m pytest tests/test_rust.py
python3 rust/golden.py --write          # after a change to the C or Python programs
```

**Changing a rule?** Change the C first, run `golden.py --write`, and `cargo test` names the step where Rust still does the old thing.
