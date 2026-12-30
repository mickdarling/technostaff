"""mindscope/: orders, requests, drawings and the page. Over HTTP, never with a browser."""
import http.client
import json
import re
import shutil
import subprocess
import threading
import time
import xml.etree.ElementTree as ET
from html.parser import HTMLParser
from pathlib import Path

import pytest

from mindscope import api, draw
from mindscope.__main__ import main as inspect
from mindscope.console import Console, Refused
from mindscope.server import Server, simulated_console
from runtime.bench import PROTOCOL

ROOT = Path(__file__).resolve().parents[1]
PAGE = (api.STATIC / "index.html").read_text()
SCRIPT = (api.STATIC / "app.js").read_text()
WRITE = {"host": "localhost:1", "x-mindscope": "1", "content-type": "application/json"}


@pytest.fixture
def console(tmp_path):
    """Steps only when it is told to."""
    return simulated_console(store=tmp_path, pace=0)


@pytest.fixture(scope="module")
def lit(tmp_path_factory):
    c = simulated_console(store=tmp_path_factory.mktemp("store"), pace=0)
    arm(c)
    return c


def arm(c):
    c.simulate(key="run")
    c.turn(0.8)
    c.simulate(key="arm")
    c.turn(2.0)
    assert c.run.lit, c.run.why_dark()


def ask(c, method, path, body=None, **headers):
    a = api.handle(c, method, path if path.startswith("/api") or method == "RAW" else "/api/v1" + path, WRITE | headers,
                   b"" if body is None else json.dumps(body).encode())
    return a.status, json.loads(a.body) if a.kind == "application/json" else a.body.decode()


# --- orders -------------------------------------------------------------------------------------------------

def test_status_says_everything(lit):
    code, d = ask(lit, "GET", "/status")
    assert code == 200
    assert d["laser"]["lit"] and d["interlock"]["state"] == "lit" and d["simulated"]
    assert d["tiles"]["cols"] * d["tiles"]["rows"] == len(d["tiles"]["cells"]) == len(d["lands"])
    assert {"computer", "spine", "battery"} <= set(d["temperatures"])
    assert len(d["people"]) == 2 and len(d["eye_safety"]["cones"]) == 2


def test_dark_and_light_again(console):
    arm(console)
    assert ask(console, "POST", "/dark", {"dark": True}) == (200, {"dark": True})
    console.turn(0.3)
    assert not console.simulator.board.light and console.shot["laser"]["why_dark"] == "asked to be dark"
    ask(console, "POST", "/dark", {"dark": False})
    console.turn(1.5)
    assert console.simulator.board.light


def test_nothing_in_the_interface_can_arm_or_clear_a_fault(console):
    """On a real staff the simulator's routes are gone. What is left cannot make light."""
    arm(console)
    console.simulate(break_part="photodiode A dead")
    console.turn(0.5)
    console.simulate(mend=True)
    hands, console.simulator = console.simulator, None
    fault = console.shot["interlock"]["fault"]
    assert fault != "NONE"
    for r in api.ROUTES:
        if r.method == "GET":
            continue
        body = {k: {bool: False, float: 1.0, int: 0, str: (f.choices or ("x",))[0]}.get(f.kind, True)
                for k, f in r.body.items()}
        ask(console, r.method, re.sub(r"\{\w+\}", "x", r.path), body)
        console.turn(0.05)
    console.turn(1.5)
    assert console.shot["interlock"]["fault"] == fault and not hands.board.light


def test_real_staff_has_no_simulator_routes(console):
    console.simulator = None
    assert ask(console, "POST", "/simulator", {"key": "arm"})[0] == 404
    assert ask(console, "GET", "/simulator/faults")[0] == 404
    assert not any("sim" in str(v) for v in [console._simulated()] if v)


def test_mode_rule_aim_follow(console):
    arm(console)
    assert ask(console, "POST", "/mode", {"mode": "camera"})[0] == 200
    assert ask(console, "POST", "/rule", {"rule": "lock"})[0] == 200
    code, d = ask(console, "POST", "/aim", {"x": 1.0, "y": 2.8, "z": 1.5})
    assert code == 200 and 60 < d["azimuth_deg"] < 80
    assert ask(console, "POST", "/aim", {"x": 0.0, "y": 0.01, "z": 9.0})[0] == 400  # straight up
    assert ask(console, "POST", "/follow", {"person": 0})[0] == 200
    assert ask(console, "POST", "/follow", {"person": 7})[0] == 404
    assert ask(console, "POST", "/follow", {"person": None})[0] == 200
    console.turn(0.4)
    assert console.shot["picture"]["mode"] == "camera" and console.shot["picture"]["rule"] == "lock"


