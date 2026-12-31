"""The quick rules on params.scad hold, and each one can fail."""

import pytest

from cad import sanity
from cad.assembly import dims


@pytest.mark.parametrize("option", sanity.BUILDS.values(), ids=sanity.BUILDS)
def test_every_rule_holds(option):
    assert [text for text, ok in sanity.rules(option) if not ok] == []


@pytest.mark.parametrize("option, change, words", [
    ("", {"battery_z": 50}, "battery ends below the safety bay"),
    ("", {"compute_z": 1090}, "computer ends below the stop button"),
    ("spine", {"sp_z": [680, 920]}, "computer ends below the spine collar 1"),
    ("spine", {"key_z": 895}, "spine collar 1 ends below the arming key"),
    ("radiator", {"stop_z": 1050}, "stop button is below the radiator"),
    ("", {"ilk_board": [47, 100, 1.6]}, "interlock board fits"),
    ("", {"ilk_board": [39, 115, 1.6]}, "interlock board, in height"),
    ("", {"bms_size": [5, 47, 68]}, "battery protection board fits"),
    ("", {"glass_w": 101}, "window's corners"),
    ("spine", {"sp_pipe_r": 21.0}, "heat pipes fits"),
    ("", {"ferrule_bore": 46}, "ferrule: "),
    ("", {"head_wall": 1.0}, "printed head shell"),
    ("spine", {"sp_n": 14}, "carbon between two slots"),
    ("", {"tilt_z": 1600}, "tilt axis height"),
    ("", {"ring_z": 1421}, "camera ring height"),
    ("", {"mirror_size": 70}, "mirror is no smaller"),
    ("spine", {"sp_t": 2.3}, "slots are wider"),
    ("", {"pin_squeeze": 3.5}, "pins still press"),
    ("crown", {"oc_fin_in": 52}, "mirror turns inside the fins"),
    ("crown", {"oc_cheek_y1": 45}, "tilt motor turns inside the fins"),
    ("crown", {"oc_rotor": 60}, "mirror tilts under the yoke's bar"),
    ("crown", {"oc_neck_od": 76}, "camera beside the projector"),
    ("crown", {"oc_fin_t": 3.0}, "fin's thickness"),
])
def test_a_wrong_number_is_caught(option, change, words, monkeypatch):
    monkeypatch.setattr(sanity, "dims", lambda o="": {**dims(o), **change})
    bad = [text for text, ok in sanity.rules(option) if not ok]
    assert any(words in text for text in bad), bad


def test_the_command_reports_and_fails(monkeypatch, capsys):
    assert sanity.main() == 0
    assert capsys.readouterr().out.count("rules hold") == 4
    monkeypatch.setattr(sanity, "dims", lambda o="": {**dims(o), "head_wall": 0.5})
    assert sanity.main() == 1
    assert "WRONG  printed head shell: 0.50 mm, at least 1.2" in capsys.readouterr().out
