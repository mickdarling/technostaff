"""The circuit boards' files: the copper is the netlist, a maker can make it, and the check of that is not blind."""
import csv
import io
import itertools
import math
import re
import zipfile
from dataclasses import replace

import pytest

from cad import assembly as asm
from hardware.electrical import boards, power
from hardware.electrical.__main__ import bought
from hardware.pcb import __main__ as command
from hardware.pcb import gerber, lands, layout, strokes, verify
from hardware.pcb.bits import Bits, simplified
from hardware.pcb.layout import BOTTOM, GND, TOP, Hole, Layout, Place, Router, Track, Via

D = asm.dims("crown")


@pytest.fixture(scope="module")
def crown():
    return command.LAYOUTS["crown"]().load()


@pytest.fixture(scope="module")
def made(crown):
    return command.files(crown)


# --- a picture made of whole numbers ------------------------------------------------------------------------------

def test_shapes_have_the_right_size():
    b = Bits(10, 8, 0.05)
    assert Bits(10, 8, 0.05).rect(5, 4, 3, 2).area() == pytest.approx(6.0)
    assert Bits(10, 8, 0.05).disc(5, 4, 2).area() == pytest.approx(math.pi * 4, rel=0.01)
    assert Bits(10, 8, 0.05).line((2, 2), (6, 5), 0.5).area() == pytest.approx(5 * 1.0 + math.pi / 4, rel=0.01)
    assert Bits(10, 8, 0.05).polygon([(1, 1), (5, 1), (1, 4)]).area() == pytest.approx(6.0, rel=0.02)
    assert not b and b.flipped().area() == pytest.approx(80.0)


def test_growing_goes_round_corners_and_shrinking_undoes_it():
    square = Bits(10, 10, 0.05).rect(5, 5, 4, 4)
    grown = square.grown(1.0)
    assert grown.area() == pytest.approx(16 + 4 * 4 + math.pi, rel=0.01)
    assert grown.at(7.9, 5) and not grown.at(7.9, 7.9)
    assert abs(grown.shrunk(1.0).area() - square.area()) < 0.2
    thread = Bits(10, 10, 0.05).rect(5, 5, 4, 4) | Bits(10, 10, 0.05).rect(8, 5, 4, 0.1)
    assert (thread - thread.opened(0.2)).at(8.5, 5), "a thread is thinner than twice 0.2"


def test_pieces_touch_side_by_side_only():
    b = Bits(1, 1, 0.1)
    b.rows[2] = 0b0110
    b.rows[3] = 0b1000  # only a corner touches: that is no copper
    b.rows[4] = 0b1000
    assert sorted(round(p.area(), 3) for p in b.pieces()) == [0.02, 0.02]


@pytest.mark.parametrize("slack", [0.0, 0.02])
def test_an_outline_paints_the_same_picture_again(slack):
    b = Bits(12, 8, 0.025).rect(6, 4, 10, 6).disc(4, 4, 1.5, on=False).disc(4, 4, 0.7).rect(9, 4, 1, 3, on=False)
    again = Bits(12, 8, 0.025)
    outlines = b.outlines(slack)
    for dark, ring in outlines:
        again.polygon(ring, dark)
    assert [dark for dark, _ in outlines].count(False) == 2 and len(outlines) == 4
    assert ((again - b) | (b - again)).opened(0.03).area() == 0.0
    assert again.area() == pytest.approx(b.area(), rel=0.003)


def test_a_simplified_line_stays_near():
    ring = [(5 + 3 * math.cos(a / 50 * math.pi), 5 + 3 * math.sin(a / 50 * math.pi)) for a in range(100)]
    few = simplified(ring, 0.02)
    assert len(few) < 50
    for p, q in zip(few, few[1:]):
        middle = (p[0] + q[0]) / 2, (p[1] + q[1]) / 2
        assert abs(math.dist(middle, (5, 5)) - 3) < 0.03


# --- land patterns, against the numbers in the makers' drawings ---------------------------------------------------

