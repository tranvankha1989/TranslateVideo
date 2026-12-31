"""
app/routers/settings/machines.py
────────────────────────────────
Một chỗ cho mọi máy GPU: mỗi máy (Kaggle, Modal, Hugging Face) nhập địa chỉ một lần, rồi chọn việc nào dùng máy nào.
"""
import asyncio
import os
import re
from typing import Literal, Optional

import httpx
from fastapi import APIRouter, HTTPException
from pydantic import BaseModel, Field

import model_handler
from app.routers.settings.env_helper import update_env_file
from app.services.film.draw import hosts, local
from app.services.music.worker_client import MusicWorkerClient, WorkerError, get_notebook_url, normalize_worker_url

router = APIRouter()
Kind = Literal["kaggle", "modal", "huggingface"]
HIDDEN = re.compile("[\u200b-\u200f\u2060\ufeff\u00ad]")  # chữ vô hình hay dính theo khi chép từ trang web
LABEL = re.compile(r"^\W*(MUSIC_WORKER_KEY|Mật khẩu)\s*[:=]\s*", re.I)  # chép cả tên lẫn mật khẩu
KAGGLE_LINK = re.compile(r"^https://(www\.)?kaggle\.com/\S+$", re.I)


class MachineAddress(BaseModel):
    url: str = Field(max_length=300)
    key: Optional[str] = Field(default=None, max_length=200)  # None = giữ mật khẩu cũ
    notebook_url: Optional[str] = Field(default=None, max_length=300)


class MachineUse(BaseModel):
    music: Optional[Kind] = None
    voice: Optional[Literal["local", "shared", "own"]] = None


def _music_kind() -> Optional[str]:
    music = MusicWorkerClient()
    return music.host if music.configured else None


def _clean_key(text: str) -> str:
    """Bỏ chữ vô hình và phần tên dính theo. Dấu cách ở giữa thì giữ: mật khẩu tự đặt có thể có thật."""
    return LABEL.sub("", HIDDEN.sub("", text).replace("\u00a0", " ").strip()).strip().strip("\"'")


def _is_voice_space(url: str) -> bool:
    """Space OmniVoice chỉ biết đọc giọng, và nằm ở đường dẫn khác với máy tạo nhạc. Người dùng hay nhập nó vào ô Hugging Face."""
    token = (os.getenv("HF_TOKEN") or "").strip()
    try:
        resp = httpx.get(f"{url}/gradio_api/remote/health", headers={"Authorization": f"Bearer {token}"} if token else {}, follow_redirects=True, timeout=25)
        return resp.status_code == 200 and resp.json().get("status") == "ok"
    except (httpx.HTTPError, ValueError, AttributeError):
        return False


def _move_to_voice(url: str) -> dict:
    """Chuyển Space đọc giọng về đúng chỗ. Việc nào đang trỏ nhầm vào nó thì gỡ ra."""
    updates = {"REMOTE_GPU_URL": url, "DRAW_HUGGINGFACE_URL": "", "DRAW_HUGGINGFACE_KEY": ""}
    if _music_kind() == "huggingface":
        music, key = hosts.address("kaggle")  # không tự chuyển sang Modal vì máy đó tính tiền
        updates |= {"MUSIC_WORKER_URL": music, "MUSIC_WORKER_KEY": key}
        if model_handler.is_shared_gpu():
            updates["REMOTE_GPU_SHARED"] = "false"
    update_env_file(updates)
    model_handler.forget_remote_gpu()
    return _view() | {"moved": True}


def _view() -> dict:
    music = _music_kind()
    machines = []
    for kind in hosts.KINDS:
        url, key = hosts.address(kind)
        machines.append({"kind": kind, "url": url, "key_set": bool(key), "notebook_url": get_notebook_url() if kind == "kaggle" else ""})
    voice = "local" if not model_handler.is_remote_gpu_enabled() else "shared" if model_handler.is_shared_gpu() else "own"
    return {"machines": machines, "music": music, "voice": voice, "local": local.status()}


@router.get("/machines", summary="Các máy GPU đã cài và việc nào dùng máy nào")
def get_machines():
    return _view()


