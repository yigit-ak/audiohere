from __future__ import annotations

import logging
import os
import socket
import subprocess
from pathlib import Path

import segno

from .config import Config

log = logging.getLogger("audiohere")

AVAHI_PUBLISH = "/usr/bin/avahi-publish-service"


def primary_ipv4() -> str:
    s = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
    try:
        s.connect(("192.0.2.1", 9))  # no packet is sent; picks the primary interface
        return s.getsockname()[0]
    except OSError:
        return "127.0.0.1"
    finally:
        s.close()


def pairing_uri(cfg: Config, token: str, host: str) -> str:
    return f"audiohere://{host}:{cfg.tcp_port}?token={token}&v=1"


def print_qr(uri: str) -> None:
    segno.make(uri).terminal(compact=True)


def qr_png(uri: str, path: str | Path) -> None:
    segno.make(uri).save(str(path), scale=8, border=2)


def start_mdns(cfg: Config, speaker: bool = False) -> subprocess.Popen | None:
    """Advertise _audiohere._tcp via avahi-publish-service; None if unavailable."""
    if not os.path.exists(AVAHI_PUBLISH):
        log.warning("avahi-publish-service not found (install avahi-tools); mDNS discovery disabled")
        print("mDNS: avahi-tools not installed, skipping advertisement", flush=True)
        return None
    name = f"audiohere-{socket.gethostname().split('.')[0]}"
    modes = "modes=mic,speaker" if speaker else "modes=mic"
    try:
        return subprocess.Popen([AVAHI_PUBLISH, name, "_audiohere._tcp", str(cfg.tcp_port), "v=1", modes],
                                stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    except OSError as e:
        log.warning("could not start avahi-publish-service: %s", e)
        return None


def stop_mdns(proc: subprocess.Popen | None) -> None:
    if proc is None:
        return
    proc.terminate()
    try:
        proc.wait(2)
    except subprocess.TimeoutExpired:
        proc.kill()
