"""
app/services/music/rhythm.py
────────────────────────────
Khung tiết tấu cho từng câu hát: tiếng nào vào phách nào, dài bao nhiêu, lấy đà, đảo phách, ngân, lấy hơi.

Code dựng khung từ thư viện mẫu theo dòng nhạc, AI chỉ điền cao độ. Nhờ vậy câu nào cũng đủ tiếng, ô nào cũng đủ phách.
Một câu = lấy đà (nằm cuối ô trước) + các ô thân + ô kết (tiếng cuối ngân rồi nghỉ lấy hơi). Đơn vị: móc kép.

Để bài không đều đều, shape_song định hình cả bài trước khi chọn mẫu: câu nào lấy đà, vào đúng phách một hay vào trễ;
câu nào kéo dài hơn khuôn; hai câu nào hát liền hơi; phiên khúc và điệp khúc thưa dày khác nhau;
câu phiên khúc nào dừng gọn, câu nào được ngân. Hơi hát nào dài quá ONE_BREATH thì chừa chỗ lấy hơi ở chỗ ngắt ý.
"""
import functools
import itertools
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
16 btpkdu
6 10 btpdu | 12 4 btk | 8 8 btpkdu | 4 12 btpdu | r2 6 8 bpdu | 10 8 bp
6 6 4 btpdu | 8 4 4 btk | 4 4 8 btk | 6 2 8 btpk | r2 6 4 4 bpu | 6 4 8 bpdu | 6 6 6 pdu
3 3 2 8 bpdu | 6 2 4 4 btpk | 6 2 6 2 bt | 3 3 4 6 pdu | r2 2 4 4 4 bpdu | 4 2 4 6 btp | 6 2 4 6 btp | 3 3 6 6 bpdu | 4 4 4 4 k | 2 4 2 8 bpdku
3 3 2 4 4 bpdku | 4 2 2 4 4 btk | 2 2 4 2 6 btp | 2 4 2 4 4 pdu | 3 1 4 4 4 bt | 3 3 2 4 6 bpdu | 4 2 2 2 8 btp | r2 2 2 4 2 4 bpdu | 6 2 2 2 4 btk | 2 2 2 4 8 bpd
2 2 4 2 2 4 btpk | 3 3 2 2 2 4 pdu | 2 4 2 2 2 4 bpdku | 3 1 2 2 4 4 bt | 3 3 2 3 3 2 pdu | 4 2 2 2 2 6 btp | r2 2 2 2 2 2 4 bpdu | 2 2 2 2 2 6 btp | 4 4 2 2 2 2 k | 2 2 2 4 2 6 bpdu
2 2 2 2 2 2 4 btpkdu | 3 1 2 2 2 2 4 bt | 2 4 2 2 2 2 2 pdu | 3 3 2 2 2 2 2 pdu | 2 2 2 2 2 2 6 btpd | r2 2 2 2 2 2 2 2 bpdu | 2 2 2 4 2 2 4 bpdu
r4 4 8 btpkdu | r4 2 6 btpdu | r4 8 4 btk | r4 4 4 4 btpkdu | r4 2 2 8 btpdu | r4 6 2 4 btp | r2 2 2 4 8 btpdu | r4 2 2 4 4 btpkdu | r4 4 2 2 4 btpk
r2 2 4 2 2 4 bpdu | r4 2 2 2 2 4 btpkdu | r4 3 1 2 2 4 bt | r4 2 4 2 2 2 bpdu | r4 2 2 2 2 2 2 btpkdu | r4 2 2 2 2 2 4 btpdu | r4 2 2 2 2 1 1 2 pu
2 2 2 2 2 2 2 2 kpdu | 3 1 2 2 3 1 2 2 bt | 3 3 2 2 2 2 1 1 pu | 2 2 2 2 2 2 2 4 btpd | 3 1 2 2 2 2 2 4 bt | 3 3 2 2 1 1 2 4 pu
"""
BARS_12 = """
12 btpkdu | r4 8 btpdu | r2 10 btp | r4 4 4 btpk | r2 4 6 btpdu | r2 2 8 bpdu | r4 2 2 4 btpkdu | r2 4 2 4 bpdu | r4 2 2 2 2 btpkdu | r2 2 2 2 4 btpdu | r2 2 2 2 2 2 btpkdu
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
PICKUP_SHARE = (0.40, 0.65)  # tỷ lệ số câu có lấy đà trong cả bài
DENSITY_GAP = 0.15           # phiên khúc và điệp khúc phải thưa dày hơn nhau ít nhất chừng này
ONE_BREATH = 6.0             # giây: hát liền lâu hơn thì phải có chỗ lấy hơi
LONG_LINE = 10.5             # giây: câu đã dài chừng này thì không kéo dài thêm
VERSE_HOLD = 8               # phiên khúc: câu được ngân thì ngân chừng này, các câu khác dừng gọn trong CRISP
CRISP = (4, 6)
# Tiếng thường mở đầu một ý mới: lấy hơi ngay trước nó thì không cắt đôi từ ghép
OPENERS = set("mà và để như khi nhưng vì nếu cho trong trên bên dưới giữa từ với cùng của là cứ những các chẳng không chưa đừng "
              "chỉ giờ hôm còn làm riêng anh em ta tôi mình".split())
