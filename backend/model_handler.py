"""
model_handler.py
────────────────
Chứa toàn bộ logic liên quan đến OmniVoice (k2-fsa):
  - Load mô hình OmniVoice (gọi 1 lần khi startup).
  - create_voice_prompt(): trích xuất và lưu embedding VoiceClonePrompt (.pt).
  - generate_audio(): sinh âm thanh chất lượng cao 24,000 Hz với 3 chế độ:
      + Voice Cloning: dùng file .pt đã cache hoặc reference audio.
      + Voice Design: tạo giọng nói từ mô tả instruct.
      + Auto Voice: mô hình tự động chọn giọng phù hợp.
"""

import os
import sys
import time
import tempfile
import gc
import re
import logging
import threading
import functools
from pathlib import Path
# pyrefly: ignore [missing-import]
from dotenv import load_dotenv
# pyrefly: ignore [missing-import]
import soundfile as sf
# pyrefly: ignore [missing-import]
import numpy as np
# pyrefly: ignore [missing-import]
import torch
# pyrefly: ignore [missing-import]
import librosa

from omnivoice import OmniVoice, VoiceClonePrompt
from audio_processor import enhance_vocal_audio

_ENV_PATH = Path(__file__).resolve().parent / ".env"
_PARENT_ENV_PATH = Path(__file__).resolve().parent.parent / ".env"

def _safe_reload_dotenv():
    """Tải lại biến môi trường .env một cách an toàn mà không làm lỗi AssertionError trong worker threads."""
    try:
        if _ENV_PATH.exists():
            load_dotenv(str(_ENV_PATH), override=True)
        elif _PARENT_ENV_PATH.exists():
            load_dotenv(str(_PARENT_ENV_PATH), override=True)
    except Exception:
        pass

# Tự động tải biến môi trường ban đầu
_safe_reload_dotenv()

logger = logging.getLogger(__name__)


def ensure_windows_ssl_certs() -> None:
    """Tự động tích hợp chứng chỉ gốc Windows (CA Root) vào môi trường Python.
    Giải quyết triệt để lỗi SSL CERTIFICATE_VERIFY_FAILED khi máy tính cài đặt Antivirus
    (Kaspersky, Bitdefender, ESET, Avast...) hoặc mạng có HTTPS/SSL Inspection.
    """
    if sys.platform != "win32":
        return
    try:
        import ssl
        import certifi

        ctx = ssl.create_default_context()
        ctx.load_default_certs()
        der_certs = ctx.get_ca_certs(binary_form=True)
        if not der_certs:
            return

        with open(certifi.where(), "rb") as f:
            base_pem = f.read()

        win_pems = b"\n".join(ssl.DER_cert_to_PEM_cert(d).encode("ascii") for d in der_certs)
        combined = base_pem + b"\n" + win_pems

        bundle_path = os.path.join(tempfile.gettempdir(), "videotranslate_ca_bundle.pem")
        with open(bundle_path, "wb") as f:
            f.write(combined)

        os.environ["SSL_CERT_FILE"] = bundle_path
        os.environ["REQUESTS_CA_BUNDLE"] = bundle_path
        os.environ["CURL_CA_BUNDLE"] = bundle_path
        logger.info(f"🔒 Đã cấu hình CA Bundle Windows thành công ({len(der_certs)} chứng chỉ gốc).")
    except Exception as e:
        logger.warning(f"⚠️ Không thể cấu hình Windows SSL Root Certs: {e}")


# Kích hoạt hỗ trợ SSL Windows ngay khi nạp module
ensure_windows_ssl_certs()

# ─── Global model holder & thread lock ──────────────────────────────────────
_model: OmniVoice | None = None
_model_lock = threading.Lock()

# ─── Model Download & Loading State Tracker ─────────────────────────────────
TOTAL_MODEL_BYTES = 3_267_470_260  # ~3,116 MB
_model_status: dict = {
    "state": "idle",  # "idle" | "downloading" | "loading" | "ready" | "error"
    "is_cached": False,
    "is_loaded": False,
    "downloaded_bytes": 0,
    "total_bytes": TOTAL_MODEL_BYTES,
    "percent": 0.0,
    "speed_mbps": 0.0,
    "eta_seconds": 0,
    "error_message": None,
    "current_file": "",
}
_status_lock = threading.Lock()
_loader_thread: threading.Thread | None = None


def synchronized(lock: threading.Lock):
    """Decorator bảo đảm an toàn luồng (thread-safe) cho các tác vụ GPU/Inference."""
    def decorator(func):
        @functools.wraps(func)
        def wrapper(*args, **kwargs):
            with lock:
                return func(*args, **kwargs)
        return wrapper
    return decorator

# Chuẩn sample rate của OmniVoice là 24,000 Hz
SAMPLE_RATE = 24_000

# ─── Cấu hình mặc định tối ưu cho OmniVoice (k2-fsa) ──────────────────────────
OMNIVOICE_DEVICE = "cuda"
OMNIVOICE_DTYPE = "float16"
OMNIVOICE_MODEL_ID = "k2-fsa/OmniVoice"
MAX_CHUNK_CHARS = 450
TOKEN_PADDING_FACTOR = 1.0
ENABLE_WARMUP_ONCE = True
ENABLE_EMPTY_CACHE = False
CUDNN_BENCHMARK = True

DEFAULT_NUM_STEP = int(os.getenv("DEFAULT_NUM_STEP", "32"))
AUDIO_MP3_BACKEND = os.getenv("AUDIO_MP3_BACKEND", "auto").lower().strip()

def is_remote_gpu_enabled() -> bool:
    _safe_reload_dotenv()
    return (
        os.getenv("USE_REMOTE_GPU", "").lower() in ("true", "1", "yes")
        or os.getenv("USE_HUGGINGFACE_GPU", "").lower() in ("true", "1", "yes")
        or os.getenv("USE_COLAB_GPU", "").lower() in ("true", "1", "yes")
    )

def normalize_remote_gpu_url(url: str | None) -> str:
    """Chuẩn hóa URL của Remote GPU Worker (Google Colab / Hugging Face Spaces / Kaggle)."""
    if not url:
        return ""
    cleaned = url.strip()
    if not cleaned:
        return ""
    if not (cleaned.startswith("http://") or cleaned.startswith("https://")):
        cleaned = f"https://{cleaned}"

    # Tự động chuyển đổi dạng link HuggingFace spaces web: https://huggingface.co/spaces/{owner}/{space}
    # sang direct host: https://{owner}-{space}.hf.space
    hf_match = re.match(r"https?://huggingface\.co/spaces/([^/]+)/([^/?#]+)", cleaned, re.IGNORECASE)
    if hf_match:
        owner = hf_match.group(1).lower().replace("_", "-")
        space = hf_match.group(2).lower().replace("_", "-")
        cleaned = f"https://{owner}-{space}.hf.space"

    # Loại bỏ các endpoint phía sau nếu người dùng copy nhầm cả đường dẫn đầy đủ
    cleaned = cleaned.rstrip("/")
    for suffix in (
        "/api/remote/health",
        "/gradio_api/remote/health",
        "/api/remote",
        "/gradio_api/remote",
        "/health",
    ):
        if cleaned.endswith(suffix):
            cleaned = cleaned[:-len(suffix)]
    return cleaned.rstrip("/")


def is_shared_gpu() -> bool:
    """Đọc giọng bằng chính máy GPU của Nhạc AI (Cài đặt → Dùng chung với Nhạc AI)."""
    _safe_reload_dotenv()
    return os.getenv("REMOTE_GPU_SHARED", "").lower() in ("true", "1", "yes")


def _shared_on_demand() -> bool:
    """Máy chung trên Modal chỉ bật (và tính tiền) khi có yêu cầu: không được gọi thử lúc mở app."""
    return is_shared_gpu() and _is_modal(get_remote_gpu_url())


