"""
app/services/music/lyrics_writer.py
───────────────────────────────────
Gemini đóng vai nhạc sĩ: viết lời "để hát" (không phải để đọc) theo cấu trúc YuE2 hiểu được.

Giọng hát AI nghe đều đều phần lớn bắt đầu từ lời khó hát. Prompt ép các quy tắc:
câu đều chữ có chỗ lấy hơi, nguyên âm mở cuối câu để ngân, cao trào ở điệp khúc, có Bridge đổi cảm xúc.
"""
import asyncio
import json
import os
import re
from typing import Optional

import httpx

from app.core.config import logger
from app.schemas.music import MusicStyleSelection, SongLength, WriteLyricsResponse
from app.services.music.style_builder import (
    catalog_for_prompt,
    describe_selection,
    merge_selection,
    sanitize_ai_selection,
)

# Theo trang Models của Google: 2 bản Flash-Lite ổn định (rẻ, nhiều lượt), alias luôn trỏ tới Flash mới nhất,
# rồi 2 bản Flash ổn định. Gemini API không có model "auto" tự chọn, nên app tự xoay vòng danh sách này.
GEMINI_MODELS = [
    "gemini-3.5-flash-lite",
    "gemini-3.1-flash-lite",
    "gemini-flash-latest",
    "gemini-3.8-flash",
    "gemini-3.6-flash",
]
# Lỗi tạm thời (quá tải / giới hạn lượt): thử model khác, hết vòng thì chờ rồi thử lại
TRANSIENT_STATUS = {429, 500, 502, 503, 504}
RETRY_WAITS = (0, 4, 10)

STRUCTURES: dict[str, str] = {
    "short": "[Verse] (4 câu) → [Chorus] (4 câu). Tổng khoảng 1 phút.",
    "medium": "[Intro] (để trống) → [Verse] (4 câu) → [Pre-Chorus] (2 câu) → [Chorus] (4 câu) → [Verse] (4 câu) → "
              "[Pre-Chorus] (2 câu) → [Chorus] (4 câu) → [Bridge] (2 câu) → [Chorus] (4 câu) → [Outro] (để trống). "
              "BẮT BUỘC có [Pre-Chorus] và [Bridge]. Tổng khoảng 2–3 phút.",
    "full": "[Intro] (để trống) → [Verse] (4 câu) → [Pre-Chorus] (2 câu) → [Chorus] (4 câu) → [Verse] (4 câu) → "
            "[Pre-Chorus] (2 câu) → [Chorus] (4 câu) → [Bridge] (4 câu) → [Chorus] (4 câu) → [Chorus] (4 câu, lặp "
            "lại lần cuối) → [Outro] (để trống). BẮT BUỘC có [Pre-Chorus] và [Bridge]. Tổng khoảng 4 phút.",
}

ALLOWED_TAGS = {
    "intro": "Intro", "verse": "Verse", "pre-chorus": "Pre-Chorus", "prechorus": "Pre-Chorus",
    "chorus": "Chorus", "bridge": "Bridge", "interlude": "Interlude", "outro": "Outro",
    "hook": "Chorus", "refrain": "Chorus", "post-chorus": "Chorus",
}
EMPTY_SECTIONS = {"Intro", "Interlude", "Outro"}

