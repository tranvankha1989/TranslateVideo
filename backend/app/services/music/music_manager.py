"""
app/services/music/music_manager.py
───────────────────────────────────
Quản lý bài hát: lưu danh sách (outputs/music/music_meta.json), gửi việc sang worker Kaggle,
theo dõi tiến trình ở nền, tải bài về máy (FLAC -> MP3 320 kbps) rồi xóa bản trên worker.

Việc tạo nhạc chạy trên Kaggle nên vẫn tiếp tục khi người dùng chuyển trang hoặc khởi động lại app:
vòng theo dõi tự chạy lại khi app mở danh sách bài.
"""
import asyncio
import base64
import json
import os
import re
import shutil
import threading
import time
import uuid
from pathlib import Path
from typing import Any, Optional

from app.core.config import OUTPUTS_DIR, logger
from app.schemas.music import GenerateMusicRequest, MusicTrack
from app.services.music.sheet import model_abc
from app.services.music.song_lines import SongLines
from app.services.music.style_builder import build_style
from app.services.music.worker_client import MusicWorkerClient, WorkerError

MUSIC_DIR = OUTPUTS_DIR / "music"
META_FILE = MUSIC_DIR / "music_meta.json"
ACTIVE = ("queued", "running")
POLL_SECONDS = 3.0
UNREACHABLE_FAIL_SECONDS = 20 * 60  # mất kết nối worker quá 20 phút -> báo lỗi