def _is_modal(url: str) -> bool:
    return ".modal.run" in url.lower()


def get_own_gpu_url() -> str:
    """Địa chỉ máy GPU riêng đã lưu, kể cả khi đang dùng chung máy của Nhạc AI."""
    _safe_reload_dotenv()
    raw = (
        os.getenv("REMOTE_GPU_URL")
        or os.getenv("HUGGINGFACE_GPU_URL")
        or os.getenv("COLAB_API_URL")
        or ""
    )
    return normalize_remote_gpu_url(raw)


def get_remote_gpu_url() -> str:
    if is_shared_gpu():
        from app.services.music.worker_client import get_worker_url
        return get_worker_url()
    return get_own_gpu_url()

# Tương thích ngược
USE_REMOTE_GPU = is_remote_gpu_enabled()
REMOTE_GPU_URL = get_remote_gpu_url()
USE_COLAB_GPU = USE_REMOTE_GPU
COLAB_API_URL = REMOTE_GPU_URL


def _remote_url(endpoint: str) -> str:
    """Tạo URL chính xác cho Remote Worker (Hugging Face Spaces dùng prefix /gradio_api/remote/, Colab dùng /api/remote/)."""
    base = get_remote_gpu_url()
    endpoint = endpoint.strip("/")
    if is_shared_gpu():
        return f"{base}/api/remote/{endpoint}"
    if "/remote/" in base:
        return f"{base}/{endpoint}"
    if "hf.space" in base.lower():
        return f"{base}/gradio_api/remote/{endpoint}"
    return f"{base}/api/remote/{endpoint}"


def _remote_headers() -> dict[str, str]:
    """Headers gửi sang Remote Worker, hỗ trợ bypass trang cảnh báo miễn phí của Ngrok và HuggingFace Token."""
    headers = {
        "ngrok-skip-browser-warning": "1",
        "User-Agent": "OmniVoice/1.0",
    }
    if is_shared_gpu():
        return _shared_headers()
    hf_token = os.getenv("HF_TOKEN") or os.getenv("HUGGINGFACE_TOKEN")
    if hf_token and hf_token.strip():
        headers["Authorization"] = f"Bearer {hf_token.strip()}"
    return headers


def _shared_headers() -> dict[str, str]:
    """Cùng cách đăng nhập với phần tạo nhạc: mật khẩu worker, thêm token nếu là Space riêng tư."""
    from app.services.music.worker_client import MusicWorkerClient
    return MusicWorkerClient()._headers()


SHARED_OLD_WORKER = ("Máy Nhạc AI đang chạy bản cũ, chưa biết đọc giọng. Hãy tạo lại máy: Modal thì vào Tạo nhạc → Máy chủ → Tạo GPU, "
                     "Kaggle hoặc Colab thì mở notebook bản mới rồi chạy lại.")
SHARED_OFF = "Máy Nhạc AI đang tắt hoặc mất kết nối. Hãy bật lại máy rồi thử lại."
SHARED_STARTING = "đang khởi động"  # có trong câu trả lời của worker khi phần đọc giọng chưa nạp xong
SHARED_START_SECONDS = 240


def ping_shared_gpu() -> tuple[bool, str, dict]:
    """Đánh thức máy Nhạc AI và chờ phần đọc giọng nạp xong. Trả về (được không, lý do, thông tin máy).
    Gọi được cả khi người dùng chưa lưu lựa chọn "dùng chung" (nút Kiểm tra trong Cài đặt)."""
    import httpx
    from app.services.music.worker_client import get_worker_url
    base = get_worker_url()
    if not base:
        return False, "Chưa có máy Nhạc AI. Vào Tạo nhạc → Máy chủ để thêm máy trước.", {}
    deadline, error = time.time() + SHARED_START_SECONDS, ""
    while time.time() < deadline:
        try:
            resp = httpx.get(f"{base}/api/remote/health", headers=_shared_headers(), follow_redirects=True,
                             timeout=SHARED_START_SECONDS if _is_modal(base) else 100.0)
        except Exception as exc:
            return False, f"Không kết nối được máy Nhạc AI. Hãy kiểm tra máy đã bật chưa. ({type(exc).__name__})", {}
        if resp.status_code == 200:
            try:
                return True, "", resp.json()
            except ValueError:
                return False, "Địa chỉ này không phải máy Nhạc AI.", {}
        error = _shared_error(resp) or _remote_error(resp)
        if resp.status_code != 503 or SHARED_STARTING not in error:
            break
        time.sleep(3)
    return False, error, {}


def _post_remote(endpoint: str, **kwargs):
    """Gửi việc sang máy GPU. Máy dùng chung vừa nhường card cho bài hát thì phải nạp lại phần đọc giọng: chờ rồi gửi lại."""
    import httpx
    deadline = time.time() + SHARED_START_SECONDS
    while True:
        resp = httpx.post(_remote_url(endpoint), headers=_remote_headers(), timeout=300.0, follow_redirects=True, **kwargs)
        if not (resp.status_code == 503 and is_shared_gpu() and SHARED_STARTING in _remote_error(resp) and time.time() < deadline):
            return resp
        time.sleep(3)


def _shared_error(resp) -> str:
    try:
        detail = str(resp.json().get("detail") or "")
    except Exception:
        detail = ""
    if resp.status_code == 401:
        return "Sai mật khẩu máy Nhạc AI. Vào Tạo nhạc → Máy chủ để nhập lại."
    if resp.status_code == 404:
        # ngrok/cloudflared cũng trả 404 khi máy đã tắt; máy còn sống thì trả JSON có "detail"
        return SHARED_OLD_WORKER if detail else SHARED_OFF
    if resp.status_code == 503 and detail:
        return detail
    return SHARED_OFF if resp.status_code in (502, 503, 504, 530) else ""


def _remote_error(resp) -> str:
    """Câu báo lỗi dễ hiểu từ phản hồi của máy GPU online."""
    body = (resp.text or "").strip()
    if is_shared_gpu() and (known := _shared_error(resp)):
        return known
    # Space ZeroGPU hết lượt chỉ trả về đúng dòng "Internal Server Error", không kèm lý do
    if "quota" in body.lower() or (resp.status_code == 500 and body == "Internal Server Error" and ".hf.space" in str(resp.request.url)):
        return ("Máy GPU miễn phí trên Hugging Face không nhận việc, thường là do đã dùng hết lượt trong ngày. "
                "Hãy thử lại sau vài giờ, hoặc đổi sang máy GPU khác (Kaggle, Colab) trong Cài đặt.")
    return f"Lỗi từ Remote GPU Worker ({resp.status_code}): {body[:500]}"


_has_warmed_up = False
_is_remote_gpu_online = False

# Hugging Face Space đang ngủ cần 30 giây - vài phút để thức dậy: chờ lâu hơn và thử lại nhiều lần
REMOTE_HEALTH_TIMEOUT = 30.0
REMOTE_STARTUP_ATTEMPTS = 6
_remote_recheck_lock = threading.Lock()


def _mark_remote_online() -> None:
    global _is_remote_gpu_online
    _is_remote_gpu_online = True
    with _status_lock:
        _model_status.update(state="ready", is_loaded=True, is_cached=True, percent=100.0, current_file="Cloud GPU Online", error_message=None)


def forget_remote_gpu() -> None:
    """Vừa đổi máy GPU trong Cài đặt: quên trạng thái của máy cũ, lần dùng tới sẽ kiểm tra máy mới."""
    global _is_remote_gpu_online
    _is_remote_gpu_online = False


