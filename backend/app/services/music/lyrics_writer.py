"""
app/services/music/lyrics_writer.py
───────────────────────────────────
Gemini đóng vai nhạc sĩ: viết lời "để hát" (không phải để đọc) theo cấu trúc YuE2 hiểu được.

Giọng hát AI nghe đều đều phần lớn bắt đầu từ lời khó hát. Quy trình 2 bước như nhạc sĩ + biên tập viên:
  1. Gemini viết bản nháp theo quy tắc (câu dài ngắn xen kẽ, đan thanh bằng trắc, đủ Pre-Chorus/Bridge...).
  2. Code soát lỗi đo được (lyrics_linter), rồi Gemini biên tập lại theo danh sách lỗi + tự soát nghĩa,
     hình ảnh, chữ đệm ép vần. Lặp tối đa MAX_REVISIONS lần, chỉ nhận bản sửa không tệ hơn bản trước
     (ưu tiên hết nhịp thơ trước, rồi mới tới các lỗi khác).
Chế độ "Viết kỹ" thêm kiểm tra chéo: viết 2 bản theo 2 hướng -> giám khảo chấm mù -> sửa bản thắng theo
nhận xét -> giám khảo chấm lại bản trước và sau khi sửa, giữ bản tốt hơn (lyrics_judge).
"""
import asyncio
import json
import os
import re
from typing import Callable, Optional

import httpx

from app.core.config import logger
from app.schemas.music import MusicStyleSelection, SongLength, WriteLyricsResponse
from app.services.music.lyrics_judge import Candidate, judge_prompt, parse_reviews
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
MAX_REVISIONS = 3  # lần thứ 3 chỉ chạy khi lời vẫn còn đều như thơ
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

# Khuôn nhịp (số chữ từng câu) theo nhóm dòng nhạc. Chỉ dặn "đừng viết đều như thơ" thì Gemini vẫn quen tay
# viết 6 hoặc 8 chữ mỗi câu; đưa số cụ thể thì lời mới có câu ngắn để nhấn và câu dài để kể.
_RHYTHMS = {
    "slow": {"Verse": "7-4-9-6", "Pre-Chorus": "5-9", "Chorus": "4-9-5-8", "Bridge": "5-10-4-8"},
    "groove": {"Verse": "8-5-9-4", "Pre-Chorus": "4-8", "Chorus": "3-8-3-9", "Bridge": "4-9-5-10"},
    "rap": {"Verse": "11-7-10-6", "Pre-Chorus": "5-9", "Chorus": "4-8-4-9", "Bridge": "6-11-5-9"},
}
_GROOVE_GENRES = {"vpop", "rnb", "indie", "rock", "vinahouse", "edm", "tet", "kids"}


def rhythm_guide(genre: Optional[str], length: SongLength) -> str:
    kind = "rap" if genre == "hiphop" else "groove" if genre in _GROOVE_GENRES else "slow"
    rhythm = dict(_RHYTHMS[kind])
    if length == "short":
        rhythm = {k: rhythm[k] for k in ("Verse", "Chorus")}
    elif length == "medium":
        rhythm["Bridge"] = "-".join(rhythm["Bridge"].split("-")[:2])
    return "; ".join(f"[{name}] {counts}" for name, counts in rhythm.items())


ALLOWED_TAGS = {
    "intro": "Intro", "verse": "Verse", "pre-chorus": "Pre-Chorus", "prechorus": "Pre-Chorus",
    "chorus": "Chorus", "bridge": "Bridge", "interlude": "Interlude", "outro": "Outro",
    "hook": "Chorus", "refrain": "Chorus", "post-chorus": "Chorus",
}
EMPTY_SECTIONS = {"Intro", "Interlude", "Outro"}

