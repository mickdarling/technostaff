"""The interlock board's own C code, compiled for this computer and called from Python.

There is no second version of the interlock written in Python. The simulated staff and the tests run the same source
files that go into the controller. A C compiler named ``cc`` has to be installed (``CC`` picks another).
"""
from __future__ import annotations

import ctypes as ct
import hashlib
import os
import shutil
import subprocess
import tempfile
from functools import lru_cache
from pathlib import Path
from typing import Any

SOURCE = Path(__file__).resolve().parents[1] / "firmware" / "interlock_mcu"
LOGIC = ("interlock_fsm.c", "motion.c", "sense.c", "link.c", "main.c", "port_host/port.c")
FLAGS = ("-std=c99", "-O2", "-fPIC", "-shared", "-Wall", "-Wextra", "-Werror")
TEMP_BAD = -(2 ** 31)
BEAT_DARK, BEAT_HALTED, BEAT_STRAIGHT = 1, 2, 4
GRIP_A, GRIP_B, STOW_A, STOW_B, AHEAD = 1, 2, 4, 8, 16  # bits of a staff with a grip switch


class CompilerMissing(RuntimeError):
    pass


def build(source: Path = SOURCE, logic: tuple[str, ...] = LOGIC, flags: tuple[str, ...] = FLAGS,
          name: str = "interlock") -> Path:
    """Compile once for each version of the sources, and return the library's path."""
    compiler = shutil.which(os.environ.get("CC", "cc"))
    if compiler is None:
        raise CompilerMissing("the staff's firmware needs a C compiler; install one, or set CC to its name")
    digest = hashlib.sha256(" ".join((compiler, *flags)).encode())
    files = [(source / f).resolve() for f in logic]
    for path in sorted({*files, *(h for f in files for h in f.parent.glob("*.h"))}):
        digest.update(path.read_bytes())
    folder = source / "build"
    try:
        folder.mkdir(exist_ok=True)
    except OSError:
        folder = Path(tempfile.gettempdir())
    library = folder / f"{name}-{digest.hexdigest()[:16]}.so"
    if not library.exists():
        with tempfile.TemporaryDirectory(dir=folder) as scratch:  # several tests may build at the same time
            fresh = Path(scratch) / library.name
            subprocess.run([compiler, *flags, "-o", str(fresh), *(str(source / f) for f in logic)], check=True,
                           capture_output=True, text=True)
            os.replace(fresh, library)
    return library


U32, I32 = ct.c_uint32, ct.c_int32


def _struct(name: str, fields: list[tuple]) -> type[ct.Structure]:
    return type(name, (ct.Structure,), {"_fields_": fields})


Light = _struct("Light", [(n, U32) for n in ("edges", "gap_us", "high_us")])
Inputs = _struct("Inputs", [
    *((n, U32) for n in ("now_ms", "key_run", "key_arm", "stop1_ok", "stop2_ok", "cover_ok", "filter_ok", "relay_nc")),
    ("light", Light * 2), ("motion_new", U32), *((n, I32) for n in ("ax", "ay", "az", "gx", "gy", "gz")),
    ("power_new", U32),
    *((n, I32) for n in ("pack_mv", "switch_mv", "laser_mv", "laser_ma", "pack_ma", "battery_dc", "head_dc")),
    *((n, U32) for n in ("beat_new", "beat_answer", "mask_seq", "mask_age_ms", "beat_flags", "node_new", "node_mm")),
    ("beat_window", U32), ("window_at", U32 * 2), ("window_half", U32 * 2),
    *((n, U32) for n in ("mirror_new", "mirror_good", "mirror_count")), ("mirror_turn", U32 * 2),
    *((n, U32) for n in ("aim_new", "aim_count", "aim_bits", "aim_mm"))])
Outputs = _struct("Outputs", [(n, U32) for n in (
    "solid", "pump", "light_ok", "sys_hold", "waiting", "state", "fault", "hold", "challenge", "proved", "release_ms")])
Host = _struct("Host", [
    ("pins", Inputs), ("dock_mv", I32), *((n, U32) for n in ("link_n", "node_n", "sent_n", "fed")),
    ("link", ct.c_uint8 * 256), ("node", ct.c_uint8 * 64), ("sent", ct.c_uint8 * 128), ("out", Outputs),
    ("mirror_axes", U32), ("only_reset", U32), ("aim_mode", U32)])


@lru_cache(maxsize=1)
def library() -> ct.CDLL:
    lib = ct.CDLL(str(build()))
    for name in ("ilk_state_name", "ilk_fault_name", "ilk_fault_text", "ilk_hold_name", "ilk_setting_name",
                 "ilk_setting_text"):
        getattr(lib, name).restype = ct.c_char_p
        getattr(lib, name).argtypes = [U32]
    for name, takes in (("ilk_fault_limit_ms", [U32]), ("ilk_fault_release", [U32]), ("ilk_sizeof", [U32]),
                        ("ilk_answer", [U32, U32]), ("ilk_setting_limit", [U32, ct.c_int])):
        getattr(lib, name).restype = U32
        getattr(lib, name).argtypes = takes
    lib.sense_ntc.restype, lib.sense_ntc.argtypes = I32, [U32]
    lib.host_sizeof.restype, lib.host_sizeof.argtypes = U32, [U32]
    lib.motion_ask.argtypes = [ct.c_void_p, ct.c_void_p]
    lib.motion_told.argtypes = [ct.c_void_p, ct.c_int, ct.c_char_p, ct.c_void_p]
    return lib


