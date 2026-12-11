from __future__ import annotations

import argparse
import asyncio
import signal
import sys
import time

from .config import Config, default_token_path, load_or_create_token, write_token
from .pwsink import PwSink, SinkError
from .pwsource import PwSource, SourceError
from .tone import tone_frames


def _raise_interrupt(signum, frame):
    raise KeyboardInterrupt


def cmd_tone(args) -> int:
    cfg = Config(backend=args.backend)
    if args.seconds:
        # a blocked FIFO write (source suspended, no reader) must not outlive the deadline
        signal.setitimer(signal.ITIMER_REAL, args.seconds)
        signal.signal(signal.SIGALRM, _raise_interrupt)
    src = PwSource(cfg.backend)
    try:
        src.open()
        print(f"audiohere_mic active ({args.backend}); writing {args.freq:g} Hz tone. Ctrl+C to stop.", flush=True)
        for frame in tone_frames(args.freq):
            src.write(frame)
    except KeyboardInterrupt:
        pass
    finally:
        src.close()
    return 0


def cmd_capture(args) -> int:
    out = open(args.out, "wb") if args.out else sys.stdout.buffer
    if args.seconds:
        signal.setitimer(signal.ITIMER_REAL, args.seconds)
        signal.signal(signal.SIGALRM, _raise_interrupt)
    sink = PwSink()
    nbytes = 0
    start = time.monotonic()
    try:
        sink.open()
        print(f"{sink.impl.__class__.__name__} active; capturing audiohere_speaker. Ctrl+C to stop.",
              file=sys.stderr, flush=True)
        while True:
            out.write(sink.read_frame())
            nbytes += 960
    except KeyboardInterrupt:
        pass
    finally:
        sink.close()
        if args.out:
            out.close()
        elapsed = time.monotonic() - start
        rate = nbytes / elapsed if elapsed else 0.0
        print(f"captured {nbytes} bytes in {elapsed:.2f}s ({rate:.0f} B/s)", file=sys.stderr, flush=True)
    return 0


def _lan_ips() -> list[str]:
    import socket

    ips: list[str] = []
    try:
        for info in socket.getaddrinfo(socket.gethostname(), None, socket.AF_INET):
            ips.append(info[4][0])
    except OSError:
        pass
    try:
        s = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
        s.connect(("192.0.2.1", 9))  # no packet is sent; picks the primary interface
        ips.insert(0, s.getsockname()[0])
        s.close()
    except OSError:
        pass
    return [ip for i, ip in enumerate(ips) if ip not in ips[:i] and not ip.startswith("127.")]


def cmd_sim(args) -> int:
    from .sim import run_sim

    token = args.token or load_or_create_token(default_token_path())
    return run_sim(args.host, token, args.port, args.loss, args.jitter_ms, args.seconds, args.freq,
                   speaker=args.speaker)


# --- S5 pairing helpers
def show_pairing(cfg: Config, token: str) -> None:
    from .pairing import pairing_uri, primary_ipv4, print_qr

    uri = pairing_uri(cfg, token, primary_ipv4())
    print(f"pairing URI: {uri}", flush=True)
    print_qr(uri)


def cmd_pair(args) -> int:
    show_pairing(Config(), load_or_create_token(default_token_path()))
    return 0


def _open_sink(no_speaker: bool) -> PwSink | None:
    if no_speaker:
        return None
    sink = PwSink()
    try:
        sink.open()
    except SinkError as e:
        print(f"warning: speaker mode disabled ({e})", file=sys.stderr, flush=True)
        return None
    return sink


def cmd_serve(args) -> int:
    from .pairing import start_mdns, stop_mdns
    from .server import Receiver

    cfg = Config(backend=args.backend, host=args.bind)
    token = load_or_create_token(default_token_path())
    print(f"token: {token}", flush=True)
    print(f"LAN IPs: {', '.join(_lan_ips()) or 'none found'}", flush=True)
    if not args.no_qr:
        show_pairing(cfg, token)
    src = PwSource(cfg.backend)
    sink = _open_sink(args.no_speaker)
    mdns = None
    try:
        src.open()
        mdns = start_mdns(cfg, speaker=sink is not None)
        asyncio.run(Receiver(cfg, token, src, sink).run())
    except KeyboardInterrupt:
        pass
    finally:
        stop_mdns(mdns)
        src.close()
        if sink is not None:
            sink.close()
    return 0


# --- S7 tray
def cmd_tray(args) -> int:
    import importlib.util

    try:
        if importlib.util.find_spec("PySide6") is None:
            raise ImportError
        from . import tray
    except ImportError:
        print("install with: uv sync --extra tray", file=sys.stderr)
        return 2
    cfg = Config(backend=args.backend)
    return tray.main(cfg, load_or_create_token(default_token_path()), no_speaker=args.no_speaker)


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(prog="audiohere")
    ap.add_argument("--new-token", action="store_true", help="replace the stored token and print it")
    sub = ap.add_subparsers(dest="cmd")
    s = sub.add_parser("serve", help="run the receiver")
    s.add_argument("--backend", choices=["pipe", "loopback"], default="pipe")
    s.add_argument("--bind", default="0.0.0.0")
    s.add_argument("--no-qr", action="store_true", help="do not print the pairing QR at startup")
    s.add_argument("--no-speaker", action="store_true", help="disable speaker mode (do not open a virtual sink)")
    tr = sub.add_parser("tray", help="run the receiver with a system tray icon (needs the tray extra)")
    tr.add_argument("--backend", choices=["pipe", "loopback"], default="pipe")
    tr.add_argument("--no-speaker", action="store_true", help="disable speaker mode (do not open a virtual sink)")
    sub.add_parser("pair", help="print the pairing URI and QR code")
    m = sub.add_parser("sim", help="simulate a phone streaming a tone")
    m.add_argument("--host", default="127.0.0.1")
    m.add_argument("--port", type=int, default=47800)
    m.add_argument("--token", default=None)
    m.add_argument("--loss", type=float, default=0.0)
    m.add_argument("--jitter-ms", type=float, default=0.0)
    m.add_argument("--seconds", type=float, default=0, help="0 = until Ctrl+C")
    m.add_argument("--freq", type=float, default=440.0)
    m.add_argument("--speaker", action="store_true", help="connect in speaker mode instead of mic mode")
    t =sub.add_parser("tone", help="write a test tone into the virtual mic")
    t.add_argument("--seconds", type=float, default=0, help="0 = until Ctrl+C")
    t.add_argument("--freq", type=float, default=440.0)
    t.add_argument("--backend", choices=["pipe", "loopback"], default="pipe")
    c = sub.add_parser("capture", help="capture audio played to the virtual speaker sink")
    c.add_argument("--seconds", type=float, default=0, help="0 = until Ctrl+C")
    c.add_argument("--out", default=None, help="file to write raw PCM to (default: stdout)")
    args = ap.parse_args(argv)

    if args.new_token:
        print(write_token(default_token_path()))
        return 0
    if args.cmd is None:
        ap.print_help()
        return 1
    signal.signal(signal.SIGINT, _raise_interrupt)
    signal.signal(signal.SIGTERM, _raise_interrupt)
    try:
        return {"tone": cmd_tone, "serve": cmd_serve, "sim": cmd_sim, "pair": cmd_pair,
                "tray": cmd_tray, "capture": cmd_capture}[args.cmd](args)
    except (SourceError, SinkError) as e:
        print(f"error: {e}", file=sys.stderr)
        return 2


if __name__ == "__main__":
    sys.exit(main())
