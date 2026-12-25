"""
app/services/music/rhythm.py
────────────────────────────
Khung tiết tấu cho từng câu hát: tiếng nào vào phách nào, dài bao nhiêu, lấy đà, đảo phách, ngân, lấy hơi.

Code dựng khung từ thư viện mẫu theo dòng nhạc, AI chỉ điền cao độ. Nhờ vậy câu nào cũng đủ tiếng, ô nào cũng đủ phách.
Một câu = lấy đà (nằm cuối ô trước) + các ô thân + ô kết (tiếng cuối ngân rồi nghỉ lấy hơi). Đơn vị: móc kép.
"""
import random
import re
import unicodedata
from dataclasses import dataclass, field
from typing import Optional

# Dòng nhạc -> nhóm mẫu tiết tấu
FAMILY = {"ballad": "ballad", "tinh_ca_xua": "ballad", "bolero": "bolero", "folk": "bolero", "vpop": "pop",
          "acoustic": "pop", "lofi": "pop", "indie": "pop", "tet": "pop", "kids": "kids", "rock": "pop",
          "vinahouse": "dance", "edm": "dance", "rnb": "urban", "hiphop": "urban"}
# sync = tỷ lệ tiếng đảo phách nên có; fine = được dùng móc kép; pickup = số tiếng lấy đà ưa dùng
PROFILE = {"ballad": {"sync": 0.18, "fine": True, "pickup": (2, 1, 3)}, "bolero": {"sync": 0.12, "fine": True, "pickup": (2, 1)},
           "pop": {"sync": 0.25, "fine": True, "pickup": (2, 1, 3)}, "kids": {"sync": 0.08, "fine": False, "pickup": (1, 2)},
           "dance": {"sync": 0.32, "fine": False, "pickup": (2, 3, 1)}, "urban": {"sync": 0.32, "fine": True, "pickup": (3, 2, 1)}}

