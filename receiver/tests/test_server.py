import asyncio
import json
import socket
import threading

from audiohere import protocol as P
from audiohere.config import Config
from audiohere.server import Receiver

TOKEN = "ABCDEFGHIJKLMNOPQRSTUVWXYZ"


async def _recv(sock):
    """recvfrom() off the event loop thread, so a blocking wait doesn't stall on_datagram()."""
    return await asyncio.get_running_loop().run_in_executor(None, sock.recvfrom, 2048)


class FakeSource:
    def __init__(self):
        self.frames = []

    def write(self, frame):
        import time
        self.frames.append(frame)
        time.sleep(0.01)


class FakeSink:
    """Yields incrementing-byte frames at a fixed pace, like PwSink.read_frame()."""

    def __init__(self):
        self.i = 0
        self.closed = False
        self.default = False

    def set_default(self, on):
        self.default = on

    def read_frame(self):
        import time
        time.sleep(0.01)
        self.i += 1
        return bytes([self.i % 256]) * 960


async def _login(port, token=TOKEN, local=None, mode=None):
    r, w = await asyncio.open_connection("127.0.0.1", port, local_addr=(local, 0) if local else None)
    ch = json.loads(await r.readline())
    mac = P.compute_mac(token, ch["nonce"])
    hello = {"t": "hello", "v": 1, "device": "t", "mac": mac, "rate": 48000,
             "ch": 1, "fmt": "s16le", "frame_ms": 10}
    if mode is not None:
        hello["mode"] = mode
    w.write(P.encode_msg(hello))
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


def test_speaker_mode_requires_sink():
    async def main():
        cfg = Config(host="127.0.0.1", tcp_port=47930, udp_port=47931)
        rx = Receiver(cfg, TOKEN, FakeSource())  # no sink: speaker mode disabled
        task = asyncio.create_task(rx.run())
        await asyncio.sleep(0.3)
        r, w, reply = await _login(47930, mode="speaker")  # keep r, w alive: an unused socket is closed by GC
        assert reply["t"] == "error" and reply["code"] == "mode"
        w.close()
        rx.stop()
        await task

    asyncio.run(main())


def test_old_style_hello_defaults_to_mic():
    async def main():
        cfg = Config(host="127.0.0.1", tcp_port=47932, udp_port=47933)
        rx = Receiver(cfg, TOKEN, FakeSource(), FakeSink())
        task = asyncio.create_task(rx.run())
        await asyncio.sleep(0.3)
        r, w, wel = await _login(47932)  # no "mode" key at all; keep r, w alive
        assert wel["t"] == "welcome" and wel["mode"] == "mic"
        assert rx.mode == "mic"
        w.close()
        rx.stop()
        await task

    asyncio.run(main())


def test_speaker_probe_sets_udp_addr_from_peer_ip_only():
    async def main():
        cfg = Config(host="127.0.0.1", tcp_port=47934, udp_port=47935)
        rx = Receiver(cfg, TOKEN, FakeSource(), FakeSink())
        task = asyncio.create_task(rx.run())
        await asyncio.sleep(0.3)
        r, w, wel = await _login(47934, mode="speaker")  # keep r, w alive: an unused socket is closed by GC
        assert wel["t"] == "welcome" and wel["mode"] == "speaker"
        session = wel["session"]

        wrong_ip = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
        wrong_ip.bind(("127.0.0.2", 0))
        wrong_ip.sendto(P.pack_packet(session, 0, b"", P.FLAG_PROBE), ("127.0.0.1", 47935))
        await asyncio.sleep(0.1)
        assert rx.udp_addr is None  # different source IP than the TCP peer: ignored

        phone_udp = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
        phone_udp.bind(("127.0.0.1", 0))
        phone_udp.sendto(P.pack_packet(session, 0, b"", P.FLAG_PROBE), ("127.0.0.1", 47935))
        await asyncio.sleep(0.1)
        assert rx.udp_addr == phone_udp.getsockname()

        wrong_ip.close()
        phone_udp.close()
        w.close()
        rx.stop()
        await task

    asyncio.run(main())


