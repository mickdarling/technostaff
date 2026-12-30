"""Open Sound Control 1.0 over UDP: the plain way to talk to TouchDesigner, openFrameworks, MapMap and trackers.

Only numbers and short texts, in single messages and bundles. That needs sixty lines, not a package.
"""

from __future__ import annotations

import socket
import struct
from collections.abc import Sequence

Value = float | int | str
Message = tuple[str, tuple[Value, ...]]


def _padded(raw: bytes) -> bytes:
    """Texts end with a zero and fill up whole groups of four bytes."""
    return raw + b"\0" * (4 - len(raw) % 4)


def encode(address: str, *values: Value) -> bytes:
    if not address.startswith("/"):
        raise ValueError(f"an OSC address begins with a slash: {address!r}")
    tags, body = ",", b""
    for v in values:
        if isinstance(v, str):
            tags, body = tags + "s", body + _padded(v.encode())
        elif isinstance(v, int):
            tags, body = tags + "i", body + struct.pack(">i", v)
        else:
            tags, body = tags + "f", body + struct.pack(">f", v)
    return _padded(address.encode()) + _padded(tags.encode()) + body


def bundle(messages: Sequence[bytes]) -> bytes:
    """Several messages that belong to one moment. The time stamp 1 means "at once"."""
    return _padded(b"#bundle") + struct.pack(">Q", 1) + b"".join(struct.pack(">i", len(m)) + m for m in messages)


def _text(raw: bytes, at: int) -> tuple[str, int]:
    end = raw.index(b"\0", at)
    return raw[at:end].decode(), at + (end - at) // 4 * 4 + 4


def decode(raw: bytes) -> list[Message]:
    """Every message in one packet. A packet that is cut short or of an unknown kind raises ``ValueError``."""
    try:
        if raw.startswith(b"#bundle\0"):
            out, at = [], 16
            while at < len(raw):
                size = struct.unpack_from(">i", raw, at)[0]
                if size <= 0 or at + 4 + size > len(raw):
                    raise ValueError("a bundle with a wrong length in it")
                out += decode(raw[at + 4:at + 4 + size])
                at += 4 + size
            return out
        address, at = _text(raw, 0)
        if not address.startswith("/"):
            raise ValueError("not an OSC message")
        tags, at = _text(raw, at)
        values: list[Value] = []
        for tag in tags[1:]:
            if tag == "s":
                text, at = _text(raw, at)
                values.append(text)
            elif tag in "fihd":
                size = 4 if tag in "fi" else 8
                values.append(struct.unpack_from({"f": ">f", "i": ">i", "h": ">q", "d": ">d"}[tag], raw, at)[0])
                at += size
            else:
                raise ValueError(f"OSC values of type {tag!r} are not read here")
        return [(address, tuple(values))]
    except (struct.error, UnicodeDecodeError, IndexError) as e:
        raise ValueError(f"not a whole OSC packet: {e}") from None


class Sender:
    """Sends to one address. A receiver that is not there is not an error: UDP does not notice."""

    def __init__(self, host: str = "127.0.0.1", port: int = 9000):
        self.to = (host, port)
        self.socket = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)

    def send(self, *messages: bytes) -> None:
        raw = messages[0] if len(messages) == 1 else bundle(messages)
        try:
            self.socket.sendto(raw, self.to)
        except ConnectionRefusedError:
            pass

    def close(self) -> None:
        self.socket.close()


class Receiver:
    """Listens on this computer only, unless another ``host`` is given. Bad packets are counted and dropped."""

    def __init__(self, port: int, host: str = "127.0.0.1"):
        self.socket = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
        self.socket.bind((host, port))
        self.socket.setblocking(False)
        self.port = self.socket.getsockname()[1]
        self.dropped = 0

    def poll(self, most: int = 200) -> list[Message]:
        """All that has come in since the last call."""
        out: list[Message] = []
        for _ in range(most):
            try:
                raw = self.socket.recv(65535)
            except (BlockingIOError, InterruptedError):
                break
            try:
                out += decode(raw)
            except ValueError:
                self.dropped += 1
        return out

    def close(self) -> None:
        self.socket.close()