def test_windows_and_doors(console):
    door = {"use": "never", "on": "west", "left": 0.5, "bottom": 0.0, "width": 0.9, "height": 2.0}
    code, room = ask(console, "PUT", "/room/surfaces/door", door)
    assert code == 200 and len(room["surfaces"]) == 5
    made = next(s for s in room["surfaces"] if s["name"] == "door")
    west = next(s for s in room["surfaces"] if s["name"] == "west")
    assert made["corner"] == [w + 0.5 * r for w, r in zip(west["corner"], west["right"])]
    assert ask(console, "PUT", "/room/surfaces/door", {"use": "plain"})[0] == 200
    assert ask(console, "PUT", "/room/surfaces/door", door | {"width": 9.0})[0] == 400
    assert ask(console, "PUT", "/room/surfaces/door", door | {"width": 0.0})[0] == 400
    assert ask(console, "PUT", "/room/surfaces/door", {"use": "never", "on": "west"})[0] == 400
    assert ask(console, "PUT", "/room/surfaces/x", {"use": "plain"})[0] == 404
    assert ask(console, "PUT", "/room/surfaces/x", door | {"on": "nowhere"})[0] == 404
    assert ask(console, "PUT", "/room/surfaces/%3Cb%3E", door)[0] == 400
    assert ask(console, "DELETE", "/room/surfaces/door")[0] == 200
    assert ask(console, "DELETE", "/room/surfaces/door")[0] == 404


def test_window_on_a_plain_wall_shows_the_picture_only_there(console):
    ask(console, "PUT", "/room/surfaces/north", {"use": "plain"})
    ask(console, "PUT", "/room/surfaces/window",
        {"use": "picture", "on": "north", "left": 1.4, "bottom": 0.9, "width": 1.0, "height": 1.0})
    ask(console, "POST", "/aim", {"x": -0.5, "y": 2.8, "z": 1.4})
    console.simulator.people = console.simulator.people[:1]  # only the reader, out of the beam
    arm(console)
    on = {(x[0] if x else None, c) for x, c in zip(console.shot["lands"], console.shot["tiles"]["cells"])}
    assert ("window", "0") in on and ("north", ".") in on and ("north", "0") not in on


def test_scenes(console, tmp_path):
    ask(console, "PUT", "/room/surfaces/north", {"use": "plain"})
    assert ask(console, "PUT", "/scenes/evening")[1] == ["evening"]
    ask(console, "PUT", "/room/surfaces/north", {"use": "picture"})
    ask(console, "POST", "/mode", {"mode": "camera"})
    assert ask(console, "POST", "/scenes/evening/use")[0] == 200
    console.turn(0.3)
    assert console.shot["picture"]["mode"] == "personal"
    assert console.shot["room"]["surfaces"][0]["use"] == "plain" or any(
        s["name"] == "north" and s["use"] == "plain" for s in console.shot["room"]["surfaces"])
    (tmp_path / "scenes" / "evening.json").write_text('{"version": 1}')
    assert ask(console, "POST", "/scenes/evening/use")[0] == 409
    assert ask(console, "DELETE", "/scenes/evening") == (200, [])
    assert ask(console, "POST", "/scenes/evening/use")[0] == 404
    for bad in ("..%2Fprofile", ".hidden", "a.b", "a" * 41):
        assert ask(console, "PUT", f"/scenes/{bad}")[0] in (400, 404)
    assert [p.name for p in tmp_path.rglob("*.json")] == []


def test_calibration_from_the_console(console, tmp_path):
    assert ask(console, "POST", "/calibration", {"full": False})[0] == 409  # no light yet
    arm(console)
    console.simulator.people = []
    assert ask(console, "POST", "/calibration", {"full": False})[0] == 200
    assert ask(console, "POST", "/mode", {"mode": "camera"})[0] == 409
    console.turn(0)
    _, d = ask(console, "GET", "/calibration")
    assert d["state"] == "done", d["text"]
    assert d["result"]["after_mrad"] < 1.5 and d["result"]["walls"] == 4
    assert (tmp_path / "profile.json").exists() and d["profile"]["simulated"]
    assert ask(console, "DELETE", "/calibration")[0] == 409