def _recheck_remote_gpu(timeout: float = REMOTE_HEALTH_TIMEOUT) -> bool:
    """Kiểm tra lại Cloud GPU khi đang bị đánh dấu mất kết nối (vd: Space ngủ lúc mở app, sau đó đã thức).
    Trả về True nếu Worker đang hoạt động."""
    global _is_remote_gpu_online
    if _is_remote_gpu_online:
        return True
    with _remote_recheck_lock:
        if _is_remote_gpu_online:
            return True
        if is_shared_gpu():
            ok, error, _ = (True, "", {}) if _shared_on_demand() and get_remote_gpu_url() else ping_shared_gpu()
            if not ok:
                raise RuntimeError(error)
            _mark_remote_online()
            return True
        try:
            # pyrefly: ignore [missing-import]
            import httpx
            resp = httpx.get(_remote_url("health"), headers=_remote_headers(), timeout=timeout)
            if resp.status_code == 200:
                _is_remote_gpu_online = True
                with _status_lock:
                    _model_status["state"] = "ready"
                    _model_status["is_loaded"] = True
                    _model_status["percent"] = 100.0
                    _model_status["current_file"] = "Cloud GPU Online"
                    _model_status["error_message"] = None
                logger.info("🚀 Kiểm tra lại: kết nối Cloud GPU thành công.")
                return True
            logger.warning(f"⚠️ Kiểm tra lại Cloud GPU trả về mã lỗi {resp.status_code}.")
        except Exception as e:
            logger.warning(f"⚠️ Kiểm tra lại Cloud GPU thất bại ({e}).")
    return False


def load_model(force_local: bool = False) -> None:
    """
    Load OmniVoice vào VRAM / RAM.
    Gọi hàm này duy nhất một lần trong FastAPI lifespan startup.
    Nếu bật USE_REMOTE_GPU và force_local=False, sẽ kiểm tra kết nối Cloud GPU. Nếu kết nối thành công, không tải local model.
    Nếu Cloud GPU offline hoặc lỗi (hoặc force_local=True), TỰ ĐỘNG FALLBACK tải mô hình vào GPU/CPU máy local.
    """
    global _model, _is_remote_gpu_online
    if _model is not None:
        logger.info("Mô hình OmniVoice đã được tải trước đó, bỏ qua.")
        return

    # ─── Interleaving Security Check (Ràng buộc khoá lõi) ─────────────────────
    try:
        from app.core.licensing.verifier import get_public_key_fingerprint
        fp = get_public_key_fingerprint()
        if fp != "1e60524a789995c8fd08dba9b32c4fe0dbe827523792ebca2a4d54d95b6f619d":
            logger.error("🚨 [Interleaving] Tính toàn vẹn của module bản quyền bị xâm phạm!")
            raise RuntimeError("Chữ ký an ninh hệ thống không khớp. Không thể nạp mô hình AI.")
    except Exception as e:
        logger.error(f"❌ Kiểm tra an ninh Interleaving thất bại: {e}")
        raise

    # ─── Chế độ Cloud GPU Worker (Hugging Face / Colab) ───────────────────────────
    if not force_local and is_remote_gpu_enabled() and get_remote_gpu_url():
        if is_shared_gpu():
            return  # _recheck_remote_gpu lo việc đánh thức máy chung
        target_health = _remote_url("health")
        logger.info(f"🌐 Đang kiểm tra kết nối Cloud GPU tại: {target_health} …")
        try:
            # pyrefly: ignore [missing-import]
            import httpx
            resp = httpx.get(target_health, headers=_remote_headers(), timeout=5.0)
            if resp.status_code == 200:
                try:
                    data = resp.json()
                    gpu_name = data.get("gpu_name", "Cloud GPU")
                    vram = data.get("vram_total_gb", "Auto")
                    provider = data.get("provider", "Cloud GPU")
                    logger.info(f"🚀 Kết nối Cloud GPU thành công! [{provider} - {gpu_name} ({vram}GB)]")
                except Exception:
                    logger.info("🚀 Kết nối Cloud GPU thành công! (Cloud Worker đang hoạt động)")
                logger.info("⚡ Máy local KHÔNG cần tải mô hình vào RAM — toàn bộ tác vụ TTS sẽ gửi sang Cloud GPU.")
                _is_remote_gpu_online = True
                return
            else:
                logger.error(f"❌ Kiểm tra Cloud GPU trả về mã lỗi {resp.status_code}: {resp.text}")
        except Exception as e:
            logger.error(f"❌ Không thể kết nối tới GPU Online ({e}).")
        _is_remote_gpu_online = False
        logger.warning("⚠️ Chế độ GPU Online đang bật nhưng không kết nối được tới Worker. Hệ thống sẽ không tự ý tải mô hình nặng lên CPU local.")
        return

    # Xác định thiết bị tính toán cục bộ
    if OMNIVOICE_DEVICE == "cuda" and torch.cuda.is_available():
        device_map = "cuda:0"
        dtype_val = torch.float16 if OMNIVOICE_DTYPE == "float16" else torch.float32
        if CUDNN_BENCHMARK:
            torch.backends.cudnn.benchmark = True
            logger.info("⚡ Đã bật torch.backends.cudnn.benchmark để tối ưu tốc độ tính toán ma trận.")
    else:
        device_map = "cpu"
        dtype_val = torch.float32

    logger.info(
        f"🚀 Đang tải mô hình {OMNIVOICE_MODEL_ID} (Device={device_map}, Dtype={dtype_val}) …"
    )

    _model = OmniVoice.from_pretrained(
        OMNIVOICE_MODEL_ID,
        device_map=device_map,
        dtype=dtype_val,
    )

    # Cấu hình hệ số đệm độ dài token (mặc định 1.0 = chuẩn gốc của OmniVoice)
    # Tuyệt đối không tự ý nhân > 1.0 (như 1.20) vì sẽ làm dư thừa token diffusion,
    # khiến mô hình bị vấp, lặp từ, ậm ừ hoặc kéo dài âm vô lý ở cuối câu.
    token_padding_factor = TOKEN_PADDING_FACTOR
    if token_padding_factor != 1.0:
        orig_est = _model._estimate_target_tokens

        def calibrated_estimate_target_tokens(text, ref_text, num_ref_audio_tokens, speed=1.0):
            est = orig_est(text, ref_text, num_ref_audio_tokens, speed=1.0)
            est = est * token_padding_factor
            if speed > 0 and speed != 1.0:
                est = est / (speed ** 0.8)
            return max(20, int(est))

        _model._estimate_target_tokens = calibrated_estimate_target_tokens
        logger.info(f"⚙️ Áp dụng TOKEN_PADDING_FACTOR = {token_padding_factor}")

    logger.info("✅ OmniVoice đã sẵn sàng phục vụ!")


def get_model(force_local: bool = False) -> OmniVoice:
    """Trả về OmniVoice instance đã load. Tự động load nếu chưa khởi tạo."""
    global _model
    with _status_lock:
        state = _model_status.get("state")
        if state == "downloading":
            pct = _model_status.get("percent", 0.0)
            raise RuntimeError(f"Mô hình AI OmniVoice đang được tải về máy ({pct}%). Vui lòng đợi hoàn tất trước khi tạo âm thanh.")
        elif state == "loading":
            raise RuntimeError("Mô hình AI OmniVoice đang được nạp vào bộ nhớ RAM / GPU. Vui lòng đợi trong giây lát.")
        elif state == "error":
            err = _model_status.get("error_message") or "Lỗi chưa xác định"
            raise RuntimeError(f"Không thể sử dụng mô hình AI do lỗi tải/nạp: {err}")

    if _model is None:
        logger.info("🔄 OmniVoice chưa tải hoặc đã bị offload, tiến hành nạp lại...")
        load_model(force_local=force_local)
    return _model


def is_omnivoice_cached() -> bool:
    """Kiểm tra xem mô hình k2-fsa/OmniVoice đã có trong cache ổ cứng cục bộ chưa."""
    try:
        from huggingface_hub import try_to_load_from_cache
        main_model = try_to_load_from_cache(OMNIVOICE_MODEL_ID, "model.safetensors")
        audio_tok = try_to_load_from_cache(OMNIVOICE_MODEL_ID, "audio_tokenizer/model.safetensors")
        return bool(
            isinstance(main_model, str) and os.path.isfile(main_model) and
            isinstance(audio_tok, str) and os.path.isfile(audio_tok)
        )
    except Exception:
        return False


