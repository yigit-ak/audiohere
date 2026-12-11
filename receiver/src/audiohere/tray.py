"""System tray icon (optional; needs PySide6). Import only from the `tray` subcommand."""
from __future__ import annotations

import asyncio
import logging
import signal
import tempfile
import threading
from pathlib import Path

from .config import Config
from .pwsink import PwSink, SinkError
from .pwsource import PwSource
from .server import Receiver, ServerState

log = logging.getLogger("audiohere")
ASSETS = Path(__file__).parent / "assets"


def tray_view(state: ServerState) -> tuple[str, str]:
    """Map server state to (icon name, tooltip). Pure, no Qt."""
    if not state.connected:
        return "off", "Audio Here: waiting"
    label = f"Speaker: {state.device}" if state.mode == "speaker" else (state.device or "phone")
    text = f"Audio Here: {label} · buf {state.buf_ms} ms · lost {state.lost}"
    if state.pc_muted:
        return "muted", text + " · PC muted"
    return "on", text


def main(cfg: Config, token: str, no_speaker: bool = False) -> int:
    from PySide6.QtCore import QObject, QTimer, Signal
    from PySide6.QtGui import QAction, QIcon, QPixmap
    from PySide6.QtWidgets import (QApplication, QDialog, QLabel, QMenu, QSystemTrayIcon,
                                   QVBoxLayout)

    from .pairing import pairing_uri, primary_ipv4, qr_png, start_mdns, stop_mdns

    class Bridge(QObject):
        changed = Signal(object)

    app = QApplication([])
    app.setQuitOnLastWindowClosed(False)
    app.setDesktopFileName("audiohere")

    src = PwSource(cfg.backend)
    src.open()
    sink = None
    if not no_speaker:
        sink = PwSink()
        try:
            sink.open()
        except SinkError as e:
            log.warning("speaker mode disabled: %s", e)
            sink = None
    mdns = start_mdns(cfg, speaker=sink is not None)
    rx = Receiver(cfg, token, src, sink)
    bridge = Bridge()
    rx.add_listener(bridge.changed.emit)  # emit is thread-safe (queued to the Qt thread)
    thread = threading.Thread(target=lambda: asyncio.run(rx.run()), name="server", daemon=True)
    thread.start()

    icons = {n: QIcon(str(ASSETS / f"audiohere-{n}.svg")) for n in ("on", "off", "muted")}
    tray = QSystemTrayIcon(icons["off"])
    if not QSystemTrayIcon.isSystemTrayAvailable():
        log.warning("no system tray available; running headless")

    menu = QMenu()
    status = QAction("Audio Here: waiting")
    status.setEnabled(False)
    mute = QAction("Mute")
    mute.setCheckable(True)
    qr_act = QAction("Show pairing QR")
    quit_act = QAction("Quit")
    for a in (status, mute, qr_act):
        menu.addAction(a)
    menu.addSeparator()
    menu.addAction(quit_act)
    tray.setContextMenu(menu)

    def on_state(st: ServerState) -> None:
        icon, tip = tray_view(st)
        tray.setIcon(icons[icon])
        tray.setToolTip(tip)
        status.setText(tip)
        mute.blockSignals(True)
        mute.setChecked(st.pc_muted)
        mute.blockSignals(False)

    bridge.changed.connect(on_state)
    on_state(rx.state())

    def set_mute(on: bool) -> None:
        rx.set_pc_mute(on)  # thread-safe; schedules onto the server loop itself

    mute.toggled.connect(set_mute)
    tray.activated.connect(
        lambda reason: mute.toggle() if reason == QSystemTrayIcon.ActivationReason.Trigger else None)

    dialogs: list[QDialog] = []

    def show_qr() -> None:
        uri = pairing_uri(cfg, token, primary_ipv4())
        with tempfile.TemporaryDirectory() as d:
            p = Path(d) / "qr.png"
            qr_png(uri, p)
            pm = QPixmap(str(p))
        dlg = QDialog()
        dlg.setWindowTitle("Audio Here pairing")
        lay = QVBoxLayout(dlg)
        img = QLabel()
        img.setPixmap(pm)
        txt = QLabel(uri)
        txt.setTextInteractionFlags(txt.textInteractionFlags().TextSelectableByMouse)
        lay.addWidget(img)
        lay.addWidget(txt)
        dialogs.append(dlg)
        dlg.show()

    qr_act.triggered.connect(show_qr)

    def quit_() -> None:
        rx.stop()
        thread.join(timeout=5)
        stop_mdns(mdns)
        src.close()
        if sink is not None:
            sink.close()
        tray.hide()
        app.quit()

    quit_act.triggered.connect(quit_)
    signal.signal(signal.SIGINT, lambda *_: quit_())
    signal.signal(signal.SIGTERM, lambda *_: quit_())
    pump = QTimer()
    pump.start(200)  # lets Python run signal handlers
    pump.timeout.connect(lambda: None)

    tray.show()
    return app.exec()
