"""G1 v1.4-H design checks, with no connection to hardware."""
import json
from xml.etree import ElementTree

import pytest

from cad import tether as t
from cad import three_fin
from cad.tether_drawing import FIG


def test_split_clears_existing_collar_and_grip():
    dims = t.joint()
    assert dims["split_mm"] == 1071
    assert dims["upper_gap_mm"] == 8.5
    assert dims["lower_gap_mm"] == 9
    assert dims["collar_mm"] + dims["upper_gap_mm"] + dims["lower_gap_mm"] == pytest.approx(61.5)
    assert t.D["sp_key_z"] < dims["split_mm"] < t.D["gr_z"] < t.D["stop_z"]


def test_split_keeps_controls_and_optics_together():
    upper = t.upper_parts()
    assert {"projector", "grip C", "stop_button", "imu", "ring_cameras", "crown_neck", "beam_camera"} <= upper.keys()
    assert not ({"cell", "cm5", "key_switch", "thermal_spine_collar", "spine_blade", "heat_pipes"} & upper.keys())
    assert all(z >= t.SPLIT for m, z in upper.values())
    assert t.mass_case(0, 0, 0)["assembled_kg"] == pytest.approx(three_fin.loads()["H"]["kg"], abs=0.001)


def test_cable_weight_moves_between_hand_and_base():
    light, heavy = (t.mass_case(cord_share=f) for f in (0, 1))
    for case in (light, heavy):
        assert case["hand_kg"] + case["base_kg"] == pytest.approx(case["assembled_kg"])
        assert case["above_hook_mm"] > 200
    assert heavy["hand_kg"] - light["hand_kg"] == pytest.approx(0.1)
    assert heavy["base_kg"] == heavy["dry_base_kg"]
    with pytest.raises(ValueError):
        t.mass_case(cord_share=1.1)


def test_payout_depends_on_actual_bend_radius_and_height():
    cord = t.Payout()
    assert cord.loop == pytest.approx(0.4685, abs=0.0001)
    assert 0.08 < cord.stowed_margin() < 0.09
    assert t.Payout(radius=0.04).stowed_margin() < 0
    assert cord.reach(1.2) == pytest.approx(1.34, abs=0.005)
    assert cord.reach(1.2) > cord.reach(1.5) > cord.reach(1.8) > 0
    assert cord.reach(2.1) is None
    with pytest.raises(ValueError):
        t.Payout(radius=0.05)


def test_low_exit_reduces_leverage_but_upward_pull_matters():
    b = t.mass_case()
    assert t.pull(b, t.EXIT) > 2 * t.pull(b, t.SPLIT)
    assert t.pull(b, t.EXIT, 45) < t.pull(b, t.EXIT)
    assert t.pull(b, t.EXIT, 90) == t.pull(b, t.SPLIT, 90)
    with pytest.raises(ValueError):
        t.pull(b, -1)


def test_release_path_and_saved_results():
    data = t.report()
    joint = data["coupling"]
    assert joint["samples"] == 116
    assert joint["worst_overlap_mm3"] < 0.01
    assert joint["locked_2mm_mm3"] > 500
    assert joint["misaligned_mm3"] > 70
    assert joint["lift_clearance_mm"] > 0 and joint["pilot_clearance_mm"] > 0
    assert data == json.loads(FIG.with_suffix(".json").read_text())
    drawing = ElementTree.parse(FIG)
    text = " ".join(drawing.getroot().itertext())
    assert t.VERSION in text
    assert len(drawing.findall(".//{http://www.w3.org/2000/svg}image")) == 3
    for key in ("hand_kg", "base_kg"):
        assert f'{data["nominal"][key]:.2f}' in text
    page = (t.ROOT / "docs/TETHERED_HEAD.md").read_text()
    row = "| {} | {:.2f} kg | {:.2f} kg | {:.2f} kg |"
    for name, key in (("In hand", "hand_kg"), ("On tripod", "base_kg"), ("Assembled", "assembled_kg")):
        assert row.format(name, *(data[case][key] + 1e-9 for case in ("low", "nominal", "high"))) in page
    for value in (f'{data["nominal"]["reference_kg"]:.2f} kg', f'{data["tip_N"][str(t.SPLIT)]["0"]:.1f} N',
                  f'{data["tip_N"][str(t.EXIT)]["0"]:.1f} N', f'{data["tip_N"][str(t.EXIT)]["45"]:.1f} N'):
        assert f"**{value}**" in page, value
