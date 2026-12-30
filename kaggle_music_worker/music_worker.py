"""
music_worker.py — YuE2 Music Worker (Kaggle GPU T4 x2)
──────────────────────────────────────────────────────
Máy chủ tạo bài hát AI bằng YuE2, chạy trên Kaggle và được app gọi qua ngrok/Cloudflare.

Kiến trúc:
  - Tiến trình chính (FastAPI, cổng 8000): giữ hàng đợi việc, KHÔNG nạp torch.
  - Mỗi card GPU một tiến trình con riêng (CUDA_VISIBLE_DEVICES=i) nạp một bản YuE2
    -> 2 card T4 tạo được 2 bài cùng lúc, không tranh GIL của Python.

API (gửi header X-Worker-Key nếu có đặt MUSIC_WORKER_KEY):
  GET    /api/music/health                 Trạng thái worker, từng card GPU, hàng đợi
  POST   /api/music/jobs                   Gửi việc tạo bài {style, lyrics, cot, seed, cfg_scale, title, abc}
  GET    /api/music/jobs                   Danh sách việc
  GET    /api/music/jobs/{id}              Trạng thái + % tiến trình của một việc
  POST   /api/music/jobs/{id}/cancel       Hủy việc (đang chờ hoặc đang chạy)
  GET    /api/music/jobs/{id}/audio        Tải file FLAC 48 kHz stereo (?variant=original: bản giọng AI gốc)
  GET    /api/music/jobs/{id}/score        Bản nhạc và mã âm thanh của bài, app giữ lại để hát lại từng câu
  DELETE /api/music/jobs/{id}              Xóa việc + file (app gọi sau khi đã tải về)
  *      /api/remote/...                   Đọc giọng, tách lời (dùng chung GPU): chuyển cho colab_worker.py chạy cạnh bên
  *      /api/draw/...                     Vẽ khung hình phim (dùng chung GPU): xem draw_worker.py

Biến môi trường:
  YUE2_MODEL / YUE2_VAE   Đường dẫn model cục bộ (bộ chuẩn bị sẵn) hoặc tên repo Hugging Face
  MUSIC_WORKER_KEY        Mật khẩu bảo vệ worker (để trống = không yêu cầu)
  IDLE_MINUTES            Tự tắt sau N phút không có việc (0 = không tự tắt). Mặc định 30
  MAX_GPUS                Số card tối đa dùng. Mặc định 2
  WORKER_PORT             Cổng. Mặc định 8000
  MUSIC_JOBS_DIR          Thư mục lưu bài tạm. Mặc định /tmp/music_jobs
  ENABLE_VOICE_CLONE      1 = cài bộ đổi giọng hát (Seed-VC + BS-RoFormer) ở nền khi khởi động. Mặc định 1
  ENABLE_TTS              1 = máy này nhận cả việc đọc giọng (OmniVoice), cài ở nền khi khởi động. Mặc định 1
  SVC_STEPS / SVC_CFG / SVC_FP16 / SVC_DEREVERB   Thông số đổi giọng (mặc định 30 / 0.7 / 0 / 1)

Giọng hát clone: việc có voice_ref_b64 (WAV giọng đang hát) sẽ được đổi giọng sau khi YuE2 tạo xong:
  tách giọng (BS-RoFormer) -> khử vang (UVR-DeEcho-DeReverb) -> Seed-VC (giọng hát, giữ giai điệu) -> ghép nhạc nền.
  Lỗi ở bước nào thì vẫn trả bản giọng AI gốc kèm voice_error, không làm hỏng bài.

Hát lại một câu: việc có "line" nối tiếp từ mã âm thanh ngay trước câu đó, với lời mới, nên cùng giọng và cùng nền;
  trả về đoạn nghe lại phía trước (back khung) + câu hát mới (frames khung). Tách giọng, ghép nối do app làm.

Viết cho yue2-infer 0.1.6 (dùng plan / generate_semantic / nar.synthesize / decode để báo % từng bước).
"""
# Không dùng "from __future__ import annotations": FastAPI cần đọc kiểu của model request khai báo trong create_app().
import base64
import json
import logging
import multiprocessing as mp
import os
import queue as queue_mod
import random
import re
import shutil
import subprocess
import threading
import time
import traceback
import uuid
from collections import deque
from contextlib import asynccontextmanager
from pathlib import Path
from typing import Literal

try:
    import draw_worker  # phần vẽ khung hình phim, nằm cạnh file này
except ImportError:
    draw_worker = None

WORKER_VERSION = "1.6.0"
PORT = int(os.getenv("WORKER_PORT", "8000"))
JOBS_DIR = Path(os.getenv("MUSIC_JOBS_DIR", "/tmp/music_jobs"))
IDLE_MINUTES = float(os.getenv("IDLE_MINUTES", "30") or 0)
API_KEY = os.getenv("MUSIC_WORKER_KEY", "").strip()
MODEL = os.getenv("YUE2_MODEL", "m-a-p/YuE2-3B")
VAE = os.getenv("YUE2_VAE", "m-a-p/YuE2-Vae")
MAX_GPUS = max(1, int(os.getenv("MAX_GPUS", "2") or 1))
JOB_TTL_HOURS = 6
MAX_GPU_RESTARTS = 2
# Card trước Ampere (T4...) không có FlashAttention nên PyTorch tính attention kiểu "math": bộ nhớ tăng theo
# bình phương độ dài bài (bài ~4,5 phút cần ~3,75 GiB một lần -> hết VRAM). Chia truy vấn thành khúc nhỏ
# giữ bộ nhớ tuyến tính, kết quả không đổi. 0 = không chia.
NAR_QUERY_CHUNK = max(0, int(os.getenv("NAR_QUERY_CHUNK", "1024") or 0))

# Bộ giải mã âm thanh của YuE2: 48000 Hz / 1920 = 25 khung (token) cho mỗi giây nhạc
TOKENS_PER_SECOND = 25
# Tỷ trọng thời gian từng bước, đo trên T4 (torch-eager, cot=full): tổng hợp âm thanh chiếm ~64%
STAGE_SPANS = {
    "planning": (0.00, 0.08),
    "composing": (0.08, 0.32),
    "synthesizing": (0.32, 0.96),
    "decoding": (0.96, 0.995),
}
# ── Đổi giọng hát ──────────────────────────────────────────────────────────
ENABLE_VOICE_CLONE = os.getenv("ENABLE_VOICE_CLONE", "1").strip().lower() not in ("0", "false", "no", "")
SVC_DIR = Path(os.getenv("SVC_DIR", "/tmp/svc"))
SVC_PY = SVC_DIR / "venv" / "bin" / "python"      # Seed-VC (Python 3.10 riêng, không đụng môi trường YuE2)
SEP_PY = SVC_DIR / "sepvenv" / "bin" / "python"   # audio-separator (cần numpy>=2, Seed-VC cần numpy 1.26)
SEEDVC_DIR = SVC_DIR / "seed-vc"
SVC_MODELS = SVC_DIR / "models"
SVC_READY = SVC_DIR / "ready"
SVC_STEPS = int(os.getenv("SVC_STEPS", "30") or 30)
SVC_CFG = float(os.getenv("SVC_CFG", "0.7") or 0.7)
SVC_FP16 = os.getenv("SVC_FP16", "0").strip().lower() in ("1", "true", "yes")
SVC_DEREVERB = os.getenv("SVC_DEREVERB", "1").strip().lower() not in ("0", "false", "no")
ROFORMER_MODEL = "model_bs_roformer_ep_317_sdr_12.9755.ckpt"
DEREVERB_MODEL = "UVR-DeEcho-DeReverb.pth"
SVC_SECONDS_PER_AUDIO_SECOND = 5.0  # Seed-VC trên T4 (fp32, 30 bước) để báo %
VOICE_TOOLS_WAIT_SECONDS = 30 * 60
# Có đổi giọng: đo trên T4 (bài 163 giây có đổi giọng: 1868 giây), YuE2 ~5,2 giây và đổi giọng ~6,2 giây
# cho mỗi giây nhạc -> phần YuE2 chiếm 45% thanh tiến trình, phần đổi giọng 55% còn lại
YUE_SHARE_WITH_VOICE = 0.45
VOICE_SPANS = {
    "waiting_voice_tools": (0.45, 0.46),
    "separating": (0.46, 0.54),
    "converting": (0.54, 0.97),
    "mixing": (0.97, 0.995),
}