RULES = """QUY TẮC QUAN TRỌNG NHẤT: ĐÂY LÀ LỜI BÀI HÁT, KHÔNG PHẢI BÀI THƠ.
- CẤM thơ 5 chữ, 6 chữ, 7 chữ, 8 chữ và lục bát (6-8). Trong mỗi đoạn, câu dài nhất phải hơn câu ngắn nhất ít nhất 3 chữ.
- Khuôn nhịp gợi ý (số chữ từng câu, được lệch 1 chữ, đếm từng chữ trước khi trả lời): {rhythm}
- Chorus phải khác nhịp Verse: mở bằng câu móc NGẮN, dễ nhớ, rồi tới câu dài. Được lặp lại nguyên câu móc trong Chorus.
- Viết như người thật đang nói với một người cụ thể: câu hỏi, lời gọi, lời thú nhận, câu bỏ lửng ("Em còn nhớ không", "Ừ thì anh sai", "Đừng đi, nghe anh nói đã"). Trộn các kiểu câu để ca sĩ có ngữ điệu lên xuống, không kể đều một giọng.
- Câu dài nên có chỗ lấy hơi bằng dấu phẩy. Một ý có thể vắt từ câu ngắn sang câu dài.
- TRÁNH văn thơ cổ và tả cảnh thay cảm xúc: "đêm thâu", "bẽ bàng", "ngút ngàn", "não nề", "chơi vơi", "hao gầy", "lá thu rơi", "mưa rơi lạnh lùng".

Ví dụ SAI (thơ 6 chữ, AI hát đều đều như đọc):
Bước chân qua phố đêm buồn / Hạt mưa rơi mái hiên xưa / Tiếng mưa lạnh buốt sau thềm / Nhớ em dưới ánh đèn vàng
Ví dụ ĐÚNG về nhịp (6-3-9-5, chỉ học cách viết, KHÔNG chép lại):
Anh lại đi ngang quán cũ / Chẳng dám vào / Sợ người ta hỏi sao hôm nay một mình / Rồi biết trả lời sao

QUY TẮC VIẾT LỜI DỄ HÁT, CÓ CẢM XÚC:
1. Viết bằng ngôn ngữ của ý tưởng (mặc định tiếng Việt có dấu đầy đủ). Không dùng tiếng lóng khó phát âm, không viết tắt, không ký hiệu, không emoji, không số (viết thành chữ).
2. Độ dài câu từ 3 đến 11 chữ, theo khuôn nhịp ở trên. Mỗi câu là một hơi hát. Để giai điệu lặp lại được, Verse 2 nên theo nhịp số chữ của Verse 1, các lần Chorus giống hệt nhau.
3. Thanh điệu cuối câu (tiếng Việt): ĐAN XEN thanh bằng (không dấu, huyền) với thanh trắc (sắc, hỏi, ngã, nặng); không để quá 2 câu liền nhau cùng kết bằng thanh bằng. Câu cuối của Chorus nên kết bằng chữ thanh bằng có nguyên âm mở (a, ơi, ao, ay, anh, em...) để ngân dài.
4. Vần: gieo vần chân giữa câu 2 và câu 4 của mỗi đoạn, vần gần giống là đủ, không ép; nhưng MỖI ĐOẠN MỘT VẦN RIÊNG (Verse, Pre-Chorus, Chorus, Bridge dùng vần khác nhau). KHÔNG gieo cùng một vần cho cả bài.
5. Verse kể MỘT câu chuyện cụ thể có nhân vật và khoảnh khắc (chi tiết nhìn thấy, nghe thấy), không liệt kê hình ảnh sáo rỗng; Pre-Chorus dồn nén cảm xúc; Chorus là câu cảm xúc mạnh nhất, có CÂU MÓC chứa tên bài, LẶP LẠI NGUYÊN VĂN ở mỗi lần xuất hiện; Bridge đổi góc nhìn hoặc cảm xúc trước điệp khúc cuối.
6. Có thể thêm tiếng đệm ngắn trong ngoặc tròn ở cuối câu điệp khúc, ví dụ (oh), (la la), tối đa 2 lần cả bài.
7. Mỗi đoạn mở đầu bằng thẻ trên một dòng riêng: [Intro], [Verse], [Pre-Chorus], [Chorus], [Bridge], [Outro]. Không đánh số thẻ. [Intro] và [Outro] để trống (đoạn nhạc không lời). Cách nhau một dòng trống giữa các đoạn.
8. Mỗi câu phải đúng nghĩa và đúng logic. KHÔNG dùng chữ đệm chỉ để ép vần (vd "trọn đời thay", "quanh ta đây"). KHÔNG dùng từ ngược cảm xúc của bài (vd "hiên vắng" trong bài sum vầy vui tươi). Không lặp một chữ trong cùng câu, không lặp chữ gieo vần trong cùng đoạn (trừ câu móc lặp nguyên văn)."""

