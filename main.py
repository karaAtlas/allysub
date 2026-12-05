import sys
from pathlib import Path

from PyQt6.QtCore import QObject, QThread, pyqtSignal
from PyQt6.QtGui import QAction, QIcon
from PyQt6.QtWidgets import QApplication, QMenu, QStyle, QSystemTrayIcon
from pynput import keyboard

from core.audio_worker import AudioWorker
from core.config import APP_VERSION
from core.ocr_worker import OCRWorker
from ui.main_window import MainWindow


class HotkeyBridge(QObject):
    toggle_ocr_signal = pyqtSignal()
    toggle_overlay_signal = pyqtSignal()


class AllySubApp:
    def __init__(self) -> None:
        self.app = QApplication(sys.argv)
        self.app.setQuitOnLastWindowClosed(False)

        self.window = MainWindow()
        self.ocr_thread: QThread | None = None
        self.ocr_worker: OCRWorker | None = None
        self.audio_thread: QThread | None = None
        self.audio_worker: AudioWorker | None = None
        self.hotkey_listener: keyboard.GlobalHotKeys | None = None

        self._setup_tray()
        self._connect_signals()
        self._start_hotkeys(
            self.window.hotkey_ocr_combo.currentText(),
            self.window.hotkey_overlay_combo.currentText(),
        )
        self.window.show()

    def _get_app_icon(self) -> QIcon:
        base_dir = (
            Path(sys.executable).resolve().parent
            if getattr(sys, "frozen", False)
            else Path(__file__).resolve().parent
        )
        icon_path = base_dir / "icon.ico"
        if icon_path.exists():
            return QIcon(str(icon_path))
        return self.app.style().standardIcon(QStyle.StandardPixmap.SP_ComputerIcon)

    def _setup_tray(self) -> None:
        icon = self._get_app_icon()
        self.window.setWindowIcon(icon)

        self.tray = QSystemTrayIcon(icon, self.app)
        self.tray.setToolTip(f"AllySub v{APP_VERSION}")

        menu = QMenu()
        show_action = QAction("Pencereyi Aç", menu)
        show_action.triggered.connect(self._show_window)
        menu.addAction(show_action)

        quit_action = QAction("Çıkış", menu)
        quit_action.triggered.connect(self._quit_app)
        menu.addAction(quit_action)

        self.tray.setContextMenu(menu)
        self.tray.activated.connect(self._on_tray_activated)
        self.tray.show()

    def _on_tray_activated(self, reason: QSystemTrayIcon.ActivationReason) -> None:
        if reason == QSystemTrayIcon.ActivationReason.DoubleClick:
            self._show_window()

    def _show_window(self) -> None:
        self.window.showNormal()
        self.window.activateWindow()

    def _connect_signals(self) -> None:
        self.window.start_ocr_requested.connect(self._start_ocr)
        self.window.stop_ocr_requested.connect(self._stop_ocr)
        self.window.start_audio_requested.connect(self._start_audio)
        self.window.stop_audio_requested.connect(self._stop_audio)
        self.window.hotkeys_updated.connect(self._start_hotkeys)

        self.hotkeys = HotkeyBridge()
        self.hotkeys.toggle_ocr_signal.connect(self.window._toggle_ocr)
        self.hotkeys.toggle_overlay_signal.connect(self.window.toggle_overlay_visibility)

    def _format_pynput_key(self, key_name: str) -> str:
        return f"<{key_name.lower()}>"

    def _start_hotkeys(self, ocr_key: str, overlay_key: str) -> None:
        if self.hotkey_listener is not None:
            self.hotkey_listener.stop()
            self.hotkey_listener = None

        mapping = {
            self._format_pynput_key(ocr_key): self.hotkeys.toggle_ocr_signal.emit,
            self._format_pynput_key(overlay_key): self.hotkeys.toggle_overlay_signal.emit,
        }
        self.hotkey_listener = keyboard.GlobalHotKeys(mapping)
        self.hotkey_listener.start()

    def _start_ocr(self, region: tuple, lang: str, engine: str, interval_ms: int) -> None:
        self.ocr_thread = QThread()
        self.ocr_worker = OCRWorker(region, lang, engine, interval_ms)
        self.ocr_worker.moveToThread(self.ocr_thread)

        self.ocr_thread.started.connect(self.ocr_worker.run)
        self.ocr_worker.translation_ready.connect(self.window.on_translation_received)
        self.ocr_worker.clear_overlay.connect(self.window.overlay.hide)
        self.ocr_worker.status_changed.connect(self.window.set_status)
        self.ocr_worker.finished.connect(self.ocr_thread.quit)
        self.ocr_worker.finished.connect(self.window.on_ocr_finished)
        self.ocr_thread.finished.connect(self.ocr_thread.deleteLater)

        self.ocr_thread.start()

    def _stop_ocr(self) -> None:
        if self.ocr_worker:
            self.ocr_worker.stop()

    def _start_audio(self, lang: str, engine: str) -> None:
        self.audio_thread = QThread()
        self.audio_worker = AudioWorker(lang, engine)
        self.audio_worker.moveToThread(self.audio_thread)

        self.audio_thread.started.connect(self.audio_worker.run)
        self.audio_worker.translation_ready.connect(self.window.on_translation_received)
        self.audio_worker.status_changed.connect(self.window.set_status)
        self.audio_worker.finished.connect(self.audio_thread.quit)
        self.audio_worker.finished.connect(self.window.on_audio_finished)
        self.audio_thread.finished.connect(self.audio_thread.deleteLater)

        self.audio_thread.start()

    def _stop_audio(self) -> None:
        if self.audio_worker:
            self.audio_worker.stop()

    def _quit_app(self) -> None:
        self.window.save_settings()
        if self.hotkey_listener is not None:
            self.hotkey_listener.stop()
        if self.ocr_worker:
            self.ocr_worker.stop()
        if self.audio_worker:
            self.audio_worker.stop()
        self.tray.hide()
        self.app.quit()

    def run(self) -> int:
        return self.app.exec()


if __name__ == "__main__":
    sys.exit(AllySubApp().run())