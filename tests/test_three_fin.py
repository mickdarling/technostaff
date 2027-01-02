"""G1 v1.3 and the reference assembly must remain separately reproducible."""
import json
import math
from xml.etree import ElementTree

import pytest

from cad import cam_crown as cam
from cad import three_fin as study
from cad.three_fin_drawing import OUT


def test_physical_and_optical_layout_agree():
    assert cam.D["oc_count"] == 4 and cam.D["oc_fin_a"] == 45
    assert [math.degrees(a) for a in study.HEAD.azimuths] == pytest.approx([60, 180, 300])
    assert study.HEAD.cable_fin == study.D["oc_cable_fin"] == 1
    assert study.HEAD.stop == 180
    assert study.fixed("crown_fins").volume() == pytest.approx(cam.place("crown_fins").volume() * 2 / 3)
    assert study.fixed("crown_cable_fin").hi[0] < 0
    assert study.fixed("crown_films").hi[0] < 0
    assert max(study.clearances().values()) < 0.01


def test_grip_and_radiator():
    d = study.D
    before, after = study.layout(cam.D), study.layout(d)
    assert before["collar_gap_mm"] == -18.5
    assert after["face_cm2"] >= 1.10 * before["face_cm2"]
    low = d["gr_z"] + d["gr_low"]
    assert low - study.fixed("spine_collars").hi[2] == pytest.approx(61.5)
    assert low - study.fixed("spine_blades").hi[2] == pytest.approx(81.5)
    assert low - study.fixed("heat_pipes").hi[2] > 60
    assert d["sp_z"][0] + d["sp_len"] + 2 * d["sp_over"] < d["sp_key_z"] - d["switch_d"] / 2
    assert d["sp_key_z"] + d["switch_d"] / 2 < d["sp_z"][1]
    assert d["sp_compute_z"] + d["compute_len"] < d["sp_z"][0]
    assert d["sp_n"] == 8


def test_two_load_cases_and_visible_version():
    r = study.loads()
    assert r["L"]["kg"] == pytest.approx(4.73, abs=0.005)
    assert r["H"]["kg"] - r["L"]["kg"] == pytest.approx(0.743, abs=0.001)
    assert r["H"]["horizontal_Nm"] > r["L"]["horizontal_Nm"]
    assert r["H"]["balance_open_m"] < r["H"]["balance_m"] < r["L"]["balance_m"]
    page = (study.ROOT.parent / "docs/THREE_FIN.md").read_text()
    for quote in (f'{r["H"]["kg"]:.2f} kg |', f'{r["H"]["weight_N"]:.1f} N |', f'{r["H"]["horizontal_Nm"]:.2f} N·m',
                  f'{1000 * r["H"]["balance_m"]:.0f} mm folded, {1000 * r["H"]["balance_open_m"]:.0f} mm open'):
        assert quote in page, quote
    text = " ".join(ElementTree.parse(OUT).getroot().itertext())
    for mode in ("L", "H"):
        assert f"{study.VERSION}-{mode}" in text
        assert f'{r[mode]["kg"]:.2f} kg' in text


def test_forward_park_and_shadow_boundaries():
    assert cam.place("cam_mirror", cam.PARK).hi[0] < -7
    assert study.axial_field(0.90)["clean"] == 1
    assert study.axial_field(0.95)["clean"] < 1
    assert study.axial_field(1, 90)["clean"] < 0.85
    for sign in (-1, 1):
        for find, edge in [(cam._tree, 9), (study.tree, 22)]:
            assert cam.wall(0, sign * (edge - 1), (24, 14), tree_for=find)["clean"] == 1
            assert "crown_fins" in cam.wall(0, sign * edge, (24, 14), tree_for=find)["blocked"]
    with pytest.raises(ValueError):
        study.axial_field(0)


def test_ground_contact_is_the_primary_load_case():
    assert study.planted(4.73, 0.997, 0) == 0
    assert study.planted(4.73, 0.997, 5) == pytest.approx(3.38, abs=0.02)
    assert study.planted(4.73, 0.997, -5) == pytest.approx(-study.planted(4.73, 0.997, 5))
    with pytest.raises(ValueError):
        study.planted(4.73, 0.997, 90)


def test_saved_study():
    data = json.loads((OUT.parent / "g1-v1.3.json").read_text())
    assert data["version"] == study.VERSION
    assert data["loads"] == study.loads()
    assert data["new"] == study.layout(study.D)
    assert data["light"]["axial"]["0.9"]["clean"] == 1