PROMPT = """Bạn là nhạc sĩ chuyên viết lời cho ca sĩ. Hãy viết lời bài hát để HÁT (không phải để đọc) cho mô hình AI hát.

Ý tưởng bài hát: {idea}
Phong cách đã chọn: {style}
Độ dài và cấu trúc BẮT BUỘC: {structure}
{draft_block}
{rules}

CHỌN PHONG CÁCH HÁT CHO BÀI (để giọng hát có hồn, hợp với lời):
Chỉ dùng đúng các id trong danh sách sau. Phần người dùng đã chọn ở "Phong cách đã chọn" thì giữ nguyên, nhất là
Dòng nhạc: KHÔNG đổi và KHÔNG pha thêm dòng nhạc khác. Lời và cảm xúc phải hợp với dòng nhạc đó.
Để giai điệu có lên xuống: luôn chọn "arc" và 2–3 "techniques" (vd ngân dài, luyến láy, đẩy cao) hợp với bài. Nếu chọn
chất giọng "breathy" hoặc "soft" thì arc nên là "build" hoặc "slow_burn", trừ khi ý tưởng muốn thật nhẹ nhàng.
{catalog}

Trả về JSON đúng định dạng:
{{"title": "tên bài hát ngắn gọn",
  "lyrics": "toàn bộ lời có thẻ đoạn, xuống dòng bằng \\n",
  "style": {{"genre": "id", "vocal": "id", "timbres": ["id"], "techniques": ["id"], "emotions": ["id"], "arc": "id", "tempo": "id"}}}}"""

# Hai hướng viết cho chế độ "Viết kỹ" (giám khảo không được biết bản nào theo hướng nào)
ANGLES = (
    "HƯỚNG VIẾT: kể một câu chuyện có diễn biến, đi từ một khoảnh khắc nhỏ rất cụ thể tới cảm xúc lớn ở điệp khúc.",
    "HƯỚNG VIẾT: như đang nói thẳng với một người ngay trước mặt, nhiều câu hỏi, lời gọi, câu bỏ lửng.",
)
JUDGE_NOTE = "Giám khảo chê câu"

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
- Đoạn nào đọc lên nghe như thơ (đều chữ, đều nhịp, tả cảnh chung chung): VIẾT LẠI cả đoạn theo khuôn nhịp, đừng chỉ thêm bớt một chữ.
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
                       draft_lyrics: str = "", api_key: Optional[str] = None,
                       careful: bool = True) -> WriteLyricsResponse:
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
        rules=RULES.format(rhythm=rhythm_guide(style.genre, length)),
        catalog=catalog_for_prompt(),
    )
    headers = {"x-goog-api-key": api_key, "Content-Type": "application/json"}
    async with httpx.AsyncClient(timeout=90.0) as client:
        angles = ANGLES if careful else ("",)
        results = await asyncio.gather(
            *(_ask_gemini(client, headers, f"{prompt}\n\n{angle}".strip(), temperature=0.9) for angle in angles),
            return_exceptions=True,
        )
        drafts: list[Candidate] = []
        for result in results:
            if isinstance(result, BaseException):
                logger.warning(f"🎼 [Lyrics] Một bản nháp không viết được: {result}")
                continue
            data, model = result
            # Không nhận mô tả tự do của Gemini vào phong cách: hay chèn thêm dòng nhạc khác (vd bolero
            # vào nhạc Tết) làm prompt mâu thuẫn. Chỉ nhận các id hợp lệ trong danh mục.
            drafts.append(Candidate.build(
                str(data.get("title") or "").strip()[:200] or "Bài hát mới",
                normalize_lyrics(str(data.get("lyrics", ""))), model,
                merge_selection(style, sanitize_ai_selection(data.get("style"))), length,
            ))
        if not drafts:
            raise results[0]

        if careful:
            await _judge(client, headers, idea, style, drafts)
        first = min(drafts, key=Candidate.rank)
        best = await _revise(client, headers, idea, length, first)
        if careful and best is not first:
            # Chấm lại bản trước và sau khi sửa trong cùng một lượt để điểm so được với nhau
            before = first.review
            if await _judge(client, headers, idea, style, [first, best]):
                best = min((best, first), key=Candidate.rank)
            else:
                first.review = before
                best.review = None  # chưa ai chấm bản đã sửa: không gán điểm của bản cũ
        logger.info(f"🎼 [Lyrics] Chọn \"{best.title}\": điểm {best.review.score if best.review else 'không có'}, "
                    f"{len(best.issues)} lỗi đo được" + (": " + " | ".join(best.issues) if best.issues else ""))

    return WriteLyricsResponse(
        title=best.title,
        lyrics=best.lyrics[:6000],
        style_hint="",
        style=best.style,
        model=best.model,
        review=best.review,
        warnings=best.poem,
    )


async def _judge(client: httpx.AsyncClient, headers: dict[str, str], idea: str, style: MusicStyleSelection,
                 candidates: list[Candidate]) -> bool:
    """Giám khảo chấm mù các bản, ghi điểm vào từng bản. Không chấm được thì trả về False (không chặn việc viết lời)."""
    prompt, order = judge_prompt(idea.strip(), describe_selection(style) or "tự chọn cho phù hợp với ý tưởng", candidates)
    authors = {c.model for c in candidates}
    # Ưu tiên model khác model đã viết để không tự chấm bài mình
    models = sorted(GEMINI_MODELS, key=lambda m: m in authors)
    try:
        data, model = await _ask_gemini(client, headers, prompt, temperature=0.2, models=models,
                                        check=lambda d: parse_reviews(d, order))
    except LyricsError as exc:
        logger.warning(f"🎼 [Lyrics] Giám khảo không chấm được: {exc}")
        return False
    for cand, review in zip(order, parse_reviews(data, order)):
        cand.review = review
    logger.info(f"🎼 [Lyrics] Giám khảo {model} chấm: "
                + ", ".join(f"\"{c.title}\" {c.review.score}" for c in candidates if c.review))
    return True


