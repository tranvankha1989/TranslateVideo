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
# Bắt máy đọc nói nhanh hơn mức này là ép cả câu vào khoảng thời gian ngắn hơn, nó sẽ bỏ hẳn vài chữ.
# Muốn nhanh hơn thì để nó đọc đủ chữ ở mức này rồi mới tua nhanh bản thu.
SAFE_SPEED = 1.0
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
    if out.is_file() and not silent(out):
        return out
    out.unlink(missing_ok=True)  # file câm: đọc lại, đừng để phim có phụ đề mà không có tiếng
    if not voice.voice_id:
        raise FilmError("Nhân vật chưa được chọn giọng đọc.")
    from app.services.license_service import assert_tts_character_limit

    assert_tts_character_limit(text)
    out.parent.mkdir(parents=True, exist_ok=True)
    raw, tuned = out.with_suffix(".raw.wav"), out.with_suffix(".tune.wav")
    fast, up = EMOTION.get(emotion, (1, 0))
    with _lock:
        if out.is_file():
            return out
        try:
            _speak(text, voice, voice.speed * fast, up, 42 + take * 17, raw, tuned, out)
            if swallowed(text, out, _tempo(voice.speed * fast)):  # đọc nhanh tới mức nuốt chữ: đọc lại một lần, chậm hơn
                logger.warning(f"🎬 [Phim] Câu bị đọc nuốt chữ, đọc lại chậm hơn: {text[:60]}")
                try:
                    _speak(text, voice, min(1.0, voice.speed * fast * .8), up, 43 + take * 17, raw, tuned, out)
                except (FilmError, RuntimeError) as exc:  # vẫn còn bản đọc đầu để dùng
                    logger.warning(f"🎬 [Phim] Không đọc lại được: {exc}")
        finally:
            raw.unlink(missing_ok=True)
            tuned.unlink(missing_ok=True)
    return out


def _speak(text: str, voice: FilmVoice, speed: float, up: float, seed: int, raw: Path, tuned: Path, out: Path) -> None:
    from model_handler import generate_audio, is_shared_gpu

    reference = _reference(voice.voice_id)
    tempo = _tempo(speed)
    for wait in (*RETRY_WAITS, None):  # máy đọc giọng trên mạng thỉnh thoảng lỗi một nhịp
        try:
            generate_audio(text=text.strip(), output_path=raw, mode="clone", num_step=32, speed=round(min(speed, SAFE_SPEED), 3),
                           seed=seed, audio_format="wav", enhance_audio=False, **reference)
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
    if abs(r - 1) > .01:
        chain = f"aresample=44100,asetrate={int(44100 * r)},aresample=44100,atempo={(1 + .55 * (1 / r - 1)) * tempo:.4f}"
    else:
        chain = "aresample=44100" + (f",atempo={tempo:.4f}" if tempo > 1 else "")
    done = subprocess.run([FFMPEG, "-y", "-loglevel", "error", "-i", str(raw), "-af", chain, "-ac", "1", str(tuned)], capture_output=True)
    if done.returncode:
        raise RuntimeError(done.stderr.decode("utf-8", "replace")[-300:])
    x, rate = sf.read(str(tuned))
    _finish(x, rate, out)


def _tempo(speed: float) -> float:
    """Phần phải tua nhanh thêm. Mũ .8 là cách model_handler đổi tốc độ ra độ dài, giữ để câu dài đúng như trước."""
    return max(1.0, (speed / SAFE_SPEED) ** .8)


def silent(path: Path) -> bool:
    x, _ = sf.read(str(path), dtype="float32")
    return not len(x) or float(np.abs(x).max()) < .02


def swallowed(text: str, path: Path, tempo: float = 1.0) -> bool:
    """Người nói nhanh nhất cũng chỉ chừng 7 tiếng một giây. tempo: bản thu đã được tua nhanh bao nhiêu."""
    n = len(text.split())
    return n >= 4 and n / (sf.info(str(path)).duration * tempo) > 8.5


def _finish(x: np.ndarray, rate: int, out: Path) -> None:
    hop = rate // 100
    rms = np.sqrt([(x[i:i + hop] ** 2).mean() for i in range(0, max(1, len(x) - hop), hop)])
    loud = np.where(rms > max(rms.max() * .04, 1e-3))[0]
    if not len(loud):
        raise FilmError("Máy đọc giọng trả về file im lặng. Hãy bấm Đọc lại ở khung thoại đó, hoặc đổi giọng cho nhân vật.")
    x = x[max(0, (loud[0] - 4) * hop):(loud[-1] + 12) * hop]
    x = x * .16 / (np.sqrt((x[np.abs(x) > .01 * np.abs(x).max()] ** 2).mean()) + 1e-9)
    x = np.tanh(x * 1.05) / np.tanh(1.05) if np.abs(x).max() > .95 else x
    k = min(len(x) // 2, int(.02 * rate))
    x[:k] *= np.linspace(0, 1, k)
    x[-k:] *= np.linspace(1, 0, k)
    tmp = out.with_suffix(".tmp.wav")
    sf.write(str(tmp), x, rate, subtype="PCM_16")
    os.replace(tmp, out)
