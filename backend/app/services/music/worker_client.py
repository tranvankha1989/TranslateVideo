"""
app/services/music/worker_client.py
───────────────────────────────────
Gọi YuE2 Music Worker chạy trên Kaggle (qua ngrok / Cloudflare Tunnel), Hugging Face Space (hf_music_space/)
hoặc Modal (modal_music_worker/).
Cấu hình trong .env: MUSIC_WORKER_URL, MUSIC_WORKER_KEY.
"""
import os
import re
import time
from pathlib import Path
from typing import Any, Optional

import httpx
from dotenv import load_dotenv

from app.core.config import BASE_DIR

API_PREFIX = "/api/music"
_URL_SUFFIXES = ("/api/music/health", "/api/music/jobs", "/api/music", "/health")
# Modal bật máy GPU khi có request đầu tiên và giữ request đó tới khi worker mở cổng (~1–2 phút)
MODAL_COLD_START_TIMEOUT = 240.0


class WorkerError(RuntimeError):
    """Lỗi khi gọi worker; status = mã HTTP nếu worker có trả lời."""

    def __init__(self, message: str, status: Optional[int] = None):
        super().__init__(message)
        self.status = status


def normalize_worker_url(url: Optional[str]) -> str:
    cleaned = (url or "").strip()
    if not cleaned:
        return ""
    if not re.match(r"^https?://", cleaned, re.I):
        cleaned = f"https://{cleaned}"
    cleaned = cleaned.rstrip("/")
    for suffix in _URL_SUFFIXES:
        if cleaned.lower().endswith(suffix):
            cleaned = cleaned[: -len(suffix)]
    return cleaned.rstrip("/")


def _reload_env() -> None:
    env_file = BASE_DIR / ".env"
    if env_file.exists():
        load_dotenv(env_file, override=True)


def get_worker_url() -> str:
    _reload_env()
    return normalize_worker_url(os.getenv("MUSIC_WORKER_URL", ""))


def get_worker_key() -> str:
    _reload_env()
    return (os.getenv("MUSIC_WORKER_KEY") or "").strip()


def get_notebook_url() -> str:
    """Link notebook YuE2 Music Worker trên Kaggle (để app mở nhanh khi cần bật worker)."""
    _reload_env()
    return (os.getenv("MUSIC_NOTEBOOK_URL") or "").strip()