def get_current_cache_bytes() -> int:
    """Đo tổng dung lượng file đã tải về trong thư mục cache của OmniVoice."""
    cache_dir = Path.home() / ".cache" / "huggingface" / "hub" / f"models--{OMNIVOICE_MODEL_ID.replace('/', '--')}"
    if not cache_dir.exists():
        return 0
    total = 0
    try:
        for p in cache_dir.rglob("*"):
            if p.is_file() and not p.is_symlink():
                try:
                    total += p.stat().st_size
                except Exception:
                    pass
    except Exception:
        pass
    return total


def get_model_status() -> dict:
    """Trả về trạng thái hiện tại của quá trình tải/nạp mô hình OmniVoice."""
    with _status_lock:
        return dict(_model_status)


def _background_model_loader() -> None:
    """Luồng chạy ngầm: kiểm tra Cloud GPU -> tải mô hình từ HF nếu chưa có -> nạp vào RAM/GPU."""
    global _model, _is_remote_gpu_online
    ensure_windows_ssl_certs()

    # 1. Kiểm tra Remote GPU nếu được bật
    if is_remote_gpu_enabled() and get_remote_gpu_url():
        if is_shared_gpu():
            # Máy chung có thể đang tắt vì chưa cần: không coi là lỗi, tới lúc đọc giọng mới gọi
            with _status_lock:
                _model_status.update(state="ready", is_loaded=True, percent=100.0, current_file="Máy Nhạc AI (dùng chung)", error_message=None)
            logger.info("🌐 Đọc giọng dùng chung máy GPU của Nhạc AI, sẽ kết nối khi cần.")
            return
        target_health = _remote_url("health")
        import httpx
        attempt = 0
        # Thử nhanh REMOTE_STARTUP_ATTEMPTS lần; sau đó báo lỗi nhưng vẫn thử lại ngầm mỗi 30 giây
        # cho tới khi Worker thức dậy (tự hết lỗi) hoặc người dùng tắt GPU Online
        while is_remote_gpu_enabled() and not _is_remote_gpu_online:
            attempt += 1
            if attempt <= REMOTE_STARTUP_ATTEMPTS:
                with _status_lock:
                    _model_status["state"] = "loading"
                    _model_status["current_file"] = (
                        "Đang kiểm tra kết nối Cloud GPU Worker..." if attempt == 1
                        else f"GPU Online đang khởi động, thử lại lần {attempt}/{REMOTE_STARTUP_ATTEMPTS}..."
                    )
            try:
                resp = httpx.get(target_health, headers=_remote_headers(), timeout=REMOTE_HEALTH_TIMEOUT)
                if resp.status_code == 200:
                    _is_remote_gpu_online = True
                    with _status_lock:
                        _model_status["state"] = "ready"
                        _model_status["is_loaded"] = True
                        _model_status["is_cached"] = True
                        _model_status["percent"] = 100.0
                        _model_status["current_file"] = "Cloud GPU Online"
                        _model_status["error_message"] = None
                    logger.info("🚀 Kết nối Cloud GPU thành công. Hệ thống sẵn sàng!")
                    return
                if attempt <= REMOTE_STARTUP_ATTEMPTS:
                    logger.warning(f"⚠️ Cloud GPU trả về mã {resp.status_code} (lần {attempt}/{REMOTE_STARTUP_ATTEMPTS}).")
            except Exception as e:
                if attempt <= REMOTE_STARTUP_ATTEMPTS:
                    logger.warning(f"⚠️ Chưa kết nối được Cloud GPU (lần {attempt}/{REMOTE_STARTUP_ATTEMPTS}): {e}")
            if _is_remote_gpu_online:  # một yêu cầu TTS đã kiểm tra lại thành công trong lúc chờ
                return
            if attempt == REMOTE_STARTUP_ATTEMPTS:
                # GPU Online đang bật thì TTS không dùng mô hình local -> KHÔNG nạp mô hình nặng lên CPU
                # (trước đây nạp ~1.5 phút làm backend đứng, giao diện thiếu icon, và cờ kẹt "mất kết nối" cả phiên)
                logger.warning("⚠️ Không kết nối được Cloud GPU sau nhiều lần thử. Không nạp mô hình lên CPU; tiếp tục thử lại ngầm mỗi 30 giây.")
                with _status_lock:
                    _model_status["state"] = "error"
                    _model_status["error_message"] = (
                        "Không kết nối được GPU Online. Ứng dụng tự thử lại mỗi 30 giây, "
                        "hoặc tắt GPU Online trong Cài đặt để chạy trên máy."
                    )
            time.sleep(5 if attempt < REMOTE_STARTUP_ATTEMPTS else 30)
        # Người dùng đã tắt GPU Online: bỏ trạng thái lỗi để giao diện không chặn tạo giọng (model local nạp khi cần)
        if not _is_remote_gpu_online:
            with _status_lock:
                if _model_status["state"] in ("error", "loading"):
                    _model_status["state"] = "idle"
                    _model_status["error_message"] = None
        return

    # 2. Kiểm tra xem model đã có trong cache chưa
    cached = is_omnivoice_cached()
    with _status_lock:
        _model_status["is_cached"] = cached

    if not cached:
        # Cần tải mô hình về máy (Lần đầu khởi chạy)
        cur_bytes = get_current_cache_bytes()
        with _status_lock:
            _model_status["state"] = "downloading"
            _model_status["current_file"] = "Đang kết nối tới máy chủ Hugging Face..."
            _model_status["total_bytes"] = TOTAL_MODEL_BYTES
            _model_status["downloaded_bytes"] = cur_bytes
            _model_status["percent"] = min(99.0, round((cur_bytes / TOTAL_MODEL_BYTES) * 100, 1)) if TOTAL_MODEL_BYTES else 0.0

        stop_monitor = threading.Event()

        def _monitor_progress():
            last_bytes = get_current_cache_bytes()
            last_time = time.time()
            while not stop_monitor.is_set():
                time.sleep(0.5)
                now = time.time()
                cur = get_current_cache_bytes()
                dt = now - last_time
                if dt >= 0.5:
                    diff = max(0, cur - last_bytes)
                    speed_mb = round((diff / (1024 * 1024)) / dt, 2)
                    last_bytes = cur
                    last_time = now
                    remaining_bytes = max(0, TOTAL_MODEL_BYTES - cur)
                    eta = int(remaining_bytes / (speed_mb * 1024 * 1024)) if speed_mb > 0.05 else 0
                    pct = min(99.9, round((cur / TOTAL_MODEL_BYTES) * 100, 1)) if TOTAL_MODEL_BYTES else 0.0
                    with _status_lock:
                        _model_status["downloaded_bytes"] = cur
                        _model_status["percent"] = pct
                        _model_status["speed_mbps"] = speed_mb
                        _model_status["eta_seconds"] = eta
                        _model_status["current_file"] = f"Đang tải các file mô hình ({round(cur / (1024*1024), 1)} MB / {round(TOTAL_MODEL_BYTES / (1024*1024), 1)} MB)..."

        monitor_thread = threading.Thread(target=_monitor_progress, daemon=True)
        monitor_thread.start()

        try:
            logger.info(f"📥 Bắt đầu tải mô hình {OMNIVOICE_MODEL_ID} về máy local...")
            from huggingface_hub import snapshot_download
            snapshot_download(OMNIVOICE_MODEL_ID)
            stop_monitor.set()
            logger.info("✅ Tải xong toàn bộ file mô hình OmniVoice!")
        except Exception as e:
            stop_monitor.set()
            logger.error(f"❌ Lỗi khi tải mô hình từ Hugging Face: {e}")
            err_msg = str(e)
            if "CERTIFICATE_VERIFY_FAILED" in err_msg:
                err_msg = "Lỗi chứng chỉ SSL (Antivirus hoặc mạng chặn). Vui lòng tạm tắt Web/SSL Protection hoặc VPN và bấm Thử lại."
            elif "ConnectError" in err_msg or "timed out" in err_msg.lower():
                err_msg = "Lỗi kết nối mạng khi tải mô hình. Vui lòng kiểm tra đường truyền và bấm Thử lại."
            with _status_lock:
                _model_status["state"] = "error"
                _model_status["error_message"] = err_msg
            return

    # 3. Nạp model vào RAM / GPU
    with _status_lock:
        _model_status["state"] = "loading"
        _model_status["is_cached"] = True
        _model_status["percent"] = 100.0
        _model_status["current_file"] = "Đang nạp mô hình vào bộ nhớ RAM / GPU..."

    try:
        load_model(force_local=True)
        with _status_lock:
            _model_status["state"] = "ready"
            _model_status["is_loaded"] = True
            _model_status["percent"] = 100.0
            _model_status["current_file"] = "Sẵn sàng phục vụ"
            _model_status["error_message"] = None
        logger.info("🎉 Mô hình OmniVoice đã sẵn sàng phục vụ toàn bộ yêu cầu!")
    except Exception as e:
        logger.error(f"❌ Lỗi nạp mô hình vào RAM / GPU: {e}")
        with _status_lock:
            _model_status["state"] = "error"
            _model_status["error_message"] = f"Lỗi nạp mô hình: {e}"


