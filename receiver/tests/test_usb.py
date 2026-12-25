import asyncio

import pytest

from audiohere import __main__ as cli
from audiohere import protocol as P
from audiohere import usb
from audiohere.config import Config
from audiohere.server import Receiver

from test_server import TOKEN, FakeSource


def _frame(packet):
    return P.AUDIO_MARKER + len(packet).to_bytes(2, "big") + packet


async def _login(port, **extra):
    r, w = await asyncio.open_connection("127.0.0.1", port)
    nonce = P.decode_msg(await r.readline())["nonce"]
    w.write(P.encode_msg({"t": "hello", "v": 1, "device": "t", "mac": P.compute_mac(TOKEN, nonce),
                          "rate": 48000, "ch": 1, "fmt": "s16le", "frame_ms": 10, **extra}))
    return r, w, P.decode_msg(await r.readline())


def _serve(test):
    async def main():
        recv = Receiver(Config(), TOKEN, FakeSource())
        server = await asyncio.start_server(recv.handle, "127.0.0.1", 0, limit=P.MAX_LINE)
        async with server:
            await test(recv, server.sockets[0].getsockname()[1])

    asyncio.run(main())


def test_audio_over_the_control_socket():
    async def check(recv, port):
        r, w, welcome = await _login(port, audio="tcp")
        assert welcome["udp_port"] == 0
        pcm = b"{\n" * (P.FRAME_BYTES // 2)  # payload bytes must not be read as JSON
        for seq in range(3):
            w.write(_frame(P.pack_packet(welcome["session"], seq, pcm)))
        w.write(P.encode_msg({"t": "ping", "ts": 7}))
        pong = P.decode_msg(await r.readline())
        assert (pong["ts"], pong["buf_ms"]) == (7, 30)
        assert recv.jb.pop() == pcm
        w.close()

    _serve(check)


@pytest.mark.parametrize("extra, data", [
    ({"audio": "tcp"}, P.AUDIO_MARKER + b"\xff\xff"),  # oversized frame
    ({}, _frame(P.pack_packet(1, 0)) + b"\n"),  # frame from a UDP client
])
def test_bad_frame_ends_the_session(extra, data):
    async def check(recv, port):
        r, w, welcome = await _login(port, **extra)
        assert welcome["udp_port"] == (0 if extra else 47801)
        w.write(data)
        assert await asyncio.wait_for(r.read(), 2) == b""
        assert recv.session is None

    _serve(check)


@pytest.fixture
def adb(tmp_path, monkeypatch):
    """A fake adb on PATH with two ready devices and one unauthorised; returns its call log."""
    log = tmp_path / "calls"
    exe = tmp_path / "adb"
    exe.write_text(f"""#!/bin/sh
echo "$@" >> "{log}"
if [ "$1" = devices ]; then
  printf 'List of devices attached\\nblue-phone\\tdevice\\n10.1.2.3:5555\\tdevice\\nold\\tunauthorized\\n'
fi
""")
    exe.chmod(0o755)
    monkeypatch.setenv("PATH", str(tmp_path))
    monkeypatch.delenv("ANDROID_SERIAL", raising=False)
    return log


def test_usb_command_forwards_and_cleans_up(adb, monkeypatch):
    served = []
    monkeypatch.setattr(cli.signal, "signal", lambda *a: None)
    monkeypatch.setattr(cli, "_serve", lambda cfg, no_qr: served.append(cfg.tcp_port) or 0)
    assert cli.main(["usb", "--port", "5123"]) == 0
    assert served == [5123]
    assert adb.read_text().splitlines() == [
        "devices",
        "-s blue-phone reverse tcp:5123 tcp:5123",
        "-s 10.1.2.3:5555 reverse tcp:5123 tcp:5123",
        "-s blue-phone reverse --remove tcp:5123",
        "-s 10.1.2.3:5555 reverse --remove tcp:5123",
    ]


def test_chosen_serial_only(adb):
    assert usb.add_reverse(usb.find_adb(), 6000, "my phone") == ["my phone"]
    assert adb.read_text().splitlines() == ["-s my phone reverse tcp:6000 tcp:6000"]


def test_no_adb(tmp_path, monkeypatch):
    monkeypatch.setenv("PATH", str(tmp_path))
    monkeypatch.setenv("HOME", str(tmp_path))
    monkeypatch.delenv("ANDROID_HOME", raising=False)
    monkeypatch.delenv("ANDROID_SDK_ROOT", raising=False)
    with pytest.raises(usb.UsbError):
        usb.find_adb()