# ── Đọc giọng (dùng chung GPU với tạo nhạc) ────────────────────────────────
TTS_SERVER = Path(__file__).resolve().with_name("colab_worker.py")
ENABLE_TTS = os.getenv("ENABLE_TTS", "1").strip().lower() not in ("0", "false", "no", "") and TTS_SERVER.is_file()
TTS_DIR = Path(os.getenv("TTS_DIR", "/tmp/tts"))
TTS_PY = TTS_DIR / "venv" / "bin" / "python"     # môi trường riêng: OmniVoice cần bản transformers khác YuE2
TTS_READY = TTS_DIR / "ready"
TTS_PORT = int(os.getenv("TTS_PORT", "8011"))
TTS_TORCH = ["torch==2.8.0", "torchaudio==2.8.0", "--index-url", "https://download.pytorch.org/whl/cu128"]
TTS_PKGS = ["omnivoice==0.2.1", "demucs", "faster-whisper>=1.0.0", "fastapi", "uvicorn[standard]", "python-multipart",
            "soundfile", "scipy"]
TTS_WAIT_SECONDS = 85  # chờ nạp giọng trong một yêu cầu; đường hầm Cloudflare cắt ở 100 giây

INSTRUMENTAL_TAG = re.compile(r"^\[\s*(intro|outro|interlude|instrumental|inst|solo|break|bridge instrumental)", re.I)
SECTION_TAG = re.compile(r"^\[[^\]]+\]\s*$")

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s [%(levelname)s] %(processName)s — %(message)s",
    datefmt="%H:%M:%S",
)
logger = logging.getLogger("music_worker")


def estimate_song_seconds(lyrics: str) -> float:
    """Ước lượng độ dài bài từ lời hát (YuE2 hát hết lời rồi dừng, không có tham số độ dài)."""
    sung_lines = 0
    instrumental = 0
    for raw in lyrics.splitlines():
        line = raw.strip()
        if not line:
            continue
        if SECTION_TAG.match(line):
            if INSTRUMENTAL_TAG.match(line):
                instrumental += 1
            continue
        sung_lines += 1
    return float(min(max(15.0 + sung_lines * 8.0 + instrumental * 10.0, 30.0), 420.0))


# ═══════════════════════════════ ĐỔI GIỌNG HÁT ═══════════════════════════════

def _sh(cmd: list, cwd=None, timeout: float = 1800, env=None) -> str:
    r = subprocess.run([str(c) for c in cmd], cwd=cwd, capture_output=True, text=True, timeout=timeout, env=env)
    if r.returncode != 0:
        tail = (r.stderr or r.stdout or "").strip()[-1500:]
        raise RuntimeError(f"{' '.join(str(c) for c in cmd[:4])} ... lỗi (mã {r.returncode}):\n{tail}")
    return r.stdout


def install_voice_tools() -> None:
    """Cài Seed-VC + audio-separator vào 2 môi trường Python 3.10 riêng (chạy ở luồng nền khi worker bật)."""
    log = logging.getLogger("voice")
    if SVC_READY.exists():
        return
    SVC_DIR.mkdir(parents=True, exist_ok=True)
    started = time.time()
    import sys

    uv = [sys.executable, "-m", "uv"]
    if subprocess.run(uv + ["--version"], capture_output=True).returncode != 0:
        _sh([sys.executable, "-m", "pip", "install", "-q", "uv"])
    torch_pins = ["torch==2.4.1", "torchaudio==2.4.1", "--index-url", "https://download.pytorch.org/whl/cu121"]

    log.info("🎤 Cài bộ đổi giọng hát: Seed-VC...")
    if not SVC_PY.exists():
        _sh(uv + ["venv", SVC_DIR / "venv", "--python", "3.10", "--seed"])
    _sh(uv + ["pip", "install", "--python", SVC_PY] + torch_pins)
    if not SEEDVC_DIR.exists():
        _sh(["git", "clone", "--depth", "1", "https://github.com/Plachtaa/seed-vc", SEEDVC_DIR])
    skip = ("torch", "torchvision", "torchaudio", "gradio", "freesimplegui", "sounddevice", "--extra-index-url",
            "--index-url", "-i ")
    reqs = [l.strip() for l in (SEEDVC_DIR / "requirements.txt").read_text().splitlines()]
    keep = [l for l in reqs if l and not l.startswith("#") and not l.lower().startswith(skip)]
    (SVC_DIR / "req.txt").write_text("\n".join(keep) + "\n")
    _sh(uv + ["pip", "install", "--python", SVC_PY, "-r", SVC_DIR / "req.txt", "demucs"])

    log.info("🎤 Cài bộ tách giọng BS-RoFormer + khử vang...")
    if not SEP_PY.exists():
        _sh(uv + ["venv", SVC_DIR / "sepvenv", "--python", "3.10", "--seed"])
    _sh(uv + ["pip", "install", "--python", SEP_PY] + torch_pins)
    _sh(uv + ["pip", "install", "--python", SEP_PY, "audio-separator[gpu]"])

    # Tải sẵn model để bài đầu tiên không phải chờ (lỗi ở đây không chặn, bài đầu sẽ tự tải)
    SVC_MODELS.mkdir(parents=True, exist_ok=True)
    try:
        _sh([SEP_PY, "-c", _SEPARATE_SCRIPT, "--download-only", SVC_MODELS, ROFORMER_MODEL, DEREVERB_MODEL],
            timeout=1200)
    except Exception as exc:
        log.warning(f"⚠️ Chưa tải sẵn được model tách giọng: {str(exc)[-300:]}")
    SVC_READY.write_text("ok")
    log.info(f"✅ Bộ đổi giọng hát sẵn sàng sau {(time.time() - started) / 60:.1f} phút")


def install_tts() -> None:
    """Cài OmniVoice vào môi trường riêng (chạy ở luồng nền khi worker bật; máy Modal đã cài sẵn trong image)."""
    if TTS_READY.exists():
        return
    import sys

    log, started = logging.getLogger("tts"), time.time()
    TTS_DIR.mkdir(parents=True, exist_ok=True)
    uv = [sys.executable, "-m", "uv"]
    if subprocess.run(uv + ["--version"], capture_output=True).returncode != 0:
        _sh([sys.executable, "-m", "pip", "install", "-q", "uv"])
    log.info("🗣️ Cài phần đọc giọng OmniVoice...")
    if not TTS_PY.exists():
        _sh(uv + ["venv", TTS_DIR / "venv", "--python", "3.12", "--seed"])
    _sh(uv + ["pip", "install", "--python", TTS_PY] + TTS_TORCH)
    _sh(uv + ["pip", "install", "--python", TTS_PY] + TTS_PKGS)
    TTS_READY.write_text("ok")
    log.info(f"✅ Phần đọc giọng đã cài xong sau {(time.time() - started) / 60:.1f} phút")


class TtsBusy(RuntimeError):
    """Chưa đọc giọng được lúc này; thử lại sau."""


