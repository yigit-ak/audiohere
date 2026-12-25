"""USB mode: forward the phone's localhost port to the receiver with `adb reverse`."""
from __future__ import annotations

import os
import shutil
import subprocess
from pathlib import Path


class UsbError(Exception):
    pass


def find_adb() -> str:
    """adb from PATH, else from the Android SDK."""
    found = shutil.which("adb")
    if found:
        return found
    roots = [os.environ.get("ANDROID_HOME"), os.environ.get("ANDROID_SDK_ROOT"),
             Path.home() / "Android" / "Sdk"]
    for root in filter(None, roots):
        adb = Path(root) / "platform-tools" / "adb"
        if adb.is_file():
            return str(adb)
    raise UsbError("adb not found; install the Android platform tools and add adb to PATH")


def _run(adb: str, *args: str) -> str:
    try:
        res = subprocess.run([adb, *args], capture_output=True, text=True, timeout=30)
    except (OSError, subprocess.TimeoutExpired) as e:
        raise UsbError(f"adb {' '.join(args)} failed: {e}") from e
    if res.returncode != 0:
        raise UsbError(f"adb {' '.join(args)} failed: {res.stderr.strip() or res.stdout.strip()}")
    return res.stdout


def ready_devices(adb: str) -> list[str]:
    """Serials of the attached devices that have authorised this computer."""
    rows = (line.split() for line in _run(adb, "devices").splitlines()[1:])
    return [row[0] for row in rows if len(row) >= 2 and row[1] == "device"]


def remove_reverse(adb: str, serials: list[str], port: int) -> None:
    for serial in serials:
        try:
            _run(adb, "-s", serial, "reverse", "--remove", f"tcp:{port}")
        except UsbError:
            pass  # unplugged: the forwarding went away with the connection


def add_reverse(adb: str, port: int, serial: str | None = None) -> list[str]:
    """Forward `port` on one device, or on every ready device. Returns the serials set up."""
    serial = serial or os.environ.get("ANDROID_SERIAL")
    serials = [serial] if serial else ready_devices(adb)
    if not serials:
        raise UsbError("no device ready; connect the phone, enable USB debugging and accept the prompt")
    done: list[str] = []
    errors: list[str] = []
    for s in serials:
        try:
            _run(adb, "-s", s, "reverse", f"tcp:{port}", f"tcp:{port}")
            done.append(s)
        except UsbError as e:
            errors.append(str(e))
    if not done:
        raise UsbError("; ".join(errors))
    return done