def start_model_loader_background() -> None:
    """Khởi động tiến trình kiểm tra & nạp/tải mô hình trong background thread.
    Đảm bảo hoàn toàn non-blocking, giúp server FastAPI mở cổng 8000 ngay tức khắc.
    """
    global _loader_thread
    with _status_lock:
        if _model_status["state"] in ("loading", "ready"):
            return
        if _loader_thread is not None and _loader_thread.is_alive():
            return
        _model_status["state"] = "idle"
        _model_status["error_message"] = None
        _loader_thread = threading.Thread(target=_background_model_loader, daemon=True)
        _loader_thread.start()


def retry_model_download() -> None:
    """Bắt đầu lại quá trình tải/nạp mô hình khi gặp lỗi."""
    global _loader_thread
    with _status_lock:
        _model_status["state"] = "idle"
        _model_status["error_message"] = None
    start_model_loader_background()


def unload_model() -> None:
    """Giải phóng OmniVoice khỏi VRAM GPU."""
    global _model, _has_warmed_up
    if _model is not None:
        logger.info("🧹 Đang giải phóng OmniVoice khỏi bộ nhớ GPU VRAM...")
        del _model
        _model = None
        _has_warmed_up = False
    import gc
    gc.collect()
    if torch.cuda.is_available():
        torch.cuda.empty_cache()
    logger.info("✅ Đã dọn dẹp bộ nhớ đệm VRAM của OmniVoice.")


def _create_voice_prompt_remote(ref_audio: str, ref_text: str | None = None) -> VoiceClonePrompt:
    """Gửi file audio tham chiếu sang Remote GPU (Hugging Face Spaces / Colab) để trích xuất VoiceClonePrompt."""
    import tempfile

    url = _remote_url("prompt")
    logger.info(f"⚡ [Remote GPU] Đang trích xuất VoiceClonePrompt từ {Path(ref_audio).name} qua {url}...")

    with open(ref_audio, "rb") as f:
        files = {"audio_file": (Path(ref_audio).name, f.read(), "audio/wav")}
        data = {}
        if ref_text and ref_text.strip():
            data["ref_text"] = ref_text.strip()

        resp = _post_remote("prompt", files=files, data=data)
        if resp.status_code != 200:
            raise RuntimeError(_remote_error(resp))

    with tempfile.NamedTemporaryFile(delete=False, suffix=".pt") as tmp_pt:
        tmp_pt.write(resp.content)
        tmp_pt_path = tmp_pt.name

    try:
        prompt = VoiceClonePrompt.load(tmp_pt_path)
        logger.info("✅ [Remote GPU] Đã nạp thành công VoiceClonePrompt từ Cloud!")
        return prompt
    finally:
        try:
            os.remove(tmp_pt_path)
        except OSError:
            pass

# Alias tương thích ngược
_create_voice_prompt_colab = _create_voice_prompt_remote


def create_voice_prompt(ref_audio: str, ref_text: str | None = None) -> VoiceClonePrompt:
    """
    Trích xuất đặc trưng âm thanh và tạo VoiceClonePrompt.
    Nếu ref_text là None hoặc rỗng, OmniVoice sẽ tự động dùng Whisper ASR để bóc băng.
    """
    global _is_remote_gpu_online
    if is_remote_gpu_enabled():
        if not _is_remote_gpu_online and _model is None:
            load_model()
        if not _is_remote_gpu_online:
            _recheck_remote_gpu()
        if not _is_remote_gpu_online:
            raise RuntimeError(
                f"Chế độ GPU Online đang bật nhưng không thể kết nối tới Worker ({get_remote_gpu_url()}). "
                "Vui lòng kiểm tra lại phiên Colab/Kaggle hoặc tắt GPU Online trong Cài đặt để chạy Local."
            )
        return _create_voice_prompt_remote(ref_audio, ref_text)

    with _model_lock:
        model = get_model(force_local=True)
        if model is None:
            raise RuntimeError("Không thể nạp mô hình OmniVoice cục bộ để trích xuất giọng nói.")
        logger.info(f"Đang tạo VoiceClonePrompt từ ref_audio='{ref_audio}', ref_text={ref_text}")
        prompt = model.create_voice_clone_prompt(
            ref_audio=ref_audio,
            ref_text=ref_text if (ref_text and ref_text.strip()) else None,
            preprocess_prompt=True,
        )
        return prompt


def clean_vietnamese_text(text: str) -> str:
    """
    Làm sạch văn bản tiếng Việt để tránh hiện tượng vấp, ngắt quãng hoặc lặp từ trong OmniVoice:
    - Thay dấu hai chấm ':' và chấm phẩy ';' bằng dấu chấm/phẩy để mô hình ngắt nhịp tự nhiên.
    - Loại bỏ các loại dấu ngoặc kép, ngoặc đơn lạ.
    - Chuẩn hóa khoảng trắng và dấu câu liên tiếp.
    """
    if not text:
        return ""
    # Thay dấu hai chấm và chấm phẩy bằng dấu phẩy để mô hình ngắt nhịp nhẹ nhàng, tự nhiên
    text = re.sub(r":\s*", ", ", text)
    text = re.sub(r";\s*", ", ", text)
    # Loại bỏ ngoặc kép và ngoặc đơn lạ
    text = re.sub(r'["“”\'‘’«»]', '', text)
    # Chuẩn hóa ký tự ellipsis unicode và chuỗi 2+ dấu chấm liên tiếp về đúng 1 cụm ba chấm '...'
    text = text.replace("…", "...")
    text = re.sub(r"\.{2,}", "...", text)
    text = re.sub(r"-{2,}", "-", text)
    # Chuẩn hóa khoảng trắng
    text = re.sub(r"[ \t]+", " ", text).strip()
    return text


