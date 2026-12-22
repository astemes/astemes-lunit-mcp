"""Client for LUnit MCP Server.vi (see docs/server.md).

Each message is a 4-byte big-endian length followed by a LabVIEW flattened
1D string array: an I32 count, then an I32 length and the bytes of each
string. LabVIEW strings are bytes: what is not UTF-8 travels as surrogate
escapes and comes back unchanged. Requests are [command, args...]; replies are [code, payload].
"""

from __future__ import annotations

import socket
import struct

DEFAULT_PORT = 58431


class LabVIEWError(Exception):
    """An error returned by LabVIEW, with its error code."""

    def __init__(self, code: int, message: str):
        super().__init__(f"LabVIEW error {code}: {message}")
        self.code = code
        self.message = message


class NotRunning(Exception):
    pass


class ConnectionLost(RuntimeError):
    """The connection broke during a call: whether LabVIEW carried the command
    out is unknown."""


def flatten(fields: list[str]) -> bytes:
    out = [struct.pack(">i", len(fields))]
    for f in fields:
        b = f.encode("utf-8", errors="surrogateescape")
        out.append(struct.pack(">i", len(b)))
        out.append(b)
    return b"".join(out)


def unflatten(data: bytes) -> list[str]:
    (n,) = struct.unpack_from(">i", data, 0)
    pos, fields = 4, []
    for _ in range(n):
        (ln,) = struct.unpack_from(">i", data, pos)
        pos += 4
        fields.append(data[pos:pos + ln].decode("utf-8", errors="surrogateescape"))
        pos += ln
    return fields


class LabVIEW:
    def __init__(self, host: str = "127.0.0.1", port: int = DEFAULT_PORT,
                 timeout: float = 600.0):
        self.host, self.port, self.timeout = host, port, timeout
        self._sock: socket.socket | None = None

    def _connect(self) -> socket.socket:
        if self._sock is None:
            try:
                s = socket.create_connection((self.host, self.port), timeout=5)
            except OSError as e:
                raise NotRunning(
                    f"Nothing listens on {self.host}:{self.port}. Open the LabVIEW "
                    "project and run LUnit MCP Server.vi.") from e
            s.settimeout(self.timeout)
            s.setsockopt(socket.IPPROTO_TCP, socket.TCP_NODELAY, 1)
            self._sock = s
        return self._sock

    def close(self) -> None:
        if self._sock is not None:
            self._sock.close()
            self._sock = None

    def _recv(self, s: socket.socket, n: int) -> bytes:
        buf = bytearray()
        while len(buf) < n:
            chunk = s.recv(n - len(buf))
            if not chunk:
                raise ConnectionError("LabVIEW closed the connection")
            buf += chunk
        return bytes(buf)

    def _roundtrip(self, fields: list[str]) -> list[str]:
        s = self._connect()
        body = flatten(fields)
        s.sendall(struct.pack(">i", len(body)) + body)
        (n,) = struct.unpack(">i", self._recv(s, 4))
        return unflatten(self._recv(s, n))

    def call(self, command: str, *args: str) -> str:
        fields = [command, *args]
        # One connection per call: the server VI serves one connection until
        # it closes, so a kept socket would lock out every other client.
        # No retry: the connection is fresh, so a failure means the server
        # stopped mid-call, and sending a mutating command again is unsafe.
        try:
            reply = self._roundtrip(fields)
        except OSError as e:
            raise ConnectionLost(f"the connection to LabVIEW broke during {command!r} ({e})") from e
        finally:
            self.close()
        code, payload = (reply + ["", ""])[:2]
        if code != "0":
            raise LabVIEWError(int(code) if code.lstrip("-").isdigit() else -1,
                               payload)
        return payload
