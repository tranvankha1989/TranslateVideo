"""
app/services/music/lyrics_writer.py
───────────────────────────────────
Gemini đóng vai nhạc sĩ: viết lời "để hát" (không phải để đọc) theo cấu trúc YuE2 hiểu được.

Giọng hát AI nghe đều đều phần lớn bắt đầu từ lời khó hát. Quy trình 2 bước như nhạc sĩ + biên tập viên:
  1. Gemini viết bản nháp theo quy tắc (câu dài ngắn xen kẽ, đan thanh bằng trắc, đủ Pre-Chorus/Bridge...).
  2. Code soát lỗi đo được (lyrics_linter), rồi Gemini biên tập lại theo danh sách lỗi + tự soát nghĩa,
     hình ảnh, chữ đệm ép vần. Lặp tối đa MAX_REVISIONS lần, chỉ nhận bản sửa không tệ hơn bản trước.
"""
import asyncio
import json
import os
import re
from typing import Optional

import httpx

from app.core.config import logger
from app.schemas.music import MusicStyleSelection, SongLength, WriteLyricsResponse
from app.services.music.lyrics_linter import lint_lyrics
from app.services.music.style_builder import (
    catalog_for_prompt,
    describe_selection,
    merge_selection,
    sanitize_ai_selection,
)

# Theo trang Models của Google: alias luôn trỏ tới Flash mới nhất, 2 bản Flash ổn định (viết lời hay hơn),
# rồi 2 bản Flash-Lite (nhiều lượt hơn) dự phòng khi Flash hết lượt. Gemini API không có model "auto",
# nên app tự xoay vòng danh sách này.
GEMINI_MODELS = [
    "gemini-flash-latest",
    "gemini-3.8-flash",
    "gemini-3.6-flash",
    "gemini-3.5-flash-lite",
    "gemini-3.1-flash-lite",
]
MAX_REVISIONS = 2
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

RULES = """QUY TẮC VIẾT LỜI DỄ HÁT, CÓ CẢM XÚC (viết như nhạc sĩ, KHÔNG viết đều như thơ):
1. Viết bằng ngôn ngữ của ý tưởng (mặc định tiếng Việt có dấu đầy đủ). Không dùng tiếng lóng khó phát âm, không viết tắt, không ký hiệu, không emoji, không số (viết thành chữ).
2. Độ dài câu LINH HOẠT từ 5 đến 10 chữ: xen câu ngắn với câu dài để tạo nhịp nhấn nhá; không để cả đoạn cùng một số chữ. Mỗi câu là một hơi hát. Để giai điệu lặp lại được, Verse 2 nên theo nhịp số chữ của Verse 1, các lần Chorus giống hệt nhau.
3. Thanh điệu cuối câu (tiếng Việt): ĐAN XEN thanh bằng (không dấu, huyền) với thanh trắc (sắc, hỏi, ngã, nặng); không để quá 2 câu liền nhau cùng kết bằng thanh bằng. Câu cuối của Chorus nên kết bằng chữ thanh bằng có nguyên âm mở (a, ơi, ao, ay, anh, em...) để ngân dài.
4. Vần: gieo vần chân giữa câu 2 và câu 4 của mỗi đoạn, nhưng MỖI ĐOẠN MỘT VẦN RIÊNG (Verse, Pre-Chorus, Chorus, Bridge dùng vần khác nhau). KHÔNG gieo cùng một vần cho cả bài.
5. Verse kể MỘT câu chuyện cụ thể có nhân vật và khoảnh khắc (chi tiết nhìn thấy, nghe thấy), không liệt kê hình ảnh sáo rỗng; Pre-Chorus dồn nén cảm xúc; Chorus là câu cảm xúc mạnh nhất, có CÂU MÓC chứa tên bài, LẶP LẠI NGUYÊN VĂN ở mỗi lần xuất hiện; Bridge đổi góc nhìn hoặc cảm xúc trước điệp khúc cuối.
6. Có thể thêm tiếng đệm ngắn trong ngoặc tròn ở cuối câu điệp khúc, ví dụ (oh), (la la), tối đa 2 lần cả bài.
7. Mỗi đoạn mở đầu bằng thẻ trên một dòng riêng: [Intro], [Verse], [Pre-Chorus], [Chorus], [Bridge], [Outro]. Không đánh số thẻ. [Intro] và [Outro] để trống (đoạn nhạc không lời). Cách nhau một dòng trống giữa các đoạn.
8. Mỗi câu phải đúng nghĩa và đúng logic. KHÔNG dùng chữ đệm chỉ để ép vần (vd "trọn đời thay", "quanh ta đây"). KHÔNG dùng từ ngược cảm xúc của bài (vd "hiên vắng" trong bài sum vầy vui tươi). Không lặp một chữ trong cùng câu, không lặp chữ gieo vần trong cùng đoạn."""

PROMPT = """Bạn là nhạc sĩ chuyên viết lời cho ca sĩ. Hãy viết lời bài hát để HÁT (không phải để đọc) cho mô hình AI hát.

Ý tưởng bài hát: {idea}
Phong cách đã chọn: {style}
Độ dài và cấu trúc BẮT BUỘC: {structure}
{draft_block}
{rules}

CHỌN PHONG CÁCH HÁT CHO BÀI (để giọng hát có hồn, hợp với lời):
Chỉ dùng đúng các id trong danh sách sau. Phần người dùng đã chọn ở "Phong cách đã chọn" thì giữ nguyên, nhất là
Dòng nhạc: KHÔNG đổi và KHÔNG pha thêm dòng nhạc khác. Lời và cảm xúc phải hợp với dòng nhạc đó.
{catalog}

Trả về JSON đúng định dạng:
{{"title": "tên bài hát ngắn gọn",
  "lyrics": "toàn bộ lời có thẻ đoạn, xuống dòng bằng \\n",
  "style": {{"genre": "id", "vocal": "id", "timbres": ["id"], "techniques": ["id"], "emotions": ["id"], "arc": "id", "tempo": "id"}}}}"""