def split_into_chunks(text: str, max_chars: int | None = None) -> list[str]:
    """
    Chia nhỏ văn bản thành các đoạn tự nhiên và mạch lạc:
    - Luôn phân tách theo đoạn văn (xuống dòng \n) để giữ nhịp thở và cấu trúc văn bản.
    - Nếu đoạn văn dài hơn max_chars, ngắt tiếp theo dấu câu (. ? ! …).
    - Đảm bảo mỗi chunk luôn có dấu kết câu để mô hình hạ giọng dứt câu tự nhiên.
    """
    if max_chars is None:
        max_chars = MAX_CHUNK_CHARS
    cleaned = clean_vietnamese_text(text)
    paragraphs = [p.strip() for p in re.split(r"\n+", cleaned) if p.strip()]

    chunks: list[str] = []
    for p in paragraphs:
        if len(p) <= max_chars:
            chunks.append(p)
            continue

        # Phân tách theo ranh giới câu (. ? ! …)
        sentences = re.split(r"(?<=[.?!…])\s+", p)
        cur = ""
        for s in sentences:
            s = s.strip()
            if not s:
                continue
            if not cur:
                cur = s
            elif len(cur) + len(s) + 1 <= max_chars:
                cur += " " + s
            else:
                chunks.append(cur)
                cur = s
        if cur:
            chunks.append(cur)

    # Đảm bảo mỗi chunk kết thúc bằng dấu chấm ngắt câu nếu chưa có
    final_chunks: list[str] = []
    for c in chunks:
        c = c.strip()
        if c and not c.endswith((".", "!", "?", "…")):
            c += "."
        if c:
            final_chunks.append(c)

    return final_chunks or [cleaned]


VALID_INSTRUCT_TAGS = {
    "female", "male",
    "child", "teenager", "young adult", "middle-aged", "elderly",
    "very low pitch", "low pitch", "moderate pitch", "high pitch", "very high pitch",
    "whisper",
    "american accent", "australian accent", "british accent", "canadian accent",
    "chinese accent", "indian accent", "japanese accent", "korean accent",
    "portuguese accent", "russian accent",
}

INSTRUCT_SYNONYMS = {
    "gentle": "moderate pitch",
    "soft": "moderate pitch",
    "soft tone": "moderate pitch",
    "deep": "low pitch",
    "deep voice": "low pitch",
    "calm": "moderate pitch",
    "sweet": "high pitch",
    "energetic": "high pitch",
    "news": "moderate pitch",
    "broadcast news": "moderate pitch",
    "mysterious": "whisper",
}


def sanitize_instruct(instruct: str | None) -> str | None:
    """Lọc và chuẩn hóa instruct theo đúng bộ từ vựng OmniVoice hỗ trợ."""
    if not instruct or not instruct.strip():
        return None
    raw_tags = [t.strip().lower() for t in re.split(r"[,，]", instruct) if t.strip()]
    cleaned_tags: list[str] = []

    for tag in raw_tags:
        if tag in VALID_INSTRUCT_TAGS:
            if tag not in cleaned_tags:
                cleaned_tags.append(tag)
        elif tag in INSTRUCT_SYNONYMS:
            syn = INSTRUCT_SYNONYMS[tag]
            if syn not in cleaned_tags:
                cleaned_tags.append(syn)
        else:
            logger.warning(f"Bỏ qua instruct tag không hỗ trợ: '{tag}'")

    if not cleaned_tags:
        return "female, young adult, moderate pitch"

    return ", ".join(cleaned_tags)


def save_audio_file(
    output_path: Path | str,
    audio: np.ndarray,
    sample_rate: int = SAMPLE_RATE,
    audio_format: str = "mp3",
) -> None:
    """
    Xuất file âm thanh ra đĩa với cơ chế fallback đa tầng (soundfile <-> torchaudio <-> pydub).

    Thứ tự ưu tiên được quyết định theo biến môi trường AUDIO_MP3_BACKEND:
      - 'auto'       : Thử 'soundfile' trước -> fallback 'torchaudio' -> fallback 'pydub'
      - 'soundfile'  : Thử 'soundfile' trước -> fallback 'torchaudio' -> fallback 'pydub'
      - 'torchaudio' : Thử 'torchaudio' trước -> fallback 'soundfile' -> fallback 'pydub'

    Đảm bảo luôn xuất được file âm thanh (đặc biệt là MP3) ngay cả khi môi trường
    không hỗ trợ TorchCodec hoặc gặp lỗi backend torchaudio trên Windows/CPU.
    """
    path = Path(output_path)
    path.parent.mkdir(parents=True, exist_ok=True)
    fmt = (audio_format or "mp3").lower().strip()

    def _via_soundfile() -> None:
        sf_format = "MP3" if fmt == "mp3" else None
        sf.write(str(path), audio, sample_rate, format=sf_format)

    def _via_torchaudio() -> None:
        # pyrefly: ignore [missing-import]
        import torchaudio

        tensor_audio = torch.from_numpy(audio)
        if tensor_audio.ndim == 1:
            tensor_audio = tensor_audio.unsqueeze(0)
        torchaudio.save(str(path), tensor_audio, sample_rate, format=fmt)

    def _via_pydub() -> None:
        # pyrefly: ignore [missing-import]
        import pydub

        audio_int16 = (np.clip(audio, -1.0, 1.0) * 32767.0).astype(np.int16)
        channels = 1 if audio.ndim == 1 else audio.shape[1]
        segment = pydub.AudioSegment(
            audio_int16.tobytes(),
            frame_rate=sample_rate,
            sample_width=2,
            channels=channels,
        )
        segment.export(str(path), format=fmt, bitrate="320k" if fmt == "mp3" else None)

    # Nếu là định dạng không phải MP3 (ví dụ WAV, FLAC, OGG...)
    if fmt != "mp3":
        try:
            _via_soundfile()
            return
        except Exception as err:
            logger.warning(f"⚠️ Xuất định dạng '{fmt}' bằng soundfile thất bại ({err}), thử torchaudio...")
            try:
                _via_torchaudio()
                return
            except Exception as terr:
                logger.warning(f"⚠️ Fallback torchaudio cũng thất bại ({terr}), thử pydub...")
                _via_pydub()
                return

    # Đối với MP3: Quyết định thứ tự backend dựa theo cấu hình AUDIO_MP3_BACKEND
    backend_pref = os.getenv("AUDIO_MP3_BACKEND", AUDIO_MP3_BACKEND).lower().strip()
    if backend_pref == "torchaudio":
        backends = [
            ("torchaudio", _via_torchaudio),
            ("soundfile", _via_soundfile),
            ("pydub", _via_pydub),
        ]
    else:  # "auto", "soundfile", hoặc mặc định
        backends = [
            ("soundfile", _via_soundfile),
            ("torchaudio", _via_torchaudio),
            ("pydub", _via_pydub),
        ]

    errors: list[str] = []
    for idx, (name, exporter) in enumerate(backends):
        try:
            exporter()
            if idx > 0:
                logger.info(f"✅ Fallback thành công! Đã xuất file MP3 bằng '{name}': {path.name}")
            return
        except Exception as err:
            err_msg = f"{name}: {type(err).__name__} ({err})"
            errors.append(err_msg)
            if idx < len(backends) - 1:
                next_backend = backends[idx + 1][0]
                logger.warning(
                    f"⚠️ Xuất MP3 bằng '{name}' không thành công [{type(err).__name__}: {err}]. "
                    f"Tự động chuyển fallback sang '{next_backend}'..."
                )

    raise RuntimeError(
        f"Không thể xuất file MP3 '{path.name}' sau khi thử tất cả backends: {'; '.join(errors)}"
    )


