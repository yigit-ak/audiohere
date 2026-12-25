from __future__ import annotations

import asyncio
import logging
import secrets
import threading
import time
from collections.abc import Callable
from dataclasses import dataclass

from . import protocol as P
from .config import Config
from .jitter import JitterBuffer
from .pwsource import PwSource, SourceError

log = logging.getLogger("audiohere")


@dataclass(frozen=True)
class ServerState:
    connected: bool
    device: str | None
    peer_ip: str | None
    pc_muted: bool
    client_muted: bool
    buf_ms: int
    lost: int
    late: int


class Receiver:
    def __init__(self, cfg: Config, token: str, source: PwSource) -> None:
        self.cfg = cfg
        self.token = token
        self.source = source
        self.jb = JitterBuffer(cfg.jitter_target, cfg.jitter_max, cfg.frame_bytes)
        self.lock = threading.Lock()
        self.session: int | None = None
        self.peer_ip: str | None = None
        self.udp_addr: tuple | None = None
        self.device: str | None = None
        self.pc_muted = False
        self.client_muted = False
        self._stop = threading.Event()
        self.error: Exception | None = None
        self._listeners: list[Callable[[ServerState], None]] = []
        self._loop: asyncio.AbstractEventLoop | None = None
        self._writers: dict[int, asyncio.StreamWriter] = {}

    # --- tray hooks
    def add_listener(self, cb: Callable[[ServerState], None]) -> None:
        self._listeners.append(cb)

    def state(self) -> ServerState:
        with self.lock:
            return ServerState(self.session is not None, self.device, self.peer_ip, self.pc_muted,
                               self.client_muted, self.jb.depth() * 10, self.jb.lost, self.jb.late)

    def _notify(self) -> None:
        st = self.state()
        for cb in list(self._listeners):
            try:
                cb(st)
            except Exception:
                log.exception("listener failed")

    def stop(self) -> None:
        """Thread-safe."""
        self._stop.set()

    def set_pc_mute(self, on: bool) -> None:
        """Thread-safe."""
        with self.lock:
            self.pc_muted = on
            sess = self.session
        loop = self._loop
        if loop is not None and not loop.is_closed():
            def push() -> None:
                w = self._writers.get(sess) if sess is not None else None
                if w is not None:
                    try:
                        w.write(P.encode_msg({"t": "pc_mute", "on": on}))
                    except Exception:
                        pass
                self._notify()
            loop.call_soon_threadsafe(push)

    # --- playout thread: the blocking FIFO write is the clock
    def playout(self) -> None:
        try:
            while not self._stop.is_set():
                with self.lock:
                    frame = self.jb.pop()
                    if self.pc_muted:
                        frame = bytes(len(frame))
                self.source.write(frame)
        except SourceError as e:
            self.error = e
            self._stop.set()

    # --- UDP
    def on_datagram(self, data: bytes, addr: tuple) -> None:
        pkt = P.parse_packet(data)
        if pkt is None:
            return
        session, seq, flags, payload = pkt
        changed = False
        with self.lock:
            if self.session is None or session != self.session or addr[0] != self.peer_ip:
                return
            if self.udp_addr is None:
                self.udp_addr = addr
            muted = bool(flags & P.FLAG_MUTED)
            if muted != self.client_muted:
                self.client_muted = muted
                changed = True
            self.jb.push(seq, payload)
        if changed:
            self._notify()

    # --- TCP
    @staticmethod
    async def _read(reader: asyncio.StreamReader, tcp_audio: bool) -> tuple[bytes | None, dict | None]:
        """Next item on the control socket: (audio packet, None) or (None, message)."""
        first = await reader.readexactly(1)
        if tcp_audio and first == P.AUDIO_MARKER:
            size = int.from_bytes(await reader.readexactly(2), "big")
            if size > P.HEADER_LEN + P.FRAME_BYTES:
                raise P.ProtocolError("audio frame too long")
            return await reader.readexactly(size), None
        line = first if first == b"\n" else first + await reader.readuntil(b"\n")
        return None, P.decode_msg(line)

    async def handle(self, reader: asyncio.StreamReader, writer: asyncio.StreamWriter) -> None:
        peer = writer.get_extra_info("peername")
        peer_ip = peer[0]
        mine: int | None = None

        async def send(obj: dict) -> None:
            writer.write(P.encode_msg(obj))
            await writer.drain()

        try:
            nonce = P.make_nonce()
            await send(P.challenge_msg(nonce))
            try:
                line = await asyncio.wait_for(reader.readuntil(b"\n"), 5)
                hello = P.decode_msg(line)
            except (asyncio.TimeoutError, asyncio.IncompleteReadError, asyncio.LimitOverrunError, P.ProtocolError):
                return
            if hello["t"] != "hello":
                return
            err = P.check_hello(hello, self.token, nonce)
            if err:
                await send(P.error_msg(*err))
                return
            with self.lock:
                old = self.session
                if old is not None and self.peer_ip != peer_ip:
                    busy = True
                else:
                    busy = False
                    mine = secrets.randbits(32)
                    self.session, self.peer_ip, self.udp_addr = mine, peer_ip, None
                    self.device = str(hello.get("device", "?"))[:64]
                    self.client_muted = False
                    self.jb = JitterBuffer(self.cfg.jitter_target, self.cfg.jitter_max, self.cfg.frame_bytes)
            if busy:
                await send(P.error_msg("busy", "another session is active"))
                return
            if old is not None:
                # same IP reconnecting: replace the stale session
                ow = self._writers.pop(old, None)
                if ow is not None:
                    ow.close()
            self._writers[mine] = writer
            tcp_audio = hello.get("audio") == "tcp"
            await send(P.welcome_msg(mine, 0 if tcp_audio else self.cfg.udp_port))
            if self.pc_muted:
                await send({"t": "pc_mute", "on": True})
            print(f"session {mine} from {peer_ip} ({self.device})", flush=True)
            self._notify()
            while True:
                try:
                    packet, msg = await asyncio.wait_for(self._read(reader, tcp_audio), 3)
                except (asyncio.TimeoutError, asyncio.IncompleteReadError, asyncio.LimitOverrunError, P.ProtocolError):
                    break
                if packet is not None:
                    self.on_datagram(packet, peer)
                    continue
                t = msg["t"]
                if t == "ping":
                    with self.lock:
                        buf_ms = self.jb.depth() * 10
                        lost, late = self.jb.lost, self.jb.late
                    await send(P.pong_msg(msg.get("ts"), buf_ms, lost, late))
                elif t == "bye":
                    break
                elif t == "mute":
                    with self.lock:
                        self.client_muted = bool(msg.get("on"))
                    self._notify()
                # unknown types: ignored
        except (ConnectionError, OSError):
            pass
        finally:
            if mine is not None:
                self._writers.pop(mine, None)
                with self.lock:
                    current = self.session == mine
                    if current:
                        self.session = self.peer_ip = self.udp_addr = self.device = None
                        self.client_muted = False
                        self.jb.reset()
                print(f"session {mine} ended", flush=True)
                if current:
                    self._notify()
            writer.close()

    async def run(self) -> None:
        loop = asyncio.get_running_loop()
        self._loop = loop
        recv = self

        class Udp(asyncio.DatagramProtocol):
            def datagram_received(self, data, addr):
                recv.on_datagram(data, addr)

        transport, _ = await loop.create_datagram_endpoint(Udp, local_addr=(self.cfg.host, self.cfg.udp_port))
        server = await asyncio.start_server(self.handle, self.cfg.host, self.cfg.tcp_port, limit=P.MAX_LINE)
        t = threading.Thread(target=self.playout, name="playout", daemon=True)
        t.start()
        print(f"listening tcp/{self.cfg.tcp_port} udp/{self.cfg.udp_port}", flush=True)
        try:
            n = 0
            while not self._stop.is_set():
                await asyncio.sleep(0.2)
                n += 1
                if n % 5 == 0 and self.session is not None:
                    self._notify()
                if n % 50 == 0 and self.session is not None:
                    st = self.state()
                    print(f"stats buf={st.buf_ms}ms lost={st.lost} late={st.late}", flush=True)
        finally:
            self._stop.set()
            server.close()
            transport.close()
            t.join(1)
        if self.error:
            raise self.error


Server = Receiver
