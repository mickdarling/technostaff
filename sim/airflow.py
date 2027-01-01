"""Runs ``airflow.c`` over the cases that the heat study leans on.

    python3 -m sim airflow     # needs a C compiler; about ten minutes

The results are kept in ``airflow_runs.json``, so nothing else needs the compiler.
"""

from __future__ import annotations

import json
import shutil
import subprocess
import tempfile
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

SOURCE = Path(__file__).with_name("airflow.c")
RESULTS = Path(__file__).with_name("airflow_runs.json")

# Sizes in mm and rises in K, as ``airflow.c`` takes them. The collar as drawn:
AS_DRAWN = {"n": 16, "t": 2, "root": 26, "tip": 38, "len": 200, "gap": 13, "cap": 38, "low": 28.6, "rise": 20}
# Lee, Kim and Kim's test pieces: a 60 mm cylinder 50 mm long between insulating blocks of its own width.
PUBLISHED = {"t": 1, "root": 30, "tip": 60, "len": 50, "gap": 20, "cap": 30, "low": 30, "below": 60, "dz": 1,
             "dt": 1.2, "seconds": 4, "rise": 50}
THIN = {"dz": 1, "dt": 1.2, "seconds": 7}
# Blades through a carbon tube: fewer, and in rows far longer than the collar. Gen 2's tube is 3 in.
BLADES = {"n": 8, "t": 2, "root": 25.4, "tip": 38.1, "gap": 40, "cap": 25.4, "low": 25.4, "rise": 20}
WIDE_BLADES = {"n": 16, "t": 2, "root": 38.1, "tip": 50.8, "gap": 40, "cap": 38.1, "low": 38.1, "rise": 20}


def cases() -> dict[str, dict]:
    along = {"kind": "along"} | AS_DRAWN
    rings = {"kind": "rings"} | AS_DRAWN | THIN
    out = {"as drawn": along}
    out |= {f"fins {n}": along | {"n": n} for n in (8, 12, 20, 24, 30)}
    out |= {f"rise {k}": along | {"rise": k} for k in (10, 35)}
    out |= {f"length {mm}": along | {"len": mm} for mm in (120, 260)}
    out |= {f"tip {mm}": along | {"tip": mm} for mm in (34, 44)}
    out |= {f"neck {mm}": along | {"gap": mm} for mm in (4, 30)}
    out["fine grid"] = along | {"dr": 0.75, "dz": 1.5, "cells": 16, "dt": 0.9, "sweeps": 24, "seconds": 3.5}
    out |= {f"rings {n}": rings | {"n": n} for n in (6, 9, 12, 18, 26, 34)}
    out |= {f"rings 12, rise {k}": rings | {"rise": k} for k in (10, 35)}
    out["rings 12, tip 50"] = rings | {"tip": 50}
    out["rings 7, length 120"] = rings | {"n": 7, "len": 120}
    for name, r in (("root", 26), ("tip", 38)):
        out[f"smooth at the {name}"] = rings | {"kind": "bare", "root": r, "tip": r, "cap": r, "low": r}
    # One angle for every cell, fine enough that a 1 mm fin is one or two cells thick all the way out.
    out |= {f"published {n}": {"kind": "along"} | PUBLISHED | {"n": n, "cells": 324 // n} for n in (9, 18, 36)}
    for name, blades in (("blades", BLADES), ("wide blades", WIDE_BLADES)):
        for mm, seconds, dt in ((160, 5, 1.2), (400, 7, 0.9), (1000, 12, 0.6)):
            out[f"{name} {mm}"] = {"kind": "along"} | blades | {"len": mm, "seconds": seconds, "dt": dt}
    # Ribs round the neck of the open crown: short, far apart, and cooler than the collar, so the air takes longer.
    out["neck ribs"] = along | {"t": 1.6, "root": 42, "tip": 56.1, "len": 126, "cap": 42, "low": 42, "rise": 10,
                                "seconds": 7}
    # Warm air at the height of the crown's underside, from the collar and from today's bare shaft.
    out["air at the crown"] = along | {"above": 233, "wide": 90, "seconds": 7}
    out["air at the crown, bare shaft"] = rings | {"kind": "bare", "root": 25.4, "tip": 25.4, "low": 25.4,
                                                   "len": 600, "rise": 13, "above": 233, "wide": 90, "seconds": 12}
    return out


def solve(program: str, case: dict) -> dict:
    done = subprocess.run([program, *(f"{k}={v}" for k, v in case.items())], capture_output=True, text=True)
    if done.returncode:
        raise RuntimeError(f"{case}: {done.stderr.strip()}")
    return json.loads(done.stdout)


def build(folder: str) -> str:
    compiler = shutil.which("cc")
    if not compiler:
        raise RuntimeError("no C compiler found; the committed results are in sim/airflow_runs.json")
    program = str(Path(folder) / "airflow")
    subprocess.run([compiler, "-O3", "-ffast-math", "-fno-finite-math-only", "-o", program, str(SOURCE), "-lm"],
                   check=True)
    return program


def run(only: list[str] | None = None, workers: int = 10) -> int:
    chosen = {k: v for k, v in cases().items() if not only or k in only}
    with tempfile.TemporaryDirectory() as folder, ThreadPoolExecutor(workers) as pool:
        program = build(folder)
        found = pool.map(lambda case: solve(program, case), chosen.values())
        fresh = {name: {"case": case, **got} for (name, case), got in zip(chosen.items(), found)}
    old = json.loads(RESULTS.read_text(encoding="utf-8")) if RESULTS.exists() and only else {}
    merged = old | fresh
    lines = ",\n".join(f"  {json.dumps(k)}: {json.dumps(merged[k])}" for k in cases() if k in merged)
    RESULTS.write_text("{\n" + lines + "\n}\n", encoding="utf-8")
    for name, r in fresh.items():
        print(f"{name:32} {r['watts']:7.3f} W  {r['h']:.2f} W/m2K  ledge {r['ledge_K']:.1f} K")
    return 0


if __name__ == "__main__":
    raise SystemExit(run())