# Các cặp tiếng đi liền dù tiếng sau nằm trong OPENERS
BOUND = set("""người ta|chúng ta|đôi ta|chúng tôi|chúng mình|chính mình|một mình|đôi mình|anh em|chị em|trẻ em|đàn em|cạnh bên|kề bên|hai bên
hình như|dường như|gần như|giống như|cuối cùng|vô cùng|tận cùng|dành cho|làm cho|sớm hôm|chiều hôm|bây giờ|bao giờ|việc làm|hay là|gọi là|vẫn còn
hư không|hay không|có không|tuy nhưng|kể từ|nhưng mà|thế mà|vậy mà|nên là|ở trong|ở trên|ở bên|ở dưới|ở giữa|đến khi|đôi khi|mỗi khi""".replace("\n", "|").split("|"))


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
    def entry(self) -> str:
        """Câu vào kiểu nào: lấy đà, đúng phách một, hay trễ sau phách một."""
        return "pickup" if self.pickup else "late" if self.rest else "down"

    def opening(self, count: int) -> tuple:
        """Tiết tấu của `count` tiếng đầu câu, để so nét câu móc."""
        return len(self.pickup), self.rest, self.lengths[:count]


@dataclass
class Line:
    r: int                    # dòng trong lời
    words: list[str]
    text: str                 # để nhận câu trùng lời
    hook: bool = False
    bars: int = 2             # số ô mẫu
    pattern: Optional[Pattern] = None
    slots: list["Slot"] = field(default_factory=list)
    entry: str = ""           # kiểu vào câu đã định: pickup, down, late
    join: bool = False        # hát liền hơi sang câu sau
    tail: int = 0             # tiếng cuối chỉ được dài tối đa chừng này; 0 là ngân tự do
    limit: int = 0            # hát liền dài hơn chừng này thì trong câu phải có chỗ lấy hơi; 0 là không xét
    motif: int = 0            # số tiếng đầu câu mang nét câu móc (câu móc và câu nhắc lại nó)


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


@functools.lru_cache(maxsize=None)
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


@functools.lru_cache(maxsize=4096)
def _stopped(word: str) -> bool:
    """Tiếng khép bằng p, t, c, ch: ngân dài nghe bị nghẹn."""
    plain = re.sub(r"[^a-z]", "", unicodedata.normalize("NFD", word.lower()))
    return plain.endswith(("p", "t", "c", "ch"))


@functools.lru_cache(maxsize=20000)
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


def candidates(n: int, bars: int, meter: str, family: str, fine: bool, join: bool = False) -> list[Pattern]:
    """Mọi mẫu hợp với câu n tiếng dài `bars` ô. join: câu hát liền sang câu sau, tiếng cuối không cần ngân."""
    return list(_all_patterns(n, bars, meter, family, fine, join))


