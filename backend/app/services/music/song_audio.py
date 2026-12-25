"""
app/services/music/song_audio.py
────────────────────────────────
Xử lý âm thanh khi duyệt bài theo từng câu: tách giọng, tìm chỗ từng câu trong bài, ghép câu hát lại.
Chỉ có hàm tính toán, không biết tới danh sách bài hay worker.
"""
import re
import shutil
import subprocess
import sys
import tempfile
import threading
import unicodedata
from difflib import SequenceMatcher
from functools import lru_cache
from pathlib import Path

import numpy as np
import soundfile as sf

from app.core.config import logger

SR = 44100          # Demucs làm việc ở 44.1 kHz
FPS = 25            # YuE2: 25 khung âm thanh mỗi giây
FADE = 0.06         # chuyển êm ở hai mép câu ghép vào
HEAR_MODEL = "small"
_one_at_a_time = threading.Lock()  # Demucs chiếm card và RAM: làm lần lượt cho máy khỏi đứng


class SongAudioError(RuntimeError):
    pass


# ── Tách giọng ──────────────────────────────────────────────────────────────
def split_vocals(source: Path) -> np.ndarray:
    """Chỉ lấy giọng hát (44.1 kHz stereo). Không tách được thì báo lỗi, không trả bản tách tạm bằng bộ lọc."""
    import torch

    error = ""
    with _one_at_a_time, tempfile.TemporaryDirectory(prefix="tach_giong_") as tmp:
        for device in (["cuda"] if torch.cuda.is_available() else []) + ["cpu"]:
            cmd = [sys.executable, "-m", "demucs.separate", "--two-stems=vocals", "-n", "htdemucs", "-d", device,
                   "-o", tmp, str(source)]
            res = subprocess.run(cmd, capture_output=True, text=True, encoding="utf-8", errors="replace", timeout=1800,
                                 creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0))
            path = Path(tmp) / "htdemucs" / source.stem / "vocals.wav"
            if res.returncode == 0 and path.is_file():
                return read(path)
            error = (res.stderr or "").strip()[-300:]
            logger.warning(f"🎵 Tách giọng hát trên {device} lỗi: {error}")
    raise SongAudioError("Không tách được giọng hát khỏi nhạc nền trên máy này.")


def read(path: Path) -> np.ndarray:
    x, sr = sf.read(str(path), dtype="float32", always_2d=True)
    if sr != SR:
        raise SongAudioError(f"{path.name} không phải {SR} Hz")
    return np.repeat(x, 2, axis=1) if x.shape[1] == 1 else x[:, :2]


def write(path: Path, x: np.ndarray) -> None:
    sf.write(str(path), np.clip(x, -1, 1), SR, format=path.suffix[1:].upper(), subtype="PCM_16")


def to_wav(source: Path, dest: Path) -> None:
    """Đổi về 44.1 kHz stereo để mọi phép ghép cùng một nhịp mẫu."""
    if not shutil.which("ffmpeg"):
        raise SongAudioError("Máy thiếu FFmpeg.")
    subprocess.run(["ffmpeg", "-y", "-loglevel", "error", "-i", str(source), "-ar", str(SR), "-ac", "2", str(dest)], check=True,
                   creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0))