class Tts:
    """Máy đọc giọng chạy cạnh máy tạo nhạc, trên card cuối cùng. Chỉ nạp khi có người gọi.
    Card T4 không đủ chỗ cho cả hai cùng chạy, nên khi card này nhận một bài hát thì phần đọc giọng được tắt để nhường."""

    def __init__(self, gateway: "Gateway") -> None:
        self.gw = gateway
        self.state = "disabled"   # disabled | installing | off | loading | ready | failed
        self.error: str | None = None
        self.proc: subprocess.Popen | None = None
        self.active = 0           # số yêu cầu đang chạy
        self.waiting = 0          # số yêu cầu đang chờ card (phần vẽ thấy thì trả card)
        self.last_used = 0.0
        self.crashes = 0          # số lần tự tắt khi chưa kịp nạp xong

    @property
    def gpu(self) -> int:
        return max(0, len(self.gw.gpus) - 1)

    @property
    def alive(self) -> bool:
        return self.proc is not None and self.proc.poll() is None

    def install(self) -> None:
        self.state = "installing"
        try:
            install_tts()
            self.state = "off"
        except Exception as exc:
            self.state, self.error = "failed", f"{type(exc).__name__}: {str(exc)[-400:]}"
            logger.error(f"❌ Không cài được phần đọc giọng:\n{traceback.format_exc()}")

    def _song_first(self) -> bool:
        """Card này đang tạo bài hát, hoặc có bài đang xếp hàng chờ nó (gọi khi đã giữ khóa)."""
        gpus = self.gw.gpus
        return bool(self.gw.pending) or bool(gpus and gpus[self.gpu]["job_id"])

    def _ensure(self) -> None:
        """Bật máy đọc giọng nếu chưa chạy (gọi khi đã giữ khóa)."""
        if self.state == "disabled":
            raise TtsBusy("Máy Nhạc AI này không bật phần đọc giọng.")
        if self.state == "installing":
            raise TtsBusy("Máy Nhạc AI đang cài phần đọc giọng, đợi vài phút rồi thử lại.")
        if self.state == "failed":
            raise TtsBusy(f"Máy Nhạc AI không cài được phần đọc giọng: {self.error}")
        if self._song_first():
            raise TtsBusy("Máy Nhạc AI đang tạo bài hát. Đợi bài xong rồi đọc giọng nhé.")
        if self.alive:
            return
        if self.proc is not None and self.state == "loading":
            self.crashes += 1
            if self.crashes >= 3:
                self.state, self.error = "failed", f"dừng đột ngột khi nạp (mã {self.proc.returncode}), xem log worker"
                raise TtsBusy("Phần đọc giọng của máy Nhạc AI không khởi động được. Hãy bật lại máy Nhạc AI.")
        self.state = "loading"
        env = dict(os.environ, CUDA_VISIBLE_DEVICES=str(self.gpu), PYTHONUNBUFFERED="1")
        env.pop("MUSIC_WORKER_KEY", None)
        self.proc = subprocess.Popen([str(TTS_PY), str(TTS_SERVER), "--host", "127.0.0.1", "--port", str(TTS_PORT)], env=env)

    def wait_ready(self, seconds: float) -> None:
        with self.gw.lock:
            self.waiting += 1
        try:
            self._wait_ready(seconds)
        finally:
            with self.gw.lock:
                self.waiting -= 1

    def _wait_ready(self, seconds: float) -> None:
        deadline = time.time() + seconds
        while True:
            with self.gw.lock:
                drawing = bool(self.gw.gpus) and self.gw.gpus[self.gpu]["state"] == "drawing"
                if not drawing:
                    self._ensure()
                self.gw.last_activity = self.last_used = time.time()
            if drawing:
                if time.time() > deadline:
                    raise TtsBusy("Máy đang vẽ phim. Đợi vẽ xong rồi đọc giọng nhé.")
                time.sleep(1)
                continue
            with self.gw.lock:
                if self.state == "ready":
                    return
            try:
                if self.call("GET", "health", {}, None, 5)[0] == 200:
                    with self.gw.lock:
                        if self.alive:
                            self.state, self.crashes = "ready", 0
                    continue
            except OSError:
                pass
            if time.time() > deadline:
                raise TtsBusy("Phần đọc giọng đang khởi động, đợi khoảng một phút rồi thử lại.")
            time.sleep(1)

    def stop(self) -> None:
        """Tắt để trả bộ nhớ card."""
        if self.alive:
            self.proc.terminate()
            try:
                self.proc.wait(5)
            except subprocess.TimeoutExpired:
                self.proc.kill()
                self.proc.wait(5)
        self.proc = None
        if self.state in ("loading", "ready"):
            self.state = "off"

    @staticmethod
    def call(method: str, path: str, headers: dict, body: bytes | None, timeout: float) -> tuple[int, str, bytes]:
        import http.client

        conn = http.client.HTTPConnection("127.0.0.1", TTS_PORT, timeout=timeout)
        try:
            conn.request(method, f"/api/remote/{path}", body=body, headers=headers)
            resp = conn.getresponse()
            return resp.status, resp.getheader("content-type") or "application/octet-stream", resp.read()
        except http.client.HTTPException as exc:
            raise OSError(str(exc)) from exc
        finally:
            conn.close()

    def run(self, method: str, path: str, headers: dict, body: bytes | None) -> tuple[int, str, bytes]:
        self.wait_ready(TTS_WAIT_SECONDS)
        with self.gw.lock:
            if self.gw.gpus and self.gw.gpus[self.gpu]["state"] == "drawing":
                raise TtsBusy("Máy đang vẽ phim. Đợi vẽ xong rồi đọc giọng nhé.")
            self._ensure()  # một bài hát có thể vừa giành card
            if self.state != "ready":
                raise TtsBusy("Phần đọc giọng đang khởi động lại, thử lại sau một phút.")
            self.active += 1
        try:
            return self.call(method, path, headers, body, 580)
        finally:
            with self.gw.lock:
                self.active -= 1
                self.gw.last_activity = self.last_used = time.time()
                self.gw._dispatch()


# Chạy trong sepvenv: tách giọng/nhạc nền bằng BS-RoFormer, rồi khử vang giọng. In 1 dòng RESULT {json}.
_SEPARATE_SCRIPT = r"""
import json, sys
from pathlib import Path
from audio_separator.separator import Separator

if sys.argv[1] == "--download-only":
    model_dir, models = sys.argv[2], sys.argv[3:]
    for m in models:
        Separator(model_file_dir=model_dir, output_dir=model_dir).load_model(model_filename=m)
    sys.exit(0)

src, out_dir, model_dir, roformer, dereverb = sys.argv[1:6]
out = Path(out_dir)
sep = Separator(output_dir=out_dir, model_file_dir=model_dir, output_format="WAV")
sep.load_model(model_filename=roformer)
files = [out / Path(f).name for f in sep.separate(src)]
vocals = next(str(f) for f in files if "(Vocals)" in f.name)
inst = next(str(f) for f in files if "(Instrumental)" in f.name)
dry, note = vocals, None
if dereverb != "-":
    try:
        sep2 = Separator(output_dir=out_dir, model_file_dir=model_dir, output_format="WAV")
        sep2.load_model(model_filename=dereverb)
        outs = [out / Path(f).name for f in sep2.separate(vocals)]
        picked = [f for f in outs if "(No " in f.name]
        if picked:
            dry = str(picked[0])
        else:
            note = "không thấy file đã khử vang: " + ", ".join(f.name for f in outs)
    except Exception as exc:
        note = f"khử vang lỗi: {type(exc).__name__}: {exc}"
print("RESULT " + json.dumps({"vocals": vocals, "instrumental": inst, "dry": dry, "note": note}))
"""


