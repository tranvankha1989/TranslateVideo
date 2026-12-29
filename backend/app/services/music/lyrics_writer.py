"""
app/services/music/lyrics_writer.py
───────────────────────────────────
Gemini đóng vai nhạc sĩ: viết lời "để hát" (không phải để đọc) theo cấu trúc YuE2 hiểu được.

Bài hát có hồn khi người nghe hiểu được câu chuyện và tâm sự trong đó. Quy trình như nhạc sĩ + biên tập viên:
  1. Gemini dựng câu chuyện (ai, chuyện gì, tâm sự gì) rồi mới viết lời theo câu chuyện đó.
  2. Code soát lỗi đo được (lyrics_linter), rồi Gemini biên tập lại theo danh sách lỗi + tự soát nghĩa,
     hình ảnh, chữ đệm ép vần. Lặp tối đa MAX_REVISIONS lần, chỉ nhận bản sửa không tệ hơn bản trước
     (ưu tiên hết nhịp thơ trước, rồi mới tới các lỗi khác).
Chế độ "Viết kỹ" thêm kiểm tra chéo: viết 2 bản theo 2 hướng -> giám khảo chấm mù -> sửa bản thắng theo
nhận xét -> giám khảo chấm lại bản trước và sau khi sửa, giữ bản tốt hơn (lyrics_judge).
"""
import asyncio
import json
import re
from contextvars import ContextVar
from typing import Callable, Optional

import httpx

from app.core.config import logger
from app.schemas.music import MusicStyleSelection, SongLength, WriteLyricsResponse
from app.services import gemini_keys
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

ALLOWED_TAGS = {
    "intro": "Intro", "verse": "Verse", "pre-chorus": "Pre-Chorus", "prechorus": "Pre-Chorus",
    "chorus": "Chorus", "bridge": "Bridge", "interlude": "Interlude", "outro": "Outro",
    "hook": "Chorus", "refrain": "Chorus", "post-chorus": "Chorus",
}
EMPTY_SECTIONS = {"Intro", "Interlude", "Outro"}