def _generate_audio_remote(
    text: str,
    output_path: Path,
    mode: str = "clone",
    voice_clone_prompt: VoiceClonePrompt | None = None,
    ref_audio: str | None = None,
    ref_text: str | None = None,
    instruct: str | None = None,
    cfg_value: float = 2.0,
    num_step: int = 16,
    seed: int | None = 42,
    speed: float = 1.0,
    pitch: float = 0.0,
    audio_format: str = "mp3",
    enhance_audio: bool = True,
) -> None:
    """Gửi yêu cầu sinh âm thanh sang Remote GPU (Hugging Face Spaces A100 / Colab T4)."""
    import tempfile
    import io

    cleaned_full_text = clean_vietnamese_text(text)
    logger.info(
        f"⚡ [Remote GPU] Gửi yêu cầu sinh audio: Mode={mode} | num_step={num_step} | speed={speed} | Text: '{cleaned_full_text[:50]}…'"
    )

    data = {
        "text": text,
        "mode": mode,
        "num_step": str(num_step),
        "cfg_value": str(cfg_value),
        "speed": str(speed),
    }
    if seed is not None:
        data["seed"] = str(seed)
    if instruct and mode == "design":
        data["instruct"] = sanitize_instruct(instruct) or ""
    if ref_text:
        data["ref_text"] = clean_vietnamese_text(ref_text)

    files = {}
    tmp_pt_to_clean = None

    try:
        if mode == "clone":
            if voice_clone_prompt is not None:
                with tempfile.NamedTemporaryFile(delete=False, suffix=".pt") as tmp_pt:
                    voice_clone_prompt.save(tmp_pt.name)
                    tmp_pt_to_clean = tmp_pt.name
                with open(tmp_pt_to_clean, "rb") as pf:
                    prompt_bytes = pf.read()
                files["prompt_file"] = ("prompt.pt", prompt_bytes, "application/octet-stream")
            elif ref_audio and os.path.exists(ref_audio):
                with open(ref_audio, "rb") as rf:
                    ref_audio_bytes = rf.read()
                files["ref_audio_file"] = (Path(ref_audio).name, ref_audio_bytes, "audio/wav")

        resp = _post_remote("generate", data=data, files=files if files else None)

        if resp.status_code != 200:
            raise RuntimeError(_remote_error(resp))

        # Đọc dữ liệu âm thanh 24kHz từ bộ nhớ đệm WAV
        audio_np, sr = sf.read(io.BytesIO(resp.content), dtype="float32")

        # Xử lý hiệu ứng DSP: Pitch nếu có
        if pitch != 0.0:
            # pyrefly: ignore [missing-import]
            import librosa
            audio_np = librosa.effects.pitch_shift(audio_np, sr=SAMPLE_RATE, n_steps=pitch)

        export_sr = SAMPLE_RATE
        if enhance_audio:
            try:
                audio_np, export_sr = enhance_vocal_audio(
                    audio=audio_np,
                    sr=SAMPLE_RATE,
                    target_sr=44100 if audio_format.lower() in ("mp3", "wav") else SAMPLE_RATE,
                    enable_eq=True,
                    enable_compression=True,
                    enable_normalization=True,
                )
                logger.info(f"✨ Đã áp dụng Studio Vocal Mastering -> {export_sr}Hz cho {output_path.name}")
            except Exception as proc_err:
                logger.warning(f"⚠️ Lỗi khi áp dụng Audio Mastering ({proc_err}), dùng âm thanh gốc 24kHz")
                export_sr = SAMPLE_RATE

        save_audio_file(
            output_path=output_path,
            audio=audio_np,
            sample_rate=export_sr,
            audio_format=audio_format,
        )

        dur = round(len(audio_np) / export_sr, 2)
        logger.info(
            f"💾 Đã lưu: {output_path.name} | {dur:.2f}s | {export_sr}Hz | Format: {audio_format}"
        )

    finally:
        for k, v in files.items():
            try:
                v[1].close()
            except Exception:
                pass
        if tmp_pt_to_clean:
            try:
                os.remove(tmp_pt_to_clean)
            except OSError:
                pass
# Alias tương thích ngược
_generate_audio_colab = _generate_audio_remote


_remote_concurrency = int(os.getenv("REMOTE_CONCURRENCY", "2"))
_remote_semaphore = threading.Semaphore(_remote_concurrency)


