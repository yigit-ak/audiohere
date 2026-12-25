import hashlib
import hmac

import pytest

from audiohere import protocol as P
from audiohere.jitter import JitterBuffer, seq_diff

TOKEN = "ABCDEFGHIJKLMNOPQRSTUVWXYZ"
NONCE = "00112233445566778899aabbccddeeff"


def hello(**kw):
    h = {"t": "hello", "v": 1, "device": "x", "mac": P.compute_mac(TOKEN, NONCE),
         "rate": 48000, "ch": 1, "fmt": "s16le", "frame_ms": 10}
    h.update(kw)
    return h


def test_shared_mac_vector():
    assert P.compute_mac("A" * 26, "00" * 16) == "dfd09e76cf227d033f7fddc1ea02e3aefb99c2809c31f82640eb859d93ee24e5"


def test_mac_matches_reference():
    ref = hmac.new(TOKEN.encode(), bytes.fromhex(NONCE), hashlib.sha256).hexdigest()
    assert P.compute_mac(TOKEN, NONCE) == ref and len(ref) == 64


def test_verify_mac():
    assert P.verify_mac(TOKEN, NONCE, P.compute_mac(TOKEN, NONCE))
    assert not P.verify_mac("OTHER", NONCE, P.compute_mac(TOKEN, NONCE))
    assert not P.verify_mac(TOKEN, "zz", "00")


def test_check_hello():
    assert P.check_hello(hello(), TOKEN, NONCE) is None
    assert P.check_hello(hello(v=2), TOKEN, NONCE)[0] == "version"
    assert P.check_hello(hello(rate=44100), TOKEN, NONCE)[0] == "format"
    assert P.check_hello(hello(mac="0" * 64), TOKEN, NONCE)[0] == "auth"


def test_check_hello_mode():
    assert P.check_hello(hello(), TOKEN, NONCE) is None  # default mode: mic
    assert P.check_hello(hello(mode="mic"), TOKEN, NONCE) is None
    assert P.check_hello(hello(mode="speaker"), TOKEN, NONCE) is None
    assert P.check_hello(hello(mode="other"), TOKEN, NONCE)[0] == "mode"


def test_welcome_msg_mode():
    assert P.welcome_msg(1)["mode"] == "mic"
    assert P.welcome_msg(1, mode="speaker") == {
        "t": "welcome", "session": 1, "udp_port": 47801, "jitter_ms": 30, "mode": "speaker"}


def test_json_lines():
    assert P.encode_msg({"t": "bye"}) == b'{"t":"bye"}\n'
    assert P.decode_msg(b'{"t":"ping","ts":1}\n')["ts"] == 1
    for bad in (b"nope", b"[1]", b'{"x":1}', b"\xff"):
        with pytest.raises(P.ProtocolError):
            P.decode_msg(bad)
    with pytest.raises(P.ProtocolError):
        P.decode_msg(b"x" * 5000)


def test_nonce_format():
    n = P.make_nonce()
    assert len(n) == 32 and bytes.fromhex(n)


def test_packet_roundtrip():
    pkt = P.pack_packet(7, 0xFFFFFFFF, bytes(960))
    assert len(pkt) == 972 and pkt[:2] == b"PM"
    assert P.parse_packet(pkt) == (7, 0xFFFFFFFF, 0, bytes(960))
    m = P.pack_packet(7, 1)
    assert len(m) == 12 and P.parse_packet(m)[2] & 1


def test_packet_rejects():
    assert P.parse_packet(b"short") is None
    assert P.parse_packet(b"XX" + P.pack_packet(1, 1, bytes(960))[2:]) is None
    bad_ver = bytearray(P.pack_packet(1, 1, bytes(960))); bad_ver[2] = 2
    assert P.parse_packet(bytes(bad_ver)) is None
    assert P.parse_packet(P.pack_packet(1, 1, bytes(100))) is None


def test_probe_packet():
    pkt = P.pack_packet(7, 0, b"", P.FLAG_PROBE)
    parsed = P.parse_packet(pkt)
    assert parsed is not None
    session, seq, flags, payload = parsed
    assert (session, seq, payload) == (7, 0, b"")
    assert flags & P.FLAG_PROBE
    # a probe has an empty payload like a muted frame, but the flag tells them apart
    assert not (P.pack_packet(7, 0, b"", P.FLAG_MUTED)[3] & P.FLAG_PROBE)


def test_seq_wraparound():
    assert seq_diff(1, 0xFFFFFFFF) == 2
    assert seq_diff(0xFFFFFFFF, 1) == -2


def test_jitter_prime_loss_late_wrap():
    jb = JitterBuffer()
    f = lambda i: bytes([i]) * 960
    s = 0xFFFFFFFE
    assert jb.pop() == bytes(960)  # not primed
    for i, q in enumerate([s, s + 1, s + 3]):
        jb.push(q & 0xFFFFFFFF, f(i + 1))
    assert jb.pop() == f(1)
    assert jb.pop() == f(2)
    assert jb.pop() == bytes(960) and jb.lost == 1  # seq 0x1 missing
    jb.push(s & 0xFFFFFFFF, f(9))
    assert jb.late == 1
