"""
app/services/music/sheet_writer.py
──────────────────────────────────
Gemini đóng vai nhạc sĩ phổ nhạc cho lời (giai điệu, hợp âm, nhịp, giọng), hoặc đọc ảnh tờ nhạc.

Phổ nhạc cho lời chia việc như sau: code dựng khung tiết tấu (rhythm.py), Gemini chọn giọng, tốc độ, vòng hợp âm rồi điền
cao độ cho từng đoạn. Đoạn nào thiếu tiếng, thừa tiếng hay ra ngoài tầm giọng thì trả lại cho Gemini, code không tự vá.
Sau cùng code soát hợp âm với giai điệu (harmony.py): đổi hợp âm ở chỗ nốt ngân bị chỏi, điệp khúc cuối về hợp âm chủ.
"""
import asyncio
import base64
import random
import re
from dataclasses import dataclass, field
from typing import Optional

import httpx

from app.core.config import logger
from app.schemas.music import ComposeSheetRequest, ReadSheetResponse, SheetNote, SheetView, SongSheet
from app.services import gemini_keys
from app.services.music import harmony as hm
from app.services.music import rhythm as rh
from app.services.music import sheet as sh
from app.services.music.lyrics_writer import GeminiBusy, LyricsError, _ask_gemini, normalize_lyrics
from app.services.music.style_builder import GENRES, describe_selection

INLINE = re.compile(r"\[([^\[\]\s]{1,12})\]")
MAX_IMAGE = 8_000_000
# Soạn nhạc chỉ dùng các bản Flash đầy đủ. Bản Flash-Lite đếm sai nốt và bỏ qua yêu cầu (đã thử), nên hết lượt thì báo, không hạ model.
SHEET_MODELS = ["gemini-flash-latest", "gemini-3.8-flash", "gemini-3.7-flash", "gemini-3.6-flash", "gemini-3.5-flash"]
MAX_TRIES = 4        # số lần Gemini được soạn một đoạn
BEND_LIMIT = 0.08    # code dời quá chừng này số nốt của đoạn thì soạn lại
CLASH_LIMIT = 0.15   # số cặp tiếng ngược dấu được phép còn lại, miễn không rơi vào nốt ngân hay phách mạnh

NOTATION = """CÁCH GHI GIAI ĐIỆU (melody), các ký hiệu cách nhau bằng dấu cách:
- Nốt: tên nốt + quãng tám + ":" + độ dài. C4 là Đô giữa. Thăng "#", giáng "b", ví dụ C#5:2, Bb4:4. Ghi đúng cao độ thật, kể cả dấu hóa ở đầu khuông.
- Độ dài tính bằng móc kép: 1 = móc kép, 2 = móc đơn, 3 = móc đơn chấm, 4 = nốt đen, 6 = đen chấm, 8 = nốt trắng, 12 = trắng chấm, 16 = nốt tròn.
- MỖI TIẾNG hát ứng với ĐÚNG MỘT ký hiệu nốt, theo thứ tự. Một tiếng luyến nhiều nốt thì nối bằng dấu cộng: A4:2+G4:2.
- ~A4:4 = nốt ngân tiếp từ nốt trước (dấu nối qua vạch nhịp), không có tiếng mới.
- r:4 = dấu nghỉ. | = vạch nhịp. [Dm] = hợp âm, đặt ngay trước nốt mà hợp âm bắt đầu.
Ví dụ hai câu liền nhau, nhịp 4/4, câu sau lấy đà 2 tiếng ở cuối ô của câu trước (để ý câu đầu KHÔNG kết thúc bằng "|"):
  câu 1, 7 tiếng: "r:2 [Dm] F4:2 A4:3 G4:1 F4:4 D4:4 | [Gm] G4:2 A4:6 r:4"
  câu 2, 6 tiếng: "G4:2 A4:2 | [C] C5:6 G4:2 A4:8 | [F] ~A4:4 F4:8 r:4 |" """

PLAN = """Bạn là nhạc sĩ người Việt, hơn hai mươi năm viết ca khúc. Hãy chọn giọng (tông), nhịp, tốc độ và vòng hợp âm cho lời dưới đây. Chưa viết giai điệu.

Phong cách: {style}
{orders}
LỜI:
{lyrics}

YÊU CẦU
- "chords": mỗi đoạn một vòng 4 hoặc 8 hợp âm, mỗi hợp âm một ô nhịp, app sẽ lặp vòng cho đủ số ô. Muốn đổi hợp âm giữa ô thì ghi hai hợp âm cách nhau bằng dấu cách, ví dụ "Dm G".
- Vòng hợp âm của Chorus khác Verse để điệp khúc nghe mở ra. Hợp âm tự nhiên với giọng và phong cách, không dùng một vòng cho mọi đoạn.
- "bpm" là số nốt đen mỗi phút, hợp với dòng nhạc{bpm}.
Trả về JSON: {{"key": "ví dụ Dm hoặc G", "meter": "{meters}", "bpm": 72, "chords": {{{names}}}}}"""

