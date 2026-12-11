import os

import pytest

pytest.importorskip("PySide6")
os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

from audiohere.server import ServerState  # noqa: E402
from audiohere.tray import ASSETS, tray_view  # noqa: E402


def st(**kw):
    base = dict(connected=False, device=None, peer_ip=None, pc_muted=False,
                client_muted=False, buf_ms=0, lost=0, late=0, mode=None)
    base.update(kw)
    return ServerState(**base)


def test_disconnected():
    assert tray_view(st()) == ("off", "Audio Here: waiting")


def test_connected():
    icon, tip = tray_view(st(connected=True, device="Pixel", buf_ms=30, lost=2))
    assert icon == "on"
    assert "Pixel" in tip and "buf 30 ms" in tip and "lost 2" in tip


def test_muted():
    assert tray_view(st(connected=True, device="P", pc_muted=True))[0] == "muted"


def test_speaker_label():
    icon, tip = tray_view(st(connected=True, device="PC", mode="speaker", buf_ms=10))
    assert icon == "on"
    assert "Speaker: PC" in tip


def test_assets_exist():
    for n in ("on", "off", "muted"):
        assert (ASSETS / f"audiohere-{n}.svg").is_file()
