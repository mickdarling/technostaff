"""The wiring as data: every wire lands on a pin, nothing feeds the laser round the interlock, files match."""
import csv
import itertools
import json
import math
import xml.etree.ElementTree as ET
from pathlib import Path

import pytest

from cad.assembly import dims
from hardware.electrical import __main__ as build
from hardware.electrical import boards, harness, power, ratings
from hardware.electrical import interlock_logic as logic
from procurement import master
from sim.trades import LOADS_W

ROOT = Path(__file__).resolve().parent.parent
HERE = ROOT / "hardware" / "electrical"
NETS = boards.nets()
DOC = (ROOT / "docs" / "ELECTRICAL_AND_HARNESS.md").read_text(encoding="utf-8")


# --- the generated files ------------------------------------------------------------------------------------

@pytest.mark.parametrize("name,text", build.files().items(), ids=lambda v: v if len(v) < 60 else "")
def test_committed_files_are_current(name, text):
    """If this fails, run: python3 -m hardware.electrical --write"""
    assert (HERE / name).read_text(encoding="utf-8") == text


def test_command_says_whether_files_are_current(capsys):
    assert build.main([]) == 0
    assert "current" in capsys.readouterr().out


def test_schematics_are_svg_and_show_every_part_and_every_net():
    for b in boards.MADE:
        text = "".join(p.read_text() for p in HERE.glob(f"schematic_{b.name}*.svg"))
        for c in b.components.values():
            assert f">{c.ref} {c.value}<" in text or f">{c.ref}  {c.value}<" in text, (b.name, c.ref)
            assert all(n == boards.NC or f">{n}<" in text for n in c.pins.values()), (b.name, c.ref)
    for p in HERE.glob("*.svg"):
        assert ET.parse(p).getroot().tag.endswith("svg")


# --- the netlist --------------------------------------------------------------------------------------------

def test_every_net_joins_at_least_two_pins():
    assert {n: p for n, p in NETS.items() if len(p) < 2} == {}


@pytest.mark.parametrize("cables,every,empty", [(harness.CABLES, NETS, ()),
                                                (harness.CROWN_CABLES, boards.nets(boards.ALL), harness.EMPTY)],
                         ids=["turning head", "open crown"])
def test_every_board_net_that_leaves_a_board_is_carried_by_a_cable(cables, every, empty):
    """Follow the cables, the splices and the mating contacts: each net must be one connected piece of copper."""
    def alive(pins):
        """Without the empty sockets, and without a board that such a net reaches through nothing else."""
        plugs = {p.split(".")[0] for p in pins if p.split(".")[1][0] == "J" and p.rsplit(".", 1)[0] not in empty}
        dead = {p.split(".")[0] for p in pins if p.rsplit(".", 1)[0] in empty} - plugs
        return [p for p in pins if p.split(".")[0] not in dead and p.rsplit(".", 1)[0] not in empty]

    every = {n: alive(pins) for n, pins in every.items()}
    links = [(p, q) for p, q in (*boards.SPLICES,)]
    for c in cables:
        for net, _ in c.wires:
            ends = [f"{e.at}." for e in (c.a, c.b)]
            links.append(tuple(next(p for p in every[net] if p.startswith(e)) for e in ends))
        if c.a.how == "ribbon" and c.id != "W21":
            links += [(f"{c.a.at}.{21 - i}", f"{c.b.at}.{i}") for i, n in enumerate(c.nets, 1) if n != "NC"]
    pin_net = {p: n for n, pins in every.items() for p in pins}
    for p, q in links:
        assert pin_net[p] == pin_net[q], (p, q)
    for net, pins in every.items():
        if "/" in net or net in ("GND", "DOCK_ID"):
            continue  # ground is joined many times over; the dock's identity crosses the spring contact
        home = {p: p.rsplit(".", 2)[0] for p in pins}  # every pin of one net on one unit is joined there
        group = {h: {h} for h in home.values()}
        for p, q in links:
            if p in home and q in home:
                merged = group[home[p]] | group[home[q]]
                for h in merged:
                    group[h] = merged
        assert len({frozenset(g) for g in group.values()}) == 1, (net, group)


def test_mating_contacts_exist():
    pins = {p for v in NETS.values() for p in v}
    assert all(a in pins and b in pins for a, b in boards.MATES)