async def _revise(client: httpx.AsyncClient, headers: dict[str, str], idea: str, length: SongLength,
                  best: Candidate) -> Candidate:
    """Biên tập: lần đầu luôn chạy (soát nghĩa, chữ đệm, hình ảnh mà code không đo được), các lần sau chỉ khi
    còn lỗi đo được. Đã có giám khảo thì chỉ sửa tiếp khi vẫn còn nhịp thơ."""
    judged = best.review is not None
    notes = [f'{JUDGE_NOTE} "{p.line}": {p.why}' for p in best.review.problems] if judged else []
    for round_no in range(1, MAX_REVISIONS + 1):
        if round_no > 1 and not (best.poem if judged or round_no > 2 else best.issues):
            break
        issues = best.issues + notes
        revise_prompt = REVISE_PROMPT.format(
            idea=idea.strip(), style=describe_selection(best.style) or "tự chọn cho phù hợp với ý tưởng",
            structure=STRUCTURES[length], title=best.title, lyrics=best.lyrics,
            rules=RULES.format(rhythm=rhythm_guide(best.style.genre, length)),
            issues="\n".join(f"- {i}" for i in issues) or "- (không có lỗi đo được; vẫn soát kỹ nghĩa từng câu)",
        )
        try:
            data, model = await _ask_gemini(client, headers, revise_prompt, temperature=0.6)
        except LyricsError as exc:
            logger.warning(f"🎼 [Lyrics] Bỏ qua bước biên tập lần {round_no}: {exc}")
            break
        new = Candidate.build(str(data.get("title") or "").strip()[:200] or best.title,
                              normalize_lyrics(str(data.get("lyrics", ""))), model, best.style, length)
        # Có giám khảo thì để giám khảo so sau; ở đây chỉ chặn bản sửa làm nhịp thơ nặng hơn
        worse = (len(new.poem) > len(best.poem) if judged
                 else (len(new.poem), len(new.issues)) > (len(best.poem), len(best.issues)))
        if worse:
            logger.info(f"🎼 [Lyrics] Bản biên tập lần {round_no} nhiều lỗi hơn ({len(new.issues)}), giữ bản trước.")
            continue
        best, notes = new, []
        logger.info(f"🎼 [Lyrics] {model} biên tập lần {round_no}: còn {len(new.issues)} lỗi đo được"
                    f" | {str(data.get('changes') or '')[:200]}")
    return best


def _check_lyrics(data: dict) -> None:
    lyrics = normalize_lyrics(str(data.get("lyrics", "")))
    if "[" not in lyrics or len(lyrics) < 20:
        raise ValueError("Gemini trả về lời không đúng định dạng")


async def _ask_gemini(client: httpx.AsyncClient, headers: dict[str, str], prompt: str,
                      temperature: float, models: Optional[list[str]] = None,
                      check: Callable[[dict], object] = _check_lyrics) -> tuple[dict, str]:
    """Gọi Gemini (xoay vòng model, chờ khi quá tải). Trả về (JSON đạt `check`, model đã trả lời).
    `check` ném lỗi nếu JSON không đúng định dạng cần dùng: khi đó thử model kế tiếp."""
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
        for model in models or GEMINI_MODELS:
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
                check(data)
                return data, model
            except LyricsError:
                raise
            except (httpx.TimeoutException, httpx.TransportError) as exc:
                busy = True
                last_error = f"{model}: {type(exc).__name__}"
                logger.warning(f"🎼 [Lyrics] Lỗi mạng với {model}: {exc}")
            except (httpx.HTTPError, KeyError, IndexError, ValueError, TypeError, AttributeError) as exc:
                last_error = f"{type(exc).__name__}: {exc}"
                logger.warning(f"🎼 [Lyrics] Lỗi với {model}: {last_error}")
        if not busy:
            break  # lỗi không phải do quá tải: thử lại cũng vô ích
    else:
        raise LyricsError("Máy chủ Gemini của Google đang quá tải. Đợi 1–2 phút rồi bấm lại nhé.")
    raise LyricsError(f"Không viết được lời ({last_error}). Thử lại sau ít phút.")