FILL = """Bạn là nhạc sĩ người Việt, hơn hai mươi năm viết ca khúc. Tiết tấu, hợp âm đã có sẵn. Việc của bạn: điền CAO ĐỘ cho từng tiếng của đoạn [{section}], thành một giai điệu MỚI, có hồn, không mượn của bài đã có.

Bài: {style}. Giọng {key}, nhịp {meter}, {bpm} BPM.
{done}
ĐOẠN CẦN ĐIỀN
Mỗi dòng: số thứ tự | tiếng | độ dài (móc kép, 4 = một phách) | chỗ rơi | so với tiếng ngay trước, để hát không nghe ra chữ khác | hợp âm khi đổi
{table}

TẦM GIỌNG của đoạn, chỉ dùng các nốt này: {notes}.
Nốt trong từng hợp âm: {tones}.
{lift}
CÁCH VIẾT GIAI ĐIỆU
1. Cột "so với tiếng trước": "không thấp hơn" nghĩa là bằng hoặc cao hơn, "không cao hơn" là bằng hoặc thấp hơn, hai loại này bắt buộc. Có chữ "nên" là tiếng nhẹ, lướt qua: được đi ngược ở tối đa {loose} chỗ trong đoạn khi giai điệu nhờ vậy hay hơn. "tùy ý" thì đi đâu cũng được. Đây là bài hát, đừng để giai điệu nhấp nhô y như giọng nói.
2. Trong khuôn đó vẫn phải có đường nét: mỗi câu đi lên tới một đỉnh rồi hạ, hoặc ngược lại, dùng từ 4 cao độ trở lên. Không đứng mãi quanh hai ba nốt, không đọc đều đều. Chủ yếu đi liền bậc và nhảy quãng 3, quãng 4, thỉnh thoảng một quãng 5 hoặc 6 ở chỗ nhấn. Không nhảy quá một quãng tám.
3. Tiếng ghi "mạnh" hoặc dài từ 6 trở lên nên là nốt trong hợp âm đang vang. Tiếng dài từ {beat} trở lên không được cao hơn một nốt của hợp âm đúng nửa cung (ví dụ Rê trên A7, vì A7 có Đô thăng).
4. Cuối câu 1, câu 3 dừng ở nốt còn lơ lửng; cuối đoạn dừng ở nốt nghe trọn.
{rules}
Trả về JSON, mỗi tiếng đúng một mục, đủ mọi tiếng của mọi câu, theo thứ tự:
{{"lines": [{{"n": số câu, "notes": [{{"i": 1, "t": "tiếng", "p": "A3"}}]}}]}}
"p" là tên nốt kèm quãng tám, C4 là Đô giữa."""

AGAIN = """

LẦN TRƯỚC BẠN VIẾT:
{before}
CHƯA ĐẠT, vì:
{faults}
Sửa đúng những chỗ trên, câu nào không bị nhắc thì giữ nguyên nốt. Trả về lại ĐỦ mọi câu."""

# Điệp khúc cao hơn phiên khúc bao nhiêu nửa cung, theo diễn biến của bài
LIFT = {"build": (5, 10), "slow_burn": (5, 10), "energetic": (3, 7), "intimate": (2, 5)}
# Tầm giọng của từng loại đoạn (số nửa cung, 60 = Đô giữa), theo mức chênh ở trên
ZONES = {5: {"verse": (57, 69), "pre": (60, 72), "chorus": (64, 77), "bridge": (62, 76)},
         3: {"verse": (59, 71), "pre": (61, 74), "chorus": (63, 76), "bridge": (62, 76)},
         2: {"verse": (57, 71), "pre": (59, 72), "chorus": (60, 74), "bridge": (59, 74)}}


def _kind(section: str) -> str:
    name = section.lower()
    return ("chorus" if sh._is_chorus(name) else "pre" if name.startswith("pre") else "bridge" if name.startswith("bridge") else "verse")


@dataclass
class Part:
    """Một đoạn của bài. `lines` rỗng là nhạc dạo."""
    name: str
    r: int
    lines: list[rh.Line] = field(default_factory=list)
    start: int = 0
    end: int = 0
    echo: Optional[tuple[rh.Line, rh.Line, int]] = None  # (câu móc, câu nhắc lại nét của nó, số tiếng của nét)

    @property
    def slots(self) -> list[rh.Slot]:
        return [x for line in self.lines for x in line.slots]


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


def _parts(rows: list[dict], hooks: list[int]) -> list[Part]:
    parts: list[Part] = []
    now = object()
    for row in rows:
        if row["part"] != now:
            now = row["part"]
            parts.append(Part(name=row["section"], r=row["r"]))
        if row["words"]:
            parts[-1].lines.append(rh.Line(r=row["r"], words=row["words"], hook=row["r"] in hooks,
                                           text=f"{row['section']}|{' '.join(row['words']).lower()}"))
    return parts