def test_bench_books(console):
    good = {"step": "R1", "value": True, "operator": "Test Person"}
    assert ask(console, "POST", "/bench/real/records", good)[1] == {"step": "R1", "passed": True, "next": "R2"}
    bad = good | {"step": "R4-100", "value": 9.0}
    assert ask(console, "POST", "/bench/practice/records", bad)[1]["passed"] is False
    assert ask(console, "POST", "/bench/real/records", good | {"step": "E5", "value": 5.0})[0] == 409
    assert ask(console, "POST", "/bench/real/records", good | {"step": "X"})[0] == 404
    assert ask(console, "POST", "/bench/real/records", good | {"value": "maybe"})[0] == 400
    assert ask(console, "POST", "/bench/other/records", good)[0] == 404
    _, real = ask(console, "GET", "/bench?book=real")
    _, practice = ask(console, "GET", "/bench?book=practice")
    assert len(real["steps"]) == len(PROTOCOL)
    assert real["steps"][0]["result"]["passed"] and practice["simulated"] and not real["simulated"]
    _, sealed = ask(console, "GET", "/bench/real/artifact")
    assert sealed["seal"] and sealed["records"][0]["operator"] == "Test Person"
    assert "FAIL: 9.0" in ask(console, "GET", "/bench/practice/page")[1]


def test_simulated_hands(console):
    arm(console)
    code, d = ask(console, "POST", "/simulator", {"break_part": "photodiode A dead", "visitor": True})
    assert code == 200 and d["broken"] == ["photodiode A dead"] and d["visitor"]
    console.turn(0.3)
    assert not console.simulator.board.light
    assert ask(console, "POST", "/simulator", {"break_part": "nonsense"})[0] == 404
    assert ask(console, "POST", "/simulator", {"key": "sideways"})[0] == 400
    _, d = ask(console, "POST", "/simulator", {"mend": True, "visitor": False, "charge": 0.1, "docked": True})
    assert d["broken"] == [] and not d["visitor"] and d["docked"]


# --- requests that are refused ------------------------------------------------------------------------------

@pytest.mark.parametrize("path, body, code", [
    ("/dark", {}, 400), ("/dark", {"dark": 1}, 400), ("/dark", {"dark": True, "more": 1}, 400), ("/dark", [True], 400),
    ("/aim", {"x": "1", "y": 2, "z": 1}, 400), ("/aim", {"x": True, "y": 2, "z": 1}, 400),
    ("/aim", {"x": 99, "y": 2, "z": 1}, 400), ("/mode", {"mode": "party"}, 400), ("/follow", {"person": 0.5}, 400),
    ("/nothing", {}, 404), ("/status", {}, 405)])
def test_wrong_orders(console, path, body, code):
    got, d = ask(console, "POST", path, body)
    assert got == code and d["error"]


def test_only_the_own_page_may_give_orders(console):
    order = {"dark": True}
    assert ask(console, "POST", "/dark", order, **{"x-mindscope": ""})[0] == 403
    assert ask(console, "POST", "/dark", order, origin="http://evil.example")[0] == 403
    assert ask(console, "POST", "/dark", order, host="evil.example")[0] == 421  # a name that points to 127.0.0.1
    assert ask(console, "GET", "/status", host="evil.example")[0] == 421
    assert ask(console, "POST", "/dark", order, **{"content-type": "text/plain"})[0] == 415
    assert not console.run.user_dark
    assert ask(console, "POST", "/dark", order, origin="http://localhost:1")[0] == 200
    raw = api.handle(console, "POST", "/api/v1/dark", WRITE, b'{"dark": NaN}')
    assert raw.status == 400
    assert api.handle(console, "POST", "/api/v1/dark", WRITE, b"[" * 60000).status == 400


def test_only_three_files_are_served(console):
    for path in ("/", "/app.js", "/style.css"):
        a = api.handle(console, "GET", path, WRITE)
        assert a.status == 200 and "script-src 'self'" in a.headers["Content-Security-Policy"]
    for path in ("/index.html", "/../api.py", "/static/app.js", "/%2e%2e/api.py", "//etc/passwd"):
        assert api.handle(console, "GET", path, WRITE).status == 404


# --- drawings -----------------------------------------------------------------------------------------------

@pytest.mark.parametrize("name", ["room", "raster", "temperatures", "charge", "sway"])
def test_drawings_are_sound(lit, name):
    code, svg = ask(lit, "GET", f"/pictures/{name}")
    assert code == 200
    root = ET.fromstring(svg)
    assert root.get("aria-label")
    x, y, w, h = map(float, root.get("viewBox").split())
    for e in root.iter():
        if e.tag.endswith("}text"):
            assert x <= float(e.get("x")) <= x + w and y <= float(e.get("y")) <= y + h, e.text
        assert "style" not in e.attrib  # the page's own rules forbid it
    used = {c for e in root.iter() for c in e.get("class", "").split()}
    known = set(re.findall(r"\.([\w-]+)\s*\{", (api.STATIC / "style.css").read_text()))
    assert used <= known and used <= set(re.findall(r"\.([\w-]+)\{", draw.RULES))


