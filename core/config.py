import json
import sys
from pathlib import Path

APP_VERSION = "0.1.0"


def _get_app_dir() -> Path:
    if getattr(sys, "frozen", False):
        return Path(sys.executable).resolve().parent
    return Path(__file__).resolve().parent.parent


CONFIG_PATH = _get_app_dir() / "config.json"

DEFAULT_PROFILE = {
    "language": "İngilizce",
    "engine": "Otomatik (Google + NLLB)",
    "region": [0, 0, 0, 0],
    "scan_interval_ms": 800,
    "game_exe": "",
}

DEFAULT_CONFIG = {
    "active_profile": "Varsayılan",
    "profiles": {
        "Varsayılan": DEFAULT_PROFILE.copy(),
    },
    "games_dir": "",
    "scanned_games": [],
    "auto_detect_games": True,
    "font_family": "Segoe UI",
    "font_size": 22,
    "font_color": "#FFFFFF",
    "hotkey_ocr": "F9",
    "hotkey_overlay": "F10",
}


def load_config() -> dict:
    if not CONFIG_PATH.exists():
        return DEFAULT_CONFIG.copy()
    try:
        data = json.loads(CONFIG_PATH.read_text(encoding="utf-8"))
        merged = {**DEFAULT_CONFIG, **data}
        if not merged.get("profiles"):
            merged["profiles"] = {"Varsayılan": DEFAULT_PROFILE.copy()}
        if merged.get("active_profile") not in merged["profiles"]:
            merged["active_profile"] = next(iter(merged["profiles"]))
        return merged
    except Exception:
        return DEFAULT_CONFIG.copy()


def save_config(config: dict) -> None:
    try:
        CONFIG_PATH.write_text(
            json.dumps(config, indent=2, ensure_ascii=False),
            encoding="utf-8",
        )
    except Exception:
        pass