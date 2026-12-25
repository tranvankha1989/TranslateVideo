"""
app/services/music/harmony.py
─────────────────────────────
Soát hợp âm với giai điệu: nốt ngân không được chỏi hợp âm, điệp khúc cuối phải về hợp âm chủ.

Nốt chỏi là nốt ngân từ một phách, cao hơn một nốt của hợp âm đúng nửa cung (Rê trên A7 chọi với Đô thăng). Gặp nốt chỏi thì
đổi hợp âm, không bẻ nốt. Hợp âm người dùng tự đặt thì không đổi.
"""
from typing import NamedTuple, Optional

from app.services.music import sheet as sh

ANTICIPATE = 2  # nốt vào sớm nửa phách trước khi đổi hợp âm thì tính theo hợp âm sau

Chords = list[tuple[int, str]]  # (lúc vang lên, hợp âm), theo thứ tự


class Note(NamedTuple):
    at: int
    d: int
    pitch: int
    word: str = ""
    r: int = -1          # dòng lời; hai nốt cùng dòng và liền nhau mới tính là giải quyết


def chord_at(chords: Chords, at: int) -> Optional[str]:
    return next((c for t, c in reversed(chords) if t <= at), None)


def tonic_tones(key: str) -> set[int]:
    return sh._chord_tones(key)


def _root(chord: str) -> int:
    return sh.midi(sh.CHORD.fullmatch(chord)[1] + "4") % 12


def _rubs(pitch: int, chord: Optional[str]) -> bool:
    tones = sh._chord_tones(chord)
    return pitch % 12 not in tones and (pitch - 1) % 12 in tones


def clashes(notes: list[Note], chords: Chords, beat: int) -> list[tuple[Note, int, str]]:
    """Các nốt ngân chỏi hợp âm: (nốt, lúc bắt đầu chỏi, hợp âm). Nốt đi ngay sang nốt kề thuộc hợp âm thì không tính."""
    out = []
    for k, n in enumerate(notes):
        if n.d < beat:
            continue
        cuts = [n.at, *(t for t, _ in chords if n.at < t < n.at + n.d), n.at + n.d]
        for a, b in zip(cuts, cuts[1:]):
            chord = chord_at(chords, a)
            if chord is None or (b - a <= ANTICIPATE and b < n.at + n.d) or not _rubs(n.pitch, chord):
                continue
            after = notes[k + 1] if k + 1 < len(notes) else None
            if (after and b == n.at + n.d == after.at and after.r == n.r and 1 <= abs(after.pitch - n.pitch) <= 2
                    and after.pitch % 12 in sh._chord_tones(chord_at(chords, after.at))):
                continue
            out.append((n, a, chord))
    return out


def _choices(old: str, key: str) -> list[str]:
    """Hợp âm có thể thay: cùng gốc bớt màu hoặc treo quãng bốn trước, rồi tới các hợp âm trong giọng."""
    m = sh.CHORD.fullmatch(old)
    root, kind = m[1], m[2]
    minor = kind.startswith("m") and not kind.startswith("maj")
    same = [root + ("m" if minor else ""), root + ("m7" if minor else "7sus4" if kind == "7" else "sus4")]
    base = sh.midi(key.rstrip("m") + "4")
    steps = ([(0, "m"), (3, ""), (5, "m"), (7, ""), (7, "7"), (8, ""), (8, "maj7"), (10, ""), (5, "m7"), (0, "m7")] if key.endswith("m") else
             [(0, ""), (2, "m"), (4, "m"), (5, ""), (7, ""), (7, "7"), (9, "m"), (5, "maj7"), (2, "m7"), (9, "m7"), (4, "m7")])
    return list(dict.fromkeys(c for c in same + [sh.spell(base + s, key)[:-1] + q for s, q in steps] if c != old))


