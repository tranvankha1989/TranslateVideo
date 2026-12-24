"""
app.py — YuE2 Music Worker trên Hugging Face Spaces (Docker, GPU trả phí)
──────────────────────────────────────────────────────────────────────────
Chạy đúng music_worker.py của bản Kaggle (deploy.py chép file đó lên Space), chỉ thêm phần riêng của HF:
  - Tải model YuE2-3B + YuE2-Vae về đĩa của Space trước khi bật worker.
  - Có ổ lưu trữ bền /data (Persistent storage) thì để model + bộ đổi giọng ở đó: khởi động lại không phải tải lại.
  - Không có việc trong IDLE_MINUTES phút -> tự Pause Space để dừng tính tiền GPU (cần Secret HF_TOKEN quyền write).
  - Trang chủ "/" hiện trạng thái worker (trang Space trên huggingface.co hiển thị trang này).

App trên máy gọi y như worker Kaggle: địa chỉ https://<chủ>-<tên-space>.hf.space + mật khẩu MUSIC_WORKER_KEY.
"""
import html
import json
import logging
import os
import subprocess
import sys
import time
from pathlib import Path


def _writable(path: Path) -> bool:
    try:
        path.mkdir(parents=True, exist_ok=True)
        probe = path / ".write_test"
        probe.write_text("ok")
        probe.unlink()
        return True
    except OSError:
        return False


if os.getenv("YUE2_STORE"):  # tự chỉ định nơi lưu (dùng khi chạy thử ngoài HF)
    STORE = Path(os.environ["YUE2_STORE"])
    PERSISTENT = True
else:
    PERSISTENT = _writable(Path("/data"))
    STORE = Path("/data") if PERSISTENT else Path("/tmp/yue2")
STORE.mkdir(parents=True, exist_ok=True)

# Phải đặt biến môi trường TRƯỚC khi import music_worker (nó đọc lúc import)
os.environ.setdefault("WORKER_PORT", os.getenv("PORT", "7860"))
os.environ.setdefault("MUSIC_JOBS_DIR", "/tmp/music_jobs")
os.environ.setdefault("IDLE_MINUTES", "30")
os.environ.setdefault("SVC_DIR", str(STORE / "svc"))
os.environ.setdefault("TTS_DIR", str(STORE / "tts"))
# uv tải Python 3.10 cho Seed-VC: để cạnh venv, nếu không venv trên /data sẽ hỏng sau khi khởi động lại
os.environ.setdefault("UV_PYTHON_INSTALL_DIR", str(STORE / "uv-python"))
os.environ.setdefault("HF_HOME", str(STORE / "hf"))

import music_worker as mw  # noqa: E402

log = logging.getLogger("hf_space")

MODEL_FILES = ["config.json", "generation_config.json", "yue2_generation_config.json",
               "weights_manifest.json", "model.safetensors", "model.safetensors.index.json",
               "qwen.tiktoken", "modeling_yue2.py", "modeling_vae.py", "LICENSE",
               "THIRD_PARTY_NOTICES.md", "model-?????-of-?????.safetensors", "licenses/*"]


def download_models() -> None:
    """Tải model về STORE/models (đã có thì chỉ kiểm tra, vài giây) rồi trỏ worker vào bản cục bộ."""
    from huggingface_hub import snapshot_download

    for env, repo, folder in (("YUE2_MODEL", mw.MODEL, "YuE2-3B"), ("YUE2_VAE", mw.VAE, "YuE2-Vae")):
        if Path(repo).is_dir():  # người dùng tự trỏ tới thư mục có sẵn
            continue
        started = time.time()
        log.info(f"📥 Tải {repo}...")
        path = snapshot_download(repo, local_dir=str(STORE / "models" / folder), allow_patterns=MODEL_FILES)
        log.info(f"   ✓ {repo} sau {time.time() - started:.0f} giây")
        os.environ[env] = path
    mw.MODEL = os.environ["YUE2_MODEL"]
    mw.VAE = os.environ["YUE2_VAE"]