PROMPT = """Bạn là nhạc sĩ chuyên viết lời cho ca sĩ. Hãy viết lời bài hát để HÁT (không phải để đọc) cho mô hình AI hát.

Ý tưởng bài hát: {idea}
Phong cách đã chọn: {style}
Độ dài và cấu trúc BẮT BUỘC: {structure}
{draft_block}
QUY TẮC VIẾT LỜI DỄ HÁT, CÓ CẢM XÚC (viết như nhạc sĩ, KHÔNG viết đều như thơ):
1. Viết bằng ngôn ngữ của ý tưởng (mặc định tiếng Việt có dấu đầy đủ). Không dùng tiếng lóng khó phát âm, không viết tắt, không ký hiệu, không emoji, không số (viết thành chữ).
2. Độ dài câu LINH HOẠT từ 5 đến 10 chữ: xen câu ngắn với câu dài để tạo nhịp nhấn nhá; không để cả đoạn cùng một số chữ. Mỗi câu là một hơi hát. Để giai điệu lặp lại được, Verse 2 nên theo nhịp số chữ của Verse 1, các lần Chorus giống hệt nhau.
3. Thanh điệu cuối câu (tiếng Việt): ĐAN XEN thanh bằng (không dấu, huyền) với thanh trắc (sắc, hỏi, ngã, nặng); không để quá 2 câu liền nhau cùng kết bằng thanh ngang. Câu cuối của Chorus nên kết bằng chữ thanh bằng có nguyên âm mở (a, ơi, ao, ay, anh, em...) để ngân dài.
4. Vần: gieo vần chân giữa câu 2 và câu 4 của mỗi đoạn, nhưng MỖI ĐOẠN MỘT VẦN RIÊNG (Verse, Pre-Chorus, Chorus, Bridge dùng vần khác nhau). KHÔNG gieo cùng một vần cho cả bài.
5. Verse kể chuyện cụ thể bằng hình ảnh (chi tiết nhìn thấy, nghe thấy); Pre-Chorus dồn nén cảm xúc; Chorus là câu cảm xúc mạnh nhất, dễ nhớ, LẶP LẠI NGUYÊN VĂN ở mỗi lần xuất hiện; Bridge đổi góc nhìn hoặc cảm xúc trước điệp khúc cuối.
6. Có thể thêm tiếng đệm ngắn trong ngoặc tròn ở cuối câu điệp khúc, ví dụ (oh), (la la), tối đa 2 lần cả bài.
7. Mỗi đoạn mở đầu bằng thẻ trên một dòng riêng: [Intro], [Verse], [Pre-Chorus], [Chorus], [Bridge], [Outro]. Không đánh số thẻ. [Intro] và [Outro] để trống (đoạn nhạc không lời). Cách nhau một dòng trống giữa các đoạn.

CHỌN PHONG CÁCH HÁT CHO BÀI (để giọng hát có hồn, hợp với lời):
Chỉ dùng đúng các id trong danh sách sau. Phần người dùng đã chọn ở "Phong cách đã chọn" thì giữ nguyên, nhất là
Dòng nhạc: KHÔNG đổi và KHÔNG pha thêm dòng nhạc khác. Lời và cảm xúc phải hợp với dòng nhạc đó.
{catalog}

Trả về JSON đúng định dạng:
{{"title": "tên bài hát ngắn gọn",
  "lyrics": "toàn bộ lời có thẻ đoạn, xuống dòng bằng \\n",
  "style": {{"genre": "id", "vocal": "id", "timbres": ["id"], "techniques": ["id"], "emotions": ["id"], "arc": "id", "tempo": "id"}}}}"""


class LyricsError(RuntimeError):
    pass


def normalize_lyrics(text: str) -> str:
    """Chuẩn hóa thẻ đoạn về dạng YuE2 dùng ([Verse], [Chorus]...), bỏ số thứ tự, gọn dòng trống."""
    lines_out: list[str] = []
    for raw in (text or "").replace("\r\n", "\n").split("\n"):
        line = raw.strip()
        tag = re.fullmatch(r"\[\s*([A-Za-z\- ]+?)\s*(\d+)?\s*\]", line)
        if tag:
            name = ALLOWED_TAGS.get(tag.group(1).strip().lower().replace(" ", "-"))
            if name:
                if lines_out and lines_out[-1] != "":
                    lines_out.append("")
                lines_out.append(f"[{name}]")
                continue
        if not line:
            if lines_out and lines_out[-1] != "":
                lines_out.append("")
            continue
        lines_out.append(re.sub(r"\s+", " ", line))
    return "\n".join(lines_out).strip()


