"""runtime/bench.py and runtime/cli.py: the hand tests, their marks, and what counts as passed."""
import json
import math

import pytest

from hardware.electrical import power
from runtime import bench
from runtime.bench import BY_ID, PROTOCOL, STAGES, Session
from runtime.cli import main


def good(step):
    """A value that passes."""
    if step.kind == "confirm":
        return True
    if step.kind == "note":
        return "seen"
    low = step.least if step.least is not None else 0.0 if step.most is not None else 0.0
    return low if step.most is None else 0.5 * (low + step.most)


def through(session, stage):
    """Pass every step up to and including this stage."""
    for s in PROTOCOL:
        if s.stage <= stage:
            assert session.record(s.id, good(s), "Test Person", 1.0).passed
    return session


# --- the marks ----------------------------------------------------------------------------------------------

def test_steps_are_complete():
    assert len(BY_ID) == len(PROTOCOL) > 50
    assert {s.stage for s in PROTOCOL} == set(range(len(STAGES)))
    for s in PROTOCOL:
        assert s.kind in ("confirm", "number", "note") and s.do.endswith((".", "?")), s.id
        assert (s.least is not None or s.most is not None) == (s.kind == "number"), s.id
        assert s.judge(good(s)), s.id
    assert [s.stage for s in PROTOCOL] == sorted(s.stage for s in PROTOCOL)


@pytest.mark.parametrize("r", bench.DISTANCES)
def test_power_marks_come_from_the_eye_safety_model(r):
    mark = BY_ID[f"R4-{round(1000 * r)}"].most
    # A beam that reads exactly the mark uses 90% of the limit, whatever its distance, and never passes 1 mW.
    share = mark / bench.aperture_mw(r, bench.BARE) * max(bench.BARE.ratios(r).values())
    assert mark == 1.0 and share < 0.9 or share == pytest.approx(0.9, abs=0.04)
    assert bench.aperture_mw(r) < mark  # the design passes, by calculation
    assert BY_ID["R5"].judge(bench.aperture_mw(r, bench.BARE) / bench.aperture_mw(r))


def test_without_the_filter_the_power_test_fails():
    for r in bench.DISTANCES[:2]:
        assert not BY_ID[f"R4-{round(1000 * r)}"].judge(bench.aperture_mw(r, bench.BARE))


def test_finished_head_has_the_strictest_near_mark():
    near = [BY_ID[f"R4-{mm}"].most for mm in (100, 125, 160)]
    marks = {s.most for s in PROTOCOL if s.id.startswith(("L3", "L4"))}
    assert marks == {min(near)}
    assert bench.aperture_mw(0.1) < min(near)


def test_marks_agree_with_the_electrical_design():
    assert BY_ID["E8"].most > power.PUMP_MS + power.RELAY_OFF_MS
    assert BY_ID["E7"].do.count("27 Ω") == 1 and power.PACK_MAX ** 2 / 27 < 11
    assert BY_ID["E13"].least < power.PACK_STOP


def test_every_power_test_with_light_is_a_gate():
    for s in PROTOCOL:
        if s.id.startswith(("R4", "L3", "L4")) or s.id in ("R6", "R7"):
            assert s.gate and s.kind != "note"


# --- the record ---------------------------------------------------------------------------------------------

def test_stages_open_one_after_the_other():
    s = Session()
    assert s.open_stage() == 0 and s.next_step().id == "R1"
    with pytest.raises(PermissionError, match="Bench rig"):
        s.record("E5", 5.0, "Test Person", 1.0)
    through(s, 0)
    assert s.open_stage() == 1 and s.released(0) and not s.released(1)
    through(s, 4)
    assert s.released(4) and s.next_step() is None


def test_one_failed_gate_closes_the_way_again():
    s = through(Session(), 1)
    assert not s.record("R4-100", 1.9, "Test Person", 2.0).passed
    assert s.open_stage() == 0 and not s.released(0)
    assert s.next_step().id == "R4-100"
    s.record("R4-100", 0.6, "Test Person", 3.0, "new filter")
    assert s.released(1)
    assert [r.value for r in s.records if r.step == "R4-100"][-2:] == [1.9, 0.6]  # the failure stays on record