def _wait_voice_tools(report, cancelled) -> None:
    deadline = time.time() + VOICE_TOOLS_WAIT_SECONDS
    while not SVC_READY.exists():
        if cancelled():
            raise InterruptedError("Cancelled while waiting for voice tools")
        if (SVC_DIR / "failed").exists():
            raise RuntimeError("cài bộ đổi giọng thất bại: " + (SVC_DIR / "failed").read_text()[-300:])
        if time.time() > deadline:
            raise RuntimeError("bộ đổi giọng cài quá lâu chưa xong")
        report("waiting_voice_tools", 0.5)
        time.sleep(5)


def _run_watched(cmd: list, cwd, timeout: float, report, stage: str, expected: float, cancelled) -> str:
    """Chạy lệnh dài, báo % theo thời gian ước tính, dừng ngay khi người dùng hủy."""
    proc = subprocess.Popen([str(c) for c in cmd], cwd=cwd, stdout=subprocess.PIPE, stderr=subprocess.STDOUT,
                            text=True)
    lines: list[str] = []

    def pump():
        for line in proc.stdout:
            lines.append(line.rstrip())
            del lines[:-200]

    reader = threading.Thread(target=pump, daemon=True)
    reader.start()
    started = time.time()
    while proc.poll() is None:
        if cancelled():
            proc.kill()
            raise InterruptedError("Cancelled during voice conversion")
        if time.time() - started > timeout:
            proc.kill()
            raise RuntimeError(f"{stage} quá {timeout / 60:.0f} phút")
        report(stage, min((time.time() - started) / max(expected, 1.0), 0.97))
        time.sleep(2)
    reader.join(timeout=5)
    if proc.returncode != 0:
        raise RuntimeError(f"{stage} lỗi (mã {proc.returncode}): " + " | ".join(lines[-6:])[-600:])
    return "\n".join(lines)


def _rms(x) -> float:
    import numpy as np

    mono = x.mean(axis=1) if x.ndim > 1 else x
    loud = mono[np.abs(mono) > 1e-3]  # bỏ khoảng lặng khi đo độ to giọng
    return float(np.sqrt(np.mean(loud ** 2))) if len(loud) else 0.0


def convert_voice(job: dict, song_path: Path, audio_seconds: float, report, cancelled) -> dict:
    """Đổi giọng ca sĩ của bài sang giọng mẫu. Thành công: audio.flac = bài giọng mới, original.flac = bản gốc."""
    log = logging.getLogger("voice")
    work = song_path.parent / "voice"
    try:
        import json as json_mod
        import numpy as np
        import soundfile as sf

        _wait_voice_tools(report, cancelled)
        work.mkdir(parents=True, exist_ok=True)

        report("separating", 0.0, force=True)
        out = _run_watched(
            [SEP_PY, "-c", _SEPARATE_SCRIPT, song_path, work, SVC_MODELS, ROFORMER_MODEL,
             DEREVERB_MODEL if SVC_DEREVERB else "-"],
            None, 1200, report, "separating", 20 + audio_seconds * 1.0, cancelled)
        line = next((l for l in reversed(out.splitlines()) if l.startswith("RESULT ")), None)
        if not line:
            raise RuntimeError("tách giọng không trả kết quả: " + out[-400:])
        stems = json_mod.loads(line[len("RESULT "):])
        if stems.get("note"):
            log.warning(f"⚠️ {stems['note']} -> dùng giọng chưa khử vang")

        report("converting", 0.0, force=True)
        vc_dir = work / "vc"
        vc_dir.mkdir(exist_ok=True)
        _run_watched(
            [SVC_PY, "inference.py", "--source", stems["dry"], "--target", job["voice_ref"], "--output", vc_dir,
             "--diffusion-steps", SVC_STEPS, "--length-adjust", "1.0", "--inference-cfg-rate", SVC_CFG,
             "--f0-condition", "True", "--auto-f0-adjust", "False", "--semi-tone-shift", "0",
             "--fp16", str(SVC_FP16)],
            SEEDVC_DIR, max(900, audio_seconds * 25), report, "converting",
            60 + audio_seconds * SVC_SECONDS_PER_AUDIO_SECOND, cancelled)
        converted = max(vc_dir.glob("*.wav"), key=lambda p: p.stat().st_mtime)

        report("mixing", 0.0, force=True)
        inst, sr = sf.read(stems["instrumental"], always_2d=True)
        new_voice, vsr = sf.read(str(converted), always_2d=True)
        old_voice, _ = sf.read(stems["vocals"], always_2d=True)
        if vsr != sr:
            import librosa

            new_voice = librosa.resample(new_voice.T, orig_sr=vsr, target_sr=sr).T
        if new_voice.shape[1] == 1 and inst.shape[1] > 1:
            new_voice = np.repeat(new_voice, inst.shape[1], axis=1)
        # Giữ độ to giọng như bản gốc để cân bằng với nhạc nền
        target, current = _rms(old_voice), _rms(new_voice)
        if target > 0 and current > 0:
            new_voice = new_voice * min(target / current, 4.0)
        n = max(len(inst), len(new_voice))
        mix = np.pad(inst, ((0, n - len(inst)), (0, 0))) + np.pad(new_voice, ((0, n - len(new_voice)), (0, 0)))
        peak = float(np.abs(mix).max()) or 1.0
        if peak > 0.98:
            mix = mix * (0.98 / peak)
        mixed_wav = work / "mixed.wav"
        sf.write(str(mixed_wav), mix, sr)
        original = song_path.with_name("original.flac")
        song_path.rename(original)
        _sh(["ffmpeg", "-y", "-loglevel", "error", "-i", mixed_wav, "-ar", "48000", "-sample_fmt", "s32",
             song_path], timeout=300)
        report("mixing", 1.0, force=True)
        return {"original_path": str(original)}
    except InterruptedError:
        raise
    except Exception as exc:
        log.error(f"❌ Đổi giọng việc {job['id']} lỗi, trả bản giọng gốc:\n{traceback.format_exc()}")
        original = song_path.with_name("original.flac")
        if original.exists():  # lỗi sau khi đã đổi tên: bỏ file ghép dở, trả lại bản gốc
            song_path.unlink(missing_ok=True)
            original.rename(song_path)
        return {"error": f"{type(exc).__name__}: {str(exc)[:300]}"}
    finally:
        shutil.rmtree(work, ignore_errors=True)


# ═══════════════════════════════ TIẾN TRÌNH GPU ═══════════════════════════════

def _sing_line(pipe, request, line: dict, cancelled, on_token) -> tuple[list, list, list]:
    """Hát tiếp từ chỗ ngay trước câu cần sửa, đúng số khung của câu cũ. Trả về (lời nhắc, mã để tổng hợp, mã mới)."""
    from dataclasses import replace

    # pyrefly: ignore [missing-import]
    from yue2.protocol import CODEC_OFFSET, negative_prefix, token_prefixes
    # pyrefly: ignore [missing-import]
    from yue2.sampling import generate_tokens

    abc_ids = line["abc_ids"] if request.cot != "off" else None
    prefix = token_prefixes(request, pipe.tokenizer, abc_ids)
    sung = [t + CODEC_OFFSET for t in line["tokens"]]
    negative = negative_prefix(request, pipe.tokenizer, abc_ids) + sung if request.guidance != 1 else None
    sampling = replace(pipe.generation_config.semantic, min_tokens=line["frames"], max_tokens=line["frames"])
    ids, _, _ = generate_tokens(
        pipe._load_model(), prefix + sung, sampling, request.seed, "semantic", negative=negative,
        cfg_scale=request.guidance, legacy_off=request.cot == "off", cancelled=cancelled, on_token=on_token,
        use_cuda_graph=False,
    )
    new = [int(t) - CODEC_OFFSET for t in ids]
    before = line["tokens"][len(line["tokens"]) - line["back"]:]
    return prefix, before + new, new