def _names(function: str) -> list[str]:
    out: list[str] = []
    while (text := getattr(library(), function)(len(out))) not in (None, b"?"):
        out.append(text.decode())
    return out


@lru_cache(maxsize=1)
def states() -> list[str]:
    return _names("ilk_state_name")


@lru_cache(maxsize=1)
def holds() -> list[str]:
    return _names("ilk_hold_name")


@lru_cache(maxsize=1)
def faults() -> dict[str, dict]:
    """Fault -> its words, its longest reaction time and what releases it, as the C table has them."""
    lib = library()
    return {name: {"text": lib.ilk_fault_text(i).decode(), "limit_ms": lib.ilk_fault_limit_ms(i),
                   "release": {0: "", 1: "key to run, then arm", 2: "power off and on"}[lib.ilk_fault_release(i)]}
            for i, name in enumerate(_names("ilk_fault_name"))}


@lru_cache(maxsize=1)
def config_type() -> type[ct.Structure]:
    return _struct("Config", [(n, U32) for n in _names("ilk_setting_name")])


@lru_cache(maxsize=1)
def settings() -> dict[str, dict]:
    """Setting -> least, usual and greatest value, and what it means."""
    lib, usual = library(), config_type()()
    lib.ilk_defaults(ct.byref(usual))
    return {n: {"least": lib.ilk_setting_limit(i, 0), "usual": getattr(usual, n), "most": lib.ilk_setting_limit(i, 1),
                "text": lib.ilk_setting_text(i).decode()} for i, n in enumerate(_names("ilk_setting_name"))}


def answer(challenge: int, mask_seq: int) -> int:
    return library().ilk_answer(challenge, mask_seq)


class Interlock:
    """One interlock board's logic. Fill in ``inputs``, call ``step``, read ``out``."""

    def __init__(self, seed: int = 1, cut: bool = True, **changed: int):
        self.lib = library()
        sizes = [self.lib.ilk_sizeof(k) for k in range(4)]
        mirrored = [ct.sizeof(t) for t in (config_type(), Inputs, Outputs)]
        if mirrored != sizes[:3]:
            raise RuntimeError(f"the C structures have changed: {sizes[:3]} against {mirrored}")
        self.config = config_type()()
        self.lib.ilk_defaults(ct.byref(self.config))
        for name, value in changed.items():
            if name not in settings():
                raise KeyError(name)
            setattr(self.config, name, value)
        self.memory = (ct.c_uint8 * sizes[3])()
        self.inputs, self.out = Inputs(), Outputs()
        self.lib.ilk_init(ct.byref(self.memory), ct.byref(self.config), U32(seed), U32(cut))

    def config_ok(self) -> bool:
        return bool(self.lib.ilk_config_ok(ct.byref(self.config)))

    def step(self) -> Any:
        self.lib.ilk_step(ct.byref(self.memory), ct.byref(self.inputs), ct.byref(self.out))
        return self.out

    @property
    def state(self) -> str:
        return states()[self.out.state]

    @property
    def fault(self) -> str:
        return list(faults())[self.out.fault]

    @property
    def hold(self) -> str:
        return holds()[self.out.hold]


class Program:
    """The controller's whole program, main loop and serial frames included, on a board made of memory."""

    def __init__(self, seed: int = 1, mirror_axes: int = 0, only_reset: bool = False, aim_mode: bool = False):
        self.lib = library()
        if self.lib.host_sizeof(0) != ct.sizeof(Host):
            raise RuntimeError("the C structures have changed")
        self.memory = (ct.c_uint8 * self.lib.host_sizeof(1))()
        self.host = Host(fed=seed, mirror_axes=mirror_axes, only_reset=only_reset,
                         aim_mode=aim_mode)
        self.pins, self.out = self.host.pins, self.host.out
        self.lib.host_start(ct.byref(self.memory), ct.byref(self.host))

    def __deepcopy__(self, memo: dict) -> "Program":
        """Another board in the same state. The program keeps no pointers in its memory."""
        twin = object.__new__(Program)
        twin.lib = self.lib
        twin.memory = type(self.memory).from_buffer_copy(self.memory)
        twin.host = Host.from_buffer_copy(self.host)
        twin.pins, twin.out = twin.host.pins, twin.host.out
        return twin

    def tick(self, now_ms: int, from_computer: bytes = b"", from_ring: bytes = b"") -> bytes:
        """One millisecond. Returns what the board sent to the computer."""
        h = self.host
        h.link_n, h.node_n = min(256, len(from_computer)), min(64, len(from_ring))
        ct.memmove(h.link, from_computer, h.link_n)
        ct.memmove(h.node, from_ring, h.node_n)
        self.lib.host_tick(ct.byref(self.memory), ct.byref(h), U32(now_ms & 0xffffffff))
        return bytes(h.sent[:h.sent_n])

    @property
    def state(self) -> str:
        return states()[self.out.state]

    @property
    def fault(self) -> str:
        return list(faults())[self.out.fault]

    @property
    def hold(self) -> str:
        return holds()[self.out.hold]