def test_speaker_capture_sends_incrementing_seq():
    async def main():
        cfg = Config(host="127.0.0.1", tcp_port=47936, udp_port=47937)
        rx = Receiver(cfg, TOKEN, FakeSource(), FakeSink())
        task = asyncio.create_task(rx.run())
        await asyncio.sleep(0.3)
        r, w, wel = await _login(47936, mode="speaker")  # keep r, w alive: an unused socket is closed by GC
        session = wel["session"]

        phone_udp = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
        phone_udp.bind(("127.0.0.1", 0))
        phone_udp.settimeout(2)
        phone_udp.sendto(P.pack_packet(session, 0, b"", P.FLAG_PROBE), ("127.0.0.1", 47937))

        seqs = []
        for _ in range(5):
            data, _ = await _recv(phone_udp)
            pkt = P.parse_packet(data)
            assert pkt is not None and pkt[0] == session and len(pkt[3]) == 960
            seqs.append(pkt[1])
        assert seqs == list(range(seqs[0], seqs[0] + 5))

        phone_udp.close()
        w.close()
        rx.stop()
        await task

    asyncio.run(main())


def test_speaker_pc_mute_sends_muted_empty_packets():
    async def main():
        cfg = Config(host="127.0.0.1", tcp_port=47938, udp_port=47939)
        rx = Receiver(cfg, TOKEN, FakeSource(), FakeSink())
        task = asyncio.create_task(rx.run())
        await asyncio.sleep(0.3)
        r, w, wel = await _login(47938, mode="speaker")
        session = wel["session"]

        phone_udp = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
        phone_udp.bind(("127.0.0.1", 0))
        phone_udp.settimeout(2)
        phone_udp.sendto(P.pack_packet(session, 0, b"", P.FLAG_PROBE), ("127.0.0.1", 47939))

        data, _ = await _recv(phone_udp)
        pkt = P.parse_packet(data)
        assert pkt is not None and len(pkt[3]) == 960 and not (pkt[2] & P.FLAG_MUTED)

        threading.Thread(target=rx.set_pc_mute, args=(True,)).start()
        msg = json.loads(await asyncio.wait_for(r.readline(), 2))
        assert msg == {"t": "pc_mute", "on": True}

        muted_seen = False
        for _ in range(30):
            data, _ = await _recv(phone_udp)
            pkt = P.parse_packet(data)
            if pkt[2] & P.FLAG_MUTED:
                muted_seen = True
                assert pkt[3] == b""
                break
        assert muted_seen

        phone_udp.close()
        rx.stop()
        await task

    asyncio.run(main())


async def _until(predicate):
    for _ in range(100):
        if predicate():
            return True
        await asyncio.sleep(0.02)
    return False


def test_default_output_follows_speaker_sessions():
    async def main():
        cfg = Config(host="127.0.0.1", tcp_port=47940, udp_port=47941)
        sink = FakeSink()
        rx = Receiver(cfg, TOKEN, FakeSource(), sink)
        task = asyncio.create_task(rx.run())
        await asyncio.sleep(0.3)

        _, w, _ = await _login(47940, mode="speaker")
        assert await _until(lambda: sink.default)
        w.write(P.encode_msg({"t": "bye"}))  # session end
        assert await _until(lambda: not sink.default)

        _, w, _ = await _login(47940, mode="speaker")
        assert await _until(lambda: sink.default)
        w.close()  # client disconnect
        assert await _until(lambda: not sink.default)

        _, w1, _ = await _login(47940, mode="speaker")
        assert await _until(lambda: sink.default)
        r2, w2, _ = await _login(47940, mode="speaker")  # replaced by another speaker session
        await asyncio.sleep(0.2)
        assert sink.default
        _, w3, _ = await _login(47940, mode="mic")  # replaced by a mic session
        assert await _until(lambda: not sink.default)

        _, w4, _ = await _login(47940, mode="speaker")
        assert await _until(lambda: sink.default)
        rx.stop()  # receiver shutdown with the client still connected
        await task
        assert not sink.default

    asyncio.run(main())
