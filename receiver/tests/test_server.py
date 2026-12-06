import asyncio
import json
import socket
import threading

from audiohere import protocol as P
from audiohere.config import Config
from audiohere.server import Receiver

TOKEN = "ABCDEFGHIJKLMNOPQRSTUVWXYZ"


class FakeSource:
    def __init__(self):
        self.frames = []

    def write(self, frame):
        import time
        self.frames.append(frame)
        time.sleep(0.01)


async def _login(port, token=TOKEN, local=None):
    r, w = await asyncio.open_connection("127.0.0.1", port, local_addr=(local, 0) if local else None)
    ch = json.loads(await r.readline())
    mac = P.compute_mac(token, ch["nonce"])
    w.write(P.encode_msg({"t": "hello", "v": 1, "device": "t", "mac": mac, "rate": 48000,
                          "ch": 1, "fmt": "s16le", "frame_ms": 10}))
    await w.drain()
    return r, w, json.loads(await r.readline())


def test_session_flow():
    async def main():
        cfg = Config(host="127.0.0.1", tcp_port=47900, udp_port=47901)
        src = FakeSource()
        rx = Receiver(cfg, TOKEN, src)
        task = asyncio.create_task(rx.run())
        await asyncio.sleep(0.3)
        _, w0, bad = await _login(47900, "WRONG")
        assert bad["code"] == "auth"
        r, w, wel = await _login(47900)
        assert wel["t"] == "welcome"
        _, _, busy = await _login(47900, local="127.0.0.2")  # other IP
        assert busy["code"] == "busy"
        u = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
        for i in range(30):
            u.sendto(P.pack_packet(wel["session"], i, bytes([1]) * 960), ("127.0.0.1", 47901))
        u.sendto(P.pack_packet(wel["session"] + 1, 99, bytes([2]) * 960), ("127.0.0.1", 47901))
        w.write(P.encode_msg({"t": "ping", "ts": 5}))
        await w.drain()
        pong = json.loads(await r.readline())
        assert pong["t"] == "pong" and pong["ts"] == 5
        await asyncio.sleep(0.2)
        assert bytes([1]) * 960 in src.frames and bytes([2]) * 960 not in src.frames
        rx.stop()
        await task

    asyncio.run(main())


def test_listener_and_pc_mute():
    async def main():
        cfg = Config(host="127.0.0.1", tcp_port=47910, udp_port=47911)
        src = FakeSource()
        rx = Receiver(cfg, TOKEN, src)
        states = []
        rx.add_listener(lambda s: 1 / 0)  # a broken listener must not kill the server
        rx.add_listener(states.append)
        task = asyncio.create_task(rx.run())
        await asyncio.sleep(0.3)
        r, w, wel = await _login(47910)
        assert wel["t"] == "welcome"
        u = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
        for i in range(60):
            u.sendto(P.pack_packet(wel["session"], i, bytes([1]) * 960), ("127.0.0.1", 47911))
        await asyncio.sleep(0.15)
        threading.Thread(target=rx.set_pc_mute, args=(True,)).start()
        msg = json.loads(await asyncio.wait_for(r.readline(), 2))
        assert msg == {"t": "pc_mute", "on": True}
        n = len(src.frames)
        for i in range(60, 120):
            u.sendto(P.pack_packet(wel["session"], i, bytes([1]) * 960), ("127.0.0.1", 47911))
        await asyncio.sleep(0.3)
        assert all(f == bytes(960) for f in src.frames[n + 2:])
        w.write(P.encode_msg({"t": "bye"}))
        await w.drain()
        await asyncio.sleep(0.2)
        assert states[0].connected and states[0].device == "t"
        assert not states[-1].connected and any(s.pc_muted for s in states)
        rx.stop()
        await task

    asyncio.run(main())


def test_same_ip_replaces_session():
    async def main():
        cfg = Config(host="127.0.0.1", tcp_port=47920, udp_port=47921)
        rx = Receiver(cfg, TOKEN, FakeSource())
        task = asyncio.create_task(rx.run())
        await asyncio.sleep(0.3)
        r1, w1, wel1 = await _login(47920)
        assert wel1["t"] == "welcome"
        r2, w2, wel2 = await _login(47920)
        assert wel2["t"] == "welcome" and wel2["session"] != wel1["session"]
        assert await asyncio.wait_for(r1.read(), 2) is not None  # old socket is closed (EOF)
        await asyncio.sleep(0.2)
        assert rx.state().connected and rx.session == wel2["session"]
        w2.close()
        rx.stop()
        await task

    asyncio.run(main())