def _run_job(pipe, nar_synthesize, sf, job: dict, cancel_ev, emit, free_gpu) -> None:
    """Tạo một bài: lập bản nhạc -> sinh token -> tổng hợp âm thanh -> giải mã, báo % từng bước."""
    job_id = job["id"]
    cancelled = cancel_ev.is_set
    est_tokens = max(25, int(job["est_seconds"] * TOKENS_PER_SECOND))
    state = {"count": 0, "last": 0.0}
    with_voice = bool(job.get("voice_ref"))
    share = YUE_SHARE_WITH_VOICE if with_voice else 1.0

    def report(stage: str, fraction: float, force: bool = False) -> None:
        now = time.time()
        if not force and now - state["last"] < 1.0:
            return
        state["last"] = now
        frac = min(max(fraction, 0.0), 1.0)
        if stage in VOICE_SPANS:
            lo, hi = VOICE_SPANS[stage]
            percent = lo + (hi - lo) * frac
        else:
            lo, hi = STAGE_SPANS[stage]
            percent = (lo + (hi - lo) * frac) * share
        emit(("progress", job_id, stage, round(percent * 100, 1)))

    def on_token(phase, _token):
        state["count"] += 1
        if phase == "abc":
            report("planning", 1 - 1 / (1 + state["count"] / 400))
        else:
            report("composing", min(state["count"] / est_tokens, 0.98))

    started = time.time()
    # _request: hàm dựng SongRequest của yue2-infer 0.1.6 (kiểm tra cot/seed/cfg hợp lệ)
    request = pipe._request(
        job["style"], job["lyrics"], cot=job["cot"], seed=job["seed"],
        cfg_scale=job.get("cfg_scale"), id="song", abc=None if job.get("line") else job.get("abc"),
    )
    line = job.get("line")
    if line:
        report("composing", 0.0, force=True)
        prefix, tokens, new_tokens = _sing_line(pipe, request, line, cancelled, on_token)
        score, truncated = {"tokens": new_tokens}, {}
    else:
        report("planning", 0.0, force=True)
        plan = pipe.plan(request=request, cancelled=cancelled, on_token=on_token)
        state["count"] = 0
        report("composing", 0.0, force=True)
        semantic = pipe.generate_semantic(plan, cancelled=cancelled, on_token=on_token)
        prefix, tokens = semantic.plan.prefix, semantic.tokens
        score = {"tokens": [int(t) for t in tokens], "abc_ids": [int(t) for t in plan.abc_ids]}
        truncated = {"abc": bool(plan.truncated), "semantic": bool(semantic.truncated)}

    report("synthesizing", 0.0, force=True)
    model = pipe._load_model(for_nar=True)
    config = pipe.generation_config
    latents = nar_synthesize(
        model, prefix, tokens, request.seed,
        steps=config.ode_steps, context=config.context, offload_ar=pipe.offload_ar,
        query_chunk_size=getattr(pipe, "_nar_query_chunk", None),
        cancelled=cancelled, on_progress=lambda done, total: report("synthesizing", done / max(total, 1)),
    ).detach().float().cpu().numpy()
    if cancelled():
        raise InterruptedError("Cancelled before decoding")

    report("decoding", 0.0, force=True)
    audio = pipe.decode(latents)

    out_dir = JOBS_DIR / job_id
    out_dir.mkdir(parents=True, exist_ok=True)
    out_path = out_dir / "audio.flac"
    sf.write(str(out_path), audio, 48000, subtype="PCM_24")
    audio_seconds = round(len(audio) / 48000, 2)
    del audio, latents
    (out_dir / "score.json").write_text(json.dumps(score))

    voice: dict = {}
    if with_voice:
        free_gpu()  # trả bộ nhớ tạm của YuE2 trước khi chạy Seed-VC / RoFormer trên cùng card
        voice = convert_voice(job, out_path, audio_seconds, report, cancelled)

    emit(("done", job_id, {
        "audio_path": str(out_path),
        "original_path": voice.get("original_path"),
        "has_original": bool(voice.get("original_path")),
        "voice_error": voice.get("error"),
        "audio_seconds": audio_seconds,
        "gen_seconds": round(time.time() - started, 1),
        "semantic_tokens": len(tokens),
        "truncated": truncated,
        "has_score": True,
    }))


def gpu_main(gpu_index: int, job_q, event_q, cancel_ev, model: str, vae: str) -> None:
    """Tiến trình con cho một card GPU: nạp YuE2 một lần rồi nhận việc tuần tự."""
    os.environ["CUDA_VISIBLE_DEVICES"] = str(gpu_index)
    log = logging.getLogger(f"gpu{gpu_index}")

    def emit(event):
        event_q.put(event)

    try:
        import gc
        # pyrefly: ignore [missing-import]
        import torch
        # pyrefly: ignore [missing-import]
        import soundfile as sf
        # pyrefly: ignore [missing-import]
        from yue2 import YuE2Pipeline
        # pyrefly: ignore [missing-import]
        from yue2.nar import synthesize as nar_synthesize

        name = torch.cuda.get_device_name(0)
        major, _minor = torch.cuda.get_device_capability(0)
        # T4 (7.5) không có FlashAttention/CUDA Graph của YuE2 -> chế độ eager
        backend = "torch" if major >= 8 else "torch-eager"
        log.info(f"Đang nạp YuE2 lên {name} (backend={backend}, model={model})...")
        started = time.time()
        pipe = YuE2Pipeline.from_pretrained(
            model, vae=vae, device="cuda:0", backend=backend, progress=False, verify_hashes=False,
        )
        pipe._load_model()  # đưa trọng số lên GPU ngay để việc đầu tiên không phải chờ
        # T4: chia khúc attention của bước tổng hợp âm thanh để bài 3–5 phút không hết VRAM
        pipe._nar_query_chunk = NAR_QUERY_CHUNK if (major < 8 and NAR_QUERY_CHUNK) else None
        if pipe._nar_query_chunk:
            log.info(f"GPU {gpu_index}: chia attention tổng hợp âm thanh theo khúc {pipe._nar_query_chunk} (tiết kiệm VRAM)")
        emit(("ready", gpu_index, {"name": name, "backend": backend,
                                   "load_seconds": round(time.time() - started, 1)}))
        log.info(f"✅ GPU {gpu_index} sẵn sàng sau {time.time() - started:.0f} giây")
    except Exception as exc:
        emit(("fatal", gpu_index, f"{type(exc).__name__}: {exc}", traceback.format_exc()))
        return

    def free_gpu() -> None:
        gc.collect()
        torch.cuda.empty_cache()

    while True:
        job = job_q.get()
        if job is None:
            break
        job_id = job["id"]
        log.info(f"▶️ Bắt đầu việc {job_id} (cot={job['cot']}, seed={job['seed']})")
        try:
            _run_job(pipe, nar_synthesize, sf, job, cancel_ev, emit, free_gpu)
            log.info(f"✅ Xong việc {job_id}")
        except InterruptedError:
            emit(("cancelled", job_id))
            log.info(f"⏹️ Đã hủy việc {job_id}")
        except Exception as exc:
            emit(("failed", job_id, f"{type(exc).__name__}: {exc}"))
            log.error(f"❌ Việc {job_id} lỗi:\n{traceback.format_exc()}")
        finally:
            gc.collect()
            torch.cuda.empty_cache()


# ═══════════════════════════════ TIẾN TRÌNH ĐIỀU PHỐI ═══════════════════════════════

