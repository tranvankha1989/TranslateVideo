"""
app/services/music/singer_service.py
────────────────────────────────────
Kho "giọng hát clone": mẫu giọng ĐANG HÁT của người dùng, dùng để đổi giọng ca sĩ của bài YuE2
(worker Kaggle: tách giọng -> khử vang -> Seed-VC -> ghép lại với nhạc nền).

Tách riêng khỏi giọng đọc (custom_voices*.json) để danh sách giọng của Phòng thu / Dịch video không lẫn
giọng hát, và giọng hát không cần tạo VoiceClonePrompt (.pt) của OmniVoice.

Lưu ở presets/singing/<id>.wav (44.1 kHz mono, 5–25 giây) + presets/singing_voices.json.
"""
import asyncio
import json
import re
import shutil
import threading
import time
import uuid
from pathlib import Path
from typing import Any, Optional

import librosa
import numpy as np
import soundfile as sf
from fastapi import HTTPException, UploadFile

from app.core.config import PRESETS_DIR, logger

SINGING_DIR = PRESETS_DIR / "singing"
SINGERS_JSON = PRESETS_DIR / "singing_voices.json"
SINGER_SAMPLE_RATE = 44100  # model đổi giọng hát của Seed-VC chạy ở 44.1 kHz
MIN_SECONDS = 5.0
MAX_SECONDS = 25.0  # Seed-VC chỉ dùng tối đa ~25 giây giọng mẫu
SINGER_ID = re.compile(r"^sing_[a-f0-9]{8}$")

_lock = threading.Lock()


def _load() -> list[dict[str, Any]]:
    if not SINGERS_JSON.exists():
        return []
    try:
        data = json.loads(SINGERS_JSON.read_text(encoding="utf-8"))
        return [s for s in data if isinstance(s, dict) and SINGER_ID.match(str(s.get("id", "")))]
    except Exception as exc:
        logger.warning(f"🎤 Không đọc được {SINGERS_JSON.name}: {exc}")
        return []


def _save(singers: list[dict[str, Any]]) -> None:
    tmp = SINGERS_JSON.with_suffix(".json.tmp")
    tmp.write_text(json.dumps(singers, ensure_ascii=False, indent=2), encoding="utf-8")
    tmp.replace(SINGERS_JSON)


def list_singers() -> list[dict[str, Any]]:
    """Giọng hát còn file mẫu trên máy, mới nhất trước."""
    singers = [s for s in _load() if (SINGING_DIR / f"{s['id']}.wav").exists()]
    return sorted(singers, key=lambda s: s.get("created_at", 0), reverse=True)


def get_singer(singer_id: str) -> Optional[dict[str, Any]]:
    if not SINGER_ID.match(singer_id or ""):
        return None
    return next((s for s in list_singers() if s["id"] == singer_id), None)


def singer_wav(singer_id: str) -> Path:
    return SINGING_DIR / f"{singer_id}.wav"


