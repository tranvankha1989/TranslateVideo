# YuE2 Music Worker cho Hugging Face Spaces (GPU trả phí: T4 / L4 / A10G ...)
# Cùng bộ thư viện đã chạy được trên Kaggle: torch 2.10 CUDA 12.8 + yue2-infer 0.1.6.
FROM python:3.12-slim-bookworm

# ffmpeg: ghép bài sau khi đổi giọng | git: tải Seed-VC | curl: uv tải Python 3.10 cho bộ đổi giọng
RUN apt-get update \
    && apt-get install -y --no-install-recommends ffmpeg git curl ca-certificates libsndfile1 \
    && rm -rf /var/lib/apt/lists/*

RUN pip install --no-cache-dir torch==2.10.0 --index-url https://download.pytorch.org/whl/cu128
RUN pip install --no-cache-dir \
        https://github.com/multimodal-art-projection/YuE/releases/download/yue2-v0.1.6/yue2_infer-0.1.6-py3-none-any.whl \
        fastapi "uvicorn[standard]" librosa uv

# HF chạy container bằng người dùng uid 1000
RUN useradd -m -u 1000 user
USER user
ENV HOME=/home/user \
    PATH=/home/user/.local/bin:$PATH \
    PYTHONUNBUFFERED=1 \
    PORT=7860
WORKDIR /home/user/app

COPY --chown=user music_worker.py colab_worker.py app.py ./

EXPOSE 7860
CMD ["python", "-u", "app.py"]