# Chữ cái sau mỗi mẫu là nhóm dòng nhạc dùng được: b ballad, t bolero và dân ca, p nhạc trẻ, k thiếu nhi, d nhạc nhảy, u R&B và rap
LETTER = {"ballad": "b", "bolero": "t", "pop": "p", "kids": "k", "dance": "d", "urban": "u"}
PICKUPS = """2 btpkdu | 4 btk | 2 2 btpkdu | 3 1 btp | 4 2 bt | 2 2 2 btpdu | 1 1 2 pu | 4 2 2 bt"""
# Ô thân. Tổng bằng một ô, hoặc dư 2 đến 4 móc kép nghĩa là tiếng cuối ngân nối qua vạch nhịp. "r2" = nghỉ rồi mới vào.
BARS_16 = """
6 10 bt | 12 4 btk | 8 8 btkd | r2 6 8 bpdu | 10 8 bp
6 6 4 btpdu | 8 4 4 btk | 4 4 8 btk | 6 2 8 btpk | r2 6 4 4 bpu | 6 4 8 bpdu | 6 6 6 pdu
3 3 2 8 bpdu | 6 2 4 4 btpk | 6 2 6 2 bt | 3 3 4 6 pdu | r2 2 4 4 4 bpdu | 4 2 4 6 btp | 6 2 4 6 btp | 3 3 6 6 bpdu | 4 4 4 4 k | 2 4 2 8 bpdku
3 3 2 4 4 bpdku | 4 2 2 4 4 btk | 2 2 4 2 6 btp | 2 4 2 4 4 pdu | 3 1 4 4 4 bt | 3 3 2 4 6 bpdu | 4 2 2 2 8 btp | r2 2 2 4 2 4 bpdu | 6 2 2 2 4 btk | 2 2 2 4 8 bpd
2 2 4 2 2 4 btpk | 3 3 2 2 2 4 pdu | 2 4 2 2 2 4 bpdku | 3 1 2 2 4 4 bt | 3 3 2 3 3 2 pdu | 4 2 2 2 2 6 btp | r2 2 2 2 2 2 4 bpdu | 2 2 2 2 2 6 btp | 4 4 2 2 2 2 k | 2 2 2 4 2 6 bpdu
2 2 2 2 2 2 4 btpkdu | 3 1 2 2 2 2 4 bt | 2 4 2 2 2 2 2 pdu | 3 3 2 2 2 2 2 pdu | 2 2 2 2 2 2 6 btpd | r2 2 2 2 2 2 2 2 bpdu | 2 2 2 4 2 2 4 bpdu
2 2 2 2 2 2 2 2 kpdu | 3 1 2 2 3 1 2 2 bt | 3 3 2 2 2 2 1 1 pu | 2 2 2 2 2 2 2 4 btpd | 3 1 2 2 2 2 2 4 bt | 3 3 2 2 1 1 2 4 pu
"""
BARS_12 = """
12 btpkdu | r4 8 btpdu
8 4 btpk | 4 8 btp | 6 6 btpdu | 8 6 bp
4 4 4 btk | 6 2 4 btpk | 4 2 6 btp | 2 4 6 bpdku | 4 4 6 bpdu
4 2 2 4 btpk | 2 2 4 4 btk | 6 2 2 2 btp | 3 1 4 4 bt | 2 4 2 4 bpdku | 4 2 4 4 bpdu
2 2 2 2 4 btpkdu | 4 2 2 2 2 btpk | 2 2 2 4 2 bpdu | 2 2 2 2 6 bpdu
2 2 2 2 2 2 btpkdu | 3 1 2 2 2 2 bt | 2 2 2 2 2 4 bpdu
"""
# Ô kết: các tiếng trước tiếng ngân cuối câu ("0" = cả ô chỉ một tiếng ngân)
ENDS = """
0 btpkdu
2 btpkdu | 3 pdu | 4 btk | 6 btp
2 2 btpkdu | 3 3 bpdu | 4 2 btk | 4 4 btk | 2 4 bpdu | 3 1 bt | 2 6 bp
2 2 2 btpkdu | 3 3 2 bpdu | 2 2 4 btpk | 4 2 2 btk | 3 1 2 bt | 3 3 4 pdu | 2 4 2 bpdu
2 2 2 2 btpkdu | 3 3 2 2 pdu | 3 1 2 2 bt | 2 4 2 2 pdu | 4 2 2 2 btk | 2 1 1 2 pu
2 2 2 2 2 btpkdu | 3 1 2 2 2 bt | 3 3 2 1 1 pu
"""
# Vị trí phách mạnh trong ô, và độ dài một phách
STRONG = {"2/4": {0}, "3/4": {0}, "4/4": {0, 8}, "6/8": {0, 6}}
BEAT = {"2/4": 4, "3/4": 4, "4/4": 4, "6/8": 6}
UNIT = {"2/4": 16, "3/4": 12, "4/4": 16, "6/8": 12}  # một ô mẫu (nhịp 2/4: hai ô thật)
SMALL_WORDS = set("mà thì là và của cho với như để cùng những các cái cứ".split())
BREATH, HOLD_MIN, HOLD_MAX = 2, 4, 12
MAX_WORDS = 30


@dataclass(frozen=True)
class Pattern:
    """Mẫu của một câu. `cells` là các ô thân, `rest` là chỗ nghỉ trước tiếng đầu khi không lấy đà."""
    pickup: tuple[int, ...]
    cells: tuple[tuple[int, ...], ...]
    end: tuple[int, ...]
    rest: int = 0

    @property
    def lengths(self) -> tuple[int, ...]:
        """Độ dài từng tiếng, trừ tiếng ngân cuối câu."""
        return self.pickup + tuple(d for c in self.cells for d in c) + self.end

    @property
    def head(self) -> tuple:
        """Phần đầu câu, nghe ra nét câu móc."""
        return self.pickup, self.rest, self.cells[:1]


@dataclass
class Line:
    r: int                    # dòng trong lời
    words: list[str]
    text: str                 # để nhận câu trùng lời
    hook: bool = False
    bars: int = 2             # số ô mẫu
    pattern: Optional[Pattern] = None
    slots: list["Slot"] = field(default_factory=list)


@dataclass
class Slot:
    """Chỗ của một tiếng: vào lúc nào (tính từ đầu bài), dài bao nhiêu."""
    r: int
    word: str
    at: int
    d: int
    strong: bool
    pickup: bool
    pitch: Optional[int] = None

    @property
    def heavy(self) -> bool:
        """Nốt ngân hoặc rơi phách mạnh: sai dấu ở đây là nghe ra ngay."""
        return self.strong or self.d >= 6


