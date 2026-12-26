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
from itertools import combinations
from typing import Optional

from app.schemas.music import SheetNote, SongSheet
from app.services.music.lyrics_linter import syllables
from app.services.music.rhythm import Slot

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
    m = re.fullmatch(r"([A-Ga-g][#b]?)\s*(.*)", text)
    kind = m[2] if m and m[2] in ("m", "M") else m[2].lower() if m else ""  # chỉ chữ "m" đứng một mình mới phân biệt hoa thường
    if not m or kind not in ("m", "min", "minor", "thứ", "M", "maj", "major", "trưởng", ""):
        raise SheetError(f"Không hiểu giọng {text!r}")
    root = m[1][0].upper() + m[1][1:]
    key = root + ("m" if kind in ("m", "min", "minor", "thứ") else "")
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


def _fix_bar(bar: list[SheetNote], size: int, first: bool, begun: bool = False, goes_on: bool = False) -> None:
    """Cho ô nhịp đủ phách. Ô đầu đoạn thiếu là nhịp lấy đà: thêm dấu nghỉ đằng trước. Ô có câu sau lấy đà thì
    bù vào chỗ nghỉ giữa hai câu, để tiếng lấy đà vẫn nằm sát vạch nhịp.
    begun: câu trong ô đã hát từ ô trước; goes_on: câu còn hát tiếp ở ô sau, không được chèn nghỉ vào giữa câu."""
    total = sum(n.d for n in bar)
    if total < size:
        if goes_on and not first and bar[0].r == bar[-1].r:
            sung = [n for n in bar if n.p]
            if not begun:  # câu vừa bắt đầu trong ô này: nghỉ trước tiếng đầu
                bar.insert(0, SheetNote(d=size - total, r=bar[0].r))
            elif sung:
                sung[-1].d += size - total
            else:
                bar[-1].d += size - total
            return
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
                r = bar[-1].r
                _fix_bar(bar, size, first=k == 0, begun=any(n.p and n.r == r for b in bars[:k] for n in b),
                         goes_on=any(n.p and n.r == r for b in bars[k + 1:k + 2] for n in b))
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


def fit_range(sheet: SongSheet, keep_key: bool) -> SongSheet:
    """Đưa giọng hát vào tầm người hát được. Được đổi giọng của bài thì dời cả bài vài nửa cung, nét nhạc giữ nguyên;
    phải giữ giọng thì chỉ dời theo quãng tám. Không bao giờ dời riêng từng nốt: làm vậy giai điệu gãy khúc."""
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
    return sheet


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


def scale_notes(key: str) -> set[int]:
    sign = signature(key)
    return {(s + sign.get(n, 0)) % 12 for n, s in STEP.items()}


def bend_tones(line: list[Slot], key: str, low: int, high: int, limit: int) -> list[tuple[Slot, int]]:
    """Dời nốt cho thuận dấu, chỉ ở chỗ lệch rõ: nốt đi ngược hẳn chiều dấu, mà một trong hai tiếng là nốt ngân hoặc rơi
    phách mạnh. Mỗi chỗ dời đúng một nốt, ít nửa cung nhất, trong giọng và trong tầm của đoạn. Trả về [(tiếng, cao độ cũ)]."""
    level, scale, bent = [tone_level(x.word) for x in line], scale_notes(key), []

    def wrong(k: int, value: dict[int, int]) -> int:
        """Độ ngược dấu của cặp (k-1, k)."""
        if not 0 < k < len(line):
            return 0
        a, b = (value.get(x, line[x].pitch) for x in (k - 1, k))
        return _clash(level[k - 1], level[k], b - a)

    for k in range(1, len(line)):
        if len(bent) >= limit:
            break
        if wrong(k, {}) < 2 or not (line[k].heavy or line[k - 1].heavy):
            continue
        ways = []
        for at in (k, k - 1):
            now = line[at].pitch
            before = wrong(at, {}) + wrong(at + 1, {})
            for value in range(max(low, now - 5), min(high, now + 5) + 1):
                if value % 12 in scale and value != now and wrong(k, {at: value}) < 2:
                    after = wrong(at, {at: value}) + wrong(at + 1, {at: value})
                    if after < before:
                        ways.append((after * 2 + abs(value - now) + (1 if line[at].d >= 6 else 0), at, value))
        if ways:
            _, at, value = min(ways)
            bent.append((line[at], line[at].pitch))
            line[at].pitch = value
    return bent


