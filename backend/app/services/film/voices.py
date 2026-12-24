"""Giọng đọc cho phim: tạo từng câu, nhớ lại theo nội dung nên câu không đổi thì không phải đọc lại."""
import json
import os
import subprocess
import threading
import time
from pathlib import Path

import numpy as np
import soundfile as sf

from app.core.config import CUSTOM_VOICES_DIR, CUSTOM_VOICES_JSON, PRESETS_DIR, logger
from app.schemas.film import FilmVoice

from .store import FilmError, digest, project_dir

FFMPEG = os.environ.get("FFMPEG_BINARY") or "ffmpeg"
# (tốc độ, cao độ) cộng thêm theo cảm xúc, để câu nói bớt đều đều
EMOTION = {"angry": (1.07, .3), "sad": (.91, -.3), "scared": (1.10, .6), "surprised": (1.05, .6), "calm": (.95, 0), "normal": (1, 0)}
RETRY_WAITS = (2, 6, 12)
_lock = threading.Lock()


def all_voices() -> list[dict]:
    out = []
    for path in (CUSTOM_VOICES_JSON, PRESETS_DIR / "voices.json"):
        if path.is_file():
            out += json.loads(path.read_text(encoding="utf-8"))
    return out


def default_voices() -> tuple[str, str]:
    """(giọng nam, giọng nữ) mặc định cho nhân vật mới."""
    voices = all_voices()
    pick = lambda g: next((v["id"] for v in voices if v.get("gender") == g), voices[0]["id"] if voices else "")
    return pick("male"), pick("female")


def _reference(voice_id: str) -> dict:
    from model_handler import VoiceClonePrompt

    for folder in (CUSTOM_VOICES_DIR, PRESETS_DIR):
        path = folder / f"{Path(voice_id).name}.pt"
        if path.is_file():
            try:
                return {"voice_clone_prompt": VoiceClonePrompt.load(str(path))}
            except Exception as exc:  # file .pt hỏng thì dùng file âm thanh gốc
                logger.warning(f"🎬 [Phim] Không nạp được {path.name}: {exc}")
    for v in all_voices():
        if v["id"] == voice_id:
            for folder in (CUSTOM_VOICES_DIR, PRESETS_DIR):
                wav = folder / f"{voice_id}.wav"
                if wav.is_file():
                    return {"ref_audio": str(wav), "ref_text": v.get("prompt_text")}
    raise FilmError("Giọng của nhân vật không còn trong máy. Hãy chọn giọng khác.")


def line_path(project_id: str, text: str, voice: FilmVoice, emotion: str, take: int) -> Path:
    key = digest("v1", " ".join(text.split()), voice.model_dump(), EMOTION.get(emotion, (1, 0)), take)
    return project_dir(project_id) / "voices" / f"{key}.wav"


def read_line(project_id: str, text: str, voice: FilmVoice, emotion: str = "normal", take: int = 0) -> Path:
    """Đọc một câu (chạy trong luồng phụ). Trả về file wav đã cắt khoảng lặng và cân âm lượng."""
    out = line_path(project_id, text, voice, emotion, take)
    if out.is_file():
        return out
    if not voice.voice_id:
        raise FilmError("Nhân vật chưa được chọn giọng đọc.")
    from app.services.license_service import assert_tts_character_limit
    from model_handler import generate_audio, is_shared_gpu

    assert_tts_character_limit(text)
    out.parent.mkdir(parents=True, exist_ok=True)
    raw, tuned = out.with_suffix(".raw.wav"), out.with_suffix(".tune.wav")
    fast, up = EMOTION.get(emotion, (1, 0))
    with _lock:
        if out.is_file():
            return out
        try:
            reference = _reference(voice.voice_id)
            for wait in (*RETRY_WAITS, None):  # máy đọc giọng trên mạng thỉnh thoảng lỗi một nhịp
                try:
                    generate_audio(text=text.strip(), output_path=raw, mode="clone", num_step=32, speed=round(voice.speed * fast, 3),
                                   seed=42 + take * 17, audio_format="wav", enhance_audio=False, **reference)
                    break
                except Exception as exc:
                    if "đang tạo bài hát" in str(exc):  # máy dùng chung đang bận: đợi vài giây không ích gì
                        raise FilmError(str(exc)) from exc
                    if wait is None:
                        if is_shared_gpu():
                            raise FilmError(str(exc)) from exc
                        raise FilmError("Máy đọc giọng đang lỗi hoặc đã hết lượt GPU miễn phí hôm nay. Đợi một lát rồi thử lại, hoặc đổi máy GPU trong Cài đặt.") from exc
                    logger.warning(f"🎬 [Phim] Đọc giọng lỗi, thử lại sau {wait} giây: {exc}")
                    time.sleep(wait)
            r = 2 ** ((voice.pitch + up) / 12)
            # Đổi cao độ kiểu băng quay nhanh/chậm: cách kéo cao độ bằng rubberband làm tiếng Việt nghe méo, khó hiểu
            chain = "aresample=44100" + (f",asetrate={int(44100 * r)},aresample=44100,atempo={1 + .55 * (1 / r - 1):.4f}" if abs(r - 1) > .01 else "")
            done = subprocess.run([FFMPEG, "-y", "-loglevel", "error", "-i", str(raw), "-af", chain, "-ac", "1", str(tuned)], capture_output=True)
            if done.returncode:
                raise RuntimeError(done.stderr.decode("utf-8", "replace")[-300:])
            x, rate = sf.read(str(tuned))
            _finish(x, rate, out)
        finally:
            raw.unlink(missing_ok=True)
            tuned.unlink(missing_ok=True)
    return out


def _finish(x: np.ndarray, rate: int, out: Path) -> None:
    hop = rate // 100
    rms = np.sqrt([(x[i:i + hop] ** 2).mean() for i in range(0, max(1, len(x) - hop), hop)])
    loud = np.where(rms > max(rms.max() * .04, 1e-4))[0]
    if not len(loud):
        raise FilmError("Giọng đọc ra file im lặng. Hãy bấm Đọc lại.")
    x = x[max(0, (loud[0] - 4) * hop):(loud[-1] + 12) * hop]
    x = x * .16 / (np.sqrt((x[np.abs(x) > .01 * np.abs(x).max()] ** 2).mean()) + 1e-9)
    x = np.tanh(x * 1.05) / np.tanh(1.05) if np.abs(x).max() > .95 else x
    k = min(len(x) // 2, int(.02 * rate))
    x[:k] *= np.linspace(0, 1, k)
    x[-k:] *= np.linspace(1, 0, k)
    tmp = out.with_suffix(".tmp.wav")
    sf.write(str(tmp), x, rate, subtype="PCM_16")
    os.replace(tmp, out)