def test_drawings_without_data(console):
    for name in ("room", "raster", "temperatures", "charge", "sway"):
        ET.fromstring(ask(console, "GET", f"/pictures/{name}")[1])
    console.run.set_room(type(console.run.room)())
    console.turn(0.3)
    ET.fromstring(draw.room_map(console.shot))


def test_names_cannot_smuggle_markup(lit):
    shot = json.loads(json.dumps(lit.shot))
    shot["room"]["surfaces"][0]["name"] = '<script>alert("x")</script>'
    svg = draw.room_map(shot)
    assert "<script" not in svg and "&lt;script&gt;" in svg


def test_people_keep_their_colours():
    assert [draw.viewer_slot(f"person {n}") for n in range(5)] == [1, 2, 3, 0, 0]


def test_labels_at_line_ends_do_not_overlap():
    svg = draw.lines("x", "y", [0, 1], {n: [20.0, 20.0 + k / 100] for k, n in enumerate(draw.SERIES)})
    root = ET.fromstring(svg)
    marks = sorted(float(e.get("cy")) for e in root.iter() if e.tag.endswith("circle"))
    assert len(marks) == len(draw.SERIES) and all(b - a >= 14.9 for a, b in zip(marks, marks[1:]))


# --- the page -----------------------------------------------------------------------------------------------

class Tree(HTMLParser):
    """The page as nested [tag, attributes, children] lists."""

    EMPTY = {"meta", "link", "input"}

    def __init__(self, text):
        super().__init__()
        self.root = ["root", {}, []]
        self.open = [self.root]
        self.feed(text)

    def handle_starttag(self, tag, attrs):
        node = [tag, {k: v or "" for k, v in attrs}, []]
        self.open[-1][2].append(node)
        if tag not in self.EMPTY:
            self.open.append(node)

    def handle_endtag(self, tag):
        assert self.open[-1][0] == tag, f"</{tag}> closes <{self.open[-1][0]}>"
        self.open.pop()

    def handle_data(self, data):
        if data.strip():
            self.open[-1][2].append(data)


def test_page_is_well_formed_and_keeps_its_own_rules():
    tree = Tree(PAGE)
    assert len(tree.open) == 1
    ids = re.findall(r'\bid="([\w-]+)"', PAGE)
    assert len(ids) == len(set(ids))
    assert not re.search(r"\son\w+=|\sstyle=|<style|<script>", PAGE)  # the content rules would block them
    assert "http" not in PAGE + SCRIPT.replace("http.client", "")  # nothing from other places


def test_script_uses_only_what_exists():
    ids = set(re.findall(r'\bid="([\w-]+)"', PAGE))
    assert set(re.findall(r'(?:\$|put)\("([\w-]+)"', SCRIPT)) <= ids
    called = re.findall(r'(?:ask|order)\("(\w+)", [`"](/[^`"?]*)', SCRIPT)
    assert len(called) > 15
    for method, path in called:
        path = "/api/v1" + re.sub(r"\$\{[^}]+\}", "x", path)
        fits = [r for r in api.ROUTES if r.method == method and r.pattern.fullmatch(path)]
        assert fits or path.endswith("/x"), (method, path)


def test_the_manual_lists_every_request():
    manual = (ROOT / "docs/MINDSCOPE.md").read_text()
    assert api.table() in manual, "write mindscope.api.table() into docs/MINDSCOPE.md"


def test_script_parses():
    node = shutil.which("node")
    if not node:
        pytest.skip("node is not installed")
    subprocess.run([node, "--check", str(api.STATIC / "app.js")], check=True)


# --- over the network ---------------------------------------------------------------------------------------

@pytest.fixture
def server(tmp_path):
    c = simulated_console(store=tmp_path)
    s = Server(c)
    c.start()
    threading.Thread(target=s.serve_forever, args=(0.05,), daemon=True).start()
    yield s
    s.shutdown()
    s.server_close()
    c.stop()


def call(server, method, path, body=None, headers=None):
    link = http.client.HTTPConnection("127.0.0.1", server.server_address[1], timeout=20)
    link.request(method, path, body, headers or {})
    r = link.getresponse()
    data = r.read()
    link.close()
    return r, data