@functools.lru_cache(maxsize=2000)
def _all_patterns(n: int, bars: int, meter: str, family: str, fine: bool, join: bool) -> tuple[Pattern, ...]:
    rng = random.Random(n * 100 + bars)  # câu dài nhiều ô ghép ngẫu nhiên, nhưng lần nào hỏi cũng ra cùng một bộ mẫu
    unit, letter = UNIT[meter], LETTER[family]
    pickups = {0: [(0, ())], **_table(PICKUPS, letter)}
    body, ends = _table(BARS_16 if unit == 16 else BARS_12, letter), _table(ENDS, letter)
    solid = {size: [c for c in cells if not c[0] and sum(c[1]) == unit] for size, cells in body.items()}  # ô nằm giữa câu
    out: set[Pattern] = set()

    def add(k: tuple[int, ...], cells: list[tuple[int, tuple[int, ...]]], end: tuple[int, ...]) -> None:
        over = 0
        for x, (rest, sizes) in enumerate(cells):
            over = rest + sum(sizes) - unit
            if (over and x < len(cells) - 1) or (rest and (x or k)):
                return
        if max(over, 0) + sum(end) + (BREATH if join else HOLD_MIN + BREATH) > unit:
            return
        p = Pattern(k, tuple(c for _, c in cells), end, cells[0][0] if cells else 0)
        if fine or 1 not in p.lengths:
            out.add(p)
            if not end and cells and not over and cells[-1][1][-1] >= 4 and PROFILE[family]["sync"] >= 0.18:
                early = cells[-1][1][:-1] + (cells[-1][1][-1] - 2,)  # tiếng cuối vào sớm nửa phách rồi ngân qua vạch nhịp
                out.add(Pattern(k, (*p.cells[:-1], early), end, p.rest))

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
                        for _ in range(8):  # câu dài nhiều ô: ghép ngẫu nhiên, chia tiếng cho đều
                            cells, rest = [], left
                            for x in range(bars - 1, 0, -1):
                                size = min(max(round(rest / x) + rng.choice((-1, 0, 0, 1)), 1), rest) if x > 1 else rest
                                choice = body.get(size) if x == bars - 1 and not k else solid.get(size)
                                if not choice:
                                    break
                                cells.append(rng.choice(choice))
                                rest -= size
                            if len(cells) == bars - 1:
                                add(start, cells, end)
    return tuple(sorted(out, key=lambda p: (p.pickup, p.rest, p.cells, p.end)))


def _hold_room(p: Pattern, bars: int, unit: int) -> int:
    """Tiếng cuối ngân được tối đa bao lâu nếu câu sau không lấy đà."""
    return bars * unit - _onsets(p, unit)[-1] - BREATH


def _new_thought(words: list[str], k: int) -> bool:
    """Giữa tiếng k và tiếng k + 1 có phải chỗ ngắt ý không."""
    a, b = (re.sub(r"[^\w]", "", x.lower()) for x in words[k:k + 2])
    if re.search(r"[,;:.!?…]$", words[k]):
        return True
    return b in OPENERS and a not in OPENERS and f"{a} {b}" not in BOUND


def breath_spot(words: list[str], on: list[int], sizes: tuple[int, ...], limit: int,
                keep: frozenset = frozenset()) -> Optional[tuple[int, bool]]:
    """Chỗ lấy hơi giữa một hơi hát dài: (lấy hơi sau tiếng nào, có đúng chỗ ngắt ý không). Tiếng đó phải đủ dài để bớt đi mà vẫn rõ.
    keep: các tiếng thuộc nét câu móc, nên tránh."""
    first, last = on[0], on[-1] + sizes[-1]
    found = []
    for k in range(1, len(words) - 2):
        if sizes[k] < 4 or on[k] + sizes[k] != on[k + 1]:
            continue
        left, right, good = on[k + 1] - BREATH - first, last - on[k + 1], _new_thought(words, k)
        found.append(((max(left, right) > limit) * 6 + (not good) * 4 + (k in keep) * 3 + abs(left - right) / 8, k, good))
    return min(found)[1:] if found else None


