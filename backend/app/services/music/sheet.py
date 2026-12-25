"""
app/services/music/sheet.py
───────────────────────────
Bản nhạc của bài hát: nốt cho từng tiếng, hợp âm, nhịp, giọng (tông).

AI chỉ ghi nốt theo dạng gọn (xem parse_melody). Mọi việc phải đúng tuyệt đối do code làm: đủ phách trong ô nhịp,
dấu hóa, nốt nối qua vạch nhịp, và nốt đi thuận dấu tiếng Việt để hát không nghe ra chữ khác.
Bản nhạc được viết ra ABC theo hai kiểu: cho máy hát YuE2 (hai bè Vocal/Ins, từng nhóm 4 ô nhịp như chính YuE2 viết)
và cho giao diện vẽ khuông nhạc (một bè, có lời dưới nốt).
"""
import re
import unicodedata
from typing import Optional

from app.schemas.music import SheetNote, SongSheet
from app.services.music.lyrics_linter import syllables

BAR = {"2/4": 8, "3/4": 12, "4/4": 16, "6/8": 12}  # số móc kép trong một ô nhịp
BEAT = {"2/4": 4, "3/4": 4, "4/4": 4, "6/8": 6}
SPELL = (16, 12, 8, 6, 4, 3, 2, 1)  # độ dài viết được bằng một nốt
STEP = {"C": 0, "D": 2, "E": 4, "F": 5, "G": 7, "A": 9, "B": 11}
SHARPS, FLATS = "FCGDAEB", "BEADGCF"
MAJOR = {"C": 0, "G": 1, "D": 2, "A": 3, "E": 4, "B": 5, "F#": 6, "C#": 7,
         "F": -1, "Bb": -2, "Eb": -3, "Ab": -4, "Db": -5, "Gb": -6, "Cb": -7}
MINOR = {"A": 0, "E": 1, "B": 2, "F#": 3, "C#": 4, "G#": 5, "D#": 6, "A#": 7,
         "D": -1, "G": -2, "C": -3, "F": -4, "Bb": -5, "Eb": -6, "Ab": -7}
CHORD = re.compile(r"([A-G][#b]?)(maj7|maj9|m7b5|m7|m9|m6|madd9|m|dim7|dim|aug|sus2|sus4|7sus4|7|6|9|add9|)(?:/([A-G][#b]?))?")
TOKEN = re.compile(r"\[([^\]\s]+)\]|(\|)|(?:r:(\d+))|(~?[A-G][#b]?\d:\d+(?:\+[A-G][#b]?\d:\d+)*)")
TAG = re.compile(r"\[\s*([^\]]+?)\s*\]")
LOW, HIGH = 55, 79  # Sol3 tới Sol5: ngoài khoảng này người thường không hát nổi


class SheetError(ValueError):
    pass


def fifths(key: str) -> int:
    minor = key.endswith("m")
    table = MINOR if minor else MAJOR
    name = key[:-1] if minor else key
    if name not in table:
        raise SheetError(f"Không có giọng {key}")
    return table[name]


def clean_key(raw: str) -> str:
    """"D minor", "Dm", "Rê thứ"... về "Dm"; không hiểu thì báo lỗi."""
    text = str(raw or "").strip().replace("♭", "b").replace("♯", "#")
    m = re.fullmatch(r"([A-Ga-g][#b]?)\s*(m|min|minor|thứ|maj|major|trưởng|)", text)
    if not m:
        raise SheetError(f"Không hiểu giọng {text!r}")
    root = m[1][0].upper() + m[1][1:]
    key = root + ("m" if m[2] in ("m", "min", "minor", "thứ") else "")
    if key.endswith("m") and root not in MINOR:
        root = {"Db": "C#", "Gb": "F#"}.get(root, root)
        key = root + "m"
    elif not key.endswith("m") and root not in MAJOR:
        key = {"D#": "Eb", "G#": "Ab", "A#": "Bb"}.get(root, root)
    fifths(key)
    return key


def clean_chord(raw: Optional[str]) -> Optional[str]:
    text = str(raw or "").strip().replace("♭", "b").replace("♯", "#").replace("min", "m").replace("M7", "maj7")
    text = text[:1].upper() + text[1:]
    return text if CHORD.fullmatch(text) else None


