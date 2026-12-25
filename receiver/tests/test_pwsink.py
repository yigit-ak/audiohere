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


class FakeAudio:
    """Fakes the pactl calls about the default output. Device names are invented."""

    def __init__(self, monkeypatch, default="alsa_output.kitchen_radio"):
        self.default = default
        self.sinks = [default, "bluez_output.attic_horn", pwsink.SINK_NAME]
        self.failing: set[str] = set()
        self.set_calls: list[str] = []
        monkeypatch.setattr(subprocess, "run", self.run)

    def run(self, cmd, capture_output=True, text=True):
        args = cmd[1:]  # drop "pactl"
        if args[0] in self.failing:
            return FakeCompleted(returncode=1, stderr="Connection refused")
        if args == ["get-default-sink"]:
            return FakeCompleted(stdout=self.default + "\n")
        if args[0] == "set-default-sink":
            self.default = args[1]
            self.set_calls.append(args[1])
        if args == ["list", "short", "sinks"]:
            lines = [f"{i}\t{name}\tPipeWire\n" for i, name in enumerate(self.sinks)]
            return FakeCompleted(stdout="".join(lines))
        return FakeCompleted()


@pytest.mark.parametrize("previous", ["alsa_output.kitchen_radio", "My custom mix"])
def test_set_default_switches_and_restores(monkeypatch, previous):
    audio = FakeAudio(monkeypatch, default=previous)
    sink = PwSink()
    sink.set_default(True)
    assert audio.default == pwsink.SINK_NAME
    sink.set_default(False)
    assert audio.default == previous


def test_repeated_switch_keeps_the_original_default(monkeypatch):
    audio = FakeAudio(monkeypatch)
    sink = PwSink()
    sink.set_default(True)
    sink.set_default(True)  # a replaced session sees our sink as the default
    sink.set_default(False)
    assert audio.default == "alsa_output.kitchen_radio"


def test_never_restores_to_our_own_sink(monkeypatch):
    audio = FakeAudio(monkeypatch, default=pwsink.SINK_NAME)
    sink = PwSink()
    sink.set_default(True)
    audio.set_calls.clear()
    sink.set_default(False)
    assert audio.set_calls == []


def test_vanished_previous_default_is_not_restored(monkeypatch):
    audio = FakeAudio(monkeypatch)
    sink = PwSink()
    sink.set_default(True)
    audio.sinks.remove("alsa_output.kitchen_radio")
    sink.set_default(False)
    assert audio.default == pwsink.SINK_NAME


@pytest.mark.parametrize("command", ["get-default-sink", "set-default-sink"])
def test_failed_switch_only_warns(monkeypatch, capsys, command):
    audio = FakeAudio(monkeypatch)
    audio.failing.add(command)
    sink = PwSink()
    sink.set_default(True)
    assert audio.default == "alsa_output.kitchen_radio"
    assert "warning: could not make" in capsys.readouterr().err


def test_failed_restore_warns_and_close_retries(monkeypatch, capsys):
    audio = FakeAudio(monkeypatch)
    sink = PwSink()
    sink.set_default(True)
    audio.failing.add("set-default-sink")
    sink.set_default(False)
    assert "warning: could not restore" in capsys.readouterr().err
    audio.failing.clear()
    sink.close()
    assert audio.default == "alsa_output.kitchen_radio"


def test_close_restores_and_blocks_later_switches(monkeypatch):
    audio = FakeAudio(monkeypatch)
    sink = PwSink()
    sink.set_default(True)
    sink.close()
    sink.set_default(True)
    assert audio.default == "alsa_output.kitchen_radio"