def _line_cost(p: Pattern, line: Line, meter: str, family: str) -> float:
    unit, beat, want = UNIT[meter], BEAT[meter], PROFILE[family]
    on = _onsets(p, unit)
    room = _hold_room(p, line.bars, unit)
    hold = min(room, line.tail or HOLD_MAX)
    sizes = p.lengths + (hold,)
    sync = sum(syncopated(a, d, beat) for a, d in zip(on, sizes)) / len(sizes)
    on = on[:len(sizes)]
    cost = abs(sync - want["sync"]) * 8 + (2.0 if hold < 6 and not line.tail else 0)
    if line.tail:  # phiên khúc: đừng dồn nốt ngân vào giữa câu, đừng để trống quá lâu sau tiếng cuối
        cost += 2.0 * sum(d >= 8 for d in p.lengths) + 0.15 * max(0, room - line.tail - 8)
    if line.limit and on[-1] + hold - on[0] > line.limit:
        spot = breath_spot(line.words, on, sizes, line.limit, frozenset(range(line.motif - 1)))
        cost += 0 if spot and spot[1] else 10.0 if spot else 14.0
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
    if line.bars > 2:  # câu nhiều ô: rải đều, đừng để một tiếng giữa câu ngân cả ô hay để trống ở cuối
        cost += abs(_hold_room(p, line.bars, unit) - 10) * 0.15 + sum(max(0, d - 8) for d in p.lengths) * 0.5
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
    end: int    # tiếng cuối rơi vào đâu trong ô
    key: tuple


@functools.lru_cache(maxsize=20000)
def _facts(p: Pattern, bars: int, meter: str) -> Facts:
    unit, beat, lengths = UNIT[meter], BEAT[meter], p.lengths
    return Facts(sum(p.pickup), _hold_room(p, bars, unit), lengths, frozenset(lengths), max(lengths, default=0),
                 sum(syncopated(a, d, beat) for a, d in zip(_onsets(p, unit), lengths)), _onsets(p, unit)[-1] % unit, (lengths, p.rest))


