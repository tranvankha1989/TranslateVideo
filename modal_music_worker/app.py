"""
app.py — YuE2 Music Worker trên Modal (modal.com), dự phòng khi Kaggle kẹt hàng đợi T4.
────────────────────────────────────────────────────────────────────────────────────────
Chạy đúng music_worker.py của bản Kaggle trên 1 card GPU của Modal (mặc định T4, ~0,59 USD/giờ).
Modal chỉ bật máy khi app gọi tới và tự tắt sau SCALEDOWN_SECONDS không có request -> chỉ trả tiền lúc dùng.
App trên máy hỏi tiến độ mỗi 3 giây khi có bài đang tạo, nên máy không tắt giữa chừng; tắt app thì máy tắt theo.

Cách dễ nhất: trong app, Tạo nhạc → Máy chủ → Modal → Tạo GPU (app tự chạy các lệnh dưới đây).
Cài bằng tay 1 lần (PowerShell, ở thư mục gốc repo):
  pip install modal
  python -m modal setup
  modal secret create yue2-music-worker MUSIC_WORKER_KEY=<mật khẩu tự đặt>
  modal run modal_music_worker/app.py::download_models     # tải model vào kho của Modal (máy CPU, rẻ)
  modal deploy modal_music_worker/app.py

Lệnh deploy in ra địa chỉ dạng https://<tài khoản>--yue2-music-worker-serve.modal.run
-> dán vào app: Tạo nhạc → nút Máy chủ, kèm mật khẩu MUSIC_WORKER_KEY ở trên.

Đổi card: đặt biến MUSIC_MODAL_GPU trước khi deploy (vd "L4": card mới hơn, YuE2 chạy chế độ nhanh;
chưa thử thật). Model YuE2 theo giấy phép CC BY-NC 4.0: chỉ dùng cá nhân, phi thương mại.
"""
import os
import subprocess
from pathlib import Path

import modal

HERE = Path(__file__).resolve().parent
WORKER_SRC = HERE.parent / "kaggle_music_worker" / "music_worker.py"
DRAW_SRC = HERE.parent / "kaggle_music_worker" / "draw_worker.py"  # phần vẽ khung hình phim, dùng chung máy này
TTS_SRC = HERE.parent / "backend" / "colab_worker.py"  # phần đọc giọng, dùng chung máy này

# Tên app và tên Secret chứa mật khẩu trên Modal (hai tên giống nhau)
APP_NAME = os.getenv("MUSIC_MODAL_APP", "yue2-music-worker")
GPU = os.getenv("MUSIC_MODAL_GPU", "T4")
# Không có request trong chừng này giây thì Modal tắt máy (thôi tính tiền). App hỏi tiến độ mỗi 3 giây khi đang tạo bài.
SCALEDOWN_SECONDS = int(os.getenv("MUSIC_MODAL_SCALEDOWN", "300"))
MODELS_DIR = "/models"

# Cùng bộ thư viện đã chạy được trên Kaggle T4: torch 2.10 CUDA 12.8 + yue2-infer 0.1.6
YUE2_WHEEL = ("https://github.com/multimodal-art-projection/YuE/releases/download/"
              "yue2-v0.1.6/yue2_infer-0.1.6-py3-none-any.whl")
MODEL_FILES = ["config.json", "generation_config.json", "yue2_generation_config.json",
               "weights_manifest.json", "model.safetensors", "model.safetensors.index.json",
               "qwen.tiktoken", "modeling_yue2.py", "modeling_vae.py", "LICENSE",
               "THIRD_PARTY_NOTICES.md", "model-?????-of-?????.safetensors", "licenses/*"]

image = (
    modal.Image.debian_slim(python_version="3.12")
    .apt_install("ffmpeg", "libsndfile1")
    .pip_install("torch==2.10.0", "torchvision==0.25.0", "torchaudio==2.10.0",
                 index_url="https://download.pytorch.org/whl/cu128")
    .pip_install(YUE2_WHEEL, "fastapi", "uvicorn[standard]", "soundfile", "huggingface_hub")
    # Đọc giọng OmniVoice: môi trường riêng, cài sẵn trong image. Phiên bản phải khớp TTS_TORCH, TTS_PKGS trong music_worker.py
    .pip_install("uv")
    .run_commands(
        "uv venv /opt/tts/venv --python 3.12 --seed",
        "uv pip install --python /opt/tts/venv/bin/python torch==2.8.0 torchaudio==2.8.0 --index-url https://download.pytorch.org/whl/cu128",
        "uv pip install --python /opt/tts/venv/bin/python omnivoice==0.2.1 demucs 'faster-whisper>=1.0.0' fastapi 'uvicorn[standard]' "
        "python-multipart soundfile scipy",
        "touch /opt/tts/ready",
    )
    # Vẽ phim: cài sẵn chương trình trong image, AI vẽ nằm ở kho model
    .add_local_file(DRAW_SRC, "/root/draw_worker.py", copy=True)
    .run_commands("cd /root && DRAW_DIR=/opt/draw python -c 'import draw_worker; draw_worker.install_program()'")
    .env({"PYTHONUNBUFFERED": "1", "MODELS_DIR": MODELS_DIR, "MUSIC_MODAL_APP": APP_NAME,
          "DRAW_DIR": "/opt/draw", "DRAW_MODELS": f"{MODELS_DIR}/draw", "TTS_DIR": "/opt/tts", "HF_HOME": f"{MODELS_DIR}/hf"})
    .add_local_file(WORKER_SRC, "/root/music_worker.py")
    .add_local_file(HERE / "serve.py", "/root/serve.py")
    .add_local_file(TTS_SRC, "/root/colab_worker.py")
)

app = modal.App(APP_NAME, image=image)
models = modal.Volume.from_name("yue2-models", create_if_missing=True)


@app.function(volumes={MODELS_DIR: models}, timeout=3600)
def download_models() -> None:
    """Tải YuE2-3B + YuE2-Vae + OmniVoice + AI vẽ phim vào Volume "yue2-models" (chạy 1 lần; máy CPU nên gần như không tốn tiền)."""
    from huggingface_hub import snapshot_download

    for repo, folder in (("m-a-p/YuE2-3B", "YuE2-3B"), ("m-a-p/YuE2-Vae", "YuE2-Vae")):
        path = snapshot_download(repo, local_dir=f"{MODELS_DIR}/{folder}", allow_patterns=MODEL_FILES)
        size = sum(f.stat().st_size for f in Path(path).rglob("*") if f.is_file()) / 1e9
        print(f"✓ {repo} -> {path} ({size:.1f} GB)")
    snapshot_download("k2-fsa/OmniVoice")  # vào HF_HOME, cũng nằm trong Volume
    print("✓ k2-fsa/OmniVoice (đọc giọng)")
    import sys

    sys.path.insert(0, "/root")
    import draw_worker

    draw_worker.download_models()
    print("✓ FLUX.2 klein 4B (vẽ phim)")
    models.commit()


@app.function(
    gpu=GPU,
    volumes={MODELS_DIR: models},
    secrets=[modal.Secret.from_name(APP_NAME)],
    max_containers=1,              # 1 máy duy nhất: việc + file bài hát nằm trong bộ nhớ của máy đó
    scaledown_window=SCALEDOWN_SECONDS,
    timeout=600,                   # mỗi request (tải file bài hát lớn nhất cũng dưới 1 phút)
)
@modal.concurrent(max_inputs=50)   # hỏi tiến độ / tải file song song trên cùng một máy
@modal.web_server(8000, startup_timeout=300)
def serve() -> None:
    subprocess.Popen(["python", "-u", "/root/serve.py"], cwd="/root")
