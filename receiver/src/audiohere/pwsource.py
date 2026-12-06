from __future__ import annotations

import fcntl
import json
import os
import stat
import subprocess
import time
from pathlib import Path

F_SETPIPE_SZ = getattr(fcntl, "F_SETPIPE_SZ", 1031)
SOURCE_NAME = "audiohere_mic"


class SourceError(Exception):
    """Fatal virtual-source problem; message is user-facing."""


def _pactl(*args: str) -> str:
    try:
        r = subprocess.run(["pactl", *args], capture_output=True, text=True)
    except FileNotFoundError as e:
        raise SourceError("pactl not found (install pulseaudio-utils / pipewire-pulseaudio)") from e
    if r.returncode != 0:
        raise SourceError(f"pactl {' '.join(args[:2])} failed: {r.stderr.strip()}")
    return r.stdout


def fifo_path() -> Path:
    d = os.environ.get("XDG_RUNTIME_DIR")
    if not d:
        raise SourceError("XDG_RUNTIME_DIR is not set")
    return Path(d) / "audiohere.fifo"


class PipeSourceBackend:
    def __init__(self) -> None:
        self.module_id: str | None = None
        self.fd: int | None = None
        self.path: Path | None = None

    def _cleanup_stale(self) -> None:
        try:
            mods = json.loads(_pactl("-f", "json", "list", "modules"))
        except ValueError:
            return
        for m in mods:
            if f"source_name={SOURCE_NAME}" in str(m.get("argument", "")):
                try:
                    _pactl("unload-module", str(m.get("index", m.get("id"))))
                except SourceError:
                    pass

    def open(self) -> None:
        self.path = fifo_path()
        self._cleanup_stale()
        try:
            st = os.lstat(self.path)
            if not stat.S_ISFIFO(st.st_mode):
                os.unlink(self.path)
        except FileNotFoundError:
            pass
        out = _pactl(
            "load-module", "module-pipe-source", f"source_name={SOURCE_NAME}",
            f"file={self.path}", "format=s16le", "rate=48000", "channels=1",
            'source_properties=device.description="Audio Here Mic"',
        )
        self.module_id = out.strip()
        try:
            deadline = time.monotonic() + 2.0
            while True:
                try:
                    self.fd = os.open(self.path, os.O_WRONLY | os.O_NONBLOCK)
                    break
                except OSError:  # ENOENT or ENXIO (no reader yet)
                    if time.monotonic() > deadline:
                        raise SourceError(f"timed out waiting for FIFO {self.path}")
                    time.sleep(0.02)
            os.set_blocking(self.fd, True)
            try:
                fcntl.fcntl(self.fd, F_SETPIPE_SZ, 4096)
            except OSError:
                pass
        except BaseException:
            self.close()
            raise

    def write(self, frame: bytes) -> None:
        assert self.fd is not None
        mv = memoryview(frame)
        try:
            while mv:
                n = os.write(self.fd, mv)
                mv = mv[n:]
        except BrokenPipeError as e:
            raise SourceError("virtual source pipe closed (module unloaded?)") from e

    def close(self) -> None:
        if self.fd is not None:
            try:
                os.close(self.fd)
            except OSError:
                pass
            self.fd = None
        if self.module_id:
            try:
                _pactl("unload-module", self.module_id)
            except SourceError:
                pass
            self.module_id = None


class LoopbackBackend:
    def __init__(self) -> None:
        self.procs: list[subprocess.Popen] = []

    def open(self) -> None:
        try:
            loop = subprocess.Popen([
                "pw-loopback", "-n", "audiohere",
                "--capture-props=media.class=Audio/Sink node.name=audiohere_mic_sink audio.channels=1",
                "--playback-props=media.class=Audio/Source node.name=audiohere_mic "
                'node.description="Audio Here Mic" audio.channels=1',
            ], stderr=subprocess.PIPE)
            self.procs.append(loop)
            time.sleep(0.5)
            if loop.poll() is not None:
                raise SourceError(f"pw-loopback exited: {loop.stderr.read().decode().strip()}")
            cat = subprocess.Popen([
                "pw-cat", "--playback", "--target", "audiohere_mic_sink", "--rate", "48000",
                "--channels", "1", "--format", "s16", "--latency", "20ms", "-",
            ], stdin=subprocess.PIPE)
            self.procs.append(cat)
        except FileNotFoundError as e:
            self.close()
            raise SourceError(f"{e.filename} not found") from e
        except BaseException:
            self.close()
            raise

    def write(self, frame: bytes) -> None:
        stdin = self.procs[-1].stdin
        try:
            stdin.write(frame)
            stdin.flush()
        except (BrokenPipeError, ValueError) as e:
            raise SourceError("pw-cat pipe closed") from e

    def close(self) -> None:
        for p in reversed(self.procs):
            if p.stdin:
                try:
                    p.stdin.close()
                except OSError:
                    pass
            if p.poll() is None:
                p.terminate()
                try:
                    p.wait(2)
                except subprocess.TimeoutExpired:
                    p.kill()
        self.procs.clear()


class PwSource:
    def __init__(self, backend: str = "pipe") -> None:
        self.impl = LoopbackBackend() if backend == "loopback" else PipeSourceBackend()
        self._next: float | None = None

    def _pace(self, nbytes: int) -> None:
        # The pipe reader drains faster than real time, so keep our own clock.
        now = time.monotonic()
        if self._next is None or now - self._next > 0.05:
            self._next = now
        elif self._next > now:
            time.sleep(self._next - now)
        self._next += nbytes / 2 / 48000

    def open(self) -> None:
        self.impl.open()

    def write(self, frame: bytes) -> None:
        self._pace(len(frame))
        self.impl.write(frame)

    def close(self) -> None:
        self.impl.close()

    def __enter__(self) -> "PwSource":
        self.open()
        return self

    def __exit__(self, *exc) -> None:
        self.close()