# Ít luật mà rõ: bản trước ép số chữ từng câu nên lời bị gò, khó hiểu. Giai điệu sẽ đi theo lời.
RULES = """QUY TẮC, XẾP THEO THỨ TỰ ƯU TIÊN (khi hai điều mâu thuẫn, điều đứng trước thắng):
1. NGHE LÀ HIỂU. Người nghe chỉ nghe một lần, không được đọc lời và không biết câu chuyện trong đầu bạn. Mỗi câu phải hiểu được ngay từ chính nó và câu đứng trước. Hành động phải đủ ý: ai, làm gì, với ai.
2. ĐÚNG CÁCH NGƯỜI VIỆT NÓI. Đọc thành tiếng, câu nào ngoài đời không ai nói vậy thì viết lại cả câu. Không ghép chữ lủng củng, không đảo chữ hay thêm chữ đệm để ép vần, ép số chữ.
3. HÁT LÊN PHẢI THẤY LÒNG NGƯỜI. Lời nói ra điều nhân vật đang thương, tiếc, giận, mong. Chi tiết đời thường chỉ dùng khi nó làm cảm xúc mạnh hơn, tối đa một hai chi tiết trong cả bài; không liệt kê đồ vật, không kể việc vặt trong nhà.
4. CÓ CHUYỆN ĐI TỚI. Verse 1 mở ra hoàn cảnh; Chorus là câu tâm sự lớn nhất; Verse 2 kể thêm điều mới, không lặp ý Verse 1; Bridge (nếu có) đổi góc nhìn. Các câu trong một đoạn nối ý với nhau.
5. TRAU CHUỐT. Từ ngữ đẹp mà vẫn giản dị, đúng với dòng nhạc. Tránh câu rỗng ai viết cũng được ("giữ mãi lời hứa", "người đi mất", "bao kỷ niệm xưa") và từ thơ cổ ("đêm thâu", "bẽ bàng", "não nề").
6. CÓ VẦN. Trong mỗi đoạn, ít nhất hai câu vần với nhau, vần gần giống là đủ. Mỗi loại đoạn dùng vần riêng.
7. DỄ HÁT. Mỗi câu một hơi, thường 5 đến 11 chữ, câu dài có dấu phẩy để lấy hơi. Độ dài tự nhiên theo ý, không viết lục bát. Verse 2 nên gần bằng số chữ với Verse 1. Chữ cuối Chorus nên là thanh bằng, dễ ngân.
8. CÂU MÓC. Chorus có một câu ngắn gọn, dễ nhớ, chứa tên bài. Chorus lặp lại NGUYÊN VĂN ở mỗi lần xuất hiện.
9. TÊN BÀI như tên một ca khúc đã phát hành: 2 đến 4 chữ, là một hình ảnh hoặc một tâm trạng, đọc lên gợi tò mò. Không cắt một câu nói ra làm tên, không kể lể, không than vãn. Tên hay kiểu "Noel Vắng Em"; tên dở kiểu "Chỉ Là Noel Lạnh Quá". Nghĩ tên cùng lúc với câu móc để tên nằm tự nhiên trong Chorus.

VÍ DỤ LỜI HỎNG (học lỗi để tránh, KHÔNG chép lại):
- "Giá như hôm đó anh chịu nhìn lên": nhìn lên khỏi cái gì? Người viết biết, người nghe không biết.
- "Pha xong mới nhớ em đã không còn về": "đã không còn về" lủng củng, không ai nói vậy.
- "Ghế em hay ngồi, anh vẫn để nguyên đó": kể đồ đạc trong nhà, không ra cảm xúc để hát.
- "Bàn tay anh giữ mãi một lời hứa": hứa gì, với ai? Nghe kêu mà rỗng.
- "Anh chẳng trách em đâu giữa muôn ánh đèn": nửa đầu là lời nói, nửa sau là cảnh, ghép vào không dính nhau. Mỗi câu một ý trọn vẹn.
- "Vết thương trong lòng chưa thể lặng nguôi", "kỷ niệm xưa vỡ tan", "lời hứa nồng nàn": chữ sáo ghép cho đủ câu, ngoài đời không ai nói.
- Verse 1, Pre-Chorus rồi Verse 2 đều kể em cười vui bên người mới: một ý nhắc ba lần, câu chuyện đứng yên.

TRÌNH BÀY: viết bằng ngôn ngữ của ý tưởng (mặc định tiếng Việt đủ dấu); không viết tắt, không ký hiệu, không emoji, số viết thành chữ. Mỗi đoạn mở đầu bằng thẻ trên một dòng riêng: [Intro], [Verse], [Pre-Chorus], [Chorus], [Bridge], [Outro], không đánh số. [Intro] và [Outro] để trống. Cách nhau một dòng trống. Có thể thêm tiếng đệm trong ngoặc tròn như (oh), tối đa 2 lần cả bài."""

PROMPT = """Bạn là một nhạc sĩ chuyên nghiệp người Việt, hơn hai mươi năm sáng tác ca khúc cho ca sĩ thu âm và biểu diễn. Bạn nổi tiếng vì lời giản dị, chân thật, người nghe thấy chuyện của chính mình trong đó. Bạn không bao giờ đưa ca sĩ một câu mà chính bạn hát lên thấy gượng.
Hãy viết lời bài hát để HÁT (không phải để đọc).

Ý tưởng bài hát: {idea}
Phong cách đã chọn: {style}
Độ dài và cấu trúc BẮT BUỘC: {structure}
{draft_block}
CÁCH LÀM
Bước 1, dựng câu chuyện trước khi viết: ai đang hát và hát cho ai, chuyện gì đã xảy ra giữa họ, vì sao, lúc này nhân vật cảm thấy gì, điều muốn nói nhất mà chưa nói được, kết lại ra sao. Nếu ý tưởng còn ngắn, tự nghĩ thêm cho đủ và hợp lý, không trái với ý tưởng.
Bước 2, viết lời kể câu chuyện đó. Điều gì quan trọng trong câu chuyện thì phải nghe thấy được trong lời.
Bước 3, đọc lại từng câu như người nghe lần đầu, chưa biết câu chuyện. Câu nào phải đoán, nghe gượng hoặc vô cảm thì viết lại, rồi mới trả lời.

{rules}

CHỌN PHONG CÁCH HÁT CHO BÀI (để giọng hát có hồn, hợp với lời):
Chỉ dùng đúng các id trong danh sách sau. Phần người dùng đã chọn ở "Phong cách đã chọn" thì giữ nguyên, nhất là
Dòng nhạc: KHÔNG đổi và KHÔNG pha thêm dòng nhạc khác. Lời và cảm xúc phải hợp với dòng nhạc đó.
Để giai điệu có lên xuống: luôn chọn "arc" và 2–3 "techniques" (vd ngân dài, luyến láy, đẩy cao) hợp với bài. Nếu chọn
chất giọng "breathy" hoặc "soft" thì arc nên là "build" hoặc "slow_burn", trừ khi ý tưởng muốn thật nhẹ nhàng.
{catalog}

Trả về JSON đúng định dạng:
{{"story": "câu chuyện của bài, 2 đến 4 câu tiếng Việt dễ hiểu",
  "title": "tên bài hát theo điều 9",
  "lyrics": "toàn bộ lời có thẻ đoạn, xuống dòng bằng \\n",
  "style": {{"genre": "id", "vocal": "id", "timbres": ["id"], "techniques": ["id"], "emotions": ["id"], "arc": "id", "tempo": "id"}}}}"""