def midi(pitch: str) -> int:
    alter = {"#": 1, "b": -1}.get(pitch[1], 0) if len(pitch) == 3 else 0
    return (int(pitch[-1]) + 1) * 12 + STEP[pitch[0]] + alter


def signature(key: str) -> dict[str, int]:
    n = fifths(key)
    return {c: 1 for c in SHARPS[:n]} if n >= 0 else {c: -1 for c in FLATS[:-n]}


def spell(value: int, key: str) -> str:
    """Cao độ -> tên nốt hợp với hóa biểu của giọng."""
    sign, flat = signature(key), fifths(key) < 0
    for name, step in STEP.items():
        if (step + sign.get(name, 0)) % 12 == value % 12:
            return _named(name, sign.get(name, 0), value)
    for name, step in STEP.items():
        if step == value % 12:
            return _named(name, 0, value)
    # Nốt ngoài giọng: giọng thứ dùng nốt dẫn thăng (Đô thăng trong Rê thứ), còn lại theo chiều hóa biểu
    leading = key.endswith("m") and (value + 1) % 12 == midi(key[:-1] + "4") % 12
    alter = -1 if flat and not leading else 1
    return next(_named(n, alter, value) for n, s in STEP.items() if (s + alter) % 12 == value % 12)


def _named(name: str, alter: int, value: int) -> str:
    octave = (value - alter - STEP[name]) // 12 - 1
    return f"{name}{'#' if alter > 0 else 'b' if alter < 0 else ''}{octave}"


# ── Đọc bản ghi của AI ──────────────────────────────────────────────────────
def parse_melody(text: str) -> list[dict]:
    """Dạng gọn, cách nhau bằng dấu cách, độ dài tính bằng móc kép:
      [Dm]  hợp âm đổi từ đây      |  vạch nhịp      r:4  nghỉ
      A4:2  một tiếng một nốt      A4:2+G4:2  một tiếng luyến nhiều nốt      ~A4:4  ngân tiếp nốt trước, không có tiếng mới
    """
    out: list[dict] = []
    for m in TOKEN.finditer(str(text or "").replace("♭", "b").replace("♯", "#")):
        if m[1]:
            chord = clean_chord(m[1])
            if chord:
                out.append({"chord": chord})
        elif m[2]:
            out.append({"bar": True})
        elif m[3]:
            if int(m[3]):
                out.append({"rest": min(int(m[3]), 64)})
        else:
            body = m[4]
            notes = [(p.split(":")[0], max(1, min(int(p.split(":")[1]), 64))) for p in body.lstrip("~").split("+")]
            out.append({"notes": notes, "held": body.startswith("~")})
    return out