def test_ground_reaches_every_powered_unit():
    grounded = {p.split(".")[0] for p in NETS["GND"]}
    signals_only = {"fuse", "pack", "estop", "key", "tilt_motor", "fan", "lamps", "photodiode_a", "photodiode_b",
                    "cover"}
    assert set(boards.BOARDS) - grounded == signals_only


def test_two_pin_clamps_have_their_cathode_on_the_live_side():
    for b in boards.MADE:
        for c in b.components.values():
            if c.part.startswith(("tvs", "zener")):
                assert c.pins["1"] != "GND", (b.name, c.ref)


def test_no_part_sees_more_volts_than_it_can_stand():
    assert ratings.problems() == []
    assert min(r["stands"] / r["sees"] for r in ratings.table()) > 1.04


def test_every_clamp_is_counted_and_lets_a_full_battery_pass():
    fitted = {(b.name, c.ref) for b in boards.MADE for c in b.components.values() if c.part in ratings.CLAMPS}
    assert fitted == {line.clamp for line in ratings.LINES.values()}
    for name, line in ratings.LINES.items():
        clamp = ratings.CLAMPS[boards.BOARDS[line.clamp[0]].components[line.clamp[1]].part]
        assert name == "relay coil" or clamp.standoff > power.PACK_MAX
    assert ratings.LINES["battery"].amps == power.FUSES["F1"][2]


def test_every_net_joined_to_a_clamped_line_is_on_the_list():
    """A fuse, a shunt, a switch or a transistor passes the spike on."""
    ends = {"smd_fuse_5a": "12", "smd_fuse_3a": "12", "smd_fuse_1a": "12", "shunt_5m": "12", "shunt_20m": "12",
            "pfet_power": "15", "load_switch": ("IN", "OUT")}
    seen = 0
    for b in boards.MADE:
        for c in b.components.values():
            if c.part in ends:
                both = [c.pins[p] for p in ends[c.part]]
                assert all(ratings.peak(n) or n == "CHG_IN" for n in both), (b.name, c.ref, both)
                seen += 1
    assert seen == 11
    known = {n for b in boards.BOARDS.values() for c in b.components.values() for n in c.pins.values()}
    assert {n for line in ratings.LINES.values() for n in line.nets} <= known


def test_the_check_would_have_caught_the_first_choice(monkeypatch):
    """The first switch broke at 20 V, behind a clamp that let through 39 V when a fuse opened at 50 A."""
    monkeypatch.setitem(ratings.LIMITS, "load_switch", 20.0)
    assert any("U4" in x for x in ratings.problems())
    assert ratings.CLAMPS["tvs_batt"].volts(50.0) > 39 > 30 > ratings.LINES["battery"].volts


# --- the projector's supply -----------------------------------------------------------------------------------

def _through(start: str, blocked: set[str]) -> set[str]:
    """Nets reached from ``start`` through two-pin parts and switch contacts, except the blocked parts."""
    b = boards.BOARDS["interlock"].components
    joins = [(c.pins["1"], c.pins["2"]) for r, c in b.items()
             if len(c.pins) == 2 and r[0] == "R" and r not in blocked]
    paths = {"U4": ("IN", "OUT"), "K1": ("no1a", "no1b"), "K1b": ("no2a", "no2b")}
    joins += [(b[r[:2]].pins[a], b[r[:2]].pins[z]) for r, (a, z) in paths.items() if r not in blocked]
    seen, todo = {start}, [start]
    while todo:
        n = todo.pop()
        for a, z in joins:
            for p, q in ((a, z), (z, a)):
                if p == n and q not in seen and q != "GND":
                    seen.add(q)
                    todo.append(q)
    return seen


def test_the_distance_sensors_get_the_voltage_their_linear_regulator_does_not_have_to_burn():
    """Pololu's board 3417 makes 3.3 V with a linear regulator. From 5 V it would burn a third of the power (#106)."""
    feeds = {c.pins["VIN"] for b in boards.BOARDS.values() for c in b.components.values() if c.part == "tof"}
    assert feeds == {"3V3_TOF"}
    ring = boards.BOARDS["ring"].components
    assert all(ring[f"J{8 + k}"].pins["1"] == "3V3_TOF" for k in range(8))
    assert (ring["U4"].pins["VIN"], ring["U4"].pins["FB"]) == ("5V_SYS", "3V3_TOF")
    amps = 0.1  # Pololu's typical figure for one board; 0.15 at its peak
    assert 8 * amps * 3.3 == pytest.approx(power.LOADS_W[power.TOF], rel=0.1)
    assert (8 + 7) * amps < 0.8 * 2.0  # with the seven at the foot (#104), what the AP63203 gives