class MusicManager:
    def __init__(self) -> None:
        MUSIC_DIR.mkdir(parents=True, exist_ok=True)
        self._file_lock = threading.Lock()
        self._tracks: dict[str, dict[str, Any]] = self._load()
        self._poller: Optional[asyncio.Task] = None
        self._finalizing: set[str] = set()
        self.lines = SongLines(MUSIC_DIR)

    # ── Lưu trữ ─────────────────────────────────────────────────────────────
    def _load(self) -> dict[str, dict[str, Any]]:
        if not META_FILE.exists():
            return {}
        try:
            data = json.loads(META_FILE.read_text(encoding="utf-8"))
            return {t["id"]: t for t in data.get("tracks", []) if isinstance(t, dict) and "id" in t}
        except Exception as exc:
            logger.warning(f"🎵 Không đọc được {META_FILE.name}: {exc}")
            return {}

    def _save(self) -> None:
        with self._file_lock:
            tmp = META_FILE.with_suffix(".json.tmp")
            tmp.write_text(json.dumps({"tracks": list(self._tracks.values())}, ensure_ascii=False, indent=1),
                           encoding="utf-8")
            os.replace(tmp, META_FILE)

    def _to_model(self, track: dict[str, Any]) -> MusicTrack:
        data = {k: v for k, v in track.items() if k in MusicTrack.model_fields}
        if track.get("status") == "failed":
            data["error"] = friendly_error(track.get("error"))
        return MusicTrack(**data, has_sheet=bool(track.get("sheet")), singing=self.lines.progress(track["id"]))

    def list_tracks(self) -> list[MusicTrack]:
        self.ensure_poller()
        tracks = sorted(self._tracks.values(), key=lambda t: (t["created_at"], -t["variant"]), reverse=True)
        return [self._to_model(t) for t in tracks]

    def has_active(self) -> bool:
        return any(t["status"] in ACTIVE for t in self._tracks.values()) or self.lines.busy()

    def get(self, track_id: str) -> Optional[dict[str, Any]]:
        return self._tracks.get(track_id)

    # ── Tạo bài ─────────────────────────────────────────────────────────────
    async def generate(self, req: GenerateMusicRequest, singer: Optional[dict[str, Any]] = None) -> list[MusicTrack]:
        client = MusicWorkerClient()
        voice_ref_b64: Optional[str] = None
        if singer:
            from app.services.music.singer_service import singer_wav

            voice_ref_b64 = base64.b64encode(singer_wav(singer["id"]).read_bytes()).decode("ascii")
            # YuE2 hát cùng giới tính với giọng clone -> đổi giọng không phải nâng/hạ tông, ít méo hơn
            if req.style.vocal != singer["gender"]:
                req = req.model_copy(update={"style": req.style.model_copy(update={"vocal": singer["gender"]})})
        abc: Optional[str] = None
        if req.sheet:
            # Máy hát cũ bỏ qua bản nhạc mà không báo gì, nên phải hỏi phiên bản trước khi gửi
            version = str((await client.health()).get("version") or "0")
            if [int(x) for x in re.findall(r"\d+", version)[:2]] < [1, 5]:
                raise WorkerError("Máy hát đang là bản cũ nên chưa hát theo bản nhạc được. Bấm nút Máy chủ để cập nhật, "
                                  "hoặc bỏ bản nhạc để AI tự đặt giai điệu.", 409)
            abc = model_abc(req.sheet)
            req = req.model_copy(update={"cot": "full", "style": req.style.model_copy(update={"bpm": req.sheet.bpm})})
        style_text = build_style(req.style, req.lyrics)
        title = req.title.strip() or "Bài hát mới"
        batch_id = uuid.uuid4().hex[:10]
        now = time.time()
        created: list[dict[str, Any]] = []
        errors: list[str] = []

        for variant in range(1, req.variants + 1):
            track = {
                "id": uuid.uuid4().hex[:12],
                "batch_id": batch_id,
                "variant": variant,
                "title": title if req.variants == 1 else f"{title} (bản {variant})",
                "status": "queued",
                "stage": "queued",
                "progress": 0.0,
                "queue_position": None,
                "style_text": style_text,
                "style": req.style.model_dump(),
                "lyrics": req.lyrics,
                "idea": req.idea,
                "cot": req.cot,
                "sheet": req.sheet.model_dump() if req.sheet else None,
                "seed": (req.seed + variant - 1) if req.seed is not None else None,
                "favorite": False,
                "error": None,
                "audio_url": None,
                "audio_file": None,
                "duration_seconds": None,
                "gen_seconds": None,
                "estimated_song_seconds": None,
                "created_at": now,
                "started_at": None,
                "finished_at": None,
                "worker_job_id": None,
                "unreachable_since": None,
                "singer_id": singer["id"] if singer else None,
                "singer_name": singer["name"] if singer else None,
                "original_audio_url": None,
                "original_file": None,
                # Duyệt từng câu trước khi ghép nhạc; bài đổi giọng clone thì chưa làm được
                "by_line": req.by_line and not singer,
                "lines": None,
            }
            try:
                job = await client.submit(style=style_text, lyrics=req.lyrics, cot=req.cot,
                                          seed=track["seed"], title=track["title"], voice_ref_b64=voice_ref_b64, abc=abc)
                track["worker_job_id"] = job["id"]
                track["seed"] = job.get("seed", track["seed"])
                self._apply_worker_status(track, job)
            except WorkerError as exc:
                errors.append(str(exc))
                track.update(status="failed", stage="failed", error=str(exc), finished_at=time.time())
            self._tracks[track["id"]] = track
            created.append(track)

        self._save()
        if errors and len(errors) == len(created):
            # Không gửi được bản nào: báo lỗi và không giữ thẻ lỗi trong danh sách
            for track in created:
                self._tracks.pop(track["id"], None)
            self._save()
            raise WorkerError(errors[0])
        logger.info(f"🎵 Đã gửi {len(created) - len(errors)} bản '{title}' sang worker | style: {style_text[:120]}")
        self.ensure_poller()
        return [self._to_model(t) for t in created]

    def _apply_worker_status(self, track: dict[str, Any], job: dict[str, Any]) -> None:
        track["status"] = job["status"] if job["status"] in ACTIVE else track["status"]
        track["stage"] = job.get("stage") or track["stage"]
        track["progress"] = max(float(job.get("progress") or 0), float(track.get("progress") or 0))
        track["queue_position"] = job.get("queue_position")
        if job.get("elapsed_seconds") is not None and not track.get("started_at"):
            # Quy đổi sang đồng hồ máy này (đồng hồ Kaggle có thể lệch)
            track["started_at"] = time.time() - float(job["elapsed_seconds"])
        track["estimated_song_seconds"] = job.get("estimated_song_seconds")

    # ── Theo dõi nền ────────────────────────────────────────────────────────
    def ensure_poller(self) -> None:
        if self._poller and not self._poller.done():
            return
        if not any(t["status"] in ACTIVE for t in self._tracks.values()):
            return
        try:
            self._poller = asyncio.get_running_loop().create_task(self._poll_loop())
        except RuntimeError:
            pass  # chưa có event loop (gọi lúc import) -> sẽ chạy khi có request

    async def _poll_loop(self) -> None:
        logger.info("🎵 Bắt đầu theo dõi tiến trình tạo nhạc trên worker...")
        while True:
            active = [t for t in self._tracks.values() if t["status"] in ACTIVE]
            if not active:
                logger.info("🎵 Không còn bài nào đang tạo, dừng theo dõi.")
                return
            client = MusicWorkerClient()
            changed = False
            for track in active:
                try:
                    changed |= await self._poll_one(client, track)
                except Exception as exc:  # không để một bài lỗi làm dừng cả vòng theo dõi
                    logger.warning(f"🎵 Lỗi theo dõi bài {track['id']}: {exc}")
            if changed:
                self._save()
            await asyncio.sleep(POLL_SECONDS)

    async def _poll_one(self, client: MusicWorkerClient, track: dict[str, Any]) -> bool:
        if track.get("stage") == "splitting":  # app tắt giữa lúc tách câu: bài đã tải về rồi, làm tiếp trên máy
            await self._finish(track, MUSIC_DIR / f"{track['id']}.flac", [])
            return True
        job_id = track.get("worker_job_id")
        if not job_id:
            self._fail(track, "Bài chưa được gửi sang worker.")
            return True
        try:
            job = await client.status(job_id)
        except WorkerError as exc:
            if exc.status == 404:
                self._fail(track, "Worker đã khởi động lại nên bài đang tạo bị mất. Hãy bấm Tạo lại.")
                return True
            now = time.time()
            if not track.get("unreachable_since"):
                track["unreachable_since"] = now
                track["stage"] = "waiting_worker"
                return True
            if now - track["unreachable_since"] > UNREACHABLE_FAIL_SECONDS:
                self._fail(track, f"Mất kết nối worker quá lâu: {exc}")
                return True
            return False

        track["unreachable_since"] = None
        status = job["status"]
        if status in ACTIVE:
            before = (track["status"], track["stage"], track["progress"], track["queue_position"])
            self._apply_worker_status(track, job)
            return before != (track["status"], track["stage"], track["progress"], track["queue_position"])
        if status == "completed":
            if track["id"] not in self._finalizing:
                self._finalizing.add(track["id"])
                try:
                    await self._finalize(client, track, job)
                finally:
                    self._finalizing.discard(track["id"])
            return True
        if status == "cancelled":
            track.update(status="cancelled", stage="cancelled", finished_at=time.time())
            await self._delete_remote(client, job_id)
            return True
        self._fail(track, job.get("error") or "Worker báo lỗi khi tạo bài.")
        await self._delete_remote(client, job_id)
        return True

    async def _finalize(self, client: MusicWorkerClient, track: dict[str, Any], job: dict[str, Any]) -> None:
        track.update(stage="downloading", progress=99.5)
        flac_path = MUSIC_DIR / f"{track['id']}.flac"
        try:
            await client.download_audio(track["worker_job_id"], flac_path)
        except WorkerError as exc:
            self._fail(track, f"Tạo xong nhưng tải bài về thất bại: {exc}")
            return
        result = job.get("result") or {}
        track.update(duration_seconds=result.get("audio_seconds"), gen_seconds=result.get("gen_seconds"))
        notes: list[str] = []
        truncated = result.get("truncated") or {}
        if truncated.get("semantic"):
            notes.append("Bài dài quá giới hạn của model nên bị cắt bớt phần cuối.")
        if track.get("singer_id"):
            if result.get("voice_error"):
                notes.append(f"Không đổi được sang giọng {track.get('singer_name')}: {result['voice_error']}. "
                             "Đây là bản giọng AI gốc.")
            elif result.get("has_original"):
                await self._download_original(client, track)
        if track.get("by_line") and result.get("has_score"):
            try:
                _score_file(track["id"]).write_text(json.dumps(await client.score(track["worker_job_id"])), encoding="utf-8")
            except WorkerError as exc:
                logger.warning(f"🎵 Không lấy được dữ liệu hát lại của '{track['title']}': {exc}")
        logger.info(f"🎵 ✅ Đã tải bài '{track['title']}' ({result.get('audio_seconds')} giây, "
                    f"tạo trong {result.get('gen_seconds')} giây)")
        await self._delete_remote(client, track["worker_job_id"])
        await self._finish(track, flac_path, notes)

    async def _finish(self, track: dict[str, Any], flac_path: Path, notes: list[str]) -> None:
        """Bài đã nằm trên máy: tách câu để người dùng duyệt, hoặc xuất luôn nếu không duyệt từng câu."""
        if track.get("by_line") and flac_path.is_file():
            track.update(stage="splitting", progress=99.7)
            self._save()
            score = _score_file(track["id"])
            try:
                data = json.loads(score.read_text(encoding="utf-8")) if score.is_file() else None
                await asyncio.to_thread(self.lines.split, track["id"], flac_path, track["lyrics"], data)
            except Exception as exc:
                logger.warning(f"🎵 Không tách được bài '{track['title']}' theo câu: {exc}")
                self.lines.delete(track["id"])
                notes.append("Không tách được bài theo từng câu nên app ghép sẵn cả bài.")
            else:
                if data is None:
                    notes.append("Máy hát đang là bản cũ: nghe được từng câu nhưng chưa hát lại được. "
                                 "Hãy cập nhật máy hát ở nút Máy chủ, bài sau sẽ hát lại được.")
                track.update(status="completed", stage="completed", progress=100.0, lines="review",
                             error=" ".join(notes) or None, finished_at=time.time())
                return
            finally:
                score.unlink(missing_ok=True)
        if not flac_path.is_file():
            self._fail(track, "Không còn file bài hát trên máy. Hãy tạo lại.")
            return
        final_path = await asyncio.to_thread(_flac_to_mp3, flac_path)
        track.update(status="completed", stage="completed", progress=100.0, error=" ".join(notes) or None,
                     audio_file=final_path.name, audio_url=f"/outputs/music/{final_path.name}", finished_at=time.time())

    async def publish(self, track_id: str) -> MusicTrack:
        """Ghép các câu đã chọn với nhạc nền thành bài hoàn chỉnh. Gọi lại được sau khi sửa thêm."""
        track = self._tracks[track_id]
        wav = MUSIC_DIR / f"{track_id}_{int(time.time())}.wav"  # tên mới mỗi lần để trình phát không dùng bản cũ
        try:
            lyrics, changed = await self.lines.publish(track_id, wav)
            untouched = MUSIC_DIR / f"{track_id}.flac"
            if not changed and untouched.is_file():  # không đổi câu nào: dùng đúng bản gốc 48 kHz
                shutil.copyfile(untouched, wav.with_suffix(".flac"))
                wav.unlink(missing_ok=True)
                wav = wav.with_suffix(".flac")
            final = await asyncio.to_thread(_flac_to_mp3, wav)
        except Exception:
            wav.unlink(missing_ok=True)
            raise
        old = track.get("audio_file")
        track.update(lines="done", lyrics=lyrics, audio_file=final.name, audio_url=f"/outputs/music/{final.name}")
        self._save()
        if old and old != final.name:
            (MUSIC_DIR / old).unlink(missing_ok=True)
        return self._to_model(track)

    async def _download_original(self, client: MusicWorkerClient, track: dict[str, Any]) -> None:
        """Tải thêm bản giọng AI gốc (trước khi đổi giọng) để nghe so sánh; lỗi thì bỏ qua."""
        flac_path = MUSIC_DIR / f"{track['id']}_goc.flac"
        try:
            await client.download_audio(track["worker_job_id"], flac_path, variant="original")
        except WorkerError as exc:
            logger.warning(f"🎵 Không tải được bản giọng gốc của '{track['title']}': {exc}")
            return
        path = await asyncio.to_thread(_flac_to_mp3, flac_path)
        track.update(original_file=path.name, original_audio_url=f"/outputs/music/{path.name}")

    async def _delete_remote(self, client: MusicWorkerClient, job_id: Optional[str]) -> None:
        if not job_id:
            return
        try:
            await client.delete(job_id)
        except WorkerError:
            pass  # worker tự dọn file sau 6 giờ

    def _fail(self, track: dict[str, Any], message: str) -> None:
        track.update(status="failed", stage="failed", error=message, finished_at=time.time())
        logger.warning(f"🎵 ❌ Bài '{track['title']}' lỗi: {message}")

    # ── Thao tác của người dùng ─────────────────────────────────────────────
    async def cancel(self, track_id: str) -> MusicTrack:
        track = self._tracks[track_id]
        if track["status"] in ACTIVE and track.get("worker_job_id"):
            try:
                job = await MusicWorkerClient().cancel(track["worker_job_id"])
                if job.get("status") == "cancelled":
                    track.update(status="cancelled", stage="cancelled", finished_at=time.time())
                else:
                    track["stage"] = "cancelling"
            except WorkerError as exc:
                if exc.status == 404:
                    track.update(status="cancelled", stage="cancelled", finished_at=time.time())
                else:
                    raise
        elif track["status"] in ACTIVE:
            track.update(status="cancelled", stage="cancelled", finished_at=time.time())
        self._save()
        return self._to_model(track)

    async def delete(self, track_id: str) -> None:
        track = self._tracks.get(track_id)
        if track is None:
            return
        if track["status"] in ACTIVE and track.get("worker_job_id"):
            try:
                await MusicWorkerClient().delete(track["worker_job_id"])
            except WorkerError:
                pass
        for name in (track.get("audio_file"), track.get("original_file"), f"{track_id}.flac", f"{track_id}.mp3",
                     f"{track_id}_goc.flac", f"{track_id}_goc.mp3"):
            if name:
                (MUSIC_DIR / name).unlink(missing_ok=True)
        _score_file(track_id).unlink(missing_ok=True)
        self.lines.delete(track_id)
        self._tracks.pop(track_id, None)
        self._save()

    def update(self, track_id: str, title: Optional[str], favorite: Optional[bool]) -> MusicTrack:
        track = self._tracks[track_id]
        if title is not None:
            track["title"] = title.strip()
        if favorite is not None:
            track["favorite"] = favorite
        self._save()
        return self._to_model(track)


