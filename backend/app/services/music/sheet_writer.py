"""
app/services/music/sheet_writer.py
──────────────────────────────────
Gemini đóng vai nhạc sĩ phổ nhạc cho lời (giai điệu, hợp âm, nhịp, giọng), hoặc đọc ảnh tờ nhạc.
AI chỉ ghi nốt dạng gọn; sheet.py dựng thành bản nhạc đủ phách và thuận dấu tiếng Việt.
"""
import asyncio
import base64
import re
from typing import Optional

import httpx

from app.core.config import logger
from app.schemas.music import ComposeSheetRequest, ReadSheetResponse, SheetView, SongSheet
from app.services import gemini_keys
from app.services.music import sheet as sh
from app.services.music.lyrics_writer import LyricsError, _ask_gemini, normalize_lyrics
from app.services.music.style_builder import describe_selection

INLINE = re.compile(r"\[([^\[\]\s]{1,12})\]")
MAX_IMAGE = 8_000_000

NOTATION = """CÁCH GHI GIAI ĐIỆU (melody), các ký hiệu cách nhau bằng dấu cách:
- Nốt: tên nốt + quãng tám + ":" + độ dài. C4 là Đô giữa. Thăng "#", giáng "b", ví dụ C#5:2, Bb4:4. Ghi đúng cao độ thật, kể cả dấu hóa ở đầu khuông.
- Độ dài tính bằng móc kép: 1 = móc kép, 2 = móc đơn, 3 = móc đơn chấm, 4 = nốt đen, 6 = đen chấm, 8 = nốt trắng, 12 = trắng chấm, 16 = nốt tròn.
- MỖI TIẾNG hát ứng với ĐÚNG MỘT ký hiệu nốt, theo thứ tự. Một tiếng luyến nhiều nốt thì nối bằng dấu cộng: A4:2+G4:2.
- ~A4:4 = nốt ngân tiếp từ nốt trước (dấu nối qua vạch nhịp), không có tiếng mới.
- r:4 = dấu nghỉ. | = vạch nhịp. [Dm] = hợp âm, đặt ngay trước nốt mà hợp âm bắt đầu.
Ví dụ hai câu liền nhau, nhịp 4/4, câu sau lấy đà 2 tiếng ở cuối ô của câu trước (để ý câu đầu KHÔNG kết thúc bằng "|"):
  câu 1, 7 tiếng: "r:2 [Dm] F4:2 A4:3 G4:1 F4:4 D4:4 | [Gm] G4:2 A4:6 r:4"
  câu 2, 6 tiếng: "G4:2 A4:2 | [C] C5:6 G4:2 A4:8 | [F] ~A4:4 F4:8 r:4 |" """