def _table(text: str, letter: str) -> dict[int, list[tuple[int, tuple[int, ...]]]]:
    """Số tiếng -> [(nghỉ trước, độ dài từng tiếng)]."""
    out: dict[int, list[tuple[int, tuple[int, ...]]]] = {}
    for item in re.split(r"[|\n]", text):
        parts = item.split()
        if len(parts) < 2 or letter not in parts[-1]:
            continue
        rest = int(parts[0][1:]) if parts[0][0] == "r" else 0
        sizes = tuple(int(x) for x in parts[bool(rest):-1] if x != "0")
        out.setdefault(len(sizes), []).append((rest, sizes))
    return out


def _stopped(word: str) -> bool:
    """Tiếng khép bằng p, t, c, ch: ngân dài nghe bị nghẹn."""
    plain = re.sub(r"[^a-z]", "", unicodedata.normalize("NFD", word.lower()))
    return plain.endswith(("p", "t", "c", "ch"))


def _onsets(p: Pattern, unit: int) -> list[int]:
    """Vị trí vào của từng tiếng so với đầu ô thân thứ nhất (tiếng lấy đà mang số âm)."""
    out, at = [], -sum(p.pickup)
    for d in p.pickup:
        out.append(at)
        at += d
    at = p.rest
    for d in tuple(x for c in p.cells for x in c) + p.end + (0,):
        out.append(at)
        at += d
    return out


def syncopated(at: int, d: int, beat: int) -> bool:
    """Vào lệch phách rồi ngân qua phách sau."""
    return at % beat != 0 and at % beat + d > beat


def candidates(n: int, bars: int, meter: str, family: str, fine: bool, rng: random.Random) -> list[Pattern]:
    """Mọi mẫu hợp với câu n tiếng dài `bars` ô."""
    unit, letter = UNIT[meter], LETTER[family]
    pickups = {0: [(0, ())], **_table(PICKUPS, letter)}
    body, ends = _table(BARS_16 if unit == 16 else BARS_12, letter), _table(ENDS, letter)
    out: set[Pattern] = set()

    def add(k: tuple[int, ...], cells: list[tuple[int, tuple[int, ...]]], end: tuple[int, ...]) -> None:
        over = 0
        for x, (rest, sizes) in enumerate(cells):
            over = rest + sum(sizes) - unit
            if (over and x < len(cells) - 1) or (rest and (x or k)):
                return
        if max(over, 0) + sum(end) + HOLD_MIN + BREATH > unit:
            return
        p = Pattern(k, tuple(c for _, c in cells), end, cells[0][0] if cells else 0)
        if fine or 1 not in p.lengths:
            out.add(p)

    for k, starts in pickups.items():
        for b, tails in ends.items():
            left = n - k - b - 1
            if left < 0 or (bars == 1 and left):
                continue
            for _, start in starts:
                for _, end in tails:
                    if bars == 1:
                        add(start, [], end)
                    elif bars == 2:
                        for cell in body.get(left, []):
                            add(start, [cell], end)
                    else:
                        for _ in range(6):  # câu dài nhiều ô: ghép ngẫu nhiên, chia tiếng cho đều
                            cells, rest = [], left
                            for x in range(bars - 1, 0, -1):
                                size = min(max(round(rest / x) + rng.choice((-1, 0, 0, 1)), 1 if unit == 12 else 2), rest) if x > 1 else rest
                                if not body.get(size):
                                    break
                                cells.append(rng.choice(body[size]))
                                rest -= size
                            if len(cells) == bars - 1:
                                add(start, cells, end)
    return sorted(out, key=lambda p: (p.pickup, p.rest, p.cells, p.end))


def _hold_room(p: Pattern, bars: int, unit: int) -> int:
    """Tiếng cuối ngân được tối đa bao lâu nếu câu sau không lấy đà."""
    return bars * unit - _onsets(p, unit)[-1] - BREATH