def test_a_test_that_is_no_gate_may_fail():
    s = through(Session(), 0)
    assert not s.record("R14", 80.0, "Test Person", 2.0).passed
    assert s.released(0) and s.summary()["stages"][0]["failed"] == ["R14"]


def test_simulated_results_never_release_anything():
    s = through(Session(simulated=True), 4)
    assert not any(s.released(n) for n in range(5))
    mixed = Session(records=list(s.records))  # simulated records in a real session
    assert mixed.open_stage() == 0 and not mixed.released(0)


@pytest.mark.parametrize("step, value", [("R1", 1), ("R1", "yes"), ("R5", "3"), ("R5", True), ("R5", math.nan),
                                         ("R9", " ")])
def test_wrong_kinds_of_answer(step, value):
    with pytest.raises(ValueError):
        Session().record(step, value, "Test Person", 1.0)


def test_nameless_tests_do_not_count():
    with pytest.raises(ValueError):
        Session().record("R1", True, "  ", 1.0)
    with pytest.raises(KeyError):
        Session().record("X9", True, "Test Person", 1.0)


def test_file_is_written_at_once_and_notices_changes(tmp_path):
    path = tmp_path / "b" / "bench.json"
    through(Session(path=path), 0)
    again = Session.load(path)
    assert again.released(0) and len(again.records) == sum(s.stage == 0 for s in PROTOCOL)
    path.write_text(path.read_text().replace('"passed": true', '"passed": false', 1))
    with pytest.raises(ValueError, match="by hand"):
        Session.load(path)


def test_stricter_marks_apply_to_old_records(tmp_path, monkeypatch):
    path = tmp_path / "bench.json"
    through(Session(path=path), 0)
    from dataclasses import replace
    monkeypatch.setitem(BY_ID, "R5", replace(BY_ID["R5"], least=3.3))
    assert not Session.load(path).latest()["R5"].passed


def test_page_shows_every_step_and_result():
    s = Session()
    s.record("R4-100", 1.9, "Test Person", 2.0)
    page = bench.markdown(s)
    assert all(f"| {x.id} |" in page for x in PROTOCOL)
    assert "FAIL: 1.9" in page
    rows = [line for line in bench.markdown().split("\n") if line.startswith("|")]
    assert {line.count("|") for line in rows} == {6}


# --- the commands -------------------------------------------------------------------------------------------

def test_selftest_command(tmp_path, capsys):
    assert main(["selftest"]) == 0
    out = capsys.readouterr()
    assert "SIMULATED" in out.err and "ok    interlock board" in out.out
    assert main(["selftest", "--break-part", "motion sensor silent"]) == 1
    assert "FAIL  interlock ready" in capsys.readouterr().out


def test_preflight_says_no_until_real_tests_have_passed(tmp_path, capsys):
    assert main(["--store", str(tmp_path), "preflight"]) == 1
    out = capsys.readouterr().out
    assert "NO GO: calibration, bench tests" in out
    through(Session(simulated=True, path=tmp_path / "bench.json"), 4)
    assert main(["--store", str(tmp_path), "preflight"]) == 1
    assert "bench tests" in capsys.readouterr().out.split("NO GO")[1]


def test_run_mock_command(capsys):
    assert main(["run-mock", "--seconds", "0.3", "--mode", "camera", "--json"]) == 0
    t = json.loads(capsys.readouterr().out)
    assert t["simulated"] and t["picture"]["mode"] == "camera" and t["laser"]["lit"]


def test_bench_command_records_and_refuses(tmp_path, capsys):
    store = ["--store", str(tmp_path), "bench-protocol"]
    assert main([*store, "--record", "R1", "yes", "--by", "Test Person"]) == 0
    assert main([*store, "--record", "R4-100", "2.0", "--by", "Test Person"]) == 1
    assert main([*store, "--record", "E5", "5.0", "--by", "Test Person"]) == 1
    assert main([*store, "--record", "R1", "yes"]) == 1  # by nobody
    out = capsys.readouterr().out
    assert "R1: pass" in out and "R4-100: FAIL" in out and "has to pass before" in out and "who did" in out
    assert main(store) == 0
    out = capsys.readouterr().out
    assert "pass  R1" in out and "FAIL  R4-100" in out and "next: R2" in out
    assert main([*store, "--page"]) == 0
    assert "FAIL: 2.0" in capsys.readouterr().out