def detect_gpu_count() -> int:
    """nvidia-smi trước (như Kaggle); không có lệnh đó trong container thì hỏi torch ở tiến trình riêng."""
    count = _kaggle_detect()
    if count:
        return count
    try:
        out = subprocess.run([sys.executable, "-c", "import torch; print(torch.cuda.device_count())"],
                             capture_output=True, text=True, timeout=120).stdout.strip()
        return int(out.splitlines()[-1]) if out else 0
    except Exception:
        return 0


_kaggle_detect = mw.detect_gpu_count
mw.detect_gpu_count = detect_gpu_count


def pause_space() -> None:
    """Pause Space để dừng tính tiền GPU. Bật lại: trang Space -> Restart (hoặc Settings -> Restart)."""
    space_id = os.getenv("SPACE_ID", "")
    token = os.getenv("HF_TOKEN", "").strip()
    if not (space_id and token):
        log.warning("⚠️ Không tự Pause được (thiếu Secret HF_TOKEN). Space vẫn chạy và vẫn tính tiền "
                    "tới khi hết 'Sleep time' trong Settings hoặc bạn tự bấm Pause.")
        return
    try:
        from huggingface_hub import HfApi

        log.info(f"💤 Pause Space {space_id} để dừng tính tiền GPU...")
        HfApi(token=token).pause_space(space_id)
    except Exception as exc:
        log.error(f"❌ Pause Space lỗi: {exc}")


STATUS_PAGE = """<!DOCTYPE html>
<html lang="vi"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
<meta http-equiv="refresh" content="20"><title>YuE2 Music Worker</title>
<style>body{{font-family:system-ui,sans-serif;max-width:720px;margin:40px auto;padding:0 16px;line-height:1.6;color:#1d1d1f}}
code{{background:#f2f2f5;padding:2px 6px;border-radius:6px}}pre{{background:#f2f2f5;padding:12px;border-radius:12px;overflow:auto}}</style>
</head><body><h1>🎵 YuE2 Music Worker</h1>
<p>Địa chỉ dán vào app (Tạo nhạc → Máy chủ): <code>{url}</code></p>
<p>Mật khẩu: giá trị Secret <code>MUSIC_WORKER_KEY</code> của Space.</p>
<pre>{health}</pre>
<p>Trang tự làm mới sau 20 giây.</p></body></html>"""


def main() -> None:
    import uvicorn
    from fastapi.responses import HTMLResponse

    started = time.time()
    log.info(f"💾 Lưu model/bộ đổi giọng ở {STORE} ({'ổ bền, giữ qua lần khởi động lại' if PERSISTENT else 'đĩa tạm'})")
    download_models()

    app = mw.create_app()
    gateway = app.state.gateway
    host = os.getenv("SPACE_HOST", "")
    public_url = f"https://{host}" if host else "(chưa biết: SPACE_HOST trống)"

    @app.get("/", response_class=HTMLResponse, include_in_schema=False)
    def status_page():
        health = json.dumps(gateway.health(), ensure_ascii=False, indent=2)
        return STATUS_PAGE.format(url=html.escape(public_url), health=html.escape(health))

    reasons: list[str] = []
    shutdown = gateway.shutdown

    def record_shutdown(reason: str) -> None:
        reasons.append(reason)
        shutdown(reason)

    gateway.shutdown = record_shutdown

    port = int(os.environ["WORKER_PORT"])
    server = uvicorn.Server(uvicorn.Config(app, host="0.0.0.0", port=port, log_level="warning"))
    gateway.server = server
    log.info(f"🌐 Worker mở ở cổng {port} sau {time.time() - started:.0f} giây | địa chỉ app: {public_url}")
    server.run()

    # Thoát do rảnh quá lâu (watchdog gọi shutdown trước khi server dừng) -> Pause để thôi tính tiền.
    # Thoát do HF dừng container (SIGTERM: bạn tự Pause/Restart) thì lý do là "máy chủ tắt" -> không làm gì.
    if reasons and reasons[0] != "máy chủ tắt":
        pause_space()
        time.sleep(600)  # chờ HF dừng container; thoát sớm thì HF có thể khởi động lại worker


if __name__ == "__main__":
    main()
