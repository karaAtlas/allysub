import subprocess
from pathlib import Path

import psutil
from PyQt6.QtCore import Qt, QTimer, pyqtSignal
from PyQt6.QtGui import QColor, QFontDatabase
from PyQt6.QtWidgets import (
    QCheckBox,
    QColorDialog,
    QComboBox,
    QFileDialog,
    QFrame,
    QHBoxLayout,
    QInputDialog,
    QLabel,
    QLineEdit,
    QMainWindow,
    QPushButton,
    QSpinBox,
    QTextEdit,
    QVBoxLayout,
    QWidget,
)

from core.config import APP_VERSION, DEFAULT_PROFILE, load_config, save_config
from core.translator import clear_cache
from ui.overlay import SubtitleOverlay
from ui.region_selector import RegionSelector

SUPPORTED_LANGUAGES = {
    "İngilizce": "en",
    "Japonca": "ja",
    "Korece": "ko",
    "Almanca": "de",
    "Fransızca": "fr",
    "İspanyolca": "es",
    "Rusça": "ru",
}

SUPPORTED_ENGINES = {
    "Otomatik (Google + NLLB)": "auto",
    "Çevrimiçi (Google)": "google",
    "Çevrimdışı (NLLB-200)": "nllb",
}

AVAILABLE_HOTKEYS = [
    "F1", "F2", "F3", "F4", "F5", "F6",
    "F7", "F8", "F9", "F10", "F11", "F12",
    "Insert", "Pause",
]

IGNORED_EXE_KEYWORDS = (
    "unins",
    "setup",
    "install",
    "redist",
    "vcredist",
    "dxsetup",
    "crash",
    "report",
    "updater",
    "bootstrap",
    "helper",
    "ue4prereq",
    "easyanticheat",
    "battleye",
)


