"""Nhạc riêng của người dùng trong một dự án phim."""
import subprocess
import tempfile
import time
from pathlib import Path

import soundfile as sf

from app.core.config import OUTPUTS_DIR
from app.schemas.film import FilmProject, FilmSong
from app.services.music.music_manager import music_manager

from . import store
from .store import FilmError
from .voices import FFMPEG

MAX_SECONDS = 600
NO_WINDOW = getattr(subprocess, "CREATE_NO_WINDOW", 0)


def _finished_track(track_id: str) -> tuple[Path, str]:
    track = music_manager.get(track_id) or {}
    path = OUTPUTS_DIR / str(track.get("audio_url") or "").removeprefix("/outputs/")
    if not path.is_file():
        raise FilmError("Bài nhạc này chưa làm xong hoặc không còn trong máy.")
    return path, track.get("title") or "Bài hát"


def add(project_id: str, data: bytes, filename: str, track_id: str) -> FilmSong:
    """Đổi về một dạng chung rồi cất vào thư mục của phim (chạy trong luồng phụ)."""
    store.load(project_id)
    name = f"{store.digest(time.time_ns(), filename, track_id)}"
    out = store.files_dir(project_id) / f"nhac_{name}.ogg"
    with tempfile.TemporaryDirectory() as tmp:
        if track_id:
            source, title = _finished_track(track_id)
        elif data:
            source, title = Path(tmp) / "goc", Path(filename).stem
            source.write_bytes(data)
        else:
            raise FilmError("Chưa chọn file nhạc.")
        done = subprocess.run([FFMPEG, "-y", "-loglevel", "error", "-i", str(source), "-map", "0:a:0", "-map_metadata", "-1", "-t", str(MAX_SECONDS),
                               "-ac", "2", "-ar", "44100", "-c:a", "libvorbis", "-q:a", "6", str(out)], capture_output=True, creationflags=NO_WINDOW)
    seconds = sf.info(str(out)).duration if not done.returncode and out.is_file() else 0
    if seconds < 3:
        out.unlink(missing_ok=True)
        raise FilmError("Bài nhạc ngắn quá, cần ít nhất 3 giây." if seconds else "Không đọc được file nhạc. Hãy dùng file MP3, WAV, M4A hoặc FLAC.")
    song = FilmSong(file=out.name, name=title.strip()[:120] or "Nhạc của bạn", seconds=round(seconds, 1))

    def put(p: FilmProject):
        if len(p.songs) >= 60:
            raise FilmError("Phim đã có 60 bài nhạc. Xoá bớt bài không dùng rồi thêm tiếp nhé.")
        p.songs.append(song)

    try:
        store.change(project_id, put)
    except FilmError:
        out.unlink(missing_ok=True)
        raise
    return song


def remove(project_id: str, file: str) -> None:
    """Bỏ bài nhạc; cảnh đang dùng quay về nhạc có sẵn."""
    def put(p: FilmProject):
        if not any(m.file == file for m in p.songs):
            raise FilmError("Không tìm thấy bài nhạc này.")
        p.songs = [m for m in p.songs if m.file != file]
        for e in p.episodes:
            for s in e.scenes:
                if s.music_file == file:
                    s.music_file = None

    store.change(project_id, put)
    (store.files_dir(project_id) / file).unlink(missing_ok=True)