@router.put("/machines/{kind}", summary="Lưu địa chỉ một máy GPU")
def save_machine(kind: Kind, req: MachineAddress):
    url = normalize_worker_url(HIDDEN.sub("", req.url))
    if kind == "huggingface":
        url = model_handler.normalize_remote_gpu_url(url)  # dán link trang Space cũng được
    old_url, old_key = hosts.address(kind)
    key = old_key if req.key is None else _clean_key(req.key)
    if any(c.isspace() for c in url):
        raise HTTPException(400, "Địa chỉ máy có dấu cách ở giữa. Hãy chép lại địa chỉ.")
    if not all(" " <= c <= "~" for c in key):
        raise HTTPException(400, "Mật khẩu có chữ có dấu hoặc xuống dòng, có thể đã dán nhầm. Bấm hình con mắt để xem lại.")
    if url and MusicWorkerClient(url, key).host != kind:
        raise HTTPException(400, f"Đây không phải địa chỉ máy {hosts.LABELS[kind]}. Hãy xem lại đã dán đúng máy chưa.")
    if kind == "huggingface" and url and _is_voice_space(url):
        return _move_to_voice(url)
    updates = {f"DRAW_{kind.upper()}_URL": url, f"DRAW_{kind.upper()}_KEY": key}
    if req.notebook_url is not None:
        link = req.notebook_url.strip()
        link = "https://" + re.sub(r"^https?://", "", link, flags=re.I).lstrip("/") if link else ""
        if link and not KAGGLE_LINK.match(link):
            raise HTTPException(400, "Link notebook phải là link Kaggle, ví dụ kaggle.com/code/ten-ban/ten-notebook")
        updates["MUSIC_NOTEBOOK_URL"] = link
    if _music_kind() in (None, kind):  # máy đang tạo nhạc thì đổi theo; chưa có máy nào thì dùng luôn máy này
        updates |= {"MUSIC_WORKER_URL": url, "MUSIC_WORKER_KEY": key}
    update_env_file(updates)
    if old_url != url:
        model_handler.forget_remote_gpu()
    return _view()


@router.put("/machine-use", summary="Chọn việc nào dùng máy nào")
def choose_machine(req: MachineUse):
    updates = {}
    if req.music:
        url, key = hosts.address(req.music)
        if not url:
            raise HTTPException(400, f"Chưa cài máy {hosts.LABELS[req.music]}.")
        updates |= hosts.remember({"MUSIC_WORKER_URL": url, "MUSIC_WORKER_KEY": key})
    if req.voice == "shared" and not (updates or _music_kind()):
        raise HTTPException(400, "Chưa có máy tạo nhạc để dùng chung. Hãy cài một máy trước.")
    if req.voice == "own" and not model_handler.get_own_gpu_url():
        raise HTTPException(400, "Chưa có địa chỉ máy đọc giọng riêng.")
    if req.voice:
        updates |= {"USE_REMOTE_GPU": "false" if req.voice == "local" else "true", "REMOTE_GPU_SHARED": "true" if req.voice == "shared" else "false"}
    if updates:
        update_env_file(updates)
        model_handler.forget_remote_gpu()
    return _view()


def _part(state: Optional[dict], old: str) -> dict:
    """Một phần việc trên máy: dùng được chưa, chưa thì vì sao."""
    name = (state or {}).get("state")
    if state is None:
        return {"ok": False, "text": old}
    if name in ("failed", "disabled"):  # "off" là đã cài, đang nhường card cho việc khác
        return {"ok": False, "text": "bị lỗi" if name == "failed" else "đang tắt"}
    busy = name in ("installing", "loading")
    return {"ok": not busy, "text": "đang cài, đợi vài phút" if busy else "dùng được", "wait": busy}


@router.post("/machines/{kind}/check", summary="Hỏi thử một máy GPU: đang bật không, làm được những việc gì")
async def check_machine(kind: Kind):
    url, key = hosts.address(kind)
    if not url:
        raise HTTPException(400, "Máy này chưa có địa chỉ.")
    client = MusicWorkerClient(url, key)
    try:
        data = await client.health()
        if not await client.check_auth():
            return {"ok": False, "error": "Sai mật khẩu."}
    except WorkerError as exc:
        if kind == "huggingface" and await asyncio.to_thread(_is_voice_space, url):
            _move_to_voice(url)
            return {"ok": True, "moved": True}
        return {"ok": False, "error": str(exc)}
    gpus = [g for g in data.get("gpus") or [] if isinstance(g, dict)]
    busy = any(g.get("state") == "drawing" for g in gpus)
    if gpus and all(g.get("state") == "failed" for g in gpus):
        music = {"ok": False, "text": "bị lỗi, hãy bật lại máy"}
    else:
        music = {"ok": True, "text": "dùng được"} if int(data.get("ready_gpus") or 0) or busy else {"ok": False, "text": "đang nạp, đợi vài phút", "wait": True}
    return {"ok": True, "gpu": next((g["name"] for g in gpus if g.get("name")), None), "count": len(gpus),
            "music": music, "voice": _part(data.get("tts"), "máy bản cũ, cần cài lại"), "draw": _part(data.get("draw"), "máy bản cũ, cần cài lại")}
