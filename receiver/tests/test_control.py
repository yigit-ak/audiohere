import asyncio
import base64
import json
import os
import stat
from pathlib import Path

from audiohere import protocol as P
from audiohere.config import Config
from audiohere.control import ControlServer, default_control_socket_path
from audiohere.server import Receiver

TOKEN = "ABCDEFGHIJKLMNOPQRSTUVWXYZ"


class FakeSource:
    def write(self, frame):
        pass


def test_default_control_socket_path_uses_xdg_runtime_dir(monkeypatch):
    monkeypatch.setenv("XDG_RUNTIME_DIR", "/run/user/1000")
    assert default_control_socket_path() == Path("/run/user/1000/audiohere/control.sock")


def test_default_control_socket_path_falls_back_without_xdg(monkeypatch):
    monkeypatch.delenv("XDG_RUNTIME_DIR", raising=False)
    p = default_control_socket_path()
    assert str(p) == f"/tmp/audiohere-{os.getuid()}/audiohere/control.sock"


def _make_control(tmp_path):
    cfg = Config(host="127.0.0.1", tcp_port=47950, udp_port=47951)
    rx = Receiver(cfg, TOKEN, FakeSource())
    control = ControlServer(rx, cfg, TOKEN, tmp_path / "control.sock")
    return rx, control


def test_get_state_handler(tmp_path):
    async def main():
        rx, control = _make_control(tmp_path)
        resp = await control.handle_request({"t": "get_state"})
        assert resp["t"] == "state" and resp["connected"] is False

    asyncio.run(main())


def test_set_pc_mute_handler_calls_receiver(tmp_path):
    async def main():
        rx, control = _make_control(tmp_path)
        resp = await control.handle_request({"t": "set_pc_mute", "on": True})
        assert resp == {"t": "ok"}
        assert rx.pc_muted is True

    asyncio.run(main())


def test_stop_handler_calls_receiver(tmp_path):
    async def main():
        rx, control = _make_control(tmp_path)
        resp = await control.handle_request({"t": "stop"})
        assert resp == {"t": "ok"}
        assert rx._stop.is_set()

    asyncio.run(main())


def test_get_pairing_info_handler(tmp_path):
    async def main():
        rx, control = _make_control(tmp_path)
        resp = await control.handle_request({"t": "get_pairing_info"})
        assert resp["t"] == "pairing_info"
        assert resp["uri"].startswith("audiohere://")
        png = base64.b64decode(resp["qr_png_b64"])
        assert png.startswith(b"\x89PNG")

    asyncio.run(main())


def test_unknown_request_handler(tmp_path):
    async def main():
        rx, control = _make_control(tmp_path)
        resp = await control.handle_request({"t": "nonsense"})
        assert resp["t"] == "error" and resp["code"] == "unknown"

    asyncio.run(main())


def test_socket_pushes_state_and_handles_requests(tmp_path):
    async def main():
        rx, control = _make_control(tmp_path)
        # set_pc_mute() only pushes a state update once the receiver's own event
        # loop (captured in run()) is known, so run it alongside the control server.
        rx_task = asyncio.create_task(rx.run())
        serve_task = asyncio.create_task(control.serve_forever())
        try:
            await asyncio.sleep(0.1)
            r, w = await asyncio.open_unix_connection(str(control.socket_path))
            first = json.loads(await r.readline())
            assert first["t"] == "state" and first["connected"] is False

            w.write(P.encode_msg({"t": "set_pc_mute", "on": True}))
            await w.drain()
            ack = json.loads(await r.readline())
            assert ack == {"t": "ok"}
            assert rx.pc_muted is True

            pushed = json.loads(await asyncio.wait_for(r.readline(), 2))
            assert pushed["t"] == "state" and pushed["pc_muted"] is True

            w.close()
        finally:
            rx.stop()
            await rx_task
            serve_task.cancel()
            try:
                await serve_task
            except (asyncio.CancelledError, Exception):
                pass
            control.close()

    asyncio.run(main())


def test_start_creates_socket_with_private_permissions(tmp_path):
    async def main():
        rx, control = _make_control(tmp_path)
        await control.start()
        try:
            mode = stat.S_IMODE(control.socket_path.stat().st_mode)
            assert mode == 0o600
        finally:
            control.close()

    asyncio.run(main())