def test_the_laser_line_has_one_way_in_and_three_things_break_it():
    assert "LASER_V" in _through("VLAS_F", set())
    for part in ("U4", "K1", "K1b"):
        assert "LASER_V" not in _through("VLAS_F", {part}), part


def test_only_the_heads_own_supply_feeds_the_projector():
    on_l5v = NETS["L5V"]
    assert "head.U2.VOUT" in on_l5v and all(p.split(".")[0] in ("head", "projector") for p in on_l5v)
    makers = [p for n in ("L5V", "LASER_V") for p in NETS[n] if p.endswith(("VOUT", "no2b"))]
    assert sorted(makers) == ["head.U2.VOUT", "interlock.K1.no2b"]


def test_the_computer_touches_the_safety_board_by_two_signal_wires_only():
    both = {n for n, pins in NETS.items() if any(p.startswith("computer.") for p in pins)
            and any(p.startswith("interlock.") for p in pins)}
    assert both == {"GND", "LINK_RX", "LINK_TX"}


def test_no_single_fault_keeps_the_laser_on():
    table = logic.matrix()
    assert logic.signals(logic.READY)["laser_power"]
    ordinary = [d for d in logic.DEMANDS if "crashes" not in d]
    for fault, row in table.items():
        # The one exception: the controller learns that the key has left "arm" from the contact that has welded. The
        # key on "off", the stop button and the cover still work.
        still = [d for d in ordinary if row[d]]
        assert still == (["key turned to run"] if fault == "key pole 2 welded" else []), fault
    # A crashed controller is a fault in itself. Only together with a welded relay or a shorted coil does power
    # stay, and the test at every arming looks for exactly those.
    crashes = [d for d in logic.DEMANDS if "crashes" in d]
    double = {f for f, row in table.items() if any(row[d] for d in crashes)}
    assert double == {"both relay contacts welded", "relay coil transistor shorted"}
    assert double <= set(logic.FOUND_BY)
    assert not any(row["controller crashes, pins low"] for row in table.values())


def test_stop_button_and_key_work_with_a_crashed_controller_and_any_one_fault():
    for fault, crash in itertools.product(logic.FAULTS, ("crashed high", "crashed low")):
        for want in (logic.Wants(stop_pressed=True, controller=crash), logic.Wants(key="run", controller=crash),
                     logic.Wants(key="off", controller=crash)):
            assert not logic.signals(want, fault)["laser_power"], (fault, want)


def test_two_broken_parts_leave_only_the_control_that_is_broken_itself():
    """As long as the controller runs. Everything else, the pairs of dead switches too, ends with the main supply."""
    parts = [f for f in logic.FAULTS if f != "none"]
    left: dict[str, set] = {}
    for two, demands in logic.pairs().items():
        for d in demands:
            left.setdefault(d, set()).add(two)
    ordinary = {d: twos for d, twos in left.items() if "crashes" not in d}
    assert ordinary.keys() == {"key turned to run", "stop button pressed", "cover lifted"}
    assert all("key pole 2 welded" in two for two in ordinary["key turned to run"])
    assert ordinary["stop button pressed"] == {("stop contact 1 welded", "stop contact 2 welded")}
    a = "cover switch A stuck closed"
    assert ordinary["cover lifted"] == {("solid-state switch shorted", a), ("gate chip output stuck high", a),
                                        (a, "cover switch B stuck closed")}
    every = list(itertools.combinations(parts, 2))
    calm = [w for d, w in logic.DEMANDS.items() if "crashes" not in d]
    saved = [two for two in every if any(not logic.signals(w, *two)["main"] for w in calm)]
    assert ("solid-state switch shorted", "both relay contacts welded") in saved
    assert f"break {len(parts)} things in turn, and all {len(every)} pairs" in DOC
    assert f"In {len(saved)} of the pairs" in DOC