def _chord_tones(chord: Optional[str]) -> set[int]:
    m = CHORD.fullmatch(chord or "")
    if not m:
        return set()
    root = midi(m[1] + "4") % 12
    kind = m[2]
    third = (5 if "sus4" in kind else 2 if "sus2" in kind else
             3 if kind.startswith("m") and not kind.startswith("maj") or kind.startswith("dim") else 4)
    fifth = 6 if "dim" in kind or "b5" in kind else 8 if kind == "aug" else 7
    tones = {root, (root + third) % 12, (root + fifth) % 12}
    if "9" in kind:
        tones.add((root + 2) % 12)
    if kind.endswith("6"):
        tones.add((root + 9) % 12)
    if "7" in kind or kind in ("9", "m9", "maj9"):
        tones.add((root + (11 if "maj" in kind else 10)) % 12)
    return tones


# ── Câu móc ─────────────────────────────────────────────────────────────────
def _is_chorus(name: str) -> bool:
    return name.strip().lower().startswith(("chorus", "điệp khúc"))


def _plain(text: str) -> str:
    return " ".join(syllables(text))


def hook_rows(lyrics: str, title: str = "", wish: str = "") -> list[int]:
    """Các dòng lời là câu móc, tìm từ LỜI: câu trong điệp khúc chứa tên bài, và câu chốt người dùng nêu trong ý tưởng.
    Không có thì lấy câu được nhắc lại trong điệp khúc, sau cùng là câu cuối điệp khúc."""
    choruses: dict[int, list[tuple[int, str]]] = {}
    text = lyrics.split("\n")
    for r, (part, name) in _names(lyrics).items():
        plain = _plain(text[r]) if not TAG.fullmatch(text[r].strip()) else ""
        if plain and _is_chorus(name):
            choruses.setdefault(part, []).append((r, plain))
    name, wanted, out = _plain(title), f" {_plain(wish)} ", []
    for lines in choruses.values():
        found = [r for r, x in lines if (len(name.split()) > 1 and f" {name} " in f" {x} ")
                 or (len(x.split()) > 2 and f" {x} " in wanted)]
        if not found:
            said = [x for _, x in lines]
            found = [r for r, x in lines if said.count(x) > 1] or [lines[-1][0]]
        out += found
    return out


def may_change(count: int) -> int:
    """Nét móc `count` tiếng khi nhắc lại được đổi mấy nốt vì dấu."""
    return 1 if count < 6 else 2


def echoes(a: list[int], b: list[int]) -> bool:
    """b có nhắc lại nét của a không: cùng đường lên xuống, kể cả khi hát cao hay thấp hơn vài bậc, và cho phép vài nốt khác."""
    if len(a) != len(b):
        return False
    for drop in range(may_change(len(a)) + 1):
        for gone in combinations(range(len(a)), drop):
            kept = [k for k in range(len(a)) if k not in gone]
            shift = [b[k] - a[k] for k in kept]
            turns = [((a[y] > a[x]) - (a[y] < a[x]), (b[y] > b[x]) - (b[y] < b[x])) for x, y in zip(kept, kept[1:])]
            if max(shift) - min(shift) <= 2 and all(x == y for x, y in turns) and any(x for x, _ in turns):
                return True
    return False


def _same_shape(a: list[list[SheetNote]], b: list[list[SheetNote]]) -> bool:
    """Cùng tiết tấu (tiếng cuối dài ngắn tùy ý) và cùng nét."""
    if any(sum(n.d for n in x) != sum(n.d for n in y) for x, y in zip(a[:-1], b[:-1])):
        return False
    return echoes([midi(w[0].p) for w in a], [midi(w[0].p) for w in b])