# Hai hướng viết cho chế độ "Viết kỹ" (giám khảo không được biết bản nào theo hướng nào)
ANGLES = (
    "HƯỚNG VIẾT: kể một câu chuyện có diễn biến, đi từ hoàn cảnh tới cảm xúc lớn ở điệp khúc.",
    "HƯỚNG VIẾT: như đang nói thẳng lòng mình với một người ngay trước mặt, có câu hỏi, lời gọi, lời thú nhận.",
)
JUDGE_NOTE = "Giám khảo chê câu"

REVISE_PROMPT = """Bạn là biên tập viên lời ca kỳ cựu của một hãng thu âm, người cuối cùng duyệt từng chữ trước khi ca sĩ vào phòng thu. Hãy biên tập bản nháp lời bài hát dưới đây thành
bản hoàn chỉnh để thu âm (mô hình AI sẽ hát đúng từng chữ).

Ý tưởng bài hát: {idea}
Phong cách: {style}
Độ dài và cấu trúc BẮT BUỘC: {structure}

Câu chuyện của bài (người nghe KHÔNG được đọc phần này, chỉ nghe lời): {story}

BẢN NHÁP
Tên bài: {title}
{lyrics}

LỖI ĐÃ BÁO (sửa hết, nhưng không được làm câu khó hiểu hay gượng hơn chỉ để hết lỗi):
{issues}

TỰ SOÁT THÊM TỪNG CÂU (đọc to trong đầu như đang hát) và sửa:
- Người nghe lần đầu có hiểu ngay câu này không? Thiếu ngữ cảnh thì viết lại cho rõ bằng chính lời hát.
- Ngoài đời có ai nói vậy không? Câu lủng củng, sai nghĩa, ghép chữ gượng thì viết lại CẢ CÂU, đừng vá một chữ.
- Câu này có cảm xúc để hát không, hay chỉ kể việc vặt, liệt kê đồ vật, nói lời rỗng?
- Nghe xong cả bài có kể lại được câu chuyện không?
- Lặp từ, lặp ý giữa các đoạn (trừ Chorus lặp nguyên văn).
- Chữ cuối câu là chỗ ngân dài: nhất là cuối Chorus, ưu tiên thanh bằng có nguyên âm mở.

{rules}

Giữ ý tưởng, dòng nhạc và những câu đã hay. Sửa tên bài theo điều 9 nếu tên còn gượng, và để tên khớp câu móc của Chorus.
Trả về JSON đúng định dạng:
{{"title": "tên bài", "lyrics": "toàn bộ lời có thẻ đoạn, xuống dòng bằng \\n", "changes": "tóm tắt ngắn đã sửa gì"}}"""


class LyricsError(RuntimeError):
    pass


class GeminiBusy(LyricsError):
    """Mọi model được phép dùng đều hết lượt hoặc quá tải."""


# Bước đang chạy của từng lần viết lời, để giao diện hỏi định kỳ (job_id do giao diện đặt)
PROGRESS: dict[str, dict] = {}
RUNNING: dict[str, asyncio.Task] = {}  # job_id -> lần viết lời đang chạy, để người dùng dừng được
_job: ContextVar[Optional[dict]] = ContextVar("lyrics_job", default=None)


class LyricsStopped(LyricsError):
    """Người dùng bấm dừng."""


def stop_lyrics(job_id: str) -> bool:
    """Dừng lần viết lời đang chạy (cả lúc đang chờ thử lại), không gọi Gemini thêm nữa."""
    task = RUNNING.get(job_id)
    return bool(task and task.cancel())