COMPOSE = """Bạn là nhạc sĩ phổ nhạc người Việt, hơn hai mươi năm viết ca khúc. Hãy phổ nhạc cho lời dưới đây: chọn giọng (tông), nhịp, tốc độ, viết giai điệu cho từng tiếng và đặt hợp âm.

Phong cách: {style}
{orders}
LỜI (mỗi dòng có số thứ tự và số tiếng):
{lines}

{notation}

YÊU CẦU VỀ NHẠC
1. Giai điệu MỚI do bạn sáng tác, không mượn giai điệu của bài hát đã có.
2. Nốt đi thuận dấu tiếng Việt: tiếng dấu sắc, ngã cao hơn tiếng đứng cạnh; tiếng huyền, hỏi, nặng thấp hơn; tiếng không dấu ở giữa.
3. CÂU MÓC: điệp khúc có một nét nhạc ngắn dài 1 đến 2 ô nhịp, hát lên là nhớ. Nhắc lại nét đó ít nhất 2 lần trong cùng một điệp khúc: giữ y nguyên độ dài từng nốt và chiều lên xuống, có thể dời cao hoặc thấp hơn vài bậc. Nốt cao nhất hoặc ngân dài nhất của bài nằm ở câu móc. Phiên khúc cũng có nét riêng, câu sau nhắc lại rồi biến đổi.
4. {lift} Mọi nốt hát nằm trong khoảng G3 đến G5. Chủ yếu đi liền bậc hoặc nhảy quãng 3, quãng 4; dành quãng nhảy rộng hơn cho chỗ vào điệp khúc và câu móc.
5. NHỊP NHƯ NGƯỜI HÁT, không như đọc thơ. Mỗi đoạn phải có đủ: ít nhất 3 loại độ dài khác nhau; vài tiếng rơi lệch phách (vào sớm hoặc muộn hơn phách nửa phách) hoặc ngân nối qua vạch nhịp bằng "~"; tiếng quan trọng và tiếng cuối câu ngân từ 4 đến 12 móc kép; có dấu nghỉ r:1 đến r:4 cuối câu để lấy hơi. Không để hai câu liền nhau có tiết tấu y hệt, trừ câu móc.
6. Ô NHỊP: mỗi ô giữa hai vạch "|" có tổng độ dài đúng bằng {sizes}. Các câu trong một đoạn chảy liền nhau, câu KHÔNG cần trọn ô. Nên cho ít nhất một nửa số câu lấy đà: 1 đến 3 tiếng đầu câu nằm ở cuối ô nhịp của câu trước, tiếng quan trọng rơi vào đầu ô sau. Khi đó dòng của câu trước dừng giữa ô, không ghi "|", và dòng sau viết tiếp cho đủ ô đó. Câu đầu đoạn lấy đà thì bắt đầu bằng dấu nghỉ cho đủ ô. Câu cuối của mỗi đoạn phải kết thúc trọn ô bằng "|".
7. Hợp âm: mỗi ô nhịp 1 hoặc 2 hợp âm, vòng hợp âm tự nhiên với giọng và phong cách, câu cuối bài về hợp âm chủ. Nốt ngân dài phải thuộc hợp âm đang vang.
8. Dòng "nhạc dạo" không có lời: viết 2 đến 4 ô giai điệu nhạc cụ có hợp âm.
9. Phiên khúc 2 dùng lại nét nhạc của phiên khúc 1, chỉ chỉnh cho hợp dấu và số tiếng.

Trước khi trả lời, đếm lại: mỗi dòng đủ số nốt bằng số tiếng; nối các dòng của từng đoạn lại thì ô nào cũng đủ phách; câu móc được nhắc ít nhất 2 lần.
Trả về JSON: {{"key": "ví dụ Dm hoặc G", "meter": "2/4 | 3/4 | 4/4 | 6/8", "bpm": số nốt đen mỗi phút, "lines": [{{"n": số thứ tự, "melody": "..."}}]}}"""

# Điệp khúc cao hơn phiên khúc bao nhiêu nửa cung, theo diễn biến của bài
LIFT = {"build": (5, 10), "slow_burn": (5, 10), "energetic": (3, 7), "intimate": (2, 5)}
LIFT_ZONES = {5: "ĐIỆP KHÚC BÙNG LÊN. Phiên khúc hát thấp, quanh A3 đến A4; điệp khúc quanh E4 đến F5.",
              3: "SÔI ĐỘNG SUỐT BÀI. Phiên khúc đã rộn, quanh B3 đến B4; điệp khúc quanh E4 đến E5.",
              2: "NHẸ NHÀNG SUỐT BÀI. Điệp khúc chỉ nhỉnh hơn phiên khúc."}


def _lift(arc: Optional[str]) -> str:
    low, high = LIFT.get(arc or "", (2, 5))
    return f"{LIFT_ZONES[low] if arc else ''} Cao độ trung bình của điệp khúc cao hơn phiên khúc từ {low} đến {high} nửa cung.".strip()