def echo_line(rows: list[list[str]], hooks: list[int]) -> Optional[tuple[int, int, int]]:
    """Chọn sẵn câu nhắc lại nét câu móc: câu có thanh điệu đầu câu gần giống câu móc nhất.
    Trả về (câu móc, câu nhắc lại, số tiếng của nét), không có câu nào hợp thì None."""
    best = None
    for h in hooks:
        for o in range(len(rows)):
            if o == h:
                continue
            a, b = ([tone_level(w) for w in rows[k]] for k in (h, o))
            for count in range(4, min(len(a), len(b), 9)):
                against = sum((a[k] - a[k - 1]) * (b[k] - b[k - 1]) < 0 for k in range(1, count))
                if against > may_change(count):
                    continue
                unlike = sum(abs(x - y) for x, y in zip(a[:count], b[:count]))
                score = (against * 2 + unlike * 0.3 - count * 0.5, h, o, count)
                if best is None or score < best:
                    best = score
    return best and best[1:]


def hook(sheet: SongSheet) -> list[list[list[SheetNote]]]:
    """Các lần nét nhạc của câu móc vang lên trong một điệp khúc. Câu móc lấy từ sheet.hook (tìm theo lời), nét là
    đoạn dài 1 đến 2 ô của chính câu đó được nhắc nhiều nhất. Lần đầu tiên trong danh sách nằm ở câu móc."""
    names, size = _sections(sheet), BAR[sheet.meter] * (2 if sheet.meter == "2/4" else 1)
    lines = {line[0][0].r: line for line in _groups(sheet)}
    mains = [r for r in sheet.hook if r in lines]
    if not mains:
        return []
    mains = [r for r in mains if names[r] == names[mains[0]]]
    near = [line for r, line in lines.items() if names[r] == names[mains[0]]]
    best: list[list[list[SheetNote]]] = []
    for main, a in ((r, k) for r in mains for k in range(len(lines[r]))):
        for b in range(a + 4, len(lines[main]) + 1):
            shape = lines[main][a:b]
            if not size <= sum(n.d for w in shape for n in w) <= size * 2 or len({w[0].p for w in shape}) < 2:
                continue
            found = [shape]
            for line in near:
                k = 0
                while k + len(shape) <= len(line):
                    part = line[k:k + len(shape)]
                    if _same_shape(shape, part) and not any(w is x for w in part for f in found for x in f):
                        found.append(part)
                        k += len(shape)
                    else:
                        k += 1
            if (len(found), len(shape)) > (len(best), len(best[0]) if best else 0):
                best = found
    return best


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
            word = line[at][0].w.strip(" ,.!?;:…\"-")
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
            if not left.get(n.r):
                raise SheetError("Bản nhạc này không khớp số tiếng của lời. Hãy soạn lại.")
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


def _model_bar(bar: list[dict], sheet: SongSheet, inst: bool) -> list[dict]:
    """Ô nhạc theo thói quen của YuE2: dấu lặng liền nhau gộp làm một (chỉ tách ở chỗ đổi hợp âm),
    hợp âm add9 viết thành hợp âm gốc vì YuE2 không dùng kiểu đó."""
    out: list[dict] = []
    for x in bar:
        silent = x["p"] is None or x["n"].i != inst
        chord = re.sub(r"add9$", "", x["chord"]) if x["chord"] and not inst else None
        if silent and out and out[-1]["p"] is None and not chord:
            out[-1]["d"] += x["d"]
        else:
            out.append({**x, "p": None if silent else x["p"], "chord": chord})
    return [{**x, "d": d, "chord": x["chord"] if not k else None}
            for x in out for k, d in enumerate(_pieces(x["d"]) if x["p"] is None else [x["d"]])]


def _model_bars(bars: list[list[dict]], sheet: SongSheet, inst: bool) -> str:
    """Các ô của một bè; những ô trống liền nhau không có hợp âm viết gọn thành Z2, Z3..."""
    out, empty = "", 0
    for bar in [_model_bar(b, sheet, inst) for b in bars] + [None]:
        if bar is not None and not any(x["p"] or x["chord"] for x in bar):
            empty += 1
            continue
        if empty:
            out += f"Z{empty if empty > 1 else ''}|"
            empty = 0
        if bar is not None:
            out += _write_bar(bar, sheet, inst) + "|"
    return out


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
            out.append(_model_bars(bars, sheet, inst))
    return "\n".join(out) + "\n"


def _sections(sheet: SongSheet) -> dict[int, tuple[int, str]]:
    return _names(sheet.lyrics)


