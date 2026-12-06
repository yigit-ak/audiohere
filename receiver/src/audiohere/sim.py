"""Phone simulator: full handshake, then a tone paced by monotonic deadlines plus pings."""
from __future__ import annotations

import json
import random
import socket
import threading
import time

from . import protocol as P
from .tone import tone_frames


def run_sim(host: str, token: str, tcp_port: int = 47800, loss: float = 0.0, jitter_ms: float = 0.0,
            seconds: float = 0, freq: float = 440.0, stop: threading.Event | None = None) -> int:
    stop = stop or threading.Event()
    token = token.strip().upper()
    sock = socket.create_connection((host, tcp_port), timeout=5)
    f = sock.makefile("rwb")
    ch = P.decode_msg(f.readline(P.MAX_LINE + 1))
    f.write(P.encode_msg({"t": "hello", "v": 1, "device": "audiohere-sim", "mac": P.compute_mac(token, ch["nonce"]),
                          "rate": 48000, "ch": 1, "fmt": "s16le", "frame_ms": 10}))
    f.flush()
    reply = P.decode_msg(f.readline(P.MAX_LINE + 1))
    if reply["t"] != "welcome":
        print(f"rejected: {reply.get('code')} {reply.get('msg', '')}", flush=True)
        sock.close()
        return 3
    session, udp_port = reply["session"], reply["udp_port"]
    print(f"session {session}, streaming to {host}:{udp_port}", flush=True)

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