def _set_echo(parts: list[Part]) -> list[str]:
    """Mỗi điệp khúc: chọn sẵn câu thứ hai để nhắc lại nét câu móc. Trả về lời cảnh báo khi lời không có câu nào hợp."""
    chosen: dict[tuple[str, ...], Optional[tuple[int, int, int]]] = {}
    warnings = []
    for part in parts:
        if not part.lines or not sh._is_chorus(part.name):
            continue
        texts = tuple(x.text for x in part.lines)
        hooks = [k for k, x in enumerate(part.lines) if x.hook]
        if any(texts.count(texts[k]) > 1 for k in hooks):  # câu móc hát hai lần trong điệp khúc: nét tự lặp
            continue
        if texts not in chosen:
            chosen[texts] = sh.echo_line([x.words for x in part.lines], hooks)
            if chosen[texts] is None:
                warnings.append(f"Đoạn {part.name}: không có câu nào có thanh điệu gần giống câu móc, nên nét câu móc chỉ vang một lần. "
                                "Viết thêm một câu gần giống câu móc thì bài dễ nhớ hơn.")
        if chosen[texts]:
            h, o, count = chosen[texts]
            part.echo = (part.lines[h], part.lines[o], count)
            part.lines[h].motif = part.lines[o].motif = count
    return warnings


def _skeleton(parts: list[Part], meter: str, bpm: int, genre: Optional[str], rng: random.Random) -> list[str]:
    """Dựng khung tiết tấu cho cả bài. Trả về các cảnh báo."""
    family, unit = rh.FAMILY.get(genre or "", "pop"), rh.UNIT[meter]
    known: dict[str, rh.Pattern] = {}
    first: dict[str, list[rh.Line]] = {}
    warnings = _set_echo(parts)
    rh.shape_song([(p.name, p.lines) for p in parts], meter, bpm, family, rng)
    room = unit
    for k, part in enumerate(parts):
        if not part.lines:
            room = unit
            continue
        after = 0
        if k + 1 < len(parts) and parts[k + 1].lines:
            coming = parts[k + 1].lines[0]
            after = sum(known[coming.text].pickup) if coming.text in known else 4 * (coming.entry == "pickup")
        rh.choose(part.lines, sh._is_chorus(part.name), first.get(part.name, []), known, room, after, meter, family, bpm, rng)
        first.setdefault(part.name, part.lines)
        last = part.lines[-1]
        room = rh._hold_room(last.pattern, last.bars, unit) - rh.HOLD_MIN
        if part.echo and not part.echo[0].motif:  # hai câu không có mẫu nào chung phần đầu
            part.echo = None
            warnings.append(f"Đoạn {part.name}: chưa xếp được hai câu cùng tiết tấu để nhắc lại nét câu móc.")
    layout = [{"lines": p.lines, "bars": 0 if p.lines else 4, "chorus": sh._is_chorus(p.name)} for p in parts]
    rh.lay_out(layout, meter, bpm)
    for part, box in zip(parts, layout):
        part.start, part.end = box["start"], box["end"]
    return list(dict.fromkeys(warnings))