def test_plugs_match_the_drawing_of_jst():
    """eGH.pdf, pages 2 and 3: pitch 1.25, pads 0.6 x 1.7, tabs 1.0 x 2.7, 1.35 beside the outer pads, 5.4 in all."""
    for ways, across in ((4, 8.25), (6, 10.75), (10, 15.75)):
        land = lands.gh(ways)
        pads, tabs = [p for p in land.pads if p.pin != lands.TAB], [p for p in land.pads if p.pin == lands.TAB]
        assert [p.pin for p in pads] == [str(k + 1) for k in range(ways)]
        assert all(q.x - p.x == pytest.approx(1.25) for p, q in zip(pads, pads[1:]))
        assert {(p.w, p.h) for p in pads} == {(0.6, 1.7)} and {(p.w, p.h) for p in tabs} == {(1.0, 2.7)}
        assert tabs[1].x - 0.5 - pads[-1].x == pytest.approx(1.35) == pads[0].x - tabs[0].x - 0.5
        assert pads[0].y + 0.85 - (tabs[0].y - 1.35) == pytest.approx(5.4)
        assert land.body[2] - land.body[0] == pytest.approx(across)
        assert land.tall == 4.35


def test_ribbon_socket_matches_the_drawing_of_hirose():
    """FH12 catalogue, pages 4 and 11: A 9.5, C 11.5 between the tabs, B 15.1 over them."""
    land = lands.fh12(20)
    pads, tabs = [p for p in land.pads if p.pin != lands.TAB], [p for p in land.pads if p.pin == lands.TAB]
    assert len(pads) == 20 and pads[-1].x - pads[0].x == pytest.approx(9.5)
    assert {(p.w, p.h, p.paste) for p in pads} == {(0.3, 1.3, (0.25, 1.3))}
    assert {(p.w, p.h) for p in tabs} == {(1.8, 2.2)}
    assert tabs[1].x - tabs[0].x - 1.8 == pytest.approx(11.5) and tabs[1].x - tabs[0].x + 1.8 == pytest.approx(15.1)
    assert pads[0].y - 0.65 - (tabs[0].y + 1.1) == pytest.approx(1.5)


def test_clamp_and_two_ended_parts():
    clamp = {p.pin: p for p in lands.sot23_6().pads}
    assert clamp["2"].x - clamp["1"].x == pytest.approx(0.95) and clamp["6"].y - clamp["1"].y == pytest.approx(2.3)
    assert clamp["6"].x == clamp["1"].x and clamp["4"].x == clamp["3"].x, "numbers run round the part"
    for case in lands.CHIPS:
        one, two = lands.chip(case).pads
        long = lands.CHIPS[case][3][0]
        gap = two.x - one.x - one.w
        assert gap < long < gap + 2 * one.w, f"{case}: the part has to reach both pads and leave solder beside it"
    plus, minus = lands.polymer_v().pads
    assert (minus.x - plus.x - plus.w, plus.w, plus.h) == pytest.approx((3.87, 2.37, 2.43))


def test_every_letter_can_be_drawn():
    words = "".join(f"{c.ref}{c.why}" for c in boards.CROWN.components.values() if c.ref[0] == "J")
    assert len(words) > 10
    for ch in "ABCDEFGHIJKLMNOPQRSTUVWXYZ0123456789":
        ways = strokes.letters(ch, 0.0, 0.0, 1.0, False)
        assert ways and all(len(w) > 1 for w in ways), ch


# --- the crown board ------------------------------------------------------------------------------------------------

def test_the_files_are_current(capsys):
    """After a change: python3 -m hardware.pcb --write, or --route crown if a part has moved."""
    assert command.main([]) == 0
    assert "the copper is the netlist" in capsys.readouterr().out


def test_every_pin_of_the_netlist_has_a_pad(crown):
    want = sorted(net for c in boards.CROWN.components.values() for net in c.pins.values())
    twice = [n for ref in ("D1", "D2") for p, n in boards.CROWN.components[ref].pins.items() if p.startswith("IO")]
    got = sorted(net for name, net, _ in verify.pads(crown) if not name.endswith(lands.TAB))
    assert got == sorted(want + twice)


