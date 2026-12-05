import json
import sys
import threading
from collections import OrderedDict
from pathlib import Path

import ctranslate2
import sentencepiece as spm
from deep_translator import GoogleTranslator

_NLLB_LOCK = threading.Lock()
_CACHE_LOCK = threading.Lock()
_TRANSLATOR: ctranslate2.Translator | None = None
_SP_MODEL: spm.SentencePieceProcessor | None = None

MAX_CACHE_SIZE = 1000
CACHE_PATH = Path(__file__).resolve().parent.parent / "translation_cache.json"
_CACHE: OrderedDict[str, str] = OrderedDict()

NLLB_LANG_MAP = {
    "en": "eng_Latn",
    "ja": "jpn_Jpan",
    "ko": "kor_Hang",
    "de": "deu_Latn",
    "fr": "fra_Latn",
    "es": "spa_Latn",
    "ru": "rus_Cyrl",
    "tr": "tur_Latn",
}


def load_cache() -> None:
    if not CACHE_PATH.exists():
        return
    try:
        data = json.loads(CACHE_PATH.read_text(encoding="utf-8"))
        if isinstance(data, dict):
            with _CACHE_LOCK:
                _CACHE.clear()
                for k, v in list(data.items())[-MAX_CACHE_SIZE:]:
                    _CACHE[str(k)] = str(v)
    except Exception:
        pass


def save_cache() -> None:
    try:
        with _CACHE_LOCK:
            snapshot = dict(_CACHE)
        CACHE_PATH.write_text(
            json.dumps(snapshot, ensure_ascii=False, indent=2),
            encoding="utf-8",
        )
    except Exception:
        pass


def clear_cache() -> None:
    with _CACHE_LOCK:
        _CACHE.clear()
    try:
        if CACHE_PATH.exists():
            CACHE_PATH.unlink()
    except Exception:
        pass


def _make_cache_key(
    cleaned: str, source_lang: str, target_lang: str, engine: str
) -> str:
    return f"{engine}|{source_lang}|{target_lang}|{cleaned}"


def _get_nllb_dir() -> Path:
    if getattr(sys, "frozen", False) and hasattr(sys, "_MEIPASS"):
        base_dir = Path(sys._MEIPASS)
    else:
        base_dir = Path(__file__).resolve().parent.parent
    return base_dir / "models" / "nllb"


def _init_nllb() -> tuple[ctranslate2.Translator, spm.SentencePieceProcessor]:
    global _TRANSLATOR, _SP_MODEL
    if _TRANSLATOR is not None and _SP_MODEL is not None:
        return _TRANSLATOR, _SP_MODEL

    with _NLLB_LOCK:
        if _TRANSLATOR is None or _SP_MODEL is None:
            model_dir = _get_nllb_dir()
            if not model_dir.exists():
                raise FileNotFoundError(f"NLLB modeli bulunamadı: {model_dir}")

            _TRANSLATOR = ctranslate2.Translator(
                str(model_dir),
                device="cpu",
                compute_type="int8",
            )
            sp_path = model_dir / "sentencepiece.bpe.model"
            _SP_MODEL = spm.SentencePieceProcessor(model_file=str(sp_path))

    return _TRANSLATOR, _SP_MODEL


def _translate_nllb(text: str, source_lang: str, target_lang: str = "tr") -> str:
    translator, sp = _init_nllb()
    src_code = NLLB_LANG_MAP.get(source_lang, "eng_Latn")
    tgt_code = NLLB_LANG_MAP.get(target_lang, "tur_Latn")

    tokens = sp.encode(text, out_type=str)
    source_tokens = [src_code] + tokens + ["</s>"]

    results = translator.translate_batch(
        [source_tokens],
        target_prefix=[[tgt_code]],
        beam_size=1,
        max_decoding_length=256,
    )

    output_tokens = results[0].hypotheses[0]
    if output_tokens and output_tokens[0] == tgt_code:
        output_tokens = output_tokens[1:]

    return sp.decode(output_tokens).strip()


def _perform_translation(
    cleaned: str, source_lang: str, target_lang: str, engine: str
) -> str:
    if engine == "nllb":
        return _translate_nllb(cleaned, source_lang, target_lang)

    if engine == "google":
        return GoogleTranslator(source=source_lang, target=target_lang).translate(cleaned) or ""

    # 'auto' modu
    try:
        result = GoogleTranslator(source=source_lang, target=target_lang).translate(cleaned)
        if result:
            return result
    except Exception:
        pass

    return _translate_nllb(cleaned, source_lang, target_lang)


def translate_text(
    text: str,
    source_lang: str = "en",
    target_lang: str = "tr",
    engine: str = "auto",
) -> str:
    cleaned = text.strip()
    if not cleaned:
        return ""
    if source_lang == target_lang:
        return cleaned

    key = _make_cache_key(cleaned, source_lang, target_lang, engine)

    with _CACHE_LOCK:
        if key in _CACHE:
            _CACHE.move_to_end(key)
            return _CACHE[key]

    try:
        translated = _perform_translation(cleaned, source_lang, target_lang, engine)
        if not translated:
            return ""

        with _CACHE_LOCK:
            _CACHE[key] = translated
            _CACHE.move_to_end(key)
            if len(_CACHE) > MAX_CACHE_SIZE:
                _CACHE.popitem(last=False)

        return translated
    except Exception:
        return ""


load_cache()