"""Xoay vòng Gemini API Key: key chính hết lượt thì tự chuyển sang key dự phòng.

Các nơi gọi truyền một chuỗi gồm một hay nhiều key, cách nhau bằng dấu phẩy, dấu cách hoặc xuống dòng; key đứng đầu là key chính.
Lượt miễn phí của Google tính riêng cho từng model, nên key hết lượt ở model này vẫn có thể dùng ở model khác.
"""
import hashlib
import os
import re
import time
from typing import Optional

import httpx

from app.core.config import logger

URL = "https://generativelanguage.googleapis.com/v1beta/models/{model}:generateContent"
DAY_REST = 1800.0    # hết lượt trong ngày: nửa giờ sau mới thử lại, phòng khi người dùng vừa nâng gói
BAD_KEY_REST = 300.0
_rest: dict[tuple[str, str], float] = {}  # (vết key, model) → thời điểm được dùng lại; không giữ key ở đây


def resolve(raw: Optional[str] = None) -> str:
    """Key người dùng nhập trong app, không có thì lấy trong .env."""
    return (raw or os.getenv("GEMINI_API_KEY") or os.getenv("GOOGLE_AI_STUDIO_API_KEY") or "").strip()


def split_keys(raw: str) -> list[str]:
    return list(dict.fromkeys(k for k in re.split(r"[\s,;]+", raw or "") if k))


def _mark(key: str) -> str:
    return hashlib.sha256(key.encode()).hexdigest()[:12]


def _error(resp: httpx.Response) -> dict:
    try:
        return resp.json().get("error") or {}
    except Exception:
        return {}


def _bad_key(resp: httpx.Response) -> bool:
    if resp.status_code in (401, 403):
        return True
    return resp.status_code == 400 and "api key" in str(_error(resp).get("message", "")).lower()


def _quota_rest(resp: httpx.Response) -> float:
    """Nên để key này nghỉ bao lâu (giây)."""
    text = resp.text or ""
    if "PerDay" in text:
        return DAY_REST
    wait = re.search(r'"retryDelay":\s*"(\d+(?:\.\d+)?)s"', text)
    return min(DAY_REST, float(wait.group(1)) if wait else 30.0)


async def post(client: httpx.AsyncClient, raw_keys: str, model: str, payload: dict) -> httpx.Response:
    """Gọi generateContent, tự đổi key khi key đang dùng hết lượt hoặc bị từ chối. Trả về phản hồi cuối cùng."""
    keys, now = split_keys(raw_keys), time.time()
    if not keys:
        return httpx.Response(401)
    until = {k: _rest.get((_mark(k), model), 0.0) for k in keys}
    ready = [k for k in keys if until[k] <= now]
    if not ready:
        soonest = min(keys, key=until.get)
        if until[soonest] - now > 60:
            return httpx.Response(429)  # key nào cũng hết lượt ở model này: khỏi gọi cho mất thời gian
        ready = [soonest]
    first: Optional[httpx.Response] = None
    for key in ready:
        resp = await client.post(URL.format(model=model), headers={"x-goog-api-key": key}, json=payload)
        bad = _bad_key(resp)
        if resp.status_code != 429 and not bad:
            _rest.pop((_mark(key), model), None)
            return resp
        _rest[(_mark(key), model)] = time.time() + (BAD_KEY_REST if bad else _quota_rest(resp))
        logger.warning(f"🔑 [Gemini] Key số {keys.index(key) + 1}/{len(keys)} {'bị từ chối' if bad else 'hết lượt'} ở {model}"
                       + (", đổi sang key khác." if key != ready[-1] else "."))
        if first is None or (_bad_key(first) and not bad):
            first = resp  # ưu tiên báo "hết lượt" hơn là "key sai"
    return first
