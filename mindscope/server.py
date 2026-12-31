"""The console on a network port. Only this computer can reach it."""
from __future__ import annotations

import sys
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

from runtime import hal
from runtime.mock import standing, walking
from runtime.projection_engine import RoomMap
from runtime.system import Runtime
from sim.staff import StaffParams

from .api import LONGEST_BODY, Answer, handle
from .console import Console

ADDRESS = "127.0.0.1"


class Handler(BaseHTTPRequestHandler):
    server: Server
    protocol_version = "HTTP/1.1"
    server_version, sys_version = "Mindscope", ""
    timeout = 15.0  # seconds that a silent connection is kept

    def _any(self) -> None:
        try:
            length = int(self.headers.get("Content-Length") or 0)
        except ValueError:
            length = -1
        if length < 0 or length > LONGEST_BODY or self.headers.get("Transfer-Encoding"):
            self.close_connection = True
            self._send(Answer(413, "application/json", b'{"error": "too long, or of unknown length"}'))
            return
        body = self.rfile.read(length) if length else b""
        headers = {k.lower(): v for k, v in self.headers.items()}
        try:
            answer = handle(self.server.console, self.command, self.path, headers, body)
        except Exception as e:  # a mistake in here must not end the program that keeps the staff going
            print(f"mindscope: {self.command} {self.path}: {type(e).__name__}: {e}", file=sys.stderr)
            answer = Answer(500, "application/json", b'{"error": "a mistake in the console; see its terminal"}')
        self._send(answer)

    do_GET = do_POST = do_PUT = do_DELETE = _any

    def _send(self, a: Answer) -> None:
        self.send_response(a.status)
        self.send_header("Content-Type", a.kind)
        self.send_header("Content-Length", str(len(a.body)))
        for name, value in a.headers.items():
            self.send_header(name, value)
        self.end_headers()
        self.wfile.write(a.body)

    def log_message(self, format: str, *args: object) -> None:
        pass  # the page asks several times a second


class Server(ThreadingHTTPServer):
    daemon_threads = True

    def __init__(self, console: Console, port: int = 0) -> None:
        super().__init__((ADDRESS, port), Handler)
        self.console = console

    @property
    def url(self) -> str:
        return f"http://{ADDRESS}:{self.server_address[1]}"


def simulated_console(seed: int = 1, store: Path = Path("out/runtime"), pace: float = 1.0,
                      design: StaffParams = StaffParams()) -> Console:
    """A console for the simulated staff in the usual room, with a reader and somebody who walks along one wall."""
    staff = hal.mock_staff(seed=seed, design=design, people=[standing("reader", -1.2, -1.0, looks_at=(-0.6, 2.8, 1.4)),
                                                             walking("walker", (2.3, -1.4), (2.1, 1.9))])
    run = Runtime(staff.devices, cols=16, rows=9, nominal=staff.nominal,
                  room=RoomMap.box(staff.base_xy, staff.scene.shell.size, "simulated room"))
    return Console(run, store, staff, pace)


def serve(port: int = 8765, seed: int = 1, store: Path = Path("out/runtime"),
          design: StaffParams = StaffParams()) -> int:
    console = simulated_console(seed, store, design=design)
    server = Server(console, port)
    console.start()
    print(f"Mindscope is at {server.url}  (Ctrl-C ends it)")
    try:
        server.serve_forever(poll_interval=0.2)
    except KeyboardInterrupt:
        print()
    finally:
        server.server_close()
        console.stop()
    return 0