def _section_cost(picked: list[Facts], lines: list[Line], chorus: bool, like: list[tuple[int, Facts]], after: int) -> float:
    cost, sizes, sync = 0.0, set(), 0
    for k, p in enumerate(picked):
        hold = p.room - (picked[k + 1].lead if k + 1 < len(picked) else after)
        if lines[k].join:
            hold += BREATH
            cost += 100 if hold < 2 else abs(hold - 4) * 0.6
        else:
            cost += 100 if hold < HOLD_MIN else 1.5 if hold < 6 and not lines[k].tail else 0
        if k and not chorus:
            cost += 100 if p.key == picked[k - 1].key else 1.0 if p.lengths[:4] == picked[k - 1].lengths[:4] else 0
        sizes |= p.sizes
        sizes.add(min(hold, lines[k].tail or HOLD_MAX))
        sync += p.sync
        if k < len(like):  # phiên khúc 2 giữ nét của phiên khúc 1
            count, old = like[k]
            cost += 4.0 * (p.key != old.key) if count == len(lines[k].words) else 1.5 * (p.lengths[:4] != old.lengths[:4])
    ends = [p.end for p in picked]
    if len(ends) > 1:  # mỗi đoạn có ít nhất hai chỗ kết câu, và không dồn hết vào đầu ô
        cost += 20 * (len(set(ends)) < 2) + 3.0 * max(0, max(ends.count(x) for x in ends) - (len(ends) + 1) // 2)
    cost += 20 * (len(sizes) < 3) + 20 * (not sync)
    hooks = [p for p, line in zip(picked, lines) if line.hook] if chorus else []
    if hooks:
        # tiếng ngân nhất điệp khúc phải nằm ở câu móc
        top = min(min(p.room, HOLD_MAX) for p in hooks)
        cost += 20 * any(p.longest > top for p, line in zip(picked, lines) if not line.hook)
    return cost


def _echo_pairs(a: tuple[list[Pattern], Line], b: tuple[list[Pattern], Line], close: bool, meter: str, family: str,
                rng: random.Random) -> list[tuple[Pattern, Pattern]]:
    """Các cặp mẫu cho câu móc và câu nhắc lại nó: phần đầu cùng tiết tấu, dài một đến hai ô. Cặp hợp nhất đứng trước.
    close: hai câu đứng liền nhau."""
    count, unit = a[1].motif, UNIT[meter]
    groups: list[dict[tuple, list[tuple[float, Pattern]]]] = []
    for pool, line in (a, b):
        box: dict[tuple, list[tuple[float, Pattern]]] = {}
        for p in pool:
            box.setdefault(p.opening(count), []).append((_line_cost(p, line, meter, family) + rng.random(), p))
        groups.append({k: sorted(v, key=lambda x: x[0])[:3] for k, v in box.items()})
    out = []
    for key in groups[0].keys() & groups[1].keys():
        short = 0 if unit <= sum(key[2]) <= unit * 2 else 4.0
        for (x, p), (y, q) in itertools.product(groups[0][key], groups[1][key]):
            tight = 50.0 * (close and _hold_room(p, a[1].bars, unit) - sum(q.pickup) < HOLD_MIN)
            out.append((x + y + short + tight, p, q))
    return [(p, q) for _, p, q in sorted(out, key=lambda x: (x[0], x[1].lengths, x[2].lengths))]


def choose(lines: list[Line], chorus: bool, like: list[Line], known: dict[str, Pattern], room: int, after: int,
           meter: str, family: str, bpm: int, rng: random.Random) -> None:
    """Chọn mẫu cho từng câu của một đoạn. known: câu trùng lời đã có mẫu; room: chỗ trống cho tiếng lấy đà của câu đầu;
    after: tiếng lấy đà của đoạn sau, nếu đoạn sau đã có mẫu."""
    fine = PROFILE[family]["fine"] and bpm <= 112
    wide: list[list[Pattern]] = []
    full: list[list[Pattern]] = []  # mọi kiểu vào, dùng khi kiểu đã định không chừa nổi chỗ cho câu sau
    for k, line in enumerate(lines):
        full.append([])
        if line.text in known:
            wide.append([known[line.text]])
            line.entry = known[line.text].entry
            continue
        pool = candidates(len(line.words), line.bars, meter, family, fine, line.join)
        if line.tail and line.bars == 3:  # phiên khúc: câu ít tiếng thì hát gọn hai ô rồi nghỉ, khỏi lấp bằng nốt ngân
            pool += candidates(len(line.words), 2, meter, family, fine)
        for bars, kind in ((line.bars, "pop"), (line.bars * 2, family), (line.bars * 2, "pop"), (2, family), (4, "pop")):
            if pool:
                break
            pool = candidates(len(line.words), bars, meter, kind, True)
            line.bars = bars
        if not k:
            pool = [p for p in pool if sum(p.pickup) <= room] or pool
        if not any(p.entry == line.entry for p in pool):  # câu trước không chừa đủ chỗ cho kiểu vào đã định: đổi kiểu
            line.entry = min(pool, key=lambda p: _line_cost(p, line, meter, family)).entry
        wide.append([p for p in pool if p.entry == line.entry])
        full[k] = pool
    for k in range(len(lines) - 1, -1, -1):  # chừa chỗ ngân và lấy hơi trước tiếng lấy đà của câu sau
        lead = min(sum(p.pickup) for p in wide[k + 1]) if k + 1 < len(lines) else after
        need = lead + (2 - BREATH if lines[k].join else HOLD_MIN)
        fit = [p for p in wide[k] if _hold_room(p, lines[k].bars, UNIT[meter]) >= need]
        if not fit:
            fit = [p for p in full[k] if _hold_room(p, lines[k].bars, UNIT[meter]) >= need]
            if fit:
                lines[k].entry = min(fit, key=lambda p: _line_cost(p, lines[k], meter, family)).entry
                fit = [p for p in fit if p.entry == lines[k].entry]
        wide[k] = fit or wide[k]
    for k in range(1, len(lines)):
        spare = max(_hold_room(p, lines[k - 1].bars, UNIT[meter]) for p in wide[k - 1]) - HOLD_MIN
        wide[k] = [p for p in wide[k] if sum(p.pickup) <= spare or lines[k - 1].join] or wide[k]
    pairs: list[tuple[Pattern, Pattern]] = []
    echo = [k for k, line in enumerate(lines) if line.motif]
    if len(echo) == 2:
        pairs = _echo_pairs(*((wide[k], lines[k]) for k in echo), echo[1] == echo[0] + 1, meter, family, rng)[:12]
        if not pairs:
            for k in echo:
                lines[k].motif = 0
    pools: list[list[Pattern]] = []
    for k, line in enumerate(lines):
        pool = sorted(wide[k], key=lambda p: _line_cost(p, line, meter, family) + rng.random() * 1.5)
        rest, pool = pool[40:], pool[:40]
        pool += [p for p in rest if _facts(p, line.bars, meter).sync][:8]
        for spot in {_facts(p, line.bars, meter).end for p in rest} - {_facts(p, line.bars, meter).end for p in pool}:
            pool += [p for p in rest if _facts(p, line.bars, meter).end == spot][:2]
        old = like[k] if k < len(like) else None
        if old and old.pattern in wide[k] and len(old.words) == len(line.words) and old.bars == line.bars:
            pool = [old.pattern] + [p for p in pool if p != old.pattern]
        pools.append(pool)
    cost_of = [{p: _line_cost(p, line, meter, family) + rng.random() * 0.8 for p in pool} for line, pool in zip(lines, pools)]
    facts = [{p: _facts(p, line.bars, meter) for p in pool} for line, pool in zip(lines, pools)]
    olds = [(len(x.words), _facts(x.pattern, x.bars, meter)) for x in like]

    def total(picked: list[Pattern]) -> float:
        return sum(c[p] for c, p in zip(cost_of, picked)) + _section_cost([f[p] for f, p in zip(facts, picked)], lines, chorus, olds, after)

    best, score = None, 0.0
    for turn in range(max(4, min(len(pairs), 8))):
        now_pools = list(pools)
        if pairs:
            for k, p in zip(echo, pairs[turn % len(pairs)]):
                now_pools[k] = [p]
                facts[k].setdefault(p, _facts(p, lines[k].bars, meter))
                cost_of[k].setdefault(p, _line_cost(p, lines[k], meter, family))
        picked = [pool[rng.randrange(min(len(pool), 12))] for pool in now_pools]
        now = total(picked)
        for _ in range(3):
            before = now
            for k, pool in enumerate(now_pools):
                for p in pool:
                    trial = picked[:k] + [p] + picked[k + 1:]
                    cost = total(trial)
                    if cost < now:
                        picked, now = trial, cost
            if now == before:
                break
        if best is None or now < score:
            best, score = picked, now
    for line, p in zip(lines, best):
        line.pattern = p
        known.setdefault(line.text, p)


# ── Định hình cả bài ────────────────────────────────────────────────────────
def density(lines: list[Line]) -> float:
    """Số tiếng mỗi ô mẫu."""
    return sum(len(x.words) for x in lines) / max(1, sum(x.bars for x in lines))


def _same_name(sections: list[tuple[str, list[Line]]], word: str) -> list[list[Line]]:
    return [lines for name, lines in sections if name.strip().lower().startswith(word) and lines]


def _stretch(line: Line, meter: str, bpm: int) -> int:
    """Câu kéo dài thêm nửa khuôn thì thành mấy ô. Ít tiếng quá, hoặc đã dài hết một hơi, thì để yên."""
    mould = 4 if meter == "3/4" else 2
    bars = line.bars + mould // 2 if line.bars >= mould else mould
    far = line.bars > mould and _seconds(bars, meter, bpm) > LONG_LINE
    return line.bars if far or len(line.words) < bars + 1 else bars


def _seconds(bars: int, meter: str, bpm: int) -> float:
    return bars * UNIT[meter] / 4 * 60 / bpm


def shape_song(sections: list[tuple[str, list[Line]]], meter: str, bpm: int, family: str, rng: random.Random) -> None:
    """Định trước hình dáng từng câu của cả bài: dài mấy ô, vào kiểu nào, có hát liền hơi không. Tên đoạn và các câu theo thứ tự hát;
    câu trùng lời luôn cùng hình dáng để các lần điệp khúc giống nhau."""
    for _, lines in sections:
        for line, bars in zip(lines, line_bars([len(x.words) for x in lines], meter, bpm)):
            line.bars = bars
    verses = _same_name(sections, "verse")
    choruses = _same_name(sections, "chorus") + _same_name(sections, "điệp khúc")
    every = [line for _, lines in sections for line in lines]
    broken, sparse = False, choruses or verses or [lines for _, lines in sections if lines]

    def widen(groups: list[list[Line]], back: int) -> bool:
        """Kéo dài câu thứ `back` tính từ cuối của mỗi đoạn trong nhóm. Câu quá ít tiếng thì không kéo được."""
        texts = {lines[-back].text for lines in groups if len(lines) >= back and len(lines) == len(groups[0])}
        sizes = {x.text: _stretch(x, meter, bpm) for x in every if x.text in texts}
        changed = any(x.bars != sizes.get(x.text, x.bars) for x in every)
        for x in every:
            x.bars = sizes.get(x.text, x.bars)
        return changed

    def gap() -> float:
        a, b = density(verses[0]), density(choruses[0])
        return abs(a - b) / max(a, b)

    if verses and choruses:
        # bên nào vốn thưa tiếng hơn thì cho thưa hẳn ra
        sparse = verses if density(verses[0]) < density(choruses[0]) * 0.98 else choruses
        for back in (1, 1, 3, 2, 4):
            if gap() >= DENSITY_GAP:
                break
            if len(sparse[0]) >= back:
                broken = widen(sparse, back) or broken
    flows = []
    for k in (0, 2, 1):  # câu k và k + 1 hát liền hơi
        ready = [lines for lines in verses or [every] if len(lines) > k + 1 and not re.search(r"[.!?…]$", lines[k].words[-1])
                 and lines[k].bars == lines[k + 1].bars == (4 if meter == "3/4" else 2)
                 and len(lines[k].words) + len(lines[k + 1].words) <= 20
                 and _seconds(lines[k].bars * 2, meter, bpm) <= ONE_BREATH and lines[k].text != lines[k + 1].text]
        if ready:
            flows.append((k, ready))
    if flows and (not broken or rng.random() < 0.6):
        k, ready = flows[0]
        for lines in ready:
            lines[k].join = True
        broken = True
    for back in range(1, 1 + len(sparse[0])):
        broken = broken or widen(sparse, back)
    for line in every:
        line.limit = int(ONE_BREATH * bpm * 4 / 60)
    crisp: dict[str, int] = {}  # phiên khúc: mỗi đoạn chỉ câu cuối được ngân, các câu khác dừng gọn rồi nghỉ
    for lines in verses:
        for line in lines[:-1]:
            crisp.setdefault(line.text, rng.choice(CRISP))
        crisp.setdefault(lines[-1].text, VERSE_HOLD)
    for line in every:
        line.tail = 0 if line.hook or line.join else crisp.get(line.text, 0)
    _entries([lines for _, lines in sections if lines], meter, family, bpm, rng)


def _entries(sections: list[list[Line]], meter: str, family: str, bpm: int, rng: random.Random) -> None:
    """Chọn kiểu vào cho từng câu: 40 đến 65% số câu lấy đà, mỗi đoạn ít nhất hai kiểu."""
    fine = PROFILE[family]["fine"] and bpm <= 112
    every = [line for lines in sections for line in lines]
    ways: dict[str, list[str]] = {}
    for lines in sections:
        for k, line in enumerate(lines):
            if line.text not in ways:
                found = {p.entry for p in candidates(len(line.words), line.bars, meter, family, fine, line.join)}
                after_join = k and lines[k - 1].join
                ways[line.text] = [x for x in ("pickup", "down", "late") if x in found and (x == "pickup" or not after_join)] or ["pickup"]
    index = {text: k for k, text in enumerate(ways)}
    spots = [[index[x.text] for x in lines] for lines in sections]
    words = {x.text: x.words for x in every}
    taste = [{"pickup": -0.6 * (len(words[t]) > 9) - 1.0 * (words[t][0].lower() in SMALL_WORDS), "down": 0.4 * (len(words[t]) > 10),
              "late": 0.6 + 0.25 * max(0, len(words[t]) - 7)} for t in ways]
    for a, b in zip(every, every[1:]):  # câu trước đông tiếng thì ít chỗ cho tiếng lấy đà của câu này
        crowd = len(a.words) / a.bars * (16 / UNIT[meter]) / (0.5 if meter == "3/4" else 1)
        taste[index[b.text]]["pickup"] += max(0.0, crowd - 5) * 1.0
    twins = [[index[x.text] for x in lines if x.motif] for lines in sections]
    first: dict[tuple[str, int], int] = {}
    pairs = []  # câu cùng vị trí của phiên khúc 1 và 2
    for lines, spot in zip(sections, spots):
        for k, line in enumerate(lines):
            old = first.setdefault((line.text.split("|")[0], k), spot[k])
            if old != spot[k]:
                pairs.append((old, spot[k]))

    def cost(plan: tuple[str, ...]) -> float:
        share = sum(plan[k] == "pickup" for spot in spots for k in spot) / len(every)
        low, high = PICKUP_SHARE
        out = 200 * max(0.0, low - share, share - high) + 4 * abs(share - (low + high) / 2)
        out += sum(taste[k][way] for k, way in enumerate(plan))
        out += sum(50.0 for spot in spots if len(spot) > 1 and len({plan[k] for k in spot}) < 2)
        out += sum(60.0 for pair in twins if len({plan[k] for k in pair}) > 1)
        out += 1.0 * sum(plan[a] != plan[b] for a, b in pairs)
        return out + (0.0 if "late" in plan or len(plan) < 4 else 2.0)

    options = list(ways.values())
    count = 1
    for x in options:
        count *= len(x)
    trials = itertools.product(*options) if count <= 3000 else (tuple(rng.choice(x) for x in options) for _ in range(3000))
    best = list(min(trials, key=lambda x: cost(x) + rng.random() * 1.2))
    for _ in range(3):  # chỉnh từng câu cho tới khi hết chỗ hơn
        for k, group in enumerate(options):
            for way in group:
                trial = best[:k] + [way] + best[k + 1:]
                if cost(tuple(trial)) < cost(tuple(best)):
                    best = trial
        for pair in twins:
            for way in ("pickup", "down", "late"):
                if pair and all(way in options[k] for k in pair):
                    trial = [way if k in pair else x for k, x in enumerate(best)]
                    if cost(tuple(trial)) < cost(tuple(best)):
                        best = trial
    for x in every:
        x.entry = best[index[x.text]]


def line_bars(counts: list[int], meter: str, bpm: int) -> list[int]:
    """Mỗi câu dài mấy ô mẫu. Bài chậm có từng cặp câu ngắn thì mỗi câu một ô."""
    if UNIT[meter] == 12:
        few = 4 if meter == "3/4" else 8
        return [1 if n < 3 else 2 if n <= few else 4 if n <= few * 2 + 6 else 8 for n in counts]
    out = [1 if n < 3 else 2 if n <= 14 else 4 if n <= 24 else 8 for n in counts]
    k = 0
    while bpm <= 84 and k + 1 < len(counts):
        if max(counts[k], counts[k + 1]) <= 5:
            out[k] = out[k + 1] = 1
            k += 1
        k += 1
    return out


def _breathe(slots: list[Slot], limit: int, keep: set[int]) -> None:
    """Hơi hát nào dài quá thì bớt một tiếng ở giữa để lấy hơi, ưu tiên chỗ ngắt ý."""
    if len(slots) < 4 or slots[-1].at + slots[-1].d - slots[0].at <= limit:
        return
    spot = breath_spot([x.word for x in slots], [x.at for x in slots], tuple(x.d for x in slots), limit,
                       frozenset(k for k, x in enumerate(slots) if id(x) in keep))
    if spot:
        slots[spot[0]].d -= BREATH
        _breathe(slots[:spot[0] + 1], limit, keep)
        _breathe(slots[spot[0] + 1:], limit, keep)


def lay_out(sections: list[dict], meter: str, bpm: int) -> int:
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
        hold = min(line.tail or HOLD_MAX, limit - after - (0 if line.join else BREATH) - downs[k] - on[-1])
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
    limit = int(ONE_BREATH * bpm * 4 / 60)
    keep = {id(x) for line in flat for x in line.slots[:max(0, line.motif - 1)]}
    run: list[Slot] = []
    for x in [x for line in flat for x in line.slots] + [None]:
        if run and (x is None or x.at > run[-1].at + run[-1].d):
            _breathe(run, limit, keep)
            run = []
        run.append(x)
    for s in sections:  # câu móc và câu nhắc lại nó: thở cùng chỗ thì nét vẫn giống nhau
        pair = [line.slots[:line.motif - 1] for line in s["lines"] if line.motif]
        for same in zip(*pair):
            for x in same:
                x.d = min(y.d for y in same)
    return at
