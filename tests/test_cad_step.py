"""The STEP files are those of today's CAD, and exact: finer and finer facets run towards their volume."""

from pathlib import Path

import pytest

from cad import step, step_check
from cad.scad import Program

SCAD = Path(__file__).resolve().parent.parent / "cad" / "scad"


@pytest.fixture(scope="module")
def builds(pool):
    return {name: pool.submit(step.refresh, name, True) for name in step.NAMES}


@pytest.mark.parametrize("name", step.NAMES)
def test_each_file_is_up_to_date(name, builds):
    """If this fails, run: python3 -m cad.step"""
    assert not builds[name].result(), name


def test_a_file_does_not_depend_on_what_was_built_before():
    """Planes are remembered for the whole process. The shoe's two pairs of equal holes once swapped places."""
    step.text("thermal_spine_collar")
    assert not step.refresh("spine_shoe", True)


@pytest.mark.parametrize("name", ["trunnion_pin", "switch_saddle", "crown_fin", "projector_cradle"])
def test_finer_facets_come_nearer_to_the_exact_volume(name):
    """Half as long, a flat strays a quarter as far. An error in the exact solid would stop this."""
    exact = step_check.check((step.OUT / f"{name}.step").read_text(encoding="ascii")).volume
    path = SCAD / f"{name}.scad"
    sizes = {k: Program(path).value(k) for k in ("fn_big", "fn_hole", "fn_small")}
    off = [Program(path, {k: times * v for k, v in sizes.items()}).solid(name).volume() / exact - 1.0
           for times in (1, 2)]
    assert abs(off[0]) < 0.003
    assert off[1] / off[0] == pytest.approx(0.25, abs=0.01)
