"""
serve.py — chạy music_worker.py (bản Kaggle, không sửa) bên trong container GPU của Modal.
Modal gọi file này qua subprocess trong app.py; worker mở cổng 8000 và Modal chuyển request vào đó.
"""
import os
import subprocess
import sys
from pathlib import Path

MODELS_DIR = Path(os.getenv("MODELS_DIR", "/models"))

# Phải đặt biến môi trường TRƯỚC khi import music_worker (nó đọc lúc import)
for env, repo, folder in (("YUE2_MODEL", "m-a-p/YuE2-3B", "YuE2-3B"), ("YUE2_VAE", "m-a-p/YuE2-Vae", "YuE2-Vae")):
    local = MODELS_DIR / folder
    # Kho model có sẵn (đã chạy download_models) -> nạp từ đó; chưa có thì worker tự tải từ Hugging Face (chậm hơn)
    os.environ.setdefault(env, str(local) if (local / "config.json").is_file() else repo)

os.environ.setdefault("WORKER_PORT", "8000")
os.environ.setdefault("MUSIC_JOBS_DIR", "/tmp/music_jobs")
os.environ.setdefault("MAX_GPUS", "1")
# Modal tự tắt container khi không có request (scaledown_window) -> worker không cần tự tắt
os.environ.setdefault("IDLE_MINUTES", "0")
# Giọng hát clone (Seed-VC) chưa dùng được: tắt để không tốn giờ GPU cài đặt
os.environ.setdefault("ENABLE_VOICE_CLONE", "0")

import music_worker as mw  # noqa: E402

_smi_count = mw.detect_gpu_count


def detect_gpu_count() -> int:
    """nvidia-smi như Kaggle; không có lệnh đó thì hỏi torch ở tiến trình riêng (không nạp torch vào tiến trình chính)."""
    count = _smi_count()
    if count:
        return count
    try:
        out = subprocess.run([sys.executable, "-c", "import torch; print(torch.cuda.device_count())"],
                             capture_output=True, text=True, timeout=120).stdout.strip()
        return int(out.splitlines()[-1]) if out else 0
    except Exception:
        return 0


mw.detect_gpu_count = detect_gpu_count

if __name__ == "__main__":
    mw.logger.info(f"📦 Model: {os.environ['YUE2_MODEL']} | VAE: {os.environ['YUE2_VAE']}")
    mw.main()