READ = """Đây là ảnh tờ nhạc của một bài hát ({pages} trang, theo thứ tự). Hãy chép lại chính xác những gì in trên giấy. Không đoán theo trí nhớ về bài hát, chỉ ghi điều nhìn thấy.

{notation}

CÁCH CHÉP
- Chép lần lượt theo thứ tự HÁT: có dấu nhắc lại, khung 1 và khung 2, hoặc nhiều lời xếp chồng dưới một khuông thì viết ra lần lượt từng lượt.
- Chia lời thành câu ngắn (mỗi câu một hơi, 4 đến 12 tiếng). "words" là lời của câu, đủ dấu, các tiếng cách nhau bằng dấu cách, không có gạch nối. "melody" có số nốt bằng số tiếng trong "words".
- Hợp âm in trên khuông thì ghi vào đúng nốt nằm dưới nó.
- "section" là Verse, Pre-Chorus, Chorus, Bridge, Intro hoặc Outro; giấy không ghi thì tự chia theo nội dung, đoạn lặp lại nhiều lần là Chorus. Đoạn chỉ có nhạc thì words để trống.
- Chùm ba ghi gần đúng (2 1 1). Nốt không nhìn rõ thì ghi theo vị trí gần đúng nhất và nói trong "note".
- Ảnh chỉ có lời, hoặc chỉ có lời và chữ hợp âm mà không có khuông nhạc: "melody" để trống và đặt hợp âm ngay trước tiếng của nó trong "words", dạng [Dm]Tiếng.
- Ảnh không phải bài hát: trả về "lines" rỗng.

Trả về JSON: {{"title": "tên bài in trên giấy", "key": "giọng theo hóa biểu và hợp âm kết, ví dụ Dm", "meter": "2/4 | 3/4 | 4/4 | 6/8", "bpm": số nốt đen mỗi phút (theo chữ chỉ tốc độ, Slow khoảng 60), "lines": [{{"section": "Verse", "words": "...", "melody": "..."}}], "note": "chỗ nào nhìn không rõ, tiếng Việt, ngắn"}}"""


def split_chords(text: str) -> tuple[str, dict[int, dict[int, str]]]:
    """Tách hợp âm viết xen trong lời ("[Dm]Đêm nay [Gm]gió về"): lời sạch và {dòng: {tiếng thứ mấy: hợp âm}}."""
    rows, chords = [], {}
    for r, line in enumerate((text or "").replace("\r\n", "\n").split("\n")):
        found = [m for m in INLINE.finditer(line) if sh.clean_chord(m[1])]
        if found:
            place, out, at = {}, "", 0
            for m in found:
                out += line[at:m.start()]
                at = m.end()
                place[len(sh.lyric_words(out)) - (0 if not out or out[-1].isspace() or not line[at:at + 1].strip() else 1)] = sh.clean_chord(m[1])
            chords[r] = {max(0, k): c for k, c in place.items()}
            line = re.sub(r"[ \t]+", " ", out + line[at:]).strip()
        rows.append(line)
    return "\n".join(rows), chords


def view(sheet: SongSheet) -> SheetView:
    return SheetView(sheet=sheet, abc=sh.staff_abc(sheet), seconds=round(sh.seconds(sheet), 1),
                     tips=sh.word_tips(sheet) if sheet.own else [])


def _key(api_key: Optional[str]) -> str:
    key = gemini_keys.resolve(api_key)
    if not key:
        raise LyricsError("Chưa có Gemini API Key. Bấm nút Máy chủ ở trang Tạo nhạc để nhập key.")
    return key


def _plan(lyrics: str) -> list[dict]:
    """Các dòng cần phổ nhạc. Dòng lời trùng (điệp khúc lặp lại) trỏ về lần đầu để hát y như nhau."""
    rows, seen, section, empty, part = [], {}, "Verse", None, 0
    for r, text in enumerate(lyrics.split("\n")):
        tag = sh.TAG.fullmatch(text.strip())
        if tag:
            if empty is not None:
                rows.append({"r": empty, "words": [], "section": section, "same": None, "part": part})
            part += 1
            section, empty = tag[1], (r if tag[1].lower() in ("intro", "interlude", "outro") else None)
            continue
        words = sh.lyric_words(text)
        if not words:
            continue
        empty = None
        same = seen.setdefault((section, " ".join(words).lower()), len(rows))
        rows.append({"r": r, "words": words, "section": section, "same": same if same != len(rows) else None, "part": part})
    if empty is not None:
        rows.append({"r": empty, "words": [], "section": section, "same": None, "part": part})
    return rows


