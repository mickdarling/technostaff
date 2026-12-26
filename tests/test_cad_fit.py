"""The parts as a staff: nothing collides, everything can be screwed together."""

from collections import defaultdict
from itertools import combinations

import pytest

from cad import assembly as asm
from cad import checks, fasteners
from cad.scad import Program

D = asm.dims()


def test_nothing_collides(pool):
    """Every pair of items, with the mirror at five tilts and the head at three pans."""
    jobs = asm.jobs()
    assert len(jobs) > 1900
    assert {n for j in jobs for n in j[:2]} == set(asm.ITEMS)
    worst = defaultdict(float)
    for a, b, _, _, shared in pool.map(asm.clash, jobs, chunksize=6):
        worst[a, b] = max(worst[a, b], shared)
    assert {pair: round(v, 1) for pair, v in worst.items() if v > asm.TOUCH_MM3} == {}


def test_a_collision_would_be_noticed():
    sunk = asm.place("projector").transform(((1, 0, 0, 0), (0, 1, 0, 0), (0, 0, 1, -3.0)))
    assert asm.overlap(sunk, asm.place("head_base")) > asm.TOUCH_MM3


def test_hard_stops_catch_the_mirror():
    """Free at the working limits, touching a stop within a degree of beam after them."""
    def grip(el):
        return asm.overlap(asm.place("mirror_carrier", el), asm.place("yoke_bearing_arm"))
    for sign, limit in ((1, D["tilt_stop_up"]), (-1, D["tilt_stop_down"])):
        assert grip(float(limit)) < 0.05
        assert grip(limit + sign * 1.0) > 0.3


LOW = ("shaft_tube", "compute_sled", "processor", "accelerator", "heat_shoe", "safety_sled", "relay",
       "battery_sleds", "cells", "foot_hub", "foot_lid", "foot_legs", "ballast", "service_endcap",
       "camera_ring", "camera_board", "switch_saddles")
LIGHT = (("tube_wall", 1.2446), ("battery_sleds", 1), ("ballast_rings", 1))
HEAVY = (("battery_sleds", 4), ("ballast_rings", 3))


def _shared(job):
    settings, a, b = job
    staff = Program(asm.SCAD / "assembly.scad", dict(settings))
    return job, asm.overlap(staff.solid(f"at_{a}"), staff.solid(f"at_{b}"))


@pytest.mark.parametrize("settings", [LIGHT, HEAVY], ids=["light", "heavy"])
def test_other_variants_fit_too(pool, settings):
    jobs = [(settings, a, b) for a, b in combinations(LOW, 2)]
    hits = {j[1:]: round(v, 1) for j, v in pool.map(_shared, jobs, chunksize=4) if v > asm.TOUCH_MM3}
    assert hits == {}


def test_thin_tube_parts_are_still_solid():
    for name in ("battery_sled", "safety_sled", "compute_sled", "heat_shoe", "shaft_tube"):
        mesh = Program(asm.SCAD / f"{name}.scad", dict(LIGHT[:1])).solid(name).mesh()
        assert mesh.problems() == [], name
        assert mesh.shells() == 1, name


def test_a_driver_reaches_every_screw(pool):
    jobs = {s.step: pool.submit(_blocked, k) for k, s in enumerate(fasteners.SCREWS)}
    assert {step: job.result() for step, job in jobs.items() if job.result()} == {}


def _blocked(k):
    return fasteners.blocked(fasteners.SCREWS[k])


def test_mirror_needs_no_counterweight():
    """The tilt motor (rated 600 g cm at least) holds the off-centre mirror with under a tenth of that."""
    assert checks.tilt_imbalance() < 0.1 * 6000.0  # g mm
