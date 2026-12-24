"""Chọn giọng cho nhân vật: mỗi người một giọng, hợp giới tính, tuổi, vai trò và tính cách."""
import math
import re
from functools import lru_cache
from pathlib import Path
from typing import Iterable, Optional

import numpy as np
import soundfile as sf

from app.core.config import CUSTOM_VOICES_DIR, PRESETS_DIR, logger
from app.schemas.film import FilmCharacter, FilmProject, FilmVoice

from .voices import all_voices

USUAL = {"male": 135.0, "female": 215.0}  # độ cao thường gặp (Hz), dùng khi không đo được
WOMAN = r"\b(nữ|cô bé|cô gái|cô nương|nàng|bà|chị|mẹ|công chúa|tiểu thư|hoàng hậu|tiên tử|ma nữ|sư tỷ|sư muội|thánh nữ|váy|girl)\b"
# (dấu hiệu, độ cao mong muốn nam, nữ, tốc độ, lời giải thích); xét từ trên xuống, lấy cái đầu tiên khớp
KINDS = (
    ("child", None, 285, 285, 1.06, "trẻ em: cao, nhanh"),
    ("boss", r"\b(trùm|phản diện|villain|ma vương|ma đầu|ma tôn|quỷ vương|đại ma|tướng quỷ|ác ma|bạo chúa)\b", 104, 185, .93, "phản diện: trầm, chậm"),
    ("old", r"\b(sư phụ|sư tổ|tổ sư|sư bá|trưởng lão|lão|già|chưởng môn|ông nội|ông ngoại|bà nội|bà ngoại|ông lão|bà lão)\b", 112, 185, .9, "lớn tuổi: trầm, chậm"),
    ("adult", "", 138, 218, 1.0, ""),
)
MOODS = (
    (r"\b(nóng nảy|nóng tính|bộc trực|hấp tấp|nóng vội|hoạt bát|tinh nghịch|lém lỉnh|vui vẻ|lắm lời|hiếu động)\b", 1.07, 0, "nói nhanh"),
    (r"\b(lạnh lùng|điềm tĩnh|điềm đạm|trầm tính|trầm lặng|ít nói|bình tĩnh|tàn nhẫn|uy nghiêm|nghiêm khắc|kiệm lời)\b", .95, -.5, "nói chậm"),
    (r"\b(nhút nhát|rụt rè|yếu đuối|ngây thơ)\b", 1.0, .5, "giọng nhẹ"),
)