def test_no_control_is_lost_with_the_key_on_off():
    for two in itertools.combinations(logic.FAULTS, 2):
        for controller in ("on", "off", "crashed low", "crashed high"):
            want = logic.Wants(key="off", controller=controller)
            lit = logic.signals(want, *two)["laser_power"]
            assert not lit or (controller == "crashed high" and len(set(two) & CRASHED) == 2), (two, controller)


# With its pins stuck high, the controller also holds the main supply. Then two more broken parts are needed.
CRASHED = {"solid-state switch shorted", "gate chip output stuck high", "both relay contacts welded",
           "key pole 2 welded", "relay coil transistor shorted"}


def test_the_coils_current_never_goes_through_a_pin_that_decides():
    b = boards.BOARDS["interlock"].components
    assert set(b["D8"].pins.values()) == {"COIL_N", "COIL_P"}
    assert b["D8"].value.endswith("CA")  # both ways, or it is a short
    assert b["D13"].pins == {"A": "GND", "K": "ARM_5V"}
    assert ratings.coil_kick_ma() < 0.5 * ratings.PIN_MA
    assert ratings.peak("COIL_N") < ratings.LIMITS["nfet_small"]


def test_the_key_starts_the_supply_and_cannot_hold_it():
    b = boards.BOARDS["interlock"].components
    into = [c.ref for c in b.values() if "SYS_ON" in c.pins.values()]
    assert sorted(into) == ["C14", "D4", "Q3", "R5"]
    assert b["D4"].pins == {"A1": "KEY_P", "A2": "SYS_HOLD", "K": "SYS_ON"}
    assert set(b["C13"].pins.values()) == {"KEY_RUN", "KEY_P"}
    values = {"C13": power.START_F, "C14": power.HOLD_F, "R5": power.HOLD_OHM}
    assert [b[r].value for r in values] == ["10u 10V", "220n", "100k"]
    (least, most), (ride, _) = power.start_ms(), power.ride_ms()
    assert least > 250 and most < 2000 and ride > 10
    assert "between 0.3 and 2 seconds" in DOC and power.last_resort_ms() < 250


def test_the_shunt_sees_what_goes_in_as_well_as_what_goes_out():
    """Charger, master switch and nothing else sit on the far side of it."""
    b = boards.BOARDS["interlock"].components
    pack = {p.split(".")[0] for p in NETS["PACK_F"]}
    assert pack == {"fuse", "bms", "interlock"} and set(b["R2"].pins.values()) == {"VPACK", "VPACK_S"}
    charge = {p for p in NETS["VPACK_S"] if p.startswith("contact.")}
    assert charge == {"contact.U1.CATHODE", "contact.Q1.D", "contact.J1.1"}


def test_every_cut_wire_turns_the_laser_off():
    for fault in logic.FAULTS:
        if "cut" in fault or "lost" in fault:
            assert not logic.signals(logic.READY, fault)["laser_power"], fault


def test_every_dangerous_fault_has_a_way_to_be_found():
    assert set(logic.FOUND_BY) == {f for f, hit in logic.FAULTS.items() if hit and all(hit.values())}


# --- wiring mistakes -------------------------------------------------------------------------------------------

RIBBONS = {"S": boards.RIBBON_SAFE, "W": boards.RIBBON_WORK}


@pytest.mark.parametrize("cable,socket,turned", [c for c in itertools.product("SW", "SW", (False, True))])
def test_no_ribbon_mistake_feeds_the_projector(cable, socket, turned):
    joined = logic.crossed(RIBBONS[cable], RIBBONS[socket], turned)
    assert logic.feeds_projector(joined) in ("", "fuse")
    if (cable, turned) == (socket, False):
        assert all(nets == {name} for name, nets in joined.items())


def test_the_check_would_catch_a_bad_pin_order():
    bad = ["GND", "VMOT", "VMOT", "GND"] + ["NC"] * 16
    laser = ["NC", "LASER_V", "LASER_V", "NC"] + ["NC"] * 16
    assert logic.feeds_projector(logic.crossed(bad, laser, False)) == "LIVE"