def _generate_audio_local(
    text: str,
    output_path: Path,
    mode: str = "clone",
    voice_clone_prompt: VoiceClonePrompt | None = None,
    ref_audio: str | None = None,
    ref_text: str | None = None,
    instruct: str | None = None,
    cfg_value: float = 2.0,
    num_step: int = 16,
    seed: int | None = 42,
    speed: float = 1.0,
    pitch: float = 0.0,
    audio_format: str = "mp3",
    enhance_audio: bool = True,
) -> None:
    """Sinh âm thanh cục bộ trên GPU/CPU local (cần giữ _model_lock)."""
    model = get_model(force_local=True)

    if seed is not None:
        torch.manual_seed(seed)
        if torch.cuda.is_available():
            torch.cuda.manual_seed_all(seed)

    cleaned_full_text = clean_vietnamese_text(text)
    chunks = split_into_chunks(text, max_chars=MAX_CHUNK_CHARS)

    logger.info(
        f"OmniVoice synthesis | Mode={mode} | num_step={num_step} | Chunks={len(chunks)} | max_chars={MAX_CHUNK_CHARS} | Text: '{cleaned_full_text[:60]}…'"
    )

    all_audios: list[np.ndarray] = []
    design_voice_clone_prompt: VoiceClonePrompt | None = None
    clean_inst = sanitize_instruct(instruct) if mode == "design" else None

    # ─── [Voice Cloning] GPU Warmup Phase (Chỉ chạy 1 lần nếu được bật) ──────
    global _has_warmed_up
    if ENABLE_WARMUP_ONCE and not _has_warmed_up and mode == "clone":
        try:
            logger.info("🔥 [Voice Cloning] Đang warmup GPU 1 lần duy nhất...")
            warmup_kwargs: dict = {
                "text": "Xin chào.",
                "language": "vi",
                "num_step": min(8, num_step),
                "guidance_scale": cfg_value,
                "normalize_text": False,
                "speed": speed,
            }
            if voice_clone_prompt is not None:
                warmup_kwargs["voice_clone_prompt"] = voice_clone_prompt
            elif ref_audio:
                warmup_kwargs["ref_audio"] = ref_audio
                if ref_text and ref_text.strip():
                    warmup_kwargs["ref_text"] = clean_vietnamese_text(ref_text)
            model.generate(**warmup_kwargs)
            _has_warmed_up = True
            logger.info("✅ [Voice Cloning] GPU warmup lần đầu hoàn tất!")
        except Exception as e:
            logger.warning(f"⚠️ GPU warmup thất bại (không ảnh hưởng kết quả): {e}")

    # ─── [Voice Design] Warmup Phase ─────────────────────────────────────────
    # Trong mode "design", sinh trước câu ngắn để trích xuất prompt cho các chunk sau
    if mode == "design" and clean_inst and len(chunks) > 1:
        try:
            logger.info("🎙️ [Voice Design] Đang sinh warmup để trích xuất VoiceClonePrompt cho toàn bộ audio…")
            warmup_text = "Xin chào, đây là giọng đọc thử nghiệm."
            warmup_list = model.generate(
                text=warmup_text,
                language="vi",
                num_step=min(8, num_step),
                guidance_scale=cfg_value,
                normalize_text=False,
                speed=speed,
                instruct=clean_inst,
            )
            if warmup_list and len(warmup_list) > 0:
                warmup_np = np.array(warmup_list[0], dtype=np.float32)
                if warmup_np.ndim > 1:
                    warmup_np = warmup_np.squeeze()
                warmup_tensor = torch.from_numpy(warmup_np)
                design_voice_clone_prompt = model.create_voice_clone_prompt(
                    ref_audio=(warmup_tensor, SAMPLE_RATE),
                    ref_text=warmup_text,
                    preprocess_prompt=True,
                )
                logger.info("✅ [Voice Design] Warmup hoàn tất — toàn bộ chunks sẽ dùng giọng nhất quán!")
        except Exception as e:
            logger.warning(f"⚠️ Warmup thất bại, fallback về mode instruct cho chunk 1: {e}")

    try:
        with torch.inference_mode():
            for idx, chunk in enumerate(chunks):
                logger.info(f"Đang sinh chunk [{idx + 1}/{len(chunks)}]: '{chunk[:50]}...'")

                gen_kwargs = {
                    "text": chunk,
                    "language": "vi",
                    "num_step": num_step,
                    "guidance_scale": cfg_value,
                    "normalize_text": False,
                    "speed": speed,
                }

                if mode == "clone":
                    if voice_clone_prompt is not None:
                        gen_kwargs["voice_clone_prompt"] = voice_clone_prompt
                    elif ref_audio:
                        gen_kwargs["ref_audio"] = ref_audio
                        if ref_text and ref_text.strip():
                            gen_kwargs["ref_text"] = clean_vietnamese_text(ref_text)
                elif mode == "design":
                    if design_voice_clone_prompt is not None:
                        gen_kwargs["voice_clone_prompt"] = design_voice_clone_prompt
                    elif clean_inst:
                        gen_kwargs["instruct"] = clean_inst

                audio_list = model.generate(**gen_kwargs)
                if audio_list and len(audio_list) > 0:
                    audio_np = np.array(audio_list[0], dtype=np.float32)
                    if audio_np.ndim > 1:
                        audio_np = audio_np.squeeze()

                    all_audios.append(audio_np)

                if ENABLE_EMPTY_CACHE and torch.cuda.is_available():
                    torch.cuda.empty_cache()

    finally:
        if ENABLE_EMPTY_CACHE:
            gc.collect()
            if torch.cuda.is_available():
                torch.cuda.empty_cache()


    if not all_audios:
        raise ValueError("Không có âm thanh nào được tạo ra từ mô hình.")

    # Ghép các đoạn audio lại với khoảng lặng 0.22s giữa các câu
    silence_samples = int(SAMPLE_RATE * 0.22)
    silence_array = np.zeros(silence_samples, dtype=np.float32)

    final_pieces: list[np.ndarray] = []
    for i, a in enumerate(all_audios):
        # Mờ dần 10ms ở đầu và đuôi câu để khử tiếng click nổ
        fade_len = int(SAMPLE_RATE * 0.01)
        if len(a) > fade_len * 2:
            fade_in = np.linspace(0, 1, fade_len, dtype=np.float32)
            fade_out = np.linspace(1, 0, fade_len, dtype=np.float32)
            a[:fade_len] *= fade_in
            a[-fade_len:] *= fade_out

        final_pieces.append(a)
        if i < len(all_audios) - 1:
            final_pieces.append(silence_array)

    audio = np.concatenate(final_pieces)

    # Xử lý hiệu ứng DSP: Cao độ (Pitch) nếu người dùng có yêu cầu
    # Lưu ý: Tốc độ (Speed) đã được OmniVoice xử lý tự nhiên trực tiếp trong diffusion tokens,
    # không dùng librosa.effects.time_stretch để tránh méo pha (phase distortion/metallic reverb).
    if pitch != 0.0:
        # pyrefly: ignore [missing-import]
        import librosa
        audio = librosa.effects.pitch_shift(audio, sr=SAMPLE_RATE, n_steps=pitch)

    # Áp dụng Studio Audio Mastering Pipeline nếu được bật (mặc định True)
    export_sr = SAMPLE_RATE
    if enhance_audio:
        try:
            audio, export_sr = enhance_vocal_audio(
                audio=audio,
                sr=SAMPLE_RATE,
                target_sr=44100 if audio_format.lower() in ("mp3", "wav") else SAMPLE_RATE,
                enable_eq=True,
                enable_compression=True,
                enable_normalization=True,
            )
            logger.info(f"✨ Đã áp dụng Studio Vocal Mastering -> {export_sr}Hz cho {output_path.name}")
        except Exception as proc_err:
            logger.warning(f"⚠️ Lỗi khi áp dụng Audio Mastering ({proc_err}), dùng âm thanh gốc 24kHz")
            export_sr = SAMPLE_RATE

    # Lưu file âm thanh với cơ chế fallback tự động theo AUDIO_MP3_BACKEND
    save_audio_file(
        output_path=output_path,
        audio=audio,
        sample_rate=export_sr,
        audio_format=audio_format,
    )

    logger.info(
        f"💾 Đã lưu: {output_path.name} | {len(audio) / export_sr:.2f}s | {export_sr}Hz | Format: {audio_format}"
    )


def generate_audio(
    text: str,
    output_path: Path,
    mode: str = "clone",
    voice_clone_prompt: VoiceClonePrompt | None = None,
    ref_audio: str | None = None,
    ref_text: str | None = None,
    instruct: str | None = None,
    cfg_value: float = 2.0,
    num_step: int | None = None,
    seed: int | None = 42,
    speed: float = 1.0,
    pitch: float = 0.0,
    audio_format: str = "mp3",
    enhance_audio: bool = True,
) -> None:
    """
    Gọi OmniVoice.generate() và lưu file âm thanh 24kHz đầu ra.

    - Nếu bật USE_REMOTE_GPU: Chạy qua _remote_semaphore (mặc định 2 luồng song song tới Cloud GPU).
    - Nếu chạy Local: Khóa chặt 1 luồng bằng _model_lock để tránh tràn RAM / VRAM CUDA OOM.
    """
    if num_step is None:
        num_step = int(os.getenv("DEFAULT_NUM_STEP", str(DEFAULT_NUM_STEP)))

    # Đảm bảo model hoặc kết nối Cloud GPU đã được khởi tạo trước khi kiểm tra
    if _model is None and not _is_remote_gpu_online:
        load_model()

    # ─── Nếu bật Remote Cloud GPU ─────────────────────────────────
    if is_remote_gpu_enabled():
        if not _is_remote_gpu_online:
            _recheck_remote_gpu()  # Space có thể đã thức sau lần kiểm tra lúc mở app
        if not _is_remote_gpu_online:
            raise RuntimeError(
                f"Chế độ GPU Online đang bật nhưng không thể kết nối tới Worker ({get_remote_gpu_url()}). "
                "Vui lòng kiểm tra lại phiên Colab/Kaggle hoặc tắt GPU Online trong Cài đặt để chạy Local."
            )
        try:
            with _remote_semaphore:
                _generate_audio_remote(
                    text=text,
                    output_path=output_path,
                    mode=mode,
                    voice_clone_prompt=voice_clone_prompt,
                    ref_audio=ref_audio,
                    ref_text=ref_text,
                    instruct=instruct,
                    cfg_value=cfg_value,
                    num_step=num_step,
                    seed=seed,
                    speed=speed,
                    pitch=pitch,
                    audio_format=audio_format,
                    enhance_audio=enhance_audio,
                )
            return
        except Exception as remote_err:
            logger.error(f"❌ [Cloud GPU] Gọi GPU Online thất bại: {remote_err}")
            if is_shared_gpu():
                raise RuntimeError(str(remote_err)) from remote_err  # câu báo của máy Nhạc AI đã đủ rõ
            raise RuntimeError(
                f"Lỗi khi xử lý TTS trên Cloud GPU ({get_remote_gpu_url()}): {remote_err}"
            )

    # ─── Chế độ Local: Đảm bảo model đã nạp và khóa 1 luồng bảo vệ GPU/RAM ────
    if _model is None:
        load_model(force_local=True)

    if _model is None:
        raise RuntimeError("Mô hình OmniVoice cục bộ chưa được nạp và Cloud GPU không khả dụng.")

    with _model_lock:
        _generate_audio_local(
            text=text,
            output_path=output_path,
            mode=mode,
            voice_clone_prompt=voice_clone_prompt,
            ref_audio=ref_audio,
            ref_text=ref_text,
            instruct=instruct,
            cfg_value=cfg_value,
            num_step=num_step,
            seed=seed,
            speed=speed,
            pitch=pitch,
            audio_format=audio_format,
            enhance_audio=enhance_audio,
        )