def _names(lyrics: str) -> dict[int, tuple[int, str]]:
    """Số dòng trong lời -> (thứ tự đoạn, tên đoạn)."""
    out, now = {}, (0, "Verse")
    for r, text in enumerate(lyrics.split("\n")):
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
                # "Noel" gồm hai tiếng "No-" và "el": gạch nối ở lại để người đọc biết là một chữ
                words.append(re.sub(r"[-_*~\\|]", "", x["n"].w) + ("-" if x["n"].w.endswith("-") else "~")
                             if x["first"] and x["n"].w else "_")
        if any(w not in "*_" for w in words):
            while words and words[-1] == "*":
                words.pop()
            if words[0] == "_":
                words[0] = "*"
            out.append("w:" + " ".join(words))
    return "\n".join(out) + "\n"


# Phụ âm đầu, vần và phụ âm cuối của một tiếng Việt (đã bỏ dấu)
ONE_SYLLABLE = re.compile(
    r"(?:ngh|ng|nh|gh|gi|kh|ph|th|tr|ch|qu|[bcdghklmnpqrstvx])?"
    r"(?:uye|uya|uyu|uay|uoi|uou|ieu|yeu|oai|oao|oay|oeo|ai|ao|au|ay|eo|eu|ia|ie|iu|oa|oe|oi|oo|ua|ue|ui|uo|uu|uy|ye|[aeiouy])"
    r"(?:ch|nh|ng|[cmnpt])?")
# Chữ nước ngoài hay gặp mà đếm theo cụm nguyên âm sẽ sai
FOREIGN = {"noel": "no-el", "radio": "ra-di-o", "video": "vi-de-o", "audio": "au-di-o", "cafe": "ca-fe", "piano": "pi-a-no",
           "stereo": "ste-re-o", "studio": "stu-di-o", "romeo": "ro-me-o", "karaoke": "ka-ra-o-ke", "violon": "vi-o-lon",
           "guitar": "gui-tar", "something": "some-thing", "sometimes": "some-times", "forever": "for-e-ver", "every": "ev-ery",
           "facebook": "face-book", "being": "be-ing", "diamond": "dia-mond", "idea": "i-de-a", "acacia": "a-ca-cia"}


def _split_word(word: str) -> list[str]:
    """Một chữ viết liền thành các tiếng để hát. Tiếng Việt luôn là một tiếng; "Noel" là hai, "cacao" là hai."""
    word = unicodedata.normalize("NFC", word)
    core = re.search(r"[^\W_]+", word)
    base = "".join(unicodedata.normalize("NFD", ch)[0] for ch in core[0].lower().replace("đ", "d"))
    if ONE_SYLLABLE.fullmatch(base) or not base.isalpha() or not base.isascii():
        return [word]
    cuts, at = [], 0
    if base in FOREIGN:
        for part in FOREIGN[base].split("-")[:-1]:
            at += len(part)
            cuts.append(at)
    else:
        groups = [m.span() for m in re.finditer(r"[aeiou]+|(?<=[^aeiouy])y(?![aeiouy])", base)]
        if len(groups) > 1 and base.endswith("e") and groups[-1][0] == len(base) - 1 and base[-2] not in "aeiouyl":
            groups.pop()  # chữ e câm cuối từ tiếng Anh
        for (_, end), (start, _) in zip(groups, groups[1:]):
            cuts.append(end if start - end < 2 else start - 1)
    bounds = [0, *(core.start() + c for c in cuts), len(word)]
    parts = [word[a:b] for a, b in zip(bounds, bounds[1:])]
    return [p + "-" for p in parts[:-1]] + parts[-1:]


def lyric_words(line: str) -> list[str]:
    """Các tiếng được hát của một câu, giữ chữ hoa và dấu câu dính liền để in dưới nốt."""
    line = re.sub(r"\([^)]*\)", " ", line)
    pieces = [p for w in line.split() for p in re.split(r"(?<=\w)-(?=\w)", w)]
    return [x for w in pieces if syllables(w) for x in _split_word(w)]


def seconds(sheet: SongSheet) -> float:
    return sum(n.d for n in sheet.notes) / 4 * 60 / sheet.bpm