def _prepare_sample(path: Path, separate: bool, work: Path) -> np.ndarray:
    """Tách nhạc nền (nếu bật) rồi đọc về 44.1 kHz mono, chuẩn hóa đỉnh, fade 10 ms hai đầu."""
    from app.services.voice_service import clean_audio_sample

    source = path
    if separate:
        source = clean_audio_sample(path, work / f"clean_{path.stem}.wav", sample_rate=SINGER_SAMPLE_RATE)
    y, _ = librosa.load(str(source), sr=SINGER_SAMPLE_RATE, mono=True)
    if len(y) == 0:
        return y
    # Bỏ khoảng lặng dài ở hai đầu để 25 giây mẫu toàn là tiếng hát
    y, _ = librosa.effects.trim(y, top_db=40)
    peak = float(np.max(np.abs(y))) if len(y) else 0.0
    if peak > 0:
        y = y / peak * 0.9
    fade = min(int(SINGER_SAMPLE_RATE * 0.01), len(y) // 4)
    if fade > 0:
        y[:fade] *= np.linspace(0.0, 1.0, fade, dtype=np.float32)
        y[-fade:] *= np.linspace(1.0, 0.0, fade, dtype=np.float32)
    return y.astype(np.float32)


async def create_singer(files: list[UploadFile], name: str, gender: str, separate: bool = True) -> dict[str, Any]:
    name = _check_name_gender(name, gender)
    if not files:
        raise HTTPException(status_code=400, detail="Cần ít nhất 1 file giọng đang hát.")

    SINGING_DIR.mkdir(parents=True, exist_ok=True)
    singer_id = f"sing_{uuid.uuid4().hex[:8]}"
    work = SINGING_DIR / f".tmp_{singer_id}"
    work.mkdir(parents=True, exist_ok=True)
    try:
        chunks: list[np.ndarray] = []
        for idx, upload in enumerate(files):
            suffix = Path(upload.filename or "mau.wav").suffix.lower() or ".wav"
            if suffix not in (".wav", ".mp3", ".m4a", ".flac", ".ogg", ".aac", ".webm"):
                raise HTTPException(status_code=400, detail=f"File {upload.filename} không phải file âm thanh.")
            raw = work / f"raw_{idx}{suffix}"
            with open(raw, "wb") as fh:
                shutil.copyfileobj(upload.file, fh)
            # Tách nhạc nền (BS-RoFormer) mất cả phút: chạy ở luồng riêng để backend không bị đứng
            y = await asyncio.to_thread(_prepare_sample, raw, separate, work)
            if len(y) > 0:
                chunks.append(y)
        if not chunks:
            raise HTTPException(status_code=400, detail="Không đọc được âm thanh từ các file đã chọn.")

        seconds = _write_sample(singer_id, chunks)
    finally:
        shutil.rmtree(work, ignore_errors=True)

    return _register(singer_id, name, gender, seconds, len(chunks), bool(separate))


def _write_sample(singer_id: str, chunks: list[np.ndarray]) -> float:
    """Nối các đoạn (cách nhau 0,25 giây), cắt tối đa 25 giây, ghi file mẫu. Trả về số giây."""
    gap = np.zeros(int(SINGER_SAMPLE_RATE * 0.25), dtype=np.float32)
    parts: list[np.ndarray] = []
    for i, chunk in enumerate(chunks):
        parts.append(chunk)
        if i < len(chunks) - 1:
            parts.append(gap)
    audio = np.concatenate(parts)[: int(SINGER_SAMPLE_RATE * MAX_SECONDS)]
    seconds = round(len(audio) / SINGER_SAMPLE_RATE, 1)
    if seconds < MIN_SECONDS:
        raise HTTPException(
            status_code=400,
            detail=f"Giọng hát mẫu chỉ còn {seconds} giây sau khi lọc. Cần ít nhất {MIN_SECONDS:.0f} giây "
                   "tiếng hát rõ (nên 10–25 giây, có cả nốt cao và đoạn ngân).",
        )
    sf.write(str(singer_wav(singer_id)), audio, SINGER_SAMPLE_RATE)
    return seconds


def _register(singer_id: str, name: str, gender: str, seconds: float, samples: int, separated: bool) -> dict[str, Any]:
    singer = {
        "id": singer_id,
        "name": name,
        "gender": gender,
        "type": "singing",
        "duration": seconds,
        "samples_count": samples,
        "separated": separated,
        "url": f"/presets/singing/{singer_id}.wav",
        "created_at": time.time(),
    }
    with _lock:
        singers = [s for s in _load() if s["id"] != singer_id]
        singers.append(singer)
        _save(singers)
    logger.info(f"🎤 Đã lưu giọng hát '{name}' ({seconds}s, {samples} mẫu)")
    return singer


def _check_name_gender(name: str, gender: str) -> str:
    name = (name or "").strip()[:60]
    if not name:
        raise HTTPException(status_code=400, detail="Hãy đặt tên cho giọng hát.")
    if gender not in ("male", "female"):
        raise HTTPException(status_code=400, detail="Giọng hát cần chọn giới tính Nam hoặc Nữ để AI hát đúng tông.")
    return name


# Lấy mẫu từ bài đã tạo: bỏ phần dạo đầu, lấy một đoạn đủ dài để sau khi tách nhạc nền
# và bỏ khoảng nghỉ vẫn còn ~25 giây tiếng hát. Tách nhạc nền chỉ trên đoạn này cho nhanh.
EXCERPT_SECONDS = 45.0


def _cut_excerpt(source: Path, out: Path) -> None:
    total = float(librosa.get_duration(path=str(source)))
    if total <= EXCERPT_SECONDS + 10:
        start, length = 0.0, total
    else:
        start = min(max(total * 0.2, 8.0), total - EXCERPT_SECONDS)
        length = EXCERPT_SECONDS
    y, sr = librosa.load(str(source), sr=SINGER_SAMPLE_RATE, mono=False, offset=start, duration=length)
    sf.write(str(out), y.T if y.ndim > 1 else y, sr)


async def create_singer_from_track(audio_path: Path, name: str, gender: str) -> dict[str, Any]:
    """Lưu giọng ca sĩ trong một bài đã tạo thành giọng hát clone (tách nhạc nền rồi lấy ~25 giây tiếng hát)."""
    name = _check_name_gender(name, gender)
    if not audio_path.exists():
        raise HTTPException(status_code=404, detail="Không tìm thấy file nhạc của bài này trên máy.")
    SINGING_DIR.mkdir(parents=True, exist_ok=True)
    singer_id = f"sing_{uuid.uuid4().hex[:8]}"
    work = SINGING_DIR / f".tmp_{singer_id}"
    work.mkdir(parents=True, exist_ok=True)
    try:
        excerpt = work / "excerpt.wav"
        await asyncio.to_thread(_cut_excerpt, audio_path, excerpt)
        # Tách nhạc nền (BS-RoFormer) mất 1–3 phút: chạy ở luồng riêng để backend không bị đứng
        y = await asyncio.to_thread(_prepare_sample, excerpt, True, work)
        if len(y) == 0:
            raise HTTPException(status_code=400, detail="Không lấy được tiếng hát từ bài này.")
        seconds = _write_sample(singer_id, [y])
    finally:
        shutil.rmtree(work, ignore_errors=True)
    return _register(singer_id, name, gender, seconds, 1, True)


def delete_singer(singer_id: str) -> None:
    if not SINGER_ID.match(singer_id or ""):
        raise HTTPException(status_code=400, detail="Mã giọng hát không hợp lệ.")
    with _lock:
        singers = _load()
        _save([s for s in singers if s["id"] != singer_id])
    singer_wav(singer_id).unlink(missing_ok=True)
