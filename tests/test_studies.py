"""The repeated-trial studies quoted in the architecture document."""

from sim import studies


def test_studies_hold_at_small_scale():
    out = studies.report(builds=3, walks=8)
    errors = out["calibrated_pointing_error_mrad"]
    assert errors["five elevations"]["max"] < 0.6 < errors["one level sweep"]["median"]
    walks = {(w["speed_m_s"], w["missed_detections"]): w for w in out["walks_through_the_beam"]}
    for key, row in walks.items():
        assert row["crossings"] >= 6
        if key[0] <= studies.SafetyConfig().max_head_speed:
            assert row["with_a_lit_head"] == 0
    assert walks[(6.0, 0.05)]["with_a_lit_head"] > 0  # runners defeat it; the filter must not rely on it