def _report(**fields) -> None:
    job = _job.get()
    if job is not None:
        job.update(fields)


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
                       careful: bool = True, job_id: Optional[str] = None) -> WriteLyricsResponse:
    """Viết lời và báo bước đang chạy vào PROGRESS[job_id] (nếu có job_id)."""
    if not job_id:
        return await _write_lyrics(idea, length, style, draft_lyrics, api_key, careful)
    token = _job.set(PROGRESS.setdefault(job_id, {}))
    _report(step=1, total=4 if careful else 2, note="",
            label="Dựng câu chuyện và viết 2 bản lời" if careful else "Dựng câu chuyện và viết lời")
    # Task riêng: dừng việc viết lời mà không hủy luôn request đang chờ trả lời
    task = asyncio.create_task(_write_lyrics(idea, length, style, draft_lyrics, api_key, careful))
    RUNNING[job_id] = task
    try:
        await asyncio.wait({task})
        if task.cancelled():
            raise LyricsStopped("Đã dừng soạn lời.")
        return task.result()
    finally:
        task.cancel()  # request bị hủy giữa chừng thì việc bên trong cũng dừng; đã xong thì không ảnh hưởng
        RUNNING.pop(job_id, None)
        _job.reset(token)
        PROGRESS.pop(job_id, None)


async def _write_lyrics(idea: str, length: SongLength, style: MusicStyleSelection,
                        draft_lyrics: str, api_key: Optional[str], careful: bool) -> WriteLyricsResponse:
    api_key = gemini_keys.resolve(api_key)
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
    async with httpx.AsyncClient(timeout=90.0) as client:
        angles = ANGLES if careful else ("",)
        results = await asyncio.gather(
            *(_ask_gemini(client, api_key, f"{prompt}\n\n{angle}".strip(), temperature=0.9) for angle in angles),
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
                story=str(data.get("story") or "").strip()[:800],
            ))
        if not drafts:
            raise results[0]

        if careful:
            _report(step=2, label="Giám khảo chấm các bản lời")
            await _judge(client, api_key, idea, style, drafts)
        first = min(drafts, key=Candidate.rank)
        _report(step=3 if careful else 2, label="Biên tập, sửa các câu chưa ổn")
        best = await _revise(client, api_key, idea, length, first)
        if careful and best is not first:
            # Chấm lại bản trước và sau khi sửa trong cùng một lượt để điểm so được với nhau
            before = first.review
            _report(step=4, label="Giám khảo chấm lại và chốt bản cuối")
            if await _judge(client, api_key, idea, style, [first, best]):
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
        story=best.story,
    )


async def _judge(client: httpx.AsyncClient, keys: str, idea: str, style: MusicStyleSelection,
                 candidates: list[Candidate]) -> bool:
    """Giám khảo chấm mù các bản, ghi điểm vào từng bản. Không chấm được thì trả về False (không chặn việc viết lời)."""
    prompt, order = judge_prompt(idea.strip(), describe_selection(style) or "tự chọn cho phù hợp với ý tưởng", candidates)
    authors = {c.model for c in candidates}
    # Ưu tiên model khác model đã viết để không tự chấm bài mình
    models = sorted(GEMINI_MODELS, key=lambda m: m in authors)
    try:
        data, model = await _ask_gemini(client, keys, prompt, temperature=0.2, models=models,
                                        check=lambda d: parse_reviews(d, order))
    except LyricsError as exc:
        logger.warning(f"🎼 [Lyrics] Giám khảo không chấm được: {exc}")
        return False
    for cand, review in zip(order, parse_reviews(data, order)):
        cand.review = review
    logger.info(f"🎼 [Lyrics] Giám khảo {model} chấm: "
                + ", ".join(f"\"{c.title}\" {c.review.score}" for c in candidates if c.review))
    return True


