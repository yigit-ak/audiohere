from __future__ import annotations

import base64
import os
import secrets
from dataclasses import dataclass
from pathlib import Path


@dataclass
class Config:
    host: str = "0.0.0.0"
    tcp_port: int = 47800
    udp_port: int = 47801
    rate: int = 48000
    channels: int = 1
    frame_samples: int = 480
    jitter_target: int = 3
    jitter_max: int = 12
    backend: str = "pipe"

    @property
    def frame_bytes(self) -> int:
        return self.frame_samples * self.channels * 2


def default_token_path() -> Path:
    base = os.environ.get("XDG_CONFIG_HOME") or str(Path.home() / ".config")
    return Path(base) / "audiohere" / "token"


def new_token() -> str:
    return base64.b32encode(secrets.token_bytes(16)).decode().rstrip("=")


def write_token(path: Path) -> str:
    path = Path(path)
    path.parent.mkdir(mode=0o700, parents=True, exist_ok=True)
    token = new_token()
    fd = os.open(path, os.O_WRONLY | os.O_CREAT | os.O_TRUNC, 0o600)
    with os.fdopen(fd, "w") as f:
        f.write(token + "\n")
    os.chmod(path, 0o600)
    return token


def load_or_create_token(path: Path) -> str:
    path = Path(path)
    if path.exists():
        token = path.read_text().strip()
        if token:
            return token
    return write_token(path)