def _score_file(track_id: str) -> Path:
    return MUSIC_DIR / f"{track_id}.score.json"


def friendly_error(message: Optional[str]) -> Optional[str]:
    """Đổi lỗi kỹ thuật thường gặp của worker sang lời dễ hiểu (giữ nguyên lỗi khác)."""
    if not message:
        return message
    low = message.lower()
    if "outofmemoryerror" in low or "cuda out of memory" in low:
        return ("GPU hết bộ nhớ khi tạo bài này (bài dài so với card T4). "
                "Hãy cập nhật YuE2 Music Worker lên bản mới nhất (bản 1.2.0 trở lên hỗ trợ bài dài) rồi tạo lại, "
                "hoặc rút bớt lời bài hát.")
    return message


def _flac_to_mp3(flac_path: Path) -> Path:
    """Đổi FLAC 48 kHz sang MP3 320 kbps cho nhẹ; nếu không đổi được (thiếu FFmpeg) thì giữ FLAC."""
    mp3_path = flac_path.with_suffix(".mp3")
    try:
        from pydub import AudioSegment

        AudioSegment.from_file(str(flac_path)).export(str(mp3_path), format="mp3", bitrate="320k")
        flac_path.unlink(missing_ok=True)
        return mp3_path
    except Exception as exc:
        logger.warning(f"🎵 Không đổi được sang MP3 ({exc}), giữ file FLAC.")
        mp3_path.unlink(missing_ok=True)
        return flac_path


music_manager = MusicManager()