async def _revise(client: httpx.AsyncClient, keys: str, idea: str, length: SongLength,
                  best: Candidate) -> Candidate:
    """Biên tập: lần đầu luôn chạy (soát nghĩa, chữ đệm, hình ảnh mà code không đo được), các lần sau chỉ khi
    còn lỗi đo được. Đã có giám khảo thì chỉ sửa tiếp khi vẫn còn nhịp thơ."""
    judged = best.review is not None
    notes = [f'{JUDGE_NOTE} "{p.line}": {p.why}' for p in best.review.problems] if judged else []
    for round_no in range(1, MAX_REVISIONS + 1):
        if round_no > 1 and not (best.poem if judged or round_no > 2 else best.issues):
            break
        if round_no > 1:
            _report(label=f"Biên tập lại lần {round_no}")
        issues = best.issues + notes
        revise_prompt = REVISE_PROMPT.format(
            idea=idea.strip(), style=describe_selection(best.style) or "tự chọn cho phù hợp với ý tưởng",
            structure=STRUCTURES[length], title=best.title, lyrics=best.lyrics,
            rules=RULES, story=best.story or "(chưa có, tự suy ra từ ý tưởng)",
            issues="\n".join(f"- {i}" for i in issues) or "- (không có lỗi đo được; vẫn soát kỹ nghĩa từng câu)",
        )
        try:
            data, model = await _ask_gemini(client, keys, revise_prompt, temperature=0.6)
        except LyricsError as exc:
            logger.warning(f"🎼 [Lyrics] Bỏ qua bước biên tập lần {round_no}: {exc}")
            break
        new = Candidate.build(str(data.get("title") or "").strip()[:200] or best.title,
                              normalize_lyrics(str(data.get("lyrics", ""))), model, best.style, length,
                              story=best.story)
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


async def _ask_gemini(client: httpx.AsyncClient, keys: str, prompt: str,
                      temperature: float, models: Optional[list[str]] = None,
                      check: Callable[[dict], object] = _check_lyrics,
                      images: Optional[list[dict]] = None) -> tuple[dict, str]:
    """Gọi Gemini (xoay vòng key và model, chờ khi quá tải). Trả về (JSON đạt `check`, model đã trả lời).
    `check` ném lỗi nếu JSON không đúng định dạng cần dùng: khi đó thử model kế tiếp."""
    payload = {
        "contents": [{"parts": [*(images or []), {"text": prompt}]}],
        "generationConfig": {"temperature": temperature, "response_mime_type": "application/json"},
    }
    last_error = "Không gọi được Gemini"
    dead_models: set[str] = set()  # model không tồn tại (404) thì bỏ hẳn
    for attempt, wait in enumerate(RETRY_WAITS):
        if wait:
            logger.info(f"🎼 [Lyrics] Gemini đang bận, chờ {wait} giây rồi thử lại (lần {attempt + 1})...")
            await asyncio.sleep(wait)
        busy = False
        quota = overload = 0
        for model in models or GEMINI_MODELS:
            if model in dead_models:
                continue
            try:
                resp = await gemini_keys.post(client, keys, model, payload)
                if resp.status_code == 404:
                    dead_models.add(model)
                    continue
                if resp.status_code in TRANSIENT_STATUS:
                    busy = True
                    quota += resp.status_code == 429
                    overload += resp.status_code != 429
                    last_error = f"{model} trả về HTTP {resp.status_code}"
                    _report(note="Gemini đang bận, đang thử lại")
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
                _report(note="")
                return data, model
            except LyricsError:
                raise
            except (httpx.TimeoutException, httpx.TransportError) as exc:
                busy = True
                overload += 1
                last_error = f"{model}: {type(exc).__name__}"
                _report(note="Mạng chậm, đang thử lại")
                logger.warning(f"🎼 [Lyrics] Lỗi mạng với {model}: {exc}")
            except (httpx.HTTPError, KeyError, IndexError, ValueError, TypeError, AttributeError) as exc:
                last_error = f"{type(exc).__name__}: {exc}"
                logger.warning(f"🎼 [Lyrics] Lỗi với {model}: {last_error}")
        if not busy:
            break  # lỗi không phải do quá tải: thử lại cũng vô ích
    else:
        if quota and not overload:
            many = len(gemini_keys.split_keys(keys))
            raise GeminiBusy(("Tất cả Gemini API Key đều" if many > 1 else "Gemini API Key") + " đã hết lượt miễn phí. "
                              "Đợi một lúc rồi thử lại, hoặc thêm key dự phòng ở trang Dịch Video, phần dịch bằng Gemini.")
        raise GeminiBusy("Máy chủ Gemini của Google đang quá tải. Đợi 1–2 phút rồi bấm lại nhé.")
    raise LyricsError(f"Không viết được lời ({last_error}). Thử lại sau ít phút.")