def _with_chords(melody: str, chords: dict[int, str]) -> str:
    """Người dùng đã cho hợp âm: bỏ hợp âm của AI, đặt lại đúng tiếng người dùng đã ghi."""
    out, k = [], 0
    for token in re.sub(r"\[[^\]]*\]", " ", melody).split():
        if re.match(r"[A-G]", token):
            if k in chords:
                out.append(f"[{chords[k]}]")
            k += 1
        out.append(token)
    return " ".join(out + [f"[{c}]" for n, c in sorted(chords.items()) if n >= k])


async def compose(req: ComposeSheetRequest) -> SheetView:
    lyrics, chords = split_chords(req.lyrics)
    rows = _plan(lyrics)
    if not any(row["words"] for row in rows):
        raise LyricsError("Chưa có câu hát nào để phổ nhạc.")
    listing, section = [], None
    for n, row in enumerate(rows):
        if row["same"] is not None:
            continue
        if row["section"] != section:
            section = row["section"]
            listing.append(f"[{section}]")
        text = " ".join(f"[{chords[row['r']][k]}]{w}" if k in chords.get(row["r"], {}) else w
                        for k, w in enumerate(row["words"]))
        listing.append(f"{n}. ({len(row['words'])} tiếng) {text}" if row["words"] else f"{n}. (nhạc dạo, không lời)")
    orders = []
    if req.meter:
        orders.append(f"Nhịp BẮT BUỘC: {req.meter}.")
    if req.mode:
        orders.append("Giọng BẮT BUỘC: " + ("thứ (buồn, sâu lắng)." if req.mode == "minor" else "trưởng (sáng, tươi)."))
    if req.style.bpm:
        orders.append(f"Tốc độ BẮT BUỘC: {req.style.bpm} nốt đen mỗi phút.")
    if chords:
        orders.append("Người dùng đã đặt sẵn hợp âm trong ngoặc vuông: chọn giọng theo các hợp âm đó, giữ nguyên hợp âm ở đúng tiếng, giai điệu phải hợp với chúng.")
    if req.wish.strip():
        orders.append(f"Ý muốn của người dùng: {req.wish.strip()}")
    sizes = ", ".join(f"{size} (nhịp {m})" for m, size in sh.BAR.items() if not req.meter or m == req.meter)
    prompt = COMPOSE.format(style=describe_selection(req.style) or "tự chọn cho hợp với lời", orders="\n".join(orders),
                            lines="\n".join(listing), notation=NOTATION, sizes=sizes,
                            lift=_lift(req.style.arc))

    def build(data: dict) -> SongSheet:
        got = {int(x["n"]): str(x["melody"]) for x in data["lines"]}
        need = [n for n, row in enumerate(rows) if row["same"] is None and row["words"]]
        missing = [n for n in need if not any("notes" in i for i in sh.parse_melody(got.get(n, "")))]
        if len(missing) > len(need) // 4:
            raise sh.SheetError(f"Thiếu giai điệu của {len(missing)} câu")
        filled = []
        for n, row in enumerate(rows):
            source = n if row["same"] is None else row["same"]
            if source in missing:  # mượn nét nhạc của câu gần nhất đã có, số nốt sẽ tự khớp
                source = min((k for k in need if k not in missing), key=lambda k: abs(k - source))
            melody = got.get(source, "").strip()
            if not melody:
                continue
            own = chords.get(row["r"]) or chords.get(rows[row["same"] if row["same"] is not None else n]["r"])
            if own and row["words"]:
                melody = _with_chords(melody, own)
            filled.append({**row, "melody": melody})
        sheet = sh.build_sheet(filled, sh.clean_key(data.get("key")), req.meter or str(data.get("meter")),
                               req.style.bpm or int(float(data.get("bpm") or 80)), lyrics)
        sheet = sh.fit_range(sheet, keep_key=bool(chords))
        sh.add_breaths(sheet)
        sh.smooth_tones(sheet)
        sheet.own = True
        return sheet

    async with httpx.AsyncClient(timeout=150.0) as client:
        data, model = await _ask_gemini(client, _key(req.api_key), prompt, temperature=0.8, check=build)
    sheet = build(data)
    logger.info(f"🎼 [Sheet] {model} phổ nhạc: giọng {sheet.key}, nhịp {sheet.meter}, {sheet.bpm} BPM, "
                f"{len(sheet.notes)} nốt, điệp khúc cao hơn phiên khúc {sh.chorus_lift(sheet)} nửa cung, "
                f"nhắc câu móc {len(sh.hook(sheet))} lần, còn {sh.tone_clashes(sheet)} chỗ nốt ngược dấu")
    return view(sheet)


