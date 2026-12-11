"""Wire protocol helpers (see docs/protocol.md / contracts.md)."""
from __future__ import annotations

import hmac
import hashlib
import json
import secrets
import struct

VERSION = 1
MAGIC = 0x504D
HEADER = struct.Struct(">HBBII")
HEADER_LEN = HEADER.size  # 12
FRAME_BYTES = 960
MAX_LINE = 4096
FLAG_MUTED = 0x01
FLAG_PROBE = 0x02
MODES = ("mic", "speaker")


class ProtocolError(Exception):
    pass


def make_nonce() -> str:
    return secrets.token_hex(16)


def compute_mac(token: str, nonce_hex: str) -> str:
    return hmac.new(token.encode("ascii"), bytes.fromhex(nonce_hex), hashlib.sha256).hexdigest()


def verify_mac(token: str, nonce_hex: str, mac: str) -> bool:
    try:
        expected = compute_mac(token, nonce_hex)
    except ValueError:
        return False
    return hmac.compare_digest(expected, str(mac).lower())


def encode_msg(obj: dict) -> bytes:
    data = json.dumps(obj, separators=(",", ":")).encode("utf-8") + b"\n"
    if len(data) > MAX_LINE:
        raise ProtocolError("line too long")
    return data


def decode_msg(line: bytes) -> dict:
    if len(line) > MAX_LINE:
        raise ProtocolError("line too long")
    try:
        obj = json.loads(line.decode("utf-8"))
    except (UnicodeDecodeError, ValueError) as e:
        raise ProtocolError(f"bad json: {e}") from e
    if not isinstance(obj, dict) or not isinstance(obj.get("t"), str):
        raise ProtocolError("message must be an object with string 't'")
    return obj


def challenge_msg(nonce: str) -> dict:
    return {"t": "challenge", "v": VERSION, "nonce": nonce}


def welcome_msg(session: int, udp_port: int = 47801, jitter_ms: int = 30, mode: str = "mic") -> dict:
    return {"t": "welcome", "session": session, "udp_port": udp_port, "jitter_ms": jitter_ms, "mode": mode}


def error_msg(code: str, msg: str) -> dict:
    return {"t": "error", "code": code, "msg": msg}


def pong_msg(ts, buf_ms: int, lost: int, late: int) -> dict:
    return {"t": "pong", "ts": ts, "buf_ms": buf_ms, "lost": lost, "late": late}


def check_hello(hello: dict, token: str, nonce: str) -> tuple[str, str] | None:
    """Return None if hello is valid, else (code, message)."""
    if hello.get("v") != VERSION:
        return ("version", "unsupported protocol version")
    if (hello.get("rate"), hello.get("ch"), hello.get("fmt"), hello.get("frame_ms")) != (48000, 1, "s16le", 10):
        return ("format", "expected 48000 Hz, 1 ch, s16le, 10 ms frames")
    if hello.get("mode", "mic") not in MODES:
        return ("mode", "unknown mode")
    if not verify_mac(token, nonce, hello.get("mac", "")):
        return ("auth", "bad token")
    return None


def pack_packet(session: int, seq: int, payload: bytes = b"", flags: int = 0) -> bytes:
    if not payload:
        flags |= FLAG_MUTED
    return HEADER.pack(MAGIC, VERSION, flags, session & 0xFFFFFFFF, seq & 0xFFFFFFFF) + payload


def parse_packet(data: bytes) -> tuple[int, int, int, bytes] | None:
    """Return (session, seq, flags, payload) or None if invalid."""
    if len(data) < HEADER_LEN:
        return None
    magic, ver, flags, session, seq = HEADER.unpack_from(data)
    if magic != MAGIC or ver != VERSION:
        return None
    payload = data[HEADER_LEN:]
    if flags & FLAG_PROBE:
        return session, seq, flags, b""
    if flags & FLAG_MUTED:
        return session, seq, flags, b""
    if len(payload) != FRAME_BYTES:
        return None
    return session, seq, flags, payload