def _line_cost(p: Pattern, line: Line, meter: str, family: str) -> float:
    unit, beat, want = UNIT[meter], BEAT[meter], PROFILE[family]
    on = _onsets(p, unit)
    hold = min(_hold_room(p, line.bars, unit), HOLD_MAX)
    sizes = p.lengths + (hold,)
    sync = sum(syncopated(a, d, beat) for a, d in zip(on, sizes)) / len(sizes)
    cost = abs(sync - want["sync"]) * 8 + (2.0 if hold < 6 else 0)
    cost += 0.4 * want["pickup"].index(len(p.pickup)) if len(p.pickup) in want["pickup"] else 1.2
    run = longest = 1
    for a, b in zip(sizes, sizes[1:]):
        run = run + 1 if a == b else 1
        longest = max(longest, run)
    cost += max(0, longest - 4) * 0.8
    for k, word in enumerate(line.words[:-1]):
        if re.search(r"[,;:…]$", word) and sizes[k] < 4:
            cost += 2.0  # hết ý thì phải ngân một chút
        if sizes[k] >= 6 and _stopped(word):
            cost += 1.5
        if sizes[k] >= 4 and word.lower().strip(",.") in SMALL_WORDS:
            cost += 0.8
    if line.hook:
        cost += max(0, 10 - hold) * 0.5
    return cost


@dataclass(frozen=True)
class Facts:
    """Số đo của một mẫu, tính một lần để so hàng nghìn cách ghép."""
    lead: int
    room: int
    lengths: tuple[int, ...]
    sizes: frozenset
    longest: int
    sync: int
    head: tuple
    key: tuple


def _facts(p: Pattern, bars: int, meter: str) -> Facts:
    unit, beat, lengths = UNIT[meter], BEAT[meter], p.lengths
    return Facts(sum(p.pickup), _hold_room(p, bars, unit), lengths, frozenset(lengths), max(lengths, default=0),
                 sum(syncopated(a, d, beat) for a, d in zip(_onsets(p, unit), lengths)), p.head, (lengths, p.rest))


def _section_cost(picked: list[Facts], lines: list[Line], chorus: bool, like: list[tuple[int, Facts]], after: int) -> float:
    cost, sizes, sync = 0.0, set(), 0
    for k, p in enumerate(picked):
        hold = p.room - (picked[k + 1].lead if k + 1 < len(picked) else after)
        cost += 100 if hold < HOLD_MIN else 1.5 if hold < 6 else 0
        if k and not chorus:
            cost += 100 if p.key == picked[k - 1].key else 1.0 if p.head == picked[k - 1].head else 0
        sizes |= p.sizes
        sizes.add(min(hold, HOLD_MAX))
        sync += p.sync
        if k < len(like):  # phiên khúc 2 giữ nét của phiên khúc 1
            count, old = like[k]
            cost += 4.0 * (p.key != old.key) if count == len(lines[k].words) else 1.5 * (p.head != old.head)
    if sum(p.lead > 0 for p in picked) * 2 < len(picked):
        cost += 20
    cost += 20 * (len(sizes) < 3) + 20 * (not sync)
    hooks = [p for p, line in zip(picked, lines) if line.hook] if chorus else []
    if hooks:
        same = sum(p.head == hooks[0].head for p in picked)
        cost += 12.0 if same < 2 <= len(picked) else 2.0 if same == len(picked) > 3 else 0.0
        # tiếng ngân nhất điệp khúc phải nằm ở câu móc
        top = min(min(p.room, HOLD_MAX) for p in hooks)
        cost += 20 * any(p.longest > top for p, line in zip(picked, lines) if not line.hook)
    return cost