def test_nothing_live_sits_beside_the_laser_line_on_any_plug():
    for b in boards.BOARDS.values():
        for c in b.components.values():
            if c.ref[0] == "J":
                pairs = logic.neighbours(list(c.pins.values()))
                assert not any("LASER_V" in p and set(p) & set(logic.FEEDS) for p in pairs), (b.name, c.ref)
                assert not any("L5V" in p and set(p) & set(logic.FEEDS) for p in pairs), (b.name, c.ref)


def test_laser_supply_has_a_cable_of_its_own():
    carriers = [c for c in harness.CABLES if any(n == "LASER_V" for n, _ in c.wires)]
    assert [c.id for c in carriers] == ["W09"]
    assert {n for n, _ in carriers[0].wires} == {"LASER_V", "GND"} and "own braided sleeve" in carriers[0].strain


def _across(same_side: bool) -> dict[int, int]:
    """Way at one socket -> way at the other, for two sockets of one kind that feel the ribbon's lower face.

    The first lies on a table with its mouth toward -y and way 1 at the left. The second faces it. If the ribbon has
    its contacts on opposite faces, the second socket has to hang upside down over the ribbon.
    """
    first = {k: 0.5 * (k - 10.5) for k in range(1, 21)}  # x of each way, seen from above
    second = {k: -x for k, x in first.items()}  # turned by half a turn on the table
    if not same_side:
        second = {k: -x for k, x in second.items()}  # and rolled over about the ribbon's length
    return {k: next(n for n, u in second.items() if u == x) for k, x in first.items()}


def test_the_ribbons_that_are_ordered_join_what_belongs_together():
    """Contacts on one side at both ends: way 1 meets way 20. Both ends once had their pins in one order."""
    assert _across(False) == {k: k for k in range(1, 21)}
    for ref, nets in (("J1", boards.RIBBON_SAFE), ("J20", boards.RIBBON_WORK)):
        head, ring = logic.socket("head", ref), logic.socket("ring", ref)
        assert len(nets) == 20 and head == nets != ring
        assert all(head[k - 1] == ring[n - 1] for k, n in _across(True).items())
    lines = {x.part_id: x for x in master.lines()}
    assert "contacts on one side" in lines["ribbon_20"].description and "type A" in lines["ribbon_20"].substitute
    assert all("same side at both ends" in harness.BY_ID[c].note for c in ("W20", "W48"))


# --- the cut list ---------------------------------------------------------------------------------------------

def test_every_wire_has_a_pin_at_both_ends_and_its_own_colour():
    for c in harness.CABLES:
        rows = harness.conductors(c)
        assert all(r["from_pin"] and r["to_pin"] for r in rows), c.id
        used = [r["colour"] for r in rows if r["net"] not in ("GND", "5V_SYS", "L5V", "ARM_5V", "DOCK_OUT")]
        assert len(set(used)) == len(used), c.id


@pytest.mark.parametrize("cables", [harness.CABLES, harness.CROWN_CABLES], ids=["turning head", "open crown"])
def test_no_two_cables_want_the_same_pin_of_a_plug(cables):
    taken: dict[tuple[str, str], str] = {}
    for c in cables:
        for r in harness.conductors(c):
            for end, pin in ((c.a, r["from_pin"]), (c.b, r["to_pin"])):
                if end.how in harness.PLUGS:
                    assert taken.setdefault((end.at, pin), c.id) == c.id, (end.at, pin, c.id)


def test_every_connector_on_a_made_board_is_used():
    ends = {e.at for c in (*harness.CABLES, harness.CROWN_BY_ID["W52"]) for e in (c.a, c.b)}
    for b in boards.MADE:
        for c in b.components.values():
            if c.ref[0] == "J":
                assert f"{b.name}.{c.ref}" in ends, (b.name, c.ref)


def test_plugs_take_the_wire_they_get():
    for c in harness.CABLES:
        for end in (c.a, c.b):
            for _, gauge in c.wires:
                if end.how == "gh":
                    assert 26 <= gauge <= 30, c.id
                if end.how in ("mf", "mf2"):
                    assert gauge in range(20, 31) and harness.WIRE[gauge][1] <= 1.85, c.id


def test_ready_made_cables_are_long_enough():
    for option in ("spine", ""):
        for c in harness.CABLES:
            if c.stock_mm:
                assert c.length(option) <= c.stock_mm, (c.id, option)
    assert all(c.stock_mm or c.wires for c in harness.CABLES)