class MainWindow(QMainWindow):
    start_ocr_requested = pyqtSignal(tuple, str, str, int)
    stop_ocr_requested = pyqtSignal()
    start_audio_requested = pyqtSignal(str, str)
    stop_audio_requested = pyqtSignal()
    hotkeys_updated = pyqtSignal(str, str)

    def __init__(self) -> None:
        super().__init__()
        self.setWindowTitle(f"AllySub v{APP_VERSION} - Ocr ile Altyazı Çevirisi")
        self.resize(920, 700)
        self.setMinimumSize(780, 580)

        self.ocr_running = False
        self.audio_running = False
        self.auto_started_ocr = False
        self.font_color = "#FFFFFF"
        self.profiles_data: dict = {}
        self.scanned_games: list[str] = []

        self.overlay = SubtitleOverlay()
        self.region_selector = RegionSelector()
        self.region_selector.region_selected.connect(self._apply_selected_region)

        self._apply_theme()
        self._build_ui()
        self._load_settings()

        self.process_timer = QTimer(self)
        self.process_timer.timeout.connect(self._check_running_games)
        self.process_timer.start(3000)

    def _apply_theme(self) -> None:
        self.setStyleSheet(
            """
            QMainWindow, QWidget {
                background-color: #0F172A;
                color: #F8FAFC;
                font-family: "Segoe UI";
                font-size: 10pt;
            }
            QFrame#Card {
                background-color: #1E293B;
                border: 1px solid #334155;
                border-radius: 10px;
            }
            QLabel#Muted {
                color: #94A3B8;
                font-size: 9pt;
            }
            QLabel#SectionTitle {
                font-weight: bold;
                font-size: 10pt;
            }
            QLineEdit, QComboBox, QSpinBox, QTextEdit {
                background-color: #0B1120;
                color: #F8FAFC;
                border: 1px solid #334155;
                border-radius: 6px;
                padding: 6px 8px;
            }
            QLineEdit:focus, QTextEdit:focus {
                border: 1px solid #3B82F6;
            }
            QPushButton#AccentBtn {
                background-color: #3B82F6;
                color: #FFFFFF;
                border: none;
                border-radius: 6px;
                padding: 8px 16px;
                font-weight: bold;
            }
            QPushButton#AccentBtn:hover {
                background-color: #2563EB;
            }
            QPushButton#SecondaryBtn {
                background-color: #334155;
                color: #F8FAFC;
                border: none;
                border-radius: 6px;
                padding: 8px 14px;
            }
            QPushButton#SecondaryBtn:hover {
                background-color: #475569;
            }
            """
        )

    def _build_ui(self) -> None:
        central = QWidget()
        self.setCentralWidget(central)
        main_layout = QVBoxLayout(central)
        main_layout.setContentsMargins(16, 16, 16, 10)
        main_layout.setSpacing(10)

        # --- PROFİL ÇUBUĞU ---
        profile_row = QHBoxLayout()
        profile_row.addWidget(QLabel("Oyun Profili:"))
        self.profile_combo = QComboBox()
        self.profile_combo.currentTextChanged.connect(self._on_profile_changed)
        profile_row.addWidget(self.profile_combo, stretch=1)

        new_prof_btn = QPushButton("Yeni")
        new_prof_btn.setObjectName("SecondaryBtn")
        new_prof_btn.clicked.connect(self._create_profile)
        profile_row.addWidget(new_prof_btn)

        save_prof_btn = QPushButton("Profili Kaydet")
        save_prof_btn.setObjectName("SecondaryBtn")
        save_prof_btn.clicked.connect(self.save_settings)
        profile_row.addWidget(save_prof_btn)

        del_prof_btn = QPushButton("Sil")
        del_prof_btn.setObjectName("SecondaryBtn")
        del_prof_btn.clicked.connect(self._delete_profile)
        profile_row.addWidget(del_prof_btn)

        tray_btn = QPushButton("Saat Yanına Küçült")
        tray_btn.setObjectName("SecondaryBtn")
        tray_btn.clicked.connect(self.hide)
        profile_row.addWidget(tray_btn)

        main_layout.addLayout(profile_row)

        # --- OYUN KLASÖRÜ TARAMA & TEK OYUN EXE SATIRI ---
        games_card = QFrame()
        games_card.setObjectName("Card")
        games_layout = QVBoxLayout(games_card)
        games_layout.setContentsMargins(14, 10, 14, 10)
        games_layout.setSpacing(8)

        dir_row = QHBoxLayout()
        dir_row.addWidget(QLabel("Oyunlar Klasörü:"))
        self.games_dir_input = QLineEdit()
        self.games_dir_input.setReadOnly(True)
        self.games_dir_input.setPlaceholderText(
            "Örn: D:\\Oyunlar veya C:\\Program Files (x86)\\Steam\\steamapps\\common"
        )
        dir_row.addWidget(self.games_dir_input, stretch=1)

        scan_dir_btn = QPushButton("Klasör Seç ve Tara")
        scan_dir_btn.setObjectName("AccentBtn")
        scan_dir_btn.clicked.connect(self._select_and_scan_games_dir)
        dir_row.addWidget(scan_dir_btn)

        self.auto_detect_cb = QCheckBox("Oyun açılınca otomatik başlat")
        self.auto_detect_cb.setChecked(True)
        dir_row.addWidget(self.auto_detect_cb)
        games_layout.addLayout(dir_row)

        exe_row = QHBoxLayout()
        exe_row.addWidget(QLabel("Profil Oyunu (.exe):"))
        self.exe_input = QLineEdit()
        self.exe_input.setReadOnly(True)
        self.exe_input.setPlaceholderText("İsteğe bağlı: Bu profile özel .exe seçin...")
        exe_row.addWidget(self.exe_input, stretch=1)

        browse_exe_btn = QPushButton("Gözat (.exe)")
        browse_exe_btn.setObjectName("SecondaryBtn")
        browse_exe_btn.clicked.connect(self._select_game_exe)
        exe_row.addWidget(browse_exe_btn)

        launch_exe_btn = QPushButton("Oyunu Başlat")
        launch_exe_btn.setObjectName("SecondaryBtn")
        launch_exe_btn.clicked.connect(self._launch_game)
        exe_row.addWidget(launch_exe_btn)
        games_layout.addLayout(exe_row)

        main_layout.addWidget(games_card)

        # --- ÜST KART: Dil, Motor ve Otomatik Başlatma ---
        top_card = QFrame()
        top_card.setObjectName("Card")
        top_layout = QHBoxLayout(top_card)
        top_layout.setContentsMargins(14, 12, 14, 12)

        top_layout.addWidget(QLabel("Dil:"))
        self.lang_combo = QComboBox()
        self.lang_combo.addItems(SUPPORTED_LANGUAGES.keys())
        top_layout.addWidget(self.lang_combo)

        top_layout.addSpacing(10)
        top_layout.addWidget(QLabel("Motor:"))
        self.engine_combo = QComboBox()
        self.engine_combo.addItems(SUPPORTED_ENGINES.keys())
        top_layout.addWidget(self.engine_combo)

        top_layout.addStretch()

        self.ocr_btn = QPushButton("Ekran Takibini Başlat")
        self.ocr_btn.setObjectName("AccentBtn")
        self.ocr_btn.clicked.connect(self._toggle_ocr)
        top_layout.addWidget(self.ocr_btn)

        self.audio_btn = QPushButton("Oyun Sesini Dinle")
        self.audio_btn.setObjectName("SecondaryBtn")
        self.audio_btn.clicked.connect(self._toggle_audio)
        top_layout.addWidget(self.audio_btn)

        main_layout.addWidget(top_card)

        # --- ORTA KART: OCR Bölge, Görünüm ve Kısayollar ---
        mid_card = QFrame()
        mid_card.setObjectName("Card")
        mid_layout = QVBoxLayout(mid_card)
        mid_layout.setContentsMargins(14, 12, 14, 12)
        mid_layout.setSpacing(8)

        hint = QLabel("OCR Yakalama Alanı (0, 0, 0, 0 = tüm ekranı otomatik tara)")
        hint.setObjectName("Muted")
        mid_layout.addWidget(hint)

        region_row = QHBoxLayout()
        self.x_input = self._create_coord_input("0")
        self.y_input = self._create_coord_input("0")
        self.w_input = self._create_coord_input("0")
        self.h_input = self._create_coord_input("0")

        for label_text, widget in (
            ("X:", self.x_input),
            ("Y:", self.y_input),
            ("Genişlik:", self.w_input),
            ("Yükseklik:", self.h_input),
        ):
            region_row.addWidget(QLabel(label_text))
            region_row.addWidget(widget)

        select_region_btn = QPushButton("Ekrandan Seç")
        select_region_btn.setObjectName("SecondaryBtn")
        select_region_btn.clicked.connect(self._open_region_selector)
        region_row.addWidget(select_region_btn)

        region_row.addStretch()
        mid_layout.addLayout(region_row)

        style_row = QHBoxLayout()
        style_row.addWidget(QLabel("Yazı Tipi:"))
        self.font_combo = QComboBox()
        self.font_combo.addItems(QFontDatabase.families())
        self.font_combo.setCurrentText("Segoe UI")
        self.font_combo.currentTextChanged.connect(self._update_overlay_style)
        style_row.addWidget(self.font_combo)

        style_row.addWidget(QLabel("Boyut:"))
        self.size_spin = QSpinBox()
        self.size_spin.setRange(12, 48)
        self.size_spin.setValue(22)
        self.size_spin.valueChanged.connect(self._update_overlay_style)
        style_row.addWidget(self.size_spin)

        self.color_btn = QPushButton("Yazı Rengi")
        self.color_btn.setObjectName("SecondaryBtn")
        self.color_btn.clicked.connect(self._pick_font_color)
        style_row.addWidget(self.color_btn)

        style_row.addSpacing(8)
        style_row.addWidget(QLabel("Tarama (ms):"))
        self.interval_spin = QSpinBox()
        self.interval_spin.setRange(200, 3000)
        self.interval_spin.setSingleStep(100)
        self.interval_spin.setValue(800)
        style_row.addWidget(self.interval_spin)

        style_row.addStretch()

        clear_cache_btn = QPushButton("Önbelleği Temizle")
        clear_cache_btn.setObjectName("SecondaryBtn")
        clear_cache_btn.clicked.connect(self._on_clear_cache)
        style_row.addWidget(clear_cache_btn)

        mid_layout.addLayout(style_row)

        hotkey_row = QHBoxLayout()
        hotkey_row.addWidget(QLabel("OCR Başlat/Durdur Kısayolu:"))
        self.hotkey_ocr_combo = QComboBox()
        self.hotkey_ocr_combo.addItems(AVAILABLE_HOTKEYS)
        self.hotkey_ocr_combo.currentTextChanged.connect(self._on_hotkey_changed)
        hotkey_row.addWidget(self.hotkey_ocr_combo)

        hotkey_row.addSpacing(14)
        hotkey_row.addWidget(QLabel("Altyazı Gizle/Göster Kısayolu:"))
        self.hotkey_overlay_combo = QComboBox()
        self.hotkey_overlay_combo.addItems(AVAILABLE_HOTKEYS)
        self.hotkey_overlay_combo.currentTextChanged.connect(self._on_hotkey_changed)
        hotkey_row.addWidget(self.hotkey_overlay_combo)

        hotkey_row.addStretch()
        mid_layout.addLayout(hotkey_row)

        main_layout.addWidget(mid_card)

        # --- CANLI ÇEVİRİ AKIŞI ---
        log_title = QLabel("Canlı Çeviri Geçmişi")
        log_title.setObjectName("SectionTitle")
        main_layout.addWidget(log_title)

        self.log_output = QTextEdit()
        self.log_output.setReadOnly(True)
        self.log_output.setPlaceholderText(
            "Ekran takibi veya ses dinleme başlatıldığında çeviriler otomatik olarak burada ve oyun üzerinde görünecek."
        )
        main_layout.addWidget(self.log_output, stretch=1)

        # --- DURUM ÇUBUĞU ---
        self.status_label = QLabel(f"Hazır (v{APP_VERSION}).")
        self.status_label.setObjectName("Muted")
        main_layout.addWidget(self.status_label)

    def _create_coord_input(self, default: str) -> QLineEdit:
        edit = QLineEdit(default)
        edit.setFixedWidth(68)
        edit.setAlignment(Qt.AlignmentFlag.AlignCenter)
        return edit

    def _selected_lang_code(self) -> str:
        return SUPPORTED_LANGUAGES[self.lang_combo.currentText()]

    def _selected_engine_code(self) -> str:
        return SUPPORTED_ENGINES[self.engine_combo.currentText()]

    def _select_and_scan_games_dir(self) -> None:
        folder = QFileDialog.getExistingDirectory(self, "Oyunların Kurulu Olduğu Klasörü Seç")
        if not folder:
            return
        self.games_dir_input.setText(folder)
        self.set_status("Oyun klasörü taranıyor...")

        found_exes: set[str] = set()
        root_path = Path(folder)
        for exe_file in root_path.rglob("*.exe"):
            name_lower = exe_file.name.lower()
            if any(bad in name_lower for bad in IGNORED_EXE_KEYWORDS):
                continue
            found_exes.add(name_lower)

        self.scanned_games = sorted(found_exes)
        self.save_settings()
        self.set_status(
            f"Tarama tamamlandı: {len(self.scanned_games)} oyun .exe dosyası algılama listesine eklendi."
        )

    def _select_game_exe(self) -> None:
        file_path, _ = QFileDialog.getOpenFileName(
            self, "Oyun .exe Dosyasını Seç", "", "Uygulamalar (*.exe)"
        )
        if file_path:
            self.exe_input.setText(file_path)
            self.save_settings()
            self.set_status(f"Oyun seçildi: {Path(file_path).name}")

    def _launch_game(self) -> None:
        exe_path = self.exe_input.text().strip()
        if not exe_path or not Path(exe_path).exists():
            self.set_status("Hata: Geçerli bir oyun .exe dosyası seçilmedi.")
            return
        try:
            subprocess.Popen([exe_path], cwd=str(Path(exe_path).parent))
            self.set_status(f"Oyun başlatıldı: {Path(exe_path).name}")
        except Exception as exc:
            self.set_status(f"Oyun başlatılamadı: {exc}")

    def _check_running_games(self) -> None:
        if not self.auto_detect_cb.isChecked():
            return

        running_exes: set[str] = set()
        for proc in psutil.process_iter(["name"]):
            try:
                name = proc.info.get("name")
                if name:
                    running_exes.add(name.lower())
            except (psutil.NoSuchProcess, psutil.AccessDenied):
                continue

        # 1. Önce profillere özel atanmış .exe var mı kontrol et
        matched_profile = None
        for prof_name, prof_data in self.profiles_data.items():
            exe_path = prof_data.get("game_exe", "").strip()
            if exe_path and Path(exe_path).name.lower() in running_exes:
                matched_profile = prof_name
                break

        if matched_profile:
            if self.profile_combo.currentText() != matched_profile:
                self.profile_combo.setCurrentText(matched_profile)
            if not self.ocr_running:
                self.auto_started_ocr = True
                self._toggle_ocr()
                self.set_status(f"Oyun algılandı ({matched_profile}), OCR otomatik başlatıldı.")
            return

        # 2. Taranan oyunlar klasöründen çalışan bir oyun var mı kontrol et
        matched_scanned = next(
            (exe for exe in self.scanned_games if exe in running_exes), None
        )
        if matched_scanned:
            if not self.ocr_running:
                self.auto_started_ocr = True
                self._toggle_ocr()
                self.set_status(f"Oyun algılandı ({matched_scanned}), OCR otomatik başlatıldı.")
            return

        # 3. Oyun kapandıysa otomatik başlatılan OCR'ı durdur
        if self.auto_started_ocr and self.ocr_running:
            self.auto_started_ocr = False
            self._toggle_ocr()
            self.set_status("Oyun kapandı, OCR otomatik durduruldu.")

    def _pick_font_color(self) -> None:
        color = QColorDialog.getColor(
            QColor(self.font_color), self, "Altyazı Rengi Seç"
        )
        if color.isValid():
            self.font_color = color.name()
            self._update_overlay_style()

    def _update_overlay_style(self) -> None:
        self.color_btn.setStyleSheet(
            f"background-color: {self.font_color}; color: #000000; font-weight: bold; border-radius: 6px; padding: 8px 14px;"
        )
        self.overlay.update_appearance(
            self.font_combo.currentText(),
            self.size_spin.value(),
            self.font_color,
        )

    def _open_region_selector(self) -> None:
        self.region_selector.showFullScreen()

    def _apply_selected_region(self, x: int, y: int, w: int, h: int) -> None:
        self.x_input.setText(str(x))
        self.y_input.setText(str(y))
        self.w_input.setText(str(w))
        self.h_input.setText(str(h))
        self.set_status(f"OCR alanı seçildi: {x}, {y}, {w}x{h}")

    def _on_clear_cache(self) -> None:
        clear_cache()
        self.set_status("Çeviri önbelleği temizlendi.")

    def _on_hotkey_changed(self) -> None:
        ocr_key = self.hotkey_ocr_combo.currentText()
        ov_key = self.hotkey_overlay_combo.currentText()
        if ocr_key == ov_key:
            self.set_status("Uyarı: İki kısayol tuşu aynı olamaz.")
            return
        self.hotkeys_updated.emit(ocr_key, ov_key)
        self.set_status(f"Kısayollar güncellendi: OCR={ocr_key}, Altyazı={ov_key}")

    def _apply_profile_data(self, prof: dict) -> None:
        if prof.get("language") in SUPPORTED_LANGUAGES:
            self.lang_combo.setCurrentText(prof["language"])
        if prof.get("engine") in SUPPORTED_ENGINES:
            self.engine_combo.setCurrentText(prof["engine"])
        x, y, w, h = prof.get("region", [0, 0, 0, 0])
        self.x_input.setText(str(x))
        self.y_input.setText(str(y))
        self.w_input.setText(str(w))
        self.h_input.setText(str(h))
        self.interval_spin.setValue(int(prof.get("scan_interval_ms", 800)))
        self.exe_input.setText(prof.get("game_exe", ""))

    def _on_profile_changed(self, name: str) -> None:
        if not name or name not in self.profiles_data:
            return
        self._apply_profile_data(self.profiles_data[name])
        self.set_status(f"Profil yüklendi: {name}")

    def _create_profile(self) -> None:
        name, ok = QInputDialog.getText(self, "Yeni Oyun Profili", "Oyun / Profil Adı:")
        name = name.strip()
        if ok and name:
            if name not in self.profiles_data:
                self.profiles_data[name] = DEFAULT_PROFILE.copy()
                self.profile_combo.addItem(name)
            self.profile_combo.setCurrentText(name)
            self.save_settings()

    def _delete_profile(self) -> None:
        if self.profile_combo.count() <= 1:
            self.set_status("Son profil silinemez.")
            return
        name = self.profile_combo.currentText()
        self.profiles_data.pop(name, None)
        idx = self.profile_combo.currentIndex()
        self.profile_combo.removeItem(idx)
        self.save_settings()

    def toggle_overlay_visibility(self) -> None:
        if self.overlay.isVisible():
            self.overlay.hide()
            self.set_status("Altyazı gizlendi.")
        else:
            self.overlay.show()
            self.set_status("Altyazı gösteriliyor.")

    def _load_settings(self) -> None:
        cfg = load_config()
        self.profiles_data = cfg["profiles"]
        self.scanned_games = cfg.get("scanned_games", [])
        self.games_dir_input.setText(cfg.get("games_dir", ""))
        self.auto_detect_cb.setChecked(bool(cfg.get("auto_detect_games", True)))

        self.profile_combo.blockSignals(True)
        self.profile_combo.clear()
        self.profile_combo.addItems(self.profiles_data.keys())
        self.profile_combo.setCurrentText(cfg["active_profile"])
        self.profile_combo.blockSignals(False)

        self._apply_profile_data(self.profiles_data[cfg["active_profile"]])

        self.font_combo.setCurrentText(cfg.get("font_family", "Segoe UI"))
        self.size_spin.setValue(int(cfg.get("font_size", 22)))
        self.font_color = cfg.get("font_color", "#FFFFFF")
        self._update_overlay_style()

        self.hotkey_ocr_combo.blockSignals(True)
        self.hotkey_overlay_combo.blockSignals(True)
        self.hotkey_ocr_combo.setCurrentText(cfg.get("hotkey_ocr", "F9"))
        self.hotkey_overlay_combo.setCurrentText(cfg.get("hotkey_overlay", "F10"))
        self.hotkey_ocr_combo.blockSignals(False)
        self.hotkey_overlay_combo.blockSignals(False)

    def save_settings(self) -> None:
        try:
            region = [
                int(self.x_input.text() or 0),
                int(self.y_input.text() or 0),
                int(self.w_input.text() or 0),
                int(self.h_input.text() or 0),
            ]
        except ValueError:
            region = [0, 0, 0, 0]

        active = self.profile_combo.currentText() or "Varsayılan"
        self.profiles_data[active] = {
            "language": self.lang_combo.currentText(),
            "engine": self.engine_combo.currentText(),
            "region": region,
            "scan_interval_ms": self.interval_spin.value(),
            "game_exe": self.exe_input.text().strip(),
        }

        save_config(
            {
                "active_profile": active,
                "profiles": self.profiles_data,
                "games_dir": self.games_dir_input.text().strip(),
                "scanned_games": self.scanned_games,
                "auto_detect_games": self.auto_detect_cb.isChecked(),
                "font_family": self.font_combo.currentText(),
                "font_size": self.size_spin.value(),
                "font_color": self.font_color,
                "hotkey_ocr": self.hotkey_ocr_combo.currentText(),
                "hotkey_overlay": self.hotkey_overlay_combo.currentText(),
            }
        )
        self.set_status(f"Ayarlar ve '{active}' profili kaydedildi.")

    def _toggle_ocr(self) -> None:
        if self.ocr_running:
            self.ocr_btn.setEnabled(False)
            self.ocr_btn.setText("Durduruluyor...")
            self.stop_ocr_requested.emit()
            return

        try:
            region = (
                int(self.x_input.text() or 0),
                int(self.y_input.text() or 0),
                int(self.w_input.text() or 0),
                int(self.h_input.text() or 0),
            )
        except ValueError:
            self.set_status("Hata: Koordinatlar tam sayı olmalıdır.")
            return

        self.ocr_running = True
        self.ocr_btn.setText("Ekran Takibini Durdur")
        self.start_ocr_requested.emit(
            region,
            self._selected_lang_code(),
            self._selected_engine_code(),
            self.interval_spin.value(),
        )

    def _toggle_audio(self) -> None:
        if self.audio_running:
            self.audio_btn.setEnabled(False)
            self.audio_btn.setText("Durduruluyor...")
            self.stop_audio_requested.emit()
            return

        self.audio_running = True
        self.audio_btn.setText("Ses Dinlemeyi Durdur")
        self.start_audio_requested.emit(
            self._selected_lang_code(), self._selected_engine_code()
        )

    def on_translation_received(self, source: str, original: str, translated: str) -> None:
        self.log_output.append(
            f"<span style='color:#94A3B8; font-size:9pt;'>[{source}] {original}</span><br>"
            f"<span style='color:#60A5FA; font-weight:bold; font-size:11pt;'>{translated}</span><br>"
        )
        self.overlay.show_subtitle(translated)
        self.set_status("Çeviri güncellendi.")

    def on_ocr_finished(self) -> None:
        self.ocr_running = False
        self.ocr_btn.setEnabled(True)
        self.ocr_btn.setText("Ekran Takibini Başlat")
        self.overlay.hide()

    def on_audio_finished(self) -> None:
        self.audio_running = False
        self.audio_btn.setEnabled(True)
        self.audio_btn.setText("Oyun Sesini Dinle")

    def set_status(self, text: str) -> None:
        self.status_label.setText(text)

    def closeEvent(self, event) -> None:
        self.save_settings()
        event.ignore()
        self.hide()