def _place_chords(parts: list[Part], plan: dict, own: dict[int, dict[int, str]], key: str, meter: str) -> list[tuple[int, str]]:
    """Hợp âm vang lên lúc nào. Người dùng đã đặt hợp âm vào chữ thì theo đúng chữ đó."""
    out: list[tuple[int, str]] = []
    if own:
        for part in parts:
            for line in part.lines:
                out += [(line.slots[min(k, len(line.slots) - 1)].at, c) for k, c in sorted(own.get(line.r, {}).items())]
        return sorted(out)
    size = sh.BAR[meter]
    for part in parts:
        ring = plan.get(part.name) or plan.get("Chorus") or next(iter(plan.values()))
        for k, at in enumerate(range(part.start, part.end, size)):
            pair = ring[k % len(ring)]
            out.append((at, pair[0]))
            if len(pair) > 1:
                out.append((at + size // 2, pair[1]))
    last = max(part.end for part in parts) - size
    return [x for x in out if x[0] < last] + [(last, key)]  # hết bài về hợp âm chủ


def _table(part: Part, todo: list[rh.Line], chords: list[tuple[int, str]]) -> str:
    out = []
    for n, line in enumerate(part.lines, 1):
        text = " ".join(x.word for x in line.slots)
        if line not in todo:
            out.append(f"Câu {n} (đã có, không trả về): " + " ".join(f"{x.word}={sh.spell(x.pitch, 'C')}" for x in line.slots))
            continue
        out.append(f"Câu {n}, {len(line.slots)} tiếng{', CÂU MÓC' if line.hook else ''}: {text}")
        other = None
        if part.echo and any(line is x for x in part.echo[:2]):
            main, again, count = part.echo
            other = again if line is main else main
            if line is again:
                first = next(k for k, x in enumerate(part.lines, 1) if x is main)
                out.append(f"NHẮC LẠI NÉT CÂU MÓC: tiếng 1 đến {count} của câu này hát lại nốt của tiếng 1 đến {count} câu {first}, "
                           f"được đổi tối đa {sh.may_change(count)} nốt khi dấu bắt buộc.")
        before, shown = None, None
        for k, x in enumerate(line.slots, 1):
            level = sh.tone_level(x.word)
            turn = 0 if before is None else level - before
            must = before is not None and turn and (x.heavy or line.slots[k - 2].heavy)
            if other and 1 < k <= line.motif and not turn:  # tiếng này tự do nhưng câu kia cần đi một chiều: đi theo để hai câu cùng nét
                turn = sh.tone_level(other.words[k - 1]) - sh.tone_level(other.words[k - 2])
            move = "" if before is None else ("" if must else "nên ") * bool(turn) + ("không thấp hơn" if turn > 0 else "không cao hơn" if turn < 0 else "tùy ý")
            chord = hm.chord_at(chords, max(x.at, 0))
            place = "lấy đà" if x.pickup else "mạnh" if x.strong else "ngân" if x.d >= 6 else "nhẹ"
            out.append(f"{k} | {x.word} | {x.d} | {place} | {move or 'đầu câu'}" + (f" | {chord}" if chord and chord != shown else ""))
            before, shown = level, chord
    return "\n".join(out)


def _mean(slots: list[rh.Slot]) -> float:
    return sum(x.pitch * x.d for x in slots) / sum(x.d for x in slots)


def _read_part(data: dict, part: Part, todo: list[rh.Line], low: int, high: int) -> tuple[dict[int, list[int]], list[str]]:
    """Đọc câu trả lời của Gemini. Trả về ({số câu: cao độ}, lỗi). Có lỗi là phải soạn lại, không tự vá."""
    got, faults = {}, []
    for x in data["lines"]:
        got.setdefault(int(x["n"]), x["notes"])
    notes: dict[int, list[int]] = {}
    for n, line in enumerate(part.lines, 1):
        if line not in todo:
            continue
        items = got.get(n)
        if not items:
            faults.append(f"Thiếu cả câu {n}.")
            continue
        if len(items) != len(line.slots):
            faults.append(f"Câu {n} phải có đúng {len(line.slots)} mục, bạn viết {len(items)}.")
            continue
        row = []
        for k, (item, slot) in enumerate(zip(items, line.slots), 1):
            pitch = str(item.get("p") or "").strip().replace("♭", "b").replace("♯", "#")
            if not re.fullmatch(r"[A-G][#b]?[1-8]", pitch):
                faults.append(f"Câu {n}, tiếng {k} “{slot.word}”: “{pitch}” không phải tên nốt.")
                continue
            if item.get("t") and sh._plain(str(item["t"])) != sh._plain(slot.word):
                faults.append(f"Câu {n}, mục {k} phải là tiếng “{slot.word}”, bạn viết “{item['t']}”.")
            value = sh.midi(pitch)
            if not low <= value <= high:
                faults.append(f"Câu {n}, tiếng {k} “{slot.word}”: {pitch} ra ngoài tầm {sh.spell(low, 'C')} đến {sh.spell(high, 'C')}.")
            row.append(value)
        notes[n] = row
    return notes, faults


def _notes(part: Part) -> list[hm.Note]:
    return [hm.Note(x.at, x.d, x.pitch, x.word, x.r) for x in part.slots]


def _judge(part: Part, todo: list[rh.Line], key: str, low: int, high: int, verse: Optional[float],
           lift: tuple[int, int], chords: hm.Chords, meter: str, own: bool) -> tuple[list[tuple[float, str]], int]:
    """Soát phần nhạc sau khi đã đủ tiếng: chỉnh dấu trong giới hạn, độ chênh, câu móc, nốt chỏi hợp âm. Trả về ([(mức nặng, lỗi)], số nốt đã dời)."""
    faults, bent, count = [], [], sum(len(x.slots) for x in todo)
    limit = int(count * BEND_LIMIT)
    clashes = pairs = 0
    names = {id(line): n for n, line in enumerate(part.lines, 1)}

    def against(line: rh.Line) -> list[int]:
        return [k for k in range(1, len(line.slots)) if sh._clash(sh.tone_level(line.slots[k - 1].word), sh.tone_level(line.slots[k].word),
                                                                  line.slots[k].pitch - line.slots[k - 1].pitch) > 1]

    for line in todo:
        if not line.hook and not line.motif:  # nét câu móc và câu nhắc lại nó giữ nguyên, còn lệch thì để Gemini sửa
            bent += sh.bend_tones(line.slots, key, low, high, limit - len(bent))
    marks, clear = [], 0
    for line in todo:
        pairs += len(line.slots) - 1
        for k in against(line):
            a, b = line.slots[k - 1], line.slots[k]
            heavy = a.heavy or b.heavy
            clear += heavy
            clashes += 1
            up = sh.tone_level(b.word) > sh.tone_level(a.word)
            marks.append((not heavy, f"Câu {names[id(line)]}: “{b.word}” ({sh.spell(b.pitch, key)}) phải {'không thấp hơn' if up else 'không cao hơn'} "
                                     f"“{a.word}” ({sh.spell(a.pitch, key)})."))
    if clear:
        faults.append((1 + 0.2 * clear, "Nốt đi ngược dấu ở tiếng ngân hoặc phách mạnh:\n  " + "\n  ".join(t for light, t in marks if not light)))
    if clashes > max(1, int(pairs * CLASH_LIMIT)):
        faults.append((1 + 10 * max(0.0, clashes / pairs - CLASH_LIMIT), f"Quá nhiều chỗ nốt đi ngược dấu ({clashes} chỗ):\n  " + "\n  ".join(t for _, t in sorted(marks)[:12])))
    notes, beat = _notes(part), sh.BEAT[meter]
    for note, _, chord in hm.clashes(notes, chords if own else hm.settle(notes, chords, key, meter, part.end), beat):
        n = next(k for k, line in enumerate(part.lines, 1) if line.r == note.r)
        faults.append((1, f"Câu {n}: tiếng “{note.word}” ngân nốt {sh.spell(note.pitch, key)} chỏi với hợp âm {chord}. Chọn nốt khác."))
    if sh._is_chorus(part.name):
        if verse is not None:
            gap = _mean(part.slots) - verse
            if not lift[0] <= gap <= lift[1]:
                faults.append((1 + max(lift[0] - gap, gap - lift[1]), f"Cao độ trung bình của đoạn đang {'cao' if gap >= 0 else 'thấp'} hơn phiên khúc {abs(gap):.1f} nửa cung, cần cao hơn từ "
                              f"{lift[0]} đến {lift[1]}. Hãy {'nâng' if gap < lift[0] else 'hạ'} cả đoạn khoảng {max(1, round(abs(gap - sum(lift) / 2)))} nửa cung."))
        hooks = [line for line in part.lines if line.hook]
        top, longest = max(x.pitch for x in part.slots), max(x.d for x in part.slots)
        if hooks and not any(x.pitch == top for line in hooks for x in line.slots):
            faults.append((1, f"Nốt cao nhất điệp khúc ({sh.spell(top, key)}) phải nằm ở câu móc: câu {', '.join(str(names[id(h)]) for h in hooks)}."))
        for line in hooks:
            if not any(x.pitch == top or x.d == longest for x in line.slots):
                faults.append((1, f"Câu móc {names[id(line)]} phải có nốt cao nhất điệp khúc ({sh.spell(top, key)})."))
            if line.slots[-1].pitch == min(x.pitch for x in part.slots) < top:
                faults.append((1, f"Câu móc {names[id(line)]} đang rơi xuống nốt thấp nhất điệp khúc ở tiếng cuối. Hãy kết cao hơn."))
        if not own and part.slots[-1].pitch % 12 not in hm.tonic_tones(key):
            good = sorted({sh.spell(60 + t, key)[:-1] for t in hm.tonic_tones(key)})
            faults.append((1, f"Tiếng cuối của đoạn, “{part.slots[-1].word}” ({sh.spell(part.slots[-1].pitch, key)}), phải là một trong các nốt {' '.join(good)} để điệp khúc về được hợp âm chủ."))
        if part.echo:
            main, again, size = part.echo
            if not sh.echoes([x.pitch for x in main.slots[:size]], [x.pitch for x in again.slots[:size]]):
                faults.append((1.5, f"Câu {names[id(again)]} chưa nhắc lại nét câu móc. Tiếng 1 đến {size} của câu {names[id(main)]} đang là "
                               f"{' '.join(sh.spell(x.pitch, key) for x in main.slots[:size])}: cho tiếng 1 đến {size} của câu {names[id(again)]} hát lại đúng các nốt đó, "
                               f"đổi tối đa {sh.may_change(size)} nốt. Nếu dấu của hai câu không hợp thì sửa nét của cả hai câu."))
    return faults, len(bent)


def _harmonize(parts: list[Part], events: list[tuple[int, int, int, str, int, bool]], chords: hm.Chords, key: str, meter: str,
               own: bool) -> tuple[hm.Chords, list[str]]:
    """Soát hợp âm với giai điệu của cả bài. Trả về (hợp âm đã sửa, cảnh báo). Hợp âm người dùng đặt thì chỉ báo, không sửa."""
    notes = [hm.Note(at, d, pitch, word, r) for at, d, pitch, word, r, _ in events]
    end, warnings = max(part.end for part in parts), []
    choruses = [part for part in parts if part.lines and sh._is_chorus(part.name)]
    tonic = hm.tonic_tones(key)
    if not own:
        locked = {max(t for t, _ in chords)}  # hợp âm chủ ở cuối bài
        for _ in range(3):
            for part in choruses:
                last, final = _notes(part)[-1], part is choruses[-1]
                now, coming = hm.chord_at(chords, last.at + hm.ANTICIPATE), hm.chord_at(chords, part.end) if part.end < end else None
                if last.pitch % 12 not in tonic or (now == key and (not final or hm.chord_at(chords, part.end - 1) == key)):
                    continue
                if final or (coming and not hm.leads_on(now, coming, key)):
                    chords, at = hm.close_chorus(notes, chords, last, part.end, key, meter)
                    locked.add(at)
            settled = hm.settle(notes, chords, key, meter, end, frozenset(locked))
            if settled == chords:
                break
            chords = settled
    if choruses:
        last = choruses[-1].slots[-1]
        if hm.chord_at(chords, last.at + hm.ANTICIPATE) != key or last.pitch % 12 not in tonic:
            warnings.append(f"Điệp khúc cuối chưa kết về hợp âm chủ {key}.")
    for note, _, chord in hm.clashes(notes, chords, sh.BEAT[meter]):
        warnings.append(f"Tiếng “{note.word or 'nhạc dạo'}” ngân nốt {sh.spell(note.pitch, key)} còn chỏi với hợp âm {chord}.")
    return chords, list(dict.fromkeys(warnings))


def _events(parts: list[Part], key: str, meter: str) -> list[tuple[int, int, int, str, int, bool]]:
    """Mọi nốt của bài: (lúc vào, độ dài, cao độ, tiếng, dòng lời, là nhạc cụ). Nhạc dạo lấy nét của câu móc."""
    events: list[tuple[int, int, int, str, int, bool]] = []
    lines = [line for part in parts for line in part.lines]
    motif = next((line for line in lines if line.hook), lines[0])
    base = min(x.at for x in motif.slots if not x.pickup)
    base -= base % rh.UNIT[meter]
    span = motif.bars * rh.UNIT[meter]
    tonic = sh.midi(key.rstrip("m") + "4")
    for part in parts:
        events += [(x.at, x.d, x.pitch, x.word, x.r, False) for x in part.slots]
        if part.lines:
            continue
        after = min((x.at for line in lines for x in line.slots if x.at + x.d > part.end - 8 and x.at >= part.start), default=part.end)
        made = [(at + x.at - base, x.d, x.pitch) for at in range(part.start, part.end, span) for x in motif.slots if not x.pickup]
        made = [(at, min(d, min(part.end, after) - at), p) for at, d, p in made if at < min(part.end, after)]
        if part is parts[-1] and made:  # kết bài: nốt cuối về chủ âm
            at, _, p = made[-1]
            made[-1] = (at, part.end - at, min((tonic + o for o in (-12, 0, 12)), key=lambda v: abs(v - p)))
        events += [(at, d, p, "", part.r, True) for at, d, p in made]
    return sorted(events)


def _build(parts: list[Part], events: list[tuple[int, int, int, str, int, bool]], chords: hm.Chords, key: str, meter: str, bpm: int,
           lyrics: str, hooks: list[int]) -> SongSheet:
    """Ghép các nốt và hợp âm thành bản nhạc."""
    size, total = sh.BAR[meter], max(part.end for part in parts)
    changes = dict(chords)
    notes: list[SheetNote] = []

    def add(at: int, d: int, r: int, pitch: Optional[int] = None, word: str = "", inst: bool = False) -> None:
        cuts = [at, *(t for t in sorted(changes) if at < t < at + d), at + d]
        for k, (a, b) in enumerate(zip(cuts, cuts[1:])):
            notes.append(SheetNote(p=None if pitch is None else sh.spell(pitch, key), d=b - a, w=word if not k else "",
                                   c=changes.get(a), t=bool(k) and pitch is not None, i=inst, r=r))

    now = 0
    for at, d, pitch, word, r, inst in events:
        if at > now:
            add(now, at - now, notes[-1].r if notes else r)
        add(at, d, r, pitch, word, inst)
        now = at + d
    total = max(total, now + -now % size)
    if total > now:
        add(now, total - now, notes[-1].r)
    return SongSheet(key=key, meter=meter, bpm=bpm, lyrics=lyrics, notes=notes, hook=hooks, own=True)


async def compose(req: ComposeSheetRequest) -> SheetView:
    lyrics, own = split_chords(req.lyrics)
    rows = _plan(lyrics)
    if not any(row["words"] for row in rows):
        raise LyricsError("Chưa có câu hát nào để phổ nhạc.")
    if any(len(row["words"]) > rh.MAX_WORDS for row in rows):
        raise LyricsError(f"Có câu dài quá {rh.MAX_WORDS} tiếng, hát không kịp thở. Hãy ngắt thành hai dòng.")
    hooks = sh.hook_rows(lyrics, req.title, req.wish)
    parts = _parts(rows, hooks)
    style = describe_selection(req.style) or "tự chọn cho hợp với lời"
    async with httpx.AsyncClient(timeout=100.0) as client:
        ask = Asker(client, _key(req.api_key))
        key, meter, bpm, ring = await _choose_plan(ask, req, lyrics, own, style, parts)
        notices = _skeleton(parts, meter, bpm, req.style.genre, random.Random(req.seed))
        chords = _place_chords(parts, ring, own, key, meter)
        warnings, bent = await _fill_parts(ask, req, parts, chords, key, meter, bpm, style, bool(own))
    events = _events(parts, key, meter)
    chords, rubs = _harmonize(parts, events, chords, key, meter, bool(own))
    sheet = _build(parts, events, chords, key, meter, bpm, lyrics, hooks)
    logger.info(f"🎼 [Sheet] {', '.join(sorted(ask.used))} phổ nhạc: giọng {key}, nhịp {meter}, {bpm} BPM, {len(sheet.notes)} nốt, "
                f"{ask.calls} lượt hỏi, điệp khúc cao hơn phiên khúc {sh.chorus_lift(sheet)} nửa cung, dời {bent} nốt cho thuận dấu, "
                f"còn {sh.tone_clashes(sheet)} chỗ ngược dấu, {len(warnings)} đoạn chưa đạt")
    made = view(sheet)
    made.tips = warnings + notices + rubs + made.tips
    return made


class Asker:
    """Hỏi Gemini, chỉ dùng model đủ sức soạn nhạc. Model vừa trả lời được thì các đoạn sau hỏi trước, khỏi chờ lại model đang kẹt."""

    def __init__(self, client: httpx.AsyncClient, key: str) -> None:
        self.client, self.key, self.calls, self.used, self.models = client, key, 0, set(), list(SHEET_MODELS)

    async def __call__(self, prompt: str, temperature: float, check) -> dict:
        try:
            data, model = await _ask_gemini(self.client, self.key, prompt, temperature=temperature, models=self.models, check=check)
        except GeminiBusy as exc:
            raise GeminiBusy("Các model Gemini đủ sức soạn nhạc đều đang hết lượt hoặc quá tải. App không tự chuyển sang model nhẹ vì "
                             f"model nhẹ soạn sai nhiều. Đợi lượt mới rồi soạn lại nhé. ({exc})") from exc
        self.calls += 1
        self.used.add(model)
        self.models = [model] + [m for m in SHEET_MODELS if m != model]
        return data


async def _choose_plan(ask: Asker, req: ComposeSheetRequest, lyrics: str, own: dict, style: str,
                       parts: list[Part]) -> tuple[str, str, int, dict[str, list[list[str]]]]:
    """Giọng, nhịp, tốc độ, vòng hợp âm."""
    orders = []
    if req.meter:
        orders.append(f"Nhịp BẮT BUỘC: {req.meter}.")
    if req.mode:
        orders.append("Giọng BẮT BUỘC: " + ("thứ (buồn, sâu lắng)." if req.mode == "minor" else "trưởng (sáng, tươi)."))
    if req.style.bpm:
        orders.append(f"Tốc độ BẮT BUỘC: {req.style.bpm} nốt đen mỗi phút.")
    if own:
        orders.append("Người dùng đã đặt sẵn hợp âm trong ngoặc vuông: chọn giọng theo các hợp âm đó.")
    if req.wish.strip():
        orders.append(f"Ý muốn của người dùng: {req.wish.strip()}")
    names = list(dict.fromkeys(p.name for p in parts))
    usual = next((g[6] for g in GENRES if g[0] == req.style.genre), None)
    prompt = PLAN.format(style=style, orders="\n".join(orders), lyrics=req.lyrics, meters=req.meter or "4/4 | 3/4 | 6/8 | 2/4",
                         bpm=f", dòng này thường quanh {usual}" if usual else "",
                         names=", ".join(f'"{n}": ["Dm", "Gm", "C", "F"]' for n in names))

    def read(data: dict) -> tuple[str, str, int, dict[str, list[list[str]]]]:
        meter = req.meter or str(data["meter"]).strip()
        if meter not in sh.BAR:
            raise sh.SheetError(f"Không có nhịp {meter}")
        key = sh.clean_key(data["key"])
        if req.mode and key.endswith("m") != (req.mode == "minor"):
            raise sh.SheetError(f"Giọng {key} không đúng loại đã yêu cầu")
        ring = {}
        for name in names:
            ring[name] = [[c for c in (sh.clean_chord(x) for x in str(bar).split()) if c][:2] for bar in data["chords"][name]]
            if not own and (len(ring[name]) < 2 or not all(ring[name])):
                raise sh.SheetError(f"Vòng hợp âm của {name} không đọc được")
        return key, meter, max(50, min(int(req.style.bpm or float(data["bpm"])), 180)), ring

    return read(await ask(prompt, 0.7, read))


async def _fill_parts(ask: Asker, req: ComposeSheetRequest, parts: list[Part], chords: list[tuple[int, str]], key: str, meter: str,
                      bpm: int, style: str, own: bool) -> tuple[list[str], int]:
    """Gemini điền cao độ từng đoạn theo thứ tự hát. Trả về (đoạn còn chưa đạt, số nốt đã dời)."""
    lift = LIFT.get(req.style.arc or "", (2, 5))
    zones, scale = ZONES[lift[0]], sh.scale_notes(key)
    sung: dict[str, list[int]] = {}   # câu trùng lời hát y như lần đầu
    verse: list[rh.Slot] = []
    done: list[str] = []
    warnings, bent = [], 0
    if not any(_kind(p.name) == "chorus" and p.lines for p in parts):
        zones = {k: (min(z[0] for z in zones.values()), max(z[1] for z in zones.values()) - 3) for k in zones}
    for part in (p for p in parts if p.lines):
        kind = _kind(part.name)
        low, high = zones[kind]
        for line in part.lines:
            for x, pitch in zip(line.slots, sung.get(line.text, [])):
                x.pitch = pitch
        todo = [line for line in part.lines if line.text not in sung]
        if not todo:
            continue
        rules, hooks = [], [n for n, line in enumerate(part.lines, 1) if line.hook]
        aim = ""
        if kind == "chorus":
            if verse:
                mean = _mean(verse)
                aim = (f"Phiên khúc có cao độ trung bình khoảng {sh.spell(round(mean), key)}. Đoạn này phải cao hơn {lift[0]} đến {lift[1]} nửa cung, "
                       f"tức trung bình quanh {sh.spell(round(mean + sum(lift) / 2), key)}.")
            rules.append(f"5. CÂU MÓC là câu {', '.join(map(str, hooks))}: người nghe phải nhớ ngay. Nốt CAO NHẤT của cả đoạn nằm ở câu móc, "
                         "câu móc không kết ở nốt thấp nhất đoạn.")
            if part.echo:
                main, again = ([line is x for line in part.lines].index(True) + 1 for x in part.echo[:2])
                rules.append(f"6. Câu {again} NHẮC LẠI nét của câu {main} trong {part.echo[2]} tiếng đầu: viết nét đó sao cho hợp dấu của cả hai câu, "
                             f"rồi dùng lại y nguyên, chỉ đổi tối đa {sh.may_change(part.echo[2])} nốt.")
            if not own:
                rules.append(f"7. Tiếng cuối cùng của đoạn là một trong các nốt {' '.join(sorted({sh.spell(60 + t, key)[:-1] for t in hm.tonic_tones(key)}))}, để bài về được hợp âm chủ {key}.")
        elif kind == "verse":
            aim = "Phiên khúc kể chuyện, để dành chỗ cao cho điệp khúc: trung bình ở khoảng giữa tầm giọng trên." if zones["chorus"] != zones["verse"] else ""
            if verse:
                rules.append("5. Đây là phiên khúc sau: giữ nét nhạc của phiên khúc đầu, chỉ đổi nốt ở chỗ dấu của chữ khác đi.")
        elif kind == "pre":
            rules.append("5. Đoạn này dẫn vào điệp khúc: giai điệu nâng dần, câu cuối cao hơn câu đầu.")
        else:
            rules.append("5. Đoạn này đổi màu: nét nhạc khác hẳn các đoạn trước.")
        spelled = [sh.spell(v, key) for v in range(low, high + 1) if v % 12 in scale]
        used = list(dict.fromkeys(c for x in part.slots if (c := hm.chord_at(chords, max(x.at, 0)))))
        tones = "; ".join(f"{c} = " + " ".join(sorted({sh.spell(60 + t, key)[:-1] for t in sh._chord_tones(c)})) for c in used)
        prompt = FILL.format(section=part.name, style=style, key=key, meter=meter, bpm=bpm, table=_table(part, todo, chords),
                             done="CÁC ĐOẠN ĐÃ VIẾT:\n" + "\n".join(done) + "\n" if done else "", notes=" ".join(spelled),
                             tones=tones or "tự chọn", lift=aim, rules="\n".join(rules), beat=sh.BEAT[meter],
                             loose=int(sum(len(x.slots) - 1 for x in todo) * CLASH_LIMIT))
        best: Optional[tuple[float, list[str], int, dict[int, list[int]]]] = None
        extra, broken = "", []
        for _ in range(MAX_TRIES):
            data = await ask(prompt + extra, 0.9, lambda d: [(int(x["n"]), list(x["notes"])) for x in d["lines"]])
            got, broken = _read_part(data, part, todo, low, high)
            faults, moved = broken, 0
            if not broken:
                for n, line in enumerate(part.lines, 1):
                    for x, pitch in zip(line.slots, got.get(n, [])):
                        x.pitch = pitch
                found, moved = _judge(part, todo, key, low, high, _mean(verse) if verse else None, lift, chords, meter, own)
                faults, weight = [t for _, t in found], sum(c for c, _ in found)
                final = {n: [x.pitch for x in line.slots] for n, line in enumerate(part.lines, 1)}
                if best is None or weight < best[0]:
                    best = (weight, faults, moved, final)
                if not faults:
                    break
            logger.info(f"🎼 [Sheet] Đoạn {part.name} phải soạn lại: " + " / ".join(f.split(chr(10))[0] for f in faults[:4]))
            wrote = "\n".join(f"Câu {n}: " + " ".join(f"{x.get('t', '')}={x.get('p', '')}" for x in notes if isinstance(x, dict))
                              for n, notes in ((x["n"], x["notes"]) for x in data["lines"]))
            extra = AGAIN.format(before=wrote, faults="\n".join(f"- {f}" for f in faults[:14]))
        if best is None:
            raise LyricsError(f"Gemini soạn đoạn {part.name} {MAX_TRIES} lần vẫn không đúng số tiếng hoặc ra ngoài tầm giọng "
                              f"({broken[0]}). Hãy bấm soạn lại.")
        for n, line in enumerate(part.lines, 1):
            for x, pitch in zip(line.slots, best[3][n]):
                x.pitch = pitch
            sung.setdefault(line.text, [x.pitch for x in line.slots])
        bent += best[2]
        warnings += [f"Đoạn {part.name} chưa đạt sau {MAX_TRIES} lần soạn: {f.split(chr(10))[0].rstrip(':')}" for f in best[1]]
        if kind == "verse":
            verse += part.slots
        done.append(f"[{part.name}]\n" + "\n".join(" ".join(f"{x.word}={sh.spell(x.pitch, key)}" for x in line.slots) for line in part.lines))
    return warnings, bent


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
        sheet = sh.fit_range(sheet, keep_key=True)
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