def test_lengths_follow_the_cad():
    z, d = harness.heights(), dims("spine")
    assert harness.BY_ID["W09"].length() >= d["tube_top_z"] - (d["safety_z"] + d["safety_len"]) + 100
    assert z["key"] == d["key_z"] == 905 and harness.heights("")["key"] == 850
    assert harness.BY_ID["W07"].length("") > 2 * harness.BY_ID["W07"].length()


@pytest.mark.parametrize("option", ["spine", ""])
def test_the_bundle_goes_past_every_bay(option):
    """The notch in the sleds is 9 mm wide. Above the computer the shaft is open except for the switches."""
    d = dims(option)
    assert harness.bundle(200, option) < 6.5  # behind the cells: 6.8 mm deep
    low, high = d["loom_safe"]
    assert harness.bundle(d["compute_z"] + 2, option, "safety") <= low
    above = range(int(d["compute_z"]) + 120, 1330, 10)
    assert max(harness.bundle(z, option, "safety") for z in above) <= high
    assert max(harness.bundle(z, option, "work") for z in above) <= d["loom_work"]


def test_the_two_bundles_hold_every_cable_in_the_shaft_and_share_none():
    trunk = [c for c in harness.CABLES if c.group == "trunk"]
    assert {harness.loom(c) for c in trunk} == {"safety", "work"}
    assert all(harness.loom(c) == "safety" for c in trunk if "LASER_V" in dict(c.wires))
    assert all(not harness.loom(c) for c in harness.CABLES if c.group != "trunk")


def test_the_boards_are_the_size_the_cad_leaves_for_them():
    d, size = dims("spine"), {name: list(b.size_mm) for name, b in boards.BOARDS.items()}
    assert size["interlock"] == d["ilk_board"][:2]
    assert size["head"] == d["head_board"][1:]
    assert size["ring"] == d["ring_board"][1:]
    assert size["contact"][0] == d["contact_d"]
    text = (HERE / "pcb_spec.md").read_text(encoding="utf-8")
    for name in ("interlock", "head", "ring", "dock_control"):
        w, h = size[name]
        assert f"| {w:g} × {h:g} |" in text, name


def test_the_cut_list_has_one_row_for_each_conductor():
    with (HERE / "harness_cutlist.csv").open(newline="") as f:
        rows = list(csv.DictReader(f))
    assert tuple(rows[0]) == harness.COLUMNS
    assert len(rows) == sum(max(1, len(c.wires)) for c in harness.CABLES)
    assert all(r["strain_relief"] and int(r["length_mm"]) > 0 and r["part"] for r in rows)
    assert len({(r["cable"], r["wire"]) for r in rows}) == len(rows)


def test_spiral_is_long_enough_for_the_pan_travel():
    """A flat cable wound between a hub and a wall gives L/2pi x (1/r - 1/R) turns."""
    d = dims()
    hub, wall = 23.5, d["body_ir"] - 1.0
    turns = 570 / (2 * math.pi) * (1 / hub - 1 / wall)
    assert turns * 360 >= 400


# --- power ----------------------------------------------------------------------------------------------------

def test_loads_are_those_of_the_trade_study():
    assert set(power.RAIL) == set(LOADS_W)
    assert sum(power.loads("Gen 1, active sweep").values()) == pytest.approx(sum(LOADS_W.values()))
    assert 27 < power.battery_w("Gen 1, active sweep") < 29


def test_no_laser_power_in_any_state_but_two():
    lit = {s for s in power.STATES if power.rails(s)["L5V"]}
    assert lit == {"Bench rig", "Gen 1, active sweep", "Worst minute"}


@pytest.mark.parametrize("fuse,rail", power.BRANCH.items())
def test_branch_fuses_carry_the_load_and_protect_the_wire(fuse, rail):
    amps = power.FUSES[fuse][0]
    assert power.branch_a(rail) <= 0.75 * amps
    thinnest = {"F1": "W07", "F2": "W09", "F3": "W08"}.get(fuse)
    if thinnest:
        assert amps <= power.AMPACITY[max(g for _, g in harness.BY_ID[thinnest].wires)]


def test_main_fuse():
    amps, volts, breaks, _ = power.FUSES["main"]
    worst = power.battery_a("Worst minute", power.PACK_STOP)
    assert worst <= 0.5 * amps < power.AMPACITY[16] and volts > power.PACK_MAX
    assert 500 < power.short_circuit_a() < breaks


