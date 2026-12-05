
from pathlib import Path
from huggingface_hub import snapshot_download

TARGET_DIR = Path(__file__).resolve().parent / "models" / "nllb"
REPO_ID = "JustFrederik/nllb-200-distilled-600M-ct2-int8"


def main() -> None:
    TARGET_DIR.mkdir(parents=True, exist_ok=True)
    print(f"Model indiriliyor: {REPO_ID}")
    print(f"Hedef klasör: {TARGET_DIR}")

    snapshot_download(
        repo_id=REPO_ID,
        local_dir=str(TARGET_DIR),
        local_dir_use_symlinks=False,
    )

    model_bin = TARGET_DIR / "model.bin"
    sp_model = TARGET_DIR / "sentencepiece.bpe.model"

    if model_bin.exists() and sp_model.exists():
        print("\nBaşarılı! NLLB-200 modeli ve sentencepiece.bpe.model hazır.")
    else:
        print("\nUyarı: İndirme tamamlandı ancak beklenen dosyalardan biri eksik.")


if __name__ == "__main__":
    main()