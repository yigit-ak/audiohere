"""Phone simulator: full handshake, then a tone paced by monotonic deadlines plus pings."""
from __future__ import annotations

import json
import random
import socket
import threading
import time

from . import protocol as P
from .jitter import JitterBuffer
from .tone import tone_frames


def _run_speaker(f, sock, host: str, udp_port: int, session: int, seconds: float,
                  stop: threading.Event) -> int:
    """Receive audio from the receiver and feed it through a JitterBuffer, as a phone would."""
    lock = threading.Lock()
    jb = JitterBuffer(5, 20, P.FRAME_BYTES)

    def pinger() -> None:
        while not stop.is_set():
            try:
                f.write(P.encode_msg({"t": "ping", "ts": int(time.monotonic() * 1000),
                                      "buf_ms": 0, "lost": 0, "late": 0}))
                f.flush()
            except OSError:
                stop.set()
                return
            stop.wait(1.0)

    def reader() -> None:
        try:
            while not stop.is_set():
                line = f.readline(P.MAX_LINE + 1)
                if not line:
                    stop.set()
                    return
                P.decode_msg(line)  # pong, ignored
        except (OSError, P.ProtocolError, ValueError):
            stop.set()

    def popper() -> None:
        t0 = time.monotonic()
        n = 0
        while not stop.is_set():
            stop.wait(max(0.0, t0 + n * 0.010 - time.monotonic()))
            with lock:
                jb.pop()
            n += 1

    threading.Thread(target=pinger, daemon=True).start()
    threading.Thread(target=reader, daemon=True).start()
    threading.Thread(target=popper, daemon=True).start()

    udp = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
    udp.bind(("0.0.0.0", 0))
    udp.settimeout(0.5)

    def probe() -> None:
        udp.sendto(P.pack_packet(session, 0, b"", P.FLAG_PROBE), (host, udp_port))

    for _ in range(3):
        probe()
        time.sleep(0.02)

    npackets = 0
    start = time.monotonic()
    last_probe = start
    try:
        while not stop.is_set():
            now = time.monotonic()
            if now - last_probe >= 1.0:
                probe()
                last_probe = now
            if seconds and now - start >= seconds:
                break
            try:
                data, _ = udp.recvfrom(2048)
            except socket.timeout:
                continue
            pkt = P.parse_packet(data)
            if pkt is None or pkt[0] != session or (pkt[2] & P.FLAG_PROBE):
                continue
            npackets += 1
            with lock:
                jb.push(pkt[1], pkt[3])
    finally:
        elapsed = time.monotonic() - start
        rate = npackets / elapsed if elapsed else 0.0
        with lock:
            lost, late = jb.lost, jb.late
        print(f"received {npackets} packets in {elapsed:.2f}s ({rate:.1f} pkt/s) lost={lost} late={late}",
              flush=True)
        stop.set()
        try:
            f.write(P.encode_msg({"t": "bye"}))
            f.flush()
        except OSError:
            pass
        sock.close()
        udp.close()
    return 0


def run_sim(host: str, token: str, tcp_port: int = 47800, loss: float = 0.0, jitter_ms: float = 0.0,
            seconds: float = 0, freq: float = 440.0, stop: threading.Event | None = None,
            speaker: bool = False) -> int:
    stop = stop or threading.Event()
    token = token.strip().upper()
    sock = socket.create_connection((host, tcp_port), timeout=5)
    f = sock.makefile("rwb")
    ch = P.decode_msg(f.readline(P.MAX_LINE + 1))
    hello = {"t": "hello", "v": 1, "device": "audiohere-sim", "mac": P.compute_mac(token, ch["nonce"]),
             "rate": 48000, "ch": 1, "fmt": "s16le", "frame_ms": 10}
    if speaker:
        hello["mode"] = "speaker"
    f.write(P.encode_msg(hello))
    f.flush()
    reply = P.decode_msg(f.readline(P.MAX_LINE + 1))
    if reply["t"] != "welcome":
        print(f"rejected: {reply.get('code')} {reply.get('msg', '')}", flush=True)
        sock.close()
        return 3
    session, udp_port = reply["session"], reply["udp_port"]
    print(f"session {session}, mode={reply.get('mode', 'mic')}, udp {host}:{udp_port}", flush=True)

    if speaker:
        return _run_speaker(f, sock, host, udp_port, session, seconds, stop)

    def pinger() -> None:
        while not stop.is_set():
            try:
                f.write(P.encode_msg({"t": "ping", "ts": int(time.monotonic() * 1000)}))
                f.flush()
            except OSError:
                stop.set()
                return
            stop.wait(1.0)

    def reader() -> None:
        try:
            while not stop.is_set():
                line = f.readline(P.MAX_LINE + 1)
                if not line:
                    stop.set()
                    return
                m = P.decode_msg(line)
                if m["t"] == "pong":
                    print(f"pong buf={m['buf_ms']}ms lost={m['lost']} late={m['late']}", flush=True)
        except (OSError, P.ProtocolError, ValueError):
            stop.set()

    threading.Thread(target=pinger, daemon=True).start()
    threading.Thread(target=reader, daemon=True).start()

    udp = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
    pending: list[tuple[float, bytes]] = []  # (release time, packet) when jitter is simulated
    start = time.monotonic()
    seq = 0
    try:
        for frame in tone_frames(freq):
            deadline = start + seq * 0.010
            while not stop.is_set():
                now = time.monotonic()
                for item in [p for p in pending if p[0] <= now]:
                    pending.remove(item)
                    udp.sendto(item[1], (host, udp_port))
                if now >= deadline:
                    break
                time.sleep(min(0.002, deadline - now))
            if stop.is_set() or (seconds and time.monotonic() - start >= seconds):
                break
            pkt = P.pack_packet(session, seq, frame)
            seq += 1
            if random.random() < loss:
                continue
            if jitter_ms > 0:
                pending.append((time.monotonic() + random.uniform(0, jitter_ms) / 1000, pkt))
            else:
                udp.sendto(pkt, (host, udp_port))
    except KeyboardInterrupt:
        pass
    finally:
        stop.set()
        try:
            f.write(P.encode_msg({"t": "bye"}))
            f.flush()
        except OSError:
            pass
        sock.close()
        udp.close()
    return 0
