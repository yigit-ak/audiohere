import json
import os
import subprocess

import pytest

from audiohere import pwsink
from audiohere.pwsink import PwSink, SinkError


class FakeCompleted:
    def __init__(self, stdout="", returncode=0, stderr=""):
        self.stdout = stdout
        self.returncode = returncode
        self.stderr = stderr


class FakeProc:
    """Stands in for the parec subprocess.Popen; stdout is a real pipe so
    read_frame() exercises real os.read() short-read reassembly."""

    def __init__(self):
        r, w = os.pipe()
        self.stdout = os.fdopen(r, "rb", buffering=0)
        self._w = w
        self.returncode = None
        self.terminated = False

    def feed(self, data: bytes) -> None:
        os.write(self._w, data)

    def hang_up(self) -> None:
        os.close(self._w)

    def die(self, code: int = 1) -> None:
        self.returncode = code

    def poll(self):
        return self.returncode

    def terminate(self):
        self.terminated = True
        self.returncode = 0

    def wait(self, timeout=None):
        return self.returncode

    def kill(self):
        self.returncode = -9


def _patch_pactl(monkeypatch, calls, modules=None):
    """Fakes subprocess.run() the way pwsource._pactl() calls it."""

    def fake_run(cmd, capture_output=True, text=True):
        args = cmd[1:]  # drop "pactl"
        calls.append(args)
        if args[:1] == ["load-module"]:
            return FakeCompleted(stdout="42\n")
        if args[:1] == ["unload-module"]:
            return FakeCompleted(stdout="")
        if args[:3] == ["-f", "json", "list"]:
            return FakeCompleted(stdout=json.dumps(modules or []))
        return FakeCompleted(stdout="")

    monkeypatch.setattr(subprocess, "run", fake_run)


def test_cleanup_stale_matches_only_our_sink(monkeypatch):
    calls = []
    modules = [
        {"index": 1, "argument": "sink_name=audiohere_speaker format=s16le"},
        {"index": 2, "argument": "sink_name=other_sink"},
        {"index": 3, "argument": "source_name=audiohere_mic"},
    ]
    _patch_pactl(monkeypatch, calls, modules)
    pwsink._cleanup_stale()
    unloaded = [c[1] for c in calls if c[0] == "unload-module"]
    assert unloaded == ["1"]


def test_read_frame_reassembles_short_reads(monkeypatch):
    calls = []
    _patch_pactl(monkeypatch, calls)
    fake = FakeProc()
    monkeypatch.setattr(subprocess, "Popen", lambda *a, **k: fake)

    sink = PwSink()
    sink.open()
    for chunk in [b"a" * 100, b"b" * 400, b"c" * 460]:
        fake.feed(chunk)
    frame = sink.read_frame()
    assert len(frame) == 960
    assert frame == b"a" * 100 + b"b" * 400 + b"c" * 460
    sink.close()


def test_eof_raises_sink_error(monkeypatch):
    calls = []
    _patch_pactl(monkeypatch, calls)
    fake = FakeProc()
    monkeypatch.setattr(subprocess, "Popen", lambda *a, **k: fake)

    sink = PwSink()
    sink.open()
    fake.feed(b"x" * 10)
    fake.hang_up()
    with pytest.raises(SinkError):
        sink.read_frame()
    sink.close()


def test_dead_process_raises_sink_error(monkeypatch):
    calls = []
    _patch_pactl(monkeypatch, calls)
    fake = FakeProc()
    monkeypatch.setattr(subprocess, "Popen", lambda *a, **k: fake)

    sink = PwSink()
    sink.open()
    fake.die()
    with pytest.raises(SinkError):
        sink.read_frame()
    sink.close()


def test_close_unloads_module_exactly_once(monkeypatch):
    calls = []
    _patch_pactl(monkeypatch, calls)
    fake = FakeProc()
    monkeypatch.setattr(subprocess, "Popen", lambda *a, **k: fake)

    sink = PwSink()
    sink.open()
    sink.close()
    sink.close()  # idempotent: must not unload again
    unloads = [c for c in calls if c[0] == "unload-module"]
    assert unloads == [["unload-module", "42"]]


def test_parec_missing_raises_sink_error(monkeypatch):
    calls = []
    _patch_pactl(monkeypatch, calls)

    def fake_popen(*a, **k):
        raise FileNotFoundError("parec")

    monkeypatch.setattr(subprocess, "Popen", fake_popen)

    sink = PwSink()
    with pytest.raises(SinkError, match="parec not found"):
        sink.open()
