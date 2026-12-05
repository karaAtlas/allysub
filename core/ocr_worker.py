import time
from difflib import SequenceMatcher

import cv2
import mss
import numpy as np
from PyQt6.QtCore import QObject, pyqtSignal
from rapidocr_onnxruntime import RapidOCR

from core.translator import translate_text


class OCRWorker(QObject):
    translation_ready = pyqtSignal(str, str, str)
    clear_overlay = pyqtSignal()
    status_changed = pyqtSignal(str)
    finished = pyqtSignal()

    def __init__(
        self,
        region: tuple[int, int, int, int],
        source_lang: str,
        engine: str = "auto",
        interval_ms: int = 800,
    ) -> None:
        super().__init__()
        self.region = region
        self.source_lang = source_lang
        self.engine = engine
        self.interval_sec = max(0.2, interval_ms / 1000.0)
        self._running = True

    def stop(self) -> None:
        self._running = False

    def _preprocess(self, frame: np.ndarray) -> np.ndarray:
        gray = cv2.cvtColor(frame, cv2.COLOR_BGRA2GRAY)
        _, thresh = cv2.threshold(gray, 180, 255, cv2.THRESH_BINARY)
        return thresh

    def run(self) -> None:
        self.status_changed.emit("OCR motoru başlatılıyor...")
        ocr = RapidOCR()
        previous_text = ""
        previous_gray = None

        with mss.mss() as sct:
            monitor = sct.monitors[1]
            x, y, w, h = self.region
            if w > 0 and h > 0:
                capture_area = {"left": x, "top": y, "width": w, "height": h}
            else:
                capture_area = monitor

            self.status_changed.emit("Ekran takibi aktif.")

            while self._running:
                start_t = time.perf_counter()
                try:
                    raw = np.array(sct.grab(capture_area))
                    gray = cv2.cvtColor(raw, cv2.COLOR_BGRA2GRAY)

                    # Kare farkı kontrolü (gereksiz OCR taramasını önler)
                    if previous_gray is not None and previous_gray.shape == gray.shape:
                        diff = np.mean(cv2.absdiff(previous_gray, gray))
                        if diff < 1.5:
                            time.sleep(self.interval_sec)
                            continue
                    previous_gray = gray

                    processed = self._preprocess(raw)
                    result, _ = ocr(processed)

                    if result:
                        lines = [item[1] for item in result if item[1].strip()]
                        text = " ".join(lines).strip()
                    else:
                        text = ""

                    normalized = " ".join(text.lower().split())
                    similarity = SequenceMatcher(None, normalized, previous_text).ratio()

                    if text and similarity < 0.85:
                        translated = translate_text(
                            text, self.source_lang, engine=self.engine
                        )
                        if translated:
                            self.translation_ready.emit("Ekran OCR", text, translated)
                        previous_text = normalized
                    elif not normalized and previous_text:
                        self.clear_overlay.emit()
                        previous_text = ""

                except Exception as exc:
                    self.status_changed.emit(f"OCR Hatası: {exc}")

                elapsed = time.perf_counter() - start_t
                sleep_time = self.interval_sec - elapsed
                if sleep_time > 0:
                    time.sleep(sleep_time)

        self.status_changed.emit("Ekran takibi durduruldu.")
        self.finished.emit()