def test_supplies_are_not_overloaded():
    for rail, w in power.rails("Worst minute").items():
        _, limit, volts = power.SUPPLIES[rail]
        assert w / volts <= 0.85 * limit, rail


def test_wires_and_pins_are_not_overloaded():
    at = "Worst minute"
    drawn = {"VMOT": power.branch_a("VMOT"), "LASER_V": power.branch_a("L5V"), "VSYS_F": power.branch_a("5V_SYS"),
             "L5V": power.rails(at)["L5V"] / 5, "PACK_F": power.battery_a(at, power.PACK_STOP), "5V_SYS": 1.0,
             "VPACK_S": power.CHARGE_A}
    for c in harness.CABLES:
        for net in {n for n, _ in c.wires} & set(drawn):
            share = 1 if c.id in ("W25", "W41") else drawn[net]  # one motor driver peaks at 1 A
            share = 0.1 if net == "5V_SYS" and c.id in ("W24", *(f"W{k}" for k in range(32, 40))) else share
            share = power.rails(at)["5V_SYS"] / 5 if c.id == "W14" else share
            wires = [g for n, g in c.wires if n == net]
            assert share / len(wires) <= power.AMPACITY[max(wires)], (c.id, net)
            for end in (c.a, c.b):
                if end.how in power.PLUG_AMPS and board_made(end):
                    assert share / len(wires) <= power.PLUG_AMPS[end.how], (c.id, net)
    for nets in (boards.RIBBON_SAFE, boards.RIBBON_WORK):
        for net in ("LASER_V", "VMOT", "5V_SYS"):
            if net in nets:
                need = {"LASER_V": drawn["LASER_V"], "VMOT": 1.0, "5V_SYS": 0.1}[net]
                assert need / nets.count(net) <= power.RIBBON_AMPS, net


def board_made(end):
    return boards.BOARDS[end.at.split(".")[0]].made


def test_sending_battery_voltage_up_the_shaft_beats_sending_5_volts():
    d = power.laser_drop()
    assert d["share"] < 0.04
    assert d["drop_if_sent_at_5_v"] > 0.25 > 0.05 * 5 - 0.001  # past the usual 5% limit
    assert f"{d['drop_if_sent_at_5_v']:.2f} V" in DOC and f"{1000 * d['drop']:.0f} mV" in DOC


def test_time_to_dark():
    assert power.dark_ms("switch") < 5 < power.dark_ms("relay alone") < 30
    assert power.dark_ms("stop button") < power.dark_ms("switch")
    assert power.dark_ms("switch", module_farads=2200e-6) < 7
    for path in ("switch", "relay alone"):
        assert f"{power.dark_ms(path):.0f} ms" in DOC


# --- the document --------------------------------------------------------------------------------------------

def test_power_table_in_the_document():
    for row in power.table():
        cells = f"| {row['state']} | " + " | ".join(
            f"{row[k]:.1f}" for k in ("L5V", "5V_SYS", "VMOT", "5V_SAFE", "battery_w"))
        assert cells in DOC, cells


def test_document_names_every_cable_group_board_and_fuse():
    for b in boards.MADE:
        assert b.title.split(",")[0] in DOC, b.title
    for name, (amps, *_) in power.FUSES.items():
        assert f"{amps:g} A" in DOC, name
    assert f"{len(harness.CABLES)} cables" in DOC and f"{harness.mass():.0f} g" in DOC
    assert json.loads((HERE / "netlist.json").read_text())["nets"].keys() == NETS.keys()
    assert f"{len(NETS)} nets" in DOC


def test_pcb_spec_lists_the_boards_as_they_are():
    spec = (HERE / "pcb_spec.md").read_text(encoding="utf-8")
    for b in boards.MADE:
        size = f"⌀{b.size_mm[0]:g}" if b.name == "contact" else f"{b.size_mm[0]:g} × {b.size_mm[1]:g}"
        assert f"| {b.title.split(',')[0]} | {size} | {b.layers} |" in spec, b.name
    for pin, net in boards.BOARDS["interlock"].components["U1"].pins.items():
        if pin[0] in "AD" and pin[1:].isdigit():
            assert f"| {pin} |" in spec and net in spec, pin