def test_motor_current_has_wide_copper(crown):
    """From the ribbon to both plugs. The fuse of the branch is 3 A, both motors together take less."""
    wide = [t for t in crown.tracks if t.net == "VMOT" and t.side == TOP and t.width >= 1.5]
    assert verify.carries(1.5) > power.FUSES["F3"][0], "for 10 K more than the board's own warmth"
    for ref in ("J1.1", "J2.1", "C1.1"):
        x, y = next(at for name, _, at in verify.pads(crown) if name == ref)
        b = Bits(*crown.size, 0.05)
        for t in wide:
            for p, q in zip(t.way, t.way[1:]):
                b.line(p, q, t.width / 2)
        for name, net, (u, v) in verify.pads(crown):
            if name.startswith("J20") and net == "VMOT":
                assert next(p for p in b.pieces() if p.at(x, y)).at(u, v), (ref, name)


def test_the_cameras_pair_runs_side_by_side(crown):
    a, b = (verify.ways(crown, n) for n in ("CAM_DM", "CAM_DP"))
    assert abs(sum(a.values()) - sum(b.values())) < 2.0, "the board specification's limit"
    assert 10 < sum(a.values()) < 35


def test_the_cameras_pair_is_near_what_usb_asks_for(crown):
    """90 ohms within 15 percent, by formula. It has never been measured."""
    a, b = (next(t for t in crown.drawn if t.net == n) for n in ("CAM_DM", "CAM_DP"))
    apart = b.way[0][1] - a.way[0][1] - a.width
    assert (a.width, apart) == pytest.approx((0.3, 0.2))
    assert 0.85 * 90 < verify.pair_ohm(a.width, apart, layout.POUR_GAP) < 1.15 * 90
    # Without ground beside them and without thickness: two strips on a thick board, an answer from the textbooks.
    # K(1/3) / K(sqrt(8)/3) = 1.6174 / 2.5286
    strips = 376.73 / math.sqrt(2.7) * 1.6174 / 2.5286
    assert verify.pair_ohm(0.25, 0.25, 1e6, 4.4, 0.0) == pytest.approx(strips, rel=1e-3)
    assert verify.pair_ohm(0.25, 0.2, 0.25) > verify.pair_ohm(0.3, 0.2, 0.25) > verify.pair_ohm(0.3, 0.2, 0.15)


@pytest.mark.parametrize("net,clamp,plug", [("CAM_DM", "D1", "J3"), ("CAM_DP", "D1", "J3"), ("DECK_TX", "D2", "J4"),
                                            ("DECK_RX", "D2", "J4")])
def test_a_spark_meets_the_clamp_first(crown, made, net, clamp, plug):
    """Without the copper at the clamp's two pads the plug is cut off from the ribbon."""
    spots = [at for name, n, at in verify.pads(crown) if n == net and name.startswith(clamp)]
    assert len(spots) == 2
    holed = with_lines(made, "crown-F_Cu.gbr", lambda g: [g.rect(x, y, 0.7, 1.3) for x, y in spots], dark=False)
    copper = verify.Copper([verify.paint(verify.read_gerber(holed[f"crown-{s}_Cu.gbr"]), crown.size) for s in "FB"],
                           verify.read_drill(made["crown-PTH.drl"]))
    ends = [copper.root(copper.at(0, *at)) for name, n, at in verify.pads(crown)
            if n == net and name.split(".")[0] in ("J20", plug)]
    assert len(ends) == 2 and ends[0] != ends[1]