def settle(notes: list[Note], chords: Chords, key: str, meter: str, end: int, locked: frozenset[int] = frozenset()) -> Chords:
    """Đổi hợp âm ở những chỗ nốt ngân bị chỏi. locked: lúc vang lên của các hợp âm phải giữ. Chỗ không đổi được thì để nguyên."""
    beat, size = sh.BEAT[meter], sh.BAR[meter]
    half = {8: 4, 16: 8, 12: 6}[size]
    if meter == "3/4":
        half = 8

    def best_for(trial: Chords, k: int) -> tuple[int, float, str]:
        """Hợp âm hợp nhất cho đoạn thứ k: (số nốt còn chỏi, mức xa hợp âm cũ, hợp âm)."""
        start, old = trial[k]
        stop = trial[k + 1][0] if k + 1 < len(trial) else end
        near = [n for n in notes if n.at + n.d > start - size and n.at < stop + size]
        inside = [n for n in near if n.at + n.d > start and n.at < stop]
        around = {trial[j][1] for j in (k - 1, k + 1) if 0 <= j < len(trial)}
        ranked = []
        for order, chord in enumerate([old] + _choices(old, key)):
            test = trial[:k] + [(start, chord)] + trial[k + 1:]
            tones = sh._chord_tones(chord)
            far = 0.0 if chord == old else 0.6 + 1.0 * (_root(chord) != _root(old)) + 0.7 * (3 - len(tones & sh._chord_tones(old)))
            far += sum(0.15 * min(n.d, 8) for n in inside if n.d >= beat and n.pitch % 12 not in tones) + 0.8 * (chord in around) + order * 0.01
            ranked.append((len(clashes(near, test, beat)), far, chord))
        return min(ranked)

    out = list(chords)
    k = 0
    while k < len(out):
        start, old = out[k]
        stop = out[k + 1][0] if k + 1 < len(out) else end
        if start not in locked and any(start <= a < stop for _, a, _ in clashes(notes, out, beat)):
            left, _, chord = best_for(out, k)
            if left and stop - start == size:  # một hợp âm cho cả ô không xong thì chia đôi ô
                split = out[:k + 1] + [(start + half, old)] + out[k + 1:]
                for j in (k, k + 1):
                    split[j] = (split[j][0], best_for(split, j)[2])
                near = [n for n in notes if n.at + n.d > start - size and n.at < stop + size]
                if len(clashes(near, split, beat)) < left:
                    out = split if split[k][1] != split[k + 1][1] else split[:k + 1] + split[k + 2:]
                    k += 1
                    continue
            out[k] = (start, chord)
        k += 1
    return out


def leads_on(chord: str, after: str, key: str) -> bool:
    """Đoạn kết lửng ở `chord` rồi vào `after` có nghe thuận không: về chủ, xuống quãng năm, hoặc lên liền bậc."""
    tonic = _root(key)
    move = (_root(after) - _root(chord)) % 12
    return _root(chord) == tonic or _root(after) == tonic or move in (1, 2, 5)


def close_chorus(notes: list[Note], chords: Chords, last: Note, stop: int, key: str, meter: str) -> tuple[Chords, int]:
    """Cho điệp khúc kết ở hợp âm chủ: từ đầu ô của tiếng cuối nếu các nốt trước đó hợp, không thì từ đúng phách của nó, tới hết đoạn.
    Trả về (hợp âm, lúc hợp âm chủ vang lên)."""
    size, beat = sh.BAR[meter], sh.BEAT[meter]
    at = last.at + (-last.at % size if -last.at % size <= ANTICIPATE else 0)  # vào sớm nửa phách thì hợp âm chờ tới đầu ô
    inside = [n for n in notes if n.at + n.d > at - size and n.at <= last.at]
    for start in (at - at % size, at - at % beat, at):
        out = [x for x in chords if x[0] < start] + [(start, key)] + [x for x in chords if x[0] >= stop]
        if not any(a >= start for _, a, _ in clashes(inside, out, beat)):
            break
    return out, start
