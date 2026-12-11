from __future__ import annotations

import json
import os
import subprocess

from .pwsource import SourceError, _pactl

SINK_NAME = "audiohere_speaker"
FRAME_BYTES = 960


class SinkError(Exception):
    """Fatal virtual-sink problem; message is user-facing."""


def _pactl_sink(*args: str) -> str:
    # _pactl() (shared with pwsource) raises SourceError; translate to SinkError
    # so every error coming out of this module is one type.
    try:
        return _pactl(*args)
    except SourceError as e:
        raise SinkError(str(e)) from e


def _cleanup_stale() -> None:
    try:
        mods = json.loads(_pactl_sink("-f", "json", "list", "modules"))
    except ValueError:
        return
    for m in mods:
        if f"sink_name={SINK_NAME}" in str(m.get("argument", "")):
            try:
                _pactl_sink("unload-module", str(m.get("index", m.get("id"))))
            except SinkError:
                pass


class NullSinkBackend:
    """Method A: a null sink's monitor is clocked by the PipeWire/PulseAudio graph
    and keeps producing silence while idle, so `parec` on it gives a steady PCM
    stream without any pacing on our side."""

    def __init__(self) -> None:
        self.module_id: str | None = None
        self.proc: subprocess.Popen | None = None

    def open(self) -> None:
        _cleanup_stale()
        out = _pactl_sink(
            "load-module", "module-null-sink", f"sink_name={SINK_NAME}",
            'sink_properties=device.description="Audio Here Speaker"',
        )
        self.module_id = out.strip()
        try:
            self.proc = subprocess.Popen(
                [
                    "parec", "-d", f"{SINK_NAME}.monitor", "--raw",
                    "--format=s16le", "--rate=48000", "--channels=1",
                    "--latency-msec=10",
                ],
                stdout=subprocess.PIPE,
                bufsize=0,
            )
        except FileNotFoundError as e:
            self.close()
            raise SinkError("parec not found (install pulseaudio-utils)") from e
        except BaseException:
            self.close()
            raise

    def read_frame(self) -> bytes:
        assert self.proc is not None and self.proc.stdout is not None
        buf = bytearray()
        fd = self.proc.stdout.fileno()
        while len(buf) < FRAME_BYTES:
            if self.proc.poll() is not None:
                raise SinkError("parec exited unexpectedly")
            chunk = os.read(fd, FRAME_BYTES - len(buf))
            if not chunk:
                raise SinkError("parec closed its output (module unloaded?)")
            buf += chunk
        return bytes(buf)

    def close(self) -> None:
        if self.proc is not None:
            if self.proc.stdout:
                try:
                    self.proc.stdout.close()
                except OSError:
                    pass
            if self.proc.poll() is None:
                self.proc.terminate()
                try:
                    self.proc.wait(2)
                except subprocess.TimeoutExpired:
                    self.proc.kill()
            self.proc = None
        if self.module_id:
            try:
                _pactl_sink("unload-module", self.module_id)
            except SinkError:
                pass
            self.module_id = None


class PwSink:
    def __init__(self) -> None:
        self.impl = NullSinkBackend()

    def open(self) -> None:
        self.impl.open()

    def read_frame(self) -> bytes:
        return self.impl.read_frame()

    def close(self) -> None:
        self.impl.close()

    def __enter__(self) -> "PwSink":
        self.open()
        return self

    def __exit__(self, *exc) -> None:
        self.close()