# ── Nghe chữ ────────────────────────────────────────────────────────────────
def hear(paths: list[Path], language: str) -> list[list[tuple[str, float, float]]]:
    """Các chữ nghe được trong từng file, kèm giờ bắt đầu và kết thúc."""
    import os

    from faster_whisper import WhisperModel

    with _one_at_a_time:
        model = WhisperModel(HEAR_MODEL, device="cpu", compute_type="int8", cpu_threads=max(1, (os.cpu_count() or 4) // 2))
        out = []
        for path in paths:
            parts, _ = model.transcribe(str(path), language=language, word_timestamps=True, condition_on_previous_text=False)
            out.append([(w.word.strip(), float(w.start), float(w.end)) for s in parts for w in s.words or []])
        return out


@lru_cache(maxsize=4096)
def _plain(word: str) -> str:
    text = unicodedata.normalize("NFD", word.lower().replace("đ", "d"))
    return "".join(c for c in text if not unicodedata.combining(c))


def syllables(text: str) -> list[str]:
    """Tách thành tiếng; chữ Hán thì mỗi chữ một tiếng."""
    return re.findall(r"[\u4e00-\u9fff]|[^\W_\u4e00-\u9fff]+", text.lower())


@lru_cache(maxsize=65536)
def _alike(a: str, b: str) -> float:
    if a == b:
        return 1.0
    x, y = _plain(a), _plain(b)
    return .85 if x == y else .7 * SequenceMatcher(None, x, y).ratio()


def match(said: list[str], heard: list[str]) -> list[int | None]:
    """Mỗi tiếng trong lời ứng với chữ nào nghe được, giữ đúng thứ tự (quy hoạch động)."""
    n, m = len(said), len(heard)
    best = np.zeros((n + 1, m + 1))
    for i in range(n - 1, -1, -1):
        for j in range(m - 1, -1, -1):
            k = _alike(said[i], heard[j])
            best[i, j] = max(best[i + 1, j], best[i, j + 1], best[i + 1, j + 1] + k if k >= .45 else 0)
    out: list[int | None] = [None] * n
    i = j = 0
    while i < n and j < m:
        k = _alike(said[i], heard[j])
        if k >= .45 and best[i, j] == best[i + 1, j + 1] + k:
            out[i] = j
            i, j = i + 1, j + 1
        elif best[i, j] == best[i + 1, j]:
            i += 1
        else:
            j += 1
    return out


def clarity(text: str, words: list[str]) -> float:
    """Phần chữ trong câu mà máy nghe ra được, 0–1."""
    said = syllables(text)
    heard = [s for w in words for s in syllables(w)]
    return sum(_alike(said[i], heard[j]) for i, j in enumerate(match(said, heard)) if j is not None) / max(1, len(said))


# ── Tìm từng câu ────────────────────────────────────────────────────────────
def _loudness(vocals: np.ndarray, step: float = .02) -> np.ndarray:
    hop = int(SR * step)
    mono = vocals.mean(1)
    n = len(mono) // hop
    e = np.sqrt((mono[:n * hop].reshape(n, hop) ** 2).mean(1))
    return np.convolve(e, np.ones(5) / 5, "same")


def _quiet(e: np.ndarray, a: float, b: float) -> float:
    """Chỗ giọng nhỏ nhất trong khoảng a–b giây: cắt ở đó thì không đứt chữ."""
    i = int(np.clip(a / .02, 0, len(e) - 1))
    j = int(np.clip(b / .02, i + 1, len(e)))
    return (i + int(e[i:j].argmin())) * .02


def locate(lines: list[str], words: list[tuple[str, float, float]], vocals: np.ndarray) -> list[dict]:
    """Chỗ của từng câu: {"a", "b"} là khung đầu và khung cuối, "sure" là có nghe ra chữ của câu đó không."""
    total = len(vocals) / SR
    heard = [(s, a, b) for w, a, b in words for s in syllables(w)]
    said = [syllables(t) for t in lines]
    where = match([s for row in said for s in row], [h[0] for h in heard])
    spans: list[list[float] | None] = []
    sure: list[bool] = []
    k = 0
    for row in said:
        hit = [(i, heard[j]) for i, j in enumerate(where[k:k + len(row)]) if j is not None]
        k += len(row)
        sure.append(len(hit) >= max(1, len(row) * .4))
        if not sure[-1]:
            spans.append(None)
            continue
        (i0, first), (i1, last) = hit[0], hit[-1]
        pace = min(.6, max(.15, (last[2] - first[1]) / max(1, i1 - i0 + 1)))
        spans.append([first[1] - i0 * pace, last[2] + (len(row) - 1 - i1) * pace])
    # Câu không nghe ra chữ nào: chia khoảng trống giữa hai câu kề theo số tiếng
    k = 0
    while k < len(spans):
        if spans[k] is not None:
            k += 1
            continue
        end = next((q for q in range(k, len(spans)) if spans[q] is not None), len(spans))
        lo = spans[k - 1][1] if k else 0.0
        hi = spans[end][0] if end < len(spans) else total
        weights = np.cumsum([0] + [max(1, len(said[q])) for q in range(k, end)])
        for q in range(k, end):
            spans[q] = [lo + (hi - lo) * weights[q - k] / weights[-1], lo + (hi - lo) * weights[q - k + 1] / weights[-1]]
        k = end
    e = _loudness(vocals)
    marks = [[0.0, total] for _ in spans]
    for k, (start, stop) in enumerate(spans):
        if k == 0:
            marks[0][0] = _quiet(e, max(0, start - .8), max(.05, start + .1))
        if k + 1 == len(spans):
            marks[k][1] = _quiet(e, stop, min(total, stop + 2)) if stop < total - .1 else total
        elif spans[k + 1][0] - stop > 1.2:  # có đoạn nhạc chen giữa: mỗi câu giữ mép riêng
            marks[k][1] = _quiet(e, stop, stop + 1.1)
            marks[k + 1][0] = _quiet(e, max(marks[k][1], spans[k + 1][0] - .8), spans[k + 1][0] + .1)
        else:
            lo, hi = sorted((stop - .3, spans[k + 1][0] + .2))
            marks[k][1] = marks[k + 1][0] = _quiet(e, max(marks[k][0] + .4, lo), max(marks[k][0] + .5, hi))
    out, last = [], 0
    for (a, b), ok in zip(marks, sure):
        a = max(last, round(a * FPS))
        b = max(a + 10, round(b * FPS))
        out.append({"a": a, "b": b, "sure": ok})
        last = b
    return out


# ── Ghép câu hát lại ────────────────────────────────────────────────────────
def at(frame: int) -> int:
    return frame * SR // FPS


def _rms(x: np.ndarray) -> float:
    mono = x.mean(1)
    loud = mono[np.abs(mono) > .01]
    return float(np.sqrt((loud ** 2).mean())) if len(loud) > SR // 10 else 0.0


def fit_take(take: np.ndarray, vocals: np.ndarray, a: int, b: int, back: int) -> np.ndarray:
    """Cắt câu mới ra khỏi đoạn vừa hát, chỉnh cho khớp giờ và độ to với bài.
    `take`: giọng đã tách của (back khung nghe lại + câu mới); đoạn nghe lại trùng với bài nên dùng làm thước đo."""
    lead, size = at(back), at(b) - at(a)
    lag, gain = 0, 1.0
    heard, ours = take[:lead], vocals[at(a) - lead:at(a)]
    m = min(len(heard), len(ours))
    if m > SR and _rms(heard[:m]) and _rms(ours[:m]):
        pad = SR // 20
        x, y = heard[pad:m - pad, 0], ours[:m, 0]
        lag = max(range(-pad, pad, 5), key=lambda d: float((x[::7] * y[pad + d:pad + d + len(x)][::7]).sum()))
        gain = float(np.clip(_rms(ours[:m]) / _rms(heard[:m]), .5, 2))
    cut = take[max(0, lead - lag):][:size] * gain
    return np.pad(cut, ((0, size - len(cut)), (0, 0)))


def lay(base: np.ndarray, vocals: np.ndarray, takes: list[tuple[int, np.ndarray]]) -> np.ndarray:
    """Thay giọng cũ bằng câu mới. Ngoài các câu đã đổi, âm thanh giữ nguyên từng mẫu.
    base = vocals thì ra bản chỉ có giọng, base = cả bài thì ra bản đủ nhạc."""
    out = base.copy()
    n = int(FADE * SR)
    for a, take in takes:
        i, j = at(a), min(at(a) + len(take), len(out), len(vocals))
        if j - i < 3 * n:
            continue
        w = np.ones(j - i, dtype=np.float32)
        w[:n] = np.linspace(0, 1, n)
        w[-n:] = np.linspace(1, 0, n)
        out[i:j] += (take[:j - i] - vocals[i:j]) * w[:, None]
    return out