def _check_images(images: list[str], mime: str) -> list[dict]:
    parts = []
    for raw in images:
        if len(raw) > MAX_IMAGE:
            raise LyricsError("Ảnh quá lớn. Hãy chụp hoặc cắt lại nhỏ hơn.")
        try:
            base64.b64decode(raw, validate=True)
        except ValueError:
            raise LyricsError("Không mở được ảnh này. Hãy thử ảnh PNG hoặc JPG khác.") from None
        parts.append({"inline_data": {"mime_type": mime, "data": raw}})
    return parts


def _from_reading(data: dict) -> ReadSheetResponse:
    """Dựng lời và bản nhạc từ kết quả đọc ảnh."""
    out, rows, section = [], [], None
    for x in data["lines"]:
        name = str(x.get("section") or "Verse").strip()
        if name != section:
            out += ([""] if out else []) + [f"[{name}]"]
            section = name
        words, melody = " ".join(str(x.get("words") or "").split()), str(x.get("melody") or "")
        if words:
            out.append(words)
        rows.append({"r": len(out) - 1, "text": words, "melody": melody})
    text = "\n".join(out)
    title, note = str(data.get("title") or "").strip()[:200], str(data.get("note") or "").strip()[:300]
    lyrics, _ = split_chords(text)
    played = [row for row in rows if row["melody"].strip()]
    sung = [row for row in rows if row["text"]]
    if not sung or len([row for row in played if row["text"]]) < len(sung) * 0.8:
        return ReadSheetResponse(title=title, lyrics=text, note=note)
    clean = lyrics.split("\n")
    built = [{"r": row["r"], "melody": row["melody"], "words": sh.lyric_words(clean[row["r"]]) if row["text"] else []}
             for row in played]
    try:
        sheet = sh.build_sheet(built, sh.clean_key(data.get("key")), str(data.get("meter")),
                               int(float(data.get("bpm") or 80)), lyrics)
        sheet = sh.fit_range(sheet, keep_key=True, fold=False)
    except (sh.SheetError, ValueError) as exc:
        logger.warning(f"🎼 [Sheet] Đọc được lời nhưng không dựng được nốt: {exc}")
        return ReadSheetResponse(title=title, lyrics=text, note=note)
    return ReadSheetResponse(title=title, lyrics=lyrics, view=view(sheet), note=note)


async def read_images(images: list[str], mime: str, api_key: Optional[str]) -> ReadSheetResponse:
    parts = await asyncio.to_thread(_check_images, images, mime)

    def check(data: dict) -> None:
        if not isinstance(data["lines"], list):
            raise ValueError("Thiếu danh sách câu")
        _from_reading(data)

    async with httpx.AsyncClient(timeout=150.0) as client:
        data, model = await _ask_gemini(client, _key(api_key), READ.format(pages=len(parts), notation=NOTATION),
                                        temperature=0.1, check=check, images=parts)
    result = _from_reading(data)
    if not any(sh.lyric_words(x) for x in result.lyrics.split("\n") if not sh.TAG.fullmatch(x.strip())):
        raise LyricsError("Không thấy bài hát nào trong ảnh. Hãy chụp thẳng, đủ sáng và rõ chữ.")
    # Thẻ đoạn về đúng tên app dùng, số dòng không đổi nên bản nhạc vẫn khớp
    fixed = "\n".join(normalize_lyrics(x) if sh.TAG.fullmatch(x.strip()) else x for x in result.lyrics.split("\n"))
    result.lyrics = fixed
    if result.view:
        result.view.sheet.lyrics = fixed
        result.view = view(result.view.sheet)
    logger.info(f"🎼 [Sheet] {model} đọc ảnh: {'có nốt' if result.view else 'chỉ có lời'}, {len(fixed)} chữ")
    return result