def test_over_http(server):
    assert server.server_address[0] == "127.0.0.1"
    r, data = call(server, "GET", "/")
    assert r.status == 200 and b"<title>Mindscope" in data and r.getheader("X-Frame-Options") == "DENY"
    r, data = call(server, "GET", "/api/v1")
    assert {e["path"] for e in json.loads(data)} == {x.path for x in api.ROUTES}
    write = {"X-Mindscope": "1", "Content-Type": "application/json"}
    r, data = call(server, "POST", "/api/v1/dark", '{"dark": true}', write)
    assert r.status == 200 and server.console.run.user_dark
    r, _ = call(server, "POST", "/api/v1/dark", '{"dark": false}', {"Content-Type": "application/json"})
    assert r.status == 403 and server.console.run.user_dark
    assert call(server, "POST", "/api/v1/dark", "x" * 70000, write)[0].status == 413
    assert call(server, "GET", "/api/v1/nothing")[0].status == 404


def test_an_order_shows_in_the_next_thing_read(tmp_path):
    c = simulated_console(store=tmp_path)
    c.start()
    try:
        for n in range(30):
            c.do(lambda n=n: c.run.command(f"order {n}"))
            assert c.shot["events"][-1]["text"] == f"order {n}"
        with pytest.raises(ZeroDivisionError):
            c.do(lambda: 1 // 0)
    finally:
        c.stop()


def test_inspector(server, capsys):
    url = ["--url", server.url]
    server.console.do(lambda: server.console.simulate(key="run"))
    for words, expected in ((["status"], "SIMULATED"), (["room"], "north"), (["bench"], "R4-100"), (["dark"], "dark"),
                            (["light"], "allowed"), (["events"], "command"), (["get", "/faults"], "NOT_DARK")):
        assert inspect([*url, *words]) == 0
        assert expected in capsys.readouterr().out
    assert inspect([*url, "get", "/nothing"]) == 1
    assert "refused: nothing here" in capsys.readouterr().err
    assert inspect(["--url", "http://127.0.0.1:9", "status"]) == 1
    assert "no console at" in capsys.readouterr().err


def test_many_readers_do_not_disturb_the_staff(server):
    before, wrong = server.console.shot["time"], []

    def read():
        for _ in range(15):
            r, data = call(server, "GET", "/api/v1/status")
            if r.status != 200 or not json.loads(data)["staff"]:
                wrong.append(r.status)

    threads = [threading.Thread(target=read) for _ in range(6)]
    for t in threads:
        t.start()
    for t in threads:
        t.join()
    assert not wrong
    server.console.do(lambda: None)
    until = time.monotonic() + 10.0  # a new picture of everything comes five times a second. The readers may be quicker
    while server.console.shot["time"] <= before and time.monotonic() < until:
        time.sleep(0.02)
    assert server.console.shot["time"] > before
    faults = [e for e in server.console.shot["events"] if "HOST" in e["text"] or "BEAT" in e["text"]]
    assert not faults


def test_a_mistake_inside_is_an_answer_and_not_the_end(server, monkeypatch, capsys):
    monkeypatch.setattr(Console, "set_dark", lambda self, dark: 1 / 0)
    write = {"X-Mindscope": "1", "Content-Type": "application/json"}
    assert call(server, "POST", "/api/v1/dark", '{"dark": true}', write)[0].status == 500
    assert "ZeroDivisionError" in capsys.readouterr().err
    assert call(server, "GET", "/api/v1/status")[0].status == 200


def test_order_to_a_stuck_program_gives_up(console):
    console.owner = threading.Thread(target=lambda: None)  # a thread that never takes an order
    import concurrent.futures as cf

    class Never(cf.Future):
        def result(self, timeout=None):
            raise TimeoutError

    import mindscope.console as module
    old, module.Future = module.Future, Never
    try:
        with pytest.raises(Refused, match="does not answer"):
            console.do(lambda: None)
    finally:
        module.Future = old


def test_the_page_works(server, tmp_path):
    """The page's own script against the real server, in a page made of 100 lines instead of a browser."""
    node = shutil.which("node")
    if not node:
        pytest.skip("node is not installed")
    (tmp_path / "tree.json").write_text(json.dumps(Tree(PAGE).root))
    done = subprocess.run([node, str(ROOT / "tests/page_stub.js"), str(tmp_path / "tree.json"),
                           str(api.STATIC / "app.js"), server.url], capture_output=True, text=True, timeout=170)
    out = json.loads(done.stdout.splitlines()[-1]) if done.stdout else {"trouble": [done.stderr]}
    assert out["trouble"] == []
    seen = out["seen"]
    assert seen["charge"].endswith("%") and seen["button"] == "Allow light again"
    assert seen["after"].startswith("R2")