REVISE_PROMPT = """Bạn là nhạc sĩ kiêm biên tập lời ca chuyên nghiệp. Hãy biên tập bản nháp lời bài hát dưới đây thành
bản hoàn chỉnh để thu âm (mô hình AI sẽ hát đúng từng chữ).

Ý tưởng bài hát: {idea}
Phong cách: {style}
Độ dài và cấu trúc BẮT BUỘC: {structure}

BẢN NHÁP
Tên bài: {title}
{lyrics}

LỖI MÁY ĐÃ ĐO ĐƯỢC (phải sửa hết):
{issues}

TỰ SOÁT THÊM TỪNG CÂU (đọc to trong đầu như đang hát) và sửa:
- Câu sai nghĩa, sai logic, ghép chữ gượng (vd "bếp hồng gói bánh").
- Chữ đệm chỉ để ép vần; từ ngữ ngược cảm xúc của bài; hình ảnh sáo rỗng liệt kê thay vì kể chuyện.
- Lặp từ, lặp ý giữa các đoạn (trừ Chorus lặp nguyên văn).
- Chữ cuối câu là chỗ ngân dài: nhất là cuối Chorus, ưu tiên thanh bằng có nguyên âm mở.

{rules}

Giữ ý tưởng, dòng nhạc và những câu đã hay. Sửa tên bài nếu cần để khớp câu móc của Chorus.
Trả về JSON đúng định dạng:
{{"title": "tên bài", "lyrics": "toàn bộ lời có thẻ đoạn, xuống dòng bằng \\n", "changes": "tóm tắt ngắn đã sửa gì"}}"""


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
        rules=RULES,
        catalog=catalog_for_prompt(),
    )
    headers = {"x-goog-api-key": api_key, "Content-Type": "application/json"}
    async with httpx.AsyncClient(timeout=90.0) as client:
        data, model = await _ask_gemini(client, headers, prompt, temperature=0.9)
        title = str(data.get("title") or "").strip()[:200] or "Bài hát mới"
        lyrics = normalize_lyrics(str(data.get("lyrics", "")))
        # Không nhận mô tả tự do của Gemini vào phong cách: hay chèn thêm dòng nhạc khác (vd bolero
        # vào nhạc Tết) làm prompt mâu thuẫn. Chỉ nhận các id hợp lệ trong danh mục.
        suggested = merge_selection(style, sanitize_ai_selection(data.get("style")))
        issues = lint_lyrics(lyrics, length, title)
        logger.info(f"🎼 [Lyrics] Gemini {model} viết xong bản nháp ({len(lyrics)} ký tự, {len(issues)} lỗi đo được).")

        # Biên tập: lần đầu luôn chạy (soát nghĩa, chữ đệm, hình ảnh mà code không đo được),
        # các lần sau chỉ khi còn lỗi đo được
        style_text = describe_selection(suggested) or "tự chọn cho phù hợp với ý tưởng"
        for round_no in range(1, MAX_REVISIONS + 1):
            if round_no > 1 and not issues:
                break
            revise_prompt = REVISE_PROMPT.format(
                idea=idea.strip(), style=style_text, structure=STRUCTURES[length],
                title=title, lyrics=lyrics, rules=RULES,
                issues="\n".join(f"- {i}" for i in issues) or "- (không có lỗi đo được; vẫn soát kỹ nghĩa từng câu)",
            )
            try:
                rdata, rmodel = await _ask_gemini(client, headers, revise_prompt, temperature=0.6)
            except LyricsError as exc:
                logger.warning(f"🎼 [Lyrics] Bỏ qua bước biên tập lần {round_no}: {exc}")
                break
            new_title = str(rdata.get("title") or "").strip()[:200] or title
            new_lyrics = normalize_lyrics(str(rdata.get("lyrics", "")))
            new_issues = lint_lyrics(new_lyrics, length, new_title)
            if len(new_issues) > len(issues):
                logger.info(f"🎼 [Lyrics] Bản biên tập lần {round_no} nhiều lỗi hơn ({len(new_issues)}), giữ bản trước.")
                break
            title, lyrics, issues, model = new_title, new_lyrics, new_issues, rmodel
            logger.info(f"🎼 [Lyrics] {rmodel} biên tập lần {round_no}: còn {len(issues)} lỗi đo được"
                        f" | {str(rdata.get('changes') or '')[:200]}")
        if issues:
            logger.info("🎼 [Lyrics] Lỗi còn lại: " + " | ".join(issues))

    return WriteLyricsResponse(
        title=title,
        lyrics=lyrics[:6000],
        style_hint="",
        style=suggested,
        model=model,
    )


async def _ask_gemini(client: httpx.AsyncClient, headers: dict[str, str], prompt: str,
                      temperature: float) -> tuple[dict, str]:
    """Gọi Gemini (xoay vòng model, chờ khi quá tải). Trả về (JSON có lời hợp lệ, model đã trả lời)."""
    payload = {
        "contents": [{"parts": [{"text": prompt}]}],
        "generationConfig": {"temperature": temperature, "response_mime_type": "application/json"},
    }
    last_error = "Không gọi được Gemini"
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
                return data, model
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