def test_it_fits_the_hub(crown):
    """Size and screws as in the CAD model, nothing higher than the wires allow, every plug at an edge."""
    assert list(crown.size) == list(D["oc_board"][:2])
    a, b = crown.holes
    assert (b.x - a.x, b.y - a.y) == (31.0, 19.0) and (a.x + b.x, a.y + b.y) == crown.size
    boxes = {ref: crown.body(ref) for ref in crown.places}
    w, h = crown.size
    for ref, at in crown.places.items():
        assert at.land.tall <= 4.6, ref
        left, low, right, high = boxes[ref]
        assert left >= 0 and low >= 0 and right <= w and high <= h, ref
        for other, box in boxes.items():
            if other > ref:
                assert not (left < box[2] and box[0] < right and low < box[3] and box[1] < high), (ref, other)
        for k in crown.holes:  # the head of an M2 screw is 4 mm across at most
            assert math.dist((k.x, k.y), (min(max(k.x, left), right), min(max(k.y, low), high))) > 2.0, ref
    assert w - boxes["J20"][2] < 1.0, "the ribbon comes in from the fin"
    assert boxes["J1"][1] < 1.0 and boxes["J2"][1] < 1.0 and h - boxes["J3"][3] < 1.0 and h - boxes["J4"][3] < 1.0


def test_tables_for_the_fitting_machine(crown, made):
    where = {r["Designator"]: r for r in csv.DictReader(io.StringIO(made["crown-positions.csv"]))}
    assert where.keys() == crown.places.keys()
    for ref, row in where.items():
        x, y = float(row["Mid X"][:-2]), float(row["Mid Y"][:-2])
        left, low, right, high = crown.body(ref)
        assert left < x < right and low < y < high, ref
    what = list(csv.DictReader(io.StringIO(made["crown-parts.csv"])))
    assert sorted(ref for r in what for ref in r["Designator"].split(",")) == sorted(crown.places)
    row = {ref: r for r in what for ref in r["Designator"].split(",")}
    assert row["D1"]["LCSC Part #"] == bought()["esd_usb"]["vendor_sku"]
    assert row["C1"]["Comment"] == "47u 35V, KEMET T521V476M035ATE100", "a tall can stands in the wires' way"


def test_the_archive_holds_what_a_maker_asks_for(tmp_path, capsys):
    target = tmp_path / "crown.zip"
    assert command.main(["--zip", "crown", str(target)]) == 0
    names = zipfile.ZipFile(target).namelist()
    assert len(names) == 9 and {n.split("-")[1] for n in names} == {
        "F_Cu.gbr", "B_Cu.gbr", "F_Mask.gbr", "B_Mask.gbr", "F_Paste.gbr", "F_Silk.gbr", "Edge.gbr", "PTH.drl",
        "NPTH.drl"}
    assert "crown-positions.csv" in capsys.readouterr().out


def test_the_plugs_are_named_on_the_board(crown):
    texts, dots, lost = gerber.legend(crown)
    words = " ".join(t[0] for t in texts)
    assert not lost and len(dots) == len(crown.places), "a dot at every pin 1"
    for name in ("RIBBON W", "PAN", "TILT", "CAMERA", "SENSOR", "CROWN V1"):
        assert name in words


# --- the check is not blind: spoil the files, one thing at a time ---------------------------------------------------

def with_lines(files, name, draw, dark=True):
    """One file with more things drawn at its end."""
    g = gerber.Gerber("")
    draw(g)
    old = files[name]
    tools = {int(n) for n in re.findall(r"%ADD(\d+)", old)}
    more = "\n".join(g.body)
    heads = []
    for shape, n in g.tools.items():
        fresh = max(tools) + 1
        tools.add(fresh)
        heads.append(f"%ADD{fresh}{shape}*%")
        more = re.sub(rf"^D{n}\*$", f"D{fresh}*", more, flags=re.M)
    more = "\n".join([*heads, "%LPD*%" if dark else "%LPC*%", more, "M02*"]) + "\n"
    return {**files, name: old.replace("M02*\n", more)}


def without(files, name, pattern):
    text, n = re.subn(pattern, "", files[name], count=1, flags=re.M)
    assert n == 1, pattern
    return {**files, name: text}


def way(crown, net, side=TOP):
    return max((t for t in crown.tracks if t.net == net and t.side == side),
               key=lambda t: math.dist(t.way[0], t.way[1]))


def via(crown, net):
    return next(v for v in crown.vias if v.net == net)


def middle(p, q):
    return (p[0] + q[0]) / 2, (p[1] + q[1]) / 2