class MusicWorkerClient:
    def __init__(self, base_url: Optional[str] = None, key: Optional[str] = None):
        self.base_url = normalize_worker_url(base_url) if base_url is not None else get_worker_url()
        self.key = key.strip() if key is not None else get_worker_key()

    @property
    def configured(self) -> bool:
        return bool(self.base_url)

    @property
    def is_modal(self) -> bool:
        return ".modal.run" in self.base_url.lower()

    @property
    def host(self) -> str:
        """Nơi worker đang chạy, để giao diện gọi đúng tên (ngrok/Cloudflare = notebook Kaggle)."""
        if self.is_modal:
            return "modal"
        return "huggingface" if ".hf.space" in self.base_url.lower() else "kaggle"

    @property
    def _off_hint(self) -> str:
        if self.is_modal:
            return ("Máy Modal chưa bật được: kiểm tra tài khoản Modal còn credit, "
                    "hoặc vào Máy chủ → Modal → Tạo GPU để cài lại.")
        if ".hf.space" in self.base_url.lower():
            return "Space Hugging Face đang tắt (Paused) hoặc đang khởi động: mở trang Space → Restart rồi chờ vài phút."
        return "Hãy chạy notebook YuE2 Music Worker trên Kaggle."

    def _headers(self) -> dict[str, str]:
        headers = {"ngrok-skip-browser-warning": "1", "User-Agent": "VideoTranslateAI-Music/1.0"}
        if self.key:
            headers["X-Worker-Key"] = self.key
        # Space Hugging Face để Private: HF chỉ cho qua khi có token của chủ Space (token lưu ở Cài đặt)
        if ".hf.space" in self.base_url.lower():
            hf_token = (os.getenv("HF_TOKEN") or os.getenv("HUGGINGFACE_TOKEN") or "").strip()
            if hf_token:
                headers["Authorization"] = f"Bearer {hf_token}"
        return headers

    async def _request(self, method: str, path: str, *, timeout: float = 20.0, **kwargs) -> httpx.Response:
        if not self.configured:
            raise WorkerError("Chưa cấu hình địa chỉ worker tạo nhạc (trang Tạo nhạc → nút Máy chủ).")
        url = f"{self.base_url}{API_PREFIX}{path}"
        if self.is_modal:
            timeout = max(timeout, MODAL_COLD_START_TIMEOUT)
        try:
            async with httpx.AsyncClient(timeout=timeout, follow_redirects=True) as client:
                resp = await client.request(method, url, headers=self._headers(), **kwargs)
        except httpx.TimeoutException as exc:
            if self.is_modal:
                raise WorkerError("Máy Modal khởi động quá lâu, thử lại sau 1 phút.") from exc
            raise WorkerError("Worker không phản hồi (quá thời gian chờ).") from exc
        except httpx.ConnectError as exc:
            raise WorkerError(f"Không kết nối được worker. {self._off_hint}") from exc
        except httpx.HTTPError as exc:
            raise WorkerError(f"Không kết nối được worker: {exc}") from exc
        if resp.status_code == 401:
            raise WorkerError("Sai mật khẩu worker (MUSIC_WORKER_KEY).", 401)
        if resp.status_code >= 400:
            detail = ""
            try:
                detail = resp.json().get("detail", "")
            except Exception:
                detail = resp.text[:200]
            # ngrok/Cloudflare trả trang lỗi khi notebook Kaggle đã tắt; HF trả 404/503 khi Space Paused/đang build
            off = resp.status_code in (502, 503, 504) or "ngrok" in resp.text[:500].lower()
            if ".hf.space" in self.base_url.lower() and resp.status_code == 404 and "application/json" not in (
                    resp.headers.get("content-type") or ""):
                off = True
            if off:
                raise WorkerError(f"Worker đang tắt. {self._off_hint}", resp.status_code)
            raise WorkerError(detail or f"Worker trả về HTTP {resp.status_code}", resp.status_code)
        return resp

    async def health(self) -> dict[str, Any]:
        started = time.perf_counter()
        resp = await self._request("GET", "/health", timeout=10.0)
        try:
            data = resp.json()
        except ValueError:  # trang HTML (Space đang khởi động / Paused) thay vì JSON của worker
            raise WorkerError(f"Worker chưa sẵn sàng. {self._off_hint}") from None
        if data.get("service") != "yue2-music-worker":
            raise WorkerError("Địa chỉ này không phải YuE2 Music Worker.")
        data["latency_ms"] = int((time.perf_counter() - started) * 1000)
        return data

    async def check_auth(self) -> bool:
        """Health không cần mật khẩu; gọi danh sách việc để biết mật khẩu có đúng không."""
        try:
            await self._request("GET", "/jobs", timeout=10.0)
            return True
        except WorkerError as exc:
            if exc.status == 401:
                return False
            raise

    async def submit(self, *, style: str, lyrics: str, cot: str, seed: Optional[int], title: str,
                     voice_ref_b64: Optional[str] = None, line: Optional[dict[str, Any]] = None,
                     abc: Optional[str] = None) -> dict[str, Any]:
        body: dict[str, Any] = {"style": style, "lyrics": lyrics, "cot": cot, "seed": seed, "title": title}
        timeout = 20.0
        if line:
            body["line"] = line  # hát lại một câu: mã âm thanh phía trước câu đó
            timeout = 60.0
        if abc:
            body["abc"] = abc  # bản nhạc soạn sẵn (worker 1.5.0 trở lên)
        if voice_ref_b64:
            # Giọng hát mẫu (WAV 44.1 kHz, tối đa 25 giây ≈ 3 MB base64) để worker đổi giọng ca sĩ
            body["voice_ref_b64"] = voice_ref_b64
            timeout = 90.0
        return (await self._request("POST", "/jobs", json=body, timeout=timeout)).json()

    async def status(self, job_id: str) -> dict[str, Any]:
        return (await self._request("GET", f"/jobs/{job_id}", timeout=15.0)).json()

    async def score(self, job_id: str) -> dict[str, Any]:
        """Mã âm thanh của bài, giữ lại để hát lại từng câu (worker 1.4.0 trở lên)."""
        return (await self._request("GET", f"/jobs/{job_id}/score", timeout=60.0)).json()

    async def list_jobs(self) -> list[dict[str, Any]]:
        return (await self._request("GET", "/jobs", timeout=15.0)).json().get("jobs", [])

    async def cancel(self, job_id: str) -> dict[str, Any]:
        return (await self._request("POST", f"/jobs/{job_id}/cancel")).json()

    async def delete(self, job_id: str) -> None:
        await self._request("DELETE", f"/jobs/{job_id}")

    async def download_audio(self, job_id: str, dest: Path, variant: str = "main") -> Path:
        """variant="main": bài hoàn chỉnh; "original": bản giọng AI gốc trước khi đổi sang giọng clone."""
        if not self.configured:
            raise WorkerError("Chưa cấu hình địa chỉ worker tạo nhạc.")
        url = f"{self.base_url}{API_PREFIX}/jobs/{job_id}/audio"
        if variant != "main":
            url += f"?variant={variant}"
        dest.parent.mkdir(parents=True, exist_ok=True)
        tmp = dest.with_suffix(dest.suffix + ".part")
        try:
            async with httpx.AsyncClient(timeout=httpx.Timeout(300.0, connect=20.0), follow_redirects=True) as client:
                async with client.stream("GET", url, headers=self._headers()) as resp:
                    if resp.status_code >= 400:
                        raise WorkerError(f"Tải bài hát thất bại (HTTP {resp.status_code})", resp.status_code)
                    with open(tmp, "wb") as fh:
                        async for chunk in resp.aiter_bytes(1 << 16):
                            fh.write(chunk)
        except httpx.HTTPError as exc:
            tmp.unlink(missing_ok=True)
            raise WorkerError(f"Tải bài hát thất bại: {exc}") from exc
        tmp.replace(dest)
        return dest