def detect_gpu_count() -> int:
    try:
        out = subprocess.run(
            ["nvidia-smi", "--query-gpu=name", "--format=csv,noheader"],
            capture_output=True, text=True, check=True,
        ).stdout
        return len([line for line in out.splitlines() if line.strip()])
    except Exception:
        return 0


class Gateway:
    """Giữ hàng đợi việc, chia việc cho card rảnh, nhận tiến trình từ các tiến trình GPU."""

    def __init__(self) -> None:
        self.ctx = mp.get_context("spawn")
        self.event_q = self.ctx.Queue()
        self.lock = threading.RLock()
        self.jobs: dict[str, dict] = {}
        self.pending: deque[str] = deque()
        self.gpus: list[dict] = []
        self.last_activity = time.time()
        self.started_at = time.time()
        self.stopping = False
        self.server = None  # uvicorn.Server, gán khi chạy
        self.voice_state = "disabled"   # disabled | installing | ready | failed
        self.voice_error: str | None = None
        self.tts = Tts(self)
        self.draw = draw_worker.Draw(self) if draw_worker and draw_worker.ENABLE_DRAW else None

    # ── Vòng đời ────────────────────────────────────────────────────────────
    def start(self) -> None:
        JOBS_DIR.mkdir(parents=True, exist_ok=True)
        count = min(detect_gpu_count(), MAX_GPUS)
        if count == 0:
            logger.error("❌ Không thấy GPU nào. Hãy bật Accelerator GPU T4 x2 trên Kaggle.")
        for index in range(count):
            self.gpus.append({"index": index, "state": "loading", "job_id": None, "name": None,
                              "backend": None, "error": None, "restarts": 0, "load_seconds": None,
                              "proc": None})
        # Nạp lần lượt từng card: card đầu được trọn băng thông đọc ổ /kaggle/input nên sẵn sàng sớm hơn
        # (nhận việc ngay), card sau đọc lại từ bộ đệm RAM nên nạp nhanh.
        if self.gpus:
            self._spawn(0)
        threading.Thread(target=self._event_loop, name="events", daemon=True).start()
        threading.Thread(target=self._watchdog, name="watchdog", daemon=True).start()
        if ENABLE_VOICE_CLONE:
            self.voice_state = "installing"
            threading.Thread(target=self._install_voice, name="voice-install", daemon=True).start()
        if ENABLE_TTS and count:
            threading.Thread(target=self.tts.install, name="tts-install", daemon=True).start()
        if self.draw and count:
            threading.Thread(target=self.draw.install, name="draw-install", daemon=True).start()
        logger.info(f"🚀 Music worker v{WORKER_VERSION}: {count} GPU | model={MODEL} | idle={IDLE_MINUTES} phút")

    def _install_voice(self) -> None:
        try:
            install_voice_tools()
            self.voice_state = "ready"
        except Exception as exc:
            self.voice_state = "failed"
            self.voice_error = f"{type(exc).__name__}: {str(exc)[-400:]}"
            SVC_DIR.mkdir(parents=True, exist_ok=True)
            (SVC_DIR / "failed").write_text(self.voice_error)
            logger.error(f"❌ Không cài được bộ đổi giọng hát:\n{traceback.format_exc()}")

    def _spawn(self, index: int) -> None:
        gpu = self.gpus[index]
        gpu["job_q"] = self.ctx.Queue()
        gpu["cancel_ev"] = self.ctx.Event()
        gpu["proc"] = self.ctx.Process(
            target=gpu_main, name=f"gpu{index}",
            args=(index, gpu["job_q"], self.event_q, gpu["cancel_ev"], MODEL, VAE), daemon=True,
        )
        gpu["state"] = "loading"
        gpu["proc"].start()

    def shutdown(self, reason: str) -> None:
        with self.lock:
            if self.stopping:
                return
            self.stopping = True
        logger.info(f"🛑 Dừng worker: {reason}")
        for gpu in self.gpus:
            if gpu.get("proc") is None:
                continue
            try:
                gpu["job_q"].put(None)
            except Exception:
                pass
        self.tts.stop()
        time.sleep(2)
        for gpu in self.gpus:
            proc = gpu.get("proc")
            if proc is not None and proc.is_alive():
                proc.terminate()
        if self.server is not None:
            self.server.should_exit = True

    # ── Hàng đợi ────────────────────────────────────────────────────────────
    def submit(self, payload: dict) -> dict:
        job_id = uuid.uuid4().hex[:12]
        voice_ref = None
        if payload.get("voice_ref_bytes"):
            job_dir = JOBS_DIR / job_id
            job_dir.mkdir(parents=True, exist_ok=True)
            voice_ref = job_dir / "voice_ref.wav"
            voice_ref.write_bytes(payload["voice_ref_bytes"])
        job = {
            "id": job_id,
            "title": payload.get("title") or "",
            "status": "queued",
            "stage": "queued",
            "progress": 0.0,
            "created_at": time.time(),
            "started_at": None,
            "finished_at": None,
            "gpu": None,
            "error": None,
            "result": None,
            "request": {
                "style": payload["style"],
                "lyrics": payload["lyrics"],
                "cot": payload["cot"],
                "seed": payload["seed"],
                "cfg_scale": payload.get("cfg_scale"),
                "est_seconds": payload["line"]["frames"] / TOKENS_PER_SECOND if payload.get("line")
                else estimate_song_seconds(payload["lyrics"]),
                "line": payload.get("line"),
                "abc": payload.get("abc"),
                "voice_ref": str(voice_ref) if voice_ref else None,
            },
        }
        with self.lock:
            self.jobs[job_id] = job
            self.pending.append(job_id)
            self.last_activity = time.time()
            self._dispatch()
        return job

    def _dispatch(self) -> None:
        """Giao việc đang chờ cho card đang rảnh (gọi khi đã giữ self.lock)."""
        for gpu in self.gpus:
            if not self.pending:
                return
            if gpu["state"] != "ready" or gpu["job_id"] is not None:
                continue
            if gpu["index"] == self.tts.gpu and self.tts.alive:
                if self.tts.active:
                    continue  # đợi câu đang đọc xong, rồi mới nhường card cho bài hát
                self.tts.stop()
            job_id = self.pending.popleft()
            job = self.jobs.get(job_id)
            if job is None or job["status"] != "queued":
                continue
            gpu["job_id"] = job_id
            gpu["cancel_ev"].clear()  # xóa cờ hủy TRƯỚC khi giao việc để không mất lệnh hủy đến sau
            job.update(status="running", stage="planning", started_at=time.time(), gpu=gpu["index"])
            gpu["job_q"].put({"id": job_id, **job["request"]})

    def cancel(self, job_id: str) -> dict:
        with self.lock:
            job = self.jobs[job_id]
            if job["status"] == "queued":
                try:
                    self.pending.remove(job_id)
                except ValueError:
                    pass
                job.update(status="cancelled", stage="cancelled", finished_at=time.time())
            elif job["status"] == "running":
                gpu = self.gpus[job["gpu"]]
                if gpu["job_id"] == job_id:
                    gpu["cancel_ev"].set()
                job["stage"] = "cancelling"
            return job

    def delete(self, job_id: str) -> None:
        with self.lock:
            job = self.jobs.get(job_id)
            if job is None:
                return
            if job["status"] in ("queued", "running"):
                self.cancel(job_id)
                if job["status"] == "running":
                    job["delete_when_done"] = True
                    return
            self.jobs.pop(job_id, None)
        shutil.rmtree(JOBS_DIR / job_id, ignore_errors=True)

    # ── Sự kiện từ tiến trình GPU ───────────────────────────────────────────
    def _event_loop(self) -> None:
        while not self.stopping:
            try:
                event = self.event_q.get(timeout=1.0)
            except queue_mod.Empty:
                continue
            except (EOFError, OSError):
                return
            try:
                self._handle(event)
            except Exception:
                logger.error(f"Lỗi xử lý sự kiện {event[:2]}:\n{traceback.format_exc()}")

    def _finish_job(self, job_id: str, **fields) -> None:
        job = self.jobs.get(job_id)
        if job is None:
            return
        job.update(finished_at=time.time(), **fields)
        for gpu in self.gpus:
            if gpu["job_id"] == job_id:
                gpu["job_id"] = None
        self.last_activity = time.time()
        if job.pop("delete_when_done", False):
            self.jobs.pop(job_id, None)
            shutil.rmtree(JOBS_DIR / job_id, ignore_errors=True)

    def _handle(self, event: tuple) -> None:
        kind = event[0]
        with self.lock:
            if kind in ("ready", "fatal") and self.gpus[event[1]]["state"] == "drawing":
                pass  # tin đến muộn của tiến trình vừa bị cất đi để nhường card cho phần vẽ
            elif kind == "ready":
                _, index, info = event
                gpu = self.gpus[index]
                gpu.update(state="ready", error=None, name=info["name"], backend=info["backend"],
                           load_seconds=info["load_seconds"])
            elif kind == "fatal":
                _, index, message, trace = event
                logger.error(f"❌ GPU {index} không nạp được model: {message}\n{trace}")
                self.gpus[index].update(state="failed", error=message)
            if kind in ("ready", "fatal") and not self.stopping:
                self._spawn_waiting()
            elif kind == "progress":
                _, job_id, stage, percent = event
                job = self.jobs.get(job_id)
                if job is not None and job["status"] == "running":
                    if job["stage"] != "cancelling":
                        job["stage"] = stage
                    job["progress"] = max(job["progress"], percent)
            elif kind == "done":
                _, job_id, result = event
                self._finish_job(job_id, status="completed", stage="completed", progress=100.0, result=result)
            elif kind == "failed":
                _, job_id, message = event
                self._finish_job(job_id, status="failed", stage="failed", error=message)
            elif kind == "cancelled":
                _, job_id = event
                self._finish_job(job_id, status="cancelled", stage="cancelled")
            self._dispatch()

    def _spawn_waiting(self) -> None:
        """Nạp card còn chờ tới lượt (gọi khi đã giữ khóa)."""
        waiting = next((g for g in self.gpus if g.get("proc") is None and g["state"] == "loading"), None)
        if waiting is not None:
            self._spawn(waiting["index"])

    # ── Giám sát: tiến trình GPU chết, dọn file cũ, tự tắt khi rảnh ─────────
    def _watchdog(self) -> None:
        while not self.stopping:
            time.sleep(10)
            with self.lock:
                if self.stopping:  # đang tắt bình thường: tiến trình GPU thoát là đúng, không báo lỗi
                    break
                for gpu in self.gpus:
                    proc = gpu.get("proc")
                    if proc is None or proc.is_alive() or gpu["state"] == "failed":
                        continue
                    message = f"Tiến trình GPU {gpu['index']} dừng đột ngột (mã {proc.exitcode})"
                    logger.error(f"❌ {message}")
                    if gpu["job_id"]:
                        self._finish_job(gpu["job_id"], status="failed", stage="failed", error=message)
                    if gpu["restarts"] < MAX_GPU_RESTARTS:
                        gpu["restarts"] += 1
                        logger.info(f"🔁 Khởi động lại GPU {gpu['index']} (lần {gpu['restarts']})")
                        self._spawn(gpu["index"])
                    else:
                        gpu.update(state="failed", error=message)
                if not any(g["state"] == "loading" and g.get("proc") for g in self.gpus):
                    self._spawn_waiting()  # card đầu bị mượn đi vẽ khi đang nạp thì không ai gọi card sau
                busy = (bool(self.pending) or any(g["job_id"] for g in self.gpus) or bool(self.tts.active)
                        or bool(self.draw and self.draw.active))
                if busy:
                    self.last_activity = time.time()
                cutoff = time.time() - JOB_TTL_HOURS * 3600
                for job_id in [j["id"] for j in self.jobs.values()
                               if j["finished_at"] and j["finished_at"] < cutoff]:
                    self.jobs.pop(job_id, None)
                    shutil.rmtree(JOBS_DIR / job_id, ignore_errors=True)
                idle_for = time.time() - self.last_activity
            if IDLE_MINUTES > 0 and not busy and idle_for > IDLE_MINUTES * 60:
                self.shutdown(f"không có việc trong {IDLE_MINUTES:.0f} phút (tiết kiệm quota GPU)")
                return

    # ── Thông tin trả về API ────────────────────────────────────────────────
    def public_job(self, job: dict) -> dict:
        position = None
        if job["status"] == "queued":
            try:
                position = list(self.pending).index(job["id"]) + 1
            except ValueError:
                position = None
        result = dict(job["result"]) if job["result"] else None
        if result:
            result.pop("audio_path", None)
            result.pop("original_path", None)
        return {
            "id": job["id"],
            "title": job["title"],
            "status": job["status"],
            "stage": job["stage"],
            "progress": job["progress"],
            "queue_position": position,
            "gpu": job["gpu"],
            "created_at": job["created_at"],
            "started_at": job["started_at"],
            "finished_at": job["finished_at"],
            "elapsed_seconds": round((job["finished_at"] or time.time()) - job["started_at"], 1)
            if job["started_at"] else None,
            "estimated_song_seconds": job["request"]["est_seconds"],
            "seed": job["request"]["seed"],
            "cot": job["request"]["cot"],
            "voice_clone": bool(job["request"].get("voice_ref")),
            "error": job["error"],
            "result": result,
        }

    def health(self) -> dict:
        with self.lock:
            idle_left = None
            if IDLE_MINUTES > 0:
                idle_left = max(0, round(IDLE_MINUTES * 60 - (time.time() - self.last_activity)))
            return {
                "status": "ok",
                "service": "yue2-music-worker",
                "version": WORKER_VERSION,
                "model": MODEL,
                "auth_required": bool(API_KEY),
                "uptime_seconds": round(time.time() - self.started_at),
                "idle_minutes": IDLE_MINUTES,
                "idle_shutdown_in_seconds": idle_left,
                "ready_gpus": sum(1 for g in self.gpus if g["state"] == "ready"),
                "tts": {"state": self.tts.state, "error": self.tts.error},
                "draw": {"state": self.draw.state, "error": self.draw.error} if self.draw else {"state": "disabled", "error": None},
                "voice_clone": {"state": self.voice_state, "error": self.voice_error},
                "gpus": [{k: g[k] for k in ("index", "state", "name", "backend", "job_id", "error", "load_seconds")}
                         for g in self.gpus],
                "queue": {
                    "queued": len(self.pending),
                    "running": sum(1 for g in self.gpus if g["job_id"]),
                },
            }


