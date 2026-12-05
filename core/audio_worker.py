import soundcard as sc
from faster_whisper import WhisperModel
from PyQt6.QtCore import QThread, pyqtSignal

from core.translator import translate_text


class AudioWorker(QThread):
    translation_ready = pyqtSignal(str, str, str)
    status_changed = pyqtSignal(str)
    error_occurred = pyqtSignal(str)

    def __init__(
        self, source_lang: str, engine: str, model_size: str = "base"
    ) -> None:
        super().__init__()
        self.source_lang = source_lang
        self.engine = engine
        self.model_size = model_size
        self._running = True

    def stop(self) -> None:
        self._running = False

    def run(self) -> None:
        try:
            self.status_changed.emit("Yerel konuşma modeli (Whisper) yükleniyor...")
            model = WhisperModel(self.model_size, device="cpu", compute_type="int8")

            speaker = sc.default_speaker()
            loopback = sc.get_microphone(id=str(speaker.name), include_loopback=True)
            self.status_changed.emit(f"Oyun sesi dinleniyor: {speaker.name}")

            while self._running:
                samples = loopback.record(samplerate=16000, numframes=16000 * 5, channels=1)
                if not self._running:
                    break

                audio = samples.reshape(-1).astype("float32")
                segments, _ = model.transcribe(
                    audio,
                    language=self.source_lang,
                    beam_size=1,
                    vad_filter=True,
                )
                spoken_text = " ".join(seg.text.strip() for seg in segments).strip()

                if spoken_text:
                    translated = translate_text(
                        spoken_text, self.source_lang, engine=self.engine
                    )
                    if translated:
                        self.translation_ready.emit("Oyun Sesi", spoken_text, translated)

        except Exception as exc:
            self.error_occurred.emit(f"Ses Hatası: {exc}")
        finally:
            self.status_changed.emit("Ses dinleme durduruldu.")