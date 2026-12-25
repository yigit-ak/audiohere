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
from .pwsink import PwSink, SinkError
from .pwsource import PwSource, SourceError

log = logging.getLogger("audiohere")


def _coerce_nonneg(v) -> int:
    try:
        return max(0, int(v))
    except (TypeError, ValueError):
        return 0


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
    mode: str | None = None


class Receiver:
    def __init__(self, cfg: Config, token: str, source: PwSource, sink: PwSink | None = None) -> None:
        self.cfg = cfg
        self.token = token
        self.source = source
        self.sink = sink
        self.jb = JitterBuffer(cfg.jitter_target, cfg.jitter_max, cfg.frame_bytes)
        self.lock = threading.Lock()
        self.session: int | None = None
        self.peer_ip: str | None = None
        self.udp_addr: tuple | None = None
        self.device: str | None = None
        self.mode: str | None = None
        self.seq_out = 0
        self.remote_buf_ms = 0
        self.remote_lost = 0
        self.remote_late = 0
        self.pc_muted = False
        self.client_muted = False
        self._stop = threading.Event()
        self.error: Exception | None = None
        self._listeners: list[Callable[[ServerState], None]] = []
        self._loop: asyncio.AbstractEventLoop | None = None
        self._writers: dict[int, asyncio.StreamWriter] = {}
        self._udp_transport: asyncio.DatagramTransport | None = None
        self._default_sink_lock = asyncio.Lock()

    # --- tray hooks
    def add_listener(self, cb: Callable[[ServerState], None]) -> None:
        self._listeners.append(cb)

    def state(self) -> ServerState:
        with self.lock:
            if self.mode == "speaker":
                buf_ms, lost, late = self.remote_buf_ms, self.remote_lost, self.remote_late
            else:
                buf_ms, lost, late = self.jb.depth() * 10, self.jb.lost, self.jb.late
            return ServerState(self.session is not None, self.device, self.peer_ip, self.pc_muted,
                               self.client_muted, buf_ms, lost, late, self.mode)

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
                    if self.mode == "speaker":
                        frame = bytes(self.cfg.frame_bytes)
                    else:
                        frame = self.jb.pop()
                        if self.pc_muted:
                            frame = bytes(len(frame))
                self.source.write(frame)
        except SourceError as e:
            self.error = e
            self._stop.set()

    # --- capture thread (speaker mode): the blocking sink read is the clock
    def capture(self) -> None:
        assert self.sink is not None
        try:
            while not self._stop.is_set():
                frame = self.sink.read_frame()
                pkt = None
                addr = None
                with self.lock:
                    if self.mode == "speaker" and self.session is not None and self.udp_addr is not None:
                        addr = self.udp_addr
                        seq = self.seq_out
                        self.seq_out = (seq + 1) & 0xFFFFFFFF
                        pkt = P.pack_packet(self.session, seq, b"" if self.pc_muted else frame)
                if pkt is not None:
                    loop = self._loop
                    transport = self._udp_transport
                    if loop is not None and transport is not None and not loop.is_closed():
                        loop.call_soon_threadsafe(transport.sendto, pkt, addr)
        except SinkError as e:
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
            is_probe = bool(flags & P.FLAG_PROBE)
            if self.mode == "speaker":
                if is_probe:
                    self.udp_addr = addr
                return
            if is_probe:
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

    async def _sync_default_sink(self) -> None:
        """Match the default output to the current session."""
        if self.sink is None:
            return
        # Decide inside the lock, so overlapping session changes apply in order.
        async with self._default_sink_lock:
            with self.lock:
                on = self.mode == "speaker" and not self._stop.is_set()
            await asyncio.to_thread(self.sink.set_default, on)

    # --- TCP
    async def handle(self, reader: asyncio.StreamReader, writer: asyncio.StreamWriter) -> None:
        peer_ip = writer.get_extra_info("peername")[0]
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
            mode = hello.get("mode", "mic")
            if mode == "speaker" and self.sink is None:
                await send(P.error_msg("mode", "speaker mode is disabled"))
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
                    self.mode = mode
                    self.seq_out = 0
                    self.remote_buf_ms = self.remote_lost = self.remote_late = 0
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
            await send(P.welcome_msg(mine, self.cfg.udp_port, mode=mode))
            if self.pc_muted:
                await send({"t": "pc_mute", "on": True})
            print(f"session {mine} from {peer_ip} ({self.device}, mode={mode})", flush=True)
            self._notify()
            await self._sync_default_sink()
            while True:
                try:
                    line = await asyncio.wait_for(reader.readuntil(b"\n"), 3)
                    msg = P.decode_msg(line)
                except (asyncio.TimeoutError, asyncio.IncompleteReadError, asyncio.LimitOverrunError, P.ProtocolError):
                    break
                t = msg["t"]
                if t == "ping":
                    if mode == "speaker":
                        with self.lock:
                            self.remote_buf_ms = _coerce_nonneg(msg.get("buf_ms"))
                            self.remote_lost = _coerce_nonneg(msg.get("lost"))
                            self.remote_late = _coerce_nonneg(msg.get("late"))
                        await send(P.pong_msg(msg.get("ts"), 0, 0, 0))
                    else:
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
                        self.session = self.peer_ip = self.udp_addr = self.device = self.mode = None
                        self.client_muted = False
                        self.remote_buf_ms = self.remote_lost = self.remote_late = 0
                        self.jb.reset()
                print(f"session {mine} ended", flush=True)
                if current:
                    self._notify()
                await self._sync_default_sink()
            writer.close()

    async def run(self) -> None:
        loop = asyncio.get_running_loop()
        self._loop = loop
        recv = self

        class Udp(asyncio.DatagramProtocol):
            def datagram_received(self, data, addr):
                recv.on_datagram(data, addr)

        transport, _ = await loop.create_datagram_endpoint(Udp, local_addr=(self.cfg.host, self.cfg.udp_port))
        self._udp_transport = transport
        server = await asyncio.start_server(self.handle, self.cfg.host, self.cfg.tcp_port, limit=P.MAX_LINE)
        t = threading.Thread(target=self.playout, name="playout", daemon=True)
        t.start()
        c = threading.Thread(target=self.capture, name="capture", daemon=True) if self.sink is not None else None
        if c is not None:
            c.start()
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
            if self.sink is not None:
                self.sink.set_default(False)
            server.close()
            transport.close()
            t.join(1)
            if c is not None:
                c.join(1)
        if self.error:
            raise self.error


Server = Receiver