def _fit_words(items: list[dict], words: list[str]) -> list[dict]:
    """Số nốt lệch số tiếng: tiếng thừa thì chia đôi nốt dài nhất, nốt thừa thì luyến và ngân vào tiếng cuối."""
    sung = [i for i in items if "notes" in i and not i["held"]]
    if not sung:
        raise SheetError("Có câu chưa có nốt nào")
    while len(sung) < len(words):
        longest = max(sung, key=lambda i: i["notes"][-1][1])
        pitch, size = longest["notes"][-1]
        half = {"notes": [(pitch, max(1, size // 2))], "held": False}
        longest["notes"][-1] = (pitch, max(1, size - size // 2))
        at = next(k for k, i in enumerate(items) if i is longest)
        items.insert(at + 1, half)
        sung = [i for i in items if "notes" in i and not i["held"]]
    extras = sung[len(words):]
    for extra in extras[:1]:
        extra["held"] = True
    for extra in extras[1:]:  # luyến một nốt là đủ, phần còn lại ngân dài ra
        before = extras[0]["notes"]
        before[-1] = (before[-1][0], before[-1][1] + sum(d for _, d in extra["notes"]))
    dropped = {id(extra) for extra in extras[1:]}
    items = [i for i in items if id(i) not in dropped]
    for item, word in zip(sung, words):
        item["word"] = word
    return items


def _fix_bar(bar: list[SheetNote], size: int, first: bool) -> None:
    """Cho ô nhịp đủ phách. Ô đầu đoạn thiếu là nhịp lấy đà: thêm dấu nghỉ đằng trước. Ô có câu sau lấy đà thì
    bù vào chỗ nghỉ giữa hai câu, để tiếng lấy đà vẫn nằm sát vạch nhịp."""
    total = sum(n.d for n in bar)
    if total < size:
        at = next((k for k in range(len(bar) - 1, 0, -1) if bar[k].r != bar[k - 1].r), len(bar))
        if first:
            bar.insert(0, SheetNote(d=size - total, r=bar[0].r))
        elif bar[at - 1].p is None or size - total <= 4:
            bar[at - 1].d += size - total
        else:
            bar.insert(at, SheetNote(d=size - total, r=bar[at - 1].r))
    while total > size:
        longest = max(bar, key=lambda n: (n.p is None and n.d > 1, n.d))
        if longest.d <= 1:  # nhiều nốt hơn chỗ chứa: để ô sau chứa tiếp
            break
        longest.d -= 1
        total -= 1


def _length(bar: list[SheetNote]) -> int:
    return sum(n.d for n in bar)


def _flow(bars: list[list[SheetNote]], line: list[list[SheetNote]], closed: bool, size: int) -> None:
    """Nối các ô của một câu vào đoạn đang viết. Câu mở đầu bằng vài phách lẻ vừa chỗ còn trống ở ô cuối của câu
    trước là câu lấy đà: cho vào chung ô đó."""
    if bars and line:
        have, more = _length(bars[-1]), _length(line[0])
        if have < size and more and (have + more == size or (not closed and have + more < size)):
            bars[-1] += line.pop(0)
    bars += line


def _overlap(before: list[SheetNote], bars: list[list[SheetNote]], size: int) -> None:
    """Đoạn mới lấy đà vào chỗ nghỉ cuối đoạn trước, khỏi hở gần hết một ô nhịp."""
    lead = bars[0][0]
    pickup = size - lead.d
    if (len(bars) < 2 or lead.p or bars[0][-1].p is None or not 0 < pickup <= size // 2 or before[-1].p
            or before[-1].d < pickup or _length(before) != size or _length(bars[0]) != size):
        return
    if lead.c and not any(n.c for n in bars[0][1:]) and not bars[1][0].c:
        bars[1][0].c = lead.c
    before[-1].d -= pickup
    if not before[-1].d:
        gone = before.pop()
        if gone.c and not bars[0][1].c:
            bars[0][1].c = gone.c
    before += bars.pop(0)[1:]


def build_sheet(rows: list[dict], key: str, meter: str, bpm: int, lyrics: str) -> SongSheet:
    """rows: [{"r": số dòng trong lời, "words": [...], "melody": "...", "part": thứ tự đoạn}], dòng không có words là
    nhạc dạo. Các câu trong một đoạn chảy liền nhau, một ô nhịp có thể chứa cuối câu này và đầu câu sau; mỗi đoạn
    luôn trọn số ô nhịp."""
    if meter not in BAR:
        meter = "4/4"
    size = BAR[meter]
    parts: list[list[list[SheetNote]]] = []
    chord: Optional[str] = None
    last: Optional[str] = None
    part, closed = object(), True
    for row in rows:
        items = parse_melody(row["melody"])
        if row["words"]:
            items = _fit_words(items, row["words"])
        bars: list[list[SheetNote]] = [[]]
        for item in items:
            if item.get("bar"):
                if bars[-1]:
                    bars.append([])
                continue
            if "chord" in item:
                chord = item["chord"]
                continue
            new = []
            if "rest" in item:
                new.append(SheetNote(d=item["rest"], r=row["r"]))
            else:
                for k, (pitch, d) in enumerate(item["notes"]):
                    held = item["held"] and k == 0
                    new.append(SheetNote(p=pitch, d=d, r=row["r"], w=item.get("word", "") if k == 0 else "",
                                         t=held and pitch == last, i=not row["words"]))
                    last = pitch
            if chord and new:
                new[0].c, chord = chord, None
            bars[-1] += new
        if row.get("part") != part:
            part = row.get("part")
            parts.append([])
        _flow(parts[-1], [b for b in bars if b], closed, size)
        closed = not bars[-1]

    done: list[list[list[SheetNote]]] = []
    for bars in parts:
        # Dấu nghỉ lẻ đứng một mình sau vạch nhịp là AI ghi dư: giữ lại sẽ thành cả một ô im lặng
        bars = [b for b in bars if any(n.p for n in b) or _length(b) >= size]
        if not bars:
            continue
        for k, bar in enumerate(bars):
            if _length(bar) <= 2 * size:  # AI quên vạch nhịp thì ô dài gấp nhiều lần: cứ để chảy sang ô sau
                _fix_bar(bar, size, first=k == 0)
        short = -sum(_length(b) for b in bars) % size
        if short:
            bars[-1].append(SheetNote(d=short, r=bars[-1][-1].r))
        if done:
            _overlap(done[-1][-1], bars, size)
        done.append(bars)
    if not done:
        raise SheetError("Bản nhạc chưa có nốt nào")
    return SongSheet(key=key, meter=meter, bpm=max(40, min(int(bpm or 80), 200)), lyrics=lyrics,
                     notes=[n for bars in done for b in bars for n in b])


def fit_range(sheet: SongSheet, keep_key: bool, fold: bool = True) -> SongSheet:
    """Đưa giọng hát vào tầm người hát được. Được đổi giọng của bài thì dời cả bài vài nửa cung, nét nhạc giữ nguyên;
    phải giữ giọng thì chỉ dời theo quãng tám. fold: nốt nào vẫn còn ra ngoài thì gập riêng nốt đó (bản chép từ ảnh thì không)."""
    sung = [midi(n.p) for n in sheet.notes if n.p and not n.i]
    if not sung:
        return sheet

    def outside(shift: int) -> int:
        return sum(max(0, LOW - v - shift, v + shift - HIGH) for v in sung)

    shift = min((-24, -12, 0, 12, 24), key=lambda s: (outside(s), abs((min(sung) + max(sung)) / 2 + s - 67)))
    if not keep_key and outside(shift):
        extra = min(range(-6, 7), key=lambda s: (outside(shift + s), abs(s)))
        sheet = transpose(sheet, extra)
    for n in sheet.notes:
        if n.p and not n.i:
            n.p = f"{n.p[:-1]}{max(1, min(8, int(n.p[-1]) + shift // 12))}"
            if fold:
                while midi(n.p) > HIGH:
                    n.p = f"{n.p[:-1]}{int(n.p[-1]) - 1}"
                while midi(n.p) < LOW:
                    n.p = f"{n.p[:-1]}{int(n.p[-1]) + 1}"
    return sheet


def add_breaths(sheet: SongSheet) -> None:
    """Cuối câu ngân liền sang câu sau thì bớt một chút cho ca sĩ lấy hơi."""
    out: list[SheetNote] = []
    for n in sheet.notes:
        end = out[-1] if out else None
        if end and n.w and n.p and end.p and end.r != n.r and not end.i and end.d >= 4:
            gap = 2 if end.d >= 6 else 1
            end.d -= gap
            out.append(SheetNote(d=gap, r=end.r))
        out.append(n)
    sheet.notes = out


# ── Nốt thuận dấu tiếng Việt ────────────────────────────────────────────────
def tone_level(word: str) -> int:
    """0 = giọng xuống (huyền, hỏi, nặng), 1 = ngang, 2 = giọng lên (sắc, ngã)."""
    marks = set(unicodedata.normalize("NFD", word))
    if marks & {"\u0301", "\u0303"}:
        return 2
    return 0 if marks & {"\u0300", "\u0309", "\u0323"} else 1


def _clash(a: int, b: int, move: int) -> int:
    """Hai tiếng liền nhau, nốt đi `move` nửa cung: 0 = thuận tai, càng lớn càng dễ nghe ra chữ khác."""
    want = b - a
    if want > 0:
        return 2 if move < 0 else (1 if move == 0 and want == 2 else 0)
    if want < 0:
        return 2 if move > 0 else (1 if move == 0 and want == -2 else 0)
    return 1 if a != 1 and abs(move) > 7 else 0


def _groups(sheet: SongSheet) -> list[list[list[SheetNote]]]:
    """Từng câu -> từng tiếng -> các nốt của tiếng đó."""
    lines: dict[int, list[list[SheetNote]]] = {}
    for n in sheet.notes:
        if n.p is None or n.i:
            continue
        words = lines.setdefault(n.r, [])
        if n.w or not words:
            words.append([n])
        else:
            words[-1].append(n)
    return list(lines.values())


def tone_clashes(sheet: SongSheet) -> int:
    return sum(_clash(tone_level(a[0].w), tone_level(b[0].w), midi(b[0].p) - midi(a[-1].p)) > 1
               for line in _groups(sheet) for a, b in zip(line, line[1:]))


def _chord_tones(chord: Optional[str]) -> set[int]:
    m = CHORD.fullmatch(chord or "")
    if not m:
        return set()
    root = midi(m[1] + "4") % 12
    kind = m[2]
    third = 3 if kind.startswith("m") and not kind.startswith("maj") or kind.startswith("dim") else 4
    fifth = 6 if "dim" in kind or "b5" in kind else 8 if kind == "aug" else 7
    tones = {root, (root + third) % 12, (root + fifth) % 12}
    if "7" in kind:
        tones.add((root + (11 if "maj" in kind else 10)) % 12)
    return tones


def smooth_tones(sheet: SongSheet) -> None:
    """Dời ít nốt nhất, trong giọng của bài, để nốt lên xuống cùng chiều với dấu của chữ. Nét câu móc không đụng tới:
    chữ nào ngược dấu ở đó thì word_tips gợi ý đổi chữ."""
    fixed = {id(word[0]) for take in hook(sheet) for word in take}
    sign = signature(sheet.key)
    scale = {(s + sign.get(n, 0)) % 12 for n, s in STEP.items()}
    chord, tones = None, {}
    for n in sheet.notes:
        chord = n.c or chord
        tones[id(n)] = _chord_tones(chord)
    for line in _groups(sheet):
        options = []
        for word in line:
            now = midi(word[0].p)
            long = sum(n.d for n in word) >= 6
            picks = {now: 0.0}
            for value in () if id(word[0]) in fixed else range(max(LOW, now - 7), min(HIGH, now + 7) + 1):
                if value % 12 in scale and value != now:
                    home = tones[id(word[0])]
                    picks[value] = 0.6 + abs(value - now) * 0.35 + (0.9 if long and home and value % 12 not in home else 0)
            options.append(picks)
        best = {v: (c, [v]) for v, c in options[0].items()}
        for k in range(1, len(line)):
            a, b = tone_level(line[k - 1][0].w), tone_level(line[k][0].w)
            tail = midi(line[k - 1][-1].p) - midi(line[k - 1][0].p)
            step = {}
            for value, cost in options[k].items():
                step[value] = min(((c + cost + 4 * _clash(a, b, value - prev - tail)
                                    + max(0, abs(value - prev) - 5) * 0.3, path + [value])
                                   for prev, (c, path) in best.items()), key=lambda x: x[0])
            best = step
        for word, value in zip(line, min(best.values(), key=lambda x: x[0])[1]):
            shift = value - midi(word[0].p)
            if shift:
                for n in word:
                    moved = midi(n.p) + shift
                    while n is not word[0] and moved % 12 not in scale:
                        moved -= 1
                    n.p = spell(moved, sheet.key)
    # Nốt ngân nối phải cùng cao độ với nốt trước nó
    prev = None
    for n in sheet.notes:
        if n.t and prev and prev.p:
            n.p = prev.p
        prev = n if n.p else prev


# ── Câu móc ─────────────────────────────────────────────────────────────────
def _is_chorus(name: str) -> bool:
    return name.strip().lower().startswith(("chorus", "điệp khúc"))


def _same_shape(a: list[list[SheetNote]], b: list[list[SheetNote]]) -> bool:
    """Cùng tiết tấu (tiếng cuối dài ngắn tùy ý) và cùng đường lên xuống, kể cả khi hát cao hay thấp hơn vài bậc."""
    if any(sum(n.d for n in x) != sum(n.d for n in y) for x, y in zip(a[:-1], b[:-1])):
        return False
    for k in range(1, len(a)):
        x, y = (midi(w[k][0].p) - midi(w[k - 1][0].p) for w in (a, b))
        if (x > 0) - (x < 0) != (y > 0) - (y < 0) or abs(x - y) > 2:
            return False
    return True


def hook(sheet: SongSheet) -> list[list[list[SheetNote]]]:
    """Mọi lần xuất hiện của nét nhạc dài 1–2 ô được nhắc lại nhiều nhất trong điệp khúc (rỗng = không có)."""
    names, size = _sections(sheet), BAR[sheet.meter]
    lines = [line for line in _groups(sheet) if _is_chorus(names.get(line[0][0].r, (0, ""))[1])]
    if not lines:
        return []
    part = names[lines[0][0][0].r]
    once = [line for line in lines if names[line[0][0].r] == part]  # điệp khúc lặp lại không tính là nhắc câu móc

    def takes(shape: list[list[SheetNote]], where: list[list[list[SheetNote]]]) -> list[list[list[SheetNote]]]:
        found = []
        for line in where:
            k = 0
            while k + len(shape) <= len(line):
                if _same_shape(shape, line[k:k + len(shape)]):
                    found.append(line[k:k + len(shape)])
                    k += len(shape)
                else:
                    k += 1
        return found

    best, score = None, 0
    for line in once:
        for a in range(len(line)):
            for b in range(a + 3, len(line) + 1):
                shape = line[a:b]
                span = sum(n.d for w in shape for n in w)
                if not size * 0.7 <= span <= size * 2 or len({w[0].p for w in shape}) < 2:
                    continue
                times = len(takes(shape, once))
                if times > 1 and times * len(shape) > score:
                    best, score = shape, times * len(shape)
    return takes(best, lines) if best else []


def chorus_lift(sheet: SongSheet) -> Optional[float]:
    """Điệp khúc cao hơn phiên khúc trung bình bao nhiêu nửa cung (nốt dài tính nặng hơn). None = thiếu một trong hai."""
    names, total = _sections(sheet), {True: [0, 0], False: [0, 0]}
    for n in sheet.notes:
        name = names.get(n.r, (0, ""))[1].lower()
        if n.p and not n.i and (_is_chorus(name) or name.startswith("verse")):
            box = total[_is_chorus(name)]
            box[0] += midi(n.p) * n.d
            box[1] += n.d
    if not total[True][1] or not total[False][1]:
        return None
    return round(total[True][0] / total[True][1] - total[False][0] / total[False][1], 1)


TONES = {0: "có dấu huyền, hỏi hoặc nặng", 1: "không dấu", 2: "có dấu sắc hoặc ngã"}


def word_tips(sheet: SongSheet) -> list[str]:
    """Chữ còn bị nốt kéo ngược dấu, thường ở câu móc vì nét câu móc được giữ nguyên: gợi ý đổi chữ."""
    text = sheet.lyrics.split("\n")
    tips: dict[str, None] = {}
    for line in _groups(sheet):
        tone = [tone_level(w[0].w) for w in line]
        move = [midi(b[0].p) - midi(a[-1].p) for a, b in zip(line, line[1:])]

        def clash(k: int, value: int) -> int:
            left = _clash(tone[k - 1], value, move[k - 1]) if k else 0
            return max(left, _clash(value, tone[k + 1], move[k]) if k + 1 < len(line) else 0)

        for k in range(1, len(line)):
            if _clash(tone[k - 1], tone[k], move[k - 1]) < 2:
                continue
            at, good = next(((x, ok) for x in (k, k - 1) if (ok := [v for v in (1, 0, 2) if clash(x, v) < 2])), (k, []))
            word = line[at][0].w.strip(" ,.!?;:…\"")
            advice = f"đổi thành chữ {' hoặc '.join(TONES[v] for v in good)}" if good else "viết lại câu này"
            tips[f"Câu “{text[line[k][0].r].strip()}”: chữ “{word}” đi ngược nốt nhạc, dễ nghe ra chữ khác. Nên {advice}."] = None
    return list(tips)


def reword(sheet: SongSheet, lyrics: str) -> SongSheet:
    """Thay chữ mà giữ nguyên nốt. Chỉ được khi câu nào cũng còn đúng số tiếng."""
    old, new = sheet.lyrics.split("\n"), lyrics.split("\n")
    same = len(old) == len(new)
    for a, b in zip(old, new):
        tags = [TAG.fullmatch(x.strip()) for x in (a, b)]
        if any(tags):
            same = same and all(tags) and tags[0][1] == tags[1][1]
        elif len(lyric_words(a)) != len(lyric_words(b)):
            same = False
    if not same:
        raise SheetError("Số tiếng trong câu đã khác nên không giữ nốt cũ được. Hãy soạn lại theo lời mới.")
    made = sheet.model_copy(deep=True, update={"lyrics": lyrics})
    left = {r: lyric_words(x) for r, x in enumerate(new) if not TAG.fullmatch(x.strip())}
    for n in made.notes:
        if n.w:
            n.w = left[n.r].pop(0)
    return made


# ── Đổi giọng (tông) ────────────────────────────────────────────────────────
def transpose(sheet: SongSheet, steps: int) -> SongSheet:
    minor = sheet.key.endswith("m")
    table = MINOR if minor else MAJOR
    root = (midi(sheet.key.rstrip("m") + "4") + steps) % 12
    name = min((k for k in table if midi(k + "4") % 12 == root), key=lambda k: (abs(table[k]), table[k]))
    key = name + ("m" if minor else "")

    def root_name(old: str) -> str:
        return spell(midi(old + "4") + steps, key)[:-1]

    new = sheet.model_copy(deep=True, update={"key": key})
    for n in new.notes:
        if n.p:
            n.p = spell(midi(n.p) + steps, key)
        m = CHORD.fullmatch(n.c or "")
        if m:
            n.c = root_name(m[1]) + m[2] + (f"/{root_name(m[3])}" if m[3] else "")
    return new


# ── Viết ra ABC ─────────────────────────────────────────────────────────────
def _abc_pitch(pitch: str, state: dict[str, int], sign: dict[str, int]) -> str:
    name, octave = pitch[0], int(pitch[-1])
    alter = {"#": 1, "b": -1}.get(pitch[1], 0) if len(pitch) == 3 else 0
    mark = ""
    if state.get(f"{name}{octave}", sign.get(name, 0)) != alter:
        mark = {1: "^", -1: "_", 0: "="}[alter]
        state[f"{name}{octave}"] = alter
    if octave >= 5:
        return mark + name.lower() + "'" * (octave - 5)
    return mark + name + "," * (4 - octave)


def _pieces(d: int) -> list[int]:
    out = []
    while d:
        size = next(s for s in SPELL if s <= d)
        out.append(size)
        d -= size
    return out


def _bars(sheet: SongSheet) -> list[list[dict]]:
    """Cắt chuỗi nốt theo vạch nhịp; nốt dài qua vạch nhịp thành hai nốt nối."""
    size = BAR[sheet.meter]
    bars: list[list[dict]] = [[]]
    room = size
    notes = sheet.notes
    for k, n in enumerate(notes):
        left, first = n.d, True
        joined = k + 1 < len(notes) and notes[k + 1].t and notes[k + 1].p == n.p and n.p is not None
        while left:
            part = min(left, room)
            pieces = _pieces(part)
            for j, d in enumerate(pieces):
                more = left > part or j < len(pieces) - 1
                bars[-1].append({"n": n, "p": n.p, "d": d, "first": first, "chord": n.c if first else None,
                                 "tie": n.p is not None and (more or joined), "at": size - room})
                first = False
                room -= d
            left -= part
            if not room:
                bars.append([])
                room = size
    return [b for b in bars if b]


def _write_bar(bar: list[dict], sheet: SongSheet, inst: Optional[bool], beams: bool = False) -> str:
    """inst: None = viết hết; False = chỉ giọng hát; True = chỉ nhạc cụ (nốt của bè kia thành dấu nghỉ)."""
    sign, state, out = signature(sheet.key), {}, []
    for x in bar:
        mine = x["p"] is not None and (inst is None or x["n"].i == inst)
        size = str(x["d"]) if x["d"] > 1 else ""
        text = (_abc_pitch(x["p"], state, sign) if mine else "z") + size + ("-" if mine and x["tie"] else "")
        if x["chord"] and inst is not True:
            text = f'"{x["chord"]}"' + text
        if beams and out and x["at"] % BEAT[sheet.meter] == 0:
            text = " " + text
        out.append(text)
    return "".join(out)


def model_abc(sheet: SongSheet) -> str:
    """Bản nốt cho máy hát, đúng cách trình bày YuE2 tự viết: hai bè, mỗi nhóm tối đa 4 ô, có ghi tên đoạn."""
    head = ["X:1", "T:", f"M:{sheet.meter}", "L:1/16", f"Q:1/4={sheet.bpm}",
            'V: Vocal clef=treble name="Vocal Melody" snm="Vocal"',
            'V: Ins clef=treble name="Ins Melody" snm="Inst."', f"K:{sheet.key}"]
    names = _sections(sheet)
    groups: list[tuple[str, list[list[dict]]]] = []
    for bar in _bars(sheet):
        owner = next((x["n"] for x in bar if x["p"]), bar[0]["n"])
        name = names.get(owner.r, (0, "Verse"))
        if not groups or groups[-1][0] != name or len(groups[-1][1]) == 4:
            groups.append((name, []))
        groups[-1][1].append(bar)
    out, now = head, None
    for name, bars in groups:
        if name != now:
            out.append(f"% {name[1].lower()}")
            now = name
        for voice, inst in (("Vocal", False), ("Ins", True)):
            out.append(f"V: {voice}")
            silent = not any(x["p"] and x["n"].i == inst for b in bars for x in b)
            chords = not inst and any(x["chord"] for b in bars for x in b)
            if silent and not chords:
                out.append(f"Z{len(bars) if len(bars) > 1 else ''}|")
            else:
                out.append("".join(_write_bar(b, sheet, inst) + "|" for b in bars))
    return "\n".join(out) + "\n"


def _sections(sheet: SongSheet) -> dict[int, tuple[int, str]]:
    """Số dòng trong lời -> (thứ tự đoạn, tên đoạn)."""
    out, now = {}, (0, "Verse")
    for r, text in enumerate(sheet.lyrics.split("\n")):
        tag = TAG.fullmatch(text.strip())
        if tag:
            now = (now[0] + 1, tag[1])
        out[r] = now
    return out


def staff_abc(sheet: SongSheet) -> str:
    """Bản cho giao diện vẽ khuông nhạc: mỗi hàng 4 ô (nhịp 2/4: hết câu thì xuống hàng), lời dưới nốt."""
    out = ["X:1", f"M:{sheet.meter}", "L:1/16", f"Q:1/4={sheet.bpm}", f"K:{sheet.key}"]
    names = _sections(sheet)
    bars = _bars(sheet)
    rows: list[list[list[dict]]] = [[]]

    def part_of(bar: list[dict]) -> Optional[tuple[int, str]]:
        return names.get(next((x["n"] for x in bar if x["p"]), bar[0]["n"]).r)

    for k, bar in enumerate(bars):
        rows[-1].append(bar)
        after = bars[k + 1] if k + 1 < len(bars) else []
        ended = bool({x["n"].r for x in bar} - {x["n"].r for x in after})  # có câu kết thúc trong ô này
        if len(rows[-1]) >= 4 or (ended and len(rows[-1]) >= 2) or (after and part_of(after) != part_of(bar)):
            rows.append([])
    shown = None
    for row in (r for r in rows if r):
        section = part_of(row[0])
        if section != shown:
            out.append(f"P:{section[1]}")
            shown = section
        out.append("|".join(_write_bar(b, sheet, None, beams=True) for b in row) + ("|]" if row[-1] is bars[-1] else "|"))
        words = []
        for x in (x for b in row for x in b if x["p"]):
            if x["n"].i:
                words.append("*")
            else:
                # "~" là dấu cách sau chữ, để các tiếng ngắn không dính vào nhau
                words.append(re.sub(r"[-_*~\\|]", "", x["n"].w) + "~" if x["first"] and x["n"].w else "_")
        if any(w not in "*_" for w in words):
            while words and words[-1] == "*":
                words.pop()
            if words[0] == "_":
                words[0] = "*"
            out.append("w:" + " ".join(words))
    return "\n".join(out) + "\n"


def lyric_words(line: str) -> list[str]:
    """Các tiếng được hát của một câu, giữ chữ hoa và dấu câu dính liền để in dưới nốt."""
    line = re.sub(r"\([^)]*\)", " ", line)
    return [w for w in line.split() if syllables(w)]


def seconds(sheet: SongSheet) -> float:
    return sum(n.d for n in sheet.notes) / 4 * 60 / sheet.bpm