@lru_cache(maxsize=256)
def _measure(path: str, _mtime: float) -> Optional[float]:
    """Độ cao trung bình của giọng (Hz), đo trên 12 giây đầu."""
    try:
        with sf.SoundFile(path) as f:
            rate = f.samplerate
            x = f.read(rate * 12, always_2d=True).mean(1)
        k = max(1, rate // 8000)
        x = x[:len(x) // k * k].reshape(-1, k).mean(1)
        rate /= k
        n, lo, hi, top, found = int(.05 * rate), int(rate / 400), int(rate / 65), np.abs(x).max(), []
        for i in range(0, len(x) - n - hi, int(.03 * rate)):
            a = x[i:i + n] - x[i:i + n].mean()
            if np.sqrt((a * a).mean()) < .05 * top:
                continue
            late = np.lib.stride_tricks.sliding_window_view(x[i + lo:i + hi + n - 1], n)
            s = late @ a / np.sqrt((a * a).sum() * (late * late).sum(1) + 1e-12)
            if s.max() < .75:
                continue
            j = int(np.argmax(s >= .9 * s.max()))
            while j + 1 < len(s) and s[j + 1] > s[j]:
                j += 1
            found.append(rate / (lo + j))
        return float(np.median(found)) if len(found) >= 10 else None
    except Exception as exc:
        logger.warning(f"🎬 [Phim] Không đo được độ cao của giọng {Path(path).name}: {exc}")
        return None


def catalog() -> list[dict]:
    """Các giọng trong máy: id, giới tính, độ cao, có phải giọng tiếng nước ngoài."""
    out = []
    for v in all_voices():
        gender = "female" if v.get("gender") == "female" else "male"
        wav = next((p for d in (CUSTOM_VOICES_DIR, PRESETS_DIR) if (p := d / f"{Path(v['id']).name}.wav").is_file()), None)
        hz = _measure(str(wav), wav.stat().st_mtime) if wav else None
        out.append({"id": v["id"], "gender": gender, "hz": hz or USUAL[gender], "foreign": bool(re.search(r"\b(english|tiếng anh)\b", v.get("name", ""), re.I))})
    return out


def _wish(c: FilmCharacter) -> tuple[str, str, float, float, str]:
    """(giới tính, kiểu người, độ cao mong muốn, tốc độ, lời giải thích)."""
    about = f"{c.name} | {c.role}".lower()
    gender = c.gender or ("female" if re.search(WOMAN, f"{about} | {c.appearance}".lower()) else "male")
    for kind, words, male, female, speed, why in KINDS:
        if c.look.size == "child" if kind == "child" else re.search(words, about) or (kind == "old" and c.look.beard):
            break
    notes, shift = [why] if why else [], 0.0
    for words, fast, up, note in MOODS:
        if re.search(words, c.personality.lower()):
            speed, shift = speed * fast, up
            if note.split()[-1] not in why:
                notes.append(note)
            break
    hz = (female if gender == "female" else male) * 2 ** (shift / 12)
    return gender, kind, hz, max(.8, min(1.2, round(speed * 20) / 20)), ", ".join(notes)


def choose(c: FilmCharacter, others: Iterable[FilmVoice], narrator: str, voices: list[dict]) -> tuple[FilmVoice, str]:
    """Giọng hợp nhất với c mà chưa ai dùng; hết giọng thì dùng lại nhưng đổi độ trầm bổng cho khác."""
    gender, kind, want, speed, why = _wish(c)
    if not voices:
        return FilmVoice(speed=speed), why
    used: dict[str, list[float]] = {}
    for v in others:
        used.setdefault(v.voice_id, []).append(v.pitch)
    gap = lambda v: 12 * math.log2(want / v["hz"])

    def cost(v):
        # trẻ em thì giọng nam hay nữ đều được, miễn là cao
        wrong = v["gender"] != gender and kind != "child"
        return abs(gap(v)) + 300 * wrong + 200 * v["foreign"] + 20 * len(used.get(v["id"], [])) + 12 * (v["id"] == narrator)

    best = min(voices, key=cost)
    base = max(-3.0, min(3.0, round(gap(best)) / 2))  # chỉ kéo nửa đường: đổi nhiều quá thì giọng nghe giả
    taken = used.get(best["id"], []) + ([0.0] if best["id"] == narrator else [])
    tries = [max(-5.0, min(5.0, base + d)) for d in (0, -1.5, 1.5, -3, 3, -4.5, 4.5)]
    apart = lambda p: min((abs(p - t) for t in taken), default=9)
    pitch = next((p for p in tries if apart(p) >= 1.5), max(tries, key=apart))
    return FilmVoice(voice_id=best["id"], pitch=pitch, speed=speed), why


def suggest(p: FilmProject, ids: set[str], voices: Optional[list[dict]] = None) -> dict[str, tuple[FilmVoice, str]]:
    """Giọng cho những người trong ids; giọng của những người còn lại giữ nguyên."""
    voices = catalog() if voices is None else voices
    fixed = [c.voice for c in p.characters if c.id not in ids and c.voice.voice_id]
    out: dict[str, tuple[FilmVoice, str]] = {}
    lead = lambda c: not re.search(r"\b(main|nhân vật chính|nam chính|nữ chính)\b", c.role.lower())
    for c in sorted((c for c in p.characters if c.id in ids), key=lead):  # vai chính được chọn trước
        out[c.id] = choose(c, fixed + [v for v, _ in out.values()], p.narrator.voice_id, voices)
    return out


def fill_missing(p: FilmProject, voices: Optional[list[dict]] = None) -> None:
    """Người chưa có giọng thì chọn giúp."""
    ids = {c.id for c in p.characters if not c.voice.voice_id}
    found = suggest(p, ids, voices) if ids else {}
    for c in p.characters:
        if c.id in found:
            c.voice, c.own_voice = found[c.id][0], False


def is_own(c: FilmCharacter, p: FilmProject, defaults: tuple[str, str]) -> bool:
    """Giọng do người dùng tự chọn. Phim làm từ bản cũ chưa có dấu này thì đoán: khác giọng app từng gán là của người dùng."""
    v = c.voice
    if c.own_voice is not None or not v.voice_id:
        return bool(c.own_voice)
    given = {(x, 1.0) for x in (0, -2, 1.5, -3.5, 2.5, -1, 3)} | {(4, 1.05), (-3, .92), (-4.5, .95)}  # nhân vật mới, rồi phim mẫu
    return not (v.voice_id in defaults and (v.pitch, v.speed) in given or v.voice_id == p.narrator.voice_id and (v.pitch, v.speed) == (0, 1))
