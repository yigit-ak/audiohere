"""Local control API for a desktop UI running in a separate process.

This is a separate, local-only channel over a Unix domain socket: newline-delimited
JSON, in the same style as the phone wire protocol (see docs/protocol.md), but it is
not part of that protocol and has no version of its own. A client connects, receives
the current `ServerState` immediately, then a fresh one on every change, and may send
requests to control the receiver (mute, stop, fetch pairing info).
"""
from __future__ import annotations

import asyncio
import base64
import logging
import os
import tempfile
from dataclasses import asdict
from pathlib import Path

from . import protocol as P
from .config import Config
from .pairing import pairing_uri, primary_ipv4, qr_png
from .server import Receiver, ServerState

log = logging.getLogger("audiohere")


def default_control_socket_path() -> Path:
    base = os.environ.get("XDG_RUNTIME_DIR") or f"/tmp/audiohere-{os.getuid()}"
    return Path(base) / "audiohere" / "control.sock"


def state_msg(state: ServerState) -> dict:
    return {"t": "state", **asdict(state)}


def pairing_info_msg(cfg: Config, token: str) -> dict:
    uri = pairing_uri(cfg, token, primary_ipv4())
    with tempfile.TemporaryDirectory() as d:
        path = Path(d) / "qr.png"
        qr_png(uri, path)
        png_bytes = path.read_bytes()
    return {"t": "pairing_info", "uri": uri, "qr_png_b64": base64.b64encode(png_bytes).decode("ascii")}


class ControlServer:
    """Serves the local control API over a Unix domain socket.

    Registers exactly one listener with the given `Receiver` (via `add_listener`);
    it never calls anything but the receiver's existing public methods.
    """

    def __init__(self, receiver: Receiver, cfg: Config, token: str, socket_path: str | Path) -> None:
        self.receiver = receiver
        self.cfg = cfg
        self.token = token
        self.socket_path = Path(socket_path)
        self._writers: set[asyncio.StreamWriter] = set()
        self._server: asyncio.base_events.Server | None = None
        receiver.add_listener(self._broadcast_state)

    def _broadcast_state(self, state: ServerState) -> None:
        data = P.encode_msg(state_msg(state))
        for w in list(self._writers):
            try:
                w.write(data)
            except Exception:
                pass

    async def handle_request(self, req: dict) -> dict:
        """Dispatch a single decoded request to the matching action. Pure enough to
        unit-test without a socket."""
        t = req.get("t")
        if t == "get_state":
            return state_msg(self.receiver.state())
        if t == "set_pc_mute":
            self.receiver.set_pc_mute(bool(req.get("on")))
            return {"t": "ok"}
        if t == "stop":
            self.receiver.stop()
            return {"t": "ok"}
        if t == "get_pairing_info":
            return pairing_info_msg(self.cfg, self.token)
        return {"t": "error", "code": "unknown", "msg": f"unknown request {t!r}"}

    async def _handle_conn(self, reader: asyncio.StreamReader, writer: asyncio.StreamWriter) -> None:
        self._writers.add(writer)
        try:
            writer.write(P.encode_msg(state_msg(self.receiver.state())))
            await writer.drain()
            while True:
                try:
                    line = await reader.readuntil(b"\n")
                except (asyncio.IncompleteReadError, asyncio.LimitOverrunError):
                    break
                try:
                    req = P.decode_msg(line)
                except P.ProtocolError as e:
                    writer.write(P.encode_msg({"t": "error", "code": "protocol", "msg": str(e)}))
                    await writer.drain()
                    continue
                resp = await self.handle_request(req)
                writer.write(P.encode_msg(resp))
                await writer.drain()
        except (ConnectionError, OSError):
            pass
        finally:
            self._writers.discard(writer)
            writer.close()

    async def start(self) -> None:
        self.socket_path.parent.mkdir(mode=0o700, parents=True, exist_ok=True)
        if self.socket_path.exists():
            self.socket_path.unlink()
        self._server = await asyncio.start_unix_server(self._handle_conn, path=str(self.socket_path))
        os.chmod(self.socket_path, 0o600)
        log.info("control socket listening at %s", self.socket_path)

    async def serve_forever(self) -> None:
        await self.start()
        assert self._server is not None
        async with self._server:
            await self._server.serve_forever()

    def close(self) -> None:
        if self._server is not None:
            self._server.close()
        try:
            self.socket_path.unlink(missing_ok=True)
        except OSError:
            pass