def cut_track(crown, files):
    x, y = middle(*way(crown, "CAM_DM").way[:2])
    return with_lines(files, "crown-F_Cu.gbr", lambda g: g.rect(x, y, 0.4, 0.28), dark=False)


def bridge(crown, files):
    a, b = way(crown, "CAM_DM"), way(crown, "CAM_DP")
    p, q = middle(*a.way[:2]), middle(*b.way[:2])
    return with_lines(files, "crown-F_Cu.gbr", lambda g: g.line([p, (p[0], q[1])], 0.2))


def too_close(crown, files):
    return with_lines(files, "crown-F_Cu.gbr", lambda g: g.line(way(crown, "CAM_DM").way[:2], 0.6))


def no_hole(crown, files):
    v = via(crown, "PAN_TX")
    return without(files, "crown-PTH.drl", rf"^X{v.x:.3f}Y{v.y:.3f}\n")


def moved_holes(crown, files):
    """The drill file shifted by a quarter of a millimetre: rings break."""
    text = re.sub(r"^X([\d.]+)Y", lambda m: f"X{float(m[1]) + 0.25:.3f}Y", files["crown-PTH.drl"], flags=re.M)
    return {**files, "crown-PTH.drl": text}


def upside_down(crown, files):
    return {**files, "crown-F_Cu.gbr": files["crown-B_Cu.gbr"], "crown-B_Cu.gbr": files["crown-F_Cu.gbr"]}


def thin_track(crown, files):
    text, n = re.subn(r"^(%ADD\d+C),0\.25\d*\*%$", r"\1,0.100000*%", files["crown-F_Cu.gbr"], flags=re.M)
    assert n == 1
    return {**files, "crown-F_Cu.gbr": text}


def over_the_edge(crown, files):
    return with_lines(files, "crown-B_Cu.gbr", lambda g: g.line([(5, 25.5), (9, 25.5)], 0.8))


def loose_copper(crown, files):
    k = crown.holes[0]
    return with_lines(files, "crown-B_Cu.gbr", lambda g: g.line([(k.x - 1.6, k.y), (k.x - 1.6, k.y + 0.1)], 0.3))


def closed_mask(crown, files):
    name = "crown-F_Mask.gbr"
    return {**files, name: re.sub(r"^X\d+Y\d+D03\*\n(?=M02)", "", files[name], flags=re.M)}


def paste_beside_a_pad(crown, files):
    return with_lines(files, "crown-F_Paste.gbr", lambda g: g.rect(7.0, 16.0, 1.0, 1.0))


def print_on_a_pad(crown, files):
    x, y = next(at for name, _, at in verify.pads(crown) if name == "C2.1")
    return with_lines(files, "crown-F_Silk.gbr", lambda g: g.line([(x, y), (x + 0.5, y)], 0.15))


def another_outline(crown, files):
    return {**files, "crown-Edge.gbr": files["crown-Edge.gbr"].replace("X38000000", "X39000000")}


def two_holes_in_one(crown, files):
    v = via(crown, GND)
    line = f"X{v.x:.3f}Y{v.y:.3f}\n"
    return {**files, "crown-PTH.drl": files["crown-PTH.drl"].replace(line, line + f"X{v.x + 0.3:.3f}Y{v.y:.3f}\n")}


@pytest.mark.parametrize("spoil,says", [
    (cut_track, "is cut off from the rest of CAM_DM"), (bridge, "joins CAM_D"), (too_close, "between two nets"),
    (no_hole, "is cut off from the rest of PAN_TX"), (moved_holes, "too thin a ring"), (upside_down, "joins"),
    (thin_track, "copper thinner than"), (over_the_edge, "to the board's edge"), (loose_copper, "belong to no pin"),
    (closed_mask, "openings in the solder mask"), (paste_beside_a_pad, "solder paste beside a pad"),
    (print_on_a_pad, "printing on a pad"), (another_outline, "outline is not the board's"),
    (two_holes_in_one, "two holes touch")], ids=lambda v: getattr(v, "__name__", None))