def choose(lines: list[Line], chorus: bool, like: list[Line], known: dict[str, Pattern], room: int, after: int,
           meter: str, family: str, bpm: int, rng: random.Random) -> None:
    """Chọn mẫu cho từng câu của một đoạn. known: câu trùng lời đã có mẫu; room: chỗ trống cho tiếng lấy đà của câu đầu;
    after: tiếng lấy đà của đoạn sau, nếu đoạn sau đã có mẫu."""
    fine = PROFILE[family]["fine"] and bpm <= 112
    pools: list[list[Pattern]] = []
    base: list[list[tuple[float, Facts]]] = []
    for k, line in enumerate(lines):
        if line.text in known:
            pool = [known[line.text]]
        else:
            pool = candidates(len(line.words), line.bars, meter, family, fine, rng)
            if not pool:
                line.bars *= 2
                pool = candidates(len(line.words), line.bars, meter, family, True, rng) or candidates(len(line.words), line.bars, meter, "pop", True, rng)
            pool = sorted(pool, key=lambda p: _line_cost(p, line, meter, family) + rng.random() * 1.5)
            pool = pool[:40] + [p for p in pool[40:] if _facts(p, line.bars, meter).sync][:8]
            if k < len(like) and like[k].pattern and len(like[k].words) == len(line.words) and like[k].bars == line.bars:
                pool = [like[k].pattern] + [p for p in pool if p != like[k].pattern]
            if k and chorus:  # cho câu sau có cơ hội nhắc lại phần đầu của câu trước
                heads = {p.head for q in pools for p in q}
                more = [p for p in candidates(len(line.words), line.bars, meter, family, fine, rng) if p.head in heads and p not in pool]
                pool = pool + sorted(more, key=lambda p: _line_cost(p, line, meter, family))[:40]
        if not k:
            pool = [p for p in pool if sum(p.pickup) <= room] or pool
        pools.append(pool)
        base.append([(_line_cost(p, line, meter, family) + rng.random() * 0.8, _facts(p, line.bars, meter)) for p in pool])
    old = [(len(x.words), _facts(x.pattern, x.bars, meter)) for x in like]

    def total(picked: list[int]) -> float:
        rows = [base[k][p] for k, p in enumerate(picked)]
        return sum(c for c, _ in rows) + _section_cost([f for _, f in rows], lines, chorus, old, after)

    best, score = None, 0.0
    for _ in range(4):
        picked = [rng.randrange(min(len(pool), 12)) for pool in pools]
        now = total(picked)
        for _ in range(3):
            before = now
            for k, pool in enumerate(pools):
                for p in range(len(pool)):
                    trial = picked[:k] + [p] + picked[k + 1:]
                    cost = total(trial)
                    if cost < now:
                        picked, now = trial, cost
            if now == before:
                break
        if best is None or now < score:
            best, score = picked, now
    for line, pool, p in zip(lines, pools, best):
        line.pattern = pool[p]
        known.setdefault(line.text, pool[p])


def line_bars(counts: list[int], meter: str, bpm: int) -> list[int]:
    """Mỗi câu dài mấy ô mẫu. Bài chậm có từng cặp câu ngắn thì mỗi câu một ô."""
    if UNIT[meter] == 12:
        few = 4 if meter == "3/4" else 8
        return [1 if n < 3 else 2 if n <= few else 4 if n <= few * 2 + 6 else 8 for n in counts]
    out = [1 if n < 3 else 2 if n <= 14 else 4 if n <= 24 else 8 for n in counts]
    k = 0
    while bpm <= 84 and k + 1 < len(counts):
        if max(counts[k], counts[k + 1]) <= 6:
            out[k] = out[k + 1] = 1
            k += 1
        k += 1
    return out


def lay_out(sections: list[dict], meter: str) -> int:
    """Đặt mọi câu lên trục thời gian. sections: [{"lines": [Line], "bars": số ô nhạc dạo, "chorus": bool}].
    Ghi "start", "end" cho từng đoạn, trả về độ dài cả bài."""
    unit = UNIT[meter]
    flat = [line for s in sections for line in s["lines"]]
    at = 0
    if sections[0]["lines"] and sections[0]["lines"][0].pattern.pickup:
        at = unit  # không có nhạc dạo: ô đầu dành cho tiếng lấy đà
    downs = []
    for s in sections:
        s["start"] = at
        for line in s["lines"]:
            downs.append(at)
            at += line.bars * unit
        at += s["bars"] * unit
        s["end"] = at
    real = {"2/4": 8, "3/4": 12, "4/4": 16, "6/8": 12}[meter]
    for k, line in enumerate(flat):
        p, on = line.pattern, _onsets(line.pattern, unit)
        limit = downs[k] + line.bars * unit
        after = sum(flat[k + 1].pattern.pickup) if k + 1 < len(flat) and downs[k + 1] == limit else 0
        hold = min(HOLD_MAX, limit - after - BREATH - downs[k] - on[-1])
        line.slots = [Slot(r=line.r, word=w, at=downs[k] + a, d=max(d, 1), strong=(downs[k] + a) % real in STRONG[meter], pickup=a < 0)
                      for w, a, d in zip(line.words, on, p.lengths + (hold,))]
    for s in sections:  # câu móc ngân dài nhất điệp khúc
        hooks = [line for line in s["lines"] if line.hook]
        if not s["chorus"] or not hooks:
            continue
        top = min(max(x.d for x in line.slots) for line in hooks)
        for line in s["lines"]:
            if line.slots[-1].d > top:
                line.slots[-1].d = top
    return at