# ═══════════════════════════════ API ═══════════════════════════════

def create_app():
    from fastapi import Depends, FastAPI, Header, HTTPException, Request
    from fastapi.concurrency import run_in_threadpool
    from fastapi.middleware.cors import CORSMiddleware
    from fastapi.responses import FileResponse, Response
    from pydantic import BaseModel, Field

    gateway = Gateway()

    @asynccontextmanager
    async def lifespan(_app):
        gateway.start()
        yield
        gateway.shutdown("máy chủ tắt")

    app = FastAPI(title="YuE2 Music Worker", version=WORKER_VERSION, lifespan=lifespan)
    app.state.gateway = gateway
    app.add_middleware(CORSMiddleware, allow_origins=["*"], allow_methods=["*"], allow_headers=["*"])

    def require_key(x_worker_key: str | None = Header(default=None)) -> None:
        if API_KEY and (x_worker_key or "").strip() != API_KEY:
            raise HTTPException(status_code=401, detail="Sai hoặc thiếu mã bảo vệ worker (X-Worker-Key)")

    class LineRequest(BaseModel):
        """Hát lại một câu của bài đã tạo ở máy này hoặc máy khác (app gửi kèm mã âm thanh)."""
        tokens: list[int] = Field(..., max_length=9000)    # mã âm thanh từ đầu bài tới ngay trước câu
        abc_ids: list[int] = Field(default_factory=list, max_length=16384)
        frames: int = Field(..., ge=10, le=1500)           # số khung của câu, 25 khung mỗi giây
        back: int = Field(..., ge=0, le=1500)              # số khung nghe lại phía trước, để app so giờ và độ to

    class JobRequest(BaseModel):
        style: str = Field(..., min_length=1, max_length=1000)
        lyrics: str = Field(..., min_length=1, max_length=6000)
        cot: Literal["full", "melody", "off"] = "full"
        seed: int | None = Field(default=None, ge=0, lt=2**63)
        cfg_scale: float | None = Field(default=None, ge=0, le=20)
        title: str | None = Field(default=None, max_length=200)
        line: LineRequest | None = None
        # Bản nhạc soạn sẵn dạng ABC (nốt và hợp âm): có thì hát theo, không tự soạn
        abc: str | None = Field(default=None, min_length=20, max_length=30000)
        # WAV giọng đang hát (base64, tối đa ~25 giây) để đổi giọng ca sĩ sau khi tạo bài
        voice_ref_b64: str | None = Field(default=None, max_length=12_000_000)

    def get_job(job_id: str) -> dict:
        job = gateway.jobs.get(job_id)
        if job is None:
            raise HTTPException(status_code=404, detail="Không tìm thấy việc tạo nhạc")
        return job

    @app.get("/api/music/health")
    def health():
        return gateway.health()

    @app.post("/api/music/jobs", dependencies=[Depends(require_key)])
    def create_job(req: JobRequest):
        if gateway.stopping:
            raise HTTPException(status_code=503, detail="Worker đang tắt")
        if gateway.gpus and all(g["state"] == "failed" for g in gateway.gpus):
            raise HTTPException(status_code=503, detail="Không card GPU nào nạp được model, xem log worker")
        payload = req.model_dump()
        if payload["seed"] is None:
            payload["seed"] = random.randrange(0, 2**31)
        if req.abc and req.cot == "off":
            raise HTTPException(status_code=400, detail="Hát theo bản nhạc thì không dùng được chế độ Nhanh")
        if req.line and (req.line.back > len(req.line.tokens)
                         or any(not 0 <= t < 32768 for t in req.line.tokens)):
            raise HTTPException(status_code=400, detail="Dữ liệu câu hát không hợp lệ")
        voice_b64 = payload.pop("voice_ref_b64", None)
        if voice_b64:
            if not ENABLE_VOICE_CLONE:
                raise HTTPException(status_code=400, detail="Worker này tắt chức năng giọng hát clone")
            try:
                payload["voice_ref_bytes"] = base64.b64decode(voice_b64, validate=True)
            except (ValueError, TypeError):
                raise HTTPException(status_code=400, detail="Giọng hát mẫu không hợp lệ") from None
            if payload["voice_ref_bytes"][:4] != b"RIFF":
                raise HTTPException(status_code=400, detail="Giọng hát mẫu phải là file WAV")
        job = gateway.submit(payload)
        with gateway.lock:
            return gateway.public_job(job)

    @app.get("/api/music/jobs", dependencies=[Depends(require_key)])
    def list_jobs():
        with gateway.lock:
            return {"jobs": [gateway.public_job(j) for j in gateway.jobs.values()]}

    @app.get("/api/music/jobs/{job_id}", dependencies=[Depends(require_key)])
    def job_status(job_id: str):
        with gateway.lock:
            return gateway.public_job(get_job(job_id))

    @app.post("/api/music/jobs/{job_id}/cancel", dependencies=[Depends(require_key)])
    def cancel_job(job_id: str):
        get_job(job_id)
        job = gateway.cancel(job_id)
        with gateway.lock:
            return gateway.public_job(job)

    @app.get("/api/music/jobs/{job_id}/audio", dependencies=[Depends(require_key)])
    def job_audio(job_id: str, variant: Literal["main", "original"] = "main"):
        job = get_job(job_id)
        if job["status"] != "completed" or not job["result"]:
            raise HTTPException(status_code=409, detail="Bài hát chưa tạo xong")
        key = "original_path" if variant == "original" else "audio_path"
        if not job["result"].get(key):
            raise HTTPException(status_code=404, detail="Bài này không có bản giọng gốc")
        path = Path(job["result"][key])
        if not path.is_file():
            raise HTTPException(status_code=410, detail="File đã bị xóa trên worker")
        return FileResponse(str(path), media_type="audio/flac", filename=f"{job_id}.flac")

    @app.get("/api/music/jobs/{job_id}/score", dependencies=[Depends(require_key)])
    def job_score(job_id: str):
        get_job(job_id)
        path = JOBS_DIR / job_id / "score.json"
        if not path.is_file():
            raise HTTPException(status_code=404, detail="Bài này không có dữ liệu để hát lại từng câu")
        return FileResponse(str(path), media_type="application/json")

    @app.delete("/api/music/jobs/{job_id}", dependencies=[Depends(require_key)])
    def delete_job(job_id: str):
        get_job(job_id)
        gateway.delete(job_id)
        return {"ok": True}

    if gateway.draw:
        draw_worker.add_routes(app, gateway.draw, require_key)

    # ── Đọc giọng dùng chung GPU ────────────────────────────────────────────
    @app.get("/api/remote/health", dependencies=[Depends(require_key)])
    def tts_health():
        gpu = gateway.gpus[gateway.tts.gpu] if gateway.gpus else {}
        info = {"status": "ok", "provider": "Máy Nhạc AI (dùng chung)", "gpu_name": gpu.get("name") or "GPU"}
        with gateway.lock:
            if gateway.tts.state in ("off", "ready") and gateway.tts._song_first():
                return {**info, "busy": True}
        try:
            gateway.tts.wait_ready(25)
            status, _, body = gateway.tts.call("GET", "health", {}, None, 15)
            if status == 200:
                import json

                return {**json.loads(body), "provider": info["provider"]}
        except (TtsBusy, OSError) as exc:
            raise HTTPException(status_code=503, detail=str(exc)) from exc
        raise HTTPException(status_code=503, detail="Phần đọc giọng chưa sẵn sàng.")

    @app.api_route("/api/remote/{path:path}", methods=["GET", "POST"], dependencies=[Depends(require_key)])
    async def tts_proxy(path: str, request: Request):
        body = await request.body()
        headers = {k: request.headers[k] for k in ("content-type",) if k in request.headers}
        try:
            status, kind, data = await run_in_threadpool(gateway.tts.run, request.method, path, headers, body)
        except TtsBusy as exc:
            raise HTTPException(status_code=503, detail=str(exc)) from exc
        except OSError as exc:
            raise HTTPException(status_code=502, detail=f"Phần đọc giọng dừng đột ngột: {exc}") from exc
        return Response(content=data, status_code=status, media_type=kind)

    return app


def main() -> None:
    import uvicorn

    app = create_app()
    server = uvicorn.Server(uvicorn.Config(app, host="0.0.0.0", port=PORT, log_level="warning"))
    app.state.gateway.server = server
    server.run()


if __name__ == "__main__":
    main()