def test_a_spoiled_board_is_noticed(crown, made, spoil, says):
    spoiled = spoil(crown, made)
    assert spoiled != made
    assert any(says in fault for fault in verify.faults(crown, spoiled)), verify.faults(crown, spoiled)


def test_a_changed_netlist_is_noticed(crown, made):
    """Two wires swapped at a plug: the files no longer fit, and nobody has to remember to look."""
    j1 = crown.board.components["J1"]
    pins = {**j1.pins, "3": j1.pins["4"], "4": j1.pins["3"]}
    other = replace(crown.board, components={**crown.board.components, "J1": replace(j1, pins=pins)})
    assert any("PAN_" in fault for fault in verify.faults(replace(crown, board=other), made))


@pytest.mark.parametrize("text", ["", "%FSLAX24Y24*%\n%MOIN*%\nM02*", "%FSLAX46Y46*%\n%MOMM*%\nG02*\nM02*",
                                  "%FSLAX46Y46*%\n%MOMM*%\n%AMTHERMAL*%\nM02*",
                                  "%FSLAX46Y46*%\n%MOMM*%\n%ADD10O,1X2*%\nM02*"])
def test_the_reader_stops_at_what_it_does_not_know(text):
    with pytest.raises((ValueError, AssertionError)):
        verify.read_gerber(text)


# --- the router, on a board of its own ----------------------------------------------------------------------------

def toy(pins, size=(20.0, 12.0), drawn=(), places=None):
    b = boards.Board("toy", "A board for a test", size, 2, "nowhere")
    for ref, nets in pins.items():
        b.plug(ref, "gh_hdr_4", ref, nets)
    return Layout(b, places or {"J1": Place(lands.gh(4), 5.0, 6.0), "J2": Place(lands.gh(4), 14.0, 6.0)}, drawn=drawn)


def test_what_cannot_pass_on_top_goes_below():
    wall = Track("WALL", TOP, 0.5, ((9.5, 0.6), (9.5, 11.4)))
    lay = toy({"J1": "A B C GND", "J2": "C B A WALL"}, drawn=(wall,))
    Router(lay).run()
    for net in "ABC":
        assert any(t.net == net and t.side == BOTTOM for t in lay.tracks), net
        assert sum(v.net == net for v in lay.vias) >= 2, net
    for s in (TOP, BOTTOM):
        for a, b in itertools.combinations(("A", "B", "C", "WALL"), 2):
            one, two = (layout._taken(lay, [t for t in (*lay.tracks, *lay.vias, *lay.pins()) if t.net == n], s, grow)
                        for n, grow in ((a, layout.GAP - 0.05), (b, 0.0)))
            assert not one & two, (s, a, b)


def test_a_wall_is_said_and_not_crossed():
    wall = tuple(Track("WALL", s, 0.5, ((9.5, 0.4), (9.5, 11.6))) for s in (TOP, BOTTOM))
    with pytest.raises(RuntimeError, match="no way for A"):
        Router(toy({"J1": "A B C GND", "J2": "A WALL NC GND"}, drawn=wall)).run()


def test_ground_that_hangs_alone_is_tied_down(tmp_path, monkeypatch):
    """The plugs' ground pads, tabs and copper on both sides end up as one piece."""
    lay = toy({"J1": "A B C GND", "J2": "C B A GND"})
    lay.holes = (Hole(1.8, 10.2, 2.2, 3.0),)
    monkeypatch.setattr(layout, "HERE", tmp_path)
    layout.make(lay)
    assert layout._alone(lay) is None
    again = toy({"J1": "A B C GND", "J2": "C B A GND"}).load()
    assert again.routed == lay.routed and again.found == lay.found and all(isinstance(v, Via) for v in again.found)
    sides = [verify.paint(verify.read_gerber(gerber._copper(lay, s, "Copper,L1,Top")), lay.size) for s in (TOP, BOTTOM)]
    assert verify._nets(lay, verify.Copper(sides, verify.read_drill(gerber._drill(lay, True)))) == []