async def write_lyrics(idea: str, length: SongLength, style: MusicStyleSelection,
                       draft_lyrics: str = "", api_key: Optional[str] = None) -> WriteLyricsResponse:
    api_key = (api_key or os.getenv("GEMINI_API_KEY") or os.getenv("GOOGLE_AI_STUDIO_API_KEY") or "").strip()
    if not api_key:
        raise LyricsError("Chưa có Gemini API Key. Bấm nút Máy chủ ở trang Tạo nhạc để nhập key, "
                          "hoặc tự nhập lời ở tab Soạn nhạc.")

    draft_block = ""
    if draft_lyrics.strip():
        draft_block = (
            "\nLời nháp của người dùng (giữ ý chính và những câu hay, sửa cho dễ hát và đúng cấu trúc):\n"
            f"{draft_lyrics.strip()}\n"
        )
    prompt = PROMPT.format(
        idea=idea.strip(),
        style=describe_selection(style) or "tự chọn cho phù hợp với ý tưởng",
        structure=STRUCTURES[length],
        draft_block=draft_block,
        catalog=catalog_for_prompt(),
    )
    payload = {
        "contents": [{"parts": [{"text": prompt}]}],
        "generationConfig": {"temperature": 0.9, "response_mime_type": "application/json"},
    }

    last_error = "Không gọi được Gemini"
    # Key gửi qua header (không nằm trên URL nên không lọt vào log của httpx)
    headers = {"x-goog-api-key": api_key, "Content-Type": "application/json"}
    async with httpx.AsyncClient(timeout=60.0) as client:
        dead_models: set[str] = set()  # model không tồn tại (404) thì bỏ hẳn
        for attempt, wait in enumerate(RETRY_WAITS):
            if wait:
                logger.info(f"🎼 [Lyrics] Gemini đang bận, chờ {wait} giây rồi thử lại (lần {attempt + 1})...")
                await asyncio.sleep(wait)
            busy = False
            for model in GEMINI_MODELS:
                if model in dead_models:
                    continue
                url = f"https://generativelanguage.googleapis.com/v1beta/models/{model}:generateContent"
                try:
                    resp = await client.post(url, headers=headers, json=payload)
                    if resp.status_code == 404:
                        dead_models.add(model)
                        continue
                    if resp.status_code in TRANSIENT_STATUS:
                        busy = True
                        last_error = f"{model} trả về HTTP {resp.status_code}"
                        logger.warning(f"🎼 [Lyrics] {last_error}, thử mô hình khác...")
                        continue
                    if resp.status_code in (400, 401, 403):
                        raise LyricsError("Gemini API Key không hợp lệ hoặc chưa được cấp quyền.")
                    resp.raise_for_status()
                    parts = resp.json()["candidates"][0]["content"]["parts"]
                    raw = "".join(p.get("text", "") for p in parts).strip()
                    match = re.search(r"\{.*\}", raw, re.DOTALL)
                    data = json.loads(match.group(0) if match else raw)
                    lyrics = normalize_lyrics(str(data.get("lyrics", "")))
                    if "[" not in lyrics or len(lyrics) < 20:
                        last_error = "Gemini trả về lời không đúng định dạng"
                        continue
                    # Không nhận mô tả tự do của Gemini vào phong cách: hay chèn thêm dòng nhạc khác (vd bolero
                    # vào nhạc Tết) làm prompt mâu thuẫn. Chỉ nhận các id hợp lệ trong danh mục.
                    style_hint = ""
                    suggested = merge_selection(style, sanitize_ai_selection(data.get("style")))
                    logger.info(f"🎼 [Lyrics] Gemini {model} viết xong lời ({len(lyrics)} ký tự).")
                    return WriteLyricsResponse(
                        title=str(data.get("title") or "").strip()[:200] or "Bài hát mới",
                        lyrics=lyrics[:6000],
                        style_hint=style_hint,
                        style=suggested,
                        model=model,
                    )
                except LyricsError:
                    raise
                except (httpx.TimeoutException, httpx.TransportError) as exc:
                    busy = True
                    last_error = f"{model}: {type(exc).__name__}"
                    logger.warning(f"🎼 [Lyrics] Lỗi mạng với {model}: {exc}")
                except (httpx.HTTPError, KeyError, IndexError, ValueError) as exc:
                    last_error = f"{type(exc).__name__}: {exc}"
                    logger.warning(f"🎼 [Lyrics] Lỗi với {model}: {last_error}")
            if not busy:
                break  # lỗi không phải do quá tải: thử lại cũng vô ích
        else:
            raise LyricsError("Máy chủ Gemini của Google đang quá tải. Đợi 1–2 phút rồi bấm lại nhé.")
    raise LyricsError(f"Không viết được lời ({last_error}). Thử lại sau ít phút.")
