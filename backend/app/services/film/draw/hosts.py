"""Các máy vẽ ở xa. Kaggle và Modal chạy cùng một chương trình (kaggle_music_worker/draw_worker.py), nằm chung với máy tạo nhạc."""
import base64
import os
import time
from typing import Callable, Optional

import httpx

from app.services.music import worker_client as wc

LABELS = {"kaggle": "Kaggle", "modal": "Modal", "huggingface": "Hugging Face"}
KINDS = tuple(LABELS)  # mọi máy app nhớ địa chỉ
ORDER = ("kaggle", "modal")  # thứ tự gọi khi vẽ phim
HEALTH_SECONDS = {"kaggle": 12.0, "modal": wc.MODAL_COLD_START_TIMEOUT}  # Modal phải bật máy khi được gọi
INSTALL_WAIT = 12 * 60   # máy vừa bật còn đang cài phần vẽ: đợi tối đa chừng này
PICTURE_WAIT = 20 * 60   # một hình, kể cả lúc xếp hàng sau bài hát


class DrawOff(RuntimeError):
    """Máy này không dùng được nữa, hãy sang máy khác."""


class DrawBad(RuntimeError):
    """Riêng hình này không vẽ được."""


class Stopped(Exception):
    pass


def _env(name: str) -> str:
    return (os.getenv(name) or "").strip()


def address(kind: str) -> tuple[str, str]:
    """(địa chỉ, mật khẩu). Chưa ghi riêng thì lấy máy tạo nhạc nếu nó đang ở đúng chỗ đó."""
    url, key = wc.normalize_worker_url(_env(f"DRAW_{kind.upper()}_URL")), _env(f"DRAW_{kind.upper()}_KEY")
    if not url:
        music = wc.MusicWorkerClient()
        if music.configured and music.host == kind:
            return music.base_url, music.key
    return url, key


def remember(updates: dict[str, str]) -> dict[str, str]:
    """Ghi thêm địa chỉ theo từng nơi, để đổi máy nhạc sang Modal thì phần vẽ vẫn còn biết đường tới Kaggle."""
    more, old = {}, wc.MusicWorkerClient()
    new = wc.MusicWorkerClient(updates.get("MUSIC_WORKER_URL", old.base_url), updates.get("MUSIC_WORKER_KEY", old.key))
    for c in (old, new):
        if c.configured and c.host in KINDS:
            more |= {f"DRAW_{c.host.upper()}_URL": c.base_url, f"DRAW_{c.host.upper()}_KEY": c.key}
    return updates | more


class Remote:
    def __init__(self, kind: str):
        self.kind, self.label = kind, LABELS[kind]
        self.url, self.key = address(kind)
        self.slots = 1

    def _call(self, method: str, path: str, timeout: float = 30.0, **kw) -> httpx.Response:
        headers = {"ngrok-skip-browser-warning": "1", "User-Agent": "VideoTranslateAI-Film/1.0", "X-Worker-Key": self.key}
        try:
            r = httpx.request(method, f"{self.url}/api/draw{path}", headers=headers, timeout=timeout, follow_redirects=True, **kw)
        except httpx.HTTPError as exc:
            raise DrawOff("không kết nối được" if not isinstance(exc, httpx.TimeoutException) else "không trả lời") from exc
        if r.status_code == 401:
            raise DrawOff("sai mật khẩu")
        if r.status_code == 404 and path == "/health" and "json" in r.headers.get("content-type", ""):
            raise DrawOff("đang chạy bản cũ chưa có phần vẽ, cần cài lại")
        if r.status_code == 404 and path != "/health":
            raise DrawOff("máy vừa khởi động lại")
        if r.status_code == 400:
            raise DrawBad(r.json().get("detail") or "yêu cầu vẽ không hợp lệ")
        if r.status_code >= 400:
            raise DrawOff("máy đang tắt")
        return r

    def health(self) -> dict:
        if not self.url:
            raise DrawOff("chưa cài")
        try:
            info = self._call("GET", "/health", HEALTH_SECONDS[self.kind]).json()
        except ValueError:
            raise DrawOff("máy đang tắt") from None
        if info.get("service") != "film-draw":
            raise DrawOff("đang chạy bản cũ chưa có phần vẽ, cần cài lại")
        if info["state"] in ("failed", "disabled"):
            raise DrawOff("phần vẽ trên máy đó bị lỗi" if info["state"] == "failed" else "máy đó đang tắt phần vẽ")
        self.slots = max(1, min(4, int(info.get("slots") or 1)))
        return info

    def open(self, report: Callable[[str], None], stopped: Callable[[], bool]) -> None:
        deadline = time.monotonic() + INSTALL_WAIT
        report(f"Đang gọi máy vẽ {self.label}")
        while self.health()["state"] == "installing":
            if time.monotonic() > deadline:
                raise DrawOff("cài phần vẽ quá lâu")
            report(f"Máy {self.label} đang cài phần vẽ, đợi vài phút")
            for _ in range(20):
                if stopped():
                    raise Stopped
                time.sleep(.5)

    def close(self) -> None:
        pass

    def draw(self, req: dict, stopped: Callable[[], bool]) -> bytes:
        body = {**req, "refs": [base64.b64encode(r).decode() for r in req["refs"]]}
        job = self._patient("POST", "/jobs", 90, json=body).json()["id"]
        deadline = time.monotonic() + PICTURE_WAIT
        try:
            while time.monotonic() < deadline:
                if stopped():
                    raise Stopped
                now = self._patient("GET", f"/jobs/{job}", 30).json()
                if now["status"] == "completed":
                    return self._patient("GET", f"/jobs/{job}/image", 90).content
                if now["status"] == "failed":
                    raise DrawBad(now.get("error") or "máy vẽ báo lỗi")
                time.sleep(1.5)
            raise DrawOff("vẽ quá lâu")
        finally:
            try:
                self._call("DELETE", f"/jobs/{job}", 10)
            except (DrawOff, DrawBad):
                pass

    def _patient(self, *args, **kw) -> httpx.Response:
        """Mạng chập một nhịp thì thử lại, đừng vội bỏ máy."""
        for wait in (2, 5, 15, 30, 40, 0):  # đường tới Kaggle có lúc đứt gần một phút rồi tự nối lại
            try:
                return self._call(*args, **kw)
            except DrawOff as exc:
                last: Optional[DrawOff] = exc
                if not wait or "không" not in str(exc) or args[0] == "POST" and "trả lời" in str(exc):
                    break
                time.sleep(wait)
        raise last
